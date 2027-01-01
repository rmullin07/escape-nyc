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


OFF = [.8 + .15 * i for i in range(36)]               # how far from the kerb somebody may walk


def lane(r, gap, want, clear, others=()):
    """The best line round a block: free of obstacles, near `want` metres from the kerb, smooth, and a given distance from other lines."""
    seats = []
    for k, (p, q) in enumerate(zip(r, r[1:] + r[:1])):
        w = math.dist(p, q)
        if w < 1:
            continue
        t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
        n = max(1, int((w - 7) / 1.5) + 1) if w > 8.5 else 1
        for i in range(n):
            d = 3.5 + i * (w - 7) / max(1, n - 1) if n > 1 else w / 2
            seats.append([(p[0] + t[0] * d - t[1] * o, p[1] + t[1] * d + t[0] * o) for o in OFF])
    near = {}
    for pts, room in others:
        for u, v in dense(pts):
            near.setdefault((math.floor(u / 2), math.floor(v / 2)), []).append((u, v, room))

    def price(x, y, o):
        c = 30 * max(0, clear - gap(x, y)) + .3 * abs(o - want)
        i, j = math.floor(x / 2), math.floor(y / 2)
        for m in (-1, 0, 1):
            for n in (-1, 0, 1):
                for u, v, room in near.get((i + m, j + n), ()):
                    s = room - math.hypot(x - u, y - v)
                    if s > 0:
                        c = max(c, 22 * s + .3 * abs(o - want))
        return c
    cost, back = None, []
    for s in seats:
        own = [price(x, y, o) for (x, y), o in zip(s, OFF)]
        if cost is None:
            cost = own
            back.append([0] * len(OFF))
            continue
        new, frm = [], []
        for i in range(len(OFF)):
            b = min(((cost[m] + 1.1 * abs(m - i), m) for m in range(max(0, i - 3), min(len(OFF), i + 4))))
            new.append(b[0] + own[i])
            frm.append(b[1])
        cost = new
        back.append(frm)
    i, line = min(range(len(OFF)), key=lambda m: cost[m]), []
    for s, f in zip(seats[::-1], back[::-1]):
        line.append(s[i])
        i = f[i]
    line.reverse()
    for _ in range(2):
        line = [((line[i - 1][0] + 2 * line[i][0] + line[(i + 1) % len(line)][0]) / 4, (line[i - 1][1] + 2 * line[i][1] + line[(i + 1) % len(line)][1]) / 4) for i in range(len(line))]
    return line


def dense(pts, step=.5):
    for p, q in zip(pts, pts[1:] + pts[:1]):
        n = max(1, int(math.dist(p, q) / step))
        for i in range(n):
            yield p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n


def people(a, z, gap, blocks, cells, own, cross):
    """Walkers are [lane, start, pace, rank, kind, sideways]; kinds: one, two (a couple), slow, fast, run, dog, stop (looks at things on the way)."""
    from traffic import thin
    rnd, near = random.Random(41), Near(a)
    out = dict(walkers=[], routes=[], standing=[], groups=[], crossers=[])
    loops, lines2 = [], []
    for r, here in blocks:
        if not any(near.at(p[0], p[1], 26) for p in r) and not any(near.at((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 26) for p, q in zip(r, r[1:])):
            if here or any(own(*p) for p in r):
                loops.append(lane(r, gap, 3.0, .4))
            continue
        stroll = lane(r, gap, 3.0, .75)              # room for two side by side
        kerb = lane(r, gap, 1.5, .42, [(stroll, 1.12)])
        wall = lane(r, gap, 4.6, .42, [(stroll, 1.12), (kerb, .9)])
        loops.append(stroll)
        for pts, back, kind, apart in ((stroll, False, "stroll", 9.5), (kerb, True, "kerb", 11.0), (wall, True, "wall", 15.0)):
            wide = sum(min(math.hypot(x - u, y - v) for u, v in dense(stroll, 1.5)) > .85 for x, y in pts[::4]) / len(pts[::4]) if kind != "stroll" else 1
            lines2.append(pts)
            if kind == "wall" and wide < .8:          # too narrow for a third line
                lines2.pop()
                continue
            q = thin([(x, y, z(x, y)) for x, y in (pts[::-1] if back else pts) + (pts[-1:] if back else pts[:1])], .05)[:-1]
            q = [p[:2] for p in q]
            m = sum(math.dist(u, v) for u, v in zip(q, q[1:] + q[:1]))
            c = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
            if not own(*c):
                continue
            me = len(out["routes"])
            out["routes"].append(dict(points=[[round(x, 2), round(y, 2), z(x, y)] for x, y in q], length=round(m, 1)))
            k = max(2, int(m / apart))
            base = {"stroll": 1.16, "kerb": 1.38, "wall": 1.3}[kind]
            for i in range(k):
                u, side = rnd.random(), rnd.uniform(-.1, .1)
                if kind == "stroll":
                    what = "two" if u < .40 else "slow" if u < .49 else "stop" if u < .60 else "dog" if u < .65 else "one"
                    pace = base * rnd.uniform(.97, 1.03) if what != "slow" else rnd.uniform(.72, .86)
                    side = 0 if what in ("two", "dog") else rnd.uniform(-.24, .24)
                else:
                    what = ("run" if u < .06 else "fast" if u < .22 else "one") if kind == "kerb" else "one"
                    pace = rnd.uniform(2.6, 3.3) if what == "run" else rnd.uniform(1.6, 1.85) if what == "fast" else base * rnd.uniform(.96, 1.04)
                out["walkers"].append([me, round(((i + rnd.uniform(-.3, .3)) / k) % 1, 5), round(pace, 3), round(rnd.random(), 3), what, round(side, 2)])
    busy = {}
    for l in lines2:
        for u, v in dense(l, .4):
            busy.setdefault((math.floor(u), math.floor(v)), []).append((u, v))
    free = lambda x, y, room: not any(math.hypot(x - u, y - v) < room for m in (-1, 0, 1) for n in (-1, 0, 1) for u, v in busy.get((math.floor(x) + m, math.floor(y) + n), ()))
    here, lights = [], [c for c in json.load(open(os.path.join(a.src, "crossings.json"))) if c["lit"]]

    def queue(x, y):
        """Is this where people wait for the light, or their way there?"""
        for c in lights:
            s, w = (x - c["c"][0]) * c["u"][0] + (y - c["c"][1]) * c["u"][1], -(x - c["c"][0]) * c["u"][1] + (y - c["c"][1]) * c["u"][0]
            if abs(w) < 2.5 and abs(s) < c["r"][s > 0] + 4.2:
                return True
        return False

    def group(x, y, face, k, solo):
        """k people in a ring facing one another, or one alone. They keep off the lines people walk on."""
        d = {1: 0, 2: .56, 3: .62, 4: .68}[k]
        spots = [(x, y, face)] if k == 1 else [(x + math.cos(t) * d, y + math.sin(t) * d, math.degrees(t) + 180) for t in (face / 57.3 + 2 * math.pi * i / k + rnd.uniform(-.14, .14) for i in range(k))]
        if queue(x, y) or any(math.hypot(x - u, y - v) < 2.6 for u, v in here) or any(gap(u, v) < .28 or not free(u, v, .72) for u, v, _ in spots):
            return False
        here.append((x, y))
        rank = round(rnd.random(), 3)
        out["groups"].append(dict(rank=rank, seed=rnd.randrange(1000), solo=solo, folk=[[round(u, 2), round(v, 2), z(u, v), round((f + rnd.uniform(-9, 9)) % 360, 1)] for u, v, f in spots]))
        return True

    def search(x, y, reach, face, k, solo, tries=14):
        return any(group(x + math.cos(t) * d, y + math.sin(t) * d, face if face is not None else rnd.uniform(0, 360), k, solo) for t, d in ((rnd.uniform(0, 6.283), reach * math.sqrt(rnd.random())) for _ in range(tries)))
    for c in cells.values():
        for q in c["parts"]:
            if q[0] in ("shop_window", "shop_shutter", "stoop") and near.at(q[2], q[3], 19) and rnd.random() < {"shop_window": .42, "shop_shutter": .13, "stoop": .22}[q[0]]:
                w, d, s = math.radians(q[5]), rnd.uniform(.45, .8), rnd.uniform(-1, 1)
                k = rnd.choice((1, 1, 2, 2, 2, 3))
                x, y = q[2] - math.sin(w) * d + math.cos(w) * s, q[3] + math.cos(w) * d + math.sin(w) * s
                if k == 1:                           # looks at the window, or leans out of the way with a phone
                    look = rnd.random() < .45 and q[0] == "shop_window"
                    search(x, y, .5, q[5] - 90 + rnd.uniform(-12, 12) if look else q[5] + 90 + rnd.uniform(-50, 50), 1, "window" if look else rnd.choice(("text", "text", "phone", "wait", "drink")))
                else:
                    search(x - math.sin(w) * .4, y + math.cos(w) * .4, .8, None, k, "")
        for q in c.get("props", []):
            if q[0] in ("ped_avenue", "ped_street") and near.at(q[1], q[2], 19):
                for _ in range(2):                   # the wide corners
                    if rnd.random() < .75:
                        k = rnd.choice((1, 2, 2, 3, 3, 4))
                        search(q[1], q[2], 3.6, None, k, rnd.choice(("wait", "phone", "text", "photo", "hail")) if k == 1 else "", 30)
            elif q[0] in ("lamp", "tree_a", "tree_b") and near.at(q[1], q[2], 19) and rnd.random() < .12:
                search(q[1], q[2], 1.3, None, rnd.choice((1, 1, 2)), rnd.choice(("text", "phone", "wait")))
    for g in out["groups"]:
        if len(g["folk"]) > 1:
            g["solo"] = ""
    cross(a, z, loops, out, rnd, own, 9, near)
    for c in out["crossers"]:
        c["rank"] = round(rnd.random(), 3)
    json.dump(out, open(os.path.join(a.src, "busy.json"), "w"), separators=(",", ":"))
    kinds = {k: sum(w[4] == k for w in out["walkers"]) for k in ("one", "two", "slow", "fast", "run", "dog", "stop")}
    print("busy: walkers %d on %d lanes %s, groups %d with %d people, crossing %d" % (len(out["walkers"]), len(out["routes"]), kinds, len(out["groups"]), sum(len(g["folk"]) for g in out["groups"]), len(out["crossers"])))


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