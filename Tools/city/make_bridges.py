"""The Brooklyn, Manhattan and Williamsburg Bridges and the Statue of Liberty at their true places and sizes.

    python -I make_bridges.py

Tower positions come from SourceData/bridges.json (fetch_bridges.py), heights and spans from published dimensions. Adds to
SourceAssets/Landmarks (landmarks.json). Heights in here are metres above the water. The decks end behind the anchorages: the streets
that lead up to them belong to the neighbourhoods.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as PA
from make_landmarks import DOWN, ROOT, cap, rect, runs, turned
from meshlib import Mesh, UP, unit

OUT = os.path.join(ROOT, "SourceAssets", "Landmarks")


class Span:
    """s along the bridge from the Manhattan tower to the other one, t to its right, z above the water."""
    def __init__(self, A, B):
        self.m, self.L = Mesh(), math.dist(A, B)
        self.mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        self.u = ((B[0] - A[0]) / self.L, (B[1] - A[1]) / self.L)
        self.a = (A[0] - self.mid[0], A[1] - self.mid[1])

    def p(self, s, t, z):
        return (self.a[0] + self.u[0] * s - self.u[1] * t, self.a[1] + self.u[1] * s + self.u[0] * t, z)

    def v(self, s, t, z):
        return (self.u[0] * s - self.u[1] * t, self.u[1] * s + self.u[0] * t, z)

    def bar(self, mat, P, Q, w, h=None):
        """A beam between two points (s, t, z), w wide and h high."""
        h = h or w
        d = unit(tuple(Q[i] - P[i] for i in range(3)))
        x = unit((-d[1], d[0], 0.0)) if abs(d[2]) < .99 else (0.0, 1.0, 0.0)
        y = (d[1] * x[2] - d[2] * x[1], d[2] * x[0] - d[0] * x[2], d[0] * x[1] - d[1] * x[0])
        k = [(sx * w / 2, sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        q = lambda O, c: tuple(O[i] + x[i] * c[0] + y[i] * c[1] for i in range(3))
        for i in range(4):
            a, b = k[i], k[(i + 1) % 4]
            n = tuple(x[j] * (a[0] + b[0]) + y[j] * (a[1] + b[1]) for j in range(3))
            self.m.poly(mat, [self.p(*q(P, a)), self.p(*q(P, b)), self.p(*q(Q, b)), self.p(*q(Q, a))], self.v(*unit(n)))

    def box(self, mat, s0, s1, t0, t1, z0, z1):
        P = self.p
        for q, n in (([(s0, t0), (s1, t0)], (0, -1)), ([(s0, t1), (s1, t1)], (0, 1)), ([(s0, t0), (s0, t1)], (-1, 0)), ([(s1, t0), (s1, t1)], (1, 0))):
            self.m.poly(mat, [P(*q[0], z0), P(*q[1], z0), P(*q[1], z1), P(*q[0], z1)], self.v(*n, 0.0))
        for z, n in ((z0, DOWN), (z1, UP)):
            self.m.poly(mat, [P(s0, t0, z), P(s1, t0, z), P(s1, t1, z), P(s0, t1, z)], n)


def deck(b, side, top, wide, road, steel, truss, ends=90.0, rows=(-1, 1), step=9.0):
    """top(s): height of the road. truss: how high the stiffening truss stands above it."""
    s, stop = -side - ends, b.L + side + ends
    n = round((stop - s) / step)
    d = (stop - s) / n
    for i in range(n):
        s0, s1 = s + d * i, s + d * (i + 1)
        z0, z1 = top(s0), top(s1)
        P = b.p
        b.m.poly(road, [P(s0, -wide / 2, z0), P(s1, -wide / 2, z1), P(s1, wide / 2, z1), P(s0, wide / 2, z0)], UP)
        b.m.poly(steel, [P(s0, -wide / 2, z0 - 1.1), P(s1, -wide / 2, z1 - 1.1), P(s1, wide / 2, z1 - 1.1), P(s0, wide / 2, z0 - 1.1)], DOWN)
        for sg in (-1, 1):
            b.m.poly(steel, [P(s0, sg * wide / 2, z0 - 1.1), P(s1, sg * wide / 2, z1 - 1.1), P(s1, sg * wide / 2, z1 + .3), P(s0, sg * wide / 2, z0 + .3)], b.v(0, sg, 0.0))
        b.bar(steel, (s0, -wide / 2, z0 - 1.8), (s0, wide / 2, z0 - 1.8), .5, 1.4)
        for t in rows:
            t *= wide / 2
            b.bar(steel, (s0, t, z0 + truss), (s1, t, z1 + truss), .55)
            b.bar(steel, (s0, t, z0), (s0, t, z0 + truss), .38)
            b.bar(steel, (s0, t, z0 + (truss if i % 2 else 0)), (s1, t, z1 + (0 if i % 2 else truss)), .32)
            b.bar(steel, (s0, t, z0 + (0 if i % 2 else truss)), (s1, t, z1 + (truss if i % 2 else 0)), .22)


def cables(b, side, saddle, low, top, truss, ts, thick, steel, gap=9.0, stays=None):
    L, sag = b.L, saddle - low
    main = lambda s: low + sag * (2 * s / L - 1) ** 2
    end = top(-side) + 1.0
    far = lambda q: saddle + (end - saddle) * q / side - 4 * (sag * (side / L) ** 2 * .9) * (q / side) * (1 - q / side)      # q metres outwards from a tower
    for t in ts:
        n = 48
        for i in range(n):
            s0, s1 = L * i / n, L * (i + 1) / n
            b.bar(steel, (s0, t, main(s0)), (s1, t, main(s1)), thick)
        for i in range(20):
            q0, q1 = side * i / 20, side * (i + 1) / 20
            b.bar(steel, (-q0, t, far(q0)), (-q1, t, far(q1)), thick)
            b.bar(steel, (L + q0, t, far(q0)), (L + q1, t, far(q1)), thick)
        for s in [gap * i for i in range(1, int(L / gap))]:
            if main(s) > top(s) + truss:
                b.bar(steel, (s, t, top(s)), (s, t, main(s)), .11)
        for q in [gap * i for i in range(1, int(side / gap))]:
            for s in (-q, L + q):
                if far(q) > top(s) + 1.5:
                    b.bar(steel, (s, t, top(s)), (s, t, far(q)), .11)
        for x in stays or ():                        # the fan of straight stays that makes the Brooklyn Bridge look like a harp
            for s, o in ((0, x), (0, -x), (L, L - x), (L, L + x)):
                b.bar(steel, (s, t, saddle - 1.5), (o, t, top(o)), .09)


def brooklyn(A, B):
    b, st, w = Span(A, B), "lm_bridgestone", 26.0
    top = lambda s: 41.0 - 5.0 * ((s - b.L / 2) / (b.L / 2)) ** 2 if 0 <= s <= b.L else 36.0 - (-s if s < 0 else s - b.L) * .036
    for s in (0.0, b.L):
        b.box(st, s - 9, s + 9, -21.5, 21.5, -3, 6)
        b.box(st, s - 8.2, s + 8.2, -20.6, 20.6, 6, 7)
        # three shafts, closed by two pointed arches
        shaft = ((-20.0, -15.2), (-3.0, 3.0), (15.2, 20.0))
        for t0, t1 in shaft:
            b.box(st, s - 7.6, s + 7.6, t0, t1, 7, 36)
            b.box(st, s - 6.6, s + 6.6, t0 + .3, t1 - .3, 36, 72.2)
            for sg in (-1, 1):
                b.box(st, s + sg * 7.0 - .7, s + sg * 7.0 + .7, (t0 + t1) / 2 - 1.3, (t0 + t1) / 2 + 1.3, 36, 72)      # buttress
        b.box(st, s - 7.4, s + 7.4, -20, 20, 31, 34.2)
        for t0, t1 in ((-15.5, -2.7), (2.7, 15.5)):
            c, r, z0, z1, n = (t0 + t1) / 2, (t1 - t0) / 2, 56.0, 72.0, 10
            pt = [(-r + r * i / n, z0 + (z1 - z0 - 1.5) * math.sin(math.acos(max(-1, min(1, 1 - i / n))) * .98) ** 1.0 * 1.0) for i in range(n + 1)]
            pt += [(-x, z) for x, z in pt[-2::-1]]
            for (x0, h0), (x1, h1) in zip(pt, pt[1:]):
                for sg in (-1, 1):
                    b.m.poly(st, [b.p(s + sg * 6.6, c + x0, h0), b.p(s + sg * 6.6, c + x1, h1), b.p(s + sg * 6.6, c + x1, z1), b.p(s + sg * 6.6, c + x0, z1)], b.v(sg, 0, 0.0))
                l = math.hypot(x1 - x0, h1 - h0)
                b.m.poly(st, [b.p(s - 6.6, c + x0, h0), b.p(s - 6.6, c + x1, h1), b.p(s + 6.6, c + x1, h1), b.p(s + 6.6, c + x0, h0)], b.v(0, (h1 - h0) / l, -(x1 - x0) / l))
        b.box(st, s - 6.6, s + 6.6, -20, 20, 72, 78)
        b.box(st, s - 7.8, s + 7.8, -21, 21, 78, 80)
        b.box(st, s - 8.6, s + 8.6, -21.8, 21.8, 80, 81.6)
        b.box(st, s - 6.8, s + 6.8, -20.2, 20.2, 81.6, 84.3)
    deck(b, 284, top, w, "lm_bridgeroad", "lm_bridgetan", 5.2, rows=(-1, -.34, .34, 1))
    for i in range(int((b.L + 568) / 30)):           # the wooden walk above the roads
        s = -284 + 30 * i
        b.m.poly("lm_bridgewood", [b.p(s, -2.4, top(s) + 5.4), b.p(s + 30, -2.4, top(s + 30) + 5.4), b.p(s + 30, 2.4, top(s + 30) + 5.4), b.p(s, 2.4, top(s) + 5.4)], UP)
        b.m.poly("lm_bridgetan", [b.p(s, -2.4, top(s) + 5.1), b.p(s + 30, -2.4, top(s + 30) + 5.1), b.p(s + 30, 2.4, top(s + 30) + 5.1), b.p(s, 2.4, top(s) + 5.1)], DOWN)
    cables(b, 284, 82.0, 43.5, top, 0, (-12.8, -4.4, 4.4, 12.8), .42, "lm_bridgecable", 6.0, [18 + 9 * i for i in range(12)])
    for s in (-284, b.L + 284):
        b.box(st, s - 20, s + 20, -18, 18, -3, top(s) - 1.2)
    return b


def steel(A, B, high, side, wide, col, legs, truss, clear, low, ts, arch):
    b = Span(A, B)
    top = lambda s: clear + 4 - 3.5 * ((s - b.L / 2) / (b.L / 2)) ** 2 if 0 <= s <= b.L else clear + .5 - (-s if s < 0 else s - b.L) * .034
    for s in (0.0, b.L):
        b.box("lm_bridgestone", s - 12, s + 12, -wide / 2 - 7, wide / 2 + 7, -3, 7)
        z = [7, 24, clear - 3, clear + truss + 6, (clear + truss + 6 + high) / 2 + 2, high]
        for t in legs:
            for sg in (-1, 1):
                for (z0, z1) in zip(z, z[1:]):
                    f = lambda q: sg * (5.2 - 3.4 * (q - 7) / (high - 7))
                    b.bar(col, (s + f(z0), t, z0), (s + f(z1), t, z1), 1.5, 1.9)
            for (z0, z1) in zip(z, z[1:]):
                g = lambda q: 5.2 - 3.4 * (q - 7) / (high - 7)
                b.bar(col, (s - g(z0), t, z0), (s + g(z1), t, z1), .5)
                b.bar(col, (s + g(z0), t, z0), (s - g(z1), t, z1), .5)
                b.bar(col, (s - g(z1), t, z1), (s + g(z1), t, z1), .8)
        for t0, t1 in zip(legs, legs[1:]):           # between the legs: crosses, and an arch or a gate over the road
            for i, (z0, z1) in enumerate(zip(z, z[1:])):
                if i == 2:
                    continue
                for sg in (-1, 1):
                    g = 5.2 - 3.4 * ((z0 + z1) / 2 - 7) / (high - 7)
                    b.bar(col, (s + sg * g, t0, z0), (s + sg * g, t1, z1), .6)
                    b.bar(col, (s + sg * g, t1, z0), (s + sg * g, t0, z1), .6)
                    b.bar(col, (s + sg * g, t0, z1), (s + sg * g, t1, z1), 1.0, 1.6)
                    b.bar(col, (s + sg * g, t0, z0), (s + sg * g, t1, z0), 1.0, 1.6)
        b.box(col, s - 3.4, s + 3.4, legs[0] - 2, legs[-1] + 2, high, high + 1.6)
        for t in ts if arch else legs:
            turned(b.m, col, [(1.7, high + 1.6), (1.7, high + 3.4), (.9, high + 4.2), (.9, high + 5), (.05, high + 6.6)], 10, 0, *b.p(s, t, 0)[:2])
    deck(b, side, top, wide, "lm_bridgeroad", col, truss, rows=(-1, -.36, .36, 1))
    cables(b, side, high + .8, low, top, truss if truss > 8 else 0, ts, .55, "lm_bridgecable" if not arch else col, 6.0)
    for s in (-side, b.L + side):
        b.box("lm_bridgestone", s - 22, s + 22, -wide / 2 - 3, wide / 2 + 3, -3, top(s) - 1.2)
    if side < 200:                                   # the side spans of the Williamsburg Bridge stand on steel legs of their own
        for q in (side * .5,):
            for s in (-q, b.L + q):
                for t in (-wide / 2 + 1, wide / 2 - 1):
                    b.bar(col, (s, t, -2), (s, t, top(s) - 1.5), 2.2)
    return b


def liberty():
    """Copper figure of 46 m on a stone pedestal and an eleven-pointed fort: 93 m from the ground to the torch."""
    m, c, st = Mesh(), "lm_copper", "lm_bridgestone"
    star = [((58 if i % 2 else 42) * math.cos(math.pi * i / 11), (58 if i % 2 else 42) * math.sin(math.pi * i / 11)) for i in range(22)]
    for r in runs(star, 1):
        r.quad(m, st, 0, r.w, -6, 10)
    cap(m, "lm_roof", star, 10)
    for h, z0, z1 in ((14.0, 10, 17), (10.2, 17, 20), (9.4, 20, 38), (10.4, 38, 41), (8.6, 41, 45), (6.6, 45, 47)):
        for r in runs(rect(-h, h, -h, h)):
            r.quad(m, st, 0, r.w, z0, z1)
        cap(m, st, rect(-h, h, -h, h), z1)
    for r in runs(rect(-9.42, 9.42, -9.42, 9.42)):
        for i in range(4):
            r.quad(m, "lm_dark", 3.2 + 3.6 * i, 5.2 + 3.6 * i, 26, 36)
    # she looks to the south-east; the gown is a body of rings with folds
    look = math.radians(28)
    n, body = 40, [(5.6, 4.7, 47), (5.2, 4.4, 52), (4.6, 4.0, 60), (4.3, 3.7, 66), (4.2, 3.4, 70), (4.4, 3.1, 74), (4.3, 2.9, 77.5), (3.4, 2.4, 80), (1.5, 1.4, 81.2), (1.15, 1.15, 82.6)]

    def ring(a, b, z, k):
        out = []
        for i in range(n):
            t = 2 * math.pi * i / n
            f = 1 + k * (.09 * math.sin(9 * t + z * .06) + .05 * math.sin(17 * t - z * .11))
            x, y = b * math.cos(t) * f, a * math.sin(t) * f
            out.append((x * math.cos(look) - y * math.sin(look), x * math.sin(look) + y * math.cos(look), z))
        return out
    rs = [ring(a, b, z, max(0, min(1, (80 - z) / 20))) for a, b, z in body]
    for p, q in zip(rs, rs[1:]):
        for i in range(n):
            j = (i + 1) % n
            for tri in ((p[i], p[j], q[j]), (p[i], q[j], q[i])):
                mx, my = (tri[0][0] + tri[1][0] + tri[2][0]) / 3, (tri[0][1] + tri[1][1] + tri[2][1]) / 3
                u, v = [tri[1][k] - tri[0][k] for k in range(3)], [tri[2][k] - tri[0][k] for k in range(3)]
                nn = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                if nn[0] * nn[0] + nn[1] * nn[1] + nn[2] * nn[2] < 1e-12:
                    continue
                m.poly(c, list(tri), unit(nn if nn[0] * mx + nn[1] * my + nn[2] * .01 > 0 else tuple(-k for k in nn)))
    w = lambda f, r, z: (f * math.cos(look) - r * math.sin(look), f * math.sin(look) + r * math.cos(look), z)      # f forward, r to her left
    s = Span((0, 0), (1, 0))
    s.m, s.p, s.v = m, lambda *q: q, lambda *q: q

    def limb(P, Q, r0, r1, k=10):
        d = unit(tuple(Q[i] - P[i] for i in range(3)))
        x = unit((-d[1] or 1e-6, d[0], 0.0))
        y = (d[1] * x[2] - d[2] * x[1], d[2] * x[0] - d[0] * x[2], d[0] * x[1] - d[1] * x[0])
        o = lambda O, r, i: tuple(O[j] + r * (x[j] * math.cos(2 * math.pi * i / k) + y[j] * math.sin(2 * math.pi * i / k)) for j in range(3))
        for i in range(k):
            c0 = 2 * math.pi * (i + .5) / k
            m.poly(c, [o(P, r0, i), o(P, r0, i + 1), o(Q, r1, i + 1), o(Q, r1, i)], tuple(x[j] * math.cos(c0) + y[j] * math.sin(c0) for j in range(3)))
    hx, hy = w(.3, 0, 0)[:2]
    turned(m, c, [(.9, 82), (1.35, 83.2), (1.6, 84.6), (1.55, 86), (1.1, 87.2), (.05, 87.7)], 16, 0, hx, hy)       # head
    turned(m, c, [(1.65, 85.9), (1.95, 86.2), (1.95, 86.8), (1.6, 87)], 20, 0, hx, hy)                              # diadem
    for i in range(7):
        t = look + math.radians(-78 + 26 * i)
        limb((hx + 1.7 * math.cos(t), hy + 1.7 * math.sin(t), 86.6), (hx + 4.3 * math.cos(t), hy + 4.3 * math.sin(t), 88.4), .28, .03, 6)
    limb(w(.2, -3.3, 78.2), w(.5, -4.3, 84.5), 1.35, 1.0)
    limb(w(.5, -4.3, 84.5), w(.7, -4.0, 89.6), 1.0, .55)
    tx, ty = w(.7, -4.0, 0)[:2]
    turned(m, c, [(.35, 88.6), (.45, 89.8), (1.5, 90.2), (1.5, 90.9), (.6, 91.0)], 14, 0, tx, ty)
    turned(m, "lm_flame", [(.55, 91), (.85, 91.7), (.5, 92.5), (.05, 93.2)], 10, 0, tx, ty)
    limb(w(.4, 3.5, 77.6), w(1.5, 4.5, 73.2), 1.3, .95)
    limb(w(1.5, 4.5, 73.2), w(3.6, 3.4, 73.6), .95, .5)
    s.bar(c, w(3.1, 3.9, 71.2), w(3.6, 3.2, 77.6), 2.6, .5)                                                         # the tablet
    return m


def main():
    a, d = PA.Area("east_village"), json.load(open(os.path.join(ROOT, "SourceData", "bridges.json")))
    sea = -a.z0
    mean = lambda x, y: min(([sum(p[i] for p in w["line"][:-1]) / (len(w["line"]) - 1) for i in (0, 1)] for w in d["support pylon"]), key=lambda p: math.dist(p, (x, y)))
    f = os.path.join(OUT, "landmarks.json")
    facts = json.load(open(f))
    made = {"brooklyn_bridge": brooklyn(mean(364, 2518), mean(830, 2660)),
            "manhattan_bridge": steel(mean(780, 2086), mean(1131, 2359), 98.0, 221, 36.5, "lm_bridgeblue", (-15.5, -5.2, 5.2, 15.5), 7.4, 41.5, 52.0, (-15.5, -5.2, 5.2, 15.5), True),
            "williamsburg_bridge": steel(mean(1721, 827), mean(2205, 764), 94.0, 182, 36.0, "lm_bridgegrey", (-13.5, -5.0, 5.0, 13.5), 12.0, 41.5, 57.0, (-13.5, -5.0, 5.0, 13.5), False)}
    todo = {k: (b.m, b.mid, "span %.0f m" % b.L) for k, b in made.items()}
    todo["liberty"] = (liberty(), a.loc(-74.04450, 40.68925), "")
    for k, (m, at, note) in todo.items():
        m.save(os.path.join(OUT, k + ".obj"))
        z = 0 if k != "liberty" else 2.0
        facts[k] = dict(at=[round(v, 1) for v in at], ground=round(sea + z, 2), top=round(max(p[2] for q in m.faces.values() for g in q for p in g[0]), 1), bin=None, mats=sorted(m.faces))
        print("%-20s %6d triangles, top %.1f m, %s at %s, water at %.1f" % (k, m.count, facts[k]["top"], note, facts[k]["at"], sea))
    json.dump(facts, open(f, "w"), indent=1)


main()
