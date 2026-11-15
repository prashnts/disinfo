'''A screen's touch pad (a Trill Square on an ESPHome display, esphome-disinfo): a pointer, clicks, and a 4 x 4 grid.

The display sends its points over /ws2 ({"pad": [[id, x, y, size], ...]}, 0..1792 a side, [] lifted); the server
passes them on (di.pubsub.pad.<screen>). One finger counts: the one followed, else the biggest (ghosts are small).
Sliding moves the pointer (relative, a little faster when quick); a tap (short, still) clicks where the pointer is
while it's out, else presses the grid's key under the finger (the grid printed on the pad). A display that moves and
draws the pointer itself ({"pointer": [x, y]}: no round trip) sets it here; the screen then doesn't draw one. Its taps
too ({"tap": [x, y, fingers, pointing]}, a boop there at once): two fingers go back.
'''
import math
import time
from dataclasses import dataclass, field

from discore.data_structures import FrameState
from disinfo.data_structures import AppBaseModel
from disinfo.drat.app_states import PubSubStateManager, PubSubMessage

SIDE = 1792
TAP_S = 0.35        # s at most, a tap
TAP_MOVE = 70       # pad units at most, a tap
STILL = 40          # pad units before a touch moves the pointer (a tap's wobble doesn't)
GAIN = 0.11         # px a pad unit, slow; quick moves up to 2.5x
OUT_S = 4           # s the pointer stays out after it last moved (the display's own: 4 s too)
WAKE_S = 60         # s a touch keeps its screen on (no one in the presence sensors' range)

_touched: dict[str, float] = {}     # screen -> its pad's last touch (monotonic)


class Pad(AppBaseModel):
    x: float = 128
    y: float = 24
    moved_at: float = 0
    local: bool = False     # the display draws the pointer
    n: int = 0
    events: list = []       # [n, kind, payload]: click [x, y], key [col, row], gesture [name], back []; newest last


@dataclass
class Touch:
    id: int
    at: float
    x: int
    y: int
    lx: int
    ly: int
    lt: float
    moved: float = 0
    moving: bool = False


class PadManager(PubSubStateManager[Pad]):
    model = Pad

    def __init__(self, screen: str, size: tuple[int, int] = (256, 48)):
        self.screen, self.size = screen, size
        self.channels = (f'di.pubsub.pad.{screen}',)
        self.touch: Touch | None = None
        super().__init__()

    def _uid(self) -> str:
        return f'{self.__class__.__name__}.{self.screen}'

    def event(self, kind: str, payload: list):
        s = self.state
        s.n += 1
        s.events = [*s.events[-15:], [s.n, kind, payload]]

    def process_message(self, channel: str, data: PubSubMessage):
        _touched[self.screen] = time.monotonic()
        if data.action == 'pointer':
            self.state.x, self.state.y = data.payload['xy']
            self.state.moved_at, self.state.local = time.monotonic(), True
            return
        if data.action == 'tap':
            x, y, fingers, pointing = data.payload['tap']
            self.state.local = True
            if fingers >= 2:
                self.event('back', [])
            elif pointing:
                self.event('click', [round(self.state.x), round(self.state.y)])
            else:
                self.event('key', [min(3, x * 4 // SIDE), min(3, y * 4 // SIDE)])
            return
        if data.action == 'gesture':     # a hand over the gesture sensor, two fingers on the pad: on to the screen
            self.event('gesture', [data.payload.get('gesture')])
            return
        pts, now, s = data.payload.get('pts') or [], time.monotonic(), self.state
        t = self.touch
        if not pts:
            if t and not s.local and now - t.at <= TAP_S and t.moved <= TAP_MOVE:     # the display's taps: its own
                if now - s.moved_at < OUT_S:
                    self.event('click', [round(s.x), round(s.y)])
                else:
                    self.event('key', [min(3, t.x * 4 // SIDE), min(3, t.y * 4 // SIDE)])
            self.touch = None
            return
        p = next((p for p in pts if t and p[0] == t.id), None) or max(pts, key=lambda p: p[3] if len(p) > 3 else 0)
        i, x, y = p[:3]
        if not t or t.id != i:
            self.touch = Touch(i, now, x, y, x, y, now)
            return
        dx, dy, dt = x - t.lx, y - t.ly, max(now - t.lt, 0.005)
        t.moved += abs(dx) + abs(dy)
        t.lx, t.ly, t.lt = x, y, now
        if not t.moving and t.moved < STILL:
            return
        t.moving = True
        if s.local:
            return
        k = GAIN * min(2.5, 1 + math.hypot(dx, dy) / dt / 6000)
        w, h = self.size
        s.x, s.y = max(0, min(w - 1, s.x + dx * k)), max(0, min(h - 1, s.y + dy * k))
        s.moved_at = now


@dataclass
class Reader:
    seen: int = 0

_readers: dict[str, Reader] = {}

def pad(fs: FrameState) -> tuple[Pad, list]:
    '''The pad's state and its events since this screen last asked.'''
    s = PadManager(fs.config.name, (fs.config.width, fs.config.height)).get_state(fs)
    r = _readers.setdefault(fs.config.name, Reader(s.n))
    new = [e for e in s.events if e[0] > r.seen]
    r.seen = s.n
    return s, new

def out(s: Pad) -> bool:
    return time.monotonic() - s.moved_at < OUT_S

def woken(screen: str) -> bool:
    '''Its pad touched lately: the screen stays on.'''
    return time.monotonic() - _touched.get(screen, -WAKE_S) < WAKE_S
