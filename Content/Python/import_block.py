"""Import every generated mesh with Nanite, assign materials and place it in the level."""
import asyncio
import hashlib
import json
import os
import random
import unreal

GEN = "D:/EscapeNewYork/SourceAssets/Generated/"
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in actors.get_all_level_actors():
    if a.get_folder_path() == "Block":
        actors.destroy_actor(a)
mats, unknown, fresh = {}, set(), 0
REC = "D:/EscapeNewYork/Saved/imported.json"
seen = json.load(open(REC)) if os.path.exists(REC) else {}


def finish(m):
    slots = list(m.static_materials)
    for sm in slots:
        k = str(sm.material_slot_name)
        if k not in mats:
            mats[k] = unreal.load_asset("/Game/Materials/MI_" + k)
        if mats[k]:
            sm.set_editor_property("material_interface", mats[k])
        else:
            unknown.add(k)
    m.set_editor_property("static_materials", slots)   # one rebuild, not one per slot
    # Players must collide with walls and stand on stoops exactly as drawn.
    m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    unreal.EditorAssetLibrary.save_loaded_asset(m)


manifest = json.load(open(GEN + "manifest.json"))
for n, e in enumerate(manifest):
    path, h = "/Game/Block/" + e["name"], hashlib.md5(open(GEN + e["name"] + ".obj", "rb").read()).hexdigest()
    new = seen.get(e["name"]) != h or not unreal.EditorAssetLibrary.does_asset_exist(path)
    par = unreal.ImportAssetParameters()
    par.set_editor_property("is_automated", True)
    par.set_editor_property("replace_existing", True)
    par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
    if new:
        mgr.import_asset("/Game/Block", unreal.InterchangeManager.create_source_data(GEN + e["name"] + ".obj"), par)
    m = unreal.load_asset(path)
    if new:
        finish(m)
        seen[e["name"]] = h
        fresh += 1
    if not e.get("place", True):
        continue
    a = actors.spawn_actor_from_object(m, unreal.Vector(0, 0, 0))
    a.set_actor_label(e["name"] + (" " + e["address"] if e["address"] else ""))
    a.set_folder_path("Block")
    c = a.static_mesh_component
    c.set_default_custom_primitive_data_float(0, 1.0 if e["name"] == "SM_Street" else random.Random(n).uniform(0.72, 1.15))
    if n % 8 == 0:
        await asyncio.sleep(0)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
json.dump(seen, open(REC, "w"))
"imported %d new, placed %d, slots without a material: %s" % (fresh, len(manifest), unknown or "none")
