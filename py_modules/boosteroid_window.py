# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Press the windows of Boosteroid away when it installs a game first.

It asks to accept the licence, and Steam over there shows some tips and the same
licence one more time. All of that is only a picture in the stream, so we look
for the shapes. The desktop app does the same with the same script.
"""

import time

import cdp
from rig_ready import read_button
from steam_window import Page

BOOSTEROID_WINDOW_JS = r"""
(() => {
  // Boosteroid installs some games first, on the computer far away, so its
  // windows are only a picture for us. We know three by their shape and colour.
  // Its own window with the licence: a violet to blue button with an empty one
  // left of it. The tips of Steam: a blue word and white text in the middle of a
  // dark picture. And the licence in Steam: two grey buttons under a field.
  const v = [...document.querySelectorAll('video')]
    .filter((el) => !el.paused && !el.ended && el.videoWidth > 600 && el.videoHeight > 300)
    .sort((a, b) => b.clientWidth - a.clientWidth)[0];
  if (!v) return 'no-stream';
  // a game that has the mouse runs already
  if (document.pointerLockElement) return 'not-found';
  const w = 1280, h = Math.round(w * v.videoHeight / v.videoWidth);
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
  const like = (red, green, blue, off) => (x, y) => {
    const [r, g, b] = at(x, y);
    return Math.abs(r - red) <= off && Math.abs(g - green) <= off && Math.abs(b - blue) <= off;
  };
  const light = (x, y) => Math.max(...at(x, y));
  // every piece of a line where `is` says yes, when it is about this wide
  const runs = (is, y, least, most) => {
    const all = [];
    for (let x = 0, start = -1; x <= w; x += 1) {
      if (x < w && is(x, y)) {
        if (start < 0) start = x;
      } else if (start >= 0) {
        if (x - start >= least && x - start <= most) all.push([start, x]);
        start = -1;
      }
    }
    return all;
  };
  // the first and the last line of what has this colour, up and down from here
  const edges = (is, x, y) => {
    let top = y, low = y;
    while (top > 0 && is(x, top - 1)) top -= 1;
    while (low < h && is(x, low)) low += 1;
    return [top, low];
  };

  // 1. the window of Boosteroid
  const slate = like(35, 39, 45, 7);
  const violet = (x, y) => {
    const [r, g, b] = at(x, y);
    return b > 195 && r < 100 && g > 45 && g < 160 && b - r > 110;
  };
  const accept = () => {
    for (let y = Math.round(h * 0.35); y < h * 0.95; y += 3) {
      for (const [left, right] of runs(violet, y, w * 0.035, w * 0.09)) {
        const wide = right - left;
        const [top, low] = edges(violet, left + 3, y);
        const tall = (low - top) / wide, middle = (top + low) / 2;
        const from = at(left + 3, y), to = at(right - 4, y);
        if (tall < 0.18 || tall > 0.4 || from[1] > 80 || to[0] > 55 || to[1] < 120) continue;
        const around = slate(right + 6, middle) && slate(left + wide / 2, low + 6)
          && slate(left + wide / 2, top - 5);
        // Decline: only a thin line around it
        let line = left - 3;
        while (line > left - 0.2 * wide && light(line, middle) < 90) line -= 1;
        const empty = light(line, middle) >= 90 && slate(line - 5, middle)
          && slate(line - wide + 7, middle)
          && [-3, -2, -1, 0, 1, 2, 3].some((d) => light(line - wide + d, middle) >= 90);
        // the line over the two goes on to the other side of the window
        const footer = [1.5, 3, 4.5, 6].every((far) => {
          const x = left - far * wide;
          let most = 0;
          for (let up = 0.1 * wide; up < 0.28 * wide; up += 1) most = Math.max(most, light(x, top - up));
          return most > 52 && slate(x, middle);
        });
        if (around && empty && footer) return {kind: 'accept', x: left + wide / 2, y: middle};
      }
    }
    return null;
  };

  // 2. "PRESS any button to continue", in the language of the account
  const blue = (x, y) => {
    const [r, g, b] = at(x, y);
    return b > 190 && b - r > 100 && g > 90 && g < 200;
  };
  const tip = () => {
    let dark = 0, all = 0;
    for (let y = 6; y < h; y += 24) {
      for (let x = 6; x < w; x += 24) {
        all += 1;
        if (light(x, y) < 75) dark += 1;
      }
    }
    if (dark / all < 0.93) return null;
    // the lowest line with a blue word, there can be one more above it
    for (let y = Math.round(h * 0.78); y > h * 0.4; y -= 1) {
      const row = [];
      for (let x = Math.round(w * 0.2); x < w * 0.8; x += 1) if (blue(x, y)) row.push(x);
      if (row.length < 5) continue;
      let left = w, right = 0, end = 0, white = 0, tall = 0;
      for (let up = 0; up < 16; up += 1) {
        for (let x = Math.round(w * 0.15); x < w * 0.85; x += 1) {
          if (blue(x, y - up)) {
            left = Math.min(left, x);
            right = Math.max(right, x);
            tall = up;
          } else if (Math.min(...at(x, y - up)) > 170) {
            white += 1;
            end = Math.max(end, x);
            if (x < left - 2 && left < w) return null;
          }
        }
      }
      const good = tall >= 6 && tall <= 14 && right - left >= 15 && right - left <= 130
        && white > 60 && end > right + 30 && Math.abs((left + end) / 2 - w / 2) <= 8;
      return good ? {kind: 'tip', x: w / 2, y: h * 0.74} : null;
    }
    return null;
  };

  // 3. the licence in Steam
  const night = like(13, 20, 25, 6);
  const steel = like(48, 55, 60, 7);
  const field = like(34, 38, 44, 6);
  const button = (x, y) => {
    // the blue one has the mouse on it
    const [r, g, b] = at(x, y);
    return steel(x, y) || (r < 60 && g > 60 && g < 130 && b > 115 && b < 190);
  };
  const eula = () => {
    for (let y = Math.round(h * 0.55); y < h * 0.98; y += 4) {
      const two = runs(button, y, w * 0.12, w * 0.32);
      if (two.length !== 2) continue;
      const [[left, right], [second, end]] = two;
      const wide = right - left, gap = second - right;
      if (Math.abs(end - second - wide) > 5 || gap < w * 0.01 || gap > w * 0.045) continue;
      if (Math.abs((left + end) / 2 - w / 2) > 8 || !steel(second + 6, y)) continue;
      const [top, low] = edges(button, left + 6, y);
      const tall = (low - top) / wide;
      if (tall < 0.09 || tall > 0.22) continue;
      const around = [left + 6, right - 6, second + 6, end - 6]
        .every((x) => night(x, top - 5) && night(x, low + 6));
      const text = [0.12, 0.6, 1.1].every((up) => field(left + 3, top - 17 - up * wide)
        && field(end - 4, top - 17 - up * wide));
      if (around && text && night(left - 8, y) && night(end + 8, y)) {
        return {kind: 'eula', x: (left + right) / 2, y: (top + low) / 2};
      }
    }
    return null;
  };

  const hit = accept() || eula() || tip();
  if (!hit) return 'not-found';
  // from the picture to the page, there can be black edges around it
  const r = v.getBoundingClientRect();
  const scale = Math.min(r.width / w, r.height / h);
  const x = r.x + (r.width - w * scale) / 2 + hit.x * scale;
  const y = r.y + (r.height - h * scale) / 2 + hit.y * scale;
  // something of the page itself is on top of the game
  const top = document.elementFromPoint(x, y);
  if (!top || top.closest('button, a, [role=button], [role=dialog]')) return 'not-found';
  return JSON.stringify({clicked: hit.kind, x, y});
})()
"""

# With the queue in it.
WHOLE_TIME = 2 * 3600
PAGE_AWAY = 45
# So long a stream without one of these windows, then the game just runs.
QUIET = 180
# After the first licence there is a download.
QUIET_DOWNLOAD = 900
PAUSE = 2.0
# Looking costs something, and a download is not that fast.
LONG_PAUSE = 4.0
# How often we press each one. A menu of the page can take the first press, and
# there are five tips now.
MOST = {"accept": 4, "tip": 12, "eula": 4}
# The licence in Steam is the last one, so many looks later it is really gone.
GONE_AFTER = 4


class Memory:
    """What we did up to now, also when the line to the page breaks."""

    def __init__(self):
        self.last_seen = time.monotonic()
        self.presses = dict.fromkeys(MOST, 0)
        self.misses = 0

    def _downloading(self) -> bool:
        return self.presses["accept"] > 0 and not (self.presses["tip"] or self.presses["eula"])

    def pause(self) -> float:
        return LONG_PAUSE if self._downloading() and self.misses else PAUSE

    def nothing(self):
        """No window in the stream. A text when there is nothing left to do."""
        self.misses += 1
        if self.presses["eula"] and self.misses >= GONE_AFTER:
            return "the game on Boosteroid starts"
        quiet = QUIET_DOWNLOAD if self._downloading() else QUIET
        if time.monotonic() - self.last_seen > quiet:
            return "nothing more to accept on Boosteroid"
        return None

    def step(self, page, log):
        """Look one time and press what is there."""
        found = page.run(BOOSTEROID_WINDOW_JS)
        if found == "no-stream":
            self.last_seen = time.monotonic()
            return None
        window = read_button(found)
        if not window or window["text"] not in MOST:
            return self.nothing()
        kind = window["text"]
        if self.presses[kind] >= MOST[kind]:
            return "a window of Boosteroid does not listen to us"
        self.presses[kind] += 1
        self.misses = 0
        self.last_seen = time.monotonic()
        log(f"a window on Boosteroid, pressing: {kind}")
        page.point(window["x"] - 6, window["y"] - 4)
        page.point(window["x"], window["y"])
        page.click(window["x"], window["y"])
        return None


def watch(find_page, is_here, log) -> None:
    """Press these windows away until the game runs or the browser is gone.

    `find_page` and `is_here` are the same as for steam_window.watch.
    """
    memory = Memory()
    page = None
    end = time.monotonic() + WHOLE_TIME
    page_seen = time.monotonic()
    try:
        while time.monotonic() < end and time.monotonic() - page_seen < PAGE_AWAY:
            try:
                if page is None:
                    ws_url = find_page()
                    page = Page(ws_url) if ws_url else None
                if page is not None:
                    here = is_here(page.run("location.href"))
                    done = memory.step(page, log) if here else None
                    page_seen = time.monotonic()
                    if done:
                        log(done)
                        return
            except (cdp.CDPError, OSError, ValueError):
                # the page is changing, or the browser is gone
                if page is not None:
                    page.close()
                page = None
            time.sleep(memory.pause())
    finally:
        if page is not None:
            page.close()
