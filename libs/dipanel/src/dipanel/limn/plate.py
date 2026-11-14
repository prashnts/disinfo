'''The plate over the matrix, from view.py's zones: what lets light out where.

    python -m dipanel.limn.plate --pitch 2.0 --out DIR

writes limn16-plate.svg (mm, for CAD: groups `outline`, `windows`, `labels`) and limn16-overlay.svg
(40 px a LED, the plate as seen, for the plot UI's Display panel). Print idea: face down, a light
skin first (the diffuser), then the dark grid with the windows; labels raised on the face.

Windows: one per LED where single pixels mean something (the bars, the stage, the progress), one per
zone where the zone speaks as one (the alert's diamond, the tag, the traffic light's dots).
Nothing over the gaps (row 4, row 14, column 4 holds the X Y Z K letters, column 11, 12-13).
'''
import argparse

from pathlib import Path

from .view import ALERT, BARS, TAG, STAGE, TRAFFIC, PROGRESS_ROW, W, H

# 3 x 5 letters for the bars' names, raised on the plate's face in column 4
LETTERS = {'X': '9.9|9.9|.9.|9.9|9.9', 'Y': '9.9|9.9|.9.|.9.|.9.',
           'Z': '999|..9|.9.|9..|999', 'K': '9.9|99.|9..|99.|9.9'}


class Plate:
    '''Shapes in LED units (1 = the pitch), drawn to an SVG at any scale.'''

    def __init__(self, wall: float):
        self.wall = wall            # in pitches
        self.windows: list[str] = []     # path data, even-odd: a window's islands are subpaths
        self.labels: list[str] = []

    def cells(self, x: int, y: int, w: int, h: int):
        '''A window over each LED of a box.'''
        g = self.wall / 2
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.windows.append(_box(i + g, j + g, 1 - self.wall, 1 - self.wall))

    def round(self, x: int, y: int, w: int, h: int):
        r, cx, cy = min(w, h) / 2 - self.wall / 2, x + w / 2, y + h / 2
        self.windows.append(f'M{cx - r:.4g},{cy:.4g} a{r:.4g},{r:.4g} 0 1,0 {2 * r:.4g},0 '
                            f'a{r:.4g},{r:.4g} 0 1,0 {-2 * r:.4g},0 Z')

    def alert(self, x: int, y: int, w: int, h: int):
        '''A diamond with a '!' left dark: lit, the sign itself glows.'''
        cx, cy, r = x + w / 2, y + h / 2, w / 2 - self.wall / 2
        bar = f'M{cx - .3:.4g},{cy - 1.3:.4g} h.6 v1.5 h-.6 Z M{cx - .3:.4g},{cy + .6:.4g} h.6 v.6 h-.6 Z'
        self.windows.append(f'M{cx},{cy - r} L{cx + r},{cy} L{cx},{cy + r} L{cx - r},{cy} Z {bar}')

    def tag(self, x: int, y: int, w: int, h: int):
        '''A square ring and a dot: the NFC mark of the old art, plain.'''
        g, t = self.wall / 2, 0.8
        o = f'M{x + g},{y + g} h{w - 2 * g} v{h - 2 * g} h{-(w - 2 * g)} Z'
        i = f'M{x + g + t},{y + g + t} v{h - 2 * (g + t)} h{w - 2 * (g + t)} v{-(h - 2 * (g + t))} Z'
        self.windows.append(f'{o} {i}')
        self.round(x + w / 2 - .6, y + h / 2 - .6, 1.2, 1.2)

    def letter(self, ch: str, x: int, y: int):
        '''Within one LED cell: 3 x 5 blocks, a little narrower than the cell.'''
        s = 0.8 / 5
        for r, row in enumerate(LETTERS[ch].split('|')):
            for c, v in enumerate(row):
                if v != '.':
                    self.labels.append(_box(x + .26 + c * s, y + .1 + r * s, s, s))


def _box(x: float, y: float, w: float, h: float) -> str:
    return f'M{x:.4g},{y:.4g} h{w:.4g} v{h:.4g} h{-w:.4g} Z'


def plate(wall: float) -> Plate:
    p = Plate(wall)
    p.alert(*ALERT)
    x0, y0, n = BARS
    for row, ch in enumerate('XYZK'):
        p.cells(x0, y0 + row, n, 1)
        p.letter(ch, x0 - 1, y0 + row)
    p.tag(*TAG)
    p.cells(*STAGE)
    for x, y in TRAFFIC.values():
        p.round(x, y, 2, 2)
    p.cells(0, PROGRESS_ROW, W, 1)
    return p


def cad_svg(p: Plate, pitch: float, margin: float) -> str:
    '''mm; the matrix's first LED centre at (margin + pitch / 2, margin + pitch / 2).'''
    w, h = W * pitch + 2 * margin, H * pitch + 2 * margin
    at = f'transform="translate({margin} {margin}) scale({pitch})"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">'
            f'<rect id="outline" width="{w}" height="{h}" fill="none" stroke="#000" stroke-width="0.1"/>'
            f'<path id="windows" {at} fill="#fff" stroke="#000" stroke-width="0.02" fill-rule="evenodd" '
            f'd="{" ".join(p.windows)}"/>'
            f'<path id="labels" {at} fill="#000" d="{" ".join(p.labels)}"/></svg>')


def overlay_svg(p: Plate, px: int = 40) -> str:
    '''The plate as seen, over the live LEDs: dark, clear in the windows, the letters light.'''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W * px} {H * px}">'
            f'<g transform="scale({px})"><path fill="#151515" fill-opacity="0.92" fill-rule="evenodd" '
            f'd="{_box(0, 0, W, H)} {" ".join(p.windows)}"/>'
            f'<path fill="#8a8f94" d="{" ".join(p.labels)}"/></g></svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pitch', type=float, required=True, help='mm between LED centres (measure: 15 gaps / 15)')
    ap.add_argument('--wall', type=float, default=0.8, help='mm of plate between windows (2 lines of 0.4)')
    ap.add_argument('--margin', type=float, default=2.0, help='mm around the matrix')
    ap.add_argument('--out', default='.')
    a = ap.parse_args()
    p = plate(a.wall / a.pitch)
    out = Path(a.out)
    (out / 'limn16-plate.svg').write_text(cad_svg(p, a.pitch, a.margin))
    (out / 'limn16-overlay.svg').write_text(overlay_svg(plate(0.8 / 2.0)))
    print(out / 'limn16-plate.svg', out / 'limn16-overlay.svg')


if __name__ == '__main__':
    main()
