"""Import the cars in SourceAssets/cars and add them to Saved/city_props.json with real-world sizes."""
import asyncio
import glob
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MEL, EAL, MP = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
tools, TC, ST = unreal.AssetToolsHelpers.get_asset_tools(), unreal.TextureCompressionSettings, unreal.MaterialSamplerType
D, SRC, report = "/Game/Props/cars", ROOT + "SourceAssets/cars/", []
mp = D + "/M_Car"
if not EAL.does_asset_exist(mp):
    m = tools.create_asset("M_Car", D, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_instanced_static_meshes", True)

    def tex(n, y, k, d):
        e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -800, y)
        e.set_editor_property("parameter_name", n)
        e.set_editor_property("sampler_type", k)
        e.set_editor_property("texture", unreal.load_asset(d))
        return e
    c = tex("Color", 0, ST.SAMPLERTYPE_COLOR, "/Engine/EngineResources/DefaultTexture")
    t = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -800, 250)
    t.set_editor_property("parameter_name", "Tint")
    t.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    x = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -450, 0)
    MEL.connect_material_expressions(c, "RGB", x, "A")
    MEL.connect_material_expressions(t, "", x, "B")
    MEL.connect_material_property(x, "", MP.MP_BASE_COLOR)
    q = tex("MR", 500, ST.SAMPLERTYPE_MASKS, "/Engine/EngineMaterials/DefaultWhiteGrid")
    MEL.connect_material_property(q, "G", MP.MP_ROUGHNESS)
    MEL.connect_material_property(q, "B", MP.MP_METALLIC)
    n = tex("Normal", 750, ST.SAMPLERTYPE_NORMAL, "/Engine/EngineMaterials/DefaultNormal")
    MEL.connect_material_property(n, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
# length, width, height in metres
SIZE = {"hatchback": (4.2, 1.78, 1.48), "suv": (4.75, 1.92, 1.74), "van": (5.7, 2.03, 2.35), "taxi": (4.9, 1.86, 1.66), "sedan": (4.8, 1.84, 1.46)}
props = json.load(open(ROOT + "Saved/city_props.json"))
for f in sorted(glob.glob(SRC + "*.glb")):
    slug = os.path.splitext(os.path.basename(f))[0].replace("-", "_")
    dest = D + "/" + slug
    p = dest + "/SM_" + slug
    if not EAL.does_asset_exist(p):
        ts = []
        for g in glob.glob(SRC + "textures/%s_*.*" % slug):
            t = unreal.AssetImportTask()
            t.filename, t.destination_path, t.destination_name, t.automated, t.save = g.replace("\\", "/"), dest, "T_" + os.path.splitext(os.path.basename(g))[0], True, False
            ts.append(t)
        tools.import_asset_tasks(ts)
        for t in ts:
            a = unreal.load_asset(dest + "/" + t.destination_name)
            if not t.destination_name.endswith("_color"):
                a.set_editor_property("compression_settings", TC.TC_NORMALMAP if t.destination_name.endswith("_normal") else TC.TC_MASKS)
                a.set_editor_property("srgb", False)
                if t.destination_name.endswith("_normal"):
                    a.set_editor_property("flip_green_channel", True)
            EAL.save_loaded_asset(a)
        par = unreal.ImportAssetParameters()
        par.set_editor_property("is_automated", True)
        par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
        before = set(EAL.list_assets(dest, False))
        mgr.import_asset(dest, unreal.InterchangeManager.create_source_data(f.replace("\\", "/")), par)
        new = [q for q in EAL.list_assets(dest, False) if q not in before and isinstance(unreal.load_asset(q), unreal.StaticMesh)]
        EAL.rename_asset(new[0], p)
        await asyncio.sleep(0)
    m = unreal.load_asset(p)
    i = "%s/MI_%s" % (dest, slug)
    i = unreal.load_asset(i) if EAL.does_asset_exist(i) else tools.create_asset("MI_" + slug, dest, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, unreal.load_asset(mp))
    for par, r in (("Color", "color"), ("MR", "mr"), ("Normal", "normal")):
        if EAL.does_asset_exist("%s/T_%s_%s" % (dest, slug, r)):
            MEL.set_material_instance_texture_parameter_value(i, par, unreal.load_asset("%s/T_%s_%s" % (dest, slug, r)))
    if "taxi" in slug:
        MEL.set_material_instance_vector_parameter_value(i, "Tint", unreal.LinearColor(1.0, .62, .04, 1))
    EAL.save_loaded_asset(i)
    m.set_material(0, i)
    m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).add_simple_collisions(m, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(m)
    b = m.get_bounding_box()
    s = b.max - b.min
    L, W, H = next(v for k, v in SIZE.items() if k in slug)
    along = "x" if s.x > s.y else "y"
    k = [L * 100 / s.x, W * 100 / s.y, H * 100 / s.z] if along == "x" else [W * 100 / s.x, L * 100 / s.y, H * 100 / s.z]
    props["car_" + slug] = dict(meshes=[p], unit=1.0, turn=0.0 if along == "x" else -90.0, scale=[round(v, 4) for v in k], drop=round(-b.min.z * k[2] / 100, 4), length=L)
    report.append("%s %.0f x %.0f x %.0f, along %s, scale %s, lift %.2f m" % (slug, s.x, s.y, s.z, along, [round(v, 2) for v in k], -b.min.z * k[2] / 100))
json.dump(props, open(ROOT + "Saved/city_props.json", "w"), indent=1)
"\n".join(report)