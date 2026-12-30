"""Car material: the tint colours only white paint, so a yellow taxi keeps dark windows, black bumpers and red lights. Safe to run again."""
import unreal

MEL, MP = unreal.MaterialEditingLibrary, unreal.MaterialProperty
m = unreal.load_asset("/Game/Props/cars/M_Car")
x = MEL.get_material_property_input_node(m, MP.MP_BASE_COLOR)
c, t = list(MEL.get_inputs_for_material_expression(m, x))[:2]
e = x if isinstance(x, unreal.MaterialExpressionCustom) else MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -450, 0)
e.set_editor_property("code", """float lo = min(C.r, min(C.g, C.b)), hi = max(C.r, max(C.g, C.b));
float on = step(.01, 1 - min(T.r, min(T.g, T.b)));
float paint = smoothstep(.42, .62, lo);
float glass = smoothstep(.07, .14, lo) * (1 - paint) * (1 - smoothstep(.06, .14, hi - lo));
return C * lerp(float3(1, 1, 1), T, paint) * lerp(1, .22, glass * on);""")
e.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
pins = []
for n in ("C", "T"):
    i = unreal.CustomInput()
    i.set_editor_property("input_name", n)
    pins.append(i)
e.set_editor_property("inputs", pins)
ok = [MEL.connect_material_expressions(c, "RGB", e, "C"), MEL.connect_material_expressions(t, "", e, "T"), MEL.connect_material_property(e, "", MP.MP_BASE_COLOR)]
MEL.recompile_material(m)
"car tint: %s and %s connected %s | saved %s" % (c.get_class().get_name(), t.get_class().get_name(), ok, all(ok) and unreal.EditorAssetLibrary.save_loaded_asset(m))