"""Take out street lamps, trees and hydrants that the street data puts right against a building front (after plan_props.py).

Nobody plants a tree 60 cm from a shop window, and a lamp there hides its sign.
"""
import collections
import glob
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/"
KIND, NEAR = ("lamp", "hydrant", "tree"), 1.2
for area in sorted(os.listdir(ROOT + "SourceData/areas")):
    files = glob.glob(ROOT + "SourceData/areas/%s/plan/cell_*.json" % area)
    cells, walls = {f: json.load(open(f)) for f in files}, collections.defaultdict(list)
    for d in cells.values():
        for q in d["parts"]:
            if q[0].startswith(("panel", "shop", "wall")) and q[4] < 3:
                walls[int(q[2] // 4), int(q[3] // 4)].append(q)

    def against(p):
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for q in walls.get((int(p[1] // 4) + i, int(p[2] // 4) + j), ()):
                    w, dx, dy = math.radians(q[5]), p[1] - q[2], p[2] - q[3]
                    if abs(dx * math.cos(w) + dy * math.sin(w)) < max(1.2, q[6] * .6) and abs(dy * math.cos(w) - dx * math.sin(w)) < NEAR:
                        return True
        return False

    gone = collections.Counter()
    for f, d in cells.items():
        keep = [p for p in d.get("props", []) if not (p[0].startswith(KIND) and against(p))]
        if len(keep) < len(d.get("props", [])):
            gone["things"] += len(d["props"]) - len(keep)
            gone["blocks"] += 1
            d["props"] = keep
            json.dump(d, open(f + ".new", "w"))
            os.replace(f + ".new", f)
    print(area, dict(gone))
