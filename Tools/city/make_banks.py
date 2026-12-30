"""The far river banks as a backdrop: land, bank wall and plain blocks on real footprints. Writes SourceAssets/City/SM_Bank_west.obj and _east.obj.

    python -I make_banks.py <any finished area>
Nobody can walk there yet. When a neighborhood across the river is really built, leave its blocks out here.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from make_ground import SEA, UP, triangulate
from meshlib import Mesh
from shore import Shore
from traffic import join

TOP, STEP, DEEP, TALL = SEA + 2.6, 32.0, 700.0, 35.0
BIN = 128.0


def number(s):
    m = re.match(r"\s*([\d.]+)", str(s or ""))
    return float(m.group(1)) if m and m.group(1).strip(".") else 0.0


class Banks:
    """Signed distance to the far shorelines, positive on their land. Manhattan and its small islands do not count."""
    def __init__(self, a, d, home):
        lines = join([[a.loc(*p) for p in l] for l in d["shore"]])
        self.g = {}
        for l in lines:
            m = l[len(l) // 2]
            if home.s.dist(*m, 5.0) < 4.0:           # one of the closed islands
                continue
            for p, q in zip(l, l[1:]):
                n = int(math.dist(p, q) / BIN * 2) + 1
                for c in {(math.floor((p[0] + (q[0] - p[0]) * i / n) / BIN), math.floor((p[1] + (q[1] - p[1]) * i / n) / BIN)) for i in range(n + 1)}:
                    self.g.setdefault(c, []).append((p, q))
        self.home, self.memo = home, {}

    def value(self, x, y):
        k = (round(x, 1), round(y, 1))
        if k in self.memo:
            return self.memo[k]
        i, j, best = math.floor(x / BIN), math.floor(y / BIN), None
        for ring in range(0, 14):
            for a in range(i - ring, i + ring + 1):
                for b in range(j - ring, j + ring + 1):
                    if max(abs(a - i), abs(b - j)) != ring:
                        continue
                    for p, q in self.g.get((a, b), ()):
                        dx, dy = q[0] - p[0], q[1] - p[1]
                        w = math.hypot(dx, dy) or 1e-9
                        t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / (w * w)))
                        d = math.hypot(p[0] + dx * t - x, p[1] + dy * t - y)
                        off = ((x - p[0]) * dy - (y - p[1]) * dx) / w      # how squarely the point faces this piece settles ties at corners
                        if best is None or d < best[0] - 1e-6 or d < best[0] + 1e-6 and abs(off) > abs(best[1]):
                            best = (d, off)
            if best and best[0] < ring * BIN:
                break
        # map ways keep land on their left; y points south here, so left is where this product is positive
        v = -2000.0 if best is None else best[0] if best[1] > 0 else -best[0]
        if v > 0 and self.home.land(x, y):
            v = -v
        self.memo[k] = v if abs(v) > 1e-3 else 1e-3
        return self.memo[k]


def main():
    a = P.Area(sys.argv[1])
    d = json.load(open(os.path.join(HERE, "..", "..", "SourceData", "banks.json")))
    home = Shore(a)
    b = Banks(a, d, home)
    big = max(home.islands, key=lambda q: abs(P.area(q[0])))[0]
    mid = lambda y: (lambda xs: sum(xs) / len(xs) if xs else 0.0)([p[0] for p in big if abs(p[1] - y) < 300])
    M = {"west": Mesh(), "east": Mesh()}
    side = lambda x, y: "west" if x < mid(round(y / 200) * 200) else "east"
    kept, spots, high = 0, [], 0
    for g, h, lv in d["buildings"]:
        r = [a.loc(*p) for p in g]
        if len(r) < 4 or math.dist(r[0], r[-1]) > .5:
            continue
        r = P.simplify(r[:-1], .6)
        if len(r) < 3 or abs(P.area(r)) < 40:
            continue
        r = r if P.area(r) > 0 else r[::-1]
        x, y = sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)
        t = number(h) or number(lv) * 3.3 or 10.0
        v = b.value(x, y)
        if v <= 0 or v > DEEP and t < TALL or t > 450:
            continue
        ts = triangulate(r)
        if ts is None:
            continue
        m = M[side(x, y)]
        for i in range(len(r)):
            p, q = r[i - 1], r[i]
            w = math.dist(p, q)
            m.poly("bank_wall", [(*p, TOP - .5), (*q, TOP - .5), (*q, TOP + t), (*p, TOP + t)], ((q[1] - p[1]) / w, -(q[0] - p[0]) / w, 0))
        for u in ts:
            m.poly("bank_roof", [(p[0], p[1], TOP + t) for p in u], UP)
        kept += 1
        high = max(high, t)
        spots.append((x, y))
    tiles = {(math.floor(x / STEP) + i, math.floor(y / STEP) + j) for x, y in spots for i in range(-9, 10) for j in range(-9, 10)}
    land = 0
    for i, j in tiles:
        q = [(i * STEP, j * STEP), ((i + 1) * STEP, j * STEP), ((i + 1) * STEP, (j + 1) * STEP), (i * STEP, (j + 1) * STEP)]
        f = [b.value(*p) for p in q]
        if max(f) <= 0:
            continue
        m = M[side(*q[0])]
        for t in ((0, 1, 2), (0, 2, 3)):
            out, cut = [], []
            for n in range(3):
                p, s, fp, fs = q[t[n]], q[t[(n + 1) % 3]], f[t[n]], f[t[(n + 1) % 3]]
                if fp > 0:
                    out.append(p)
                if (fp > 0) != (fs > 0):
                    w = fp / (fp - fs)
                    c = (p[0] + (s[0] - p[0]) * w, p[1] + (s[1] - p[1]) * w)
                    out.append(c)
                    cut.append((c, p if fp > 0 else s))
            if len(out) < 3 or abs(P.area(out)) < 1e-3:
                continue
            land += abs(P.area(out))
            for n in range(1, len(out) - 1):
                m.poly("bank_land", [(*out[0], TOP), (*out[n], TOP), (*out[n + 1], TOP)], UP)
            if len(cut) == 2 and math.dist(cut[0][0], cut[1][0]) > .01:
                (p, dry), (s, _) = cut
                w = math.dist(p, s)
                o = ((s[1] - p[1]) / w, -(s[0] - p[0]) / w)
                if (dry[0] - p[0]) * o[0] + (dry[1] - p[1]) * o[1] > 0:
                    o = (-o[0], -o[1])
                m.poly("bank_land", [(*p, SEA - 2), (*s, SEA - 2), (*s, TOP), (*p, TOP)], (*o, 0))
    for k, m in M.items():
        f = os.path.join(HERE, "..", "..", "SourceAssets", "City", "SM_Bank_%s.obj" % k)
        m.save(f)
        print(k, "triangles", m.count, "%.1f MB" % (os.path.getsize(f) / 1e6))
    print("buildings %d, tallest %.0f m | land %.1f km2" % (kept, high, land / 1e6))
    print("checks: St Marks %.0f (must be below 0), mid Hudson %.0f (below 0), Hoboken %.0f (above 0), Williamsburg %.0f (above 0)" % (
        b.value(0, 0), b.value(*a.loc(-74.018, 40.735)), b.value(*a.loc(-74.031, 40.742)), b.value(*a.loc(-73.960, 40.715))))


if __name__ == "__main__":
    main()
