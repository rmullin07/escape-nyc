"""Generate the pieces that show the city falling apart: boards, tents, barricades, barrels, shards, fire and smoke cards.

    python -I make_collapse.py       -> SourceAssets/Collapse/SM_Fall_*.obj

Same axes as make_dress.py: X along the wall, +Y out of it, Z up. plan_collapse.py decides where and when they appear.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meshlib import Mesh, UP
from plan_streets import box, tube

OUT = os.path.join(HERE, "..", "..", "SourceAssets", "Collapse")


def sheet(m, mat, a, b, c, d, n):
    m.faces.setdefault(mat, []).append(([(p[0], -p[1], p[2]) for p in (a, b, c, d)], [(0, 0), (1, 0), (1, 1), (0, 1)], (n[0], -n[1], n[2])))
    m.count += 2


def turned(m, mat, c, size, yaw, tilt=0.0, roll=0.0):
    """A box of any attitude round its middle: yaw about Z, tilt about its own X, roll about its own Y."""
    cy, sy, ct, st, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(tilt), math.sin(tilt), math.cos(roll), math.sin(roll)

    def go(x, y, z):
        x, z = x * cr + z * sr, -x * sr + z * cr
        y, z = y * ct - z * st, y * st + z * ct
        return x * cy - y * sy, x * sy + y * cy, z
    h = [s / 2 for s in size]
    for ax in range(3):
        u, v = [k for k in range(3) if k != ax]
        for s in (-1, 1):
            ps = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [0, 0, 0]
                p[ax], p[u], p[v] = s * h[ax], a * h[u], b * h[v]
                q = go(*p)
                ps.append((c[0] + q[0], c[1] + q[1], c[2] + q[2]))
            n = [0, 0, 0]
            n[ax] = s
            m.poly(mat, ps, go(*n))


def ply():
    """Two sheets of plywood over a shop window, 1 m by 1 m, stretched to fit; battens hold them."""
    m = Mesh()
    box(m, "ply", -.5, -.004, .02, .045, 0, 1)
    box(m, "ply", .004, .5, .02, .045, .006, .994)
    for z in (.16, .82):
        box(m, "wood", -.51, .51, .045, .075, z - .022, z + .022)
    return m


def note():
    m = Mesh()
    box(m, "card", -.36, .36, 0, .006, 0, .5)
    sheet(m, "notes", (-.36, .008, 0), (.36, .008, 0), (.36, .008, .5), (-.36, .008, .5), (0, 1, 0))
    return m


def spray():
    m = Mesh()
    sheet(m, "spray", (-1.2, 0, 0), (1.2, 0, 0), (1.2, 0, 1.2), (-1.2, 0, 1.2), (0, 1, 0))
    return m


def smash():
    m = Mesh()
    sheet(m, "smash", (-.5, 0, 0), (.5, 0, 0), (.5, 0, 1), (-.5, 0, 1), (0, 1, 0))
    return m


def soot():
    m = Mesh()
    sheet(m, "soot", (-.5, 0, 0), (.5, 0, 0), (.5, 0, 1), (-.5, 0, 1), (0, 1, 0))
    return m


def shards(seed):
    m, r = Mesh(), random.Random(seed)
    for _ in range(90):
        x, y, s, t = r.gauss(0, .55), abs(r.gauss(0, .42)), r.uniform(.012, .075), r.uniform(0, 6.28)
        ps = [(x + math.cos(t + k) * s * r.uniform(.5, 1), y + math.sin(t + k) * s * r.uniform(.5, 1), .006 + r.uniform(0, .012)) for k in (0, 2.1, 4.2)]
        m.poly("shard", ps, (r.uniform(-.2, .2), r.uniform(-.2, .2), 1))
    return m


def tent():
    """A small dome tent, worn, 2.1 x 1.5 m, 1.15 m high, with a dark door and a groundsheet."""
    m, n, rows = Mesh(), 20, 7
    f = lambda i, j: (1.05 * math.cos(2 * math.pi * i / n) * math.cos(j / rows * 1.5) ** .72, .76 * math.sin(2 * math.pi * i / n) * math.cos(j / rows * 1.5) ** .72, 1.15 * math.sin(j / rows * math.pi / 2) * (1 + .035 * math.sin(i * 2.6 + j)))
    for i in range(n):
        for j in range(rows):
            ps = [f(i, j), f(i + 1, j), f(i + 1, j + 1), f(i, j + 1)]
            c = [sum(p[k] for p in ps) / 4 for k in range(3)]
            door = j < 4 and i in (4, 5)
            m.poly("dark" if door else "tent", ps, (c[0] / 1.1, c[1] / .6, c[2]))
    for t in (.785, 2.356):
        p = [(1.07 * math.cos(t) * math.cos(k / 10 * math.pi), .78 * math.sin(t) * math.cos(k / 10 * math.pi), .02 + 1.16 * math.sin(k / 10 * math.pi)) for k in range(11)]
        for a, b in zip(p, p[1:]):
            tube(m, "pole", a, b, .006, .006, 5)
    box(m, "tarp", -1.2, 1.2, -.9, 1.0, 0, .012)
    return m


def tarp():
    """A tarp tied to the wall over a bed of flattened boxes and blankets. 2.6 m along, 1.5 m deep."""
    m, r, k = Mesh(), random.Random(4), 12
    z = lambda i, j: 1.75 - 1.15 * (j / 6) ** 1.15 - .10 * math.sin(i / k * math.pi) * math.sin(j / 6 * math.pi) + .018 * math.sin(i * 1.9 + j * 2.3)
    P = lambda i, j: (-1.3 + 2.6 * i / k, .02 + 1.55 * j / 6, z(i, j))
    for i in range(k):
        for j in range(6):
            for q in ([P(i, j), P(i + 1, j), P(i + 1, j + 1)], [P(i, j), P(i + 1, j + 1), P(i, j + 1)]):
                m.poly("tarp", q, (0, .6, .8))
    for x in (-1.28, 1.28):
        tube(m, "wood", (x, 1.56, 0), (x, 1.56, .66), .02, .02, 6)
    turned(m, "card", (0, .72, .03), (2.0, 1.0, .05), .03)
    turned(m, "blanket", (-.15, .72, .12), (1.7, .72, .13), .05, 0, .02)
    turned(m, "blanket", (.82, .70, .2), (.42, .55, .16), .2, .1, .2)
    turned(m, "card", (1.05, .35, .2), (.42, .36, .36), .5)
    return m


def barrel():
    m, n, r = Mesh(), 22, .285
    q = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
    for i in range(n):
        a, b = q[i], q[(i + 1) % n]
        for z0, z1, r0, r1 in ((0, .28, r, r), (.28, .30, r, r + .012), (.30, .32, r + .012, r), (.32, .57, r, r), (.57, .59, r, r + .012), (.59, .61, r + .012, r), (.61, .87, r, r), (.87, .88, r + .01, r + .01)):
            m.poly("rust", [(a[0] * r0, a[1] * r0, z0), (b[0] * r0, b[1] * r0, z0), (b[0] * r1, b[1] * r1, z1), (a[0] * r1, a[1] * r1, z1)], (a[0] + b[0], a[1] + b[1], 0))
        m.poly("dark", [(a[0] * r * .96, a[1] * r * .96, .55), (b[0] * r * .96, b[1] * r * .96, .55), (b[0] * r * .96, b[1] * r * .96, .88), (a[0] * r * .96, a[1] * r * .96, .88)], (-a[0] - b[0], -a[1] - b[1], 0))
    m.poly("ember", [(a * r * .95, b * r * .95, .70) for a, b in q], UP)
    for t in (.4, 1.9, 3.3, 4.6):
        turned(m, "char", (.1 * math.cos(t), .1 * math.sin(t), .86), (.07, .05, .62), t, .35, .2)
    return m


def tyre(m, x, y, z, r=.33, w=.2, lean=None):
    n = 18
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for r0, z0, r1, z1 in ((r * .58, .02, r * .9, 0), (r * .9, 0, r, .04), (r, .04, r, w - .04), (r, w - .04, r * .9, w), (r * .9, w, r * .58, w - .02), (r * .58, w - .02, r * .58, .02)):
            mid = ((r0 + r1) / 2 - r * .79, (z0 + z1) / 2 - w / 2)
            m.poly("tyre", [(x + math.cos(a) * r0, y + math.sin(a) * r0, z + z0), (x + math.cos(b) * r0, y + math.sin(b) * r0, z + z0), (x + math.cos(b) * r1, y + math.sin(b) * r1, z + z1), (x + math.cos(a) * r1, y + math.sin(a) * r1, z + z1)],
                   (math.cos(a) * mid[0], math.sin(a) * mid[0], mid[1]))


def tyres():
    m, r = Mesh(), random.Random(2)
    for x, y, k in ((0, 0, 4), (.7, .08, 3), (.32, .55, 2)):
        for i in range(k):
            tyre(m, x + r.uniform(-.05, .05), y + r.uniform(-.05, .05), i * .2)
    return m


def pallet(m, c, yaw, tilt, roll=0.0):
    ct, st, cy, sy = math.cos(tilt), math.sin(tilt), math.cos(yaw), math.sin(yaw)

    def at(x, y, z):
        y, z = y * ct - z * st, y * st + z * ct
        return c[0] + x * cy - y * sy, c[1] + x * sy + y * cy, c[2] + z
    for i in range(7):
        turned(m, "wood", at(0, -.5 + i * .166, .065), (1.2, .1, .02), yaw, tilt, roll)
    for i in range(3):
        turned(m, "wood", at(0, -.5 + i * .5, -.065), (1.2, .1, .02), yaw, tilt, roll)
    for x in (-.55, 0, .55):
        turned(m, "wood", at(x, 0, 0), (.09, 1.05, .1), yaw, tilt, roll)


def barricade(seed):
    """Whatever the block could carry into the road: pallets, doors, tyres, a mattress, planks. 4 m wide, 1.5 m high."""
    m, r = Mesh(), random.Random(seed)
    for i in range(5):
        pallet(m, (-1.7 + i * .85 + r.uniform(-.1, .1), r.uniform(-.25, .25), .62), r.uniform(-.25, .25), 1.25 + r.uniform(-.2, .15), r.uniform(-.12, .12))
    for i in range(3):
        pallet(m, (-1.3 + i * 1.25, .55, .12 + r.uniform(0, .16)), r.uniform(-.5, .5), r.uniform(-.1, .14))
    for i in range(3):
        turned(m, ("door_a", "door_b", "steelplate")[i], (-1.4 + i * 1.35 + r.uniform(-.2, .2), -.42 + r.uniform(-.1, .1), .85), (.86, .045, 2.0), r.uniform(-.2, .2), r.uniform(-.42, -.25), r.uniform(-.25, .25))
    turned(m, "blanket", (r.uniform(-.8, .8), .38, .72), (1.9, .2, .95), r.uniform(-.1, .1), .3)
    for i in range(6):
        turned(m, "wood", (r.uniform(-1.6, 1.6), r.uniform(-.3, .5), r.uniform(.5, 1.3)), (r.uniform(1.6, 2.6), .14, .035), r.uniform(-.5, .5), r.uniform(-.5, .5), r.uniform(-.5, .5))
    for i in range(5):
        tyre(m, r.uniform(-1.9, 1.9), .85 + r.uniform(-.12, .2), (i % 2) * .2)
    return m


def sawhorse():
    """Street barrier with striped board, 2.4 m."""
    m = Mesh()
    box(m, "stripes", -1.2, 1.2, -.02, .02, .82, 1.06)
    for x in (-.95, .95):
        for s in (-1, 1):
            turned(m, "wood", (x, s * .2, .45), (.09, .04, .98), 0, s * .42)
    return m


def jersey():
    m, p, w = Mesh(), [(.30, 0), (.30, .08), (.17, .33), (.09, .81), (-.09, .81), (-.17, .33), (-.30, .08), (-.30, 0)], 1.5
    for a, b in zip(p, p[1:]):
        m.poly("kerb", [(-w, a[0], a[1]), (w, a[0], a[1]), (w, b[0], b[1]), (-w, b[0], b[1])], (0, b[1] - a[1], a[0] - b[0]))
    for s in (-1, 1):
        for q in ([p[1], p[2], p[5], p[6]], [p[0], p[1], p[6], p[7]], [p[2], p[3], p[4], p[5]]):
            m.poly("kerb", [(s * w, y, z) for y, z in q], (s, 0, 0))
    return m


def suitcase():
    m = Mesh()
    box(m, "luggage", -.22, .22, -.12, .12, .05, .66)
    for x in (-.13, .13):
        tube(m, "pole", (x, -.08, .66), (x, -.08, 1.02), .008, .008, 5)
        box(m, "dark", x - .03, x + .03, -.1, .1, 0, .05)
    tube(m, "pole", (-.13, -.08, 1.02), (.13, -.08, 1.02), .012, .012, 5)
    return m


def cart():
    """A shopping cart, loaded with bags and a blanket."""
    m, t = Mesh(), .006
    lo, hi = [(-.38, -.2), (.42, -.24), (.42, .24), (-.38, .2)], [(-.48, -.27), (.5, -.3), (.5, .3), (-.48, .27)]
    for i in range(4):
        a, b, c, d = lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]
        for k in range(8):
            f = k / 7
            tube(m, "pole", (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, .42), (d[0] + (c[0] - d[0]) * f, d[1] + (c[1] - d[1]) * f, .92), t, t, 4)
        for z in (0, .5, 1):
            p = [(u[0] + (v[0] - u[0]) * z, u[1] + (v[1] - u[1]) * z, .42 + .5 * z) for u, v in ((a, d), (b, c))]
            tube(m, "pole", p[0], p[1], t * 1.5, t * 1.5, 4)
    for x, y in ((-.36, -.2), (-.36, .2), (.4, -.22), (.4, .22)):
        tube(m, "pole", (x, y, .42), (x, y, .1), .011, .011, 5)
        turned(m, "tyre", (x, y, .06), (.12, .03, .12), 0)
    tube(m, "luggage", (-.55, -.26, 1.0), (-.55, .26, 1.0), .017, .017, 7)
    turned(m, "blanket", (.02, 0, .86), (.74, .44, .34), .1, .1, .05)
    turned(m, "bag", (.2, .05, 1.08), (.36, .32, .28), .7, .3, .3)
    turned(m, "card", (-.2, 0, 1.06), (.34, .3, .26), .3, .1, .1)
    return m


def card(mat):
    """An upright card that always turns to the viewer (its material does that): 1 m wide and high."""
    m = Mesh()
    sheet(m, mat, (-.5, 0, 0), (.5, 0, 0), (.5, 0, 1), (-.5, 0, 1), (0, 1, 0))
    return m


def pane(mat):
    m = Mesh()
    sheet(m, mat, (-.5, 0, -.5), (.5, 0, -.5), (.5, 0, .5), (-.5, 0, .5), (0, 1, 0))
    return m


def heli():
    """A police helicopter seen from below: cabin, boom, tail, skids and a blurred rotor. Nose towards +X."""
    m, n = Mesh(), 14
    prof = [(-6.4, .10, .12, 1.95), (-5.6, .16, .2, 1.9), (-1.9, .36, .42, 1.75), (-1.2, .8, .95, 1.35), (0, 1.05, 1.15, 1.2), (1.3, .98, 1.05, 1.12), (2.3, .62, .7, .98), (2.8, .12, .16, .86)]
    for (x0, w0, h0, z0), (x1, w1, h1, z1) in zip(prof, prof[1:]):
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            mat = "heli_glass" if x0 >= 1.2 and .15 < math.sin((a + b) / 2) + .55 else "heli"
            m.poly(mat, [(x0, w0 * math.cos(a), z0 + h0 * math.sin(a)), (x0, w0 * math.cos(b), z0 + h0 * math.sin(b)), (x1, w1 * math.cos(b), z1 + h1 * math.sin(b)), (x1, w1 * math.cos(a), z1 + h1 * math.sin(a))], (0, math.cos((a + b) / 2), math.sin((a + b) / 2)))
    turned(m, "heli", (-6.3, 0, 2.5), (.7, .06, 1.3), 0, 0, -.4)
    turned(m, "heli", (-5.7, 0, 1.95), (.5, 2.0, .05), 0)
    for s in (-1, 1):
        tube(m, "dark", (-1.6, s * 1.1, -.25), (2.0, s * 1.1, -.25), .05, .05, 6)
        for x in (-.8, 1.1):
            tube(m, "dark", (x, s * 1.1, -.25), (x, s * .7, .4), .04, .04, 5)
    tube(m, "dark", (0, 0, 2.2), (0, 0, 2.75), .09, .09, 7)
    return m


def rotor():
    m = Mesh()
    for k in range(4):
        turned(m, "dark", (0, 0, 0), (10.6, .28, .03), k * math.pi / 4)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    kit = dict(ply=ply(), note=note(), spray=spray(), smash=smash(), soot=soot(), shards_a=shards(1), shards_b=shards(2), tent=tent(), tarp=tarp(), barrel=barrel(), tyres=tyres(), barricade_a=barricade(1), barricade_b=barricade(5),
               sawhorse=sawhorse(), jersey=jersey(), suitcase=suitcase(), cart=cart(), heli=heli(), rotor=rotor(), fx_fire=card("fire"), fx_smoke=card("smoke"), fx_candle=pane("candle"), fx_blaze=pane("blaze"))
    info = {}
    for k, m in kit.items():
        m.save(os.path.join(OUT, "SM_Fall_%s.obj" % k))
        info[k] = dict(tris=m.count, slots=sorted(m.faces))
    json.dump(info, open(os.path.join(OUT, "collapse.json"), "w"), indent=1)
    print(len(kit), "pieces |", ", ".join("%s %d" % (k, v["tris"]) for k, v in info.items()))
    print("materials:", sorted({s for v in info.values() for s in v["slots"]}))


main()
