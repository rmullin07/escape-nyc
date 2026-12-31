"""Hand-shaped landmarks at their true place, size and height.

    python -I make_landmarks.py [name ...]        names: see ALL

Footprints and ground levels come from SourceData/towers.json (fetch_towers.py), setbacks and heights from published dimensions. Metres,
X east, Y south, Z up from the ground at the door, middle of the footprint at 0. Writes SourceAssets/Landmarks/<name>.obj and landmarks.json.
Texture coordinates are metres along the wall and up it, so the glass material can draw floors and mullions and light single rooms.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meshlib import Mesh, UP, unit

ROOT = os.path.join(HERE, "..", "..")
T = {e["name"]: e for e in json.load(open(os.path.join(ROOT, "SourceData", "towers.json"))) if "name" in e}
DOWN = (0.0, 0.0, -1.0)
ALL = ("empire_state", "one_wtc", "chrysler", "flatiron", "woolworth", "rock_30", "metlife", "one_vanderbilt", "park_432", "central_park_tower", "hudson_30", "hudson_10")


def rect(x0, x1, y0, y1, notch=0.0, deep=None):
    """A box seen from above; notch cuts its corners back in one step."""
    if not notch:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    n, d = notch, deep or notch
    return [(x0 + n, y0), (x1 - n, y0), (x1 - n, y0 + d), (x1, y0 + d), (x1, y1 - d), (x1 - n, y1 - d), (x1 - n, y1), (x0 + n, y1), (x0 + n, y1 - d), (x0, y1 - d), (x0, y0 + d), (x0 + n, y0 + d)]


def area(r):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2


def cap(m, mat, r, z, n=UP):
    """Close any simple outline by cutting ears."""
    r = list(r) if area(r) > 0 else list(r)[::-1]
    side = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(r) > 3:
        for i in range(len(r)):
            a, b, c = r[i - 1], r[i], r[(i + 1) % len(r)]
            if side(a, b, c) > 1e-9 and not any(p not in (a, b, c) and side(a, b, p) >= 0 and side(b, c, p) >= 0 and side(c, a, p) >= 0 for p in r):
                m.poly(mat, [(*q, z) for q in (a, b, c)], n)
                r.pop(i)
                break
        else:
            r.pop(min(range(len(r)), key=lambda i: abs(side(r[i - 1], r[i], r[(i + 1) % len(r)]))))
    m.poly(mat, [(*q, z) for q in r], n)


class Run:
    """A stretch of wall between two sharp corners, straight or curved, measured along its length."""
    def __init__(self, pts):
        self.p, self.c = pts, [0.0]
        for a, b in zip(pts, pts[1:]):
            self.c.append(self.c[-1] + math.dist(a, b))
        self.w = self.c[-1]

    def at(self, s, d=0.0):
        s = min(max(s, 0), self.w)
        i = min(len(self.p) - 2, max(0, next((k for k, v in enumerate(self.c) if v > s), len(self.c)) - 1))
        a, b = self.p[i], self.p[i + 1]
        w = self.c[i + 1] - self.c[i]
        f = (s - self.c[i]) / w
        n = ((b[1] - a[1]) / w, -(b[0] - a[0]) / w)
        if len(self.p) > 2:                          # smooth normals round a curve
            e = lambda k: (lambda p, q: ((q[1] - p[1]) / (math.dist(p, q) or 1), -(q[0] - p[0]) / (math.dist(p, q) or 1)))(self.p[max(0, k - 1)], self.p[min(len(self.p) - 1, k + 1)])
            u, v = e(i), e(i + 1)
            n = (u[0] * (1 - f) + v[0] * f, u[1] * (1 - f) + v[1] * f)
            l = math.hypot(*n) or 1
            n = (n[0] / l, n[1] / l)
        return (a[0] + (b[0] - a[0]) * f + n[0] * d, a[1] + (b[1] - a[1]) * f + n[1] * d)

    def quad(self, m, mat, s0, s1, z0, z1, d=0.0, d1=None):
        """A piece of wall; d1 lets its upper edge lean out or in."""
        cuts = [s0] + [c for c in self.c if s0 + .02 < c < s1 - .02] + [s1] if len(self.p) > 2 else [s0, s1]
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 1e-4 or z1 - z0 < 1e-4:
                continue
            p, q = self.at(a, d), self.at(b, d)
            u, v = (p, q) if d1 is None else (self.at(a, d1), self.at(b, d1))
            t = (q[0] - p[0], q[1] - p[1])
            m.poly(mat, [(*p, z0), (*q, z0), (*v, z1), (*u, z1)], (t[1], -t[0], 0.0))
            lean = m.faces[mat][-1]
            k = [(a, z0), (b, z0), (b, z1), (a, z1)]
            want = [(p[0], -p[1]), (q[0], -q[1]), (v[0], -v[1]), (u[0], -u[1])]
            m.faces[mat][-1] = (lean[0], [k[min(range(4), key=lambda j: abs(want[j][0] - x) + abs(want[j][1] - y) + abs(k[j][1] - z))] for x, y, z in lean[0]], lean[2])

    def cheek(self, m, mat, s, z0, z1, d0, d1, way):
        p, q, a = self.at(s, d0), self.at(s, d1), self.at(s + .05 * way)
        b = self.at(s)
        m.poly(mat, [(*p, z0), (*q, z0), (*q, z1), (*p, z1)], unit((a[0] - b[0] or 1e-9, a[1] - b[1], 0.0)))

    def shelf(self, m, mat, s0, s1, z, d0, d1, n=UP):
        cuts = [s0] + [c for c in self.c if s0 + .02 < c < s1 - .02] + [s1] if len(self.p) > 2 else [s0, s1]
        for a, b in zip(cuts, cuts[1:]):
            m.poly(mat, [(*self.at(a, d0), z), (*self.at(b, d0), z), (*self.at(b, d1), z), (*self.at(a, d1), z)], n)

    def block(self, m, mat, s0, s1, z0, z1, d0, d1):
        self.quad(m, mat, s0, s1, z0, z1, d1)
        self.shelf(m, mat, s0, s1, z1, d0, d1)
        self.shelf(m, mat, s0, s1, z0, d0, d1, DOWN)
        if s0 > .01 or len(self.p) == 2:
            self.cheek(m, mat, s0, z0, z1, d0, d1, -1)
        if s1 < self.w - .01 or len(self.p) == 2:
            self.cheek(m, mat, s1, z0, z1, d0, d1, 1)


def runs(ring, sharp=28):
    """Outline to walls. The walls run so that outside is on their right-hand side as Run.at expects."""
    r = list(ring) if area(ring) > 0 else list(ring)[::-1]
    n = len(r)
    turn = lambda i: abs((math.degrees(math.atan2(r[(i + 1) % n][1] - r[i][1], r[(i + 1) % n][0] - r[i][0]) - math.atan2(r[i][1] - r[i - 1][1], r[i][0] - r[i - 1][0])) + 180) % 360 - 180)
    k = [i for i in range(n) if turn(i) > sharp] or [0]
    return [Run([r[(a + j) % n] for j in range(((b - a) % n or n) + 1)]) for a, b in zip(k, k[1:] + k[:1])]


def front(m, run, z0, z1, floor, bay, win, wall, glass, band, high=.62, deep=.35, sunk=.12, edge=1.2, rib=None, pair=0.0, sill=None):
    """Piers from bottom to top with the windows and the panels between them set back. rib: thin metal lines beside the glass."""
    n = max(1, round((run.w - 2 * edge) / bay))
    if run.w < 2.2 or run.w - 2 * edge < win:
        run.quad(m, wall, 0, run.w, z0, z1)
        return
    b, rows = (run.w - 2 * edge) / n, max(1, round((z1 - z0) / floor))
    h, last = (z1 - z0) / rows, 0.0
    for i in range(n):
        s0 = edge + b * i + (b - win) / 2
        for a, c in ([(s0, s0 + (win - pair) / 2), (s0 + (win + pair) / 2, s0 + win)] if pair else [(s0, s0 + win)]):
            run.quad(m, wall, last, a, z0, z1)
            last = c
            run.cheek(m, wall, a, z0, z1, -deep, 0, 1)
            run.cheek(m, wall, c, z0, z1, -deep, 0, -1)
            if rib:
                run.block(m, rib, a, a + .09, z0, z1, -deep, .03)
                run.block(m, rib, c - .09, c, z0, z1, -deep, .03)
            for r in range(rows):
                y = z0 + h * r
                w0, w1 = y + h * (1 - high) * .55, y + h * (1 - high) * .55 + h * high
                run.quad(m, band, a, c, y, w0, -sunk)
                run.shelf(m, sill or band, a, c, w0, -deep, -sunk + (.06 if sill else 0))
                run.quad(m, glass, a, c, w0, w1, -deep)
                run.shelf(m, band, a, c, w1, -deep, -sunk, DOWN)
                run.quad(m, band, a, c, w1, y + h, -sunk)
    run.quad(m, wall, last, run.w, z0, z1)


def tier(m, ring, z0, z1, roof="lm_roof", lip=1.1, wall="lm_limestone", **k):
    """One block of the building with its roof and a low wall round it."""
    for r in runs(ring):
        front(m, r, z0, z1, wall=wall, **k)
        r.quad(m, wall, 0, r.w, z1, z1 + lip)
        r.shelf(m, wall, 0, r.w, z1 + lip, -.45, 0)
    cap(m, roof, ring, z1 + .02)
    inner = shrink(ring, .45)
    for r in runs(inner):                            # the inside of the low wall
        for a, b in zip(r.p, r.p[1:]):
            w = math.dist(a, b)
            m.poly(wall, [(*a, z1), (*b, z1), (*b, z1 + lip), (*a, z1 + lip)], (-(b[1] - a[1]) / w, (b[0] - a[0]) / w, 0.0))


def shrink(ring, d):
    r = list(ring) if area(ring) > 0 else list(ring)[::-1]
    out = []
    for i in range(len(r)):
        a, b, c = r[i - 1], r[i], r[(i + 1) % len(r)]
        u, v = unit((b[0] - a[0], b[1] - a[1], 0.0)), unit((c[0] - b[0], c[1] - b[1], 0.0))
        n = (-u[1] - v[1], u[0] + v[0])
        k = 1 + u[0] * v[0] + u[1] * v[1]
        out.append((b[0] + n[0] * d / max(k, .3), b[1] + n[1] * d / max(k, .3)))
    return out


def turned(m, mat, rings, sides, start=0.0, x=0.0, y=0.0):
    """A body of rings (radius, height), with many or few sides."""
    p = lambda r, z, i: (x + r * math.cos(start + 2 * math.pi * i / sides), y + r * math.sin(start + 2 * math.pi * i / sides), z)
    for (r0, z0), (r1, z1) in zip(rings, rings[1:]):
        for i in range(sides):
            c = start + 2 * math.pi * (i + .5) / sides
            q = [p(r0, z0, i), p(r0, z0, i + 1), p(r1, z1, i + 1), p(r1, z1, i)]
            q = [v for k, v in enumerate(q) if v not in q[:k]]
            if len(q) > 2:
                m.poly(mat, q, unit((math.cos(c) * (z1 - z0 or .001), math.sin(c) * (z1 - z0 or .001), r0 - r1)) if (z1 != z0 or r0 != r1) else UP)


def shops(m, ring, h, wall="lm_limestone", skip=0.0, bay=6.4, trim="lm_bronze"):
    """Street level: tall shop windows in bronze between stone piers on a granite foot, a sign band and a ledge."""
    for r in runs(ring):
        n = max(1, round(r.w / bay))
        b = r.w / n
        if r.w < 4:
            r.quad(m, wall, 0, r.w, 0, h)
            continue
        for i in range(n):
            a, c = b * i + .85, b * (i + 1) - .85
            r.quad(m, wall, b * i, a, .9, h)
            r.quad(m, wall, c, b * (i + 1), .9, h)
            r.block(m, "lm_granite", b * i, a, 0, .9, 0, .07)
            r.block(m, "lm_granite", c, b * (i + 1), 0, .9, 0, .07)
            r.cheek(m, wall, a, 0, h, -.6, 0, 1)
            r.cheek(m, wall, c, 0, h, -.6, 0, -1)
            r.quad(m, "lm_granite", a, c, 0, .45, -.45)
            r.shelf(m, "lm_granite", a, c, .45, -.6, -.45)
            r.quad(m, "lm_shop", a, c, .45, h - 1.5, -.6)
            r.block(m, trim, a, c, h - 1.55, h - 1.35, -.6, -.3)
            r.quad(m, "lm_dark", a, c, h - 1.35, h - .5, -.42)
            r.quad(m, wall, a, c, h - .5, h, 0)
            r.shelf(m, wall, a, c, h - .5, -.6, 0, DOWN)
            for q in range(4):
                s = a + (c - a) * q / 3
                r.block(m, trim, max(a, s - .05), min(c, s + .05), .45, h - 1.5, -.6, -.48)
            r.block(m, trim, a, c, 3.05, 3.15, -.6, -.5)
        r.block(m, wall, 0, r.w, h, h + .35, 0, .28)


def entrance(m, run, s, wide, high, wall="lm_limestone", trim="lm_chrome"):
    """A monumental doorway standing a little in front of the wall."""
    a, b = s - wide / 2, s + wide / 2
    for u in (a - 1.6, b):
        run.block(m, wall, u, u + 1.6, 0, high + 1.8, 0, .9)
        run.block(m, "lm_granite", u - .05, u + 1.65, 0, 1.0, 0, .98)
    run.block(m, wall, a, b, high, high + 1.8, 0, .9)
    run.quad(m, "lm_shop", a, b, 0, high, .12)
    for i in range(7):
        u = a + wide * i / 6
        run.block(m, trim, max(a, u - .07), min(b, u + .07), 0, high, .1, .3)
    for z in (2.6, 3.0, high * .62):
        run.block(m, trim, a, b, z, z + .12, .1, .26)
    run.block(m, trim, a - .4, b + .4, 3.6, 3.85, .1, 2.6)      # canopy
    run.quad(m, "lm_glow", a + .3, b - .3, 3.3, 3.58, .2)


def empire_state(m, e):
    """Shreve, Lamb & Harmon 1931: limestone piers with bright metal edges, 86 floors in setbacks, the mast to 381 m and the antenna to 443 m."""
    x, y = 30.3, -2.0                                # middle of the block front
    k = dict(floor=3.72, bay=5.7, win=4.1, glass="lm_window", band="lm_spandrel", pair=.75, rib="lm_chrome", deep=.32, sunk=.1)
    box = lambda a, b, n=0, d=None: rect(x - a, x + a, y - b, y + b, n, d)
    base = [(-34.0, -31.0), (94.3, -31.0), (94.3, 27.0), (-34.0, 27.0)]
    shops(m, base, 7.2)
    tier(m, base, 7.55, 24.0, **{**k, "floor": 4.1})
    tier(m, box(51, 22.8, 5.5, 3), 24.0, 78.5, **k)
    tier(m, box(43.5, 22.0, 5.5, 3), 78.5, 97.0, **k)
    tier(m, box(36.5, 21.4, 5.5, 3), 97.0, 112.0, **k)
    # the shaft: its long sides are cut back in the middle, its corners stepped
    a, b = 28.6, 20.4
    shaft = [(-a + 4.5, -b), (-9, -b), (-9, -b + 2.6), (9, -b + 2.6), (9, -b), (a - 4.5, -b), (a - 4.5, -b + 3.2), (a, -b + 3.2), (a, b - 3.2), (a - 4.5, b - 3.2), (a - 4.5, b), (9, b), (9, b - 2.6), (-9, b - 2.6), (-9, b), (-a + 4.5, b), (-a + 4.5, b - 3.2), (-a, b - 3.2), (-a, -b + 3.2), (-a + 4.5, -b + 3.2)]
    tier(m, [(x + p, y + q) for p, q in shaft], 112.0, 268.0, **k)
    tier(m, box(25.6, 17.8, 4.2, 2.8), 268.0, 301.5, **k)
    tier(m, box(22.6, 16.2, 4.2, 2.8), 301.5, 320.0, **k)
    # 86th floor: the open deck with its fence, then the mast on its stepped foot
    for r in runs(shrink(box(22.6, 16.2, 4.2, 2.8), .8)):
        for i in range(int(r.w / .5) + 1):
            r.block(m, "lm_chrome", min(i * .5, r.w - .04), min(i * .5 + .04, r.w), 321, 323.4, -.03, .03)
    tier(m, box(13.5, 11.5, 2.5), 320.0, 327.5, **{**k, "bay": 4.0, "win": 3.0, "pair": .4})
    tier(m, box(9.6, 9.0, 2.0), 327.5, 334.0, **{**k, "bay": 3.6, "win": 2.7, "pair": .3})
    turned(m, "lm_window", [(5.1, 334), (5.1, 368)], 16, math.pi / 16, x, y)
    for i in range(16):                              # bright ribs up the glass of the mast
        c = 2 * math.pi * i / 16 + math.pi / 16
        turned(m, "lm_chrome", [(.2, 334), (.2, 368)], 4, c, x + 5.15 * math.cos(c), y + 5.15 * math.sin(c))
    for z in range(338, 368, 4):
        turned(m, "lm_chrome", [(5.1, z), (5.22, z), (5.22, z + .5), (5.1, z + .5)], 16, math.pi / 16, x, y)
    for i in range(4):                               # the four wings that hold it
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][i]
        prof = [(4.6, 334), (9.2, 334), (9.2, 341), (8.0, 343.5), (8.0, 351), (6.9, 353.5), (6.9, 360), (5.9, 363), (5.6, 367), (4.6, 367)]
        w = 1.35
        for sg in (-1, 1):
            q = lambda r, z: (x + c * r - s * w * sg, y + s * r + c * w * sg, z)
            for (r0, z0), (r1, z1) in zip(prof[1:], prof[2:-1]):
                if z1 > z0:
                    m.poly("lm_chrome", [q(4.6, z0), q(r0, z0), q(r1, z1), q(4.6, z1)], (-s * sg, c * sg, 0.0))
        q = lambda r, z, sg: (x + c * r - s * w * sg, y + s * r + c * w * sg, z)
        for (r0, z0), (r1, z1) in zip(prof[1:], prof[2:]):
            m.poly("lm_chrome", [q(r0, z0, -1), q(r0, z0, 1), q(r1, z1, 1), q(r1, z1, -1)], unit((c * (z1 - z0), s * (z1 - z0), r0 - r1)))
    turned(m, "lm_chrome", [(5.3, 368), (6.0, 368), (6.0, 369.4), (5.4, 369.4)], 24, 0, x, y)
    turned(m, "lm_crownlight", [(5.0, 369.4), (5.0, 373)], 24, 0, x, y)
    turned(m, "lm_chrome", [(5.4, 373), (5.4, 373.8), (4.9, 374.6), (4.2, 376.8), (3.0, 378.9), (1.6, 380.4), (1.4, 381)], 24, 0, x, y)
    turned(m, "lm_steel", [(1.4, 381), (1.4, 392), (1.0, 392.6), (1.0, 408), (.7, 408.6), (.7, 424), (.35, 424.5), (.3, 437), (.08, 437.4), (.05, 443.2)], 12, 0, x, y)
    for z in (384, 388, 395, 400, 405, 412, 417, 421):
        turned(m, "lm_steel", [(.8, z), (1.75, z), (1.75, z + .7), (.8, z + .7)], 12, 0, x, y)
    five = max(runs(base), key=lambda r: r.p[0][0] + r.p[1][0])                   # the doorway on 5th Avenue
    entrance(m, five, five.w / 2, 9.5, 15.5)
    # floodlit bands under the setbacks: they carry the coloured light at night
    for a, b, z in ((25.6, 17.8, 269.3), (22.6, 16.2, 302.8), (13.5, 11.5, 321.3), (9.6, 9.0, 328.8)):
        for r in runs(box(a, b, 4.2 if a > 20 else 2.2, 2.8 if a > 20 else None)):
            if r.w > 1:
                r.block(m, "lm_crownlight", .2, r.w - .2, z, z + .35, .5, .7)


def one_wtc(m, e):
    """SOM 2014: a square at the 57 m base turns into a square set at 45 degrees at 417 m; the spire ends at 541.3 m."""
    s, z0, z1 = 31.1, 56.7, 417.0
    low, top = [(-s, -s), (s, -s), (s, s), (-s, s)], [(0, -s), (s, 0), (0, s), (-s, 0)]
    # podium: glass fins on a concrete wall, taller doors in the middle of each side
    for r in runs(low):
        r.quad(m, "lm_podium", 0, r.w, 9, z0, -.8)
        r.quad(m, "lm_podium", 0, r.w / 2 - 10, 0, 9, -.8)
        r.quad(m, "lm_podium", r.w / 2 + 10, r.w, 0, 9, -.8)
        r.quad(m, "lm_shop", r.w / 2 - 10, r.w / 2 + 10, 0, 9, -1.6)
        r.shelf(m, "lm_podium", r.w / 2 - 10, r.w / 2 + 10, 9, -1.6, -.8, DOWN)
        for q in (-10, 10):
            r.cheek(m, "lm_podium", r.w / 2 + q, 0, 9, -1.6, -.8, 1 if q < 0 else -1)
        for i in range(11):
            r.block(m, "lm_steel", r.w / 2 - 10 + 2 * i - (.12 if i == 10 else 0), r.w / 2 - 9.88 + 2 * i - (.12 if i == 10 else 0), 0, 9, -1.6, -1.3)
        r.block(m, "lm_steel", r.w / 2 - 11, r.w / 2 + 11, 5.2, 5.5, -1.6, 1.8)
        n = int(r.w / 1.5)
        for row in range(11):
            y0 = 9.4 + row * 4.28
            for i in range(n):                       # each fin leans its own way, which makes the base shimmer
                u, k = r.w * i / n, .22 + .2 * math.sin(i * .55 + row * .9)
                p, q = r.at(u + .08, -.55 + k), r.at(u + r.w / n - .08, -.15 - k)
                t = (q[0] - p[0], q[1] - p[1])
                m.poly("lm_fin", [(*p, y0), (*q, y0), (*q, y0 + 4.0), (*p, y0 + 4.0)], (t[1], -t[0], 0.0))
        r.block(m, "lm_steel", 0, r.w, z0 - .5, z0, -.8, 0)
    # eight tall triangles; each is cut into storeys so the joints between panes follow the lean
    def leaf(A, B, C, up):
        n = 88
        f = lambda P, Q, t: tuple(P[i] + (Q[i] - P[i]) * t for i in range(3))
        w = math.dist(A, B)
        out = unit(((A[0] + B[0]) / 2 + C[0], (A[1] + B[1]) / 2 + C[1], 0.0))
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            q = [f(A, C, t0), f(B, C, t0), f(B, C, t1), f(A, C, t1)]
            uv = [(w / 2 * t0, q[0][2]), (w - w / 2 * t0, q[1][2]), (w - w / 2 * t1, q[2][2]), (w / 2 * t1, q[3][2])]
            if i == n - 1:
                q, uv = q[:3], uv[:3]
            a, b = [q[1][j] - q[0][j] for j in range(3)], [q[2][j] - q[0][j] for j in range(3)]
            nn = unit((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))
            if nn[0] * out[0] + nn[1] * out[1] < 0:
                nn = tuple(-v for v in nn)
            before = len(m.faces.get("lm_curtain", []))
            m.poly("lm_curtain", q, nn)
            if len(m.faces["lm_curtain"]) > before:
                g = m.faces["lm_curtain"][-1]
                m.faces["lm_curtain"][-1] = (g[0], [uv[min(range(len(q)), key=lambda j: abs(q[j][0] - v[0]) + abs(q[j][1] + v[1]) + abs(q[j][2] - v[2]))] for v in g[0]], g[2])
    L, H = [(*p, z0) for p in low], [(*p, z1) for p in top]
    for i in range(4):
        leaf(L[i], L[(i + 1) % 4], H[i], True)       # stands on a side of the base, ends in a point
        leaf(H[i], H[(i + 1) % 4], L[(i + 1) % 4], False)
        for P, Q in ((L[i], H[i]), (L[(i + 1) % 4], H[i])):          # bright metal along the eight edges
            d = [Q[j] - P[j] for j in range(3)]
            o = unit(((P[0] + Q[0]) or 1e-9, P[1] + Q[1], 0.0))
            t = unit((-o[1], o[0], 0.0))
            for sg in (-1, 1):
                m.poly("lm_steel", [tuple(P[j] + o[j] * .14 for j in range(3)), tuple(P[j] + t[j] * .3 * sg for j in range(3)), tuple(Q[j] + t[j] * .3 * sg for j in range(3)), tuple(Q[j] + o[j] * .14 for j in range(3))], unit(tuple(o[j] + t[j] * sg * .4 for j in range(3))))
    cap(m, "lm_roof", [tuple(.985 * v for v in p) for p in top], z1 - 3)
    for r in runs(top):
        r.quad(m, "lm_steel", 0, r.w, z1 - .4, z1 + .3, .02)
    # the ring and the cable-stayed spire
    turned(m, "lm_steel", [(17.5, 417.6), (19.5, 417.6), (19.5, 420.5), (17.5, 420.5), (17.5, 417.6)], 40)
    turned(m, "lm_steel", [(17.5, 423), (19.2, 423), (19.2, 424.6), (17.5, 424.6), (17.5, 423)], 40)
    for i in range(12):
        c = 2 * math.pi * i / 12
        turned(m, "lm_steel", [(.35, 413), (.35, 424)], 6, 0, 18.4 * math.cos(c), 18.4 * math.sin(c))
    body = [(3.0, 414), (3.0, 432)]
    for z in range(432, 520, 11):
        w = 2.6 - (z - 432) / 88 * 1.5
        body += [(w, z), (w, z + 9.6), (w + .7, z + 9.8), (w + .7, z + 10.8)]
    turned(m, "lm_steel", body + [(1.0, 520), (.9, 533)], 12)
    turned(m, "lm_beacon", [(.9, 533), (1.3, 533.4), (1.3, 537.6), (.5, 538.2), (.12, 541.3)], 12)
    for i in range(3):
        c = 2 * math.pi * i / 3 + .5
        for h in (452, 474, 496):
            P, Q = (18.2 * math.cos(c), 18.2 * math.sin(c), 424.0), (1.5 * math.cos(c), 1.5 * math.sin(c), float(h))
            for t in ((-math.sin(c), math.cos(c), 0.0), (0.0, 0.0, 1.0)):
                n = (math.sin(c), -math.cos(c), 0.0) if t[2] else (math.cos(c) * .7, math.sin(c) * .7, .7)
                for sg in (1, -1):
                    m.poly("lm_steel", [tuple(P[j] - t[j] * .12 for j in range(3)), tuple(Q[j] - t[j] * .12 for j in range(3)), tuple(Q[j] + t[j] * .12 for j in range(3)), tuple(P[j] + t[j] * .12 for j in range(3))], tuple(v * sg for v in n))


def chrysler(m, e):
    """William Van Alen 1930: pale brick with dark window lines, steel eagles, seven sunburst arches, the spire to 318.9 m."""
    k = dict(floor=3.6, bay=3.5, win=1.55, wall="lm_whitebrick", glass="lm_window", band="lm_darkbrick", deep=.3, sunk=.06)
    base = e["ring"]
    shops(m, base, 7.6, "lm_blackstone", trim="lm_chrome")
    tier(m, base, 7.95, 16.0, **{**k, "wall": "lm_limestone", "floor": 4.0})
    tier(m, base, 16.0, 62.0, **k)
    tier(m, rect(-26.5, 25.5, -26.5, 25.5, 6), 62.0, 88.0, **k)
    tier(m, rect(-22.5, 21.5, -22.5, 21.5, 4.5), 88.0, 113.0, **k)
    cx, cy, w = -.5, -.5, 16.6
    shaft = rect(cx - w, cx + w, cy - w, cy + w, 4.2, 1.3)
    for r in runs(shaft):                            # the middle of each side is a field of dark lines, the corners have broad white brick
        front(m, r, 113.0, 214.0, **{**k, "bay": 3.05, "win": 1.45, "edge": 1.4})
    tier(m, rect(cx - w, cx + w, cy - w, cy + w, 4.2, 1.3), 214.0, 221.0, **{**k, "band": "lm_chrome"})
    for sx in (-1, 1):                               # eagles at the 61st floor and the winged caps at the 31st
        for sy in (-1, 1):
            for z, reach, size in ((214.5, 4.6, 1.0), (113.5, 3.2, .8)):
                d = 1 / math.sqrt(2)
                o = (cx + sx * (w - 1.8), cy + sy * (w - .9))
                sec = [(0.0, 1.0, 2.6), (.45, .85, 2.3), (.72, .62, 1.7), (.86, .66, 1.5), (1.0, .12, .5)]       # along, half width, height
                q = lambda t, a, h: (o[0] + sx * d * t * reach - sy * d * a * size, o[1] + sy * d * t * reach + sx * d * a * size, z + h * size)
                for (t0, a0, h0), (t1, a1, h1) in zip(sec, sec[1:]):
                    l0, l1 = .35 + t0 * .75, .35 + t1 * .75
                    m.poly("lm_chrome", [q(t0, -a0, h0), q(t0, a0, h0), q(t1, a1, h1), q(t1, -a1, h1)], (sx * .2, sy * .2, .96))
                    for sg in (-1, 1):
                        m.poly("lm_chrome", [q(t0, sg * a0, l0), q(t0, sg * a0, h0), q(t1, sg * a1, h1), q(t1, sg * a1, l1)], (-sy * d * sg, sx * d * sg, 0.0))
                    m.poly("lm_chrome", [q(t0, -a0, l0), q(t0, a0, l0), q(t1, a1, l1), q(t1, -a1, l1)], (0.0, 0.0, -1.0))
    # the crown: two crossing barrels for every arch, each narrower and higher than the one before
    N = 28
    arch = [(14.6, 221.0, 23.0), (12.9, 228.5, 23.5), (11.1, 236.5, 22.8), (9.2, 244.5, 21.6), (7.3, 252.5, 19.8), (5.4, 260.0, 17.6), (3.6, 266.5, 15.5)]      # half width, where it starts, how high it rises
    for i, (a, z, rise) in enumerate(arch):
        L = a + 1.1
        P = [(-a * math.cos(math.pi * j / N), z + rise * math.sin(math.pi * j / N) ** .82) for j in range(N + 1)]
        nx = arch[i + 1] if i + 1 < len(arch) else (1.6, 273, 9)
        for ax in (0, 1):
            put = lambda u, v, h: (cx + (u if ax == 0 else v), cy + (v if ax == 0 else u), h)
            for (u0, h0), (u1, h1) in zip(P, P[1:]):                               # the skin over the arch
                um, l = (u0 + u1) / 2, math.hypot(h1 - h0, u1 - u0)
                n = (-(h1 - h0) / l, (u1 - u0) / l)
                m.poly("lm_chrome", [put(u0, -L, h0), put(u1, -L, h1), put(u1, L, h1), put(u0, L, h0)], (n[0], 0.0, n[1]) if ax == 0 else (0.0, n[0], n[1]))
            for sg in (-1, 1):
                nrm = (0.0, float(sg), 0.0) if ax == 0 else (float(sg), 0.0, 0.0)
                mid = (0.0, z + rise * .10)
                inn = lambda f: [(mid[0] + (u - mid[0]) * f, mid[1] + (h - mid[1]) * f) for u, h in P]
                rim, core = inn(.93), inn(.62)
                for j in range(N):                   # the raised rim, then the plate with its rays
                    m.poly("lm_chrome", [put(*[P[j][0], sg * L, P[j][1]]), put(P[j + 1][0], sg * L, P[j + 1][1]), put(rim[j + 1][0], sg * L, rim[j + 1][1]), put(rim[j][0], sg * L, rim[j][1])], nrm)
                    m.poly("lm_chrome", [put(rim[j][0], sg * (L - .25), rim[j][1]), put(rim[j + 1][0], sg * (L - .25), rim[j + 1][1]), put(core[j + 1][0], sg * (L - .25), core[j + 1][1]), put(core[j][0], sg * (L - .25), core[j][1])], nrm)
                    m.poly("lm_chrome", [put(core[j][0], sg * (L - .25), core[j][1]), put(core[j + 1][0], sg * (L - .25), core[j + 1][1]), put(mid[0], sg * (L - .25), mid[1])], nrm)
                n = max(5, 13 - i)                   # triangular windows between this arch and the next
                for t in range(n):
                    c = math.pi * (t + .5) / n
                    g = lambda ang, f: (-a * math.cos(ang) * f, mid[1] + (z + rise * max(0, math.sin(ang)) ** .82 - mid[1]) * f)
                    A, B, C = g(c - math.pi / n * .33, .69), g(c + math.pi / n * .33, .69), g(c, .90)
                    m.poly("lm_crownwindow", [put(A[0], sg * (L - .12), A[1]), put(B[0], sg * (L - .12), B[1]), put(C[0], sg * (L - .12), C[1])], nrm)
    turned(m, "lm_chrome", [(3.4, 276), (2.5, 281), (1.75, 287), (1.15, 295), (.7, 304), (.3, 313), (.03, 318.9)], 8, math.pi / 8, cx, cy)
    lex = max(runs(base), key=lambda r: -(r.p[0][0] + r.p[-1][0]) if r.w > 25 else -99)      # the doorway on Lexington Avenue
    entrance(m, lex, lex.w / 2, 7.5, 13.0, "lm_blackstone")


def flatiron(m, e):
    """D. H. Burnham 1902: a wedge with a rounded prow; limestone below, pale terracotta above, bay windows, a deep cornice at 87 m."""
    ring = [tuple(p) for p in e["ring"]]
    # the outline as measured, with the prow and the two back corners drawn as clean curves
    a, b, c = (-7.6, -33.4), (17.0, 24.0), (-9.2, 24.0)
    r0 = [(math.cos(math.radians(t)), math.sin(math.radians(t))) for t in range(0, 360, 12)]
    disc = lambda p, r: [(p[0] + r * u, p[1] + r * v) for u, v in r0]
    pts = sorted(set(disc((-7.55, -33.6), 1.55) + disc((16.5, 23.2), 2.4) + disc((-7.6, 23.3), 2.4)))
    hull = []
    for seq in (pts, pts[::-1]):
        part = []
        for p in seq:
            while len(part) > 1 and (part[-1][0] - part[-2][0]) * (p[1] - part[-2][1]) - (part[-1][1] - part[-2][1]) * (p[0] - part[-2][0]) <= 1e-9:
                part.pop()
            part.append(p)
        hull += part[:-1]
    ring = hull
    whole = runs(ring, 60)[0]                        # no sharp corners: one wall all the way round
    S = whole.w
    # street level: glass between stone piers
    shops(m, ring, 5.6, "lm_limestone", bay=3.6)
    n = round(S / 3.05)
    b = S / n

    def rows(z0, z1, floors, mat, win, high, rust=False, top=None):
        h = (z1 - z0) / floors
        for i in range(n):
            u = b * i
            bow = lambda f: 0.0
            for f in range(floors):
                y = z0 + h * f
                a0, a1, w0, w1 = u + (b - win) / 2, u + (b + win) / 2, y + h * .24, y + h * (.24 + high)
                whole.quad(m, mat, u, a0, y, y + h)
                whole.quad(m, mat, a1, u + b, y, y + h)
                whole.quad(m, mat, a0, a1, y, w0)
                whole.quad(m, mat, a0, a1, w1, y + h)
                for s, w in ((a0, 1), (a1, -1)):
                    whole.cheek(m, mat, s, w0, w1, -.42, 0, w)
                whole.shelf(m, mat, a0, a1, w0, -.42, 0)
                whole.shelf(m, mat, a0, a1, w1, -.42, 0, DOWN)
                whole.quad(m, "lm_window", a0 + .08, a1 - .08, w0 + .08, w1 - .08, -.36)
                whole.quad(m, "lm_sash", a0, a1, w0, w1, -.4)
                whole.block(m, "lm_sash", a0, a1, (w0 + w1) / 2 - .04, (w0 + w1) / 2 + .04, -.4, -.3)
                whole.block(m, mat, a0 - .12, a1 + .12, w0 - .16, w0, 0, .14)       # sill
                if top:
                    whole.block(m, mat, a0 - .1, a1 + .1, w1, w1 + .22, 0, .12)
                if rust:                             # deep joints between the blocks of stone
                    for q in range(6):
                        zz = y + h * q / 6
                        whole.block(m, mat, u + .02, a0 - .06, zz + .04, zz + h / 6 - .04, 0, .09)
                        whole.block(m, mat, a1 + .06, u + b - .02, zz + .04, zz + h / 6 - .04, 0, .09)
                else:                                # a raised panel under every window
                    whole.block(m, mat, a0 + .1, a1 - .1, y + h * .05, w0 - .26, 0, .07)
    ledge = lambda z, out, hi, mat="lm_terracotta": whole.block(m, mat, 0, S, z, z + hi, 0, out)
    rows(5.95, 18.4, 3, "lm_limestone", 1.45, .60, rust=True)
    ledge(18.4, .55, .5, "lm_limestone")
    rows(18.4, 22.5, 1, "lm_terracotta", 1.35, .56, top=True)
    ledge(22.5, .4, .4)
    rows(22.5, 64.6, 11, "lm_terracotta", 1.3, .56, top=True)
    # shallow bay windows, three on each long side, from the 7th to the 14th floor
    long = [(p, q) for p, q in zip(whole.c, whole.c[1:]) if q - p > 30]
    for p, q in long:
        for t in (.22, .5, .78):
            s = round((p + (q - p) * t) / b) * b
            z0, z1, w = 26.4, 57.0, b * 1.0
            for i in range(8):
                y = z0 + (z1 - z0) * i / 8
                h = (z1 - z0) / 8
                for s0, s1, d0, d1 in ((s - w, s - w * .5, 0, .95), (s - w * .5, s + w * .5, .95, .95), (s + w * .5, s + w, .95, 0)):
                    A, B = whole.at(s0, d0), whole.at(s1, d1)
                    side = Run([A, B])
                    side.quad(m, "lm_terracotta", 0, side.w, y, y + h * .26)
                    side.quad(m, "lm_terracotta", 0, side.w, y + h * .84, y + h)
                    side.quad(m, "lm_terracotta", 0, .16, y + h * .26, y + h * .84)
                    side.quad(m, "lm_terracotta", side.w - .16, side.w, y + h * .26, y + h * .84)
                    side.quad(m, "lm_window", .16, side.w - .16, y + h * .26, y + h * .84, -.12)
                    side.block(m, "lm_sash", .16, side.w - .16, y + h * .54, y + h * .56, -.12, -.04)
                    side.block(m, "lm_terracotta", 0, side.w, y + h * .2, y + h * .26, 0, .08)
            for z, nn in ((z0, DOWN), (z1, UP)):
                m.poly("lm_terracotta", [(*whole.at(s - w), z), (*whole.at(s - w * .5, .95), z), (*whole.at(s + w * .5, .95), z), (*whole.at(s + w), z)], nn)
    ledge(64.6, .6, .55)
    rows(64.6, 68.6, 1, "lm_terracotta", 1.3, .56, top=True)
    ledge(68.6, .35, .35)
    # the tall arches of the top floors: pairs of windows between half columns, joined by a round head
    pairs = n // 2
    B = S / pairs
    for i in range(pairs):
        u, z0, z1 = B * i, 68.95, 81.2
        w, sp = B * .30, 77.2
        c = u + B / 2
        whole.quad(m, "lm_terracotta", u, c - w, z0, z1)
        whole.quad(m, "lm_terracotta", c + w, u + B, z0, z1)
        whole.block(m, "lm_terracotta", c - w - .42, c - w - .08, z0, sp, 0, .3)
        whole.block(m, "lm_terracotta", c + w + .08, c + w + .42, z0, sp, 0, .3)
        whole.block(m, "lm_terracotta", c - w - .55, c - w + .02, sp, sp + .35, 0, .38)
        whole.block(m, "lm_terracotta", c + w - .02, c + w + .55, sp, sp + .35, 0, .38)
        whole.quad(m, "lm_window", c - w, c + w, z0 - .3, sp + w + .45, -.5)
        for s, g in ((c - w, 1), (c + w, -1)):
            whole.cheek(m, "lm_terracotta", s, z0, sp + .35, -.5, 0, g)
        for y in (z0 + 3.1, z0 + 3.7, sp - .2):
            whole.block(m, "lm_terracotta" if y != sp - .2 else "lm_sash", c - w, c + w, y, y + (.6 if y == z0 + 3.1 else .12), -.5, -.25)
        whole.block(m, "lm_sash", c - .05, c + .05, z0, sp + w + .3, -.5, -.36)
        J = 8
        for j in range(J):
            t0, t1 = math.pi * j / J, math.pi * (j + 1) / J
            s0, s1, y0, y1 = c - w * math.cos(t0), c - w * math.cos(t1), sp + .35 + w * math.sin(t0), sp + .35 + w * math.sin(t1)
            p, q = whole.at(s0), whole.at(s1)
            nn = (q[1] - p[1], -(q[0] - p[0]), 0.0)
            m.poly("lm_terracotta", [(*p, y0), (*q, y1), (*q, z1), (*p, z1)], nn)
            pi, qi = whole.at(s0, -.5), whole.at(s1, -.5)
            t = unit((q[0] - p[0], q[1] - p[1], 0.0))
            tm = (t0 + t1) / 2
            m.poly("lm_terracotta", [(*p, y0), (*q, y1), (*qi, y1), (*pi, y0)], (t[0] * math.cos(tm), t[1] * math.cos(tm), -math.sin(tm)))
    ledge(81.2, .5, .5)
    rows(81.7, 84.2, 1, "lm_terracotta", 1.0, .5)
    # the cornice: brackets under a deep shelf, then the low wall of the roof
    for i in range(n * 2):
        s = S * (i + .5) / (n * 2)
        whole.block(m, "lm_terracotta", s - .18, s + .18, 84.2, 85.5, 0, 1.25)
        whole.block(m, "lm_terracotta", s - .14, s + .14, 83.5, 84.2, 0, .6)
    whole.quad(m, "lm_terracotta", 0, S, 84.2, 85.5)
    whole.quad(m, "lm_terracotta", 0, S, 68.6, 68.95)
    ledge(85.5, 1.75, .45)
    ledge(85.95, 1.95, .5)
    whole.quad(m, "lm_terracotta", 0, S, 86.45, 88.4)
    whole.shelf(m, "lm_terracotta", 0, S, 88.4, -.4, 0)
    inner = [whole.at(s, -.4) for s in whole.c[:-1]]
    for p, q in zip(inner, inner[1:] + inner[:1]):
        w = math.dist(p, q) or 1
        m.poly("lm_terracotta", [(*p, 86.5), (*q, 86.5), (*q, 88.4), (*p, 88.4)], (-(q[1] - p[1]) / w, (q[0] - p[0]) / w, 0.0))
    for i in range(n):
        whole.block(m, "lm_terracotta", b * i + .5, b * (i + 1) - .5, 86.8, 88.0, 0, .1)
    cap(m, "lm_roof", ring, 86.6)
    tier(m, rect(-5.5, 9.5, 6, 19), 86.6, 91.5, floor=4.9, bay=3.2, win=1.4, wall="lm_terracotta", glass="lm_window", band="lm_terracotta", lip=.4)


def hull(m, mat, low, z0, high, z1, storeys=4.0):
    """Glass sides between two outlines with the same number of corners; high may be a list of heights, one per corner."""
    zs = z1 if isinstance(z1, (list, tuple)) else [z1] * len(high)
    if area(low) < 0:
        low, high, zs = low[::-1], high[::-1], list(zs)[::-1]
    for i in range(len(low)):
        j = (i + 1) % len(low)
        A, B, C, D = (*low[i], z0), (*low[j], z0), (*high[j], zs[j]), (*high[i], zs[i])
        w = math.dist(A, B)
        u, v = [B[k] - A[k] for k in range(3)], [D[k] - A[k] for k in range(3)]
        n = unit((u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]))
        q = [A, B, C, D]
        s = [0, w, w / 2 + math.dist(low[i], low[j]) / 2 * math.dist(high[i], high[j]) / max(w, .1), w / 2 - math.dist(high[i], high[j]) / 2]
        s[2] = w / 2 + math.dist(high[i], high[j]) / 2
        for tri in ((0, 1, 2), (0, 2, 3)):
            pts = [q[k] for k in tri]
            before = len(m.faces.get(mat, []))
            m.poly(mat, pts, n)
            if len(m.faces.get(mat, [])) > before:
                g = m.faces[mat][-1]
                m.faces[mat][-1] = (g[0], [(s[tri[min(range(3), key=lambda k: abs(pts[k][0] - c[0]) + abs(pts[k][1] + c[1]) + abs(pts[k][2] - c[2]))]], c[2]) for c in g[0]], g[2])


def lid(m, mat, r, zs):
    """A sloping roof over an outline of three or four corners."""
    q = [(*p, z) for p, z in zip(r, zs)]
    for i in range(1, len(q) - 1):
        a, b, c = q[0], q[i], q[i + 1]
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        m.poly(mat, [a, b, c], unit(n if n[2] > 0 else [-k for k in n]))


def woolworth(m, e):
    """Cass Gilbert 1913: cream terracotta with close Gothic ribs, a tower on the Broadway front, a green copper roof to 241 m."""
    k = dict(floor=3.9, bay=2.9, win=1.35, wall="lm_terracotta", glass="lm_window", band="lm_terracotta", deep=.45, sunk=.22, edge=.8)
    base = e["ring"]
    shops(m, base, 7.0, "lm_limestone")
    tier(m, base, 7.35, 112.0, **k)
    x, y = 19.0, -.5                                 # Broadway is on the east side
    tier(m, rect(x - 13.2, x + 13.2, y - 13.2, y + 13.2, 1.6), 112.0, 165.0, **k)
    tier(m, rect(x - 11.6, x + 11.6, y - 11.6, y + 11.6, 1.6), 165.0, 189.0, **k)
    turned(m, "lm_terracotta", [(11.4, 189), (11.4, 203), (11.9, 203), (11.9, 204)], 8, math.pi / 8, x, y)
    for i in range(8):
        c = 2 * math.pi * (i + .5) / 8 - math.pi / 8
        turned(m, "lm_window", [(1.1, 191), (1.1, 200.5), (.05, 202)], 6, 0, x + 9.75 * math.cos(c), y + 9.75 * math.sin(c))
    for sx in (-1, 1):                               # four turrets, then the copper roof with its lantern
        for sy in (-1, 1):
            turned(m, "lm_terracotta", [(1.9, 165), (1.9, 201), (2.1, 201), (2.1, 202)], 8, math.pi / 8, x + sx * 11.0, y + sy * 11.0)
            turned(m, "lm_copper", [(2.0, 202), (.1, 212)], 8, math.pi / 8, x + sx * 11.0, y + sy * 11.0)
    turned(m, "lm_copper", [(11.2, 204), (4.4, 226), (4.7, 226), (4.7, 227)], 8, math.pi / 8, x, y)
    turned(m, "lm_crownwindow", [(3.7, 227), (3.7, 231)], 8, math.pi / 8, x, y)
    turned(m, "lm_copper", [(4.3, 231), (4.3, 231.6), (.5, 238.5), (.12, 241.4)], 8, math.pi / 8, x, y)
    door = max(runs(base), key=lambda r: (r.p[0][0] + r.p[-1][0]) if r.w > 12 else -99)
    entrance(m, door, door.w / 2, 6.5, 13.0, "lm_terracotta", "lm_bronze")


def rock_30(m, e):
    """Raymond Hood 1933: a thin slab of limestone that steps back along its long sides, 259 m."""
    k = dict(floor=3.75, bay=2.75, win=1.45, glass="lm_window", band="lm_spandrel", deep=.28, sunk=.1)
    shops(m, e["ring"], 7.0)
    tier(m, e["ring"], 7.35, 38.0, **k)
    for x0, x1, h, z0, z1 in ((-68, 67, 21.5, 38, 60), (-52, 66, 19.0, 60, 118), (-44, 64, 16.8, 118, 176), (-36, 62, 14.8, 176, 226), (-29, 58, 12.8, 226, 246), (-24, 54, 11.0, 246, 257)):
        tier(m, rect(x0, x1, -4 - h, -4 + h, 3.2, 2.2), float(z0), float(z1), **k)


def metlife(m, e):
    """Roth, Gropius, Belluschi 1963: a long eight-sided slab of pale concrete with two dark open floors, 246 m."""
    x, y = [(min(p[i] for p in e["ring"]) + max(p[i] for p in e["ring"])) / 2 for i in (0, 1)]
    r = [(x + p, y + q) for p, q in ((-43.5, -9), (-19, -18), (19, -18), (43.5, -9), (43.5, 9), (19, 18), (-19, 18), (-43.5, 9))]
    base = [(x + p, y + q) for p, q in ((-45.6, -56.2), (45.3, -56.2), (45.3, 40.1), (39.3, 40.1), (39.3, 56.8), (-39.6, 56.8), (-39.6, 40.3), (-45.6, 40.3))]
    k = dict(floor=3.95, bay=1.75, win=1.1, wall="lm_concrete", glass="lm_window", band="lm_concrete", deep=.4, sunk=.2, high=.6, edge=.5)
    shops(m, base, 8.0, "lm_granite", trim="lm_steel")
    tier(m, base, 8.35, 47.85, **k)
    for z0, z1 in ((47.85, 88), (94, 184), (190, 238)):
        for w in runs(r, 10):
            front(m, w, float(z0), float(z1), **k)
    inner = shrink(r, 2.2)
    for z0, z1 in ((88, 94), (184, 190)):
        for w in runs(inner, 10):
            w.quad(m, "lm_dark", 0, w.w, z0, z1)
        cap(m, "lm_concrete", r, z0)
        cap(m, "lm_concrete", r, z1, DOWN)
        for w in runs(r, 10):
            for i in range(int(w.w / 3.5) + 1):
                w.block(m, "lm_concrete", min(i * 3.5, w.w - .5), min(i * 3.5 + .5, w.w), z0, z1, -.7, 0)
    for w in runs(r, 10):
        w.quad(m, "lm_concrete", 0, w.w, 238, 246)
        for i in range(int(w.w / 1.75)):
            w.block(m, "lm_concrete", i * 1.75 + .3, i * 1.75 + .7, 238, 246, 0, .35)
    cap(m, "lm_roof", r, 246)


def one_vanderbilt(m, e):
    """KPF 2020: four leaning glass volumes that end at different heights, a spire to 427 m."""
    g = "lm_curtain"
    shops(m, e["ring"], 9.0, "lm_terracotta", trim="lm_steel", bay=9)
    hull(m, g, rect(-32.5, 32.5, -30.3, 30.3), 9.35, rect(-29.5, 29.5, -27.5, 27.5), 92)
    cap(m, "lm_roof", rect(-29.5, 29.5, -27.5, 27.5), 92)
    for (x0, x1, y0, y1), (a0, a1, b0, b1), zs in (((-29.5, 0, -27.5, 27.5), (-19, -2, -19, 14), (318, 318, 300, 300)), ((0, 29.5, -27.5, 27.5), (-3, 17, -14, 17), (352, 342, 342, 352)),
                                                   ((-20, 20, -27.5, 0), (-12, 11, -17, -1), (372, 380, 380, 372)), ((-18, 20, 0, 27.5), (-9, 11, -3, 13), (397, 397, 386, 386))):
        top = rect(a0, a1, b0, b1)
        hull(m, g, rect(x0, x1, y0, y1), 92, top, zs)
        lid(m, "lm_steel", top, zs)
    turned(m, "lm_steel", [(2.2, 380), (1.7, 400), (.9, 414), (.15, 427)], 8, 0, 1, 4)


def park_432(m, e):
    """Rafael Vinoly 2015: a white concrete grid 28.5 m square with six square windows a side; two floors in every fourteen stand open."""
    r, z = rect(-14.25, 14.25, -14.25, 14.25), 0.0
    n, h = 6, 4.72
    b = 28.5 / n
    for f in range(90):
        z = f * h
        open_ = f % 14 in (12, 13)
        for w in runs(r):
            for i in range(n):
                a, c = b * i + .85, b * (i + 1) - .85
                w.quad(m, "lm_whiteconcrete", b * i, a, z, z + h)
                w.quad(m, "lm_whiteconcrete", c, b * (i + 1), z, z + h)
                w.quad(m, "lm_whiteconcrete", a, c, z, z + .85)
                w.quad(m, "lm_whiteconcrete", a, c, z + h - .85, z + h)
                for s, g in ((a, 1), (c, -1)):
                    w.cheek(m, "lm_whiteconcrete", s, z + .85, z + h - .85, -.75, 0, g)
                w.shelf(m, "lm_whiteconcrete", a, c, z + .85, -.75, 0)
                w.shelf(m, "lm_whiteconcrete", a, c, z + h - .85, -.75, 0, DOWN)
                w.quad(m, "lm_dark" if open_ else "lm_window", a, c, z + .85, z + h - .85, -.75)
    cap(m, "lm_roof", r, 90 * h)


def central_park_tower(m, e):
    """Adrian Smith + Gordon Gill 2020: a slim glass tower with steel lines that leans out over its neighbour at 88 m, 472 m."""
    g = "lm_curtain"
    shops(m, e["ring"], 9.0, "lm_granite", trim="lm_steel", bay=8)
    hull(m, g, e["ring"], 9.35, e["ring"], 88.0)
    cap(m, "lm_roof", e["ring"], 88.0)
    last = None
    for x0, x1, y0, y1, z0, z1 in ((-14, 33, -17, 17, 88, 232), (-14, 27, -17, 17, 232, 330), (-9, 27, -15, 15, 330, 410), (-9, 21, -13, 13, 410, 472)):
        r = rect(x0, x1, y0, y1)
        hull(m, g, r, float(z0), r, float(z1))
        cap(m, "lm_steel", r, z1)
        cap(m, "lm_steel", r, z0, DOWN)
        for w in runs(r):
            for i in range(int(w.w / 4.5) + 1):
                w.block(m, "lm_steel", min(i * 4.5, w.w - .15), min(i * 4.5 + .15, w.w), z0, z1, 0, .3)


def hudson(m, foot, low, top, zs, h0):
    shops(m, foot, 9.0, "lm_granite", trim="lm_steel", bay=9)
    hull(m, "lm_curtain", foot, 9.35, foot, float(h0))
    cap(m, "lm_roof", foot, h0)
    hull(m, "lm_curtain", low, float(h0), top, zs)
    lid(m, "lm_steel", top, zs)


def hudson_30(m, e):
    """KPF 2019: a leaning glass tower with a slanted top at 387 m and the three-cornered deck in the air at 335 m."""
    hudson(m, e["ring"], rect(-45, 22, -78, -21), rect(-44, -7, -76, -36), (387, 368, 348, 366), 42)
    d = [(-6, -68), (22, -30.8), (-35, -30.5)]
    for z, n in ((335.0, UP), (332.6, DOWN)):
        m.poly("lm_steel", [(*p, z) for p in d], n)
    for w in runs(d):
        w.quad(m, "lm_steel", 0, w.w, 332.6, 335)
        w.quad(m, "lm_curtain", 0, w.w, 335, 337.7)


def hudson_10(m, e):
    """KPF 2016: the smaller neighbour that leans the other way, 273 m."""
    hudson(m, e["ring"], rect(-3, 47, -11, 31), rect(7, 43, -9, 19), (250, 272.8, 262, 238), 45)


def main():
    out = os.path.join(ROOT, "SourceAssets", "Landmarks")
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, "landmarks.json")
    facts = json.load(open(f)) if os.path.exists(f) else {}
    for name in sys.argv[1:] or ALL:
        m, e = Mesh(), dict(T[name])
        e["ring"] = [(x - e["at"][0], y - e["at"][1]) for x, y in e["ring"]]
        globals()[name](m, e)
        m.save(os.path.join(out, name + ".obj"))
        top = max(p[2] for q in m.faces.values() for g in q for p in g[0])
        facts[name] = dict(at=e["at"], ground=e["ground"], top=round(top, 1), bin=e["bin"], mats=sorted(m.faces))
        print("%-14s %7d triangles, top %.1f m, %.0f MB, %s" % (name, m.count, top, os.path.getsize(os.path.join(out, name + ".obj")) / 1e6, ", ".join(q[3:] for q in sorted(m.faces))))
    json.dump(facts, open(f, "w"), indent=1)


if __name__ == "__main__":
    main()
