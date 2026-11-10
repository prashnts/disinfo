from dataclasses import dataclass, replace as dc_replace
from textwrap import wrap
from typing import Literal, Optional, Union
from functools import lru_cache

from PIL import Image, ImageDraw

from .elements import Frame, Ink, TrimParam, Box, UNBOUNDED
from .layouts import vstack
from . import fonts
from .fonts import TTFFont
from .color import Palette, palette, resolve, capped

@dataclass(frozen=True)
class TextStyle:
    # A color, or a token ('@fg'): drawn in the palette's, held to the glare cap of the font's stroke.
    color: str          = '@fg'
    outline: int        = 0
    outline_color: str  = '#000'
    font: Optional[TTFFont] = None     # fonts.default

    width: int          = -1

    # Following are applicable to mutliline text.
    spacing: int        = 1
    line_width: int     = 20

    # In a given width: 'fit' cuts, 'wrap' breaks into lines (max_lines, 0: any), 'bounce' slides to its end and
    # back on the frame's tick (scroller.bounced; in the style's own width, a layout's: as 'fit').
    overflow: Literal['visible', 'fit', 'wrap', 'bounce'] = 'visible'
    max_lines: int      = 0

    # Hacks to make some fonts look better
    trim: Union[int, TrimParam] = 0

    @property
    def trims(self) -> TrimParam:
        if isinstance(self.trim, int):
            return TrimParam(self.trim, self.trim, self.trim, self.trim)
        return self.trim

    @property
    def ttf(self) -> TTFFont:
        return self.font or fonts.default

    @property
    def line_spacing(self) -> int:
        return max(self.ttf.spacing, self.spacing)

    def resolved(self) -> 'TextStyle':
        '''The style with its tokens turned to the palette's colors: what it draws and hashes with.'''
        if not self.color.startswith('@') and not self.outline_color.startswith('@'):
            return self
        p, known = palette(), self.__dict__.get('_resolved')
        if known is None or known[0] is not p:
            known = (p, _resolved(self, p))
            object.__setattr__(self, '_resolved', known)
        return known[1]

@lru_cache(maxsize=1024)
def _resolved(style: TextStyle, p: Palette) -> TextStyle:
    color = resolve(style.color)
    if style.color.startswith('@') and (cap := p.hero_glare if style.color.startswith('@hero') else p.glare):
        color = capped(color, style.ttf.stem, cap)
    return dc_replace(style, color=color, outline_color=resolve(style.outline_color))

# Used as a fallback image when the text value is missing.
EmptyTextFallback = Image.new('RGBA', (1, 1), (0, 0, 0, 0))

class Text(Frame):
    def __init__(
        self,
        value: Optional[str] = None,
        style: TextStyle = TextStyle(),
    ):
        self.value = value
        self.style = style.resolved()
        self.hash = (self.__class__.__name__, self.value, self.style)

        self.draw_text()

    def populate_frame(self, im: Image.Image):
        self.image = im
        self.width = im.width
        self.height = im.height
        # Its glyphs, for the guard; an outline is a guard of its own.
        self._targets = ()
        if im is not EmptyTextFallback and not self.style.outline:
            self._targets = (Ink(0, 0, im.width, im.height, im.getchannel('A'), self.style.color, self.style.ttf.stem),)
        if self.style.trim:
            trim = self.trim(*self.style.trims)
            self.image = trim.image
            self.width = trim.width
            self.height = trim.height
            self._targets = trim.marks

    def draw_text(self):
        value = self.value
        if not value:
            return self.populate_frame(EmptyTextFallback)

        runs = self.style.ttf.runs(value)
        if len(runs) > 1 or runs and runs[0][0] is not self.style.ttf:
            return self.populate_frame(self._draw_runs(runs))
        if not (value := runs[0][1] if runs else ''):
            return self.populate_frame(EmptyTextFallback)

        o = self.style.outline
        # If the text has outline the bounding box needs to be adjusted
        # in both axes. This is because the font has no way of knowing that
        # an outline will be applied while drawing.
        _, _, w, h = self.style.ttf.font.getbbox(value, anchor='lt')
        max_width = self.style.width if self.style.width > 0 else w + (2 * o)
        im = Image.new('RGBA', (max_width, h + (2 * o)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.text(
            (o, o),
            value,
            fill=self.style.color,
            font=self.style.ttf.font,
            anchor='lt',
            stroke_width=self.style.outline,
            stroke_fill=self.style.outline_color,
        )
        self.populate_frame(im)

    def _draw_runs(self, runs: list[tuple[TTFFont, str]]) -> Image.Image:
        # Each run in its font, on one baseline; a color font's glyphs scaled to the cap height.
        o, s = self.style.outline, self.style
        plain = [f for f, _ in runs if not f.color] or [s.ttf]
        ascent = max(f.font.getmetrics()[0] for f in plain)
        height = ascent + max(f.font.getmetrics()[1] for f in plain)
        cap = _cap(s.ttf)
        im = Image.new('RGBA', (s.width if s.width > 0 else _runs_width(runs, s.ttf) + 2 * o, height + 2 * o), (0, 0, 0, 0))
        d, x = ImageDraw.Draw(im), o
        for f, r in runs:
            if f.color:
                for ch in r:
                    g = _glyph(f, ch, cap)
                    im.alpha_composite(g, (x, max(o + ascent - g.height, 0)))
                    x += g.width + 1
                continue
            d.text((x, o + ascent), r, fill=s.color, font=f.font, anchor='ls', stroke_width=o, stroke_fill=s.outline_color)
            x += round(f.font.getlength(r))
        return im

    def update(self, value: Optional[str] = None, style: Optional[TextStyle] = None) -> bool:
        dirty = False

        if value and self.value != value:
            self.value = value
            dirty = True

        if style and self.style != (style := style.resolved()):
            self.style = style
            dirty = True

        self.hash = (self.__class__.__name__, self.value, self.style)

        if dirty:
            self.draw_text()

        return dirty



class MultiLineText(Text):
    def draw_text(self):
        if not self.value:
            return self.populate_frame(EmptyTextFallback)
        # Wrap the string to fit in the container.
        wrap_paragraph = lambda x, lwidth: '\n'.join(wrap(x, lwidth))
        wrapped_value = lambda width: '\n'.join([wrap_paragraph(l, width) for l in self.value.splitlines()])

        _dd = ImageDraw.Draw(Image.new('RGBA', (0, 0)))
        o = self.style.outline

        # Basic character width
        l, t, r, b = _dd.multiline_textbbox(
            (0, 0),
            'M',
            font=self.style.ttf.font,
            spacing=self.style.line_spacing,
            stroke_width=self.style.outline,
        )
        _est_line_width = self.style.width // (r - l)
        value = wrapped_value(_est_line_width // 3)

        for width in range(max(_est_line_width - 5, 1), _est_line_width + 20):
            l, t, r, b = _dd.multiline_textbbox(
                (o, o),
                wrapped_value(width),
                font=self.style.ttf.font,
                spacing=self.style.line_spacing,
                stroke_width=self.style.outline,
            )
            bwidth = r - l
            if bwidth > self.style.width:
                break
            value = wrapped_value(width)

        l, t, r, b = _dd.multiline_textbbox(
            (o, o),
            value,
            font=self.style.ttf.font,
            spacing=self.style.line_spacing,
            stroke_width=self.style.outline,
        )
        # TODO: add anchor.
        w = r + l
        h = b + t
        im = Image.new('RGBA', (w + (2 * o), h + (2 * o)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.multiline_text(
            (o, o),
            value,
            fill=self.style.color,
            font=self.style.ttf.font,
            spacing=self.style.line_spacing,
            stroke_width=self.style.outline,
            stroke_fill=self.style.outline_color,
        )
        self.populate_frame(im)


class TextBox(Box):
    '''Text that fits the width its parent gives it, see TextStyle.overflow.'''
    shrink = 1

    def __init__(self, value: Optional[str], style: TextStyle):
        self.value = value or ''
        style = style.resolved()
        self.style = style
        self.line_style = dc_replace(style, overflow='visible')
        self.hash = ('TextBox', self.value, style)

    def lines(self, max_w: int, max_h: int = UNBOUNDED) -> list[Frame]:
        # Lines that fit max_h, at least one.
        frames, h = [], -self.style.spacing
        for line in self._wrap(max_w):
            f = text(line, self.line_style)
            if frames and h + self.style.spacing + f.height > max_h:
                break
            frames.append(f)
            h += self.style.spacing + f.height
        return frames

    def _wrap(self, max_w: int) -> list[str]:
        if self.style.overflow in ('fit', 'bounce'):
            return [_cut(self.value, self.line_style, max_w)]
        lines = ['']
        for word in self.value.split():
            line = f'{lines[-1]} {word}'.strip()
            if _width(line, self.line_style) <= max_w or not lines[-1]:
                lines[-1] = line
            elif len(lines) < (self.style.max_lines or len(lines) + 1):
                lines.append(word)
            else:
                break
        return [_cut(l, self.line_style, max_w) for l in lines]

    def measure(self, max_w: int, max_h: int) -> tuple[int, int]:
        lines = self.lines(max_w, max_h)
        w = max(f.width for f in lines)
        return min(w, max_w), sum(f.height for f in lines) + self.style.spacing * (len(lines) - 1)

    def render(self, w: int, h: int) -> Frame:
        return vstack(self.lines(w, h), gap=self.style.spacing)

@lru_cache(maxsize=4096)
def _width(value: str, style: TextStyle) -> int:
    if not value:
        return 0
    runs = style.ttf.runs(value)
    if len(runs) > 1 or runs and runs[0][0] is not style.ttf:
        return _runs_width(runs, style.ttf) + 2 * style.outline
    return style.ttf.font.getbbox(value, anchor='lt')[2] + 2 * style.outline

def _runs_width(runs: list[tuple[TTFFont, str]], base: TTFFont) -> int:
    cap = _cap(base)
    return sum(sum(_glyph(f, ch, cap).width + 1 for ch in r) if f.color else round(f.font.getlength(r)) for f, r in runs)

@lru_cache(maxsize=64)
def _cap(f: TTFFont) -> int:
    return max(-f.font.getbbox('M', anchor='ls')[1], 1)

@lru_cache(maxsize=1024)
def _glyph(f: TTFFont, ch: str, h: int) -> Image.Image:
    '''A color font's glyph, h px tall.'''
    im = Image.new('RGBA', (f.size * 2, f.size * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=f.font, embedded_color=True)
    if not (box := im.getbbox()):
        return Image.new('RGBA', (1, h), (0, 0, 0, 0))
    im = im.crop(box)
    return im.resize((max(round(im.width * h / im.height), 1), h), Image.LANCZOS)

def _cut(value: str, style: TextStyle, max_w: int) -> str:
    # Longest start of value within max_w.
    lo, hi = 0, len(value)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if _width(value[:mid], style) <= max_w else (lo, mid - 1)
    return value[:lo].rstrip()


def text(value: str, style: TextStyle = TextStyle(), multiline: bool = False, **kwargs) -> Text:
    # Cached on the colors it resolves to: another palette, another text.
    style = (dc_replace(style, **kwargs) if kwargs else style).resolved()
    if style.overflow == 'bounce' and style.width > 0 and value:
        line = dc_replace(style, overflow='visible', width=-1)
        if _width(value, line) > style.width:
            # On the frame's tick (scroller.bounced): there's no fs here.
            from .scroller import bounced
            return bounced(_text(value, line, False), style.width)
    return _text(value, style, multiline)

@lru_cache(maxsize=1024)
def _text(value: str, style: TextStyle, multiline: bool) -> Text:
    if style.overflow != 'visible':
        return TextBox(value, style)
    if multiline:
        return MultiLineText(value, style)
    return Text(value, style)
