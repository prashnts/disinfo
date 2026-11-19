'''sounds.py's table as the ESP screens' C headers:
    uv run python clients/websocket-rpi-matrix/sounds_h.py ../esp-displays/components/lite/sounds.h \
        ../esphome-disinfo/components/modulino_buzzer/sounds.h
lite's (the matrix, the dial) also gets the tunes, a voice per buzzer (lite sound_tune()); esphome-disinfo's
(the fridge VFD, one buzzer) a tune's first voice, as every sound has it.'''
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


def esphome():
    arrays = [f'static const uint16_t S{i}[][2] = {notes_c(n)};' for i, n in enumerate(sounds.SOUNDS.values())]
    rows = [f'    {{"{name}", S{i}, {len(n)}}},' for i, (name, n) in enumerate(sounds.SOUNDS.items())]
    return '\n'.join([
        f'// {ORIGIN}: (Hz, ms), 0 Hz a rest; a tune\'s first voice (one buzzer)',
        '#pragma once', '#include <cstdint>', '', 'namespace esphome::modulino_buzzer {', '', *arrays, '',
        'struct Sound {', '  const char *name;', '  const uint16_t (*notes)[2];', '  int n;', '};', '',
        'static const Sound SOUNDS[] = {', *rows, '};', '', '}  // namespace esphome::modulino_buzzer', ''])


if __name__ == '__main__':
    for path in sys.argv[1:]:
        text = esphome() if 'esphome' in path else lite()
        Path(path).write_text(text)
        print(path, len(sounds.SOUNDS), 'sounds')
