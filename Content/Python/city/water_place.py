"""Import the river mesh, make its material and put it into the open map. Replaces an earlier one."""
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
tools, actors = unreal.AssetToolsHelpers.get_asset_tools(), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
p = "/Game/Materials/M_Water"
m = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("M_Water", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
MEL.delete_all_material_expressions(m)


def node(cls, **kw):
    e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -800, 0)
    for k, v in kw.items():
        e.set_editor_property(k, v)
    return e


# waves: three moving layers of sines on world position give the slope of the surface
code = """float2 p = P.xy / 100.0; float2 s = 0; float d = length(P - C) / 100.0;
float2 dir[7] = {float2(.8,.6), float2(-.3,.95), float2(.98,-.2), float2(.5,-.87), float2(-.77,-.64), float2(.1,1), float2(-.95,.31)};
float len[7] = {11.0, 7.3, 4.1, 2.3, 1.37, .83, .47};
for (int i = 0; i < 7; i++) {
  float k = 6.2832 / len[i];
  float bend = sin(dot(p, dir[(i + 3) % 7]) * k * .31 + T * .4) * 1.7;
  float fade = saturate(1.0 - d / (len[i] * 320.0));
  s += dir[i] * cos(dot(p, dir[i]) * k - T * sqrt(9.8 * k) * .8 + bend) * .045 * fade;
}
return normalize(float3(-s, 1));"""
wave = node("Custom", code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
pins = []
for n in ("P", "C", "T"):
    c = unreal.CustomInput()
    c.set_editor_property("input_name", n)
    pins.append(c)
wave.set_editor_property("inputs", pins)
for n, e in (("P", node("WorldPosition")), ("C", node("CameraPositionWS")), ("T", node("Time"))):
    MEL.connect_material_expressions(e, "", wave, n)
m.set_editor_property("tangent_space_normal", False)
MEL.connect_material_property(wave, "", MP.MP_NORMAL)
MEL.connect_material_property(node("Constant3Vector", constant=unreal.LinearColor(.012, .021, .019, 1)), "", MP.MP_BASE_COLOR)
MEL.connect_material_property(node("Constant", r=.12), "", MP.MP_ROUGHNESS)
MEL.connect_material_property(node("Constant", r=.35), "", MP.MP_SPECULAR)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
par = unreal.ImportAssetParameters()
par.set_editor_property("is_automated", True)
par.set_editor_property("replace_existing", True)
par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
unreal.InterchangeManager.get_interchange_manager_scripted().import_asset("/Game/City", unreal.InterchangeManager.create_source_data(ROOT + "SourceAssets/City/SM_Water.obj"), par)
mesh = unreal.load_asset("/Game/City/SM_Water")
mesh.set_material(0, m)
EAL.save_loaded_asset(mesh)
for a in actors.get_all_level_actors():
    if str(a.get_actor_label()) == "Rivers":
        actors.destroy_actor(a)
a = actors.spawn_actor_from_object(mesh, unreal.Vector(0, 0, 0))
a.set_actor_label("Rivers")
a.set_folder_path("City")
a.set_editor_property("is_spatially_loaded", False)        # always there, one simple mesh
c = a.static_mesh_component
c.set_editor_property("cast_shadow", False)
c.set_collision_profile_name("NoCollision")
b = mesh.get_bounds().box_extent
"rivers %.1f x %.1f km | saved %s" % (b.x / 5e4, b.y / 5e4, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))