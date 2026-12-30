"""Generate what cannot be shared: per cell, the sloping ground and the building shells.

    python -I make_ground.py <area> [i0 j0 i1 j1]     (cell range, inclusive)

Reads SourceData/areas/<area>/ and its plan/, writes SourceAssets/City/<area>/:
  SM_G_<i>_<j>.obj  roadway, pavements and kerbs from surveyed kerb lines and heights
  SM_S_<i>_<j>.obj  roofs, party walls and foundations of the buildings in the cell
"""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from green import Green, Segs
from shore import Shore
from meshlib import Mesh, UP, Wall

STEP, KERB = 8.0, 0.15


def triangulate(ring):
    """Ear clipping for a counter-clockwise ring; returns None when it gets stuck."""
    idx, tris = list(range(len(ring))), []
    c2 = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = ring[i], ring[j], ring[l]
            cr = c2(a, b, c)
            if cr < -1e-9:
                continue
            if cr > 1e-9 and any(ring[m] not in (a, b, c) and c2(a, b, ring[m]) >= 0 and c2(b, c, ring[m]) >= 0 and c2(c, a, ring[m]) >= 0
                                 for m in idx if m not in (i, j, l)):
                continue
            if cr > 1e-9:
                tris.append((a, b, c))
            idx.pop(k)
            break
        else:
            return None
    a, b, c = (ring[i] for i in idx)
    if c2(a, b, c) > 1e-9:
        tris.append((a, b, c))
    return tris


def clip(ring, x0, y0, x1, y1):
    for ax, v, keep in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        out = []
        for i in range(len(ring)):
            a, b = ring[i - 1], ring[i]
            ia, ib = (a[ax] - v) * keep >= 0, (b[ax] - v) * keep >= 0
            if ia != ib:
                t = (v - a[ax]) / (b[ax] - a[ax])
                q = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
                q[ax] = v
                out.append(tuple(q))
            if ib:
                out.append(b)
        ring = out
        if len(ring) < 3:
            return []
    return [p for i, p in enumerate(ring) if math.dist(p, ring[i - 1]) > 1e-6]


SEA = -10.35                                         # the rivers, in map heights (the origin is 10.7 m above sea level)


def chain(lines, tol=0.35):
    """Closed block outlines. Small gaps in the survey (driveways, missing corners) are bridged in a second and third pass."""
    rings, loose = link(lines, tol)
    for t in (3.0, 13.0):
        more, loose = link(loose, t)
        for r in more:                               # a thin loop is two sides of a road, not a block
            wide = abs(P.area(r)) / sum(math.dist(p, q) for p, q in zip(r, r[1:] + r[:1]))
            (rings if wide > 10 else loose).append(r + [r[0]] if wide > 10 else r)
    return rings, loose


ROADS = {"motorway": 13, "trunk": 13, "primary": 15, "secondary": 15, "tertiary": 13, "residential": 11, "unclassified": 11, "living_street": 9,
         "motorway_link": 8, "trunk_link": 8, "primary_link": 8, "secondary_link": 8, "service": 4.5}


class Bare:
    """Open ground without a surveyed kerb: asphalt near a road, paving elsewhere (yards between towers, plazas, riverside)."""
    def __init__(self, a):
        self.s, self.memo = Segs(), {}
        for e in a.osm:
            t = e.get("tags", {})
            if e["type"] == "way" and t.get("highway") in ROADS and t.get("tunnel", "no") == "no" and t.get("bridge", "no") == "no":
                g = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]]
                for p, q in zip(g, g[1:]):
                    self.s.add(p, q, ROADS[t["highway"]])

    def value(self, x, y):
        k = (round(x, 2), round(y, 2))
        if k not in self.memo:
            v = self.s.dist(x, y, 6.0)
            self.memo[k] = v if abs(v) > 1e-3 else 1e-3
        return self.memo[k]

    def put(self, m, q):
        """Add one flat piece of ground, cut along the edge between asphalt and paving."""
        f = [self.value(p[0], p[1]) for p in q]
        for mat, d in (("sidewalk", 1), ("asphalt", -1)):
            out = []
            for i in range(len(q)):
                p, s, fp, fs = q[i - 1], q[i], f[i - 1] * d, f[i] * d
                if (fp > 0) != (fs > 0):
                    w = fp / (fp - fs)
                    out.append(tuple(u + (v - u) * w for u, v in zip(p, s)))
                if fs > 0:
                    out.append(s)
            for i in range(1, len(out) - 1):
                m.poly(mat, [out[0], out[i], out[i + 1]], UP)


def link(lines, tol):
    """Join kerb pieces end to end into closed rings. Returns rings and leftovers."""
    left, rings, loose = [list(l) for l in lines if len(l) > 1], [], []
    while left:
        cur, turned = left.pop(), False
        while math.dist(cur[0], cur[-1]) > tol or len(cur) < 4:
            best = None
            for i, l in enumerate(left):
                for flip, e in ((False, l[0]), (True, l[-1])):
                    d = math.dist(cur[-1], e)
                    if d <= tol and (best is None or d < best[0]):
                        best = (d, i, flip)
            if not best:
                if turned:
                    break
                cur.reverse()                        # try to go on from the other end
                turned = True
                continue
            l = left.pop(best[1])
            cur += (l[::-1] if best[2] else l)[1:]
        (rings if math.dist(cur[0], cur[-1]) <= tol and len(cur) >= 4 else loose).append(cur)
    return rings, loose


def main():
    name = sys.argv[1]
    a = P.Area(name)
    rng = tuple(map(int, sys.argv[2:6])) if len(sys.argv) > 5 else None
    out = os.path.join(HERE, "..", "..", "SourceAssets", "City", name)
    os.makedirs(out, exist_ok=True)
    rings, loose = chain(a.curb_lines)
    rings = [P.simplify(r[:-1], 0.04) for r in rings]
    rings = [r if P.area(r) > 0 else r[::-1] for r in rings if len(r) > 2 and abs(P.area(r)) > 1.5]
    print("kerb rings %d (largest %.0f m2) | open pieces %d, %.0f m of %.0f m" % (
        len(rings), max(P.area(r) for r in rings), len(loose),
        sum(math.dist(p, q) for l in loose for p, q in zip(l, l[1:])), sum(math.dist(p, q) for l in a.curb_lines for p, q in zip(l, l[1:]))))
    z = lambda x, y: a.ground.at(x, y) - a.z0
    G, S, stuck = collections.defaultdict(Mesh), collections.defaultdict(Mesh), 0
    cellof = lambda x, y: (math.floor(x / P.CELL), math.floor(y / P.CELL))
    want = lambda k: rng is None or (rng[0] <= k[0] <= rng[2] and rng[1] <= k[1] <= rng[3])
    plan = os.path.join(a.src, "plan")
    keys = [tuple(map(int, f[5:-5].split("_"))) for f in sorted(os.listdir(plan)) if f.startswith("cell_")]
    walk = 0.0
    sh, edge, bare = Shore(a), [], Bare(a)
    for k in keys:
        if not want(k):
            continue
        if sh.touches(k[0], k[1], P.CELL) == "edge":
            edge.append(k)
            continue
        for i in range(int(P.CELL / STEP)):
            for j in range(int(P.CELL / STEP)):
                x, y = k[0] * P.CELL + i * STEP, k[1] * P.CELL + j * STEP
                q = [(x, y), (x + STEP, y), (x + STEP, y + STEP), (x, y + STEP)]
                q = [(*p, z(*p)) for p in q]
                bare.put(G[k], [q[0], q[1], q[2]])
                bare.put(G[k], [q[0], q[2], q[3]])
    tri_z = {}

    def surf(x, y):
        """Height on the same flat triangles as the roadway, so pavements never dip below it."""
        gx, gy = math.floor(x / STEP + 1e-9), math.floor(y / STEP + 1e-9)
        if (gx, gy) not in tri_z:
            tri_z[(gx, gy)] = [z((gx + i) * STEP, (gy + j) * STEP) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))]
        c, u, v = tri_z[(gx, gy)], x / STEP - gx, y / STEP - gy
        return c[0] + u * (c[1] - c[0]) + v * (c[2] - c[1]) if u >= v else c[0] + v * (c[3] - c[0]) + u * (c[2] - c[3])
    for k in edge:                                   # riverside: the ground stops at the shoreline, with a stone seawall
        clampx, clampy = (lambda v: min(max(v, k[0] * P.CELL), (k[0] + 1) * P.CELL - 1e-7)), (lambda v: min(max(v, k[1] * P.CELL), (k[1] + 1) * P.CELL - 1e-7))
        for i in range(int(P.CELL / 4)):
            for j in range(int(P.CELL / 4)):
                for q in sh.tile(k[0] * P.CELL + i * 4, k[1] * P.CELL + j * 4, 4.0):
                    q = [(x, y, surf(clampx(x), clampy(y))) for x, y in q]
                    bare.put(G[k], q)
        for u, v in sh.near(k[0], k[1], P.CELL):
            w = math.dist(u, v)
            o = ((v[1] - u[1]) / w, -(v[0] - u[0]) / w)
            if sh.land((u[0] + v[0]) / 2 + o[0] * .5, (u[1] + v[1]) / 2 + o[1] * .5):
                o = (-o[0], -o[1])
            iu, iv = (u[0] - o[0] * .45, u[1] - o[1] * .45), (v[0] - o[0] * .45, v[1] - o[1] * .45)
            zu, zv = surf(clampx(u[0]), clampy(u[1])), surf(clampx(v[0]), clampy(v[1]))
            low = SEA - 2.5
            G[k].poly("stone", [(*u, low), (*v, low), (*v, zv + .4), (*u, zu + .4)], (*o, 0))
            G[k].poly("stone", [(*u, zu + .4), (*v, zv + .4), (*iv, zv + .4), (*iu, zu + .4)], UP)
            G[k].poly("stone", [(*iu, zu - .2), (*iv, zv - .2), (*iv, zv + .4), (*iu, zu + .4)], (-o[0], -o[1], 0))
    piers = 0
    for r in sh.piers:
        root = max(r, key=lambda p: sh.value(*p))    # the end that meets the land decides which cell carries it
        k = cellof(*root)
        if k not in keys or not want(k) or sh.value(*root) < -13.9:
            continue
        r = P.simplify(r, .1)
        r = r if P.area(r) > 0 else r[::-1]
        ts = triangulate(r) if len(r) > 2 else None
        if ts is None:
            continue
        piers += 1
        top = min(surf(*root), SEA + 3.2) - .06
        for t in ts:
            G[k].poly("sidewalk", [(p[0], p[1], top) for p in t], UP)
        for i in range(len(r)):
            p, q = r[i - 1], r[i]
            w = math.dist(p, q)
            G[k].poly("stone", [(*p, SEA - 2.5), (*q, SEA - 2.5), (*q, top), (*p, top)], ((q[1] - p[1]) / w, -(q[0] - p[0]) / w, 0))
    print("riverside cells %d, piers %d" % (len(edge), piers))
    for r in rings:
        xs, ys = [p[0] for p in r], [p[1] for p in r]
        for gx in range(math.floor(min(xs) / STEP), math.floor(max(xs) / STEP) + 1):
            for gy in range(math.floor(min(ys) / STEP), math.floor(max(ys) / STEP) + 1):
                k = cellof((gx + .5) * STEP, (gy + .5) * STEP)
                if k not in keys or not want(k):
                    continue
                c = clip(r, gx * STEP, gy * STEP, (gx + 1) * STEP, (gy + 1) * STEP)
                if len(c) < 3 or P.area(c) < 1e-3:
                    continue
                for h in ((0, 1, 2), (0, 2, 3)):          # split along the roadway's own diagonal
                    t = c
                    d = 1 if h == (0, 1, 2) else -1
                    half = []
                    for i in range(len(t)):
                        p, q = t[i - 1], t[i]
                        f = lambda w: ((w[0] - gx * STEP) - (w[1] - gy * STEP)) * d
                        fp, fq = f(p), f(q)
                        if (fp >= 0) != (fq >= 0):
                            s = fp / (fp - fq)
                            half.append((p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s))
                        if fq >= 0:
                            half.append(q)
                    half = [p for i, p in enumerate(half) if math.dist(p, half[i - 1]) > 1e-6]
                    if len(half) < 3 or P.area(half) < 1e-4:
                        continue
                    ts = triangulate(half)
                    if ts is None:
                        stuck += 1
                        continue
                    for tr in ts:
                        walk += abs(P.area(list(tr)))
                        G[k].poly("sidewalk", [(p[0], p[1], surf(min(max(p[0], gx * STEP), (gx + 1) * STEP - 1e-7), min(max(p[1], gy * STEP), (gy + 1) * STEP - 1e-7)) + KERB) for p in tr], UP)
        for i in range(len(r)):
            p, q = r[i], r[(i + 1) % len(r)]
            w = math.dist(p, q)
            n = max(1, math.ceil(w / 4))
            o = ((q[1] - p[1]) / w, -(q[0] - p[0]) / w)
            for s in range(n):
                u = (p[0] + (q[0] - p[0]) * s / n, p[1] + (q[1] - p[1]) * s / n)
                v = (p[0] + (q[0] - p[0]) * (s + 1) / n, p[1] + (q[1] - p[1]) * (s + 1) / n)
                k = cellof((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)
                if k not in keys or not want(k):
                    continue
                zu, zv, m = surf(*u), surf(*v), G[k]
                iu, iv = (u[0] - o[0] * .15, u[1] - o[1] * .15), (v[0] - o[0] * .15, v[1] - o[1] * .15)
                m.poly("curb", [(*u, zu - .1), (*v, zv - .1), (*v, zv + KERB + .004), (*u, zu + KERB + .004)], (*o, 0))
                m.poly("curb", [(*u, zu + KERB + .004), (*v, zv + KERB + .004), (*iv, zv + KERB + .004), (*iu, zu + KERB + .004)], UP)
    lawn, grass = Green(a), 0.0
    for k in keys:
        if want(k):
            for q in lawn.mesh(k[0], k[1], P.CELL):
                grass += abs(P.area(q))
                near = lambda v, c: min(max(v, c * P.CELL), (c + 1) * P.CELL - 1e-7)
                q3 = [(x, y, surf(near(x, k[0]), near(y, k[1])) + KERB + .03) for x, y in q]
                for i in range(1, len(q3) - 1):
                    G[k].poly("grass", [q3[0], q3[i], q3[i + 1]], UP)
    print("lawns %.0f m2" % grass)
    roofs = bad = 0
    for k in keys:
        if not want(k):
            continue
        m = S[k]
        for b in json.load(open(os.path.join(plan, "cell_%d_%d.json" % k)))["shells"]:
            r = [tuple(p) for p in b["ring"]]
            top, brick = b["z"] + b["h"], b["brick"]
            rz = top - 0.6
            plain = {(tuple(p), tuple(q)) for p, q in b["plain"]}
            for i in range(len(r)):
                p, q = r[i], r[(i + 1) % len(r)]
                w = math.dist(p, q)
                o = ((q[1] - p[1]) / w, -(q[0] - p[0]) / w)
                wl = Wall(m, p, q, o)
                wl.rect(brick, 0, w, b["foot"], top if (p, q) in plain else b["z"])
                Wall(m, p, q, (-o[0], -o[1])).rect(brick, 0, w, rz, top)
            for h in b["holes"]:
                if len(h) > 2:
                    h = h if P.area(h) < 0 else h[::-1]
                    for i in range(len(h)):
                        p, q = h[i], h[(i + 1) % len(h)]
                        w = math.dist(p, q)
                        Wall(m, p, q, ((q[1] - p[1]) / w, -(q[0] - p[0]) / w)).rect(brick, 0, w, b["foot"], top)
            ts = triangulate(r)
            roofs += 1
            if ts is None:
                bad += 1
                continue
            for t in ts:
                m.poly("roof", [(p[0], p[1], rz) for p in t], UP)
    size = tris = 0
    for tag, D in (("G", G), ("S", S)):
        for k, m in D.items():
            f = os.path.join(out, "SM_%s_%d_%d.obj" % (tag, *k))
            m.save(f)
            size += os.path.getsize(f)
            tris += m.count
    print("cells %d | triangles %d | files %.1f MB" % (len(G), tris, size / 1e6))
    print("pavement area built %.0f m2 | stuck pieces %d | roofs %d, failed %d" % (walk, stuck, roofs, bad))


if __name__ == "__main__":
    main()
