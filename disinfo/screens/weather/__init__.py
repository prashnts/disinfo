from ...utils.drawer import draw_loop
from .app import composer
from . import widgets, dress

draw = draw_loop(composer, sleepms=100)
