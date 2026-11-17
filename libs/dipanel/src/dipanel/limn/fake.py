'''Synthetic limn states, by scenario: each a list of (seconds, LimnState fields), looping.
Mirrors limn docs/leds.md's table (what leds.py would export), for previews and the HAT test.'''
import time

from .view import LimnState, TOOLS

LIT = {'connected': True, 'grams': 0.0, 'touches': 0, 'armed': False, 'taring': False}
PENS = {'41': {'color': '#1a1a1a'}, '42': {'color': '#d03020'}, '43': {'color': '#2050e0'},
        '44': {'color': '#20a040'}, '45': {'color': '#f0a000'}}
BASE = dict(key='locked', lit=LIT, tools=PENS)


def holders(carried: int | None = None, missing=(), **states) -> dict:
    '''leds.py's holder_* states: all home but the carried one and `missing`.'''
    out = {}
    for t in TOOLS:
        state = 'carried' if t == carried else ('missing' if t in missing else 'occupied')
        out[f'holder_{t}'] = states.get(f'h{t}', state)
    return out


def carried(tool: int, state: str = 'carried', **leds) -> dict:
    return {**holders(tool), f'ui_tool_{tool}': state, **leds}


def lit(**kw) -> dict:
    return {**LIT, **kw}


SCENARIOS: dict[str, list[tuple[float, dict]]] = {
    'idle': [(6, dict(leds={**holders(), 'ui_alert': 'ok'}, **BASE))],
    'ready': [(6, dict(leds=carried(43, ui_alert='ready'), tag_ok=True, **BASE))],
    'change': [
        (3, dict(leds={**holders(43), 'ui_tool_45': 'target', 'ui_alert': 'busy_approach',
                       'ui_traffic_red': 'on'}, **BASE)),
        (1.2, dict(leds={**holders(43), 'ui_tool_45': 'target', 'ui_alert': 'busy_engage',
                         'ui_traffic_yellow': 'on'}, **{**BASE, 'key': 'unlocked'})),
        (1.2, dict(leds={**holders(45), 'ui_tool_45': 'target', 'ui_alert': 'busy_engage',
                         'ui_traffic_yellow': 'on'}, **BASE)),
        (2, dict(leds={**holders(45), 'ui_tool_45': 'target', 'ui_alert': 'busy_leave',
                       'ui_traffic_green': 'blink'}, **BASE)),
        (2.5, dict(leds=carried(45, 'untagged', ui_alert='success', ui_traffic_green='on'), **BASE)),
        (2, dict(leds=carried(45, 'untagged', ui_alert='reading', ui_tag='reading'), **BASE)),
        (3.5, dict(leds=carried(45, ui_alert='ready', ui_tag='ok'), tag_ok=True, **BASE)),
    ],
    'tag_write': [
        (3, dict(leds=carried(42, ui_alert='reading', ui_tag='writing'), **BASE)),
        (2.5, dict(leds=carried(42, ui_alert='ready', ui_tag='ok'), tag_ok=True, **BASE)),
        (4, dict(leds=carried(42, 'untagged', ui_alert='warn', ui_tag='error'), **BASE)),
    ],
    'calibrate': [
        (3, dict(leds=carried(42, ui_icon='calibrate', ui_alert='working'), tag_ok=True, **BASE)),
        (3, dict(leds=carried(42, ui_icon='probe', ui_alert='working'), tag_ok=True,
                 **{**BASE, 'lit': lit(taring=True)})),
        (1.5, dict(leds=carried(42, ui_icon='probe', ui_alert='working'), tag_ok=True,
                   **{**BASE, 'lit': lit(armed=True)})),
        (1, dict(leds=carried(42, ui_icon='probe', ui_alert='working'), tag_ok=True,
                 **{**BASE, 'lit': lit(armed=True, grams=140.0, touch=True, touches=1)})),
        (3, dict(leds=carried(42, ui_icon='mesh', ui_alert='working'), tag_ok=True,
                 **{**BASE, 'lit': lit(grams=30.0, touches=1)})),
    ],
    'wipe': [
        (5, dict(leds={**holders(), 'ui_icon': 'wipe', 'ui_alert': 'waiting'},
                 **{**BASE, 'lit': lit(grams=260.0)})),
        (3, dict(leds={**holders(), 'ui_icon': 'wiped', 'ui_alert': 'waiting'}, **BASE)),
    ],
    'plot': [(0.5, dict(leds=carried(41, ui_alert='plotting'), progress=k / 40, tag_ok=True,
                        job='gcodes/christmas-card-v3.gcode',
                        **{**BASE, 'lit': lit(grams=0.0 if k % 4 else 90.0)})) for k in range(41)],
    'drying': [
        (2, dict(leds={**holders(h42='drying_2', h44='drying_1'), 'ui_icon': 'drying_2',
                       'ui_tool_42': 'drying_2', 'ui_alert': 'drying_2'}, **BASE)),
        (2, dict(leds={**holders(h42='drying_2', h44='drying_1'), 'ui_tool_44': 'drying_1',
                       'ui_icon': 'drying_2', 'ui_alert': 'drying_2'}, **BASE)),
    ],
    'sheet_full': [(6, dict(leds=carried(43, ui_icon='paper', ui_alert='warn'), tag_ok=True, **BASE))],
    'error': [
        (3, dict(leds={**holders(43, h44='error'), 'ui_tool_44': 'target', 'ui_alert': 'error_new',
                       'ui_traffic_red': 'blink'}, **BASE)),
        (5, dict(leds={**holders(43, h44='error'), 'ui_tool_44': 'target', 'ui_alert': 'error',
                       'ui_traffic_red': 'blink'}, **BASE)),
    ],
    'hand': [
        (2.5, dict(leds={**holders(missing=(44,)), 'ui_alert': 'attention_fast', 'ui_tag': 'listening'}, **BASE)),
        (2, dict(leds={**holders(missing=(44,)), 'ui_alert': 'attention', 'ui_tag': 'listening'}, **BASE)),
        (1.5, dict(leds={**holders(missing=(44,)), 'ui_alert': 'attention_slow', 'ui_tag': 'scanned'}, **BASE)),
        (2, dict(leds={**holders(), 'ui_alert': 'ok', 'ui_tag': 'taken'}, **BASE)),
    ],
    'message': [(1, dict(leds={**holders(), 'ui_alert': 'ok'}, **BASE)),
                (6, dict(leds={**holders(), 'ui_alert': 'ok'}, message='pen 3 low on ink', **BASE))],
    'klipper_down': [(6, dict(klipper='shutdown', error="MCU 'lit' shutdown: Timer too close", **BASE))],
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
