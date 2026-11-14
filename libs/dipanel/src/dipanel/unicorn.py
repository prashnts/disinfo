import numpy as np

SOF = 0x72      # start of frame, then 16 x 16 x 3 bytes row by row


class UnicornHD:
    '''Pimoroni Unicorn HAT HD on SPI0 CE0: write-only, a frame takes ~0.75 ms at 9 MHz.

    rotate: quarter turns (np.rot90) from the buffer's layout to how the HAT is mounted;
    0: buffer (0, 0) is the top left as seen on the machine (2026-11-11).
    '''
    size = (16, 16)

    def __init__(self, bus: int = 0, device: int = 0, hz: int = 9_000_000, rotate: int = 0,
                 brightness: float = 1.0):
        import spidev
        self.spi = spidev.SpiDev()
        self.spi.open(bus, device)
        self.spi.max_speed_hz = hz
        self.rotate, self.brightness = rotate, brightness

    def show(self, px: np.ndarray, brightness: float = 1.0):
        px = np.rot90(px, self.rotate) if self.rotate else px
        out = np.clip(px * (255 * self.brightness * brightness) + 0.5, 0, 255).astype(np.uint8)
        self.spi.writebytes2(bytes([SOF]) + out.tobytes())

    def off(self):
        self.spi.writebytes2(bytes([SOF]) + bytes(768))

    def close(self):
        self.off()
        self.spi.close()
