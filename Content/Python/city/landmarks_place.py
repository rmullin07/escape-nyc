"""Put the landmarks and the skyline into the open city map. Replaces earlier ones. They are always loaded, so nothing ever pops up."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
actors, F = unreal.get_editor_subsystem(unreal.EditorActorSubsystem), "/Game/City/Landmarks/"
L, S = json.load(open(ROOT + "SourceAssets/Landmarks/landmarks.json")), json.load(open(ROOT + "SourceAssets/Landmarks/skyline.json"))
S.update(json.load(open(ROOT + "SourceAssets/Landmarks/farcity.json")))
for a in actors.get_all_level_actors():
    if str(a.get_folder_path()) == "City/Skyline":
        actors.destroy_actor(a)
n = 0
for k, e in list(L.items()) + list(S.items()):
    m = unreal.load_asset(F + k)
    if not m:
        raise RuntimeError("not imported: " + k)
    a = actors.spawn_actor_from_object(m, unreal.Vector(e["at"][0] * 100, e["at"][1] * 100, e.get("ground", 0) * 100))
    a.set_actor_label(("Skyline " if k.startswith(("sky_", "far_")) else "Landmark ") + k)
    a.set_folder_path("City/Skyline")
    a.set_editor_property("is_spatially_loaded", False)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.STATIC)
    if k.startswith(("sky_", "far_")):                         # seen from afar only
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("affect_distance_field_lighting", False)
        c.set_editor_property("cast_shadow", False)
    n += 1
"skyline actors %d | saved %s" % (n, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
