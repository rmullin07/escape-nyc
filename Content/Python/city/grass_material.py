"""Import the lawn scan and make MC_grass from the city surface material."""
import unreal

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
tools = unreal.AssetToolsHelpers.get_asset_tools()
S, D = "leafy_grass", "/Game/Surfaces/leafy_grass"
tasks = []
for k in ("diff", "nor_dx", "arm"):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = "%sSourceAssets/%s/%s_%s_2k.jpg" % (ROOT, S, S, k), D, "T_%s_%s" % (S, k)
    t.automated, t.save, t.replace_existing = True, False, True
    tasks.append(t)
tools.import_asset_tasks(tasks)
tx = {k: unreal.load_asset("%s/T_%s_%s" % (D, S, k)) for k in ("diff", "nor_dx", "arm")}
tx["nor_dx"].set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
tx["nor_dx"].set_editor_property("srgb", False)
tx["nor_dx"].set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
tx["arm"].set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
tx["arm"].set_editor_property("srgb", False)
for t in tx.values():
    EAL.save_loaded_asset(t)
p = "/Game/Materials/MC_grass"
i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MC_grass", "/Game/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
MEL.set_material_instance_parent(i, unreal.load_asset("/Game/Materials/M_CitySurface"))
for par, k in (("Diffuse", "diff"), ("Normal", "nor_dx"), ("ARM", "arm")):
    MEL.set_material_instance_texture_parameter_value(i, par, tx[k])
MEL.set_material_instance_vector_parameter_value(i, "Tint", unreal.LinearColor(.15, .21, .075, 1))      # the scan is dry grass; this makes it a mown lawn
for k, v in dict(SizeM=2.6, Desaturate=.15, MacroAmount=.6, RoughMul=1.1).items():
    MEL.set_material_instance_scalar_parameter_value(i, k, v)
MEL.update_material_instance(i)
EAL.save_loaded_asset(i)
"grass material ready, saved True"
