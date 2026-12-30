"""Import the Poly Haven models, build their materials from the supplied maps, save."""
import asyncio
import os
import unreal

ROOT = "D:/EscapeNewYork/SourceAssets/"
MEL, EAL, MP = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
tools = unreal.AssetToolsHelpers.get_asset_tools()
ST, TC = unreal.MaterialSamplerType, unreal.TextureCompressionSettings
NAMES = ["fire_hydrant", "metal_trash_can", "trashbag", "street_lamp_01", "utility_box_01", "cardboard_box_01", "tree_small_02"]
report = []


def master(name, masked):
    p = "/Game/Materials/" + name
    m = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset(name, "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    y = [0]

    def smp(pn, kind, tex):
        y[0] += 260
        e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -600, y[0])
        e.set_editor_property("parameter_name", pn)
        e.set_editor_property("texture", unreal.load_asset(tex))
        e.set_editor_property("sampler_type", kind)
        return e
    P = "/Game/Surfaces/grey_plaster_02/T_grey_plaster_02_"
    MEL.connect_material_property(smp("Diffuse", ST.SAMPLERTYPE_COLOR, P + "diff"), "RGB", MP.MP_BASE_COLOR)
    MEL.connect_material_property(smp("Normal", ST.SAMPLERTYPE_NORMAL, P + "nor_dx"), "RGB", MP.MP_NORMAL)
    MEL.connect_material_property(smp("Rough", ST.SAMPLERTYPE_MASKS, P + "arm"), "R", MP.MP_ROUGHNESS)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        d = smp("Diffuse", ST.SAMPLERTYPE_COLOR, P + "diff")
        for k, prop in ((0.42, MP.MP_BASE_COLOR), (0.16, MP.MP_SUBSURFACE_COLOR)):   # leaves are dark; light glows through a little
            e = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, y[0])
            e.set_editor_property("const_b", k)
            MEL.connect_material_expressions(d, "RGB", e, "A")
            MEL.connect_material_property(e, "", prop)
        sp = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -250, 0)
        sp.set_editor_property("r", 0.15)
        MEL.connect_material_property(sp, "", MP.MP_SPECULAR)
        MEL.connect_material_property(smp("Alpha", ST.SAMPLERTYPE_MASKS, P + "arm"), "R", MP.MP_OPACITY_MASK)
    else:
        MEL.connect_material_property(smp("Metal", ST.SAMPLERTYPE_MASKS, P + "arm"), "B", MP.MP_METALLIC)
    m.set_editor_property("used_with_nanite", True)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


solid, leaf = master("M_Prop", False), master("M_Leaf", True)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.DO_NOT_COMBINE)
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
black = None
for n in NAMES:
    dest = "/Game/Props/" + n
    td = ROOT + n + "/textures/"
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
    par = unreal.ImportAssetParameters()
    par.set_editor_property("is_automated", True)
    par.set_editor_property("replace_existing", True)
    par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
    mgr.import_asset(dest, unreal.InterchangeManager.create_source_data("%s%s/%s_2k.fbx" % (ROOT, n, n)), par)
    await asyncio.sleep(0)
    for p in EAL.list_assets(dest):
        m = unreal.load_asset(p)
        if isinstance(m, unreal.StaticMesh):
            b = m.get_bounding_box()
            sz = b.max - b.min
            report.append("%s | %.0f x %.0f x %.0f cm | base z %.0f | slots %s" % (p.split(".")[-1], sz.x, sz.y, sz.z, b.min.z, [str(x.material_slot_name) for x in m.static_materials]))
    unreal.SystemLibrary.collect_garbage()
"\n".join(report)
