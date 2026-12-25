# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""The pictures kept between slices, and the game count next to the tile count."""

import asyncio
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_save_icon import main, plugin  # noqa: E402

BIG = b"\x89PNG" + b"x" * (main.ARTWORK_CHUNK_CHARS)      # needs two slices


def fetch(instance, url, offset=0):
    return asyncio.run(instance.fetch_artwork(url, offset))


def counting(calls):
    def get(url, headers):
        calls.append(url)
        return "image/png", BIG
    return mock.patch.object(main.Plugin, "_fetch_image", staticmethod(get))


def test_three_pictures_at_once_all_keep_their_rest(tmp_path):
    instance, calls = plugin(tmp_path), []
    urls = [f"https://cdn.example/{n}.png" for n in range(3)]
    with counting(calls):
        first = [fetch(instance, url) for url in urls]
        rest = [fetch(instance, url, main.ARTWORK_CHUNK_CHARS) for url in urls]
    assert all(part["ok"] for part in rest)
    assert all(len(a["base64"]) + len(b["base64"]) == a["total"]
               for a, b in zip(first, rest))
    assert calls == urls


def test_same_picture_for_a_second_service_is_not_fetched_again(tmp_path):
    instance, calls = plugin(tmp_path), []
    with counting(calls):
        fetch(instance, "https://cdn.example/a.png")
        fetch(instance, "https://cdn.example/a.png")
    assert len(calls) == 1


def test_our_own_gateway_is_always_asked_again(tmp_path):
    instance, calls = plugin(tmp_path), []
    with counting(calls), mock.patch.object(
            main.Plugin, "_gateway", lambda self: "https://gw.example"):
        fetch(instance, "https://gw.example/art/a.png")
        fetch(instance, "https://gw.example/art/a.png")
    assert len(calls) == 2


def test_the_oldest_goes_when_there_are_too_many(tmp_path):
    instance = plugin(tmp_path)
    for n in range(main.ARTWORK_HELD_MAX + 3):
        instance._hold_artwork(str(n), "x", "png")
    assert len(instance._artwork_held) == main.ARTWORK_HELD_MAX
    assert instance._held_artwork("0") is None
    assert instance._held_artwork(str(main.ARTWORK_HELD_MAX + 2))


def test_or_when_they_are_too_big_together(tmp_path):
    instance = plugin(tmp_path)
    with mock.patch.object(main, "ARTWORK_HELD_CHARS", 10):
        for name in "abc":
            instance._hold_artwork(name, "x" * 4, "png")
    assert list(instance._artwork_held) == ["b", "c"]


def test_a_game_on_three_services_is_one_game(tmp_path):
    instance = plugin(tmp_path)
    instance._synced = {
        "1:boosteroid": {"provider": "boosteroid"},
        "1:geforce_now": {"provider": "geforce_now"},
        "1": {"provider": "amazon_luna"},
        "2:geforce_now": {"provider": "geforce_now"},
        "3:shelfcloud": {"provider": "shelfcloud"},
    }
    assert instance._game_count() == 2
