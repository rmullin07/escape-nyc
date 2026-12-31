"""Quieter stone and painted brick. Run after city_materials.py: the scans it picks for these two are so speckled that whole fronts look like camouflage."""
import unreal

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
WANT = {"stone": ("grey_plaster_02", (.66, .62, .55), dict(NormalAmount=.45, Desaturate=.35, MacroAmount=.22, StreakAmount=.45, RoughMul=1.0)),
        "brick_painted": ("red_bricks_04", (1.55, 1.50, 1.38), dict(NormalAmount=.8, Desaturate=.88, MacroAmount=.28, StreakAmount=.5))}
out = []
for name, (scan, tint, nums) in WANT.items():
    i = unreal.load_asset("/Game/Materials/MC_" + name)
    like = unreal.load_asset("/Game/Materials/MC_" + ("plaster" if scan.startswith("grey") else "brick_brown"))
    for par in ("Diffuse", "Normal", "ARM"):
        MEL.set_material_instance_texture_parameter_value(i, par, MEL.get_material_instance_texture_parameter_value(like, par))
    MEL.set_material_instance_scalar_parameter_value(i, "SizeM", MEL.get_material_instance_scalar_parameter_value(like, "SizeM"))
    MEL.set_material_instance_vector_parameter_value(i, "Tint", unreal.LinearColor(*tint, 1))
    for k, v in nums.items():
        MEL.set_material_instance_scalar_parameter_value(i, k, v)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    out.append((name, MEL.get_material_instance_texture_parameter_value(i, "Diffuse").get_name()))
"quieter: %s" % out
