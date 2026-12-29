# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Press the button of GeForce NOW when the computer far away is ready.

It asks for one more press before the game shows. That can be long after Play,
there is a queue first, so this looks on its own. The desktop app does the same
with the same script.
"""

import json
import math
import time

import cdp
from steam_window import Page

RIG_READY_JS = r"""
(() => {
  // The name of the part, the words on it are in the language of the visitor
  const found = [...document.querySelectorAll('gfn-fullscreen-scrim-rig-ready-blocker button')]
    .filter((el) => {
      const r = el.getBoundingClientRect();
      if (!(r.width > 0 && r.height > 0)) return false;
      if (el.disabled || el.getAttribute('aria-disabled') === 'true') return false;
      return !el.checkVisibility
        || el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
    });
  if (found.length !== 1) return 'not-found';
  const el = found[0];
  const r = el.getBoundingClientRect();
  const x = r.x + r.width/2, y = r.y + r.height/2;
  if (!el.contains(document.elementFromPoint(x, y))) return 'not-found';
  return JSON.stringify({clicked: (el.innerText || '').trim().slice(0, 40), x, y});
})()
"""

# The queue can be long for who does not pay.
QUEUE_TIME = 2 * 3600
PAGE_AWAY = 45
PAUSE = 1.5
MAX_TRIES = 3
# It can be covered for a moment, only after so many looks it is really gone.
GONE_AFTER = 4


def read_button(result):
    """The place of the button, or None. The script answers JSON, or a word."""
    try:
        hit = json.loads(result)
        place = {"text": str(hit["clicked"]), "x": float(hit["x"]), "y": float(hit["y"])}
    except (TypeError, ValueError, KeyError):
        return None
    return place if math.isfinite(place["x"]) and math.isfinite(place["y"]) else None


def watch(find_page, is_here, log) -> None:
    """Wait for the button and press it. Stops when it is gone after our press,
    or when the browser is gone.

    `find_page` and `is_here` are the same as for steam_window.watch.
    """
    page = None
    presses = misses = 0
    end = time.monotonic() + QUEUE_TIME
    page_seen = time.monotonic()
    try:
        while time.monotonic() < end and time.monotonic() - page_seen < PAGE_AWAY:
            try:
                if page is None:
                    ws_url = find_page()
                    page = Page(ws_url) if ws_url else None
                if page is not None:
                    here = is_here(page.run("location.href"))
                    button = read_button(page.run(RIG_READY_JS)) if here else None
                    page_seen = time.monotonic()
                    if button and presses >= MAX_TRIES:
                        log("the button of the ready rig does not listen to us")
                        return
                    if button:
                        presses += 1
                        misses = 0
                        log(f"the rig is ready, pressing {button['text']}")
                        page.click(button["x"], button["y"])
                    elif here and presses:
                        misses += 1
                        if misses >= GONE_AFTER:
                            return
            except (cdp.CDPError, OSError, ValueError):
                # the page is changing, or the browser is gone
                if page is not None:
                    page.close()
                page = None
            time.sleep(PAUSE)
    finally:
        if page is not None:
            page.close()
