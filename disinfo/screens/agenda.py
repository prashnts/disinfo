'''The calendars, from the phones: an iOS Shortcut posts the coming events to /calendar, one doc per source (a phone).

Shown: work while working from home, the birthdays kept on the calendar page (web/calendar.html), care (a doctor...)
days ahead, travel and '!' a few days, the rest lead_min before; a timed one goes after_min after it began, an all
day one at noon. Marked on the page: reminded (from now on), counted down, or hidden. A tap: the details, one at a
time; again: the week; again: back. A place seen on many days (the office) isn't shown.
Setup and the sources: the web page's cal tab.
'''
import math
import re
import json
import time
import hashlib
import datetime as dt
from collections import defaultdict
from functools import lru_cache

from PIL import Image

from discore.data_structures import FrameState
from discore.elements import Frame, Target
from discore.layers import DivStyle
from discore.layouts import hstack, vstack
from discore.slides import Slides, SlidesStyle
from discore.text import TextStyle, text
from discore.widget import Widget

from disinfo import fonts
from disinfo.config import app_config
from disinfo.data_structures import AppBaseModel
from disinfo.drat import shown
from disinfo.drat.app_states import PubSubStateManager, PubSubMessage
from disinfo.utils.mdi import icon

KEY = 'di.calendar.src.'
PREFS = 'di.calendar.prefs'     # the calendar page's: the birthdays kept, the marks
MARKS = ('remind', 'countdown', 'hide')
keep_s = 14 * 86400     # a source's doc, after its last sync
ROWS = 3                # a slide's rows: the card stays short
row_s = 6               # s a slide of rows stays, one in detail
mode_s = 45             # s, then a tapped card goes back
usual_days = 3          # a place on that many days is the usual one

BIRTHDAY = re.compile(r'birthday|anniv|geburtstag|cumple', re.I)
CARE = re.compile(r'doct|\bdr\b|m[ée]decin|dentist|ortho|kin[ée]|ost[ée]o|ophtal|derma|gyn[ée]|p[ée]diat|psy|'
                  r'v[ée]t[ée]rin|v[ée]to\b|h[ôo]pital|hospital|clini|\blabo|prise de sang|blood test|vaccin|\birm\b|'
                  r'\bmri\b|radiolog|\brdv\b|appointment', re.I)
TRAVEL = re.compile(r'flight|\bvol\b|train|\btgv\b|sncf|ouigo|eurostar|airport|a[ée]roport|check.?in|h[ôo]tel', re.I)
ONLINE = re.compile(r'https?://|teams|zoom|meet\.google|webex|visio', re.I)
# days before it shows; the rest: hours before (timed), the day itself (all day)
LEAD = {'care': 7, 'travel': 3, 'important': 3, 'birthday': 1}
noon_h = 12             # an all day one (not in LEAD): the morning

COLORS = ['#5b9bd5', '#e0a040', '#6fbf73', '#c879c8', '#e06c5a', '#4fb0a8', '#d4c25a', '#9a8cf0']

s_time = TextStyle(font=fonts.bitocra7, color='@accent')
s_title = TextStyle(font=fonts.bitocra7, color='@fg', overflow='bounce')
s_soon = TextStyle(font=fonts.microfont_35_reg, color='@accent')
s_count = TextStyle(font=fonts.galmuri9, color='@hero')
s_dim = TextStyle(font=fonts.microfont_35_reg, color='@fg3')
s_wrap = TextStyle(font=fonts.bitocra7, color='@fg', overflow='wrap', max_lines=2)
s_meta = TextStyle(font=fonts.microfont_35_reg, color='@fg2', overflow='bounce')
card_style = DivStyle(padding=2, radius=3, border=1, background='@card', border_color='@line')


# In: what the Shortcut posts.

class Event(AppBaseModel):
    title: str = ''
    start: str
    end: str = ''
    allday: bool | str | int = False
    calendar: str = ''
    location: str = ''

class Sync(AppBaseModel):
    source: str                 # the phone
    user: str = ''              # whose: their color
    birthdays: str = ''         # older Shortcuts: names kept, a line (or a comma) each; now on the calendar page
    events: list[Event] = []

def when(s: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(s.strip())
    return t if t.tzinfo else t.astimezone()

def truthy(v) -> bool:
    return v is True or str(v).strip().lower() in ('1', 'true', 'yes', 'oui')

def ingest(s: Sync, now: float | None = None) -> dict:
    '''The doc of a source: the events not over yet. Times in epoch s.'''
    now = now or time.time()
    names = [n.strip() for n in re.split(r'[\n,]', s.birthdays) if n.strip()]
    out = []
    for e in s.events:
        try:
            start = when(e.start)
            end = when(e.end) if e.end else start
        except ValueError:
            continue
        a = truthy(e.allday)
        if a:
            # all day: from its first day's midnight, to its last's end (a day at least)
            start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            end = max(end, start + dt.timedelta(days=1))
        if end.timestamp() < now:
            continue
        t, c = e.title.strip()[:80], e.calendar.strip()[:40]
        out.append({'id': eid(s.source, c, t, start.timestamp()), 't': t, 's': start.timestamp(), 'e': end.timestamp(),
                    'a': a, 'c': c, 'l': ' '.join(e.location.split())[:80]})
    out.sort(key=lambda x: x['s'])
    return {'at': now, 'source': s.source, 'user': s.user or s.source, 'birthdays': names, 'events': out[:1000]}

def eid(source: str, calendar: str, title: str, start: float) -> str:
    # An event's id, for its mark: the same on each sync (moved: another one).
    return hashlib.md5(f'{slug(source)}|{calendar}|{title}|{round(start)}'.encode()).hexdigest()[:10]

def put(s: Sync) -> dict:
    from disinfo.xbus import put
    d = ingest(s)
    put(KEY + slug(s.source), json.dumps(d), ex=keep_s)
    return d

def slug(source: str) -> str:
    return re.sub(r'[^a-z0-9_-]+', '-', source.lower()).strip('-') or 'phone'

def docs() -> dict[str, dict]:
    from disinfo.xbus import Docs
    return Docs().prefix(KEY)

def forget(source: str):
    from disinfo.xbus import put
    put(KEY + slug(source), None)

def prefs() -> dict:
    from disinfo.xbus import Docs
    return Docs().get(PREFS) or {}

def _save(p: dict):
    from disinfo.xbus import put
    put(PREFS, json.dumps(p))

def mark(id: str, m: str | None, e: dict | None = None):
    '''An event marked (MARKS), or not. The marks of events over a day are dropped.'''
    p = json.loads(json.dumps(prefs()))
    marks = {k: v for k, v in p.get('marks', {}).items() if v.get('e', math.inf) > time.time() - 86400}
    if m:
        marks[id] = {'m': m, **({'t': e['t'], 'e': e['e']} if e else {})}
    else:
        marks.pop(id, None)
    _save({**p, 'marks': marks})

def keep_birthdays(names: list[str]):
    p = json.loads(json.dumps(prefs()))
    _save({**p, 'birthdays': sorted({n.strip() for n in names if n.strip()}, key=str.casefold)})

def sources() -> list[dict]:
    '''For the web page: who synced when, how much, from which calendars.'''
    return [{'key': k.removeprefix(KEY), 'source': d['source'], 'user': d['user'], 'at': d['at'], 'n': len(d['events']),
             'calendars': sorted({e['c'] for e in d['events']})} for k, d in docs().items()]


# What to show.

def color(name: str) -> str:
    return app_config.calendar_colors.get(name) or COLORS[hashlib.md5(name.encode()).digest()[0] % len(COLORS)]

def cal_name(c: str) -> str:
    # The calendar, as shown: named in the config, an email's domain, or itself.
    return app_config.calendar_names.get(c) or (c.split('@', 1)[1].split('.')[0] if '@' in c else c)

def kind(e: dict) -> str:
    if e['c'] in app_config.calendar_work:
        return 'work'
    if BIRTHDAY.search(e['c']):
        return 'birthday'
    if CARE.search(e['t']):
        return 'care'
    if TRAVEL.search(e['t']):
        return 'travel'
    return 'important' if '!' in e['t'] else 'other'

def usual(events: list[dict]) -> set[str]:
    # The places on many days (the office, home): left out. Online ones too.
    days = defaultdict(set)
    for e in events:
        if e['l']:
            days[e['l'].casefold()].add(int(e['s'] // 86400))
    return {l for l, d in days.items() if len(d) >= usual_days}

def kept(e: dict, names: set[str]) -> bool:
    # A birthday kept: its name, or a name in its title.
    who = label(e).casefold()
    return any(n == who or n in e['t'].casefold() for n in names)

def every(raw: bool = False) -> list[dict]:
    '''The events of all, their users, kinds and marks, the birthdays not kept left out (raw: in, places too).'''
    ds, p = docs(), prefs()
    marks = p.get('marks', {})
    names = {n.casefold() for n in p.get('birthdays', [])} | {n.casefold() for d in ds.values() for n in d.get('birthdays', [])}
    out = []
    for key, d in ds.items():
        hidden = usual(d['events'])
        for e in d['events']:
            e = {**e, 'u': d['user'], 'k': kind(e), 'src': key.removeprefix(KEY)}
            e['id'] = e.get('id') or eid(d['source'], e['c'], e['t'], e['s'])
            e['m'] = marks.get(e['id'], {}).get('m')
            if raw:
                e['kept'] = e['k'] != 'birthday' or kept(e, names)
            elif e['k'] == 'birthday' and not kept(e, names):
                continue
            elif e['l'].casefold() in hidden or ONLINE.search(e['l']):
                e['l'] = ''
            out.append(e)
    out.sort(key=lambda e: (e['s'], not e['a']))
    return out

@lru_cache(maxsize=4)
def _merged(key: tuple) -> tuple[tuple[dict, ...], int]:
    # key: the docs' (name, at) and the prefs: made again only when one changed.
    return tuple(every()), len({d['user'] for d in docs().values()})

def events() -> tuple[tuple[dict, ...], int]:
    ds = docs()
    return _merged((tuple(sorted((k, d['at']) for k, d in ds.items())), json.dumps(prefs(), sort_keys=True)))

def state(entity: str) -> str | None:
    from disinfo.utils.hass import get_entity
    return getattr(get_entity(entity), 'state', None) if entity else None

def working_home(now: dt.datetime) -> bool:
    if app_config.calendar_remote:
        return state(app_config.calendar_remote) == 'on'
    home = app_config.calendar_home or app_config.smokes_home
    workday = state(app_config.calendar_workday) == 'on' if app_config.calendar_workday else now.isoweekday() <= 5
    return bool(home) and state(home) == 'home' and workday and 8 <= now.hour < 19

def fade(e: dict) -> float:
    # When it goes: after_min after it began (all day: at its end), sooner if over.
    return e['e'] if e['a'] else min(e['e'], e['s'] + app_config.calendar_after_min * 60)

def due(e: dict, now: dt.datetime, work: bool) -> bool:
    '''Up now: its kind's lead before it (marked: from now), till it fades.'''
    t = now.timestamp()
    if e.get('m') == 'hide' or fade(e) <= t:
        return False
    if e.get('m'):
        return True
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day = lambda n: (midnight + dt.timedelta(days=n + 1)).timestamp()
    k, lead = e['k'], app_config.calendar_lead_min * 60
    if k == 'work':
        return work and not e['a'] and e['s'] - lead <= t
    if k in LEAD:
        return e['s'] < day(LEAD[k])
    if e['a']:
        return e['s'] < day(0) and now.hour < noon_h
    return e['s'] - lead <= t

def shown_events(now: dt.datetime, pressed: bool = False) -> tuple[list[dict], int]:
    evs, users = events()
    work = working_home(now)
    up = [e for e in evs if due(e, now, work)]
    if pressed and not up:
        # pressed: what comes next anyway
        up = [e for e in evs if fade(e) > now.timestamp() and e['m'] != 'hide' and (e['k'] != 'work' or work)][:ROWS]
    return up, users


# Drawing.

def day_tag(t: float, now: dt.datetime) -> str:
    d = (dt.datetime.fromtimestamp(t).date() - now.date()).days
    if d <= 0:
        return ''
    if d == 1:
        return 'tmw'
    return dt.datetime.fromtimestamp(t).strftime('%a' if d < 7 else '%d/%m').lower()

def hm(t: float) -> str:
    return dt.datetime.fromtimestamp(t).strftime('%H:%M')

def length(e: dict) -> str:
    m = round((e['e'] - e['s']) / 60)
    return f'{m}m' if m < 60 else f'{m // 60}h{m % 60:02d}' if m % 60 else f'{m // 60}h'

def left(e: dict, now: dt.datetime) -> str:
    # Till it begins: 12m, 3h05, 2d 4h; begun: now.
    m = math.ceil((e['s'] - now.timestamp()) / 60)
    if m <= 0:
        return 'now'
    if m < 60:
        return f'{m}m'
    h = m // 60
    return f'{h}h{m % 60:02d}' if h < 24 else f'{h // 24}d {h % 24}h'

def soon(e: dict, now: dt.datetime) -> Frame | None:
    # On the right: begun or within the hour, the time left; work, its length.
    if e['a']:
        return None
    if e['s'] - now.timestamp() < 3600:
        return text(left(e, now), s_soon)
    return text(length(e), s_dim) if e['k'] == 'work' else None

@lru_cache(maxsize=64)
def bar(c: str, h: int = 7, w: int = 2) -> Frame:
    return Frame(Image.new('RGBA', (w, h), c), hash=('cal.bar', c, w, h))

def row(e: dict, now: dt.datetime, users: int, w: int) -> Frame:
    tag = day_tag(e['s'], now) if e['s'] > now.timestamp() else ''
    left_ = hstack([
        bar(color(e['c'] or e['u'])),
        bar(color(e['u']), 3) if users > 1 else None,
        text(tag, s_dim) if tag else None,
        text('all' if e['a'] else hm(e['s']), s_time),
    ], gap=1)
    right, c = soon(e, now), cake(e)
    room = w - left_.width - (right.width + 2 if right else 0) - 2 - (c.width + 1 if c else 0)
    title = hstack([c, text(label(e), s_title, width=max(room, 8))], gap=1)
    return hstack([left_, title, right], gap=2, width=w)

def countdown(e: dict, now: dt.datetime, w: int) -> Frame:
    # A marked one, counted down: the time left large, its title under it.
    c = cake(e)
    return vstack([
        hstack([icon('timer-outline', 9, '#e8a25c'), text(left(e, now), s_count),
                text(day_tag(e['s'], now) or ('' if e['a'] else hm(e['s'])), s_dim)], gap=2, align='bottom'),
        hstack([bar(color(e['c'] or e['u'])), c, text(label(e), s_title, width=w - 3 - (c.width + 1 if c else 0))], gap=1),
    ], gap=1)

def label(e: dict) -> str:
    # A birthday: the name, the cake says the rest.
    t = e['t'] or '…'
    if e['k'] != 'birthday':
        return t
    return re.sub(r"(['’]s)?\s*(birthday|anniversaire)\b|^(anniversaire|birthday)\s+(de\s+|d['’])?", '', t, flags=re.I).strip() or t

def cake(e: dict) -> Frame | None:
    return icon('cake-variant', 7, '#e88aa8') if e['k'] == 'birthday' else None

def width(fs: FrameState) -> int:
    return min(round(fs.config.width * 0.6), 120)

def rows(fs: FrameState, up: list[dict], users: int, name: str) -> Frame:
    # The counted down ones on top (one at a time), the rest in pages of ROWS.
    w = width(fs)
    counted = [e for e in up if e.get('m') == 'countdown']
    rest = [e for e in up if e.get('m') != 'countdown']
    top = None
    if counted:
        top = Slides(f'{name}.count', SlidesStyle(width=w, edge='bottom', fade=0.5)).mut(
            [((lambda e=e: countdown(e, fs.now, w)), row_s) for e in counted]).draw(fs)
    if not rest:
        return top
    pages = [vstack([row(e, fs.now, users, w) for e in rest[i:i + ROWS]], gap=1) for i in range(0, len(rest), ROWS)]
    body = pages[0]
    if len(pages) > 1:
        h = max(p.height for p in pages)
        body = Slides(f'{name}.rows', SlidesStyle(width=w, height=h, edge='bottom', fade=0.5)).mut(
            [((lambda p=p: p), row_s) for p in pages]).draw(fs)
    return vstack([top, body], gap=2) if top else body

def detail(fs: FrameState, e: dict) -> Frame:
    w = width(fs)
    start = dt.datetime.fromtimestamp(e['s'])
    span = 'all day' if e['a'] else f"{hm(e['s'])}-{hm(e['e'])}"
    ahead = not e['a'] and e['s'] - fs.now.timestamp() < 86400
    meta = (f"in {left(e, fs.now)}" if ahead and e['s'] > fs.now.timestamp() else None, cal_name(e['c']), e['u'],
            None if e['a'] else length(e))
    c = cake(e)
    pin = icon('map-marker-outline', 7, '#9a9a9a')
    return vstack([
        hstack([bar(color(e['c'] or e['u']), 9), c, text(label(e), s_wrap, width=w - 4 - (c.width + 2 if c else 0))], gap=2, align='top'),
        text(f"{start.strftime('%a %d').lower()} {span}", s_time, overflow='fit', width=w),
        hstack([pin, text(e['l'], s_meta, width=w - (pin.width + 1 if pin else 0))], gap=1) if e['l'] else None,
        text(' · '.join(dict.fromkeys(filter(None, meta))), s_meta, width=w),
    ], gap=1)

def details(fs: FrameState, up: list[dict], name: str) -> Frame:
    return Slides(f'{name}.detail', SlidesStyle(width=width(fs), edge='bottom', fade=0.4)).mut(
        [((lambda e=e: detail(fs, e)), row_s) for e in up]).draw(fs)

def week(fs: FrameState, users: int, name: str) -> Frame:
    '''Seven days from today: each a column of marks (one an event), the days with any in turn under it.'''
    evs, _ = events()
    work = working_home(fs.now)
    midnight = fs.now.replace(hour=0, minute=0, second=0, microsecond=0)
    days = [[e for e in evs if e['k'] != 'work' or work
             if e['s'] < (midnight + dt.timedelta(days=d + 1)).timestamp() and e['e'] > max((midnight + dt.timedelta(days=d)).timestamp(), fs.now.timestamp())]
            for d in range(7)]
    busy = [d for d in range(7) if days[d]] or [0]
    w = width(fs)
    def listing(d: int) -> Frame:
        title = 'today' if d == 0 else (midnight + dt.timedelta(days=d)).strftime('%A %d').lower()
        return vstack([text(title, s_meta, width=w), *[row(e, fs.now, users, w) for e in days[d][:ROWS]]], gap=1)
    slides = Slides(f'{name}.week', SlidesStyle(width=w, edge='bottom', fade=0.4)).mut([((lambda d=d: listing(d)), row_s) for d in busy])
    at = busy[slides.index(fs.tick)]
    cols = []
    for d, es in enumerate(days):
        dd = midnight + dt.timedelta(days=d)
        cols.append(vstack([
            text(dd.strftime('%a')[:2].lower(), TextStyle(font=fonts.microfont_35_reg, color='@accent' if d == at else '@fg2')),
            text(dd.strftime('%d'), s_dim),
            *[bar(color(e['c'] or e['u']), 2, 7) for e in es[:5]],
            text(f'+{len(es) - 5}', s_dim) if len(es) > 5 else None,
        ], gap=1, align='center'))
    strip = hstack(cols, gap=2, align='top')
    body = slides.draw(fs)
    return vstack([strip, body], gap=3)


# Taps: compact > detail > week > compact. Kept here, by screen; untouched for mode_s, back.

MODES = ('rows', 'detail', 'week')

class Taps(AppBaseModel):
    n: int = 0
    screens: dict[str, list] = {}       # screen -> [mode, at]

class TapsManager(PubSubStateManager[Taps]):
    model = Taps
    channels = ('di.pubsub.remote',)

    def process_message(self, channel: str, data: PubSubMessage):
        if data.action == 'calendar' and (screen := (data.payload or {}).get('screen')):
            mode, _ = self.state.screens.get(screen, ['rows', 0])
            to = (data.payload or {}).get('mode') or MODES[(MODES.index(mode) + 1) % len(MODES)]
            self.state.screens[screen] = [to, time.time()]

def mode(fs: FrameState) -> str:
    m, at = TapsManager().get_state(fs).screens.get(fs.config.name, ['rows', 0])
    return m if time.time() - at < mode_s else 'rows'

def tappable(f: Frame, fs: FrameState) -> Frame:
    return Frame(f.image, hash=('cal.tap', f.hash), targets=(Target(0, 0, f.width, f.height, 'calendar', {'screen': fs.config.name}),) + f.marks)

def composer(fs: FrameState) -> tuple[Frame | None, list[dict]]:
    pressed = shown.is_pressed(fs, 'calendar')
    m = mode(fs)
    up, users = shown_events(fs.now, pressed or m != 'rows')
    if not shown.up(fs, 'calendar', bool(up)) or not (up or m == 'week'):
        return None, up
    name = f'cal.{fs.config.name}'
    if m == 'week':
        f = week(fs, users, name)
    elif m == 'detail':
        f = details(fs, up, name)
    else:
        f = rows(fs, up, users, name)
    return tappable(f, fs), up

def widget(fs: FrameState) -> Widget:
    f, up = composer(fs)
    soon = f is not None and any(0 < e['s'] - fs.now.timestamp() < 900 and e['k'] != 'birthday' for e in up)
    # Tapped open, pressed or starting soon: it stays on top a while.
    held = mode(fs) != 'rows' or shown.is_pressed(fs, 'calendar')
    return Widget('calendar', f, priority=2 if soon or held else 0.6, focus=held, wait_time=10, style=card_style)
