'''Raster helpers for the 16x16: masks (h, w) 0..1 laid over pixels in a colour, anti-aliased
strokes from distance fields, timing curves, and text in disinfo's bitocra7 (OFL, fonts/).'''
import math

from functools import lru_cache
from pathlib import Path

import numpy as np

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).parent / 'fonts' / 'bitocra7.bdf'     # 7 px: ascent 6, descent 1


def art(rows: str) -> np.ndarray:
    '''Pixel art, one row per line -> a (h, w) array of its characters.'''
    lines = [r.strip() for r in rows.strip().splitlines()]
    return np.array([list(r) for r in lines])


def layer(a: np.ndarray, chars: str) -> np.ndarray:
    '''The pixels of `a` that are any of `chars`, as a 0/1 mask.'''
    return np.isin(a, list(chars)).astype(float)


def over(px: np.ndarray, mask: np.ndarray, x: int, y: int, color, alpha: float = 1.0):
    '''Lays `color` over px where mask is, clipped to px.'''
    h, w = mask.shape
    x0, y0, x1, y1 = max(0, x), max(0, y), min(px.shape[1], x + w), min(px.shape[0], y + h)
    if x0 >= x1 or y0 >= y1 or alpha <= 0:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x, None] * min(1.0, alpha)
    px[y0:y1, x0:x1] = px[y0:y1, x0:x1] * (1 - m) + np.asarray(color, float) * m


def grid(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    '''Pixel centres of a w x h box: (x, y), each (h, w).'''
    y, x = np.mgrid[0:h, 0:w] + 0.5
    return x, y


def segment(x, y, a: tuple[float, float], b: tuple[float, float], width: float) -> np.ndarray:
    '''Coverage of a capsule from a to b, `width` wide, at points (x, y).'''
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    k = np.clip(((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
    d = np.hypot(x - ax - k * dx, y - ay - k * dy)
    return np.clip(width / 2 + 0.5 - d, 0, 1)


def arc(x, y, c: tuple[float, float], r: float, width: float, half_angle: float = math.pi) -> np.ndarray:
    '''Coverage of a ring (or the part of it within half_angle of +x) round c.'''
    dx, dy = x - c[0], y - c[1]
    cov = np.clip(width / 2 + 0.5 - np.abs(np.hypot(dx, dy) - r), 0, 1)
    if half_angle < math.pi:
        cov = cov * (np.abs(np.arctan2(dy, dx)) <= half_angle)
    return cov


# Timing curves, all 0..1
def blink(t: float, period: float, duty: float = 0.5) -> float:
    return 1.0 if (t % period) < period * duty else 0.0


def breathe(t: float, period: float, low: float = 0.0) -> float:
    return low + (1 - low) * (0.5 - 0.5 * math.cos(2 * math.pi * t / period))


def ease(u: float) -> float:
    '''Cubic in-out, u clamped to 0..1.'''
    u = min(1.0, max(0.0, u))
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def mix(a, b, f: float) -> np.ndarray:
    return np.asarray(a, float) * (1 - f) + np.asarray(b, float) * f


@lru_cache(1)
def _font() -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), 7)


@lru_cache(128)
def text(s: str) -> np.ndarray:
    '''s in bitocra7 -> a (7, width) mask, its baseline on row 5.'''
    font = _font()
    w = max(1, int(math.ceil(font.getlength(s))))
    img = Image.new('L', (w, 7))
    ImageDraw.Draw(img).text((0, 0), s, font=font, fill=255)
    return (np.asarray(img) > 127).astype(float)


def small(s: str) -> np.ndarray:
    '''Digits, ':' and '%' in the 3 x 5 font (styles.SMALL), 1 px apart -> (5, width).'''
    from .styles import SMALL
    glyphs = [SMALL[c] for c in s]
    w = sum(g.shape[1] for g in glyphs) + len(glyphs) - 1
    out, x = np.zeros((5, max(w, 1))), 0
    for g in glyphs:
        out[:, x:x + g.shape[1]] = g
        x += g.shape[1] + 1
    return out
