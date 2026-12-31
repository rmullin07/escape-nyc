"""Generate the pieces that make a street look used: shop boards, awnings, sheds, tanks, street furniture, litter.

    python -I make_dress.py       -> SourceAssets/Dress/SM_Dress_*.obj + dress.json

Same axes as make_kit.py: X along the wall, +Y out of it, Z up. dress.py decides where they stand.
Faces made with sheet() carry 0..1 texture coordinates for the drawn signs, posters and graffiti.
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

OUT = os.path.join(HERE, "..", "..", "SourceAssets", "Dress")


def sheet(m, mat, a, b, c, d, n):
    """Four corners as seen from the front: bottom left, bottom right, top right, top left."""
    m.faces.setdefault(mat, []).append(([(p[0], -p[1], p[2]) for p in (a, b, c, d)], [(0, 0), (1, 0), (1, 1), (0, 1)], (n[0], -n[1], n[2])))
    m.count += 2


def ring(m, mat, r, z0, z1, n=20, x=0.0, y=0.0, r1=None, cap=True):
    r1 = r if r1 is None else r1
    q = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
    for i in range(n):
        a, b = q[i], q[(i + 1) % n]
        c = (a[0] + b[0], a[1] + b[1], (r - r1) / max(z1 - z0, .01) * 2)
        m.poly(mat, [(x + a[0] * r, y + a[1] * r, z0), (x + b[0] * r, y + b[1] * r, z0), (x + b[0] * r1, y + b[1] * r1, z1), (x + a[0] * r1, y + a[1] * r1, z1)], c)
    if cap and r1 > .001:
        m.poly(mat, [(x + a * r1, y + b * r1, z1) for a, b in q], UP)


def hoop(m, mat, r, t, y=0.0, x=0.0, z=0.0, n=20):
    """Thin ring standing in the XZ plane."""
    p = [(x + r * math.cos(2 * math.pi * i / n), y, z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for i in range(n):
        tube(m, mat, p[i], p[(i + 1) % n], t, t, 5)


def board():
    """Shop board, 1 m wide and stretched to the shop: the drawn sign in front, a painted box behind."""
    m = Mesh()
    box(m, "sign", -.5, .5, 0, .15, 0, .74)
    sheet(m, "signs", (-.5, .156, .01), (.5, .156, .01), (.5, .156, .73), (-.5, .156, .73), (0, 1, 0))
    return m


def awning(kind):
    """2.2 m bay. The cloth is one colour or striped, chosen per shop."""
    m, w, hi, lo, d = Mesh(), 1.1, 3.12, 2.42, 1.15
    if kind == "slope":
        out = (0, hi - lo, d)
        m.poly("awning", [(-w, .04, hi), (w, .04, hi), (w, d, lo), (-w, d, lo)], out)
        m.poly("awning", [(-w, .04, hi - .015), (w, .04, hi - .015), (w, d, lo - .015), (-w, d, lo - .015)], tuple(-v for v in out))
        n = 9
        for i in range(n):                           # scalloped front edge
            a, b = -w + 2 * w * i / n, -w + 2 * w * (i + 1) / n
            for s in (1, -1):
                m.poly("awning", [(a, d + .002 * s, lo), (b, d + .002 * s, lo), (b, d + .002 * s, lo - .16), ((a * .7 + b * .3), d + .002 * s, lo - .21), ((a * .3 + b * .7), d + .002 * s, lo - .21), (a, d + .002 * s, lo - .16)], (0, s, 0))
        for x in (-w + .02, w - .02):
            tube(m, "iron", (x, .02, lo + .02), (x, d, lo), .012, .012, 6)
    else:                                            # quarter-round barrel
        n, r = 7, .72
        p = [(.04 + 1.0 * math.sin(math.pi / 2 * i / n), hi - r + r * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
        for (y0, z0), (y1, z1) in zip(p, p[1:]):
            o = (0, z0 - z1 + .001, y1 - y0)
            m.poly("awning", [(-w, y0, z0), (w, y0, z0), (w, y1, z1), (-w, y1, z1)], o)
            m.poly("awning", [(-w, y0, z0 - .01), (w, y0, z0 - .01), (w, y1, z1 - .01), (-w, y1, z1 - .01)], tuple(-v for v in o))
        for s in (1, -1):
            m.poly("awning", [(-w, 1.04 + .002 * s, hi - r), (w, 1.04 + .002 * s, hi - r), (w, 1.04 + .002 * s, hi - r - .2), (-w, 1.04 + .002 * s, hi - r - .2)], (0, s, 0))
    return m


def awning_end():
    """Closes the side of a sloped awning."""
    m = Mesh()
    for s in (1, -1):
        m.poly("awning", [(0, .04, 3.12), (0, 1.15, 2.42), (0, .04, 2.42)], (s, 0, 0))
    return m


def blade():
    """Sign that hangs out over the pavement, readable from both sides."""
    m = Mesh()
    tube(m, "iron", (0, 0, .62), (0, 1.3, .62), .02, .02, 6)
    tube(m, "iron", (0, 0, 1.0), (0, .8, .62), .01, .01, 5)
    box(m, "sign", -.045, .045, .12, 1.26, .0, .56)
    sheet(m, "blades", (.05, 1.25, .01), (.05, .13, .01), (.05, .13, .55), (.05, 1.25, .55), (1, 0, 0))
    sheet(m, "blades", (-.05, .13, .01), (-.05, 1.25, .01), (-.05, 1.25, .55), (-.05, .13, .55), (-1, 0, 0))
    return m


def paper():
    m = Mesh()
    sheet(m, "paper", (-.25, 0, 0), (.25, 0, 0), (.25, 0, 1), (-.25, 0, 1), (0, 1, 0))
    return m


def tag():
    m = Mesh()
    sheet(m, "tags", (-1, 0, 0), (1, 0, 0), (1, 0, 1), (-1, 0, 1), (0, 1, 0))
    return m


def neon():
    """OPEN in glass tube, 0.6 m wide, with a border."""
    m, r = Mesh(), .009
    L = {"O": [[(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]], "P": [[(0, 0), (0, 1), (1, 1), (1, .45), (0, .45)]],
         "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.8, .5)]], "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]]}
    for i, c in enumerate("OPEN"):
        for l in L[c]:
            p = [(-.24 + .13 * i + u * .085, .02, .07 + v * .15) for u, v in l]
            for a, b in zip(p, p[1:]):
                tube(m, "neon_red", a, b, r, r, 6)
    e = [(-.31, .02, .0), (.31, .02, .0), (.31, .02, .29), (-.31, .02, .29)]
    for a, b in zip(e, e[1:] + e[:1]):
        tube(m, "neon_blue", a, b, r, r, 6)
    box(m, "metal", -.33, .33, -.012, 0, -.02, .31)
    return m


def shed():
    """One bay of a sidewalk shed: steel posts, plank deck, green parapet. 2.4 m along, 2.7 m deep."""
    m, w, d, h = Mesh(), 1.2, 2.75, 2.75
    for y in (.25, d):
        tube(m, "galv", (-w, y, 0), (-w, y, h), .045, .045, 8)
        box(m, "galv", -w - .12, -w + .12, y - .12, y + .12, 0, .03)
        box(m, "galv", -w, w, y - .05, y + .05, h, h + .16)
        tube(m, "galv", (-w, y, .9), (w, y, h - .15), .018, .018, 5) if y == .25 else None
    for i in range(6):
        y = .1 + (d + .1) * i / 6
        box(m, "wood", -w, w, y, y + (d + .1) / 6 - .012, h + .16, h + .21)
    tube(m, "galv", (-w, .25, h - .1), (-w, d, h - .1), .03, .03, 6)
    for s, y in ((1, d + .12), (-1, d + .1)):
        m.poly("hoarding", [(-w, y, h + .1), (w, y, h + .1), (w, y, h + 1.15), (-w, y, h + 1.15)], (0, s, 0))
    box(m, "galv", -.06, .06, d - .5, d - .2, h - .02, h + .05)
    return m


def tank():
    """Rooftop water tank on a steel frame, 7.6 m to the tip."""
    m, r = Mesh(), 1.75
    for x in (-1.25, 1.25):
        for y in (-1.25, 1.25):
            box(m, "iron", x - .08, x + .08, y - .08, y + .08, 0, 2.6)
    for z in (1.0, 2.55):
        for s in (-1.25, 1.25):
            box(m, "iron", -1.4, 1.4, s - .06, s + .06, z, z + .16)
            box(m, "iron", s - .06, s + .06, -1.4, 1.4, z, z + .16)
    for s in (-1.25, 1.25):
        tube(m, "iron", (-1.25, s, .1), (1.25, s, 2.5), .025, .025, 5)
        tube(m, "iron", (s, 1.25, .1), (s, -1.25, 2.5), .025, .025, 5)
    n = 28
    for i in range(n):                               # single planks, so the round side catches light unevenly
        a, b = 2 * math.pi * (i + .03) / n, 2 * math.pi * (i + .97) / n
        m.poly("wood", [(r * math.cos(a), r * math.sin(a), 2.7), (r * math.cos(b), r * math.sin(b), 2.7), (r * math.cos(b), r * math.sin(b), 6.3), (r * math.cos(a), r * math.sin(a), 6.3)], (math.cos((a + b) / 2), math.sin((a + b) / 2), 0))
    ring(m, "metal", r - .02, 2.7, 6.3, 28, cap=False)
    for z in (2.9, 3.3, 3.8, 4.4, 5.1, 5.9):
        ring(m, "iron", r + .02, z, z + .035, 28)
    ring(m, "roof", r + .18, 6.3, 7.6, 20, r1=.02)
    tube(m, "iron", (0, 0, 0), (0, 0, 2.7), .1, .1, 8)
    return m


def bulkhead():
    """Stair head on a roof."""
    m = Mesh()
    box(m, "wall", -1.4, 1.4, -1.9, 1.9, 0, 2.6)
    box(m, "stone", -1.5, 1.5, -2, 2, 2.6, 2.72)
    box(m, "door", -.45, .45, 1.9, 1.93, .05, 2.1)
    return m


def chimney():
    m = Mesh()
    box(m, "wall", -.45, .45, -.3, .3, 0, 1.7)
    box(m, "stone", -.52, .52, -.37, .37, 1.7, 1.8)
    for x in (-.2, .2):
        ring(m, "iron", .11, 1.8, 2.15, 10, x)
    return m


def roof_ac():
    m = Mesh()
    box(m, "galv", -.9, .9, -.7, .7, .15, 1.25)
    for x in (-.8, .8):
        box(m, "iron", x - .05, x + .05, -.7, .7, 0, .15)
    ring(m, "metal", .45, 1.25, 1.33, 16)
    for i in range(9):
        box(m, "metal", -.8, .8, .7, .715, .3 + i * .1, .35 + i * .1)
    return m


def vent():
    m = Mesh()
    ring(m, "galv", .1, 0, .9, 10)
    ring(m, "galv", .2, .95, 1.15, 12, r1=.03)
    return m


def drainpipe():
    """1 m of rainwater pipe, stretched up the wall."""
    m = Mesh()
    tube(m, "iron", (0, .08, 0), (0, .08, 1), .05, .05, 8)
    return m


def standpipe():
    m = Mesh()
    tube(m, "standpipe", (0, 0, .75), (0, .18, .75), .05, .05, 8)
    for x in (-.1, .1):
        tube(m, "standpipe", (0, .15, .75), (x, .3, .72), .045, .055, 8)
        tube(m, "standpipe", (x, .3, .72), (x * 1.15, .35, .71), .065, .065, 10)
    return m


def hatch():
    """Steel cellar doors in the pavement, against the wall."""
    m = Mesh()
    for a, b in ((-.75, -.01), (.01, .75)):
        box(m, "steelplate", a, b, .08, 1.45, 0, .03)
        box(m, "iron", (a + b) / 2 - .06, (a + b) / 2 + .06, 1.2, 1.23, .03, .05)
    for x in (-.8, .77):
        box(m, "steelplate", x, x + .03, .05, 1.48, -.02, .035)
    return m


def rack(bike):
    """Hoop bike stand; with a bicycle locked to it."""
    m = Mesh()
    p = [(.38 * math.cos(math.pi * i / 10), 0, .5 + .36 * math.sin(math.pi * i / 10)) for i in range(11)]
    for a, b in zip([(.38, 0, 0)] + p, p + [(-.38, 0, 0)]):
        tube(m, "iron", a, b, .024, .024, 8)
    if bike:
        y = .16
        for x in (-.52, .52):
            hoop(m, "tyre", .33, .017, y, x, .34, 24)
            for i in range(9):
                t = math.pi * i / 9
                tube(m, "galv", (x - .32 * math.cos(t), y, .34 - .32 * math.sin(t)), (x + .32 * math.cos(t), y, .34 + .32 * math.sin(t)), .0015, .0015, 3)
        A, B, C, D, E = (-.52, y, .34), (-.08, y, .30), (-.2, y, .82), (.38, y, .84), (.52, y, .34)
        for a, b, t in ((A, B, .011), (A, C, .009), (B, C, .015), (B, D, .017), (C, D, .015), (D, E, .013)):
            tube(m, "bikepaint", a, b, t, t, 7)
        tube(m, "iron", C, (-.23, y, .95), .012, .012, 6)
        box(m, "tyre", -.36, -.1, y - .06, y + .06, .95, .99)
        tube(m, "iron", D, (.36, y, .98), .012, .012, 6)
        tube(m, "iron", (.38, y - .28, 1.0), (.38, y + .28, 1.0), .011, .011, 6)
        hoop(m, "metal", .09, .006, y + .03, -.08, .30, 14)
        tube(m, "metal", (-.08, y - .1, .16), (-.08, y + .1, .44), .008, .008, 5)
    return m


def basket():
    """Green wire litter basket, full."""
    m, n = Mesh(), 20
    for i in range(n):
        a = 2 * math.pi * i / n
        tube(m, "newsbox", (.25 * math.cos(a), .25 * math.sin(a), .02), (.31 * math.cos(a), .31 * math.sin(a), .85), .008, .008, 4)
    for r, z in ((.25, .03), (.275, .4), (.31, .85)):
        ring(m, "newsbox", r + .008, z, z + .03, n, cap=False)
    ring(m, "bag", .23, .05, .8, 14, r1=.28)
    ring(m, "bag", .28, .8, .9, 14, r1=.12)
    return m


def newsbox():
    m = Mesh()
    box(m, "iron", -.17, .17, -.17, .17, 0, .28)
    box(m, "newsbox", -.24, .24, -.21, .21, .28, 1.0)
    m.poly("newsbox", [(-.24, -.21, 1.18), (.24, -.21, 1.18), (.24, .21, 1.0), (-.24, .21, 1.0)], (0, .3, 1))
    m.poly("newsbox", [(-.24, -.21, 1.0), (.24, -.21, 1.0), (.24, -.21, 1.18), (-.24, -.21, 1.18)], (0, -1, 0))
    for s in (-.24, .24):
        m.poly("newsbox", [(s, -.21, 1.0), (s, .21, 1.0), (s, -.21, 1.18)], (s, 0, 0))
    sheet(m, "paper", (-.17, .214, .5), (.17, .214, .5), (.17, .214, .92), (-.17, .214, .92), (0, 1, 0))
    return m


def mailbox():
    """Plain blue street letter box, no markings."""
    m, n = Mesh(), 10
    for x in (-.22, .22):
        for y in (-.18, .18):
            box(m, "mailblue", x - .03, x + .03, y - .03, y + .03, 0, .2)
    box(m, "mailblue", -.27, .27, -.25, .25, .2, .95)
    p = [(.25 * math.cos(math.pi * i / n), .95 + .3 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for (y0, z0), (y1, z1) in zip(p, p[1:]):
        m.poly("mailblue", [(-.27, y0, z0), (.27, y0, z0), (.27, y1, z1), (-.27, y1, z1)], (0, y0 + y1, z0 + z1 - 1.9 + .01))
    for s in (-.27, .27):
        m.poly("mailblue", [(s, y, z) for y, z in p], (s, 0, 0))
    box(m, "metal", -.2, .2, .235, .262, .98, 1.02)
    return m


def cover(kind):
    """Iron lids that sit a hair above the road."""
    m = Mesh()
    if kind == "manhole":
        ring(m, "castiron", .36, -.02, .006, 28)
        ring(m, "castiron", .30, .0, .010, 24)
        for i in range(-3, 4):
            w = math.sqrt(.27 ** 2 - (i * .075) ** 2)
            box(m, "castiron", -w, w, i * .075 - .014, i * .075 + .014, .009, .016)
    elif kind == "drain":
        box(m, "castiron", -.6, .6, -.22, .22, -.02, .004)
        for i in range(12):
            box(m, "castiron", -.56 + i * .098, -.52 + i * .098, -.2, .2, .003, .014)
    else:                                            # small gas or water valve lid
        ring(m, "castiron", .12, -.01, .007, 16)
    return m


def pit():
    """Bare earth round a street tree, edged with stone setts."""
    m, h, rnd = Mesh(), .75, random.Random(3)
    q = 5
    for i in range(q):
        for j in range(q):
            z = lambda a, b: .015 + .045 * math.sin(math.pi * a / q) * math.sin(math.pi * b / q)
            c = [(-h + 2 * h * u / q, -h + 2 * h * v / q, z(u, v)) for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            m.poly("soil", c[:3], UP)
            m.poly("soil", [c[0], c[2], c[3]], UP)
    for s in range(4):
        for i in range(8):
            a = -h - .05 + (2 * h + .1) * (i + .03) / 8
            b, d, t = a + (2 * h + .1) / 8 * .93, h + rnd.uniform(-.01, .02), rnd.uniform(.015, .05)
            r = {0: (a, b, d, d + .12), 1: (a, b, -d - .12, -d), 2: (d, d + .12, a, b), 3: (-d - .12, -d, a, b)}[s]
            box(m, "stone", *r, -.05, t)
    return m


def litter(seed):
    """Paper, cups, flattened boxes and leaves within a metre or so."""
    m, rnd = Mesh(), random.Random(seed)
    for i in range(16):
        r, t = 1.3 * math.sqrt(rnd.random()), rnd.uniform(0, 6.28)
        x, y, s, u = r * math.cos(t), r * math.sin(t), rnd.uniform(.025, .11), rnd.uniform(0, 3.14)
        c, k = (math.cos(u) * s, math.sin(u) * s), rnd.uniform(.5, .9)
        z = [rnd.uniform(.003, .022) for _ in range(4)]
        p = [(x + c[0], y + c[1], z[0]), (x - c[1] * k, y + c[0] * k, z[1]), (x - c[0], y - c[1], z[2]), (x + c[1] * k, y - c[0] * k, z[3])]
        mat = rnd.choice(("scrap", "scrap", "card", "leaf"))
        m.poly(mat, p[:3], UP)
        m.poly(mat, [p[0], p[2], p[3]], UP)
    for i in range(2):                               # paper cup on its side
        x, y, t = rnd.uniform(-.8, .8), rnd.uniform(-.8, .8), rnd.uniform(0, 6.28)
        tube(m, "scrap", (x, y, .036), (x + .1 * math.cos(t), y + .1 * math.sin(t), .042), .028, .04, 9)
    return m


def post(kind):
    """Sign post: parking rules facing the road, or two street names at a corner."""
    m = Mesh()
    top = 3.3 if kind == "names" else 2.9
    tube(m, "galv", (0, 0, 0), (0, 0, top), .03, .03, 8)
    if kind == "names":
        for z, k, ax in ((2.85, "names_a", 0), (3.1, "names_b", 1)):
            for s in (1, -1):
                p = lambda u, h: (-u * s, -.018 * s, z + h) if ax == 0 else (.018 * s, -u * s, z + h)
                sheet(m, k, p(-.46, 0), p(.46, 0), p(.46, .2), p(-.46, .2), (0, -s, 0) if ax == 0 else (s, 0, 0))
    else:
        for z, h in ((2.35, .45), (1.88, .42)):
            for s in (1, -1):
                sheet(m, "plates" if s > 0 else "galv", (-.15 * s, .036 if s > 0 else .032, z), (.15 * s, .036 if s > 0 else .032, z), (.15 * s, .036 if s > 0 else .032, z + h), (-.15 * s, .036 if s > 0 else .032, z + h), (0, s, 0))
    return m


def cafe_table():
    """Small round bistro table on one leg, a cup and a plate on it."""
    m = Mesh()
    ring(m, "iron", .21, 0, .022, 20)
    ring(m, "iron", .09, .022, .06, 14, r1=.03)
    ring(m, "iron", .026, .06, .70, 12, cap=False)
    n, z = 24, .70
    q = [(.32 * math.cos(2 * math.pi * i / n), .32 * math.sin(2 * math.pi * i / n)) for i in range(n)]
    m.poly("iron", [(a, b, z) for a, b in reversed(q)], (0, 0, -1))
    ring(m, "wood", .32, z, z + .026, n)
    ring(m, "galv", .323, z + .003, z + .021, n, cap=False)
    ring(m, "scrap", .033, z + .026, z + .108, 14, x=.13, y=.1, r1=.041)
    ring(m, "scrap", .085, z + .026, z + .037, 18, x=-.13, y=-.07, r1=.105)
    return m


def cafe_chair():
    """Folding cafe chair: iron frame, wooden slats. Whoever sits on it looks towards +Y."""
    m, w, h = Mesh(), .2, .45
    for s in (-1, 1):
        x = s * w
        tube(m, "iron", (x, .19, 0), (x, -.19, h - .01), .011, .011, 6)
        tube(m, "iron", (x, -.23, 0), (x, .17, h - .01), .011, .011, 6)
        tube(m, "iron", (x, -.19, h - .01), (x, -.27, .86), .011, .011, 6)
    for y, z in ((.19, .012), (-.23, .012), (-.262, .84)):
        tube(m, "iron", (-w, y, z), (w, y, z), .009, .009, 6)
    for i in range(6):
        y = -.17 + i * .068
        box(m, "wood", -w - .01, w + .01, y - .027, y + .027, h, h + .016)
    for z in (.62, .71, .80):
        y = -.19 - (z - h) * .195
        box(m, "wood", -w, w, y - .008, y + .008, z - .032, z + .032)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    kit = dict(shop_board=board(), awning_slope=awning("slope"), awning_round=awning("round"), awning_end=awning_end(), shop_blade=blade(), paper=paper(), tag=tag(), neon_open=neon(),
               shed=shed(), roof_tank=tank(), roof_bulkhead=bulkhead(), roof_chimney=chimney(), roof_ac=roof_ac(), roof_vent=vent(), drainpipe=drainpipe(), standpipe=standpipe(), hatch=hatch(),
               bike_rack=rack(False), bike=rack(True), basket=basket(), newsbox=newsbox(), mailbox=mailbox(), manhole=cover("manhole"), drain=cover("drain"), valve=cover("valve"),
               tree_pit=pit(), litter_a=litter(1), litter_b=litter(2), litter_c=litter(3), post_rules=post("rules"), post_names=post("names"), cafe_table=cafe_table(), cafe_chair=cafe_chair())
    info = {}
    for k, m in kit.items():
        m.save(os.path.join(OUT, "SM_Dress_%s.obj" % k))
        info[k] = dict(tris=m.count, slots=sorted(m.faces))
    json.dump(info, open(os.path.join(OUT, "dress.json"), "w"), indent=1)
    print(len(kit), "pieces |", ", ".join("%s %d" % (k, v["tris"]) for k, v in info.items()))
    print("materials:", sorted({s for v in info.values() for s in v["slots"]}))


main()
