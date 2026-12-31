"""Play one full repeat of the traffic and list cars that touch. With --drop, take those cars out and save."""
import bisect
import collections
import json
import math
import sys

d = json.load(open("D:/EscapeNewYork/SourceData/areas/%s/traffic.json" % sys.argv[1]))
C, st = d["cycle"], d["step"]
SHORT, LONG = (-1.5, 0, 1.5), (-4.9, -3.3, -1.65, 0, 1.65, 3.3, 4.9)      # a car and a bus as rows of circles
hits, drop = collections.Counter(), set()
where = {}


def spot(l, s):
    i = min(len(l["cum"]) - 2, max(0, bisect.bisect_right(l["cum"], s) - 1))
    p, q = l["points"][i], l["points"][i + 1]
    w = max(.01, l["cum"][i + 1] - l["cum"][i])
    f = min(1, (s - l["cum"][i]) / w)
    return p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, (q[0] - p[0]) / w, (q[1] - p[1]) / w


for l in d["lanes"]:
    l["cum"] = [0.0]
    for p, q in zip(l["points"], l["points"][1:]):
        l["cum"].append(l["cum"][-1] + math.dist(p[:2], q[:2]))
for k in range(int(C / st)):
    t, at = k * st, []
    for n, l in enumerate(d["lanes"]):
        for qi, q in enumerate(l["cars"]):
            for c in range(q["copies"]):
                i = ((t - q["t0"]) % C + c * C) / st
                if i < len(q["log"]) - 1:
                    s = q["log"][int(i)] + (q["log"][int(i) + 1] - q["log"][int(i)]) * (i % 1)
                    x, y, tx, ty = spot(l, s)
                    at.append((n, x, y, tx, ty, qi, "bus" in q, l["kind"] == "bike"))
    near = collections.defaultdict(list)             # only neighbours are compared
    for a in at:
        gx, gy = int(a[1] // 16), int(a[2] // 16)
        for b in [b for u in (-1, 0, 1) for v in (-1, 0, 1) for b in near.get((gx + u, gy + v), ())]:
            if math.hypot(a[1] - b[1], a[2] - b[2]) > 5 + 4 * (a[6] + b[6]):
                continue
            ca = [(a[1] + a[3] * o, a[2] + a[4] * o) for o in (LONG if a[6] else SHORT)]
            cb = [(b[1] + b[3] * o, b[2] + b[4] * o) for o in (LONG if b[6] else SHORT)]
            if min(math.dist(p, q) for p in ca for q in cb) < (.7 if a[7] and b[7] else 1.2 if a[7] or b[7] else 1.75):
                key = tuple(sorted((d["lanes"][a[0]]["name"], d["lanes"][b[0]]["name"])))
                hits[key] += 1
                v = b if (a[6] or a[7]) and not (b[6] or b[7]) else a    # buses and cyclists stay, the car goes
                drop.add((v[0], v[5]))
                where[key] = (round(a[1]), round(a[2]))
        near[gx, gy].append(a)
print({" / ".join(k): (v, where[k]) for k, v in hits.items()} or "no cars touch")
if drop and "--drop" in sys.argv:
    for n, l in enumerate(d["lanes"]):
        l["cars"] = [q for i, q in enumerate(l["cars"]) if (n, i) not in drop]
        l.pop("cum")
    d["lanes"] = [l for l in d["lanes"] if l["cars"]]
    json.dump(d, open("D:/EscapeNewYork/SourceData/areas/%s/traffic.json" % sys.argv[1], "w"), separators=(",", ":"))
    print("took out %d of the cars, left %d" % (len(drop), sum(q["copies"] for l in d["lanes"] for q in l["cars"])))
