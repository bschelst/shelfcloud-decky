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


def run(monkeypatch, provider, answer):
    """try_autoplay with a page that `answer(kind, looks)` speaks for."""
    clock, clicks, looks = [0.0], [], [0]

    def evaluate(_ws, script, **_options):
        if script == launcher.IS_STREAMING_JS:
            looks[0] += 1
            kind = "streaming"
        elif script == launcher.provider_profile(provider)["signed_out"]:
            return False
        elif script == launcher.LIST_CANDIDATES_JS:
            return []
        else:
            kind = "install" if "const found" in script else "play"
        found = answer(kind, looks[0], clicks)
        if kind == "streaming":
            return bool(found)
        if found and kind == "install":
            clicks.append(looks[0])
        return json.dumps({"clicked": kind, "x": 1, "y": 2}) if found else "not-found"

    monkeypatch.setattr(launcher.cdp, "wait_for_page",
                        lambda *a, **k: {"webSocketDebuggerUrl": "ws://x"})
    monkeypatch.setattr(launcher.cdp, "evaluate", evaluate)
    monkeypatch.setattr(launcher.cdp, "dispatch_click",
                        lambda *a: clicks.append(looks[0]))
    monkeypatch.setattr(launcher, "_click_fullscreen_if_needed", lambda *a: None)
    monkeypatch.setattr(launcher.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(launcher.time, "sleep",
                        lambda s: clock.__setitem__(0, clock[0] + s))
    launcher.try_autoplay(URL, provider)
    return clicks


def test_install_once_and_then_play(monkeypatch):
    clicks = run(monkeypatch, "geforce_now", lambda kind, looks, clicks:
                 kind == "install" or (kind == "play" and looks > 10))
    assert clicks == [6, 11]


def test_install_is_never_pressed_twice(monkeypatch):
    assert run(monkeypatch, "geforce_now", lambda kind, *_: kind == "install") == [6]


def test_play_wins_when_it_comes_a_bit_later(monkeypatch):
    assert run(monkeypatch, "geforce_now", lambda kind, looks, _:
               kind == "install" or (kind == "play" and looks >= 5)) == [5]


@pytest.mark.parametrize("provider", ["boosteroid", "amazon_luna", "xbox_cloud"])
def test_other_services_never_install(monkeypatch, provider):
    assert run(monkeypatch, provider, lambda kind, *_: kind == "install") == []
