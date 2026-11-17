from ..moonraker import Moonraker
from .view import LimnState

OBJECTS = {
    'webhooks': ['state', 'state_message'],
    'limn': ['leds', 'lit', 'tools', 'tag'],
    'gcode_macro _K_STATE': ['unlocks'],
    'gcode_macro _UI': ['prompt'],
    'display_status': ['progress', 'message'],
    'print_stats': ['state', 'filename'],
}


def source(url: str = 'ws://127.0.0.1:7125/websocket'):
    mr = Moonraker(url, OBJECTS)
    calm = {'sig': None, 'at': 0.0}         # changed_at: the load cell's noise doesn't count

    def changed(s: LimnState) -> float:
        lit = s.lit or {}
        sig = (repr(s.leds), s.key, s.progress, s.klipper, s.prompt, s.message,
               lit.get('touches'), lit.get('taring'), lit.get('armed'), round((lit.get('grams') or 0) / 20))
        if sig != calm['sig']:
            calm['sig'], calm['at'] = sig, mr.changed_at
        return calm['at']

    def get() -> LimnState:
        if not mr.live:
            return LimnState(klipper='offline')
        unlocks = mr.get('gcode_macro _K_STATE', 'unlocks')
        printing = mr.get('print_stats', 'state') in ('printing', 'paused')
        klipper = mr.get('webhooks', 'state', 'ready') if mr.klippy else 'shutdown'
        s = LimnState(
            leds=mr.get('limn', 'leds') or {},
            key=None if unlocks is None or unlocks < 0 else ('locked' if unlocks == 0 else 'unlocked'),
            progress=mr.get('display_status', 'progress') if printing else None,
            klipper=klipper,
            prompt=bool(mr.get('gcode_macro _UI', 'prompt')),
            message=mr.get('display_status', 'message') or '',
            error=(mr.get('webhooks', 'state_message') or '').split('\n')[0] if klipper != 'ready' else '',
            lit=mr.get('limn', 'lit'),
            tools=mr.get('limn', 'tools') or {},
            tag_ok=bool((mr.get('limn', 'tag') or {}).get('ok')),
            job=(mr.get('print_stats', 'filename') or '') if printing else '')
        s.changed_at = changed(s)
        return s
    return get
