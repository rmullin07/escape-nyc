"""Download the shoreline and piers round Manhattan from OpenStreetMap (ODbL) into SourceData/shore.json.

    python -I fetch_shore.py [south west north east]
"""
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
b = "(%s,%s,%s,%s)" % (tuple(sys.argv[1:5]) if len(sys.argv) > 4 else ("40.695", "-74.03", "40.885", "-73.90"))
q = '[out:json][timeout:170];(way[natural=coastline]%s;way[man_made=pier]%s;way[man_made=breakwater]%s;);out geom;' % (b, b, b)
r = urllib.request.Request("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "city-data-client/1.0"})
rows = json.loads(urllib.request.urlopen(r, timeout=180).read().decode())["elements"]
keep = ("name", "natural", "man_made", "layer", "bridge", "surface", "access")
out = [dict(id=x["id"], tags={k: v for k, v in x["tags"].items() if k in keep}, geometry=x["geometry"]) for x in rows]
json.dump(out, open(os.path.join(HERE, "..", "..", "SourceData", "shore.json"), "w"), separators=(",", ":"))
print(len(out), "pieces:", sum(x["tags"].get("natural") == "coastline" for x in out), "shoreline,", sum("man_made" in x["tags"] for x in out), "piers")