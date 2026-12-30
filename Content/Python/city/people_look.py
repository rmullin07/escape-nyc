"""People: softer skin, matt cloth with a weave, and clothes coloured per person so neighbours are never twins.

Every person's actor stays at its own place while the figure walks its route, so that place is the seed for the colours.
Skin is told from cloth by its colour. Heads and bodies share the material. Safe to run again.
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
at, uv, fre = n("ActorPositionWS", 900), n("TextureCoordinate", 1100), n("Fresnel", 1300, exponent=4.0, base_reflect_fraction=0.0)
SKIN = """float rg = C.r / max(C.g, .002), gb = C.g / max(C.b, .002);
float skin = smoothstep(1.18, 1.38, rg) * (1 - smoothstep(3.2, 4.2, rg)) * smoothstep(1.02, 1.18, gb) * (1 - smoothstep(2.6, 3.4, gb)) * smoothstep(.012, .03, C.r);
"""
CODE = SKIN + """float3 h = frac(sin(float3(dot(P.xy, float2(.0129, .0782)), dot(P.xy, float2(.0393, .0467)), dot(P.xy, float2(.0731, .0157)))) * 43758.5);
float l = dot(C, float3(.3, .59, .11));
float3 dye = h.x < .30 ? float3(.95, .97, 1.05) : h.x < .45 ? float3(.72, .82, 1.15) : h.x < .58 ? float3(1.18, .92, .78) : h.x < .70 ? float3(.82, 1.02, .80) : h.x < .80 ? float3(1.25, .78, .74) : float3(1, 1, 1);
float3 cloth = lerp(C, l * dye, .72) * lerp(.45, 1.25, h.y);
float weave = .94 + .06 * sin(U.x * 1900) * sin(U.y * 1900);
return lerp(cloth * weave, C * lerp(.88, 1.04, h.z), skin);"""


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
ok = custom(0, CODE, T.CMOT_FLOAT3, {"C": C, "P": (at, ""), "U": (uv, "")}, MP.MP_BASE_COLOR)
ok += custom(400, SKIN + "return lerp(lerp(.94, .62, S), lerp(.60, .40, S), skin);", T.CMOT_FLOAT1, {"C": C, "S": S}, MP.MP_ROUGHNESS)
ok += custom(600, SKIN + "return lerp(.28, .42, skin);", T.CMOT_FLOAT1, {"C": C}, MP.MP_SPECULAR)
# light bleeding through ears, noses and fingers, only where there is skin
ok += custom(800, SKIN + "return float3(.16, .06, .035) * skin * saturate(C.r * 1.5) + C * .15 * F * (1 - skin);", T.CMOT_FLOAT3, {"C": C, "F": (fre, "")}, MP.MP_SUBSURFACE_COLOR)
ok += custom(1000, SKIN + "return lerp(.98, .90, skin);", T.CMOT_FLOAT1, {"C": C}, MP.MP_OPACITY)
ok.append(MEL.connect_material_property(b, "RGB", MP.MP_NORMAL))
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE)
m.set_editor_property("used_with_skeletal_mesh", True)
MEL.recompile_material(m)
"people material connected %s | saved %s" % (all(ok), all(ok) and EAL.save_loaded_asset(m))