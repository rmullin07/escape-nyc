"""Light a city map: the approved St Marks sun and sky, with more light in the shade."""
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
src = open(ROOT + "Content/Python/lighting.py", encoding="utf-8").read()
exec(src[:src.rindex("unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)")])
sl.set_editor_property("intensity", 2.2)
put("local_exposure_shadow_contrast_scale", 0.42)
put("lumen_scene_lighting_quality", 1.0)
pp.set_editor_property("settings", s)
fog.set_editor_property("fog_density", 0.012)
for a in actors.get_all_level_actors():
    if a.get_folder_path() == "Lighting":
        a.set_editor_property("is_spatially_loaded", False)
if not any(isinstance(a, unreal.PlayerStart) for a in actors.get_all_level_actors()):
    p = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(3000, 0, 150))
    p.set_editor_property("is_spatially_loaded", False)
"lit, saved %s" % unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
