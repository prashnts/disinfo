'''The Modulino Buzzer, ours now (from Arduino's library): a 4 kHz piezo behind one I2C command,
8 bytes: the frequency in Hz and the length in ms, both uint32 LE. It has no volume.'''
import struct
from time import monotonic, sleep
from typing import Callable, Iterable

from .modulino import Modulino
from .rtttl import rtttl_to_notes, NOTES

Note = tuple[str | int, int]    # a NOTES name or Hz (REST or 0: silence), and ms


class ModulinoBuzzer(Modulino):
    NOTES = NOTES
    default_addresses = [0x3C]
    release_ms = 5      # each note stops this early, so repeated notes stay apart

    def __init__(self, i2c_bus=None, address=None):
        super().__init__(i2c_bus, address, 'Buzzer')
        self.no_tone()

    def tone(self, frequency: int, length_ms: int = 0xFFFF, blocking: bool = False) -> None:
        self.write(bytearray(struct.pack('<II', frequency, length_ms)))
        if blocking:
            sleep(length_ms / 1000)

    def no_tone(self) -> None:
        self.write(bytearray(8))

    def play(self, notes: Iterable[Note], stopped: Callable[[], bool] = lambda: False) -> bool:
        '''The notes on one clock: a slow write or a late wake-up shortens the next wait, so
        nothing adds up over a melody. False if stopped, the buzzer silenced at once.'''
        at = monotonic()
        for note, ms in notes:
            if stopped():
                self.no_tone()
                return False
            hz = note if isinstance(note, int) else self.NOTES[note]
            if hz:
                self.tone(hz, max(int(ms) - self.release_ms, 1))
            at += ms / 1000
            sleep(max(0, at - monotonic()))
        return True

    def play_rtttl(self, rtttl: str) -> None:
        self.play(rtttl_to_notes(rtttl))
