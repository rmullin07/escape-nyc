"""Turn open map data into one true-scale block: St Marks Place, 2nd Ave to 1st Ave.

Output is in metres. X runs along the street from 2nd Ave (0) towards 1st Ave,
Y is to the right of that direction (south-west side positive). This matches
Unreal's left-handed axes, so the block is not mirrored.

Sources: OpenStreetMap contributors (ODbL); NYC Open Data building footprints,
PLUTO and 2015 street tree census.
"""
import json
import math
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "SourceData")
FT = 0.3048
LAT0, LON0 = 40.7281, -73.9861
M_LAT = 111132.954 - 559.822 * math.cos(2 * math.radians(LAT0))
M_LON = 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))


def load(name):
    with open(os.path.join(SRC, name), encoding="utf-8") as f:
        return json.load(f)


def en(lon, lat):
    return ((float(lon) - LON0) * M_LON, (float(lat) - LAT0) * M_LAT)


def seg_hit(p, p2, q, q2):
    rx, ry, sx, sy = p2[0] - p[0], p2[1] - p[1], q2[0] - q[0], q2[1] - q[1]
    d = rx * sy - ry * sx
    if abs(d) < 1e-9:
        return None
    t = ((q[0] - p[0]) * sy - (q[1] - p[1]) * sx) / d
    u = ((q[0] - p[0]) * ry - (q[1] - p[1]) * rx) / d
    if -0.001 <= t <= 1.001 and -0.001 <= u <= 1.001:
        return (p[0] + t * rx, p[1] + t * ry)
    return None


osm = load("osm_stmarks.json")["elements"]


def lines(name):
    return [[en(g["lon"], g["lat"]) for g in e["geometry"]] for e in osm
            if e["type"] == "way" and e.get("tags", {}).get("name") == name
            and "highway" in e["tags"]]


def crossing(a, b):
    for la in lines(a):
        for lb in lines(b):
            for i in range(len(la) - 1):
                for j in range(len(lb) - 1):
                    h = seg_hit(la[i], la[i + 1], lb[j], lb[j + 1])
                    if h:
                        return h
    raise SystemExit("no crossing: %s / %s" % (a, b))


A = crossing("Saint Marks Place", "2nd Avenue")
B = crossing("Saint Marks Place", "1st Avenue")
LENGTH = math.dist(A, B)
UX, UY = (B[0] - A[0]) / LENGTH, (B[1] - A[1]) / LENGTH


def local(lon, lat):
    e, n = en(lon, lat)
    e, n = e - A[0], n - A[1]
    return (round(e * UX + n * UY, 3), round(e * UY - n * UX, 3))


def street_walls(ring, near):
    """Walls that face the street, including stepped fronts: roughly parallel to it,
    within 3 m of the building's closest point, with nothing of the building in front."""
    n, out = len(ring), []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        mx, my = (a[0] + b[0]) / 2, abs(a[1] + b[1]) / 2
        if dx < 0.2 or dy > dx * 0.5 or my > near + 3:
            continue
        blocked = False
        for j in range(n):
            if j == i:
                continue
            c, d = ring[j], ring[(j + 1) % n]
            if (c[0] > mx) != (d[0] > mx):
                y = c[1] + (mx - c[0]) * (d[1] - c[1]) / (d[0] - c[0])
                blocked = blocked or abs(y) < my - 0.01
        if not blocked:
            out.append(sorted([a, b]))
    return sorted(out)


pluto = {}
for r in load("nyc_pluto.json"):
    pluto[str(r["bbl"]).split(".")[0]] = r

buildings, zero = [], 0
for f in load("nyc_footprints_wide.geojson")["features"]:
    p, g = f["properties"], f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    lot = pluto.get(str(p.get("mappluto_bbl")), {})
    h = float(p.get("height_roof") or 0) * FT
    floors = float(lot.get("numfloors") or 0)
    guessed = h < 2
    if guessed:
        zero += 1
        h = max(floors, 1) * 3.2
    for poly in polys:
        ring = [local(x, y) for x, y in poly[0]]
        if ring[0] == ring[-1]:
            ring.pop()
        xs, ys = [q[0] for q in ring], [q[1] for q in ring]
        near = min(abs(y) for y in ys)
        mid = (min(xs) + max(xs)) / 2
        front = near < 14 and 0 < mid < LENGTH
        if max(xs) < -560 or min(xs) > LENGTH + 560 or near > (75 if -60 < mid < LENGTH + 60 else 32):
            continue
        side = "south" if sum(ys) > 0 else "north"
        walls = street_walls(ring, near)
        buildings.append(dict(
            bin=p.get("bin"), address=lot.get("address"), side=side, street_front=front,
            height_m=round(h, 2), height_estimated=guessed, floors=floors,
            year=int(float(lot.get("yearbuilt") or 0)), bldgclass=lot.get("bldgclass"),
            shop=float(lot.get("retailarea") or 0) > 0,
            setback_m=round(near, 2),
            frontage_m=round(sum(abs(w[1][0] - w[0][0]) for w in walls), 2),
            street_walls=walls,
            ground_m=round(float(p.get("ground_elevation") or 0) * FT, 2),
            footprint=ring,
            holes=[[local(x, y) for x, y in r] for r in poly[1:]]))

trees = []
for t in load("nyc_trees_2015.json"):
    x, y = local(t["longitude"], t["latitude"])
    if t.get("status") == "Alive" and 0 < x < LENGTH and abs(y) < 12:
        trees.append(dict(x=x, y=y, species=t.get("spc_common"),
                          trunk_cm=round(float(t.get("tree_dbh") or 0) * 2.54, 1)))

props = []
for e in osm:
    if e["type"] == "node":
        x, y = local(e["lon"], e["lat"])
        tg = e.get("tags", {})
        kind = tg.get("emergency") or tg.get("amenity") or tg.get("highway")
        if kind and 0 < x < LENGTH and abs(y) < 12:
            props.append(dict(x=x, y=y, kind=kind))

out = dict(street="St Marks Place", length_m=round(LENGTH, 2), buildings=buildings,
           trees=trees, props=props)
with open(os.path.join(SRC, "block.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)

fr = [b for b in buildings if b["street_front"]]
print("block length, avenue centre to centre: %.1f m" % LENGTH)
for s in ("north", "south"):
    v = [b for b in fr if b["side"] == s]
    print("%s: %d buildings, frontage sum %.1f m, median setback %.2f m, heights %.1f-%.1f m" % (
        s, len(v), sum(b["frontage_m"] for b in v), statistics.median(b["setback_m"] for b in v),
        min(b["height_m"] for b in v), max(b["height_m"] for b in v)))
print("all buildings kept:", len(buildings), "| zero-height records in download:", zero,
      "| estimated on the street front:", sum(b["height_estimated"] for b in fr))
print("street-front without a lot match:", sum(b["address"] is None for b in fr))
print("trees:", len(trees), "| OSM props:", len(props), sorted({p["kind"] for p in props}))
for b in sorted(fr, key=lambda b: (b["side"], min(q[0] for q in b["footprint"]))):
    print("%-5s x=%6.1f %-26s front %5.1f  h %5.1f  floors %s  shop %s" % (
        b["side"], min(q[0] for q in b["footprint"]), b["address"], b["frontage_m"],
        b["height_m"], b["floors"], b["shop"]))
