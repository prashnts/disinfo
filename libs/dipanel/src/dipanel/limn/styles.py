'''limn's UI looks, from limn klipper/leds.cfg `_led_styles` (2026-11-11), verbatim: the same
language as the pHAT. Blue the machine at work, amber it asks for you, green done, red stop.'''
from .effects import parse

DIGIT = {
    'target':    'breathing 1.2 0 top (0.20, 0.30, 0.90)',
    'untagged':  'static 1 0 top (0.45, 0.25, 0.0)',
    'carried':   'static 1 0 top (0.40, 0.40, 0.40)',
    'drying_1':  'blink 1.2 0.5 top (0.55, 0.30, 0.0)',
    'drying_2':  'blink 0.8 0.5 top (0.75, 0.15, 0.0)',
    'drying_3':  'blink 0.4 0.5 top (0.90, 0.0, 0.0)',
}
TRAFFIC = {
    'red_on':      'static 1 0 top (0.9, 0.0, 0.0)',
    'red_blink':   'blink 0.6 0.5 top (0.9, 0.0, 0.0)',
    'yellow_on':   'static 1 0 top (0.45, 0.40, 0.0)',
    'green_on':    'static 1 0 top (0.05, 0.9, 0.0)',
    'green_blink': 'blink 0.6 0.5 top (0.05, 0.9, 0.0)',
}
TAG = {
    'reading':   'blink 0.8 0.3 top (0.30, 0.40, 0.50)',
    'ok':        'static 1 0 top (0.0, 0.80, 0.10)',
    'error':     'blink 0.5 0.6 top (0.80, 0.10, 0.20)',
    'listening': 'breathing 2 0 top (0.0, 0.12, 0.15)',
    'scanned':   'blink 0.3 0.5 top (0.0, 0.60, 0.70)',
    'taken':     'static 1 0 top (0.0, 0.80, 0.10)',
    'late':      'blink 0.5 0.6 top (0.80, 0.10, 0.20)',
}
ALERT = {
    'error_new':       'blink 0.25 0.5 top (1.0, 0.0, 0.0)',
    'error':           'blink 0.8 0.5 top (0.9, 0.0, 0.0)',
    'drying_1':        'pattern 0.4 1 top (0.45,0.25,0),(0.10,0.04,0),(0.45,0.25,0),(0.10,0.04,0)',
    'drying_2':        'pattern 0.25 1 top (0.8,0.2,0),(0.15,0.02,0),(0.5,0.3,0),(0.15,0.02,0)',
    'drying_3':        'pattern 0.1 1 top (1.0,0,0),(0.2,0,0),(0.6,0.35,0),(0.2,0,0)',
    'busy_approach':   'pattern 0.25 1 top (0,0,0),(0.02,0.04,0.12),(0.08,0.14,0.40),(0.25,0.40,1.0)',
    'busy_engage':     'pattern 0.1 1 top (0,0,0),(0.02,0.04,0.12),(0.08,0.14,0.40),(0.25,0.40,1.0)',
    'busy_leave':      'pattern 0.2 1 top (0,0,0),(0.02,0.04,0.12),(0.08,0.14,0.40),(0.25,0.40,1.0)',
    'reading':         'pattern 0.1 1 top (0,0,0),(0.0,0.06,0.06),(0.0,0.20,0.20),(0.0,0.60,0.60)',
    'success':         'blink 0.3 0.5 top (0.05, 0.90, 0.10)',
    'attention_fast':  'blink 0.3 0.5 top (0.65, 0.42, 0.0)',
    'attention':       'blink 0.6 0.5 top (0.55, 0.37, 0.0)',
    'attention_slow':  'blink 1.2 0.4 top (0.45, 0.30, 0.0)',
    'warn':            'breathing 3 0 top (0.50, 0.25, 0.0)',
    'waiting':         'breathing 2 0 top (0.55, 0.32, 0.0)',
    'working':         'pattern 0.4 1 top (0,0,0),(0.02,0.04,0.12),(0.08,0.14,0.40),(0.20,0.32,0.80)',
    'plotting':        'breathing 6 0 top (0.04, 0.08, 0.25)',
    'ready':           'breathing 3 0 top (0.0, 0.35, 0.08)',
    'ok':              'breathing 6 0 top (0.0, 0.10, 0.03)',
    # not the extension's: the panel's own. prompt: a macro's _UI.prompt (the old ui_alert_blink)
    'prompt':          'blink 2 0.5 top (0.55, 0.37, 0.0)',
    'klipper_down':    'blink 1.6 0.15 top (0.6, 0.0, 0.0)',
    'offline':         'pattern 0.6 1 top (0,0,0),(0.03,0.03,0.03),(0.08,0.08,0.08),(0.2,0.2,0.2)',
}
KEY = {
    'locked':   'static 1 1 top (0.4, 0, 0)',
    'unlocked': 'static 1 1 top (0, 0.4, 0)',
}
# leds.cfg's steppercolor pairs: (far / low end, near end); the bars' track is the dim one
AXES = {'x': ((0.0, 0.01, 0.03), (0.03, 0.07, 0.18)),
        'y': ((0.03, 0.01, 0.0), (0.18, 0.07, 0.0)),
        'z': ((0.0, 0.0, 0.0), (0.12, 0.20, 0.50))}

TINT = {'busy': (0.12, 0.22, 0.60), 'ask': (0.50, 0.30, 0.0), 'done': (0.05, 0.50, 0.12),
        'dry_1': (0.55, 0.30, 0.0), 'dry_2': (0.75, 0.15, 0.0), 'dry_3': (0.90, 0.0, 0.0)}
# leds.cfg's 5 x 4 shapes ('.' off, 1-9 ninths of the tint), drawn 2x on the 16x16 stage
SHAPE = {
    'calibrate': '9...9|.9.9.|.9.9.|9...9',
    'probe':     '..9..|9.9.9|.999.|44944',
    'mesh':      '9...9|.9.9.|..9..|35753',
    'mark':      '..9..|...9.|99999|...9.',
    'wipe':      '.9.9.|99999|.9.9.|55555',
    'paper':     '..9..|.999.|9.9.9|99999',
    'drop':      '..9..|.999.|99999|..9..',
}
# [shape, tint, breathing period in s (0: still)]
ICON = {
    'calibrate': ('calibrate', 'busy', 0), 'probe': ('probe', 'busy', 0),
    'mesh': ('mesh', 'busy', 0), 'mark': ('mark', 'busy', 0),
    'wipe': ('wipe', 'ask', 3), 'wiped': ('wipe', 'done', 0), 'paper': ('paper', 'ask', 0),
    'drying_1': ('drop', 'dry_1', 3), 'drying_2': ('drop', 'dry_2', 2), 'drying_3': ('drop', 'dry_3', 1),
}
PROGRESS_TINT = (0.10, 0.16, 0.40)

# The tool's number, 5 x 7 (T0 is holder 41: shows 0)
DIGITS = {
    '0': '.999.|9...9|9..99|9.9.9|99..9|9...9|.999.',
    '1': '..9..|.99..|..9..|..9..|..9..|..9..|.999.',
    '2': '.999.|9...9|....9|...9.|..9..|.9...|99999',
    '3': '99999|...9.|..9..|...9.|....9|9...9|.999.',
    '4': '...9.|..99.|.9.9.|9..9.|99999|...9.|...9.',
    '5': '99999|9....|9999.|....9|....9|9...9|.999.',
    '6': '..99.|.9...|9....|9999.|9...9|9...9|.999.',
    '7': '99999|....9|...9.|..9..|.9...|.9...|.9...',
    '8': '.999.|9...9|9...9|.999.|9...9|9...9|.999.',
    '9': '.999.|9...9|9...9|.9999|....9|...9.|.99..',
}

digit = {k: parse(v) for k, v in DIGIT.items()}
traffic = {k: parse(v) for k, v in TRAFFIC.items()}
tag = {k: parse(v) for k, v in TAG.items()}
alert = {k: parse(v) for k, v in ALERT.items()}
key = {k: parse(v) for k, v in KEY.items()}
