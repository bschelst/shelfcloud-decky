# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Install and Play in the window of Steam, which is only a picture."""

import json

import pytest

from test_luna_autoplay import launcher

steam = launcher.steam_window
PLACES = {"install": (805.0, 651.0), "steam": (975.0, 924.0), "play": (1462.0, 685.0)}
SITE = "https://play.geforcenow.com/games"


class Stream:
    """Like the real one: it does not see the mouse before the first press, that
    one puts it on its place, and after that the moves of ours do nothing."""

    def __init__(self, clock, kind="install", listens=True, download=600.0):
        self.clock, self.kind, self.listens = clock, kind, listens
        self.download, self.ready = download, None
        self.page = "shop"
        self.locked, self.drawn, self.pressed, self.beside, self.lost = False, None, [], 0, 0

    def shows(self):
        ready = self.ready is not None and self.clock[0] >= self.ready
        return "play" if self.kind == "steam" and self.page == "downloads" and ready else self.kind

    def run(self, script):
        if script == "location.href":
            return SITE
        if script == "document.exitPointerLock()":
            self.locked = False
            return None
        if self.lost:
            self.lost -= 1
            raise launcher.cdp.CDPError("connection closed")
        kind = self.shows()
        if kind is None:
            return "not-found"
        x, y = PLACES[kind]
        lit = kind != "steam" and self.locked and self.drawn == (x, y)
        return json.dumps({"kind": kind, "x": x, "y": y, "hover": lit, "locked": self.locked})

    def point(self, x, y):
        pass

    def click(self, x, y):
        if not self.locked:
            self.locked, self.drawn = self.listens, (x, y)
            return
        kind = self.shows()
        if self.drawn != PLACES.get(kind):
            self.beside += 1
            return
        self.pressed.append(kind)
        if kind == "install":
            self.kind, self.ready = "steam", self.clock[0] + self.download
        elif kind == "steam":
            self.page = "downloads"
        else:
            self.kind = None

    def close(self):
        pass


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(steam.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(steam.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    return now


def watch(monkeypatch, stream, find_page=lambda: "ws://x"):
    said = []
    monkeypatch.setattr(steam, "Page", lambda _url: stream)
    steam.watch(find_page, lambda at: at == SITE, said.append)
    return said


INSTALLED = "clicked:install, in the window of Steam, now the download"


@pytest.mark.parametrize("locked", [False, True])
@pytest.mark.parametrize("download", [0.0, 15.0, 3000.0])
def test_install_and_play_after_the_download(monkeypatch, clock, locked, download):
    stream = Stream(clock, download=download)
    stream.locked = locked
    assert watch(monkeypatch, stream) == [INSTALLED, "clicked:play, in the window of Steam"]
    assert stream.pressed[:2] == ["install", "steam"] and stream.pressed[-1] == "play"
    # the button to the downloads one time more at most
    assert stream.pressed.count("steam") <= 2 and stream.pressed.count("play") == 1
    assert stream.beside == 0


def test_a_lost_line_is_not_the_end(monkeypatch, clock):
    stream = Stream(clock)
    stream.lost = 2
    watch(monkeypatch, stream)
    assert stream.pressed[-1] == "play" and stream.beside == 0


def test_it_gives_up_when_the_stream_does_not_listen(monkeypatch, clock):
    assert watch(monkeypatch, Stream(clock, listens=False)) == [
        "the install window of Steam does not listen to us"]


@pytest.mark.parametrize("kind", [None, "steam", "play"])
def test_no_install_window_is_no_press(monkeypatch, clock, kind):
    stream = Stream(clock, kind=kind)
    assert watch(monkeypatch, stream) == ["no install window of Steam came, or it stays"]
    assert not stream.locked


def test_a_download_without_end(monkeypatch, clock):
    assert watch(monkeypatch, Stream(clock, download=1e9)) == [
        INSTALLED, "the download takes too long for us"]
    assert clock[0] < 2.5 * 3600


def test_somebody_starts_the_game_before_us(monkeypatch, clock):
    stream = Stream(clock)
    real = stream.shows
    stream.shows = lambda: None if clock[0] > 100 else real()
    assert watch(monkeypatch, stream) == [
        INSTALLED, "Steam is not in the picture anymore, we leave it alone"]
    assert "play" not in stream.pressed and clock[0] < 300


def test_a_closed_browser_ends_it_soon(monkeypatch, clock):
    assert watch(monkeypatch, Stream(clock), find_page=lambda: None) == []
    assert clock[0] < 60


GOOD = {"kind": "play", "x": 1, "y": 2, "hover": False, "locked": True}


@pytest.mark.parametrize("bad", [
    None, 5, "", "not-found", "[]", "{}", json.dumps({**GOOD, "y": None}),
    json.dumps({**GOOD, "kind": "shop"}), json.dumps({**GOOD, "kind": []}),
    json.dumps({**GOOD, "x": float("nan")}), json.dumps({**GOOD, "hover": 1})])
def test_a_window_needs_everything(bad):
    assert steam.read_window(json.dumps(GOOD)) == GOOD
    assert steam.read_window(bad) is None
