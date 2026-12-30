"""Moving traffic: real street directions, one shared signal clock, safe gaps.

    python -I traffic.py <area> [i0 i1 j0 j1]

Cars drive straight along their street or avenue across the finished cells. Each lane is
simulated until it repeats every signal cycle, so the game only has to look up where a car
is at a given second. Streets and avenues never have green together, so paths cannot cross.
Writes SourceData/areas/<area>/traffic.json.
"""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P

ROADS = {"primary", "secondary", "tertiary", "residential", "unclassified", "trunk"}
CYCLE, STEP = 90.0, 0.5
GREEN = {"avenue": (0.0, 43.0), "street": (51.0, 77.0)}     # seconds of the cycle; the rest is yellow and all-red
WIDE = {"avenue": 10.0, "street": 5.0}                      # half road width


def thin(p, tol=0.05):
    """Drop points of an open 3D path that lie within tol of the straight line between their neighbours."""
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    d = [v - u for u, v in zip(a, b)]
    n = sum(v * v for v in d) or 1e-9
    far, at = 0.0, 0
    for i in range(1, len(p) - 1):
        s = max(0, min(1, sum((v - u) * w for u, v, w in zip(a, p[i], d)) / n))
        e = math.dist(p[i], [u + w * s for u, w in zip(a, d)])
        if e > far:
            far, at = e, i
    return [a, b] if far < tol else thin(p[:at + 1], tol)[:-1] + thin(p[at:], tol)


def meet(p, q, o):
    """True where segment pq crosses polyline o."""
    side = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return any(side(p, q, u) * side(p, q, v) <= 0 and side(u, v, p) * side(u, v, q) <= 0 for u, v in zip(o, o[1:]))


def kind(l):
    return "street" if abs(l[-1][0] - l[0][0]) > abs(l[-1][1] - l[0][1]) else "avenue"


def ways(a):
    node = {e["id"]: a.loc(e["lon"], e["lat"]) for e in a.osm if e["type"] == "node"}
    out = collections.defaultdict(list)
    for e in a.osm:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("highway") not in ROADS or not t.get("name"):
            continue
        g = [a.loc(p["lon"], p["lat"]) for p in e["geometry"]] if e.get("geometry") else [node[n] for n in e.get("nodes", []) if n in node]
        if len(g) < 2:
            continue
        one = t.get("oneway")
        if one == "-1":
            g.reverse()
        out[(t["name"], one in ("yes", "-1", "1"))].append(g)
    return out


def join(parts):
    """Chain a street's pieces end to end in driving direction, nearest continuation first."""
    parts, lines = [list(p) for p in parts], []
    while parts:
        l = parts.pop(0)
        go = True
        while go:
            go = False
            for p in parts:
                if math.dist(l[-1], p[0]) < 1.5:
                    l, go = l + p[1:], True
                elif math.dist(p[-1], l[0]) < 1.5:
                    l, go = p + l[1:], True
                if go:
                    parts.remove(p)
                    break
        lines.append(l)
    return lines


def lines(a):
    """[(name, one way, driving-direction centre line)]; a two-way road gives one line each way."""
    out = []
    for (n, one), ps in ways(a).items():
        if not one:                                  # pieces may be drawn either way round
            ref = max(ps, key=lambda g: sum(math.dist(p, q) for p, q in zip(g, g[1:])))
            d = (ref[-1][0] - ref[0][0], ref[-1][1] - ref[0][1])
            ps = [g if (g[-1][0] - g[0][0]) * d[0] + (g[-1][1] - g[0][1]) * d[1] >= 0 else g[::-1] for g in ps]
        for l in join(ps):
            out.append((n, one, l))
            if not one:
                out.append((n, one, l[::-1]))
    return out


class Flow:
    """Which way cars face beside a kerb."""
    def __init__(self, a):
        self.g = collections.defaultdict(list)
        for n, one, l in lines(a):
            for p, q in zip(l, l[1:]):
                w = math.dist(p, q)
                for k in range(int(w / 6) + 1):
                    s = min(1.0, k * 6 / max(w, .01))
                    x, y = p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s
                    self.g[(math.floor(x / 20), math.floor(y / 20))].append((x, y, (q[0] - p[0]) / max(w, .01), (q[1] - p[1]) / max(w, .01), one))

    def at(self, x, y):
        i, j = math.floor(x / 20), math.floor(y / 20)
        best = None
        for m in (-1, 0, 1):
            for n in (-1, 0, 1):
                for px, py, tx, ty, one in self.g[(i + m, j + n)]:
                    if not one and (x - px) * -ty + (y - py) * tx < 0:
                        continue                     # keep right on two-way roads
                    d = math.hypot(px - x, py - y)
                    if best is None or d < best[0]:
                        best = (d, tx, ty)
        return best


def cut(l, box):
    """Longest run of the line inside the box, points every 4 m at most."""
    runs, cur = [], []
    for p, q in zip(l, l[1:]):
        n = max(1, int(math.dist(p, q) / 4))
        for k in range(n):
            s = (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)
            if box[0] < s[0] < box[1] and box[2] < s[1] < box[3]:
                cur.append(s)
            elif cur:
                runs.append(cur)
                cur = []
    runs.append(cur)
    return max(runs, key=len)


def simulate(length, stops, green, flow, vmax):
    """Car-following with signals. Returns distance samples for the cars of one settled cycle."""
    dt, cars, done, t, k = 0.1, [], [], 0.0, 0
    gap = CYCLE / flow
    while len(done) < flow * 16 and t < 9000:
        if t >= k * gap and (not cars or cars[-1]["s"] > 9):
            cars.append(dict(s=0.0, v=vmax * .7, n=k, log=[], t0=t))
            k += 1
        ph = t % CYCLE
        go = green[0] <= ph < green[1]
        for i, c in enumerate(cars):
            lead = cars[i - 1]["s"] - 5.6 - c["s"] if i else 1e9
            lv = cars[i - 1]["v"] if i else vmax
            a = 1 - (c["v"] / vmax) ** 4
            want = 2.2 + max(0, c["v"] * 1.3 + c["v"] * (c["v"] - lv) / (2 * math.sqrt(1.6 * 2.2)))
            a -= (want / max(.3, lead)) ** 2
            if not go:
                nxt = next((q - c["s"] for q in stops if q > c["s"] - .2), None)
                if nxt is not None and nxt >= c["v"] ** 2 / (2 * 3.4) - .3:
                    want = .6 + max(0, c["v"] * 1.1 + c["v"] ** 2 / (2 * math.sqrt(1.6 * 2.2)))
                    a = min(a, 1 - (c["v"] / vmax) ** 4 - (want / max(.25, nxt)) ** 2)
            c["a"] = max(-6.0, min(1.0, a)) * 1.6
        for c in cars:
            if round((t - c["t0"]) / dt) % round(STEP / dt) == 0:
                c["log"].append(round(c["s"], 2))
            c["v"] = max(0.0, c["v"] + c["a"] * dt)
            c["s"] += c["v"] * dt
        while cars and cars[0]["s"] > length:
            done.append(cars.pop(0))
        t += dt
    last, prev = done[-2 * flow:-flow], done[-3 * flow:-2 * flow]
    drift = max((abs(p - q) for a, b in zip(last, prev) for p, q in zip(a["log"], b["log"])), default=99)
    return last, drift


def main():
    a = P.Area(sys.argv[1])
    c = [int(v) for v in sys.argv[2:6]] or [-3, 2, -2, 1]
    box = (c[0] * 128 + 2, (c[1] + 1) * 128 - 2, c[2] * 128 + 2, (c[3] + 1) * 128 - 2)
    al = [(n, one, cut(l, box)) for n, one, l in lines(a)]
    al = [(n, one, l) for n, one, l in al if len(l) > 40]
    trimmed = []
    for n, one, l in al:                             # stop short of the road a street ends at or starts from
        for m, _, o in al:
            if m != n and kind(o) != kind(l):
                for _ in range(2):
                    d = min(math.dist(l[-1], q) for q in o)
                    while len(l) > 12 and d < 13:
                        l = l[:-1]
                        d = min(math.dist(l[-1], q) for q in o)
                    l = l[::-1]
        trimmed.append((n, one, l))
    al = [t for t in trimmed if len(t[2]) > 40 and t[0] not in ("Stuyvesant Street", "Lafayette Street")]
    z = lambda x, y: a.ground.at(x, y) - a.z0
    out, worst = [], 0.0
    for n, one, l in al:
        kd = kind(l)
        for off in ([0.0] if one and kd == "street" else [-1.75, 1.75] if one else [1.9]):
            pts = []
            for i, p in enumerate(l):
                q0, q1 = l[max(0, i - 1)], l[min(len(l) - 1, i + 1)]
                w = math.dist(q0, q1)
                pts.append((p[0] - (q1[1] - q0[1]) / w * off, p[1] + (q1[0] - q0[0]) / w * off))
            cum = [0.0]
            for p, q in zip(pts, pts[1:]):
                cum.append(cum[-1] + math.dist(p, q))
            stops = []
            for m, _, o in al:
                if m == n or kind(o) == kd:
                    continue
                for i, p in enumerate(pts[:-1]):
                    if meet(p, pts[i + 1], o):
                        s = cum[i] - WIDE[kind(o)] - 3.5
                        if s > 6 and all(abs(s - q) > 15 for q in stops):
                            stops.append(s)
                        break
            stops.sort()
            flow = 3 if kd == "street" else 6 if one else 4
            cars, drift = simulate(cum[-1], stops, GREEN[kd], flow, 8.5 if kd == "street" else 11.0)
            worst = max(worst, drift)
            keep = thin([(x, y, z(x, y)) for x, y in pts])
            out.append(dict(name=n, kind=kd, length=round(cum[-1], 1), stops=[round(s, 1) for s in stops], points=[[round(v, 2) for v in q] for q in keep],
                            cars=[dict(t0=round(q["t0"] % CYCLE, 2), log=q["log"], copies=math.ceil(len(q["log"]) * STEP / CYCLE)) for q in cars]))
            print("%-18s %-6s %4.0f m, %d signals, %d cars, drift %.2f m, crossing takes %.0f s" % (n, kd, cum[-1], len(stops), sum(q["copies"] for q in out[-1]["cars"]), drift, len(cars[0]["log"]) * STEP))
    json.dump(dict(cycle=CYCLE, step=STEP, green=GREEN, lanes=out), open(os.path.join(a.src, "traffic.json"), "w"), separators=(",", ":"))
    print("lanes %d, cars %d, largest drift between cycles %.2f m" % (len(out), sum(q["copies"] for l in out for q in l["cars"]), worst))


if __name__ == "__main__":
    main()