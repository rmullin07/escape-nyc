"""The lines of the three great bridges over the East River from OpenStreetMap (ODbL), in the city's frame: SourceData/bridges.json."""
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as PA

a, out = PA.Area("east_village"), {}
q = '[out:json][timeout:120];(way["bridge"]["name"~"^(Brooklyn|Manhattan|Williamsburg) Bridge"](40.695,-74.01,40.725,-73.955);way["man_made"="bridge"]["name"~"(Brooklyn|Manhattan|Williamsburg) Bridge"](40.695,-74.01,40.725,-73.955);node["bridge:support"](40.695,-74.01,40.725,-73.955);way["bridge:support"](40.695,-74.01,40.725,-73.955););out geom;'
r = json.loads(urllib.request.urlopen(urllib.request.Request("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "city-data-client/1.0"}), timeout=180).read())["elements"]
for e in r:
    g = [a.loc(p["lon"], p["lat"]) for p in e.get("geometry", [e] if "lat" in e else [])]
    out.setdefault(e["tags"].get("name") or "support " + e["tags"].get("bridge:support", ""), []).append(dict(kind=e["tags"].get("highway") or e["tags"].get("man_made") or e["tags"].get("bridge:support"), line=g))
json.dump(out, open(os.path.join(HERE, "..", "..", "SourceData", "bridges.json"), "w"), separators=(",", ":"))
for k, v in out.items():
    for w in v:
        if len(v) < 6 or len(w["line"]) > 5 or k.startswith("support"):
            print(k, w["kind"], len(w["line"]), w["line"][0], w["line"][-1])
print("liberty", a.loc(-74.04450, 40.68925))
