"""Download open map data for one rectangle of New York City.

    python -I fetch_area.py <name> <south> <west> <north> <east>

Files go to SourceData/areas/<name>/ and are reused if they already exist.
Sources: NYC Open Data (footprints, PLUTO, trees, elevation points, pavement
edge, curbs) and OpenStreetMap contributors (ODbL) through the Overpass API.
Only the fields the generator needs are requested: no owner names and no
contact details are stored.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SOC = "https://data.cityofnewyork.us/resource/%s.%s?%s"
UA = {"User-Agent": "city-data-client/1.0"}
PAGE = 5000
CONTACT = re.compile(r"phone|e-?mail|fax|whatsapp|mobile", re.I)


def get(url, data=None, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, UA), timeout=180) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if i == tries - 1:
                raise
            print("  retry:", e)
            time.sleep(5 * (i + 1))


def socrata(ds, where, select=None, geo=True):
    out, off = [], 0
    while True:
        q = {"$where": where, "$limit": PAGE, "$offset": off, "$order": ":id"}
        if select:
            q["$select"] = select
        r = get(SOC % (ds, "geojson" if geo else "json", urllib.parse.urlencode(q)))
        rows = r["features"] if geo else r
        out += rows
        off += PAGE
        if len(rows) < PAGE:
            return out


def main():
    name = sys.argv[1]
    s, w, n, e = map(float, sys.argv[2:6])
    if not re.fullmatch(r"[a-z0-9_]+", name):
        sys.exit("area name: lower-case letters, digits and _ only")
    out = os.path.join(HERE, "..", "..", "SourceData", "areas", name)
    os.makedirs(out, exist_ok=True)
    box = "within_box(the_geom,%f,%f,%f,%f)" % (n, w, s, e)
    ll = "latitude between %f and %f and longitude between %f and %f" % (s, n, w, e)
    jobs = {
        "buildings": lambda: socrata("5zhs-2jue", box, "the_geom,bin,mappluto_bbl,construction_year,feature_code,ground_elevation,height_roof"),
        "lots": lambda: socrata("64uk-42ks", ll, "bbl,address,bldgclass,landuse,numfloors,unitsres,retailarea,comarea,officearea,garagearea,yearbuilt,yearalter1,lotfront,lotdepth,bldgfront,histdist", False),
        "trees": lambda: socrata("uvpi-gqnh", ll, "tree_id,tree_dbh,status,health,spc_latin,spc_common,curb_loc,latitude,longitude", False),
        "elevation": lambda: socrata("9uxf-ng6q", box),
        "pavement": lambda: socrata("vs44-rznx", box),
        "curbs": lambda: socrata("5xvt-8cbk", box),
        "osm": lambda: osm(s, w, n, e),
        "green": lambda: green(s, w, n, e),
    }
    for k, f in jobs.items():
        p = os.path.join(out, k + ".json")
        if os.path.exists(p):
            print("%-10s kept" % k)
            continue
        try:
            d = f()
        except Exception as ex:
            print("%-10s FAILED: %s" % (k, ex))
            continue
        with open(p + ".part", "w", encoding="utf-8") as h:
            json.dump(d, h, ensure_ascii=False, separators=(",", ":"))
        os.replace(p + ".part", p)
        print("%-10s %6d records %8.2f MB" % (k, len(d), os.path.getsize(p) / 1e6))
    p = os.path.join(out, "area.json")
    old = json.load(open(p)) if os.path.exists(p) else {}
    json.dump({**old, **dict(name=name, south=s, west=w, north=n, east=e)}, open(p, "w"))


def green(s, w, n, e):
    b = "(%f,%f,%f,%f)" % (s, w, n, e)
    q = '[out:json][timeout:170];(way[leisure~"^(park|garden|playground|pitch|dog_park|track|swimming_pool|fitness_station|sports_centre)$"]%s;way[landuse~"^(grass|recreation_ground|village_green|cemetery|flowerbed)$"]%s;way[natural~"^(water|wood|scrub|grassland)$"]%s;);out geom;' % ((b,) * 3)
    r = get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode())["elements"]
    keep = ("name", "leisure", "landuse", "natural", "surface", "sport")
    return [dict(type=x["type"], id=x["id"], geometry=x["geometry"], tags={k: v for k, v in x["tags"].items() if k in keep}) for x in r]


def osm(s, w, n, e):
    b = "(%f,%f,%f,%f)" % (s, w, n, e)
    q = "[out:json][timeout:170];(way[highway]%s;node[highway]%s;node[emergency=fire_hydrant]%s;node[shop]%s;node[amenity]%s;way[leisure=park]%s;);out geom;" % ((b,) * 6)
    r = get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode())["elements"]
    for x in r:
        for k in [k for k in x.get("tags", {}) if CONTACT.search(k)]:
            del x["tags"][k]
    return r


main()
