"""Outdoor tables in front of the places that sell food and drink on the busy streets, with people sitting at them.

    python -I plan_tables.py <area>       after plan_people.py --busy and dress.py (safe to run again)

Adds tables and chairs to plan/dress_<cell>.json, writes the seated people to SourceData/areas/<area>/tables.json
and the changed cells to Saved/tables_<area>.txt. A table only stands where nobody walks.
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
from plan_busy import Near

ROOT = os.path.join(HERE, "..", "..")
FOOD = {"bagels", "bakery", "bao", "bar", "cafe", "curry", "deli", "diner", "gyro", "icecream", "pierogi", "pizza", "ramen", "sushi", "taco", "tea", "trattoria", "vegan", "wok"}
PIECES = ("cafe_table", "cafe_chair")
LANE = .55                                           # metres kept free between a chair and the middle of a walking lane


def main(name):
    a = P.Area(name)
    plan, near, rnd = os.path.join(a.src, "plan"), Near(a), random.Random(47)
    kinds = [k for k in open(os.path.join(ROOT, "SourceAssets", "Signs", "kinds.txt")).read().split("\n") if k.strip()]
    kinds = [k.strip() for k in kinds]
    lanes, solid = P.Grid(8.0), collections.defaultdict(list)
    for f in ("people.json", "busy.json"):
        d = json.load(open(os.path.join(a.src, f)))
        for q in d["routes"]:
            pts = q["points"]
            for u, v in zip(pts, pts[1:] + pts[:1]):
                lanes.add_seg(tuple(u[:2]), tuple(v[:2]), 0)
        for q in d["standing"] + d.get("living", []):
            solid[(math.floor(q[0] / 4), math.floor(q[1] / 4))].append((q[0], q[1], .45))
        for q in d["crossers"]:
            for u, v in zip(q["points"], q["points"][1:]):
                lanes.add_seg(tuple(u[:2]), tuple(v[:2]), 0)
    dress = {f[6:-5]: json.load(open(os.path.join(plan, f))) for f in os.listdir(plan) if f.startswith("dress_")}
    cells = {k: json.load(open(os.path.join(plan, "cell_%s.json" % k))) for k in dress}
    for k, c in cells.items():
        for q in c.get("props", []):
            if q[0] not in ("rail", "line_yellow") and not q[0].startswith("car_"):
                solid[(math.floor(q[1] / 4), math.floor(q[2] / 4))].append((q[1], q[2], .35))
        for q in c["parts"]:
            if q[0] == "stoop":
                w = math.radians(q[5])
                for d in (.4, 1.1, 1.8):
                    x, y = q[2] - math.sin(w) * d, q[3] + math.cos(w) * d
                    solid[(math.floor(x / 4), math.floor(y / 4))].append((x, y, .8))
    changed = set()
    for k, d in dress.items():
        old = len(d["parts"])
        d["parts"] = [q for q in d["parts"] if q[0] not in PIECES]
        if len(d["parts"]) != old:
            changed.add(k)
        for q in d["parts"]:
            if q[0] in ("hatch", "bike", "bike_rack", "newsbox", "basket", "mailbox", "standpipe"):
                solid[(math.floor(q[2] / 4), math.floor(q[3] / 4))].append((q[2], q[3], .75 if q[0] == "hatch" else .4))

    def lane(x, y):
        best = 9.0
        for i in range(12):
            h = lanes.ray((x, y), (math.cos(i * math.pi / 6), math.sin(i * math.pi / 6)), 3.0)
            if h is not None:
                best = min(best, h)
        return best

    def free(x, y, r):
        g = (math.floor(x / 4), math.floor(y / 4))
        return not any(math.hypot(p - x, q - y) < r + s for i in (-1, 0, 1) for j in (-1, 0, 1) for p, q, s in solid.get((g[0] + i, g[1] + j), ()))
    sitting, tables, shops, why = [], 0, 0, collections.Counter()
    for k, d in sorted(dress.items()):
        doors = [(q[2], q[3]) for q in cells[k]["parts"] if q[0] == "shop_door"]
        shut = [(q[2], q[3]) for q in cells[k]["parts"] if q[0] == "shop_shutter"]
        for b in [q for q in d["parts"] if q[0] == "shop_board"]:
            x, y, yaw, wide, idx = b[2], b[3], b[5], b[6], int(b[10])
            if not near.at(x, y, 19) or kinds[idx % len(kinds)] not in FOOD:
                continue
            w = math.radians(yaw)
            t, out = (math.cos(w), math.sin(w)), (-math.sin(w), math.cos(w))
            shops += 1
            put, u = 0, -wide / 2 + .95
            while u < wide / 2 - .9:
                deep = .52
                cx, cy = x + t[0] * u + out[0] * deep, y + t[1] * u + out[1] * deep
                spots = [(cx + t[0] * s, cy + t[1] * s) for s in (-.62, 0, .62)]
                bad = "door" if any(math.hypot(p - cx, q - cy) < 1.55 for p, q in doors) else "shut" if any(math.hypot(p - cx, q - cy) < 1.2 for p, q in shut) \
                    else "lane" if min(lane(*s) for s in spots) < LANE else "thing" if not all(free(p, q, .3) for p, q in spots) else ""
                if bad:
                    why[bad] += 1
                    u += .25
                    continue
                z = round(a.ground.at(cx, cy) - a.z0 + .15, 3)
                tone = rnd.uniform(.85, 1.1)
                d["parts"].append(["cafe_table", ""] + [round(v, 3) for v in (cx, cy, z, (yaw + rnd.uniform(-20, 20)) % 360, 1, 1, 1, tone)] + [0] * 4)
                here = rnd.choices((0, 1, 2), (.22, .33, .45))[0]
                sides = [-1, 1]
                rnd.shuffle(sides)
                rank = round(rnd.random(), 3)
                for i, s in enumerate(sides):
                    used = i < here
                    off = .62 if used else .55
                    px, py = cx + t[0] * s * off, cy + t[1] * s * off
                    face = (yaw + (90 if s > 0 else -90) + rnd.uniform(-9, 9) * (1 if used else 2.5)) % 360      # +Y of the chair looks at the table
                    d["parts"].append(["cafe_chair", ""] + [round(v, 3) for v in (px, py, z, face, 1, 1, 1, tone)] + [0] * 4)
                    if used:
                        sitting.append([round(px, 3), round(py, 3), z, round(face, 1), rank])
                    solid[(math.floor(px / 4), math.floor(py / 4))].append((px, py, .3))
                changed.add(k)
                put += 1
                tables += 1
                u += 2.0 + rnd.uniform(0, .5)
    for k in changed:
        json.dump(dress[k], open(os.path.join(plan, "dress_%s.json" % k), "w"), separators=(",", ":"))
    json.dump(dict(sitting=sitting), open(os.path.join(a.src, "tables.json"), "w"), separators=(",", ":"))
    open(os.path.join(ROOT, "Saved", "tables_%s.txt" % name), "w").write("\n".join(sorted(changed)))
    print("food places %d | tables %d | seated %d | cells %d | places refused %s" % (shops, tables, len(sitting), len(changed), dict(why)))


if __name__ == "__main__":
    main(sys.argv[1])