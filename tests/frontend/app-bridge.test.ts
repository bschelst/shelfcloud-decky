// The desktop app asks for the tile of one game, and gets it made when it is not
// there yet.

import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../src/lib/api", () => ({ trackedProviders: vi.fn() }));

const { trackedProviders } = await import("../../src/lib/api");
const { createAskTile, startAppBridge, stopAppBridge } = await import("../../src/lib/appBridge");

const known = (tiles: Record<string, [string, number]>) => ({
  ok: true,
  providers: Object.fromEntries(Object.entries(tiles).map(([id, [service]]) => [id, service])),
  game_ids: Object.fromEntries(Object.entries(tiles).map(([id, [, game]]) => [id, String(game)])),
});
const settle = async () => { for (let i = 0; i < 10; i += 1) await Promise.resolve(); };

let inSteam: number[];

beforeEach(() => {
  vi.clearAllMocks();
  inSteam = [3000000001];
  (globalThis as Record<string, unknown>).window = {
    appStore: { GetAppOverviewByAppID: (id: number) => (inSteam.includes(id) ? { gameid: `g${id}` } : null) },
  };
});

describe("the tile for the app", () => {
  it("is there already, so nothing is made", async () => {
    vi.mocked(trackedProviders).mockResolvedValue(known({ 3000000001: ["boosteroid", 5] }) as never);
    const add = vi.fn(async () => null);
    const ask = createAskTile(add);
    expect(ask(5, "boosteroid")).toEqual({ state: "working" });
    await settle();
    expect(ask(5, "boosteroid")).toEqual({ state: "ready", app_id: 3000000001 });
    expect(add).not.toHaveBeenCalled();
    // it looks again the next time
    expect(ask(5, "boosteroid")).toEqual({ state: "working" });
  });

  it("is made once when it is not there, also when the app keeps asking", async () => {
    vi.mocked(trackedProviders).mockResolvedValue(known({ 3000000001: ["boosteroid", 5] }) as never);
    let ready: (why: string | null) => void = () => {};
    const add = vi.fn(() => new Promise<string | null>((resolve) => { ready = resolve; }));
    const ask = createAskTile(add);
    ask(5, "geforce_now");
    await settle();
    expect(ask(5, "geforce_now")).toEqual({ state: "working" });
    expect(add).toHaveBeenCalledTimes(1);
    inSteam.push(3000000002);
    vi.mocked(trackedProviders).mockResolvedValue(known({ 3000000002: ["geforce_now", 5] }) as never);
    ready(null);
    await settle();
    expect(ask(5, "geforce_now")).toEqual({ state: "ready", app_id: 3000000002 });
  });

  it("does not give an old answer", async () => {
    vi.mocked(trackedProviders).mockResolvedValue(known({}) as never);
    const now = vi.spyOn(Date, "now").mockReturnValue(1_000);
    const add = vi.fn(async () => "a sync is running");
    const ask = createAskTile(add);
    ask(5, "boosteroid");
    await settle();
    now.mockReturnValue(60_000);
    expect(ask(5, "boosteroid")).toEqual({ state: "working" });
    await settle();
    expect(ask(5, "boosteroid")).toEqual({ state: "failed", why: "a sync is running" });
    expect(add).toHaveBeenCalledTimes(2);
    now.mockRestore();
  });

  it("says why it did not work", async () => {
    vi.mocked(trackedProviders).mockResolvedValue(known({}) as never);
    const answer = async (add: () => Promise<string | null>) => {
      const ask = createAskTile(add);
      ask(5, "boosteroid");
      await settle();
      return ask(5, "boosteroid");
    };
    expect(await answer(async () => "no")).toEqual({ state: "failed", why: "no" });
    expect(await answer(async () => null)).toMatchObject({ state: "failed" });
    expect(await answer(async () => { throw new Error("away"); })).toEqual(
      { state: "failed", why: "Error: away" });
  });

  it("does not trust a tile that Steam has no more", async () => {
    inSteam = [];
    vi.mocked(trackedProviders).mockResolvedValue(known({ 3000000001: ["boosteroid", 5] }) as never);
    const add = vi.fn(async () => "gone");
    const ask = createAskTile(add);
    ask(5, "boosteroid");
    await settle();
    expect(add).toHaveBeenCalledWith(5, "boosteroid");
  });

  it("refuses what is not a game", () => {
    const ask = createAskTile(vi.fn());
    for (const [game, service] of [["5", "a"], [0, "a"], [1.5, "a"], [5, "a b"], [5, null]]) {
      expect(ask(game, service)).toMatchObject({ state: "failed" });
    }
    expect(trackedProviders).not.toHaveBeenCalled();
  });

  it("goes away together with the plugin", () => {
    const page = window as unknown as Record<string, unknown>;
    startAppBridge(async () => null);
    expect(page.shelfcloudTile).toBeTypeOf("function");
    stopAppBridge();
    expect(page.shelfcloudTile).toBeUndefined();
  });
});
