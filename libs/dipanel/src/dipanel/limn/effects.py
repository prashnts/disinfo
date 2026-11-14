'''klipper-led_effect's layers as functions of time, so limn's styles read as in leds.cfg:
'kind rate cutoff blend (r,g,b),(r,g,b)..'. Only what the UI uses: static, blink, breathing, pattern.'''
import math
import re

from dataclasses import dataclass

import numpy as np

_E = math.exp(-1)


@dataclass(frozen=True)
class Effect:
    kind: str
    rate: float
    cutoff: float
    colors: np.ndarray      # (n, 3)

    @property
    def moving(self) -> bool:
        return self.kind in ('blink', 'breathing') or (self.kind == 'pattern' and self.rate > 0)

    def level(self, t: float) -> float:
        '''blink and breathing: 0..1 at t (led_effect: a breath lasts rate / 2, a blink rate).'''
        if self.kind == 'blink':
            return 1.0 if (t % self.rate) < self.rate * self.cutoff else 0.0
        if self.kind == 'breathing':
            p = self.rate / 2
            return min(1.0, max(0.0, (math.exp(-math.cos(2 * math.pi * (t % p) / p)) - _E) / 2.35040238))
        return 1.0

    def color(self, t: float) -> np.ndarray:
        '''One colour for a whole part (static, blink, breathing; a pattern's first).'''
        return self.colors[0] * self.level(t)

    def ring(self, t: float, n: int, per: int = 1) -> np.ndarray:
        '''A pattern round n LEDs, each colour `per` LEDs wide (blended): led_effect shifts it
        one LED every `rate`; here per LEDs every rate, a pixel at a time. -> (n, 3)'''
        if self.kind != 'pattern':
            return np.repeat(self.color(t)[None], n, axis=0)
        k = len(self.colors)
        shift = (t / self.rate * per) if self.rate > 0 else 0.0
        out = np.empty((n, 3))
        for i in range(n):
            # colour index at pixel i, the pattern moving forward round the ring
            u = ((i - shift) / per) % k
            # blended within the pattern, sharp at its wrap: a spinner's head stays crisp
            a, f = int(u), (u - int(u)) if int(u) < k - 1 else 0.0
            out[i] = self.colors[a] * (1 - f) + self.colors[(a + 1) % k] * f
        return out


_num = r'-?[\d.]+'
_rgb = re.compile(rf'\(\s*({_num})\s*,\s*({_num})\s*,\s*({_num})\s*\)')


def parse(spec: str) -> Effect:
    kind, rate, cutoff, _blend, rest = spec.split(None, 4)
    colors = np.array([[float(v) for v in m] for m in _rgb.findall(rest)])
    return Effect(kind, float(rate), float(cutoff), colors)
