import numpy as np

from PIL import Image, ImageDraw


def upscale(px: np.ndarray, scale: int = 16, gap: int = 3, gamma: float = 0.6) -> Image.Image:
    '''The matrix as round LEDs on black; gamma < 1 lifts dim LEDs the way the eye sees them lit.'''
    h, w, _ = px.shape
    img = Image.new('RGB', (w * scale, h * scale), (8, 8, 8))
    d = ImageDraw.Draw(img)
    rgb = (np.clip(px, 0, 1) ** gamma * 255).astype(np.uint8)
    for y in range(h):
        for x in range(w):
            c = tuple(int(v) for v in rgb[y, x])
            box = (x * scale + gap, y * scale + gap, (x + 1) * scale - gap, (y + 1) * scale - gap)
            d.ellipse(box, fill=c if any(c) else (22, 22, 22))
    return img


def filmstrip(frames: list[np.ndarray], scale: int = 8, cols: int = 10, pad: int = 4) -> Image.Image:
    tiles = [upscale(f, scale, max(1, scale // 5)) for f in frames]
    tw, th = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new('RGB', (min(cols, len(tiles)) * (tw + pad) + pad, rows * (th + pad) + pad), (40, 40, 40))
    for k, t in enumerate(tiles):
        sheet.paste(t, (pad + (k % cols) * (tw + pad), pad + (k // cols) * (th + pad)))
    return sheet


class PngSink:
    '''Writes the latest frame to a PNG (upscaled), for a look without the HAT.'''

    def __init__(self, path: str, scale: int = 16):
        self.path, self.scale = path, scale

    def show(self, px: np.ndarray, brightness: float = 1.0):
        upscale(px * brightness, self.scale).save(self.path)

    def off(self):
        pass

    close = off
