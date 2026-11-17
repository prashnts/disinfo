'''limn's UI on one 16x16 matrix (2026-11-17), a plain matrix, no plate over it:

    SSSSSSS.KKKKKK.L   S  the sign: red octagon stop, amber triangle look here (its ! blinks
    SSSSSSS.KKKKKK.L      yellow), rounded box fine (green), busy (blue, its edge marching), plotting
    SSSSSSS.KKKKKK.L   K  the toolchanger's key as built: the pinion's dowel turns 90° in the plate's
    SSSSSSS.KKKKKK.L      slot; along it open (teal), across it locked (gold), grey not known
    SSSSSSS.KKKKKK.L   L  the head's load cell: force up the column, a flash on a touch, a scanning
    SSSSSSS.KKKKKK.L      dot while it tares, a blue tip while armed
    ................
    .HH.HH.HH.HH.HH.   H  holders 41-45: a pen home (warm), picked (green, amber without its tag),
    RRRRRRRRRRRRRRRR      the target of a change (blue), missing, drying, failed
    PPPPPPPPPPPPPPPP   R  the rail: marches while the machine is busy, fills with a plot's progress
    PPPPPPPPPPPPPPPP   P  the stage, 16 x 7, one page at a time sliding in: messages scrolling by,
    ...                   a tool change, the tag reader, an activity, the carried tool and its pen,
                          a plot's percent and file, the clock
'''
import math
import time

from collections import deque
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Callable

import numpy as np

from . import styles as S
from .draw import arc, blink, breathe, ease, grid, layer, mix, over, segment, small, text

W = H = 16
KEY_BOX = (8, 0, 6)         # x, y, size
LOAD_X, LOAD_H = 15, 6
HOLDER_ROW, RAIL_ROW = 7, 8
STAGE_Y, STAGE_H = 9, 7
TOOLS = (41, 42, 43, 44, 45)
SLIDE = 0.35                # s a page slides in
SIGN_FADE = 0.3
KEY_TURN = 0.8              # s the dowel takes to turn
SCROLL = 18.0               # px/s, text going by
TOUCH_FLASH = 0.5
BUSY_TAG = ('reading', 'writing', 'listening', 'scanned', 'taken', 'late', 'ok')

Page = Callable[[float], tuple[np.ndarray, bool]]       # t -> (7 x 16 x 3, moving)


@dataclass
class LimnState:
    '''What the panel shows. leds: printer.limn.leds ({part: STATE}, leds.py); key: locked,
    unlocked, None: not known (_K_STATE); progress: a plot's 0..1, None: none; klipper:
    webhooks.state, or 'offline' without Moonraker; prompt: a macro asks for you (_UI);
    message: M117's; error: Klipper's state message; lit: limn.lit (the load cell); tools:
    limn.tools (holder -> its tag); tag_ok: the carried tool's tag read; job: the file plotting.'''
    leds: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    progress: float | None = None
    klipper: str = 'ready'
    prompt: bool = False
    message: str = ''
    error: str = ''
    lit: dict | None = None
    tools: dict = field(default_factory=dict)
    tag_ok: bool = False
    job: str = ''
    changed_at: float = 0.0


def _ring_order(a: np.ndarray) -> list[tuple[int, int]]:
    '''The outline (O) pixels of an art, clockwise from the top.'''
    ys, xs = np.nonzero(a == 'O')
    cy, cx = (a.shape[0] - 1) / 2, (a.shape[1] - 1) / 2
    return sorted(zip(xs, ys), key=lambda p: math.atan2(p[0] - cx, -(p[1] - cy)) % (2 * math.pi))


ROUND_RING = _ring_order(S.ROUNDED)
DIGIT_OF = lambda tool: S.DIGITS[str((tool - 41) % 10)]


def _carried(leds: dict) -> int | None:
    return next((t for t in TOOLS if leds.get(f'holder_{t}') == 'carried'), None)


def _digit(leds: dict) -> tuple[int, str] | None:
    '''The tool and state leds.py puts on the stage (ui_tool_*).'''
    for k, v in leds.items():
        if k.startswith('ui_tool_') and v:
            return int(k[8:]), v
    return None


class LimnView:
    '''(LimnState, t) -> (16x16x3 pixels, moving). Remembers what it showed, to animate changes.'''

    def __init__(self):
        self.sign = (None, -1e9, None)             # kind, since, previous kind
        self.key = (None, None, -1e9)             # angle from, to (deg), since
        self.touches, self.touch_at, self.held = None, -1e9, False
        self.grams = 0.0
        self.page = (None, None, -1e9)            # key, render, since
        self.prev: Page | None = None
        self.rotation = ((), 0.0)                 # the slides' names, since
        self.ticker: deque = deque(maxlen=4)      # (text, colour), the head scrolling since tick_at
        self.tick_at = None
        self.seen: dict | None = None             # what the events were last

    def __call__(self, s: LimnState, t: float | None = None) -> tuple[np.ndarray, bool]:
        t = time.monotonic() if t is None else t
        px = np.zeros((H, W, 3))
        leds = s.leds if s.klipper == 'ready' else {}
        self._events(s, leds, t)
        kind = self._kind(s, leds)
        moving = self._sign(px, s, leds, kind, t)
        moving |= self._key(px, s, t)
        moving |= self._load(px, s, t)
        moving |= self._holders(px, s, leds, t)
        moving |= self._rail(px, s, leds, kind, t)
        moving |= self._stage(px, s, leds, t)
        return np.clip(px, 0, 1), moving

    # What happened: the ticker says it once
    def _events(self, s: LimnState, leds: dict, t: float):
        now = {'message': s.message, 'tag': leds.get('ui_tag'), 'icon': leds.get('ui_icon'), 'job': s.job}
        seen, self.seen = self.seen, now
        if seen is None:
            return
        if s.message and s.message != seen['message']:
            self.say(s.message, S.WARM)
        if now['tag'] != seen['tag'] and now['tag'] in ('error', 'late', 'listening'):
            self.say(S.TAG_SAYS[now['tag']], S.ORANGE if now['tag'] != 'listening' else S.TEAL)
        if now['icon'] != seen['icon'] and now['icon'] in S.SAYS:
            self.say(S.SAYS[now['icon']], S.ICON[now['icon']][1])
        if s.job and s.job != seen['job']:
            self.say('plot ' + PurePosixPath(s.job).stem, S.AMBER)

    def say(self, words: str, color=S.WARM):
        if not self.ticker or self.ticker[-1][0] != words:
            self.ticker.append((words, color))

    # The sign
    def _kind(self, s: LimnState, leds: dict) -> str:
        if s.klipper == 'offline':
            return 'offline'
        if s.klipper != 'ready':
            return 'down'
        if s.prompt:
            return 'prompt'
        kind = leds.get('ui_alert') or 'none'
        return 'writing' if kind == 'reading' and leds.get('ui_tag') == 'writing' else kind

    def _sign(self, px, s: LimnState, leds: dict, kind: str, t: float) -> bool:
        k, since, prev = self.sign
        if kind != k:       # fades from the last kind, not at the start
            self.sign = k, since, prev = kind, (t if k is not None else -1e9), k
        f = min(1.0, (t - since) / SIGN_FADE)
        img, moving = self._sign_img(kind, s, t)
        if f < 1:
            img = img * f + self._sign_img(prev, s, t)[0] * (1 - f)
        px[0:6, 0:7] = img
        return moving or f < 1

    def _sign_img(self, kind: str | None, s: LimnState, t: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((6, 7, 3))
        if kind is None:
            return img, False

        def shape(a, line, fill, mark=None, mark_level=1.0, level=1.0):
            over(img, layer(a, 'f!'), 0, 0, np.multiply(fill, level))
            over(img, layer(a, 'O'), 0, 0, np.multiply(line, level))
            if mark is not None:
                over(img, layer(a, '!'), 0, 0, mark, mark_level * level)

        def glyph(a, color, level=1.0):
            over(img, layer(a, 'c'), 0, 0, np.multiply(color, level))

        def march(color, speed, base=0.15):
            for i, (x, y) in enumerate(ROUND_RING):
                v = 0.5 + 0.5 * math.cos(2 * math.pi * (i - t * speed) / 6)
                img[y, x] = np.multiply(color, base + (1 - base) * v ** 3)

        if kind in ('error_new', 'error', 'down'):
            fast = kind == 'error_new'
            level = 0.3 + 0.7 * blink(t, 0.25) if fast else 1.0
            bang = 1.0 if fast else 0.25 + 0.75 * blink(t, 1.0, 0.6)
            shape(S.OCTAGON, S.RED, np.multiply(S.RED, 0.3), S.WARM, bang, level)
            return img, True
        if kind.startswith('drying_'):
            n = int(kind[-1])
            line = (S.AMBER, S.ORANGE, S.RED)[n - 1]
            shape(S.TRIANGLE, line, S.EMBER, S.YELLOW, blink(t, (1.2, 0.8, 0.4)[n - 1]))
            return img, True
        attention = {'attention_fast': 0.3, 'attention': 0.6, 'attention_slow': 1.2, 'warn': 1.4,
                     'waiting': 0.9, 'prompt': 0.7}
        if kind in attention:
            line = np.multiply(S.AMBER, breathe(t, 2.0, 0.55) if kind in ('waiting', 'prompt') else 1.0)
            shape(S.TRIANGLE, line, np.multiply(S.AMBER, 0.12), S.YELLOW, blink(t, attention[kind]))
            return img, True
        busy = {'busy_approach': (S.BLUE, 9), 'busy_engage': (S.BLUE, 16), 'busy_leave': (S.BLUE, -11),
                'working': (S.BLUE, 5), 'reading': (S.CYAN, 12), 'writing': (S.GOLD, 12),
                'offline': (S.GREY, 2)}
        if kind in busy:
            color, speed = busy[kind]
            shape(S.ROUNDED, (0, 0, 0), np.multiply(color, 0.06))
            march(color, speed)
            return img, True
        if kind == 'plotting':
            shape(S.ROUNDED, np.multiply(S.BLUE, breathe(t, 4.0, 0.35)), (0, 0, 0))
            p = s.progress or 0.0
            for row in range(4):                    # the inside fills bottom up
                a = min(1.0, max(0.0, p * 4 - row))
                img[4 - row, 1:6] = np.multiply(S.AMBER, 0.08 + 0.6 * a)
            return img, True
        if kind == 'success':
            level = 0.4 + 0.6 * blink(t, 0.3)
            shape(S.ROUNDED, np.multiply(S.GREEN, level), np.multiply(S.GREEN, 0.08))
            glyph(S.CHECK, S.GREEN, level)
            return img, True
        if kind == 'ready':
            level = breathe(t, 5.0, 0.55)
            shape(S.ROUNDED, np.multiply(S.GREEN, 0.55 * level), np.multiply(S.GREEN, 0.04))
            glyph(S.CHECK, S.GREEN, 0.8 * level)
            return img, True
        if kind == 'ok':
            shape(S.ROUNDED, np.multiply(S.GREEN, 0.25), (0, 0, 0))
            glyph(S.DOT, S.GREEN, 0.35)
            return img, False
        shape(S.ROUNDED, np.multiply(S.GREY, 0.4), (0, 0, 0))
        return img, False

    # The key: the pinion's dowel in the tool plate's slot (notebooks/key-lock)
    def _key(self, px, s: LimnState, t: float) -> bool:
        want = {'locked': 0.0, 'unlocked': 90.0}.get(s.key, 45.0)
        a0, a1, since = self.key
        if a1 is None:
            a0 = a1 = want
        angle = a0 + (a1 - a0) * ease((t - since) / KEY_TURN)
        if want != a1:          # turns from wherever it is
            a0, a1, since = angle, want, t
        self.key = a0, a1, since
        u = ease((t - since) / KEY_TURN)
        angle = a0 + (a1 - a0) * u
        x0, y0, n = KEY_BOX
        x, y = grid(n, n)
        c = n / 2
        img = np.zeros((n, n, 3))
        over(img, segment(x, y, (c, 0.6), (c, n - 0.6), 2.0), 0, 0, (0.02, 0.025, 0.06))      # the slot
        over(img, arc(x, y, (c, c), 2.55, 0.9), 0, 0, (0.22, 0.10, 0.015))                    # the pinion
        th = math.radians(angle)
        d = (2.6 * math.cos(th), 2.6 * math.sin(th))
        locked = min(1.0, max(0.0, 1 - angle / 90))
        color = mix(S.KEY['unlocked'], S.KEY['locked'], locked) if s.key else np.array(S.KEY[None])
        flash = max(0.0, 1 - (t - since - KEY_TURN) / 0.4) if t - since > KEY_TURN else 0.0
        bar = segment(x, y, (c - d[0], c - d[1]), (c + d[0], c + d[1]), 2.0)
        over(img, bar, 0, 0, np.clip(color * (0.75 + 0.6 * flash), 0, 1))
        tooth = math.radians(angle + 45)       # a tooth on the pinion, so the turn shows
        p = (c + 2.55 * math.cos(tooth), c + 2.55 * math.sin(tooth))
        over(img, segment(x, y, p, p, 0.9), 0, 0, (0.45, 0.25, 0.06), 0.8)
        px[y0:y0 + n, x0:x0 + n] = img
        return u < 1 or flash > 0

    # The load cell (limn.lit)
    def _load(self, px, s: LimnState, t: float) -> bool:
        lit = s.lit
        if not lit or not lit.get('connected'):
            px[LOAD_H - 1, LOAD_X] = np.multiply(S.GREY, 0.3)
            return False
        n, held = lit.get('touches'), bool(lit.get('touch'))
        # a new touch flashes once (the counter, else the flag's rising edge); held, it stays lit on top
        if (n is not None and self.touches is not None and n != self.touches) or (held and not self.held):
            self.touch_at = t
        self.touches, self.held = n, held
        g = max(0.0, lit.get('grams') or 0.0)
        self.grams += (g - self.grams) * 0.35
        level = LOAD_H * math.log1p(self.grams / 8) / math.log1p(600 / 8)       # 8 g a pixel up, 600 g full
        col = np.zeros((LOAD_H, 3))
        for j in range(LOAD_H):
            a = min(1.0, max(0.0, level - j))
            col[LOAD_H - 1 - j] = mix(S.DIM, mix(S.AMBER, S.YELLOW, j / (LOAD_H - 1)), a * 0.85)
        if held:
            col[0] = S.WARM
        elif lit.get('armed') and level < LOAD_H - 1:
            col[0] = np.multiply(S.BLUE, 0.35)
        taring = bool(lit.get('taring'))
        if taring:
            pos = (LOAD_H - 1) / 2 * (1 + math.sin(t * 7))
            for j in range(LOAD_H):
                col[j] = mix(col[j], S.GOLD, max(0.0, 1 - abs(j - pos)))
        flash = max(0.0, 1 - (t - self.touch_at) / TOUCH_FLASH)
        col = mix(col, S.WARM, flash)
        px[0:LOAD_H, LOAD_X] = col
        return taring or flash > 0 or abs(g - self.grams) > 0.5

    # The holders
    def _holders(self, px, s: LimnState, leds: dict, t: float) -> bool:
        moving = False
        for i, tool in enumerate(TOOLS):
            x = 1 + 3 * i
            state, digit = leds.get(f'holder_{tool}'), leds.get(f'ui_tool_{tool}')
            if digit == 'target' and state != 'error':
                c, w = np.multiply(S.BLUE, breathe(t, 1.2, 0.3)), 2
            elif state == 'carried':
                c, w = (np.multiply(S.GREEN, 0.6), 2) if s.tag_ok else (np.multiply(S.AMBER, breathe(t, 3, 0.4)), 2)
            elif state in S.HOLDER:
                color, period = S.HOLDER[state]
                c = np.multiply(color, blink(t, period, 0.6) if period else 1.0)
                w = 1 if state in ('missing', 'unknown') else 2
            else:
                continue
            moving |= digit == 'target' or state == 'carried' or bool(S.HOLDER.get(state, (0, 0))[1])
            px[HOLDER_ROW, x:x + w] = c
        return moving

    # The rail: a plot's progress, else a march while busy; a touch ripples it
    def _rail(self, px, s: LimnState, leds: dict, kind: str, t: float) -> bool:
        i = np.arange(W)
        row = np.zeros((W, 3))
        moving = False
        p = s.progress
        if p is None and leds.get('ui_progress'):
            p = int(leds['ui_progress'][1:]) / 8
        march = {'busy_approach': (S.BLUE, 7), 'busy_engage': (S.BLUE, 12), 'busy_leave': (S.BLUE, -9),
                 'working': (S.BLUE, 4), 'reading': (S.CYAN, 9), 'writing': (S.GOLD, 9),
                 'waiting': (S.AMBER, 2.5), 'prompt': (S.AMBER, 2.5), 'offline': (S.GREY, 1.5)}
        if s.lit and s.lit.get('taring') and kind not in march:
            march[kind] = (S.GOLD, 10)
        if p is not None:
            fill = max(0.0, min(1.0, p)) * W
            a = np.clip(fill - i, 0, 1)[:, None]
            row = np.asarray(S.DIM) * (1 - a) + np.multiply(S.AMBER, 0.55) * a
            glint = (t * 7) % (fill + 6) - 3
            row += np.multiply(S.WARM, 0.45) * (np.clip(1 - np.abs(i - glint) / 1.5, 0, 1) * (i < fill))[:, None]
            moving = True
        elif kind in march:
            color, speed = march[kind]
            v = 0.5 + 0.5 * np.cos(2 * np.pi * (i - t * speed) / 5)
            row = np.multiply.outer(0.05 + 0.5 * v ** 3, color)
            moving = True
        dt = t - self.touch_at
        if dt < 0.6:
            pos = (W - 1) - dt * 40
            row = row + np.multiply.outer(np.clip(1 - np.abs(i - pos) / 1.5, 0, 1) * (1 - dt / 0.6), S.WARM)
            moving = True
        px[RAIL_ROW] = row
        return moving

    # The stage: one page at a time, sliding in from the right
    def _stage(self, px, s: LimnState, leds: dict, t: float) -> bool:
        key, page = self._choose(s, leds, t)
        k, current, since = self.page
        if key != k:
            self.prev, since = current, t
        self.page = key, page, since
        img, moving = page(t)
        u = ease((t - since) / SLIDE)
        if u < 1 and self.prev is not None:
            off = int(round(W * (1 - u)))
            old = self.prev(t)[0]
            img = np.concatenate([old, img], axis=1)[:, W - off:2 * W - off]
            moving = True
        px[STAGE_Y:STAGE_Y + STAGE_H] = img
        return moving

    def _choose(self, s: LimnState, leds: dict, t: float) -> tuple[tuple, Page]:
        if s.klipper == 'offline':
            return ('down', 'offline'), self._scroller('no moonraker', S.GREY)
        if s.klipper != 'ready':
            return ('down', s.error), self._scroller(s.error or f'klipper {s.klipper}', S.AMBER)
        if self.ticker:
            words, color = self.ticker[0]
            if self.tick_at is None:
                self.tick_at = t
            if t - self.tick_at < (text(words).shape[1] + W) / SCROLL:
                return ('tick', self.tick_at), self._scroller(words, color, self.tick_at)
            self.ticker.popleft()
            self.tick_at = None
            if self.ticker:
                return self._choose(s, leds, t)
        if any(leds.get(f'ui_traffic_{c}') for c in ('red', 'yellow', 'green')):
            return ('change',), lambda t: self._change(leds, t)
        tag = leds.get('ui_tag')
        if tag in BUSY_TAG:
            return ('tag', tag), lambda t: self._tag(tag, t)
        icon = leds.get('ui_icon')
        if icon in S.ICON:
            return ('icon', icon), lambda t: self._icon(icon, _digit(leds), t)
        p = s.progress
        carried = _carried(leds)
        slides = [('clock', 20.0), ('limn', 3.0)]
        if p is not None:
            job = PurePosixPath(s.job).stem
            slides = [('pct', 5.0)] + ([('job', (text(job).shape[1] + W) / SCROLL)] if job else [])
            slides += [('tool', 4.0)] if carried else []
        elif carried:
            slides = [('tool', 10.0), ('clock', 4.0)]
        name, start = self._rotate(slides, t)
        pages = {
            'clock': lambda t: self._clock(t),
            'limn': lambda t: self._words('limn', S.WARM, breathe(t, 3.0, 0.4)),
            'pct': lambda t: self._percent(p or 0.0),
            'job': self._scroller(PurePosixPath(s.job).stem, S.AMBER, start + SLIDE),
            'tool': lambda t: self._tool(carried, leds, s, t),
        }
        return (name,), pages[name]

    def _rotate(self, slides: list[tuple[str, float]], t: float) -> tuple[str, float]:
        '''-> (the slide now, when it started).'''
        names, since = self.rotation
        if tuple(n for n, _ in slides) != names:
            self.rotation = names, since = tuple(n for n, _ in slides), t
        period = sum(d for _, d in slides)
        u = (t - since) % period
        start = t - u
        for name, d in slides:
            if u < d:
                return name, start
            u -= d
            start += d
        return slides[0][0], start

    # The pages: t -> (7 x 16 x 3, moving)
    def _scroller(self, words: str, color, start: float = 0.0, loop: bool = True) -> Page:
        m = text(words)

        def page(t):
            img = np.zeros((STAGE_H, W, 3))
            span = m.shape[1] + W
            x = W - int((t - start) * SCROLL) % span if loop else W - int((t - start) * SCROLL)
            over(img, m, x, 0, color)
            return img, True
        return page

    def _words(self, words: str, color, level: float = 1.0) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        m = text(words)
        over(img, m, (W - m.shape[1]) // 2, 0, np.multiply(color, level))
        return img, True

    def _clock(self, t: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        now = time.localtime()
        hh, mm = small(f'{now.tm_hour:02d}'), small(f'{now.tm_min:02d}')
        over(img, hh, 0, 1, np.multiply(S.AMBER, 0.6))
        over(img, mm, 9, 1, np.multiply(S.AMBER, 0.6))
        over(img, small(':'), 8, 1, np.multiply(S.GOLD, 0.5 * blink(time.time(), 1.0)))
        return img, False

    def _percent(self, p: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        n = min(99, int(p * 100))
        digits = str(n)
        x = 0 if len(digits) == 2 else 6
        for ch in digits:
            over(img, S.DIGITS[ch], x, 0, S.AMBER)
            x += 6
        over(img, small('%'), 13, 2, np.multiply(S.GOLD, 0.6))
        return img, False

    def _tool(self, tool: int | None, leds: dict, s: LimnState, t: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        if tool is None:
            return img, False
        state = leds.get(f'ui_tool_{tool}') or ('carried' if s.tag_ok else 'untagged')
        color, period = S.DIGIT.get(state, (S.WARM, 0))
        over(img, DIGIT_OF(tool), 1, 0, np.multiply(color, blink(t, period, 0.6) if period else 1.0))
        # The pen, its ink the tag's colour: a nib at col 8, the body to the edge
        ink = _ink((s.tools.get(str(tool)) or {}).get('color'))
        body = np.multiply(ink, 0.55) if ink is not None else np.multiply(S.AMBER, 0.25)
        img[2:5, 10:16] = body
        img[2, 10:16] = img[4, 10:16] = body * 0.6
        img[3, 9] = np.multiply(S.WARM, 0.5)
        img[3, 8] = ink if ink is not None else np.multiply(S.AMBER, 0.5)
        return img, bool(period)

    def _icon(self, icon: str, digit: tuple[int, str] | None, t: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        shape, color, period = S.ICON[icon]
        level = breathe(t, period, 0.45) if period else 1.0
        a = S.ICONS[shape]
        x = 1 if digit else (W - a.shape[1]) // 2
        over(img, layer(a, '#'), x, 0, np.multiply(color, level))
        over(img, layer(a, '+'), x, 0, np.multiply(color, 0.3 * level))
        if digit:
            dcolor, dperiod = S.DIGIT.get(digit[1], (S.WARM, 0))
            over(img, DIGIT_OF(digit[0]), 10, 0, np.multiply(dcolor, blink(t, dperiod, 0.6) if dperiod else 0.8))
        return img, bool(period) or bool(digit and S.DIGIT.get(digit[1], (0, 0))[1])

    def _change(self, leds: dict, t: float) -> tuple[np.ndarray, bool]:
        '''A tool change: the target's number, chevrons toward or off the dock, the traffic light.'''
        img = np.zeros((STAGE_H, W, 3))
        d = _digit(leds)
        if d:
            over(img, DIGIT_OF(d[0]), 1, 0, np.multiply(S.BLUE, breathe(t, 1.2, 0.45)))
        red, yellow, green = (leds.get(f'ui_traffic_{c}') for c in ('red', 'yellow', 'green'))
        lights = ((1, S.RED, red), (3, S.YELLOW, yellow), (5, S.GREEN, green))
        for y, color, on in lights:
            level = 0.06 if not on else (blink(t, 0.6) if on == 'blink' else 1.0)
            img[y, 13:15] = np.multiply(color, max(0.06, level))
        x, y = grid(5, 7)
        if red == 'on' or yellow:       # toward the holder, quicker at it
            u = (t * (3 if yellow else 1.5)) % 1
            tip = 0.5 + 3.5 * u
            m = segment(x, y, (tip - 2, 1.5), (tip, 3.5), 1) + segment(x, y, (tip, 3.5), (tip - 2, 5.5), 1)
            over(img, np.clip(m, 0, 1), 7, 0, S.BLUE, 0.9 * math.sin(math.pi * u))
        elif green == 'blink':          # off it
            u = (t * 1.5) % 1
            tip = 4.5 - 3.5 * u
            m = segment(x, y, (tip + 2, 1.5), (tip, 3.5), 1) + segment(x, y, (tip, 3.5), (tip + 2, 5.5), 1)
            over(img, np.clip(m, 0, 1), 7, 0, S.GREEN, 0.9 * math.sin(math.pi * u))
        return img, True

    def _tag(self, tag: str, t: float) -> tuple[np.ndarray, bool]:
        '''The tag reader: a card, its waves going out (reading cyan, writing gold), coming in
        (listening for a pen held to it), a check or a cross.'''
        img = np.zeros((STAGE_H, W, 3))
        card = S.ICONS['tag']
        looks = {'reading': (S.CYAN, 1.2), 'writing': (S.GOLD, 1.2), 'listening': (S.TEAL, -0.5),
                 'scanned': (S.CYAN, 2.5), 'taken': (S.GREEN, 0), 'ok': (S.GREEN, 0), 'late': (S.ORANGE, 0)}
        color, speed = looks[tag]
        level = blink(t, 0.25, 0.5) * 0.6 + 0.4 if tag == 'scanned' else 1.0
        over(img, layer(card, '#'), 1, 1, np.multiply(color, 0.8 * level))
        chip = 0.4 + 0.6 * blink(t, 0.3) if tag == 'writing' else 0.6
        over(img, layer(card, '+'), 1, 1, S.WARM, chip)
        x, y = grid(10, STAGE_H)
        if speed:
            for k in range(3):
                r = ((t * speed * 3 + k * 3) % 9)
                fade = math.sin(math.pi * r / 9)
                over(img[:, 6:], arc(x, y, (-1.0, 3.5), r + 0.5, 1.0, 0.9), 0, 0, color, fade)
        elif tag in ('taken', 'ok'):
            over(img[:, 6:], layer(S.CHECK, 'c'), 1, 0, S.GREEN)
        else:
            m = segment(x, y, (2, 1.5), (6, 5.5), 1) + segment(x, y, (6, 1.5), (2, 5.5), 1)
            over(img[:, 6:], np.clip(m, 0, 1), 0, 0, S.ORANGE, blink(t, 0.5))
        return img, True


def _ink(color: str | None) -> np.ndarray | None:
    '''A tag's '#rrggbb' as LED colour: lifted so dark inks still show, None: no colour.'''
    if not color or len(color.lstrip('#')) != 6:
        return None
    rgb = (np.array([int(color.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]) / 255) ** 1.6
    return np.clip(rgb + max(0.0, 0.3 - rgb.max()) * np.array([1.0, 0.8, 0.6]), 0, 1)     # black: a warm grey
