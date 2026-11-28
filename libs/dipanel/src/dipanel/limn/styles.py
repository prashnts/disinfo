'''limn's 16x16 looks: a warm palette (amber at rest and asking, blue and green good, red
only for a stop) and the pixel art. Art keys: O outline, f fill, ! the mark, c a glyph,
# full, + half; anything else is off.'''
import numpy as np

from .draw import art, layer

# The palette, linear 0..1 before the HAT's brightness
AMBER = (0.85, 0.42, 0.02)
GOLD = (1.0, 0.70, 0.05)
YELLOW = (1.0, 0.85, 0.10)
WARN = (1.0, 0.60, 0.04)    # the warning sign: amber-er than YELLOW, brighter than AMBER
ORANGE = (0.95, 0.22, 0.0)
EMBER = (0.30, 0.10, 0.0)
WARM = (0.95, 0.62, 0.30)      # warm white
RED = (0.95, 0.02, 0.0)
GREEN = (0.10, 0.85, 0.20)
BLUE = (0.15, 0.32, 1.0)
CYAN = (0.0, 0.65, 0.75)
TEAL = (0.0, 0.55, 0.40)
GREY = (0.22, 0.20, 0.18)
VIOLET = (0.42, 0.14, 0.95)    # maintenance: motion locked (no other meaning on the panel)
DIM = (0.05, 0.025, 0.0)        # tracks and ghosts

# The sign, top left, 7 x 6: its shape says how bad, its colour what kind
TRIANGLE = art('''
    ...O...
    ..O!O..
    ..O!O..
    .OfffO.
    .Of!fO.
    OOOOOOO''')
OCTAGON = art('''
    ..OOO..
    .Of!fO.
    Off!ffO
    OfffffO
    .Of!fO.
    ..OOO..''')
ROUNDED = art('''
    .OOOOO.
    OfffffO
    OfffffO
    OfffffO
    OfffffO
    .OOOOO.''')
CHECK = art('''
    .......
    .....c.
    ....c..
    .c.c...
    ..c....
    .......''')
DOT = art('''
    .......
    .......
    ...c...
    ...c...
    .......
    .......''')

# Stage icons, 7 x 7 (the activities of leds.py's ui_icon)
ICONS = {k: art(v) for k, v in {
    'calibrate': '''
        .......
        #.....#
        .#...#.
        ..#.#..
        .#...#.
        #.....#
        .......''',
    'probe': '''
        ...#...
        ...#...
        .#.#.#.
        ..###..
        ...#...
        .......
        +++++++''',
    'mesh': '''
        #.....#
        .#...#.
        ..#.#..
        ...#...
        .......
        +.+++.+
        .+...+.''',
    'mark': '''
        .......
        ....#..
        .....#.
        #######
        .....#.
        ....#..
        .......''',
    'wipe': '''
        .......
        .#...#.
        #######
        .#...#.
        .......
        .......
        +++++++''',
    'paper': '''
        ...#...
        ..###..
        .#.#.#.
        ...#...
        ...#...
        .......
        +++++++''',
    'drop': '''
        ...#...
        ...#...
        ..###..
        .##+##.
        .#+###.
        .#####.
        ..###..''',
    'lock': '''
        ..###..
        .#...#.
        .#...#.
        #######
        ###.###
        ###.###
        #######''',
    'home': '''
        ...#...
        ..###..
        .#####.
        #######
        .#...#.
        .#.#.#.
        .#.#.#.''',
    'power': '''
        ...#...
        .#.#.#.
        #..#..#
        #.....#
        #.....#
        .#...#.
        ..###..''',
    'dock': '''
        ...#...
        ...#...
        .#.#.#.
        ..###..
        #..#..#
        #.....#
        .#####.''',
    'undock': '''
        ...#...
        ..###..
        .#.#.#.
        ...#...
        #..#..#
        #.....#
        .#####.''',
    'play': '''
        .#.....
        .##....
        .###...
        .####..
        .###...
        .##....
        .#.....''',
    'tag': '''
        #####..
        #...#..
        #.+.#..
        #...#..
        #####..
        .......
        .......''',
}.items()}
# All fine while the stripes hide the sign: a :) on the stage
SMILE = art('''
    .#...#.
    .#...#.
    .......
    #.....#
    .#####.''')
# The load cell's touch: an arrow down onto the paper, 3 x 5
ARROW = layer(art('''
    .#.
    .#.
    .#.
    ###
    .#.'''), '#')
# ui_icon -> (icon, colour, breathing period s, 0: still)
ICON = {
    'calibrate': ('calibrate', BLUE, 0), 'probe': ('probe', BLUE, 0), 'mesh': ('mesh', BLUE, 0),
    'mark': ('mark', BLUE, 0), 'wipe': ('wipe', AMBER, 2.0), 'wiped': ('wipe', GREEN, 0),
    'paper': ('paper', AMBER, 3.0),
    'drying_1': ('drop', AMBER, 3.0), 'drying_2': ('drop', ORANGE, 2.0), 'drying_3': ('drop', RED, 1.0),
}
# What the ticker says as an activity starts
SAYS = {'calibrate': 'calibrate', 'probe': 'probe', 'mesh': 'mesh', 'mark': 'mark',
        'wipe': 'wipe the sheet', 'wiped': 'hands off', 'paper': 'new sheet'}
# A live plot's phase (plot/live.py, _UI live): the ticker says it as it starts, a slide keeps it
PHASE_SAYS = {'start': 'live plot', 'pick': 'pen pick', 'prime': 'priming', 'xy': 'XY on the strip',
              'draw': 'drawing', 'dry': 'ink drying', 'pause': 'paused', 'swap': 'pen swap',
              'home': 'pen home'}
TAG_SAYS = {'reading': 'reading tag', 'writing': 'writing tag', 'error': 'tag failed',
            'listening': 'hold a pen to the reader', 'scanned': 'into its holder', 'late': 'too late'}

# The tool's number, 5 x 7 (T0 is holder 41: shows 0)
DIGITS = {k: layer(art(v.replace('|', '\n')), '9') for k, v in {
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
}.items()}
# 3 x 5: the clock and a plot's percent
SMALL = {k: layer(art(v.replace('|', '\n')), '#') for k, v in {
    '0': '###|#.#|#.#|#.#|###', '1': '.#.|##.|.#.|.#.|###', '2': '###|..#|###|#..|###',
    '3': '###|..#|.##|..#|###', '4': '#.#|#.#|###|..#|..#', '5': '###|#..|###|..#|###',
    '6': '###|#..|###|#.#|###', '7': '###|..#|.#.|.#.|.#.', '8': '###|#.#|###|#.#|###',
    '9': '###|#.#|###|..#|###', '%': '#.#|..#|.#.|#..|#.#',
}.items()}
SMALL[':'] = np.array([[0.0], [1.0], [0.0], [1.0], [0.0]])

# Digit states (leds.py ui_tool_*): colour, blink period (0: none)
DIGIT = {'target': (BLUE, 0), 'carried': (WARM, 0), 'untagged': (AMBER, 0),
         'drying_1': (AMBER, 1.2), 'drying_2': (ORANGE, 0.8), 'drying_3': (RED, 0.4)}
# Position dots (row 6): X, Y, Z
AXES = {'x': (0.25, 0.45, 1.0), 'y': AMBER, 'z': GOLD}
# The key: the dowel's colour locked, open, unknown
KEY = {'locked': GOLD, 'unlocked': TEAL, None: GREY}

# Maintenance (limn ext maintenance.py), stripes over the top rows: level -> colour, rows lit (a dark row
# under them), the stripes' march in px/s (0: still), their level; dev with the motors on is warm amber, pulsing
MAINT = {'dev': (TEAL, 2, 0.0, 0.6), 'locked': (VIOLET, 2, 1.25, 0.5), 'offline': (RED, 3, 0.0, 0.6)}
MAINT_MOVING = (1.0, 0.48, 0.04)
MAINT_SAYS = {'off': 'maintenance off', 'dev': 'dev mode', 'locked': 'motion locked', 'offline': 'parts offline'}
