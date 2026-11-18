'''Birds crossing the sky now and then: a small flock each slot that has one, more at dawn and dusk, none at night or
in the rain. The same for every screen (seeded by the slot), so a flock goes from one window to the next.'''
import math
import random
import cairocffi as cairo

slot_s = 90         # s a flock takes to cross, one chance per slot
speed = 0.7         # deg/s along the horizon

def flock(now: float, se: float, wet: float) -> list[tuple[float, float, float]]:
    '''[(bearing, altitude, phase)] of the birds up now, degrees.'''
    if se < -5 or wet > 0.3:
        return []
    slot = int(now // slot_s)
    rnd = random.Random(slot * 7919)
    chance = 0.75 if -5 <= se < 10 else 0.3
    if rnd.random() > chance:
        return []
    b0, e0, way = rnd.uniform(0, 360), rnd.uniform(2, 14), rnd.choice((-1, 1))
    dt = now - (slot + 0.5) * slot_s
    n = rnd.randint(1, 7)
    out = []
    for i in range(n):
        # A loose V behind the leader, a little wander up and down.
        back, side = i // 2 + (i % 2) * 0.5, (i % 2 * 2 - 1) * (i + 1) // 2
        ph = rnd.uniform(0, 6.3)
        out.append(((b0 + way * (speed * dt - 0.7 * back)) % 360, e0 + 0.35 * side + 0.25 * math.sin(now * 0.4 + ph), ph))
    return out

def draw(ctx: cairo.Context, now: float, se: float, wet: float, to_px, in_view, color: tuple) -> bool:
    '''Dark against the day, flapping; True when one's in view (to draw often).'''
    seen = False
    for b, e, ph in flock(now, se, wet):
        if e <= 0 or not in_view(b, 0):
            continue
        x, y = (round(v) for v in to_px(b, e))
        up = math.sin(now * 9 + ph) > 0
        ctx.set_source_rgba(*color, 0.85)
        for dx, dy in ((-1, -1 if up else 0), (0, 0), (1, -1 if up else 0)):
            ctx.rectangle(x + dx, y + dy, 1, 1)
        ctx.fill()
        seen = True
    return seen
