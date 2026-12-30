"""Download the free people, dogs, movement clips and cars into SourceAssets (about 3 GB, not kept in git).

    python -I fetch_people.py

People, dogs, clips: Microsoft Rocketbox, MIT licence. Cars: Mint, CC0 1.0. No account is needed.
"""
import json
import os
import re
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = "microsoft/Microsoft-Rocketbox"
PEOPLE = (r"Male_Adult_(01|03|04|05|06|08|11|12|13|14|15|18)|Female_Adult_(01|05|06|07|08|09|11|12|13|15|17)"
          r"|Business_Female_01|Business_Male_05|Delivery_Male_01|Wood_Male_01|Sports_Female_02")
CLIPS = (r"(walk_(neutral(_0[1-4])?|slow_0[12]|stroll_0[12]|fast_01)|.*(phone|text|cell|smok).*|idle_(neutral|look|breathe|relax|wait)[^/]*"
         r"|sit_table_(breathe_01|idle_relaxed_01|idle_neutral_01|idle_look_around))")
CARS = ("silver-sedan-car black-sedan-car blue-sedan-car beige-sedan-car 1990s-family-sedan navy-blue-luxury-sedan black-suv "
        "blue-hatchback-car beige-hatchback-car white-taxi-sedan delivery-van burgundy-sedan-car").split()


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-client/1.0"}), timeout=180).read()


def save(url, path, size=None):
    if os.path.exists(path) and (size is None or os.path.getsize(path) == size):
        return 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    b = get(url)
    if size is not None and len(b) != size:
        raise SystemExit("wrong size for " + url)
    with open(path, "wb") as f:
        f.write(b)
    return 1


tree = json.loads(get("https://api.github.com/repos/%s/git/trees/master?recursive=1" % REPO))["tree"]
want = re.compile(r"^Assets/(Avatars/(Adults|Professions)/(%s)/(Export|Textures)/|Animals/Dog_|Animations/.*/[mf]_%s\.max\.fbx$)" % (PEOPLE, CLIPS))
n = 0
for t in tree:
    if t["type"] == "blob" and want.match(t["path"]):
        n += save("https://raw.githubusercontent.com/%s/master/%s" % (REPO, urllib.parse.quote(t["path"])), os.path.join(ROOT, "SourceAssets", "rocketbox", *t["path"].split("/")[1:]), t["size"])
for c in CARS:
    n += save("https://mint.gg/free-3d-models/download/%s.glb" % c, os.path.join(ROOT, "SourceAssets", "cars", c + ".glb"))
print("downloaded %d files" % n)
