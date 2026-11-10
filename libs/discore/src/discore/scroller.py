import bisect
import math

from PIL import Image
from typing import Optional

from .elements import Frame, shifted, clipped
from .layers import rounded_rectangle
from .data_structures import ScopedInstance, current_tick
from .func import uname

class Scroller(metaclass=ScopedInstance):
    _horizontal: bool = False
    _vertical: bool = False

    def __init__(self,
        size: int,
        name: str = None,
        frame: Optional[Frame] = None,
        delta: int = 1,
        speed: float = 0.01,
        static_if_small: bool = True,
        pause_at_loop: bool = False,
        pause_duration: float = 2,
        pause_offset: int = 5,
        scrollbar: bool = False,
        bounce: bool = False,
    ):
        self.size = size
        self.delta = delta
        self.speed = speed
        self.pos = 0
        self.direction = 1
        self.last_step = 0
        self.static_if_small = static_if_small
        self.pauses = []
        self.pause_at_loop = pause_at_loop
        self.pause_duration = pause_duration
        self.target = None
        self.on_target = False
        self.scrollbar = scrollbar
        self.pause_offset = pause_offset
        # bounce: no lead-in, from the start to the end and back, held pause_duration at each; from the first tick.
        self.bounce = bounce
        self._t0 = None
        self._last_target = 0
        self.frame = None
        if not name:
            name = uname()
        self.name = name
        if frame:
            self._init_scroller(frame, True)

    def set_frame(self, frame: Frame, reset: bool = False, pauses: Optional[list[int]] = None, pause_offset: Optional[int] = None):
        self._init_scroller(frame, reset)
        if pauses is not None:
            self.pauses = [p + self.size for p in pauses]
        if pause_offset is not None:
            self.pause_offset = pause_offset
        return self

    def set_target(self, target: int):
        self.target = target
        return self

    def set_size(self, size: int):
        if self.size == size:
            return self

        self.size = size
        if self.frame:
            self._init_scroller(self.frame, reset=True)
        return self
    
    def set_delta(self, delta: int):
        self.delta = delta
        return self

    def reset_position(self, confirm: bool = True):
        if confirm:
            self.pos = 0
        return self

    def _init_scroller(self, frame: Frame, reset: bool):
        self.frame = self._get_frame(frame)
        if reset:
            self.pos = 0
            self.last_step = 0
        # The content can get shorter (a title, a list): the position stays in it.
        self.pos %= max(self._get_frame_size(), 1)

    def _get_frame(self, frame: Frame) -> Frame:
        self._true_w = frame.width
        self._true_h = frame.height
        return frame

    def _get_crop_rect(self):
        raise NotImplemented

    def _get_image(self):
        raise NotImplemented

    def _get_frame_size(self):
        raise NotImplemented
    
    def _get_scrollbar(self):
        raise NotImplemented

    def _bounce(self, step: float):
        if self._t0 is None:
            self._t0 = step
        span = max(self._get_frame_size() - self.size, 0)
        px_s, hold = self.delta / self.speed, self.pause_duration
        move = span / px_s
        p = (step - self._t0) % (2 * (hold + move)) if span else 0
        if p < hold:
            self.pos = 0
        elif (p := p - hold) < move:
            self.pos = round(p * px_s)
        elif (p := p - move) < hold:
            self.pos = span
        else:
            self.pos = round(span - (p - hold) * px_s)

    def _tick(self, step: float):
        if self.bounce:
            return self._bounce(step)
        delta = step - self.last_step
        prev_pos = self.pos

        if self.pauses:
            try:
                pause_point = bisect.bisect(self.pauses, self.pos + self.pause_offset)
                target = self.pauses[pause_point + 1]
                if target != self._last_target:
                    self.target = target

                    if delta < self.pause_duration:
                        return

                    self._last_target = target
            except IndexError:
                self.target = None

        if all([
            self.pause_at_loop,
            self.pos == self.size,
            delta < self.pause_duration,
        ]):
            # We insert a pause by not incrementing position.
            return
        if delta >= self.speed:
            if self.target is not None:
                if abs(self.pos - self.target) <= self.delta:
                    self.pos = self.target
                elif self.pos < self.target:
                    self.pos += self.delta
                elif self.pos > self.target:
                    self.pos -= self.delta
                else:
                    self.pos = self.target
                self.on_target = False
                if self.pos == self.target:
                    self.on_target = True
            else:
                self.pos += self.delta
            self.pos %= self._get_frame_size()
            self.last_step = step
        self.direction = 0 if prev_pos == self.pos else math.copysign(1, self.pos - prev_pos)

    def draw(self, step: float) -> Frame:
        self._tick(step)
        i = self._get_image()
        patch_img = self.frame.image.crop(self._get_crop_rect())
        i.alpha_composite(patch_img, (0, 0))
        if self.scrollbar:
            ratio = self._get_scroll_ratio()
            thumb = self._get_scrollbar_thumb(5)
            pos = self.pos // (ratio if ratio > 0 else 5)
            if self._vertical:
                i.alpha_composite(thumb, (i.width - thumb.width, pos))
            if self._horizontal:
                i.alpha_composite(thumb, (pos, i.height - thumb.height))
        x0, y0, *_ = self._get_crop_rect()
        targets = clipped(shifted(self.frame.marks, -x0, -y0), i.width, i.height)     # the ones in view
        return Frame(i, hash=(self.__class__.__name__, self.size, self.frame.hash), targets=targets)

class HScroller(Scroller):
    _horizontal = True

    def _get_crop_rect(self):
        # HACK!
        if self.static_if_small and self._true_w <= self.size:
            return (0 if self.bounce else self.size, 0, self.frame.width, self.frame.height)

        xspan = self.pos + self.size
        return (
            self.pos,
            0,
            min(xspan, self.frame.width),
            self.frame.height,
        )

    def _get_image(self):
        return Image.new('RGBA', (self.size, self.frame.height))

    def _get_scroll_ratio(self):
        return self._true_w // self.size

    def _get_scrollbar_thumb(self, size: int):
        return rounded_rectangle(
            width=size,
            height=3,
            radius=(1,)*4,
            fill='#ffffff88',
            border=0,
            border_color='#00000000')

    def _get_frame_size(self):
        return self.frame.width

    def _get_frame(self, frame: Frame) -> Frame:
        self._true_w = frame.width
        self._true_h = frame.height
        if self.bounce:
            return frame
        f = frame
        w = f.width + self.size
        i = Image.new('RGBA', (w, f.height), (0, 0, 0, 0))
        i.alpha_composite(f.image, (self.size, 0))
        return Frame(i, hash=('HScroller.pad', self.size, f.hash), targets=shifted(f.marks, self.size, 0))

class VScroller(Scroller):
    _vertical = True

    def _get_crop_rect(self):
        if self.static_if_small and self._true_h <= self.size:
            return (0, 0 if self.bounce else self.size, self.frame.width, self.frame.height)

        yspan = self.pos + self.size
        return (
            0,
            self.pos,
            self.frame.width,
            min(yspan, self.frame.height),
        )

    def _get_image(self):
        return Image.new('RGBA', (self.frame.width, self.size))
    
    def _get_scroll_ratio(self):
        return self._true_h // self.size

    def _get_scrollbar_thumb(self, size: int):
        return rounded_rectangle(
            width=3,
            height=size,
            radius=(1,)*4,
            fill='#ffffff44',
            border=0,
            border_color='#00000000')

    def _get_frame_size(self):
        return self.frame.height

    def _get_frame(self, frame: Frame) -> Frame:
        self._true_w = frame.width
        self._true_h = frame.height
        if self.bounce:
            return frame
        f = frame
        h = f.height + self.size
        i = Image.new('RGBA', (f.width, h), (0, 0, 0, 0))
        i.alpha_composite(f.image, (0, self.size))
        return Frame(i, hash=('VScroller.pad', self.size, f.hash), targets=shifted(f.marks, 0, self.size))


def bounced(frame: Frame, size: int, tick: Optional[float] = None, vertical: bool = False,
            speed: float = 1 / 12, hold: float = 2) -> Frame:
    '''frame in size px (wide, or tall): too long, it slides to its end and back (speed: s a px, hold: s at each end).
    One scroller per frame (by its hash) in the screen\'s scope, on tick or the frame's (ticking); none: at its start.'''
    if (tick := current_tick() if tick is None else tick) is None:
        tick = 0
    cls = VScroller if vertical else HScroller
    s = cls(size=size, name=('bounced', frame.hash), speed=speed, pause_duration=hold, bounce=True)
    return s.set_frame(frame).draw(tick)
