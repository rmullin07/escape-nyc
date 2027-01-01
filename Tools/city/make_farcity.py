"""The far city: what stands between the streets nearby and the towers on the skyline. From a roof the city ended after a few blocks.

    python -I make_farcity.py

All lower buildings of Manhattan (fetch_lowrise.py) as plain boxes with drawn windows, and the ground under them. Both are always there. The
boxes stand 0.8 m inside the true walls and 0.9 m below the true roofs, and the ground lies 1.2 m below the true ground, so wherever the
detailed city is loaded it hides them. Writes SourceAssets/Landmarks/far_<i>_<j>.obj for squares of 1024 m, and farcity.json.
"""
import collections
import glob
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as PA
from fetch_towers import inside
from green import Segs
from make_landmarks import ROOT, area, cap, shrink
from make_skyline import SIZE, block, foot, level, rooms, scaled, simple
from meshlib import UP, Mesh
from shore import Shore

STEP = 32.0
PARK = [(40.7681, -73.9819), (40.8006, -73.9581), (40.7968, -73.9492), (40.7644, -73.9730)]      # Central Park
NORTH = 40.786


def main():
    low, tall = (json.load(open(os.path.join(ROOT, "SourceData", f))) for f in ("lowrise.json", "towers.json"))
    for e, z in zip(low + tall, level([(*e[4][0], e[2]) for e in low] + [(*e["at"], e["ground"]) for e in tall])):
        e.__setitem__(2, z) if isinstance(e, list) else e.update(ground=z)
    a = PA.Area("midtown_east")                      # knows the ground of every neighbourhood that is finished
    shore, out = Shore(a), os.path.join(ROOT, "SourceAssets", "Landmarks")
    for f in glob.glob(os.path.join(out, "far_*.obj")):
        os.remove(f)
    walked = set()
    for f in glob.glob(os.path.join(ROOT, "Saved", "placed_*.txt")):
        walked |= set(open(f).read().split())
    cell = lambda x, y: "%d_%d" % (math.floor(x / 128), math.floor(y / 128))
    marks = [e for e in tall if "name" in e]
    have, open_rooms = {str(e["bin"]) for e in tall}, rooms()
    meshes, n, skipped = {}, 0, 0
    for bin_, year, z, h, ring in low:
        x, y = (sum(p[i] for p in ring) / len(ring) for i in (0, 1))
        if str(bin_) in have or any(math.dist((x, y), e["at"]) < 150 and inside((x, y), e["ring"]) for e in marks):
            skipped += 1
            continue
        c = (math.floor(x / SIZE), math.floor(y / SIZE))
        m, ox, oy, rnd = meshes.setdefault(c, Mesh()), (c[0] + .5) * SIZE, (c[1] + .5) * SIZE, random.Random(str(bin_))
        r0 = simple([(p[0] - ox, p[1] - oy) for p in ring], .9)
        if len(r0) < 3:
            continue
        r0 = r0 if area(r0) > 0 else r0[::-1]
        r = shrink(r0, .8)
        if area(r) < .35 * area(r0) or area(r) < 12 or area(r) > area(r0):
            continue
        year = year or rnd.choice((1900, 1920, 1965))
        mat = rnd.choice(("sk_brick", "sk_brick", "sk_brick2", "sk_brick3", "sk_brick3", "sk_stone2", "sk_tan", "sk_tan2")) if year < 1950 else rnd.choice(("sk_brick2", "sk_white2", "sk_concrete", "sk_tan", "sk_dark"))
        near = cell(x, y) in walked
        z0, top = z - 2.0, z + h - .9
        if near:                                     # shop windows and stoops need their room
            z0 = z + min(5.5, h * .5)
            if not any(math.dist((x, y), q) < 16 for q in open_rooms):
                foot(m, r0, z - 1.5, z0)
        block(m, mat, r, z0, top)
        if area(r) > 90 and h > 9 and rnd.random() < .6:       # the stairs to the roof
            u, v, s = rnd.uniform(-.15, .15), rnd.uniform(-.15, .15), 1.6
            cx, cy = (sum(p[i] for p in r) / len(r) for i in (0, 1))
            q = [(cx + u * 9 + i * s, cy + v * 9 + j * s) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            block(m, "sk_plant", q, top - .1, top + 1.7)
        n += 1
    # the ground: heights from the finished neighbourhoods, elsewhere from what each building says about its own
    far = PA.Ground([(sum(p[0] for p in e[4]) / len(e[4]), sum(p[1] for p in e[4]) / len(e[4]), e[2]) for e in low] + [(*e["at"], e["ground"]) for e in tall])
    park, top_edge = [a.loc(lon, lat) for lat, lon in PARK], a.loc(-73.97, NORTH)[1] + 60
    memo = {}

    def z(i, j):
        if (i, j) not in memo:
            x, y = i * STEP, j * STEP
            v = far.at(x, y)
            if cell(x, y) in walked:                 # never above the true ground, not even between two corners
                v = min(a.ground.at(x + u, y + w) - a.z0 for u in (-16, 0, 16) for w in (-16, 0, 16))
            memo[i, j] = v - 1.2
        return memo[i, j]
    land, green = {}, 0
    walls = Segs()                                   # open ground is grass, what lies between buildings is street
    for r in [e[4] for e in low] + [e["ring"] for e in tall]:
        for p, q in zip(r, r[1:] + r[:1]):
            walls.add(p, q)
    on = lambda i, j: land.setdefault((i, j), shore.land(i * STEP, j * STEP))
    xs = [p[0] for e in low for p in e[4]]
    ys = [p[1] for e in low for p in e[4]]
    for i in range(math.floor(min(xs) / STEP) - 2, math.ceil(max(xs) / STEP) + 2):
        for j in range(math.floor(max(min(ys), top_edge) / STEP) - 2, math.ceil(max(ys) / STEP) + 2):
            x, y = (i + .5) * STEP, (j + .5) * STEP
            dry = [on(i + u, j + v) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
            if not all(dry):                         # the bank, in steps of 4 m
                if not any(dry) and not shore.land(x, y):
                    continue
                c, k, hs = (math.floor(x / SIZE), math.floor(y / SIZE)), 8, [z(i + u, j + v) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                m, ox, oy = meshes.setdefault(c, Mesh()), (c[0] + .5) * SIZE, (c[1] + .5) * SIZE
                at = lambda u, v: ((i + u) * STEP - ox, (j + v) * STEP - oy, (hs[0] * (1 - u) + hs[1] * u) * (1 - v) + (hs[3] * (1 - u) + hs[2] * u) * v)
                for s in range(k):
                    for t in range(k):
                        if shore.land((i + (s + .5) / k) * STEP, (j + (t + .5) / k) * STEP):
                            q = [at((s + u) / k, (t + v) / k) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                            m.poly("sk_ground", q[:3], UP), m.poly("sk_ground", [q[0], q[2], q[3]], UP)
                continue
            c = (math.floor(x / SIZE), math.floor(y / SIZE))
            m, ox, oy = meshes.setdefault(c, Mesh()), (c[0] + .5) * SIZE, (c[1] + .5) * SIZE
            p = [((i + u) * STEP - ox, (j + v) * STEP - oy, z(i + u, j + v)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
            s = "sk_lawn" if all(walls.dist(x + u, y + v, 16.0) > 15.9 for u, v in ((0, 0), (13, 0), (-13, 0), (0, 13), (0, -13))) else "sk_ground"
            m.poly(s, p[:3], UP), m.poly(s, [p[0], p[2], p[3]], UP)
            if inside((x, y), park):
                green += 1                           # tree tops, a rolling roof of leaves with clearings
                bump = lambda u, v: 1.5 + 11 * max(0, math.sin(u * .061 + 1.3 * math.sin(v * .037)) * math.sin(v * .053 + 1.7 * math.sin(u * .029)) + .55) + 3.2 * math.sin(u * 1.1 + v * .7) * math.sin(v * .9 - u * .4)
                k = 4
                for s in range(k):
                    for t in range(k):
                        q = [((i + (s + u) / k) * STEP, (j + (t + v) / k) * STEP) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                        w = [(px - ox, py - oy, z(i, j) + max(.4, bump(px, py))) for px, py in q]
                        m.poly("sk_trees", w[:3], UP), m.poly("sk_trees", [w[0], w[2], w[3]], UP)
    facts = {}
    for c, m in sorted(meshes.items()):
        k = "far_%d_%d" % c
        m.save(os.path.join(out, k + ".obj"))
        facts[k] = dict(at=[(c[0] + .5) * SIZE, (c[1] + .5) * SIZE], mats=sorted(m.faces), triangles=m.count)
    json.dump(facts, open(os.path.join(out, "farcity.json"), "w"), indent=1)
    print("%d low buildings, %d left out, %d squares of park, %d meshes, %d triangles" % (n, skipped, green, len(meshes), sum(m.count for m in meshes.values())))


if __name__ == "__main__":
    main()
