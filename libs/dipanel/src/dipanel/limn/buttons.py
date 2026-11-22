'''The Touch pHAT beside the matrix: 6 pads with LEDs (CAP1166, I2C 0x2C), numbered 1-6 left to right.

    main   1 lock / unlock the key   2 home   3 motors off   4 dock mode   5 -   6 the UI demo
    dock   1-5 pick the tool of holder 41-45 (DOCK T=..)   6 put the carried one back (UNDOCK)

Hold a pad HOLD s to fire it (dock mode opens on a tap): the screen shows what it will do and
the rail fills meanwhile; its LED blinks, then stays lit a moment once sent. In dock mode the
LEDs show the holders with a pen home, and 6 when one is carried. Nothing fires while a plot
runs or Klipper isn't ready. Unwatched for DOCK_TIMEOUT s, dock mode closes.'''
import logging

from dataclasses import dataclass
from typing import Callable, Protocol

HOLD = 0.8
DOCK_TIMEOUT = 10.0
FIRED_SHOW = 0.8
TOOLS = (41, 42, 43, 44, 45)


@dataclass
class ButtonsUI:
    '''What the view shows of the pads. pad: the one touched (1-6), hold: how far to firing 0..1;
    action: its name (styles.ICONS key or 'pick'); fired / refused: when its gcode went / was refused.'''
    mode: str = 'main'
    pad: int | None = None
    action: str | None = None
    tool: int | None = None
    hold: float = 0.0
    fired_at: float = -1e9
    refused_at: float = -1e9


class Pads(Protocol):
    def read(self) -> set[int]: ...
    def leds(self, on: set[int]): ...


def _carried(leds: dict) -> int | None:
    return next((t for t in TOOLS if leds.get(f'holder_{t}') == 'carried'), None)


class Buttons:
    def __init__(self, pads: Pads, send: Callable[[str], None]):
        self.pads, self.send = pads, send
        self.ui = ButtonsUI()
        self.pad, self.since, self.done = None, 0.0, False
        self.mode_at = 0.0
        self.lit: set[int] | None = None
        self.fired_pad = 1

    def action(self, pad: int, s) -> tuple[str, str | None, int | None]:
        '''-> (name, gcode or None, tool): what the pad does now.'''
        if self.ui.mode == 'dock':
            if pad == 6:
                return 'undock', 'UNDOCK', _carried(s.leds)
            return 'pick', f'DOCK T={40 + pad}', 40 + pad
        return {1: ('lock', 'K_UNLOCK' if s.key == 'locked' else 'K_LOCK', None),
                2: ('home', 'G28', None), 3: ('power', 'M84', None), 4: ('dock', None, None),
                6: ('play', 'UI_DEMO', None)}.get(pad, (None, None, None))

    def update(self, s, t: float) -> ButtonsUI:
        try:
            touched = self.pads.read()
        except OSError as e:
            logging.warning('touch pads: %s', e)
            touched = set()
        pad = min(touched) if touched else None
        ui = self.ui
        if getattr(s, 'night', False):          # night: a touch only wakes limn (its lights), nothing fires
            if pad is not None and self.pad is None:
                self.send('WAKE')
            self.pad, self.done = pad, True
            ui.pad, ui.hold = None, 0.0
            return ui
        if pad != self.pad:
            self.pad, self.since, self.done = pad, t, False
            if pad is not None:
                self.mode_at = t
        if ui.mode == 'dock' and pad is None and t - self.mode_at > DOCK_TIMEOUT:
            ui.mode = 'main'
        ui.pad, ui.hold = pad, 0.0
        if pad is not None:
            ui.action, gcode, ui.tool = self.action(pad, s)
            hold = 0.0 if ui.action == 'dock' else HOLD
            ui.hold = min(1.0, (t - self.since) / hold) if hold else 1.0
            if ui.hold >= 1 and not self.done and ui.action:
                self.done = True
                self._fire(ui, gcode, s, t)
        self._leds(s, t)
        return ui

    def _fire(self, ui: ButtonsUI, gcode: str | None, s, t: float):
        if ui.action == 'dock':
            ui.mode, self.mode_at = 'dock', t
            return
        if s.klipper != 'ready' or s.printing or (ui.action == 'undock' and ui.tool is None):
            ui.refused_at = t
            return
        logging.info('touch pad %s: %s', ui.pad, gcode)
        self.send(gcode)
        ui.fired_at, self.fired_pad = t, ui.pad
        if ui.mode == 'dock':
            ui.mode = 'main'

    def _leds(self, s, t: float):
        ui = self.ui
        on = set()
        if ui.mode == 'dock':
            on = {i + 1 for i, tool in enumerate(TOOLS) if s.leds.get(f'holder_{tool}') == 'occupied'}
            on |= {6} if _carried(s.leds) else set()
        if ui.pad is not None:
            blinking = ui.hold < 1 and int(t * 8) % 2
            on = (on - {ui.pad}) if blinking else (on | {ui.pad})
        elif t - ui.fired_at < FIRED_SHOW:
            on.add(self.fired_pad)
        if on != self.lit:
            try:
                self.pads.leds(on)
                self.lit = on
            except OSError as e:
                logging.warning('touch pad LEDs: %s', e)


class TouchPhat:
    '''Pimoroni Touch pHAT: CAP1166 at 0x2C. CHANNELS maps pads 1-6 (left to right: Back, A, B, C, D,
    Enter) to the chip's inputs/LEDs; check it, and LED polarity, on the hardware.'''
    ADDR, PRODUCT_ID = 0x2C, 0x51
    MAIN, STATUS, LED_LINK, LED_POLARITY, LED_OUT, PID = 0x00, 0x03, 0x72, 0x73, 0x74, 0xFD
    CHANNELS = (5, 4, 3, 2, 1, 0)

    def __init__(self, bus: int = 1):
        from smbus2 import SMBus
        self.bus = SMBus(bus)
        pid = self.bus.read_byte_data(self.ADDR, self.PID)
        if pid != self.PRODUCT_ID:
            raise OSError(f'no CAP1166 at 0x{self.ADDR:02x} (product id 0x{pid:02x})')
        self.bus.write_byte_data(self.ADDR, self.LED_LINK, 0x00)       # LEDs ours, not the touches'
        self.bus.write_byte_data(self.ADDR, self.LED_POLARITY, 0x00)
        self.leds(set())

    def read(self) -> set[int]:
        '''The pads touched since the last read, or still: the status latches until INT is cleared.'''
        bits = self.bus.read_byte_data(self.ADDR, self.STATUS)
        main = self.bus.read_byte_data(self.ADDR, self.MAIN)
        self.bus.write_byte_data(self.ADDR, self.MAIN, main & ~0x01)
        return {pad + 1 for pad, ch in enumerate(self.CHANNELS) if bits >> ch & 1}

    def leds(self, on: set[int]):
        self.bus.write_byte_data(self.ADDR, self.LED_OUT, sum(1 << self.CHANNELS[p - 1] for p in on))
