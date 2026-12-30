"""Import the scanned surface textures into /Game/Surfaces with correct colour settings."""
import asyncio
import os
import unreal

ROOT = "D:/EscapeNewYork/SourceAssets"
SETS = ["red_brick_03", "red_bricks_04", "brown_brick_02", "yellow_brick", "painted_brick", "red_sandstone_wall",
        "asphalt_02", "concrete_pavement", "concrete_floor_02", "rusty_painted_metal", "grey_plaster_02", "rusty_metal_shutter", "leafy_grass"]
tools = unreal.AssetToolsHelpers.get_asset_tools()
done, bad = 0, []
for s in SETS:
    tasks = []
    for k in ("diff", "nor_dx", "arm"):
        t = unreal.AssetImportTask()
        t.filename = "%s/%s/%s_%s_2k.jpg" % (ROOT, s, s, k)
        t.destination_path = "/Game/Surfaces/" + s
        t.destination_name = "T_%s_%s" % (s, k)
        t.automated, t.save, t.replace_existing = True, False, True
        tasks.append(t)
    tools.import_asset_tasks(tasks)
    for k in ("diff", "nor_dx", "arm"):
        p = "/Game/Surfaces/%s/T_%s_%s" % (s, s, k)
        tex = unreal.load_asset(p)
        if not tex:
            bad.append(p)
            continue
        if k == "nor_dx":
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
        elif k == "arm":
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_loaded_asset(tex)
        done += 1
    await asyncio.sleep(0)
"imported %d textures, missing: %s" % (done, bad or "none")
