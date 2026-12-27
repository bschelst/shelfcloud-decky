// Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
//
// The lines beside Play, and what happens when you pick one. A version from an other
// store has to be saved before the tile starts, else the old one opens.

import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactElement } from "react";

const { chooseStore, runGame, toast } = vi.hoisted(() => ({
  chooseStore: vi.fn(), runGame: vi.fn(), toast: vi.fn(),
}));
// react is Steam's own at runtime and not installed here
const jsx = vi.hoisted(() => () => {
  const make = (type: unknown, props: unknown, key: unknown) => ({ type, props, key });
  return { jsx: make, jsxs: make, jsxDEV: make };
});
vi.mock("react/jsx-runtime", jsx);
vi.mock("react/jsx-dev-runtime", jsx);
vi.mock("react-icons/fa", () => ({ FaCheck: "check" }));
vi.mock("@decky/ui", () => ({ MenuItem: "item" }));
vi.mock("@decky/api", () => ({ toaster: { toast } }));
vi.mock("../../src/components/Logo", () => ({ LogoMono: "logo" }));
vi.mock("../../src/lib/api", () => ({ chooseStore }));
vi.mock("../../src/lib/badgeData", () => ({ invalidateBadgeData: vi.fn(), refreshBadgeData: vi.fn() }));

import { withStores } from "../../src/lib/cloudOptions";
import { cloudMenuItems, currentMenuItems } from "../../src/lib/playOptionsUi";

type Line = ReactElement<{ onSelected: () => void; children: ReactElement<{ children: unknown[] }> }>;
const text = (line: ReactElement) => (line as Line).props.children.props.children.slice(-1)[0];
const icon = (line: ReactElement) =>
  ((line as Line).props.children.props.children[0] as ReactElement).type === "logo" ? "logo" : "check";
const press = async (line: ReactElement) => {
  (line as Line).props.onSelected();
  await new Promise((done) => setTimeout(done, 0));
};

const tile = { appId: "7", provider: "boosteroid" };
const versions = withStores([tile], { "7": ["xbox", "steam"] });

beforeEach(() => {
  vi.clearAllMocks();
  chooseStore.mockResolvedValue({ ok: true });
  vi.stubGlobal("window", { appStore: { GetAppOverviewByAppID: (id: number) => ({ gameid: `g${id}` }) } });
  vi.stubGlobal("SteamClient", { Apps: { RunGame: runGame } });
});

describe("the lines beside Play", () => {
  it("names the store and puts the check on what opens now", () => {
    const lines = currentMenuItems(versions);
    expect(lines.map((line) => [icon(line), text(line)])).toEqual([
      ["logo", "Boosteroid · Steam (Shelfcloud)"],
      ["check", "Boosteroid · Xbox Store (Shelfcloud)"],
    ]);
    expect(new Set(lines.map((line) => line.key)).size).toBe(2);
  });

  it("says nothing about the store when there is one version", () => {
    expect(cloudMenuItems([tile]).map(text)).toEqual(["Boosteroid (Shelfcloud)"]);
  });

  it("saves an other version before it starts", async () => {
    await press(currentMenuItems(versions)[0]);
    expect(chooseStore).toHaveBeenCalledWith(7, "steam");
    expect(runGame).toHaveBeenCalledOnce();
    expect(chooseStore.mock.invocationCallOrder[0]).toBeLessThan(runGame.mock.invocationCallOrder[0]);
  });

  it("just starts the version that opens already", async () => {
    await press(currentMenuItems(versions)[1]);
    expect(chooseStore).not.toHaveBeenCalled();
    expect(runGame).toHaveBeenCalledOnce();
  });

  it("does not start the wrong version when saving fails", async () => {
    for (const answer of [() => chooseStore.mockResolvedValueOnce({ ok: false }),
      () => chooseStore.mockRejectedValueOnce(new Error("gone"))]) {
      answer();
      await press(cloudMenuItems(versions)[0]);
    }
    expect(runGame).not.toHaveBeenCalled();
    expect(toast).toHaveBeenCalledTimes(2);
  });
});
