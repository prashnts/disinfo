'''limn's UI on one 16x16 matrix (v3, 2026-11-28: maintenance stripes, no XYZ row, the rail at the bottom):

    SSSSSSS.KKKKK.LL   S  the sign: red octagon stop; filled triangle, the ! dark: yellow a warning,
    SSSSSSS.KKKKK.LL      amber look here / it waits on you; rounded box fine (green), busy (blue,
    SSSSSSS.KKKKK.LL      its edge marching), plotting (it fills)
    SSSSSSS.KKKKK.LL   K  the key, only when it acts: the pinion's dowel in the plate's slot, along it
    SSSSSSS.KKKKK.LL      open (teal), turned 90° anticlockwise across it locked (gold), grey not known;
    SSSSSSS.......LL      gone KEY_REST s after it turned (not at the start)
    ..............LL   L  the head's load cell: force up the columns; an arrow down on a touch, a dot
    ................      scanning while it tares, a blue tip armed, warm on top while touching
    PPPPPPPPPPPPPPPP   P  the stage, 16 x 7: one page at a time sliding in: the touch pads, messages
    ...                   scrolling by, a tool change, the tag reader, an activity, the carried tool,
    PPPPPPPPPPPPPPPP      its pen and its name, a plot's percent and file, a live plot's phase
    RRRRRRRRRRRRRRRR   R  the rail, the bottom row: marches while busy, fills with a plot's progress, a
                          touch ripples it, a touch pad's hold fills it

Calm and unchanged for IDLE_AFTER s, only the sign stays on, dimmed: the panel is on.

Maintenance (the limn ext's maintenance.py; the level from its file, read off the disk): stripes over
the top rows and a dark row under them, above all (styles.MAINT): dev teal, warm amber pulsing while
the motors are on; locked violet, marching slowly; offline red, thick with rounded ends. A calibration
shows as dev. The load cell's column starts under them. A sign that says something (all but fine,
ready) is drawn over them, in a dark ring round its shape; a warning or stop turns them its colour; a calm
one is left out, a :) on the stage says all is fine. Asleep, the stripes grow to IDLE_ROWS.
The key, when it acts, over them too. The held warning of missing holders isn't shown (the stripes say
it), nor offline's down Klipper. Idle and at night the stripes stay on, dimmed.
'''
import math
import time

from collections import deque
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Callable

import numpy as np

from . import styles as S
from .buttons import ButtonsUI
from .draw import arc, blink, breathe, ease, grid, layer, mix, over, segment, small, text

W = H = 16
KEY_BOX = (8, 0, 5)         # x, y, size
LOAD_X, LOAD_END = 14, 7    # 2 columns, down to row 6
RAIL_ROW = 15
STAGE_Y, STAGE_H = 8, 7
TOOLS = (41, 42, 43, 44, 45)
SLIDE = 0.35                # s a page slides in
SIGN_FADE = 0.3
KEY_TURN = 0.8              # s the dowel takes to turn
KEY_REST, KEY_FADE = 5.0, 1.0      # s the key shows after it turned, then fades out
SCROLL = 18.0               # px/s, text going by
TOUCH_SHOW = 0.7            # s the touch arrow shows
IDLE_AFTER = 300.0          # s calm and unchanged before only the sign stays
IDLE_LEVEL, IDLE_FADE = 0.5, 1.5
BUSY_TAG = ('reading', 'writing', 'listening', 'scanned', 'taken', 'late', 'ok')
NIGHT_LEVEL = 0.25          # the stripes at night (all else dark)
STRIPE_ON, STRIPE_GAP = 1, 2    # px lit, px dark along a row (sharp 45°)
IDLE_ROWS = 4               # the stripes' rows while idle (taller: they're all there is)
CALM = ('ok', 'none', 'ready', 'quiet')     # signs that stay under the stripes
WARNINGS = {'warn': 'TRIANGLE', 'attention_fast': 'TRIANGLE', 'attention': 'TRIANGLE', 'attention_slow': 'TRIANGLE',
            'waiting': 'TRIANGLE', 'prompt': 'TRIANGLE', 'drying_1': 'TRIANGLE', 'drying_2': 'TRIANGLE',
            'drying_3': 'TRIANGLE', 'error_new': 'OCTAGON', 'error': 'OCTAGON', 'down': 'OCTAGON'}
BUSY = ('busy_approach', 'busy_engage', 'busy_leave', 'working', 'reading', 'writing', 'waiting',
        'prompt', 'success', 'attention_fast', 'attention', 'attention_slow', 'error_new')

Page = Callable[[float], tuple[np.ndarray, bool]]       # t -> (7 x 16 x 3, moving)


@dataclass
class LimnState:
    '''What the panel shows. leds: printer.limn.leds ({part: STATE}, leds.py); key: locked,
    unlocked, None: not known (_K_STATE); pos: X, Y and Z's nearness to the paper 0..1, None: not
    homed; progress: a plot's 0..1, None: none; printing: a plot runs or is paused; klipper:
    webhooks.state, or 'offline' without Moonraker; prompt: a macro asks for you (_UI); demo:
    _UI's demo count (UI_DEMO); message: M117's; error: Klipper's state message; lit: limn.lit
    (the load cell); tools: limn.tools (holder -> its tag); tag_ok: the carried tool's tag read;
    job: the file plotting; night: lights off (dark); phase: a live plot's (plot/live.py, _UI live), '' none: it plots like a
    print (the sign, the rail, the slides); buttons: the touch pads.'''
    leds: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    pos: tuple[float, float, float] | None = None
    progress: float | None = None
    printing: bool = False
    klipper: str = 'ready'
    prompt: bool = False
    demo: int | None = None
    message: str = ''
    error: str = ''
    lit: dict | None = None
    tools: dict = field(default_factory=dict)
    tag_ok: bool = False
    job: str = ''
    phase: str = ''
    buttons: ButtonsUI | None = None
    changed_at: float = 0.0
    night: bool = False                     # _UI.night: limn's lights off (NIGHT / WAKE): the panel dark
    maint: str = 'off'                      # the maintenance level: off, dev, locked, offline
    calibrating: bool = False               # a calibration runs (limn.maintenance): dev's stripes
    motors: bool = False                    # a stepper enabled (stepper_enable)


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


def _maint(s: LimnState) -> str | None:
    '''The stripes' level, None: none.'''
    return s.maint if s.maint in S.MAINT else ('dev' if s.calibrating else None)


def _held_warn(leds: dict) -> bool:
    '''warn only for missing holders (the persistent one): not a bad tag, not a full sheet.'''
    return leds.get('ui_tag') != 'error' and leds.get('ui_icon') != 'paper'


def _warning_color(kind: str):
    if WARNINGS.get(kind) == 'OCTAGON':
        return S.RED
    if kind.startswith('drying_'):
        return (S.AMBER, S.ORANGE, S.RED)[int(kind[-1]) - 1]
    return S.WARN if kind == 'warn' else S.AMBER


def _dilate(m: np.ndarray) -> np.ndarray:
    '''A mask and the ring of pixels round it (8 neighbours).'''
    p = np.pad(m, 1)
    out = np.zeros_like(m)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out = np.maximum(out, p[dy:dy + m.shape[0], dx:dx + m.shape[1]])
    return out


@dataclass
class Layout:
    '''The rows the stripes take (their dark row too): the load cell's column starts under them.'''
    band: int = 0

    @property
    def load_y(self) -> int:
        return self.band

    @property
    def load_h(self) -> int:
        return LOAD_END - self.band


def _pads_active(b: ButtonsUI | None, t: float) -> bool:
    return bool(b) and (b.pad is not None or b.mode != 'main' or t - b.fired_at < 1.0
                        or t - b.refused_at < 1.0)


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
        self.pace = None                          # (t, p): a plot's progress when its clock started
        self.ticker: deque = deque(maxlen=4)      # (text, colour), the head scrolling since tick_at
        self.tick_at = None
        self.seen: dict | None = None             # what the events were last
        self.idle = (False, -1e9)                 # asleep, since
        self.lay = Layout()
        self.smile = False

    def __call__(self, s: LimnState, t: float | None = None) -> tuple[np.ndarray, bool]:
        t = time.monotonic() if t is None else t
        px = np.zeros((H, W, 3))
        leds = s.leds if s.klipper == 'ready' else {}
        level = _maint(s)
        self._events(s, leds, t)
        kind = self._kind(s, leds, level)
        self.lay = Layout(S.MAINT[level][1] + 1 if level else 0)
        self.smile = bool(level) and kind in ('ok', 'none')     # all fine, the sign under the stripes: :) instead
        if s.night:                 # lights off: only the stripes, dim
            px[0:self.lay.band] = self._stripe_img(level, s, t)[0] * NIGHT_LEVEL if level else 0
            return np.clip(px, 0, 1), False
        moving = self._sign(px, s, leds, kind, t)
        sign = px[0:6, 0:7].copy()
        moving |= self._load(px, s, t)
        moving |= self._rail(px, s, leds, kind, t)
        moving |= self._stage(px, s, leds, t)
        striped = bool(level) and self._stripes(px, s, level, kind, sign, t)
        moving |= striped
        moving |= self._key(px, s, t)           # over all, when it acts
        # Idle: only the sign (and the stripes), dimmed
        calm = s.klipper == 'ready' and s.progress is None and kind not in BUSY and not _pads_active(s.buttons, t)
        asleep = calm and t - s.changed_at > IDLE_AFTER
        if asleep != self.idle[0]:
            self.idle = (asleep, t)
        f = min(1.0, (t - self.idle[1]) / IDLE_FADE)
        f = f if asleep else 1 - f
        if f > 0:
            only = np.zeros_like(px)
            only[0:6, 0:7] = sign
            if level:               # taller stripes, the sign over them as awake; all fine: the :)
                self._stripes(only, s, level, kind, sign, t, rows=max(IDLE_ROWS, S.MAINT[level][1]))
                if self.smile:
                    only[STAGE_Y:STAGE_Y + STAGE_H] = self._smile()[0]
            px = px * (1 - f) + only * IDLE_LEVEL * f
            moving = True if f < 1 else self._sign_moves(kind) or striped
        return np.clip(px, 0, 1), moving

    # Maintenance: the stripes over the top rows (and a warning sign over them)
    def _stripe_img(self, level: str, s: LimnState, t: float, color=None, rows: int | None = None
                    ) -> tuple[np.ndarray, bool]:
        '''(band x 16 x 3, pulsing): sharp 45° stripes, STRIPE_ON lit STRIPE_GAP dark, then a dark row.'''
        base, own, march, lvl = S.MAINT[level]
        rows = rows or own
        pulsing = level == 'dev' and s.motors
        if pulsing:
            base, lvl = S.MAINT_MOVING, 0.9
        y, x = np.mgrid[0:rows, 0:W]
        k = (x + y - int(t * march)) % (STRIPE_ON + STRIPE_GAP)
        m = (k < STRIPE_ON).astype(float)
        if rows >= 3 and STRIPE_ON > 1:     # thick: the bottom's acute corner dimmed, a rounded end
            m[-1][k[-1] == 0] = 0.3
        if pulsing:                 # a pulse along them, every ~2 s
            c = (t * 14) % (W + 14) - 7
            m = m * (0.35 + 0.65 * np.exp(-((x - c) / 3.0) ** 2))
        img = np.zeros((rows + 1, W, 3))
        img[:rows] = (m * lvl)[..., None] * np.asarray(base if color is None else color, float)
        return img, pulsing

    def _stripes(self, px, s: LimnState, level: str, kind: str, sign: np.ndarray, t: float,
                 rows: int | None = None) -> bool:
        shape = WARNINGS.get(kind)
        img, moving = self._stripe_img(level, s, t, _warning_color(kind) if shape else None, rows)
        band = img.shape[0]
        px[0:band] = img
        if kind in CALM:            # a calm sign says nothing the stripes don't: gone, not cut in half
            px[band:6, 0:7] = 0
        else:                       # the sign over them, a dark ring round its shape
            art = getattr(S, shape or 'ROUNDED')
            ring = _dilate(np.pad(layer(art, 'Of!'), ((0, 1), (0, 1))))[:band] > 0
            top = np.zeros((band, 8, 3))
            top[:, :7] = sign[:band]
            px[0:band, 0:8][ring] = top[ring]
        return moving

    # What happened: the ticker says it once
    def _events(self, s: LimnState, leds: dict, t: float):
        now = {'message': s.message, 'tag': leds.get('ui_tag'), 'icon': leds.get('ui_icon'), 'job': s.job,
               'phase': s.phase, 'maint': s.maint}
        seen, self.seen = self.seen, now
        if seen is None:
            return
        if s.message and s.message != seen['message']:
            self.say(s.message, S.WARM)
        if now['tag'] != seen['tag'] and now['tag'] in ('error', 'late', 'listening'):
            self.say(S.TAG_SAYS[now['tag']], S.ORANGE if now['tag'] != 'listening' else S.TEAL)
        if now['icon'] != seen['icon'] and now['icon'] in S.SAYS:
            self.say(S.SAYS[now['icon']], S.ICON[now['icon']][1])
        if s.phase != seen['phase'] and s.phase in S.PHASE_SAYS:
            self.say(S.PHASE_SAYS[s.phase], S.CYAN)
        if s.job and s.job != seen['job']:
            self.say('plot ' + PurePosixPath(s.job).stem, S.AMBER)
        if s.maint != seen['maint'] and s.maint in S.MAINT_SAYS:
            self.say(S.MAINT_SAYS[s.maint], S.MAINT.get(s.maint, (S.WARM,))[0])

    def say(self, words: str, color=S.WARM):
        if not self.ticker or self.ticker[-1][0] != words:
            self.ticker.append((words, color))

    # The sign
    def _kind(self, s: LimnState, leds: dict, level: str | None = None) -> str:
        if s.klipper != 'ready':    # offline maintenance: expected, no sign
            return 'quiet' if level == 'offline' else 'offline' if s.klipper == 'offline' else 'down'
        if s.prompt:
            return 'prompt'
        kind = leds.get('ui_alert') or 'none'
        if level and kind == 'warn' and _held_warn(leds):
            kind = 'ok'             # the stripes say it
        if s.phase and kind in ('none', 'ok', 'ready'):     # a live plot isn't a print to Klipper
            kind = 'plotting'
        return 'writing' if kind == 'reading' and leds.get('ui_tag') == 'writing' else kind

    def _sign_moves(self, kind: str) -> bool:
        return kind not in ('ok', 'none')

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
        if kind in (None, 'quiet'):
            return img, False

        def shape(a, line, fill, mark=None, mark_level=1.0, level=1.0):
            over(img, layer(a, 'f!'), 0, 0, np.multiply(fill, level))
            over(img, layer(a, 'O'), 0, 0, np.multiply(line, level))
            if mark is not None:
                over(img, layer(a, '!'), 0, 0, mark, mark_level * level)

        def sign(a, color, level):
            '''Filled, its ! left dark: the best contrast.'''
            over(img, layer(a, 'Of'), 0, 0, np.multiply(color, level))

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
            sign(S.TRIANGLE, (S.AMBER, S.ORANGE, S.RED)[n - 1], 0.45 + 0.55 * blink(t, (1.2, 0.8, 0.4)[n - 1]))
            return img, True
        # warn: yellow, the default warning; the rest amber: look here, it waits on you
        looks = {'warn': (S.WARN, 0), 'attention_fast': (S.AMBER, 0.3), 'attention': (S.AMBER, 0.6),
                 'attention_slow': (S.AMBER, 1.2), 'waiting': (S.AMBER, 0), 'prompt': (S.AMBER, 0)}
        if kind in looks:
            color, period = looks[kind]
            level = 0.45 + 0.55 * blink(t, period, 0.65) if period else breathe(t, 2.4 if kind == 'warn' else 2.0, 0.45)
            sign(S.TRIANGLE, np.multiply(color, 0.85), level)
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

    # The key: the pinion's dowel in the tool plate's slot (notebooks/key-lock). Open: along the
    # slot, horizontal; locking turns it 90° anticlockwise (screen y is down: to -90°)
    def _key(self, px, s: LimnState, t: float) -> bool:
        want = {'locked': -90.0, 'unlocked': 0.0}.get(s.key, -45.0)
        a0, a1, since = self.key
        if a1 is None:          # not shown from the start: only when it turns
            a0, a1, since = want, want, t - KEY_TURN - KEY_REST - KEY_FADE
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
        over(img, segment(x, y, (0.5, c), (n - 0.5, c), 1.0), 0, 0, (0.03, 0.035, 0.08))       # the slot
        over(img, arc(x, y, (c, c), 2.0, 0.7), 0, 0, (0.20, 0.09, 0.015))                    # the pinion
        th = math.radians(angle)
        d = (2.0 * math.cos(th), 2.0 * math.sin(th))
        locked = min(1.0, max(0.0, -angle / 90))
        color = mix(S.KEY['unlocked'], S.KEY['locked'], locked) if s.key else np.array(S.KEY[None])
        flash = max(0.0, 1 - (t - since - KEY_TURN) / 0.4) if t - since > KEY_TURN else 0.0
        bar = segment(x, y, (c - d[0], c - d[1]), (c + d[0], c + d[1]), 1.0)
        over(img, bar, 0, 0, np.clip(color * (0.8 + 0.6 * flash), 0, 1))
        rest = t - since - KEY_TURN - KEY_REST
        gone = min(1.0, max(0.0, rest / KEY_FADE))
        if gone < 1:                # its box, and a dark ring round it over the stripes
            a = 1 - gone
            px[y0:min(self.lay.band, y0 + n + 1), x0 - 1:x0 + n + 1] *= 1 - a
            px[y0:y0 + n, x0:x0 + n] = px[y0:y0 + n, x0:x0 + n] * (1 - a) + img * a
        return u < 1 or flash > 0 or 0 < gone < 1

    # The load cell (limn.lit)
    def _load(self, px, s: LimnState, t: float) -> bool:
        lit, y0, lh = s.lit, self.lay.load_y, self.lay.load_h
        if not lit or not lit.get('connected'):
            px[y0 + lh - 1, LOAD_X:LOAD_X + 2] = np.multiply(S.GREY, 0.3)
            return False
        n, held = lit.get('touches'), bool(lit.get('touch'))
        # a new touch: the counter, else the flag's rising edge
        if (n is not None and self.touches is not None and n != self.touches) or (held and not self.held):
            self.touch_at = t
        self.touches, self.held = n, held
        g = max(0.0, lit.get('grams') or 0.0)
        self.grams += (g - self.grams) * 0.35
        level = lh * math.log1p(self.grams / 8) / math.log1p(600 / 8)       # 600 g full
        col = np.zeros((lh, 3))
        for j in range(lh):
            a = min(1.0, max(0.0, level - j))
            col[lh - 1 - j] = mix(S.DIM, mix(S.AMBER, S.YELLOW, j / (lh - 1)), a * 0.85)
        if held:
            col[0] = S.WARM
        elif lit.get('armed') and level < lh - 1:
            col[0] = np.multiply(S.BLUE, 0.35)
        taring = bool(lit.get('taring'))
        if taring:
            pos = (lh - 1) / 2 * (1 + math.sin(t * 7))
            for j in range(lh):
                col[j] = mix(col[j], S.GOLD, max(0.0, 1 - abs(j - pos)))
        px[y0:y0 + lh, LOAD_X:LOAD_X + 2] = col[:, None]
        # A touch: an arrow comes down onto the paper (over the gap), then fades
        dt = t - self.touch_at
        if dt < TOUCH_SHOW:
            y = int(round(-5 + lh * ease(dt / 0.3)))
            fade = 1.0 if dt < 0.45 else 1 - (dt - 0.45) / (TOUCH_SHOW - 0.45)
            region = px[y0:y0 + lh, LOAD_X - 1:LOAD_X + 2]
            region *= 1 - 0.8 * fade
            over(region, S.ARROW, 0, y, S.WARM, fade)
        return taring or dt < TOUCH_SHOW or abs(g - self.grams) > 0.5

    # The rail: a pad's hold, a plot's progress, else a march while busy; a touch ripples it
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
        b = s.buttons
        if b and b.pad is not None and b.hold < 1:
            a = np.clip(b.hold * W - i, 0, 1)[:, None]
            row = np.asarray(S.DIM) * (1 - a) + np.multiply(S.WARM, 0.6) * a
            moving = True
        elif b and t - b.fired_at < 0.6:
            row = np.tile(np.multiply(S.GREEN, 0.6 * (1 - (t - b.fired_at) / 0.6)), (W, 1))
            moving = True
        elif b and t - b.refused_at < 0.6:
            row = np.tile(np.multiply(S.ORANGE, 0.5 * blink(t - b.refused_at, 0.2)), (W, 1))
            moving = True
        elif p is not None:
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
        if _pads_active(s.buttons, t):
            b = s.buttons
            return ('pads', b.mode, b.pad), lambda t: self._pads(b, leds, t)
        if s.klipper == 'offline':
            return ('down', 'offline'), self._scroller('no moonraker', S.GREY)
        if s.klipper != 'ready':        # offline maintenance: expected, said calmly
            color = np.multiply(S.RED, 0.6) if s.maint == 'offline' else S.AMBER
            return ('down', s.error), self._scroller(s.error or f'klipper {s.klipper}', color)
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
        left = self._left(p, t)
        carried = _carried(leds)
        name = ((s.tools.get(str(carried)) or {}).get('name') or '') if carried else ''
        job = PurePosixPath(s.job).stem
        phase = S.PHASE_SAYS.get(s.phase, s.phase)
        if phase and name and s.phase in ('prime', 'xy', 'draw'):
            phase = f'{phase} {name}'
        if p is not None:
            slides = [('pct', 5.0)] + ([('left', 4.0)] if left is not None else [])
            slides += [('phase', (text(phase).shape[1] + W) / SCROLL)] if phase else []
            slides += [('job', (text(job).shape[1] + W) / SCROLL)] if job else []
            slides += [('tool', 4.0)] if carried else []
        elif carried:
            slides = [('tool', 15.0)] + ([('pen', (text(name).shape[1] + W) / SCROLL)] if name else [])
        else:
            slides = [('smile' if self.smile else 'blank', 180.0), ('limn', 3.0)]
        slide, start = self._rotate(slides, t)
        pages = {
            'blank': lambda t: (np.zeros((STAGE_H, W, 3)), False),
            'smile': lambda t: self._smile(),
            'limn': lambda t: self._words('limn', S.WARM, breathe(t - start, 3.0, 0.0)),
            'pct': lambda t: self._percent(p or 0.0),
            'left': lambda t: self._clock(left or 0.0),
            'job': self._scroller(job, S.AMBER, start + SLIDE),
            'phase': self._scroller(phase, S.CYAN, start + SLIDE),
            'pen': self._scroller(name, S.WARM, start + SLIDE),
            'tool': lambda t: self._tool(carried, leds, s, t),
        }
        return (slide,), pages[slide]

    def _left(self, p: float | None, t: float) -> float | None:
        '''Seconds left of a plot at its pace so far: from the first progress past 0 (a live plot's
        mesh and pick come before), once it has gone 2/64 and a minute. None: no plot, or too soon.'''
        if p is None:
            self.pace = None
            return None
        if self.pace is None or p < self.pace[1] or (self.pace[1] <= 0 < p):
            self.pace = (t, p)          # a plot starts, or a new one (its progress went back)
        t0, p0 = self.pace
        if p - p0 < 2 / 64 or t - t0 < 60 or p >= 1:
            return None
        return (t - t0) * (1 - p) / (p - p0)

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
    def _scroller(self, words: str, color, start: float = 0.0) -> Page:
        m = text(words)

        def page(t):
            img = np.zeros((STAGE_H, W, 3))
            x = W - int((t - start) * SCROLL) % (m.shape[1] + W)
            over(img, m, x, 0, color)
            return img, True
        return page

    def _words(self, words: str, color, level: float = 1.0) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        m = text(words)
        over(img, m, (W - m.shape[1]) // 2, 0, np.multiply(color, level))
        return img, True

    def _smile(self) -> tuple[np.ndarray, bool]:
        '''All fine, said on the stage when the stripes hide the sign.'''
        img = np.zeros((STAGE_H, W, 3))
        over(img, layer(S.SMILE, '#'), (W - S.SMILE.shape[1]) // 2, 1, np.multiply(S.GREEN, 0.45))
        return img, False

    def _percent(self, p: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        digits = str(min(99, int(p * 100)))
        x = 0 if len(digits) == 2 else 6
        for ch in digits:
            over(img, S.DIGITS[ch], x, 0, S.AMBER)
            x += 6
        over(img, small('%'), 13, 2, np.multiply(S.GOLD, 0.6))
        return img, False

    def _clock(self, sec: float) -> tuple[np.ndarray, bool]:
        '''Time left as h:mm in the small font, centred.'''
        m = int(round(sec / 60))
        img = np.zeros((STAGE_H, W, 3))
        g = small(f'{min(9, m // 60)}:{m % 60:02d}')
        over(img, g, (W - g.shape[1]) // 2, 1, S.CYAN)
        return img, False

    def _tool(self, tool: int | None, leds: dict, s: LimnState, t: float) -> tuple[np.ndarray, bool]:
        img = np.zeros((STAGE_H, W, 3))
        if tool is None:
            return img, False
        state = leds.get(f'ui_tool_{tool}') or ('carried' if s.tag_ok else 'untagged')
        color, period = S.DIGIT.get(state, (S.WARM, 0))
        over(img, DIGIT_OF(tool), 10, 0, np.multiply(color, blink(t, period, 0.6) if period else 1.0))
        # The pen, its ink the tag's colour: the body from the edge, the nib at col 7 pointing at the digit
        ink = _ink((s.tools.get(str(tool)) or {}).get('color'))
        body = np.multiply(ink, 0.55) if ink is not None else np.multiply(S.AMBER, 0.25)
        img[2:5, 0:6] = body
        img[2, 0:6] = img[4, 0:6] = body * 0.6
        img[3, 6] = np.multiply(S.WARM, 0.5)
        img[3, 7] = ink if ink is not None else np.multiply(S.AMBER, 0.5)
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

    def _pads(self, b: ButtonsUI, leds: dict, t: float) -> tuple[np.ndarray, bool]:
        '''The touch pads: what the pad held will do (its hold fills the rail), dock mode's choice.'''
        img = np.zeros((STAGE_H, W, 3))
        fired = t - b.fired_at < 1.0
        refused = t - b.refused_at < 1.0
        color = S.GREEN if fired else (S.ORANGE if refused else S.WARM)
        level = 1.0 if fired or refused or b.hold >= 1 else 0.45 + 0.4 * b.hold
        action = b.action if b.pad is not None or fired or refused else ('dock' if b.mode == 'dock' else None)
        if action == 'pick' and b.tool:
            over(img, DIGIT_OF(b.tool), 1, 0, np.multiply(S.BLUE if not (fired or refused) else color, level))
            over(img, layer(S.ICONS['dock'], '#'), 8, 0, np.multiply(color, level))
        elif action == 'undock':
            over(img, layer(S.ICONS['undock'], '#'), 1, 0, np.multiply(color, level))
            if b.tool:
                over(img, DIGIT_OF(b.tool), 10, 0, np.multiply(S.WARM, 0.6))
        elif action == 'dock':
            a = layer(S.ICONS['dock'], '#')
            over(img, a, (W - a.shape[1]) // 2, 0, np.multiply(S.BLUE, breathe(t, 1.6, 0.4)))
        elif action in S.ICONS:
            a = layer(S.ICONS[action], '#')
            over(img, a, (W - a.shape[1]) // 2, 0, np.multiply(color, level))
        return img, True

    def _change(self, leds: dict, t: float) -> tuple[np.ndarray, bool]:
        '''A tool change: the target's number, chevrons toward or off the dock, the traffic light.'''
        img = np.zeros((STAGE_H, W, 3))
        d = _digit(leds)
        if d:
            over(img, DIGIT_OF(d[0]), 1, 0, np.multiply(S.BLUE, breathe(t, 1.2, 0.45)))
        red, yellow, green = (leds.get(f'ui_traffic_{c}') for c in ('red', 'yellow', 'green'))
        for y, color, on in ((1, S.RED, red), (3, S.YELLOW, yellow), (5, S.GREEN, green)):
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
