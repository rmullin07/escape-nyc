"""Benches where the map says they are, and low iron fences round the lawns.

    python -I plan_parks.py <area> [more areas]

Run after plan_streets.py; it only replaces its own entries, so it is safe on a finished plan.
Adds "bench" and "rail" to the "props" of each cell, writes SourceAssets/Kit/SM_Sig_bench.obj and
SM_Sig_rail.obj (park_kit.py imports them), and Saved/parks_<area>.txt with the cells that got any.
"""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from green import Green, Segs, inside
from meshlib import Mesh
from plan_streets import box, tube

KIT, SAVED = os.path.join(HERE, "..", "..", "SourceAssets", "Kit"), os.path.join(HERE, "..", "..", "Saved")
MINE, PANEL, STEP = ("bench", "rail"), 1.5, 2.0
ROADS = {"residential": 4.0, "tertiary": 5.0, "secondary": 6.0, "primary": 7.0, "trunk": 8.0, "motorway": 8.0, "unclassified": 3.5}


def bench():
    """A wooden slat bench with iron ends, 1.8 m long. The sitter faces +Y."""
    m = Mesh()
    for i in range(5):
        y = -.17 + i * .1
        box(m, "bench_wood", -.9, .9, y - .04, y + .04, .42, .455)
    for i in range(4):
        z = .54 + i * .1
        y = -.225 - i * .025
        box(m, "bench_wood", -.9, .9, y - .018, y + .018, z - .035, z + .035)
    for x in (-.8, 0, .8):
        box(m, "bench_iron", x - .025, x + .025, -.2, .24, .385, .42)
        box(m, "bench_iron", x - .025, x + .025, .18, .23, 0, .385)
        tube(m, "bench_iron", (x, -.26, 0), (x, -.2, .42), .026, .026, 6)
        tube(m, "bench_iron", (x, -.225, .42), (x, -.33, .9), .024, .02, 6)
        if x:
            box(m, "bench_iron", x - .03, x + .03, -.24, .23, .62, .645)
            box(m, "bench_iron", x - .02, x + .02, .19, .23, .42, .62)
    return m


def rail():
    """One panel of low iron fence along X, PANEL long, with a post at its start."""
    m, h = Mesh(), PANEL / 2
    box(m, "bench_iron", -h - .025, -h + .025, -.025, .025, -.3, .92)
    for z in (.12, .72):
        box(m, "bench_iron", -h, h, -.012, .012, z, z + .035)
    n = 11
    for i in range(1, n):
        x = -h + PANEL * i / n
        box(m, "bench_iron", x - .008, x + .008, -.008, .008, .05, .82)
    return m


def outlines(lawn, cells, level=.35):
    """Lines along the inside of every lawn edge in these cells, as lists of points."""
    n, links = int(P.CELL / STEP), collections.defaultdict(list)
    for k in cells:
        i, j = map(int, k.split("_"))
        x0, y0 = i * P.CELL, j * P.CELL
        if not any(b[0] < x0 + P.CELL and b[2] > x0 and b[1] < y0 + P.CELL and b[3] > y0 for _, b in lawn.polys):
            continue
        for a in range(n):
            for b in range(n):
                q = [(x0 + (a + u) * STEP, y0 + (b + v) * STEP) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                f = [lawn.value(*p) - level for p in q]
                if max(f) <= 0 or min(f) > 0:
                    continue
                for t in ((0, 1, 2), (0, 2, 3)):
                    hit = []
                    for m in range(3):
                        u, v = sorted((t[m], t[(m + 1) % 3]), key=lambda c: q[c])
                        if (f[u] > 0) != (f[v] > 0):
                            w = f[u] / (f[u] - f[v])
                            hit.append((round(q[u][0] + (q[v][0] - q[u][0]) * w, 3), round(q[u][1] + (q[v][1] - q[u][1]) * w, 3)))
                    if len(hit) == 2 and hit[0] != hit[1]:
                        links[hit[0]].append(hit[1])
                        links[hit[1]].append(hit[0])
    used, out = set(), []
    for s in sorted(links, key=lambda p: (len(links[p]) == 2, p)):       # open ends first, then rings
        if s in used:
            continue
        line = [s]
        used.add(s)
        while True:
            nxt = [p for p in links[line[-1]] if p not in used]
            if not nxt:
                break
            line.append(nxt[0])
            used.add(nxt[0])
        if len(line) > 2 and line[0] in links[line[-1]]:
            line.append(line[0])
        out.append(line)
    return out


def walk(line, step):
    """Points about step apart along a line, corners rounded off by at most one panel."""
    total = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
    n = round(total / step)
    if n < 3:
        return []
    out, want, run = [line[0]], total / n, 0.0
    for p, q in zip(line, line[1:]):
        w = math.dist(p, q)
        while len(out) < n and run + w >= want * len(out):
            t = (want * len(out) - run) / w
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        run += w
    return out + [line[-1]]


def main(name):
    a = P.Area(name)
    plan = os.path.join(a.src, "plan")
    own = P.placed(name)
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    for c in cells.values():
        c["props"] = [q for q in c.get("props", []) if q[0] not in MINE]
    lawn, n, skip = Green(a), collections.Counter(), collections.Counter()
    paths, roads = Segs(), Segs()
    high = Segs()                                    # raised walks such as the High Line are not built
    for e in a.osm:
        t = e.get("tags", {})
        if e["type"] != "way" or "highway" not in t:
            continue
        g = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
        for p, q in zip(g, g[1:]):
            if t.get("bridge", "no") != "no" or str(t.get("layer", "0")).lstrip("-") not in ("", "0"):
                high.add(p, q)
            elif t["highway"] in ROADS:
                roads.add(p, q, ROADS[t["highway"]])
            elif t["highway"] in ("footway", "path", "pedestrian", "steps", "cycleway"):
                paths.add(p, q)
    walls = collections.defaultdict(list)
    for k, c in list(cells.items()) + list(P.around(a, cells).items()):
        for s in c["shells"]:
            r = [tuple(p) for p in s["ring"]]
            xs, ys = [p[0] for p in r], [p[1] for p in r]
            for i in range(math.floor(min(xs) / 16), math.floor(max(xs) / 16) + 1):
                for j in range(math.floor(min(ys) / 16), math.floor(max(ys) / 16) + 1):
                    walls[(i, j)].append(r)
    indoors = lambda x, y: any(inside(x, y, r) for r in walls[(math.floor(x / 16), math.floor(y / 16))])

    def put(kind, x, y, yaw, sx=1.0, up=.15):
        k = "%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL))
        if k in cells:
            cells[k]["props"].append([kind] + [round(v, 3) for v in (x, y, a.ground.at(x, y) - a.z0 + up, yaw % 360, sx, 1.0, 1.0, 1.0)])
            n[kind] += 1

    def away(f, x, y, d=.6):
        """Direction in which f grows, or None where it is flat."""
        g = (f(x + d, y) - f(x - d, y), f(x, y + d) - f(x, y - d))
        w = math.hypot(*g)
        return (g[0] / w, g[1] / w) if w > .25 * d else None
    seen = set()
    for e in a.osm:
        t = e.get("tags", {})
        if e["type"] != "node" or t.get("amenity") != "bench" or e["id"] in seen:
            continue
        seen.add(e["id"])
        x, y = a.loc(e["lon"], e["lat"])
        if "%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL)) not in cells:
            continue
        if t.get("indoor", "no") != "no" or str(t.get("level", "0")) not in ("0", "") or str(t.get("layer", "0")) not in ("0", ""):
            skip["indoors or on another level"] += 1
        elif indoors(x, y):
            skip["inside a building"] += 1
        elif high.dist(x, y, 9) < 6:
            skip["on a raised walk"] += 1
        elif roads.dist(x, y) < .8:
            skip["on a road"] += 1
        elif lawn.shore and lawn.shore.value(x, y) < 1:
            skip["over the water"] += 1
        else:
            face = None
            try:                                     # degrees clockwise from north, the way a sitter looks
                h = math.radians(float(t["direction"]))
                p = a.loc(e["lon"] + math.sin(h) * 1e-4 / math.cos(math.radians(e["lat"])), e["lat"] + math.cos(h) * 1e-4)
                w = math.dist(p, (x, y))
                face = ((p[0] - x) / w, (p[1] - y) / w)
            except (KeyError, ValueError):
                pass
            if not face and .3 < paths.dist(x, y) < 5.9:             # look at the nearest path
                g = away(paths.dist, x, y, .25)
                face = g and (-g[0], -g[1])
            if not face:                             # or turn the back to the lawn
                g = away(lawn.value, x, y)
                face = g and (-g[0], -g[1])
            if not face:
                skip["no path or lawn near"] += 1
                continue
            on = lawn.value(x, y) > 0
            put("bench", x, y, math.degrees(math.atan2(-face[0], face[1])), up=.13 if on else .15)
    lines, metres = outlines(lawn, cells), 0.0
    for l in lines:
        q = walk(l, PANEL)
        if sum(math.dist(p, s) for p, s in zip(q, q[1:])) < 24:      # tiny patches are tree beds
            continue
        for p, s in zip(q, q[1:]):
            w = math.dist(p, s)
            if w < .5:
                continue
            x, y = (p[0] + s[0]) / 2, (p[1] + s[1]) / 2
            if indoors(x, y) or roads.dist(x, y) < .5:
                continue
            put("rail", x, y, math.degrees(math.atan2(s[1] - p[1], s[0] - p[0])), w / PANEL)
            metres += w
    got = []
    for k, c in cells.items():
        with open(os.path.join(plan, "cell_%s.json" % k), "w") as f:
            json.dump(c, f, separators=(",", ":"))
        if (not own or k in own) and any(q[0] in MINE for q in c["props"]):
            got.append(k)
    open(os.path.join(SAVED, "parks_%s.txt" % name), "w").write("\n".join(sorted(got)))
    print(name, dict(n), "fence %.1f km" % (metres / 1000), "| cells", len(got), "of", len(cells), "| left out", dict(skip))


if __name__ == "__main__":
    for nm, m in (("bench", bench()), ("rail", rail())):
        m.save(os.path.join(KIT, "SM_Sig_%s.obj" % nm))
        print(nm, m.count, "triangles")
    for nm in sys.argv[1:]:
        main(nm)
