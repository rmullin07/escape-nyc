"""People who go in and out of shops, and the cars the player can drive.

    python -I plan_visits.py <area>       writes SourceData/areas/<area>/visits.json and Saved/drive_cars.json

A visitor lives between two shop doors on one side of a block: in at one, a while inside, out again, along the shops and in at the
other. The ends of the walk are behind the doors, so nobody ever appears out of thin air.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from plan_busy import Near


def main():
    a = P.Area(sys.argv[1])
    plan, rnd, near = os.path.join(a.src, "plan"), random.Random(61), Near(a)
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    z = lambda x, y: round(a.ground.at(x, y) - a.z0 + .15, 3)
    doors, solid = [], []
    for k, c in cells.items():
        doors += [(q[2], q[3], math.radians(q[5])) for q in c["parts"] if q[0] == "shop_door" and near.at(q[2], q[3], 19)]
        solid += [(q[1], q[2]) for q in c.get("props", []) if not q[0].startswith(("car_", "zebra", "line")) and near.at(q[1], q[2], 19)]
        f = os.path.join(plan, "dress_%s.json" % k)
        if os.path.exists(f):
            solid += [(q[2], q[3]) for q in json.load(open(f))["parts"] if q[0] in ("cafe_table", "cafe_chair", "newsbox", "mailbox", "bike_rack", "bike", "basket", "standpipe", "hatch") and near.at(q[2], q[3], 19)]
    out = []
    for i, (x, y, w) in enumerate(doors):
        along, away = (math.cos(w), math.sin(w)), (-math.sin(w), math.cos(w))
        for u, v, w2 in doors[i + 1:]:
            s, d = (u - x) * along[0] + (v - y) * along[1], (u - x) * away[0] + (v - y) * away[1]
            if abs((w2 - w + math.pi) % (2 * math.pi) - math.pi) > .1 or not 9 < abs(s) < 75 or abs(d) > 1.2:
                continue
            for off in (1.7, 2.1, 1.35, 2.6):
                P0 = lambda m, n: (x + along[0] * m + away[0] * n, y + along[1] * m + away[1] * n)
                g = math.copysign(1, s)
                go = [P0(0, -1.5), P0(0, .25), P0(g * .9, off * .8), P0(g * 2.2, off), P0(s - g * 2.2, off + d), P0(s - g * .9, d + off * .8), P0(s, d + .25), P0(s, d - 1.5)]
                m, bad = 2.2, False
                while m < abs(s) - 2.2:
                    p = P0(g * m, off + d * m / abs(s))
                    bad = bad or any(math.hypot(p[0] - q[0], p[1] - q[1]) < .62 for q in solid)
                    m += .4
                if not bad:
                    break
            else:
                continue
            for _ in range(rnd.choice((0, 1, 1, 2))):
                pts = go + go[-2::-1]
                half = sum(math.dist(p, q) for p, q in zip(go, go[1:]))
                sp = rnd.uniform(1.1, 1.35)
                t0 = rnd.uniform(12, 70)
                t1 = t0 + half / sp
                t2 = t1 + rnd.uniform(15, 80)
                legs = [[0, 0], [round(t0, 1), 0], [round(t1, 1), round(half, 2)], [round(t2, 1), round(half, 2)], [round(t2 + half / sp, 1), round(2 * half, 2)]]
                out.append(dict(points=[[round(p[0], 2), round(p[1], 2), z(*p)] for p in pts], legs=legs, period=round(legs[-1][0], 1), at=[round((x + u) / 2, 1), round((y + v) / 2, 1)], go=0, late=round(rnd.uniform(0, 3), 3), speed=round(sp, 3), rank=round(rnd.random(), 3)))
    rnd.shuffle(out)
    out = out[:260]
    json.dump(dict(visits=out), open(os.path.join(a.src, "visits.json"), "w"), separators=(",", ":"))
    # the drivable cars take the place of parked ones, with room in front to pull out
    f = os.path.join(a.src, "drive_from.json")
    old = json.load(open(f)) if os.path.exists(f) else {}
    for k, qs in old.items():
        cells[k]["props"] += [q for q in qs if q not in cells[k]["props"]]
    cars = [(q, k) for k, c in cells.items() for q in c.get("props", []) if q[0].startswith("car_") and near.at(q[1], q[2], 16)]
    spots, taken = [], {}
    for i, (tx, ty) in enumerate(((36, 5), (-3, 60), (10, -55), (-70, -4))):
        q, k = min(cars, key=lambda c: math.hypot(c[0][1] - tx, c[0][2] - ty))
        w = math.radians(q[4])
        spots.append([q[1], q[2], q[4], (4.3, 6.2, 7.1, 1.6)[i], q[3]])
        for p, m in cars:
            s, d = (p[1] - q[1]) * math.cos(w) + (p[2] - q[2]) * math.sin(w), -(p[1] - q[1]) * math.sin(w) + (p[2] - q[2]) * math.cos(w)
            if p is q or (0 < s < 8.5 and abs(d) < 1.6):
                taken.setdefault(m, []).append(p)
                cells[m]["props"].remove(p)
    json.dump(taken, open(f, "w"))
    json.dump(spots, open("D:/EscapeNewYork/Saved/drive_cars.json", "w"))
    for k in set(old) | set(taken):
        json.dump(cells[k], open(os.path.join(plan, "cell_%s.json" % k), "w"), separators=(",", ":"))
    print("doors %d, visitors %d, average round %.0f s | drivable cars %s, parked cars moved away %d" % (len(doors), len(out), sum(v["period"] for v in out) / max(1, len(out)), spots, sum(map(len, taken.values()))))


main()
