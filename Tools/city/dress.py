"""Dress finished cells: give each shop a name, interior and awning, and add what collects on a real street.

    python -I dress.py <area> [pilot | all]     pilot: St Marks Place and 2nd Avenue only

Reads the plan and leaves it alone. Writes SourceData/areas/<area>/plan/dress_<cell>.json:
  data   {facade part number: [a, b, c, d]}   extra numbers for that instance's material
  drop   facade parts replaced by a dressed version
  parts  [piece, wall material, x, y, z, yaw, sx, sy, sz, tone, a, b, c, d]
and Saved/dress_<area>.txt (cells) and SourceAssets/Signs/streets.txt (street names, in sheet order).
Every choice comes from the position, so running it again gives the same street.
"""
import collections
import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from green import inside
from make_ground import chain

ROOT = os.path.join(HERE, "..", "..")
ROADS = ("residential", "tertiary", "secondary", "primary", "unclassified", "living_street")
SHORT, BOARDS, PAPERS, TAGS = 64, 128, 32, 32
NAMES = os.path.join(ROOT, "SourceAssets", "Signs", "streets.txt")
SHORTER = (("Saint Mark's Place", "St Marks Pl"), ("Saint Marks Place", "St Marks Pl"), ("Avenue of the Americas", "6 Av"), ("Street", "St"), ("Avenue", "Av"), ("Place", "Pl"), ("Square", "Sq"),
           ("Boulevard", "Blvd"), ("East ", "E "), ("West ", "W "), ("Saint ", "St "), ("South", "S"), ("North", "N"))


def street(n):
    for a, b in SHORTER:
        n = n.replace(a, b)
    return re.sub(r"(\d+)(st|nd|rd|th) ", r"\1 ", n)


def names(add):
    """Street names in a fixed order: new ones go to the end, so signs already placed stay right."""
    have = open(NAMES, encoding="utf-8").read().split("\n") if os.path.exists(NAMES) else []
    have = [h for h in have if h]
    have += sorted(set(add) - set(have))
    os.makedirs(os.path.dirname(NAMES), exist_ok=True)
    open(NAMES, "w", encoding="utf-8").write("\n".join(have))
    return {n: i for i, n in enumerate(have[:512])}


class Dresser:
    def __init__(self, name, pilot):
        self.a = a = P.Area(name)
        plan = os.path.join(a.src, "plan")
        own = P.placed(name)
        newer = set()                                # cells a later area took over are dressed there
        top = os.path.join(a.src, "..")
        for s in os.listdir(top):
            f = os.path.join(top, s, "area.json")
            if os.path.exists(f) and name in json.load(open(f)).get("with", []):
                newer |= P.placed(s)
        self.cells = {}
        for f in os.listdir(plan):
            k = f[5:-5]
            if f.startswith("cell_") and k in own and k not in newer and (not pilot or self.pilot(k)):
                self.cells[k] = json.load(open(os.path.join(plan, f)))
        self.plan, self.out = plan, {k: dict(data={}, drop=[], parts=[]) for k in self.cells}
        self.count, self.solid = collections.Counter(), collections.defaultdict(list)
        self.near = P.around(a, self.cells)
        self.curbs, self.walls = P.Grid(8.0), P.Grid(8.0)
        for l in a.curb_lines:
            for p, q in zip(l, l[1:]):
                self.curbs.add_seg(p, q, 0)
        for c in list(self.cells.values()) + list(self.near.values()):
            for s in c["shells"]:
                r = [tuple(p) for p in s["ring"]]
                for i in range(len(r)):
                    self.walls.add_seg(r[i - 1], r[i], 0)
            for q in c.get("props", []):
                if q[0] not in ("rail", "line_yellow", "trash_bag", "box"):
                    self.mark(q[1], q[2])

    @staticmethod
    def pilot(k):
        i, j = map(int, k.split("_"))
        return -2 <= i <= 3 and j in (-1, 0) or i in (-1, 0) and -7 <= j <= 4

    def mark(self, x, y):
        self.solid[(math.floor(x / 4), math.floor(y / 4))].append((x, y))

    def free(self, x, y, r):
        n = math.ceil(r / 4)
        g = (math.floor(x / 4), math.floor(y / 4))
        return not any(math.hypot(p - x, q - y) < r for i in range(-n, n + 1) for j in range(-n, n + 1) for p, q in self.solid.get((g[0] + i, g[1] + j), ()))

    def z(self, x, y):
        return self.a.ground.at(x, y) - self.a.z0

    def put(self, piece, x, y, z, yaw=0.0, s=(1, 1, 1), tone=1.0, data=(), mat="", cell=None):
        k = cell or "%d_%d" % (math.floor(x / P.CELL), math.floor(y / P.CELL))
        if k in self.out:
            d = [round(v, 3) for v in data] + [0] * (4 - len(data))
            self.out[k]["parts"].append([piece, mat] + [round(v, 3) for v in (x, y, z, yaw % 360, *s, tone)] + d)
            self.count[piece] += 1

    # ---- shops
    def shops(self, k):
        c, o = self.cells[k], self.out[k]
        rnd = random.Random("shop" + k)
        deck = list(range(SHORT)), list(range(SHORT, BOARDS))
        for d in deck:
            rnd.shuffle(d)
        turn = [0, 0]
        bays = [(n, p) for n, p in enumerate(c["parts"]) if p[0] in ("shop_window", "shop_door", "shop_shutter")]
        for n, p in enumerate(c["parts"]):
            if p[0] != "shop_sign":
                continue
            x, y, z, yaw, W, tone = p[2], p[3], p[4], p[5], p[6], p[9]
            w = math.radians(yaw)
            t, out = (math.cos(w), math.sin(w)), (-math.sin(w), math.cos(w))
            mine = []
            for m, q in bays:
                dx, dy = q[2] - x, q[3] - y
                u, v = dx * t[0] + dy * t[1], dx * out[0] + dy * out[1]
                if abs(v) < .1 and abs(u) < W / 2 and abs((q[5] - yaw + 180) % 360 - 180) < 1:
                    mine.append((u, m, q))
            mine.sort()
            if not mine:
                continue
            o["drop"].append(n)
            units = max(1, round(W / 7.0)) if W > 9.5 else 1
            units = min(units, len(mine))
            for i in range(units):
                part = mine[i * len(mine) // units:(i + 1) * len(mine) // units]
                bw = W / len(mine)
                u0, u1 = part[0][0] - bw / 2, part[-1][0] + bw / 2
                wide, mid = u1 - u0, (u0 + u1) / 2
                long = 1 if wide > 5.0 and rnd.random() < .6 else 0
                idx = deck[long][turn[long] % 64]
                turn[long] += 1
                at = lambda u, h, d: (x + t[0] * u + out[0] * d, y + t[1] * u + out[1] * d, h)
                foot = part[0][2][4]
                sz = part[0][2][8]
                shut = all(q[0] == "shop_shutter" for _, _, q in part)
                # signs differ in height, reach and proportion from shop to shop
                self.put("shop_board", *at(mid, z + rnd.uniform(-.05, .08), 0), yaw, (wide - rnd.uniform(.02, .3), rnd.uniform(.7, 1.5), rnd.uniform(.85, 1.08)), tone, (idx, wide), cell=k)
                cloth = rnd.randrange(12) + (rnd.random() < .35) * 12
                if rnd.random() < (.15 if shut else .46):
                    piece = rnd.choice(("awning_slope", "awning_slope", "awning_round"))
                    drop, reach = rnd.uniform(-.04, .05), rnd.uniform(.75, 1.15)
                    for u, m, q in part:
                        self.put(piece, *at(u, foot + drop, 0), yaw, (bw / 2.2, reach, sz), tone, (cloth, wide, u - mid), cell=k)
                    if piece == "awning_slope":
                        for u in (u0 + .02, u1 - .02):
                            self.put("awning_end", *at(u, foot + drop, 0), yaw, (1, reach, sz), tone, (cloth, wide, u - mid), cell=k)
                if rnd.random() < .3:
                    u = rnd.choice((u0 + .25, u1 - .25))
                    self.put("shop_blade", *at(u, z + rnd.uniform(.85, 1.2), 0), yaw, (1, rnd.uniform(.75, 1), 1), tone, (idx if idx < SHORT else rnd.randrange(SHORT), 2.4), cell=k)
                neon = not shut and rnd.random() < .35
                for u, m, q in part:
                    o["data"][m] = [idx, round(wide, 2), round(u - mid, 3), round(q[6], 3)]
                    door = q[0] == "shop_door"
                    if q[0] == "shop_shutter":
                        if rnd.random() < .62:
                            s = rnd.uniform(.7, 1.02)
                            self.put("tag", *at(u + rnd.uniform(-.2, .2), foot + rnd.uniform(.3, 1.4), -.05), yaw, (s * bw / 2.2, 1, s), 1, (rnd.randrange(TAGS),), cell=k)
                        continue
                    if door:
                        for s in (-1, 1):
                            if rnd.random() < .4:
                                self.put("paper", *at(u + s * .78 * bw / 2.2, foot + rnd.uniform(1.0, 1.5), -.07), yaw, (.62, 1, rnd.uniform(.35, .6)), 1, (rnd.randrange(14, PAPERS),), cell=k)
                        continue
                    if neon:
                        self.put("neon_open", *at(u + rnd.uniform(-.4, .4), foot + rnd.uniform(1.9, 2.3), -.05), yaw, (1, 1, 1), 1, cell=k)
                        neon = False
                    for _ in range(rnd.choice((0, 0, 1, 1, 2, 4))):
                        s = rnd.uniform(.45, .95)
                        self.put("paper", *at(u + rnd.uniform(-.65, .65) * bw / 2.2, foot + rnd.uniform(.65, 1.7), -.07 + rnd.uniform(0, .008)), yaw + rnd.uniform(-1, 1), (s, 1, s * rnd.uniform(.7, 1)), 1, (rnd.randrange(PAPERS),), cell=k)
                if rnd.random() < .4:
                    u = next((u for u, m, q in part if q[0] != "shop_door"), None)
                    if u is not None and bw > 1.7:
                        hx, hy, _ = at(u, 0, .75)
                        self.put("hatch", *at(u, self.z(hx, hy) + .155, 0), yaw, tone=rnd.uniform(.7, 1.1), cell=k)

    # ---- fronts
    def fronts(self, k):
        """Window frames get a colour per building; walls get pipes, tags, bills and now and then a shed."""
        c, o = self.cells[k], self.out[k]
        for n, p in enumerate(c["parts"]):
            if p[0].startswith("panel_"):
                h = random.Random("%s%s" % (p[1], p[9])).randrange(16)
                o["data"][n] = [h, 1, round((p[2] * 7.31 + p[3] * 3.17 + p[4] * 5.77) % 1, 3)]
        doors = [p for p in c["parts"] if p[0] == "panel_door"]
        rnd = random.Random("front" + k)
        for p in doors:
            w = math.radians(p[5])
            t, out = (math.cos(w), math.sin(w)), (-math.sin(w), math.cos(w))
            for s in (-1, 1):
                x, y = p[2] + t[0] * s * rnd.uniform(1.6, 2.6), p[3] + t[1] * s * rnd.uniform(1.6, 2.6)
                g = self.z(x + out[0], y + out[1]) + .15
                if rnd.random() < .22:
                    self.put("standpipe", x, y, g - .1, p[5], cell=k)
                elif rnd.random() < .2:
                    q = rnd.uniform(.4, .75)
                    self.put("tag", x + out[0] * .012, y + out[1] * .012, g + rnd.uniform(.5, 1.1), p[5], (q, 1, q), 1, (rnd.randrange(TAGS),), cell=k)
        for s in c["shells"]:
            r, plain = [tuple(p) for p in s["ring"]], {(tuple(p), tuple(q)) for p, q in s["plain"]}
            for i in range(len(r)):
                p, q = r[i], r[(i + 1) % len(r)]
                w = math.dist(p, q)
                if w < 4 or (p, q) in plain:
                    continue
                t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
                out = (t[1], -t[0])
                yaw = math.degrees(math.atan2(-out[0], out[1]))
                if rnd.random() < .3:
                    self.put("drainpipe", p[0] + t[0] * .14, p[1] + t[1] * .14, s["z"], yaw, (1, 1, s["h"] - .5), cell=k)
                m = ((p[0] + q[0]) / 2 + out[0] * .1, (p[1] + q[1]) / 2 + out[1] * .1)
                kerb = self.curbs.ray(m, out, 14)
                if kerb and 3.6 < kerb and w > 9 and s["h"] > 11 and rnd.random() < .055:
                    n = int(w / 2.4)
                    spots = [(p[0] + t[0] * (w / 2 + (v - (n - 1) / 2) * 2.4), p[1] + t[1] * (w / 2 + (v - (n - 1) / 2) * 2.4)) for v in range(n)]
                    if all(self.free(x + out[0] * d, y + out[1] * d, 1.3) for x, y in spots for d in (1.2, 2.6)):
                        for x, y in spots:
                            g = self.z(x + out[0] * 1.5, y + out[1] * 1.5) + .15
                            self.put("shed", x, y, g, yaw, tone=rnd.uniform(.85, 1.1), data=(rnd.random(),), cell=k)
                            if rnd.random() < .5:
                                for v in range(rnd.randint(1, 3)):
                                    self.put("paper", x - t[0] * (.7 - .55 * v) + out[0] * 2.885, y - t[1] * (.7 - .55 * v) + out[1] * 2.885, g + 2.88, yaw, (1, 1, .9), 1, (rnd.randrange(14),), cell=k)
                            self.mark(x + out[0] * 2.7, y + out[1] * 2.7)

    # ---- roofs
    def roofs(self, k):
        rnd = random.Random("roof" + k)
        for s in self.cells[k]["shells"]:
            r = [tuple(p) for p in s["ring"]]
            size, z = abs(P.area(r)), s["z"] + s["h"] - .6
            if size < 60 or s["h"] < 6:
                continue
            xs, ys, used = [p[0] for p in r], [p[1] for p in r], []
            yaw = math.degrees(math.atan2(r[1][1] - r[0][1], r[1][0] - r[0][0]))

            def spot(clear):
                for _ in range(24):
                    x, y = rnd.uniform(min(xs), max(xs)), rnd.uniform(min(ys), max(ys))
                    if inside(x, y, r) and not any(inside(x, y, [tuple(p) for p in h]) for h in s["holes"]) and all(math.dist((x, y), u[:2]) > clear + u[2] for u in used):
                        if all(P_dist((x, y), r[i - 1], r[i]) > clear for i in range(len(r))):
                            used.append((x, y, clear))
                            return x, y
            old = s["brick"] not in ("metal", "plaster")
            if old and s["h"] > 17 and size > 170 and rnd.random() < .45:
                p = spot(2.3)
                if p:
                    q = rnd.uniform(.85, 1.1)
                    self.put("roof_tank", *p, z, rnd.uniform(0, 90), (q, q, q), rnd.uniform(.7, 1.15), cell=k)
            if rnd.random() < .8:
                p = spot(2.2)
                if p:
                    self.put("roof_bulkhead", *p, z, yaw + rnd.choice((0, 90, 180, 270)), tone=rnd.uniform(.75, 1.1), mat=s["brick"], cell=k)
            for piece, most, clear in (("roof_chimney", 2 if old else 0, .8), ("roof_ac", 2 if s["h"] > 12 else 1, 1.2), ("roof_vent", 4, .4)):
                for _ in range(rnd.randint(0, most)):
                    p = spot(clear)
                    if p:
                        q = rnd.uniform(.8, 1.2)
                        self.put(piece, *p, z, yaw + rnd.choice((0, 90)), (q, q, q), rnd.uniform(.75, 1.1), mat=s["brick"] if piece == "roof_chimney" else "", cell=k)

    # ---- kerbs and roads
    def kerbs(self):
        a = self.a
        rings, loose = chain(a.curb_lines)
        rnd = random.Random("kerb" + a.name)
        for l in [r + [r[0]] for r in (P.simplify(q[:-1], .25) for q in rings)] + loose:
            for p, q in zip(l, l[1:]):
                w = math.dist(p, q)
                if w < 6 or not any("%d_%d" % (math.floor(e[0] / P.CELL), math.floor(e[1] / P.CELL)) in self.cells for e in (p, q, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))):
                    continue
                t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
                m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                road = None
                for o in ((t[1], -t[0]), (-t[1], t[0])):      # the road side is where the next kerb is a road's width away
                    d = self.curbs.ray((m[0] + o[0] * .3, m[1] + o[1] * .3), o, 34)
                    b = self.walls.ray(m, (-o[0], -o[1]), 16)
                    if d and d > 5 and b:
                        road, deep = o, b
                if not road:
                    continue
                yaw = math.degrees(math.atan2(-road[0], road[1]))     # +Y of a piece faces the road
                s = rnd.uniform(1, 3)
                while s < w - 1:
                    x, y = p[0] + t[0] * s, p[1] + t[1] * s
                    end = min(s, w - s)
                    e = rnd.random()
                    ix, iy = x - road[0] * .55, y - road[1] * .55
                    g = self.z(ix, iy) + .15
                    if self.free(ix, iy, 1.5):
                        if end < 5 and e < .5:
                            self.put("basket", ix, iy, g, rnd.uniform(0, 360), tone=rnd.uniform(.7, 1.1), data=(0,))
                            self.mark(ix, iy)
                        elif end < 14 and e < .62 and deep > 3.2:
                            for v in range(rnd.randint(1, 4)):
                                vx, vy = ix + t[0] * v * .56, iy + t[1] * v * .56
                                self.put("newsbox", vx, vy, g, yaw + 180 + rnd.uniform(-4, 4), tone=rnd.uniform(.75, 1.05), data=(rnd.randrange(1, 8), rnd.randrange(14)))
                                self.mark(vx, vy)
                        elif e < .74:
                            self.put("post_rules", ix, iy, g, yaw + rnd.choice((90, -90)) + rnd.uniform(-8, 8), data=(rnd.randrange(16),))
                            self.mark(ix, iy)
                        elif e < .86 and deep > 3.2:
                            for v in range(rnd.randint(1, 3)):
                                vx, vy = ix + t[0] * v * 1.1, iy + t[1] * v * 1.1
                                if self.free(vx, vy, .9) or v == 0:
                                    self.put("bike" if rnd.random() < .55 else "bike_rack", vx - road[0] * .4, vy - road[1] * .4, g, yaw + 90 + rnd.uniform(-7, 7), tone=1, data=(rnd.randrange(12),))
                                    self.mark(vx, vy)
                        elif e < .88:
                            self.put("mailbox", ix, iy, g, yaw + 180)
                            self.mark(ix, iy)
                    if rnd.random() < .45:           # litter gathers in the gutter
                        self.put(rnd.choice(("litter_a", "litter_b", "litter_c")), x + road[0] * .35, y + road[1] * .35, self.z(x + road[0] * .35, y + road[1] * .35) + .006, rnd.uniform(0, 360), (.9, .9, 1), data=(rnd.random(),))
                    if rnd.random() < .16:
                        d = deep - .5
                        self.put(rnd.choice(("litter_a", "litter_b", "litter_c")), x - road[0] * d, y - road[1] * d, self.z(x - road[0] * d, y - road[1] * d) + .156, rnd.uniform(0, 360), (.5, .5, 1), data=(rnd.random(),))
                    if end < 9 and rnd.random() < .3:
                        self.put("drain", x + road[0] * .3, y + road[1] * .3, self.z(x + road[0] * .3, y + road[1] * .3) + .004, yaw)
                    s += rnd.uniform(3.2, 6.5)
        for k, c in self.cells.items():              # a street tree stands in a pit, not in the paving
            for q in c.get("props", []):
                if q[0].startswith("tree"):
                    best = None
                    for i in range(16):
                        d = (math.cos(i * math.pi / 8), math.sin(i * math.pi / 8))
                        h = self.curbs.ray((q[1], q[2]), d, 3.2)
                        if h is not None and (best is None or h < best[0]):
                            best = (h, d)
                    if best and best[0] > .15:
                        shift = max(0, .98 - best[0])
                        self.put("tree_pit", q[1] - best[1][0] * shift, q[2] - best[1][1] * shift, self.z(q[1], q[2]) + .15, math.degrees(math.atan2(-best[1][0], best[1][1])), tone=random.Random(q[1]).uniform(.7, 1.1), cell=k)

    def roads(self):
        a, seen, node = self.a, set(), collections.defaultdict(list)
        ways = []
        for e in a.osm:
            t = e.get("tags", {})
            if e["type"] != "way" or e["id"] in seen or t.get("highway") not in ROADS or t.get("bridge", "no") != "no" or t.get("tunnel", "no") != "no":
                continue
            seen.add(e["id"])
            g = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
            ways.append((t.get("name"), g))
            for i, p in enumerate(g):
                n = g[i + 1] if i + 1 < len(g) else g[i - 1]
                if t.get("name") and math.dist(p, n) > .1:
                    node[(round(p[0], 1), round(p[1], 1))].append((street(t["name"]), ((n[0] - p[0]) / math.dist(p, n), (n[1] - p[1]) / math.dist(p, n))))
        index = names([n for v in node.values() for n, _ in v])
        rnd = random.Random("road" + a.name)
        for name, g in ways:
            left = rnd.uniform(5, 30)
            for p, q in zip(g, g[1:]):
                w = math.dist(p, q)
                while w > .1 and left < w:
                    t = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
                    d = rnd.uniform(-3.2, 3.2)
                    x, y = p[0] + t[0] * left - t[1] * d, p[1] + t[1] * left + t[0] * d
                    if self.curbs.ray((x, y), (t[1], -t[0]), 30) and self.curbs.ray((x, y), (-t[1], t[0]), 30):
                        piece = rnd.choice(("manhole", "manhole", "valve", "valve", "valve"))
                        self.put(piece, x, y, self.z(x, y) + .003, rnd.uniform(0, 360), tone=rnd.uniform(.8, 1.1))
                    left += rnd.uniform(9, 30)
                left -= w
        done = []
        for (x, y), v in sorted(node.items()):
            v2 = [q for q in v if q[0] != v[0][0] and abs(q[1][0] * v[0][1][0] + q[1][1] * v[0][1][1]) < .8]
            if not v2 or any(math.dist((x, y), d) < 26 for d in done):
                continue
            (na, da), (nb, db) = v[0], v2[0]
            made = 0
            for sa, sb in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
                d = (da[0] * sa + db[0] * sb, da[1] * sa + db[1] * sb)
                w = math.hypot(*d)
                d = (d[0] / w, d[1] / w)
                h = self.curbs.ray((x, y), d, 32)
                if h and made < 2:
                    px, py = x + d[0] * (h + .8), y + d[1] * (h + .8)
                    if na in index and nb in index:
                        yaw = math.degrees(math.atan2(da[1], da[0]))
                        # the mesh is square; the second plate hangs across the first
                        self.put("post_names", px, py, self.z(px, py) + .15, yaw, data=(index[na], index[nb]))
                        self.mark(px, py)
                        made += 1
            if made:
                done.append((x, y))

    def run(self):
        self.roads()
        for k in sorted(self.cells):
            self.shops(k)
            self.fronts(k)
            self.roofs(k)
        self.kerbs()
        for k, o in self.out.items():
            json.dump(o, open(os.path.join(self.plan, "dress_%s.json" % k), "w"), separators=(",", ":"))
        open(os.path.join(ROOT, "Saved", "dress_%s.txt" % self.a.name), "w").write("\n".join(sorted(self.cells)))
        print(self.a.name, "cells", len(self.cells), dict(self.count))


def P_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1e-9)))
    return math.hypot(a[0] + dx * t - p[0], a[1] + dy * t - p[1])


if __name__ == "__main__":
    Dresser(sys.argv[1], sys.argv[2:] == ["pilot"]).run()
