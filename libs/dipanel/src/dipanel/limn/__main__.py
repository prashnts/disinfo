'''python -m dipanel.limn [--fake idle,change,...|demo] [--png out.png] [--strip DIR] [--serve PORT]

Draws limn's UI on the Unicorn HAT HD (or a PNG). --strip renders every scenario (and the demo) to
film strips. Live, UI_DEMO (_UI's demo count going up) plays fake.DEMO, under a minute; the Touch
pHAT's pads (buttons.py) run their G-code through Moonraker, when the pHAT answers.'''
import argparse
import logging
import time

from ..loop import run
from .view import LimnView
from . import fake


def strips(out: str, fps: float = 5):
    from ..preview import filmstrip
    for name, steps in [*fake.SCENARIOS.items(), ('demo', None)]:
        span = fake.DEMO_SPAN if steps is None else sum(d for d, _ in steps)
        at = (lambda t: fake.demo_at(t, t)) if steps is None else (lambda t, name=name: fake.at(name, t))
        view = LimnView()
        frames = [view(at(k / fps), k / fps)[0] for k in range(int(span * fps))]
        filmstrip(frames).save(f'{out}/limn16-{name}.png')
        print(f'{out}/limn16-{name}.png', len(frames))


def with_demo(get):
    '''UI_DEMO bumps _UI.demo: the demo plays over the live state, then the live state again.'''
    seen = {'count': None, 'start': -1e9}

    def wrapped():
        s, now = get(), time.monotonic()
        if s.demo is not None:
            if seen['count'] is not None and s.demo != seen['count']:
                seen['start'] = now
            seen['count'] = s.demo
        if now - seen['start'] < fake.DEMO_SPAN:
            return fake.demo_at(now - seen['start'], now)
        return s
    return wrapped


def with_buttons(get, send):
    '''The Touch pHAT, if there is one: its UI on each state.'''
    try:
        from .buttons import Buttons, TouchPhat
        buttons = Buttons(TouchPhat(), send)
    except (ImportError, OSError) as e:
        logging.info('no touch pads: %s', e)
        return get

    def wrapped():
        s = get()
        s.buttons = buttons.update(s, time.monotonic())
        return s
    return wrapped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fake', help='scenarios, comma separated (all: every one; demo: the demo)')
    ap.add_argument('--each', type=float, default=12.0, help='s per scenario')
    ap.add_argument('--url', default='ws://127.0.0.1:7125/websocket')
    ap.add_argument('--png', help='draw to this PNG, not the HAT')
    ap.add_argument('--strip', help='film strips of every scenario into this folder, then exit')
    ap.add_argument('--rotate', type=int, default=0)
    ap.add_argument('--brightness', type=float, default=1.0)
    ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--no-buttons', action='store_true', help="don't look for the Touch pHAT")
    ap.add_argument('--serve', type=int, default=4218, help='GET /frame on 127.0.0.1 (0: none), the plot UI mirror')
    ap.add_argument('--maintenance', default='~/printer_data/config/limn-maintenance.json',
                    help="the limn ext's maintenance level file (read off the disk: Klipper down too)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    if a.strip:
        return strips(a.strip)
    if a.fake:
        names = list(fake.SCENARIOS) if a.fake == 'all' else a.fake.split(',')
        source = fake.source(names, a.each)
    else:
        from ..moonraker import Moonraker
        from .source import OBJECTS, source as moonraker
        mr = Moonraker(a.url, OBJECTS)
        source = moonraker(mr=mr, maint_file=a.maintenance)
        if not a.no_buttons:
            source = with_buttons(source, mr.script)
        source = with_demo(source)
    if a.png:
        from ..preview import PngSink
        sink = PngSink(a.png)
    else:
        from ..unicorn import UnicornHD
        sink = UnicornHD(rotate=a.rotate, brightness=a.brightness)
    if a.serve:
        from ..serve import FrameServer, Tee
        sink = Tee(sink, FrameServer(port=a.serve))
    run(LimnView(), source, sink, fps=a.fps)         # night: the view draws it (dark, the stripes dim)


if __name__ == '__main__':
    main()
