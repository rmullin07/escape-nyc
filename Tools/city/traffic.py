"""Moving traffic: real street directions, one shared signal clock, safe gaps.

    python -I traffic.py <area>

Cars drive along streets and avenues across the finished cells (Saved/placed_<area>.txt), and some
turn from an avenue into a street once people have crossed. Each lane is
simulated until it repeats every signal cycle, so the game only has to look up where a car
is at a given second. Streets and avenues never have green together, so paths cannot cross.
Writes SourceData/areas/<area>/traffic.json.
"""
import bisect
import collections
import hashlib
import json
import math
import multiprocessing
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P

ROADS = {"primary", "secondary", "tertiary", "residential", "unclassified", "trunk"}
CYCLE, STEP = 90.0, 0.5
GREEN = {"avenue": (0.0, 43.0), "street": (51.0, 77.0)}     # seconds of the cycle; the rest is yellow and all-red
SKIP = ("Stuyvesant Street", "Lafayette Street", "14th Street Loop", "Wooster Street")     # odd angles that the simple signal plan cannot serve
BUSY = {"2nd Avenue": 10, "Saint Marks Place": 5}       # cars per lane and light cycle where the city should feel full
BUS = {"2nd Avenue": 3}                                 # which car of the right-hand lane is a bus, once in every light cycle
BUS_LENGTH, BUS_EVERY, BUS_WAIT = 12.2, 330.0, 11.0    # metres; metres between stops at least; seconds at a stop
BIKES, BIKE_OFF, MOVE_OVER = {"2nd Avenue": 4}, -5.97, .35      # cyclists per light cycle between the left lane and the parked cars; that lane keeps this much away from them
RIDERS = ("Saint Marks Place", "East 7th Street", "East 9th Street", "East 10th Street", "East 5th Street", "East 4th Street")      # one-way side streets where people cycle too (East 6th left out: a turning car at 2nd Avenue touches them), between the moving and the parked cars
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


def box(l):
    return min(p[0] for p in l), min(p[1] for p in l), max(p[0] for p in l), max(p[1] for p in l)


def apart(b, c):
    return b[0] > c[2] or c[0] > b[2] or b[1] > c[3] or c[1] > b[3]


def kind(l):
    return "street" if sum(abs(q[0] - p[0]) for p, q in zip(l, l[1:])) > sum(abs(q[1] - p[1]) for p, q in zip(l, l[1:])) else "avenue"


def ways(a):
    node = {e["id"]: a.loc(e["lon"], e["lat"]) for e in a.osm if e["type"] == "node"}
    out = collections.defaultdict(list)
    for e in a.osm:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("highway") not in ROADS or not t.get("name") or t.get("bridge", "no") != "no" or t.get("tunnel", "no") != "no" or "Bridge" in t["name"]:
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


def cut(l, cells):
    """Longest run of the line over finished cells, points every 4 m at most."""
    runs, cur, was = [], [], None
    for p, q in zip(l, l[1:]):
        w = math.dist(p, q)
        if w < .05:
            continue
        d = ((q[0] - p[0]) / w, (q[1] - p[1]) / w)
        if was and was[0] * d[0] + was[1] * d[1] < .3:    # the map joined both directions into a loop
            runs.append(cur)
            cur = []
        was = d
        n = max(1, int(w / 4))
        for k in range(n):
            s = (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)
            if (math.floor(s[0] / P.CELL), math.floor(s[1] / P.CELL)) in cells:
                cur.append(s)
            elif cur:
                runs.append(cur)
                cur = []
    runs.append(cur)
    return max(runs, key=len)


DT, SETTLE = 0.1, 14                                 # simulation step, cycles before the pattern is read


def steady(r):
    a, b, c = (r[k][1] for k in sorted(r)[-3:])
    return len(a) == len(b) == len(c) and max(map(abs, map(float.__sub__, a, c))) < .01 and max(map(abs, map(float.__sub__, b, c))) < .01


def simulate(length, stops, green, flow, vmax, turns=(), joins=(), bus=()):
    """Car-following with signals, run until every cycle is the same.

    turns: {car number in the cycle: (stop line, distance where it leaves the lane)}
    joins: [(second of the cycle, distance where it enters)] for cars that turned in
    bus: (car number in the cycle, (distances where it halts for passengers)); only that one car is longer
    Returns ({source: (second it starts, distances every DT)}, drift, joins that were blocked).
    """
    src = [(k * CYCLE / flow, 0.0, vmax * .7, dict(turns).get(k)) for k in range(flow)] + [(ph, s, TURN_V, None) for ph, s in joins]
    order = sorted(range(len(src)), key=lambda k: src[k][0])
    cars, runs, blocked, wait = [], collections.defaultdict(dict), set(), []
    for step in range(int(CYCLE * (SETTLE + 14) / DT)):
        t = step * DT
        ph, n = t % CYCLE, int(t // CYCLE + 1e-6)
        if step % round(CYCLE / DT) == 0 and n > 7 and len(runs) == len(src) and not wait and all(len(r) > 4 and steady(r) for r in runs.values()):
            break                                    # every cycle looks the same now
        wait += [(k, n) for k in order if abs(ph - round(src[k][0] / DT) * DT) < DT / 2]
        for w in wait[:]:
            k, m = w
            s0 = src[k][1]
            near = [c for c in cars if -9 - 4 * (k in bus[:1]) < c["s"] - s0 < 9 + 4 * c["bus"]]
            if near:
                if k >= flow and m >= 3:
                    blocked.add(k - flow)
                continue
            wait.remove(w)
            cars.append(dict(s=s0, v=src[k][2], k=k, m=m, log=[], t0=t, turn=src[k][3], bus=k in bus[:1], halts=list(bus[1]) if k in bus[:1] else [], stood=0.0))
            cars.sort(key=lambda c: -c["s"])
        go = green[0] <= ph < green[1]
        for i, c in enumerate(cars):
            lead = cars[i - 1]["s"] - 5.6 - (BUS_LENGTH - 4.7) / 2 * (cars[i - 1]["bus"] + c["bus"]) - c["s"] if i else 1e9
            lv = cars[i - 1]["v"] if i else vmax
            a = 1 - (c["v"] / vmax) ** 4
            want = 2.2 + max(0, c["v"] * 1.3 + c["v"] * (c["v"] - lv) / (2 * math.sqrt(1.6 * 2.2)))
            a -= (want / max(.3, lead)) ** 2
            if c["halts"]:                           # a bus stop is a stop line that opens after a while
                q = c["halts"][0]
                want = .6 + max(0, c["v"] * 1.1 + c["v"] ** 2 / (2 * math.sqrt(1.6 * 1.6)))
                a = min(a, 1 - (c["v"] / vmax) ** 4 - (want / max(.25, q - c["s"])) ** 2)
                if c["v"] < .25 and q - c["s"] < 2.5:
                    c["stood"] += DT
                    if c["stood"] >= BUS_WAIT:
                        c["halts"].pop(0)
                        c["stood"] = 0.0
            nxt = next((q - (BUS_LENGTH - 4.7) / 2 * c["bus"] for q in stops if q - (BUS_LENGTH - 4.7) / 2 * c["bus"] > c["s"] - .2), None)
            held = not go
            if c["turn"] and nxt is not None and abs(nxt - c["turn"][0]) < 1:
                held = not TURN_OK[0] <= ph < TURN_OK[1]     # people crossing go first
            if held and nxt is not None and nxt - c["s"] >= c["v"] ** 2 / (2 * 3.4) - .3:
                want = .6 + max(0, c["v"] * 1.1 + c["v"] ** 2 / (2 * math.sqrt(1.6 * 2.2)))
                a = min(a, 1 - (c["v"] / vmax) ** 4 - (want / max(.25, nxt - c["s"])) ** 2)
            c["a"] = max(-6.0, min(1.0, a)) * 1.6
            if c["turn"]:
                c["a"] = min(c["a"], (math.sqrt(TURN_V ** 2 + 3.2 * max(0, c["turn"][1] - c["s"])) - c["v"]) * 2)
        for c in cars[:]:
            c["log"].append(c["s"])
            c["v"] = max(0.0, c["v"] + c["a"] * DT)
            c["s"] += c["v"] * DT
            if c["s"] > (c["turn"][1] if c["turn"] else length):
                runs[c["k"]][c["m"]] = (c["t0"], c["log"])
                cars.remove(c)
    out, drift = {}, 0.0
    for k, r in runs.items():
        done = sorted(r)
        m = done[-3] if len(done) > 3 else done[-1]
        p, q = r[m], r.get(m - 1, (0, []))
        drift = max([drift, 99.0 if not q[1] or len(done) < 4 else 0.0] + [abs(u - v) for u, v in zip(p[1], q[1])])
        out[k] = p
    return out, drift, blocked


CACHE = os.path.join(HERE, "..", "..", "Saved", "traffic_cache")


def known(*job):
    """simulate(), remembered on disk: most roads stay the same when an area is added."""
    f = os.path.join(CACHE, hashlib.md5(repr((job, CYCLE, DT, SETTLE, TURN_V, TURN_OK, RULES)).encode()).hexdigest())
    if os.path.exists(f):
        with open(f, "rb") as h:
            return pickle.load(h)
    r = simulate(*job)
    with open("%s.%d" % (f, os.getpid()), "wb") as h:
        pickle.dump(r, h)
    os.replace("%s.%d" % (f, os.getpid()), f)
    return r


def avenue_job(job):
    return known(*job)


def street_job(job):
    """Try until every car fits. Returns runs, drift, cars a cycle, which joining cars stay, how many never fitted."""
    length, stops, flow, joins = job
    keep, lost = list(range(len(joins))), 0
    while True:
        runs, drift, bad = known(length, stops, GREEN["street"], flow, 8.5, (), [joins[i] for i in keep])
        if not bad and drift > .4 and (keep or flow > 2):          # more cars than the lights let through
            if keep:
                keep.pop()
            else:
                flow -= 1
            continue
        if not bad:
            return runs, drift, flow, keep, lost
        lost += len(bad)
        keep = [q for i, q in enumerate(keep) if i not in bad]


RULES = 1                                            # raise this number when simulate() itself changes
TURN_V, TURN_OK, BEFORE = 4.0, (14.5, 38.0), 8.0     # speed in the corner, when turning is allowed, arc size


def pack(t0, log):
    log = log[::round(STEP / DT)]
    return dict(t0=round(t0 % CYCLE, 2), log=[round(v, 2) for v in log], copies=math.ceil(len(log) * STEP / CYCLE))


def measure(p):
    cum = [0.0]
    for a, b in zip(p, p[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    return cum


def along(p, cum, s):
    i = max(0, min(len(p) - 2, bisect.bisect_right(cum, s) - 1))
    f = (s - cum[i]) / max(1e-6, cum[i + 1] - cum[i])
    return tuple(u + (v - u) * f for u, v in zip(p[i], p[i + 1]))


def main():
    a = P.Area(sys.argv[1])
    os.makedirs(CACHE, exist_ok=True)
    # traffic runs through all joined areas, so this plan replaces the neighbours' traffic
    names = P.placed(a.name) | {f[5:-5] for f in os.listdir(os.path.join(a.src, "plan")) if a.others and f.startswith("cell_")}
    for s in a.others:
        names |= P.placed(s)
    cells = {tuple(int(v) for v in l.split("_")) for l in names}
    al = [(n, one, cut(l, cells)) for n, one, l in lines(a)]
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
    al = [t for t in trimmed if len(t[2]) > 40 and t[0] not in SKIP]
    z = lambda x, y: a.ground.at(x, y) - a.z0
    curbs = P.Grid(8.0)
    for l in a.curb_lines:
        for p, q in zip(l, l[1:]):
            curbs.add_seg(p, q, 0)

    def width(l):
        w = []
        for p, q in list(zip(l, l[1:]))[::4]:
            d = math.dist(p, q) or 1
            o = (-(q[1] - p[1]) / d, (q[0] - p[0]) / d)
            r = [curbs.ray(p, (o[0] * s, o[1] * s), 20) for s in (-1, 1)]
            if None not in r:
                w.append(sum(r))
        return sorted(w)[len(w) // 2] if w else 0
    lanes = []
    for n, one, l in al:
        kd, wd = kind(l), width(l)
        if not one and 0 < wd < 8:                   # too narrow for two directions beside parked cars
            print("  left out, %.1f m wide and two-way: %s" % (wd, n))
            continue
        thin_road = one and (kd == "street" or wd < 11.5)
        offs = [0.0] if thin_road else [-4.95, -1.65, 1.65, 4.95] if one and n in BUSY and wd >= 17 else [-1.75, 1.75] if one else [1.9]
        for off in offs + ([BIKE_OFF] if n in BIKES and len(offs) == 4 else []):
            pts, bike = [], off == BIKE_OFF
            at = off + (MOVE_OVER if n in BIKES and off == offs[0] else 0)
            for i, p in enumerate(l):
                q0, q1 = l[max(0, i - 1)], l[min(len(l) - 1, i + 1)]
                w = math.dist(q0, q1) or 1
                pts.append((p[0] - (q1[1] - q0[1]) / w * at, p[1] + (q1[0] - q0[0]) / w * at))
            lanes.append(dict(bike=bike, n=n, one=one, kind=kd, off=off, edge=abs(off) == max(map(abs, offs)), p=pts, cum=measure(pts), joins=[], who=[], slow=thin_road or wd < 13))
    for l in lanes:
        l["box"] = box(l["p"])
    kinds, boxes = [kind(o) for _, _, o in al], [box(o) for _, _, o in al]
    for l in lanes:
        l["stops"], l["meet"] = [], []
        for (m, _, o), ko, bo in zip(al, kinds, boxes):
            if m == l["n"] or ko == l["kind"] or apart(l["box"], bo):
                continue
            for i, p in enumerate(l["p"][:-1]):
                if meet(p, l["p"][i + 1], o):
                    s = l["cum"][i] - WIDE[ko] - 8.0        # clear of the crosswalk
                    if s > 6 and all(abs(s - q) > 15 for q in l["stops"]):
                        l["stops"].append(s)
                    break
        l["stops"].sort()
    out, worst, turned = [], 0.0, 0

    def emit(name, kd, pts, cars):
        keep = thin([(x, y, z(x, y)) for x, y in pts])
        out.append(dict(name=name, kind=kd, length=round(measure(pts)[-1], 1), points=[[round(v, 2) for v in q] for q in keep], cars=cars))
    # avenues first: their turning cars then join the streets
    pool, plans = multiprocessing.Pool(max(1, min(6, (os.cpu_count() or 2) - 2))), []
    for li, l in enumerate(lanes):
        if l["kind"] != "avenue" or l["bike"]:
            continue
        flow, turns, dest = BUSY[l["n"]] if l["n"] in BUSY else 4 if l["slow"] else 6 if l["one"] else 4, {}, {}
        opts = []
        for si, s in enumerate(lanes):
            if s["kind"] != "street" or not s["one"] or not l["cum"][-1] > 150 or apart(l["box"], s["box"]):
                continue
            i = next((i for i in range(len(l["p"]) - 1) if meet(l["p"][i], l["p"][i + 1], s["p"])), None)
            if i is None:
                continue
            j = next(j for j in range(len(s["p"]) - 1) if meet(s["p"][j], s["p"][j + 1], [l["p"][i], l["p"][i + 1]]))
            t, u = [(q[1][k] - q[0][k]) for q in (l["p"][i:i + 2],) for k in (0, 1)], [(q[1][k] - q[0][k]) for q in (s["p"][j:j + 2],) for k in (0, 1)]
            right = -t[1] * u[0] + t[0] * u[1] > 0
            if l["off"] and (right != (l["off"] > 0) or not l["edge"]):              # only from the lane beside that corner
                continue
            leave, join = l["cum"][i] + 2 - BEFORE, s["cum"][j] + 2 + BEFORE
            stop = max((q for q in l["stops"] if q < leave + 2), default=None)
            if stop is None or leave - stop > 14 or s["cum"][-1] - join < 60:
                continue
            opts.append((stop, leave, si, join))
        opts.sort()
        for k, o in zip((1, flow - 2), opts[li % 2::2] if len(opts) > 2 else opts):
            turns[k], dest[k] = (o[0], o[1]), o
        plans.append((l, flow, turns, dest))
    jobs = []
    for l, flow, turns, _ in plans:
        l["bus"] = ()
        if l["n"] in BUS and l["edge"] and l["off"] > 0:
            halts, last = [], 60.0 - BUS_EVERY       # just past a crossing, where the bus blocks nobody who crosses
            for q in l["stops"]:
                if q + 38 - last >= BUS_EVERY and q + 38 < l["cum"][-1] - 60:
                    last = q + 38
                    halts.append(round(last, 1))
            l["bus"] = (next(k for k in range(BUS[l["n"]], flow) if k not in turns), tuple(halts))
        jobs.append((l["cum"][-1], l["stops"], GREEN["avenue"], flow, 8.5 if l["slow"] else 11.0, turns) + ((((), l["bus"])) if l["bus"] else ()))
    for (l, flow, turns, dest), (runs, drift, _) in zip(plans, pool.map(avenue_job, jobs, 1)):
        worst = max(worst, drift)
        l["runs"] = runs
        emit(l["n"], "avenue", l["p"], [dict(pack(*runs[k]), **({"bus": l["bus"][1]} if k in l["bus"][:1] else {})) for k in sorted(runs) if k not in turns])
        for k, (stop, leave, si, join) in dest.items():
            if k not in runs:
                continue
            t0, log = runs[k]
            A, B = along(l["p"], l["cum"], leave), along(lanes[si]["p"], lanes[si]["cum"], join)
            t, u = along(l["p"], l["cum"], leave + 3), along(lanes[si]["p"], lanes[si]["cum"], join - 3)
            d1, d2 = (t[0] - A[0], t[1] - A[1]), (B[0] - u[0], B[1] - u[1])
            den = d1[0] * d2[1] - d1[1] * d2[0]
            f = ((B[0] - A[0]) * d2[1] - (B[1] - A[1]) * d2[0]) / den
            C = (A[0] + d1[0] * f, A[1] + d1[1] * f)
            arc = [tuple((1 - q) ** 2 * A[v] + 2 * q * (1 - q) * C[v] + q * q * B[v] for v in (0, 1)) for q in (i / 10 for i in range(11))]
            took = measure(arc)[-1] / TURN_V
            at = t0 + len(log) * DT
            lanes[si]["joins"].append((round((at + took) % CYCLE, 1), join))
            lanes[si]["who"].append((l, leave, arc, t0, log, at + took))
        print("%-18s %-6s %4.0f m, %d signals, %d cars a cycle, %d turn, drift %.2f m" % (l["n"], "avenue", l["cum"][-1], len(l["stops"]), flow, len(turns), drift))
    streets = [l for l in lanes if l["kind"] == "street"]
    jobs = [(l["cum"][-1], l["stops"], BUSY.get(l["n"], 3 if l["one"] else 2), l["joins"]) for l in streets]
    for l, (runs, drift, flow, keep, lost) in zip(streets, pool.map(street_job, jobs, 1)):
        if lost:
            print("  %s: %d turning cars would not fit, left out" % (l["n"], lost))
        l["joins"], l["who"] = [l["joins"][i] for i in keep], [l["who"][i] for i in keep]
        worst = max(worst, drift)
        emit(l["n"], "street", l["p"], [pack(*runs[k]) for k in sorted(runs) if k < flow])
        for i, (av, leave, arc, t0, log, at) in enumerate(l["who"]):
            _, tail = runs[flow + i]
            join, turn = l["joins"][i][1], measure(arc)[-1]
            n = max(1, round((at - t0) / DT) - len(log))
            full = log + [leave + turn * q / n for q in range(n)] + [leave + turn + s - join for s in tail]
            pts = [p for p, c in zip(av["p"], av["cum"]) if c < leave - .5] + arc + [p for p, c in zip(l["p"], l["cum"]) if c > join + .5]
            emit("%s to %s" % (av["n"], l["n"]), "avenue", pts, [pack(t0, full)])
            turned += 1
        print("%-18s %-6s %4.0f m, %d signals, %d cars a cycle, %d turned in, drift %.2f m, crossing takes %.0f s" % (l["n"], "street", l["cum"][-1], len(l["stops"]), flow, len(l["who"]), drift, len(runs[0][1]) * DT))
    for l in lanes:                                  # last, so the numbers of all other lanes stay as they are
        if l["bike"]:
            runs, drift, _ = known(l["cum"][-1], l["stops"], GREEN["avenue"], BIKES[l["n"]], 5.4)
            worst = max(worst, drift)
            emit(l["n"], "bike", l["p"], [pack(*runs[k]) for k in sorted(runs)])
            print("%-18s bikes  %4.0f m, %d a cycle, ride takes %.0f s, drift %.2f m" % (l["n"], l["cum"][-1], len(runs), len(runs[0][1]) * DT, drift))
    riders = len(out)
    for l in lanes:
        if l["n"] in RIDERS and l["kind"] == "street" and l["one"] and l["cum"][-1] > 150:
            pts = []
            for i, p in enumerate(l["p"]):
                q0, q1 = l["p"][max(0, i - 1)], l["p"][min(len(l["p"]) - 1, i + 1)]
                w = math.dist(q0, q1) or 1
                pts.append((p[0] - (q1[1] - q0[1]) / w * 1.55, p[1] + (q1[0] - q0[0]) / w * 1.55))
            cum = measure(pts)
            runs, drift, _ = known(cum[-1], [min(q, cum[-1] - 5) for q in l["stops"]], GREEN["street"], 2, 5.0)
            emit(l["n"], "bike", pts, [pack(*runs[k]) for k in sorted(runs)])
            print("%-18s riders %4.0f m, %d a cycle, drift %.2f m" % (l["n"], cum[-1], len(runs), drift))
    json.dump(dict(riders=riders, cycle=CYCLE, step=STEP, green=GREEN, lanes=out), open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(a.src, "traffic.json"), "w"), separators=(",", ":"))
    print("paths %d, cars %d, turning routes %d, largest drift between cycles %.2f m" % (len(out), sum(q["copies"] for l in out for q in l["cars"]), turned, worst))


if __name__ == "__main__":
    main()