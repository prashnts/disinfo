import json
import os

from ..moonraker import Moonraker
from .view import LimnState

OBJECTS = {
    'webhooks': ['state', 'state_message'],
    'limn': ['leds', 'lit', 'tools', 'tag', 'maintenance'],
    'stepper_enable': ['steppers'],
    'gcode_macro _K_STATE': ['unlocks'],
    'gcode_macro _UI': ['prompt', 'demo', 'live', 'live_p', 'night'],
    'toolhead': ['position', 'axis_minimum', 'axis_maximum', 'homed_axes'],
    'display_status': ['progress', 'message'],
    'print_stats': ['state', 'filename'],
}


Z_NEAR, Z_FAR = -3.0, 10.0      # Z's dot: right from about Z10 down to the paper
MAINT_FILE = '~/printer_data/config/limn-maintenance.json'     # the limn ext's (maintenance.py)


def maintenance(path: str = MAINT_FILE):
    '''() -> the level in the ext's file, read again when it changes; Klipper down too. No file: dev
    (the ext's default).'''
    path = os.path.expanduser(path)
    seen = {'mtime': -1, 'level': 'dev'}

    def get() -> str:
        try:
            mtime = os.stat(path).st_mtime_ns
        except OSError:
            mtime = None
        if mtime != seen['mtime']:
            seen['mtime'] = mtime
            try:
                with open(path) as f:
                    seen['level'] = str(json.load(f).get('level') or 'dev')
            except (OSError, ValueError, AttributeError):
                seen['level'] = 'dev'
        return seen['level']
    return get


def _pos(th: dict) -> tuple[float, float, float] | None:
    p, lo, hi = th.get('position'), th.get('axis_minimum'), th.get('axis_maximum')
    if not p or not lo or not hi or th.get('homed_axes') != 'xyz':
        return None
    frac = lambda i: min(1.0, max(0.0, (p[i] - lo[i]) / ((hi[i] - lo[i]) or 1)))
    return frac(0), frac(1), min(1.0, max(0.0, (Z_FAR - p[2]) / (Z_FAR - Z_NEAR)))


def source(url: str = 'ws://127.0.0.1:7125/websocket', mr: Moonraker | None = None, maint_file: str = MAINT_FILE):
    mr = mr or Moonraker(url, OBJECTS)
    level = maintenance(maint_file)
    calm = {'sig': None, 'at': 0.0}         # changed_at: the load cell's noise doesn't count

    def changed(s: LimnState) -> float:
        lit = s.lit or {}
        pos = tuple(round(v, 2) for v in s.pos) if s.pos else None
        sig = (repr(s.leds), s.key, pos, s.progress, s.klipper, s.prompt, s.message, s.phase, s.maint, s.motors,
               lit.get('touches'), lit.get('taring'), lit.get('armed'), round((lit.get('grams') or 0) / 20))
        if sig != calm['sig']:
            calm['sig'], calm['at'] = sig, mr.changed_at
        return calm['at']

    def get() -> LimnState:
        if not mr.live:
            return LimnState(klipper='offline', maint=level())
        unlocks = mr.get('gcode_macro _K_STATE', 'unlocks')
        printing = mr.get('print_stats', 'state') in ('printing', 'paused')
        phase = mr.get('gcode_macro _UI', 'live') or ''         # a live plot (plot/live.py)
        live_p = mr.get('gcode_macro _UI', 'live_p')
        if printing:
            progress = mr.get('display_status', 'progress')
        else:
            progress = max(0.0, live_p if isinstance(live_p, (int, float)) else 0.0) if phase else None
        klipper = mr.get('webhooks', 'state', 'ready') if mr.klippy else 'shutdown'
        s = LimnState(
            leds=mr.get('limn', 'leds') or {},
            key=None if unlocks is None or unlocks < 0 else ('locked' if unlocks == 0 else 'unlocked'),
            pos=_pos(mr.status.get('toolhead', {})),
            progress=progress,
            printing=printing or bool(phase),
            phase=phase,
            demo=mr.get('gcode_macro _UI', 'demo'),
            klipper=klipper,
            prompt=bool(mr.get('gcode_macro _UI', 'prompt')),
            message=mr.get('display_status', 'message') or '',
            error=(mr.get('webhooks', 'state_message') or '').split('\n')[0] if klipper != 'ready' else '',
            lit=mr.get('limn', 'lit'),
            tools=mr.get('limn', 'tools') or {},
            tag_ok=bool((mr.get('limn', 'tag') or {}).get('ok')),
            job=(mr.get('print_stats', 'filename') or '') if printing else '',
            night=bool(mr.get('gcode_macro _UI', 'night')),
            maint=level(),
            calibrating=bool((mr.get('limn', 'maintenance') or {}).get('calibrating')) and klipper == 'ready',
            motors=any((mr.get('stepper_enable', 'steppers') or {}).values()) and klipper == 'ready')
        s.changed_at = changed(s)
        return s
    return get
