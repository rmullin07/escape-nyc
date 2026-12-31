"""Import the city bus made by Tools/city/make_bus.py and give it plain paint, glass, rubber and lights."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL, D, SRC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, "/Game/Props/cars/city_bus", ROOT + "SourceAssets/Bus/"
tools = unreal.AssetToolsHelpers.get_asset_tools()
# colour, roughness, metal, own light by day
LOOK = {"bus_green": ((.012, .075, .045), .32, 0, 0), "bus_cream": ((.62, .57, .44), .35, 0, 0), "bus_gold": ((.55, .30, .05), .35, .3, 0), "bus_black": ((.012, .012, .013), .55, 0, 0),
        "bus_glass": ((.012, .017, .02), .06, 0, 0), "bus_amber": ((.7, .22, .01), .3, 0, .4), "bus_red": ((.35, .008, .008), .3, 0, .5), "bus_lamp": ((.8, .8, .75), .12, 0, 1.2), "bus_led": ((1, .38, .04), .6, 0, 7),
        "bus_mirror": ((.7, .72, .75), .05, 1, 0), "bus_tyre": ((.018, .018, .018), .9, 0, 0), "bus_rim": ((.42, .43, .45), .38, .9, 0)}
p = D + "/M_Bus"
if EAL.does_asset_exist(p):
    m = unreal.load_asset(p)
    MEL.delete_all_material_expressions(m)
else:
    m = tools.create_asset("M_Bus", D, unreal.Material, unreal.MaterialFactoryNew())
c = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, 0)
c.set_editor_property("parameter_name", "Paint")
MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
for i, (n, prop) in enumerate((("Rough", unreal.MaterialProperty.MP_ROUGHNESS), ("Metal", unreal.MaterialProperty.MP_METALLIC))):
    s = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 200 + 100 * i)
    s.set_editor_property("parameter_name", n)
    MEL.connect_material_property(s, "", prop)
g = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 450)
g.set_editor_property("parameter_name", "Glow")
x = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 400)
MEL.connect_material_expressions(c, "", x, "A")
MEL.connect_material_expressions(g, "", x, "B")
MEL.connect_material_property(x, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
m.set_editor_property("used_with_nanite", True)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
for n, (rgb, rough, metal, glow) in LOOK.items():
    q = "%s/MI_%s" % (D, n)
    i = unreal.load_asset(q) if EAL.does_asset_exist(q) else tools.create_asset("MI_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, m)
    MEL.set_material_instance_vector_parameter_value(i, "Paint", unreal.LinearColor(*rgb, 1))
    for k, v in (("Rough", rough), ("Metal", metal), ("Glow", glow)):
        MEL.set_material_instance_scalar_parameter_value(i, k, float(v))
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr, unknown, size = unreal.InterchangeManager.get_interchange_manager_scripted(), set(), []
for n in ("SM_Bus_body", "SM_Bus_wheel"):
    par = unreal.ImportAssetParameters()
    for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
        par.set_editor_property(k, v)
    mgr.import_asset(D, unreal.InterchangeManager.create_source_data(SRC + n + ".obj"), par)
    s = unreal.load_asset("%s/%s" % (D, n))
    slots = list(s.static_materials)
    for q in slots:
        k = "%s/MI_%s" % (D, q.material_slot_name)
        q.set_editor_property("material_interface", unreal.load_asset(k)) if EAL.does_asset_exist(k) else unknown.add(str(q.material_slot_name))
    s.set_editor_property("static_materials", slots)
    if n.endswith("body"):
        s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).add_simple_collisions(s, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(s)
    b = s.get_bounding_box()
    size.append([round(v) for v in (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z)])
f, bus = ROOT + "Saved/city_props.json", json.load(open(SRC + "bus.json"))
props = json.load(open(f))
props["bus_city"] = dict(meshes=[D + "/SM_Bus_body"], unit=1.0, turn=-90.0, scale=[1, 1, 1], drop=0.0, length=bus["length"], body=D + "/SM_Bus_body", wheel=[D + "/SM_Bus_wheel"] * 4, wheels=bus["wheels"])
json.dump(props, open(f, "w"), indent=1)
"bus %s | wheel %s | no material for %s" % (size[0], size[1], unknown or "none")