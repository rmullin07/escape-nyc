"""Make chosen streets as busy as New York: more walkers, pairs, groups, people at the lights, full kerbs.

    python -I plan_people.py <area> --busy        people, writes SourceData/areas/<area>/busy.json
    python -I plan_busy.py <area>                 parked cars, adds them to the cell plans (safe to run again)

Every person carries a rank from 0 to 1. The game shows those whose rank is below the shared number Crowd, so
time of day and, later, the collapse of the city thin a street out without rebuilding it.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from traffic import kind, lines

BUSY = ("Saint Marks Place", "2nd Avenue")
APART = 11.0                                         # metres between walkers in one lane when Crowd is 1


class Near:
    """Is a point close to one of the busy streets?"""
    def __init__(self, a, names=BUSY):
        self.g = {}
        for n, one, l in lines(a):
            if n in names:
                for p, q in zip(l, l[1:]):
                    k = max(1, int(math.dist(p, q) / 4))
                    for i in range(k + 1):
                        x, y = p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k
                        self.g.setdefault((math.floor(x / 20), math.floor(y / 20)), []).append((x, y))

    def at(self, x, y, r=20.0):
        i, j = math.floor(x / 20), math.floor(y / 20)
        return any(math.hypot(x - u, y - v) < r for m in (-1, 0, 1) for n in (-1, 0, 1) for u, v in self.g.get((i + m, j + n), ()))


def beside(pts, gap, off=.62):
    """The path of someone who walks next to a person on this loop, closer where the pavement is tight."""
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % len(pts)]
        w = math.dist(a[:2], b[:2]) or 1
        n = (-(b[1] - a[1]) / w, (b[0] - a[0]) / w)
        o = next((v for v in (off, .5, .4) if gap(p[0] + n[0] * v, p[1] + n[1] * v) > .2), .3)
        out.append([round(p[0] + n[0] * o, 2), round(p[1] + n[1] * o, 2), p[2]])
    return out


def people(a, z, gap, outer, routes, cells, own, cross):
    rnd, near = random.Random(41), Near(a)
    out = dict(walkers=[], routes=[], standing=[], crossers=[])
    for r in routes:
        if not any(near.at(p[0], p[1]) for p in r["points"]):
            continue
        k = max(2, int(r["length"] / APART))
        out["routes"].append(dict(points=r["points"], length=r["length"]))
        me = mate = len(out["routes"]) - 1
        if r["dogs"]:                                # the lane towards the houses has room for two
            q = beside(r["points"], gap)
            out["routes"].append(dict(points=q, length=round(sum(math.dist(u[:2], v[:2]) for u, v in zip(q, q[1:] + q[:1])), 1)))
            mate += 1
        pace = round(rnd.uniform(1.15, 1.4), 3)
        for i in range(k):
            s, rank = ((i + rnd.uniform(-.36, .36)) / k) % 1, round(rnd.random(), 3)
            two = mate != me and rnd.random() < .42
            out["walkers"].append([me, round(s, 5), pace, rank])
            if two:                                  # both lanes take the same time for a round, so the two stay together
                out["walkers"].append([mate, round(s, 5), round(pace * out["routes"][mate]["length"] / r["length"], 4), rank])
    here = []

    def group(x, y, face, k):
        """k people talking, or one alone."""
        spots = [(x, y, face)] if k == 1 else [(x + math.cos(t) * .5, y + math.sin(t) * .5, math.degrees(t) + 90) for t in (face / 57.3 + 2 * math.pi * i / k + rnd.uniform(-.2, .2) for i in range(k))]
        if any(math.hypot(x - u, y - v) < 2.2 for u, v in here) or any(gap(u, v) < .3 for u, v, _ in spots):
            return
        here.append((x, y))
        rank = round(rnd.random(), 3)
        for u, v, f in spots:
            out["standing"].append([round(u, 2), round(v, 2), z(u, v), round((f + rnd.uniform(-14, 14)) % 360, 1), rank])
    for c in cells.values():
        for q in c["parts"]:
            if q[0] in ("shop_window", "shop_shutter") and near.at(q[2], q[3], 19) and rnd.random() < (.30 if q[0] == "shop_window" else .08):
                w, d, s = math.radians(q[5]), rnd.uniform(.7, 1.0), rnd.uniform(-1, 1)
                group(q[2] - math.sin(w) * d + math.cos(w) * s, q[3] + math.cos(w) * d + math.sin(w) * s, q[5] + rnd.uniform(-50, 50), rnd.choice((1, 1, 1, 2, 2, 3)))
        for q in c.get("props", []):
            if q[0] in ("ped_avenue", "ped_street") and near.at(q[1], q[2], 19) and rnd.random() < .5:
                t = rnd.uniform(0, 6.283)
                group(q[1] + math.cos(t) * 1.5, q[2] + math.sin(t) * 1.5, rnd.uniform(0, 360), rnd.choice((1, 2, 2, 3)))
    cross(a, z, outer, out, rnd, own, 9, near)
    for c in out["crossers"]:
        c["rank"] = round(rnd.random(), 3)
    json.dump(out, open(os.path.join(a.src, "busy.json"), "w"), separators=(",", ":"))
    print("busy: walkers %d on %d lanes, standing %d, crossing %d" % (len(out["walkers"]), len(out["routes"]), len(out["standing"]), len(out["crossers"])))


def park(a):
    """Cars nose to tail along both kerbs, measured from the middle of the road, with a few double-parked vans."""
    from plan_props import CARS
    plan, rnd, near = os.path.join(a.src, "plan"), random.Random(43), Near(a)
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    before = os.path.join(a.src, "busy_cars.json")
    old = json.load(open(before)) if os.path.exists(before) else {}
    for k, qs in old.items():
        if k in cells:
            cells[k]["props"] = [q for q in cells[k]["props"] if q not in qs]
    curbs, plugs, cars, new = P.Grid(8.0), [], [], {}
    for l in a.curb_lines:
        for p, q in zip(l, l[1:]):
            curbs.add_seg(p, q, 0)
    for c in cells.values():
        for q in c["props"]:
            if q[0] == "hydrant":
                plugs.append((q[1], q[2]))
            elif q[0].startswith("car_"):
                cars.append((q[1], q[2]))
    every = lines(a)
    for name, one, l in every:
        if name not in BUSY:
            continue
        others = [o for n, _, o in every if n != name and kind(o) != kind(l)]
        cum = [0.0]
        for p, q in zip(l, l[1:]):
            cum.append(cum[-1] + math.dist(p, q))

        def at(s):
            i = max(0, min(len(l) - 2, next((i for i, c in enumerate(cum) if c > s), len(cum) - 1) - 1))
            w = max(.01, cum[i + 1] - cum[i])
            t = ((l[i + 1][0] - l[i][0]) / w, (l[i + 1][1] - l[i][1]) / w)
            return l[i][0] + t[0] * (s - cum[i]), l[i][1] + t[1] * (s - cum[i]), t
        for side in (-1, 1):
            s = 6.0
            while s < cum[-1] - 6:
                x, y, t = at(s)
                s += .5
                o = (-t[1] * side, t[0] * side)
                h = [curbs.ray((x + t[0] * d, y + t[1] * d), o, 15) for d in (-2.6, 0, 2.6)]
                if None in h or max(h) - min(h) > .5 or min(h) < 3.6:
                    continue                         # a corner, a bulge in the kerb or a very narrow road
                if any(P_cross(x, y, q) < 15 for q in others):
                    continue
                cx, cy = x + o[0] * (min(h) - 1.15), y + o[1] * (min(h) - 1.15)
                if any(math.hypot(u - cx, v - cy) < 5.6 for u, v in cars) or any(math.hypot(u - cx, v - cy) < 4.8 for u, v in plugs):
                    continue
                if rnd.random() < .07:               # someone just drove off
                    s += 5.5
                    continue
                put = [(rnd.choices(list(CARS), list(CARS.values()))[0], cx, cy)]
                if min(h) > 9 and rnd.random() < .05:
                    put.append(("car_delivery_van", x + o[0] * (min(h) - 3.35), y + o[1] * (min(h) - 3.35)))
                for n, u, v in put:
                    k = "%d_%d" % (math.floor(u / P.CELL), math.floor(v / P.CELL))
                    if k not in cells:
                        continue
                    q = [n] + [round(w, 3) for w in (u, v, a.ground.at(u, v) - a.z0, (math.degrees(math.atan2(t[1], t[0])) + rnd.uniform(-1.2, 1.2)) % 360, 1.0, 1.0, 1.0, rnd.uniform(.75, 1.15))]
                    cells[k]["props"].append(q)
                    new.setdefault(k, []).append(q)
                    cars.append((u, v))
                s += 5.3 + rnd.uniform(0, .7)
    for k in set(new) | set(old):
        if k in cells:
            json.dump(cells[k], open(os.path.join(plan, "cell_%s.json" % k), "w"), separators=(",", ":"))
    json.dump(new, open(before, "w"), separators=(",", ":"))
    open(os.path.join(HERE, "..", "..", "Saved", "busy_%s.txt" % a.name), "w").write("\n".join(sorted(new)))
    print("parked %d more cars in %d cells" % (sum(map(len, new.values())), len(new)))


def P_cross(x, y, l):
    """Distance from a point to a polyline."""
    best = 1e9
    for p, q in zip(l, l[1:]):
        w = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1e-9
        f = max(0, min(1, ((x - p[0]) * (q[0] - p[0]) + (y - p[1]) * (q[1] - p[1])) / w))
        best = min(best, math.hypot(p[0] + (q[0] - p[0]) * f - x, p[1] + (q[1] - p[1]) * f - y))
    return best


if __name__ == "__main__":
    park(P.Area(sys.argv[1]))