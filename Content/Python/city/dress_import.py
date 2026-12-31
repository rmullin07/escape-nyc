"""Import the drawn signs and the dressing pieces, and build their materials.

Every dressed instance carries five numbers: 0 tone, then a, b, c, d as written by Tools/city/dress.py.
Also swaps in the worn street and brick materials, and the shop windows you can look into.
Saved/dress.json may hold {"skip_meshes": true} to rebuild materials only.
"""
import asyncio
import hashlib
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
base = open(ROOT + "Content/Python/build_materials.py", encoding="utf-8").read()
exec(base[:base.index('s = fresh("M_Surface")')])                  # shared helpers: tex, fresh, G, ST, dims
exec(base[base.index("S = {"):base.index("def inst(")])
SRC, DST = ROOT + "SourceAssets/", "/Game/City/Dress"
CO, CR = unreal.CustomMaterialOutputType, unreal.LinearColor
opts = json.load(open(ROOT + "Saved/dress.json")) if os.path.exists(ROOT + "Saved/dress.json") else {}
REC = ROOT + "Saved/dress_imported.json"
seen = json.load(open(REC)) if os.path.exists(REC) else {}


def md5(f):
    return hashlib.md5(open(f, "rb").read()).hexdigest()


for n in ("T_Signs", "T_Paper", "T_Tags", "T_Streets", "T_Plates"):
    f, p = SRC + "Signs/%s.png" % n, DST + "/" + n
    if seen.get(p) == md5(f) and EAL.does_asset_exist(p):
        continue
    t = unreal.AssetImportTask()
    for k, v in dict(filename=f, destination_path=DST, automated=True, replace_existing=True, save=True).items():
        t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    x = unreal.load_asset(p)
    x.set_editor_property("srgb", True)
    x.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    x.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(x)
    seen[p] = md5(f)


def custom(g, code, out, pins):
    e = g.n("Custom", code=code, output_type=out)
    arr = []
    for name in pins:
        c = unreal.CustomInput()
        c.set_editor_property("input_name", name)
        arr.append(c)
    e.set_editor_property("inputs", arr)
    for name, v in pins.items():
        g.link(v[0], e, name, v[1]) if isinstance(v, tuple) else g.link(v, e, name)
    return e


def data(g, i, d=0.0):
    return g.n("PerInstanceCustomData", data_index=i, const_default_value=d)


def finish(m, masked=False):
    for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
        m.set_editor_property(f, True)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def dirt(g, amount=.5):
    """Slow blotches from the plaster scan, by world position, so clean paint never looks new."""
    w = custom(g, "float3 n = abs(N); return n.z > .6 ? P.xy / 240 : (n.x > n.y ? P.yz : P.xz) / 240;", CO.CMOT_FLOAT2, {"P": g.n("WorldPosition"), "N": g.n("VertexNormalWS")})
    s = g.sample("Dirt", tex("grey_plaster_02", "arm"), w, ST.SAMPLERTYPE_MASKS)
    return s, custom(g, "return lerp(1, saturate(D / .5), %.2f);" % amount, CO.CMOT_FLOAT1, {"D": (s, "G")})


def sheet(name, t, cols, rows, slot=1, uv="", masked=False, glow=0.0, rough=.55):
    """One picture out of a drawn sheet, picked by an instance number."""
    m = fresh("MC_" + name)
    g = G(m)
    pick = """float i = floor(I + .5); float2 q = float2(UV.x, UV.y); %s
q = clamp(q, .004, .996); return (float2(fmod(i, %d), floor(i / %d)) + q) / float2(%d, %d);""" % (uv, cols, cols, cols, rows)
    at = custom(g, pick, CO.CMOT_FLOAT2, {"I": data(g, slot), "W": data(g, 2, 4.8), "UV": g.n("TextureCoordinate")})
    s = g.sample("Sheet", unreal.load_asset(DST + "/" + t), at, ST.SAMPLERTYPE_COLOR)
    d, k = dirt(g, .35)
    c = g.op("Multiply", s, k, "RGB")
    g.out(c, MP.MP_BASE_COLOR)
    g.out(g.n("Constant", r=rough), MP.MP_ROUGHNESS)
    if glow:
        g.out(g.op("Multiply", g.op("Multiply", s, g.scalar("Glow", glow), "RGB"), g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name="Power")), MP.MP_EMISSIVE_COLOR)
    if masked:
        g.out(s, MP.MP_OPACITY_MASK, "A")
    return finish(m, masked)


WIDE = "float tw = I < 63.5 ? 2.34 : 4.22; float k = max(1, tw / max(W - .35, .5)); q = float2(.5 + (UV.x - .5) * W * k / 4.8, .5 + (UV.y - .5) * k);"
sheet("signs", "T_Signs", 4, 32, uv=WIDE, glow=25.0)
sheet("blades", "T_Signs", 4, 32, uv="q.x = .5 + (UV.x - .5) * .52;", glow=25.0)
sheet("paper", "T_Paper", 8, 4, rough=.8)
sheet("tags", "T_Tags", 4, 8, masked=True, rough=.45)
sheet("plates", "T_Plates", 4, 4, rough=.4)
sheet("names_a", "T_Streets", 8, 64, slot=1, rough=.35)
sheet("names_b", "T_Streets", 8, 64, slot=2, rough=.35)
await asyncio.sleep(0)


def hexes(s):
    """sRGB hex colours to linear, as shader rows."""
    f = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return ", ".join("float3(%.3f,%.3f,%.3f)" % tuple(f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) for h in s.split())


def painted(name, colours, slot=1, rough=.5, metal=0.0, extra="", wear=.5, two=False, bytone=False):
    """Paint or cloth in one of a few colours, picked by an instance number."""
    m = fresh(("M_Paint_" if name in ("frame", "trim") else "MC_") + name)
    g = G(m)
    n = len(colours.split())
    code = "const float3 T[%d] = { %s }; float i = %s; float3 c = T[(int)fmod(i, %d)]; %s return c;" % (n, hexes(colours), "floor(frac(I * 61.7) * %d)" % n if bytone else "floor(I + .5)", n, extra)
    pos = g.n("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    g.link(g.n("WorldPosition"), pos)
    c = custom(g, code, CO.CMOT_FLOAT3, {"I": data(g, 0, 1.0) if bytone else data(g, slot), "P": pos, "Off": data(g, 3)})
    d, k = dirt(g, wear)
    c = g.op("Multiply", g.op("Multiply", c, k), data(g, 0, 1.0))
    g.out(c, MP.MP_BASE_COLOR)
    g.out(custom(g, "return saturate(%.2f + (D - .5) * .5);" % rough, CO.CMOT_FLOAT1, {"D": (d, "G")}), MP.MP_ROUGHNESS)
    g.out(g.n("Constant", r=metal), MP.MP_METALLIC)
    if two:
        m.set_editor_property("two_sided", True)
    return finish(m)


painted("awning", "7d1a1c 1d4a32 1c2f55 191919 5a1626 8a5a1e 2f5f66 6b6b66 a8431f 3b2a4a 27402a 912733", rough=.85, wear=.6,
        extra="if (I > 11.5 && frac((P.x / 100 + Off) / .36) < .5) c = float3(.62, .58, .48);")
painted("newsbox", "123f2a 8e1c1c 1c3f7a c79a1c c9c8c0 b5521c 1f5f3a 1d1d1f", rough=.45)
painted("bikepaint", "15161a 9c1f1f 1d3f78 2f6b4a c9c9c4 d08a1f 3a3a3f 6d2a7a 20777a b8b03a 7a4a2a 0e2a4a", rough=.3)
painted("hoarding", "1c4a35 1c4a35 1a3f63", rough=.6)
painted("frame", "e6e2d8 d9d5ca 2a2a2b 1c1d1e 3a2d23 e9e6de 4f5a52 23382c 8c8578 5a2622 d2cdc0 2e3a48 17181a b7b1a4 443a30 efece4", rough=.45, wear=.7)
# shopfronts: one paint per building, picked by the building's own tone number
painted("trim", "1a1b1c 22302a 3d1c1f 1d2740 4a3a2b 8d8a80 2b2b2d c9c2b0 5b2a20 34453a 6f6a62 17191a", rough=.42, wear=.65, bytone=True)
await asyncio.sleep(0)
for name, col in (("neon_red", (1, .06, .03)), ("neon_blue", (.08, .22, 1))):
    m = fresh("MC_" + name)
    g = G(m)
    g.out(g.n("Constant3Vector", constant=CR(.02, .02, .02, 1)), MP.MP_BASE_COLOR)
    g.out(g.op("Multiply", g.op("Multiply", g.n("Constant3Vector", constant=CR(*col, 1)), g.scalar("Glow", 7000.0)), g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name="Power")), MP.MP_EMISSIVE_COLOR)
    finish(m)

NOISE = """struct NF {
 float h(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
 float n(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
  return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y); }
 float f(float2 p) { return n(p) * .5 + n(p * 2.03 + 7.1) * .3 + n(p * 4.1 + 3.3) * .2; } } F;
"""
ROAD = NOISE + """float2 p = P.xy / 100; float3 c = B; float r = R; float wear = F.f(p / 7);
c *= .82 + .42 * wear;
for (int k = 0; k < 2; k++) {                       // utility cuts: rectangles of newer or older asphalt with tar edges
  float2 s = k ? float2(11, 4.3) : float2(5.2, 8.7), g = p / s + k * 13.7, i = floor(g), q = (g - i) * s;
  float a = F.h(i + 3.1), b = F.h(i + 9.7);
  if (a < (k ? .30 : .24)) {
    float2 lo = s * float2(.08 + .25 * b, .1 + .2 * a), hi = s * float2(.6 + .3 * a, .62 + .3 * b);
    float2 e = min(q - lo, hi - q); float d = min(e.x, e.y) + (F.n(p * 5) - .5) * .05;
    if (d > 0) { c *= b < .6 ? .60 + .2 * a : 1.22; r = saturate(r * (b < .6 ? .92 : 1.05)); }
    if (abs(d) < .022) { c = float3(.022, .022, .023); r = .82; } } }
float cr = abs(F.f(p / 3.1 + 5) - .5);               // sealed cracks wander across the lane
if (cr < .0035 + .003 * F.n(p * 2) && F.n(p / 9 + 2) > .52) { c = float3(.022, .022, .023); r = .82; }
float2 g2 = p / 2.7, i2 = floor(g2); float h2 = F.h(i2 + 1.7);   // oil drips
if (h2 < .3) { float d2 = length((g2 - i2 - .25 - .5 * float2(F.h(i2 + 5), F.h(i2 + 8))) * 2.7) + (F.n(p * 6) - .5) * .16; float o = 1 - smoothstep(.05, .1 + h2 * 1.1, d2); c *= 1 - .55 * o; r = lerp(r, .42, o * .7); }
float wet = smoothstep(.70, .76, F.f(p / 5.5 + 31) + .05 * (F.n(p * 3) - .5));    // a few standing puddles and damp rims
float damp = smoothstep(.62, .74, F.f(p / 5.5 + 31));
c *= 1 - .5 * damp; r = lerp(r, .5, damp * .6); r = lerp(r, .04, wet);
return float4(c, r + 2 * floor(wet * .99 + .5));"""
WALK = NOISE + """float2 p = P.xy / 100; float3 c = B; float r = R;
float2 g = p / 1.52, i = floor(g), q = (g - i) * 1.52; float a = F.h(i), b = F.h(i + 4.4);
c *= .80 + .30 * a; if (b < .07) c *= 1.28; if (b > .93) c *= .72;     // slabs poured in different years
float e = min(min(q.x, 1.52 - q.x), min(q.y, 1.52 - q.y)); c *= lerp(.42, 1, smoothstep(.004, .014, e));
if (a > .72) { float2 dir = normalize(float2(b - .5, F.h(i + 2) - .5)); float d = abs(dot(q - .76, dir) + (F.n(p * 3.3) - .5) * .5); c *= lerp(.4, 1, smoothstep(.002, .008, d)); }
for (int k = 0; k < 2; k++) {                       // trodden-in chewing gum
  float2 u = p / (k ? .31 : .47) + k * 5.3, j = floor(u); float h = F.h(j + 11);
  if (h < .44) { float d = length((u - j - .2 - .6 * float2(F.h(j + 3), F.h(j + 6))) * (k ? .31 : .47)); c *= lerp(.34 + h * .7, 1, smoothstep(.010 + h * .03, .016 + h * .034, d)); } }
float st = F.f(p / 2.3 + 9); c *= 1 - .55 * smoothstep(.56, .8, st); c *= .86 + .28 * F.f(p / 8);
float sp = smoothstep(.60, .78, F.f(p * 1.4 + 40)); c *= 1 - .22 * sp; r = max(r, .74);      // old spills: darker, never shinier, or a low sun turns them white
return float4(c, saturate(r));"""


def ground(name, scan, code, tint, desat):
    m = fresh(name)
    g = G(m)
    wp = g.n("WorldPosition")
    uv = custom(g, "return P.xy / %.2f;" % (dims[scan][0] / 10.0), CO.CMOT_FLOAT2, {"P": wp})
    d = g.sample("Diffuse", tex(scan, "diff"), uv, ST.SAMPLERTYPE_COLOR)
    n = g.sample("Normal", tex(scan, "nor_dx"), uv, ST.SAMPLERTYPE_NORMAL)
    a = g.sample("ARM", tex(scan, "arm"), uv, ST.SAMPLERTYPE_MASKS)
    grey = g.link(d, g.n("Desaturation"), "", "RGB")
    g.link(g.n("Constant", r=desat), grey, "Fraction")
    b = g.op("Multiply", grey, g.n("VectorParameter", parameter_name="Tint", default_value=CR(*tint, 1)))
    w = custom(g, code, CO.CMOT_FLOAT4, {"P": wp, "B": b, "R": (a, "G")})
    rgb, al = g.n("ComponentMask", r=True, g=True, b=True, a=False), g.n("ComponentMask", r=False, g=False, b=False, a=True)
    g.link(w, rgb)
    g.link(w, al)
    g.out(rgb, MP.MP_BASE_COLOR)
    g.out(custom(g, "return A > 1.5 ? A - 2 : A;", CO.CMOT_FLOAT1, {"A": al}), MP.MP_ROUGHNESS)
    g.out(custom(g, "return A > 1.5 ? float3(0, 0, 1) : N;", CO.CMOT_FLOAT3, {"A": al, "N": (n, "RGB")}), MP.MP_NORMAL)
    g.out(a, MP.MP_AMBIENT_OCCLUSION, "R")
    finish(m)
    return m


def rebase(name, parent):
    i = unreal.load_asset("%s/MC_%s" % (D, name))
    MEL.set_material_instance_parent(i, parent)
    MEL.clear_all_material_instance_parameters(i)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)


rebase("frame", unreal.load_asset(D + "/M_Paint_frame"))
rebase("shoptrim", unreal.load_asset(D + "/M_Paint_trim"))
rebase("asphalt", ground("M_Road", "asphalt_02", ROAD, (.31, .31, .315), .3))
rebase("sidewalk", ground("M_Walk", "concrete_pavement", WALK, (.43, .42, .40), .4))
await asyncio.sleep(0)

def shared(g, name):
    return g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name=name)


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

SHOP = NOISE + """float W = max(I.y, 2.2) * 100, hx = W / 2, zt = 325, zb = 12; float id = I.x < 0 ? floor(R * 128) : I.x;
float a = F.h(float2(id, 3.7)), b = F.h(float2(id, 8.1)), e = F.h(float2(id, 21.9)); float dp = 420 + 420 * a;
float3 o = float3(P.x * max(I.w, .3) + I.z * 100, P.y, P.z), d = -normalize(float3(V.x, V.y, V.z));
if (d.y > -1e-3) d.y = -1e-3;
float tx = ((d.x > 0 ? hx : -hx) - o.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x), tz = ((d.z > 0 ? zt : zb) - o.z) / (abs(d.z) < 1e-4 ? 1e-4 : d.z), ty = (-dp - o.y) / d.y;
float t = max(0, min(ty, min(tx, tz))); float3 H = o + d * t; int face = t == tz ? (d.z > 0 ? 2 : 3) : (t == ty ? 0 : 1);
bool goods = a < .62;                                // shelves of stock, otherwise tables, a bar and pictures
if (goods) { float tm = (-dp * .45 - o.y) / d.y; float3 M = o + d * tm; if (tm > 0 && tm < t && M.z < 150 && M.z > zb && frac((M.x + hx) / 210) < .62 && abs(M.x) < hx - 60) { t = tm; H = M; face = 4; } }
else { for (int k = 0; k < 2; k++) { float tm = (-dp * (.25 + .3 * k) - o.y) / d.y; float3 M = o + d * tm; float u = frac((M.x + hx + k * 70) / 190) * 190;
  if (tm > 0 && tm < t && abs(M.x) < hx - 30 && ((M.z < 88 && M.z > 82 && u < 90) || (M.z < 82 && abs(u - 45) < 4) || (M.z < 100 && M.z > zb && abs(u - 115) < 17 && (M.z > 50 || frac(u / 30) < .2)))) { t = tm; H = M; face = 5; } } }
float3 c; float3 wall = lerp(float3(.55, .52, .46), lerp(float3(.30, .38, .36), float3(.42, .2, .15), b), e * .8);
if (face == 2) { c = float3(.6, .6, .58); }
else if (face == 3) { float2 f = floor(H.xy / 30); c = b < .5 ? lerp(float3(.5, .48, .44), float3(.14, .13, .12), frac((f.x + f.y) / 2) * 2) : float3(.24, .15, .08) * (.8 + .4 * F.n(H.xy / float2(9, 80))); }
else if (face == 5) { c = float3(.17, .10, .06); }
else {
  float u = face == 1 ? H.y : H.x; c = wall;
  if (goods && H.z < (face == 4 ? 150 : 235)) {
    float row = floor(H.z / 36), v = frac(H.z / 36); float col = floor(u / 11 + row * .37 + id), w = frac(u / 11 + row * .37 + id);
    float h = F.h(float2(floor(col / 3), row + id)), h2 = F.h(float2(col, row * 7 + 2)); float3 q = saturate(abs(frac(h + float3(0, .667, .333)) * 6 - 3) - 1);
    c = float3(.05, .05, .05); if (v < .07) c = float3(.45, .45, .43);
    else if (v < .45 + .45 * h && w > .08 && w < .94 && h2 > lerp(.06, 1.02, saturate(Co * 2.6 - .5)))      // the shelves empty as the city falls
    { c = lerp(float3(.42, .37, .30), q * float3(.62, .45, .34), .42) * (.22 + .55 * h2); if (v > .25 && v < .42) c = lerp(c, float3(.55, .53, .48), .45); }
  } else if (!goods) { float2 g = float2(frac(u / 130), H.z); if (g.x > .25 && g.x < .7 && g.y > 140 && g.y < 200) c = lerp(float3(.10, .09, .08), float3(.32, .24, .17), F.h(float2(floor(u / 130), id))) * (.7 + .5 * F.n(H.xz / 14)); if (face == 0 && H.z < 110 && b > .4) c = float3(.16, .09, .05); }
}
float bulb = 0; { float3 L = float3(H.x, H.y, zt); float sp = frac(H.y / 190); if (face == 2 && sp > .4 && sp < .52 && frac(H.x / 260 + .2) < .62) bulb = 1; }
float fall = .55 + .45 * saturate(H.z / 300); float3 warm = b > .55 ? float3(1, .78, .5) : float3(.93, 1, .98);
float lit = (e < .12 ? .12 : 1) * lerp(.02, 1, Pw); float day = 1.1 * exp(min(H.y, 0) / 170) * (1 - N);
float3 all = (c * (warm * fall * lit + day * float3(.8, .9, 1)) + bulb * lit * warm * 9) * lerp(1, .075, N);
return min(max(all, 0), 12);                          // Lumen looks at the pane from any side: without limits one pane once lit a whole street"""
m = fresh("M_Shop")
g = G(m)
pos = g.n("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
g.link(g.n("WorldPosition"), pos)
vec = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)
g.link(g.n("CameraVectorWS"), vec)
four = custom(g, "return float4(A, B, C, E);", CO.CMOT_FLOAT4, {"A": data(g, 1, -1.0), "B": data(g, 2, 4.4), "C": data(g, 3), "E": data(g, 4, 1.0)})
room = custom(g, SHOP, CO.CMOT_FLOAT3, {"P": pos, "V": vec, "R": g.n("PerInstanceRandom"), "I": four, "N": night(g), "Pw": shared(g, "Power"), "Co": shared(g, "Collapse")})
g.out(g.n("Constant3Vector", constant=CR(.012, .013, .014, 1)), MP.MP_BASE_COLOR)
g.out(g.op("Multiply", room, g.scalar("RoomLuminance", 230.0)), MP.MP_EMISSIVE_COLOR)
g.out(g.scalar("Roughness", 0.05), MP.MP_ROUGHNESS)
g.out(g.scalar("Specular", 0.55), MP.MP_SPECULAR)
wave = g.sample("Waves", tex("grey_plaster_02", "nor_dx"), g.op("Divide", g.n("TextureCoordinate"), g.n("Constant", r=2.7)), ST.SAMPLERTYPE_NORMAL)
g.out(g.lerp(g.n("Constant3Vector", constant=CR(0, 0, 1, 0)), wave, g.scalar("WaveAmount", 0.02), "", "RGB"), MP.MP_NORMAL)
finish(m)
rebase("glass_shop", m)
await asyncio.sleep(0)

# plain worn materials made from the city surface: scan, tint, extras
city = unreal.load_asset(D + "/M_CitySurface")
for name, scan, t, extra in (
        ("tyre", "grey_plaster_02", (.03, .03, .032), dict(RoughMul=1.2)), ("bag", "grey_plaster_02", (.03, .03, .033), dict(RoughMul=.45)),
        ("wood", "concrete_floor_02", (.36, .25, .16), dict(Desaturate=.6, StreakAmount=1.0, MacroAmount=.8)), ("steelplate", "rusty_painted_metal", (.42, .42, .43), dict(Desaturate=.85, Metallic=.5)),
        ("standpipe", "rusty_painted_metal", (.62, .05, .035), dict(Desaturate=1.0, MacroAmount=.6)), ("mailblue", "rusty_painted_metal", (.05, .12, .36), dict(Desaturate=1.0, NormalAmount=.3)),
        ("scrap", "grey_plaster_02", (1.0, .97, .9), dict(MacroAmount=.8)), ("card", "grey_plaster_02", (.55, .38, .22), dict(MacroAmount=.8)), ("leaf", "grey_plaster_02", (.34, .22, .07), dict(MacroAmount=.8))):
    p = "%s/MC_%s" % (D, name)
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MC_" + name, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, city)
    for param, k in (("Diffuse", "diff"), ("Normal", "nor_dx"), ("ARM", "arm")):
        MEL.set_material_instance_texture_parameter_value(i, param, tex(scan, k))
    MEL.set_material_instance_scalar_parameter_value(i, "SizeM", dims[scan][0] / 1000.0)
    MEL.set_material_instance_vector_parameter_value(i, "Tint", CR(*t, 1))
    for k, v in extra.items():
        MEL.set_material_instance_scalar_parameter_value(i, k, float(v))
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
await asyncio.sleep(0)

pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr, new, unknown = unreal.InterchangeManager.get_interchange_manager_scripted(), 0, set()
for f in [] if opts.get("skip_meshes") else sorted(os.listdir(SRC + "Dress")):
    if not f.endswith(".obj"):
        continue
    p = DST + "/" + f[:-4]
    if seen.get(p) != md5(SRC + "Dress/" + f) or not EAL.does_asset_exist(p):
        par = unreal.ImportAssetParameters()
        for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
            par.set_editor_property(k, v)
        mgr.import_asset(DST, unreal.InterchangeManager.create_source_data(SRC + "Dress/" + f), par)
        seen[p] = md5(SRC + "Dress/" + f)
        new += 1
    s = unreal.load_asset(p)
    slots = list(s.static_materials)
    for q in slots:
        k = str(q.material_slot_name)
        mat = next((unreal.load_asset(D + x + ("brick_red" if k == "wall" else k)) for x in ("/MC_", "/MI_") if EAL.does_asset_exist(D + x + ("brick_red" if k == "wall" else k))), None)
        q.set_editor_property("material_interface", mat) if mat else unknown.add(k)
    s.set_editor_property("static_materials", slots)
    s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(s)
    json.dump(seen, open(REC, "w"))
    await asyncio.sleep(0)
bad = {}
for n in ("MC_signs", "MC_blades", "MC_paper", "MC_tags", "MC_plates", "MC_names_a", "MC_awning", "MC_frame", "M_Road", "M_Walk", "M_Shop"):
    x = unreal.load_asset(D + "/" + n)
    e = [str(v) for v in MEL.get_material_compile_errors(x)] if hasattr(MEL, "get_material_compile_errors") else []
    if e:
        bad[n] = e[:3]
"imported %d of %d pieces | no material for %s | compile errors %s" % (new, len(os.listdir(SRC + "Dress")) - 1, unknown or "none", bad or "none reported")
