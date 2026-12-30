"""The river edge: which ground is land, the seawall, and the piers. Heights are relative to the map origin.

value(x, y) is the distance to the shoreline in metres, positive on land, cut off at FAR.
"""
import json
import math
import os

from green import Segs, inside
from traffic import join

HERE = os.path.dirname(os.path.abspath(__file__))
FAR, BIN = 14.0, 64.0


def box(r):
    return min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r)


class Shore:
    def __init__(self, a):
        f = os.path.join(HERE, "..", "..", "SourceData", "shore.json")
        rows = json.load(open(f)) if os.path.exists(f) else []
        geo = lambda e: [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
        self.lines = join([geo(e) for e in rows if e["tags"].get("natural") == "coastline"])
        self.islands = [(l[:-1], box(l)) for l in self.lines if len(l) > 3 and math.dist(l[0], l[-1]) < 2]
        # the crossing test only needs the edges that share a row with the point
        self.rows = []
        for r, b in self.islands:
            g = {}
            for p, q in zip(r, r[1:] + r[:1]):
                for k in range(math.floor(min(p[1], q[1]) / BIN), math.floor(max(p[1], q[1]) / BIN) + 1):
                    g.setdefault(k, []).append((p, q))
            self.rows.append((g, b))
        self.s = Segs()
        for r, _ in self.islands:
            for p, q in zip(r, r[1:] + r[:1]):
                self.s.add(p, q)
        self.piers = []
        for e in rows:
            t = e["tags"]
            if t.get("man_made") != "pier" or t.get("bridge", "no") != "no":
                continue
            g = geo(e)
            if len(g) > 3 and math.dist(g[0], g[-1]) < 1:
                self.piers.append(g[:-1])
            elif len(g) > 1:                         # drawn as a line: give it 4 m of width
                for p, q in zip(g, g[1:]):
                    w = math.dist(p, q)
                    if w > 1:
                        o = (-(q[1] - p[1]) / w * 2, (q[0] - p[0]) / w * 2)
                        self.piers.append([(p[0] + o[0], p[1] + o[1]), (p[0] - o[0], p[1] - o[1]), (q[0] - o[0], q[1] - o[1]), (q[0] + o[0], q[1] + o[1])])
        self.memo = {}

    def land(self, x, y):
        for g, b in self.rows:
            if b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                c = False
                for (x1, y1), (x2, y2) in g.get(math.floor(y / BIN), ()):
                    if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                        c = not c
                if c:
                    return True
        return False

    def value(self, x, y):
        k = (round(x, 2), round(y, 2))
        if k not in self.memo:
            d = max(1e-3, min(FAR, self.s.dist(x, y, FAR)))
            self.memo[k] = d if self.land(x, y) else -d
        return self.memo[k]

    def touches(self, i, j, size):
        """'land', 'water' or 'edge' for a cell."""
        if any(True for p, q in self.near(i, j, size)):
            return "edge"
        return "land" if self.land((i + .5) * size, (j + .5) * size) else "water"

    def near(self, i, j, size):
        """Shoreline pieces inside a cell, cut at its borders."""
        x0, y0, x1, y1 = i * size, j * size, (i + 1) * size, (j + 1) * size
        for r, b in self.islands:
            if b[0] > x1 or b[2] < x0 or b[1] > y1 or b[3] < y0:
                continue
            for p, q in zip(r, r[1:] + r[:1]):
                if max(p[0], q[0]) < x0 or min(p[0], q[0]) > x1 or max(p[1], q[1]) < y0 or min(p[1], q[1]) > y1:
                    continue
                n = max(1, math.ceil(math.dist(p, q) / 4))
                for k in range(n):
                    u = (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)
                    v = (p[0] + (q[0] - p[0]) * (k + 1) / n, p[1] + (q[1] - p[1]) * (k + 1) / n)
                    m = ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)
                    if x0 <= m[0] < x1 and y0 <= m[1] < y1 and math.dist(u, v) > .01:
                        yield u, v

    def tile(self, x, y, step):
        """The land part of one square as polygons, anticlockwise."""
        q = [(x, y), (x + step, y), (x + step, y + step), (x, y + step)]
        f = [self.value(*p) for p in q]
        if min(f) > 0:
            return [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        res = []
        for t in ((0, 1, 2), (0, 2, 3)) if max(f) > 0 else ():
            out = []
            for m in range(3):
                p, s, fp, fs = q[t[m]], q[t[(m + 1) % 3]], f[t[m]], f[t[(m + 1) % 3]]
                if fp > 0:
                    out.append(p)
                if (fp > 0) != (fs > 0):
                    w = fp / (fp - fs)
                    out.append((p[0] + (s[0] - p[0]) * w, p[1] + (s[1] - p[1]) * w))
            if len(out) > 2:
                res.append(out)
        return res


def extra_cells(a, sh, have):
    """Land cells of this area that have neither buildings nor kerbs, such as riverside parks."""
    ar = json.load(open(os.path.join(a.src, "area.json")))
    r = [a.loc(x, y) for x, y in ((ar["west"], ar["south"]), (ar["east"], ar["south"]), (ar["east"], ar["north"]), (ar["west"], ar["north"]))]
    size, b, out = 128, box(r), []
    for i in range(math.floor(b[0] / size), math.floor(b[2] / size) + 1):
        for j in range(math.floor(b[1] / size), math.floor(b[3] / size) + 1):
            k = "%d_%d" % (i, j)
            if k not in have and inside((i + .5) * size, (j + .5) * size, r) and sh.touches(i, j, size) != "water":
                out.append(k)
    return out
