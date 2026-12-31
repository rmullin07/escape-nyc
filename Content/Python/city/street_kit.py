"""Import crosswalk paint and traffic lights. The lights change by themselves, on the clock in Tools/city/traffic.py."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MEL, EAL, MP = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
tools, D = unreal.AssetToolsHelpers.get_asset_tools(), "/Game/City/Signals"
CYCLE = 90.0
mp = D + "/M_Signal"
m = unreal.load_asset(mp) if EAL.does_asset_exist(mp) else tools.create_asset("M_Signal", D, unreal.Material, unreal.MaterialFactoryNew())
MEL.delete_all_material_expressions(m)
E = lambda c, y, **k: [e for e in [MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + c), -900, y)] if [e.set_editor_property(a, b) for a, b in k.items()] or True][0]
t, col = E("Time", 0), E("VectorParameter", 200, parameter_name="Color", default_value=unreal.LinearColor(1, 0, 0, 1))
span = {n: E("ScalarParameter", 350 + 90 * i, parameter_name=n, default_value=-1.0) for i, n in enumerate(("On", "Off", "BlinkOn", "BlinkOff"))}
glow = E("ScalarParameter", 750, parameter_name="Glow", default_value=9000.0)
c = E("Custom", 300, code="float t = fmod(T, %.1f);\nfloat a = A < B ? (t >= A && t < B) : (t >= A || t < B);\nfloat b = (t >= C && t < D && frac(t) < 0.55) ? 1 : 0;\nreturn max(a, b);" % CYCLE, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1)
ins = []
for n in "TABCD":
    i = unreal.CustomInput()
    i.set_editor_property("input_name", n)
    ins.append(i)
c.set_editor_property("inputs", ins)
MEL.connect_material_expressions(t, "", c, "T")
for n, k in zip("ABCD", ("On", "Off", "BlinkOn", "BlinkOff")):
    MEL.connect_material_expressions(span[k], "", c, n)
mul = lambda a, b: [e for e in [E("Multiply", 500)] if [MEL.connect_material_expressions(a, "", e, "A"), MEL.connect_material_expressions(b, "", e, "B")]][0]
grid = E("CollectionParameter", 850, collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name="Power")      # dark without power
MEL.connect_material_property(mul(mul(mul(col, c), glow), grid), "", MP.MP_EMISSIVE_COLOR)
MEL.connect_material_property(mul(col, E("Constant", 900, r=.06)), "", MP.MP_BASE_COLOR)
MEL.connect_material_property(E("Constant", 950, r=.25), "", MP.MP_ROUGHNESS)
for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
    m.set_editor_property(f, True)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)


def inst(name, parent, col=None, **num):
    p = D + "/MI_" + name
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MI_" + name, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, parent)
    if col:
        MEL.set_material_instance_vector_parameter_value(i, "Tint" if parent != m else "Color", unreal.LinearColor(*col, 1))
    for k, v in num.items():
        MEL.set_material_instance_scalar_parameter_value(i, k, v)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    return i


R, A, G, W, H = (1, .03, .015), (1, .42, .02), (.03, 1, .42), (.85, .95, 1), (1, .3, .03)
mats = {"sig_red_a": (R, 46.5, 90), "sig_amber_a": (A, 43, 46.5), "sig_green_a": (G, 0, 43), "sig_red_s": (R, 80.5, 51), "sig_amber_s": (A, 77, 80.5), "sig_green_s": (G, 51, 77)}
mats = {k: inst(k, m, c, On=float(a), Off=float(b), BlinkOn=-1.0, BlinkOff=-1.0) for k, (c, a, b) in mats.items()}
# crossing an avenue goes with the street's green, crossing a street with the avenue's
for k, (go, wait, stop) in {"a": (51.0, 58.0, 76.0), "s": (0.0, 6.0, 14.0)}.items():
    mats["sig_walk_" + k] = inst("sig_walk_" + k, m, W, On=go, Off=wait, BlinkOn=-1.0, BlinkOff=-1.0, Glow=6000.0)
    mats["sig_hand_" + k] = inst("sig_hand_" + k, m, H, On=stop, Off=go if go else CYCLE, BlinkOn=wait, BlinkOff=stop, Glow=6000.0)
city = unreal.load_asset("/Game/Materials/M_CitySurface")
mats["sig_pole"] = inst("sig_pole", city, (.16, .17, .17), MacroAmount=.3)
mats["sig_case"] = inst("sig_case", city, (.05, .055, .045), MacroAmount=.3)
mats["paint"] = inst("paint", city, (1.25, 1.25, 1.2), MacroAmount=.8, Desaturate=1.0)
mats["paint_yellow"] = inst("paint_yellow", city, (1.3, .82, .12), MacroAmount=.8, Desaturate=1.0)
for n in ("sig_pole", "sig_case", "paint", "paint_yellow"):
    for par, k in (("Diffuse", "diff"), ("Normal", "nor_dx"), ("ARM", "arm")):
        p = next((q for q in EAL.list_assets("/Game", True) if "grey_plaster_02_" + k in q), None)
        if p:
            MEL.set_material_instance_texture_parameter_value(mats[n], par, unreal.load_asset(p))
    MEL.update_material_instance(mats[n])
    EAL.save_loaded_asset(mats[n])
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr, props, report = unreal.InterchangeManager.get_interchange_manager_scripted(), json.load(open(ROOT + "Saved/city_props.json")), []
for n in ("zebra", "line_yellow", "sig_avenue", "sig_street", "ped_avenue", "ped_street"):
    p = "%s/SM_Sig_%s" % (D, n)
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    par = unreal.ImportAssetParameters()
    par.set_editor_property("is_automated", True)
    par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
    mgr.import_asset(D, unreal.InterchangeManager.create_source_data("%sSourceAssets/Kit/SM_Sig_%s.obj" % (ROOT, n)), par)
    s = unreal.load_asset(p)
    slots = list(s.static_materials)
    for q in slots:
        q.set_editor_property("material_interface", mats[str(q.material_slot_name)])
    s.set_editor_property("static_materials", slots)
    s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    EAL.save_loaded_asset(s)
    b = s.get_bounding_box()
    props[n] = dict(meshes=[p], unit=1.0, turn=0.0)
    report.append("%s %s to %s, %d slots" % (n, [round(v) for v in (b.min.x, b.min.y, b.min.z)], [round(v) for v in (b.max.x, b.max.y, b.max.z)], len(slots)))
json.dump(props, open(ROOT + "Saved/city_props.json", "w"), indent=1)
"\n".join(report)
