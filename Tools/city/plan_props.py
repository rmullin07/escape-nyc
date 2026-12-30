"""Add street furniture to a finished plan: trees, lamps, hydrants, parked cars, trash.

    python -I plan_props.py <area>

Run after plan_area.py. Trees come from the city's 2015 street tree census, lamps and
hydrants from OpenStreetMap. Parked cars, cans, bags and boxes are placed by rule along
real kerbs and fronts. Each cell file gains "props": [name, x, y, z, yaw, sx, sy, sz, tone].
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
from traffic import Flow
from green import Green

BIG = {"London planetree", "honeylocust", "Sophora", "pin oak", "American elm", "green ash", "silver maple", "willow oak", "American linden"}


CARS = {"car_silver_sedan_car": 5, "car_black_sedan_car": 5, "car_blue_sedan_car": 3, "car_beige_sedan_car": 3, "car_1990s_family_sedan": 3, "car_navy_blue_luxury_sedan": 3,
        "car_black_suv": 6, "car_blue_hatchback_car": 3, "car_beige_hatchback_car": 3, "car_burgundy_sedan_car": 2, "car_white_taxi_sedan": 1, "car_delivery_van": 3, "car_covered": 2}


def main():
    a = P.Area(sys.argv[1])
    plan = os.path.join(a.src, "plan")
    cells = {f[5:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("cell_")}
    for c in cells.values():
        c["props"] = []
    n, rnd = collections.Counter(), random.Random(11)
    curbs = P.Grid(8.0)
    for l in a.curb_lines:
        for p, q in zip(l, l[1:]):
            curbs.add_seg(p, q, 0)
    walls, near_by = P.Grid(8.0), P.around(a, cells)
    for c in list(cells.values()) + list(near_by.values()):
        for s in c["shells"]:
            r = [tuple(p) for p in s["ring"]]
            for i in range(len(r)):
                walls.add_seg(r[i - 1], r[i], 0)
    z = lambda x, y: a.ground.at(x, y) - a.z0
    rays = [(math.cos(i * math.pi / 12), math.sin(i * math.pi / 12)) for i in range(24)]

    def kerb(x, y, reach=9.0):
        best = None
        for d in rays:
            h = curbs.ray((x, y), d, reach)
            if h is not None and (best is None or h < best[0]):
                best = (h, d)
        return best

    def put(name, x, y, up=0.15, yaw=0.0, s=1.0, sz=None):
        k = "%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL))
        if k in cells:
            cells[k]["props"].append([name] + [round(v, 3) for v in (x, y, z(x, y) + up, yaw % 360, s, s, sz or s, rnd.uniform(0.75, 1.15))])
            n[name] += 1
    flow, plugs = Flow(a), []
    taken = collections.defaultdict(list)
    solid = collections.defaultdict(list)            # things a parked car or bag must not overlap

    def near(x, y, r):
        return any(math.hypot(px - x, py - y) < r for i in (-1, 0, 1) for j in (-1, 0, 1)
                   for px, py in solid[(math.floor(x / 4) + i, math.floor(y / 4) + j)])

    def mark(x, y):
        solid[(math.floor(x / 4), math.floor(y / 4))].append((x, y))
    for c in near_by.values():                       # what already stands across the border
        for q in c.get("props", []):
            mark(q[1], q[2])
            if q[0].startswith("car_"):
                taken[(math.floor(q[1] / 8), math.floor(q[2] / 8))].append((q[1], q[2]))
    for t in a.load("trees"):
        if t.get("status") != "Alive":
            continue
        x, y = a.loc(t["longitude"], t["latitude"])
        h = min(15.0, 4.8 + P.num(t.get("tree_dbh")) * 2.54 * 0.14)
        kind = rnd.choice(("tree_a", "tree_b")) if t.get("spc_common") in BIG else rnd.choice(("tree_a", "tree_c", "tree_c"))
        put(kind, x, y, 0.12, rnd.uniform(0, 360), h * rnd.uniform(0.92, 1.08), h * rnd.uniform(0.92, 1.1))
        mark(x, y)
    for e in a.osm:
        if e["type"] != "node":
            continue
        tg = e.get("tags", {})
        x, y = a.loc(e["lon"], e["lat"])
        if tg.get("highway") == "street_lamp":
            k = kerb(x, y)
            put("lamp", x, y, 0.15, math.degrees(math.atan2(-k[1][0], k[1][1])) if k else 0)
            mark(x, y)
        elif tg.get("emergency") == "fire_hydrant":
            k = kerb(x, y)
            plugs.append((x, y))
            put("hydrant", x, y, 0.15, math.degrees(math.atan2(-k[1][0], k[1][1])) if k else 0)
            mark(x, y)
    # Lamps are mapped on few streets, so fill long unlit kerbs about every 40 m.
    rings, loose = chain(a.curb_lines)
    outlines = [r + [r[0]] for r in (P.simplify(q[:-1], 0.25) for q in rings)] + loose
    for l in outlines:
        run, last = 0.0, -99.0
        for p, q in zip(l, l[1:]):
            w = math.dist(p, q)
            if w < 0.3:
                continue
            t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
            s = 0.0
            while s < w:
                x, y = p[0] + t[0] * s, p[1] + t[1] * s
                for o in ((t[1], -t[0]), (-t[1], t[0])):
                    # the road side is the one where the next kerb is a road's width away
                    across = curbs.ray((x + o[0] * .3, y + o[1] * .3), o, 30)
                    back = walls.ray((x, y), (-o[0], -o[1]), 14)
                    if across is None or across < 5.5 or back is None or w < 12 or not 7 < s < w - 7:
                        continue
                    if run + s - last > 40 and not near(x - o[0] * .5, y - o[1] * .5, 3.5):
                        if not any(math.hypot(q0[1] - x, q0[2] - y) < 24 for k in ("%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL)),)
                                   if k in cells for q0 in cells[k]["props"] if q0[0] == "lamp"):
                            put("lamp", x - o[0] * .5, y - o[1] * .5, 0.15, math.degrees(math.atan2(-o[0], o[1])))
                            mark(x - o[0] * .5, y - o[1] * .5)
                        last = run + s
                    cx, cy = x + o[0] * 1.2, y + o[1] * 1.2
                    g = (math.floor(cx / 8), math.floor(cy / 8))
                    free = all(math.hypot(px - cx, py - cy) > 5.9 for m in (-1, 0, 1) for k in (-1, 0, 1) for px, py in taken[(g[0] + m, g[1] + k)])
                    d = flow.at(cx, cy)
                    # not at a hydrant, not on a corner, and only beside a mapped street
                    if free and rnd.random() < 0.74 and d and d[0] < 14 and abs(d[1] * t[0] + d[2] * t[1]) > .9 and all(math.hypot(px - cx, py - cy) > 4.6 for px, py in plugs) and 9 < s < w - 9:
                        put(rnd.choices(list(CARS), list(CARS.values()))[0], cx, cy, 0.0, math.degrees(math.atan2(d[2], d[1])) + rnd.uniform(-1.2, 1.2), 1.0)
                        taken[g].append((cx, cy))
                    break
                s += 2.0
            run += w
    for c in list(cells.values()):
        for q in [q for q in c["parts"] if q[0] in ("stoop", "shop_window", "shop_shutter")]:
            x, y, yaw = q[2], q[3], math.radians(q[5])
            o = (-math.sin(yaw), math.cos(yaw))
            u = (o[1], -o[0])
            if q[0] == "stoop" and rnd.random() < 0.4:
                for i in range(rnd.randint(1, 3)):
                    put("trash_can", x + u[0] * (1.25 + i * .7) + o[0] * .45, y + u[1] * (1.25 + i * .7) + o[1] * .45, 0.15, rnd.uniform(0, 360))
            if rnd.random() < 0.10:
                h = curbs.ray((x, y), o, 12)
                if h and h > 2.2 and not near(x + o[0] * (h - .7), y + o[1] * (h - .7), 1.8):
                    bx, by = x + o[0] * (h - .75), y + o[1] * (h - .75)
                    for i in range(rnd.randint(3, 7)):
                        put("trash_bag", bx + rnd.uniform(-1, 1) * u[0] + rnd.uniform(-.3, .3) * o[0], by + rnd.uniform(-1, 1) * u[1] + rnd.uniform(-.3, .3) * o[1],
                            0.14 + (.33 if i > 4 else 0), rnd.uniform(0, 360), rnd.uniform(.95, 1.35))
                    for i in range(rnd.randint(0, 2)):
                        put("box", bx + rnd.uniform(-1.3, 1.3) * u[0], by + rnd.uniform(-1.3, 1.3) * u[1], 0.15, rnd.uniform(0, 360), rnd.uniform(.9, 1.4))
                    mark(bx, by)
    # park trees are not in the street tree census: scatter some on the lawns, with their own dice so the rest stays put
    lawn, dice, stand = Green(a), random.Random(23), collections.defaultdict(list)
    for k in sorted(cells):
        i, j = map(int, k.split("_"))
        for _ in range(130):
            x, y = (i + dice.random()) * P.CELL, (j + dice.random()) * P.CELL
            kind, h, turn = dice.choice(("tree_a", "tree_b", "tree_b", "tree_c")), dice.uniform(7, 15), dice.uniform(0, 360)
            g = (math.floor(x / 9), math.floor(y / 9))
            if lawn.value(x, y) < 1.3 or near(x, y, 4) or any(math.hypot(px - x, py - y) < 8.5 for m in (-1, 0, 1) for n2 in (-1, 0, 1) for px, py in stand[(g[0] + m, g[1] + n2)]):
                continue
            put(kind, x, y, 0.14, turn, h, h)
            stand[g].append((x, y))
            n["park trees"] += 1
    for k, c in cells.items():
        json.dump(c, open(os.path.join(plan, "cell_%s.json" % k), "w"), separators=(",", ":"))
    print("props:", dict(n))


if __name__ == "__main__":
    main()
