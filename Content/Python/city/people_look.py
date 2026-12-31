"""People: softer skin, matt cloth with a weave, and clothes coloured per person so neighbours are never twins.

Every person's actor stays at its own place while the figure walks its route, so that place is the seed for the colours.
Skin is told from cloth by its colour. Heads and bodies share the material; Head = 1 on the heads, where what is not skin is hair and keeps its
colour, and where the eyes lie at the same place of every texture: they are wet, a little darker than painted, and catch the light. Safe to run again.
"""
import unreal

MEL, MP, EAL = unreal.MaterialEditingLibrary, unreal.MaterialProperty, unreal.EditorAssetLibrary
T, ST = unreal.CustomMaterialOutputType, unreal.MaterialSamplerType
m = unreal.load_asset("/Game/People/M_Person")
MEL.delete_all_material_expressions(m)


def n(cls, y, **kw):
    e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -900, y)
    for k, v in kw.items():
        e.set_editor_property(k, v)
    return e


def tex(name, y, kind, default):
    return n("TextureSampleParameter2D", y, parameter_name=name, sampler_type=kind, texture=unreal.load_asset(default))


d = tex("Diffuse", 0, ST.SAMPLERTYPE_COLOR, "/Engine/EngineResources/DefaultTexture")
b = tex("Normal", 300, ST.SAMPLERTYPE_NORMAL, "/Engine/EngineMaterials/DefaultNormal")
s = tex("Specular", 600, ST.SAMPLERTYPE_MASKS, "/Engine/EngineMaterials/DefaultWhiteGrid")
head = n("ScalarParameter", 1500, parameter_name="Head", default_value=0.0)
at, uv, fre = n("ActorPositionWS", 900), n("TextureCoordinate", 1100), n("Fresnel", 1300, exponent=4.0, base_reflect_fraction=0.0)
SKIN = """float rg = C.r / max(C.g, .002), gb = C.g / max(C.b, .002);
float skin = smoothstep(1.18, 1.38, rg) * (1 - smoothstep(3.2, 4.2, rg)) * smoothstep(1.02, 1.18, gb) * (1 - smoothstep(2.6, 3.4, gb)) * smoothstep(.012, .03, C.r);
"""
EYE = """float eye = H * (1 - smoothstep(.046, .056, length(U - float2(.263, .933))));
float iris = H * (1 - smoothstep(.015, .021, length(U - float2(.263, .933))));
skin *= 1 - eye;
"""
CODE = SKIN + EYE + """float3 h = frac(sin(float3(dot(P.xy, float2(.0129, .0782)), dot(P.xy, float2(.0393, .0467)), dot(P.xy, float2(.0731, .0157)))) * 43758.5);
float l = dot(C, float3(.3, .59, .11));
float3 dye = h.x < .30 ? float3(.95, .97, 1.05) : h.x < .45 ? float3(.72, .82, 1.15) : h.x < .58 ? float3(1.18, .92, .78) : h.x < .70 ? float3(.82, 1.02, .80) : h.x < .80 ? float3(1.25, .78, .74) : float3(1, 1, 1);
float3 cloth = lerp(C, l * dye, .55) * lerp(.5, 1.2, h.y);
float weave = .94 + .06 * sin(U.x * 1900) * sin(U.y * 1900);
float3 hair = C * lerp(.7, 1.35, h.y) * lerp(float3(1, 1, 1), float3(1.12, .98, .86), h.x);
float3 other = lerp(cloth * weave, hair, H);
other = lerp(other, C * lerp(.62, 1.15, iris), eye);
return lerp(other, C * lerp(.86, 1.04, h.z), skin);"""


def custom(y, code, out, pins, prop, extra=None):
    e = n("Custom", y, code=code, output_type=out)
    arr = []
    for k in pins:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", k)
        arr.append(i)
    e.set_editor_property("inputs", arr)
    ok = [MEL.connect_material_expressions(v[0], v[1], e, k) for k, v in pins.items()]
    return ok + [MEL.connect_material_property(e, "", prop)]


C, S = (d, "RGB"), (s, "R")
ok = custom(0, CODE, T.CMOT_FLOAT3, {"C": C, "P": (at, ""), "U": (uv, ""), "H": (head, "")}, MP.MP_BASE_COLOR)
ok += custom(400, SKIN + EYE + "float r = lerp(lerp(lerp(.94, .62, S), lerp(.72, .42, S), H), lerp(.58, .36, S), skin); return lerp(r, .07, eye);", T.CMOT_FLOAT1, {"C": C, "S": S, "U": (uv, ""), "H": (head, "")}, MP.MP_ROUGHNESS)
ok += custom(600, SKIN + EYE + "return lerp(lerp(.28, .42, skin), .55, eye);", T.CMOT_FLOAT1, {"C": C, "U": (uv, ""), "H": (head, "")}, MP.MP_SPECULAR)
# light bleeding through ears, noses and fingers, only where there is skin
ok += custom(800, SKIN + "return float3(.16, .06, .035) * skin * saturate(C.r * 1.5) + C * .15 * F * (1 - skin);", T.CMOT_FLOAT3, {"C": C, "F": (fre, "")}, MP.MP_SUBSURFACE_COLOR)
ok += custom(1000, SKIN + "return lerp(.98, .90, skin);", T.CMOT_FLOAT1, {"C": C}, MP.MP_OPACITY)
ok.append(MEL.connect_material_property(b, "RGB", MP.MP_NORMAL))
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE)
m.set_editor_property("used_with_skeletal_mesh", True)
MEL.recompile_material(m)
heads = 0
for p in EAL.list_assets("/Game/People", True):
    if "/MI_" in p and p.split(".")[0].endswith("_head"):
        i = unreal.load_asset(p)
        MEL.set_material_instance_scalar_parameter_value(i, "Head", 1.0)
        MEL.update_material_instance(i)
        EAL.save_loaded_asset(i)
        heads += 1
"%d heads, " % heads + "people material connected %s | saved %s" % (all(ok), all(ok) and EAL.save_loaded_asset(m))