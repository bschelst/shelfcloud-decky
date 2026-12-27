# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Pick the store when a game is on one service twice.

Deep Rock Galactic is on Boosteroid as the Steam and as the Xbox version, each with
its own address. The wrong one asks for a game you do not have.
"""

import asyncio
from unittest import mock

from test_badge_settings import main

KEY = "3:boosteroid"


def _row(store, url, provider="boosteroid"):
    return {"provider": provider, "storefront": store, "launch_url": url}


XBOX = _row("xbox", "https://cloud.boosteroid.com/application/1662")
STEAM = _row("steam", "https://cloud.boosteroid.com/application/863")
COPIES = [{"store": "xbox", "url": XBOX["launch_url"]},
          {"store": "steam", "url": STEAM["launch_url"]}]


def _plugin(entry=None):
    plugin = main.Plugin.__new__(main.Plugin)
    plugin._synced = {KEY: {"app_id": 7, "provider": "boosteroid",
                            "url": XBOX["launch_url"], **(entry or {})}}
    plugin._save_state = mock.AsyncMock()
    plugin._request = mock.Mock(return_value={"ok": True})
    return plugin


def test_only_versions_with_their_own_address_count():
    assert main._copies_of([XBOX, STEAM], "boosteroid") == COPIES
    assert main._copies_of([XBOX], "boosteroid") == []
    # GeForce NOW, one address for all the stores
    same = [_row("steam", "https://play.geforcenow.com/1", "geforce_now"),
            _row("xbox", "https://play.geforcenow.com/1", "geforce_now")]
    assert main._copies_of(same, "geforce_now") == []
    assert main._copies_of([XBOX, _row("a b", "https://x"), _row(5, "https://y")],
                           "boosteroid") == []


def test_the_versions_are_kept_and_not_sent_with_the_tiles():
    plugin = _plugin()
    desired = [{"key": KEY, "copies": COPIES}]
    asyncio.run(plugin._keep_copies(desired))
    assert desired == [{"key": KEY}]
    assert plugin._synced[KEY]["copies"] == COPIES
    assert asyncio.run(plugin.tracked_providers())["stores"] == {"7": ["xbox", "steam"]}
    # nothing new, so nothing to write
    plugin._save_state.reset_mock()
    asyncio.run(plugin._keep_copies([{"key": KEY, "copies": COPIES}]))
    plugin._save_state.assert_not_awaited()


def test_a_new_tile_gets_the_versions_too():
    plugin = _plugin()
    plugin._synced = {}
    asyncio.run(plugin._keep_copies([{"key": KEY, "copies": COPIES}]))
    asyncio.run(plugin.record_shortcut(KEY, 7, "Deep Rock Galactic", "x",
                                       provider="boosteroid", url=XBOX["launch_url"]))
    assert plugin._synced[KEY]["copies"] == COPIES


def test_a_choice_goes_to_the_gateway_and_in_the_fallback():
    plugin = _plugin({"copies": COPIES})
    assert asyncio.run(plugin.choose_store(7, "steam")) == {"ok": True}
    plugin._request.assert_called_once_with(
        "/api/me/library/route", "POST",
        {"game_id": 3, "provider": "boosteroid", "storefront": "steam"})
    assert plugin._synced[KEY]["url"] == STEAM["launch_url"]
    assert asyncio.run(plugin.tracked_providers())["stores"] == {"7": ["steam", "xbox"]}


def test_a_wrong_choice_is_refused():
    for app_id, store in [(8, "steam"), (7, "epic"), (7, None), (None, "steam"), ("x", "steam")]:
        plugin = _plugin({"copies": COPIES})
        assert asyncio.run(plugin.choose_store(app_id, store))["ok"] is False
        plugin._request.assert_not_called()


def test_nothing_changes_when_the_gateway_says_no():
    plugin = _plugin({"copies": COPIES})
    plugin._request.side_effect = OSError("offline")
    assert asyncio.run(plugin.choose_store(7, "steam"))["ok"] is False
    assert plugin._synced[KEY]["url"] == XBOX["launch_url"]


def test_a_broken_record_does_not_raise():
    for bad in ["x", {"a": 1}, [None, 5, {"store": 3}], None]:
        out = asyncio.run(_plugin({"copies": bad}).tracked_providers())
        assert out["stores"] == {}
