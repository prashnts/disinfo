import time

from typing import Any, Callable, Protocol

import numpy as np


class Sink(Protocol):
    def show(self, px: np.ndarray, brightness: float = 1.0): ...
    def off(self): ...


# view(state, t) -> (pixels, moving): moving is True while it animates
View = Callable[[Any, float], tuple[np.ndarray, bool]]


def run(view: View, source: Callable[[], Any], sink: Sink, fps: float = 30, idle_fps: float = 4,
        dim: Callable[[Any, float], float] = lambda state, t: 1.0):
    '''Draws at `fps` while the view moves, `idle_fps` otherwise; sends only changed frames.
    dim(state, t) -> brightness factor (idle dimming, night).'''
    last = None
    try:
        while True:
            t = time.monotonic()
            state = source()
            px, moving = view(state, t)
            b = dim(state, t)
            key = (px.tobytes(), b)
            if key != last:
                sink.show(px, b)
                last = key
            step = 1 / (fps if moving else idle_fps)
            time.sleep(max(0.0, t + step - time.monotonic()))
    finally:
        sink.off()
