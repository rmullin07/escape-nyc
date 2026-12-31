"""Import Microsoft Rocketbox people, dogs and movement clips from SourceAssets/rocketbox (MIT licence).

Everything found there and not yet in the project is imported. People share one skeleton per
body type, so every clip works on every person of that type.
"""
import asyncio
import glob
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC, DST = ROOT + "SourceAssets/rocketbox/", "/Game/People/"
EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
tools, TC = unreal.AssetToolsHelpers.get_asset_tools(), unreal.TextureCompressionSettings
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
report = []


def master(name, masked):
    p = DST + name
    if EAL.does_asset_exist(p):
        return unreal.load_asset(p)
    m = tools.create_asset(name, DST[:-1], unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("opacity_mask_clip_value", 0.35)

    def tex(par, y, kind, default):
        e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, y)
        e.set_editor_property("parameter_name", par)
        e.set_editor_property("sampler_type", kind)
        e.set_editor_property("texture", unreal.load_asset(default))
        return e
    ST = unreal.MaterialSamplerType
    d = tex("Diffuse", 0, ST.SAMPLERTYPE_COLOR, "/Engine/EngineResources/DefaultTexture")
    MEL.connect_material_property(d, "RGB", MP.MP_BASE_COLOR)
    if masked:
        MEL.connect_material_property(d, "A", MP.MP_OPACITY_MASK)
        k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 300)
        k.set_editor_property("r", 0.6)
        MEL.connect_material_property(k, "", MP.MP_ROUGHNESS)
    else:
        n = tex("Normal", 300, ST.SAMPLERTYPE_NORMAL, "/Engine/EngineMaterials/DefaultNormal")
        MEL.connect_material_property(n, "RGB", MP.MP_NORMAL)
        s = tex("Specular", 600, ST.SAMPLERTYPE_MASKS, "/Engine/EngineMaterials/DefaultWhiteGrid")
        l = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -300, 600)
        l.set_editor_property("const_a", 0.85)     # dull cloth and skin; bright spots in the map are shinier
        l.set_editor_property("const_b", 0.35)
        MEL.connect_material_expressions(s, "R", l, "Alpha")
        MEL.connect_material_property(l, "", MP.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def textures(files, dest):
    tasks = []
    for f in files:
        b = os.path.splitext(os.path.basename(f))[0]
        if not EAL.does_asset_exist(dest + "/T_" + b):
            t = unreal.AssetImportTask()
            t.filename, t.destination_path, t.destination_name, t.automated, t.save = f, dest, "T_" + b, True, False
            tasks.append(t)
    if tasks:
        tools.import_asset_tasks(tasks)
    for t in tasks:
        a = unreal.load_asset(dest + "/" + t.destination_name)
        if t.destination_name.endswith("_normal"):
            a.set_editor_property("compression_settings", TC.TC_NORMALMAP)
            a.set_editor_property("srgb", False)
        elif not t.destination_name.endswith("_color"):
            a.set_editor_property("compression_settings", TC.TC_MASKS)
            a.set_editor_property("srgb", False)
        if "_body_" in t.destination_name or "specular" in t.destination_name:
            a.set_editor_property("max_texture_size", 1024)
        EAL.save_loaded_asset(a)


def fbx(f, dest, skeleton=None, anim=False):
    before = set(EAL.list_assets(dest, False)) if EAL.does_directory_exist(dest) else set()
    pipe = unreal.InterchangeGenericAssetsPipeline()
    pipe.material_pipeline.set_editor_property("import_materials", False)
    pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
    pipe.mesh_pipeline.set_editor_property("import_static_meshes", False)
    pipe.mesh_pipeline.set_editor_property("create_physics_asset", False)
    pipe.animation_pipeline.set_editor_property("import_animations", anim)
    c = pipe.common_skeletal_meshes_and_animations_properties
    if skeleton:
        c.set_editor_property("skeleton", skeleton)
    c.set_editor_property("import_only_animations", anim)
    par = unreal.ImportAssetParameters()
    par.set_editor_property("is_automated", True)
    par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
    mgr.import_asset(dest, unreal.InterchangeManager.create_source_data(f), par)
    return [unreal.load_asset(p) for p in sorted(set(EAL.list_assets(dest, False)) - before)]


SKEL, new, AT_ONCE = {}, 0, 6                       # a few people a run: the editor keeps everything it imports in memory. Run again until nothing is "left"
solid, hair = master("M_Person", False), master("M_PersonHair", True)
bodies = sorted(glob.glob(SRC + "Avatars/*/*/Export/*_facial.fbx") + glob.glob(SRC + "Animals/*/Export/*.fbx"))
for f in bodies:
    f = f.replace("\\", "/")
    name = f.split("/")[-3]
    kind = name if name.startswith("Dog") else "Female" if "Female" in name else "Male"
    dest = DST + name
    body = f.replace("_facial.fbx", ".fbx")
    sk = "%s/%s" % (dest, name)
    if EAL.does_asset_exist(sk):
        if kind not in SKEL:
            SKEL[kind] = unreal.load_asset(sk).skeleton
        continue
    if new >= AT_ONCE:
        report.append("left: " + name)
        continue
    new += 1
    if True:
        textures(sorted(t for t in glob.glob(os.path.dirname(os.path.dirname(f)) + "/Textures/*.tga") if " " not in os.path.basename(t)), dest)   # one has a stray copy
        got = fbx(body, dest, SKEL.get(kind))
        report.append("%s -> %s" % (name, ", ".join("%s (%s)" % (a.get_name(), a.get_class().get_name()) for a in got if a)))
    mesh = unreal.load_asset(sk)
    if not isinstance(mesh, unreal.SkeletalMesh):
        report.append("no skeletal mesh for " + name)
        continue
    SKEL.setdefault(kind, mesh.skeleton)
    slots = list(mesh.materials)
    for s in slots:
        k = str(s.material_slot_name)
        masked = "opacity" in k
        p = dest + "/MI_" + k
        i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MI_" + k, dest, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(i, hair if masked else solid)
        for par, suf in (("Diffuse", "_color"), ("Normal", "_normal"), ("Specular", "_specular")):
            tp = "%s/T_%s%s" % (dest, k, suf)
            if EAL.does_asset_exist(tp) and not (masked and par != "Diffuse"):
                MEL.set_material_instance_texture_parameter_value(i, par, unreal.load_asset(tp))
        MEL.update_material_instance(i)
        EAL.save_loaded_asset(i)
        s.set_editor_property("material_interface", i)
    mesh.set_editor_property("materials", slots)
    b = mesh.get_bounds().box_extent
    report.append("%s: slots %s, height %.0f cm, skeleton %s" % (name, [str(s.material_slot_name) for s in slots], b.z * 2, mesh.skeleton.get_name()))
    EAL.save_directory(dest, False, True)
    unreal.SystemLibrary.collect_garbage()
    await asyncio.sleep(0)
for f in sorted(glob.glob(SRC + "Animations/*/*.fbx")) if new < 3 else []:
    b = os.path.basename(f).replace(".max.fbx", "").replace(" ", "_")
    kind = "Female" if b.startswith("f_") else "Male"
    dest = "%sAnim/%s" % (DST, b)
    if EAL.does_directory_exist(dest) or kind not in SKEL:
        continue
    got = fbx(f, dest, SKEL[kind], True)
    for a in got:
        if isinstance(a, unreal.AnimSequence):
            report.append("%s: %.2f s, %s" % (b, a.get_play_length(), a.get_path_name().split(".")[0]))
    if not got:
        report.append(b + ": nothing imported")
    EAL.save_directory(dest, False, True)
    await asyncio.sleep(0)
"\n".join(report)