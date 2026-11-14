import numpy as np

from dipanel.limn import LimnView, LimnState, fake, styles
from dipanel.limn.effects import parse
from dipanel.limn.view import ALERT_RING, PROGRESS_ROW


def test_every_scenario_draws():
    for name, steps in fake.SCENARIOS.items():
        view = LimnView()
        for k in range(int(sum(d for d, _ in steps) * 4)):
            px, _ = view(fake.at(name, k / 4), k / 4)
            assert px.shape == (16, 16, 3) and 0 <= px.min() and px.max() <= 1, name


def test_blink_and_breathing_timing():
    blink = parse('blink 0.6 0.5 top (1, 0, 0)')
    assert blink.level(0.1) == 1 and blink.level(0.4) == 0
    breath = parse('breathing 2 0 top (1, 1, 1)')         # led_effect: a breath lasts rate / 2
    assert breath.level(0) < 0.01 and breath.level(0.5) > 0.99 and breath.level(1.0) < 0.01


def test_spinner_goes_round_clockwise():
    e = styles.alert['working']
    gap = lambda t: int(np.argmin(e.ring(t, len(ALERT_RING), per=3).sum(axis=1)))     # the one dark pixel
    assert (gap(e.rate / 3) - gap(0)) % len(ALERT_RING) == 1


def test_stage_cross_fades_and_progress_fills():
    view = LimnView()
    view(LimnState(leds={'ui_tool_43': 'carried'}), 0.0)
    mid, moving = view(LimnState(leds={'ui_icon': 'paper'}), 10.2)
    assert moving and mid[5:14, :12].any()
    px, _ = view(LimnState(progress=0.5), 20.0)
    assert px[PROGRESS_ROW, 7].sum() > px[PROGRESS_ROW, 8].sum() > 0


def test_klipper_down_hides_the_states_and_prompt_wins():
    view = LimnView()
    px, _ = view(LimnState(leds={'ui_tool_42': 'carried'}, klipper='error'), 0.0)
    assert not px[5:14].any()
    px, _ = view(LimnState(leds={'ui_alert': 'ok'}, prompt=True), 0.1)
    assert px[0, 0, 0] > px[0, 0, 2]                        # amber, not the ok green
