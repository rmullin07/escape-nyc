"""Put the rooms (SourceData/areas/<area>/rooms.json, see Tools/city/make_rooms.py) into the open map. Replaces the earlier ones."""
import json
import random
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
AREA = json.load(open(ROOT + "Saved/city.json"))["area"]
code = open(ROOT + "Content/Python/city/collapse_place.py", encoding="utf-8").read()
wp, actors = unreal.WorldPartitionBlueprintLibrary, unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
wp.load_actors([d.guid for d in descs if str(d.label).startswith("Room ")])
gone = 0
for a in actors.get_all_level_actors():
    if str(a.get_actor_label()).startswith("Room "):
        actors.destroy_actor(a)
        gone += 1
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
plan = json.load(open(ROOT + "SourceData/areas/%s/rooms.json" % AREA))
props = json.load(open(ROOT + "Saved/city_props.json"))
V, n = unreal.Vector, dict(packs=0, lights=0, doors=0, people=0)
CULL = {"full": 3500, "thin": 3500, "few": 3500, "mess": 3500, "fix": 7000}


def mesh(part):
    p = "/Game/City/Rooms/SM_Room_" + part[5:] if part.startswith("room_") else "/Game/City/Dress/SM_Dress_" + part if part.startswith(("litter", "paper")) else props[part]["meshes"][0] if part in ("trash_bag", "box") else "/Game/City/Collapse/SM_Fall_" + part
    m = unreal.load_asset(p)
    if not m:
        raise RuntimeError("no mesh " + p)
    return m


def tidy(a, label):
    a.set_actor_label("Room " + label)
    a.set_folder_path("City/%s/Rooms" % AREA)
    a.set_editor_property("is_spatially_loaded", True)


stage, lamp, door, folk = (EAL.load_blueprint_class("/Game/City/" + p) for p in ("Collapse/BP_Stage", "Rooms/BP_RoomLight", "Rooms/BP_RoomDoor", "Collapse/BP_StageFolk"))
for pi, p in enumerate(plan["packs"]):
    always = p["since"] < 0 and p["till"] > 5         # the room itself is plain scenery, the rest comes and goes
    q0 = p["parts"][0]
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor if always else stage, V(p["at"][0] * 100, p["at"][1] * 100, q0[3] * 100))
    if always:
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
    else:
        a.set_editor_property("From", p["since"])
        a.set_editor_property("To", p["till"])
    tidy(a, "pack %d" % pi)
    root = sds.k2_gather_subobject_data_for_instance(a)[0]
    for q in p["parts"]:
        par = unreal.AddNewSubobjectParams()
        par.set_editor_property("parent_handle", root)
        par.set_editor_property("new_class", unreal.InstancedStaticMeshComponent)
        c = BFL.get_object(BFL.get_data(sds.add_new_subobject(par)[0]))
        c.set_mobility(unreal.ComponentMobility.STATIC)
        c.set_static_mesh(mesh(q[0]))
        c.set_editor_property("num_custom_data_floats", 5)
        last = q[0].split("_")[-1]
        c.set_collision_profile_name("BlockAll" if q[0].startswith("room_") and last not in ("full", "thin", "few", "mess", "candle", "rack") else "NoCollision")
        if last in CULL:
            c.set_cull_distances(0, CULL[last])
        if q[0].startswith("fx_") or last == "glass":
            c.set_editor_property("cast_shadow", False)
        c.add_instances([unreal.Transform(V(q[1] * 100, q[2] * 100, q[3] * 100), unreal.Rotator(roll=0, pitch=0, yaw=q[4]), V(*q[5:8]))], False, True)
        for v in range(5):
            c.set_custom_data_value(0, v, float(q[8 + v]), False)
    n["packs"] += 1
for x, y, z, yaw, w, h, day, dusk, kelvin in plan["lights"]:
    a = actors.spawn_actor_from_class(lamp, V(x * 100, y * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    tidy(a, "light %d" % n["lights"])
    a.set_editor_property("Day", float(day))
    a.set_editor_property("Dusk", float(dusk))
    c = a.get_component_by_class(unreal.RectLightComponent)
    for k, v in dict(source_width=w * 100, source_height=h * 100, temperature=float(kelvin)).items():
        c.set_editor_property(k, v)
    n["lights"] += 1
for x, y, z, yaw, kind in plan["doors"]:
    a = actors.spawn_actor_from_class(door, V(x * 100, y * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    tidy(a, "door %d" % n["doors"])
    a.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(unreal.load_asset("/Game/City/Rooms/SM_Room_door_" + kind))
    n["doors"] += 1
exec(code[code.index("bodies = {"):code.index("for i, (what,")])    # the same people and poses as in the street
met = set()


def fresh_face(rnd, g):
    """Nobody in the rooms looks like somebody else there."""
    b = rnd.choice([q for q in bodies[g] if q not in met] or bodies[g])
    met.add(b)
    return b


for i, (what, x, y, z, yaw, since, till) in enumerate(plan["folk"]):
    rnd = random.Random(i * 7919 + 71)
    g = rnd.choice("mf")
    a = actors.spawn_actor_from_class(folk, V(x * 100, y * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw + 90))
    tidy(a, "person %d" % i)
    clip = "/Game/People/Street/%s_ground_sit_%s" % (g, rnd.choice("ab")) if what == "sit" else "/Game/People/Anim/{0}_{1}/{0}_{1}_max".format(g, rnd.choice(("idle_neutral_01", "idle_neutral_02", "idle_waiting_01")))
    s = unreal.load_asset(clip)
    for k, v in dict(From=float(since), To=float(till), Body=unreal.load_asset(fresh_face(rnd, g)), Clip=s, ClipAt=rnd.uniform(0, s.get_play_length() * .9)).items():
        a.set_editor_property(k, v)
    n["people"] += 1
"rooms in the map: %s, replaced %d | saved %s" % (n, gone, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
