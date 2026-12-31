"""Import the pieces of the falling city (Tools/city/make_collapse.py, draw_notes.ps1) and build their materials.

Fire, smoke, candlelight and broken glass are drawn by small shaders, so no effect files are needed. Lights that depend on
the grid follow Power; everything here burns or hangs without it. Runs without a window (Saved/cmdlet.ps1).
"""
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
src = open(ROOT + "Content/Python/city/dress_import.py", encoding="utf-8").read()
base = open(ROOT + "Content/Python/build_materials.py", encoding="utf-8").read()
exec(base[:base.index('s = fresh("M_Surface")')])                  # shared helpers: tex, fresh, G, ST, dims
exec(base[base.index("S = {"):base.index("def inst(")])
SRC, DST = ROOT + "SourceAssets/", "/Game/City/Dress"
CO, CR = unreal.CustomMaterialOutputType, unreal.LinearColor
exec(src[src.index("def custom("):src.index("WIDE = ")])           # custom, data, finish, dirt, sheet
exec(src[src.index("def hexes("):src.index('painted("awning"')])   # hexes, painted
exec(src[src.index("NOISE = "):src.index("ROAD = ")])
F = "/Game/City/Collapse"
for n in ("T_Notes", "T_Spray"):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=SRC + "Signs/%s.png" % n, destination_path=DST, automated=True, replace_existing=True, save=True).items():
        t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    x = unreal.load_asset(DST + "/" + n)
    for a in ("address_x", "address_y"):
        x.set_editor_property(a, unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(x)
sheet("notes", "T_Notes", 4, 8, rough=.85)
sheet("spray", "T_Spray", 4, 8, masked=True, rough=.5)
painted("tent", "2f5a3a 27466f 8a4a1f 6b6e70 a08a3a 5a2430 3a5f66 44484c", rough=.8, wear=.7, two=True)
painted("tarp", "1d4f8a 1f5fa0 3a4a3a 6a6d6e 7a5a34 2a4d72", rough=.55, wear=.7, two=True)
painted("blanket", "4a4f58 6a4a3a 5b2f33 3a4a3c 7a7468 2e3650 80684a 5a5560", rough=.95, wear=.6)
painted("luggage", "17181b 1f3352 5a1f28 3b3d40 24423a 6a5436", rough=.45, wear=.4)
painted("door_a", "6a4a30 d0cbbd 3f5a4a 7a2f26", rough=.6, wear=.8)
painted("door_b", "c9c3b4 4a3322 5a6a74 30353a", rough=.6, wear=.8)
painted("stripes", "d8641a", rough=.5, wear=.6, extra="if (frac((P.x + P.z) / 30) < .5) c = float3(.80, .79, .75);")
N_ = lambda g, n: g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name=n)
F3 = CO.CMOT_FLOAT3


def plain(name, col, rough, metal=0.0, glow=None, two=False):
    m = fresh("MC_" + name)
    g = G(m)
    g.out(g.n("Constant3Vector", constant=CR(*col, 1)), MP.MP_BASE_COLOR)
    g.out(g.n("Constant", r=rough), MP.MP_ROUGHNESS)
    g.out(g.n("Constant", r=metal), MP.MP_METALLIC)
    if glow:
        g.out(custom(g, NOISE + "float2 p = P.xy / 6; float n = F.f(p + T * .13) * .7 + .3 * F.n(p * 3 - T * .4); return float3(1, .24 + .2 * n, .035) * pow(saturate(n * 1.35), 3) * %.0f;" % glow, F3, {"P": g.n("WorldPosition"), "T": g.n("Time")}), MP.MP_EMISSIVE_COLOR)
    if two:
        m.set_editor_property("two_sided", True)
    return finish(m)


plain("dark", (.008, .008, .009), .85)
plain("char", (.012, .011, .010), .95)
plain("pole", (.35, .36, .37), .35, .9)
plain("shard", (.38, .43, .42), .06, .0, two=True)
plain("ember", (.02, .015, .012), .9, glow=5200)
plain("heli", (.015, .03, .085), .28, .2)
plain("heli_glass", (.01, .012, .014), .04)
# rust and plywood come from the scans
city = unreal.load_asset(D + "/M_CitySurface")
for name, scan, t, extra in (("kerb", "concrete_floor_02", (.60, .58, .55), dict(MacroAmount=.8)), ("rust", "rusty_painted_metal", (.34, .17, .09), dict(Desaturate=.55, MacroAmount=.9)), ("ply", "concrete_floor_02", (.60, .43, .26), dict(Desaturate=.7, StreakAmount=.8, MacroAmount=.7)), ("burnt", "rusty_painted_metal", (.12, .085, .07), dict(Desaturate=.5, MacroAmount=1.0, RoughMul=1.3))):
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
# a window with its glass knocked out: black behind, jagged teeth of glass left in the frame
m = fresh("MC_smash")
g = G(m)
hole = custom(g, NOISE + """float2 q = UV - .5; float a = atan2(q.y, q.x); float r = length(q) * 2; float s = R * 37;
float k = floor(a * 5.1 + s), f = frac(a * 5.1 + s); float t = lerp(F.h(float2(k, s)), F.h(float2(k + 1, s)), f); t = max(t, abs(f - .5) * .9 * F.h(float2(k, 3 + s)));
float edge = .62 + .42 * t; return r < edge ? 1 : (r < edge + .018 ? .5 : 0);""", CO.CMOT_FLOAT1, {"UV": g.n("TextureCoordinate"), "R": data(g, 0, .3)})
g.out(hole, MP.MP_OPACITY_MASK)
g.out(custom(g, "return H > .7 ? float3(.006, .006, .007) : float3(.45, .5, .5);", F3, {"H": hole}), MP.MP_BASE_COLOR)
g.out(custom(g, "return H > .7 ? .95 : .1;", CO.CMOT_FLOAT1, {"H": hole}), MP.MP_ROUGHNESS)
g.out(custom(g, "return H > .7 ? .02 : .5;", CO.CMOT_FLOAT1, {"H": hole}), MP.MP_SPECULAR)
finish(m, True)


def fx(name, colour, alpha, pins, facing=True, additive=False, size=(100.0, 100.0)):
    """A see-through card without lighting. Facing cards turn round their foot to the viewer; numbers 1 and 2 are width and height in metres."""
    m = fresh("MC_" + name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE if additive else unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    g = G(m)
    P = {"UV": g.n("TextureCoordinate"), "T": g.n("Time"), "S": data(g, 0, .4), "Night": N_(g, "Night")}
    c = custom(g, NOISE + colour, F3, P)
    a = custom(g, NOISE + alpha, CO.CMOT_FLOAT1, P)
    fade = g.n("DepthFade", fade_distance_default=60.0 if facing else 4.0)
    g.link(a, fade, "Opacity")
    if additive:
        g.out(g.op("Multiply", c, fade), MP.MP_EMISSIVE_COLOR)
    else:
        g.out(c, MP.MP_EMISSIVE_COLOR)
        g.out(fade, MP.MP_OPACITY)
    if facing:
        z = g.n("Constant3Vector", constant=CR(0, 0, 0, 1))
        foot = g.n("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        g.link(z, foot)
        w = custom(g, "float2 v = Cam.xy - Foot.xy; v /= max(length(v), 1); float3 r = float3(-v.y, v.x, 0); return Foot + r * (UV.x - .5) * W * 100 + float3(0, 0, UV.y * H * 100) - P;", F3,
                   {"Cam": g.n("CameraPositionWS"), "Foot": foot, "UV": g.n("TextureCoordinate"), "W": data(g, 1, 1.0), "H": data(g, 2, 1.6), "P": g.n("WorldPosition")})
        g.out(w, MP.MP_WORLD_POSITION_OFFSET)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("use_translucency_vertex_fog", False)      # haze painted over dark smoke turns it white
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


FLAME = """float2 u = float2((UV.x - .5) * 2, 1 - UV.y); float y = 1 - u.y; float t = T * 1.15 + S * 31;
float w = (F.f(float2(u.x * 1.6 + S * 9, y * 2.1 - t * 1.25)) - .5) * (.25 + y * 1.15); float x = u.x + w;
float body = 1 - smoothstep(.0, 1, abs(x) / max(.04, .78 * pow(1 - y, .62) + .06));
float tongue = F.f(float2(x * 3.1 + S * 5, y * 3.4 - t * 2.2)); float f = body * smoothstep(y * .95 - .06, y * .95 + .30, tongue * 1.22) * smoothstep(0, .05, y);
"""
fx("fire", FLAME + "return lerp(float3(1, .10, .008), lerp(float3(1, .32, .035), float3(1, .72, .30), saturate(f * 1.6 - .7)), saturate(f * 1.8)) * lerp(9000, 2600, Night) * saturate(f * 1.6);", FLAME + "return saturate(f * 1.5);", None, additive=True)
SMOKE = """float2 u = float2((UV.x - .5) * 2, UV.y); float t = T * .035 + S * 17; float y = u.y;
float lean = y * y * .42 * (S > .5 ? 1 : .7); float x = (u.x + .55 - lean * 2.3 - .22 * 0) ; float wide = .12 + .58 * pow(y, .8);
float n = F.f(float2(x * 2.3 + S * 7, y * 5.2 - t * 5)) * .62 + F.f(float2(x * 6 - t, y * 13 - t * 9)) * .38; float d = 1 - smoothstep(.25, 1, abs(x + (n - .5) * .5) / wide);
float a = d * smoothstep(.18, .62, n + .22 * (1 - y)) * smoothstep(0, .02, y) * (1 - smoothstep(.55, 1, y));
"""
fx("smoke", SMOKE + "float lit = .55 + .75 * F.f(float2(x * 3.7 + .4, y * 8 - t * 5)); float3 c = lerp(float3(.030, .028, .027), float3(.115, .108, .104), y) * lit; float3 glow = float3(1, .30, .06) * exp(-y * 9) * lerp(.25, 1, Night); return c * lerp(5200, 26, Night) + glow * lerp(500, 150, Night);", SMOKE + "return saturate(pow(saturate(a), .62) * 1.12);", None)
fx("candle", "float2 q = UV - float2(.5, .22); q.x *= .8; float k = .78 + .22 * F.n(float2(T * 5.3 + S * 40, S * 9)); return float3(1, .46, .13) * exp(-dot(q, q) * 9) * k * 130 * Night;", "return 1;", None, facing=False, additive=True)
fx("blaze", "float t = T * 1.4 + S * 23; float2 p = UV * float2(3, 2.4); float n = F.f(float2(p.x, p.y - t * 1.6)) * .65 + F.f(float2(p.x * 2.6 + 4, p.y * 2 - t * 3)) * .35; float f = smoothstep(.22 + UV.y * .34, .75, n); return lerp(float3(.9, .10, .01), float3(1, .55, .14), f) * f * lerp(8000, 1900, Night);", "return 1;", None, facing=False, additive=True)
# soot licking up the wall above a burnt window
m = fresh("MC_soot")
g = G(m)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
g.out(g.n("Constant3Vector", constant=CR(.006, .0055, .005, 1)), MP.MP_BASE_COLOR)
g.out(g.n("Constant", r=.95), MP.MP_ROUGHNESS)
g.out(custom(g, NOISE + "float x = abs(UV.x - .5) * 2; float n = F.f(float2(UV.x * 5 + S * 9, UV.y * 2.2 + S)); float w = .55 + .35 * UV.y; return saturate((1 - smoothstep(w * .5, w, x + (n - .5) * .4)) * (1 - smoothstep(.25, 1, UV.y + (n - .5) * .5)) * 1.1) * .93;", CO.CMOT_FLOAT1, {"UV": g.n("TextureCoordinate"), "S": data(g, 0, .4)}), MP.MP_OPACITY)
m.set_editor_property("used_with_instanced_static_meshes", True)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)

mgr, unknown, new = unreal.InterchangeManager.get_interchange_manager_scripted(), set(), 0
FLAT = ("fx_", "soot", "smash")
for f in sorted(os.listdir(SRC + "Collapse")):
    if not f.endswith(".obj"):
        continue
    see = f[len("SM_Fall_"):].startswith(FLAT)
    pipe = unreal.InterchangeGenericAssetsPipeline()
    pipe.material_pipeline.set_editor_property("import_materials", False)
    pipe.mesh_pipeline.set_editor_property("build_nanite", not see)
    pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    par = unreal.ImportAssetParameters()
    for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
        par.set_editor_property(k, v)
    mgr.import_asset(F, unreal.InterchangeManager.create_source_data(SRC + "Collapse/" + f), par)
    s = unreal.load_asset(F + "/" + f[:-4])
    slots = list(s.static_materials)
    for q in slots:
        k = str(q.material_slot_name)
        mat = next((unreal.load_asset(D + x + k) for x in ("/MC_", "/MI_") if EAL.does_asset_exist(D + x + k)), None)
        q.set_editor_property("material_interface", mat) if mat else unknown.add(k)
    s.set_editor_property("static_materials", slots)
    s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(s)
    new += 1
bad = {}
for n in ("notes", "spray", "tent", "tarp", "smash", "fire", "smoke", "candle", "blaze", "soot", "ember", "stripes"):
    e = [str(v) for v in MEL.get_material_compile_errors(unreal.load_asset(D + "/MC_" + n))] if hasattr(MEL, "get_material_compile_errors") else []
    if e:
        bad[n] = e[:2]
"collapse pieces %d | no material for %s | compile errors %s" % (new, unknown or "none", bad or "none reported")
