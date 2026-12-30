"""Place the cells listed in Saved/city.json into their World Partition map.

Each cell gets one ground actor, one shell actor and one actor holding an instanced
component per (part, material). All are spatially loaded, so the running game keeps only
nearby cells in memory. Cells already in the map are replaced, others are left alone.
"""
import asyncio
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
job = json.load(open(ROOT + "Saved/city.json"))
AREA, MAP = job["area"], job["map"]
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if ues.get_editor_world().get_path_name().split(".")[0] != MAP:
    ok = les.load_level(MAP) if EAL.does_asset_exist(MAP) else les.new_level(MAP, True)
    if not ok:
        raise RuntimeError("could not open " + MAP)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
BFL = unreal.SubobjectDataBlueprintFunctionLibrary
tags = {"%s_%d_%d" % (AREA, i, j) for i, j in job["cells"]}
for a in actors.get_all_level_actors():
    if any(str(t) in tags for t in a.tags):
        actors.destroy_actor(a)
kit, mats, count, comps = {}, {}, 0, 0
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


for i, j in job["cells"]:
    tag = "%s_%d_%d" % (AREA, i, j)
    for t, what in (("G", "Ground"), ("S", "Shells")):
        m = asset("/Game/City/%s/SM_%s_%d_%d" % (AREA, t, i, j))
        if m:
            tagged(actors.spawn_actor_from_object(m, unreal.Vector(0, 0, 0)), "%s %d %d" % (what, i, j), tag)
    groups = {}
    for q in json.load(open(ROOT + "SourceData/areas/%s/plan/cell_%d_%d.json" % (AREA, i, j)))["parts"]:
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
        c.set_editor_property("num_custom_data_floats", 1)
        c.set_collision_profile_name("BlockAll" if part not in ("ac_unit", "cornice", "coping", "fire_escape_ladder", "shop_sign") else "NoCollision")
        if part in FAR:
            c.set_cull_distances(0, FAR[part])
        c.add_instances([unreal.Transform(unreal.Vector(q[2] * 100, q[3] * 100, q[4] * 100), unreal.Rotator(roll=0, pitch=0, yaw=q[5]),
                                          unreal.Vector(q[6], q[7], q[8])) for q in qs], False, True)
        for n, q in enumerate(qs):
            c.set_custom_data_value(n, 0, q[9], False)
        count += len(qs)
        comps += 1
        await asyncio.sleep(0)
PROPS = json.load(open(ROOT + "Saved/city_props.json"))
CULL = {"trash_bag": 12000, "box": 9000, "trash_can": 12000, "hydrant": 12000}
for i, j in job["cells"]:
    tag, groups = "%s_%d_%d" % (AREA, i, j), {}
    for q in json.load(open(ROOT + "SourceData/areas/%s/plan/cell_%d_%d.json" % (AREA, i, j))).get("props", []):
        groups.setdefault(q[0], []).append(q)
    if not groups:
        continue
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector((i + .5) * 12800, (j + .5) * 12800, 0))
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
    tagged(a, "Props %d %d" % (i, j), tag)
    root = sds.k2_gather_subobject_data_for_instance(a)[0]
    for name, qs in sorted(groups.items()):
        e = PROPS[name]
        for mesh in e["meshes"]:
            par = unreal.AddNewSubobjectParams()
            par.set_editor_property("parent_handle", root)
            par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
            c = BFL.get_object(BFL.get_data(sds.add_new_subobject(par)[0]))
            c.set_mobility(unreal.ComponentMobility.STATIC)
            c.set_static_mesh(asset(mesh))
            c.set_collision_profile_name("BlockAll" if name in ("car_covered", "lamp", "hydrant") else "NoCollision")
            if name in CULL:
                c.set_cull_distances(0, CULL[name])
            k = e["unit"]
            c.add_instances([unreal.Transform(unreal.Vector(q[1] * 100, q[2] * 100, q[3] * 100), unreal.Rotator(roll=0, pitch=0, yaw=q[4] + e["turn"]),
                                              unreal.Vector(q[5] * k, q[6] * k, q[7] * k)) for q in qs], False, True)
            count += len(qs)
            comps += 1
    await asyncio.sleep(0)
saved = unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
"cells %d | components %d | parts %d | saved %s" % (len(job["cells"]), comps, count, saved)
