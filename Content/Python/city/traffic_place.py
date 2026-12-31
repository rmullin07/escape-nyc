"""Put the simulated traffic into the open city map. Replaces earlier traffic."""
import asyncio
import bisect
import json
import math
import os
import random
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
job = json.load(open(ROOT + "Saved/city.json"))
PART, PARTS = job.get("part", [0, 1])                # shares of the cars, each in a fresh editor: all at once fills the memory
d = json.load(open(ROOT + "SourceData/areas/%s/traffic.json" % job["area"]))
FROM = d.get("riders", 0) if job.get("only") == "riders" else 0      # only the cyclists of the side streets
mine = lambda li: li % PARTS == PART and li >= FROM
of = lambda label: mine(int(label.split()[1].split("-")[0]))
props = json.load(open(ROOT + "Saved/city_props.json"))
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
wp = unreal.WorldPartitionBlueprintLibrary
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
old = [x.guid for x in descs if str(x.label).startswith("Traffic ") and of(str(x.label))]
for i in range(0, len(old), 250):
    wp.load_actors(old[i:i + 250])
    for a in actors.get_all_level_actors():
        if str(a.get_actor_label()).startswith("Traffic ") and of(str(a.get_actor_label())):
            actors.destroy_actor(a)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.SystemLibrary.collect_garbage()
    await asyncio.sleep(0)


def on_curve(a, pts, log):
    """The game follows a smooth curve through the points, a little longer than the straight lines the plan measured. Convert."""
    c = a.get_component_by_class(unreal.SplineComponent)
    c.set_spline_points(pts, unreal.SplineCoordinateSpace.WORLD)
    flat, real = [0.0], [0.0]
    for i in range(1, len(pts)):
        flat.append(flat[-1] + math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y))
        real.append(c.get_distance_along_spline_at_spline_point(i))
    out = []
    for s in log:
        i = max(1, min(len(flat) - 1, bisect.bisect_left(flat, s)))
        out.append(real[i - 1] + (real[i] - real[i - 1]) * min(1.0, max(0.0, (s - flat[i - 1]) / max(.01, flat[i] - flat[i - 1]))))
    return out


rnd, rnd2 = random.Random(21), random.Random(22)
CS = ROOT + "Saved/sample_car_facts.json"          # the better cars, when the vehicle pack is there (sample_cars.py)
CS = json.load(open(CS)) if os.path.exists(CS) else {}
mix = {"street": {"suv": 4, "sedan": 6, "hatchback": 3, "van": 2, "taxi": 2}, "avenue": {"suv": 4, "sedan": 5, "hatchback": 2, "van": 2, "taxi": 5}}
names = {k: [n for n in props if n.startswith("car_") and "wheels" in props[n] and k in n and "covered" not in n and (k == "taxi" or "taxi" not in n)] for k in ("suv", "sedan", "hatchback", "van", "taxi")}
if CS:                                               # share of each vehicle in the traffic
    mix = {"street": {"03": 5, "02": 5, "05": 5, "07": 4, "06": 1, "04": 2, "01": 3, "09": 2, "12": 3}, "avenue": {"03": 4, "02": 5, "05": 5, "07": 2, "06": 1, "04": 2, "01": 3, "09": 3, "12": 9, "13": .5}}
    mix = {k: {q: v for q, v in w.items() if q in CS} for k, w in mix.items()}
    cs = {k: dict(body=v["body"], wheel=v["wheel"], wheels=v["wheels"], turn=0.0, pitch=1.0, mid=v["mid"]) for k, v in CS.items()}
cls, n = unreal.EditorAssetLibrary.load_blueprint_class("/Game/City/BP_TrafficCar"), 0
B = json.load(open(ROOT + "SourceAssets/Bike/bike.json"))
bikes = {k: dict(body="/Game/Props/cars/bike/SM_Bike_" + k, turn=-90.0, wheels=B["wheels"], wheel=["/Game/Props/cars/bike/SM_Bike_" + p for p in ("wheel", "wheel", "crank")]) for k in B["looks"]}
folk, bag = {"m": [], "f": []}, {"m": [], "f": []}
for p in sorted(unreal.EditorAssetLibrary.list_assets("/Game/People", True)):
    q = p.split(".")[0].split("/")
    if q[-1] == q[-2] and "Adult" in q[-1] and q[-1] != "Male_Adult_17":      # no real brands
        folk["f" if "Female" in q[-1] else "m"].append("/".join(q))
rider = unreal.EditorAssetLibrary.load_blueprint_class("/Game/City/BP_Cyclist")
C, st = d["cycle"], d["step"]
for li, l in enumerate(d["lanes"]):
    if not mine(li):
        continue
    pts = [unreal.Vector(x * 100, y * 100, z * 100) for x, y, z in l["points"]]
    bike = l["kind"] == "bike"
    for qi, q in enumerate(l["cars"]):
        for c in range(q["copies"]):
            w = mix["avenue" if bike else l["kind"]]
            e = bikes[rnd2.choice(B["looks"])] if bike else props["bus_city"] if "bus" in q else cs[rnd.choices(list(w), list(w.values()))[0]] if CS else props[rnd.choice(names[rnd.choices(list(w), list(w.values()))[0]])]
            period = q["copies"] * C
            log = [v * 100 for v in q["log"]]
            log += [log[-1]] * (int(period / st) + 3 - len(log))
            a = actors.spawn_actor_from_class(rider if bike else cls, pts[0])
            a.set_actor_label("Traffic %d-%d-%d" % (li, qi, c))
            a.set_folder_path("City/%s/Traffic" % job["area"])
            a.set_editor_property("is_spatially_loaded", False)
            log = on_curve(a, pts, log)
            for k, v in dict(Points=pts, Dist=log, Period=period, Offset=(c * C - q["t0"]) % period, Moving=(len(q["log"]) - 1) * st, Rank=round(rnd2.random() * (.8 if bike or l["name"] not in ("2nd Avenue", "Saint Marks Place") else .2) + (0 if bike or l["name"] not in ("2nd Avenue", "Saint Marks Place") else .8), 3), Mesh=unreal.load_asset(e["body"]), Spin=57.29578 / (100 * sum(w[3] for w in e["wheels"]) / len(e["wheels"])),
                             SpinPitch=e.get("pitch", 0.0), Paint=float(rnd2.randrange(1200)) / 100, Place=unreal.Transform(unreal.Vector(-100 * e.get("mid", 0.0), 0, 0), unreal.Rotator(roll=0, pitch=0, yaw=e["turn"]), unreal.Vector(1, 1, 1)),
                             **{"WheelMesh%d" % i: unreal.load_asset(p) for i, p in enumerate(e["wheel"])},
                             **{"WheelAt%d" % i: unreal.Transform(unreal.Vector(w[1] * 100, w[0] * 100, w[2] * 100), unreal.Rotator(), unreal.Vector(1, 1, 1)) for i, w in enumerate(e["wheels"])}).items():
                a.set_editor_property(k, v)
            if bike:
                g = rnd2.choice("mmmf")
                if not bag[g]:
                    bag[g] = folk[g][:]
                    rnd2.shuffle(bag[g])
                a.set_editor_property("Body", unreal.load_asset(bag[g].pop()))
                a.set_editor_property("Clip", unreal.load_asset("/Game/People/Street/%s_ride" % g))
                a.set_editor_property("Turns", 1 / (2 * math.pi * 100 * B["wheels"][0][3] * B["gear"]))
            n += 1
"traffic cars %d, saved %s" % (n, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
