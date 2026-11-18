'''A rainbow where it really is: centred on the point opposite the sun, 42° around it (the faint second bow at 51°,
its colours reversed). Only with rain falling, the sun out and lower than 42° (else the bow is under the horizon).'''
import math
import cairocffi as cairo

# (radius deg, colour) inside out: violet in, red out; the second bow the other way round.
bands = [(40.7, (0.55, 0.35, 0.9)), (41.1, (0.3, 0.5, 1)), (41.5, (0.35, 0.9, 0.4)), (41.9, (1, 0.9, 0.3)), (42.3, (1, 0.35, 0.25))]
second = [(51.0, (1, 0.35, 0.25)), (51.6, (1, 0.9, 0.3)), (52.2, (0.35, 0.9, 0.4)), (52.8, (0.3, 0.5, 1))]

def strength(se: float, wet: float, sun: float | None) -> float:
    '''0..1: how much of a bow; fading as the sun nears 42° high and when it's veiled.'''
    if not (0 < se < 42) or wet < 0.03:
        return 0.0
    return min(wet * 4, 1) * (1 if sun is None else min(max((sun - 0.2) / 0.5, 0), 1)) * min((42 - se) / 10, 1)

def circle(az0: float, el0: float, r: float, n: int = 120):
    '''(bearing, altitude) around a sky point at r degrees.'''
    a0, e0, rr = math.radians(az0), math.radians(el0), math.radians(r)
    for i in range(n + 1):
        p = 2 * math.pi * i / n
        e = math.asin(math.sin(e0) * math.cos(rr) + math.cos(e0) * math.sin(rr) * math.cos(p))
        b = a0 + math.atan2(math.sin(p) * math.sin(rr) * math.cos(e0), math.cos(rr) - math.sin(e0) * math.sin(e))
        yield math.degrees(b) % 360, math.degrees(e)

def draw(ctx: cairo.Context, sb: float, se: float, k: float, to_px, in_view):
    if k <= 0.02:
        return
    ctx.save()
    ctx.set_line_width(1.2)
    for rows, a in ((bands, 0.45), (second, 0.15)):
        for r, c in rows:
            pen = False
            ctx.set_source_rgba(*c, a * k)
            for b, e in circle((sb + 180) % 360, -se, r):
                if e < 0 or not in_view(b, 0):
                    pen = False
                    continue
                x, y = to_px(b, e)
                ctx.line_to(x, y) if pen else ctx.move_to(x, y)
                pen = True
            ctx.stroke()
    ctx.restore()
