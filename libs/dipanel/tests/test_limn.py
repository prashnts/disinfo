import numpy as np

from dipanel.limn import LimnView, LimnState, fake
from dipanel.limn.draw import text
from dipanel.limn.view import HOLDER_ROW, RAIL_ROW, STAGE_Y, KEY_BOX


def test_every_scenario_draws():
    for name, steps in fake.SCENARIOS.items():
        view = LimnView()
        for k in range(int(sum(d for d, _ in steps) * 4)):
            px, _ = view(fake.at(name, k / 4), k / 4)
            assert px.shape == (16, 16, 3) and 0 <= px.min() and px.max() <= 1, name


def test_sign_shape_follows_the_alert():
    sign = lambda alert, t=1.0: LimnView()(LimnState(leds={'ui_alert': alert}), t)[0][:6, :7]
    tri, octa, box = sign('warn'), sign('error'), sign('ok')
    assert tri[0, 3].any() and not tri[0, 0].any() and not tri[0, 2].any()     # a point on top
    assert octa[0, 2].any() and not octa[1, 0].any() and octa[2, 0].any()      # corners cut 2
    assert box[0, 1].any() and box[1, 0].any() and not box[0, 0].any()
    assert octa[2, 0, 0] > 4 * octa[2, 0, 1] and tri[5, 0, 0] > tri[5, 0, 2]   # red; amber


def test_key_turns_across_the_slot():
    view = LimnView()
    x, y, n = KEY_BOX
    open_ = view(LimnState(key='unlocked'), 0.0)[0][y:y + n, x:x + n].sum(axis=2)
    view(LimnState(key='locked'), 1.0)
    _, moving = view(LimnState(key='locked'), 1.4)
    locked = view(LimnState(key='locked'), 3.0)[0][y:y + n, x:x + n].sum(axis=2)
    assert moving
    assert open_[:, 2:4].sum() > open_[2:4, :].sum()        # along the slot
    assert locked[2:4, :].sum() > locked[:, 2:4].sum()      # across it


def test_touch_flashes_the_load_column_and_ripples_the_rail():
    view = LimnView()
    lit = {'connected': True, 'grams': 0.0, 'touches': 3}
    calm = view(LimnState(lit=lit), 0.0)[0]
    px, moving = view(LimnState(lit={**lit, 'touches': 4}), 0.05)
    assert moving and px[0:6, 15].sum() > calm[0:6, 15].sum() + 1 and px[RAIL_ROW].sum() > 0


def test_holders_and_ticker():
    view = LimnView()
    leds = {'holder_41': 'occupied', 'holder_42': 'carried', 'holder_43': 'missing', 'ui_alert': 'ok'}
    view(LimnState(leds=leds), 0.0)
    px, _ = view(LimnState(leds=leds, tag_ok=True, message='hi there'), 0.5)
    row = px[HOLDER_ROW]
    assert row[1].any() and row[4, 1] > row[4, 0] and row[7].any() and not row[8].any()
    assert view.ticker and view.ticker[0][0] == 'hi there'
    t = 0.5 + (text('hi there').shape[1] + 16) / 18 + 1
    view(LimnState(leds=leds, tag_ok=True, message='hi there'), t)
    assert not view.ticker


def test_progress_fills_the_rail_and_slides_rotate():
    view = LimnView()
    leds = {'holder_41': 'carried', 'ui_alert': 'plotting'}
    s = LimnState(leds=leds, progress=0.5, job='a.gcode')
    px, _ = view(s, 0.0)
    assert px[RAIL_ROW, 4].sum() > px[RAIL_ROW, 12].sum() > 0
    keys = set()
    for t in np.arange(0, 14, 0.5):
        view(s, t)
        keys.add(view.page[0])
    assert {('pct',), ('job',), ('tool',)} <= keys


def test_klipper_down_scrolls_its_message():
    view = LimnView()
    view(LimnState(klipper='shutdown', error='MCU lost'), 0.0)
    px, _ = view(LimnState(klipper='shutdown', error='MCU lost'), 1.0)
    assert view.page[0] == ('down', 'MCU lost') and px[STAGE_Y:].any()
    assert px[2, 0, 0] > 4 * px[2, 0, 1]                    # the red octagon


def test_a_held_touch_flashes_once():
    view = LimnView()
    lit = {'connected': True, 'grams': 30.0, 'touch': True}
    for k in range(60):
        px, moving = view(LimnState(lit=lit), k / 10)
    assert not moving and px[0, 15].sum() > 1 and not px[8].any()
