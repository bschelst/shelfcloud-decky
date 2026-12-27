// Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
//
// What the library badge needs to know, fetched once and shared. The badge
// mounts every time a game page opens, which on a Deck is constantly, so
// fetching per mount would put two RPCs behind every A press. Both answers live
// at module scope with a short life, and callers arriving together share one
// request. Neither changes except on a sync or a setting change.

import { useEffect, useState } from "react";

import { clearPlayerCache, currentPlayers, getStatus, trackedProviders } from "./api";
import { askUntilAnswered } from "./askUntilAnswered";
import { cachedPlayers, clearPlayers, rememberPlayers } from "./playersStore";
import { cloudOptionsFor, otherServicesFor, withStores, type CloudOption } from "./cloudOptions";

/** Waits before asking the player count again, while the page stays open. */
const PLAYERS_RETRY_WAITS = [3_000, 10_000, 30_000] as const;

/** How long an answer may be reused. Long enough that paging a library costs
 *  one request, short enough that a sync finishing elsewhere shows up. */
const CACHE_MS = 30_000;

interface Cached<T> {
  at: number;
  value: T;
  inFlight: Promise<T> | null;
}

function emptyCache<T>(value: T): Cached<T> {
  return { at: 0, value, inFlight: null };
}

let providers = emptyCache<Record<string, string>>({});
/** app id -> the game's id on STEAM, for tiles whose game is on Steam. */
let steamIds = emptyCache<Record<string, string>>({});
/** app id -> catalog game id, the same for one game on every service. */
let gameIds = emptyCache<Record<string, string>>({});

/** app id -> the stores to choose from, for a game that is on a service twice. */
let stores = emptyCache<Record<string, string[]>>({});

type TrackedAnswer = Awaited<ReturnType<typeof trackedProviders>>;
let trackedInFlight: Promise<TrackedAnswer> | null = null;

/** One tracked_providers call shared by the maps that come out of it.
 *  They refresh together, and four identical RPCs for one answer is silly. */
function trackedOnce(): Promise<TrackedAnswer> {
  if (!trackedInFlight) {
    trackedInFlight = trackedProviders().finally(() => { trackedInFlight = null; });
  }
  return trackedInFlight;
}
interface BadgeSettings {
  enabled: boolean; onCards: boolean; position: string;
  players: boolean; playersPosition: string;
  /** our services in the dropdown beside Play on a Steam game */
  playMenu: boolean;
}

let badge = emptyCache<BadgeSettings>({ enabled: true, onCards: true, position: "bl",
     players: false, playersPosition: "tr", playMenu: true });

/** The status answer as the badges want it. One place, it was copied twice. */
async function fetchBadgeSettings(): Promise<BadgeSettings> {
  const status = await getStatus();
  return {
    enabled: status?.badge_enabled !== false,
    onCards: status?.badge_on_cards !== false,
    position: status?.badge_position ?? "bl",
    // off by default. it asks Steam a question on every page open.
    players: status?.players_enabled === true,
    // top right by default, so it does not land on the provider badge,
    // which defaults to bottom left.
    playersPosition: status?.players_position ?? "tr",
    // on unless switched off, same as the backend
    playMenu: status?.play_menu_enabled !== false,
  };
}

/** Throw both answers away so the next badge asks again. Called when a sync
 *  finishes: tiles were made or removed, so the app-id map is stale. */
export function invalidateBadgeData(): void {
  providers = emptyCache(providers.value);
  steamIds = emptyCache(steamIds.value);
  gameIds = emptyCache(gameIds.value);
  stores = emptyCache(stores.value);
  badge = emptyCache(badge.value);
}

/** The Clear cache button: stored player counts, the in-memory answers and the
 *  backend's count cache all go, so the next page asks everything fresh. True
 *  only when all three worked. */
export async function clearAllBadgeCaches(): Promise<boolean> {
  const stored = clearPlayers();
  invalidateBadgeData();
  const backend = await clearPlayerCache().then((r) => r?.ok === true).catch(() => false);
  return stored && backend;
}

/** The last answers, without waiting. For the focused-card badge in a mutation
 *  observer, which must draw right away — an await would draw a frame late.
 *  Starts as "nothing is ours", so a card before the first fetch gets no badge. */
export function badgeDataNow(): {
  providers: Record<string, string>; enabled: boolean; position: string;
} {
  return {
    providers: providers.value,
    // The card badge has its own switch. Turning the game-page one off should
    // not take this with it, they are two places and someone may want just one.
    enabled: badge.value.onCards,
    position: badge.value.position,
  };
}

/** Our cloud tiles for a Steam game, from what is cached right now. For the
 *  Play dropdown, wich has to draw at once. Empty until the first fetch is in,
 *  so call refreshBadgeData() early enough that it is there. Empty as well
 *  when the user switched the menu entries off. */
export function cloudOptionsNow(steamAppId: string | number): CloudOption[] {
  if (!badge.value.playMenu) return [];
  return cloudOptionsFor(steamAppId, steamIds.value, providers.value);
}

/** The service a tile is on, from the cache. Undefined for anything that is
 *  not one of our tiles, a Steam game for example. */
export function providerNow(appId: string | number): string | undefined {
  return providers.value[String(appId)];
}

/** What to offer on a game page, from the cache. One of our tiles gets the
 *  same game on your other services, a Steam game gets the services that have
 *  it. Empty when switched off or nothing fits. */
export function playOptionsNow(appId: string | number): CloudOption[] {
  if (!badge.value.playMenu) return [];
  const key = String(appId);
  const options = providers.value[key]
    ? otherServicesFor(key, gameIds.value, providers.value)
    : cloudOptionsFor(key, steamIds.value, providers.value);
  return withStores(options, stores.value);
}

/** The tile it self, one line per version. Empty when it is not one of ours. */
export function ownOptionsNow(appId: string | number): CloudOption[] {
  const provider = providerNow(appId);
  if (!badge.value.playMenu || !provider) return [];
  return withStores([{ appId: String(appId), provider }], stores.value);
}

/** Fetch both answers if they are stale, for a caller that cannot await. */
export function refreshBadgeData(): void {
  void read(providers, async () => {
    const result = await trackedOnce();
    return result?.ok && result.providers ? result.providers : {};
  });
  void read(steamIds, async () => {
    const result = await trackedOnce();
    return result?.ok && result.steam_ids ? result.steam_ids : {};
  });
  void read(gameIds, async () => {
    const result = await trackedOnce();
    return result?.ok && result.game_ids ? result.game_ids : {};
  });
  void read(stores, async () => {
    const result = await trackedOnce();
    return result?.ok && result.stores ? result.stores : {};
  });
  void read(badge, fetchBadgeSettings);
}

async function read<T>(cache: Cached<T>, fetcher: () => Promise<T>): Promise<T> {
  const now = Date.now();
  if (cache.at && now - cache.at < CACHE_MS) return cache.value;
  // one request for all the callers that arrive while it is open. without this,
  // opening a page mid-sync could start serveral at once.
  if (!cache.inFlight) {
    cache.inFlight = fetcher()
      .then((value) => {
        cache.value = value;
        cache.at = Date.now();
        return value;
      })
      .catch(() => cache.value)        // keep the last good answer
      .finally(() => { cache.inFlight = null; });
  }
  return cache.inFlight;
}

/** Which service a tile launches, or undefined when it is not one of ours.
 *  Undefined is the normal answer, most games are not cloud tiles. */
export function useProviderForApp(appId: string | undefined): string | undefined {
  const [provider, setProvider] = useState<string | undefined>(
    appId ? providers.value[appId] : undefined);

  useEffect(() => {
    let cancelled = false;
    if (!appId) { setProvider(undefined); return undefined; }

    void read(providers, async () => {
      const result = await trackedOnce();
      return result?.ok && result.providers ? result.providers : {};
    }).then((map) => {
      if (!cancelled) setProvider(map[appId]);
    });

    return () => { cancelled = true; };
  }, [appId]);

  return provider;
}

/** Whether to show the badge, and where. */
export function useBadgeSettings(): BadgeSettings & {
  /** False until the real instellingen are read. A badge drawn on the guessed
   *  defaults shows up then vanishes, so nothing draws until this is true. */
  loaded: boolean;
} {
  const [value, setValue] = useState(badge.value);
  // `at` is 0 until a fetch has landed. module scope, so a second page open in
  // the same session already knows and does not flash.
  const [loaded, setLoaded] = useState(badge.at !== 0);

  useEffect(() => {
    let cancelled = false;
    void read(badge, fetchBadgeSettings).then((next) => {
      if (cancelled) return;
      setValue(next);
      setLoaded(true);
    });
    return () => { cancelled = true; };
  }, []);

  return { ...value, loaded };
}


/** How many people play this tile's game on Steam, if anyone can say. Undefined
 *  covers three kinds of "no": not ours, not on Steam, or Steam had no answer —
 *  none is a zero. The last count is kept in localStorage (playersStore), so
 *  the page has a number on its first frame and the fresh one replaces it. */
export function usePlayersForApp(appId: string | undefined): number | undefined {
  const [players, setPlayers] = useState<number | undefined>(
    () => (appId ? cachedPlayers(appId) : undefined));

  useEffect(() => {
    let cancelled = false;
    setPlayers(appId ? cachedPlayers(appId) : undefined);
    if (!appId) return;

    // one try is not enough: a slow moment (a sync running, the Deck just
    // awake) used to leave a dash until the page was opened again
    const ask = async (): Promise<{ n: number; stale: boolean } | undefined> => {
      const map = await read(steamIds, async () => {
        const result = await trackedOnce();
        return result?.ok && result.steam_ids ? result.steam_ids : {};
      });
      const steamId = map[appId];
      if (!steamId) return undefined;
      const answer = await currentPlayers(steamId);
      if (!answer?.ok || typeof answer.players !== "number") return undefined;
      return { n: answer.players, stale: answer.stale === true };
    };
    void askUntilAnswered(ask, PLAYERS_RETRY_WAITS, () => cancelled).then((count) => {
      if (count === undefined) return;
      // a stale one is the backend's fallback, storing it with todays time
      // would keep an old number alive for ever. shown yes, stored no.
      // stored also when the page closed meanwhile, it is still a good count
      if (!count.stale) rememberPlayers(appId, count.n);
      if (!cancelled) setPlayers(count.n);
    });
    return () => { cancelled = true; };
  }, [appId]);

  return players;
}
