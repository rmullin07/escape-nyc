"""Import the extra Poly Haven models and write Saved/city_props.json: prop name -> meshes and base scale."""
import asyncio
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MEL, EAL, MP = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
tools, TC = unreal.AssetToolsHelpers.get_asset_tools(), unreal.TextureCompressionSettings
SRC = ROOT + "SourceAssets/"
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
report = []
for mm in ("M_Prop", "M_Leaf"):
    m = unreal.load_asset("/Game/Materials/" + mm)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


def instance(folder, slot, stem, leaf):
    p = "/Game/Materials/MI_" + slot
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MI_" + slot, "/Game/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, unreal.load_asset("/Game/Materials/" + ("M_Leaf" if leaf else "M_Prop")))
    for par, k in (("Diffuse", "diff"), ("Normal", "nor_gl"), ("Rough", "rough"), ("Metal", "metal"), ("Alpha", "alpha")):
        tp = "/Game/Props/%s/T_%s_%s_2k" % (folder, stem, k)
        if EAL.does_asset_exist(tp):
            MEL.set_material_instance_texture_parameter_value(i, par, unreal.load_asset(tp))
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    return i


for n in ("jacaranda_tree", "island_tree_02", "covered_car"):
    dest, td = "/Game/Props/" + n, SRC + n + "/textures/"
    mesh = dest + "/" + n + "_2k"
    if not EAL.does_asset_exist(mesh):
        tasks = []
        for f in sorted(os.listdir(td)):
            t = unreal.AssetImportTask()
            t.filename, t.destination_path, t.destination_name = td + f, dest, "T_" + os.path.splitext(f)[0]
            t.automated, t.save, t.replace_existing = True, False, True
            tasks.append(t)
        tools.import_asset_tasks(tasks)
        for f in os.listdir(td):
            b = os.path.splitext(f)[0]
            t = unreal.load_asset(dest + "/T_" + b)
            if "_nor_gl" in b:
                t.set_editor_property("compression_settings", TC.TC_NORMALMAP)
                t.set_editor_property("srgb", False)
                t.set_editor_property("flip_green_channel", True)
            elif "_diff" not in b:
                t.set_editor_property("compression_settings", TC.TC_MASKS)
                t.set_editor_property("srgb", False)
            EAL.save_loaded_asset(t)
        await asyncio.sleep(0)
        par = unreal.ImportAssetParameters()
        par.set_editor_property("is_automated", True)
        par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
        mgr.import_asset(dest, unreal.InterchangeManager.create_source_data("%s%s/%s_2k.fbx" % (SRC, n, n)), par)
        await asyncio.sleep(0)
    m = unreal.load_asset(mesh)
    slots = list(m.static_materials)
    for s in slots:
        k = str(s.material_slot_name)
        stem = next((c for c in (k, k.replace("_trunk", ""), k + "es", k.replace("branch", "branches"), n) if EAL.does_asset_exist("%s/T_%s_diff_2k" % (dest, c))), None)
        report.append("%s slot %s -> %s" % (n, k, stem))
        s.set_editor_property("material_interface", instance(n, k, stem or n, "leaves" in k))
    m.set_editor_property("static_materials", slots)
    m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    EAL.save_loaded_asset(m)
    unreal.SystemLibrary.collect_garbage()
P = "/Game/Props/"
T = {"tree_a": [P + "tree_small_02/tree_small_02_2k"], "tree_b": [P + "jacaranda_tree/jacaranda_tree_2k"], "tree_c": [P + "island_tree_02/island_tree_02_2k"],
     "lamp": ["/Game/Block/SM_CobraLamp"], "car_covered": [P + "covered_car/covered_car_2k"], "trash_bag": [P + "trashbag/trashbag_2k"],
     "box": [P + "cardboard_box_01/cardboard_box_01_2k"], "hydrant": [P + "fire_hydrant/fire_hydrant%s_aged" % s for s in ("", "_cap_01", "_cap_02", "_cap_03", "_chain")],
     "trash_can": [P + "metal_trash_can/metal_trash_can" + s for s in ("", "_handle_left", "_handle_right")]}
old = json.load(open(ROOT + "Saved/city_props.json")) if os.path.exists(ROOT + "Saved/city_props.json") else {}
out = {k: v for k, v in old.items() if k not in T}       # cars are added by car_import.py
for k, ms in T.items():
    b = unreal.load_asset(ms[0]).get_bounding_box()
    sz = b.max - b.min
    # tree scale in the plan is a height in metres, everything else is a plain factor
    out[k] = dict(meshes=ms, unit=100.0 / sz.z if k.startswith("tree") else 1.0, turn=90.0 if k == "car_covered" and sz.y > sz.x else 0.0)
    report.append("%s %.0f x %.0f x %.0f cm, base %.0f" % (k, sz.x, sz.y, sz.z, b.min.z))
json.dump(out, open(ROOT + "Saved/city_props.json", "w"), indent=1)
"\n".join(report)
