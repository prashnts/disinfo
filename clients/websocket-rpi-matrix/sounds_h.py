'''sounds.py's table as the ESP screens' C headers:
    uv run python clients/websocket-rpi-matrix/sounds_h.py ../esp-displays/components/lite/sounds.h \
        ../esphome-disinfo/components/modulino_buzzer/sounds.h
lite's (the matrix, the dial) also gets the tunes, a voice per buzzer (lite sound_tune()); esphome-disinfo's
(the fridge VFD) every sound as timed notes, a voice each (the tune's where there is one).'''
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'sounds', Path(__file__).parent / 'src' / 'websocket_rpi_matrix' / 'sounds.py')
sounds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sounds)
ORIGIN = 'made by disinfo clients/websocket-rpi-matrix/sounds_h.py from its sounds.py'


def notes_c(notes):
    return '{' + ', '.join(f'{{{f}, {ms}}}' for f, ms in notes) + '}'


def lite():
    rows = [f'\t{{"{name}", (const uint16_t[][2]){notes_c(n)}, {len(n)}}},' for name, n in sounds.SOUNDS.items()]
    tunes = [f'\t{{"{name}", "{sounds.tune_text(v)}"}},' for name, v in sounds.TUNES.items()]
    return '\n'.join([
        f'// {ORIGIN}: (Hz, ms), 0 Hz a rest',
        'static const struct { const char *name; const uint16_t (*notes)[2]; int n; } SOUNDS[] = {', *rows, '};',
        '// a voice per buzzer, as POST /api/tune takes them',
        'static const struct { const char *name; const char *tune; } TUNES[] = {', *tunes, '};', ''])


def events(voices):
    '''[(at, Hz, ms, voice)] in time order, and the whole length (rests included).'''
    out, ends = [], []
    for v, notes in enumerate(voices):
        at = 0
        for f, ms in notes:
            if f:
                out.append((at, f, ms, v))
            at += ms
        ends.append(at)
    return sorted(out, key=lambda e: (e[0], e[3])), max(ends)


def esphome():
    arrays, rows = [], []
    for i, name in enumerate(sounds.SOUNDS):
        ev, dur = events(sounds.TUNES.get(name) or [sounds.SOUNDS[name]])
        if ev:                                  # rest_1s has none: C++ has no empty arrays
            arrays.append(f'static const Ev S{i}[] = {{' + ', '.join(f'{{{a}, {f}, {ms}, {v}}}' for a, f, ms, v in ev) + '};')
        rows.append(f'    {{"{name}", {f"S{i}" if ev else "nullptr"}, {len(ev)}, {dur}}},')
    return '\n'.join([
        f'// {ORIGIN}: timed notes (at ms, Hz, ms, voice), a voice per buzzer',
        '#pragma once', '#include <cstdint>', '', 'namespace esphome::modulino_buzzer {', '',
        'struct Ev {', '  uint32_t at;', '  uint16_t hz, ms;', '  uint8_t v;', '};', '', *arrays, '',
        'struct Sound {', '  const char *name;', '  const Ev *ev;', '  int n;', '  uint32_t dur;', '};', '',
        'static const Sound SOUNDS[] = {', *rows, '};', '', '}  // namespace esphome::modulino_buzzer', ''])

if __name__ == '__main__':
    for path in sys.argv[1:]:
        text = esphome() if 'esphome' in path else lite()
        Path(path).write_text(text)
        print(path, len(sounds.SOUNDS), 'sounds')
