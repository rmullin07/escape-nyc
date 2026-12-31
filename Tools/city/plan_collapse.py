"""Decide what appears on the busy streets while the city falls, and exactly when.

    python -I plan_collapse.py <area>       writes SourceData/areas/<area>/collapse.json (safe to run again)

The shared number Collapse runs from 0 to 1. The stages are resting points on that line and everything between them blends:
    0.0 a normal city   0.2 the announcement   0.4 shortages   0.6 blackout   0.8 looting and fire   1.0 gangs hold the blocks
Every piece has its own moment (from, to), so a street changes one shutter, one bag, one car at a time.
Pieces are [part, x, y, z, yaw, sx, sy, sz, tone, a, b, c, d], people [kind, x, y, z, yaw], grouped by block of 40 m and by moment.
"""
import bisect
import collections
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from plan_busy import BUSY, Near, P_cross
from traffic import kind, lines

# where each neighbourhood falls apart: the streets, and the middle of the stretch. East Village is the first and stays as it was
FOCUS = {"east_village": (BUSY, (0.0, 0.0)), "lower_east_side": (("Bayard Street", "Mott Street"), (-67.0, 1697.0)), "village_soho": (("East 14th Street", "5th Avenue"), (-746.0, -460.0)),
         "gramercy": (("West 30th Street", "6th Avenue"), (-1067.0, -1735.0)), "chelsea": (("West 15th Street", "9th Avenue"), (-2091.0, -559.0)), "midtown_west": (("West 49th Street", "7th Avenue"), (-1249.0, -3271.0))}
REACH, STEP, BLOCK = 330.0, .04, 40.0                # metres of 2nd Avenue each way; size of a moment; size of a block


def main():
    a = P.Area(sys.argv[1])
    names, (mx, my) = FOCUS[a.name]
    first_ = a.name == "east_village"
    plan, rnd, near = os.path.join(a.src, "plan"), random.Random(77 if first_ else "fall" + a.name), Near(a, names)
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    data = {k: json.load(open(os.path.join(plan, "dress_%s.json" % k))) for k in cells if os.path.exists(os.path.join(plan, "dress_%s.json" % k))}
    z = lambda x, y: a.ground.at(x, y) - a.z0
    ok = lambda x, y: abs(y - my) < REACH and abs(x - mx) < REACH and near.at(x, y, 19)
    out, folk, lights, n = [], [], [], collections.Counter()
    curbs, walls = P.Grid(8.0), P.Grid(8.0)
    for l in a.curb_lines:
        for p, q in zip(l, l[1:]):
            curbs.add_seg(p, q, 0)
    for c in list(cells.values()) + list(P.around(a, cells).values()):
        for s in c["shells"]:
            r = [tuple(p) for p in s["ring"]]
            for i in range(len(r)):
                walls.add_seg(r[i - 1], r[i], 0)
    taken = [(q[1], q[2], .8 if q[0].startswith(("tree", "lamp", "hydrant", "sig", "ped")) else .5) for c in cells.values() for q in c.get("props", []) if not q[0].startswith(("car_", "zebra", "line")) and ok(q[1], q[2])]
    cars = [(q[1], q[2]) for c in cells.values() for q in c.get("props", []) if q[0].startswith("car_") and ok(q[1], q[2])]

    def free(x, y, r):
        if any(math.hypot(x - u, y - v) < r + w for u, v, w in taken):
            return False
        taken.append((x, y, r))
        return True

    def put(part, x, y, up, yaw, since, till=9.0, s=(1, 1, 1), num=(), tone=None):
        n[part] += 1
        since = min(.985, max(.02, since))
        out.append([part, round(x, 3), round(y, 3), round(up, 3), round(yaw % 360, 1)] + [round(v, 3) for v in s] + [round(rnd.uniform(.78, 1.08) if tone is None else tone, 3)] + (list(num) + [0, 0, 0, 0])[:4] + [round(since, 3), round(till, 3)])

    def person(what, x, y, yaw, since, till=9.0):
        n["people"] += 1
        folk.append([what, round(x, 2), round(y, 2), round(z(x, y) + .15, 3), round(yaw % 360, 1), round(min(.985, since), 3), round(till, 3)])

    def light(x, y, h, power, reach, since, till=9.0):
        n["lights"] += 1
        lights.append([round(x, 2), round(y, 2), round(h, 2), power, reach, round(min(.985, since), 3), round(till, 3)])

    # shops: every shop has one fate, and its windows share it
    shops = collections.defaultdict(list)
    for k, c in cells.items():
        for i, q in enumerate(c["parts"]):
            if q[0] in ("shop_window", "shop_door") and ok(q[2], q[3]) and str(i) in data.get(k, {}).get("data", {}):
                sid, wide, off = data[k]["data"][str(i)][:3]
                w = math.radians(q[5])
                mid = (q[2] - off * math.cos(w), q[3] - off * math.sin(w))
                shops[(sid, round(mid[0] / 2), round(mid[1] / 2))].append((q, mid, wide))
    burning, own = 0, random.Random(5)
    for key in sorted(shops):
        rows = shops[key]
        q0, mid, wide = rows[0]
        w = math.radians(q0[5])
        along, away = (math.cos(w), math.sin(w)), (-math.sin(w), math.cos(w))
        at = lambda u, d: (mid[0] + along[0] * u + away[0] * d, mid[1] + along[1] * u + away[1] * d)
        fate, base = rnd.random(), q0[4]
        doors, panes = [r[0] for r in rows if r[0][0] == "shop_door"], [r[0] for r in rows if r[0][0] == "shop_window"]
        door = ((doors[0][2] - mid[0]) * along[0] + (doors[0][3] - mid[1]) * along[1]) if doors else 0.0
        # the announcement: people queue at the food shops, signs go up
        if fate < .24 and doors:
            side, t0, length = rnd.choice((-1, 1)), rnd.uniform(.12, .22), rnd.randint(7, 18)
            for i in range(length):
                x, y = at(door + side * (1.0 + i * rnd.uniform(.62, .72)), rnd.uniform(.55, .95))
                person("queue", x, y, q0[5] + (90 if side > 0 else -90) + rnd.uniform(-28, 28), t0 + i * .008, .44 + rnd.uniform(-.05, .07))
        if panes and rnd.random() < .55:
            p = rnd.choice(panes)
            put("note", p[2] + away[0] * .03, p[3] + away[1] * .03, base + rnd.uniform(1.15, 1.7), q0[5], rnd.uniform(.14, .32), num=(rnd.randrange(0, 8),))
        # shortages: shutters down for good, or a last sign in an empty window
        shut = rnd.uniform(.30, .62) if fate > .42 else None
        if shut:
            for p in panes + doors:
                put("shutter", p[2] + away[0] * (.03 if p[0] == "shop_window" else .02), p[3] + away[1] * .03, base, q0[5], shut, s=(p[6], 1, p[8]), tone=p[9])
            if rnd.random() < .6:
                x, y = at(rnd.uniform(-wide * .3, wide * .3), .12)
                put("note", x, y, base + rnd.uniform(1.2, 1.7), q0[5], shut + .02, num=(rnd.randrange(8, 16),))
        elif panes and rnd.random() < .8:
            p = rnd.choice(panes)
            put("note", p[2] + away[0] * .035, p[3] + away[1] * .035, base + rnd.uniform(1.2, 1.9), q0[5] + rnd.uniform(-1, 1), rnd.uniform(.36, .56), num=(rnd.randrange(8, 24),))
        # looting: glass out, a few boarded in time, some on fire
        if not shut:
            hit, board = rnd.uniform(.66, .88), rnd.random() < .25
            fire = not board and burning < 7 and rnd.random() < .16 and wide > 3.5
            burning += fire
            for p in panes:
                if board:
                    put("ply", p[2] + away[0] * .04, p[3] + away[1] * .04, base + .12, q0[5], hit - .12 + rnd.uniform(0, .03), s=(2.06 * p[6], 1, 2.75 * p[8]))
                    continue
                h = hit + rnd.uniform(0, .05)
                put("smash", p[2] - away[0] * .045, p[3] - away[1] * .045, base + .5, q0[5], h, s=(2.0 * p[6], 1, 2.35 * p[8]), tone=rnd.random())
                put(rnd.choice(("shards_a", "shards_b")), p[2] + away[0] * .1, p[3] + away[1] * .1, z(p[2] + away[0] * .8, p[3] + away[1] * .8) + .155, q0[5], h, s=(1.2, 1.3, 1))
                if fire:
                    put("fx_blaze", p[2] - away[0] * .02, p[3] - away[1] * .02, base + 1.65, q0[5], h + .02, h + .30, s=(2.0 * p[6], 1, 2.3), tone=rnd.random())
                    put("soot", p[2] + away[0] * .16, p[3] + away[1] * .16, base + 2.7, q0[5], h + .03, s=(2.5 * p[6], 1, rnd.uniform(3.2, 5.5)), tone=rnd.random())
            if fire:
                x, y = at(0, .35)
                put("fx_fire", x, y, base + .5, 0, hit + .03, hit + .3, tone=rnd.random(), num=(min(3.6, wide * .5), 4.2))
                put("fx_smoke", x, y, base + 2.6, 0, hit + .03, hit + .32, tone=rnd.random(), num=(13, 34))
                light(*at(0, 1.8), base + 2.2, 26000, 1500, hit + .03, hit + .3)
        elif rnd.random() < .45:
            x, y = at(rnd.uniform(-wide * .2, wide * .2), .11)
            put("spray", x, y, base + rnd.uniform(.7, 1.3), q0[5], rnd.uniform(.60, .97), s=(rnd.uniform(.7, 1.0),) * 3, num=(rnd.choice([rnd.randrange(0, 24), rnd.randrange(24, 32)]),))

    # the pavement: rubbish nobody collects, then tents and shelters along quiet walls
    every = lines(a)
    for name, one, l in every:
        if name not in names:
            continue
        others = [o for m, _, o in every if m != name and kind(o) != kind(l)]
        cum = [0.0]
        for p, q in zip(l, l[1:]):
            cum.append(cum[-1] + math.dist(p, q))
        s = 4.0
        while s < cum[-1] - 4:
            i = max(0, min(len(l) - 2, bisect.bisect_right(cum, s) - 1))
            w = max(.01, cum[i + 1] - cum[i])
            t = ((l[i + 1][0] - l[i][0]) / w, (l[i + 1][1] - l[i][1]) / w)
            x, y = l[i][0] + t[0] * (s - cum[i]), l[i][1] + t[1] * (s - cum[i])
            s += rnd.uniform(3.4, 5.2)
            if not ok(x, y):
                continue
            corner = min([P_cross(x, y, o) for o in others] or [99])
            for side in (-1, 1):
                o = (-t[1] * side, t[0] * side)
                k = curbs.ray((x, y), o, 15)
                if k is None or corner < k + 5:
                    continue
                h = walls.ray((x + o[0] * (k + .2), y + o[1] * (k + .2)), o, 12)
                if h is None or h < 2.2:
                    continue
                face = math.degrees(math.atan2(-o[1], -o[0])) - 90      # +Y away from the wall, towards the road
                for _ in range(own.choice((1, 2, 2, 3))):        # nobody sweeps any more: paper gathers in the gutter, then everywhere
                    m, e = own.uniform(-2.2, 2.2), own.choice((k - .35, k - .5, k + own.uniform(.5, max(.6, h - .3)), k - own.uniform(1, 3.5)))
                    cx, cy, big = x + o[0] * e + t[0] * m, y + o[1] * e + t[1] * m, own.uniform(.9, 1.5)
                    put(own.choice(("litter_a", "litter_b", "litter_c")), cx, cy, z(cx, cy) + (.157 if e > k else .008), own.uniform(0, 360), own.uniform(.30, .97), s=(big, big, 1), tone=own.random())
                d = rnd.random()
                if d < .34:                          # a heap at the kerb that keeps growing
                    cx, cy, first = x + o[0] * (k + .75), y + o[1] * (k + .75), rnd.uniform(.26, .5)
                    if not free(cx, cy, .9):
                        continue
                    for m in range(rnd.randint(6, 17)):
                        r, e = rnd.gauss(0, .95), rnd.gauss(0, .30)
                        bx, by, up = cx + t[0] * r + o[0] * e, cy + t[1] * r + o[1] * e, max(0, .42 - abs(r) * .3) * (m > 5) * rnd.random()
                        put("trash_bag" if rnd.random() < .8 else "box", bx, by, z(bx, by) + .15 + up, rnd.uniform(0, 360), first + m * rnd.uniform(.012, .03), s=(rnd.uniform(.85, 1.25),) * 3)
                elif d < .56 and h > 3.0:            # a home against the wall
                    e = k + .2 + h
                    first = rnd.uniform(.46, .95)
                    if rnd.random() < .55:
                        cx, cy = x + o[0] * (e - .95), y + o[1] * (e - .95)
                        if free(cx, cy, 1.15):
                            put("tent", cx, cy, z(cx, cy) + .15, face + rnd.uniform(-9, 9), first, s=(rnd.uniform(.95, 1.2),) * 3, num=(rnd.randrange(8),))
                            if rnd.random() < .45:
                                person("sit", cx + t[0] * 1.55, cy + t[1] * 1.55, face + rnd.uniform(-20, 20), first + .02)
                            if rnd.random() < .4 and free(cx - t[0] * 1.8, cy - t[1] * 1.8, .4):
                                put("cart", cx - t[0] * 1.8, cy - t[1] * 1.8, z(cx, cy) + .15, face + rnd.uniform(-70, 70), first, num=(rnd.randrange(8),))
                    else:
                        cx, cy = x + o[0] * (e - .06), y + o[1] * (e - .06)
                        if free(cx - o[0] * .8, cy - o[1] * .8, 1.3):
                            put("tarp", cx, cy, z(cx - o[0], cy - o[1]) + .15, face, first, num=(rnd.randrange(8),))
                            if rnd.random() < .5:
                                person("sit", cx - o[0] * .75 + t[0] * .6, cy - o[1] * .75 + t[1] * .6, face + rnd.uniform(-10, 10), first + .02)
                elif d < .60 and h > 3.2:            # warmth: a barrel with people round it
                    cx, cy, first = x + o[0] * (k + 1.3), y + o[1] * (k + 1.3), rnd.uniform(.64, .92)
                    if free(cx, cy, .9):
                        put("barrel", cx, cy, z(cx, cy) + .15, rnd.uniform(0, 360), first)
                        put("fx_fire", cx, cy, z(cx, cy) + .85, 0, first, tone=rnd.random(), num=(.62, 1.05))
                        light(cx, cy, z(cx, cy) + 1.75, 5200, 850, first)
                        for m in range(rnd.randint(2, 4)):
                            v = m * 1.7 + rnd.uniform(-.3, .3)
                            person("warm", cx + math.cos(v) * 1.05, cy + math.sin(v) * 1.05, math.degrees(v) + 90 + rnd.uniform(-12, 12), first + .01)
                elif d < .68:                        # people leaving with what they can carry
                    cx, cy, first = x + o[0] * (k + 1.1), y + o[1] * (k + 1.1), rnd.uniform(.13, .25)
                    if free(cx, cy, .7):
                        for m in range(rnd.randint(1, 3)):
                            v = rnd.uniform(-.6, .6)
                            person("wait", cx + t[0] * (m * .8 - .5), cy + t[1] * (m * .8 - .5) + v * .3, face + rnd.uniform(-40, 40), first, .5)
                            put("suitcase", cx + t[0] * (m * .8 - .1) - o[0] * .3, cy + t[1] * (m * .8 - .1) - o[1] * .3, z(cx, cy) + .15, face + rnd.uniform(-40, 40), first, .5, num=(rnd.randrange(6),))

    # the way out: cars stop where they are and never leave. Later some are gone, some are burnt
    t = json.load(open(os.path.join(HERE, "..", "..", "SourceData", "areas", "midtown_west", "traffic.json")))
    fires = 0
    for l in t["lanes"]:
        if l["name"] not in names or l["kind"] == "bike":
            continue
        others = [o for m, _, o in every if m != l["name"] and kind(o) != kind([p[:2] for p in l["points"]])]
        p, cum = l["points"], [0.0]
        for u, v in zip(p, p[1:]):
            cum.append(cum[-1] + math.dist(u[:2], v[:2]))
        s = rnd.uniform(0, 8)
        while s < cum[-1] - 4:
            i = max(0, min(len(p) - 2, bisect.bisect_right(cum, s) - 1))
            w = max(.01, cum[i + 1] - cum[i])
            f = (s - cum[i]) / w
            x, y, h = [p[i][m] + (p[i + 1][m] - p[i][m]) * f for m in range(3)]
            yaw = math.degrees(math.atan2(p[i + 1][1] - p[i][1], p[i + 1][0] - p[i][0]))
            s += rnd.uniform(6.3, 9.5) if abs(y - my) < 200 else rnd.uniform(8, 15)
            if not ok(x, y) or min([P_cross(x, y, o) for o in others] or [99]) < 9.5 or any(math.hypot(x - u, y - v) < 2.3 for u, v in cars):
                continue
            first, r = rnd.uniform(.10, .26), rnd.random()
            sort = rnd.choices(("suv", "sedan", "cross", "van", "taxi", "pickup"), (5, 5, 5, 2, 4, 1))[0]
            skew = rnd.gauss(0, 1.2) + (rnd.uniform(-16, 16) if rnd.random() < .12 else 0)
            if r < .16:
                h1 = rnd.uniform(.70, .92)
                put("car_" + sort, x, y, h, yaw + skew, first, h1, num=(rnd.uniform(0, 12),))
                put("burnt_" + sort, x, y, h - .06, yaw + skew, h1)
                if fires < 9 and rnd.random() < .5:
                    fires += 1
                    put("fx_fire", x, y, h + .75, 0, h1, h1 + .2, tone=rnd.random(), num=(2.5, 3.1))
                    put("fx_smoke", x, y, h + 1.7, 0, h1, h1 + .24, tone=rnd.random(), num=(9, 26))
                    light(x, y, h + 2.4, 21000, 1400, h1, h1 + .2)
            else:
                put("car_" + sort, x, y, h, yaw + skew, first, rnd.uniform(.42, .60) if r < .46 else 9.0, num=(rnd.uniform(0, 12),))

    # corners: police at first, barricades and their keepers at the end
    crews = [(24, 25), (26, 27), (28, 29), (30, 31)]
    main_, seen = [l for m, _, l in every if m in names], []
    for name, one, l in every:
        for m, _, o in every:
            if name == names[-1] and m != name and kind(o) != kind(l):
                for u, v in zip(l, l[1:]):
                    for g, q in zip(o, o[1:]):
                        dx, dy, ex, ey = v[0] - u[0], v[1] - u[1], q[0] - g[0], q[1] - g[1]
                        det = dx * ey - dy * ex
                        if abs(det) < 1e-6:
                            continue
                        f, k = ((g[0] - u[0]) * ey - (g[1] - u[1]) * ex) / det, ((g[0] - u[0]) * dy - (g[1] - u[1]) * dx) / det
                        if 0 <= f <= 1 and 0 <= k <= 1:
                            c = (u[0] + dx * f, u[1] + dy * f)
                            if ok(*c) and all(math.dist(c, b) > 20 for b in seen):
                                seen.append(c)
    seen.sort(key=lambda c: math.hypot(c[0] - mx, c[1] - my))
    for i, c in enumerate(seen[:9]):
        crew = crews[i % 4]
        for q, way in enumerate((0, 180) if i % 2 else (90, 270)):    # some corners close the avenue, some the side street
            w = math.radians(way)
            out_, off = (math.cos(w), math.sin(w)), 16.5 if way in (90, 270) else 14.0
            side = (-out_[1], out_[0])
            half = 5.6 if way in (90, 270) else 3.2
            first = rnd.uniform(.86, .95)
            if i < 3 and q == 0:                     # police close the junction while there still are police
                for m in range(4):
                    x, y = c[0] + out_[0] * (off + 3) + side[0] * (m * 2.6 - 3.9), c[1] + out_[1] * (off + 3) + side[1] * (m * 2.6 - 3.9)
                    put("sawhorse", x, y, z(x, y), way + 90 + rnd.uniform(-7, 7), rnd.uniform(.08, .15), .62)
                x, y = c[0] + out_[0] * (off + 6.5), c[1] + out_[1] * (off + 6.5)
                put("car_police", x, y, z(x, y), way + 90 + rnd.uniform(-25, 25), .07, .58, num=(1.4,))
            if i > 6:
                continue
            m = -half
            while m <= half:                         # a gap stays open at one side: this is where they take the toll
                if m < half - 2.4:
                    x, y = c[0] + out_[0] * off + side[0] * m, c[1] + out_[1] * off + side[1] * m
                    put(rnd.choice(("barricade_a", "barricade_b", "barricade_a", "jersey")), x, y, z(x, y), way - 90 + rnd.uniform(-8, 8), first + rnd.uniform(0, .04), s=(rnd.uniform(.9, 1.1),) * 3, num=(rnd.randrange(8),))
                m += 3.5
            x, y = c[0] + out_[0] * (off - 2.6) + side[0] * (half - 1), c[1] + out_[1] * (off - 2.6) + side[1] * (half - 1)
            put("barrel", x, y, z(x, y), 0, first)
            put("fx_fire", x, y, z(x, y) + .7, 0, first, tone=rnd.random(), num=(.66, 1.15))
            light(x, y, z(x, y) + 1.7, 5600, 900, first)
            for m in range(3):
                v = m * 2.0 + .4
                person("guard", x + math.cos(v) * 1.3, y + math.sin(v) * 1.3, (way - 90 if m else math.degrees(v) + 90) + rnd.uniform(-25, 25), first + .02)
            x, y = c[0] + out_[0] * (off + 1.4) + side[0] * -1.0, c[1] + out_[1] * (off + 1.4) + side[1] * -1.0
            put("tyres", x, y, z(x, y), rnd.uniform(0, 360), first)
    # smoke over the roofs, near and far, one after the other
    for i, (ang, far, high, wide) in enumerate(((20, 260, 150, 46), (75, 420, 210, 70), (128, 330, 170, 55), (170, 560, 260, 90), (205, 300, 160, 50), (248, 700, 330, 120), (290, 380, 190, 62), (330, 620, 280, 100), (100, 820, 360, 140), (350, 460, 220, 76))):
        if not first_ and i % 3:                      # the great columns are drawn from everywhere, so a few are enough
            continue
        x, y = mx + far * math.cos(math.radians(ang)), my + far * math.sin(math.radians(ang))
        put("fx_smoke", x, y, 16, 0, .58 + i * .036, tone=round(.05 + i * .093, 3), num=(wide, high))

    # pack by block and moment
    packs = {}
    for q in out:
        k = (int(q[1] // BLOCK), int(q[2] // BLOCK), round(q[13] / STEP), round(min(1.5, q[14]) / STEP))
        packs.setdefault(k, dict(parts=[], lights=[]))["parts"].append(q[:13])
    for q in lights:
        k = (int(q[0] // BLOCK), int(q[1] // BLOCK), round(q[5] / STEP), round(min(1.5, q[6]) / STEP))
        packs.setdefault(k, dict(parts=[], lights=[]))["lights"].append(q[:5])
    res = dict(packs=[dict(at=[(k[0] + .5) * BLOCK, (k[1] + .5) * BLOCK], since=round(k[2] * STEP, 3), till=round(k[3] * STEP, 3), **v) for k, v in sorted(packs.items())], folk=folk)
    json.dump(res, open(os.path.join(a.src, "collapse.json"), "w"), separators=(",", ":"))
    print("collapse: %d packs, %d shops, %d corners |" % (len(res["packs"]), len(shops), len(seen)), dict(n))
    print("pieces there at each stage:", {s: sum(q[13] <= s + 1e-6 < q[14] for q in out) for s in (0, .2, .4, .6, .8, 1.0)}, "people", {s: sum(q[5] <= s < q[6] for q in folk) for s in (0, .2, .4, .6, .8, 1.0)}, "lights", {s: sum(q[5] <= s < q[6] for q in lights) for s in (.6, .8, 1.0)})


if __name__ == "__main__":
    main()
