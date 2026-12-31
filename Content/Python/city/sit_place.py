"""Seat people at the outdoor tables (SourceData/areas/<area>/tables.json, see plan_tables.py). Replaces the earlier ones."""
import asyncio
import json
import math
import random
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
job = json.load(open(ROOT + "Saved/city.json"))
AREA, cells = job["area"], {tuple(c) for c in job["cells"]}
FOLDER, rnd = "City/%s/Tables" % AREA, random.Random(91)
actors, wp = unreal.get_editor_subsystem(unreal.EditorActorSubsystem), unreal.WorldPartitionBlueprintLibrary
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
wp.load_actors([d.guid for d in descs if str(d.label).startswith("Seated ")])
for a in actors.get_all_level_actors():
    if str(a.get_actor_label()).startswith("Seated ") and str(a.get_folder_path()) == FOLDER:
        actors.destroy_actor(a)
folk = {"m": [], "f": []}
for p in sorted(EAL.list_assets("/Game/People", True)):
    q = p.split(".")[0].split("/")
    # Male_Adult_17 wears a real sportswear logo, and this city uses no real brands
    if q[-1] == q[-2] and "Adult" in q[-1] and q[-1] != "Male_Adult_17":
        folk["f" if "Female" in q[-1] else "m"].append("/".join(q))
bag, n = {"m": [], "f": []}, 0
SEAT = {"m": -.045, "f": -.075}                      # hips of the clips lie .58 and .61 m up; the chair is .466 m high
for i, (x, y, z, yaw, rank) in enumerate(json.load(open(ROOT + "SourceData/areas/%s/tables.json" % AREA))["sitting"]):
    if (math.floor(x / 128), math.floor(y / 128)) not in cells:
        continue
    g = rnd.choice("mf")
    if not bag[g]:
        bag[g] = folk[g][:]
        rnd.shuffle(bag[g])
    k = "%s_sit_table_%s" % (g, rnd.choice(("breathe_01", "idle_look_around", "idle_neutral_01", "idle_relaxed_01")))
    s = unreal.load_asset("/Game/People/Anim/%s/%s_max" % (k, k))
    w = math.radians(yaw)
    back = -.05                                      # hips towards the back of the seat
    a = actors.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector((x - math.sin(w) * back) * 100, (y + math.cos(w) * back) * 100, (z + SEAT[g]) * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    a.set_actor_label("Seated %d" % i)
    a.set_folder_path(FOLDER)
    a.set_editor_property("is_spatially_loaded", True)
    d, c = unreal.SingleAnimationPlayData(), a.skeletal_mesh_component
    for key, v in (("anim_to_play", s), ("saved_looping", True), ("saved_playing", True), ("saved_position", rnd.uniform(0, s.get_play_length())), ("saved_play_rate", rnd.uniform(.9, 1.05))):
        d.set_editor_property(key, v)
    c.set_editor_property("skeletal_mesh_asset", unreal.load_asset(bag[g].pop()))
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    c.set_editor_property("animation_data", d)
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("enable_update_rate_optimizations", True)
    c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
    c.set_editor_property("ld_max_draw_distance", 9000.0)
    n += 1
    if n % 20 == 0:
        await asyncio.sleep(0)
"seated %d | saved %s" % (n, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))