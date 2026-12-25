// Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
//
// The numbers in the finished-sync line have to agree. What shipped was
// "385 games — 385 added (7 skipped)", which is nonsense: total was taken after
// the skipped ones were dropped. These tests pin that the totals add up.

import { describe, expect, it } from "vitest";

import { changeSummary, librarySummary, plural, syncSummary } from "../../src/lib/summary";
import type { SyncResult } from "../../src/lib/types";

const result = (over: Partial<SyncResult> = {}): SyncResult => ({
  added: 0, removed: 0, updated: 0, failed: 0, addedNames: [], ...over,
});

describe("singular vs plural", () => {
  it("says one game, not one games", () => {
    expect(plural(1, "game")).toBe("game");
    expect(plural(0, "game")).toBe("games");
    expect(plural(2, "game")).toBe("games");
    expect(syncSummary(1, result())).toBe("1 tile — already up to date");
    expect(syncSummary(2, result())).toBe("2 tiles — already up to date");
  });
});

describe("the finished-sync line", () => {
  it("reports a total that includes the skipped entries", () => {
    // the exact case from the Deck: 392 in library, 7 unusable, 385 added
    expect(syncSummary(392, result({ added: 385 }), 7))
      .toBe("392 tiles — 385 added (7 skipped)");
  });

  it("shows a total the parts actually sum to", () => {
    const added = 385;
    const skipped = 7;
    const line = syncSummary(added + skipped, result({ added }), skipped);
    const total = Number(line.match(/^(\d+) tiles/)![1]);
    expect(total).toBe(added + skipped);
  });

  it("never claims more was added than the library holds", () => {
    for (const [total, added, skipped] of [[392, 385, 7], [10, 10, 0], [5, 0, 5]]) {
      const line = syncSummary(total, result({ added }), skipped);
      const shown = Number(line.match(/^(\d+) tiles/)![1]);
      expect(shown).toBeGreaterThanOrEqual(added);
    }
  });

  it("omits the skipped note entirely when nothing was skipped", () => {
    expect(syncSummary(120, result({ added: 120 }), 0))
      .toBe("120 tiles — 120 added");
    expect(syncSummary(120, result({ added: 120 }))).not.toContain("skipped");
  });

  it("says so plainly when a sync changed nothing", () => {
    expect(syncSummary(386, result())).toBe("386 tiles — already up to date");
  });

  it("lists every kind of change, in a stable order", () => {
    expect(syncSummary(40, result({ added: 1, removed: 2, updated: 3, failed: 4 })))
      .toBe("40 tiles — 1 added, 2 removed, 3 updated, 4 failed");
  });

  it("leaves out the kinds that did not happen", () => {
    // a run wich only removed should not read "0 added, 3 removed".
    expect(changeSummary(result({ removed: 3 }))).toBe("3 removed");
  });
});

describe("the toast", () => {
  it("carries the changes without the totals", () => {
    // it can appear over a game in progress, so it stays short
    const line = changeSummary(result({ added: 385 }));
    expect(line).toBe("385 added");
    expect(line).not.toContain("games");
    expect(line).not.toContain("skipped");
  });

  it("is the same wording the full line uses", () => {
    const r = result({ added: 2, updated: 1 });
    expect(syncSummary(9, r, 0)).toContain(changeSummary(r));
  });
});

describe("the words beside the big number", () => {
  it("counts games with games and names the tiles apart", () => {
    // was "709 of 760 games": tiles on the left, games plus tiles on the right
    expect(librarySummary(467, 766, 487)).toBe("of 487 games, 766 tiles");
  });

  it("leaves the total out when everything is there", () => {
    expect(librarySummary(487, 780, 487)).toBe("games, 780 tiles");
    expect(librarySummary(1, 1, 0)).toBe("game, 1 tile");
  });
});
