"""Car material: tells paint, glass, rims and tyres apart by colour, because each car has one baked texture.

The tint colours only white paint (yellow taxis). Glass becomes dark and mirror smooth, paint glossy with a little
road dust, rims duller than paper white, tyres matt. Safe to run again.
"""
import unreal

MEL, MP = unreal.MaterialEditingLibrary, unreal.MaterialProperty
F1, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
m = unreal.load_asset("/Game/Props/cars/M_Car")
nodes = {}


def walk(e):
    """Collect the texture and tint nodes behind an input, whatever the material looks like now."""
    if not e:
        return
    try:
        nodes[str(e.get_editor_property("parameter_name"))] = e
    except Exception:
        pass
    for i in MEL.get_inputs_for_material_expression(m, e):
        walk(i)


for p in (MP.MP_BASE_COLOR, MP.MP_ROUGHNESS, MP.MP_METALLIC):
    walk(MEL.get_material_property_input_node(m, p))
c, t, q = nodes["Color"], nodes["Tint"], nodes["MR"]
uv = MEL.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -800, 1000)
KIND = """float lo = min(C.r, min(C.g, C.b)), hi = max(C.r, max(C.g, C.b)), warm = C.r / max(C.b, .004);
float glass = smoothstep(1.10, 1.20, warm) * (1 - smoothstep(1.7, 2.1, warm)) * smoothstep(.035, .06, lo) * (1 - smoothstep(.20, .27, hi)) * (1 - smoothstep(.5, .62, Q.g));
float rim = smoothstep(.45, .7, Q.b) * smoothstep(.12, .3, lo);
float tyre = smoothstep(.62, .78, Q.g) * (1 - rim);
float dust = frac(sin(dot(floor(U * 90), float2(12.99, 78.23))) * 43758.5);
"""


def custom(y, code, out, prop, *pins):
    e = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -450, y)
    e.set_editor_property("code", KIND + code)
    e.set_editor_property("output_type", out)
    arr = []
    for n in ("C", "Q", "U") + pins:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", n)
        arr.append(i)
    e.set_editor_property("inputs", arr)
    ok = [MEL.connect_material_expressions(c, "RGB", e, "C"), MEL.connect_material_expressions(q, "RGB", e, "Q"), MEL.connect_material_expressions(uv, "", e, "U")]
    if "T" in pins:
        ok.append(MEL.connect_material_expressions(t, "", e, "T"))
    return ok + [MEL.connect_material_property(e, "", prop)]


ok = custom(0, """float paint = smoothstep(.42, .62, lo) * (1 - rim);
float3 o = C * lerp(float3(1, 1, 1), T.rgb, paint);
o = lerp(o, float3(.006, .008, .009), glass);
o = lerp(o, min(o, .30), rim);
o = lerp(o, min(o, .035) + .012, tyre);
return lerp(min(o, .78), float3(.16, .145, .125), .05 * (1 - glass));""", F3, MP.MP_BASE_COLOR, "T")
ok += custom(400, "float r = lerp(.20 + .10 * Q.g, .05, glass); r = lerp(r, .38, rim); return lerp(r, .88, tyre);", F1, MP.MP_ROUGHNESS)
ok += custom(700, "return saturate(rim * .8) * (1 - glass);", F1, MP.MP_METALLIC)
ok += custom(900, "return lerp(.55, 1.0, glass) * (1 - .6 * tyre);", F1, MP.MP_SPECULAR)
MEL.recompile_material(m)
"car paint and glass: all connected %s | saved %s" % (all(ok), all(ok) and unreal.EditorAssetLibrary.save_loaded_asset(m))