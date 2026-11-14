'''The VFD on the fridge: a GP1294, 256 x 48, a pixel lit or not (/ws2 fmt=mono: lit from half up).

ESPHome drives it (esphome-gp12xx and its disinfo component), its own clock when the server's gone. The time rolls
as an odometer, the seconds tick along the bottom, a ticker runs the trains and the timers. Phosphor wears where it's
lit: the picture drifts a few pixels every few minutes.
'''
import random
from datetime import timedelta

from PIL import Image, ImageDraw

from discore.data_structures import FrameState
from discore.elements import Frame
from discore.scroller import HScroller
from discore.text import text, TextStyle

from disinfo import fonts
from disinfo.apps import timer as T
from disinfo.drat import idfm
from disinfo.screens import weather
from disinfo.screens.paris_metro import MetroStateManager
from disinfo.utils import mdi
from disinfo.utils.func import throttle

W, H = 256, 48
ROLL = 0.4          # s, a digit rolling to the next
big = TextStyle(font=fonts.px_op__xxl, color='#fff')
mid = TextStyle(font=fonts.px_op__xl, color='#fff')
small = TextStyle(font=fonts.px_op__r, color='#fff')
TAPE_X = 100
ticker = HScroller(size=W - TAPE_X - 4, name='vfd.ticker', speed=0.03)
ICONS = {'clear-night': 'weather-night', 'partlycloudy': 'weather-partly-cloudy', 'exceptional': 'alert-circle-outline'}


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
    out = Image.new('RGBA', (w * len(now), h))
    for i, (a, b) in enumerate(zip(now, before)):
        new = text(a, big).image
        if a == b or t >= 1:
            paste(out, new, i * w, 0)
            continue
        dy = round(h * ease(t))
        paste(out, text(b, big).image, i * w, -dy)
        paste(out, new, i * w, h + 2 - dy)
    return out

def clock(fs: FrameState) -> Image.Image:
    now, before = fs.now, fs.now - timedelta(minutes=1)
    t = (now.second + now.microsecond / 1e6) / ROLL
    hh, mm = digits(now.strftime('%H'), before.strftime('%H'), t), digits(now.strftime('%M'), before.strftime('%M'), t)
    colon = text(':', big).image
    out = Image.new('RGBA', (hh.width + colon.width + mm.width, hh.height))
    paste(out, hh, 0, 0)
    if now.microsecond < 500_000:
        paste(out, colon, hh.width, 0)
    paste(out, mm, hh.width + colon.width, 0)
    return out

def news(fs: FrameState) -> list[str]:
    '''The ticker's items: the trains one can still catch, the timers.'''
    items = []
    s = MetroStateManager().get_state(fs)
    if s.doc and idfm.scheduled(fs.now):
        stopped = {(st['line'], st['stop']): st['times'] for st in s.doc.get('stops', [])}
        for stop in idfm.conf().stops:
            if mins := idfm.catchable(stop, stopped.get((stop.line, stop.stop), []), fs.now.timestamp())[:3]:
                items.append(f'M{stop.line} ' + ' '.join(f"{m}'" for m in mins))
    for t in T.timers(fs.tick):
        if t.left() > -t.tail:
            items.append(f'{t.label} {T.over(t)}')
    return items

def compose(fs: FrameState) -> Frame:
    dx, dy = drift()
    img = Image.new('RGBA', (W, H), '#000')
    paste(img, clock(fs), dx + 1, dy + 2)
    paste(img, text(fs.now.strftime('%a %d %b'), small).image, dx + 3, dy + 34)

    if (w := weather.state.get_weather_data(fs)):
        temp = text(f'{round(w.data.temperature)}°', mid).image
        x = W - 6 + dx - temp.width
        paste(img, temp, x, dy + 4)
        name = ICONS.get(w.data.condition, f'weather-{w.data.condition}')
        paste(img, (i := mdi.icon(name, 24, '#fff')) and i.image, x - 28, dy + 1)
    if items := news(fs):
        line = text('   ·   '.join(items) + '      ', small)
        paste(img, ticker.set_frame(line).draw(fs.tick).image, TAPE_X + dx, dy + 34)

    # the seconds: a dot each along the bottom
    d = ImageDraw.Draw(img)
    for s in range(fs.now.second + 1):
        d.point((4 + s * 4 + dx, H - 2 + dy), '#fff')
    return Frame(img)
