// Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
//
// The desktop app can run in Game Mode next to this plugin. A game it starts by
// itself belongs to the app for Steam, with the controller settings of the app.
// So it asks us for the tile of the game and lets Steam start that one. A game
// that was added a moment ago has no tile yet, then we make only that one.

import { trackedProviders } from "./api";

/** What the app gets back. It asks again while we are working. */
export type TileAnswer =
  | { state: "working" }
  | { state: "ready"; app_id: number }
  | { state: "failed"; why: string };

/** Makes the tile. Gives a reason when that is not possible. */
export type AddTile = (gameId: number, provider: string) => Promise<string | null>;

type AskTile = (gameId: unknown, provider: unknown) => TileAnswer;

/** The name the app calls, in the page of Steam where the plugins live. */
const NAME = "shelfcloudTile";
/** The app can have stopped asking. An answer older than this says nothing any more. */
const FRESH_MS = 10_000;
const PROVIDER = /^[a-z0-9_-]{1,40}$/i;

async function findTile(gameId: number, provider: string): Promise<number | null> {
  const known = await trackedProviders();
  if (!known?.ok) return null;
  for (const [appId, service] of Object.entries(known.providers ?? {})) {
    if (service !== provider || known.game_ids?.[appId] !== String(gameId)) continue;
    const id = Number(appId);
    // our record can be older than Steam's library
    if (Number.isSafeInteger(id) && window.appStore?.GetAppOverviewByAppID(id)?.gameid) return id;
  }
  return null;
}

async function ensureTile(gameId: number, provider: string, add: AddTile): Promise<TileAnswer> {
  const there = await findTile(gameId, provider);
  if (there !== null) return { state: "ready", app_id: there };
  const why = await add(gameId, provider);
  if (why) return { state: "failed", why };
  const made = await findTile(gameId, provider);
  return made !== null
    ? { state: "ready", app_id: made }
    : { state: "failed", why: "Steam did not take the tile" };
}

/** Answers at once: the app has a short line to Steam and asks every second. */
export function createAskTile(add: AddTile): AskTile {
  const jobs = new Map<string, { answer: TileAnswer; at: number }>();
  return (gameId, provider) => {
    if (typeof gameId !== "number" || !Number.isSafeInteger(gameId) || gameId <= 0
        || typeof provider !== "string" || !PROVIDER.test(provider)) {
      return { state: "failed", why: "not a game" };
    }
    const key = `${gameId}:${provider}`;
    const job = jobs.get(key);
    if (job?.answer.state === "working") return job.answer;
    if (job) {
      // told once, the next time we look again
      jobs.delete(key);
      if (Date.now() - job.at < FRESH_MS) return job.answer;
    }
    jobs.set(key, { answer: { state: "working" }, at: Date.now() });
    void ensureTile(gameId, provider, add)
      .catch((error): TileAnswer => ({ state: "failed", why: String(error) }))
      .then((answer) => jobs.set(key, { answer, at: Date.now() }));
    return { state: "working" };
  };
}

export function startAppBridge(add: AddTile): void {
  (window as unknown as Record<string, unknown>)[NAME] = createAskTile(add);
}

export function stopAppBridge(): void {
  delete (window as unknown as Record<string, unknown>)[NAME];
}
