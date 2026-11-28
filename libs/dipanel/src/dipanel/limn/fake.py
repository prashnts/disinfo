'''Synthetic limn states, by scenario: each a list of (seconds, LimnState fields), looping.
Mirrors limn docs/leds.md's table (what leds.py would export), for previews and the HAT test.'''
import time

from dataclasses import replace

from .buttons import ButtonsUI
from .view import LimnState, TOOLS

LIT = {'connected': True, 'grams': 0.0, 'touches': 0, 'armed': False, 'taring': False}
PENS = {'41': {'color': '#1a1a1a'}, '42': {'color': '#d03020'}, '43': {'color': '#2050e0'},
        '44': {'color': '#20a040'}, '45': {'color': '#f0a000'}}
PENS = {k: {**v, 'name': n} for (k, v), n in zip(PENS.items(), (
    'Micron 03 black', 'Stabilo 88 red', 'Stabilo Test Blue', 'Stabilo 88 green', 'Stabilo 88 orange'))}
BASE = dict(key='locked', lit=LIT, tools=PENS, pos=(0.1, 0.9, 0.0))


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
        (2.5, dict(leds={**holders(43), 'ui_tool_45': 'target', 'ui_alert': 'busy_approach',
                         'ui_traffic_red': 'on'}, **{**BASE, 'pos': (0.85, 0.95, 0.0)})),
        (1.2, dict(leds={**holders(43), 'ui_tool_45': 'target', 'ui_alert': 'busy_engage',
                         'ui_traffic_yellow': 'on'}, **{**BASE, 'key': 'unlocked', 'pos': (0.95, 1.0, 0.3)})),
        (1.2, dict(leds={**holders(45), 'ui_tool_45': 'target', 'ui_alert': 'busy_engage',
                         'ui_traffic_yellow': 'on'}, **{**BASE, 'pos': (0.95, 1.0, 0.3)})),
        (2, dict(leds={**holders(45), 'ui_tool_45': 'target', 'ui_alert': 'busy_leave',
                       'ui_traffic_green': 'blink'}, **{**BASE, 'pos': (0.7, 0.95, 0.0)})),
        (2, dict(leds=carried(45, 'untagged', ui_alert='success', ui_traffic_green='on'), **BASE)),
        (2, dict(leds=carried(45, 'untagged', ui_alert='reading', ui_tag='reading'), **BASE)),
        (2, dict(leds=carried(45, ui_alert='ready', ui_tag='ok'), tag_ok=True, **BASE)),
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
    'plot': [(0.5, dict(leds=carried(41, ui_alert='plotting'), progress=k / 40, tag_ok=True, printing=True,
                        job='gcodes/card.gcode', **{**BASE, 'lit': lit(grams=0.0 if k % 4 else 90.0),
                        'pos': (0.3 + 0.4 * (k % 7) / 7, 0.3 + 0.3 * (k % 5) / 5, 0.95 if k % 4 else 0.3)}))
             for k in range(41)],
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
    'sleep': [(4, dict(leds={**holders(missing=(44,)), 'ui_alert': 'warn'}, changed_at=-1e9, **BASE))],
    'buttons': [
        (1.2, dict(leds=carried(43, ui_alert='ready'), tag_ok=True, buttons=ButtonsUI(pad=2, action='home'),
                   **BASE)),
        (0.6, dict(leds=carried(43, ui_alert='ready'), tag_ok=True, **BASE)),
        (2.0, dict(leds=carried(43, ui_alert='ready'), tag_ok=True, buttons=ButtonsUI(mode='dock'), **BASE)),
        (1.2, dict(leds=carried(43, ui_alert='ready'), tag_ok=True,
                   buttons=ButtonsUI(mode='dock', pad=5, action='pick', tool=45), **BASE)),
    ],
    'klipper_down': [(6, dict(klipper='shutdown', error="MCU 'lit' shutdown: Timer too close", **BASE))],
    # maintenance (the ext's maintenance.py): stripes over the top
    'maint_dev': [(3, dict(leds={**holders(missing=TOOLS), 'ui_alert': 'warn'}, maint='dev', **BASE)),
                  (3, dict(leds=carried(43, ui_alert='ready'), tag_ok=True, maint='dev', **{**BASE, 'key': 'unlocked'}))],
    'maint_moving': [(0.5, dict(leds=carried(41, ui_alert='ok'), tag_ok=True, maint='dev', motors=True,
                                **{**BASE, 'pos': (0.2 + 0.05 * k, 0.5, 0.4)})) for k in range(12)],
    'maint_warn': [(3, dict(leds=carried(43, 'untagged', ui_alert='warn', ui_tag='error'), maint='dev', **BASE)),
                   (3, dict(leds={**holders(43, h44='error'), 'ui_tool_44': 'target', 'ui_alert': 'error'},
                            maint='dev', motors=True, **BASE))],
    'maint_locked': [(6, dict(leds={**holders(), 'ui_alert': 'ok'}, maint='locked', **{**BASE, 'lit': lit(grams=120.0)}))],
    'maint_offline': [(3, dict(klipper='error', error="mcu 'lit': unable to connect", maint='offline', **BASE)),
                      (3, dict(leds={**holders(), 'ui_alert': 'ok'}, maint='offline', **BASE))],
    'maint_calibrate': [(4, dict(leds=carried(42, ui_icon='probe', ui_alert='working'), tag_ok=True, maint='off',
                                 calibrating=True, motors=True, **{**BASE, 'lit': lit(armed=True)}))],
    'maint_sleep': [(4, dict(leds={**holders(missing=(44,)), 'ui_alert': 'warn'}, maint='locked', changed_at=-1e9, **BASE))],
    'maint_night': [(4, dict(leds={**holders(), 'ui_alert': 'ok'}, maint='dev', night=True, **BASE))],
    'offline': [(6, dict(klipper='offline'))],
}


def at(name: str, t: float) -> LimnState:
    '''The scenario's state t s in (looping); changed_at: when its step started.'''
    steps = SCENARIOS[name]
    period = sum(d for d, _ in steps)
    u, start = t % period, t - t % period
    for d, fields in steps:
        if u < d:
            return LimnState(**{'changed_at': start, **fields})
        u -= d
        start += d
    return LimnState(**steps[-1][1])


# UI_DEMO: every state and effect in under a minute (scenario, s of it shown)
DEMO = [('idle', 1.5), ('sleep', 3), ('ready', 2), ('change', 10), ('tag_write', 4.5), ('calibrate', 8),
        ('plot', 5), ('buttons', 5), ('drying', 3), ('sheet_full', 2), ('error', 3), ('hand', 4),
        ('message', 3.5), ('klipper_down', 3), ('offline', 1.5)]
DEMO_SPAN = sum(d for _, d in DEMO)


def demo_at(t: float, now: float) -> LimnState:
    '''The demo t s in; changed_at fresh (now) but where a scenario sets it.'''
    for name, d in DEMO:
        if t < d:
            s = at(name, t)
            if 'changed_at' not in SCENARIOS[name][0][1]:
                s.changed_at = now
            if s.buttons and s.buttons.pad:     # held from its step's start, sent at 0.8 s
                held = t - (0.0 if t < 1.2 else 3.8)
                s.buttons = replace(s.buttons, hold=min(1.0, held / 0.8),
                                    fired_at=now - (held - 0.8) if held > 0.8 else -1e9)
            return s
        t -= d
    return at('idle', 0)


def source(names: list[str], each: float = 12.0):
    '''A source cycling the scenarios, `each` s apiece (one: looping it); ['demo']: the demo.'''
    t0 = time.monotonic()

    def get() -> LimnState:
        t = time.monotonic() - t0
        if names == ['demo']:
            return demo_at(t % DEMO_SPAN, time.monotonic())
        k = int(t // each) % len(names)
        s = at(names[k], t - (t // each) * each if len(names) > 1 else t)
        s.changed_at = time.monotonic()     # always fresh: no idle dimming
        return s
    return get
