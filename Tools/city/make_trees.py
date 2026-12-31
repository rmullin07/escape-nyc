"""Grow the street trees: honey locust, callery pear and London plane, two of each and one bare winter-killed tree.

    python -I make_trees.py       -> SourceAssets/Trees/SM_Tree_*.obj (10 m tall; the city scales them)

New York street trees are limbed up to about 2.5 m, slim in the trunk and lit through the leaves. Branches fork
by the pipe rule (the area of the children adds up to the parent's), leaves are small folded blades on the last twigs.
"""
import math
import os
import random

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceAssets", "Trees")
H = 10.0


def add(a, b, k=1.0): return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def unit(a):
    n = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) or 1e-9
    return (a[0] / n, a[1] / n, a[2] / n)


def frame(d):
    u = unit(cross(d, (0, 0, 1) if abs(d[2]) < .95 else (1, 0, 0)))
    return u, cross(d, u)


class Tree:
    def __init__(self, seed, spread, up, droop, leaf, leaves, first, dense, trunk, long):
        self.r = random.Random(seed)
        self.v, self.vn, self.vt, self.f = [], [], [], {"bark": [], "leaf": []}
        self.spread, self.up, self.droop, self.leaf, self.leaves, self.first, self.dense, self.long = spread, up, droop, leaf, leaves, first, dense, long
        self.tips = []
        self.stem(trunk)
        self.foliage()

    def tube(self, pts, rad, n):
        rows = []
        for i, p in enumerate(pts):
            d = unit(add(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)], -1))
            u, w = frame(d)
            row = []
            for k in range(n):
                a = 2 * math.pi * k / n
                o = add(tuple(c * math.cos(a) for c in u), w, math.sin(a))
                self.v.append(add(p, o, rad[i]))
                self.vn.append(o)
                self.vt.append((k / n, i))
                row.append(len(self.v))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for k in range(n):
                q = (a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])
                self.f["bark"] += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]

    def grow(self, p, d, r, length, level):
        """One branch: wanders, bends to the light, carries side branches, ends in twigs."""
        n = max(3, int(length / .28))
        pts, rad = [p], [r]
        for i in range(n):
            j = tuple(self.r.gauss(0, .13) for _ in range(3))
            d = unit(add(add(d, j), (0, 0, 1), self.up if level < 3 else -self.droop))
            p = add(p, d, length / n)
            pts.append(p)
            rad.append(max(.004, r * (1 - .72 * (i + 1) / n)))
        self.tube(pts, rad, 9 if level < 1 else 6 if level < 3 else 4 if r > .008 else 3)
        if level >= 4 or r < .007:
            self.tips.append(pts)
            return
        kids = max(2, int(length * self.dense / (1 + .1 * level)))
        for k in range(kids):
            t = .28 + .72 * (k + self.r.random()) / kids
            i = min(n - 1, int(t * n))
            a = self.r.uniform(0, 2 * math.pi)
            u, w = frame(unit(add(pts[i + 1], pts[i], -1)))
            side = add(tuple(c * math.cos(a) for c in u), w, math.sin(a))
            ax = unit(add(pts[i + 1], pts[i], -1))
            tilt = self.spread * self.r.uniform(.75, 1.25)
            self.grow(pts[i], unit(add(tuple(c * math.cos(tilt) for c in ax), side, math.sin(tilt))), rad[i] * self.r.uniform(.5, .68), length * self.r.uniform(.42, .64) * (1.15 - .4 * t), level + 1)
        self.tips.append(pts[len(pts) // 2:])

    def stem(self, r0):
        pts, rad, p, d, n = [(0, 0, -.25)], [r0 * 1.35], (0, 0, 0), (0, 0, 1), 26
        top = H * .93
        for i in range(n + 1):
            t = i / n
            pts.append(p)
            rad.append(r0 * (1 + .35 * math.exp(-t * 45)) * (1 - .9 * t ** 1.15))
            d = unit(add(add(d, (self.r.gauss(0, .05), self.r.gauss(0, .05), 0)), (0, 0, 1), .25))
            p = add(p, d, top / n)
        self.tube(pts, rad, 12)
        a, z = self.r.uniform(0, 6.28), self.first
        while z < H * .88:
            t = z / top
            i = min(len(pts) - 2, 1 + int(t * n))
            a += 2.4 + self.r.uniform(-.4, .4)
            crown = math.sin(math.pi * min(1, max(.08, (z - self.first + .9) / (H - self.first + .4)))) ** .6
            tilt = self.spread * (1.25 - .55 * t)
            self.grow(pts[i], (math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)), rad[i] * self.r.uniform(.42, .6), self.long * crown * self.r.uniform(.8, 1.15), 1)
            z += self.r.uniform(.22, .5)

    def foliage(self):
        if not self.leaves or not self.tips:
            return
        mid = (0, 0, self.first + (H - self.first) * .45)
        total = sum(len(t) for t in self.tips)
        for t in self.tips:
            for _ in range(max(1, round(self.leaves * len(t) / total))):
                k = self.r.random() ** .6 * (len(t) - 1)
                i = min(len(t) - 2, int(k))
                p = add(t[i], add(t[i + 1], t[i], -1), k - i)
                a = (self.r.gauss(0, 1), self.r.gauss(0, 1), self.r.gauss(-.25, .7))
                a = unit(a)
                s = self.leaf * self.r.uniform(.6, 1.3)
                p = tuple(q + self.r.gauss(0, .17) for q in add(p, a, s * .5))      # leaves hang on short stalks around the twig, which fills the crown
                u, w = frame(a)
                g = self.r.uniform(0, 6.28)
                b = add(tuple(c * math.cos(g) for c in u), w, math.sin(g))
                c = cross(a, b)
                at = lambda along, out: add(add(add(p, a, s * along), b, s * out), c, s * abs(out) * .32)
                # an oval blade, widest below the middle, with a pointed end: a plain diamond looks like confetti from close by
                ring = at(-.55, 0), at(-.28, -.33), at(.12, -.40), at(.58, -.22), at(1, 0), at(.58, .22), at(.12, .40), at(-.28, .33)
                # normals lean outwards, which lights the crown as a volume instead of as confetti
                o = unit(add(p, mid, -1))
                nn = unit(add(tuple(q * .45 for q in (c if c[0] * o[0] + c[1] * o[1] + c[2] * o[2] > 0 else tuple(-q for q in c))), o, .8))
                base, h, deep = len(self.v), self.r.random(), min(1, math.dist(p, mid) / 4.2)
                for q in ring:
                    self.v.append(q)
                    self.vn.append(nn)
                    self.vt.append((h, deep))
                self.f["leaf"] += [(base + 1, base + i, base + i + 1) for i in range(2, 8)]

    def save(self, path):
        with open(path, "w", encoding="ascii") as f:
            f.writelines("v %.2f %.2f %.2f\n" % (p[0] * 100, -p[1] * 100, p[2] * 100) for p in self.v)
            f.writelines("vt %.4f %.4f\n" % t for t in self.vt)
            f.writelines("vn %.3f %.3f %.3f\n" % (n[0], -n[1], n[2]) for n in self.vn)
            for m, fs in self.f.items():
                if fs:
                    f.write("usemtl %s\n" % m)
                    f.writelines("f %d/%d/%d %d/%d/%d %d/%d/%d\n" % (a, a, a, c, c, c, b, b, b) for a, b, c in fs)


KINDS = {
    "locust": dict(spread=.95, up=.05, droop=.05, leaf=.055, leaves=62000, first=2.9, dense=2.3, trunk=.135, long=3.5),
    "pear": dict(spread=.62, up=.12, droop=.0, leaf=.055, leaves=60000, first=2.5, dense=2.5, trunk=.13, long=2.7),
    "plane": dict(spread=.85, up=.08, droop=.03, leaf=.075, leaves=48000, first=3.2, dense=2.0, trunk=.165, long=3.6),
}
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n, k in KINDS.items():
        for v in (1, 2):
            t = Tree("%s%d" % (n, v), **k)
            t.save(os.path.join(OUT, "SM_Tree_%s_%d.obj" % (n, v)))
            xs = [p[0] for p in t.v]
            print(n, v, "bark", len(t.f["bark"]), "leaf", len(t.f["leaf"]), "triangles | crown %.1f m wide, top %.1f m" % (max(xs) - min(xs), max(p[2] for p in t.v)))
    t = Tree("bare", **dict(KINDS["pear"], leaves=0))
    t.save(os.path.join(OUT, "SM_Tree_bare_1.obj"))
    print("bare", len(t.f["bark"]))
