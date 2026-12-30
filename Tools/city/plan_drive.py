"""Write Saved/perf.json: a camera drive along named roads, turning from each into the next where they meet.

    python -I plan_drive.py <area> <start x> <start y> <metres per second> "1st Avenue" "Allen Street" ...
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from traffic import ways


def dense(g):
    out = []
    for p, q in zip(g, g[1:]):
        n = max(1, int(math.dist(p, q) / 6))
        out += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n)]
    return out + [g[-1]]


def main():
    a, at, speed, names = P.Area(sys.argv[1]), (float(sys.argv[2]), float(sys.argv[3])), float(sys.argv[4]), sys.argv[5:]
    pts = {}
    for (n, _), gs in ways(a).items():
        if n in names:
            pts.setdefault(n, []).extend(p for g in gs for p in dense(g))
    path = []
    for i, n in enumerate(names):
        nxt = pts[names[i + 1]] if i + 1 < len(names) else None
        end = min((math.dist(p, q), p) for p in pts[n] for q in nxt)[1] if nxt else max((math.dist(p, at), p) for p in pts[n])[1]
        # walk from road point to road point, always closer to the end
        cur = min(pts[n], key=lambda p: math.dist(p, at))
        path.append(cur)
        while math.dist(cur, end) > 8:
            c = [p for p in pts[n] if 4 < math.dist(p, cur) < 60 and math.dist(p, end) < math.dist(cur, end) - 2]
            if not c:
                print("gap on", n, "at", [round(v) for v in cur], "%.0f m before the end" % math.dist(cur, end))
                break
            cur = min(c, key=lambda p: math.dist(p, cur))
            path.append(cur)
        at = path[-1]
    path = [p for i, p in enumerate(path) if not i or math.dist(p, path[i - 1]) > 3]
    out, was = [], None
    for i, p in enumerate(path):
        u, v = path[max(0, i - 1)], path[min(len(path) - 1, i + 2)]
        yaw = math.degrees(math.atan2(v[1] - u[1], v[0] - u[0]))
        while was is not None and yaw - was > 180:
            yaw -= 360
        while was is not None and yaw - was < -180:
            yaw += 360
        was = yaw
        out.append([round(p[0], 2), round(p[1], 2), round(a.ground.at(*p) - a.z0 + 1.75, 2), round(yaw, 1)])
    json.dump(dict(speed=speed, points=out), open(os.path.join(HERE, "..", "..", "Saved", "perf.json"), "w"))
    print("%d points, %.0f m, from %s to %s" % (len(out), sum(math.dist(p[:2], q[:2]) for p, q in zip(out, out[1:])), out[0][:2], out[-1][:2]))


main()