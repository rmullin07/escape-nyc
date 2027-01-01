"""Every building of Manhattan below 60 m between the Battery and 86th Street, for the far city (make_farcity.py).

    python -I fetch_lowrise.py      -> SourceData/lowrise.json

NYC Open Data, Building Footprints (5zhs-2jue). Taller ones are in towers.json.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as PA


def main():
    a, rows, off = PA.Area("east_village"), [], 0
    while True:
        q = {"$where": "within_box(the_geom,40.786,-74.022,40.698,-73.940) and height_roof > %f and height_roof <= %f and bin >= '1000000' and bin < '2000000'" % (4 / PA.FT, 60 / PA.FT), "$limit": 10000, "$offset": off, "$order": ":id",
             "$select": "the_geom,bin,construction_year,ground_elevation,height_roof"}
        with urllib.request.urlopen(urllib.request.Request("https://data.cityofnewyork.us/resource/5zhs-2jue.geojson?" + urllib.parse.urlencode(q), None, {"User-Agent": "city-data-client/1.0"}), timeout=240) as r:
            f = json.loads(r.read().decode("utf-8"))["features"]
        rows += f
        off += 10000
        print(len(rows), flush=True)
        if len(f) < 10000:
            break
    out = []
    for f in rows:
        g, p = f["geometry"], f["properties"]
        ring = max((q[0] for q in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]])), key=len)
        ring = PA.simplify([a.loc(*q[:2]) for q in ring][:-1], .5)
        if len(ring) < 3:
            continue
        z = float(p.get("ground_elevation") or 0) * PA.FT - a.z0
        out.append([p["bin"], int(float(p.get("construction_year") or 0)), round(z, 2), round(float(p["height_roof"]) * PA.FT, 2), [[round(x, 2), round(y, 2)] for x, y in ring]])
    json.dump(out, open(os.path.join(HERE, "..", "..", "SourceData", "lowrise.json"), "w"), separators=(",", ":"))
    print("%d buildings" % len(out))


main()
