"""Tall buildings of Manhattan south of 77th Street, for the skyline: true footprints and roof heights in the city's own frame.

    python -I fetch_towers.py [least height in metres, 60]

NYC Open Data, building footprints (the same source as fetch_area.py). Writes SourceData/towers.json: [{at, ring, ground, roof, year, bin}],
metres, ground and roof above the city's zero. LANDMARKS are marked by name, found from a point inside them.
"""
import json
import math
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as PA

LANDMARKS = {"empire_state": (40.74844, -73.98566), "one_wtc": (40.71301, -74.01316), "chrysler": (40.75163, -73.97535), "flatiron": (40.74106, -73.98970), "woolworth": (40.71240, -74.00830), "rock_30": (40.75899, -73.97935),
             "one_vanderbilt": (40.75296, -73.97855), "park_432": (40.76160, -73.97190), "central_park_tower": (40.76630, -73.98090), "hudson_30": (40.75385, -74.00085)}
# the city measured only the base of these: their published heights
BASES = {"1089323": ("hudson_10", 272.8, 2016), "1085630": ("metlife", 246.0, 1963)}


def inside(p, r):
    c = False
    for (x, y), (u, v) in zip(r, r[1:] + r[:1]):
        if (y > p[1]) != (v > p[1]) and p[0] < (u - x) * (p[1] - y) / (v - y) + x:
            c = not c
    return c


def main():
    low = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    a = PA.Area("east_village")
    rows, off = [], 0
    while True:
        q = {"$where": "within_box(the_geom,40.775,-74.022,40.698,-73.950) and (height_roof > %f or bin in (%s))" % (low / PA.FT, ",".join("'%s'" % b for b in BASES)), "$limit": 5000, "$offset": off, "$order": ":id",
             "$select": "the_geom,bin,construction_year,ground_elevation,height_roof"}
        with urllib.request.urlopen(urllib.request.Request("https://data.cityofnewyork.us/resource/5zhs-2jue.geojson?" + urllib.parse.urlencode(q), None, {"User-Agent": "city-data-client/1.0"}), timeout=180) as r:
            f = json.loads(r.read().decode("utf-8"))["features"]
        rows += f
        off += 5000
        if len(f) < 5000:
            break
    out, spots = [], {k: a.loc(lon, lat) for k, (lat, lon) in LANDMARKS.items()}
    for f in rows:
        g, p = f["geometry"], f["properties"]
        ring = max((q[0] for q in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]])), key=len)
        ring = [a.loc(*q[:2]) for q in ring][:-1]
        ground = float(p.get("ground_elevation") or 0) * PA.FT - a.z0
        e = dict(at=[round(sum(q[i] for q in ring) / len(ring), 1) for i in (0, 1)], ring=ring, ground=round(ground, 2), roof=round(ground + float(p["height_roof"]) * PA.FT, 2), year=p.get("construction_year"), bin=p.get("bin"))
        if str(e["bin"]) in BASES:
            e["name"], h, e["year"] = BASES[str(e["bin"])]
            e["roof"] = round(ground + h, 2)
        for k, s in spots.items():
            if inside(s, ring):
                e["name"] = k
        out.append(e)
    json.dump(out, open(os.path.join(HERE, "..", "..", "SourceData", "towers.json"), "w"), separators=(",", ":"))
    print(len(out), "towers; not found:", [k for k in [*spots, *(b[0] for b in BASES.values())] if k not in {e.get("name") for e in out}])
    for e in out:
        if "name" in e:
            print("%-20s at %s ground %.1f height %.1f, %d corners, built %s" % (e["name"], e["at"], e["ground"], e["roof"] - e["ground"], len(e["ring"]), e["year"]))


if __name__ == "__main__":
    main()
