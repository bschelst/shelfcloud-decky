"""The windows of Boosteroid when it installs a game first."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "py_modules"))

import boosteroid_window as windows  # noqa: E402


def see(kind):
    return json.dumps({"clicked": kind, "x": 10, "y": 20})


def run(monkeypatch, answers, here=True):
    """watch() with a stream that gives these answers, the last one stays."""
    clock, clicks, logs, left = [0.0], [], [], list(answers)

    class Page:
        def __init__(self, _url):
            pass

        def run(self, script):
            if script == "location.href":
                return "https://cloud.boosteroid.com/static/streaming/streaming.html"
            answer = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(answer, Exception):
                raise answer
            return answer

        def point(self, _x, _y):
            pass

        def click(self, x, y):
            clicks.append((x, y))

        def close(self):
            pass

    monkeypatch.setattr(windows, "Page", Page)
    monkeypatch.setattr(windows.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(windows.time, "sleep",
                        lambda s: clock.__setitem__(0, clock[0] + s))
    windows.watch(lambda: "ws://x", lambda _at: here, logs.append)
    return clicks, clock[0], logs


def test_all_windows_after_a_queue_and_a_download(monkeypatch):
    clicks, _, logs = run(monkeypatch, [
        *["no-stream"] * 500, see("accept"), *["not-found"] * 100,
        *[see("tip")] * 5, see("eula"), "not-found"])
    assert len(clicks) == 7 and "starts" in logs[-1]


def test_a_game_that_just_runs_is_left_alone_soon(monkeypatch):
    clicks, at, _ = run(monkeypatch, ["not-found"])
    assert clicks == [] and at < windows.QUIET + 10


def test_a_deaf_window_gets_four(monkeypatch):
    clicks, _, logs = run(monkeypatch, [see("accept")])
    assert len(clicks) == 4 and "does not listen" in logs[-1]


def test_a_lost_page_does_not_forget_the_presses(monkeypatch):
    lost = windows.cdp.CDPError("gone")
    clicks, _, _ = run(monkeypatch, [see("eula"), see("eula"), lost, see("eula")])
    assert len(clicks) == 4


def test_nothing_on_an_other_site(monkeypatch):
    clicks, at, _ = run(monkeypatch, [see("accept")], here=False)
    assert clicks == [] and at >= windows.WHOLE_TIME


@pytest.mark.parametrize("bad", [None, "[]", see("decline"), '{"clicked":"accept","x":1}'])
def test_a_strange_answer_is_nothing(monkeypatch, bad):
    clicks, _, _ = run(monkeypatch, [bad])
    assert clicks == []
