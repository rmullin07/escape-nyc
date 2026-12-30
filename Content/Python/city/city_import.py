"""Import the kit and the ground/shell meshes of the cells listed in Saved/city.json.

Saved/city.json: {"area": "east_village", "cells": [[i, j], ...], "map": "/Game/Maps/EastVillage"}
Only files that changed since the last import are read again.
"""
import asyncio
import hashlib
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
job = json.load(open(ROOT + "Saved/city.json"))
KIT, CITY = ROOT + "SourceAssets/Kit/", ROOT + "SourceAssets/City/%s/" % job["area"]
REC = ROOT + "Saved/city_imported.json"
seen = json.load(open(REC)) if os.path.exists(REC) else {}
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
mats, unknown, fresh = {}, set(), 0
files = [(KIT + f, "/Game/City/Kit") for f in sorted(os.listdir(KIT)) if f.endswith(".obj")]
for i, j in job["cells"]:
    files += [(CITY + "SM_%s_%d_%d.obj" % (t, i, j), "/Game/City/" + job["area"]) for t in "GS"]
for n, (f, dest) in enumerate(files):
    name = os.path.splitext(os.path.basename(f))[0]
    path, h = dest + "/" + name, hashlib.md5(open(f, "rb").read()).hexdigest()
    if seen.get(path) == h and EAL.does_asset_exist(path):
        continue
    if os.path.getsize(f) == 0:
        continue
    par = unreal.ImportAssetParameters()
    par.set_editor_property("is_automated", True)
    par.set_editor_property("replace_existing", True)
    par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
    mgr.import_asset(dest, unreal.InterchangeManager.create_source_data(f), par)
    m = unreal.load_asset(path)
    slots = list(m.static_materials)
    for s in slots:
        k = str(s.material_slot_name)
        k = "brick_red" if k == "wall" else k
        if k not in mats:
            p = "/Game/Materials/MC_" + k
            mats[k] = unreal.load_asset(p if EAL.does_asset_exist(p) else "/Game/Materials/MI_" + k)
        if mats[k]:
            s.set_editor_property("material_interface", mats[k])
        else:
            unknown.add(k)
    m.set_editor_property("static_materials", slots)
    m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(m)
    seen[path] = h
    fresh += 1
    if n % 6 == 0:
        json.dump(seen, open(REC, "w"))
        await asyncio.sleep(0)
json.dump(seen, open(REC, "w"))
unreal.SystemLibrary.collect_garbage()
"imported %d of %d meshes | slots without a material: %s" % (fresh, len(files), unknown or "none")
