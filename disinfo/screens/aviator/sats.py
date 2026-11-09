'''Satellites over home in the sky view: CelesTrak's elements (the data service, twice a day), SGP4 here.

Generous, not faithful: the stations, the ~150 bright ones and the last month's launches (the Starlink trains);
sunlit ones bright once the sky darkens, reddening into the earth's shadow, faint specks in it, a glint now and
then. Shapes, not to scale. Positions every 10 s, in between along the line (a few hundred metres off at most).
'''
import math
import json
import time
import numpy as np
import cairocffi as cairo

from sgp4 import omm
from sgp4.api import Satrec, SatrecArray

from .astro import sidereal

KEY = 'di.sats'
URL = 'https://celestrak.org/NORAD/elements/gp.php'
groups = ('stations', 'visual', 'last-30-days')
stations = {'ISS (ZARYA)': 'ISS', 'CSS (TIANHE)': 'CSS', 'HST': 'Hubble'}       # the rest of 'stations' is docked to them
step = 10               # s between positions
earth_r, wgs_a, wgs_f = 6371, 6378.137, 1 / 298.257
rim_km = 120            # over the earth's shadow: lit red through the air
# Magnitude at 1000 km by kind; drawn as bright as (fade - mag) / fade.
std_mag = {'ISS': -1.3, 'CSS': -0.5, 'Hubble': 2.2, 'sat': 3.5, 'starlink': 4, 'rocket': 3}
fade = 7
shadow_alpha = 0.18
follow_alpha = 0.75       # the view follows one that bright (or a named one) when nothing else is on
glint_every, glint_s, glint_rate = 45, 2.5, 0.04        # s windows, how long, the share of lit ones glinting in each
trail_s = (2, 4, 6)
body_color, panel_color, red_color = (1, 0.95, 0.85), (0.5, 0.62, 0.95), (1, 0.4, 0.22)


def task():
    '''The data service: the groups' elements into redis (CelesTrak asks for no more than every couple of hours).'''
    import requests
    from disinfo.xbus import put
    rows = {}
    try:
        for g in groups:
            r = requests.get(URL, params={'GROUP': g, 'FORMAT': 'json'}, headers={'User-Agent': 'disinfo'}, timeout=30)
            r.raise_for_status()
            for o in r.json():
                if g != 'stations' or o['OBJECT_NAME'].strip() in stations:
                    rows[o['NORAD_CAT_ID']] = o
    except Exception as e:
        print(f'sats: {e!r}')
        return False
    put(KEY, json.dumps(list(rows.values())), ex=5 * 86400)
    return True


def kind_of(name: str) -> str:
    name = name.strip()
    if name in stations:
        return stations[name]
    return 'starlink' if name.startswith('STARLINK') else 'rocket' if 'R/B' in name else 'sat'

_fleet = {}             # 'key' -> what it was built from, 'sats', 'names', 'kinds', 'mag'

def fleet():
    from disinfo.xbus import Docs
    doc = [o for o in Docs().get(KEY) or () if 'DEB' not in o['OBJECT_NAME']]
    key = hash(tuple((o['NORAD_CAT_ID'], o['EPOCH']) for o in doc))
    if doc and _fleet.get('key') != key:
        sats = []
        for o in doc:
            s = Satrec()
            omm.initialize(s, o)
            sats.append(s)
        kinds = [kind_of(o['OBJECT_NAME']) for o in doc]
        _fleet.update(key=key, sats=SatrecArray(sats), names=[stations.get(o['OBJECT_NAME'].strip()) for o in doc],
                      kinds=kinds, mag=np.array([std_mag[k] for k in kinds]), keys={})
    return _fleet if doc else None

def keyframe(f: dict, t0: int) -> np.ndarray:
    '''TEME km at t0 and t0 + step, (n, 2, 3); nan where SGP4 failed (decayed).'''
    if t0 not in f['keys']:
        jd = np.full(2, 2440587.5 + t0 // 86400)
        e, r, _ = f['sats'].sgp4(jd, (np.array([0, step]) + t0 % 86400) / 86400)
        r[e != 0] = np.nan
        f['keys'] = {k: v for k, v in f['keys'].items() if k >= t0 - 2 * step} | {t0: r}
    return f['keys'][t0]

def teme(f: dict, t: float) -> np.ndarray:
    t0 = int(t // step * step)
    r = keyframe(f, t0)
    u = (t - t0) / step
    return r[:, 0] * (1 - u) + r[:, 1] * u

def sun_dir(t: float) -> np.ndarray:
    # Low precision, of date: a hundredth of a degree.
    n = t / 86400 + 2440587.5 - 2451545.0
    g = math.radians(357.528 + 0.9856003 * n)
    lam = math.radians(280.460 + 0.9856474 * n + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 4e-7 * n)
    return np.array([math.cos(lam), math.cos(eps) * math.sin(lam), math.sin(eps) * math.sin(lam)])

def seen(r: np.ndarray, t: float, lat: float, lon: float, h_m: float):
    '''TEME km -> bearing, elevation (degrees), range km; km over the earth's shadow (negative: in it).'''
    th = math.radians(sidereal(t, 0))
    x, y = math.cos(th) * r[:, 0] + math.sin(th) * r[:, 1], -math.sin(th) * r[:, 0] + math.cos(th) * r[:, 1]
    p, l = math.radians(lat), math.radians(lon)
    e2 = wgs_f * (2 - wgs_f)
    n = wgs_a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    h = h_m / 1000
    dx = x - (n + h) * math.cos(p) * math.cos(l)
    dy = y - (n + h) * math.cos(p) * math.sin(l)
    dz = r[:, 2] - (n * (1 - e2) + h) * math.sin(p)
    east = -math.sin(l) * dx + math.cos(l) * dy
    north = -math.sin(p) * math.cos(l) * dx - math.sin(p) * math.sin(l) * dy + math.cos(p) * dz
    up = math.cos(p) * math.cos(l) * dx + math.cos(p) * math.sin(l) * dy + math.sin(p) * dz
    s = sun_dir(t)
    along = r @ s
    over = np.where(along > 0, np.inf, np.linalg.norm(r - np.outer(along, s), axis=1) - earth_r)
    return (np.degrees(np.arctan2(east, north)) % 360, np.degrees(np.arctan2(up, np.hypot(east, north))),
            np.sqrt(dx * dx + dy * dy + dz * dz), over)

def overhead(t: float, lat: float, lon: float, h_m: float):
    '''(fleet, indices over the horizon, bearing, elevation, range, over the shadow) at t, or None.'''
    if (f := fleet()) is None:
        return None
    b, e, d, o = seen(teme(f, t), t, lat, lon, h_m)
    up = np.flatnonzero(e > -1)
    return f, up, b[up], e[up], d[up], o[up]

def brightness(f: dict, up: np.ndarray, d: np.ndarray, over: np.ndarray) -> np.ndarray:
    lit = np.clip((fade - (f['mag'][up] + 5 * np.log10(d / 1000))) / fade, 0.45, 1)
    return np.where(over > 0, lit * np.clip(0.4 + over / rim_km, 0, 1), shadow_alpha)

def best(t: float, lat: float, lon: float, h_m: float, se: float, min_e: float = 20) -> tuple[float, float] | None:
    '''A station or a very bright one, sunlit, well up while the sky is dark: (bearing, elevation). Kept while it
    stays so.'''
    if se > -4 or (o := overhead(t, lat, lon, h_m)) is None:
        return None
    f, up, b, e, d, over = o
    a = brightness(f, up, d, over)
    ok = (e > min_e) & (over > 0) & ((a > follow_alpha) | np.array([bool(f['names'][n]) for n in up], bool))
    if not ok.any():
        _best.pop('n', None)
        return None
    i = np.flatnonzero(up == _best.get('n'))
    i = i[0] if len(i) and ok[i[0]] else int(np.argmax(np.where(ok, a, -1)))
    _best['n'] = up[i]
    return float(b[i]), float(e[i])

_best = {}

def glint(n: int, t: float) -> float:
    # Now and then a panel catches the sun: a short flash, the same for every screen.
    w = int(t // glint_every)
    h = math.sin(n * 12.9898 + w * 78.233) * 43758.5453 % 1
    if h > glint_rate:
        return 0
    u = (t - w * glint_every - h / glint_rate * (glint_every - glint_s)) / glint_s
    return math.exp(-((u - 0.5) * 4) ** 2) if 0 <= u <= 1 else 0

def shape(ctx: cairo.Context, kind: str, t: float):
    '''In units: the way it goes is up (-y), the panels across.'''
    rect = lambda x, y, w, h: ctx.rectangle(x, y, w, h)
    if kind == 'ISS':
        rect(-5, -0.25, 10, 0.5)
        for x in (-4.6, -3.4, 2.4, 3.6):
            rect(x, -2.2, 1, 4.4)
        rect(-0.6, -1.6, 1.2, 3.2)
    elif kind == 'CSS':
        rect(-0.5, -2, 1, 4)
        rect(-2.2, -0.4, 4.4, 0.8)
        rect(-5, -0.7, 2.6, 1.4)
        rect(2.4, -0.7, 2.6, 1.4)
    elif kind == 'Hubble':
        rect(-0.8, -2.5, 1.6, 5)
        rect(-3.2, -0.5, 2, 1)
        rect(1.2, -0.5, 2, 1)
    elif kind == 'starlink':
        rect(-1, -0.4, 2, 0.8)
        rect(1, -0.3, 3.5, 0.6)
    elif kind == 'rocket':
        # Tumbling.
        ctx.rotate(t * 0.7)
        rect(-0.6, -2, 1.2, 4)
    else:
        rect(-0.8, -0.8, 1.6, 1.6)
        rect(-4, -0.6, 2.8, 1.2)
        rect(1.2, -0.6, 2.8, 1.2)

def draw(ctx: cairo.Context, t: float, lat: float, lon: float, h_m: float, to_px, in_view, dark: float, w: int):
    '''The ones in view, dark 0..1 (how dark the sky, how clear). Returns [(name, x, y)] of the named ones, and
    whether a sunlit one is in view (the faint ones may move a step a second).'''
    if dark <= 0.02 or (o := overhead(t, lat, lon, h_m)) is None:
        return [], False
    f, up, b, e, d, over = o
    keep = np.array([in_view(float(x), 2) for x in b], bool) & (e > 0) if len(up) else np.zeros(0, bool)
    if not keep.any():
        return [], False
    up, b, e, d, over = up[keep], b[keep], e[keep], d[keep], over[keep]
    a = brightness(f, up, d, over) * dark
    # Where each was a few seconds ago, and will be in one: the trail, the way it goes on the screen.
    past = [seen(teme(f, t - s)[up], t - s, lat, lon, h_m)[:2] for s in trail_s]
    nb, ne = seen(teme(f, t + 1)[up], t + 1, lat, lon, h_m)[:2]
    unit = max(w / 800, 0.5) * 1.2
    named = []
    for i, n in enumerate(up):
        x, y = to_px(float(b[i]), float(e[i]))
        kind = f['kinds'][n]
        lit = over[i] > 0
        red = 1 - min(max(over[i] / rim_km, 0), 1) if lit else 0
        color = tuple(c + (r - c) * red for c, r in zip(body_color, red_color))
        g = glint(int(n), t) if lit else 0
        alpha = min(a[i] + g, 1)
        x0, y0 = x, y
        for k, (pb, pe) in enumerate(past if lit else ()):
            if not (np.isfinite(pe[i]) and pe[i] > 0):
                break
            px, py = to_px(float(pb[i]), float(pe[i]))
            ctx.set_source_rgba(*color, alpha * 0.3 * (1 - k / len(trail_s)))
            ctx.move_to(x0, y0)
            ctx.line_to(px, py)
            ctx.stroke()
            x0, y0 = px, py
        nx, ny = to_px(float(nb[i]), float(ne[i]))
        heading = math.atan2(nx - x, y - ny) if (nx, ny) != (x, y) else 0
        size = unit * (1.5 if kind in ('ISS', 'CSS') else 1.1 if kind == 'Hubble' else 0.9 if kind == 'sat' else 0.8)
        if not lit or size * 4 < 3:
            ctx.set_source_rgba(*color, alpha)
            ctx.rectangle(round(x), round(y), 2 if kind in ('ISS', 'CSS') and lit else 1, 2 if kind in ('ISS', 'CSS') and lit else 1)
            ctx.fill()
        else:
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(heading)
            ctx.scale(size, size)
            ctx.set_source_rgba(*tuple(c + (p - c) * (1 - red) for c, p in zip(color, panel_color)), alpha)
            shape(ctx, kind, t + int(n))
            ctx.fill()
            ctx.restore()
            ctx.set_source_rgba(*color, alpha)
            ctx.rectangle(round(x) - 0.5, round(y) - 0.5, 1.5, 1.5)
            ctx.fill()
        if g > 0.3:
            # The flash: a little cross.
            r = 2 + 4 * g
            ctx.set_source_rgba(1, 1, 1, g * 0.6)
            ctx.move_to(x - r, y)
            ctx.line_to(x + r, y)
            ctx.move_to(x, y - r)
            ctx.line_to(x, y + r)
            ctx.stroke()
        if f['names'][n] and lit:
            named.append((f['names'][n], round(x), round(y)))
    return named, bool((over > 0).any())
