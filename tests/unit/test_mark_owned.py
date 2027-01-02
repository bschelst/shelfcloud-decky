# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Mark as owned on GeForce NOW, and never for a game that somebody does not have."""

import io
import json

import pytest

from test_luna_autoplay import launcher

URL = "https://play.geforcenow.com/games?game-id=1"
STEAM = [{"provider": "geforce_now", "storefront": "steam"}]
EPIC = [{"provider": "geforce_now", "storefront": "epic"}]


@pytest.mark.parametrize("game,theirs", [
    ({"steam_app_id": "10", "providers": STEAM}, True),
    ({"steam_app_id": 10, "providers": STEAM}, True),
    ({"steam_app_id": "11", "providers": STEAM}, False),
    ({"steam_app_id": "11", "is_free": True, "providers": STEAM}, True),
    ({"is_free": True, "providers": EPIC}, False),
    ({"steam_app_id": "10", "chosen_storefront": "epic", "providers": STEAM}, False),
    ({"providers": STEAM}, False),
    ({"steam_app_id": "10", "providers": None}, False),
    ({}, False),
])
def test_only_their_own_games(game, theirs):
    assert launcher.mark_owned.is_theirs(game, ["10"], "geforce_now") is theirs


def test_the_gateway_tells_what_they_have(monkeypatch, tmp_path):
    settings = tmp_path / "settings.json"
    settings.write_text('{"api_token": "t"}')
    monkeypatch.setattr(launcher, "SETTINGS_FILE", str(settings))
    game = {"id": 7, "steam_app_id": "10", "providers": STEAM}
    answers = {"/api/me/library?shelf=all": {"games": [{"game_id": 3, "missing": True}, game]},
               "/api/me/steam-library": {"owned": ["10"]}}
    monkeypatch.setattr(launcher, "_ask_gateway", lambda path, token, data=None: answers[path])
    assert launcher.game_is_theirs("7", "geforce_now") is True
    assert launcher.game_is_theirs("8", "geforce_now") is False
    answers["/api/me/steam-library"] = None
    assert launcher.game_is_theirs("7", "geforce_now") is False
    settings.write_text("{}")
    assert launcher.game_is_theirs("7", "geforce_now") is False


def run(monkeypatch, pages, theirs=True, provider="geforce_now", elsewhere=False):
    """Every press goes to the next page. A page is (their button, is Play there)."""
    clock, pressed, asked = [0.0], [], []

    def evaluate(_ws, script, **_options):
        mark, play = pages[min(len(pressed), len(pages) - 1)]
        if script == "location.href":
            return URL + ("&other" if pressed and elsewhere else "")
        if script == launcher.mark_owned.script():
            return mark if mark in ("busy", "not-found") else json.dumps(
                {"step": mark, "x": mark, "y": 0})
        if script == launcher.LIST_CANDIDATES_JS:
            return []
        if "ROUNDS" in script and play:
            return json.dumps({"clicked": "play", "x": "play", "y": 0})
        return "not-found" if "const" in script and script != launcher.IS_STREAMING_JS else False

    def is_theirs(game_id, _provider):
        asked.append(game_id)
        return theirs

    monkeypatch.setattr(launcher.cdp, "wait_for_page",
                        lambda *a, **k: {"webSocketDebuggerUrl": "ws://x"})
    monkeypatch.setattr(launcher.cdp, "evaluate", evaluate)
    monkeypatch.setattr(launcher.cdp, "dispatch_click", lambda _ws, x, _y: pressed.append(x))
    monkeypatch.setattr(launcher, "game_is_theirs", is_theirs)
    monkeypatch.setattr(launcher, "_click_fullscreen_if_needed", lambda *a: None)
    monkeypatch.setattr(launcher, "_in_background", lambda *a: None)
    monkeypatch.setattr(launcher.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(launcher.time, "sleep",
                        lambda s: clock.__setitem__(0, clock[0] + s))
    launcher.try_autoplay(URL, provider, "7")
    return pressed, asked


def test_all_the_windows_and_then_play(monkeypatch):
    pages = [("open", False), ("store", False), ("skip", False), ("confirm", False),
             ("done", True), ("not-found", True)]
    assert run(monkeypatch, pages) == (
        ["open", "store", "skip", "confirm", "done", "play"], ["7"])


def test_a_game_they_do_not_have_is_left_alone(monkeypatch):
    assert run(monkeypatch, [("open", False)], theirs=False) == ([], ["7"])


def test_an_other_game_needs_its_own_answer(monkeypatch):
    assert run(monkeypatch, [("open", False)], elsewhere=True) == (["open"], ["7"])


def test_play_under_their_window_is_not_pressed(monkeypatch):
    assert run(monkeypatch, [("open", False), ("busy", True)]) == (["open"], ["7"])


def test_a_window_we_did_not_open_is_of_the_person(monkeypatch):
    assert run(monkeypatch, [("confirm", True)]) == ([], [])


def test_nobody_is_asked_when_play_is_there(monkeypatch):
    assert run(monkeypatch, [("open", True)]) == (["play"], [])


def test_a_button_that_does_not_listen(monkeypatch):
    assert run(monkeypatch, [("open", False)])[0] == ["open"] * 3


def test_other_services_do_not_look_for_it(monkeypatch):
    assert run(monkeypatch, [("open", False)], provider="xbox_cloud") == ([], [])


@pytest.mark.parametrize("answer", [None, 3, "", "not-found", "[]", '{"step": "open"}'])
def test_strange_answers(answer):
    assert launcher.mark_owned.Marker(lambda: True, print).read(answer) is None


@pytest.mark.parametrize("data,method", [(None, "GET"), (b"", "POST")])
def test_reading_is_a_get(monkeypatch, data, method):
    sent = []

    class Opener:
        def open(self, request, timeout):
            sent.append((request.get_method(), request.full_url, timeout))
            return io.BytesIO(b'{"owned": []}')

    monkeypatch.setattr(launcher.urllib.request, "build_opener", lambda *a: Opener())
    assert launcher._ask_gateway("/api/me/steam-library", "t", data) == {"owned": []}
    assert sent == [(method, launcher.GATEWAY + "/api/me/steam-library",
                     launcher.RESOLVE_TIMEOUT)]


def test_the_address_may_change_until_the_button_is_there():
    marker = launcher.mark_owned.Marker(lambda: True, lambda _text: None)
    marker.stay_on("a", False)
    marker.stay_on("b", True)
    assert marker.may_press("open")
    marker.stay_on("b", False)
    assert marker.may_press("store")
    marker.stay_on("c", True)
    assert not marker.may_press("open")
