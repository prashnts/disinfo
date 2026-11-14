'''How to dress for the day out, till 20h: the layers as little pictures, inner to outer, from the coldest it feels
while out (the wind counted), the umbrella or the raincoat if it rains then; and three moments: now, lunch, leaving.
From the forecast blend (forecast.py), pulled to the stations. After 20h: tomorrow's.
'''
import math
import time
import datetime as dt

from PIL import Image

from disinfo import fonts
from disinfo.utils import mdi
from disinfo.utils.func import throttle
from discore.elements import Frame
from discore.text import TextStyle, text
from discore.layouts import hstack, vstack
from discore.widget import Widget
from discore.data_structures import FrameState
from . import forecast, stations
from .assets import temperature_color

DAY = (8, 20)           # h: the day out
LUNCH = (12.5, 14)
LEAVE = (19, 20)
WIND_STREET = 0.67      # the 10 m wind, in the street
RAIN_MM, RAIN_P = 0.3, 0.5      # an hour that wets: this much, most models agreeing
WINDY = 11              # m/s gusts (~40 km/h): a raincoat, not an umbrella

s_small = TextStyle(font=fonts.bitocra7, color='@fg3')
s_temp = TextStyle(font=fonts.bitocra7, color='#e0e0e0')

# 9 px wide sprites, '#' = the colour
SPRITES = {
    't-shirt': ('#d8d8d8', [
        '.###.###.',
        '#########',
        '#########',
        '..#####..',
        '..#####..',
        '..#####..',
        '..#####..']),
    'pull': ('#8fa3b8', [
        '.###.###.',
        '#########',
        '#########',
        '#.#####.#',
        '#.#####.#',
        '#.#####.#',
        '#.#####.#',
        '..#####..']),
    'veste': ('#c48a4a', [
        '.##...##.',
        '###.#.###',
        '####.####',
        '####.####',
        '#.##.##.#',
        '#.#####.#',
        '..#####..']),
    'manteau': ('#7f8fbf', [
        '.##...##.',
        '###.#.###',
        '#########',
        '####.####',
        '#.#####.#',
        '#.##.##.#',
        '#.#####.#',
        '..#####..',
        '..##.##..',
        '.#######.']),
    'imper': ('#f2c230', [
        '...###...',
        '..#.#.#..',
        '.###.###.',
        '####.####',
        '#.##.##.#',
        '#.##.##.#',
        '#.##.##.#',
        '..##.##..',
        '..##.##..']),
    'bonnet': ('#d05050', [
        '....#....',
        '..#####..',
        '.#######.',
        '#########',
        '#########',
        '#.#.#.#.#']),
    'gants': ('#d05050', [
        '....###..',
        '...#####.',
        '##.#####.',
        '########.',
        '.#######.',
        '..#####..',
        '..#####..']),
}


def sprite(name: str, k: int = 2) -> Frame:
    # k times, whole pixels: big enough to read from the door
    color, rows = SPRITES[name]
    img = Image.new('RGBA', (9, len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == '#':
                img.putpixel((x, y), Image.new('RGB', (1, 1), color).getpixel((0, 0)) + (255,))
    return Frame(img.resize((9 * k, len(rows) * k), Image.NEAREST), hash=('dress.sprite', name, k))

def feels(t: float, wind_ms: float) -> float:
    # Wind chill (Environment Canada) below 10 °C, the wind in the street; above, the air's.
    v = wind_ms * WIND_STREET * 3.6
    if t > 10 or v < 4.8:
        return t
    return 13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * t * v ** 0.16

def hours(doc: dict, t0: float, t1: float) -> list[dict]:
    # The forecast's hours in [t0, t1] (the rain: mm in the hour before, so the hour after t1 too)
    out = []
    for i, t in enumerate(doc['time']):
        if t0 - 3600 < t <= t1 + 3600:
            h = {k: doc[k][i] for k in ('temp', 'wind', 'gust', 'rain', 'rain_p')}
            if h['temp'] is not None:
                out.append({'t': t, **h, 'feel': feels(h['temp'], h['wind'] or 0)})
    return out

def wet(hs: list[dict]) -> bool:
    return any((h['rain'] or 0) >= RAIN_MM and (h['rain_p'] or 0) >= RAIN_P for h in hs)

def layers(cold: float) -> list[str]:
    # From the coldest it feels while out
    if cold >= 21:
        return ['t-shirt']
    if cold >= 16:
        return ['t-shirt', 'pull']
    if cold >= 11:
        return ['pull', 'veste']
    if cold >= 4:
        return ['pull', 'manteau']
    return ['pull', 'manteau', 'bonnet'] + (['gants'] if cold < 0 else [])

def at_h(day: dt.datetime, h: float) -> float:
    return (day.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(hours=h)).timestamp()

def plan(doc: dict, now: dt.datetime) -> dict | None:
    '''{day: 'today'/'tomorrow', wear: [...], rain, windy, moments: [(label, temp, wet)]}'''
    today = now.hour < DAY[1]
    day = now if today else now + dt.timedelta(days=1)
    start = max(now.timestamp(), at_h(day, DAY[0]))
    out = hours(doc, start, at_h(day, DAY[1]))
    if not out:
        return None
    rain, windy = wet(out), max((h['gust'] or 0) for h in out) >= WINDY
    wear = layers(min(h['feel'] for h in out))
    if rain:
        # Too windy for an umbrella: a raincoat for the jacket (a coat stays, its hood up)
        wear = [w for w in wear if w != 'veste'] + ([] if 'manteau' in wear else ['imper']) if windy else wear + ['parapluie']
    moments = []
    if today:
        moments.append(('now', forecast.at(doc, 'temp', now.timestamp()), wet(hours(doc, now.timestamp(), now.timestamp() + 3600))))
    for label, (a, b) in (('midi', LUNCH), ('19h', LEAVE)):
        if at_h(day, b) <= now.timestamp():
            continue
        hs = hours(doc, max(at_h(day, a), now.timestamp()), at_h(day, b))
        if hs:
            moments.append((label, sum(h['temp'] for h in hs) / len(hs), wet(hs)))
    return {'day': 'today' if today else 'tomorrow', 'wear': wear, 'rain': rain, 'windy': windy, 'moments': moments}

def moment(label: str, temp: float | None, rain: bool) -> Frame:
    parts = [text(label, s_small)]
    if temp is not None:
        parts.append(text(f'{round(temp)}°', TextStyle(font=s_temp.font, color=temperature_color(temp).hex)))
    if rain:
        parts.append(mdi.icon('water', 7, '#7fb5e8'))
    return hstack(parts, gap=1, align='bottom')

def card(p: dict) -> Frame:
    pics = [mdi.icon('umbrella', 18, '#7fb5e8') if w == 'parapluie' else sprite(w) for w in p['wear']]
    rows = [
        hstack(pics, gap=4, align='bottom'),
        hstack([moment(*m) for m in p['moments']], gap=5, align='bottom'),
    ]
    if p['day'] == 'tomorrow':
        rows[0] = hstack([text('demain', s_small), rows[0]], gap=4, align='bottom')
    return vstack(rows, gap=3, align='left')

@throttle(30_000)
def composer(fs: FrameState) -> Frame | None:
    # The forecast changes hourly: drawn anew every 30 s
    if not (doc := forecast.doc()):
        return None
    home = (stations.doc() or {}).get('home')
    if not (p := plan(forecast.anchored(doc, home, time.time()), fs.now)):
        return None
    return card(p).tag('dress')

def widget(fs: FrameState) -> Widget:
    # Foremost in the morning, before leaving
    return Widget('weather.dress', composer(fs), priority=3 if 6 <= fs.now.hour < 10 else 1.5, wait_time=10)
