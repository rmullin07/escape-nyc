"""Add crosswalk paint and traffic lights to a finished plan, where the map says they are.

    python -I plan_streets.py <area>

Run after plan_props.py. Adds zebra bars, vehicle signals (sig_*) and pedestrian signals
(ped_*) to the "props" of each cell, and writes SourceAssets/Kit/SM_Sig_*.obj and
SourceData/areas/<area>/crossings.json for the people who cross.
All lights follow the clock in traffic.py; the material in street_kit.py does the timing.
"""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from meshlib import Mesh, UP
from traffic import WIDE, kind, lines

OUT = os.path.join(HERE, "..", "..", "SourceAssets", "Kit")
MINE = ("zebra", "sig_", "ped_", "line_")


def box(m, mat, x0, x1, y0, y1, z0, z1):
    for x, n in ((x0, (-1, 0, 0)), (x1, (1, 0, 0))):
        m.poly(mat, [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], n)
    for y, n in ((y0, (0, -1, 0)), (y1, (0, 1, 0))):
        m.poly(mat, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], n)
    for z, n in ((z0, (0, 0, -1)), (z1, UP)):
        m.poly(mat, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], n)


def tube(m, mat, a, b, r0, r1, n=10):
    """Round bar from a to b."""
    d = [q - p for p, q in zip(a, b)]
    l = math.sqrt(sum(v * v for v in d))
    d = [v / l for v in d]
    h = (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)
    u = [d[1] * h[2] - d[2] * h[1], d[2] * h[0] - d[0] * h[2], d[0] * h[1] - d[1] * h[0]]
    k = math.sqrt(sum(v * v for v in u))
    u = [v / k for v in u]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    at = lambda c, r, i: tuple(c[j] + r * (u[j] * math.cos(2 * math.pi * i / n) + v[j] * math.sin(2 * math.pi * i / n)) for j in range(3))
    for i in range(n):
        o = [u[j] * math.cos(2 * math.pi * (i + .5) / n) + v[j] * math.sin(2 * math.pi * (i + .5) / n) for j in range(3)]
        m.poly(mat, [at(a, r0, i), at(a, r0, i + 1), at(b, r1, i + 1), at(b, r1, i)], o)


def head(m, x, y, z, k):
    """Three-light head facing +X, its middle at z."""
    box(m, "sig_case", x - .1, x + .1, y - .17, y + .17, z - .53, z + .53)
    for i, c in enumerate(("red", "amber", "green")):
        cz = z + .34 - .34 * i
        m.poly("sig_%s_%s" % (c, k), [(x + .105, y + .13 * math.cos(q * math.pi / 8), cz + .13 * math.sin(q * math.pi / 8)) for q in range(16)], (1, 0, 0))
        for q in range(9):                           # visor over each light
            p0, p1 = math.pi * q / 9, math.pi * (q + 1) / 9
            a, b = (y + .15 * math.cos(p0), cz + .15 * math.sin(p0)), (y + .15 * math.cos(p1), cz + .15 * math.sin(p1))
            o = (0, math.cos((p0 + p1) / 2), math.sin((p0 + p1) / 2))
            for s in (1, -1):
                m.poly("sig_case", [(x + .1, *a), (x + .1, *b), (x + .3, *b), (x + .3, *a)], tuple(s * v for v in o))


def mast(k, arm):
    m = Mesh()
    tube(m, "sig_pole", (0, 0, 0), (0, 0, .5), .16, .13)
    tube(m, "sig_pole", (0, 0, .5), (0, 0, 6.3), .1, .075)
    tube(m, "sig_pole", (0, 0, 5.5), (0, arm, 6.1), .06, .035)
    tube(m, "sig_pole", (0, 0, 4.7), (0, arm * .45, 5.76), .025, .025, 6)
    head(m, .14, arm - .1, 5.55, k)
    tube(m, "sig_pole", (.1, arm - .1, 6.05), (.1, arm - .1, 6.12), .03, .03, 6)
    head(m, .22, 0, 3.4, k)
    return m


def walker(k):
    m = Mesh()
    tube(m, "sig_pole", (0, 0, 0), (0, 0, 2.95), .055, .055, 8)
    box(m, "sig_case", .06, .24, -.21, .21, 2.35, 2.8)
    m.poly("sig_hand_" + k, [(.245, -.18, 2.4), (.245, -.01, 2.4), (.245, -.01, 2.75), (.245, -.18, 2.75)], (1, 0, 0))
    m.poly("sig_walk_" + k, [(.245, .01, 2.4), (.245, .18, 2.4), (.245, .18, 2.75), (.245, .01, 2.75)], (1, 0, 0))
    return m


def hit(p, q, o):
    """Point where segment pq crosses polyline o, with o's direction there."""
    for a, b in zip(o, o[1:]):
        d = (q[0] - p[0]) * (b[1] - a[1]) - (q[1] - p[1]) * (b[0] - a[0])
        if abs(d) < 1e-9:
            continue
        s = ((a[0] - p[0]) * (b[1] - a[1]) - (a[1] - p[1]) * (b[0] - a[0])) / d
        t = ((a[0] - p[0]) * (q[1] - p[1]) - (a[1] - p[1]) * (q[0] - p[0])) / d
        if 0 <= s <= 1 and 0 <= t <= 1:
            w = math.dist(a, b)
            return (p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s), ((b[0] - a[0]) / w, (b[1] - a[1]) / w)


def lanes(roads, curbs, cross, put):
    """Dashed lane lines, and a double yellow line between two directions. Side streets with one lane get none."""
    every = collections.defaultdict(list)            # all road points, to find junctions, also those without lights
    for m, _, l, _ in roads:
        for p, q in zip(l, l[1:]):
            n = max(1, int(math.dist(p, q) / 3))
            for i in range(n):
                x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
                every[(math.floor(x / 24), math.floor(y / 24))].append((x, y, m, (q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) if math.dist(p, q) > .01 else (x, y, m, 1, 0))
    seen = {}
    for li, (m, one, l, k) in enumerate(roads):
        run = 0.0
        for p, q in zip(l, l[1:]):
            w = math.dist(p, q)
            if w < .05:
                continue
            t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
            o = (-t[1], t[0])
            s = -run % 3.0
            while s < w:
                x, y, at = p[0] + t[0] * s, p[1] + t[1] * s, round((run + s) / 3.0)
                s += 3.0
                g = (math.floor(x / 24), math.floor(y / 24))
                if any(n != m and abs(tx * t[0] + ty * t[1]) < .8 and math.hypot(px - x, py - y) < 17 for i in (-1, 0, 1) for j in (-1, 0, 1) for px, py, n, tx, ty in every[(g[0] + i, g[1] + j)]):
                    continue                         # a junction
                if any(math.dist(c["c"], (x, y)) < 5.5 for c in cross if abs(c["c"][0] - x) < 6 and abs(c["c"][1] - y) < 6):
                    continue
                a, b = curbs.ray((x, y), (-o[0], -o[1]), 22), curbs.ray((x, y), o, 22)
                if a is None or b is None or a + b < 11.5:
                    continue
                mid, wide = (b - a) / 2, a + b
                if one and abs(mid) > 3 or not one and abs(mid) > 4:
                    continue                         # an island or a mapping gap: leave it plain
                yaw = math.atan2(t[1], t[0])
                spot = (round(x / 3), round(y / 3), one)
                if not one:
                    if seen.get(spot, li) != li:
                        continue                     # the same road read the other way
                    for i in (-1, 0, 1):
                        for j in (-1, 0, 1):
                            seen.setdefault((spot[0] + i, spot[1] + j, one), li)
                    for d in (-.14, .14):
                        put("line_yellow", x + o[0] * d, y + o[1] * d, 0, yaw, 3.0, .11)
                if at % 4 == 0:
                    n = 2 * max(1, round((wide - 5.0) / 3.3 / 2))          # an even number, as the traffic drives beside the middle
                    for i in range(1, n):
                        d = (i - n / 2) * 3.4
                        if (one or i != n / 2) and -a + 2.2 < d < b - 2.2:
                            put("zebra", x + o[0] * d, y + o[1] * d, 0, yaw, 3.0, .11)
            run += w


def main():
    a = P.Area(sys.argv[1])
    for n, m in (("zebra", Mesh()), ("line_yellow", Mesh()), ("sig_avenue", mast("a", 5.6)), ("sig_street", mast("s", 3.3)), ("ped_avenue", walker("a")), ("ped_street", walker("s"))):
        if n in ("zebra", "line_yellow"):
            box(m, "paint" if n == "zebra" else "paint_yellow", -.5, .5, -.5, .5, -.03, .007)
        m.save(os.path.join(OUT, "SM_Sig_%s.obj" % n))
    plan = os.path.join(a.src, "plan")
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    for c in cells.values():
        c["props"] = [q for q in c.get("props", []) if not q[0].startswith(MINE)]
    curbs, n, walls = P.Grid(8.0), collections.Counter(), P.Grid(8.0)
    for c in list(cells.values()) + list(P.around(a, cells).values()):
        for s in c["shells"]:
            for p, q in zip(s["ring"], s["ring"][1:] + s["ring"][:1]):
                walls.add_seg(tuple(p), tuple(q), 0)

    def touches(q):
        """A parked car, 4.8 x 1.9 m, that reaches into a building."""
        t = math.radians(q[4])
        return any(walls.ray((q[1], q[2]), (math.cos(t + d), math.sin(t + d)), r) is not None for d, r in ((0, 2.6), (math.pi, 2.6), (math.pi / 2, 1.2), (-math.pi / 2, 1.2), (.38, 2.7), (-.38, 2.7), (math.pi - .38, 2.7), (math.pi + .38, 2.7)))
    for c in cells.values():
        was = len(c["props"])
        c["props"] = [q for q in c["props"] if not q[0].startswith("car_") or not touches(q)]
        n["cars taken out of walls"] += was - len(c["props"])
    for l in a.curb_lines:
        for p, q in zip(l, l[1:]):
            curbs.add_seg(p, q, 0)
    z = lambda x, y: a.ground.at(x, y) - a.z0

    def put(name, x, y, up, yaw, sx=1.0, sy=1.0):
        k = "%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL))
        if k in cells:
            q = [name] + [round(v, 3) for v in (x, y, z(x, y) + up, math.degrees(yaw) % 360, sx, sy, 1.0, 1.0)]
            if name in ("zebra", "line_yellow"):     # paint follows the slope along its length
                ex, ey = math.cos(yaw) * sx / 2, math.sin(yaw) * sx / 2
                a, b = z(x - ex, y - ey), z(x + ex, y + ey)
                q[3] = round((a + b) / 2 + up, 3)
                q.append(round(math.degrees(math.atan2(b - a, sx)), 2))
            cells[k]["props"].append(q)
            n[name] += 1
    roads = [(m, one, l, kind(l)) for m, one, l in lines(a) if len(l) > 1 and sum(math.dist(p, q) for p, q in zip(l, l[1:])) > 40]
    lights = [a.loc(e["lon"], e["lat"]) for e in a.osm if e["type"] == "node" and e.get("tags", {}).get("highway") == "traffic_signals"]
    # where roads of different kind meet, with the driving direction
    joints = []
    for m, one, l, k in roads:
        for m2, _, o, k2 in roads:
            if k2 == k or m2 == m:
                continue
            for p, q in zip(l, l[1:]):
                h = hit(p, q, o)
                if h and any(math.dist(h[0], s) < 26 for s in lights):
                    w = math.dist(p, q)
                    joints.append((h[0], ((q[0] - p[0]) / w, (q[1] - p[1]) / w), k, k2))
                    break
    cross = []
    for e in a.osm:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("footway") != "crossing":
            continue
        g = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
        w = math.dist(g[0], g[-1])
        if w < 3:
            continue
        u = ((g[-1][0] - g[0][0]) / w, (g[-1][1] - g[0][1]) / w)
        h = next(((h, k) for m, one, l, k in roads for h in [hit((g[0][0] - u[0] * 2, g[0][1] - u[1] * 2), (g[-1][0] + u[0] * 2, g[-1][1] + u[1] * 2), l)] if h), None)
        if not h:
            continue
        (c, d), k = h
        r = [curbs.ray(c, (u[0] * s, u[1] * s), 20) for s in (-1, 1)]
        if None in r or min(r) < 1.5 or abs(u[0] * d[0] + u[1] * d[1]) > .6:
            continue
        cross.append(dict(c=c, u=u, d=d, r=r, k=k, lit=t.get("crossing") == "traffic_signals"))
        if t.get("crossing") != "unmarked" and t.get("crossing:markings") != "no":
            s = -r[0] + .5
            while s < r[1] - .3:
                put("zebra", c[0] + u[0] * s, c[1] + u[1] * s, 0, math.atan2(d[1], d[0]), 3.0, .32)
                s += .92
        if cross[-1]["lit"]:
            j = min(joints, key=lambda q: math.dist(q[0], c), default=None)
            side = 1 if not j or (c[0] - j[0][0]) * d[0] + (c[1] - j[0][1]) * d[1] > 0 else -1
            for s, reach in ((-1, r[0]), (1, r[1])):
                x, y = c[0] + u[0] * s * (reach + .75) + d[0] * side * 2.0, c[1] + u[1] * s * (reach + .75) + d[1] * side * 2.0
                put("ped_" + k, x, y, .15, math.atan2(-u[1] * s, -u[0] * s))
    lanes(roads, curbs, cross, put)
    done = []
    for j, t, k, k2 in joints:
        o, best = (-t[1], t[0]), None               # right of travel
        for f in range(1, 9):
            x, y = j[0] + t[0] * (WIDE[k2] + f), j[1] + t[1] * (WIDE[k2] + f)
            d = curbs.ray((x, y), o, 15)
            if d is not None and d > 1.5 and (best is None or d < best[0] - .25):
                best = (d, x, y)
        if not best:
            n["signal without a kerb"] += 1
            continue
        d, x, y = best
        x, y = x + o[0] * (d + .55), y + o[1] * (d + .55)
        if any(k == q[2] and math.dist((x, y), q[:2]) < 5 for q in done):
            continue
        done.append((x, y, k))
        put("sig_" + k, x, y, .15, math.atan2(o[0], -o[1]))
    for k, c in cells.items():
        json.dump(c, open(os.path.join(plan, "cell_%s.json" % k), "w"), separators=(",", ":"))
    json.dump([dict(c=[round(v, 2) for v in q["c"]], u=[round(v, 4) for v in q["u"]], r=[round(v, 2) for v in q["r"]], kind=q["k"], lit=q["lit"]) for q in cross],
              open(os.path.join(a.src, "crossings.json"), "w"), separators=(",", ":"))
    print("crossings %d, with lights %d | placed %s" % (len(cross), sum(q["lit"] for q in cross), dict(n)))


if __name__ == "__main__":
    main()
