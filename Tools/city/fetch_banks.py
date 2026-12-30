"""Download the shoreline and buildings across the rivers (New Jersey, Brooklyn, Queens) from OpenStreetMap (ODbL)
into SourceData/banks.json. They become a distant backdrop, see make_banks.py."""
import json
import os
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def ask(q):
    for n in range(4):
        try:
            r = urllib.request.Request("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "city-data-client/1.0"})
            return json.loads(urllib.request.urlopen(r, timeout=200).read().decode())["elements"]
        except Exception as e:
            print("again:", e)
            time.sleep(20 * (n + 1))
    raise SystemExit("no answer from the map service")


shore = ask('[out:json][timeout:170];way[natural=coastline](40.68,-74.07,40.80,-73.91);out geom;')
print("shoreline pieces", len(shore))
rows, seen = [], set()
for b in ("40.712,-74.046,40.745,-74.012", "40.745,-74.040,40.780,-74.000", "40.690,-74.003,40.712,-73.960", "40.700,-73.985,40.735,-73.945", "40.735,-73.965,40.765,-73.935"):
    got = ask('[out:json][timeout:170];way[building](%s);out geom;' % b)
    for e in got:
        if e["id"] not in seen:
            seen.add(e["id"])
            t = e.get("tags", {})
            rows.append([[[round(p["lon"], 6), round(p["lat"], 6)] for p in e["geometry"]], t.get("height"), t.get("building:levels")])
    print(b, len(got))
    time.sleep(5)
json.dump(dict(shore=[[[p["lon"], p["lat"]] for p in e["geometry"]] for e in shore], buildings=rows), open(os.path.join(HERE, "..", "..", "SourceData", "banks.json"), "w"), separators=(",", ":"))
print("buildings", len(rows), "with a height", sum(bool(r[1] or r[2]) for r in rows))