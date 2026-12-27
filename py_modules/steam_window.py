# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Install and start a game in the window of Steam, inside a GeForce NOW stream.

A game you install first opens the install window of Steam, on the computer far
away. That one is only a picture in the stream. We look for its shape and press
Install, open the page with the downloads, and press Play there when the game is
ready. The desktop app does the same with the same script.
"""

import json
import math
import time

import cdp

STEAM_WINDOW_JS = r"""
(() => {
  // Steam runs on the computer far away, so its windows are only a picture for
  // us. We know three things by their shape. The install window: a blue bar with
  // the disk, and under it a blue button next to a grey one. The page with the
  // downloads: a green Play under a grey button with the same right side. And
  // Steam itself, by the dark bar at the bottom that opens the downloads.
  const v = [...document.querySelectorAll('video')]
    .filter((el) => !el.paused && !el.ended && el.videoWidth > 600 && el.videoHeight > 300)
    .sort((a, b) => b.clientWidth - a.clientWidth)[0];
  if (!v) return 'not-found';
  const shrink = Math.min(1, 1920 / v.videoWidth);
  const w = Math.round(v.videoWidth * shrink), h = Math.round(v.videoHeight * shrink);
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const paint = canvas.getContext('2d', {willReadFrequently: true});
  paint.drawImage(v, 0, 0, w, h);
  const data = paint.getImageData(0, 0, w, h).data;
  const at = (x, y) => {
    const i = (Math.round(y) * w + Math.round(x)) * 4;
    return x < 0 || y < 0 || x >= w || y >= h ? [255, 255, 255] : [data[i], data[i + 1], data[i + 2]];
  };
  const bar = (x, y) => {
    const [r, g, b] = at(x, y);
    return Math.abs(r - 26) < 24 && Math.abs(g - 159) < 20 && b > 230;
  };
  const dark = ([r, g, b]) => Math.max(r, g, b) < 64 && Math.max(r, g, b) - Math.min(r, g, b) < 24;
  const grey = ([r, g, b]) => r > 44 && b < 125 && b >= r && b - r < 36 && g >= r - 4 && g <= b + 4;
  const blue = ([r, g, b]) => b > 185 && r < 115 && b - r > 100 && g > 60 && g < 215;

  const found = (left, top, wide) => {
    let low = top;
    while (low < h && bar(left + wide / 2, low)) low += 1;
    const tall = (low - top) / wide;
    if (tall < 0.07 || tall > 0.11) return null;
    const middle = (top + low) / 2;
    const spot = (x, y) => at(left + x * wide, middle + y * wide);
    const button = 0.314;
    const fits = [0.19, 0.24, 0.55].every((x) => blue(spot(x, button)))
      && [0.62, 0.68, 0.98].every((x) => grey(spot(x, button)))
      && [0.08, 0.14, 0.586].every((x) => dark(spot(x, button)))
      && [0.1, 0.5, 0.9].every((x) => dark(spot(x, 0.17)) && dark(spot(x, 0.363)));
    return fits && {kind: 'install', x: left + 0.372 * wide, y: middle + button * wide,
      hover: spot(0.24, button)[1] > 162};
  };
  // every piece of a line where `is` says yes, when it is about this wide
  const runs = function* (is, y, from, to, least, most) {
    for (let x = from, start = -1; x <= to; x += 1) {
      if (x < to && is(x, y)) {
        if (start < 0) start = x;
      } else if (start >= 0) {
        if (x - start > least && x - start < most) yield [start, x - start];
        start = -1;
      }
    }
  };
  // the first and the last line of what has this colour, up and down from here
  const edges = (is, x, y) => {
    let top = y, low = y;
    while (top > 0 && is(x, top - 1)) top -= 1;
    while (low < h && is(x, low)) low += 1;
    return [top, low];
  };
  const night = (x, y) => {
    const [r, g, b] = at(x, y);
    return Math.abs(r - 9) < 6 && Math.abs(g - 15) < 6 && Math.abs(b - 25) < 7;
  };
  const green = (x, y) => {
    const [r, g, b] = at(x, y);
    return g > 140 && g - r > 60 && g - b > 60;
  };
  const steel = (x, y) => {
    const [r, g, b] = at(x, y);
    return Math.abs(r - 52) < 12 && Math.abs(g - 60) < 12 && Math.abs(b - 74) < 14;
  };

  const install = () => {
    for (let y = 0; y < h; y += 4) {
      for (const [start, wide] of runs(bar, y, 0, w, w * 0.15, w * 0.7)) {
        const hit = found(start, edges(bar, start + wide / 2, y)[0], wide);
        if (hit) return hit;
      }
    }
    return null;
  };
  const steam = () => {
    for (let y = h - 1; y > h * 0.4; y -= 4) {
      for (const [left, wide] of runs(night, y, 0, w, w * 0.4, w + 1)) {
        const [top, low] = edges(night, left + 0.29 * wide, y);
        const tall = (low - top) / wide;
        if (tall > 0.026 && tall < 0.042) return {left, wide, top, low};
      }
    }
    return null;
  };
  const play = ({left, wide, top: end}) => {
    for (let y = Math.max(0, Math.round(end - 0.6 * wide)); y < end; y += 3) {
      for (const [x, long] of runs(green, y, left, left + wide, wide * 0.09, wide * 0.17)) {
        const [top, low] = edges(green, x + 0.007 * wide, y);
        const tall = (low - top) / wide, middle = (top + low) / 2;
        const above = [0.007, 0.012].every((d) => steel(x + long - d * wide, middle - 0.0586 * wide));
        if (tall > 0.024 && tall < 0.039 && above) {
          return {kind: 'play', x: x + long / 2, y: middle,
            hover: at(x + 0.012 * wide, middle)[0] > 87};
        }
      }
    }
    return null;
  };
  let hit = install();
  if (!hit) {
    const all = steam();
    hit = all && (play(all) || {kind: 'steam', x: all.left + all.wide / 2,
      y: (all.top + all.low) / 2, hover: false});
  }
  if (!hit) return 'not-found';

  // from the picture to the page, there can be black edges around it
  const r = v.getBoundingClientRect();
  const scale = Math.min(r.width / w, r.height / h);
  const x = r.x + (r.width - w * scale) / 2 + hit.x * scale;
  const y = r.y + (r.height - h * scale) / 2 + hit.y * scale;
  // something of the page itself is on top of the game
  const top = document.elementFromPoint(x, y);
  if (!top || top.closest('button, a, [role=button], [role=dialog]')) return 'not-found';
  return JSON.stringify({kind: hit.kind, x, y, hover: hit.hover,
    locked: !!document.pointerLockElement});
})()
"""

# there can be a queue before the stream
STEAM_TIME = 600.0
# big games take long, also over there
DOWNLOAD_TIME = 2 * 3600.0
# so long without Steam in the picture, then the game runs or somebody left
STEAM_AWAY = 120.0
PAUSE = 1.5
# looking costs something, and a download is not that fast
LONG_PAUSE = 4.0
# so long the page can be away before the browser is gone for us
PAGE_AWAY = 30.0
# so long before the picture shows what we did
ANSWER = 1.2
MAX_TRIES = 3
# the page with the downloads, a second time when the first did nothing
MAX_OPENS = 2
OPEN_AGAIN = 20.0

# "steam" is Steam itself, its place is the button that opens the downloads
KINDS = ("install", "steam", "play")


def read_window(value):
    """What the script saw, or None when there is nothing of Steam."""
    if not isinstance(value, str):
        return None
    try:
        hit = json.loads(value)
    except ValueError:
        return None
    if not isinstance(hit, dict):
        return None
    if hit.get("kind") not in KINDS:
        return None
    for key in ("x", "y"):
        number = hit.get(key)
        if isinstance(number, bool) or not isinstance(number, (int, float)) \
                or not math.isfinite(number):
            return None
    if not all(isinstance(hit.get(key), bool) for key in ("hover", "locked")):
        return None
    return hit


class Page:
    """One line to the page that stays open, for all the looks and presses."""

    def __init__(self, ws_url: str, timeout: float = 15.0):
        self._ws = cdp.open_session(ws_url, timeout=timeout)
        self._timeout = timeout
        self._ident = 0

    def _call(self, method: str, params: dict) -> dict:
        self._ident += 1
        self._ws.send_text(json.dumps(
            {"id": self._ident, "method": method, "params": params}))
        deadline = time.monotonic() + self._timeout
        while time.monotonic() < deadline:
            message = json.loads(self._ws.recv_text())
            if message.get("id") == self._ident:
                if "error" in message:
                    raise cdp.CDPError(f"{method} refused: {message['error']}")
                return message.get("result", {})
        raise cdp.CDPError(f"timed out on {method}")

    def run(self, script: str):
        answer = self._call("Runtime.evaluate", {
            "expression": script, "awaitPromise": True, "returnByValue": True})
        return answer.get("result", {}).get("value")

    def _mouse(self, kind: str, x: float, y: float, **more) -> None:
        self._call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **more})

    def point(self, x: float, y: float) -> None:
        self._mouse("mouseMoved", x, y)

    def click(self, x: float, y: float) -> None:
        for kind in ("mousePressed", "mouseReleased"):
            self._mouse(kind, x, y, button="left", clickCount=1)

    def close(self) -> None:
        self._ws.close()


def press(page, to) -> None:
    """Press on this place in the stream.

    Once the stream has the mouse, only the way it goes counts and we don't know
    where it is. So first let it go. The next press gives it back to the stream,
    on exactly this place, and only the one after it is a real press.
    """
    x, y = to["x"], to["y"]
    if to["locked"]:
        page.run("document.exitPointerLock()")
        time.sleep(ANSWER)
    page.point(x - 6, y - 4)
    page.point(x, y)
    page.click(x, y)
    time.sleep(ANSWER)
    # look again: it can be gone, or a person moved the mouse
    ready = read_window(page.run(STEAM_WINDOW_JS))
    if not ready or ready["kind"] != to["kind"]:
        return
    # the button to the downloads does not light up in a way we can see
    if ready["hover"] or (ready["kind"] == "steam" and ready["locked"]):
        page.click(x, y)
        time.sleep(ANSWER)


class Installer:
    """What we did up to now, also when the line to the page breaks."""

    def __init__(self, log):
        self._log = log
        self.started = self.last_seen = time.monotonic()
        self.seen = False
        self.installed = None
        self.installs = 0
        self.opens = 0
        self.opened = 0.0
        self.plays = 0

    def pause(self) -> float:
        return LONG_PAUSE if self.opens else PAUSE

    def too_late(self):
        """A text when it took too long."""
        now = time.monotonic()
        if self.installed is None:
            late = now - self.started > STEAM_TIME
            return "no install window of Steam came, or it stays" if late else None
        late = now - self.installed > DOWNLOAD_TIME
        return "the download takes too long for us" if late else None

    def step(self, page):
        """Look one time and do what is needed. Gives a text when there is
        nothing left to do."""
        window = read_window(page.run(STEAM_WINDOW_JS))
        if window:
            self.last_seen = time.monotonic()
        if window and window["kind"] == "install":
            self.seen = True
            if self.installs >= MAX_TRIES:
                return "the install window of Steam does not listen to us"
            self.installs += 1
            press(page, window)
            return None
        if not self.seen:
            return None
        if not self.installs:
            return "the install window of Steam is gone, somebody else did it"
        if self.installed is None:
            self._log("clicked:install, in the window of Steam, now the download")
            self.installed = time.monotonic()
        return self._start_game(page, window)

    def _start_game(self, page, window):
        """Install is done: to the downloads, and Play when it is there."""
        now = time.monotonic()
        if window and window["kind"] == "play":
            if self.plays >= MAX_TRIES:
                return "Play in the window of Steam does not listen to us"
            self.plays += 1
            press(page, window)
        elif self.plays:
            return "clicked:play, in the window of Steam"
        elif window:
            wait = self.opens and now - self.opened < OPEN_AGAIN
            if self.opens < MAX_OPENS and not wait:
                self.opens += 1
                self.opened = now
                press(page, window)
        elif now - self.last_seen > STEAM_AWAY:
            return "Steam is not in the picture anymore, we leave it alone"
        return None


def watch(find_page, is_here, log) -> None:
    """Wait for the window of Steam, install the game in it and start it.

    `find_page` gives the address of the page for us or None, and `is_here` tells
    if an address is still the site of the game.
    """
    installer = Installer(log)
    page = None
    page_seen = time.monotonic()
    try:
        while True:
            done = installer.too_late()
            try:
                if page is None and not done:
                    ws_url = find_page()
                    page = Page(ws_url) if ws_url else None
                if page is not None:
                    if not done and is_here(page.run("location.href")):
                        done = installer.step(page)
                    page_seen = time.monotonic()
            except (cdp.CDPError, OSError, ValueError):
                # the page is changing, or the browser is gone
                if page is not None:
                    page.close()
                page = None
            if done:
                log(done)
                return
            if time.monotonic() - page_seen > PAGE_AWAY:
                return
            time.sleep(installer.pause())
    finally:
        if page is not None:
            page.close()
