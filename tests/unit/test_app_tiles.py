#!/usr/bin/env python3
# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Tiles of the Shelfcloud desktop app stay with that app.

Both put tiles in the same Steam library. The plugin took every tile with a
--game-id for its own, and removed the ones that were not on its list.
"""

import asyncio
import os
import struct
import sys
import types
from unittest import mock

import pytest

decky = types.ModuleType("decky")
decky.DECKY_PLUGIN_DIR = "/plugins/Shelfcloud"
decky.DECKY_PLUGIN_SETTINGS_DIR = "/settings/Shelfcloud"
decky.logger = mock.MagicMock()
decky.emit = mock.AsyncMock()
decky.DECKY_PLUGIN_VERSION = "0.0.0-test"
sys.modules.setdefault("decky", decky)

helpers = types.ModuleType("helpers")
helpers.get_ssl_context = lambda: None
sys.modules.setdefault("helpers", helpers)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "py_modules"))

import main  # noqa: E402
import shortcuts  # noqa: E402


def entry(index, app_id, exe, options):
    return (b"\x00" + str(index).encode() + b"\x00"
            + b"\x02appid\x00" + struct.pack("<I", app_id)
            + b"\x01AppName\x00Game\x00"
            + b"\x01Exe\x00" + exe.encode() + b"\x00"
            + b"\x01LaunchOptions\x00" + options.encode() + b"\x00" + b"\x08")


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A home folder of its own, so the real Steam here is never read."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(shortcuts, "_FLATPAK_ROOTS", ("~/flatpak",))
    return tmp_path


@pytest.fixture
def app(home):
    path = home / "Shelfcloud App.AppImage"
    path.write_text("")
    return str(path)


def steam(home, tiles, user="1", age=0):
    folder = home / ".steam/steam/userdata" / user / "config"
    folder.mkdir(parents=True)
    path = folder / "shortcuts.vdf"
    path.write_bytes(b"\x00shortcuts\x00"
                     + b"".join(entry(i, *tile) for i, tile in enumerate(tiles))
                     + b"\x08\x08")
    when = 1_700_000_000 - age
    os.utime(path, (when, when))


def by_app(game, provider="boosteroid"):
    service = f" --provider {provider}" if provider else ""
    return f"launch --game-id {game} --via app{service}"


def game(game_id, provider="boosteroid"):
    return {"game_id": game_id, "provider": provider}


def left(plugin, games):
    kept = asyncio.run(plugin._without_app_games(games))
    return [(g["game_id"], g["provider"]) for g in kept]


def stray_keys(plugin):
    return [row["key"] for row in asyncio.run(plugin.stray_shortcuts())["shortcuts"]]


def test_a_tile_of_the_app_is_not_adopted_and_gets_no_double(home, app):
    steam(home, [(11, f'"{app}"', by_app(1)), (12, "/usr/bin/python3", "x --game-id 2")])
    plugin = main.Plugin()
    assert stray_keys(plugin) == ["2"]
    assert left(plugin, [game(1), game(2)]) == [(2, "boosteroid")]


def test_the_same_game_on_an_other_service_is_still_added(home, app):
    steam(home, [(11, app, by_app(1))])
    assert left(main.Plugin(), [game(1), game(1, "luna")]) == [(1, "luna")]


def test_an_app_tile_without_a_service_counts_for_all_of_them(home, app):
    steam(home, [(11, app, by_app(1, None))])
    assert left(main.Plugin(), [game(1), game(1, "luna")]) == []


def test_after_the_app_is_gone_its_tiles_are_taken_over(home):
    steam(home, [(11, str(home / "gone.AppImage"), by_app(1))])
    plugin = main.Plugin()
    assert stray_keys(plugin) == ["1:boosteroid"]
    assert left(plugin, [game(1)]) == [(1, "boosteroid")]


def test_a_flatpak_counts_only_while_it_is_installed(home):
    steam(home, [(11, "/usr/bin/flatpak", "run cc.shelfcloud.App " + by_app(1))])
    plugin = main.Plugin()
    assert stray_keys(plugin) == ["1:boosteroid"]
    (home / "flatpak/cc.shelfcloud.App/current").mkdir(parents=True)
    assert stray_keys(plugin) == []


@pytest.mark.parametrize("key", ["1:boosteroid", "1"])
def test_a_tile_we_took_over_before_stays_ours(home, app, key):
    # dropping it from the list would make sync remove the tile
    steam(home, [(11, app, by_app(1))])
    plugin = main.Plugin()
    plugin._synced = {key: {"app_id": 11}}
    assert stray_keys(plugin) == ["1:boosteroid"]
    assert left(plugin, [game(1)]) == [(1, "boosteroid")]


def test_our_own_tile_stays_when_the_app_has_one_too(home, app):
    steam(home, [(11, app, by_app(1)), (12, "/usr/bin/python3", "x --game-id 1 "
                                        "--provider boosteroid")])
    plugin = main.Plugin()
    plugin._synced = {"1:boosteroid": {"app_id": 12}}
    [row] = asyncio.run(plugin.stray_shortcuts())["shortcuts"]
    assert row["app_ids"] == [12]                       # so the app its tile is no twin
    assert left(plugin, [game(1)]) == [(1, "boosteroid")]


def test_a_lost_state_file_does_not_claim_the_tiles_of_the_app(home, app):
    steam(home, [(11, app, by_app(1)), (12, "/usr/bin/python3", "x --game-id 2 "
                                        "--provider luna")])
    assert main.Plugin._recover_from_steam() == {
        "2:luna": {"app_id": 12, "provider": "luna"}}


def test_an_other_steam_account_does_not_hold_a_game_back(home, app):
    steam(home, [(11, app, by_app(1))], user="1", age=100)
    steam(home, [(12, app, by_app(2))], user="2")
    assert left(main.Plugin(), [game(1), game(2)]) == [(1, "boosteroid")]


def test_without_steam_nothing_is_left_out(home):
    assert left(main.Plugin(), [game(1)]) == [(1, "boosteroid")]
