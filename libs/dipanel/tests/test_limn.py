import numpy as np

from dipanel.limn import LimnView, LimnState, fake
from dipanel.limn.draw import text
from dipanel.limn.view import RAIL_ROW, STAGE_Y, KEY_BOX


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


def test_key_turns_anticlockwise_from_the_slot():
    view = LimnView()
    x, y, n = KEY_BOX
    key = lambda px: px[y:y + n, x:x + n].sum(axis=2)
    assert not key(view(LimnState(key='locked'), 0.0)[0]).any()             # not at the start
    view(LimnState(key='unlocked'), 0.5)
    open_ = key(view(LimnState(key='unlocked'), 2.0)[0])
    view(LimnState(key='locked'), 3.0)
    mid, moving = view(LimnState(key='locked'), 3.4)
    locked = key(view(LimnState(key='locked'), 5.0)[0])
    assert moving and n == 5
    assert open_[2].sum() > open_[:, 2].sum()               # along the slot (horizontal)
    assert locked[:, 2].sum() > locked[2].sum()             # across it
    assert key(mid)[0, 4] > key(mid)[0, 0]                  # anticlockwise: the right end goes up
    assert not key(view(LimnState(key='locked'), 12.0)[0]).any()             # at rest: gone
    assert key(view(LimnState(key='unlocked'), 12.5)[0]).any()               # turns: back


def test_touch_brings_an_arrow_down_and_ripples_the_rail():
    view = LimnView()
    lit = {'connected': True, 'grams': 0.0, 'touches': 3}
    view(LimnState(lit=lit), 0.0)
    view(LimnState(lit={**lit, 'touches': 4}), 0.05)
    px, moving = view(LimnState(lit={**lit, 'touches': 4}), 0.4)
    assert moving and px[0:6, 14].sum() > 1.5 and px[0:6, 13].sum() > 0.5      # the arrow, 3 wide
    px, moving = view(LimnState(lit={**lit, 'touches': 4}), 2.0)
    assert not px[0:6, 13].any()


def test_ticker():
    view = LimnView()
    leds = {'holder_41': 'occupied', 'holder_42': 'carried', 'holder_43': 'missing', 'ui_alert': 'ok'}
    view(LimnState(leds=leds), 0.0)
    px, _ = view(LimnState(leds=leds, tag_ok=True, message='hi there'), 0.5)
    assert not px[7].any()                                     # no holder row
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


def test_idle_leaves_only_the_sign():
    view = LimnView()
    leds = {'holder_41': 'occupied', 'ui_alert': 'warn'}
    awake = view(LimnState(leds=leds, pos=(0.5, 0.5, 0.5), changed_at=0.0), 10.0)[0]
    asleep = view(LimnState(leds=leds, pos=(0.5, 0.5, 0.5), changed_at=0.0), 400.0)[0]
    asleep = view(LimnState(leds=leds, pos=(0.5, 0.5, 0.5), changed_at=0.0), 410.0)[0]
    assert awake[6:].any() and not asleep[6:].any() and asleep[:6, :7].any() and not asleep[:, 7:].any()


def test_demo_is_under_a_minute_and_draws():
    assert fake.DEMO_SPAN < 60
    view = LimnView()
    for k in range(int(fake.DEMO_SPAN * 5)):
        px, _ = view(fake.demo_at(k / 5, k / 5), k / 5)
        assert 0 <= px.min() and px.max() <= 1


class FakePads:
    def __init__(self):
        self.touched, self.lit = set(), set()

    def read(self):
        return set(self.touched)

    def leds(self, on):
        self.lit = set(on)


def test_pads_fire_on_hold_and_dock_mode_picks():
    from dipanel.limn.buttons import Buttons
    sent, pads = [], FakePads()
    b = Buttons(pads, sent.append)
    leds = {'holder_41': 'occupied', 'holder_42': 'carried', 'holder_43': 'occupied'}
    s = LimnState(leds=leds, key='locked')
    pads.touched = {1}
    b.update(s, 0.0)
    assert b.update(s, 0.5).hold < 1 and not sent             # not yet: hold it
    b.update(s, 0.9)
    assert sent == ['K_UNLOCK']
    pads.touched = set()
    b.update(s, 1.0)
    pads.touched = {4}
    assert b.update(s, 2.0).mode == 'dock' and pads.lit == {1, 3, 4, 6}
    pads.touched = set()
    b.update(s, 2.1)
    assert pads.lit == {1, 3, 6}                               # holders with a pen home, 6: one carried
    pads.touched = {3}
    b.update(s, 3.0)
    b.update(s, 3.9)
    assert sent[-1] == 'DOCK T=43' and b.ui.mode == 'main'
    pads.touched = {2}
    b.update(LimnState(leds=leds, printing=True), 5.0)
    b.update(LimnState(leds=leds, printing=True), 6.0)
    assert sent[-1] == 'DOCK T=43' and b.ui.refused_at == 6.0  # nothing while a plot runs


def test_a_live_plot_shows_its_phase():
    view = LimnView()
    leds = {'holder_41': 'carried', 'ui_alert': 'ok'}
    view(LimnState(leds=leds, tools={'41': {'name': 'Micron 01 Red'}}), 0.0)
    s = LimnState(leds=leds, tools={'41': {'name': 'Micron 01 Red'}}, progress=0.4, printing=True, phase='draw')
    view(s, 0.5)
    assert view.ticker and view.ticker[0][0] == 'drawing'
    assert view._kind(s, leds) == 'plotting'
    keys = set()
    for t in np.arange(20, 60, 0.5):
        view(s, t)
        keys.add(view.page[0])
    assert {('pct',), ('phase',)} <= keys


def test_a_plot_says_its_time_left_at_its_pace():
    # 2026-11-25 (user): time left as a slide; from the first progress, a mesh's minutes at 0 don't count
    view = LimnView()
    leds = {'holder_41': 'carried', 'ui_alert': 'plotting'}
    at = lambda p, t: view(LimnState(leds=leds, progress=p, printing=True, phase='draw'), t)
    at(0.0, 0.0)                    # the mesh: 10 min at 0
    at(1 / 64, 600.0)
    assert view._left(1 / 64, 600.0) is None
    at(0.25, 1200.0)                # ~0.23 in 600 s: 0.75 left in ~1920 s
    assert abs(view._left(0.25, 1200.0) - 600 * 0.75 / (0.25 - 1 / 64)) < 1
    keys = set()
    for t in np.arange(1200, 1240, 0.5):
        at(0.25, t)
        keys.add(view.page[0])
    assert ('left',) in keys
    img, _ = view._clock(1920.0)
    assert img.sum() > 0
    assert view._left(None, 1300.0) is None and view.pace is None


def test_the_tool_slide_has_the_pen_then_its_digit():
    view = LimnView()
    leds = {'holder_41': 'carried'}
    img, _ = view._tool(41, leds, LimnState(leds=leds, tools={'41': {'color': '#1b1b1b'}}, tag_ok=True), 0.0)
    assert img[3, 7].sum() > 0 and img[:, 10:15].sum() > img[:, 0:6].sum()


def test_maintenance_stripes_over_the_top():
    lit = {'connected': True, 'grams': 300.0}
    px = LimnView()(LimnState(leds={'ui_alert': 'ok'}, maint='dev', lit=lit), 1.0)[0]
    lit_px = px[:2].sum(axis=2) > 0.05
    assert lit_px.any() and not lit_px.all() and not px[2].any()        # stripes with dark bands, a dark row
    assert lit_px[0, 0] and lit_px[1, 14] and not lit_px[0, 1] and not lit_px[0, 2] and lit_px[0, 3]   # 1 on, 2 off
    assert px[0, 0, 1] > px[0, 0, 0]                                   # teal
    assert px[3:7, 14].any() and not px[0:3, 14:].sum(axis=2)[:, :].all()   # the load cell moved under them
    moving = LimnView()(LimnState(maint='dev', motors=True), 1.0)[0]
    assert moving[:2, :, 0].max() > moving[:2, :, 2].max()             # amber while the motors are on
    thick = LimnView()(LimnState(maint='offline', klipper='error'), 1.0)[0]
    assert thick[:3].any() and not thick[3].any() and not thick[3:6, :7].any()   # 3 rows, no stop sign


def test_a_warning_sits_over_the_stripes_in_its_colour():
    leds = {'ui_alert': 'warn', 'ui_tag': 'error'}       # a bad tag: an explicit warning
    px = LimnView()(LimnState(leds=leds, maint='locked'), 1.0)[0]
    assert px[0, 3].any() and not px[0, 2].any() and not px[0, 4].any()    # the apex, its dark ring
    assert px[0:2, 8:, 0].max() > 3 * px[0:2, 8:, 2].max()                 # the stripes in its amber
    held = LimnView()(LimnState(leds={'ui_alert': 'warn'}, maint='dev'), 1.0)[0]
    assert held[0, 0, 1] > held[0, 0, 0] and not held[5, 0].any()          # missing holders: no triangle
    assert not held[3:6, 0:7].any()                                        # nor a calm sign cut in half


def test_stripes_stay_asleep_and_at_night():
    s = LimnState(leds={'ui_alert': 'ok'}, maint='locked', changed_at=-1e9)
    view = LimnView()
    for k in range(40):
        px = view(s, 400 + k / 10)[0]
    assert px[:4].any() and not px[4].any()                     # taller asleep: 4 rows, then the dark one
    stage = px[STAGE_Y:STAGE_Y + 7]
    assert stage.any() and stage[..., 1].max() > 2 * stage[..., 0].max()     # all fine: a green :)
    assert not px[5:STAGE_Y].any() and not px[STAGE_Y + 7:].any()
    night = LimnView()(LimnState(leds={'ui_alert': 'ok'}, maint='dev', night=True), 1.0)[0]
    assert 0 < night[:2].max() < 0.3 and not night[2:].any()
    dark = LimnView()(LimnState(leds={'ui_alert': 'ok'}, night=True), 1.0)[0]
    assert not dark.any()
