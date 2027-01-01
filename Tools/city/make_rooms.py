"""Generate the rooms people can walk into and say where they stand.

    python -I make_rooms.py <area>      -> SourceAssets/Rooms/SM_Room_*.obj and SourceData/areas/<area>/rooms.json

A room is drawn in the frame of its own front: X along the wall (to the right for somebody looking at the shop), D into the building,
Z up from the shop floor. Floor, walls and ceiling are separate meshes because the game's bounced light needs them so. What is on the
shelves comes in four versions, full, thin, few and mess, and BP_Stage swaps them as the city falls.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import goods
from meshlib import Mesh, UP, Wall
from plan_streets import box, tube

ROOT = os.path.join(HERE, "..", "..")
OUT = os.path.join(ROOT, "SourceAssets", "Rooms")
H = 3.08                                             # height of a shop
FULL, THIN, FEW = .34, .52, .70                      # until when the shelves look so
FILL = {"full": .97, "thin": .52, "few": .22}


def B(m, mat, x0, x1, d0, d1, z0, z1):
    box(m, mat, x0, x1, -d1, -d0, z0, z1)


def quad(m, mat, pts, uv, n):
    """A face with its own picture coordinates, turned to face n. Points are (x, d, z)."""
    p = [(x, d, z) for x, d, z in pts]               # the file has Y turned round, and D is minus Y, so D goes in as it is
    n = (n[0], n[1], n[2])
    a, b = [q - r for q, r in zip(p[1], p[0])], [q - r for q, r in zip(p[2], p[0])]
    c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    if sum(u * v for u, v in zip(c, n)) < 0:
        p, uv = p[::-1], uv[::-1]
    m.faces.setdefault(mat, []).append((p, uv, n))
    m.count += len(p) - 2


def right(n):
    """To the right for somebody looking at a face with normal n = (x, d)."""
    return (-n[1], n[0])


def picture(m, k, c, n, w, h, mat="room_pics"):
    """Drawing k of the sheet (2 across, 4 down) on a wall; c is its middle."""
    r = right(n)
    P = lambda s, t: (c[0] + r[0] * s * w / 2, c[1] + r[1] * s * w / 2, c[2] + t * h / 2)
    U = lambda s, t: ((k % 2 + s) / 2, 1 - (k // 2 + 1 - t) / 4)
    quad(m, mat, [P(-1, -1), P(1, -1), P(1, 1), P(-1, 1)], [U(.004, .008), U(.996, .008), U(.996, .992), U(.004, .992)], (n[0], n[1], 0))


def row(m, rnd, kind, fill, a, b, z, n, lift, first, tags=None):
    """Goods along one shelf from a to b (x, d): several of each product side by side, some deep. tags: where the price tags go."""
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    s, last, DEEP = .02, None, .34 if lift > .25 else .24
    while s < L - .05:
        fits = [k for k in goods.BY[kind] if goods.LIST[k]["h"] <= lift]
        near = [k for k in fits if last is not None and goods.LIST[k]["shape"] == goods.LIST[last]["shape"] and k != last]      # like stands with like
        k = rnd.choice(near) if near and rnd.random() < .6 else rnd.choice(fits)
        q, last = goods.LIST[k], k
        flat = q["shape"] in ("box", "carton", "bar")
        w, many = q["w"], rnd.randint(2, 4) if q["w"] > .12 else rnd.randint(3, 6)
        high = max(1, min(int((lift - .01) / q["h"]), 3 if flat and q["h"] < .12 else 2 if q["shape"] == "can" else 1))
        gap, start = rnd.random(), s                 # a whole product sells out before the next one
        for _ in range(many):
            if s + w > L:
                break
            x, d = a[0] + t[0] * (s + w / 2), a[1] + t[1] * (s + w / 2)
            rows = min(4, max(1, int(DEEP / (q["t"] + .006))))
            sold = int(rows * rnd.random() ** 2.2 * (1.0 if fill > .9 else 1.6)) if rnd.random() < .45 else 0      # somebody took the front ones
            for back in range(sold, rows):
                have = .55 * gap + .45 * rnd.random() + .06 * back < fill * 1.02
                if not have or back - sold > 1 and fill > .9:         # behind two full rows nothing can be seen
                    continue
                e = q["t"] * .5 + back * (q["t"] + .006) + rnd.uniform(0, .007)
                turn = rnd.uniform(-.05, .05) if flat or q["shape"] == "bag" else rnd.uniform(-.5, .5) * (rnd.random() < .5)
                nn = (n[0] * math.cos(turn) - n[1] * math.sin(turn), n[0] * math.sin(turn) + n[1] * math.cos(turn))
                for up in range(high if rnd.random() < .85 else max(1, high - 1)):
                    goods.put(m, k, x - n[0] * e, d - n[1] * e, z + up * q["h"], nn)
            s += w + .005
        if tags is not None and s > start:
            u = start + .035 if s - start > .1 else (start + s) / 2
            goods.tag(tags, (k * 7 + first) % 32, a[0] + t[0] * u + n[0] * .0395, a[1] + t[1] * u + n[1] * .0395, z - .034, n)
        s += rnd.uniform(.004, .025)


class Room:
    def __init__(self, name, W, D, seed):
        self.n, self.W, self.D, self.h, self.seed = name, W, D, W / 2 - .35, seed
        self.m, self.rows, self.tagged = {}, [], set()       # tagged: the rows with price tags
        for k in ("floor", "ceil", "left", "right", "back", "front", "glass", "fix", "full", "thin", "few", "mess"):
            self.m[k] = Mesh()

    def __getitem__(self, k):
        return self.m[k]

    def shell(self, floor, wall, low, stripe=None):
        h, D = self.h, self.D
        B(self["floor"], floor, -h - .12, h + .12, .02, D + .12, -.12, .015)
        B(self["ceil"], "room_ceiling", -h - .12, h + .12, .1, D + .12, H, H + .1)
        for k, s in (("left", -1), ("right", 1)):
            a, b = sorted((s * h, s * (h + .12)))
            B(self[k], wall, a, b, .1, D, low, H)
            B(self[k], "room_low" if wall != "room_tile" else "room_tile", a, b, .1, D, 0, low)
            a, b = sorted((s * h, s * (h - .015)))
            B(self[k], "dark", a, b, .1, D, .015, .11)
            if stripe:
                B(self[k], stripe, a, b, .1, D, 2.42, 2.62)
        B(self["back"], wall, -h - .12, h + .12, D, D + .12, 0, H)
        if stripe:
            B(self["back"], stripe, -h, h, D - .015, D, 2.42, 2.62)
        for i in range(max(2, round(D / 2.1))):       # light panels in the ceiling grid
            d = (i + .5) * D / max(2, round(D / 2.1))
            for x in (-h * .5, h * .5):
                B(self["ceil"], "room_panel", x - .3, x + .3, d - .59, d + .59, H - .012, H)
                for q in ((x - .33, x - .3, d - .62, d + .62), (x + .3, x + .33, d - .62, d + .62), (x - .3, x + .3, d - .62, d - .59), (x - .3, x + .3, d + .59, d + .62)):
                    B(self["ceil"], "room_white", *q, H - .02, H)

    def shopfront(self, bays, door):
        """The same front as the closed shops have, with real glass and an open doorway."""
        m, g, W = self["front"], self["glass"], self.W
        w, G = Wall(m, (-W / 2, 0.0), (W / 2, 0.0), (0.0, 1.0)), Wall(g, (-W / 2, 0.0), (W / 2, 0.0), (0.0, 1.0))
        bw, head = W / bays, 3.05
        w.rect("shoptrim", 0, W, head, 4.0)
        w.box("shoptrim", 0, W, head - .06, head + .06, -.16, .0)
        for i in range(bays):
            a, b = i * bw, (i + 1) * bw
            for u in (a, b - .1):
                w.box("shoptrim", u, u + .1, 0, head, -.14, .03)
            a, b = a + .1, b - .1
            spans = [(a, b)]
            if i == door:
                c = (a + b) / 2
                self.door = c - W / 2
                spans = [(a, c - .56), (c + .56, b)]
                for u in (c - .56, c + .5):
                    w.box("metal", u, u + .06, 0, head, -.12, -.03)
                w.box("metal", c - .5, c + .5, 2.2, 2.27, -.12, -.03)
                G.box("pane", c - .5, c + .5, 2.27, head, -.085, -.075)
                w.box("steelplate", c - .5, c + .5, 0, .02, -.16, .04)
            for u0, u1 in spans:
                w.box("shoptrim", u0, u1, 0, .5, -.12, 0)
                w.box("metal", u0, u1, .5, .55, -.12, -.03)
                if u1 - u0 > 1.2:
                    w.box("metal", (u0 + u1) / 2 - .025, (u0 + u1) / 2 + .025, .55, head, -.1, -.04)
                G.box("pane", u0, u1, .55, head, -.085, -.075)

    def shelf(self, a, b, n, kind, first, levels=(.12, .5, .86, 1.2, 1.54), deep=.4, back=True):
        """A run of shop shelving from a to b along a wall or on one side of an island; n is the way it looks."""
        f = self["fix"]
        z1 = levels[-1] + .36

        def slab(mat, d0, d1, u0, u1, z0, zz):
            xs = [a[0] - n[0] * v if n[0] else u for v, u in ((d0, u0), (d1, u1))]
            ds = [a[1] - n[1] * v if n[1] else u for v, u in ((d0, u0), (d1, u1))]
            B(f, mat, min(xs), max(xs), min(ds), max(ds), z0, zz)
        lo, hi = (min(a[1], b[1]), max(a[1], b[1])) if n[0] else (min(a[0], b[0]), max(a[0], b[0]))
        if back:
            slab("room_shelf", deep - .02, deep, lo, hi, 0, z1)
        slab("room_shelf", 0, deep, lo, hi, 0, levels[0] - .02)
        k = max(1, round((hi - lo) / 1.0))
        for i in range(k + 1):
            u = lo + (hi - lo - .025) * i / k
            slab("room_shelf", .05, deep, u, u + .025, 0, z1)
        for z in levels:
            slab("room_shelf", .0, deep - .02, lo, hi, z - .022, z)
            slab("room_tag", -.008, .0, lo, hi, z - .035, z + .005)
        for i, z in enumerate(levels):
            up = (levels[i + 1] if i + 1 < len(levels) else z + .36) - z - .05
            self.tagged.add(len(self.rows))
            self.rows.append((kind, (a[0] - n[0] * .03, a[1] - n[1] * .03), (b[0] - n[0] * .03, b[1] - n[1] * .03), z, n, up, first))

    def cooler(self, x0, x1, D, first, leaf=.62):
        """Glass-door refrigerators along the back wall."""
        f = self["fix"]
        B(f, "room_white", x0, x1, D - .72, D, 0, .16)
        B(f, "room_white", x0, x1, D - .72, D, 2.0, 2.3)
        B(f, "room_white", x0, x1, D - .04, D, .16, 2.0)
        k = max(1, round((x1 - x0) / leaf))
        for i in range(k + 1):
            x = x0 + (x1 - x0 - .05) * i / k
            B(f, "metal", x, x + .05, D - .73, D - .66, .16, 2.0)
            B(f, "room_cold", x + .012, x + .038, D - .66, D - .63, .2, 1.96)
        for x in (x0, x1 - .03):
            B(f, "room_white", x, x + .03, D - .7, D, 0, 2.3)
        for i in range(k):
            x = x0 + (x1 - x0) * (i + 1) / k - .1
            B(f, "metal", x, x + .025, D - .78, D - .75, .85, 1.35)
        B(self["glass"], "pane", x0, x1, D - .7, D - .69, .16, 2.0)
        for z in (.2, .56, .92, 1.28, 1.64):
            B(f, "metal", x0, x1, D - .62, D - .05, z - .015, z)
            self.tagged.add(len(self.rows))
            self.rows.append(("drink", (x0 + .06, D - .6), (x1 - .06, D - .6), z, (0, -1), .28, first))

    def stock(self, extra=None):
        for v, fill in FILL.items():
            for i, r in enumerate(self.rows):
                row(self[v], random.Random(self.seed * 1000 + i), r[0], fill, *r[1:], tags=self["fix"] if v == "full" and r[4] and i in self.tagged else None)
        # looted: a few leftovers on the shelves, the rest trodden into the floor
        rnd = random.Random(self.seed + 5)
        for i, r in enumerate(self.rows):
            row(self["mess"], random.Random(self.seed * 1000 + i), r[0], .05, *r[1:])
        for _ in range(170):
            k = rnd.choice(goods.BY[rnd.choice(self.rows)[0]])
            x, d = rnd.uniform(-self.h + .5, self.h - .5), rnd.uniform(.5, self.D - .9)
            if any(a < x < b and c < d < e for a, b, c, e in self.solid):
                continue
            c, q = rnd.uniform(0, 6.283), goods.LIST[k]
            goods.block(self["mess"], k, (x, d, .016), (math.cos(c), math.sin(c)), q["w"], q["t"], q["h"])          # lying on its back


def pizza():
    r = Room("pizza", 5.73, 6.55, 3)
    h, D, f = r.h, r.D, r["fix"]
    r.shell("room_quarry", "room_tile", 1.2)
    r.shopfront(3, 2)
    r.solid = [(-h, -.1, .8, 4.8), (1.4, h, 3.0, 6.0), (-h, 0, 5.6, D)]
    B(f, "room_tile", -.95, -.3, .95, 4.6, 0, .92)                       # counter, tiled in front
    B(f, "steel", -1.0, -.22, .9, 4.65, .92, .96)
    for d in (.95, 2.17, 3.38):                                          # glass case for the pies
        B(f, "steel", -.94, -.9, d, d + .03, .96, 1.42), B(f, "steel", -.34, -.3, d, d + .03, .96, 1.34)
    B(f, "steel", -.94, -.3, .95, 3.41, 1.42, 1.44)
    B(r["glass"], "pane", -.31, -.3, .95, 3.41, .97, 1.42)
    B(f, "steel", -.92, -.32, .97, 3.39, 1.18, 1.19)
    B(f, "dark", -.8, -.45, 3.75, 4.15, .96, 1.2), B(f, "room_white", -.78, -.47, 3.77, 4.0, 1.2, 1.22)      # the till
    for z in (.35, .98):                                                 # two deck ovens on the wall
        B(f, "steel", -h, -h + .85, 1.6, 3.3, z, z + .58)
        B(f, "dark", -h + .85, -h + .86, 1.75, 3.15, z + .16, z + .44)
        B(f, "metal", -h + .87, -h + .9, 1.8, 3.1, z + .46, z + .485)
        B(f, "room_glowbar", -h + .861, -h + .865, 1.9, 3.0, z + .2, z + .215)
        for d in (1.66, 1.72):
            B(f, "dark", -h + .85, -h + .87, d, d + .035, z + .28, z + .32)
    for d in (1.65, 3.22):
        B(f, "steel", -h + .05, -h + .1, d, d + .05, 0, .35), B(f, "steel", -h + .75, -h + .8, d, d + .05, 0, .35)
    B(f, "steel", -h, -h + 1.0, 1.4, 3.5, 2.0, 2.06), B(f, "steel", -h, -h + .6, 1.7, 3.2, 2.06, H)          # hood and duct
    B(f, "steel", -h, -h + .6, 3.7, 5.3, .86, .9), B(f, "room_shelf", -h + .03, -h + .55, 3.75, 5.25, .1, .86)
    for i in range(5):                                                   # flat boxes waiting
        for k in range(9):
            B(r[("full", "thin", "few")[0]], "card", -h + .05 + .003 * (k % 3), -h + .5, 3.8 + .5 * (i % 3), 4.25 + .5 * (i % 3), .9 + .045 * k, .942 + .045 * k) if i < 3 else None
    for k in range(4):
        B(r["thin"], "card", -h + .05, -h + .5, 3.8, 4.25, .9 + .045 * k, .942 + .045 * k)
    picture(f, 0, (-h + .02, 4.45, 2.3), (1, 0), 1.7, .85)
    picture(f, 1, (.55, D - .02, 2.35), (0, -1), 1.5, .75)
    r.cooler(-h + .15, -h + 1.45, D, 120)
    for d in (3.3, 4.9):                                                 # a table for two, twice
        B(f, "room_counter", h - .72, h - .06, d - .32, d + .32, .73, .765)
        tube(f, "metal", (h - .39, -d, .02), (h - .39, -d, .73), .035, .035, 10)
        tube(f, "metal", (h - .39, -d, .015), (h - .39, -d, .035), .22, .22, 16)
        for s in (-1, 1):
            c = d + s * .62
            B(f, "room_red", h - .58, h - .2, c - .19, c + .19, .43, .48)
            for x in (h - .56, h - .25):
                for e in (c - .17, c + .14):
                    B(f, "metal", x, x + .025, e, e + .025, 0, .43)
            B(f, "room_red", h - .58, h - .2, c + s * .17, c + s * .17 + .025, .6, .9)
            for x in (h - .56, h - .25):
                B(f, "metal", x, x + .025, c + s * .175, c + s * .175 + .02, .43, .6)
    r.stock()
    for v, pies in (("full", 5), ("thin", 2), ("few", 0)):
        for i in range(pies):
            z, d = (.97, 1.25 + .62 * i) if i < 3 else (1.195, 1.6 + .7 * (i - 3))
            c, q = (-.62, d), 24
            at = lambda k, ra, zz: (c[0] + ra * math.cos(2 * math.pi * k / q), c[1] + ra * math.sin(2 * math.pi * k / q), z + zz)
            uv = lambda k, ra: (.5 + ra / .56 * math.cos(2 * math.pi * k / q) + i, .5 + ra / .56 * math.sin(2 * math.pi * k / q))
            tube(r[v], "steel", (c[0], -c[1], z), (c[0], -c[1], z + .006), .29, .29, 24)
            quad(r[v], "room_pie", [at(k, .265, .022) for k in range(q)], [uv(k, .265) for k in range(q)], (0, 0, 1))
            for k in range(q):
                quad(r[v], "room_pie", [at(k, .28, .007), at(k + 1, .28, .007), at(k + 1, .265, .022), at(k, .265, .022)], [uv(k, .27)] * 4, (math.cos(2 * math.pi * (k + .5) / q), math.sin(2 * math.pi * (k + .5) / q), .5))
    r.staff = [(-1.35, 3.95, -90)]
    return r


def pharmacy():
    r = Room("pharmacy", 5.76, 8.1, 4)
    h, D, f = r.h, r.D, r["fix"]
    r.shell("room_vinyl", "room_wall", .0, "room_green")
    r.shopfront(3, 1)
    r.solid = [(-h, -h + .5, .9, 5.8), (h - .5, h, .9, 5.8), (-.5, .5, 2.2, 5.3), (-h, h - .95, 6.2, 7.0)]
    r.shelf((-h + .4, .95), (-h + .4, 5.7), (1, 0), "drug", 0)
    r.shelf((h - .4, 5.7), (h - .4, .95), (-1, 0), "drug", 60)
    r.shelf((.42, 5.2), (.42, 2.3), (1, 0), "drug", 120, (.12, .46, .8, 1.12))
    r.shelf((-.42, 2.3), (-.42, 5.2), (-1, 0), "drug", 180, (.12, .46, .8, 1.12))
    B(f, "room_shelf", -.42, .42, 2.28, 2.3, 0, 1.48), B(f, "room_shelf", -.42, .42, 5.2, 5.22, 0, 1.48)
    r.shelf((-.42, 2.02), (.42, 2.02), (0, -1), "drug", 90, (.12, .46, .8, 1.12), .26)      # the end of the island faces the door
    B(f, "room_counter", -h, h - .95, 6.35, 6.9, 0, 1.0), B(f, "room_white", -h, h - .93, 6.3, 6.95, 1.0, 1.04)      # the dispensary
    B(f, "room_white", -h, h, 6.35, 6.42, 2.3, H)
    picture(f, 2, (-.2, 6.34, 2.68), (0, -1), 1.44, .72)
    for x in (-1.6, -.1):
        B(f, "dark", x, x + .36, 6.55, 6.62, 1.1, 1.36), B(f, "dark", x + .13, x + .23, 6.55, 6.7, 1.04, 1.1)
    r.shelf((-h + .1, D - .32), (h - .1, D - .32), (0, -1), "drug", 30, (.5, .8, 1.1, 1.4, 1.7), .32)
    for s, k in ((-1, 3), (1, 4)):                                       # hanging signs over the aisles
        for x in (s * 1.27 - .45, s * 1.27 + .43):
            B(f, "metal", x, x + .01, 3.2, 3.21, 2.72, H)
        B(f, "room_white", s * 1.27 - .5, s * 1.27 + .5, 3.2, 3.22, 2.22, 2.72)
        picture(f, k, (s * 1.27, 3.195, 2.47), (0, -1), 1.0, .5)
    r.stock()
    r.staff = [(-.9, 7.2, 0)]
    return r


def deli(r, x0, x1, d0, d1):
    """The sandwich case on the counter: slanted glass, two decks, rolls, meats, cheeses and salads."""
    f, g, rnd, T = r["fix"], r["glass"], random.Random(12), goods.turned
    B(f, "steel", x0, x1, d0, d1, .98, 1.02), B(f, "steel", x0 + .2, x1, d0, d1, 1.46, 1.485)
    B(f, "room_cold", x0 + .23, x0 + .25, d0 + .05, d1 - .05, 1.445, 1.46)
    for d in (d0, d1 - .02):
        quad(f, "steel", [(x0, d, 1.02), (x1, d, 1.02), (x1, d, 1.46), (x0 + .2, d, 1.46)], [(0, 0), (1, 0), (1, 1), (0, 1)], (0, -1 if d == d0 else 1, 0))
    quad(g, "pane", [(x0, d0 + .02, 1.03), (x0, d1 - .02, 1.03), (x0 + .2, d1 - .02, 1.46), (x0 + .2, d0 + .02, 1.46)], [(0, 0), (1.4, 0), (1.4, .5), (0, .5)], (-1, 0, .45))
    B(f, "steel", x0 + .22, x1, d0 + .02, d1 - .02, 1.235, 1.245)
    k = 6
    for i in range(k):
        a, b = d0 + .05 + (d1 - d0 - .1) * i / k + .012, d0 + .05 + (d1 - d0 - .1) * (i + 1) / k - .012
        for z, xa, xb, what in ((1.02, x0 + .06, x1 - .06, "ham bread cheese salami salad turkey".split()[i]), (1.245, x0 + .25, x1 - .05, "bread cheese salad bread ham salad".split()[i])):
            B(f, "room_white" if what in ("cheese", "ham", "turkey") else "steel", xa, xb, a, b, z, z + .012)
            for v, some in (("full", 1.0), ("thin", .5), ("few", .15)):
                q = random.Random(i * 10 + int(z * 100))
                m, c, zz = r[v], (a + b) / 2, z + .012
                if what == "bread":
                    for n in range(int(8 * some)):
                        x, d = xa + .06 + n % 4 * (xb - xa - .1) / 3.4, a + .055 + n // 4 * .095
                        T(m, 0, (x, d, zz), (math.cos(q.random()), math.sin(q.random())), [(.030, 0, "deli_bread", "body"), (.043, .012, "deli_bread", "body"), (.041, .030, "deli_bread", "body"), (.026, .045, "deli_bread", "body"), (0, .050, "", "")], 1.0, 12)
                elif what in ("ham", "salami", "turkey"):
                    for n in range(max(1, int(3 * some)) if some > .2 else 0):
                        rr = {"ham": .058, "salami": .030, "turkey": .062}[what]
                        y, x = c + (n - 1) * (.068 if what == "salami" else .0), xa + .05 + (0 if what == "salami" else n * .16)
                        e = x + (.34 if what == "salami" else .145)
                        s = [(math.cos(w * math.pi / 8), math.sin(w * math.pi / 8)) for w in range(17)]
                        for (c0, s0), (c1, s1) in zip(s, s[1:]):
                            goods.face(m, "deli_rind" if what != "turkey" else "deli_bread", [(x, y + rr * c0, zz + rr + rr * s0), (e, y + rr * c0, zz + rr + rr * s0), (e, y + rr * c1, zz + rr + rr * s1), (x, y + rr * c1, zz + rr + rr * s1)], [(0, 0), (.3, 0), (.3, .1), (0, .1)], [(0, c0, s0), (0, c0, s0), (0, c1, s1), (0, c1, s1)])
                        quad(m, "deli_meat", [(x, y + rr * p, zz + rr + rr * o) for p, o in s[:-1]], [(p * rr, o * rr) for p, o in s[:-1]], (-1, 0, 0))
                elif what == "cheese":
                    for n in range(int(3 * some + .5)):
                        B(m, "deli_cheese" if n % 2 else "deli_white", xa + .03 + n * .13, xa + .145 + n * .13, a + .02, b - .03 - .02 * n, zz, zz + .085 + .02 * (n % 2))
                else:
                    for n in range(2):
                        x = xa + .085 + n * .17
                        if x + .07 < xb:
                            T(f if v == "full" else Mesh(), 0, (x, c, z + .012), (-1, 0), [(.05, 0, "room_white", "body"), (.078, .06, "room_white", "body"), (.074, .06, "room_white", "body"), (.07, .045, "", "")], 1.0, 14)
                            if n < 2 * some:
                                T(m, 0, (x, c, z + .05), (-1, 0), [(.073, 0, "deli_green" if (i + n) % 2 else "deli_slaw", "body"), (.055, .022, "deli_green" if (i + n) % 2 else "deli_slaw", "body"), (0, .034, "", "")], 1.0, 14)
    for i in range(4):                               # little price cards on the glass
        goods.tag(f, 3 + i * 5, x0 + .012, d0 + .22 + i * .34, 1.045, (-1, 0), .07, .045)


def till(r, d0, d1):
    """The register, the card reader, the lottery tickets, and the signs a bodega cannot be without."""
    f, z, X = r["fix"], .98, 1.36
    B(f, "steel", 1.3, 1.68, d0 + .1, d0 + .5, z, z + .09)                                                             # cash drawer
    B(f, "plastic", 1.38, 1.6, d0 + .14, d0 + .46, z + .09, z + .115), B(f, "plastic", 1.47, 1.51, d0 + .27, d0 + .33, z + .115, z + .24)
    a = [(1.44, d0 + .1, z + .20), (1.44, d0 + .5, z + .20), (1.52, d0 + .5, z + .46), (1.52, d0 + .1, z + .46)]            # screen, leaning back, towards the clerk
    quad(f, "plastic", a, [(0, 0), (1, 0), (1, 1), (0, 1)], (-1, 0, .3))
    b = [(x + .035, d, q) for x, d, q in a]
    x0, y0 = 63 % 8 * 512, 63 // 8 * 480
    U = lambda s, t: ((x0 + 4 + s * 248) / 4096, 1 - (y0 + 4 + (1 - t) * 232) / 4096)
    quad(f, "goods_glow", b, [U(1, 0), U(0, 0), U(0, 1), U(1, 1)], (1, 0, -.3))
    for i in range(4):
        q = [a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]]
        quad(f, "plastic", q, [(0, 0), (1, 0), (1, .1), (0, .1)], ((0, 0, -1), (0, 1, 0), (0, 0, 1), (0, -1, 0))[i])
    B(f, "plastic", 1.2, 1.29, d0 + .5, d0 + .585, z, z + .035), quad(f, "goods_glow", [(1.2, d0 + .51, z + .036), (1.2, d0 + .575, z + .036), (1.255, d0 + .575, z + .036), (1.255, d0 + .51, z + .036)], [(.9, .06)] * 4, (0, 0, 1))      # card reader
    B(f, "room_white", 1.43, 1.51, d0 + .53, d0 + .6, z, z + .1), B(f, "room_white", 1.445, 1.447, d0 + .54, d0 + .59, z + .1, z + .17)                                   # receipt printer
    L = d0 - .06                                     # a clear box with rolls of scratch tickets
    B(f, "plastic", 1.14, 1.3, L - .02, L + .17 * 4 - .01, z, z + .02) if L + .7 < d1 else None
    for i in range(8):
        goods.sheet(f, (62 % 8 * 512 + i % 4 * 128, 62 // 8 * 480 + i // 4 * 240, 128, 240), 1.13, L + .06 + (i % 4) * .105, z + .03 + (1 - i // 4) * .2, (-1, 0), .095, .178)
    B(f, "plastic", 1.133, 1.2, L, L + .435, z + .02, z + .44)
    goods.sheet(f, (x0, y0 + 240, 256, 240), 1.128, L + .218, z + .45, (-1, 0), .3, .24, "goods_glow"), B(f, "plastic", 1.13, 1.16, L + .06, L + .376, z + .44, z + .70)
    goods.sheet(f, (x0 + 256, y0 + 240, 256, 240), 1.055, d1 + .38, .60, (-1, 0), .22, .2)


def candy(r, x, d0, d1):
    """Steps full of candy bars and gum in front of the counter, at the height of a child's eyes."""
    f = r["fix"]
    for i in range(5):
        a, z = x - .30 + i * .055, .16 + i * .15
        B(f, "room_shelf", a, x, d0, d1, z - .012, z), B(f, "plastic", a - .006, a, d0, d1, z - .012, z + .03)
        r.tagged.add(len(r.rows)) if i % 2 == 0 else None
        r.rows.append(("candy", (a + .012, d1 - .02), (a + .012, d0 + .02), z, (-1, 0), .12, 9 + i))
    B(f, "room_shelf", x - .3, x, d0, d1, 0, .1)
    for d in (d0, d1 - .012):
        quad(f, "room_shelf", [(x - .3, d, .1), (x, d, .1), (x, d, .88), (x - .08, d, .88)], [(0, 0), (.3, 0), (.3, .8), (.2, .8)], (0, -1 if d == d0 else 1, 0))


def coffee(r, x0, x1, d1):
    """The coffee station at the head of the middle shelves: pots, cups in stacks, lids, milk and sugar."""
    f, T, S = r["fix"], goods.turned, "steel"
    d0 = d1 - .48
    B(f, "room_counter", x0, x1, d0 + .03, d1, .05, .86), B(f, "room_white", x0 - .02, x1 + .02, d0, d1, .86, .895), B(f, "dark", x0 + .02, x1 - .02, d0 + .06, d1, 0, .05)
    B(f, "room_shelf", x0, x1, d1 - .02, d1, .895, 1.62)
    goods.sheet(f, (63 % 8 * 512 + 256, 63 // 8 * 480, 256, 240), (x0 + x1) / 2, d1 - .022, 1.3, (0, -1), .42, .30)
    for i in range(3):
        c = (x0 + .12 + i * .17, d1 - .16, .895)
        T(f, 0, c, (0, -1), [(.070, 0, "plastic", "body"), (.073, .02, S, "body"), (.073, .27, S, "body"), (.066, .29, "plastic", "body"), (.066, .325, "plastic", "body"), (.03, .345, "plastic", "body"), (0, .345, "", "")])
        B(f, "plastic", c[0] - .012, c[0] + .012, c[1] - .13, c[1] - .05, 1.17, 1.20)
    for i in range(3):                               # paper cups in stacks, upside down
        for n in range(5 - i):
            T(f, 0, (x1 - .07 - i * .095, d1 - .1, .895 + n * .028), (0, -1), [(.044 - .003 * i, 0, "room_white", "body"), (.031, .11, "room_white", "body"), (0, .11, "", "")], sides=14)
    T(f, 0, (x1 - .08, d1 - .3, .895), (0, -1), [(.036, 0, "room_white", "body"), (.036, .12, "room_white", "body"), (.03, .15, S, "body"), (.008, .17, S, "body"), (0, .17, "", "")])
    goods.put(f, 38, x1 - .2, d1 - .3, .895, (0, -1))
    B(f, "card", x0 + .06, x0 + .2, d0 + .05, d0 + .15, .895, .96), B(f, "room_white", x0 + .07, x0 + .19, d0 + .06, d0 + .14, .96, .985)


def bodega():
    r = Room("bodega", 5.97, 8.1, 5)
    h, D, f = r.h, r.D, r["fix"]
    r.shell("room_check", "room_wall", 1.0)
    r.shopfront(3, 0)
    r.solid = [(-h, -h + .5, 1.6, 7.2), (-.7, .3, 3.4, 6.6), (.7, h, .9, 3.9), (h - .5, h, 4.0, 7.2), (-h, h, 7.2, D)]
    r.shelf((-h + .4, 1.7), (-h + .4, 7.1), (1, 0), "food", 0)
    r.shelf((h - .4, 7.1), (h - .4, 4.2), (-1, 0), "food", 60)
    r.shelf((.2, 6.5), (.2, 4.0), (1, 0), "food", 120, (.12, .48, .84), .4)
    r.shelf((-.6, 4.0), (-.6, 6.5), (-1, 0), "food", 180, (.12, .48, .84), .4)
    B(f, "room_shelf", -.6, .2, 3.98, 4.0, 0, 1.2), B(f, "room_shelf", -.6, .2, 6.5, 6.52, 0, 1.2)
    B(f, "room_counter", 1.1, 1.7, 1.0, 3.8, 0, .94), B(f, "steel", 1.06, 1.74, .96, 3.84, .94, .98)                  # counter and deli case
    deli(r, 1.12, 1.68, 2.3, 3.78)
    till(r, 1.1, 1.72)
    candy(r, 1.06, 1.05, 2.2)
    coffee(r, -.6, .2, 3.98)
    B(f, "dark", h - .5, h, .3, .85, 0, 1.35), B(f, "room_glowblue", h - .51, h - .5, .42, .72, 1.0, 1.22), B(f, "steel", h - .51, h - .5, .4, .74, .55, .62)     # cash machine
    picture(f, 5, (h - .02, 2.35, 2.35), (-1, 0), 1.7, .85)
    picture(f, 6, (-h + .02, .85, 1.9), (1, 0), .9, .45)
    for z in (1.1, 1.36, 1.62):                                          # behind the counter
        B(f, "room_shelf", h - .22, h, 1.2, 3.6, z - .02, z)
        r.rows.append(("drug", (h - .2, 3.55), (h - .2, 1.25), z, (-1, 0), .2, 200))
    r.cooler(-h + .05, h - .05, D, 60)
    r.stock()
    rnd = random.Random(8)                                               # crates of bottled water by the door
    for v, k in (("full", 7), ("thin", 2)):
        for i in range(k):
            for a in range(4):
                for b in range(3):
                    goods.put(r[v], 34, -.55 + (i % 2) * .3 + a * .066, 1.0 + b * .066, .02 + (i // 2) * .215, (0, -1))
    r.staff = [(2.02, 2.0, 90)]
    return r


def lobby():
    """A narrow tenement entrance: mailboxes, a worn stair, and the hallway of the second floor. No glass front, a door above the stoop."""
    r = Room("lobby", 2.42, 9.6, 6)
    r.h = h = 1.45
    f, W, top, D = r["front"], 2.42, 3.17, 9.6
    w = Wall(f, (-W / 2, 0.0), (W / 2, 0.0), (0.0, 1.0))
    a, b, z1 = W / 2 - .55, W / 2 + .55, 2.65
    w.grid("brownstone", [0, a, b, W], [0, z1, top], [(a, b, 0, z1)])
    w.reveal("room_wood", a, b, 0, z1, .3)
    w.box("stone", a - .22, a, 0, z1, 0, .1), w.box("stone", b, b + .22, 0, z1, 0, .1), w.box("stone", a - .3, b + .3, z1, z1 + .3, 0, .24)
    w.box("room_wood", a, b, 2.2, 2.27, -.14, -.04), Wall(r["glass"], (-W / 2, 0.0), (W / 2, 0.0), (0.0, 1.0)).box("pane", a, b, 2.27, z1, -.095, -.085)
    B(f, "room_wall", -h, -.55, .26, .32, 0, 2.98), B(f, "room_wall", .55, h, .26, .32, 0, 2.98), B(f, "room_wall", -.55, .55, .26, .32, 2.65, 2.98)
    F2, n, go, s0 = 3.16, 18, .26, 2.6
    s1, C2 = s0 + go * (n - 1), F2 + 2.7
    B(r["floor"], "room_hex", -h - .1, h + .1, .02, D + .1, -.12, .012)
    B(r["ceil"], "room_white", -h - .1, h + .1, .26, s0, F2 - .18, F2 - .012), B(r["ceil"], "room_white", -.4, h + .1, s0, s1, F2 - .18, F2 - .012), B(r["ceil"], "room_white", -h - .1, h + .1, s1, D, F2 - .18, F2 - .012)
    B(r["floor"], "room_hex", -h - .1, h + .1, .9, s0, F2 - .012, F2), B(r["floor"], "room_hex", -.4, h + .1, s0, s1, F2 - .012, F2), B(r["floor"], "room_hex", -h - .1, h + .1, s1, D, F2 - .012, F2)
    B(r["ceil"], "room_white", -h - .1, h + .1, .9, D + .1, C2, C2 + .1)
    for k, s in (("left", -1), ("right", 1)):
        x0, x1 = sorted((s * h, s * (h + .1)))
        for z0, d0 in ((0, .26), (F2, .9)):
            B(r[k], "room_green", x0, x1, d0, D, z0, z0 + 1.15)
            B(r[k], "room_wall", x0, x1, d0, D, z0 + 1.15, z0 + 3.17 if z0 == 0 else C2)
            if s > 0:
                B(r[k], "room_wood", h - .025, h, d0, D, z0 + 1.13, z0 + 1.19), B(r[k], "room_wood", h - .02, h, d0, D, z0 + .01, z0 + .15)
    B(r["back"], "room_wall", -h - .1, h + .1, D, D + .1, 0, C2), B(r["back"], "room_wall", -h, h, .8, .9, F2, C2)
    g = r["fix"]
    rise = F2 / n
    for i in range(n - 1):                                               # marble treads on closed iron risers
        d, z = s0 + go * i, rise * (i + 1)
        B(g, "iron", -h, -.42, d, d + go + .001, 0, z - .03)
        B(g, "stone", -h, -.4, d - .025, d + go, z - .03, z)
    rail = lambda d0, z0, d1, zz: tube(g, "room_wood", (-.44, -d0, z0), (-.44, -d1, zz), .03, .03, 10)
    rail(s0 + .05, rise + .9, s1, F2 + .95)
    for i in range((n - 1) * 2):
        d = s0 + .07 + go / 2 * i
        z = rise * (i // 2 + 1)
        if d < s1:
            tube(g, "iron", (-.44, -d, z), (-.44, -d, rise + .9 + (d - s0) / (s1 - s0) * (F2 + .05 - rise)), .008, .008, 6)
    tube(g, "room_wood", (-.44, -s0, 0), (-.44, -s0, 1.18), .055, .045, 12)
    rail(s0 + .02, F2 + .95, s1, F2 + .95)                                # round the stairwell upstairs
    k = 34
    for i in range(k + 1):
        d = s0 + .02 + (s1 - s0 - .02) * i / k
        tube(g, "iron", (-.44, -d, F2), (-.44, -d, F2 + .95), .008, .008, 6)
    tube(g, "room_wood", (-h, -s0 - .02, F2 + .95), (-.44, -s0 - .02, F2 + .95), .03, .03, 10)
    for i in range(8):
        x = -h + .1 + i * .125
        tube(g, "iron", (x, -s0 - .02, F2), (x, -s0 - .02, F2 + .95), .008, .008, 6)

    def flat(s, d, z, back=False):
        if back:
            B(g, "room_wood", s - .53, s - .45, D - .04, D, z, z + 2.15), B(g, "room_wood", s + .45, s + .53, D - .04, D, z, z + 2.15), B(g, "room_wood", s - .53, s + .53, D - .04, D, z + 2.07, z + 2.17)
            B(g, "room_doorpaint", s - .45, s + .45, D - .02, D, z + .01, z + 2.07), tube(g, "brass", (s + .36, -D + .02, z + 1.0), (s + .36, -D + .08, z + 1.0), .03, .03, 10)
            return
        X = lambda a, b: sorted((s * (h - a), s * (h - b)))
        for e in (d - .53, d + .45):
            B(g, "room_wood", *X(0, .04), e, e + .08, z, z + 2.15)
        B(g, "room_wood", *X(0, .04), d - .53, d + .53, z + 2.07, z + 2.17)
        B(g, "room_doorpaint", *X(0, .02), d - .45, d + .45, z + .01, z + 2.07)
        for lo, hi in ((.25, .95), (1.1, 1.85)):
            B(g, "room_doorpaint", *X(.02, .03), d - .3, d + .3, z + lo, z + hi)
        tube(g, "brass", (s * (h - .02), -(d + .36), z + 1.0), (s * (h - .08), -(d + .36), z + 1.0), .03, .03, 10)
        B(g, "brass", *X(.03, .036), d - .02, d + .02, z + 1.5, z + 1.54)
    for s, d, z in ((1, 4.2, .0), (1, 7.4, .0), (1, 2.2, F2), (1, 4.9, F2), (1, 7.6, F2), (-1, 8.4, F2)):
        flat(s, d, z)
    flat(.5, 0, 0, True), flat(.4, 0, F2, True)
    B(g, "brass", h - .05, h, 1.15, 2.35, 1.05, 1.75)                    # mailboxes
    for i in range(6):
        for j in range(3):
            d, z = 1.18 + .19 * i, 1.08 + .22 * j
            B(g, "steel", h - .06, h - .05, d, d + .175, z, z + .2), B(g, "dark", h - .063, h - .06, d + .03, d + .145, z + .14, z + .155), B(g, "dark", h - .063, h - .06, d + .08, d + .095, z + .06, z + .08)
    picture(g, 7, (-h + .012, 1.35, 1.65), (1, 0), .8, .4)
    for i in range(9):                                                   # radiator
        B(g, "room_white", -h + .04, -h + .16, .62 + .06 * i, .66 + .06 * i, .1, .75)
    for d, z in ((1.5, F2 - .18), (5.4, F2 - .18), (8.4, F2 - .18), (2.0, C2), (7.6, C2)):       # round lamps
        x = .5 if z < 3 else .3
        tube(g, "room_white", (x, -d, z - .03), (x, -d, z), .15, .15, 20), tube(g, "room_panel", (x, -d, z - .09), (x, -d, z - .03), .07, .13, 20)
        g.poly("room_panel", [(x + .07 * math.cos(q * math.pi / 8), -d + .07 * math.sin(q * math.pi / 8), z - .09) for q in range(16)], (0, 0, -1))
    r.door, r.staff, r.solid = 0.0, [], []
    return r


def leaf(kind):
    """A door leaf from its hinge at 0; it is turned by BP_RoomDoor."""
    m, L = Mesh(), .98 if kind == "shop" else 1.06
    y = lambda a, b: (-a, -b)
    fr, mat = (.09, "metal") if kind == "shop" else (.14, "room_doorpaint")
    B(m, mat, 0, fr, .0, .045, .02, 2.17), B(m, mat, L - fr, L, .0, .045, .02, 2.17), B(m, mat, fr, L - fr, .0, .045, .02, .28 if kind == "shop" else .85), B(m, mat, fr, L - fr, .0, .045, 2.17 - fr, 2.17)
    B(m, "pane", fr, L - fr, .018, .027, .28 if kind == "shop" else .85, 2.17 - fr)
    for d0, d1 in ((-.07, -.045), (.09, .115)):
        B(m, "steel" if kind == "shop" else "brass", L - .16, L - .13, d0, d1, .85, 1.35)
        for z in (.87, 1.31):
            B(m, "steel", L - .16, L - .13, min(d0, 0), max(d1, .045), z, z + .025)
    return m


def spoil(kind):
    """Shelving pulled over, or a till on the floor, for the looted rooms."""
    m = Mesh()
    if kind == "rack":
        for z in (0, .36, .72, 1.08, 1.44):
            B(m, "room_shelf", -.5, .5, z, z + .022, .0, .36)
        for x in (-.5, .475):
            B(m, "room_shelf", x, x + .025, 0, 1.6, .0, .05)
        B(m, "room_shelf", -.5, .5, 0, 1.6, -.0, .015)
    return m


def main():
    a = sys.argv[1]
    src = os.path.join(ROOT, "SourceData", "areas", a)
    os.makedirs(OUT, exist_ok=True)
    cell = "0_0"
    parts = json.load(open(os.path.join(src, "plan", "cell_%s.json" % cell)))["parts"]
    plan = dict(drop={cell: []}, rect=[], sign=[], open=[], packs=[], lights=[], doors=[], folk=[])
    tris = 0
    for r, sign, at in ((pizza(), 52, (38.14, 11.52)), (pharmacy(), 14, (43.89, 11.47)), (bodega(), 64, (49.76, 11.41)), (lobby(), None, (64.07, 11.63))):
        shop = sign is not None
        mine = [(i, q) for i, q in enumerate(parts) if q[0] in ("shop_door", "shop_window", "panel_door") and abs((q[3] - at[1])) < .3 and abs(q[2] - at[0]) < (r.W / 2 if shop else .5) and (shop or q[4] < 1)]
        assert len(mine) == (3 if shop else 1), (r.n, mine)
        plan["drop"][cell] += [i for i, q in mine]
        yaw, z0, tone = mine[0][1][5], mine[0][1][4], mine[0][1][9]
        w = math.radians(yaw)
        W = lambda x, d, z=0.0: [round(at[0] + math.cos(w) * x + math.sin(w) * d, 3), round(at[1] + math.sin(w) * x - math.cos(w) * d, 3), round(z0 + z, 3)]
        for k, m in r.m.items():
            if not m.count:
                continue
            m.save(os.path.join(OUT, "SM_Room_%s_%s.obj" % (r.n, k)))
            tris += m.count
        door = r.door
        real = [q for i, q in mine if q[0] == "shop_door"]
        if real:
            u = (real[0][2] - at[0]) * math.cos(w) + (real[0][3] - at[1]) * math.sin(w)
            assert abs(u - door) < .1, (r.n, u, door)

        def part(name, x=0, d=0, z=0, turn=0, s=(1, 1, 1), num=(), t=None):
            return [name] + W(x, d, z) + [round((yaw + turn) % 360, 2)] + list(s) + [tone if t is None else t] + (list(num) + [0] * 4)[:4]

        def add(since, till, *ps):
            plan["packs"].append(dict(since=since, till=till, at=W(0, 0)[:2], parts=list(ps)))
        R = lambda k: "room_%s_%s" % (r.n, k)
        add(-1, 9, *[part(R(k)) for k in ("floor", "ceil", "left", "right", "back", "front", "fix") if r[k].count])
        half = r.W / 2 if shop else .55
        corners = [W(-half, -.4), W(half, .4)]
        plan["rect"].append([min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)])
        plan["open"].append(dict(a=W(-half + (.1 if shop else 0), 0), b=W(half - (.1 if shop else 0), 0), z=[z0, z0 + (3.0 if shop else 2.65)]))
        rnd = random.Random(r.seed)
        plan["doors"].append(W(door - (.49 if shop else .53), .06) + [yaw, "shop" if shop else "home"])
        if shop:
            plan["sign"].append([at[0], at[1], sign])
            hit = .72 + .02 * r.seed / 3
            papers = [part("paper", rnd.uniform(-half + .3, half - .3), .068, rnd.uniform(.75, 1.5), 0, (.6, 1, .5), (rnd.randrange(14, 32),), 1) for _ in range(3)]
            papers = [q for q in papers if abs((q[1] - at[0]) * math.cos(w) - door) > .85]
            add(-1, hit, part(R("glass")), *papers)
            for since, till, v in ((-1, FULL, "full"), (FULL, THIN, "thin"), (THIN, hit, "few")):
                assert r[v].count, (r.n, v)
                add(since, till, part(R(v)))
            clear = lambda: next((x, d) for x, d in ((rnd.uniform(-r.h + .6, r.h - .6), rnd.uniform(1, r.D - 1.2)) for _ in range(500)) if not any(a - .3 < x < b + .3 and c - .3 < d < e + .3 for a, b, c, e in r.solid))
            add(hit, 9, part(R("mess")), *[part("shards_a" if i % 2 else "shards_b", (i - 1) * r.W / 3, -.12, .015, 0, (1.1, 1.2, 1)) for i in range(3)], *[part("litter_" + "abc"[i % 3], *clear(), .02, rnd.uniform(0, 360), (.8, .8, 1), (rnd.random(),)) for i in range(7)],
                part("trash_bag", *clear(), .02, 40), part("box", *clear(), .02, 70), part("room_rack", 0 if r.n != "bodega" else 1.0, 1.75 if r.n != "bodega" else 5.0, .02, 25 if r.n != "bodega" else 80))
            others = [i for i in range(3) if abs((i - 1) * r.W / 3 - door) > .5]
            add(.24, hit, part("note", (others[0] - 1) * r.W / 3, .06, 1.6, 0, num=(rnd.choice((0, 1, 3)),)))
            add(.40, hit, part("note", (others[1] - 1) * r.W / 3, .06, 1.45, 1.5, num=(rnd.choice((8, 10, 11)),)))
            add(.80 + .03 * r.seed / 5, 9, part("spray", 0, r.D - (.76 if r.n != "pharmacy" else 1.8), 1.3 if r.n != "pharmacy" else .45, 0, (.8, 1, .8), (rnd.choice((3, 4, 19)),)))
            for d in (r.D * .27, r.D * .73):
                plan["lights"].append(W(0, d, H - .05) + [yaw, round(r.h * 1.5, 2), 1.2, 27000, 2100, 4300 if r.n != "pizza" else 3400])
            for x, d, t in r.staff:
                plan["folk"].append(["wait"] + W(x, d, .02) + [round((yaw + t) % 360, 1), -1, .55])
            x, d = clear()
            plan["folk"].append(["wait"] + W(x, d, .02) + [round(yaw + rnd.choice((0, 90, 180, 270)), 1), -1, .30])
        else:
            for d, z in ((1.5, 2.8), (5.4, 2.8), (8.4, 2.8), (2.0, 5.7), (7.6, 5.7)):
                plan["lights"].append(W(.5, d, z - .1) + [yaw, .3, .3, 5200, 520, 2900])
            add(.22, 9, part("note", -1.42, 2.2, 1.35, -90, num=(rnd.choice((4, 21)),)))
            add(.42, .95, part("suitcase", .95, 2.95, .015, 20, num=(1,)), part("suitcase", .6, 3.0, .015, 75, num=(3,)))
            add(.46, 9, part("trash_bag", 1.0, 5.7, .015, 30), part("trash_bag", .85, 6.2, .015, 110), part("box", 1.1, 8.6, .015, 10))
            add(.60, 9, part("room_candle", .95, .75, .0), part("room_candle", -.25, 7.35, 3.16), part("fx_candle", .95, .75, .13, 0, (.3, 1, .3)), part("fx_candle", -.25, 7.35, 3.29, 0, (.3, 1, .3)))
            add(.70, 9, *[part("litter_" + "abc"[i % 3], rnd.uniform(-.1, 1.1), rnd.uniform(1, 9), .016, rnd.uniform(0, 360), (.7, .7, 1), (rnd.random(),)) for i in range(5)])
            add(.82, 9, part("spray", 1.41, 5.8, 1.35, 90, (.75, 1, .75), (25,)))
            plan["folk"].append(["sit"] + W(-.9, 2.35, .012) + [round(yaw, 1), .60, 9])
    c = Mesh()                                       # three candles on a saucer
    tube(c, "room_white", (0, 0, 0), (0, 0, .012), .08, .09, 16)
    for x, y, z in ((0, .02, .12), (.04, -.03, .07), (-.045, -.02, .09)):
        tube(c, "room_wax", (x, y, .012), (x, y, z), .016, .016, 10)
        c.poly("room_wax", [(x + .016 * math.cos(q * math.pi / 5), y + .016 * math.sin(q * math.pi / 5), z) for q in range(10)], UP)
    for n, m in (("rack", spoil("rack")), ("candle", c), ("door_shop", leaf("shop")), ("door_home", leaf("home"))):
        m.save(os.path.join(OUT, "SM_Room_%s.obj" % n))
        tris += m.count
    json.dump(plan, open(os.path.join(src, "rooms.json"), "w"), separators=(",", ":"))
    print("room triangles %d | packs %d lights %d people %d | drop %s" % (tris, len(plan["packs"]), len(plan["lights"]), len(plan["folk"]), plan["drop"]))
    mats = set()
    for f in os.listdir(OUT):
        mats |= {l.split()[1] for l in open(os.path.join(OUT, f)) if l.startswith("usemtl")}
    print(sorted(mats))


main()
