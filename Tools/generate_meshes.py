"""Generate true-scale building and street meshes from SourceData/block.json.

Writes one OBJ per building plus the street, in centimetres, with UVs in metres
so real-size scanned materials tile correctly. Runs without Unreal.
Building outlines and roof heights are real; window layout, trim, stoops and
shopfronts are plausible East Village tenement detail, not a copy of each facade.
Unreal's OBJ importer negates Y, so Y is written negated here.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "SourceData", "block.json")
OUT = os.path.join(HERE, "..", "SourceAssets", "Generated")
UP = (0.0, 0.0, 1.0)


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def unit(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


class Mesh:
    def __init__(self):
        self.faces = {}
        self.count = 0

    def poly(self, mat, pts, normal):
        """Convex face; ordered so it faces `normal` once in file space."""
        pts = [(p[0], -p[1], p[2]) for p in pts]
        n = unit((normal[0], -normal[1], normal[2]))
        c = (0.0, 0.0, 0.0)
        for i in range(1, len(pts) - 1):
            k = cross(sub(pts[i], pts[0]), sub(pts[i + 1], pts[0]))
            c = (c[0] + k[0], c[1] + k[1], c[2] + k[2])
        if math.sqrt(dot(c, c)) < 1e-7:
            return
        if dot(c, n) < 0:
            pts.reverse()
        if abs(n[2]) > 0.7:
            uv = [(p[0], p[1]) for p in pts]
        else:
            h = unit(cross(UP, n))
            uv = [(dot(p, h), p[2]) for p in pts]
        self.faces.setdefault(mat, []).append((pts, uv, n))
        self.count += len(pts) - 2

    def save(self, path):
        with open(path, "w", encoding="ascii") as f:
            i = 1
            for mat in sorted(self.faces):
                f.write("usemtl %s\n" % mat)
                for pts, uv, n in self.faces[mat]:
                    for p in pts:
                        f.write("v %.2f %.2f %.2f\n" % (p[0] * 100, p[1] * 100, p[2] * 100))
                    for t in uv:
                        f.write("vt %.4f %.4f\n" % t)
                    f.write("vn %.4f %.4f %.4f\n" % n)
                    f.write("f " + " ".join("%d/%d/%d" % (i + k, i + k, self.nn) for k in range(len(pts))) + "\n")
                    i += len(pts)
                    self.nn += 1

    nn = 1


class Wall:
    """Local frame on a wall: u along it, z up, d out of the wall."""
    def __init__(self, mesh, a, b, out):
        self.m, self.a, self.out = mesh, a, (out[0], out[1], 0.0)
        self.w = math.dist(a, b)
        self.t = ((b[0] - a[0]) / self.w, (b[1] - a[1]) / self.w, 0.0)

    def p(self, u, z, d=0.0):
        return (self.a[0] + self.t[0] * u + self.out[0] * d, self.a[1] + self.t[1] * u + self.out[1] * d, z)

    def rect(self, mat, u0, u1, z0, z1, d=0.0):
        if u1 - u0 > 1e-4 and z1 - z0 > 1e-4:
            self.m.poly(mat, [self.p(u0, z0, d), self.p(u1, z0, d), self.p(u1, z1, d), self.p(u0, z1, d)], self.out)

    def box(self, mat, u0, u1, z0, z1, d0, d1):
        neg = (-self.t[0], -self.t[1], 0.0)
        self.rect(mat, u0, u1, z0, z1, d1)
        for u, n in ((u0, neg), (u1, self.t)):
            self.m.poly(mat, [self.p(u, z0, d0), self.p(u, z0, d1), self.p(u, z1, d1), self.p(u, z1, d0)], n)
        for z, n in ((z0, (0, 0, -1.0)), (z1, UP)):
            self.m.poly(mat, [self.p(u0, z, d0), self.p(u1, z, d0), self.p(u1, z, d1), self.p(u0, z, d1)], n)

    def reveal(self, mat, u0, u1, z0, z1, depth):
        neg = (-self.t[0], -self.t[1], 0.0)
        for u, n in ((u0, self.t), (u1, neg)):
            self.m.poly(mat, [self.p(u, z0, 0), self.p(u, z0, -depth), self.p(u, z1, -depth), self.p(u, z1, 0)], n)
        for z, n in ((z0, UP), (z1, (0, 0, -1.0))):
            self.m.poly(mat, [self.p(u0, z, 0), self.p(u1, z, 0), self.p(u1, z, -depth), self.p(u0, z, -depth)], n)

    def slope(self, mat, u0, z0, u1, z1, d0, d1, th):
        """Sloping bar between two points on the wall plane, th thick vertically."""
        q = lambda u, z, d: self.p(u, z, d)
        A, B, C, D = (u0, z0), (u1, z1), (u1, z1 + th), (u0, z0 + th)
        neg = (-self.out[0], -self.out[1], 0.0)
        self.m.poly(mat, [q(*k, d1) for k in (A, B, C, D)], self.out)
        self.m.poly(mat, [q(*k, d0) for k in (A, B, C, D)], neg)
        self.m.poly(mat, [q(*D, d0), q(*C, d0), q(*C, d1), q(*D, d1)], UP)
        self.m.poly(mat, [q(*A, d0), q(*B, d0), q(*B, d1), q(*A, d1)], (0, 0, -1.0))

    def fire_escape(self, u0, u1, levels, rnd):
        """Iron balconies with railings, joined by steep stairs, with a drop ladder."""
        D, m = 1.05, "iron"
        for k, z in enumerate(levels):
            for i in range(9):
                d = 0.04 + (D - 0.08) * i / 8
                self.box(m, u0, u1, z, z + 0.03, d - 0.022, d + 0.022)
            self.box(m, u0, u1, z - 0.04, z + 0.05, D - 0.03, D)
            for h in (0.5, 0.95):
                self.box(m, u0, u1, z + h, z + h + 0.035, D - 0.035, D)
                for u in (u0, u1 - 0.035):
                    self.box(m, u, u + 0.035, z + h, z + h + 0.035, 0, D - 0.035)
            n = int((u1 - u0) / 0.16)
            for i in range(n + 1):
                u = u0 + (u1 - u0 - 0.018) * i / n
                self.box(m, u, u + 0.018, z, z + 0.95, D - 0.026, D - 0.008)
            for i in range(1, 6):
                for u in (u0 + 0.008, u1 - 0.026):
                    self.box(m, u, u + 0.018, z, z + 0.95, D * i / 6, D * i / 6 + 0.018)
            for u in (u0 + 0.1, (u0 + u1) / 2, u1 - 0.14):
                self.box(m, u, u + 0.04, z - 0.45, z, 0, 0.04)
                self.box(m, u, u + 0.04, z - 0.06, z, 0, D)
            if k + 1 < len(levels):
                a, b = (u0 + 0.35, u1 - 0.45) if k % 2 else (u1 - 0.35, u0 + 0.45)
                for d in (0.5, 0.96):
                    self.slope(m, a, z + 0.03, b, levels[k + 1] - 0.05, d, d + 0.03, 0.12)
                st = 11
                for i in range(1, st):
                    c, tz = a + (b - a) * i / st, z + (levels[k + 1] - z) * i / st
                    self.box(m, c - 0.08, c + 0.08, tz, tz + 0.02, 0.53, 0.96)
        z = levels[0]
        for u in (u0 + 0.3, u0 + 0.7):
            self.box(m, u, u + 0.03, z - 1.0, z + 1.2, D + 0.01, D + 0.04)
        for i in range(8):
            self.box(m, u0 + 0.3, u0 + 0.73, z - 0.9 + i * 0.27, z - 0.88 + i * 0.27, D + 0.015, D + 0.035)

    def window(self, brick, trim, u0, u1, z0, z1, ornate, rnd):
        dep = 0.22
        look = rnd.choice(("glass", "glass", "glass_blind", "glass_blind", "glass_curtain"))
        if rnd.random() < 0.16:
            c, hw = (u0 + u1) / 2, min(0.3, (u1 - u0) / 2 - 0.08)
            self.box("acunit", c - hw, c + hw, z0 + 0.03, z0 + 0.42, -dep + 0.02, 0.24)
        self.reveal(brick, u0, u1, z0, z1, dep)
        fr, mid = 0.06, (z0 + z1) / 2
        for top, d in ((False, -dep + 0.03), (True, -dep + 0.07)):
            a, b = (mid - 0.03, z1) if top else (z0, mid + 0.03)
            self.box("frame", u0, u0 + fr, a, b, -dep, d)
            self.box("frame", u1 - fr, u1, a, b, -dep, d)
            self.box("frame", u0 + fr, u1 - fr, a, a + fr, -dep, d)
            self.box("frame", u0 + fr, u1 - fr, b - fr, b, -dep, d)
            self.rect(look if top or look == "glass_curtain" else "glass", u0 + fr, u1 - fr, a + fr, b - fr, d - 0.025)
        self.box(trim, u0 - 0.12, u1 + 0.12, z0 - 0.13, z0, 0, 0.09)
        self.box(trim, u0 - 0.12, u1 + 0.12, z1, z1 + 0.24, 0, 0.05)
        if ornate:
            self.box(trim, u0 - 0.2, u1 + 0.2, z1 + 0.24, z1 + 0.34, 0, 0.17)

    def cornice(self, z, rnd):
        self.box("cornice", 0, self.w, z - 0.95, z - 0.8, 0, 0.12)
        self.box("cornice", 0, self.w, z - 0.8, z - 0.3, 0, 0.05)
        n = max(3, round(self.w / rnd.choice((0.75, 0.9, 1.1))))
        for i in range(n):
            c = 0.15 + (self.w - 0.3) * i / (n - 1)
            self.box("cornice", c - 0.08, c + 0.08, z - 0.78, z - 0.3, 0.05, 0.38)
        self.box("cornice", 0, self.w, z - 0.3, z - 0.15, 0, 0.48)
        self.box("cornice", 0, self.w, z - 0.15, z, 0, 0.6)

    def shopfront(self, top, rnd):
        """Glass shopfront with a recessed door, stall riser, sign band and shutter box."""
        pier, head = 0.35, top - 0.75
        self.rect("shoptrim", 0, pier, 0, head)
        self.rect("shoptrim", self.w - pier, self.w, 0, head)
        self.box("sign", 0.1, self.w - 0.1, head, top - 0.1, 0, 0.14)
        self.rect("shoptrim", 0, self.w, top - 0.1, top)
        if rnd.random() < 0.45:         # closed: roller shutter down over the whole front
            self.reveal("shoptrim", pier, self.w - pier, 0, head, 0.06)
            self.rect("shutter", pier, self.w - pier, 0.06, head, -0.06)
            self.box("metal", pier, self.w - pier, 0, 0.06, -0.06, 0.0)
            return
        door = 1.05
        du = rnd.choice((pier + 0.1, self.w / 2 - door / 2, self.w - pier - 0.1 - door))
        spans = [s for s in ((pier, du), (du + door, self.w - pier)) if s[1] - s[0] > 0.02]
        for a, b in spans:
            self.reveal("shoptrim", a, b, 0, head, 0.1)
            self.box("shoptrim", a, b, 0, 0.5, -0.1, 0.0)
            n = max(1, round((b - a) / 1.7))
            for i in range(n):
                s0, s1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                self.box("metal", s0, s0 + 0.05, 0.5, head, -0.1, -0.03)
                self.box("metal", s1 - 0.05, s1, 0.5, head, -0.1, -0.03)
                self.rect("glass", s0 + 0.05, s1 - 0.05, 0.5, head, -0.08)
        self.door(du, du + door, 0, head, 0.7, "metal", True)

    def door(self, u0, u1, z0, z1, dep, mat, glazed):
        self.reveal("shoptrim" if glazed else "stone", u0, u1, z0, z1, dep)
        leaf = min(z1, z0 + 2.2)
        if z1 - leaf > 0.1:
            self.rect("glass", u0, u1, leaf + 0.06, z1, -dep)
            self.box(mat, u0, u1, leaf, leaf + 0.06, -dep, -dep + 0.05)
        e = 0.12
        self.box(mat, u0, u0 + e, z0, leaf, -dep, -dep + 0.05)
        self.box(mat, u1 - e, u1, z0, leaf, -dep, -dep + 0.05)
        self.box(mat, u0 + e, u1 - e, z0, z0 + 0.3, -dep, -dep + 0.05)
        self.box(mat, u0 + e, u1 - e, leaf - e, leaf, -dep, -dep + 0.05)
        self.rect("glass" if glazed else mat, u0 + e, u1 - e, z0 + 0.3, leaf - e, -dep + 0.02)

    def stoop(self, u0, u1, rise):
        n = max(2, round(rise / 0.18))
        run = 0.28
        for i in range(n):
            self.box("stone", u0 - 0.15, u1 + 0.15, 0, rise * (n - i) / n, 0.3 + run * i if i else 0, 0.3 + run * (i + 1))
        for u in (u0 - 0.15, u1 + 0.1):
            for i in range(n):
                d = 0.3 + run * (i + 0.5)
                z = rise * (n - i) / n
                self.box("iron", u, u + 0.025, z, z + 0.9, d, d + 0.025)
            self.rail(u, rise, 0.3 + run * 0.5, 0.3 + run * (n - 0.5), rise / n)

    def rail(self, u, rise, d0, d1, low):
        """Handrail falling away from the wall."""
        za, zb, w = rise + 0.88, low + 0.88, 0.05
        P = lambda uu, d, z: self.p(uu, z, d)
        neg = (-self.t[0], -self.t[1], 0.0)
        for uu, n in ((u - 0.01, neg), (u - 0.01 + w, self.t)):
            self.m.poly("iron", [P(uu, d0, za), P(uu, d1, zb), P(uu, d1, zb + 0.04), P(uu, d0, za + 0.04)], n)
        for o, n in ((0.04, UP), (0.0, (0, 0, -1.0))):
            self.m.poly("iron", [P(u - 0.01, d0, za + o), P(u - 0.01 + w, d0, za + o), P(u - 0.01 + w, d1, zb + o), P(u - 0.01, d1, zb + o)], n)

    def grid(self, brick, us, zs, holes):
        """Wall surface split on every opening edge, leaving the openings empty."""
        for i in range(len(us) - 1):
            for j in range(len(zs) - 1):
                cu, cz = (us[i] + us[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
                if not any(h[0] < cu < h[1] and h[2] < cz < h[3] for h in holes):
                    self.rect(brick, us[i], us[i + 1], zs[j], zs[j + 1])


def facade(w, b, brick, rnd, storeys):
    H = b["height_m"]
    if w.w < 2.2:
        w.rect(brick, 0, w.w, 0, H)
        return
    trim = rnd.choice(("stone", "stone", "painttrim"))
    old = b["year"] < 1950
    shop = b["shop"] and w.w > 3.5
    parapet = 1.05
    ground = min(H - 0.2, 3.9) if shop else (0.9 if old else 0.15)
    floors = max(0, storeys - 1) if shop else storeys
    body = H - parapet - ground
    if body < 2.4:
        floors = 0
    elif floors:
        floors = max(1, min(floors, int(body / 2.6)))
    holes, wins, door = [], [], None
    if floors:
        fh = body / floors
        cols = max(1, round(w.w / 2.35))
        if cols * 1.7 > w.w:
            cols = max(1, int(w.w / 1.7))
        ww, wh = min(1.05, w.w / cols * 0.5), min(1.85, fh * 0.6)
        dcol = rnd.choice((0, cols - 1)) if not shop else None
        for f in range(floors):
            for c in range(cols):
                cu = w.w * (c + 0.5) / cols
                z0 = ground + f * fh + (fh - wh) * 0.5
                if f == 0 and c == dcol:
                    door = (cu - 0.55, cu + 0.55, ground, min(ground + 2.65, ground + fh - 0.3))
                    holes.append(door)
                else:
                    wins.append((cu - ww / 2, cu + ww / 2, z0, z0 + wh))
    holes += wins
    base = ground if shop else 0.0
    us = sorted({0.0, w.w, *(h[0] for h in holes), *(h[1] for h in holes)})
    zs = sorted({base, H, *(h[2] for h in holes), *(h[3] for h in holes)})
    w.grid(brick, us, zs, holes)
    ornate = old and rnd.random() < 0.6
    for q in wins:
        w.window(brick, trim, *q, ornate, rnd)
    if shop:
        w.shopfront(ground, rnd)
        w.box(trim, 0, w.w, ground, ground + 0.18, 0, 0.12)
    elif door:
        w.door(*door, 0.35, "door", False)
        w.box("stone", door[0] - 0.2, door[1] + 0.2, door[3], door[3] + 0.3, 0, 0.22)
        if ground > 0.3:
            w.stoop(door[0], door[1], ground)
            for s0, s1 in ((0, door[0] - 0.15), (door[1] + 0.15, w.w)):
                if s1 > s0:
                    w.box("stone", s0, s1, ground - 0.15, ground, 0, 0.06)
    first = 0 if shop else 1
    if old and floors - first >= 3 and cols >= 2 and rnd.random() < 0.65:
        c0 = rnd.randrange(0, cols - 1)
        a, z = w.w * (c0 + 0.5) / cols - ww / 2 - 0.25, w.w * (c0 + 1.5) / cols + ww / 2 + 0.25
        w.fire_escape(max(0.05, a), min(w.w - 0.05, z),
                      [ground + f * fh + (fh - wh) * 0.5 - 0.18 for f in range(first, floors)], rnd)
    if old:
        w.cornice(H, rnd)
    else:
        w.box("stone", 0, w.w, H - 0.2, H, 0, 0.06)


def area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def triangulate(ring):
    pts = ring if area(ring) > 0 else ring[::-1]
    idx, tris = list(range(len(pts))), []

    def c2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i], pts[j], pts[l]
            cr = c2(a, b, c)
            if cr < -1e-9:
                continue
            if cr > 1e-9 and any(c2(a, b, pts[m]) >= 0 and c2(b, c, pts[m]) >= 0 and c2(c, a, pts[m]) >= 0
                                 for m in idx if m not in (i, j, l)):
                continue
            if cr > 1e-9:
                tris.append((a, b, c))
            idx.pop(k)
            break
        else:
            return None
    tris.append(tuple(pts[i] for i in idx))
    return tris


def main():
    data = json.load(open(SRC, encoding="utf-8"))
    L = data["length_m"]
    os.makedirs(OUT, exist_ok=True)
    total, problems, manifest, back = 0, [], [], {}
    for n, b in enumerate(data["buildings"]):
        rnd = random.Random(int(b["bin"] or n))
        ring = [tuple(p) for p in b["footprint"]]
        H, ccw = b["height_m"], area(ring) > 0
        m = Mesh() if b["street_front"] else back.setdefault(int((ring[0][0] + 750) // 150) * 2 + (ring[0][1] > 0), Mesh())
        before = m.count
        brick = rnd.choice(("brick_red", "brick_red", "brick_red2", "brick_brown", "brick_yellow", "brick_painted", "brownstone")
                           if b["year"] < 1950 else ("brick_red2", "plaster"))
        fronts = {tuple(sorted(map(tuple, w))) for w in b["street_walls"]} if b["street_front"] else set()
        xs = [p[0] for p in ring]
        storeys = max(1, round(b["floors"] or H / 3.3))
        for i in range(len(ring)):
            a, c = ring[i], ring[(i + 1) % len(ring)]
            ln = math.dist(a, c)
            if ln < 0.02:
                continue
            t = ((c[0] - a[0]) / ln, (c[1] - a[1]) / ln)
            out = (t[1], -t[0]) if ccw else (-t[1], t[0])
            avenue = b["street_front"] and abs(out[0]) > 0.9 and (
                (out[0] < 0 and max(a[0], c[0]) < min(xs) + 1.5 and min(xs) < 20) or
                (out[0] > 0 and min(a[0], c[0]) > max(xs) - 1.5 and max(xs) > L - 25))
            w = Wall(m, a, c, out)
            if tuple(sorted((a, c))) in fronts or avenue:
                facade(w, b, brick, rnd, storeys)
            else:
                w.rect(brick if b["street_front"] else "brick_brown", 0, ln, 0, H)
        roof_z = H - (0.6 if b["street_front"] else 0.0)
        tris = triangulate(ring)
        if tris is None:
            problems.append("roof %s" % b["bin"])
        for t3 in tris or []:
            m.poly("roof", [(p[0], p[1], roof_z) for p in t3], UP)
        if tris:
            ra = sum(abs(area(list(t3))) for t3 in tris)
            if abs(ra - abs(area(ring))) > 0.05:
                problems.append("roof area %s %.2f vs %.2f" % (b["bin"], ra, abs(area(ring))))
        if b["street_front"]:
            for i in range(len(ring)):
                a, c = ring[i], ring[(i + 1) % len(ring)]
                ln = math.dist(a, c)
                if ln > 0.02:
                    t = ((c[0] - a[0]) / ln, (c[1] - a[1]) / ln)
                    inn = (-t[1], t[0]) if ccw else (t[1], -t[0])
                    Wall(m, a, c, inn).rect("brick_brown", 0, ln, roof_z, H)
        name = "SM_Bldg_%03d" % n
        total += m.count - before
        if not b["street_front"]:
            continue
        m.save(os.path.join(OUT, name + ".obj"))
        manifest.append(dict(name=name, tris=m.count, front=True, address=b["address"]))
        zmax = max(p[2] for fs in m.faces.values() for f in fs for p in f[0])
        if abs(zmax - H) > 0.02:
            problems.append("height %s %.2f vs %.2f" % (name, zmax, H))

    for k in sorted(back):          # background buildings, merged into a few pieces
        back[k].save(os.path.join(OUT, "SM_Background_%02d.obj" % k))
        manifest.append(dict(name="SM_Background_%02d" % k, tris=back[k].count, front=False, address=None))

    # Street: carriageway centred between the building lines. Kerb width is an estimate.
    s, curb, far = Mesh(), 5.2, 90.0
    x0, x1, ax = -600.0, L + 600.0, 9.2

    def flat(mat, a, b, c, d, z):
        s.poly(mat, [(a, c, z), (b, c, z), (b, d, z), (a, d, z)], UP)
    flat("asphalt", ax, L - ax, -curb, curb, 0.0)
    for cx in (0.0, L):
        flat("asphalt", cx - ax, cx + ax, -far, far, 0.0)
    for sx0, sx1 in ((ax, L - ax), (x0, -ax), (L + ax, x1)):
        if sx0 != ax:
            flat("asphalt", sx0, sx1, -curb, curb, 0.0)
        for sg in (-1, 1):
            lo, hi = sorted((sg * (curb + 0.15), sg * far))
            flat("sidewalk", sx0 + 0.15 * (sx0 in (ax, L + ax)), sx1 - 0.15 * (sx1 in (L - ax, -ax)), lo, hi, 0.15)
            Wall(s, (sx0, sg * (curb + 0.15)), (sx1, sg * (curb + 0.15)), (0, -sg)).box("curb", 0, sx1 - sx0, -0.05, 0.152, 0, 0.15)
            for ex, o in ((sx0, -1), (sx1, 1)):
                if ex not in (x0, x1):
                    Wall(s, (ex - o * 0.15, sg * curb), (ex - o * 0.15, sg * far), (o, 0)).box("curb", 0, far - curb, -0.05, 0.152, 0, 0.15)
    for cx in (ax + 2.2, L - ax - 2.2):
        for k in range(8):
            y = -curb + 0.55 + k * (2 * curb - 0.6) / 8
            flat("paint", cx - 1.5, cx + 1.5, y, y + 0.6, 0.006)
    s.poly("asphalt", [(-3000, -3000, -0.06), (3000, -3000, -0.06), (3000, 3000, -0.06), (-3000, 3000, -0.06)], UP)
    rnd = random.Random(7)
    for t in data["trees"]:
        y = math.copysign(6.05, t["y"])
        flat("soil", t["x"] - 0.75, t["x"] + 0.75, y - 0.6, y + 0.6, 0.154)
    def disc(mat, x, y, r, z, k=20):
        s.poly(mat, [(x + r * math.cos(2 * math.pi * i / k), y + r * math.sin(2 * math.pi * i / k), z) for i in range(k)], UP)
    for x in (31.0, 76.0, 118.0, 171.0, 203.0):
        y = rnd.uniform(-1.6, 1.6)
        disc("asphalt_patch", x, y, 0.48, 0.003)
        disc("castiron", x, y, 0.34, 0.006)
    for _ in range(16):             # utility cuts and patches in the roadway
        x, y, a, b = rnd.uniform(14, L - 16), rnd.uniform(-4.6, 3.6), rnd.uniform(0.6, 4.5), rnd.uniform(0.6, 1.5)
        flat("asphalt_patch", x, x + a, y, min(5.1, y + b), 0.002)
    s.save(os.path.join(OUT, "SM_Street.obj"))
    lamp = Mesh()                   # cobra-head street lamp, arm towards +Y

    def tube(mat, p0, p1, r0, r1, k=10):
        d = unit(sub(p1, p0))
        e = unit(cross(d, (1.0, 0.0, 0.0)))
        f = cross(d, e)
        for i in range(k):
            q = []
            for ang, c, r in ((i, p0, r0), (i + 1, p0, r0), (i + 1, p1, r1), (i, p1, r1)):
                w = 2 * math.pi * ang / k
                q.append(tuple(c[j] + r * (e[j] * math.cos(w) + f[j] * math.sin(w)) for j in range(3)))
            w = 2 * math.pi * (i + 0.5) / k
            lamp.poly(mat, q, tuple(e[j] * math.cos(w) + f[j] * math.sin(w) for j in range(3)))
    tube("galv", (0, 0, 0), (0, 0, 0.5), 0.17, 0.15)
    tube("galv", (0, 0, 0.5), (0, 0, 8.2), 0.1, 0.065)
    pts = [(0, 0.0, 8.1), (0, 0.35, 8.6), (0, 0.95, 8.95), (0, 1.7, 9.08), (0, 2.3, 9.1)]
    for a, b in zip(pts, pts[1:]):
        tube("galv", a, b, 0.035, 0.035)
    tube("galv", (0, 2.2, 9.1), (0, 2.45, 9.08), 0.06, 0.13)
    tube("galv", (0, 2.45, 9.08), (0, 2.85, 9.06), 0.13, 0.1)
    lamp.save(os.path.join(OUT, "SM_CobraLamp.obj"))
    manifest.append(dict(name="SM_CobraLamp", tris=lamp.count, front=False, address=None, place=False))
    total += s.count
    manifest.append(dict(name="SM_Street", tris=s.count, front=True, address=None))
    json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
    fr = [q for q in manifest if q["front"] and q["address"]]
    print("buildings:", len(manifest) - 1, "| triangles:", total, "| street-front average:", sum(q["tris"] for q in fr) // len(fr))
    print("problems:", problems or "none")
    return 1 if problems else 0


sys.exit(main())
