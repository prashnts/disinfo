'''Synthetic limn states, by scenario: each a list of (seconds, LimnState fields), looping.
Mirrors limn docs/leds.md's table (what leds.py would export), for previews and the HAT test.'''
import time

from .view import LimnState

LOCKED = dict(key='locked')
HOME = dict(pos=(0.1, 0.9, 0.0), **LOCKED)


def carried(tool: int, state: str = 'carried', **leds) -> dict:
    return {f'ui_tool_{tool}': state, **leds}


SCENARIOS: dict[str, list[tuple[float, dict]]] = {
    'idle': [(6, dict(leds={'ui_alert': 'ok'}, **HOME))],
    'ready': [(6, dict(leds=carried(43, ui_alert='ready'), pos=(0.4, 0.5, 0.2), **LOCKED))],
    'change': [
        (3, dict(leds=carried(45, 'target', ui_alert='busy_approach', ui_traffic_red='on'), pos=(0.7, 0.95, 0.0))),
        (2, dict(leds=carried(45, 'target', ui_alert='busy_engage', ui_traffic_yellow='on'),
                 pos=(0.85, 1.0, 0.3), key='unlocked')),
        (2, dict(leds=carried(45, 'target', ui_alert='busy_leave', ui_traffic_green='blink'),
                 pos=(0.85, 0.9, 0.0), **LOCKED)),
        (3, dict(leds=carried(45, 'untagged', ui_alert='success', ui_traffic_green='on'), **HOME)),
        (2, dict(leds=carried(45, 'untagged', ui_alert='reading', ui_tag='reading'), **HOME)),
        (3, dict(leds=carried(45, ui_alert='ready', ui_tag='ok'), **HOME)),
    ],
    'calibrate': [
        (2.5, dict(leds={'ui_icon': 'calibrate', 'ui_alert': 'working'}, pos=(0.5, 0.5, 0.6), **LOCKED)),
        (2.5, dict(leds=carried(42, ui_alert='working'), pos=(0.5, 0.5, 0.9), **LOCKED)),
        (2.5, dict(leds={'ui_icon': 'probe', 'ui_alert': 'working'}, pos=(0.3, 0.5, 1.0), **LOCKED)),
        (2.5, dict(leds={'ui_icon': 'mesh', 'ui_alert': 'working'}, pos=(0.6, 0.4, 0.8), **LOCKED)),
    ],
    'wipe': [
        (6, dict(leds={'ui_icon': 'wipe', 'ui_alert': 'waiting'}, **HOME)),
        (3, dict(leds={'ui_icon': 'wiped', 'ui_alert': 'waiting'}, **HOME)),
    ],
    'plot': [(0.5, dict(leds=carried(41, ui_alert='plotting'), progress=k / 40,
                        pos=(0.3 + 0.4 * (k % 7) / 7, 0.3 + 0.3 * (k % 5) / 5, 0.95 if k % 4 else 0.3),
                        **LOCKED)) for k in range(41)],
    'drying': [
        (2, dict(leds={'ui_icon': 'drying_2', 'ui_alert': 'drying_2'}, **HOME)),
        (2, dict(leds=carried(42, 'drying_2', ui_alert='drying_2'), **HOME)),
        (2, dict(leds=carried(44, 'drying_1', ui_alert='drying_2'), **HOME)),
    ],
    'sheet_full': [
        (5, dict(leds=carried(43, ui_alert='warn'), **HOME)),
        (2.5, dict(leds={'ui_icon': 'paper', 'ui_alert': 'warn'}, **HOME)),
    ],
    'error': [
        (3, dict(leds=carried(44, 'target', ui_alert='error_new', ui_traffic_red='blink'), **HOME)),
        (5, dict(leds=carried(44, 'target', ui_alert='error', ui_traffic_red='blink'), **HOME)),
    ],
    'hand': [
        (1.5, dict(leds={'ui_alert': 'attention_fast', 'ui_tag': 'listening'}, **HOME)),
        (2, dict(leds={'ui_alert': 'attention', 'ui_tag': 'listening'}, **HOME)),
        (1.5, dict(leds={'ui_alert': 'attention_slow', 'ui_tag': 'scanned'}, **HOME)),
        (2, dict(leds={'ui_alert': 'ok', 'ui_tag': 'taken'}, **HOME)),
    ],
    'klipper_down': [(6, dict(klipper='error'))],
    'offline': [(6, dict(klipper='offline'))],
}


def at(name: str, t: float) -> LimnState:
    '''The scenario's state t s in (looping); changed_at: when its step started.'''
    steps = SCENARIOS[name]
    period = sum(d for d, _ in steps)
    u, start = t % period, t - t % period
    for d, fields in steps:
        if u < d:
            return LimnState(changed_at=start, **fields)
        u -= d
        start += d
    return LimnState(**steps[-1][1])


def source(names: list[str], each: float = 12.0):
    '''A source cycling the scenarios, `each` s apiece (one: looping it).'''
    t0 = time.monotonic()

    def get() -> LimnState:
        t = time.monotonic() - t0
        k = int(t // each) % len(names)
        s = at(names[k], t - (t // each) * each if len(names) > 1 else t)
        s.changed_at = time.monotonic()     # always fresh: no idle dimming
        return s
    return get
