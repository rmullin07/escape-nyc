"""Plan who is on the street: walkers with routes round their block, people standing, people living outside.

    python -I plan_people.py <area>

Run after plan_props.py. Writes SourceData/areas/<area>/people.json. A route follows the
kerb a few metres in and sidesteps trees, lamps, stoops, bags and cans.
"""
import collections
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from make_ground import chain
from traffic import thin

SIZE = {"tree_a": .45, "tree_b": .45, "tree_c": .5, "lamp": .3, "hydrant": .35, "trash_can": .4, "trash_bag": .5, "box": .45}


CYCLE, GO = 90.0, {"avenue": 51.0, "street": 0.0}     # when people may start to cross that kind of road (see traffic.py)


def cross(a, z, loops, out, rnd, own, times=1, near=None):
    """People who walk round one block, wait for the light, cross, walk round the next and come back."""
    grid = collections.defaultdict(list)
    for n, l in enumerate(loops):
        for i, p in enumerate(l):
            grid[(math.floor(p[0] / 16), math.floor(p[1] / 16))].append((n, i, p))

    def nearest(p):
        c = [(math.dist(p, q), n, i) for x in (-1, 0, 1) for y in (-1, 0, 1) for n, i, q in grid[(math.floor(p[0] / 16) + x, math.floor(p[1] / 16) + y)]]
        return min(c) if c and min(c)[0] < 9 else None
    for c, turn in [(c, m) for c in json.load(open(os.path.join(a.src, "crossings.json"))) for m in range(times)]:
        if not c["lit"] or not own(*c["c"]) or (near and not near.at(*c["c"])) or rnd.random() > .7:
            continue
        # everybody has a place of their own at the kerb: five abreast, then a second row
        side, u, row = (turn % 5 - 2) * .74 + rnd.uniform(-.1, .1), c["u"], .7 + .85 * (turn // 5) + rnd.uniform(0, .2)
        k = [(c["c"][0] + u[0] * s * (r + row) - u[1] * side, c["c"][1] + u[1] * s * (r + row) + u[0] * side) for s, r in ((-1, c["r"][0]), (1, c["r"][1]))]
        e = [nearest(p) for p in k]
        if None in e or e[0][1] == e[1][1]:
            continue
        rounds = [loops[q[1]][q[2]:] + loops[q[1]][:q[2] + 1] for q in e]
        # over to side 1, round that block, back over, round the first block
        pts = [k[0], k[1]] + rounds[1] + [k[1], k[0]] + rounds[0] + [k[0]]
        cum = [0.0]
        for p, q in zip(pts, pts[1:]):
            cum.append(cum[-1] + math.dist(p, q))
        w, v = cum[1], rnd.uniform(1.15, 1.4)
        fast = max(v, w / (20.0 if c["kind"] == "avenue" else 11.0))      # nobody dawdles in the road
        go, back = GO[c["kind"]] + rnd.uniform(.5, 2), len(rounds[1]) + 2
        legs = [(0.0, 0.0), (w / fast, w)]
        t = w / fast + (cum[back] - w) / v
        legs.append((t, cum[back]))
        t = math.ceil(t / CYCLE) * CYCLE             # waits for the next walk light
        legs += [(t, cum[back]), (t + w / fast, cum[back] + w)]
        t += w / fast + (cum[-1] - cum[back] - w) / v
        legs.append((t, cum[-1]))
        period = math.ceil(t / CYCLE) * CYCLE
        out["crossers"].append(dict(points=[[round(x, 2), round(y, 2), z(x, y)] for x, y in pts], legs=[[round(p, 2), round(q, 2)] for p, q in legs], period=period,
                                    go=round(go, 2), late=rnd.randrange(int(period / CYCLE)), speed=round(v, 3), at=[round(p, 1) for p in c["c"]]))


def main():
    a = P.Area(sys.argv[1])
    plan, rnd = os.path.join(a.src, "plan"), random.Random(5)
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    z = lambda x, y: round(a.ground.at(x, y) - a.z0 + 0.15, 3)
    solid, walls, homes = collections.defaultdict(list), P.Grid(8.0), []
    key = lambda x, y: (math.floor(x / 4), math.floor(y / 4))
    own = lambda x, y: "%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL)) in cells
    for c in list(cells.values()) + list(P.around(a, cells).values()):
        for q in c.get("props", []):
            if q[0] in SIZE:
                solid[key(q[1], q[2])].append((q[1], q[2], SIZE[q[0]]))
        for q in c["parts"]:
            if q[0] == "stoop":
                yaw = math.radians(q[5])
                for d in (.4, 1.1, 1.8):
                    x, y = q[2] - math.sin(yaw) * d, q[3] + math.cos(yaw) * d
                    solid[key(x, y)].append((x, y, .8))
        for s in c["shells"]:
            r = [tuple(p) for p in s["ring"]]
            homes.append((sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)))
            for i in range(len(r)):
                walls.add_seg(r[i - 1], r[i], 0)

    def gap(x, y):
        i, j = key(x, y)
        g = min([math.hypot(p - x, q - y) - r for m in (-1, 0, 1) for n in (-1, 0, 1) for p, q, r in solid[(i + m, j + n)]] or [9.0])
        for k in range(8):
            h = walls.ray((x, y), (math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)), 2.0)
            if h is not None:
                g = min(g, h)
        return g

    def inside(p, r):
        c = False
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
            if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
                c = not c
        return c
    rings, _ = chain(a.curb_lines)
    out, tight, total, outer, blocks = dict(routes=[], standing=[], living=[], crossers=[]), 0, 0, [], []
    for ring in rings:
        r = P.simplify([tuple(p) for p in ring[:-1]], 1.2)
        per = sum(math.dist(p, q) for p, q in zip(r, r[1:] + r[:1]))
        if len(r) < 4 or per < 180 or per > 1500 or sum(inside(h, r) for h in homes) < 4:
            continue
        here = own(sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
        if not here and not any(own(x + i, y + j) for x, y in r for i in (-40, 40) for j in (-40, 40)):
            continue                                 # deep inside a neighbour area
        s = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(r, r[1:] + r[:1]))
        if s < 0:
            r.reverse()                              # now the inside is to the left of travel
        blocks.append((r, here))
        for lane in (1.7, 2.6, 3.4) if here or any(own(*p) for p in r) else (3.4,):                 # the third is for people who go on across a street
            pts, last = [], lane
            for p, q in zip(r, r[1:] + r[:1]):
                w = math.dist(p, q)
                if w < 1:
                    continue
                t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
                n = max(1, int((w - 7) / 1.5) + 1) if w > 8.5 else 1
                for i in range(n):
                    d = 3.5 + i * (w - 7) / max(1, n - 1) if n > 1 else w / 2
                    best = None
                    for o in [1.0 + .2 * k for k in range(17)]:
                        x, y = p[0] + t[0] * d - t[1] * o, p[1] + t[1] * d + t[0] * o
                        cost = 9 * max(0, .5 - gap(x, y)) + .35 * abs(o - lane) + .8 * abs(o - last)
                        if best is None or cost < best[0]:
                            best = (cost, o, x, y)
                    last = best[1]
                    pts.append((best[2], best[3]))
            for _ in range(2):                       # round the sidesteps off
                pts = [((pts[i - 1][0] + 2 * pts[i][0] + pts[(i + 1) % len(pts)][0]) / 4, (pts[i - 1][1] + 2 * pts[i][1] + pts[(i + 1) % len(pts)][1]) / 4) for i in range(len(pts))]
            for p, q in zip(pts, pts[1:] + pts[:1]):
                for k in range(4):
                    total += 1
                    tight += gap(p[0] + (q[0] - p[0]) * k / 4, p[1] + (q[1] - p[1]) * k / 4) < .15
            if lane < 2:
                pts.reverse()
            pts = [q[:2] for q in thin([(x, y, z(x, y)) for x, y in pts + pts[:1]], 0.05)[:-1]]
            if lane > 3:
                outer.append(pts)
                continue
            m = sum(math.dist(p, q) for p, q in zip(pts, pts[1:] + pts[:1]))
            c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            if not own(*c):                          # that block belongs to a neighbour area
                continue
            out["routes"].append(dict(dogs=lane > 2, centre=[round(v, 2) for v in c], length=round(m, 1), points=[[round(x, 2), round(y, 2), z(x, y)] for x, y in pts]))
    for k, c in cells.items():
        for q in c["parts"]:
            if q[0] not in ("shop_shutter", "shop_window"):
                continue
            yaw = math.radians(q[5])
            o = (-math.sin(yaw), math.cos(yaw))
            u = rnd.random()
            if q[0] == "shop_shutter" and u < 0.035:
                x, y = q[2] + o[0] * .1, q[3] + o[1] * .1
                out["living"].append([round(x, 2), round(y, 2), z(x, y), round(q[5], 1), rnd.choice(("sit", "sit", "sleep"))])
            elif q[0] == "shop_window" and u < 0.045:
                x, y = q[2] + o[0] * .75, q[3] + o[1] * .75
                if gap(x, y) > .35:
                    out["standing"].append([round(x, 2), round(y, 2), z(x, y), round(q[5] + rnd.uniform(-60, 60), 1)])
    if "--busy" in sys.argv:                         # only the extra people of the busy streets, see plan_busy.py
        import plan_busy
        return plan_busy.people(a, z, gap, blocks, cells, own, cross)
    cross(a, z, outer, out, rnd, own)
    json.dump(out, open(os.path.join(a.src, "people.json"), "w"), separators=(",", ":"))
    print("routes %d, %.1f km, spline points %d | too tight at %.1f%% of steps | standing %d | living outside %d | crossing %d" % (
        len(out["routes"]), sum(r["length"] for r in out["routes"]) / 1000, sum(len(r["points"]) for r in out["routes"]), 100 * tight / max(1, total), len(out["standing"]), len(out["living"]), len(out["crossers"])))


main()