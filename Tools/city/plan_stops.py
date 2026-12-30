"""Write Saved/perf.json as a set of camera stops for a visual check: riverside spots, parks and streets.

    python -I plan_stops.py <newest area> "x,y,yaw" ...      or "shore:x,y" for the shoreline point nearest to x, y
Frames: every stop holds 5 seconds; the camera jumps quickly between them.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from shore import Shore

a, out = P.Area(sys.argv[1]), []
s = Shore(a)
for w in sys.argv[2:]:
    if w.startswith("shore:"):
        x, y = map(float, w[6:].split(","))
        p, q = min(((p, q) for r, _ in s.islands for p, q in zip(r, r[1:] + r[:1])), key=lambda e: math.dist(e[0], (x, y)))
        d = math.dist(p, q)
        o = ((q[1] - p[1]) / d, -(q[0] - p[0]) / d)
        if not s.land(p[0] + o[0] * 2, p[1] + o[1] * 2):
            o = (-o[0], -o[1])                       # inland
        x, y = p[0] + o[0] * 7, p[1] + o[1] * 7
        yaw = math.degrees(math.atan2(-o[1], -o[0]))
        spots = [(x, y, yaw), (x, y, yaw + 65)]
    else:
        spots = [tuple(map(float, w.split(",")))]
    for x, y, yaw in spots:
        yaw = (yaw + 180) % 360 - 180
        out.append([round(x, 2), round(y, 2), round(a.ground.at(x, y) - a.z0 + 2.2, 2), round(yaw, 1), 5.0])
json.dump(dict(speed=400.0, points=out), open(os.path.join(HERE, "..", "..", "Saved", "perf.json"), "w"))
t = 0.0
for i, p in enumerate(out):
    if i:
        t += math.dist(p[:2], out[i - 1][:2]) / 400.0 + abs(p[3] - out[i - 1][3]) / 60.0
    print("stop %d at %.1f to %.1f s: %s" % (i, t, t + 5, p))
    t += 5
