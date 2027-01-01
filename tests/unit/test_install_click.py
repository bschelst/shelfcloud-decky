# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Install on GeForce NOW. The button beside it costs money, so this is strict."""

import json
import shutil
import subprocess

import pytest

from test_luna_autoplay import launcher

URL = "https://play.geforcenow.com/games?game-id=1"


def click(*labels, disabled=False, covered=False):
    """Run the real script on a page with these buttons."""
    if not shutil.which("node"):
        pytest.skip("node not available")
    script = launcher.CLICK_INSTALL_JS % {
        "words": json.dumps(launcher.INSTALL_WORDS),
        "deny_phrases": json.dumps(launcher.DENY_PHRASES)}
    code = """
      const pressed = [];
      const els = %s.map((t, i) => ({
        innerText: t, disabled: %s, getAttribute: () => null,
        scrollIntoView: () => {}, click: () => pressed.push(t),
        contains(other) { return other === this; },
        getBoundingClientRect: () => ({x: i * 100, y: 0, width: 50, height: 20})}));
      const document = {
        querySelectorAll: () => els,
        elementFromPoint: (x) => %s ? null : els[Math.floor(x / 100)]};
      eval(%s);
      console.log(JSON.stringify(pressed));
    """ % (json.dumps(labels), json.dumps(disabled), json.dumps(covered),
           json.dumps(script))
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True,
                                     text=True, check=True).stdout)


# read from the log of a real Deck
def test_the_real_page():
    assert click("close", "sort", "filter_list", "INSTALL", "UPGRADE STORAGE",
                 "CHANGE", "READ MORE") == ["INSTALL"]


@pytest.mark.parametrize("label", [
    "UPGRADE STORAGE", "Upgrade storage to install", "Install more storage",
    "Uninstall", "Installed", "Install the app", "Install\n€ 2,99 a month", "",
])
def test_never_pressed(label):
    assert click(label) == []


def test_a_disabled_button_is_left_alone():
    assert click("Install", disabled=True) == []


def test_not_when_a_dialog_is_over_it():
    assert click("Install", covered=True) == []


def test_two_of_them_is_a_guess_so_no():
    assert click("Install", "Install") == []


@pytest.mark.parametrize("label", ["Add storage and play", "Play with more storage"])
def test_play_never_buys_storage(label):
    assert any(p in label.lower() for p in launcher.DENY_PHRASES)


STEAM_WATCHED = []


def run(monkeypatch, provider, answer, address=URL):
    """try_autoplay with a page that `answer(kind, looks)` speaks for."""
    clock, clicks, looks = [0.0], [], [0]
    steam = STEAM_WATCHED
    steam.clear()

    def evaluate(_ws, script, **_options):
        if script == "location.href":
            return address
        if script == launcher.IS_STREAMING_JS:
            looks[0] += 1
            kind = "streaming"
        elif script == launcher.provider_profile(provider)["signed_out"]:
            return False
        elif script == launcher.LIST_CANDIDATES_JS:
            return []
        else:
            kind = ("storage" if "const proceed" in script else
                    "install" if "const found" in script else "play")
        found = answer(kind, looks[0], clicks)
        if kind == "streaming":
            return bool(found)
        if found and kind in ("install", "storage"):
            clicks.append(looks[0])
        return json.dumps({"clicked": kind, "x": 1, "y": 2}) if found else "not-found"

    monkeypatch.setattr(launcher.cdp, "wait_for_page",
                        lambda *a, **k: {"webSocketDebuggerUrl": "ws://x"})
    monkeypatch.setattr(launcher.cdp, "evaluate", evaluate)
    monkeypatch.setattr(launcher.cdp, "dispatch_click",
                        lambda *a: clicks.append(looks[0]))
    monkeypatch.setattr(launcher, "_click_fullscreen_if_needed", lambda *a: None)
    monkeypatch.setattr(launcher, "_press_install_in_steam", steam.append)
    monkeypatch.setattr(launcher, "_in_background", lambda work, *args: work(*args))
    monkeypatch.setattr(launcher.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(launcher.time, "sleep",
                        lambda s: clock.__setitem__(0, clock[0] + s))
    launcher.try_autoplay(URL, provider)
    return clicks


def test_install_once_and_then_play(monkeypatch):
    clicks = run(monkeypatch, "geforce_now", lambda kind, looks, clicks:
                 kind == "install" or (kind == "play" and looks > 10))
    assert clicks == [6, 11]


@pytest.mark.parametrize("address", [
    "https://www.nvidia.com/shop?from=play.geforcenow.com", "about:blank", None,
    "https://play.geforcenow.com.evil.example/", "http://play.geforcenow.com/"])
def test_nothing_is_pressed_on_an_other_site(monkeypatch, address):
    yes = lambda kind, *_: kind != "streaming"  # noqa: E731
    assert run(monkeypatch, "geforce_now", yes, address) == []


@pytest.mark.parametrize("address,marker,same", [
    ("https://play.xbox.com/play", "www.xbox.com", True),
    ("https://luna.amazon.com.be/game/a", "luna.amazon.", True),
    ("https://luna.amazon.co.uk/game/a", "luna.amazon.", True),
    ("https://luna.amazon.de/game/a", "luna.amazon.", True),
    ("https://luna.amazon.evil.com/", "luna.amazon.", False),
    ("https://luna.amazon.abc.de/", "luna.amazon.", False),
    ("https://luna.amazon.com.de/", "luna.amazon.", False),
    ("https://luna.amazon.xyz/", "luna.amazon.", False),
    ("https://notxbox.com/", "www.xbox.com", False),
    ("https://[bad", "www.xbox.com", False),
])
def test_the_same_site(address, marker, same):
    assert launcher.is_same_site(address, marker) is same


@pytest.mark.parametrize("answer,watched", [
    (lambda kind, looks, _: kind == "install" or (kind == "streaming" and looks > 9), True),
    (lambda kind, looks, _: kind == "install" or (kind == "play" and looks > 9), True),
    (lambda kind, *_: kind == "install", True),
    (lambda kind, *_: kind == "streaming", False),
    (lambda kind, *_: kind == "play", False),
])
def test_the_window_of_steam_only_after_our_own_install(monkeypatch, answer, watched):
    run(monkeypatch, "geforce_now", answer)
    assert STEAM_WATCHED == (["play.geforcenow.com"] if watched else [])


def test_install_is_never_pressed_twice(monkeypatch):
    assert run(monkeypatch, "geforce_now", lambda kind, *_: kind == "install") == [6]


def test_play_wins_when_it_comes_a_bit_later(monkeypatch):
    assert run(monkeypatch, "geforce_now", lambda kind, looks, _:
               kind == "install" or (kind == "play" and looks >= 5)) == [5]


@pytest.mark.parametrize("provider", ["boosteroid", "amazon_luna", "xbox_cloud"])
def test_other_services_never_install(monkeypatch, provider):
    assert run(monkeypatch, provider, lambda kind, *_: kind == "install") == []


WINDOW = """Select Cloud Storage
Try this Install to Play game with Single-Session Storage or upgrade to Persistent
Storage for the best experience.
Single-Session
100 GB
CONTINUE
Persistent
Up to 1 TB
UPGRADE
CANCEL"""


COLUMN = "Single-Session\n100 GB\nInstall every game session\nCONTINUE"


def choose(window, *labels, covered=False, column=COLUMN, radio=False):
    """Run the real script on a window with this text and these buttons."""
    if not shutil.which("node"):
        pytest.skip("node not available")
    script = launcher.CLICK_STORAGE_JS % {
        "words": json.dumps(launcher.STORAGE_WORDS),
        "deny_phrases": json.dumps(launcher.DENY_PHRASES)}
    code = """
      const pressed = [];
      const body = {innerText: %s};
      const box = {innerText: %s, parentElement: body,
                   querySelector: () => %s};
      const column = {innerText: %s, parentElement: box, querySelector: () => null};
      const els = %s.map((t, i) => ({
        innerText: t, disabled: false, getAttribute: () => null,
        parentElement: {innerText: t, parentElement: column},
        scrollIntoView: () => {}, click: () => pressed.push(t),
        contains(other) { return other === this; },
        getBoundingClientRect: () => ({x: i * 100, y: 0, width: 50, height: 20})}));
      const document = {
        body, querySelectorAll: () => els,
        elementFromPoint: (x) => %s ? null : els[Math.floor(x / 100)]};
      eval(%s);
      console.log(JSON.stringify(pressed));
    """ % (json.dumps(WINDOW), json.dumps(window), json.dumps(radio),
           json.dumps(column), json.dumps(labels),
           json.dumps(covered), json.dumps(script))
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True,
                                     text=True, check=True).stdout)


def test_the_window_about_storage():
    assert choose(WINDOW, "CONTINUE", "UPGRADE", "CANCEL") == ["CONTINUE"]


def test_the_window_in_an_other_language():
    window = "Cloudopslag kiezen\nEén sessie\n100 GB\nDOORGAAN\nBlijvend\nTot 1 TB\nUPGRADEN"
    column = "Eén sessie\n100 GB\nDOORGAAN"
    assert choose(window, "DOORGAAN", "UPGRADEN", column=column) == ["DOORGAAN"]


@pytest.mark.parametrize("column", [
    WINDOW, "200 GB\n€ 2,99 a month\nCONTINUE", "200 GB\n2.99 zł\nCONTINUE",
    "Persistent\n100 GB\nCONTINUE", "Persistent\nUp to 1 TB\nCONTINUE", "CONTINUE",
])
def test_continue_that_can_cost_money_is_not_ours(column):
    assert choose(WINDOW, "CONTINUE", column=column) == []


def test_not_when_there_is_something_to_choose_first():
    assert choose(WINDOW, "CONTINUE", radio=True) == []


@pytest.mark.parametrize("window", [
    "New terms of use\nCONTINUE", "Pay 9,99 a month\nCONTINUE",
    "Your storage of 100 GB is full\nCONTINUE", "Persistent storage\nCONTINUE",
])
def test_continue_on_an_other_window_is_not_ours(window):
    assert choose(window, "CONTINUE", column=window) == []


@pytest.mark.parametrize("labels", [
    ("UPGRADE",), ("Continue with upgrade",), ("Continue", "Continue"), ("CANCEL",)])
def test_never_the_storage_that_costs(labels):
    assert choose(WINDOW, *labels) == []


def test_not_when_something_is_over_the_window():
    assert choose(WINDOW, "CONTINUE", covered=True) == []


def test_storage_only_after_install_and_once(monkeypatch):
    assert run(monkeypatch, "geforce_now", lambda kind, *_: kind == "storage") == []
    clicks = run(monkeypatch, "geforce_now", lambda kind, looks, _:
                 kind in ("install", "storage") or (kind == "play" and looks > 12))
    assert clicks == [6, 7, 13]


def test_storage_after_play_too(monkeypatch):
    clicks = run(monkeypatch, "geforce_now", lambda kind, looks, clicks:
                 kind == "play" or (kind == "storage" and looks > 4))
    assert clicks == [1, 5]
    assert STEAM_WATCHED == ["play.geforcenow.com"]


def test_no_storage_after_play_when_the_stream_is_there(monkeypatch):
    clicks = run(monkeypatch, "geforce_now", lambda kind, looks, clicks:
                 kind == "play" or (looks > 2 and kind in ("streaming", "storage")))
    assert clicks == [1]
    assert STEAM_WATCHED == []


def test_other_services_have_no_storage(monkeypatch):
    assert run(monkeypatch, "boosteroid", lambda kind, *_:
               kind in ("play", "storage")) == [1]
