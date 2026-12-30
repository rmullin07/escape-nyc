"""Import the bench and the lawn fence made by Tools/city/plan_parks.py. Leaves the crosswalks and signals alone."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
tools, D = unreal.AssetToolsHelpers.get_asset_tools(), "/Game/City/Signals"
city, textures, mats = unreal.load_asset("/Game/Materials/M_CitySurface"), EAL.list_assets("/Game", True), {}
for n, tint, macro in (("bench_wood", (.34, .2, .11), .9), ("bench_iron", (.035, .04, .036), .3)):
    p = D + "/MI_" + n
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MI_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, city)
    MEL.set_material_instance_vector_parameter_value(i, "Tint", unreal.LinearColor(*tint, 1))
    MEL.set_material_instance_scalar_parameter_value(i, "MacroAmount", macro)
    for par, k in (("Diffuse", "diff"), ("Normal", "nor_dx"), ("ARM", "arm")):
        t = next((q for q in textures if "grey_plaster_02_" + k in q), None)
        if t:
            MEL.set_material_instance_texture_parameter_value(i, par, unreal.load_asset(t))
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    mats[n] = i
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr, props, report = unreal.InterchangeManager.get_interchange_manager_scripted(), json.load(open(ROOT + "Saved/city_props.json")), []
for n in ("bench", "rail"):
    p = "%s/SM_Sig_%s" % (D, n)
    if not EAL.does_asset_exist(p):                  # to replace one, delete it in the editor first
        par = unreal.ImportAssetParameters()
        par.set_editor_property("is_automated", True)
        par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
        mgr.import_asset(D, unreal.InterchangeManager.create_source_data("%sSourceAssets/Kit/SM_Sig_%s.obj" % (ROOT, n)), par)
    s = unreal.load_asset(p)
    slots = list(s.static_materials)
    for q in slots:
        q.set_editor_property("material_interface", mats[str(q.material_slot_name)])
    s.set_editor_property("static_materials", slots)
    EAL.save_loaded_asset(s)
    b = s.get_bounding_box()
    props[n] = dict(meshes=[p], unit=1.0, turn=0.0)
    report.append("%s %s to %s, slots %s" % (n, [round(v) for v in (b.min.x, b.min.y, b.min.z)], [round(v) for v in (b.max.x, b.max.y, b.max.z)], [str(q.material_slot_name) for q in slots]))
json.dump(props, open(ROOT + "Saved/city_props.json", "w"), indent=1)
"imported 2 of 2 | " + " | ".join(report)