"""Place the cells listed in Saved/city.json into their World Partition map.

Each cell gets one ground actor, one shell actor and one actor holding an instanced
component per (part, material). All are spatially loaded, so the running game keeps only
nearby cells in memory. Cells already in the map are replaced, others are left alone.
"""
import asyncio
import json
import math
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
job = json.load(open(ROOT + "Saved/city.json"))
AREA, MAP = job["area"], job["map"]
ONLY = job.get("only")                                 # "props": leave ground, shells and facades alone; "dress": facades and dressing only
ONLY_PROPS = ONLY == "props"
wp = unreal.WorldPartitionBlueprintLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if ues.get_editor_world().get_path_name().split(".")[0] != MAP:
    ok = les.load_level(MAP) if EAL.does_asset_exist(MAP) else les.new_level(MAP, True)
    if not ok:
        raise RuntimeError("could not open " + MAP)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
BFL = unreal.SubobjectDataBlueprintFunctionLibrary
# only loaded actors can be replaced, so load every earlier one first or the map ends up with two of each
KINDS = {"props": ("Props ",), "dress": ("Facades ", "Dress ")}.get(ONLY, ("Props ", "Facades ", "Dress ", "Ground ", "Shells "))
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
mine = {k + "%d %d" % (i, j) for k in KINDS for i, j in job["cells"]}
wp.load_actors([d.guid for d in descs if str(d.label) in mine or str(d.label).startswith("CarTest ")])
gone = 0
for a in actors.get_all_level_actors():
    lab = str(a.get_actor_label())
    if lab.startswith("CarTest ") or lab in mine:      # also a neighbour area's version of a border cell
        gone += 1
        actors.destroy_actor(a)
kit, mats, count, comps = {}, {}, 0, 0
NEAR = {"paper": 6000, "tag": 9000, "neon_open": 9000, "hatch": 7000, "standpipe": 7000, "valve": 4000, "manhole": 7000, "drain": 6000, "litter_a": 5000, "litter_b": 5000, "litter_c": 5000,
        "bike": 10000, "bike_rack": 9000, "newsbox": 10000, "basket": 9000, "post_rules": 12000, "post_names": 15000, "mailbox": 12000, "tree_pit": 9000, "roof_vent": 15000, "cafe_table": 9000, "cafe_chair": 9000}
FAR = {"fire_escape_ladder": 9000, "ac_unit": 14000, "stoop": 25000}


def asset(p):
    if p not in kit:
        kit[p] = unreal.load_asset(p)
    return kit[p]


def tagged(a, label, tag):
    a.set_actor_label(label)
    a.set_folder_path("City/" + AREA)
    a.tags = [unreal.Name(tag)]
    a.set_editor_property("is_spatially_loaded", True)
    return a


ROOMS = ROOT + "SourceData/areas/%s/rooms.json" % AREA      # shops and halls that can be entered, from Tools/city/make_rooms.py
ROOMS = json.load(open(ROOMS)) if os.path.exists(ROOMS) else dict(drop={}, rect=[], sign=[], open=[])
for i, j in [] if ONLY_PROPS else job["cells"]:
    tag = "%s_%d_%d" % (AREA, i, j)
    for t, what in () if ONLY == "dress" else (("G", "Ground"), ("S", "Shells")):
        m = asset("/Game/City/%s/SM_%s_%d_%d" % (AREA, t, i, j))
        if m:
            tagged(actors.spawn_actor_from_object(m, unreal.Vector(0, 0, 0)), "%s %d %d" % (what, i, j), tag)
    dress = "%sSourceData/areas/%s/plan/dress_%d_%d.json" % (ROOT, AREA, i, j)      # shop names, interiors and street wear from Tools/city/dress.py
    dress = json.load(open(dress)) if os.path.exists(dress) else dict(data={}, drop=[], parts=[])
    groups, gone_parts = {}, set(dress["drop"]) | set(ROOMS["drop"].get("%d_%d" % (i, j), []))
    dress["parts"] = [q for q in dress["parts"] if q[0] not in ("paper", "tag", "neon_open", "standpipe") or not any(r[0] < q[2] < r[2] and r[1] < q[3] < r[3] for r in ROOMS["rect"])]
    for q in dress["parts"]:                              # a real shop needs its own name over the door
        for x, y, idx in ROOMS["sign"]:
            if q[0] in ("shop_board", "shop_blade") and abs(q[3] - y) < .6 and abs(q[2] - x) < 2.95:
                q[10] = idx
    for n, q in enumerate(json.load(open(ROOT + "SourceData/areas/%s/plan/cell_%d_%d.json" % (AREA, i, j)))["parts"]):
        if n in gone_parts:
            continue
        q = q[:10] + dress["data"].get(str(n), [])
        groups.setdefault((q[0], q[1] if q[0].startswith(("panel", "wall")) else ""), []).append(q)
    ox, oy = (i + .5) * 128, (j + .5) * 128
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(ox * 100, oy * 100, 0))
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
    tagged(a, "Facades %d %d" % (i, j), tag)
    root = sds.k2_gather_subobject_data_for_instance(a)[0]
    for (part, brick), qs in sorted(groups.items()):
        par = unreal.AddNewSubobjectParams()
        par.set_editor_property("parent_handle", root)
        par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
        h, why = sds.add_new_subobject(par)
        c = BFL.get_object(BFL.get_data(h))
        if not c:
            raise RuntimeError("component not created: %s" % why)
        m = asset("/Game/City/Kit/SM_Kit_" + part)
        c.set_mobility(unreal.ComponentMobility.STATIC)
        c.set_static_mesh(m)
        if brick:
            c.set_material_by_name("wall", asset("/Game/Materials/MC_" + brick))
        c.set_editor_property("num_custom_data_floats", max(len(q) for q in qs) - 9)
        # the unseen boxes placed with the props block along the wall; a body per facade part caused 50-70 ms pauses while streaming
        c.set_collision_profile_name("BlockAll" if part == "stoop" else "NoCollision")
        if part in FAR:
            c.set_cull_distances(0, FAR[part])
        c.add_instances([unreal.Transform(unreal.Vector(q[2] * 100, q[3] * 100, q[4] * 100), unreal.Rotator(roll=0, pitch=0, yaw=q[5]),
                                          unreal.Vector(q[6], q[7], q[8])) for q in qs], False, True)
        for n, q in enumerate(qs):
            for v in range(9, len(q)):
                c.set_custom_data_value(n, v - 9, q[v], False)
        count += len(qs)
        comps += 1
        await asyncio.sleep(0)
    groups = {}
    for q in dress["parts"]:
        groups.setdefault((q[0], q[1]), []).append(q)
    if groups:
        a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(ox * 100, oy * 100, 0))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
        tagged(a, "Dress %d %d" % (i, j), tag)
        root = sds.k2_gather_subobject_data_for_instance(a)[0]
    for (part, brick), qs in sorted(groups.items()):
        par = unreal.AddNewSubobjectParams()
        par.set_editor_property("parent_handle", root)
        par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
        c = BFL.get_object(BFL.get_data(sds.add_new_subobject(par)[0]))
        c.set_mobility(unreal.ComponentMobility.STATIC)
        c.set_static_mesh(asset("/Game/City/Dress/SM_Dress_" + part))
        if brick:
            c.set_material_by_name("wall", asset("/Game/Materials/MC_" + brick))
        c.set_editor_property("num_custom_data_floats", 5)
        c.set_collision_profile_name("BlockAll" if part in ("shed", "newsbox", "mailbox", "basket", "roof_bulkhead") else "NoCollision")
        if part in NEAR:
            c.set_cull_distances(0, NEAR[part])
        c.add_instances([unreal.Transform(unreal.Vector(q[2] * 100, q[3] * 100, q[4] * 100), unreal.Rotator(roll=0, pitch=0, yaw=q[5]), unreal.Vector(q[6], q[7], q[8])) for q in qs], False, True)
        for n, q in enumerate(qs):
            for v in range(5):
                c.set_custom_data_value(n, v, q[9 + v], False)
        count += len(qs)
        comps += 1
        await asyncio.sleep(0)
missing = set()
PROPS = json.load(open(ROOT + "Saved/city_props.json"))
CULL = {"trash_bag": 12000, "box": 9000, "trash_can": 12000, "hydrant": 12000, "bench": 15000, "rail": 11000}
for i, j in [] if ONLY == "dress" else job["cells"]:
    tag, groups = "%s_%d_%d" % (AREA, i, j), {}
    cell = json.load(open(ROOT + "SourceData/areas/%s/plan/cell_%d_%d.json" % (AREA, i, j)))
    for q in cell.get("props", []):
        k = q[0]
        if PROPS.get(k, {}).get("alts"):                 # several shapes for one kind: the place decides which
            k += "#%d" % (int(q[1] * 13.7 + q[2] * 29.3) % len(PROPS[k]["alts"]))
        groups.setdefault(k, []).append(q)
    # the fronts are thin pieces without collision and the shell has no wall behind them: one unseen box per front stops people and cars
    fronts = []
    for s in cell["shells"]:
        flat = {(tuple(p), tuple(q)) for p, q in s["plain"]}                      # these walls are solid already
        for p, q in zip(s["ring"], s["ring"][1:] + s["ring"][:1]):
            w = math.dist(p, q)
            if w > .3 and (tuple(p), tuple(q)) not in flat:
                t, lo, hi = ((q[0] - p[0]) / w, (q[1] - p[1]) / w), s["z"] - 1, s["z"] + s["h"]
                blocks = [(0, w, lo, hi)]
                for o in ROOMS["open"]:                   # leave the doorway of a room free: a block on each side, one above and one below
                    u = [(e[0] - p[0]) * t[0] + (e[1] - p[1]) * t[1] for e in (o["a"], o["b"])]
                    v = [abs((e[1] - p[1]) * t[0] - (e[0] - p[0]) * t[1]) for e in (o["a"], o["b"])]
                    if max(v) < .5 and min(u) > -.2 and max(u) < w + .2:
                        a0, a1 = max(0, min(u)), min(w, max(u))
                        blocks = [b for b in ((0, a0, lo, hi), (a1, w, lo, hi), (a0, a1, lo, o["z"][0]), (a0, a1, o["z"][1], hi)) if b[1] - b[0] > .01 and b[3] - b[2] > .01]
                for u0, u1, z0, z1 in blocks:
                    m = (u0 + u1) / 2
                    x, y = p[0] + t[0] * m - t[1] * .1, p[1] + t[1] * m + t[0] * .1
                    fronts.append(unreal.Transform(unreal.Vector(x * 100, y * 100, (z0 + z1) * 50), unreal.Rotator(roll=0, pitch=0, yaw=math.degrees(math.atan2(t[1], t[0]))), unreal.Vector(u1 - u0, .3, z1 - z0)))
    if not groups and not fronts:
        continue
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector((i + .5) * 12800, (j + .5) * 12800, 0))
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
    tagged(a, "Props %d %d" % (i, j), tag)
    root = sds.k2_gather_subobject_data_for_instance(a)[0]
    if fronts:
        par = unreal.AddNewSubobjectParams()
        par.set_editor_property("parent_handle", root)
        par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
        c = BFL.get_object(BFL.get_data(sds.add_new_subobject(par)[0]))
        c.set_mobility(unreal.ComponentMobility.STATIC)
        c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
        c.set_collision_profile_name("BlockAll")
        c.set_editor_property("hidden_in_game", True)
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("affect_distance_field_lighting", False)
        c.set_editor_property("affect_dynamic_indirect_lighting", False)
        c.add_instances(fronts, False, True)
        comps += 1
    for name, qs in sorted(groups.items()):
        name, _, alt = name.partition("#")
        if name not in PROPS:                         # not imported yet; a later props-only run adds it
            missing.add(name)
            continue
        e = PROPS[name]
        for mesh in [e["alts"][int(alt)]] if alt else e["meshes"]:
            par = unreal.AddNewSubobjectParams()
            par.set_editor_property("parent_handle", root)
            par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
            c = BFL.get_object(BFL.get_data(sds.add_new_subobject(par)[0]))
            c.set_mobility(unreal.ComponentMobility.STATIC)
            c.set_static_mesh(asset(mesh))
            c.set_collision_profile_name("BlockAll" if name.startswith("car_") or name.startswith(("sig_", "tree_")) or name in ("lamp", "hydrant") else "NoCollision")
            if name in CULL:
                c.set_cull_distances(0, CULL[name])
            k, sc, up = e["unit"], e.get("scale", [1, 1, 1]), e.get("drop", 0)
            c.add_instances([unreal.Transform(unreal.Vector(q[1] * 100, q[2] * 100, (q[3] + up) * 100), unreal.Rotator(roll=0, pitch=q[9] if len(q) > 9 else 0, yaw=q[4] + e["turn"]),
                                              unreal.Vector(q[5] * k * sc[0], q[6] * k * sc[1], q[7] * k * sc[2])) for q in qs], False, True)
            if e.get("paint"):                           # a colour for each parked car, from where it stands
                c.set_editor_property("num_custom_data_floats", 1)
                for m, q in enumerate(qs):
                    c.set_custom_data_value(m, 0, float(int(abs(q[1] * 7.31 + q[2] * 12.77) * 100) % 1200) / 100, False)
            count += len(qs)
            comps += 1
    await asyncio.sleep(0)
saved = unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
"replaced %d actors | cells %d | components %d | parts %d | not imported: %s | saved %s" % (gone, len(job["cells"]), comps, count, sorted(missing) or "none", saved)
