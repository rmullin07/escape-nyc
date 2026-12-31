"""Put the falling city (SourceData/areas/<area>/collapse.json, see Tools/city/plan_collapse.py) into the open map. Replaces the earlier one.

One BP_Stage per block and moment with an instanced component per part, one BP_StageLight per fire, one BP_StageFolk per person.
"""
import asyncio
import json
import os
import random
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
job = json.load(open(ROOT + "Saved/city.json"))
AREA = job["area"]
PART, PARTS = job.get("part") or [0, 1]                # shares, each in a fresh editor: all at once fills the memory
NAME = "Fall " if AREA == "east_village" else "Fall_%s " % AREA      # a name per neighbourhood, so each can be replaced alone
mine = lambda label: str(label).startswith(NAME) and int(str(label).split()[-1]) % PARTS == PART
plan = json.load(open(ROOT + "SourceData/areas/%s/collapse.json" % AREA))
ROOMS = ROOT + "SourceData/areas/%s/rooms.json" % AREA
for x0, y0, x1, y1 in json.load(open(ROOMS))["rect"] if os.path.exists(ROOMS) else []:      # the shops that can be entered fall apart in their own way
    for p in plan["packs"]:
        p["parts"] = [q for q in p["parts"] if q[0] not in ("shutter", "smash", "ply", "note", "spray", "soot", "shards_a", "shards_b", "fx_blaze") or not (x0 < q[1] < x1 and y0 < q[2] < y1)]
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
wp, F = unreal.WorldPartitionBlueprintLibrary, "City/%s/Collapse" % AREA
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
wp.load_actors([d.guid for d in descs if mine(d.label)])
gone = 0
for a in actors.get_all_level_actors():
    if mine(a.get_actor_label()) and str(a.get_folder_path()) == F:
        actors.destroy_actor(a)
        gone += 1
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
facts, props = json.load(open(ROOT + "Saved/sample_car_facts.json")), json.load(open(ROOT + "Saved/city_props.json"))
SORT = {"suv": "02", "sedan": "03", "cross": "05", "van": "01", "taxi": "12", "pickup": "04", "police": "13"}
CULL = {"trash_bag": 11000, "box": 8000, "note": 5000, "shards_a": 3500, "shards_b": 3500, "suitcase": 6000, "tyres": 11000, "cart": 9000, "spray": 11000, "litter_a": 4500, "litter_b": 4500, "litter_c": 4500, "fx_blaze": 22000, "sawhorse": 12000}
BLOCKS = ("barricade_a", "barricade_b", "jersey", "barrel", "tent", "ply", "tyres")
burnt, cache = unreal.load_asset("/Game/Materials/MC_burnt"), {}


def asset(p):
    if p not in cache:
        cache[p] = unreal.load_asset(p)
    return cache[p]


def mesh(part):
    if part.startswith(("car_", "burnt_")):
        return asset(facts[SORT[part.split("_")[1]]]["parked"])
    if part == "shutter":
        return asset("/Game/City/Kit/SM_Kit_shop_shutter")
    if part.startswith("litter"):
        return asset("/Game/City/Dress/SM_Dress_" + part)
    if part in ("trash_bag", "box"):
        return asset(props[part]["meshes"][0])
    return asset("/Game/City/Collapse/SM_Fall_" + part)


def tidy(a, label):
    a.set_actor_label(NAME + label)
    a.set_folder_path(F)
    a.set_editor_property("is_spatially_loaded", True)


stage, lamp, folk = (EAL.load_blueprint_class("/Game/City/Collapse/" + n) for n in ("BP_Stage", "BP_StageLight", "BP_StageFolk"))
n, V = dict(packs=0, pieces=0, lights=0, people=0), unreal.Vector
rnd = random.Random(9)
for pi, p in enumerate(plan["packs"]):
    x0, y0 = p["at"]
    if p["parts"] and pi % PARTS == PART:
        big = [q for q in p["parts"] if q[0] == "fx_smoke" and q[11] > 100]          # the great columns must be seen from anywhere
        x0, y0 = (big[0][1], big[0][2]) if big else (x0, y0)
        a = actors.spawn_actor_from_class(stage, V(x0 * 100, y0 * 100, p["parts"][0][3] * 100))
        tidy(a, "pack %d" % pi)
        if big:
            a.set_editor_property("is_spatially_loaded", False)
        a.set_editor_property("From", p["since"])
        a.set_editor_property("To", p["till"])
        root, groups = sds.k2_gather_subobject_data_for_instance(a)[0], {}
        for q in p["parts"]:
            groups.setdefault(q[0], []).append(q)
        for part, qs in sorted(groups.items()):
            par = unreal.AddNewSubobjectParams()
            par.set_editor_property("parent_handle", root)
            par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
            c = BFL.get_object(BFL.get_data(sds.add_new_subobject(par)[0]))
            c.set_mobility(unreal.ComponentMobility.STATIC)
            m = mesh(part)
            if not m:
                raise RuntimeError("no mesh for " + part)
            c.set_static_mesh(m)
            if part.startswith("burnt_"):
                for i in range(len(m.static_materials)):
                    c.set_material(i, burnt)
            c.set_editor_property("num_custom_data_floats", 5)
            c.set_collision_profile_name("BlockAll" if part.startswith(("car_", "burnt_")) or part in BLOCKS else "NoCollision")
            if part in CULL:
                c.set_cull_distances(0, CULL[part])
            fx = part.startswith(("fx_", "soot"))
            if fx:
                c.set_editor_property("cast_shadow", False)
                c.set_editor_property("bounds_scale", 40.0 if part == "fx_smoke" else 6.0 if part == "fx_fire" else 1.0)
            flat = part in ("car_police",) or part.startswith("car_")
            c.add_instances([unreal.Transform(V(q[1] * 100, q[2] * 100, q[3] * 100), unreal.Rotator(roll=0, pitch=0, yaw=q[4]), V(*q[5:8])) for q in qs], False, True)
            for i, q in enumerate(qs):
                nums = [q[9]] + q[9:13] if flat else q[8:13]       # a car's first number is its paint
                for v in range(5):
                    c.set_custom_data_value(i, v, float(nums[v]), False)
            n["pieces"] += len(qs)
        n["packs"] += 1
    for x, y, h, power, reach in p["lights"]:
        n["lights"] += 1
        if (n["lights"] - 1) % PARTS != PART:
            continue
        a = actors.spawn_actor_from_class(lamp, V(x * 100, y * 100, h * 100))
        tidy(a, "light %d" % (n["lights"] - 1))
        for k, v in dict(From=p["since"], To=p["till"], Power=float(power), Reach=float(reach), Seed=rnd.uniform(0, 90)).items():
            a.set_editor_property(k, v)
    if pi % 25 == 0:
        await asyncio.sleep(0)
bodies = {"m": [], "f": []}
for p in sorted(EAL.list_assets("/Game/People", True)):
    q = p.split(".")[0].split("/")
    if q[-1] == q[-2] and not q[-1].startswith("Dog") and q[-1] != "Male_Adult_17":
        bodies["f" if "Female" in q[-1] else "m"].append("/".join(q))
WHAT = {"queue": ("idle_waiting_01", "idle_neutral_01", "idle_neutral_02", "idle_look_around_01", "cell_phone_textmessage"), "wait": ("idle_look_around_01", "cell_phone_talk_01", "idle_waiting_01"), "warm": ("idle_neutral_01", "idle_neutral_05", "idle_neutral_08"),
        "guard": ("idle_look_around_01", "idle_neutral_02", "idle_waiting_01")}
for i, (what, x, y, z, yaw, since, till) in enumerate(plan["folk"]):
    if i % PARTS != PART:
        continue
    rnd = random.Random(i * 7919 + 3)               # a seed each: with one per share, neighbours come out as twins
    g = rnd.choice("mf")
    a = actors.spawn_actor_from_class(folk, V(x * 100, y * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw + 90))
    tidy(a, "person %d" % i)
    clip = "/Game/People/Street/%s_ground_sit_%s" % (g, rnd.choice("ab")) if what == "sit" else "/Game/People/Anim/{0}_{1}/{0}_{1}_max".format(g, rnd.choice(WHAT[what]))
    s = asset(clip)
    if not s:
        raise RuntimeError("no clip " + clip)
    for k, v in dict(From=since, To=till, Body=asset(rnd.choice(bodies[g])), Clip=s, ClipAt=rnd.uniform(0, s.get_play_length() * .9)).items():
        a.set_editor_property(k, v)
    n["people"] += 1
    if i % 60 == 0:
        await asyncio.sleep(0)
"collapse in the map: %s, replaced %d | saved %s" % (n, gone, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
