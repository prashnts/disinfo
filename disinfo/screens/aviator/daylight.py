'''What the light coming in says about the sky over home: worked out once a minute in the data service, for all screens.

Sensei by the window (Home Assistant's lux and UV) and the desk's colour sensor (telemetry, its counts per channel),
each against the brightest it has seen with the sun where it is now: a window faces one way, the light it lets in
follows the sun's bearing more than the hour. That ratio says how much the cloud takes: about 1 clear (or the sun out),
a tenth a dark overcast, nothing with the shutter down. The desk's lamps are taken off its counts (learnt at night).
Open-Meteo's model (cover by height, radiation) is there for what a window can't tell, and stands in when it's blind.

di.daylight: {at, source ('light', 'shutter', 'night', 'none'), window (the sun in its view), b (0..1+), cloud, dark, sun,
broken (0..1 or None), warmth (None until a day of log), model {cloud, low, mid, high, kt}}.
'''
import json
import math
import time
import datetime as dt
import threading
import requests
import numpy as np

from suncalc import get_position

from disinfo.config import app_config
from .utils import home

KEY = 'di.daylight'
LOG_KEY = 'di.daylight.log'         # a JSON row a minute, newest first: [t, lux, uv, r, g, b, c, lamps..., far r, g, b, c,
                                    # far lamps..., kt] (cols())
ENV_KEY = 'di.daylight.env2'
SKY_KEY = 'di.weather.sky'
SKY_URL = 'https://api.open-meteo.com/v1/meteofrance'
AQ_URL = 'https://air-quality-api.open-meteo.com/v1/air-quality'
log_days = 14
az_step = 5             # degrees: the envelope's bins
min_alt = 3             # the sun under this: no daylight reading
night_alt = -8          # the lamps alone
shutter_b = 0.04        # under this with a bright model sky: the shutter's down

_desk = {'at': 0.0, 'rgbc': None}


def sun_at(t: float) -> tuple[float, float]:
    p = get_position(dt.datetime.fromtimestamp(t, dt.timezone.utc), home[1], home[0])
    return math.degrees(p['altitude']), (math.degrees(p['azimuth']) + 180) % 360

def clear_ghi(alt: float) -> float:
    # W/m² on a clear day (Haurwitz).
    s = math.sin(math.radians(alt))
    return 1098 * s * math.exp(-0.057 / s) if s > 0 else 0.0

sky_hourly = ('cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'shortwave_radiation', 'direct_radiation',
              'precipitation', 'temperature_2m', *(f'{k}_{p}hPa' for p in (850, 700, 500, 300, 250)
                                                   for k in ('temperature', 'relative_humidity', 'wind_speed', 'wind_direction')))

def fetch_sky() -> dict:
    '''Now, and by the hour 3 h back to 6 h ahead (hours: {name: [values]}, time in s), with the pressure levels the
    planes fly at (skystate.py, aloft.py).'''
    r = requests.get(SKY_URL, timeout=30, params={'latitude': home[0], 'longitude': home[1],
        'current': 'cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,shortwave_radiation,direct_radiation',
        'hourly': ','.join(sky_hourly), 'past_hours': 3, 'forecast_hours': 7, 'timeformat': 'unixtime', 'wind_speed_unit': 'ms'})
    r.raise_for_status()
    j = r.json()
    c = j['current']
    return {'at': time.time(), **{k: c[k] for k in ('cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high',
                                                     'shortwave_radiation', 'direct_radiation')}, 'hours': j['hourly']}

def fetch_aq() -> dict:
    '''The air's particles at home (CAMS Europe, µg/m³) and its index.'''
    r = requests.get(AQ_URL, timeout=30, params={'latitude': home[0], 'longitude': home[1], 'domains': 'cams_europe',
                                                 'current': 'pm2_5,pm10,european_aqi', 'timeformat': 'unixtime'})
    r.raise_for_status()
    c = r.json()['current']
    return {'at': c['time'], 'pm25': c['pm2_5'], 'pm10': c['pm10'], 'aqi': c['european_aqi']}

def sky_task():
    from disinfo.xbus import put
    try:
        doc = fetch_sky()
        try:
            doc['aq'] = fetch_aq()
        except Exception as e:
            print(f'daylight aq: {e!r}')
        put(SKY_KEY, json.dumps(doc), ex=3 * 3600)
        return True
    except Exception as e:
        print(f'daylight sky: {e!r}')
    return False

def on_telemetry(channel: str, msg):
    # The desk's light sensor, the latest only (the telemetry comes many times a second).
    p = msg.payload or {}
    if p.get('_node') != app_config.daylight_node:
        return
    ls = json.loads(p['data']).get('light_sensor') or {}
    if ls.get('rgbc'):
        _desk.update(at=time.time(), rgbc=ls['rgbc'])

def ha_history(entity: str, days: int) -> list[tuple[float, float]]:
    headers = {'Authorization': f'Bearer {app_config.ha_token.get_secret_value()}'}
    now, out = dt.datetime.now(dt.timezone.utc), []
    for k in range(days, 0, -1):
        a = now - dt.timedelta(days=k)
        r = requests.get(f'{app_config.ha_base_url}/api/history/period/{a.isoformat()}', headers=headers, timeout=60, params={
            'end_time': (a + dt.timedelta(days=1)).isoformat(), 'filter_entity_id': entity, 'minimal_response': '1', 'no_attributes': '1'})
        for s in r.json():
            for x in s:
                try:
                    out.append((dt.datetime.fromisoformat(x['last_changed']).timestamp(), float(x['state'])))
                except ValueError:
                    pass
    return out

def envelope(ts, vs) -> dict | None:
    '''The floor (the sun well down) and the brightest over it by the sun's bearing (p90 of each bin, by day).'''
    ts, vs = np.asarray(ts, float), np.asarray(vs, float)
    order = np.argsort(ts)
    ts, vs = ts[order], vs[order]
    if len(ts) < 100:
        return None
    # A row each 2 minutes at most: Sensei sends every few seconds.
    keep = np.r_[True, np.diff(ts // 120) > 0]
    ts, vs = ts[keep], vs[keep]
    alt, az = np.array([sun_at(t) for t in ts]).T
    night = vs[alt < night_alt]
    floor = float(np.median(night)) if len(night) > 20 else float(np.percentile(vs, 2))
    day = alt > min_alt
    bins = np.arange(0, 360, az_step)
    env = [float(np.percentile(vs[s] - floor, 90)) if (s := day & (abs((az - b + 180) % 360 - 180) < az_step * 1.5)).sum() >= 10 else None
           for b in bins]
    if sum(e is not None for e in env) < 5:
        return None
    return {'at': time.time(), 'floor': floor, 'env': env}

def env_at(e: dict, az: float) -> float | None:
    bins = np.arange(0, 360, az_step)
    ok = [i for i, v in enumerate(e['env']) if v is not None and v > 0]
    near = [i for i in ok if abs((bins[i] - az + 180) % 360 - 180) <= az_step * 2]
    if not near:
        return None
    return float(np.interp(az, bins[ok], [e['env'][i] for i in ok], period=360))

def lamps(names: list[str]) -> list[float] | None:
    from disinfo.utils.hass import get_entity
    out = []
    for name in names:
        e = get_entity(name)
        if e is None or e.state not in ('on', 'off'):
            return None
        out.append(round((e.attributes or {}).get('brightness') or 0) if e.state == 'on' else 0)
    return out

def cols() -> dict:
    '''Where a log row keeps each sensor's counts (r, g, b, c) and its lamps, and the model's kt.'''
    n, m = len(app_config.daylight_lamps), len(app_config.daylight_far_lamps)
    return {'desk': (3, 7, 7 + n), 'far': (7 + n, 11 + n, 11 + n + m), 'kt': 11 + n + m}

def part(row: list, k: str) -> tuple[list | None, list | None]:
    # A sensor's counts and its lamps' brightness, each None if missing (older rows are shorter).
    a, b, c = cols()[k]
    ys, ls = row[a:b], row[b:c]
    return ys if len(ys) == b - a and None not in ys else None, ls if len(ls) == c - b and None not in ls else None

def lamp_model(rows: list, k: str) -> np.ndarray | None:
    # A sensor's counts (r, g, b, c) from its lamps' brightness, the sun well down: [1 + lamps, 4].
    x, y = [], []
    for row in rows:
        ys, ls = part(row, k)
        if ys is not None and ls is not None and sun_at(row[0])[0] < night_alt:
            x.append([1, *(v / 255 for v in ls)])
            y.append(ys)
    if len(x) < 60:
        return None
    x, y = np.array(x), np.array(y)
    # Lamps never seen on can't be told apart: they count for nothing.
    seen = np.r_[True, x[:, 1:].max(axis=0) > 0]
    coef = np.zeros((x.shape[1], 4))
    coef[seen] = np.linalg.lstsq(x[:, seen], y, rcond=None)[0]
    return coef

def signatures(rows: list, k: str, coef=None) -> dict | None:
    '''The colour of the lamps (at night) and of the daylight (by day, the lamps off or a twentieth of the counts
    by the lamp model: a lamp left on all day), per count of the clear channel: [r, g, b, 1]. None until both are
    seen, or if they look the same.'''
    lamp, day = [], []
    for r in rows:
        ys, ls = part(r, k)
        if ys is None or ys[3] < 50:
            continue
        alt = sun_at(r[0])[0]
        if alt < night_alt:
            lamp.append(np.array(ys) / ys[3])
        elif alt > 10 and ys[3] > 200 and ls is not None:
            y = np.array(ys, float)
            if coef is not None:
                y = y - np.array([1, *(v / 255 for v in ls)]) @ coef
                if y[3] < 0.95 * ys[3]:
                    continue
            elif any(ls):
                continue
            day.append(y / y[3])
    if len(lamp) < 30 or len(day) < 30:
        return None
    lamp, day = np.median(lamp, axis=0), np.median(day, axis=0)
    return {'lamp': lamp.tolist(), 'day': day.tolist()} if np.abs(lamp - day)[:3].max() > 0.03 else None

def room_daylight(row: list, k: str, fit: dict | None) -> np.ndarray | None:
    '''A sensor's counts (r, g, b, c) from the daylight: the known lamps taken off (by their brightness, learnt at
    night), then what's left split by colour (another lamp on). None while neither is known.'''
    ys, ls = part(row, k)
    if ys is None or not fit:
        return None
    y = np.array(ys, float)
    known = fit['coef'] is not None and ls is not None
    if known:
        y = y - np.array([1, *(v / 255 for v in ls)]) @ np.array(fit['coef'])
    if sig := fit['sig']:
        day = np.array(sig['day'])
        a = np.clip(np.linalg.lstsq(np.array([day, sig['lamp']]).T, y, rcond=None)[0], 0, None)
        return a[0] * day
    return y if known else None

def room_fit(rows: list, k: str) -> dict:
    '''A sensor's lamps (by brightness and by colour), its daylight's envelope and its usual colour (log r/b).'''
    coef = lamp_model(rows, k)
    fit = {'coef': coef.tolist() if coef is not None else None, 'env': None, 'rb': None}
    fit['sig'] = signatures(rows, k, coef)
    day = [(r[0], d) for r in rows if (d := room_daylight(r, k, fit)) is not None]
    if len(day) > 2 * 720:
        fit['env'] = envelope([t for t, _ in day], [d[3] for _, d in day])
    rbs = [math.log(d[0] / d[2]) for t, d in day[::10] if d[0] > 0 and d[2] > 0 and sun_at(t)[0] > 10]
    fit['rb'] = float(np.median(rbs)) if len(rbs) > 100 else None
    return fit

def sun_split(rows: list, desk: dict, far: dict) -> dict | None:
    '''The desk's daylight over the far sensor's (log) by the sun's bearing, on grey days and on clear ones (the
    model's kt): the sun on the desk (or on the far one, at dawn) moves it from one to the other. Both see the same
    sky; only the direct sun tells them apart.'''
    kc = cols()['kt']
    pts = []
    for r in rows:
        if len(r) <= kc or r[kc] is None or (alt_az := sun_at(r[0]))[0] < min_alt:
            continue
        a, b = room_daylight(r, 'desk', desk), room_daylight(r, 'far', far)
        if a is not None and b is not None and a[3] > 1 and b[3] > 1:
            pts.append((alt_az[1], r[kc], math.log10(a[3] / b[3])))
    if len(pts) < 720:
        return None
    az, kt, q = map(np.array, zip(*pts))
    grey, clear = [], []
    for b in np.arange(0, 360, az_step):
        s = abs((az - b + 180) % 360 - 180) < az_step * 1.5
        grey.append(float(np.median(q[g])) if (g := s & (kt < 0.3)).sum() >= 10 else None)
        clear.append(float(np.median(q[c])) if (c := s & (kt > 0.65)).sum() >= 10 else None)
    return {'grey': grey, 'clear': clear}

def refresh(rows: list) -> dict:
    '''Once a day: Sensei's envelope from Home Assistant's history (more days than the log); from the log, the desk's
    and the far sensor's fits, and the sun's split between them.'''
    hist = ha_history(app_config.daylight_lux, log_days)
    envs = {'at': time.time(), 'sensei': envelope([t for t, _ in hist], [v for _, v in hist]),
            'desk': room_fit(rows, 'desk'), 'far': room_fit(rows, 'far')}
    envs['split'] = sun_split(rows, envs['desk'], envs['far'])
    return envs

def estimate(rows: list, envs: dict, sky: dict | None, now: float) -> dict:
    alt, az = sun_at(now)
    env_s, desk, far, split = envs.get('sensei'), envs.get('desk'), envs.get('far'), envs.get('split')
    model = None
    if sky and now - sky['at'] < 3 * 3600:
        model = {'cloud': sky['cloud_cover'] / 100, 'low': sky['cloud_cover_low'] / 100, 'mid': sky['cloud_cover_mid'] / 100,
                 'high': sky['cloud_cover_high'] / 100, 'kt': sky['shortwave_radiation'] / clear_ghi(alt) if alt > min_alt else None}
    out = {'at': now, 'alt': round(alt, 1), 'source': 'none', 'b': None, 'cloud': None, 'dark': None, 'sun': None,
           'broken': None, 'warmth': None, 'model': model}
    if alt < min_alt:
        out['source'] = 'night'
        return out
    start, end = app_config.aviator_window
    in_window = lambda a: (a - start) % 360 <= ((end - start) % 360 or 360)

    def far_ratio(row):
        # log10 of the far sensor's daylight over its brightest with the sun there: the sky's light, no sun on it.
        if far and far['env'] and (d := room_daylight(row, 'far', far)) is not None and (e := env_at(far['env'], sun_at(row[0])[1])):
            return math.log10(max(d[3], 1) / e)
        return None

    def ratio(row, far_too: bool):
        # log10 of the daylight over the brightest seen with the sun there: Sensei's and the desk's, the desk's
        # counting twice (the steadier one). The far one too with the sun behind the window: all see only the sky.
        _, a = sun_at(row[0])
        logs, weights = [], []
        if env_s and row[1] is not None and (e := env_at(env_s, a)):
            logs.append(math.log10(max(row[1] - env_s['floor'], 0.05) / e))
            weights.append(1)
        if desk and desk['env'] and (d := room_daylight(row, 'desk', desk)) is not None and (e := env_at(desk['env'], a)):
            logs.append(math.log10(max(d[3], 1) / e))
            weights.append(2)
        if far_too and (f := far_ratio(row)) is not None:
            logs.append(f)
            weights.append(1)
        return float(np.average(logs, weights=weights)) if logs else None

    recent = [r for r in rows if now - r[0] < 20 * 60]
    near = [v for r in recent if (v := ratio(r, False)) is not None]
    fars = [v for r in recent[:5] if (v := far_ratio(r)) is not None]
    lf = float(np.median(fars)) if fars else None
    window = in_window(az)
    if lf is not None and lf < math.log10(shutter_b) and near and np.median(near[:5]) > math.log10(0.2):
        lf = None       # the far window's shutter down (a heatwave): it says nothing
    logs = [v for r in recent if (v := ratio(r, not window and lf is not None)) is not None]
    if not logs:
        return out
    lb = float(np.median(logs[:5]))
    lb_near = float(np.median(near[:5])) if near else lb
    # The shutter's down when it's dark by the study window and not by the far one (the model says so without it).
    if lb_near < math.log10(shutter_b) and (lf > math.log10(0.2) if lf is not None else model is None or (model['kt'] or 0) > 0.35):
        out['source'] = 'shutter'
        return out
    # Dimmed by the cloud: none at 0.7 of the brightest, all at a seventh. The sun's out near the brightest.
    cloud = float(np.clip((-lb - 0.15) / 0.75, 0, 1))
    dark = float(np.clip((-lb - 0.6) / 0.8, 0, 1))
    sun = float(np.clip((lb + 0.4) / 0.3, 0, 1))
    if not window and model and model['kt'] is not None:
        # The sun behind the window: it sees only the sky across, as bright overcast as clear. The model says if the
        # sun's out; the light still says when it's dark.
        sun = float(np.clip((model['kt'] - 0.45) / 0.3, 0, 1)) * (1 - dark)
        cloud = max(float(np.clip((0.8 - model['kt']) / 0.6, 0, 1)), cloud if lb < -0.8 else 0)
    # The sun on the desk and not on the far sensor (or the other way, at dawn): out for sure, whatever the envelopes.
    i = round(az / az_step) % (360 // az_step)
    if split and (g := split['grey'][i]) is not None and (c := split['clear'][i]) is not None and abs(c - g) > 0.15:
        a, b = room_daylight(rows[0], 'desk', desk), room_daylight(rows[0], 'far', far)
        if a is not None and b is not None and a[3] > 1 and b[3] > 1:
            sun = float(np.clip((math.log10(a[3] / b[3]) - g) / (c - g), 0, 1)) * (1 - dark)
            out['split'] = round(sun, 3)
    out.update(source='light', window=window, b=round(10 ** lb, 3), cloud=round(cloud, 3), dark=round(dark, 3), sun=round(sun, 3),
               broken=round(float(np.clip(np.std(logs) / 0.2, 0, 1)), 3) if len(logs) >= 8 else None,
               far=round(10 ** lf, 3) if lf is not None else None)
    # The colour: redder or bluer than each sensor's daylight usually is.
    warm = [math.log(d[0] / d[2]) - f['rb'] for k, f in (('desk', desk), ('far', far))
            if f and f['rb'] is not None and (d := room_daylight(rows[0], k, f)) is not None and d[0] > 0 and d[2] > 0]
    if warm:
        out['warmth'] = round(float(np.mean(warm)), 3)
    return out


_refreshing = threading.Event()

def task():
    from disinfo.redis import db, publish
    from disinfo.xbus import put
    from disinfo.utils.hass import get_entity
    now = time.time()
    def ha(fn, *args):
        # Whatever's missing (an entity, a number, HA itself) is a None in the row: the rest goes on.
        try:
            return fn(*args)
        except Exception:
            return None
    num = lambda name: float(get_entity(name).state)
    desk = _desk['rgbc'] if now - _desk['at'] < 120 else None
    sky, alt = json.loads(db.get(SKY_KEY) or 'null'), sun_at(now)[0]
    kt = sky['shortwave_radiation'] / clear_ghi(alt) if sky and now - sky['at'] < 3 * 3600 and alt > min_alt else None
    row = [round(now), ha(num, app_config.daylight_lux), ha(num, app_config.daylight_uv), *(desk or [None] * 4),
           *(ha(lamps, app_config.daylight_lamps) or [None] * len(app_config.daylight_lamps)),
           *(ha(num, name) for name in app_config.daylight_far),
           *(ha(lamps, app_config.daylight_far_lamps) or [None] * len(app_config.daylight_far_lamps)),
           round(kt, 3) if kt is not None else None]
    db.lpush(LOG_KEY, json.dumps(row))
    db.ltrim(LOG_KEY, 0, log_days * 1440)

    envs = json.loads(db.get(ENV_KEY) or '{}')
    if now - envs.get('at', 0) > 86400 and not _refreshing.is_set():
        # A minute's work (HA's history): not in the scheduler's thread, the planes are polled there.
        def run():
            try:
                db.set(ENV_KEY, json.dumps(refresh([json.loads(r) for r in db.lrange(LOG_KEY, 0, -1)])), ex=3 * 86400)
            except Exception as e:
                print(f'daylight refresh: {e!r}')
            finally:
                _refreshing.clear()
        _refreshing.set()
        threading.Thread(target=run, daemon=True).start()
    out = estimate([json.loads(r) for r in db.lrange(LOG_KEY, 0, 30)], envs, sky, now)
    put(KEY, json.dumps(out), ex=15 * 60)
    publish('weather', 'daylight')
    if app_config.devmode:
        return True
    try:
        from disinfo.utils import ha_states
        pct = lambda v: None if v is None else v * 100
        ha_states.publish(app_config.daylight_node, {'clear': desk[3] if desk else None, 'daylight': pct(out['b']), 'sky_cloud': pct(out['cloud'])})
    except Exception as e:
        print(f'daylight ha: {e!r}')
    return True


def read(key: str) -> dict | None:
    # Renderers call it each frame: read again only once it changed.
    from disinfo.xbus import Docs
    return Docs().get(key)

def doc() -> dict | None:
    '''The latest estimate; None if it's older than 10 minutes (the data service down).'''
    d = read(KEY)
    return d if d and time.time() - d['at'] < 600 else None

def model() -> dict | None:
    '''Open-Meteo's cover over home, 0..1 (cloud, low, mid, high), straight from its fetch: there without the light.'''
    d = read(SKY_KEY)
    if not d or time.time() - d['at'] > 3 * 3600:
        return None
    return {k: d[f'cloud_cover_{k}' if k != 'cloud' else 'cloud_cover'] / 100 for k in ('cloud', 'low', 'mid', 'high')}
