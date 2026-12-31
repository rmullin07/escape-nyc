"""City materials: world-aligned weathered surfaces, and glass with a room behind it.

M_CitySurface maps scans by world position, so stretched kit parts keep true-size bricks
and neighbouring parts line up. Instance data 0 is the building's own tone.
M_Room traces the view ray into a box behind each pane, with blinds, colours and lamps
chosen per window, so windows are never flat black.
"""
import asyncio
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
old = open(ROOT + "Content/Python/build_materials.py", encoding="utf-8").read()
exec(old[:old.index('s = fresh("M_Surface")')])                    # shared helpers: tex, fresh, G, ST, dims
exec(old[old.index("S = {"):old.index("def inst(")])
EMP = unreal.CustomMaterialOutputType
# brick courses are 7 cm in New York: true tile sizes measured from the scans, and no rubble-like brown brick
dims.update(yellow_brick=[1500], painted_brick=[1500])
S.update(brick_brown=("red_bricks_04", (.62, .50, .44), {"Desaturate": .55, "MacroAmount": .6}), brick_red2=("red_bricks_04", (.80, .70, .66), {"Desaturate": .30, "MacroAmount": .6}),
         brick_red=("red_brick_03", (.80, .70, .66), {"MacroAmount": .6}), brick_yellow=("yellow_brick", (.86, .80, .70), {"Desaturate": .25, "MacroAmount": .6}))


def custom(g, code, out, pins):
    e = g.n("Custom", code=code, output_type=out)
    arr = []
    for name in pins:
        c = unreal.CustomInput()
        c.set_editor_property("input_name", name)
        arr.append(c)
    e.set_editor_property("inputs", arr)
    for name, (src, pin) in pins.items():
        g.link(src, e, name, pin)
    return e


m = fresh("M_CitySurface")
g = G(m)
wp, wn = g.n("WorldPosition"), g.n("VertexNormalWS")
UV = """float3 n = normalize(N); float3 p = P / 100.0;
if (abs(n.z) > 0.7) return float2(p.x, p.y);
float2 h = normalize(n.xy);
return float2(p.x * h.y - p.y * h.x, -p.z);"""
uvm = custom(g, UV, EMP.CMOT_FLOAT2, {"P": (wp, ""), "N": (wn, "")})
uv = g.op("Divide", uvm, g.scalar("SizeM", 1.0))
diff = g.sample("Diffuse", tex("red_brick_03", "diff"), uv, ST.SAMPLERTYPE_COLOR)
# the same scan slid along its courses, mixed in by soft patches, so the eye finds no repeat
diff2 = g.sample("Diffuse", tex("red_brick_03", "diff"), custom(g, "return U + float2(.437, 0);", EMP.CMOT_FLOAT2, {"U": (uv, "")}), ST.SAMPLERTYPE_COLOR)
nor = g.sample("Normal", tex("red_brick_03", "nor_dx"), uv, ST.SAMPLERTYPE_NORMAL)
arm = g.sample("ARM", tex("red_brick_03", "arm"), uv, ST.SAMPLERTYPE_MASKS)
mt = tex("grey_plaster_02", "arm")
big = g.sample("MacroA", mt, g.op("Divide", uvm, g.n("Constant", r=11.0)), ST.SAMPLERTYPE_MASKS)
mid = g.sample("MacroB", mt, g.op("Divide", uvm, g.n("Constant", r=4.3)), ST.SAMPLERTYPE_MASKS)
run = g.sample("Streaks", mt, g.op("Divide", uvm, g.n("Constant2Vector", r=1.7, g=23.0)), ST.SAMPLERTYPE_MASKS)
one = g.n("Constant", r=1.0)
stain = g.op("Divide", g.op("Multiply", big, mid, "G", "G"), g.scalar("MacroMean", 0.5))
stain = g.lerp(one, stain, g.scalar("MacroAmount", 0.45))
# Rain-washed soot: long vertical streaks on walls only.
soot = custom(g, "float w = 1 - smoothstep(0.5, 0.8, abs(N.z)); return lerp(1.0, saturate(0.45 + 1.1 * (S - 0.25)), A * w);",
              EMP.CMOT_FLOAT1, {"S": (run, "G"), "N": (wn, ""), "A": (g.scalar("StreakAmount", 0.55), "")})
mixed = custom(g, "return lerp(A, B, smoothstep(.42, .58, M));", EMP.CMOT_FLOAT3, {"A": (diff, "RGB"), "B": (diff2, "RGB"), "M": (mid, "G")})
grey = g.link(mixed, g.n("Desaturation"))
g.link(g.scalar("Desaturate", 0.0), grey, "Fraction")
c = g.op("Multiply", grey, g.n("VectorParameter", parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1)))
c = g.op("Multiply", g.op("Multiply", c, stain), soot)
lp = g.n("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
g.link(g.n("WorldPosition"), lp)
# T: the building's own tone and a slight warm or cool cast. F marks window panels: rain drags soot down from the sill ends
c = custom(g, """float3 cast = lerp(float3(1.07, .985, .91), float3(.93, 1.0, 1.05), frac(T * 37.1)); float3 o = C * T * cast;
if (F > .5) { float below = 62 - P.z; if (below > 0) { float side = saturate(1 - abs(abs(P.x) - 50) / 26) + .35 * saturate(1 - abs(P.x) / 70); o *= 1 - .62 * saturate(side) * exp(-below / 38) * saturate(.35 + 1.3 * S); }
  float under = P.z - 247; if (under > 0 && under < 60) o *= 1 - .22 * exp(-under / 20); }
return o;""", EMP.CMOT_FLOAT3, {"C": (c, ""), "T": (g.n("PerInstanceCustomData", data_index=0, const_default_value=1.0), ""), "F": (g.n("PerInstanceCustomData", data_index=2, const_default_value=0.0), ""), "P": (lp, ""), "S": (run, "G")})
g.out(c, MP.MP_BASE_COLOR)
flatn = g.n("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0))
g.out(g.lerp(flatn, nor, g.scalar("NormalAmount", 1.0), "", "RGB"), MP.MP_NORMAL)
ro = g.n("Saturate")
g.link(g.op("Multiply", arm, g.scalar("RoughMul", 1.0), "G"), ro)
g.out(ro, MP.MP_ROUGHNESS)
g.out(g.scalar("Metallic", 0.0), MP.MP_METALLIC)
g.out(arm, MP.MP_AMBIENT_OCCLUSION, "R")
for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
    m.set_editor_property(f, True)
MEL.recompile_material(m)
await asyncio.sleep(0)

def night(g):
    """0 by day, 1 at dusk: a number the walker sets for every material at once."""
    p = "/Game/City/Player/MPC_City"
    c = unreal.load_asset(p) if EAL.does_asset_exist(p) else unreal.AssetToolsHelpers.get_asset_tools().create_asset("MPC_City", "/Game/City/Player", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    if not c.get_editor_property("scalar_parameters"):
        q = unreal.CollectionScalarParameter()
        q.set_editor_property("parameter_name", "Night")
        q.set_editor_property("default_value", 0.0)
        c.set_editor_property("scalar_parameters", [q])
        EAL.save_loaded_asset(c)
    return g.n("CollectionParameter", collection=c, parameter_name="Night")

ROOM = """float3 d = -normalize(V);
float hx = Box.x, D = Box.y, zt = Box.z, zb = 8;
float3 h = frac(sin(float3(R, R + 0.37, R + 0.71) * float3(127.1, 311.7, 74.7)) * 43758.5453);
float drop = h.x < 0.25 ? 1.0 : (h.x < 0.7 ? h.y * 0.7 : 0.0);
float top = Pane.y, low = Pane.x;
float v = (top - P.z) / max(top - low, 1);
float cover = v < drop ? 1 : 0;
float side = abs(P.x) / max(Pane.z, 1);
bool curtain = h.z > 0.55;
if (curtain && side > 0.55 + 0.3 * h.y) cover = max(cover, 0.92);
float slat = curtain ? 0.86 + 0.14 * sin(P.x * 1.3) : 0.84 + 0.16 * sin(P.z * 1.9);
float3 cloth = lerp(float3(.55, .52, .45), h.y > .6 ? float3(.34, .2, .16) : float3(.42, .45, .46), h.z) * slat;
float tx = ((d.x > 0 ? hx : -hx) - P.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x);
float tz = ((d.z > 0 ? zt : zb) - P.z) / (abs(d.z) < 1e-4 ? 1e-4 : d.z);
float ty = (-D - P.y) / min(d.y, -1e-4);
float t = max(0, min(ty, min(tx, tz)));
float3 H = P + d * t;
float depth = saturate(-H.y / D);
float3 paint = lerp(float3(.6, .55, .45), lerp(float3(.35, .42, .45), float3(.5, .34, .26), h.y), h.z);
float3 col = paint;
if (t == tz) col = d.z > 0 ? float3(.68, .66, .62) : float3(.2, .13, .08);
if (t == ty) {
  float2 q = float2(H.x + (h.y - .5) * hx, H.z);
  if (abs(q.x) < hx * .22 && q.y < 205) col = float3(.16, .1, .07);
  else if (abs(q.x - hx * .6) < hx * .2 && abs(q.y - 165) < 28) col = float3(.18, .24, .28) * (.6 + h.x);
}
bool on = frac(R * 91.7) > lerp(.93, .58, Pw);          // in the blackout a few rooms have candles
 float day = lerp(lerp(1.0, 0.16, sqrt(depth)), on ? .55 : .015, N); if (on && N > .5) cloth *= 1.5;
float lamp = h.y > .72 && Pw > .5 ? 1.5 * exp(-dot(H - float3(0, -D * .55, zt), H - float3(0, -D * .55, zt)) / 60000.0) : 0;
float3 lit = col * (day + lamp * float3(1.0, .74, .45));
lit *= lerp(float3(1, 1, 1), lerp(float3(1.0, .66, .36), float3(.86, .92, 1.0), step(.8, frac(R * 53.3))) * lerp(.25, 1.1, frac(R * 37.9)), N);
float3 glow = lerp(lit * (1 - cover), on ? lerp(lit, cloth * float3(.55, .36, .18), cover) : lit * (1 - cover), N) * lerp(1, .055 * lerp(.30 * (.8 + .2 * sin(T * (5 + 4 * h.x) + R * 90) * sin(T * 3.1 + R * 40)), 1, Pw), N);
if (Pw < .5 && N > .5) glow *= float3(1.1, .72, .40);
return float4(min(max(E > .5 ? glow : lerp(lit, cloth, cover), 0), 4), cover);"""
r = fresh("M_Room")
g = G(r)
pos = g.n("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
          transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
g.link(g.n("WorldPosition"), pos)
vec = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
          transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)
g.link(g.n("CameraVectorWS"), vec)
box = g.n("VectorParameter", parameter_name="RoomBox", default_value=unreal.LinearColor(150, 420, 300, 0))
pane = g.n("VectorParameter", parameter_name="Pane", default_value=unreal.LinearColor(62, 247, 52, 0))
dusk = night(g)
pins = {"P": (pos, ""), "V": (vec, ""), "R": (g.n("PerInstanceRandom"), ""), "Box": (box, ""), "Pane": (pane, ""), "N": (dusk, ""), "Pw": (g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name="Power"), ""), "T": (g.n("Time"), "")}
room = custom(g, ROOM, EMP.CMOT_FLOAT4, dict(pins, E=(g.n("Constant", r=0.0), "")))
glow = custom(g, ROOM, EMP.CMOT_FLOAT4, dict(pins, E=(g.n("Constant", r=1.0), "")))
rgb, cov = g.n("ComponentMask", r=True, g=True, b=True, a=False), g.n("ComponentMask", r=False, g=False, b=False, a=True)
g.link(room, rgb)
g.link(room, cov)
g.out(g.lerp(g.n("Constant3Vector", constant=unreal.LinearColor(.01, .012, .013, 1)), g.op("Multiply", rgb, g.n("Constant", r=0.75)), cov), MP.MP_BASE_COLOR)
light = g.n("ComponentMask", r=True, g=True, b=True, a=False)
g.link(glow, light)
g.out(g.op("Multiply", light, g.scalar("RoomLuminance", 900.0)), MP.MP_EMISSIVE_COLOR)
g.out(g.scalar("Roughness", 0.06), MP.MP_ROUGHNESS)
g.out(g.scalar("Specular", 0.5), MP.MP_SPECULAR)
wave = g.sample("Waves", tex("grey_plaster_02", "nor_dx"), g.op("Divide", g.n("TextureCoordinate"), g.n("Constant", r=2.7)), ST.SAMPLERTYPE_NORMAL)
g.out(g.lerp(g.n("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0)), wave, g.scalar("WaveAmount", 0.04), "", "RGB"), MP.MP_NORMAL)
for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
    r.set_editor_property(f, True)
MEL.recompile_material(r)
await asyncio.sleep(0)


def city_inst(name, parent):
    p = "%s/MC_%s" % (D, name)
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MC_" + name, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, parent)
    return i


for name, (scan, t, extra) in S.items():
    if scan not in dims:                            # lawns: grass_material.py
        continue
    i = city_inst(name, m)
    for param, k in (("Diffuse", "diff"), ("Normal", "nor_dx"), ("ARM", "arm")):
        MEL.set_material_instance_texture_parameter_value(i, param, tex(scan, k))
    MEL.set_material_instance_scalar_parameter_value(i, "SizeM", dims[scan][0] / 1000.0)
    MEL.set_material_instance_vector_parameter_value(i, "Tint", unreal.LinearColor(t[0], t[1], t[2], 1))
    for k, v in extra.items():
        if k != "GrimeAtGround":
            MEL.set_material_instance_scalar_parameter_value(i, k, v)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    await asyncio.sleep(0)
for name, bx, pn, lum in (("glass_room", (150, 420, 300), (62, 247, 52), 380.0), ("glass_shop", (240, 800, 330), (55, 310, 100), 600.0)):
    i = city_inst(name, r)
    MEL.set_material_instance_vector_parameter_value(i, "RoomBox", unreal.LinearColor(*bx, 0))
    MEL.set_material_instance_vector_parameter_value(i, "Pane", unreal.LinearColor(*pn, 0))
    MEL.set_material_instance_scalar_parameter_value(i, "RoomLuminance", lum)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
for x in (m, r):
    EAL.save_loaded_asset(x)
errs = [str(e) for x in (m, r) for e in (MEL.get_material_compile_errors(x) if hasattr(MEL, "get_material_compile_errors") else [])]
"city materials: %d instances | compile errors: %s" % (len(S) + 2, errs or "none reported")
