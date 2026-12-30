"""Play one full repeat of the traffic and list cars from different lanes that touch."""
import bisect
import collections
import json
import math
import sys

d = json.load(open("D:/EscapeNewYork/SourceData/areas/%s/traffic.json" % sys.argv[1]))
C, st = d["cycle"], d["step"]
hits = collections.Counter()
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
        for q in l["cars"]:
            for c in range(q["copies"]):
                i = ((t - q["t0"]) % C + c * C) / st
                if i < len(q["log"]) - 1:
                    s = q["log"][int(i)] + (q["log"][int(i) + 1] - q["log"][int(i)]) * (i % 1)
                    x, y, tx, ty = spot(l, s)
                    at.append((n, x, y, tx, ty))
    for i, a in enumerate(at):
        for b in at[:i]:
            if math.hypot(a[1] - b[1], a[2] - b[2]) > 5:
                continue
            ca = [(a[1] + a[3] * o, a[2] + a[4] * o) for o in (-1.5, 0, 1.5)]
            cb = [(b[1] + b[3] * o, b[2] + b[4] * o) for o in (-1.5, 0, 1.5)]
            if min(math.dist(p, q) for p in ca for q in cb) < 1.75:
                key = tuple(sorted((d["lanes"][a[0]]["name"], d["lanes"][b[0]]["name"])))
                hits[key] += 1
                where[key] = (round(a[1]), round(a[2]))
print({" / ".join(k): (v, where[k]) for k, v in hits.items()} or "no cars touch")