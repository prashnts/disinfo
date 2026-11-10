import os
import datetime as dt

os.environ.setdefault('DI_CONFIG_PATH', '.config.sample.json')

import pytest

from disinfo.screens import agenda as A

now = dt.datetime(2026, 11, 6, 10, 0).astimezone()
iso = lambda d, h=0, m=0: (now.replace(hour=0) + dt.timedelta(days=d, hours=h, minutes=m)).isoformat()


@pytest.fixture
def evs(monkeypatch):
    sync = A.Sync(source='P iPhone', user='p', birthdays='Maman\nLeo', events=[
        A.Event(title='standup', start=iso(0, 11), end=iso(0, 11, 15), calendar='Work', location='Office, 1 rue X'),
        A.Event(title='review', start=iso(1, 14), end=iso(1, 15), calendar='Work', location='Office, 1 rue X'),
        A.Event(title='1:1', start=iso(2, 9), end=iso(2, 9, 30), calendar='Work', location='office, 1 rue x'),
        A.Event(title='Dr Martin', start=iso(5, 9), end=iso(5, 9, 30), calendar='Home', location='12 av. Y'),
        A.Event(title='Dîner', start=iso(0, 20), end=iso(0, 22), calendar='Home'),
        A.Event(title='Cinéma', start=iso(0, 12), end=iso(0, 14), calendar='Home'),
        A.Event(title="Maman's Birthday", start=iso(1), end=iso(1), allday='Yes', calendar='Birthdays'),
        A.Event(title="Bob's Birthday", start=iso(0), end=iso(0), allday=True, calendar='Birthdays'),
        A.Event(title='gone', start=iso(0, 7), end=iso(0, 8), calendar='Home'),
        A.Event(title='bad', start='tomorrow', calendar='Home'),
    ])
    d = A.ingest(sync, now.timestamp())
    monkeypatch.setattr(A, 'docs', lambda: {A.KEY + 'p-iphone': d})
    monkeypatch.setattr(A, 'prefs', lambda: prefs)
    prefs.clear()
    A._merged.cache_clear()
    return d

prefs = {}
at = lambda h, m=0: now.replace(hour=h, minute=m)
titles = lambda t: [e['t'] for e in A.shown_events(t)[0]]


def test_ingest(evs):
    ts = [e['t'] for e in evs['events']]
    assert "Bob's Birthday" in ts and 'gone' not in ts and 'bad' not in ts
    b = next(e for e in evs['events'] if e['t'] == "Maman's Birthday")
    assert b['a'] and b['e'] - b['s'] == 86400 and len(b['id']) == 10


def test_due(evs, monkeypatch):
    monkeypatch.setattr(A, 'working_home', lambda now: False)
    # Bob: not kept (Maman, from an older Shortcut, is); Cinéma at 12: not yet
    assert titles(now) == ["Maman's Birthday", 'Dr Martin']
    assert 'Cinéma' in titles(at(11, 30)) and 'Cinéma' in titles(at(12, 14)) and 'Cinéma' not in titles(at(12, 15))
    monkeypatch.setattr(A, 'working_home', lambda now: True)
    up = A.shown_events(at(10, 45))[0]
    assert up[0]['t'] == 'standup' and up[0]['l'] == ''        # the office: on 3 days, left out
    assert next(e for e in up if e['t'] == 'Dr Martin')['l'] == '12 av. Y'
    assert 'standup' not in titles(now) and 'standup' not in titles(at(11, 15))     # over at 11:15


def test_prefs(evs, monkeypatch):
    monkeypatch.setattr(A, 'working_home', lambda now: False)
    prefs['birthdays'] = ['Bob']
    A._merged.cache_clear()
    assert "Bob's Birthday" in titles(now)
    ids = {e['t']: e['id'] for e in A.every(raw=True)}
    prefs['marks'] = {ids['Dîner']: {'m': 'countdown'}, ids['Dr Martin']: {'m': 'hide'}}
    A._merged.cache_clear()
    up = A.shown_events(now)[0]
    assert 'Dîner' in [e['t'] for e in up] and 'Dr Martin' not in [e['t'] for e in up]
    assert A.left(next(e for e in up if e['t'] == 'Dîner'), now) == '10h00'
    raw = {e['t']: e for e in A.every(raw=True)}
    assert raw['standup']['l'] and raw["Bob's Birthday"]['kept'] and raw['Dr Martin']['m'] == 'hide'


def test_bounce():
    from discore import text as T
    from discore.data_structures import scope, ticking
    st = T.TextStyle(font=A.fonts.bitocra7, overflow='bounce', width=20)
    long = 'a title far too long to fit'
    assert T.text('short', st).width <= 20
    still = T.text(long, st)                    # no tick: at its start
    assert still.width == 20

    def at(t, name='t.bounce'):
        with scope(name), ticking(t):
            return T.text(long, st)
    first = at(100)
    assert at(101).image.tobytes() == first.image.tobytes() == still.image.tobytes()     # held 2 s
    moved = at(103)
    assert moved.image.tobytes() != first.image.tobytes() and moved.hash == first.hash   # moving, the same hash
    assert at(103, 'other').image.tobytes() == first.image.tobytes()       # another screen: its own, from its start
    assert at(103).image.tobytes() == moved.image.tobytes()                # the tick decides, not the clock


def test_emoji():
    from discore import text as T
    if not A.fonts.emoji:
        pytest.skip('no emoji font')
    f = T.text('☕️ Coffee', T.TextStyle(font=A.fonts.bitocra7))
    assert f.height <= 9 and T.text('☕', T.TextStyle(font=A.fonts.bitocra7)).height <= 9


def test_draws(evs, monkeypatch):
    from types import SimpleNamespace
    from discore.data_structures import FrameState
    from disinfo.config import app_config
    monkeypatch.setattr(A, 'working_home', lambda now: True)
    monkeypatch.setattr(A.shown, 'up', lambda fs, name, scheduled=False: scheduled)
    monkeypatch.setattr(A.shown, 'is_pressed', lambda fs, name: False)
    fs = FrameState(tick=0, now=now, config=app_config)
    for m in A.MODES:
        A.TapsManager().state.screens[app_config.name] = [m, 1e12]
        f, up = A.composer(fs)
        assert f and f.width <= A.width(fs) and f.targets[0].action == 'calendar', m
    A.TapsManager().state.screens.clear()
    f, _ = A.composer(fs)
    assert f.height <= 3 * 8 + 2
