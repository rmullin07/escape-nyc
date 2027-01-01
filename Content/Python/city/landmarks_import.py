"""Import the landmarks and the skyline (Tools/city/make_landmarks.py, make_skyline.py) with their materials. Runs without a window.

Windows, joints and lit rooms are drawn by the materials from the metres in the texture coordinates. Far away, when a window is smaller than
a pixel, the drawing melts into its own average, so towers do not flicker.
"""
import hashlib
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
src = open(ROOT + "Content/Python/city/dress_import.py", encoding="utf-8").read()
base = open(ROOT + "Content/Python/build_materials.py", encoding="utf-8").read()
exec(base[:base.index('s = fresh("M_Surface")')])
exec(base[base.index("S = {"):base.index("def inst(")])
SRC, F = ROOT + "SourceAssets/Landmarks/", "/Game/City/Landmarks"
CO, CR = unreal.CustomMaterialOutputType, unreal.LinearColor
exec(src[src.index("def custom("):src.index("def sheet(")])
exec(src[src.index("NOISE = "):src.index("ROAD = ")])
F1, F3, F4 = CO.CMOT_FLOAT1, CO.CMOT_FLOAT3, CO.CMOT_FLOAT4
N_ = lambda g, n: g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name=n)
PINS = lambda g: {"UV": g.n("TextureCoordinate"), "W": g.n("WorldPosition"), "N": g.n("VertexNormalWS"), "E": g.n("CameraPositionWS")}
# how much of the drawing is left: a pixel at distance d covers d * .0008 m. S is the size of the thing drawn
FAR = "\n#define SHARP(S) saturate(1.6 - px * 3.2 / (S))\nfloat px = length(W - E) / 100 * .0009;\nfloat2 seed = fmod(abs(floor(float2(dot(W.xy, N.xy) / 370, N.x * 3.7 + N.y * 9.1))), 61);\n"      # the same all over one flat wall, different on the next


# the Empire State Building floods its upper floors with light at night: blue at the first setbacks, white above, the mast red. Only on its own plot
CROWN = """float z = W.z / 100 - 4.52; float2 off = W.xy / 100 - float2(-959.0, -2002.7);
float3 tone = z < 302 ? float3(.10, .22, 1.0) : z < 328 ? float3(.92, .95, 1.0) : float3(1.0, .09, .06);
float from = z < 302 ? 268.5 : z < 320 ? 302.5 : z < 328 ? 320.5 : 328.5;"""
FLOOD = CROWN + " return z > 268.5 && z < 374 && dot(off, off) < 6400 ? tone * C * (z < 328 ? .8 + 5 * exp((from - z) / 11) : 3.5) * 45 * saturate(Night * 1.25 - .15) * Power : float3(0, 0, 0);"


def plain(name, colour, rough, metal=0.0, wear=.2, flood=False):
    m = fresh("MC_" + name)
    g = G(m)
    s, k = dirt(g, wear)
    c = custom(g, NOISE + FAR + colour, F3, PINS(g))
    g.out(custom(g, "return C * K;", F3, {"C": c, "K": k}), MP.MP_BASE_COLOR)
    g.out(custom(g, "return saturate(%.3f + (D - .5) * .2);" % rough, F1, {"D": (s, "G")}), MP.MP_ROUGHNESS)
    g.out(g.n("Constant", r=metal), MP.MP_METALLIC)
    if flood:
        g.out(custom(g, FLOOD, F3, {"C": c, "W": g.n("WorldPosition"), "Night": N_(g, "Night"), "Power": N_(g, "Power")}), MP.MP_EMISSIVE_COLOR)
    return finish(m)


def drawn(name, code, metal=0.0, spec=.5):
    """lit times 18 is as bright as the rooms behind the ordinary windows (M_Room). code returns the colour and, in w, roughness; it sets lit (light from inside at night, warm or cold) before it ends."""
    m = fresh("MC_" + name)
    g = G(m)
    a = custom(g, NOISE + FAR + "float3 lit = 0; float met = 0;\n" + code + "\nreturn float4(c, r);", F4, PINS(g))
    b = custom(g, NOISE + FAR + "float3 lit = 0; float met = 0;\n" + code + "\nreturn float4(lit, met);", F4, PINS(g))
    rgb = lambda x: g.link(x, q := g.n("ComponentMask", r=True, g=True, b=True, a=False)) or q
    al = lambda x: g.link(x, q := g.n("ComponentMask", r=False, g=False, b=False, a=True)) or q
    g.out(rgb(a), MP.MP_BASE_COLOR)
    g.out(al(a), MP.MP_ROUGHNESS)
    g.out(al(b), MP.MP_METALLIC)
    g.out(g.n("Constant", r=spec), MP.MP_SPECULAR)
    g.out(custom(g, "return L * 18 * saturate(Night * 1.25 - .15) * Power;", F3, {"L": rgb(b), "Night": N_(g, "Night"), "Power": N_(g, "Power")}), MP.MP_EMISSIVE_COLOR)
    return finish(m)


STONE = "float b = F.f(W.xy / 130 + W.z / 170); float run = F.f(float2((W.x + W.y) / 60, W.z / 2200)); "       # weather: slow blotches and streaks running down
plain("lm_limestone", STONE + "float2 q = UV / float2(1.5, .75); q.x += .5 * fmod(abs(floor(q.y)), 2); float2 e = abs(frac(q) - .5); float j = smoothstep(.485, .497, max(e.x, e.y)) * SHARP(.05); return float3(.44, .405, .335) * (.86 + .2 * b) * (.86 + .22 * run) * (.96 + .07 * F.h(floor(q))) * (1 - .4 * j);", .78, flood=True)
plain("lm_terracotta", STONE + "float2 q = UV / float2(1.0, .5); float2 e = abs(frac(q) - .5); float j = smoothstep(.48, .496, max(e.x, e.y)) * SHARP(.04); return float3(.46, .415, .325) * (.82 + .26 * b) * (.80 + .3 * run) * (.94 + .1 * F.h(floor(q))) * (1 - .4 * j);", .6)
plain("lm_whitebrick", STONE + "float2 q = UV / float2(.2, .067); q.x += .5 * fmod(abs(floor(q.y)), 2); float2 e = abs(frac(q) - .5); float j = smoothstep(.44, .48, max(e.x, e.y)) * SHARP(.03); return float3(.50, .49, .455) * (.86 + .2 * b) * (.84 + .24 * run) * (1 - .35 * j);", .66)
plain("lm_darkbrick", STONE + "return float3(.10, .10, .105) * (.85 + .3 * b);", .7)
plain("lm_blackstone", STONE + "return float3(.022, .021, .024) * (.7 + .7 * F.f(UV * 3.1));", .16)
plain("lm_granite", "return float3(.13, .125, .12) * (.75 + .5 * F.n(UV * 160)) * (.9 + .2 * F.f(UV));", .32)
plain("lm_concrete", STONE + "return float3(.36, .335, .29) * (.82 + .25 * b) * (.82 + .26 * run);", .82)
plain("lm_whiteconcrete", STONE + "return float3(.60, .59, .56) * (.90 + .13 * b) * (.92 + .1 * run);", .6)
plain("lm_podium", STONE + "return float3(.22, .23, .235) * (.85 + .25 * b);", .6)
plain("lm_spandrel", STONE + "return float3(.27, .28, .285) * (.8 + .3 * run);", .42, .7, flood=True)
plain("lm_chrome", STONE + "return float3(.60, .61, .62) * (.84 + .2 * run);", .24, 1.0, .06, flood=True)      # stainless steel, dulled by ninety years of weather
plain("lm_steel", STONE + "return float3(.42, .43, .44) * (.85 + .2 * b);", .38, .9, .1, flood=True)
plain("lm_bronze", STONE + "return float3(.17, .115, .06) * (.8 + .4 * b);", .42, .8, .1)
plain("lm_copper", STONE + "return lerp(float3(.20, .36, .29), float3(.13, .26, .21), run) * (.85 + .3 * b);", .74)
plain("lm_bridgestone", STONE + "float2 q = UV / float2(1.6, .8); q.x += .5 * fmod(abs(floor(q.y)), 2); float2 e = abs(frac(q) - .5); float j = smoothstep(.47, .495, max(e.x, e.y)) * SHARP(.06); return float3(.29, .26, .215) * (.75 + .35 * b) * (.8 + .3 * run) * (.9 + .16 * F.h(floor(q))) * (1 - .4 * j);", .85)
plain("lm_bridgetan", STONE + "return float3(.36, .27, .18) * (.8 + .3 * b);", .6, .2)
plain("lm_bridgeblue", STONE + "return float3(.085, .165, .25) * (.8 + .35 * b);", .55, .2)
plain("lm_bridgegrey", STONE + "return float3(.25, .27, .26) * (.8 + .3 * b);", .55, .2)
plain("lm_bridgecable", STONE + "return float3(.36, .35, .33) * (.85 + .2 * b);", .6, .3)
plain("lm_bridgeroad", "return float3(.075, .075, .078) * (.8 + .4 * F.f(W.xy / 300));", .85)
plain("lm_bridgewood", "return float3(.22, .16, .105) * (.8 + .4 * F.h(floor(W.xy / 12)));", .85)
plain("lm_roof", "return float3(.10, .098, .094) * (.75 + .5 * F.f(W.xy / 400));", .92)
plain("lm_dark", "return float3(.012, .012, .013);", .5)
plain("lm_sash", "return float3(.05, .065, .05);", .5)
# a pane of an old tower: every window has its own blind, its own tilt and its own hour of going home
ROOM = "float3 warm = lerp(float3(1.0, .66, .34), float3(.86, .92, 1.0), step(.72, F.h(id + 21.3))); "
drawn("lm_window", """float2 id = floor(UV / float2(1.42, 3.7)) + seed; float h = F.h(id), k = F.h(id + 5.7);
float y = frac(UV.y / 3.7); float blind = step(1 - y, .12 + .5 * k * k) * step(.45, h);
float3 c = lerp(float3(.018, .024, .030), float3(.23, .215, .18), blind * .8); float r = lerp(.07, .4, blind);
""" + ROOM + "lit = warm * step(.60, F.h(id + 13.1)) * (1.1 + 1.6 * k) * lerp(1, .55, blind);", spec=.8)
drawn("lm_shop", """float2 id = floor(UV / float2(6.4, 20)); float3 c = float3(.02, .025, .028) + .05 * F.f(UV * float2(1.1, .8)); float r = .06;
lit = lerp(float3(1.0, .74, .44), float3(.9, .95, 1), F.h(id)) * (2.2 + 1.5 * F.f(UV * 1.4));""", spec=.8)
GLASS = """float2 g = UV / float2(%.2f, %.2f), id = floor(g) + seed, e = frac(g); float h = F.h(id), h2 = F.h(floor(UV / float2(9, %.2f)) + seed + 3.3);
float line_ = max(step(e.x, %.3f), step(e.y, %.3f)); float s = SHARP(%.2f); float bar = lerp(%.3f, line_, s);
float slab = step(e.y, .24) * .5; float3 pane = %s * (.80 + .4 * lerp(.5, h, s)) * (1 - slab * s);
float3 c = lerp(pane, float3(.20, .21, .22), bar); float r = lerp(.05 + .05 * h, .4, bar * s); met = lerp(.75, .5, bar);
""" + ROOM + "float on = step(.52, h2) * step(.25, h); lit = warm * lerp(.30, on * (1 - max(line_, step(e.y, .3))), s) * (.8 + 1.2 * h);"
glass = lambda w, f, tint: GLASS % (w, f, f, .045, .03, w * .6, .07, tint)
drawn("lm_curtain", glass(1.52, 4.0, "float3(.115, .165, .205)"), spec=.9)
drawn("lm_fin", "float3 c = float3(.24, .30, .32) * (.9 + .2 * F.f(UV)); float r = .12; met = .55; lit = float3(.55, .75, 1.0) * .5;", spec=.9)
lamp = lambda name, colour, day, night: drawn(name, "float3 c = %s * .3; float r = .35; lit = %s * %.1f;" % (colour, colour, night))
lamp("lm_crownwindow", "float3(1.0, .90, .70)", 0, 9.0)
lamp("lm_glow", "float3(1.0, .78, .48)", 0, 7.0)
lamp("lm_flame", "float3(1.0, .74, .30)", 0, 20.0)
lamp("lm_beacon", "float3(.95, .97, 1.0)", 0, 30.0)
drawn("lm_crownlight", CROWN + " float3 c = tone * .3; float r = .35; lit = tone * 14;")      # the lamps themselves
# the skyline: whole fronts in one drawing
WALLS = """float2 g = UV / float2(%.2f, %.2f), id = floor(g) + seed, e = frac(g); float h = F.h(id), t = F.f(W.xy / 9000);
float win = step(%.2f, e.x) * step(e.x, 1 - %.2f) * step(.26, e.y) * step(e.y, .80); float s = SHARP(%.2f); float a = lerp(%.3f, win, s);
float3 wall = %s * (.72 + .5 * t) * (.9 + .15 * F.f(float2((W.x + W.y) / 300, W.z / 4000)));
float3 c = lerp(wall, float3(.03, .038, .045) + .10 * step(.7, h) * s, a); float r = lerp(.8, .12, a);
""" + ROOM + "lit = warm * lerp(.40 * %.3f, win * step(.60, F.h(id + 9.1)), s) * (1 + 1.5 * h);"


def front(name, bay, floor, side, colour):
    a = (1 - 2 * side) * .54
    drawn(name, WALLS % (bay, floor, side, side, bay * .4, a, colour, a), spec=.6)


front("sk_brick", 2.9, 3.3, .29, "float3(.21, .095, .065)")
front("sk_brick2", 3.3, 3.1, .31, "float3(.27, .17, .11)")
front("sk_brick3", 2.5, 3.2, .27, "float3(.15, .085, .07)")
front("sk_stone2", 2.4, 3.8, .30, "float3(.29, .275, .24)")
front("sk_tan2", 2.6, 3.2, .30, "float3(.39, .33, .25)")
front("sk_white2", 4.2, 3.1, .14, "float3(.38, .385, .38)")
drawn("sk_glass2", glass(2.4, 3.6, "float3(.14, .17, .165)"), spec=.9)
front("sk_stone", 2.8, 3.6, .25, "float3(.36, .33, .27)")
front("sk_tan", 3.1, 3.3, .26, "float3(.33, .255, .175)")
front("sk_concrete", 3.4, 3.4, .17, "float3(.27, .26, .24)")
front("sk_white", 3.0, 3.2, .18, "float3(.46, .45, .42)")
drawn("sk_glass", glass(1.6, 3.9, "float3(.10, .15, .18)"), spec=.9)
drawn("sk_blue", glass(1.8, 4.0, "float3(.075, .135, .21)"), spec=.9)
drawn("sk_dark", glass(1.5, 3.8, "float3(.045, .048, .052)"), spec=.9)
plain("sk_roof", "return lerp(float3(.09, .088, .085), float3(.23, .225, .215), F.h(floor(W.xy / 4500))) * (.8 + .4 * F.f(W.xy / 500));", .9)
plain("sk_foot", "return lerp(float3(.045, .043, .04), float3(.17, .145, .12), saturate((length(W - E) - 15000) / 20000)) * (.8 + .4 * F.f(UV));", .6)        # dark behind shop glass, an ordinary wall from far away
plain("sk_ground", "float n = F.f(W.xy / 900), k = F.f(W.xy / 140); return lerp(float3(.042, .042, .043), float3(.085, .083, .079), n) * (.8 + .4 * k);", .9)
plain("sk_lawn", "float n = F.f(W.xy / 700), k = F.f(W.xy / 90); return lerp(float3(.035, .052, .018), float3(.075, .082, .034), n) * (.75 + .5 * k);", .95)
plain("sk_trees", "float n = F.f(W.xy / 260), k = F.f(W.xy / 1900); return lerp(float3(.022, .042, .012), float3(.075, .105, .028), n) * (.7 + .6 * k);", .9)
plain("sk_plant", "return float3(.17, .145, .12) * (.7 + .5 * F.f(UV));", .85)

REC = ROOT + "Saved/landmarks_imported.json"
seen = json.load(open(REC)) if os.path.exists(REC) else {}
md5 = lambda f: hashlib.md5(open(f, "rb").read()).hexdigest()
mgr, unknown, new, tris = unreal.InterchangeManager.get_interchange_manager_scripted(), set(), 0, []
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".obj") or seen.get(f) == md5(SRC + f) and EAL.does_asset_exist(F + "/" + f[:-4]):
        continue
    pipe = unreal.InterchangeGenericAssetsPipeline()
    pipe.material_pipeline.set_editor_property("import_materials", False)
    pipe.mesh_pipeline.set_editor_property("build_nanite", True)
    pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    par = unreal.ImportAssetParameters()
    for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
        par.set_editor_property(k, v)
    mgr.import_asset(F, unreal.InterchangeManager.create_source_data(SRC + f), par)
    s = unreal.load_asset(F + "/" + f[:-4])
    slots = list(s.static_materials)
    for q in slots:
        k = str(q.material_slot_name)
        x = unreal.load_asset(D + "/MC_" + k) if EAL.does_asset_exist(D + "/MC_" + k) else None
        q.set_editor_property("material_interface", x) if x else unknown.add(k)
    s.set_editor_property("static_materials", slots)
    if not f.startswith(("sky_", "far_")):       # those are never touched
        s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(s)
    z = s.get_bounds()
    tris.append("%s top %.0f" % (f[:-4], (z.origin.z + z.box_extent.z) / 100))
    seen[f] = md5(SRC + f)
    new += 1
json.dump(seen, open(REC, "w"))
given = 0
for f in sorted(seen):                               # meshes that came in before one of their materials existed
    s = unreal.load_asset(F + "/" + f[:-4]) if EAL.does_asset_exist(F + "/" + f[:-4]) else None
    slots, k = (list(s.static_materials), 0) if s else ([], 0)
    for q in slots:
        n = str(q.material_slot_name)
        x = "%s/MC_%s" % (D, n)
        if (q.material_interface is None or not str(q.material_interface.get_name()).startswith("MC_")) and EAL.does_asset_exist(x):
            q.set_editor_property("material_interface", unreal.load_asset(x))
            k += 1
    if k:
        s.set_editor_property("static_materials", slots)
        EAL.save_loaded_asset(s)
        given += k
"landmark meshes %d, given later %d | no material for %s | %s" % (new, given, unknown or "none", ", ".join(t for t in tris if not t.startswith(("sky_", "far_"))))
