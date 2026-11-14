'''limn's UI on one 16x16 matrix, ported from the 8x4 pHAT (limn docs/leds.md):

    AAAA.XXXXXX.TTTT   A  alert 4x4, the machine's mood; spinners go round its edge
    AAAA.YYYYYY.TTTT   X Y Z  where the head is, as bars (Z: longer the lower, the pen near the paper)
    AAAA.ZZZZZZ.TTTT   K  the toolchanger's key: red locked, green open
    AAAA.KKKKKK.TTTT   T  the tag reader
    ................
    SSSSSSSSSSSS..RR   S  the stage, one thing at a time: the tool's number (5x7)
    SSSSSSSSSSSS..RR      or an icon (leds.cfg's 5x4 shapes, twice the size)
    SSSSSSSSSSSS....
    SSSSSSSSSSSS..YY   R Y G  the tool change's traffic light
    SSSSSSSSSSSS..YY
    SSSSSSSSSSSS....
    SSSSSSSSSSSS..GG
    SSSSSSSSSSSS..GG
    SSSSSSSSSSSS....
    ................
    PPPPPPPPPPPPPPPP   P  a plot's progress, 32 half steps
'''
import time

from dataclasses import dataclass, field

import numpy as np

from . import styles
from .effects import Effect

W = H = 16
ALERT = (0, 0, 4, 4)        # x, y, w, h
BARS = (5, 0, 6)            # x, first row, length: X Y Z K rows 0-3
TAG = (12, 0, 4, 4)
STAGE = (0, 5, 12, 9)
TRAFFIC = {'red': (14, 5), 'yellow': (14, 8), 'green': (14, 11)}
PROGRESS_ROW = 15
STAGE_FADE = 0.4            # s, the stage's turns cross-fade (leds.cfg FADETIME)
PART_FADE = 0.3


@dataclass
class LimnState:
    '''What the panel shows. leds: printer.limn.leds ({part: STATE}, leds.py); pos: X, Y and Z's
    nearness to the paper, 0..1, None: not homed; key: locked, unlocked, None: not known;
    klipper: webhooks.state, or 'offline' without Moonraker; prompt: a macro asks for you (_UI).'''
    leds: dict[str, str] = field(default_factory=dict)
    pos: tuple[float, float, float] | None = None
    key: str | None = None
    progress: float | None = None
    klipper: str = 'ready'
    prompt: bool = False
    changed_at: float = 0.0


def ring(x: int, y: int, w: int, h: int) -> list[tuple[int, int]]:
    '''The edge of a box clockwise from its top left.'''
    top = [(x + i, y) for i in range(w)]
    right = [(x + w - 1, y + j) for j in range(1, h)]
    bottom = [(x + i, y + h - 1) for i in range(w - 2, -1, -1)]
    left = [(x, y + j) for j in range(h - 2, 0, -1)]
    return top + right + bottom + left


ALERT_RING = ring(*ALERT)


def bitmap(shape: str, scale: int = 1) -> np.ndarray:
    '''A '.'/1-9 shape ('|' between rows) -> levels 0..1 (h, w), each pixel scale x scale.'''
    rows = [[0.0 if c == '.' else int(c) / 9 for c in row] for row in shape.split('|')]
    a = np.array(rows)
    return np.kron(a, np.ones((scale, scale))) if scale > 1 else a


DIGITS = {k: bitmap(v) for k, v in styles.DIGITS.items()}
SHAPES = {k: bitmap(v, 2) for k, v in styles.SHAPE.items()}


class LimnView:
    '''(LimnState, t) -> (16x16x3 pixels, moving). Keeps what each part showed, to fade.'''

    def __init__(self):
        self.parts: dict[str, tuple] = {}       # part -> (key, since, previous key)

    def _fade(self, part: str, key, t: float, span: float) -> tuple[object, float]:
        '''-> (previous key, how far the fade from it is 0..1).'''
        k, since, prev = self.parts.get(part, (key, -1e9, None))
        if k != key:
            k, since, prev = key, t, k
            self.parts[part] = (k, since, prev)
        else:
            self.parts.setdefault(part, (k, since, prev))
        return prev, min(1.0, (t - since) / span)

    def __call__(self, s: LimnState, t: float | None = None) -> tuple[np.ndarray, bool]:
        t = time.monotonic() if t is None else t
        px = np.zeros((H, W, 3))
        moving = False
        leds = s.leds if s.klipper == 'ready' else {}

        moving |= self._alert(px, s, leds, t)
        moving |= self._bars(px, s)
        moving |= self._part(px, 'tag', leds.get('ui_tag'), styles.tag, TAG, t)
        for name, (x, y) in TRAFFIC.items():
            moving |= self._part(px, name, leds.get(f'ui_traffic_{name}'), styles.traffic,
                                 (x, y, 2, 2), t, prefix=name + '_')
        moving |= self._stage(px, leds, t)
        self._progress(px, s, leds)
        return px, moving

    # The parts
    def _alert(self, px, s: LimnState, leds: dict, t: float) -> bool:
        if s.klipper == 'offline':
            state = 'offline'
        elif s.klipper != 'ready':
            state = 'klipper_down'
        elif s.prompt:
            state = 'prompt'
        else:
            state = leds.get('ui_alert')
        prev, f = self._fade('alert', state, t, PART_FADE)
        img = self._alert_img(state, t)
        if f < 1:
            img = img * f + self._alert_img(prev, t) * (1 - f)
        x, y, w, h = ALERT
        px[y:y + h, x:x + w] = img
        e = styles.alert.get(state)
        return f < 1 or bool(e and e.moving)

    def _alert_img(self, state, t: float) -> np.ndarray:
        x, y, w, h = ALERT
        img = np.zeros((h, w, 3))
        e = styles.alert.get(state)
        if e is None:
            return img
        if e.kind == 'pattern':
            # 4 colours round the old 2x2: here round the 12 px edge, 3 px each, same speed
            for (i, j), c in zip(ALERT_RING, e.ring(t, len(ALERT_RING), per=3)):
                img[j - y, i - x] = c
        else:
            img[:] = e.color(t)
        return img

    def _bars(self, px, s: LimnState) -> bool:
        x0, y0, n = BARS
        for row, axis in enumerate('xyz'):
            far, near = (np.array(c) for c in styles.AXES[axis])
            track = np.maximum(near * 0.12, far)
            px[y0 + row, x0:x0 + n] = track
            if s.pos is not None:
                lit = s.pos[row] * n
                for i in range(n):
                    a = min(1.0, max(0.0, lit - i))
                    px[y0 + row, x0 + i] = track * (1 - a) + near * a
        k = styles.key.get(s.key)
        if k is not None:
            px[y0 + 3, x0:x0 + n] = k.color(0)
        return False

    def _part(self, px, name: str, state, looks: dict[str, Effect], box, t: float, prefix: str = '') -> bool:
        prev, f = self._fade(name, state, t, PART_FADE)
        x, y, w, h = box
        e, p = looks.get(prefix + str(state)), looks.get(prefix + str(prev))
        c = (e.color(t) if e else np.zeros(3)) * f + (p.color(t) * (1 - f) if p and f < 1 else 0)
        px[y:y + h, x:x + w] = c
        return f < 1 or bool(e and e.moving)

    def _stage_content(self, leds: dict):
        icon = leds.get('ui_icon')
        if icon:
            return ('icon', icon)
        for k, v in leds.items():
            if k.startswith('ui_tool_') and v:
                return ('digit', int(k[8:]) - 41, v)
        return None

    def _stage_img(self, content, t: float) -> tuple[np.ndarray, bool]:
        x, y, w, h = STAGE
        img = np.zeros((h, w, 3))
        if content is None:
            return img, False
        if content[0] == 'digit':
            _, n, state = content
            e = styles.digit.get(state)
            g = DIGITS.get(str(n % 10)) if e else None
            if g is None:
                return img, False
            gy, gx = (h - g.shape[0]) // 2, (w - g.shape[1]) // 2
            img[gy:gy + g.shape[0], gx:gx + g.shape[1]] = g[..., None] * e.color(t)
            return img, e.moving
        shape, tint, breath = styles.ICON.get(content[1], (None, None, 0))
        if shape is None:
            return img, False
        g = SHAPES[shape]
        level = 1.0
        if breath:
            # leds.cfg: max(0.5, a breath), it never goes dark
            level = max(0.5, Effect('breathing', breath, 0, np.ones((1, 3))).level(t))
        gy, gx = (h - g.shape[0]) // 2, (w - g.shape[1]) // 2
        img[gy:gy + g.shape[0], gx:gx + g.shape[1]] = g[..., None] * np.array(styles.TINT[tint]) * level
        return img, bool(breath)

    def _stage(self, px, leds: dict, t: float) -> bool:
        content = self._stage_content(leds)
        prev, f = self._fade('stage', content, t, STAGE_FADE)
        img, moving = self._stage_img(content, t)
        if f < 1:
            img = img * f + self._stage_img(prev, t)[0] * (1 - f)
        x, y, w, h = STAGE
        px[y:y + h, x:x + w] = img
        return moving or f < 1

    def _progress(self, px, s: LimnState, leds: dict):
        p = s.progress
        if p is None and leds.get('ui_progress'):
            p = int(leds['ui_progress'][1:]) / 8
        if p is None:
            return
        tint = np.array(styles.PROGRESS_TINT)
        steps = int(max(0.0, min(1.0, p)) * 2 * W)      # each LED half, then full
        for i in range(W):
            v = 1.0 if steps >= 2 * i + 2 else (0.4 if steps == 2 * i + 1 else 0.08)
            px[PROGRESS_ROW, i] = tint * v
