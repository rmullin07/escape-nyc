"""Lawns: where mapped parks, gardens and grass are, minus paths, playgrounds, courts and buildings.

value(x, y) is about the distance in metres to the edge of the lawn, positive on grass. make_ground.py
turns it into a mesh with smooth edges, plan_props.py puts trees where it is well above zero.
"""
import collections
import json
import math
import os

BIN = 16.0
FAR = 6.0                                            # distances are only needed near an edge
PATHS = {"footway": 1.5, "path": 1.2, "steps": 1.5, "cycleway": 1.6, "pedestrian": 3.0, "service": 2.6, "track": 2.0,
         "residential": 5.0, "tertiary": 6.0, "secondary": 8.0, "primary": 9.0, "unclassified": 4.0, "trunk": 9.0, "motorway": 9.0, "motorway_link": 5.0, "living_street": 3.0}
HARD = ("playground", "pitch", "dog_park", "track", "swimming_pool", "fitness_station", "sports_centre")


class Segs:
    def __init__(self):
        self.g = collections.defaultdict(list)

    def add(self, p, q, r=0.0):
        n = int(math.dist(p, q) / BIN * 2) + 1
        for c in {(math.floor((p[0] + (q[0] - p[0]) * i / n) / BIN), math.floor((p[1] + (q[1] - p[1]) * i / n) / BIN)) for i in range(n + 1)}:
            self.g[c].append((p, q, r))

    def dist(self, x, y, far=FAR):
        best, i, j = far, math.floor(x / BIN), math.floor(y / BIN)
        for a in (i - 1, i, i + 1):
            for b in (j - 1, j, j + 1):
                for (px, py), (qx, qy), r in self.g.get((a, b), ()):
                    dx, dy = qx - px, qy - py
                    t = max(0.0, min(1.0, ((x - px) * dx + (y - py) * dy) / (dx * dx + dy * dy or 1e-9)))
                    best = min(best, math.hypot(px + dx * t - x, py + dy * t - y) - r)
        return best


def inside(x, y, r):
    c = False
    for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


class Green:
    def __init__(self, a):
        self.polys, self.hard, self.cut, self.edge = [], [], Segs(), Segs()
        top, seen = os.path.join(a.src, ".."), set()
        for s in a.others + [a.name]:
            f = os.path.join(top, s, "green.json")
            for e in json.load(open(f, encoding="utf-8")) if os.path.exists(f) else []:
                if e["id"] in seen or len(e.get("geometry", [])) < 4:
                    continue
                seen.add(e["id"])
                r = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
                if math.dist(r[0], r[-1]) > 1:       # not a closed outline
                    continue
                r, t = r[:-1], e["tags"]
                box = (min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r))
                bad = t.get("leisure") in HARD or t.get("natural") == "water" or "surface" in t and t["surface"] in ("asphalt", "concrete", "paving_stones", "artificial_turf")
                (self.hard if bad else self.polys).append((r, box))
                for p, q in zip(r, r[1:] + r[:1]):
                    (self.cut if bad else self.edge).add(p, q)
        for e in a.osm:
            t = e.get("tags", {})
            if e["type"] == "way" and t.get("highway") in PATHS and t.get("tunnel", "no") == "no":
                g = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
                for p, q in zip(g, g[1:]):
                    self.cut.add(p, q, PATHS[t["highway"]])
        for l in a.curb_lines:
            for p, q in zip(l, l[1:]):
                self.cut.add(p, q, 1.6)
        self.walls = Segs()
        for f in a.load("buildings"):
            g = f["geometry"]
            for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
                r = [a.loc(x, y) for x, y in poly[0]]
                box = (min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r))
                if any(b[0] < box[2] and b[2] > box[0] and b[1] < box[3] and b[3] > box[1] for _, b in self.polys):
                    self.hard.append((r, box))
                    for p, q in zip(r, r[1:]):
                        self.cut.add(p, q, .3)
        self.memo, self.shore = {}, None
        if os.path.exists(os.path.join(top, "..", "shore.json")):
            from shore import Shore                  # no grass on the seawall or in the river
            self.shore = Shore(a)

    def value(self, x, y):
        k = (round(x, 2), round(y, 2))
        if k not in self.memo:
            on = lambda ps: any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(x, y, r) for r, b in ps)
            if not on(self.polys):
                v = -self.edge.dist(x, y) - .4
            elif on(self.hard):
                v = -max(.05, self.cut.dist(x, y))   # a true distance on both sides keeps the edge straight
            else:
                # lines between two touching lawns also count as an edge: a narrow gap reads as a path
                v = min(self.edge.dist(x, y) - .4, self.cut.dist(x, y))
                if self.shore:
                    v = min(v, self.shore.value(x, y) - 2.0)
            self.memo[k] = v if abs(v) > 1e-3 else 1e-3
        return self.memo[k]

    def mesh(self, i, j, size, step=2.0):
        """Triangles of the lawn inside cell i, j as [(x, y), ...] polygons, anticlockwise."""
        x0, y0 = i * size, j * size
        if not any(b[0] < x0 + size and b[2] > x0 and b[1] < y0 + size and b[3] > y0 for _, b in self.polys):
            return
        n = int(size / step)
        for a in range(n):
            for b in range(n):
                q = [(x0 + (a + u) * step, y0 + (b + v) * step) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                f = [self.value(*p) for p in q]
                if max(f) <= 0:
                    continue
                for t in ((0, 1, 2), (0, 2, 3)):
                    out = []
                    for m in range(3):
                        p, s, fp, fs = q[t[m]], q[t[(m + 1) % 3]], f[t[m]], f[t[(m + 1) % 3]]
                        if fp > 0:
                            out.append(p)
                        if (fp > 0) != (fs > 0):
                            w = fp / (fp - fs)
                            out.append((p[0] + (s[0] - p[0]) * w, p[1] + (s[1] - p[1]) * w))
                    if len(out) > 2:
                        yield out
