'''python -m dipanel.limn [--fake idle,change,...] [--png out.png] [--strip DIR] [--serve PORT]

Draws limn's UI on the Unicorn HAT HD (or a PNG). --strip renders every scenario to film strips.'''
import argparse
import time

from ..loop import run
from .view import LimnView, LimnState
from . import fake

DIM_AFTER = 600.0       # s calm and unchanged before dimming
DIM = 0.35
CALM = (None, 'ok', 'ready')


def dimmer(state: LimnState, t: float) -> float:
    calm = state.klipper == 'ready' and state.leds.get('ui_alert') in CALM and state.progress is None
    return DIM if calm and t - state.changed_at > DIM_AFTER else 1.0


def strips(out: str, fps: float = 5):
    from ..preview import filmstrip
    for name, steps in fake.SCENARIOS.items():
        view, span = LimnView(), sum(d for d, _ in steps)
        frames = [view(fake.at(name, k / fps), k / fps)[0] for k in range(int(span * fps))]
        filmstrip(frames).save(f'{out}/limn16-{name}.png')
        print(f'{out}/limn16-{name}.png', len(frames))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fake', help='scenarios, comma separated (all: every one)')
    ap.add_argument('--each', type=float, default=12.0, help='s per scenario')
    ap.add_argument('--url', default='ws://127.0.0.1:7125/websocket')
    ap.add_argument('--png', help='draw to this PNG, not the HAT')
    ap.add_argument('--strip', help='film strips of every scenario into this folder, then exit')
    ap.add_argument('--rotate', type=int, default=0)
    ap.add_argument('--brightness', type=float, default=1.0)
    ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--serve', type=int, default=4218, help='GET /frame on 127.0.0.1 (0: none), the plot UI mirror')
    a = ap.parse_args()
    if a.strip:
        return strips(a.strip)
    if a.fake:
        names = list(fake.SCENARIOS) if a.fake == 'all' else a.fake.split(',')
        source = fake.source(names, a.each)
    else:
        from .source import source as moonraker
        source = moonraker(a.url)
    if a.png:
        from ..preview import PngSink
        sink = PngSink(a.png)
    else:
        from ..unicorn import UnicornHD
        sink = UnicornHD(rotate=a.rotate, brightness=a.brightness)
    if a.serve:
        from ..serve import FrameServer, Tee
        sink = Tee(sink, FrameServer(port=a.serve))
    run(LimnView(), source, sink, fps=a.fps, dim=dimmer)


if __name__ == '__main__':
    main()
