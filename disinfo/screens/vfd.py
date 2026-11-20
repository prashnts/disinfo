'''The VFD on the fridge: a GP1294, 256 x 48, a pixel lit or not (/ws2 fmt=mono: lit from half up).

ESPHome drives it (esphome-gp12xx and its disinfo component), its own clock when the server's gone.

Home: the time rolls as an odometer, the seconds tick along the bottom, a ticker runs the trains and the timers; a
running timer takes the weather's place, a ringing one flashes the screen. Phosphor wears where it's lit: home
drifts a few pixels every few minutes.

The desk, a 90s computer's: the pad's pointer (apps/pad.py) brings it, a menu bar and the apps as icons; a click opens
an app in a window (a striped title bar, its close box). Left alone a while: home. A wave over the APDS-9960, or two
fingers swiped on the pad, flips through the windows; two fingers tapped go back.

The pad's printed keys, a tap with the pointer away: a phone's digits (1-9 in the left 3 x 3, 0 under the 8) and six
soft keys, A B C down the right, L and R beside the 0, Y (yellow) in the corner. While they're in use the screen
labels the soft keys where they sit on the pad. Digits: a timer's minutes (Y starts it), the lights' numbers in Lights.

Sounds, sounds.py's ui.*: the VFD clicks each tap itself (ui.click pointing, ui.key on the keys); here what it
did: a window opened or closed, a timer started (ok), back, a blank soft key (denied). Home when left alone: quiet.
'''
import random
import time
from dataclasses import dataclass, field
from typing import Callable
from datetime import timedelta

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from discore.data_structures import FrameState
from discore.elements import Frame
from discore.scroller import HScroller
from discore.text import text, TextStyle

from disinfo import fonts
from disinfo.apps import timer as T
from disinfo.apps.pad import pad, out
from disinfo.drat import idfm
from disinfo.screens import weather
from disinfo.screens.dial import lights
from disinfo.screens.paris_metro import MetroStateManager
from disinfo.utils import mdi
from disinfo.utils.func import throttle
from disinfo.utils.hass import HaWS
from disinfo.web.telemetry import act

W, H = 256, 48
ROLL = 0.4          # s, a digit rolling to the next
IDLE = 20           # s without input: home
big = TextStyle(font=fonts.px_op__xxl, color='#fff')
mid = TextStyle(font=fonts.px_op__xl, color='#fff')
small = TextStyle(font=fonts.px_op__r, color='#fff')
dark = TextStyle(font=fonts.px_op__r, color='#000')
TAPE_X = 100
ticker = HScroller(size=W - TAPE_X - 4, name='vfd.ticker', speed=0.03)
ICONS = {'clear-night': 'weather-night', 'partlycloudy': 'weather-partly-cloudy', 'exceptional': 'alert-circle-outline'}
PRESETS = (60, 180, 300, 600, 900, 1800)

# The pad's printed keys, (col, row) from the top left.
DIGITS = {(c, r): str(r * 3 + c + 1) for r in range(3) for c in range(3)} | {(1, 3): '0'}
SOFT = {(3, 0): 'A', (3, 1): 'B', (3, 2): 'C', (0, 3): 'L', (2, 3): 'R', (3, 3): 'Y'}
KEYS_S = 10         # s the soft keys stay labelled after a key
CELL = (64, 12)     # px, a key's place on the screen: the pad's 4 x 4 over the 256 x 48
APPS = [('timer', 'Timer', 'timer-outline'), ('lights', 'Lights', 'lightbulb-group'),
        ('weather', 'Weather', 'weather-partly-cloudy'), ('metro', 'Metro', 'subway-variant'),
        ('home', 'Clock', 'clock-outline')]

# The pointer: angular, hollow, its outline lit, a dark rim round it (it shows on lit things too). Hot spot top left.
ARROW = [
    'X        ',
    'XX       ',
    'X.X      ',
    'X..X     ',
    'X...X    ',
    'X....X   ',
    'X.....X  ',
    'X......X ',
    'X...XXXXX',
    'X..X     ',
    'X.X      ',
    'XX       ',
    'X        ',
]


@dataclass
class State:
    view: str = 'home'          # home, desk, or an app's window
    since: float = 0            # the last input
    home_at: float = 0          # sent home (the clock's icon): the pointer's move then, the desk again on a newer
    events: int = 0             # for the acts' hashes
    entry: str = ''             # digits typed: a timer's minutes
    keys_at: float = 0          # the last key
    clicks: list = field(default_factory=list)

states: dict[str, State] = {}


def pointer_image() -> Image.Image:
    w, h = len(ARROW[0]) + 2, len(ARROW) + 2
    shape, lit = Image.new('L', (w, h)), Image.new('L', (w, h))
    for y, row in enumerate(ARROW):
        for x, c in enumerate(row):
            if c != ' ':
                shape.putpixel((x + 1, y + 1), 255)
            if c == 'X':
                lit.putpixel((x + 1, y + 1), 255)
    rim = shape.filter(ImageFilter.MaxFilter(3))
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    img.paste((0, 0, 0, 255), mask=rim)
    img.paste((255, 255, 255, 255), mask=lit)
    return img

POINTER = pointer_image()


@throttle(300_000)
def drift() -> tuple[int, int]:
    return random.randint(0, 3), random.randint(0, 1)

def ease(t: float) -> float:
    return 1 - (1 - t) ** 3

def paste(img: Image.Image, im: Image.Image | None, x: int, y: int):
    if im:
        img.paste(im, (x, y), im)

def digits(now: str, before: str, t: float) -> Image.Image:
    '''now, each changed character rolled up from the one before while t < 1.'''
    w, h = text('0', big).image.size
    out_ = Image.new('RGBA', (w * len(now), h))
    for i, (a, b) in enumerate(zip(now, before)):
        new = text(a, big).image
        if a == b or t >= 1:
            paste(out_, new, i * w, 0)
            continue
        dy = round(h * ease(t))
        paste(out_, text(b, big).image, i * w, -dy)
        paste(out_, new, i * w, h + 2 - dy)
    return out_

def clock(fs: FrameState) -> Image.Image:
    now, before = fs.now, fs.now - timedelta(minutes=1)
    t = (now.second + now.microsecond / 1e6) / ROLL
    hh, mm = digits(now.strftime('%H'), before.strftime('%H'), t), digits(now.strftime('%M'), before.strftime('%M'), t)
    colon = text(':', big).image
    img = Image.new('RGBA', (hh.width + colon.width + mm.width, hh.height))
    paste(img, hh, 0, 0)
    if now.microsecond < 500_000:
        paste(img, colon, hh.width, 0)
    paste(img, mm, hh.width + colon.width, 0)
    return img

def trains(fs: FrameState) -> list[str]:
    items = []
    s = MetroStateManager().get_state(fs)
    if s.doc and idfm.scheduled(fs.now):
        stopped = {(st['line'], st['stop']): st['times'] for st in s.doc.get('stops', [])}
        for stop in idfm.conf().stops:
            if mins := idfm.catchable(stop, stopped.get((stop.line, stop.stop), []), fs.now.timestamp())[:3]:
                items.append(f'M{stop.line} ' + ' '.join(f"{m}'" for m in mins))
    return items

def running(fs: FrameState) -> list[T.TimerEntry]:
    return sorted((t for t in T.timers(fs.tick, fs.config.name) if t.left() > -t.tail), key=lambda t: t.left())

def news(fs: FrameState) -> list[str]:
    '''The ticker's items: the trains one can still catch, the timers.'''
    return trains(fs) + [f'{t.label} {T.over(t)}' for t in running(fs)]

def toggles() -> list:
    # the lights the grid and the window switch: entry's buttons, not the ones pressed (the vacuum)
    return [l for l in lights() if not l[3].endswith('.press')]


# --- what the input does

def sound(fs: FrameState, st: State, name: str):
    st.events += 1
    act(fs, 'buzzer', name, f'vfd.{st.events}.{time.time():.2f}')

def start(fs: FrameState, st: State, secs: int):
    T.start(secs, f'{secs // 60}m', 'timer-outline', fs.config.name)
    sound(fs, st, 'ui.ok')

def plus(fs: FrameState, st: State, secs: int):
    if (rs := running(fs)):
        T.shift(rs[0], secs)
        sound(fs, st, 'ui.select')
    else:
        start(fs, st, secs)

def stop(fs: FrameState, st: State):
    # the ringing ones muted, else the soonest one gone
    if not T.mute(T.timers(fs.tick, fs.config.name)) and (rs := running(fs)):
        T.cancel(rs[0].pk)
    sound(fs, st, 'ui.back')

def switch(fs: FrameState, st: State, i: int):
    ls = toggles()
    if i < len(ls):
        _, e, _, service, _ = ls[i]
        HaWS().call_service(service, target={'entity_id': e.entity_id})
        sound(fs, st, 'ui.select')

def soft(fs: FrameState, st: State) -> dict[str, tuple[str, Callable | None]]:
    '''What the soft keys do now: their label and action.'''
    def open_(name: str):
        def go():
            st.view = 'home' if st.view == name else name
        return go

    def home_():
        st.view = 'home'

    def plus_():
        plus(fs, st, 60)

    def stop_():
        stop(fs, st)

    rs, ringing = running(fs), any(t.ringing() for t in T.timers(fs.tick, fs.config.name))
    keys = {'A': ('timer', open_('timer')), 'B': ('lights', open_('lights')), 'C': ('metro', open_('metro')),
            'L': ('home', home_) if st.view != 'home' else ('', None),
            'R': ('+1 min', plus_) if rs else ('weather', open_('weather')),
            'Y': ('ring off' if ringing else 'stop', stop_) if rs or ringing else ('', None)}
    if st.entry:
        def delete():
            st.entry = st.entry[:-1]

        def clear():
            st.entry = ''

        def go():
            start(fs, st, int(st.entry) * 60)
            st.entry = ''
        keys |= {'L': ('del', delete), 'R': ('clear', clear), 'Y': (f'start {int(st.entry)}m', go)}
    return keys

def key(fs: FrameState, st: State, col: int, row: int):
    st.keys_at = time.monotonic()
    if (d := DIGITS.get((col, row))) is not None:
        if st.view == 'lights':
            switch(fs, st, int(d) - 1 if d != '0' else 9)
        elif (st.entry or d != '0') and len(st.entry) < 3:
            st.entry += d           # its click: the VFD's own (ui.key)
        return
    _, do = soft(fs, st)[SOFT[(col, row)]]
    if do:
        do()
    else:
        sound(fs, st, 'ui.denied')

def back(fs: FrameState, st: State):
    # two fingers tapped: the number typed gone, else home
    if st.entry:
        st.entry = ''
    else:
        st.view = 'home'
    sound(fs, st, 'ui.back')

def keypad(fs: FrameState, st: State, img: Image.Image):
    '''The soft keys' labels where they sit on the pad (Y lit: it's yellow there); the number typed, or the lights'
    numbers in the digits' places.'''
    d, (cw, ch) = ImageDraw.Draw(img), CELL
    if st.entry or st.view == 'lights':
        d.rectangle((0, 0, 3 * cw - 1, 3 * ch - 1), fill='#000')
    if st.entry:
        paste(img, text(f'{st.entry} min', mid).image, 8, 4)
        paste(img, text('Y starts the timer', small).image, 8, 26)
    elif st.view == 'lights':
        for i, (name, _, _, _, on) in enumerate(toggles()[:9]):
            box = ((i % 3) * cw, (i // 3) * ch, (i % 3 + 1) * cw - 2, (i // 3 + 1) * ch - 2)
            d.rectangle(box, fill='#fff' if on else '#000', outline='#fff')
            paste(img, text(f'{i + 1} {name}', dark if on else small).image, box[0] + 3, box[1] + 2)
    for (c, r), k in SOFT.items():
        label, _ = soft(fs, st)[k]
        if not label:
            continue
        box = (c * cw, r * ch, (c + 1) * cw - 1, (r + 1) * ch - 1)
        lit = k == 'Y'
        d.rectangle(box, fill='#fff' if lit else '#000', outline='#fff')
        im = text(label, dark if lit else small).image
        paste(img, im, box[0] + (cw - im.width) // 2, box[1] + 2)


# --- the desk's widgets: drawn as they're hit (a click this frame inside one does it)

class Ui:
    def __init__(self, img: Image.Image, at: tuple[int, int] | None, clicks: list):
        self.img, self.d, self.at, self.clicks = img, ImageDraw.Draw(img), at, clicks

    def hit(self, box: tuple[int, int, int, int]) -> tuple[bool, bool]:
        x0, y0, x1, y1 = box
        inside = lambda p: p and x0 <= p[0] <= x1 and y0 <= p[1] <= y1
        clicked = next((c for c in self.clicks if inside(c)), None)
        if clicked:
            self.clicks.remove(clicked)
        return bool(inside(self.at)), bool(clicked)

    def button(self, x: int, y: int, label: str, w: int = 0, on: bool = False) -> bool:
        # a framed label; pointed at or on: lit
        im = text(label, small).image
        w = w or im.width + 6
        box = (x, y, x + w - 1, y + 10)
        over, clicked = self.hit(box)
        if over or on:
            self.d.rectangle(box, fill='#fff')
            paste(self.img, text(label, dark).image, x + (w - im.width) // 2, y + 2)
        else:
            self.d.rectangle(box, outline='#fff')
            paste(self.img, im, x + (w - im.width) // 2, y + 2)
        return clicked

    def icon(self, x: int, name: str, label: str, mdi_name: str) -> bool:
        box = (x, 12, x + 47, 45)
        over, clicked = self.hit(box)
        ic = mdi.icon(mdi_name, 18, '#000' if over else '#fff')
        lb = text(label, dark if over else small).image
        if over:
            self.d.rectangle(box, fill='#fff')
        paste(self.img, ic and ic.image, x + 15, 15)
        paste(self.img, lb, x + 24 - lb.width // 2, 36)
        return clicked

    def window(self, title: str) -> bool:
        # the frame, its title bar striped (System 6), the title and the close box in gaps; True: closed
        d = self.d
        d.rectangle((0, 10, W - 1, H - 1), outline='#fff', fill='#000')
        for y in range(12, 19, 2):
            d.line((2, y, W - 3, y), fill='#fff')
        t = text(title, small).image
        tx = (W - t.width) // 2
        d.rectangle((tx - 4, 11, tx + t.width + 3, 19), fill='#000')
        paste(self.img, t, tx, 12)
        d.line((0, 20, W - 1, 20), fill='#fff')
        box = (6, 11, 16, 19)
        d.rectangle(box, fill='#000')
        d.rectangle((8, 12, 14, 18), outline='#fff')
        over, clicked = self.hit(box)
        if over:
            d.rectangle((9, 13, 13, 17), fill='#fff')
        return clicked


def menu_bar(fs: FrameState, ui: Ui, st: State):
    # the mark, the open window's name, the time
    d = ui.d
    d.polygon([(5, 1), (9, 4), (5, 7), (1, 4)], fill='#fff')
    paste(ui.img, text('disinfo', small).image, 13, 1)
    if st.view in WINDOWS:
        name = text(WINDOWS[st.view][0], dark).image
        d.rectangle((60, 0, 60 + name.width + 7, 8), fill='#fff')
        paste(ui.img, name, 64, 1)
    tm = text(fs.now.strftime('%H:%M'), small).image
    paste(ui.img, tm, W - tm.width - 3, 1)
    d.line((0, 9, W - 1, 9), fill='#fff')

def desk(fs: FrameState, ui: Ui, st: State):
    for i, (name, label, icon) in enumerate(APPS):
        if name == 'weather' and (w := weather.state.get_weather_data(fs)):
            icon = ICONS.get(w.data.condition, f'weather-{w.data.condition}')
        if ui.icon(3 + i * 50, name, label, icon):
            st.view = name
            sound(fs, st, 'encoder')

def timer_window(fs: FrameState, ui: Ui, st: State):
    for i, secs in enumerate(PRESETS):
        if ui.button(4 + i * 41, 23, f'{secs // 60}m', 37):
            start(fs, st, secs)
    rs = running(fs)
    if rs:
        t = rs[0]
        label = text(f'{t.label} {T.over(t)}' + (f'  +{len(rs) - 1}' if len(rs) > 1 else ''), small).image
        paste(ui.img, label, 6, 38)
        if ui.button(150, 36, '+1m', 44):
            plus(fs, st, 60)
        if ui.button(200, 36, 'ring off' if t.ringing() else 'stop', 50):
            stop(fs, st)
    else:
        paste(ui.img, text('no timer: pick one, or the grid', small).image, 6, 38)

def lights_window(fs: FrameState, ui: Ui, st: State):
    for i, (name, _, _, _, on) in enumerate(toggles()[:8]):
        x, y = 4 + (i % 4) * 63, 23 + (i // 4) * 12
        if ui.button(x, y, name, 60, on=on):     # lit: on
            switch(fs, st, i)

def weather_window(fs: FrameState, ui: Ui, st: State):
    if not (w := weather.state.get_weather_data(fs)):
        paste(ui.img, text('no weather yet', small).image, 6, 30)
        return
    ic = mdi.icon(ICONS.get(w.data.condition, f'weather-{w.data.condition}'), 24, '#fff')
    paste(ui.img, ic and ic.image, 8, 22)
    paste(ui.img, text(f'{round(w.data.temperature)}°', mid).image, 40, 25)
    cond = w.data.condition.replace('partlycloudy', 'partly cloudy').replace('-', ' ')
    paste(ui.img, text(cond, small).image, 100, 25)
    if (hi := getattr(w.data, 't_high', None)) is not None and hi > -40:
        paste(ui.img, text(f'up to {round(hi)}° today', small).image, 100, 36)

def metro_window(fs: FrameState, ui: Ui, st: State):
    rows = trains(fs) or ['no trains now (outside the schedule)']
    for i, r in enumerate(rows[:2]):
        paste(ui.img, text(r, small).image, 6, 25 + i * 11)

WINDOWS = {'timer': ('Timer', timer_window), 'lights': ('Lights', lights_window),
           'weather': ('Weather', weather_window), 'metro': ('Metro', metro_window)}
VIEWS = ['home', *WINDOWS]


def gesture(fs: FrameState, st: State, name: str):
    '''A hand over the APDS: left/right through home and the apps' windows, up/down home. Near: the soft keys shown.'''
    if name in ('left', 'right'):
        i = VIEWS.index(st.view) if st.view in VIEWS else 0
        st.view = VIEWS[(i + (1 if name == 'right' else -1)) % len(VIEWS)]
    elif name in ('up', 'down'):
        st.view = 'home'
    elif name == 'near':        # a hand coming: what the keys do, before it taps
        st.keys_at = time.monotonic()


def home(fs: FrameState, shown: list) -> Image.Image:
    dx, dy = drift()
    img = Image.new('RGBA', (W, H), '#000')
    paste(img, clock(fs), dx + 1, dy + 2)
    paste(img, text(fs.now.strftime('%a %d %b'), small).image, dx + 3, dy + 34)
    right = W - 4 + dx - 3
    if (rs := [t for t in shown if t.left() > -t.tail]):
        t = min(rs, key=lambda t: t.left())
        tm = text(T.over(t), mid).image
        paste(img, tm, right - tm.width, dy + 4)
        ic = mdi.icon('timer-outline', 16, '#fff')
        paste(img, ic and ic.image, right - tm.width - 20, dy + 4)
    elif (w := weather.state.get_weather_data(fs)):
        temp = text(f'{round(w.data.temperature)}°', mid).image
        x = right - temp.width
        paste(img, temp, x, dy + 4)
        name = ICONS.get(w.data.condition, f'weather-{w.data.condition}')
        paste(img, (i := mdi.icon(name, 24, '#fff')) and i.image, x - 28, dy + 1)
    if items := news(fs):
        line = text('   ·   '.join(items) + '      ', small)
        paste(img, ticker.set_frame(line).draw(fs.tick).image, TAPE_X + dx, dy + 34)
    d = ImageDraw.Draw(img)
    for s in range(fs.now.second + 1):     # the seconds: a dot each along the bottom
        d.point((4 + s * 4 + dx, H - 2 + dy), '#fff')
    return img


def compose(fs: FrameState) -> Frame:
    st = states.setdefault(fs.config.name, State())
    p, events = pad(fs)
    now = time.monotonic()
    before = st.view
    for _, kind, payload in events:
        st.since = now
        if kind == 'key':
            key(fs, st, *payload)
        elif kind == 'click':
            st.clicks.append(tuple(payload))
        elif kind == 'gesture':
            gesture(fs, st, payload[0])
        elif kind == 'back':
            back(fs, st)
    pointing = out(p)
    if pointing:
        st.since = now
        if st.view == 'home' and p.moved_at > st.home_at:
            st.view = 'desk'
    if st.view != 'home' and now - st.since > IDLE:
        st.view = before = 'home'   # left alone: quietly

    shown = T.timers(fs.tick, fs.config.name)
    T.ring(fs, shown)
    if st.view == 'home':
        st.clicks.clear()
        img = home(fs, shown)
    else:
        img = Image.new('RGBA', (W, H), '#000')
        ui = Ui(img, (round(p.x), round(p.y)) if pointing else None, st.clicks)
        menu_bar(fs, ui, st)
        if st.view in WINDOWS:
            title, draw = WINDOWS[st.view]
            if ui.window(title):
                st.view = 'desk'
            else:
                draw(fs, ui, st)
        else:
            desk(fs, ui, st)
            if st.view == 'home':
                st.home_at = p.moved_at
        st.clicks.clear()
        if pointing and not p.local:
            paste(img, POINTER, round(p.x) - 1, round(p.y) - 1)
    if st.view != before and (st.view in WINDOWS or before in WINDOWS):
        sound(fs, st, 'ui.open' if st.view in WINDOWS else 'ui.close')
    if st.entry and now - st.keys_at > IDLE:
        st.entry = ''
    if now - st.keys_at < KEYS_S or st.entry:
        keypad(fs, st, img)
    if any(t.ringing() for t in shown) and fs.now.microsecond < 500_000:
        img = ImageOps.invert(img.convert('RGB')).convert('RGBA')
    return Frame(img)
