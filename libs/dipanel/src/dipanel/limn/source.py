from ..moonraker import Moonraker
from .view import LimnState

OBJECTS = {
    'webhooks': ['state'],
    'limn': ['leds'],
    'toolhead': ['position', 'axis_minimum', 'axis_maximum', 'homed_axes'],
    'gcode_macro _K_STATE': ['unlocks'],
    'gcode_macro _UI': ['prompt'],
    'display_status': ['progress'],
    'print_stats': ['state'],
}
Z_NEAR, Z_FAR = -3.0, 10.0      # leds.cfg ui_z_position: lit from about Z3.5 down


def _pos(th: dict) -> tuple[float, float, float] | None:
    p, lo, hi = th.get('position'), th.get('axis_minimum'), th.get('axis_maximum')
    if not p or not lo or not hi or th.get('homed_axes') != 'xyz':
        return None
    frac = lambda i: min(1.0, max(0.0, (p[i] - lo[i]) / ((hi[i] - lo[i]) or 1)))
    return frac(0), frac(1), min(1.0, max(0.0, (Z_FAR - p[2]) / (Z_FAR - Z_NEAR)))


def source(url: str = 'ws://127.0.0.1:7125/websocket'):
    mr = Moonraker(url, OBJECTS)

    def get() -> LimnState:
        if not mr.live:
            return LimnState(klipper='offline')
        unlocks = mr.get('gcode_macro _K_STATE', 'unlocks')
        printing = mr.get('print_stats', 'state') in ('printing', 'paused')
        return LimnState(
            leds=mr.get('limn', 'leds') or {},
            pos=_pos(mr.status.get('toolhead', {})),
            key=None if unlocks is None or unlocks < 0 else ('locked' if unlocks == 0 else 'unlocked'),
            progress=mr.get('display_status', 'progress') if printing else None,
            klipper=mr.get('webhooks', 'state', 'ready') if mr.klippy else 'shutdown',
            prompt=bool(mr.get('gcode_macro _UI', 'prompt')),
            changed_at=mr.changed_at)
    return get
