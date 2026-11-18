'''Stars and the moon in the sky view: where they are from home, approximately (a degree is plenty on an LED panel).

The bright stars are real (J2000 right ascension in hours, declination in degrees, magnitude): Orion's belt, the Big
Dipper, Cassiopeia and the brightest others; the faint ones are random, the same every time.
'''
import math
import random
import numpy as np
import cairocffi as cairo

from datetime import datetime, timezone
from suncalc.suncalc import getMoonPosition

bright = [
    (6.752, -16.72, -1.46), (14.261, 19.18, -0.05), (18.616, 38.78, 0.03), (5.278, 45.998, 0.08), (5.242, -8.20, 0.13),
    (7.655, 5.225, 0.34), (5.919, 7.407, 0.5), (19.846, 8.87, 0.77), (4.599, 16.51, 0.85), (16.49, -26.43, 1.06),
    (13.42, -11.16, 0.97), (7.755, 28.03, 1.14), (20.69, 45.28, 1.25), (10.14, 11.97, 1.35), (2.53, 89.26, 2.0), (7.577, 31.89, 1.58),
    (5.679, -1.943, 1.77), (5.603, -1.202, 1.69), (5.533, -0.299, 2.23),                                    # Orion's belt
    (11.062, 61.751, 1.8), (11.031, 56.382, 2.37), (11.897, 53.695, 2.44), (12.257, 57.033, 3.3),
    (12.900, 55.960, 1.77), (13.399, 54.925, 2.27), (13.792, 49.313, 1.86),                                  # the Big Dipper
    (0.675, 56.537, 2.24), (0.153, 59.15, 2.27), (0.945, 60.717, 2.47), (1.43, 60.24, 2.68), (1.907, 63.67, 3.35),   # Cassiopeia
    (3.791, 24.105, 2.87), (3.819, 24.053, 3.62), (3.747, 24.113, 3.7), (3.763, 24.368, 3.87), (3.772, 23.948, 4.18),
    (3.754, 24.467, 4.29),                                                                                    # the Pleiades
]
# Colour 0 blue-white .. 1 red: Sirius, Arcturus, Vega, Capella, Rigel, Betelgeuse, Aldebaran, Antares by index.
warm = {0: 0.1, 1: 0.75, 2: 0.1, 3: 0.45, 4: 0.05, 6: 0.95, 8: 0.85, 9: 1.0}
faint = 140


def catalog() -> np.ndarray:
    # (ra deg, dec deg, magnitude)
    rnd = random.Random(1609)       # Galileo's telescope
    rows = [(ra * 15, dec, mag) for ra, dec, mag in bright]
    rows += [(rnd.uniform(0, 360), math.degrees(math.asin(rnd.uniform(-1, 1))), rnd.uniform(3, 5)) for _ in range(faint)]
    return np.array(rows, np.float32)

_catalog = catalog()

def tint(k: float) -> tuple[float, float, float]:
    '''Star colour from 0 (blue-white) through white to 1 (orange-red).'''
    a, b, c = (0.75, 0.84, 1), (1, 0.97, 0.92), (1, 0.66, 0.42)
    lo, hi, f = (a, b, k / 0.4) if k < 0.4 else (b, c, (k - 0.4) / 0.6)
    return tuple(x + (y - x) * f for x, y in zip(lo, hi))

_rnd = random.Random(1610)
_tints = [tint(warm.get(i, _rnd.betavariate(2, 3))) for i in range(len(_catalog))]

def sidereal(t: float, lon: float) -> float:
    '''Local sidereal time, degrees.'''
    return (280.46061837 + 360.98564736629 * (t / 86400 + 2440587.5 - 2451545.0) + lon) % 360

def altaz(ra, dec, t: float, lat: float, lon: float):
    '''(bearing, altitude) in degrees of right ascensions and declinations in degrees.'''
    H = np.radians(sidereal(t, lon) - ra)
    d, phi = np.radians(dec), math.radians(lat)
    alt = np.degrees(np.arcsin(np.sin(phi) * np.sin(d) + np.cos(phi) * np.cos(d) * np.cos(H)))
    az = np.degrees(np.arctan2(-np.cos(d) * np.sin(H), np.sin(d) * np.cos(phi) - np.cos(d) * np.sin(phi) * np.cos(H))) % 360
    return az, alt

def stars_at(t: float, lat: float, lon: float):
    '''(bearing, altitude, magnitude, index) of the stars over the horizon, degrees.'''
    ra, dec, mag = _catalog.T
    az, alt = altaz(ra, dec, t, lat, lon)
    up = alt > 0
    return az[up], alt[up], mag[up], np.flatnonzero(up)

def moon_at(t: float, lat: float, lon: float) -> tuple[float, float, float]:
    '''(bearing, altitude, phase) of the moon: phase 0 new, 0.5 full, from the mean synodic month.'''
    p = getMoonPosition(datetime.fromtimestamp(t, timezone.utc), lat, lon)
    age = ((t / 86400 + 2440587.5 - 2451550.1) / 29.530588853) % 1
    return (math.degrees(p['azimuth']) + 180) % 360, math.degrees(p['altitude']), age

def draw_moon(ctx: cairo.Context, x: float, y: float, r: float, phase: float, alpha: float):
    '''A dim disc with its lit part: the right side while waxing, the left while waning (the tilt is not worth it).'''
    f = (1 - math.cos(2 * math.pi * phase)) / 2         # the lit fraction
    glow = cairo.RadialGradient(x, y, r, x, y, r * 5)
    glow.add_color_stop_rgba(0, 0.85, 0.88, 1, 0.14 * alpha * (0.3 + f))
    glow.add_color_stop_rgba(1, 0.85, 0.88, 1, 0)
    ctx.set_source(glow)
    ctx.arc(x, y, r * 5, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.55, 0.58, 0.68, 0.22 * alpha)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()
    if f < 0.02:
        return
    ctx.save()
    ctx.translate(x, y)
    if phase > 0.5:
        ctx.scale(-1, 1)
    ctx.arc(0, 0, r, -math.pi / 2, math.pi / 2)
    ctx.save()
    ctx.scale(max(abs(1 - 2 * f), 0.03), 1)
    if f < 0.5:
        ctx.arc_negative(0, 0, r, math.pi / 2, -math.pi / 2)
    else:
        ctx.arc(0, 0, r, math.pi / 2, 3 * math.pi / 2)
    ctx.restore()
    ctx.close_path()
    ctx.set_source_rgba(0.93, 0.94, 0.98, alpha)
    ctx.fill()
    ctx.restore()

def draw_stars(ctx: cairo.Context, t: float, lat: float, lon: float, to_px, in_view, visible: float):
    '''visible: 0..1, how dark the sky is (and how clear). Twinkles a little, once a second.'''
    if visible <= 0.02:
        return
    az, alt, mag, idx = stars_at(t, lat, lon)
    for b, e, m, i in zip(az, alt, mag, idx):
        if not in_view(float(b), 0):
            continue
        px, py = to_px(float(b), float(e))
        a = min(max(1.35 - 0.22 * float(m), 0.25), 1) * visible * (0.82 + 0.18 * math.sin(t * 1.7 + i * 2.3))
        ctx.set_source_rgba(*_tints[i], a)
        ctx.rectangle(round(px), round(py), 2 if m < 1 else 1, 2 if m < 1 else 1)
        ctx.fill()


# Planets from JPL's approximate Keplerian elements (Standish, 1800-2050): a au, e, I, L, long. perihelion, node (deg),
# each with its rate per Julian century; an arcminute or so, far under a pixel.
elements = {
    'mercury': ((0.38709927, 0.00000037), (0.20563593, 0.00001906), (7.00497902, -0.00594749), (252.25032350, 149472.67411175),
                (77.45779628, 0.16047689), (48.33076593, -0.12534081)),
    'venus': ((0.72333566, 0.00000390), (0.00677672, -0.00004107), (3.39467605, -0.00078890), (181.97909950, 58517.81538729),
              (131.60246718, 0.00268329), (76.67984255, -0.27769418)),
    'earth': ((1.00000261, 0.00000562), (0.01671123, -0.00004392), (-0.00001531, -0.01294668), (100.46457166, 35999.37244981),
              (102.93768193, 0.32327364), (0.0, 0.0)),
    'mars': ((1.52371034, 0.00001847), (0.09339410, 0.00007882), (1.84969142, -0.00813131), (-4.55343205, 19140.30268499),
             (-23.94362959, 0.44441088), (49.55953891, -0.29257343)),
    'jupiter': ((5.20288700, -0.00011607), (0.04838624, -0.00013253), (1.30439695, -0.00183714), (34.39644051, 3034.74612775),
                (14.72847983, 0.21252668), (100.47390909, 0.20469106)),
    'saturn': ((9.53667594, -0.00125060), (0.05386179, -0.00050991), (2.48599187, 0.00193609), (49.95424423, 1222.49362201),
               (92.59887831, -0.41897216), (113.66242448, -0.28867794)),
}
# Absolute magnitude (rings left out, phase as 0.02 mag/deg) and colour as the eye sees it.
looks = {'mercury': (-0.4, (0.9, 0.86, 0.8)), 'venus': (-4.4, (1, 1, 0.94)), 'mars': (-1.5, (1, 0.5, 0.3)),
         'jupiter': (-9.4, (1, 0.95, 0.84)), 'saturn': (-8.9, (1, 0.87, 0.6))}

def helio(name: str, T: float) -> np.ndarray:
    '''Heliocentric ecliptic position (au) at T Julian centuries from J2000.'''
    a, e, I, L, wb, node = (x + r * T for x, r in elements[name])
    M = math.radians((L - wb + 180) % 360 - 180)
    E = M + e * math.sin(M)
    for _ in range(6):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    x, y = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
    w, O, I = math.radians(wb - node), math.radians(node), math.radians(I)
    cw, sw, cO, sO, cI, sI = math.cos(w), math.sin(w), math.cos(O), math.sin(O), math.cos(I), math.sin(I)
    return np.array([(cw * cO - sw * sO * cI) * x + (-sw * cO - cw * sO * cI) * y,
                     (cw * sO + sw * cO * cI) * x + (-sw * sO + cw * cO * cI) * y,
                     sw * sI * x + cw * sI * y])

def planets_at(t: float, lat: float, lon: float) -> list[tuple[str, float, float, float]]:
    '''(name, bearing, altitude, magnitude) of the naked-eye planets, degrees.'''
    T = (t / 86400 + 2440587.5 - 2451545.0) / 36525
    earth, eps = helio('earth', T), math.radians(23.43928)
    out = []
    for name, (H, _) in looks.items():
        p = helio(name, T)
        x, y, z = p - earth
        y, z = y * math.cos(eps) - z * math.sin(eps), y * math.sin(eps) + z * math.cos(eps)
        d = math.sqrt(x * x + y * y + z * z)
        b, e = altaz(math.degrees(math.atan2(y, x)) % 360, math.degrees(math.asin(z / d)), t, lat, lon)
        r = float(np.linalg.norm(p))
        phase = math.degrees(math.acos(np.clip((r * r + d * d - float(earth @ earth)) / (2 * r * d), -1, 1)))
        out.append((name, float(b), float(e), H + 5 * math.log10(r * d) + 0.02 * phase))
    return out

def draw_planets(ctx: cairo.Context, t: float, lat: float, lon: float, to_px, in_view, visible: float):
    '''Steadier than the stars, in their colours; the bright ones (under magnitude -1) glow.'''
    if visible <= 0.02:
        return
    for name, b, e, m in planets_at(t, lat, lon):
        if e <= 0 or not in_view(b, 0) or m > 2:
            continue
        x, y = to_px(b, e)
        c, a = looks[name][1], min(max(1.2 - 0.2 * m, 0.4), 1) * visible * (0.92 + 0.08 * math.sin(t * 1.3 + len(name)))
        if m < -1:
            glow = cairo.RadialGradient(x, y, 0.5, x, y, 4)
            glow.add_color_stop_rgba(0, *c, 0.35 * a)
            glow.add_color_stop_rgba(1, *c, 0)
            ctx.set_source(glow)
            ctx.arc(x, y, 4, 0, 2 * math.pi)
            ctx.fill()
        ctx.set_source_rgba(*c, a)
        ctx.rectangle(round(x) - 1, round(y) - 1, 2, 2)
        ctx.fill()


def milky_way(n: int = 700) -> np.ndarray:
    '''(ra, dec, weight) dust along the galactic plane, thick and bright toward the centre (Sagittarius) and Cygnus,
    the same every time; plus Andromeda.'''
    rnd = random.Random(1923)       # Hubble's Cepheid in Andromeda
    aG, dG, lN = math.radians(192.85948), math.radians(27.12825), math.radians(122.93192)
    rows = []
    for _ in range(n):
        l = rnd.uniform(0, 2 * math.pi)
        core = (1 + math.cos(l)) / 2 + 0.35 * math.exp(-((l - math.radians(80)) / 0.3) ** 2)
        b = math.radians(rnd.gauss(0, 3 + 6 * core))
        sd = math.sin(dG) * math.sin(b) + math.cos(dG) * math.cos(b) * math.cos(lN - l)
        ra = aG + math.atan2(math.cos(b) * math.sin(lN - l), math.cos(dG) * math.sin(b) - math.sin(dG) * math.cos(b) * math.cos(lN - l))
        rows.append((math.degrees(ra) % 360, math.degrees(math.asin(sd)), 0.3 + 0.7 * core * rnd.random()))
    rows += [(10.68 + rnd.gauss(0, 0.6), 41.27 + rnd.gauss(0, 0.25), 0.9) for _ in range(6)]     # M31
    return np.array(rows, np.float32)

_milky = milky_way()

def draw_milky_way(ctx: cairo.Context, t: float, lat: float, lon: float, to_px, in_view, visible: float):
    '''Faint grain behind the stars, only in a properly dark sky.'''
    if visible <= 0.02:
        return
    ra, dec, wt = _milky.T
    az, alt = altaz(ra, dec, t, lat, lon)
    for b, e, k in zip(az, alt, wt):
        if e <= 0 or not in_view(float(b), 0):
            continue
        x, y = to_px(float(b), float(e))
        ctx.set_source_rgba(0.8, 0.84, 1, 0.3 * float(k) * visible)
        ctx.rectangle(round(x), round(y), 1, 1)
        ctx.fill()
