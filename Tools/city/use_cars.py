"""Point the parked cars at the better models made by Content/Python/city/sample_cars.py.

    python -I use_cars.py           then rebuild the cells with city_level.py (Only props)
    python -I use_cars.py --back    the earlier cars again

Every plan keeps its old names; only Saved/city_props.json changes, and the first version of it is kept beside it.
"""
import json
import os
import shutil
import sys

R = "D:/EscapeNewYork/Saved/"
P, KEEP = R + "city_props.json", R + "city_props_before_cars.json"
# which vehicles may stand where a plan asks for this kind; a place always gets the same one
SEDAN, SUV, HATCH, VAN = ["03", "07", "05", "03", "06", "07", "03", "01", "05"], ["05", "02", "04", "05", "01"], ["07", "05", "06", "07"], ["01", "04", "01", "01", "04"]
KINDS = {"car_silver_sedan_car": SEDAN, "car_black_sedan_car": SEDAN, "car_blue_sedan_car": SEDAN, "car_beige_sedan_car": SEDAN, "car_1990s_family_sedan": SEDAN, "car_navy_blue_luxury_sedan": SEDAN, "car_burgundy_sedan_car": SEDAN,
         "car_black_suv": SUV, "car_blue_hatchback_car": HATCH, "car_beige_hatchback_car": HATCH, "car_delivery_van": VAN, "car_white_taxi_sedan": ["12"]}
props = json.load(open(P))
if "--back" in sys.argv:
    old = json.load(open(KEEP))
    for k in KINDS:
        props[k] = old[k]
else:
    if not os.path.exists(KEEP):
        shutil.copy(P, KEEP)
    facts = json.load(open(R + "sample_car_facts.json"))
    for k, nos in KINDS.items():
        ms = [facts[n]["parked"] for n in nos if n in facts]
        if ms:
            props[k] = dict(meshes=[], alts=ms, unit=1.0, turn=0.0, scale=[1, 1, 1], drop=0.0, length=props[k]["length"], paint=1)
json.dump(props, open(P, "w"), indent=1)
print({k: len(props[k].get("alts", [])) for k in KINDS})
