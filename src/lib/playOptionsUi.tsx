// Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
//
// The "play it on an other service" entries, shared by the two places that show
// them: Steam's own Play dropdown (patchPlayMenu) and our button beside Play
// (patchPlayBar). Same look and same launch in both.

import { MenuItem } from "@decky/ui";
import { toaster } from "@decky/api";
import type { ReactElement } from "react";
import { FaCheck } from "react-icons/fa";

import { LogoMono } from "../components/Logo";
import { chooseStore } from "./api";
import { invalidateBadgeData, refreshBadgeData } from "./badgeData";
import type { CloudOption } from "./cloudOptions";
import { providerInfo } from "./theme";
import { storeLabel } from "./types";

/** ELaunchSource._2ftLibraryDetails, launched from a game's details page. The
 *  enum is only a type in @decky/ui, there is no runtime value to import. */
const LAUNCH_FROM_DETAILS = 100;

/** Start a tile like the Play button on its own page would. */
export function launchTile(appId: string): void {
  const id = Number(appId);
  const overview = Number.isSafeInteger(id) ? window.appStore?.GetAppOverviewByAppID(id) : null;
  if (!overview?.gameid) {
    // tile gone since the last sync, nothing to start
    toaster.toast({ title: "Shelfcloud", body: "That cloud tile is not in the library anymore. Sync again." });
    return;
  }
  SteamClient.Apps.RunGame(overview.gameid, "", -1, LAUNCH_FROM_DETAILS);
}

/** Start this version. The launcher asks the website what to open, so an other
 *  store has to be saved there before the tile starts. */
async function play(option: CloudOption): Promise<void> {
  if (option.pick && option.store) {
    const saved = await chooseStore(Number(option.appId), option.store).catch(() => null);
    if (!saved?.ok) {
      // starting now would open the wrong version
      toaster.toast({ title: "Shelfcloud", body: "Could not switch to that version. Try again." });
      return;
    }
    invalidateBadgeData();
    refreshBadgeData();
  }
  launchTile(option.appId);
}

/** "Boosteroid (Shelfcloud)", with the store when there is more than one. */
function optionLabel(option: CloudOption): string {
  const store = option.store ? ` · ${storeLabel(option.store)}` : "";
  return `${providerInfo(option.provider).label}${store} (Shelfcloud)`;
}

/** The service this tile is on, first in the menu. What it opens has a check, like
 *  Steam marks "This Steam Deck", an other version of it is a normal line. */
export function currentMenuItems(options: CloudOption[]): ReactElement[] {
  return options.flatMap((option) => (option.pick ? cloudMenuItems([option]) : [currentItem(option)]));
}

function currentItem(option: CloudOption): ReactElement {
  return (
    <MenuItem key={`shelfcloud-current-${option.appId}`} onSelected={() => void play(option)}>
      <span style={{ display: "inline-flex", alignItems: "center", gap: "0.5em" }}>
        {/* Steam's blue check, same column as the logo on the other lines */}
        <FaCheck style={{ width: "1em", height: "1em", color: "#1a9fff", flex: "none" }} />
        {optionLabel(option)}
      </span>
    </MenuItem>
  );
}

/** One menu line per option: the logo, then "Boosteroid (Shelfcloud)". */
export function cloudMenuItems(options: CloudOption[]): ReactElement[] {
  return options.map((option) => (
    <MenuItem key={`shelfcloud-${option.appId}-${option.store ?? ""}`} onSelected={() => void play(option)}>
      {/* mono logo takes the text colour, so it turns with the focus like Steam's own text */}
      <span style={{ display: "inline-flex", alignItems: "center", gap: "0.5em" }}>
        <LogoMono />
        {optionLabel(option)}
      </span>
    </MenuItem>
  ));
}
