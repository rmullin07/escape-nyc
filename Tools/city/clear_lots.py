"""Take the generated building off the plot of every landmark that stands in a finished neighbourhood.

    python -I clear_lots.py [--save]

Changes SourceData/areas/<name>/plan/cell_*.json of the area that placed the cell last (a copy goes to Saved/plan_before_landmarks) and lists
the cells to import and place again in Saved/landmark_<name>.txt. plan_area.py leaves these buildings out when it plans again.
"""
import json
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
AREAS = [a["name"] for a in json.load(open(os.path.join(HERE, "areas.json"))) if not a["name"].startswith("seam_")]


def near(p, r, d):
    c = False
    for (x, y), (u, v) in zip(r, r[1:] + r[:1]):
        if (y > p[1]) != (v > p[1]) and p[0] < (u - x) * (p[1] - y) / (v - y) + x:
            c = not c
        w = (u - x) ** 2 + (v - y) ** 2 or 1
        f = max(0, min(1, ((p[0] - x) * (u - x) + (p[1] - y) * (v - y)) / w))
        if math.hypot(p[0] - x - (u - x) * f, p[1] - y - (v - y) * f) < d:
            return True
    return c


sys.path.insert(0, HERE)
from make_landmarks import T
L = json.load(open(os.path.join(ROOT, "SourceAssets", "Landmarks", "landmarks.json")))
ring, todo = {n: e["ring"] for n, e in T.items()}, {}
for n, e in L.items():
    if n not in ring:
        continue
    r = ring[n]
    for k in {"%d_%d" % (math.floor(x / 128 + u), math.floor(y / 128 + v)) for x, y in r + [e["at"]] for u in (-.1, 0, .1) for v in (-.1, 0, .1)}:
        a = [a for a in AREAS if os.path.exists(os.path.join(ROOT, "Saved", "placed_%s.txt" % a)) and k in open(os.path.join(ROOT, "Saved", "placed_%s.txt" % a)).read().split()]
        if not a:                            # planned, but not in the map yet
            a = [a for a in AREAS if os.path.exists(os.path.join(ROOT, "SourceData", "areas", a, "plan", "cell_%s.json" % k))]
        f = a and os.path.join(ROOT, "SourceData", "areas", a[-1], "plan", "cell_%s.json" % k)
        if not a or not os.path.exists(f):
            continue
        d = json.load(open(f))
        s = [q for q in d["shells"] if str(q["bin"]) != str(e["bin"])]
        # parts of other buildings stay: a part goes when it touches this plot and no other building is nearer
        others = [q["ring"] for q in s]
        gone = [q for q in d["parts"] if near(q[2:4], r, 1.6) and not any(near(q[2:4], o, .25) for o in others)] if len(s) < len(d["shells"]) or k == "%d_%d" % tuple(math.floor(v / 128) for v in e["at"]) else [q for q in d["parts"] if near(q[2:4], r, .4) and not any(near(q[2:4], o, .4) for o in others)]
        if len(s) == len(d["shells"]) and not gone:
            continue
        print("%-12s %-8s %s: %d buildings and %d parts off" % (n, k, a[-1], len(d["shells"]) - len(s), len(gone)))
        todo.setdefault(a[-1], set()).add(k)
        if "--save" in sys.argv:
            keep = os.path.join(ROOT, "Saved", "plan_before_landmarks", a[-1])
            os.makedirs(keep, exist_ok=True)
            if not os.path.exists(os.path.join(keep, os.path.basename(f))):
                shutil.copy(f, keep)
            ids = {id(q) for q in gone}
            d["shells"], d["parts"] = s, [q for q in d["parts"] if id(q) not in ids]
            json.dump(d, open(f, "w"), separators=(",", ":"))
if "--save" in sys.argv:
    for a, c in todo.items():
        f = os.path.join(ROOT, "Saved", "landmark_%s.txt" % a)
        c |= set(open(f).read().split()) if os.path.exists(f) else set()
        open(f, "w").write("\n".join(sorted(c)) + "\n")
