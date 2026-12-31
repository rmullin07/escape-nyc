"""Turn downloaded map data into a building plan made of shared kit parts.

    python -I plan_area.py <area> [x0 y0 x1 y1]      (metres, optional crop)

Frame (same as the first St Marks block): origin at St Marks Place / 2nd Ave,
X along St Marks towards 1st Ave, Y to the right (south), Z up, metres.
Output: SourceData/areas/<area>/plan/cell_<i>_<j>.json, each holding
  shells : outlines, roof heights and plain walls, merged into one mesh per cell
  parts  : kit instances as [part, material, x, y, z, yaw, sx, sy, sz, tone]
A part's local X runs along the wall, +Y points out of it, origin at its foot.
Outlines, heights, ground levels, age, use and floor counts are city records.
Window rhythm and trim are rules chosen from those records, not a copy of each front.
"""
import collections
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FT, CELL = 0.3048, 128.0
LAT0, LON0 = 40.7281, -73.9861
M_LAT = 111132.954 - 559.822 * math.cos(2 * math.radians(LAT0))
M_LON = 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))
num = lambda v: float(v or 0)


def en(lon, lat):
    return ((float(lon) - LON0) * M_LON, (float(lat) - LAT0) * M_LAT)


def cross_at(p, p2, q, q2):
    rx, ry, sx, sy = p2[0] - p[0], p2[1] - p[1], q2[0] - q[0], q2[1] - q[1]
    d = rx * sy - ry * sx
    if abs(d) < 1e-9:
        return None
    t = ((q[0] - p[0]) * sy - (q[1] - p[1]) * sx) / d
    u = ((q[0] - p[0]) * ry - (q[1] - p[1]) * rx) / d
    return t if 0 <= t <= 1 and 0 <= u <= 1 else None


class Grid:
    """Buckets of segments or points for fast nearby lookups."""
    def __init__(self, size):
        self.s, self.d = size, collections.defaultdict(list)

    def key(self, x, y):
        return (math.floor(x / self.s), math.floor(y / self.s))

    def add_seg(self, a, b, tag):
        n = max(1, math.ceil(math.dist(a, b) / (self.s / 2)))
        for k in {self.key(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)}:
            self.d[k].append((a, b, tag))

    def ray(self, p, d, reach):
        """Nearest hit distance along unit direction d, or None."""
        q, seen, best = (p[0] + d[0] * reach, p[1] + d[1] * reach), set(), None
        n = math.ceil(reach / (self.s / 2))
        for i in range(n + 1):
            kx, ky = self.key(p[0] + d[0] * reach * i / n, p[1] + d[1] * reach * i / n)
            for k in ((kx, ky), (kx + 1, ky), (kx - 1, ky), (kx, ky + 1), (kx, ky - 1)):
                if k in seen:
                    continue
                seen.add(k)
                for a, b, _ in self.d.get(k, ()):
                    t = cross_at(p, q, a, b)
                    if t is not None and (best is None or t * reach < best):
                        best = t * reach
        return best


class Ground:
    """Street-level height from survey points, smoothed by inverse distance."""
    def __init__(self, pts):
        self.g = collections.defaultdict(list)
        for x, y, z in pts:
            self.g[(math.floor(x / 40), math.floor(y / 40))].append((x, y, z))
        self.memo = {}

    def at(self, x, y):
        k = (round(x * 2), round(y * 2))
        if k not in self.memo:
            cx, cy, near, r = math.floor(x / 40), math.floor(y / 40), [], 1
            while len(near) < 6 and r < 12:
                near = [p for i in range(cx - r, cx + r + 1) for j in range(cy - r, cy + r + 1) for p in self.g.get((i, j), ())]
                r += 1
            near = sorted((math.hypot(p[0] - x, p[1] - y), p[2]) for p in near)[:8]
            w = [1 / (d + 3.0) ** 2 for d, _ in near]
            self.memo[k] = sum(a * z for a, (_, z) in zip(w, near)) / sum(w)
        return self.memo[k]


def area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def simplify(r, tol=0.12):
    """Drop repeated points and points that lie on a straight wall."""
    r = [p for i, p in enumerate(r) if math.dist(p, r[i - 1]) > 0.05]
    changed = True
    while changed and len(r) > 3:
        changed = False
        for i in range(len(r)):
            a, b, c = r[i - 1], r[i], r[(i + 1) % len(r)]
            ln = math.dist(a, c)
            if ln < 0.05 or abs((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / ln < tol:
                r.pop(i)
                changed = True
                break
    return r


OLD = ("brick_red", "brick_red", "brick_red2", "brick_red2", "brick_brown", "brick_yellow", "brick_painted", "brownstone")


def style(b, rnd):
    y, cls = b["year"], b["cls"]
    if cls[:1] == "M":
        return dict(brick="stone", win="arch", trim="stone", cornice=False, old=True)
    if y >= 2000 and b["h"] > 18:
        return dict(brick=rnd.choice(("plaster", "brick_red2", "metal")), win="modern", trim="metal", cornice=False, old=False)
    if y >= 1945:
        return dict(brick=rnd.choice(("brick_red2", "brick_red", "brick_yellow", "plaster")), win="plain", trim="stone", cornice=False, old=False)
    if 0 < y < 1890:
        return dict(brick=rnd.choice(("brick_red", "brownstone", "brick_painted", "brick_brown")), win=rnd.choice(("lintel", "hood")), trim="stone", cornice=True, old=True)
    return dict(brick=rnd.choice(OLD), win=rnd.choice(("lintel", "hood", "hood", "arch")), trim=rnd.choice(("stone", "stone", "painttrim")), cornice=True, old=True)


def facade(b, a, c, out, kind, st, rnd, put, gz):
    """Lay kit parts on one wall. kind: 'street', 'avenue' or 'rear'."""
    t = (out[1], -out[0])
    if (c[0] - a[0]) * t[0] + (c[1] - a[1]) * t[1] < 0:
        a, c = c, a
    W, H, yaw = math.dist(a, c), b["h"], math.degrees(math.atan2(-out[0], out[1]))

    def at(part, mat, u, z, sx=1.0, sz=1.0, d=0.0, sy=1.0):
        put(part, mat, a[0] + t[0] * u + out[0] * d, a[1] + t[1] * u + out[1] * d, b["z"] + z, yaw, sx, sy, sz, b["tone"])
    front = kind != "rear"
    shop = front and b["shop"] and W > 3.4 and H > 4.2 and (kind == "avenue" or not b["avenue"])
    parapet = 1.0 if front else 0.6
    base = min(4.0, H - 0.3) if shop else (0.95 if st["old"] and front and H > 7 else 0.2)
    body = H - parapet - base
    n = max(1, b["floors"] - 1) if shop else b["floors"]
    n = max(1, min(n, int(body / 2.55))) if body >= 2.5 else 0
    cols = max(1, round(W / (2.35 if st["win"] != "modern" else 2.9)))
    bw = W / cols
    if shop:
        k = max(1, round(W / 2.2))
        door = rnd.choice((0, k // 2, k - 1))
        closed = rnd.random() < 0.3
        for i in range(k):
            at("shop_shutter" if closed else "shop_door" if i == door else "shop_window", "shoptrim", W * (i + .5) / k, 0, W / k / 2.2, base / 4.0)
        at("shop_sign", "sign", W / 2, base - 0.85, W, 1)
    elif base > 0.05:
        at("wall_blank", "stone" if st["old"] else st["brick"], W / 2, 0, W, base)
    if n:
        fh = body / n
        dcol = rnd.choice((0, cols - 1, cols // 2)) if front and not shop else -1
        for f in range(n):
            z = base + f * fh
            for i in range(cols):
                u = bw * (i + .5)
                if f == 0 and i == dcol:
                    at("panel_door", st["brick"], u, z, bw / 2.35, fh / 3.2)
                    if base > 0.5:
                        at("stoop", "stone", u, 0, 1, base / 0.95)
                else:
                    at("panel_" + (st["win"] if front else "plain"), st["brick"], u, z, bw / 2.35, fh / 3.2)
                    if rnd.random() < (0.13 if st["old"] else 0.03):
                        at("ac_unit", "acunit", u, z + fh * 0.2, 1, 1)
        first = 0 if shop else 1
        if st["old"] and b["flats"] >= 3 and n - first >= 3 and cols >= 2 and rnd.random() < (0.7 if front else 0.45):
            i = rnd.randrange(cols - 1)
            for f in range(first, n):
                at("fire_escape_top" if f == n - 1 else ("fire_escape", "fire_escape_b")[f % 2], "iron", bw * (i + 1), base + f * fh + fh * 0.17,
                   min(1.25, (2 * bw - 0.4) / 4.2), fh / 3.2)
            at("fire_escape_ladder", "iron", bw * (i + 1), base + first * fh + fh * 0.17)
    elif body > 0:
        at("wall_blank", st["brick"], W / 2, base, W, body)
    top = base + max(0, body)
    at("wall_blank", st["brick"], W / 2, top, W, H - top)
    if front and st["cornice"]:
        k = max(1, round(W / 2.4))
        for i in range(k):
            at("cornice", "cornice", W * (i + .5) / k, H, W / k / 2.4)
    else:
        at("coping", "stone", W / 2, H, W)
    return n * cols


def off_bridges(pts, base):
    g = collections.defaultdict(list)
    for x, y, h in base:
        g[(math.floor(x / 60), math.floor(y / 60))].append((x, y, h))
    out = []
    for x, y, z in pts:
        i, j = math.floor(x / 60), math.floor(y / 60)
        near = sorted((math.hypot(p - x, q - y), h) for a in range(-5, 6) for b in range(-5, 6) for p, q, h in g.get((i + a, j + b), ()))[:7]
        if near:
            mid = sorted(h for _, h in near)[len(near) // 2]
            if z - mid > 2.5 + .02 * near[len(near) // 2][0]:
                continue
        out.append((x, y, z))
    return out


def lonely(pts, lim=.8, slope=.03):
    """Drop single points that stick out from their neighbours: steps, planters, loading docks."""
    g, out = collections.defaultdict(list), []
    for p in pts:
        g[(math.floor(p[0] / 40), math.floor(p[1] / 40))].append(p)
    for x, y, z in pts:
        i, j = math.floor(x / 40), math.floor(y / 40)
        n = sorted((math.hypot(q[0] - x, q[1] - y), q[2]) for a in range(-2, 3) for b in range(-2, 3) for q in g.get((i + a, j + b), ()))[1:9]
        if len(n) < 4 or abs(z - sorted(h for _, h in n)[len(n) // 2]) <= lim + slope * n[len(n) // 2][0]:
            out.append((x, y, z))
    return out


def lines_of(f, loc):
    g = f["geometry"]
    for l in g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]:
        yield [loc(x, y) for x, y in l]


class Area:
    def __init__(self, name):
        src = os.path.join(HERE, "..", "..", "SourceData", "areas", name)
        # area.json may list neighbours in "with": their data is read first, so all areas share one frame and join up
        top = os.path.join(src, "..")
        self.name, self.others = name, json.load(open(os.path.join(src, "area.json"))).get("with", [])

        def load(n):
            seen, rows = set(), []
            for s in self.others + [name]:
                for r in json.load(open(os.path.join(top, s, n + ".json"), encoding="utf-8")):
                    k = (r["type"], r["id"]) if "id" in r and r.get("type") in ("node", "way") else r.get("bbl") or r.get("tree_id") or json.dumps(r.get("geometry") or r, sort_keys=True)
                    if str(k) not in seen:
                        seen.add(str(k))
                        rows.append(r)
            return rows
        osm = load("osm")

        def way(nm):
            return [[en(g["lon"], g["lat"]) for g in e["geometry"]] for e in osm
                    if e["type"] == "way" and e.get("tags", {}).get("name") == nm and "highway" in e["tags"]]

        def crossing(p, q):
            for la in way(p):
                for lb in way(q):
                    for i in range(len(la) - 1):
                        for j in range(len(lb) - 1):
                            h = cross_at(la[i], la[i + 1], lb[j], lb[j + 1])
                            if h is not None:
                                return (la[i][0] + h * (la[i + 1][0] - la[i][0]), la[i][1] + h * (la[i + 1][1] - la[i][1]))
            raise SystemExit("no crossing: %s / %s" % (p, q))
        A, B = crossing("Saint Marks Place", "2nd Avenue"), crossing("Saint Marks Place", "1st Avenue")
        ln = math.dist(A, B)
        ux, uy = (B[0] - A[0]) / ln, (B[1] - A[1]) / ln

        def loc(lon, lat):
            e, n = en(lon, lat)
            e, n = e - A[0], n - A[1]
            return (round(e * ux + n * uy, 3), round(e * uy - n * ux, 3))

        pts = [(*loc(*q["geometry"]["coordinates"]), num(q["properties"].get("elevation")) * FT)
               for q in load("elevation") if q["properties"].get("sub_code") == "300000"]
        # every building record has its own ground level: survey points far above it lie on bridges and ramps
        base = []
        for f in load("buildings"):
            h, g = num(f["properties"].get("ground_elevation")) * FT, f["geometry"]
            if h > 0:
                q = (g["coordinates"][0] if g["type"] == "MultiPolygon" else g["coordinates"])[0][0]
                base.append((*loc(*q[:2]), h))
        self.unfiltered = pts
        pts = off_bridges(pts, base)
        raw = Ground(pts)
        good = [p for p in pts if abs(p[2] - raw.at(p[0], p[1])) < 2.5]      # drop bridges and stray points
        good = lonely(lonely(good))
        ground = Ground(good)
        z0 = ground.at(0, 0)
        lots = {str(r["bbl"]).split(".")[0]: r for r in load("lots")}

        def lines(f):
            g = f["geometry"]
            for l in g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]:
                yield [loc(x, y) for x, y in l]
        self.curb_lines = [l for f in load("curbs") for l in lines(f)]
        self.src, self.load, self.loc, self.osm, self.ln, self.pts, self.good, self.ground, self.z0, self.lots = src, load, loc, osm, ln, pts, good, ground, z0, lots


def placed(name):
    """Cells of an area that are in the map now."""
    p = os.path.join(HERE, "..", "..", "Saved", "placed_%s.txt" % name)
    return set(open(p).read().split()) if os.path.exists(p) else set()


def around(a, own):
    """Finished cells of the neighbour areas, for what lies just outside this one. Read only."""
    out = {}
    for s in a.others[::-1]:                 # an area listed later took over border cells of the earlier ones
        d = os.path.join(a.src, "..", s, "plan")
        for k in placed(s) - set(own) - set(out):
            if os.path.exists(os.path.join(d, "cell_%s.json" % k)):
                out[k] = json.load(open(os.path.join(d, "cell_%s.json" % k)))
    return out


def main():
    name = sys.argv[1]
    crop = tuple(map(float, sys.argv[2:6])) if len(sys.argv) > 5 else None
    inside = lambda x, y: crop is None or (crop[0] <= x <= crop[2] and crop[1] <= y <= crop[3])
    A = Area(name)
    src, load, loc, osm, ln, pts, good, ground, z0, lots = A.src, A.load, A.loc, A.osm, A.ln, A.pts, A.good, A.ground, A.z0, A.lots
    walls, curbs = Grid(8.0), Grid(8.0)
    curb_lines = A.curb_lines
    for l in curb_lines:
        for p, q in zip(l, l[1:]):
            curbs.add_seg(p, q, 0)
    avenues = Grid(8.0)
    for e in osm:
        if e["type"] == "way" and e.get("tags", {}).get("highway") in ("primary", "secondary") or \
           e["type"] == "way" and e.get("tags", {}).get("name", "").startswith("Avenue "):
            g = [loc(p["lon"], p["lat"]) for p in e["geometry"]]
            for p, q in zip(g, g[1:]):
                avenues.add_seg(p, q, 0)

    blds, stats = [], collections.Counter()
    for f in load("buildings"):
        p, g = f["properties"], f["geometry"]
        lot = lots.get(str(p.get("mappluto_bbl")).split(".")[0], {})
        h = num(p.get("height_roof")) * FT
        for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
            ring = simplify([loc(x, y) for x, y in poly[0]])
            if len(ring) < 3 or abs(area(ring)) < 6:
                stats["tiny outlines skipped"] += 1
                continue
            if area(ring) < 0:
                ring.reverse()
            fl = num(lot.get("numfloors"))
            if h < 2:
                h = max(fl, 1) * 3.2
                stats["height estimated"] += 1
            if not 2.4 < h / max(fl, 1) < 6.5:         # lot floor count belongs to another building on the lot
                fl = h / 3.3
                stats["floor count from height"] += 1
            year = int(num(p.get("construction_year")) or num(lot.get("yearbuilt")))
            b = dict(bin=p.get("bin"), ring=ring, h=round(h, 2), floors=max(1, round(fl)), year=year or 1905,
                     cls=lot.get("bldgclass") or "C", flats=num(lot.get("unitsres")), shop=num(lot.get("retailarea")) > 0 or (lot.get("bldgclass") or "")[:1] in "KS",
                     holes=[simplify([loc(x, y) for x, y in r]) for r in poly[1:]])
            blds.append(b)
            for i in range(len(ring)):
                walls.add_seg(ring[i - 1], ring[i], 0)

    f = os.path.join(HERE, "..", "..", "SourceAssets", "Landmarks", "landmarks.json")
    own = {str(e["bin"]) for e in json.load(open(f)).values() if e["bin"]} if os.path.exists(f) else set()
    cells = collections.defaultdict(lambda: dict(shells=[], parts=[]))
    used = collections.Counter()
    for b in blds:
        r = b["ring"]
        cx, cy = sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)
        if not inside(cx, cy) or str(b["bin"]) in own:     # landmarks have their own models (make_landmarks.py)
            continue
        cell = cells["%d_%d" % (math.floor(cx / CELL), math.floor(cy / CELL))]
        rnd = random.Random(int(b["bin"] or 0) or hash((round(cx), round(cy))))
        st = style(b, rnd)
        b["tone"] = round(rnd.uniform(0.7, 1.12), 2)
        info = []
        for i in range(len(r)):
            a, c = r[i], r[(i + 1) % len(r)]
            w = math.dist(a, c)
            out = ((c[1] - a[1]) / w, -(c[0] - a[0]) / w)
            kind = "plain"
            if w >= 2.2:
                clear, curb, ave = [], [], []
                for k in (0.25, 0.5, 0.75):
                    p = (a[0] + (c[0] - a[0]) * k + out[0] * 0.08, a[1] + (c[1] - a[1]) * k + out[1] * 0.08)
                    hit = walls.ray(p, out, 32)
                    cu = curbs.ray(p, out, 26)
                    clear.append(hit if hit is not None else 99)
                    curb.append(cu is not None and cu < clear[-1])
                    av = avenues.ray(p, out, 32) if curb[-1] else None
                    ave.append(av is not None and av < clear[-1])
                if sum(curb) >= 2:
                    kind = "avenue" if sum(ave) >= 2 else "street"
                elif sorted(clear)[1] > 2.6:
                    kind = "rear"
            info.append((a, c, out, kind))
        faces = [q for q in info if q[3] in ("street", "avenue")]
        b["avenue"] = any(q[3] == "avenue" for q in faces)
        stats["buildings"] += 1
        stats["with a street front"] += bool(faces)
        ref = faces or info
        b["z"] = round(sum(ground.at((q[0][0] + q[1][0]) / 2, (q[0][1] + q[1][1]) / 2) for q in ref) / len(ref) - z0 + 0.15, 3)

        def put(part, mat, *v):
            cell["parts"].append([part, mat] + [round(q, 3) for q in v])
            used[part] += 1
        plain = []
        for a, c, out, kind in info:
            stats["walls " + kind] += 1
            if kind == "plain":
                plain.append([a, c])
            else:
                stats["windows and doors"] += facade(b, a, c, out, kind, st, rnd, put, ground)
        cell["shells"].append(dict(bin=b["bin"], ring=r, holes=b["holes"], z=b["z"], h=b["h"], brick=st["brick"], plain=plain,
                                   foot=round(min(ground.at(*p) for p in r) - z0 - 0.6, 2)))
    if A.others:                             # keep what the neighbours finished, redo only cells they had in part
        ar = json.load(open(os.path.join(src, "area.json")))
        box = [loc(x, y) for x, y in ((ar["west"], ar["south"]), (ar["east"], ar["south"]), (ar["east"], ar["north"]), (ar["west"], ar["north"]))]

        def mine(k):
            x, y = [(int(v) + .5) * CELL for v in k.split("_")]
            s = [(q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]) for p, q in zip(box, box[1:] + box[:1])]
            return min(s) > 0 or max(s) < 0
        for l in curb_lines:                 # roads and squares without buildings need ground too
            for x, y in l:
                k = "%d_%d" % (math.floor(x / CELL), math.floor(y / CELL))
                if mine(k):
                    cells[k]
        old = around(A, ())
        spot = lambda c: (sorted([s["bin"] or "", round(s["ring"][0][0]), round(s["ring"][0][1])] for s in c["shells"]), sorted([q[0], round(q[2], 1), round(q[3], 1)] for q in c["parts"]))
        was = set()
        known = {s for s in A.others if placed(s)}
        for s in list(known):                # also the seam strips those areas were built with
            known |= set(json.load(open(os.path.join(src, "..", s, "area.json"))).get("with", []))
        for s in known:
            for f in json.load(open(os.path.join(src, "..", s, "curbs.json"), encoding="utf-8")):
                was.add(json.dumps(f["geometry"], sort_keys=True))
        fresh = set()
        for f in load("curbs"):
            if json.dumps(f["geometry"], sort_keys=True) not in was:
                for l in lines_of(f, loc):
                    for p, q in zip(l, l[1:]):
                        for i in range(int(math.dist(p, q) / 8) + 2):
                            u = i / (int(math.dist(p, q) / 8) + 1)
                            fresh.add("%d_%d" % (math.floor((p[0] + (q[0] - p[0]) * u) / CELL), math.floor((p[1] + (q[1] - p[1]) * u) / CELL)))
        redo = {k for k in old if k in cells and (k in fresh or spot(old[k]) != spot(cells[k]))}
        why = dict(kerbs=sorted(redo & fresh), buildings=sorted(redo - fresh))
        mine_now, before, moved = set(), set(redo), set()
        for s in [s for s in A.others[::-1] if placed(s)]:       # ground that moved because more survey points are known now
            b = Area(s)
            todo = placed(s) & set(cells) - redo - mine_now
            mine_now |= placed(s)
            for k in todo:
                x, y = [int(v) * CELL for v in k.split("_")]
                if any(abs(b.ground.at(x + i * 8, y + j * 8) - b.z0 - ground.at(x + i * 8, y + j * 8) + z0) > .02 for i in range(17) for j in range(17)):
                    moved.add(k)
        edge = redo | {k for k in cells if k not in old and mine(k)}
        while edge:                              # moved ground only matters next to ground that is built again
            near = {"%d_%d" % (i + u, j + v) for i, j in (map(int, k.split("_")) for k in edge) for u in (-1, 0, 1) for v in (-1, 0, 1)}
            edge = moved & near - redo
            redo |= edge
        why["ground"] = sorted(redo - before)
        print("redo because of", why)
        redo |= placed(name) & set(old) & set(cells)               # border cells this area took over earlier stay with it
        for k in list(cells):
            if k in old and k not in redo or k not in old and not mine(k):
                del cells[k]
        sys.path.insert(0, HERE)
        from shore import Shore, extra_cells     # riverside parks have neither buildings nor kerbs
        for k in extra_cells(A, Shore(A), set(old) | set(cells)):
            cells[k]
        print("new cells %d, border cells to redo %d of %d finished: %s" % (len(set(cells) - redo), len(redo), len(old), sorted(redo)))
    od = os.path.join(src, "plan")
    os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):                 # only this script writes here
        if f.startswith("cell_") and f.endswith(".json"):
            os.remove(os.path.join(od, f))
    size = 0
    for k, v in cells.items():
        p = os.path.join(od, "cell_%s.json" % k)
        json.dump(v, open(p, "w"), separators=(",", ":"))
        size += os.path.getsize(p)
    xs = [p[0] for p in good]
    print("frame length check %.1f m | survey points kept %d of %d | origin ground %.2f m" % (ln, len(good), len(pts), z0))
    print("ground along St Marks, 2nd to 1st Ave:", [round(ground.at(x, 0) - z0, 2) for x in range(0, 230, 38)])
    print(dict(stats))
    print("parts %d in %d cells, %.1f MB" % (sum(used.values()), len(cells), size / 1e6))
    print(dict(used.most_common()))
    bad = [q for v in cells.values() for q in v["parts"] if not all(math.isfinite(z) for z in q[2:]) or min(q[6:9]) <= 0]
    wide = collections.Counter(q[0] for v in cells.values() for q in v["parts"] if q[0].startswith("panel") and not (0.6 <= q[6] <= 1.6 and 0.75 <= q[8] <= 1.9))
    print("invalid parts:", len(bad), "| panels stretched outside limits:", dict(wide))


if __name__ == "__main__":
    main()
