# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Read Steam's shortcuts.vdf and find the tiles this plugin made.

Reading, not writing: Steam holds the file open and rewrites it wholesale, so
editing underneath a running client loses whatever it flushes next. Removing a
tile is SteamClient's job. Every Shelfcloud shortcut runs shelfcloud-launch.py
with `--game-id N` in its options, so the file itself says which game a tile is.

Binary VDF, enough of it for this:
    0x00 key \0   a nested map begins
    0x01 key \0 value \0   string
    0x02 key \0 <int32 little-endian>   number
    0x08   end of the current map
Keys are case-inconsistent across Steam versions ("AppName", "appname"), so
everything is matched case-insensitively.
"""

import os
import re
import struct
from typing import Dict, List, Optional, Set, Tuple

# Every shortcut this plugin creates runs the launcher with this flag.
_GAME_ID = re.compile(rb"--game-id\s+(\d+)")

# Tells two tiles for the same game apart. Optional: an older tile has no
# --provider and must still read as ours, not as an orphan. Accepts a bare
# token or a single/double-quoted value (the quoted branches also cover older
# tiles from when the writer's shlex quoting could truncate a key).
_PROVIDER = re.compile(rb"--provider\s+(?:'([^']*)'|\"([^\"]*)\"|(\S+))")

_APPID = re.compile(rb"\x02appid\x00(....)", re.IGNORECASE | re.DOTALL)
_OPTIONS = re.compile(rb"\x01LaunchOptions\x00([^\x00]*)\x00", re.IGNORECASE)
_NAME = re.compile(rb"\x01AppName\x00([^\x00]*)\x00", re.IGNORECASE)
_EXE = re.compile(rb"\x01Exe\x00([^\x00]*)\x00", re.IGNORECASE)

# The Shelfcloud desktop app puts this in the options of every tile it makes.
_APP_MARK = "--via app"
_FLATPAK_ID = re.compile(r"\brun\s+([A-Za-z0-9._-]+)\s+launch\b")
_FLATPAK_ROOTS = ("~/.local/share/flatpak/app", "/var/lib/flatpak/app")

# Entries are keyed by their index: 0x00 "0" 0x00, 0x00 "1" 0x00, and so on
_ENTRY = re.compile(rb"\x00(\d+)\x00")


def shortcuts_files(steam_root: Optional[str] = None) -> List[str]:
    """Every user's shortcuts.vdf on this machine.

    One per Steam account, and a Deck can have several. We read them all and let
    the app ids speak for themselves.
    """
    root = steam_root or os.path.expanduser("~/.steam/steam")
    userdata = os.path.join(root, "userdata")
    found = []
    try:
        for user in os.listdir(userdata):
            path = os.path.join(userdata, user, "config", "shortcuts.vdf")
            if os.path.isfile(path):
                found.append(path)
    except OSError:
        pass
    return found


def parse(blob: bytes) -> List[Dict]:
    """Every Shelfcloud shortcut here, as {app_id, game_id, provider, name}.

    Split on the index markers rather than parsed as a tree: the file's shape
    changes between Steam versions, and a loose scan that may miss one bad entry
    beats a strict parser that raises and reports nothing.
    """
    out: List[Dict] = []
    if not blob:
        return out

    marks = [m.start() for m in _ENTRY.finditer(blob)] + [len(blob)]
    for start, end in zip(marks, marks[1:]):
        chunk = blob[start:end]

        options = _OPTIONS.search(chunk)
        if not options:
            continue
        game = _GAME_ID.search(options.group(1))
        if not game:
            continue        # somebody elses shortcut

        appid = _APPID.search(chunk)
        if not appid:
            continue
        # unsigned 32-bit id
        (app_id,) = struct.unpack("<I", appid.group(1))

        name = _NAME.search(chunk)
        exe = _EXE.search(chunk)
        provider = _PROVIDER.search(options.group(1))
        provider_value = next(
            (g for g in provider.groups() if g is not None), b"") if provider else b""
        out.append({
            "app_id": app_id,
            "game_id": int(game.group(1)),
            "provider": provider_value.decode("utf-8", "replace"),
            "name": name.group(1).decode("utf-8", "replace") if name else "",
            # what Steam really runs, to see a tile that drifted from our record
            "exe": exe.group(1).decode("utf-8", "replace") if exe else "",
            "options": options.group(1).decode("utf-8", "replace"),
        })
    return out


def shelfcloud_shortcuts(steam_root: Optional[str] = None) -> List[Dict]:
    """Every Shelfcloud tile Steam currently has, across all accounts."""
    found: List[Dict] = []
    for path in shortcuts_files(steam_root):
        try:
            with open(path, "rb") as handle:
                found.extend(parse(handle.read()))
        except OSError:
            continue
    return found


def _app_installed(tile: Dict) -> bool:
    """Can the desktop app behind this tile still start?"""
    exe = str(tile.get("exe", "")).strip('"')
    if os.path.basename(exe) != "flatpak":
        return os.path.isfile(exe)
    found = _FLATPAK_ID.search(str(tile.get("options", "")))
    # "current" is a link to the installed version, without it nothing runs
    return bool(found) and any(
        os.path.isdir(os.path.join(os.path.expanduser(root), found.group(1), "current"))
        for root in _FLATPAK_ROOTS)


def belongs_to_app(tile: Dict) -> bool:
    """A tile of the Shelfcloud desktop app, that is not ours to touch.

    Only as long as that app is installed. After that its tiles are dead, and
    taking them over keeps the playtime.
    """
    return _APP_MARK in str(tile.get("options", "")) and _app_installed(tile)


def app_routes(tracked_ids: Set[int], steam_root: Optional[str] = None) -> Set[Tuple[int, str]]:
    """(game id, service) of what the desktop app has in Steam already.

    Only for the account in use, that is the file written last. An other account
    its tiles are no reason to skip a game here. A tile we track is ours, also
    when Steam still has the old options of the app on it.
    """
    try:
        newest = max(shortcuts_files(steam_root), key=os.path.getmtime, default=None)
        if newest is None:
            return set()
        with open(newest, "rb") as handle:
            tiles = parse(handle.read())
    except OSError:
        return set()
    return {(t["game_id"], t["provider"]) for t in tiles
            if t["app_id"] not in tracked_ids and belongs_to_app(t)}


def duplicates(shortcuts: List[Dict]) -> Dict[int, List[int]]:
    """game_id -> its app ids, for games with more than one tile.

    Order is Steam's storage order, so keeping "the first" keeps the oldest, the
    one more likely to hold playtime and a controller layout.
    """
    by_game: Dict[int, List[int]] = {}
    for entry in shortcuts:
        by_game.setdefault(entry["game_id"], []).append(entry["app_id"])
    return {game: ids for game, ids in by_game.items() if len(ids) > 1}
