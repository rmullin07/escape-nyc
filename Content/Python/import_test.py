"""Import one building and report size and slots, to check scale and axes."""
import unreal

src = "D:/EscapeNewYork/SourceAssets/Generated/SM_Street.obj"
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
par = unreal.ImportAssetParameters()
par.set_editor_property("is_automated", True)
par.set_editor_property("replace_existing", True)
par.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipe.get_path_name())])
mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
ok = mgr.import_asset("/Game/Block", unreal.InterchangeManager.create_source_data(src), par)
found = unreal.EditorAssetLibrary.list_assets("/Game/Block")
r = [str(ok), str(list(found))]
for p in found:
    m = unreal.load_asset(p)
    if isinstance(m, unreal.StaticMesh):
        b = m.get_bounding_box()
        r.append("%s min %s max %s slots %s nanite %s" % (m.get_name(), b.min, b.max, [str(x.material_slot_name) for x in m.static_materials],
                 m.get_editor_property("nanite_settings").enabled))
"\n".join(r)
