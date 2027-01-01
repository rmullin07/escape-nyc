"""The skyline: every real building of 60 m and more south of 77th Street as a light shape that is always there.

    python -I make_skyline.py

From SourceData/towers.json (fetch_towers.py). The shapes stand 0.8 m inside the true walls and 0.6 m below the true roofs: in the
neighbourhoods that can be walked the detailed buildings hide them, and when those are not loaded the city still looks whole. Landmarks are
left out, they have their own models. Older towers step back towards the top, as the 1916 law asked; newer ones are glass or concrete.
Texture coordinates are metres along and up the wall: the materials draw the windows. Writes SourceAssets/Landmarks/sky_<i>_<j>.obj, one for
each square of 1024 m, and skyline.json.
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
from make_landmarks import ROOT, Run, area, cap, rect, runs, shrink
from meshlib import Mesh

SIZE = 1024.0


def simple(r, tol=.6):
    """Drop corners that hardly change the outline."""
    r = [p for p, q in zip(r, r[1:] + r[:1]) if math.dist(p, q) > .5]
    go = True
    while go and len(r) > 4:
        go = False
        for i in range(len(r)):
            a, b, c = r[i - 1], r[i], r[(i + 1) % len(r)]
            w = math.dist(a, c) or 1
            if abs((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / w < tol:
                r.pop(i)
                go = True
                break
    return r


def scaled(r, f):
    x0, x1, y0, y1 = min(p[0] for p in r), max(p[0] for p in r), min(p[1] for p in r), max(p[1] for p in r)
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    return [(x + (p[0] - x) * f, y + (p[1] - y) * f) for p in r]


def block(m, mat, r, z0, z1):
    for a, b in zip(r, r[1:] + r[:1]):
        w = Run([a, b])
        w.quad(m, mat, 0, w.w, z0, z1)
    cap(m, "sk_roof", r, z1)


def rooms():
    """Where people can walk into a building: nothing may stand inside."""
    out = []
    for f in glob.glob(os.path.join(ROOT, "SourceData", "areas", "*", "rooms.json")):
        out += [((a + c) / 2, (b + d) / 2) for a, b, c, d in json.load(open(f))["rect"]]
    return out


def foot(m, r, z0, z1):
    """What stands on the ground below a shape that leaves room for shops and lobbies: set back from the street, so the shape does not float."""
    for d in (4.0, 2.6, 1.7):
        q = shrink(r, d)
        if area(q) > .3 * area(r) and area(q) < area(r) and all(math.dist(p, s) < d * 2.2 for p, s in zip(q, r)):
            for a, b in zip(q, q[1:] + q[:1]):
                w = Run([a, b])
                w.quad(m, "sk_foot", 0, w.w, z0, z1)
            return True
    return False


def level(rows, lim=6.0):
    """The city lists a few buildings tens of metres too high or too low: put those on the ground of their neighbours. rows: (x, y, ground)"""
    g = {}
    for x, y, z in rows:
        g.setdefault((math.floor(x / 100), math.floor(y / 100)), []).append(z)
    out = []
    for x, y, z in rows:
        i, j = math.floor(x / 100), math.floor(y / 100)
        v = sorted(q for a in (-1, 0, 1) for b in (-1, 0, 1) for q in g.get((i + a, j + b), ()))
        m = v[len(v) // 2]
        out.append(m if len(v) > 4 and abs(z - m) > lim else z)
    return out


def main():
    T = json.load(open(os.path.join(ROOT, "SourceData", "towers.json")))
    out = os.path.join(ROOT, "SourceAssets", "Landmarks")
    for f in glob.glob(os.path.join(out, "sky_*.obj")):
        os.remove(f)
    cells, kinds, n = {}, collections.Counter(), 0
    walked = set()
    for f in glob.glob(os.path.join(ROOT, "Saved", "placed_*.txt")):
        walked |= set(open(f).read().split())
    open_rooms = rooms()
    f = os.path.join(ROOT, "SourceData", "lowrise.json")
    low = json.load(open(f)) if os.path.exists(f) else []
    for e, z in zip(T, level([(*e["at"], e["ground"]) for e in T] + [(*e[4][0], e[2]) for e in low])):
        if "name" not in e:
            e["roof"], e["ground"] = e["roof"] + z - e["ground"], z
    for e in T:
        if "name" in e:
            continue
        rnd = random.Random(str(e["bin"]) + str(e["at"]))
        h, year = e["roof"] - e["ground"], int(float(e["year"] or 0)) or rnd.choice((1925, 1965))
        c = (math.floor(e["at"][0] / SIZE), math.floor(e["at"][1] / SIZE))
        ox, oy = (c[0] + .5) * SIZE, (c[1] + .5) * SIZE
        ring = simple([(x - ox, y - oy) for x, y in e["ring"]])
        if len(ring) < 3:
            continue
        ring = ring if area(ring) > 0 else ring[::-1]
        r = shrink(ring, .8)
        if area(r) < 60 or area(r) > area(ring):
            r = ring
        mat = rnd.choice(("sk_brick", "sk_brick2", "sk_brick3", "sk_stone", "sk_stone2", "sk_tan", "sk_tan2")) if year < 1945 else rnd.choice(("sk_concrete", "sk_brick2", "sk_dark", "sk_white", "sk_white2", "sk_tan")) if year < 1985 else rnd.choice(("sk_glass", "sk_glass2", "sk_blue", "sk_dark", "sk_tan2"))
        m = cells.setdefault(c, Mesh())
        z0, top = e["ground"] - 3.0, e["roof"] - .6
        if "%d_%d" % (math.floor(e["at"][0] / 128), math.floor(e["at"][1] / 128)) in walked:
            z0 = e["ground"] + 8.0                   # leaves room for shops and lobbies
            if not any(math.dist(e["at"], q) < 30 for q in open_rooms):
                foot(m, ring, e["ground"] - 1.5, z0)
        big = min(max(p[i] for p in r) - min(p[i] for p in r) for i in (0, 1)) > 20
        if year < 1961 and h > 75 and big:           # steps: the footprint low down, then narrower and narrower
            steps = [(.42, 1.0), (.62, .82), (.80, .66), (1.0, .50)] if h > 130 else [(.6, 1.0), (.8, .84), (1.0, .66)]
            z = z0
            for f, s in steps:
                z1 = e["ground"] + (top - e["ground"]) * f
                block(m, mat, scaled(r, s), z, z1)
                z = z1 - .3
        elif h > 110 and big and area(r) > 2600:     # a tower on a base
            block(m, mat, r, z0, e["ground"] + 28)
            block(m, mat, scaled(r, .74), e["ground"] + 27.7, top)
        else:
            block(m, mat, r, z0, top - (5 if h > 90 else 0))
            if h > 90:
                block(m, "sk_plant", scaled(r, .7), top - 5.3, top)
        if year < 1961 and rnd.random() < .5:        # a water tank on its legs
            x, y = [sum(p[i] for p in r) / len(r) for i in (0, 1)]
            block(m, "sk_plant", rect(x - 2, x + 2, y - 2, y + 2), top - .1, top + 6.5)
        kinds[mat] += 1
        n += 1
    facts = {}
    for c, m in sorted(cells.items()):
        k = "sky_%d_%d" % c
        m.save(os.path.join(out, k + ".obj"))
        facts[k] = dict(at=[(c[0] + .5) * SIZE, (c[1] + .5) * SIZE], mats=sorted(m.faces), triangles=m.count)
    json.dump(facts, open(os.path.join(out, "skyline.json"), "w"), indent=1)
    print("%d buildings in %d meshes, %d triangles, %s" % (n, len(cells), sum(m.count for m in cells.values()), dict(kinds)))


if __name__ == "__main__":
    main()
