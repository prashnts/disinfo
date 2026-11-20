'''disinfo's buzzer sounds, one table for every client: the Pi panels (di_remote.Buzzer), the ESP screens
(esp-displays lite/sounds.h and esphome-disinfo's modulino_buzzer, made by tools/sounds_h.py) and the web
page's sound buttons (the server loads this file by its path: no imports beyond the standard library).

A sound is notes of (Hz, ms), 0 Hz a rest. A tune has a voice per buzzer (a Modulino holds one note), for
the screens with two (the study matrix: 0x1e, 0x1f); the others play its first voice.
'''
import math
from itertools import accumulate

Note = tuple[int, int]

_SEMITONES = dict(C=-9, D=-7, E=-5, F=-4, G=-2, A=0, B=2)     # from A, in one octave


def hz(name: str) -> int:
    '''A4 = 440 Hz: C#5, Cs5 or CS5, Db5; REST, R or - a rest; a number is Hz.'''
    return round(_hz(name))


def _hz(name: str) -> float:
    name = name.strip()
    if name.upper() in ('REST', 'R', '-'):
        return 0.
    if name[0].upper() not in _SEMITONES:
        return float(name)
    n = _SEMITONES[name[0].upper()]
    rest = name[1:]
    if rest[:1] in ('#', 's', 'S'):
        n, rest = n + 1, rest[1:]
    elif rest[:1] == 'b':
        n, rest = n - 1, rest[1:]
    return 440 * 2 ** ((n + 12 * (int(rest) - 4)) / 12)


def notes(seq) -> list[Note]:
    '''[('E5', 125), ('REST', 25), ..] -> [(659, 125), (0, 25), ..]'''
    return [(hz(n) if isinstance(n, str) else n, ms) for n, ms in seq]


def voice(text: str, octaves: int = 0, scale: float = 1.0) -> list[Note]:
    '''limn's BUZZ_TUNE voices: "D5:535:65,R:270": each note, how long, then the silence after it.'''
    out = []
    for item in text.replace(' ', '').split(','):
        name, ms, *gap = item.split(':')
        f = _hz(name) * 2 ** octaves
        out.append((round(f), round(int(ms) * scale)))
        if gap and int(gap[0]):
            out.append((0, round(int(gap[0]) * scale)))
    return out


def _items(text: str) -> list[tuple[str, float]]:
    return [(name, float(n or 1)) for name, _, n in (i.partition(':') for i in text.replace('|', ' ').split())]


def _timed(events, bpm: float, octaves: int) -> list[Note]:
    '''(at, name, beats) -> notes, rests between; the ms from the beats' times, so voices never drift.'''
    ms = lambda b: round(b * 60000 / bpm)
    out, t = [], 0.
    for at, name, n in events:
        if not (f := _hz(name) * 2 ** octaves):
            continue
        if at > t:
            out.append((0, ms(at) - ms(t)))
        out.append((round(f), ms(at + n) - ms(at)))
        t = at + n
    return out


def score(text: str, bpm: float, octaves: int = 0, gap: float = .08) -> list[Note]:
    '''A voice in beats: "E4 E4 F4 G4:2 | R:.5 Fs4:1.5": a beat each, :n beats, R a rest, | a bar.
    Each note goes quiet `gap` beats before the next, so repeated notes stay apart.'''
    items = _items(text)
    starts = accumulate((n for _, n in items), initial=0.)
    return _timed([(at, name, n - min(gap, n / 2)) for (name, n), at in zip(items, starts)], bpm, octaves)


def duet(top: str, bottom: str, bpm: float, octaves=(1, 2), gaps=(.08, .08)) -> list[list[Note]]:
    '''Two voices, as written an octave or two down: the piezos sing from ~500 Hz, best near 2-4 kHz.
    gaps: each voice's, in beats (.4: staccato, as fmart's bass).'''
    return [score(top, bpm, octaves[0], gaps[0]), score(bottom, bpm, octaves[1], gaps[1])]


def bells(text: str, bpm: float, octaves: int = 0, ring: float = 2.) -> list[list[Note]]:
    '''A peal: the notes take turns on the two buzzers, each rings on (`ring` beats at least) over the next.'''
    items = _items(text)
    starts = list(accumulate((n for _, n in items), initial=0.))
    events = [[], []]
    for k, (name, n) in enumerate(items):
        until = starts[k + 2] - .05 if k + 2 < len(items) else math.inf
        events[k % 2].append((starts[k], name, min(max(n, ring), until - starts[k])))
    return [_timed(e, bpm, octaves) for e in events]


def tune_text(voices: list[list[Note]]) -> str:
    '''The ESP screens' /api/tune and sound_tune(): V1=Hz:ms:gap,..&V2=..'''
    def one(v):
        items = []
        for f, ms in v:
            if f == 0 and items:
                hz_, ms_, gap = items[-1]
                items[-1] = (hz_, ms_, gap + ms)
            else:
                items.append((f, ms if f else 0, 0 if f else ms))
        return ','.join(f'{f}:{ms}:{gap}' for f, ms, gap in items)
    return '&'.join(f'V{i + 1}={one(v)}' for i, v in enumerate(voices))


# Family Mart, Taiwan's door chime, from the score (~/limn-shot/nop-tunes, 2026-11-19; limn's _BUZZ_FMART):
# A major, the lengths from fmart.mid. The melody an octave up (as the user tuned it on limn), the left
# hand's staccato arpeggios two octaves up: its own melody too (fmart.bass), or both on two buzzers.
FMART_MELODY = ('D5:535:65,D5:535:65,B4:265:5,Cs5:130:5,D5:670:65,Cs5:265:5,Cs5:265:5,D5:174:5,Cs5:84:5,'
                'Gs5:174:5,Fs5:1164:65,D5:265:5,D5:265:5,Cs5:130:5,D5:400:65,D5:400:5,Cs5:400:5,B4:265:5,A4:1075:5')
FMART_BASS = ('D3:270:180,Fs3:270:180,A3:180:120,F3:257:171,A3:257:171,D4:170:114,E3:244:162,Gs3:244:162,'
              'B3:162:108,Cs4:255:170,Gs3:170:114,F3:170:114,Cs3:85:56,D3:257:171,Fs3:257:171,A3:170:114,'
              'E3:243:162,Gs3:243:162,R:270,A2:243:162,A2:150:255,A2:80:190')


def fmart(scale: float = 1.0, down: int = 0) -> list[list[Note]]:
    return [voice(FMART_MELODY, 1 - down, scale), voice(FMART_BASS, 2 - down, scale)]


MARIO = notes((('E5', 125), ('REST', 25), ('E5', 125), ('REST', 125), ('E5', 125), ('REST', 125), ('C5', 125),
               ('E5', 125), ('REST', 125), ('G5', 125), ('REST', 375), ('G4', 250)))
NOKIA = notes((('E5', 150), ('D5', 150), ('FS4', 200), ('GS4', 200), ('REST', 25), ('CS5', 150), ('B4', 150),
               ('D4', 200), ('E4', 200), ('REST', 25), ('B4', 150), ('A4', 150), ('CS4', 200), ('E4', 200),
               ('REST', 10), ('A4', 400)))

FEED = notes((('C5', 160), ('E5', 160), ('G5', 160), ('REST', 300))) * 2           # Malow's food, twice
FRERE = ('C4 D4 E4 C4 | C4 D4 E4 C4 | E4 F4 G4:2 | E4 F4 G4:2 |'
         'G4:.5 A4:.5 G4:.5 F4:.5 E4 C4 | G4:.5 A4:.5 G4:.5 F4:.5 E4 C4 | C4 G3 C4:2 | C4 G3 C4:2')

def sweep(f0: float, f1: float, ms: int, step: int = 8) -> list[Note]:
    '''A slide, f0 to f1 in steps of `step` ms, even in pitch (a PC speaker's zip).'''
    n = max(2, ms // step)
    return [(round(f0 * (f1 / f0) ** (k / (n - 1))), step) for k in range(n)]


def arp(names: str, ms: int, step: int = 12) -> list[Note]:
    '''A chord on one buzzer: its notes in turn, `step` ms each, for `ms` (as the 80s sound chips did).'''
    fs = [hz(n) for n in names.split()]
    return [(fs[k % len(fs)], step) for k in range(ms // step)]


R = lambda ms: [(0, ms)]

# The 90s computer UI (the fridge VFD's theme): square beeps, slides, arpeggios; the second buzzer adds an
# overtone, the chord's other half, or a clash (errors). The first voice alone still makes sense.
# Notes down to 6 ms: lite's 1 ms tick is fine, modulino_buzzer needs its fast loop while it plays.
UI: dict[str, list[list[Note]]] = {
    'ui.click': [[(2000, 8)], [(4000, 5)]],
    'ui.key': [[(1400, 12)], [(2800, 6)]],
    'ui.tick': [[(3200, 6)]],                                           # a scroll step, a hover
    'ui.tab': [[(2093, 14), (0, 10), (2637, 14)], [(1568, 14), (0, 10), (2093, 14)]],
    'ui.select': [[(1200, 24), (1800, 36)], R(24) + [(1200, 36)]],
    'ui.back': [[(1800, 24), (1200, 36)], R(24) + [(900, 36)]],
    'ui.open': [notes((('C6', 18), ('E6', 18), ('G6', 18), ('C7', 40))), R(18) + notes((('C6', 18), ('E6', 18), ('G6', 40)))],
    'ui.close': [notes((('C7', 18), ('G6', 18), ('E6', 18), ('C6', 40))), R(18) + notes((('C7', 18), ('G6', 18), ('E6', 40)))],
    'ui.on': [[(880, 30), (0, 20), (1760, 40)], R(50) + [(1319, 40)]],
    'ui.off': [[(1760, 30), (0, 20), (880, 40)], [(1319, 30)]],
    'ui.ok': [notes((('E6', 40), ('A6', 80))), notes((('A5', 40), ('E6', 80)))],
    'ui.notify': [notes((('G6', 40), ('REST', 30), ('C7', 90))), notes((('E6', 40), ('REST', 30), ('G6', 90)))],
    'ui.alert': [[(1000, 100), (0, 60)] * 2 + [(1000, 100)], [(1060, 100), (0, 60)] * 2 + [(1060, 100)]],
    'ui.error': [[(466, 90), (440, 180)], [(494, 90), (466, 180)]],
    'ui.denied': [[(415, 90), (0, 40), (415, 220)], [(440, 90), (0, 40), (440, 220)]],
    'ui.beep': [[(1000, 160)]],                                         # POST: all good
    'ui.drag': [sweep(1200, 1800, 40), sweep(1800, 2700, 40)],
    'ui.drop': [sweep(1800, 1000, 40), sweep(2700, 1500, 40)],
    'ui.trash': [sweep(2400, 500, 160, 10) + R(30) + [(320, 40)], sweep(2540, 530, 160, 10)],
    'ui.zip': [sweep(600, 3000, 120), sweep(300, 1500, 120)],
    'ui.startup': [sweep(500, 1500, 120) + arp('C6 E6 G6', 240) + notes((('C7', 200),)),
                   R(120) + notes((('C6', 240), ('G6', 200)))],
    'ui.shutdown': [arp('C6 E6 G6', 180) + sweep(1500, 400, 240), notes((('C6', 180),)) + sweep(1000, 300, 240)],
    'ui.chord': [arp('C6 E6', 360), arp('G6 C7', 360)],
    'ui.sad': [arp('C6 E6', 300, 16) + arp('A5 C6', 300, 16) + arp('Gs5 B5', 400, 16),
               notes((('A4', 300), ('F4', 300), ('E4', 400)))],
    'ui.modem': [[(1270, 30), (1070, 30)] * 6 + R(80) + [(2100, 400)] + [(f, 15) for f in (2225, 1270, 2025, 1070) * 12],
                 R(120) + [(2225, 30), (2025, 30)] * 4 + R(100) + [(1650, 300)] + [(f, 15) for f in (2025, 2225, 1070) * 16]],
}

# The tunes: a voice per buzzer, on the screens with two (the study); elsewhere, and on firmware older than
# the tunes, the same name plays the melody. The tempos as before: fmart for the short timers, slow for the
# long ones (apps/timer.py), mid between.
TUNES: dict[str, list[list[Note]]] = {
    'fmart': fmart(),
    'fmart.mid': fmart(1.08),
    'fmart.slow': fmart(1.5),
    'fmart.low': fmart(1.08, down=1),       # fmart.mid an octave down
    # short ones: a second voice for the bell's overtone, a chord, or a clash (errors)
    'doop': [notes((('G5', 70), ('D5', 110))), notes((('D5', 70), ('G4', 110)))],
    'ting': [notes((('E7', 90),)), notes((('B7', 35),))],
    'ding': [notes((('E6', 320),)), notes((('E7', 50), ('REST', 30), ('B6', 60)))],
    'bingbong': [notes((('G6', 380),)), notes((('REST', 280), ('Eb6', 520)))],
    'boopboop': [notes((('D5', 70), ('REST', 70), ('D5', 70))), notes((('A5', 70), ('REST', 70), ('Fs5', 70)))],
    'yay': [notes((('C6', 80), ('E6', 80), ('G6', 160))), notes((('REST', 80), ('C6', 80), ('E6', 160)))],
    'err': [notes((('A4', 150), ('REST', 70), ('A4', 220))), notes((('Bb4', 150), ('REST', 70), ('Bb4', 220)))],
    'err.soft': [notes((('E5', 120),)), notes((('F5', 120),))],
    'nope': [notes((('E5', 160), ('Cs5', 300))), notes((('As4', 160), ('G4', 300)))],          # down, a tritone apart
    'warn': [notes((('B5', 140), ('F5', 140)) * 3), notes((('F5', 140), ('B4', 140)) * 3)],
    'fail': [notes((('G5', 160), ('Fs5', 160), ('F5', 160), ('E5', 480))),                      # sad trombone
             notes((('Cs5', 160), ('C5', 160), ('B4', 160), ('As4', 480)))],
    # the old ones, a voice added (the single buzzers keep them as they were, below)
    'mario': duet('E5 E5 R E5 R C5 E5 R | G5 R:3 G4:2',
                  'D3 D3 R D3 R D3 D3 R | G3 R:3 G2:2', 400),
    'nokia': duet('E5:.5 D5:.5 Fs4 Gs4 | Cs5:.5 B4:.5 D4 E4 | B4:.5 A4:.5 Cs4 E4 | A4:3',     # Tárrega, Gran Vals
                  'E3 Gs3 D4 | E3 Gs3 B3 | A3 E4 Cs4 | A3:3', 225, (1, 1)),
    'feed': [FEED, notes((('E5', 160), ('G5', 160), ('C6', 160), ('REST', 300))) * 2],
    # public domain: classics, folk, a round, bells
    'ode': duet('Fs4 Fs4 G4 A4 | A4 G4 Fs4 E4 | D4 D4 E4 Fs4 | Fs4:1.5 E4:.5 E4:2 |'          # Beethoven 9
                'Fs4 Fs4 G4 A4 | A4 G4 Fs4 E4 | D4 D4 E4 Fs4 | E4:1.5 D4:.5 D4:2 |'
                'E4 E4 Fs4 D4 | E4 Fs4:.5 G4:.5 Fs4 D4 | E4 Fs4:.5 G4:.5 Fs4 E4 | D4 E4 A3:2 |'
                'Fs4 Fs4 G4 A4 | A4 G4 Fs4 E4 | D4 D4 E4 Fs4 | E4:1.5 D4:.5 D4:2',
                'D3 A3 Fs3 A3 | A2 E3 Cs3 E3 | D3 A3 Fs3 A3 | D3 A3 A2 E3 |'
                'D3 A3 Fs3 A3 | A2 E3 Cs3 E3 | D3 A3 Fs3 A3 | A2 E3 D3:2 |'
                'A2 E3 Cs3 E3 | D3 A3 Fs3 A3 | A2 E3 Cs3 E3 | G2 D3 A2 Cs3 |'
                'D3 A3 Fs3 A3 | A2 E3 Cs3 E3 | D3 A3 Fs3 A3 | A2 E3 D3:2', 132, (2, 2)),
    'frere': duet(FRERE, 'R:8 ' + FRERE, 160, (2, 1)),                                       # a round
    'canon': duet('Fs5 E5 D5 Cs5 B4 A4 B4 Cs5 | D5 Cs5 B4 A4 G4 Fs4 G4 E4 |'                 # Pachelbel
                  'D5:.5 Fs5:.5 A5:.5 G5:.5 Fs5:.5 D5:.5 Fs5:.5 E5:.5 D5:.5 B4:.5 D5:.5 A5:.5 G5:.5 B5:.5 A5:.5 G5:.5 |'
                  'Fs5 E5 D5 Cs5 B4 A4 B4 Cs5 | D5:4',
                  'D3 A2 B2 Fs2 G2 D2 G2 A2 | D3 A2 B2 Fs2 G2 D2 G2 A2 | D3 A2 B2 Fs2 G2 D2 G2 A2 |'
                  'D3 A2 B2 Fs2 G2 D2 G2 A2 | D3:4', 76, (1, 2)),
    'elise': duet('E5 Ds5 | E5 Ds5 E5 B4 D5 C5 | A4:2 R C4 E4 A4 | B4:2 R E4 Gs4 B4 | C5:2 R E4 E5 Ds5 |'  # Beethoven
                  'E5 Ds5 E5 B4 D5 C5 | A4:2 R C4 E4 A4 | B4:2 R E4 C5 B4 | A4:6',
                  'R:2 | R:6 | A2 E3 A3 R:3 | E2 E3 Gs3 R:3 | A2 E3 A3 R:3 |'
                  'R:6 | A2 E3 A3 R:3 | E2 E3 Gs3 R:3 | A2 E3 A3 R:3', 400, (2, 2)),
    'minuet': duet('D5 G4:.5 A4:.5 B4:.5 C5:.5 | D5 G4 G4 | E5 C5:.5 D5:.5 E5:.5 Fs5:.5 | G5 G4 G4 |'  # Petzold, in G
                   'C5 D5:.5 C5:.5 B4:.5 A4:.5 | B4 C5:.5 B4:.5 A4:.5 G4:.5 | Fs4 G4:.5 A4:.5 B4:.5 G4:.5 | A4:3 |'
                   'D5 G4:.5 A4:.5 B4:.5 C5:.5 | D5 G4 G4 | E5 C5:.5 D5:.5 E5:.5 Fs5:.5 | G5 G4 G4 |'
                   'C5 D5:.5 C5:.5 B4:.5 A4:.5 | B4 C5:.5 B4:.5 A4:.5 G4:.5 | A4 B4:.5 A4:.5 G4:.5 Fs4:.5 | G4:3',
                   'G3:2 A3 | B3:3 | C4:3 | B3:3 | A3:3 | G3:3 | D4 B3 G3 | D4 D3:.5 C4:.5 B3:.5 A3:.5 |'
                   'G3:2 A3 | B3:3 | C4:3 | B3:3 | C4:3 | B3 A3 G3 | C4 D4 D3 | G3:2 G2', 132, (2, 2)),
    'jingle': duet('B4 B4 B4:2 | B4 B4 B4:2 | B4 D5 G4:1.5 A4:.5 | B4:4 | C5 C5 C5:1.5 C5:.5 |'
                   'C5 B4 B4 B4:.5 B4:.5 | B4 A4 A4 B4 | A4:2 D5:2 | B4 B4 B4:2 | B4 B4 B4:2 |'
                   'B4 D5 G4:1.5 A4:.5 | B4:4 | C5 C5 C5 C5 | C5 B4 B4 B4:.5 B4:.5 | D5 D5 C5 A4 | G4:4',
                   'G2 D3 G2 D3 | G2 D3 G2 D3 | G2 D3 G2 D3 | G2 D3 G2 D3 | C3 G2 C3 G2 |'
                   'G2 D3 G2 D3 | D3 A2 D3 A2 | D3 A2 D3 A2 | G2 D3 G2 D3 | G2 D3 G2 D3 |'
                   'G2 D3 G2 D3 | G2 D3 G2 D3 | C3 G2 C3 G2 | G2 D3 G2 D3 | D3 A2 D3 A2 | G2 D3 G2:2', 200),
    'korobeiniki': duet('E5 B4:.5 C5:.5 D5 C5:.5 B4:.5 | A4 A4:.5 C5:.5 E5 D5:.5 C5:.5 |'          # Russian folk
                        'B4:1.5 C5:.5 D5 E5 | C5 A4 A4:2 |'
                        'R:.5 D5 F5:.5 A5 G5:.5 F5:.5 | E5:1.5 C5:.5 E5 D5:.5 C5:.5 |'
                        'B4 B4:.5 C5:.5 D5 E5 | C5 A4 A4:2',
                        ' '.join(f'{a}2:.5 {a}3:.5 ' * 4 + '|' for a in 'EAEADAEA'), 150),
    # door chimes of our own, fmart's way: a major key, held melody notes, staccato broken chords under
    'shop': duet('A4 D5 Fs5:2 | E5 D5 E5:2 | Fs5 A5 G5 E5 | Fs5:4 | B4 D5 G5:2 | Fs5 E5 D5:2 | E5 A4 Cs5 E5 | D5:4',
                 'D3 A3 Fs3 A3 | A2 E3 Cs3 E3 | D3 A3 A2 E3 | D3 A3 Fs3 A3 | G2 D3 B2 D3 | D3 A3 Fs3 A3 |'
                 'A2 E3 Cs3 E3 | D3 A2 D3:2', 200, gaps=(.08, .4)),
    'tram': duet('B4 E5 Gs5 | B5:2 Gs5 | A5 Fs5 Ds5 | E5:3 | Cs5 E5 A5 | Gs5:2 E5 | Fs5 B4 Ds5 | E5:3',     # a waltz
                 'E3 B3 Gs3 | E3 B3 Gs3 | B2 Fs3 A3 | E3 B3 Gs3 | A2 E3 Cs4 | E3 B3 Gs3 | B2 Fs3 A3 | E3:3',
                 180, gaps=(.08, .4)),
    'welcome': duet('E5 Cs5 A4 Cs5 | E5:2 R:2 | Fs5 D5 B4 D5 | E5:2 R:2 | A5:1.5 Gs5:.5 Fs5 E5 | D5 Cs5 B4:2 | A4:4',
                    'R:4 | E4 Cs4 A3 Cs4 | E4:2 R:2 | Fs4 D4 B3 D4 | E4:2 R:2 | Fs4 E4 E4:2 | A3:4',  # echoes a bar late
                    210, (1, 1), (.08, .3)),
    'sunny': duet('D5 G5:.5 A5:.5 B5 G5 | A5 Fs5:.5 G5:.5 A5:2 | B5 D6:.5 C6:.5 B5 A5 | G5:2 D5:2 |'
                  'E5 G5:.5 Fs5:.5 E5 D5 | C5 E5 D5:2 | B4 D5 A4:.5 C5:.5 Fs5 | G5:4',
                  'G2 D3 B2 D3 | D3 A3 Fs3 A3 | G2 D3 D3 A2 | G2 D3 B2 D3 | C3 G3 E3 G3 | C3 G3 D3 A3 |'
                  'G2 D3 D3 Fs3 | G2 D3 G2:2', 200, gaps=(.08, .4)),
    'westminster': bells('E4 Gs4 Fs4 B3:2 | E4 Fs4 Gs4 E4:2 | Gs4 E4 Fs4 B3:2 | B3 Fs4 Gs4 E4:4 |'
                         'E3:3 E3:3 E3:3', 84, 2, 2.5),
    **UI,
}

SOUNDS: dict[str, list[Note]] = {
    'boop': notes((('D5', 70), ('REST', 100))),
    'rest_1s': [(0, 1000)],
    'encoder': notes((('A5', 10), ('REST', 10))),
    'encoder-': notes((('D5', 10), ('REST', 10))),
    'ok': notes((('E5', 125),)),
    **{name: voices[0] for name, voices in TUNES.items()},
    'feed': FEED,
    'nokia': NOKIA,             # one buzzer: as they were
    'mario': MARIO,
    'fmart.melody': fmart()[0],             # the melody alone, also on two buzzers
    'fmart.bass': fmart()[1],               # the second voice as its own melody
    'fmart2': fmart()[1],                   # its old name
}


def rtttl(name: str) -> str:
    '''The sound as RTTTL (Nokia ringtones, ESPHome's rtttl:): the tempo that fits its lengths best,
    each note's length the nearest power-of-two fraction, dotted or not. Gaps under 40 ms go to the note.'''
    seq = []
    for f, ms in SOUNDS[name]:
        if f == 0 and ms < 40 and seq:
            seq[-1] = (seq[-1][0], seq[-1][1] + ms)
        else:
            seq.append((f, ms))
    fits = [(d, dot) for d in (1, 2, 4, 8, 16, 32) for dot in (False, True)]

    def length(ms, bpm):
        whole = 240000 / bpm
        return min(fits, key=lambda x: abs(ms - whole / x[0] * (1.5 if x[1] else 1)))

    def error(bpm):
        whole = 240000 / bpm
        return sum(abs(ms - whole / d * (1.5 if dot else 1)) for _, ms in seq for d, dot in [length(ms, bpm)])

    bpm = min(range(60, 400), key=error)
    items = []
    for f, ms in seq:
        d, dot = length(ms, bpm)
        if f == 0:
            items.append(f'{d}p{"." if dot else ""}')
            continue
        n = round(12 * math.log2(f / 440))                       # semitones from A4
        letter = ['a', 'a#', 'b', 'c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#'][n % 12]
        octave = 4 + (n + 9) // 12
        items.append(f'{d}{letter}{"." if dot else ""}{octave}')
    return f'{name.replace(".", "_")}:d=4,o=5,b={bpm}:' + ','.join(items)
