"""The press on GeForce NOW when the queue is over."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "py_modules"))

import rig_ready  # noqa: E402

BUTTON = json.dumps({"clicked": "LET'S GO", "x": 5, "y": 6})


def run(monkeypatch, answers, here=True):
    """watch() with a page that gives these answers, the last one stays."""
    clock, clicks, logs, left = [0.0], [], [], list(answers)

    class Page:
        def __init__(self, _url):
            pass

        def run(self, script):
            if script == "location.href":
                return "https://play.geforcenow.com/games"
            answer = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(answer, Exception):
                raise answer
            return answer

        def click(self, x, y):
            clicks.append((x, y))

        def close(self):
            pass

    monkeypatch.setattr(rig_ready, "Page", Page)
    monkeypatch.setattr(rig_ready.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(rig_ready.time, "sleep",
                        lambda s: clock.__setitem__(0, clock[0] + s))
    rig_ready.watch(lambda: "ws://x", lambda _at: here, logs.append)
    return clicks, clock[0], logs


def test_one_press_after_a_long_queue(monkeypatch):
    clicks, at, _ = run(monkeypatch, ["not-found"] * 400 + [BUTTON, "not-found"])
    assert clicks == [(5.0, 6.0)] and at < 700


def test_a_deaf_button_gets_three(monkeypatch):
    clicks, _, logs = run(monkeypatch, [BUTTON])
    assert len(clicks) == 3 and "does not listen" in logs[-1]


def test_a_covered_button_is_tried_again(monkeypatch):
    clicks, _, _ = run(monkeypatch, [BUTTON, "not-found", "not-found", BUTTON, "not-found"])
    assert len(clicks) == 2


def test_a_lost_page_is_opened_again(monkeypatch):
    clicks, _, _ = run(monkeypatch, [rig_ready.cdp.CDPError("gone"), BUTTON, "not-found"])
    assert len(clicks) == 1


def test_nothing_on_an_other_site_and_it_ends(monkeypatch):
    clicks, at, _ = run(monkeypatch, [BUTTON], here=False)
    assert clicks == [] and at >= rig_ready.QUEUE_TIME


@pytest.mark.parametrize("bad", [None, "not-found", "[]", "{}", "3", '{"clicked":"a","x":1}',
                                 '{"clicked":"a","x":NaN,"y":1}'])
def test_a_strange_answer_is_no_button(bad):
    assert rig_ready.read_button(bad) is None
