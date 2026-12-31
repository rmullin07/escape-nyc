"""Mesh and wall helpers shared by the city generator."""
import math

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
                    each = n if isinstance(n[0], tuple) else [n]      # one normal, or one for every corner of a round thing
                    for q in each:
                        f.write("vn %.4f %.4f %.4f\n" % tuple(q))
                    f.write("f " + " ".join("%d/%d/%d" % (i + k, i + k, self.nn + (k if len(each) > 1 else 0)) for k in range(len(pts))) + "\n")
                    i += len(pts)
                    self.nn += len(each)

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

    def fire_escape(self, u0, u1, levels, rnd, flip=0, balconies=None):
        """Iron balconies with railings, joined by steep stairs, with a drop ladder."""
        D, m = 1.05, "iron"
        for k, z in enumerate(levels[:balconies]):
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
                a, b = (u0 + 0.35, u1 - 0.45) if (k + flip) % 2 else (u1 - 0.35, u0 + 0.45)
                for d in (0.5, 0.96):
                    self.slope(m, a, z + 0.03, b, levels[k + 1] - 0.05, d, d + 0.03, 0.12)
                st = 11
                for i in range(1, st):
                    c, tz = a + (b - a) * i / st, z + (levels[k + 1] - z) * i / st
                    self.box(m, c - 0.08, c + 0.08, tz, tz + 0.02, 0.53, 0.96)

    def fire_escape_ladder(self, u0, u1, z):
        D, m = 1.05, "iron"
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
