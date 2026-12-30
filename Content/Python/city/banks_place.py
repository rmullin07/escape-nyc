"""Import the far river banks, make their material and put them into the open map. Replaces earlier ones."""
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
tools, actors = unreal.AssetToolsHelpers.get_asset_tools(), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
p = "/Game/Materials/M_FarBank"
m = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("M_FarBank", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
MEL.delete_all_material_expressions(m)


def node(cls):
    return MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -800, 0)


# walls get a colour per 22 m block and rows of windows, flat faces are roofs and streets; windows blend away before they flicker
code = """float3 p = P / 100.0; float3 q = floor(p / 22.0);
float h = frac(sin(dot(q.xy, float2(12.99, 78.23))) * 43758.5);
float g = frac(sin(dot(floor(p.xy / 9.0), float2(39.3, 11.1))) * 24634.6);
if (N.z > .5) return p.z < -7.0 ? lerp(float3(.10,.11,.075), float3(.13,.125,.12), step(.45, g)) : lerp(float3(.09,.088,.085), float3(.2,.195,.185), h);
float3 c = h < .4 ? float3(.19,.085,.06) : h < .65 ? float3(.26,.19,.125) : h < .85 ? float3(.24,.23,.215) : float3(.11,.13,.15);
float u = dot(p.xy, normalize(float2(-N.y, N.x) + 1e-5));
float2 w = float2(frac(u / 2.7), frac((p.z + 7.7) / 3.3));
float s = max(fwidth(u) / 2.7, fwidth(p.z) / 3.3);
float win = step(.3, w.x) * step(w.x, .7) * step(.25, w.y) * step(w.y, .75);
return c * (.85 + .3 * g) * lerp(1, .3, lerp(win, .2, saturate(s * 2.5 - .3)));"""
c = node("Custom")
c.set_editor_property("code", code)
c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
pins = []
for n in ("P", "N"):
    i = unreal.CustomInput()
    i.set_editor_property("input_name", n)
    pins.append(i)
c.set_editor_property("inputs", pins)
MEL.connect_material_expressions(node("WorldPosition"), "", c, "P")
MEL.connect_material_expressions(node("VertexNormalWS"), "", c, "N")
MEL.connect_material_property(c, "", MP.MP_BASE_COLOR)
k = node("Constant")
k.set_editor_property("r", .85)
MEL.connect_material_property(k, "", MP.MP_ROUGHNESS)
m.set_editor_property("used_with_nanite", True)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
for a in actors.get_all_level_actors():
    if str(a.get_actor_label()).startswith("Far bank "):
        actors.destroy_actor(a)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
done = []
for side in ("west", "east"):
    par = unreal.ImportAssetParameters()
    par.set_editor_property("is_automated", True)
    par.set_editor_property("replace_existing", True)
    par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
    unreal.InterchangeManager.get_interchange_manager_scripted().import_asset("/Game/City", unreal.InterchangeManager.create_source_data(ROOT + "SourceAssets/City/SM_Bank_%s.obj" % side), par)
    mesh = unreal.load_asset("/Game/City/SM_Bank_" + side)
    slots = list(mesh.static_materials)
    for s in slots:
        s.set_editor_property("material_interface", m)
    mesh.set_editor_property("static_materials", slots)
    EAL.save_loaded_asset(mesh)
    a = actors.spawn_actor_from_object(mesh, unreal.Vector(0, 0, 0))
    a.set_actor_label("Far bank " + side)
    a.set_folder_path("City")
    a.set_editor_property("is_spatially_loaded", False)
    b = a.static_mesh_component
    b.set_editor_property("cast_shadow", False)
    b.set_editor_property("affect_distance_field_lighting", False)
    b.set_collision_profile_name("NoCollision")
    e = mesh.get_bounds().box_extent
    done.append("%s %.1f x %.1f km" % (side, e.x / 5e4, e.y / 5e4))
"banks %s | saved %s" % (done, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))