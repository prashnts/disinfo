import io
import math
import time
import zlib
import base64
import json
import asyncio
import logging
import secrets
import threading

from collections import defaultdict, deque
from PIL import Image
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Body, Response, Header, HTTPException
from starlette.staticfiles import StaticFiles
from starlette.responses import RedirectResponse, StreamingResponse

from disinfo.drat.app_states import PubSubManager, PubSubMessage
from disinfo.drat.tools import trigger_motion
from disinfo.drat import shown
from disinfo.data_structures import AppBaseModel
from disinfo.redis import db, publish
from disinfo.xbus import Bus
from disinfo.utils.hass import HaWS
from disinfo.utils import ha_states
from disinfo.transport import RAW_CHANNEL, ENCODINGS, PNG, RGBZ, unpack_raw, pack_ws2, encode, changed_boxes, pack_regions, bounds
from discore.imops import apply_gamma

app = FastAPI()

frames = {}     # screen -> JSON payload, from renderers still publishing PNGs

ACTS_TTL = 10   # s: an act older than that (a beep) isn't worth playing any more
acts = defaultdict(lambda: deque(maxlen=64))    # screen -> (id, time, cmd), newest last
_act_id = 0


HISTORY = 8     # frames a client can be behind and still get regions

class Screen:
    '''The newest frame of a screen, encoded once per format. prev: the frames before it.'''

    def __init__(self, seq: int, size: tuple[int, int], rgbz: bytes, prev: 'Screen | None' = None):
        self.seq, self.size, self.rgbz, self.prev = seq, size, rgbz, prev
        self.encoded = {RGBZ: rgbz}
        self._rgb = None
        s, n = self, 1
        while s.prev and n < HISTORY:
            s, n = s.prev, n + 1
        s.prev = None

    @property
    def rgb(self) -> bytes:
        if self._rgb is None:
            self._rgb = zlib.decompress(self.rgbz)
        return self._rgb

    def encode(self, encoding) -> bytes:
        if encoding not in self.encoded:
            self.encoded[encoding] = encode(self.rgb, self.size, encoding) if isinstance(encoding, int) else self._jpeg(*encoding[1:])
        return self.encoded[encoding]

    def image(self) -> Image.Image:
        return Image.frombytes('RGB', self.size, self.rgb)

    def message(self, base_seq: int, encoding: int) -> bytes:
        '''What changed since frame base_seq, or the whole frame.'''
        key = ('message', base_seq, encoding)
        if key not in self.encoded:
            self.encoded[key] = self._regions(base_seq, encoding) or pack_ws2(self.seq, 0, (0, 0, *self.size), encoding, self.encode(encoding))
        return self.encoded[key]

    def _regions(self, base_seq: int, encoding: int) -> bytes | None:
        base = self.prev
        while base and base.seq != base_seq:
            base = base.prev
        if not base or base.size != self.size:
            return None
        boxes = changed_boxes(base.rgb, self.rgb, self.size)
        # Mostly changed: the whole frame is as small, and simpler.
        if sum(w * h for _, _, w, h in boxes) > self.size[0] * self.size[1] // 2:
            return None
        return pack_ws2(self.seq, base_seq, bounds(boxes), encoding, pack_regions(self.rgb, self.size, boxes, encoding))

    def _jpeg(self, w: int, h: int, quality: int) -> bytes:
        im = self.image()
        # Largest whole scale that fits: pixels stay square and sharp.
        k = max(1, min(w // im.width, h // im.height)) if w and h else 1
        with io.BytesIO() as out:
            im.resize((im.width * k, im.height * k), Image.Resampling.NEAREST).save(out, format='jpeg', quality=quality)
            return out.getvalue()

screens: dict[str, Screen] = {}
_loop = None
_changed: dict[str, asyncio.Event] = {}

def _wake(screen: str):
    if ev := _changed.pop(screen, None):
        ev.set()

def notify(screen: str):
    # From the pubsub threads. The loop is gone once the server stops.
    if _loop and not _loop.is_closed():
        try:
            _loop.call_soon_threadsafe(_wake, screen)
        except RuntimeError:
            pass

async def changed(screen: str, timeout: float):
    ev = _changed.setdefault(screen, asyncio.Event())
    try:
        await asyncio.wait_for(ev.wait(), timeout)
    except asyncio.TimeoutError:
        pass

def load_raw(channel: str, data: bytes):
    name, w, h, rgbz = unpack_raw(data)
    prev = screens.get(name)
    if prev and prev.rgbz == rgbz:
        return
    screens[name] = Screen((prev.seq if prev else 0) + 1, (w, h), rgbz, prev)
    notify(name)

Bus().on(RAW_CHANNEL, load_raw)


def load_frame(channel_name, message: PubSubMessage):
    dest = message.action
    payload = {
        'img': message.payload['img'],
        'd': dest,
    }
    frames[dest] = payload

targets = {}    # screen -> [[x, y, w, h, action, payload], ...] from the renderer, in the frame's px
awake = {}      # screen -> someone's there (its presence sensors): a display's backlight
held = {}       # screen -> the target a touch went down on, and when

def load_targets(channel_name, message: PubSubMessage):
    targets[message.action] = message.payload['targets']
    if awake.get(message.action) != message.payload.get('awake', True):
        awake[message.action] = message.payload.get('awake', True)
        notify(message.action)

def hold(t) -> float:
    return t[6] if len(t) > 6 else 0

def touched(screen: str, x: int, y: int, phase: str):
    '''A touch on a screen's frame: the target under it held on down, its action done on up inside it.
    A target with a hold acts once the touch stayed on it that long, not on up.'''
    hit = next((t for t in reversed(targets.get(screen, [])) if t[0] <= x < t[0] + t[2] and t[1] <= y < t[1] + t[3]), None)
    if phase == 'down':
        held[screen] = press = (hit, time.time()) if hit else None
        if hit and hold(hit):
            threading.Timer(hold(hit), held_long, (screen, press)).start()
    elif phase == 'move':
        if not held.get(screen) or hit == held[screen][0]:
            return
        held[screen] = None         # slid off it: no press
    elif phase == 'up':
        p = held.pop(screen, None)
        if p and p[0] == hit and not hold(hit):
            act(hit[4], hit[5])
    published_press(screen)

def held_long(screen: str, press):
    if held.get(screen) is press:       # still that touch
        held[screen] = None
        act(press[0][4], press[0][5])
        published_press(screen)

def published_press(screen: str):
    p = held.get(screen)
    publish('di.pubsub.touch', action=screen, payload={'pressed': [p[0][4], p[0][5]] if p else None})

def act(action: str, payload):
    # ha.call: a Home Assistant service, from here (one server; the renderers are many). Else as the remote's.
    if action == 'ha.call':
        HaWS().call_service(payload['service'], target=payload.get('target', {}), service_data=payload.get('data', {}))
    else:
        publish('di.pubsub.remote', action=action, payload=payload or {})

def load_acts(channel_name, message: PubSubMessage):
    # Ids in µs: they keep growing across server restarts, a client's since stays good.
    global _act_id
    _act_id = max(_act_id + 1, time.time_ns() // 1000)
    acts[message.payload['dest']].append((_act_id, time.time(), message.payload['cmd']))
    notify(message.payload['dest'])

def last_act(screen: str) -> int:
    return acts[screen][-1][0] if acts[screen] else 0

def acts_after(screen: str, since: int) -> tuple[list, int]:
    '''The acts a connection hasn't had, and the id to go on from. Each connection has its own: none drains them for the others.'''
    new = [a for a in list(acts[screen]) if a[0] > since and time.time() - a[1] < ACTS_TTL]
    return [cmd for _, _, cmd in new], new[-1][0] if new else since

def v1_payload(screen: str) -> dict | None:
    if s := screens.get(screen):
        return {'img': base64.b64encode(s.encode(PNG)).decode(), 'd': screen}
    return frames.get(screen)

def screen_image(screen: str) -> Image.Image | None:
    if s := screens.get(screen):
        return s.image()
    if screen in frames:
        with io.BytesIO(base64.b64decode(frames[screen]['img'])) as incoming:
            return Image.open(incoming).convert('RGB')

def publish_telemetry(screen: str, msg: dict):
    telemetry = msg.get('telemetry')
    node_id = msg.get('_node')
    if telemetry and node_id:
        # A channel per node: a process parses only the nodes it reads.
        publish(f'di.pubsub.telemetry.{node_id}', action='update', payload={'data': telemetry, '_node': node_id})

PubSubManager().attach('frames', ('di.pubsub.frames',), load_frame)
PubSubManager().attach('acts', ('di.pubsub.acts',), load_acts)
PubSubManager().attach('targets', ('di.pubsub.targets',), load_targets)

@app.get('/')
async def index() -> RedirectResponse:
    return RedirectResponse('/web/index.html')

class RemoteInput(AppBaseModel):
    action: str
    payload: dict[str, str | bool | None] | None = None

@app.get('/aviator/settings')
async def aviator_settings():
    # What the radar's controls show on load, by screen ('*': all): kept in redis by the state manager (aviator/state.py).
    from disinfo.screens.aviator import state, tasks
    num = lambda k, d: float(db.get(k) or d)
    return {**{k: state.read_scoped(key) for k, key in state.OpenedStateManager.kept.items()},
            'radius': num(state.RADIUS_KEY, tasks.radius_km), 'trail': num(state.TRAIL_KEY, tasks.trail_s), 'max_alt': num(state.MAX_ALT_KEY, 13000)}

@app.get('/aviator/sky')
async def aviator_sky():
    # For the sky view's controls: the bearings worth a look, the sun and moon, the planes, what each screen shows now.
    from disinfo.config import app_config
    from datetime import datetime, timezone
    from suncalc import get_position
    from disinfo.screens.aviator import astro, sky, state, skystate, skyline
    from disinfo.screens.aviator.utils import bearing, local_xy
    b = lambda lat, lon: round(bearing(*local_xy(lat, lon)), 1)
    doc, st, now = skystate.doc() or {}, state.read_state(), time.time()
    lat, lon = app_config.latitude, app_config.longitude
    sun = get_position(datetime.now(timezone.utc), lon, lat)
    q = ('sky.cover', 'sky.deck', 'sky.high', 'sky.haze', 'sky.sun', 'air.temp', 'air.wind', 'air.dir', 'precip.rate')
    return {'landmarks': [[n, b(lat, lon)] for n, lat, lon, *_ in sky.landmarks],
            'waypoints': [b(*w) for w in app_config.screen_data.aviator.landmarks],
            'window': app_config.aviator_window,
            'sun': [round((math.degrees(sun['azimuth']) + 180) % 360, 1), round(math.degrees(sun['altitude']), 1)],
            'moon': [round(x, 1) for x in astro.moon_at(now, lat, lon)[:2]],
            'sky': {k.split('.')[1]: skystate.v(doc, k) for k in q},
            'planes': [[h, p.get('flight') or h, p['bearing'], p.get('elev'), p['alt'], h in st.watched]
                       for h, p in st.planes.items() if 'bearing' in p],
            'scenes': [d[0] for d in sky.demo_scenes], 'demo_s': state.DEMO_S, 'hold_s': state.SKY_HOLD,
            'vantages': [m[0] for m in sky.landmarks if m[0] in sky.trips and skyline.landscape_path.exists() and db.exists(skyline.key(mark=m))],
            'live': {k.decode(): json.loads(x) for k, x in db.hgetall(state.LIVE_KEY).items()}, 'now': now}

@app.get('/shown')
async def shown_settings():
    # The widgets' checkboxes, the bottom stacks, zen by screen (drat/shown.py).
    s, now = shown.load(), time.time()
    return {'widgets': list(shown.WIDGETS), 'off': s.off, 'bottom': s.bottom,
            'zen': [k for k in s.zen if shown.zen_since(s, k, now)]}

@app.get('/smokes')
async def smokes_count():
    # The day's cigarettes, the actual estimate (the desk stops at 8+): screens/smokes.py.
    from disinfo.screens import smokes
    return smokes.doc() or {}

class NoteInput(AppBaseModel):
    screen: str = 'all'
    text: str | None = None             # '|' breaks lines
    minutes: float = 10
    steps: list[tuple[float, str]] | None = None    # timed: [[seconds, text], ...], after `start` s
    start: float = 0

@app.get('/note')
async def note_list():
    # The notes up, by screen ('all' under each screen's own): screens/note.py.
    from disinfo.screens import note
    return note.notes()

@app.post('/note')
async def note_put(n: NoteInput):
    from disinfo.screens import note
    if n.steps:
        note.put(n.screen, *note.steps(n.steps, n.start))
    else:
        note.put(n.screen, n.text, n.minutes * 60)
    return note.notes()

TRAIN_KEY = 'di.tof.train'      # the ToF training sessions: when each step was, to label the recordings by

class TrainInput(AppBaseModel):
    screen: str = 'distudy'
    steps: list[tuple[float, str]]  # [[seconds, text], ...]
    start: float = 10

@app.get('/tof/train')
async def tof_train_list():
    return [json.loads(x) for x in db.lrange(TRAIN_KEY, -20, -1)][::-1]

@app.post('/tof/train')
async def tof_train(n: TrainInput):
    # The steps on the screen (a timed note), its ToF recording for as long (and a bit), the session kept.
    from disinfo.screens import note
    value, ttl = note.steps(n.steps, n.start)
    note.put(n.screen, value, ttl)
    s = int(n.start + sum(s for s, _ in n.steps) + 10)
    publish('di.pubsub.acts', action='act', payload=dict(cmd=['tof', f'record:{s}', str(time.time())], dt=time.monotonic(), dest=n.screen))
    session = {'screen': n.screen, 't0': json.loads(value)['t0'], 'steps': n.steps, 'at': time.time()}
    db.rpush(TRAIN_KEY, json.dumps(session))
    return session

@app.delete('/note/{screen}')
async def note_clear(screen: str):
    from disinfo.screens import note
    note.put(screen, None)
    return note.notes()

from disinfo.screens.agenda import Sync as CalendarSync

@app.post('/calendar')
async def calendar_sync(s: CalendarSync, x_token: str = Header(''), token: str = ''):
    # The phones' Shortcut: the coming events (screens/agenda.py). Off till calendar_token is set.
    from disinfo.config import app_config
    from disinfo.screens import agenda
    want = app_config.calendar_token and app_config.calendar_token.get_secret_value()
    if not want or not secrets.compare_digest((x_token or token).encode(), want.encode()):
        raise HTTPException(403, 'calendar_token')
    d = agenda.put(s)
    return {'kept': len(d['events']), 'of': len(s.events)}

@app.get('/calendar')
async def calendar_sources():
    from disinfo.config import app_config
    from disinfo.screens import agenda
    return {'sources': agenda.sources(), 'token': bool(app_config.calendar_token), 'work': app_config.calendar_work,
            'shortcut': app_config.calendar_shortcut_url}

@app.get('/calendar/token')
async def calendar_token():
    # For the Shortcut's X-Token, on the web page (as trusted as the rest of it). Later: a signed one per phone.
    from disinfo.config import app_config
    return {'token': app_config.calendar_token and app_config.calendar_token.get_secret_value()}

@app.get('/calendar/events')
def calendar_events():
    # The calendar page (web/calendar.html): every event, its mark, on the card now or not; the birthdays kept.
    import datetime as dt
    from disinfo.config import app_config
    from disinfo.screens import agenda as A
    now = dt.datetime.now().astimezone()
    try:
        work = A.working_home(now)
    except Exception:
        work = None
    up = {e['id'] for e in A.shown_events(now)[0]}
    evs = [{**e, 'cn': A.cal_name(e['c']), 'color': A.color(e['c'] or e['u']), 'name': A.label(e), 'up': e['id'] in up}
           for e in A.every(raw=True)]
    legacy = sorted({n for d in A.docs().values() for n in d.get('birthdays', [])})
    return {'now': now.timestamp(), 'work_home': work, 'events': evs, 'sources': A.sources(),
            'birthdays': A.prefs().get('birthdays', []), 'legacy': legacy,
            'lead_min': app_config.calendar_lead_min, 'after_min': app_config.calendar_after_min}

class CalendarMark(AppBaseModel):
    id: str
    m: str | None = None

@app.put('/calendar/mark')
def calendar_mark(b: CalendarMark):
    from disinfo.screens import agenda as A
    if b.m is not None and b.m not in A.MARKS:
        raise HTTPException(400, f'm: one of {A.MARKS} or null')
    A.mark(b.id, b.m, next((e for e in A.every(raw=True) if e['id'] == b.id), None))
    return {'marks': A.prefs().get('marks', {})}

class CalendarBirthdays(AppBaseModel):
    names: list[str]

@app.put('/calendar/birthdays')
def calendar_birthdays(b: CalendarBirthdays):
    from disinfo.screens import agenda as A
    A.keep_birthdays(b.names)
    return {'birthdays': A.prefs().get('birthdays', [])}

@app.delete('/calendar/{source}')
async def calendar_forget(source: str):
    from disinfo.screens import agenda
    agenda.forget(source)
    return {'sources': agenda.sources()}

@app.get('/timers')
async def timers_list():
    # The timers (apps/timer.py), the known ones, the icons they can wear, the prefs.
    from disinfo.apps import timer as T
    ts = [{'pk': t.pk, 'label': t.label, 'icon': t.icon, 'duration': t.duration, 'end': t.target.timestamp(),
           'muted': t.muted, 'repeat': t.repeat, 'origin': t.origin, 'tail': t.tail, 'ringing': t.ringing()}
          for t in T.timers(time.time()) if t.left() > -t.tail]
    return {'now': time.time(), 'timers': ts, 'known': T.known(), 'icons': T.ICONS, 'prefs': T.prefs()}

class TimerInput(AppBaseModel):
    do: str                     # start, cancel, mute, repeat, shift, remember, forget, prefs
    pk: str = ''
    duration: int = 0
    secs: int = 0
    label: str = ''
    icon: str = ''
    repeat: bool = False
    from_front: bool | None = None

@app.post('/timers')
async def timers_do(i: TimerInput):
    from disinfo.apps import timer as T
    ts = T.timers(time.time())
    t = next((t for t in ts if t.pk == i.pk), None)
    match i.do:
        case 'start' if i.duration > 0:
            T.start(i.duration, i.label or 'T', i.icon or 'timer-outline', 'web', int(i.repeat))
        case 'cancel' if t:
            T.cancel(t.pk)
        case 'mute':
            T.mute(ts)
        case 'repeat' if t:
            t.repeat = int(i.repeat)
            t.save()
        case 'shift' if t:
            T.shift(t, i.secs)
        case 'remember' if i.icon and i.duration > 0:
            T.remember(i.icon, i.duration, i.label)
        case 'forget':
            T.forget(i.icon)
        case 'prefs' if i.from_front is not None:
            T.set_prefs(from_front=i.from_front)
    return await timers_list()

@app.get('/weather/diag')
async def weather_diag(hours: int = 36):
    '''Everything behind the weather card, for web/weather.html: the sky state, the stations, the blend, the scores.'''
    from disinfo.screens.weather import stations, forecast
    from disinfo.screens.aviator import skystate
    j = lambda k: json.loads(db.get(k) or 'null')
    rows = lambda k, n: [json.loads(r) for r in db.lrange(k, 0, n)]
    return {'now': time.time(), 'sky': j(skystate.KEY), 'obs': j(stations.KEY), 'baro': j(stations.BARO_KEY),
            'blend': j(forecast.KEY), 'skill': j(forecast.SKILL_KEY), 'buckets': forecast.buckets,
            'obs_log': rows(stations.LOG_KEY, hours * 10), 'verify': rows(forecast.VERIFY_KEY, 7 * 24)}

@app.get('/weather')
async def weather_page() -> RedirectResponse:
    return RedirectResponse('/web/weather.html')

@app.post('/remote')
async def trigger_remote(rinput: RemoteInput):
    publish('di.pubsub.remote', action=rinput.action, payload=rinput.payload or {})
    return {'status': 'ok'}

def _sounds():
    '''The buzzers' table (sounds.py in the panels' client): loaded by its path, its package needs a Pi.'''
    import importlib.util
    from pathlib import Path
    path = Path(__file__).parents[2] / 'clients/websocket-rpi-matrix/src/websocket_rpi_matrix/sounds.py'
    spec = importlib.util.spec_from_file_location('di_sounds', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

SOUND_SCREENS = ['distudy', 'disalon', 'didial', 'disalon_dial', 'divfd']
DUO_SCREENS = ['distudy', 'divfd']     # tunes go as their text (lite, modulino_buzzer: no flash for new ones)
UI_BY_NAME = ['divfd']                 # its ui.* by name: they cut each other short there

@app.get('/sounds')
async def sounds_list():
    s = _sounds()
    return {'screens': SOUND_SCREENS, 'tunes': list(s.TUNES),
            'sounds': [{'name': n, 'ms': sum(ms for _, ms in notes), 'rtttl': s.rtttl(n)} for n, notes in s.SOUNDS.items()]}

class SoundInput(AppBaseModel):
    screen: str
    name: str

@app.post('/sound')
async def sound_play(i: SoundInput):
    s = _sounds()
    if i.name != 'stop' and i.name not in s.SOUNDS:
        raise HTTPException(404, f'no sound {i.name}')
    text = i.screen in DUO_SCREENS and i.name in s.TUNES and not (i.screen in UI_BY_NAME and i.name.startswith('ui.'))
    sound = s.tune_text(s.TUNES[i.name]) if text else i.name
    publish('di.pubsub.acts', action='act',
            payload=dict(cmd=['buzzer', sound, f'web.{time.time():.3f}'], dt=time.monotonic(), dest=i.screen))
    return {'status': 'ok'}

class TriggerInput(AppBaseModel):
    endpoint: str

@app.post('/trigger')
async def trigger_actions(tinput: TriggerInput):
    if tinput.endpoint == 'motion':
        trigger_motion(state='on')
    return {'status': 'ok'}

@app.websocket('/ws/{screen}')
async def websocket_endpoint(websocket: WebSocket, screen: str, since: int | None = None):
    '''A frame for each message from the client, with the acts since the last one.
    since: the last acts_id the client had (after a reconnect), else the acts from now on.'''
    await websocket.accept()
    seen = last_act(screen) if since is None else since

    while True:
        try:
            data = await websocket.receive_text()
        except WebSocketDisconnect:
            return
        try:
            publish_telemetry(screen, json.loads(data))
        except json.JSONDecodeError:
            pass
        if payload := v1_payload(screen):
            new, seen = acts_after(screen, seen)
            await websocket.send_text(json.dumps({**payload, 'acts': new, 'acts_id': seen}))

# uvicorn's log with the time: a client stalled, when.
log = logging.getLogger('uvicorn.error')
for h in log.handlers + logging.getLogger('uvicorn').handlers:
    h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
slow_send_s = 1


@app.websocket('/ws2/{screen}')
async def websocket_v2(websocket: WebSocket, screen: str, fmt: str = 'rgbz', since: int | None = None):
    '''Pushes the newest frame as it changes: a slow client skips frames, never acts (sent first, since: as in /ws).
    From the client: telemetry, or {"resync": 1} for a whole frame.'''
    global _loop
    _loop = asyncio.get_running_loop()
    encoding = ENCODINGS[fmt]
    await websocket.accept()
    sent, seen = 0, last_act(screen) if since is None else since

    async def receive():
        nonlocal sent
        while True:
            try:
                msg = json.loads(await websocket.receive_text())
            except json.JSONDecodeError:
                continue
            if msg.get('resync'):
                sent = 0
                _wake(screen)
            if touch := msg.get('touch'):
                touched(screen, *touch)
            if (pts := msg.get('pad')) is not None:     # a touch pad's points: the renderer makes a pointer of them
                publish(f'di.pubsub.pad.{screen}', action='pad', payload={'pts': pts})
            if g := msg.get('gesture'):    # a gesture sensor's ('left', 'right', 'up', 'down') or 'near': the pad's too
                publish(f'di.pubsub.pad.{screen}', action='gesture', payload={'gesture': g})
            if tap := msg.get('tap'):       # its taps, made there
                publish(f'di.pubsub.pad.{screen}', action='tap', payload={'tap': tap})
            if xy := msg.get('pointer'):    # a pointer the display moves and draws itself
                publish(f'di.pubsub.pad.{screen}', action='pointer', payload={'xy': xy})
            publish_telemetry(screen, msg)
            if msg.get('telemetry') and msg.get('_node'):    # an ESP display's sensors: Home Assistant's too
                asyncio.create_task(asyncio.to_thread(ha_states.publish, msg['_node'], json.loads(msg['telemetry'])))

    async def timed(what: str, data: str | bytes):
        t = time.monotonic()
        await (websocket.send_bytes if isinstance(data, bytes) else websocket.send_text)(data)
        if (dt := time.monotonic() - t) > slow_send_s:
            log.warning(f'/ws2/{screen} {fmt} {websocket.client.host}: {what} ({len(data)} B) took {dt:.1f} s')

    async def send():
        nonlocal sent, seen
        last, told = time.monotonic(), None
        await timed('time', json.dumps({'time': time.time()}))     # displays without NTP (over USB) set their clock
        while True:
            # After each send, look again: what came during it woke no one.
            s = screens.get(screen)
            new, upto = acts_after(screen, seen)
            if awake.get(screen, True) != told:
                told = awake.get(screen, True)
                await timed('display', json.dumps({'display': {'on': told}}))
            elif new:
                await timed('acts', json.dumps({'acts': new, 'acts_id': upto}))
                seen, last = upto, time.monotonic()
            elif s and s.seq != sent:
                await timed('frame', await asyncio.to_thread(s.message, sent, encoding))
                sent, last = s.seq, time.monotonic()
            elif time.monotonic() - last > 2:
                await timed('alive', json.dumps({'alive': sent}))
                last = time.monotonic()
            else:
                await changed(screen, 1)

    tasks = [asyncio.create_task(receive()), asyncio.create_task(send())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
    finally:
        for t in tasks:
            t.cancel()

@app.get('/png/{screen}')
async def get_png_salon(screen: str, scale: int = 1, gamma: float = 1, fmt: str = 'png'):
    bim = screen_image(screen)
    if bim is None:
        return Response(status_code=404)
    with io.BytesIO() as outgoing:
        bim = apply_gamma(bim, gamma)
        bim = bim.resize((bim.width * scale, bim.height * scale), Image.Resampling.NEAREST)
        bim.save(outgoing, format=fmt)
        img = outgoing.getvalue()

    return Response(content=img, media_type=f'image/{fmt}')

# Displays that pull a screen as MJPEG (esp-displays): the stream, the buttons they show, their presses.
DISPLAY_BUTTONS = [
    {'title': 'Left', 'action': 'left'},
    {'title': 'Right', 'action': 'right'},
    {'title': 'Up', 'action': 'up'},
    {'title': 'Down', 'action': 'down'},
    {'title': 'News', 'action': 'show_news'},
    {'title': 'Metro', 'action': 'show_metro'},
    {'title': 'Sensors', 'action': 'show_sensors'},
    {'title': 'Printers', 'action': 'show_printers'},
    {'title': 'Motion', 'action': 'motion_toggle'},
    {'title': 'Radar', 'action': 'aviator.view'},     # map, sky, solar in turn
]

_jpegs = {}     # screen -> (png b64, w, h, quality, jpeg): one encode per frame and size


def screen_jpeg(screen: str, w: int, h: int, quality: int) -> bytes | None:
    if s := screens.get(screen):
        return s.encode(('jpeg', w, h, quality))
    if screen not in frames:
        return None
    b64 = frames[screen]['img']
    key = (b64, w, h, quality)
    if _jpegs.get(screen, (None,))[:4] == key:
        return _jpegs[screen][4]
    with io.BytesIO(base64.b64decode(b64)) as incoming, io.BytesIO() as outgoing:
        im = Image.open(incoming).convert('RGB')
        # Largest whole scale that fits: pixels stay square and sharp.
        k = max(1, min(w // im.width, h // im.height)) if w and h else 1
        im = im.resize((im.width * k, im.height * k), Image.Resampling.NEAREST)
        im.save(outgoing, format='jpeg', quality=quality)
        jpeg = outgoing.getvalue()
    _jpegs[screen] = (*key, jpeg)
    return jpeg


@app.get('/display/{screen}/stream.mjpg')
async def display_stream(screen: str, w: int = 0, h: int = 0, fps: float = 12, quality: int = 85):
    async def frames_():
        last = None
        while True:
            jpeg = screen_jpeg(screen, w, h, quality)
            if jpeg is not None and jpeg is not last:
                last = jpeg
                yield (b'--diframe\r\nContent-Type: image/jpeg\r\n'
                       b'Content-Length: ' + str(len(jpeg)).encode() + b'\r\n\r\n' + jpeg + b'\r\n')
            await asyncio.sleep(1 / min(max(fps, 1), 30))

    return StreamingResponse(frames_(), media_type='multipart/x-mixed-replace; boundary=diframe',
                             headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


@app.get('/display/{screen}/buttons')
async def display_buttons(screen: str):
    return {'kind': 'disinfo', 'screen': screen, 'buttons': DISPLAY_BUTTONS}


@app.post('/display/{screen}/press')
async def display_press(screen: str, rinput: RemoteInput):
    publish('di.pubsub.remote', action=rinput.action, payload=rinput.payload or {})
    return {'status': 'ok'}


app.mount('/web', StaticFiles(directory='web'), name='web')
app.mount('/mdi', StaticFiles(directory='assets/mdi'), name='mdi')
