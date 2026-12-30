"""Import the cars cut by Tools/city/split_cars.py: a body and four wheels each, for cars that drive."""
import asyncio
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, D, SRC = unreal.EditorAssetLibrary, "/Game/Props/cars", ROOT + "SourceAssets/cars/split/"
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
props, report = json.load(open(ROOT + "Saved/city_props.json")), []
for slug, e in json.load(open(SRC + "wheels.json")).items():
    dest, got = "%s/%s" % (D, slug), []
    for part in ["body"] + ["wheel%d" % i for i in range(4)]:
        p = "%s/SM_%s_%s" % (dest, slug, part)
        if not EAL.does_asset_exist(p):
            par = unreal.ImportAssetParameters()
            par.set_editor_property("is_automated", True)
            par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
            before = set(EAL.list_assets(dest, False))
            mgr.import_asset(dest, unreal.InterchangeManager.create_source_data("%s%s_%s.glb" % (SRC, slug, part)), par)
            new = [q for q in EAL.list_assets(dest, False) if q not in before and isinstance(unreal.load_asset(q), unreal.StaticMesh)]
            EAL.rename_asset(new[0], p)
        m = unreal.load_asset(p)
        mi = "%s/MI_%s" % (dest, slug)
        if "taxi" in slug and part != "body":        # the yellow is a tint, and tyres must stay black
            if not EAL.does_asset_exist(mi + "_wheel"):
                w = EAL.duplicate_asset(mi, mi + "_wheel")
                unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(w, "Tint", unreal.LinearColor(1, 1, 1, 1))
                EAL.save_loaded_asset(w)
            mi += "_wheel"
        m.set_material(0, unreal.load_asset(mi))
        if part == "body":
            m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).add_simple_collisions(m, unreal.ScriptCollisionShapeType.BOX)
        EAL.save_loaded_asset(m)
        got.append(p)
    b = unreal.load_asset(got[0]).get_bounding_box()
    w = unreal.load_asset(got[1]).get_bounding_box()
    props["car_" + slug].update(body=got[0], wheel=got[1:], wheels=[v[:4] for v in e["wheels"]])
    report.append("%s body %s to %s, wheel %s to %s" % (slug, [round(v) for v in (b.min.x, b.min.y, b.min.z)], [round(v) for v in (b.max.x, b.max.y, b.max.z)], [round(v) for v in (w.min.x, w.min.y, w.min.z)], [round(v) for v in (w.max.x, w.max.y, w.max.z)]))
    await asyncio.sleep(0)
json.dump(props, open(ROOT + "Saved/city_props.json", "w"), indent=1)
"\n".join(report)
