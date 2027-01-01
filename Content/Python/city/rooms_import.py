"""Import the rooms (Tools/city/make_rooms.py, draw_rooms.ps1), their materials, and BP_RoomLight and BP_RoomDoor. Runs without a window."""
import hashlib
import importlib
import json
import os
import unreal
from city import bpkit
importlib.reload(bpkit)
from city.bpkit import BT, KM, KS, GS, Kit

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
src = open(ROOT + "Content/Python/city/dress_import.py", encoding="utf-8").read()
base = open(ROOT + "Content/Python/build_materials.py", encoding="utf-8").read()
exec(base[:base.index('s = fresh("M_Surface")')])                  # shared helpers: tex, fresh, G, ST, dims
exec(base[base.index("S = {"):base.index("def inst(")])
SRC, DST, F = ROOT + "SourceAssets/", "/Game/City/Dress", "/Game/City/Rooms"
CO, CR = unreal.CustomMaterialOutputType, unreal.LinearColor
exec(src[src.index("def custom("):src.index("def sheet(")])        # custom, data, finish, dirt
exec(src[src.index("NOISE = "):src.index("ROAD = ")])
F1, F2, F3 = CO.CMOT_FLOAT1, CO.CMOT_FLOAT2, CO.CMOT_FLOAT3
REC = ROOT + "Saved/rooms_imported.json"
seen = json.load(open(REC)) if os.path.exists(REC) else {}
md5 = lambda f: hashlib.md5(open(f, "rb").read()).hexdigest()
N_ = lambda g, n: g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name=n)
for sheet_ in ("T_Rooms", "T_Goods"):
    if seen.get(sheet_) != md5(SRC + "Signs/%s.png" % sheet_):
        t = unreal.AssetImportTask()
        for k, v in dict(filename=SRC + "Signs/%s.png" % sheet_, destination_path=DST, automated=True, replace_existing=True, save=True).items():
            t.set_editor_property(k, v)
        tools.import_asset_tasks([t])
        seen[sheet_] = md5(SRC + "Signs/%s.png" % sheet_)


def mat(name, colour, rough, metal=0.0, glow=None, normal=None, wear=.12, spec=None):
    """A surface drawn by a few lines of shader. UV is in metres on plain faces."""
    m = fresh("MC_" + name)
    g = G(m)
    P = lambda: {"UV": g.n("TextureCoordinate"), "W": g.n("WorldPosition"), "N": g.n("VertexNormalWS")}
    s, k = dirt(g, wear)
    c = custom(g, NOISE + colour, F3, P())
    g.out(custom(g, "return C * K * %s;" % (".22" if glow else "1"), F3, {"C": c, "K": k}), MP.MP_BASE_COLOR)      # a lamp that is off is a grey sheet
    g.out(custom(g, NOISE + "return %s;" % rough if isinstance(rough, str) else "return saturate(%.3f + (D - .5) * .25);" % rough, F1, dict(P(), D=(s, "G"))), MP.MP_ROUGHNESS)
    g.out(g.n("Constant", r=metal), MP.MP_METALLIC)
    if spec is not None:
        g.out(g.n("Constant", r=spec), MP.MP_SPECULAR)
    if normal:
        g.out(custom(g, NOISE + normal, F3, P()), MP.MP_NORMAL)
    if glow:                                          # by day the street is bright, so the lamps have to be too
        g.out(custom(g, "return C * lerp(%.1f, %.1f, saturate(Night)) * Power;" % glow, F3, {"C": c, "Night": N_(g, "Night"), "Power": N_(g, "Power")}), MP.MP_EMISSIVE_COLOR)
    return finish(m)


# tiles: a size, the joint, a small difference from tile to tile
TILE = "float2 q = UV * float2(%s); %s float2 c = floor(q), e = abs(frac(q) - .5); float j = smoothstep(.5 - %s, .5 - %s * .5, max(e.x * %s, e.y)); float h = F.h(c + 3.7); "
GROUT = "float foot = F.f(UV * 1.3); "
mat("room_vinyl", TILE % ("3.28, 3.28", "", ".006", ".006", "1") + GROUT + "float3 a = lerp(float3(.52, .52, .49), float3(.44, .45, .43), h) * (.86 + .22 * F.n(UV * 90)); return lerp(a, float3(.13, .12, .11), j * .8) * lerp(.72, 1, smoothstep(.25, .65, foot));", .32)
mat("room_check", TILE % ("3.28, 3.28", "", ".006", ".006", "1") + GROUT + "float k = frac((c.x + c.y) * .5) * 2; float3 a = lerp(float3(.50, .47, .40), float3(.045, .043, .042), k) * (.85 + .25 * h); return lerp(a, float3(.09, .08, .07), j * .7) * lerp(.65, 1, smoothstep(.25, .65, foot));", .34)
mat("room_quarry", TILE % ("6.5, 6.5", "", ".03", ".03", "1") + GROUT + "float3 a = lerp(float3(.22, .070, .038), float3(.15, .050, .030), h); return lerp(a, float3(.10, .09, .08), j) * lerp(.7, 1, smoothstep(.25, .65, foot));", .42)
mat("room_hex", "float2 p = UV * 38, s = float2(1, 1.732); float4 hc = floor(float4(p, p - float2(.5, 1)) / s.xyxy) + .5; float4 hh = float4(p - hc.xy * s, p - (hc.zw + .5) * s); bool k = dot(hh.xy, hh.xy) < dot(hh.zw, hh.zw); float2 r = k ? hh.xy : hh.zw, id = k ? hc.xy : hc.zw + 9.5;"
    "float2 b = abs(r); float e = max(dot(b, float2(.5, .866)), b.x); float j = smoothstep(.43, .47, e); float2 fl = abs(frac(id / float2(8, 5)) - .5); float dot_ = step(fl.x, .07) * step(fl.y, .11);"
    + GROUT + "float3 a = lerp(float3(.55, .53, .47), float3(.03, .03, .032), dot_) * (.85 + .2 * F.h(id)); return lerp(a, float3(.12, .11, .10), j) * lerp(.55, 1, smoothstep(.25, .7, foot));", .4)
mat("room_tile", TILE % ("6.6, 13.2", "q.x += .5 * frac(floor(q.y) * .5) * 2;", ".03", ".03", "1.0") + "float3 a = float3(.62, .61, .56) * (.93 + .1 * h); float low = smoothstep(0, .6, UV.y); return lerp(a, float3(.24, .22, .19), j) * lerp(.72, 1, low);", .14, wear=.2)
mat("room_wall", "float low = smoothstep(0, 1.1, UV.y); float n = F.f(UV * 2.1); return float3(.56, .53, .46) * (.9 + .16 * n) * lerp(.8, 1, low);", .62)
mat("room_low", "return float3(.17, .13, .095) * (.8 + .4 * F.n(UV * float2(60, 5)));", .5)
mat("room_green", "return float3(.055, .15, .085) * (.88 + .2 * F.f(UV * 3));", .38, wear=.6)
mat("room_red", "return float3(.36, .025, .02);", .3)
mat("room_white", "return float3(.62, .61, .57);", .36)
mat("room_wax", "return float3(.72, .64, .47);", .4)
mat("room_shelf", "return float3(.47, .45, .39);", .42)
mat("room_tag", "return float3(.66, .65, .61);", .3)              # the plastic strip the price tags sit in
mat("room_wood", "float g = F.f(UV * float2(3, 26)); float r = F.f(UV * float2(9, 60)); return lerp(float3(.13, .055, .024), float3(.055, .022, .011), g) * (.8 + .5 * r);", .3)
mat("room_counter", "float g = F.f(UV * float2(4, 34)); return lerp(float3(.30, .17, .085), float3(.17, .09, .045), g);", .3)
mat("room_doorpaint", "return lerp(float3(.13, .035, .025), float3(.09, .026, .020), F.f(UV * 4));", .3, wear=.6)
mat("steel", "return float3(.50, .50, .49) * (.88 + .2 * F.n(UV * float2(4, 420)));", .30, 1.0, wear=.05)
mat("brass", "return float3(.52, .36, .13) * (.7 + .4 * F.f(UV * 14));", .34, 1.0, wear=.12)
mat("room_ceiling", "float2 q = UV / .61; float2 e = abs(frac(q) - .5); float j = step(.478, max(e.x, e.y)); float h = F.h(floor(q)); float pit = step(.76, F.n(UV * 170)) * .45; float st = smoothstep(.66, .78, F.f(UV * .9 + 4)) * step(.96, h);"
    "return lerp(lerp(float3(.60, .59, .55) * (.93 + .1 * h) * (1 - pit * .5), float3(.33, .25, .15), st * .6), float3(.66, .65, .62), j);", .85, wear=.15)
mat("room_panel", "return float3(1, .97, .90);", .4, glow=(2300.0, 190.0), wear=0)
mat("room_cold", "return float3(.88, .96, 1);", .4, glow=(2600.0, 240.0), wear=0)
mat("room_glowbar", "return float3(1, .32, .06);", .4, glow=(900.0, 160.0), wear=0)
mat("room_glowblue", "float2 q = frac(UV * 30); return lerp(float3(.05, .16, .55), float3(.7, .8, .95), step(.7, F.h(floor(UV * float2(40, 26)))) * .8);", .2, glow=(500.0, 50.0), wear=0)
mat("room_pie", """float2 p = (frac(UV) - .5) * 2; float id = floor(UV.x); float r = length(p), a = atan2(p.y, p.x); float n = F.f(p * 5 + id * 7), f = F.n(p * 26 + id);
float3 cheese = lerp(float3(.62, .33, .075), float3(.70, .50, .20), n); cheese = lerp(cheese, float3(.36, .055, .018), smoothstep(.52, .66, F.f(p * 7 + 3 + id)) * .8); cheese *= lerp(1, .55, step(.86, f));
if (frac(id * .5) < .1) { float2 g = p * 3.3; float2 c = floor(g) + .5 + (float2(F.h(floor(g) + id), F.h(floor(g) + 5 + id)) - .5) * .5; float d = length(g - c); if (d < .34 && r < .82) cheese = lerp(float3(.30, .035, .02), float3(.15, .015, .012), smoothstep(.2, .34, d)) * (.8 + .4 * f); }
float crust = smoothstep(.84, .90, r + (n - .5) * .06); float3 bread = lerp(float3(.50, .27, .09), float3(.16, .07, .025), smoothstep(.45, .75, F.f(float2(a * 4, r * 5) + id))); float cut = smoothstep(.016, .006, abs(sin(a * 4)) * r * .25);
return lerp(lerp(cheese, bread, crust), float3(.12, .045, .02), cut * .8);""", .38, wear=0)
for name, rough, metal, spec in (("goods", ".52", 0.0, .4), ("goods_shiny", ".20", 0.0, .5), ("goods_metal", ".30", .75, .5), ("goods_glow", ".25", 0.0, .5), ("goods_old", ".8", 0.0, .3)):
    m = fresh("MC_" + name)                           # printed packs (draw_goods.ps1); what lies on the floor after the looting is trodden on
    g = G(m)
    s = g.sample("Labels", unreal.load_asset(DST + "/T_Goods"), g.n("TextureCoordinate"), ST.SAMPLERTYPE_COLOR)
    P = {"UV": g.n("TextureCoordinate"), "W": g.n("WorldPosition"), "C": (s, "RGB")}
    old = "float n = F.f(W.xy * .05); C = lerp(dot(C, float3(.3, .6, .1)), C, .55); return lerp(C, float3(.16, .145, .12), saturate(n * 1.1 - .1)) * .7;"
    g.out(custom(g, NOISE + (old if name == "goods_old" else "return C * .82;"), F3, P), MP.MP_BASE_COLOR)      # print is never as bright as the drawing
    g.out(custom(g, NOISE + "return saturate(%s + (F.n(W.xy * .35 + W.z * .3) - .5) * .1);" % rough, F1, {"W": g.n("WorldPosition")}), MP.MP_ROUGHNESS)
    g.out(g.n("Constant", r=metal), MP.MP_METALLIC)
    g.out(g.n("Constant", r=spec), MP.MP_SPECULAR)
    if name == "goods_glow":
        g.out(custom(g, "return C * lerp(420, 34, saturate(Night)) * Power;", F3, {"C": (s, "RGB"), "Night": N_(g, "Night"), "Power": N_(g, "Power")}), MP.MP_EMISSIVE_COLOR)
    finish(m)
mat("plastic", "return float3(.028, .028, .030);", .34, wear=.05)
mat("deli_bread", "float n = F.f(W.xy * .22 + W.z * .3); return lerp(float3(.44, .22, .075), float3(.22, .085, .025), smoothstep(.35, .7, n)) * lerp(.8, 1.15, F.n(W.xy * 2.4));", .55, wear=0)
mat("deli_meat", "float n = F.f(UV * 38); return lerp(float3(.50, .17, .13), float3(.62, .42, .34), smoothstep(.55, .68, n));", .3, wear=0)
mat("deli_rind", "return lerp(float3(.34, .10, .055), float3(.20, .05, .03), F.f(W.xy * .16 + W.z * .2));", .32, wear=0)
mat("deli_cheese", "return float3(.66, .37, .055) * (.92 + .14 * F.f(W.xy * .2));", .38, wear=0)
mat("deli_white", "return float3(.68, .62, .44) * (.94 + .1 * F.f(W.xy * .2));", .38, wear=0)
mat("deli_green", "float n = F.n(W.xy * 1.3 + W.z); float k = F.h(floor(W.xy * .7)); return k > .82 ? float3(.42, .035, .02) : lerp(float3(.05, .13, .02), float3(.17, .27, .05), n);", .3, wear=0)
mat("deli_slaw", "float n = F.n(W.xy * 1.5 + W.z); float k = F.h(floor(W.xy * .8)); return k > .8 ? float3(.52, .20, .03) : lerp(float3(.45, .42, .26), float3(.66, .63, .48), n);", .35, wear=0)

m = fresh("MC_room_pics")
g = G(m)
s = g.sample("Boards", unreal.load_asset(DST + "/T_Rooms"), g.n("TextureCoordinate"), ST.SAMPLERTYPE_COLOR)
g.out(s, MP.MP_BASE_COLOR, "RGB")
g.out(g.n("Constant", r=.45), MP.MP_ROUGHNESS)
g.out(custom(g, "return C * lerp(170, 13, saturate(Night)) * Power;", F3, {"C": (s, "RGB"), "Night": N_(g, "Night"), "Power": N_(g, "Power")}), MP.MP_EMISSIVE_COLOR)
finish(m)

m = fresh("MC_pane")                                  # clean shop glass: a little of the sky at a slant, smears, otherwise nothing
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
m.set_editor_property("translucency_pass", unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF)      # part of the picture before it is smoothed over time: people outside left ragged ghosts
m.set_editor_property("two_sided", True)
g = G(m)
g.out(g.n("Constant3Vector", constant=CR(.02, .025, .024, 1)), MP.MP_BASE_COLOR)
g.out(g.n("Constant", r=.06), MP.MP_ROUGHNESS)
g.out(g.n("Constant", r=.5), MP.MP_SPECULAR)
fr = g.n("Fresnel", exponent=4.0, base_reflect_fraction=.04)
g.out(custom(g, NOISE + "return saturate(.05 + .5 * Fr + .05 * smoothstep(.5, .8, F.f(UV * 1.7)));", F1, {"Fr": fr, "UV": g.n("TextureCoordinate")}), MP.MP_OPACITY)
m.set_editor_property("used_with_instanced_static_meshes", True)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)

LOOK = 2                                              # raise it when a material gets a new name, so that every mesh finds it
mgr, unknown, new = unreal.InterchangeManager.get_interchange_manager_scripted(), set(), 0
for f in sorted(os.listdir(SRC + "Rooms")):
    if not f.endswith(".obj") or seen.get(f) == md5(SRC + "Rooms/" + f) and seen.get("look") == LOOK and EAL.does_asset_exist(F + "/" + f[:-4]):
        continue
    see = f.endswith("_glass.obj") or "door_" in f    # see-through faces cannot be Nanite
    pipe = unreal.InterchangeGenericAssetsPipeline()
    pipe.material_pipeline.set_editor_property("import_materials", False)
    pipe.mesh_pipeline.set_editor_property("build_nanite", not see)
    pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    par = unreal.ImportAssetParameters()
    for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
        par.set_editor_property(k, v)
    mgr.import_asset(F, unreal.InterchangeManager.create_source_data(SRC + "Rooms/" + f), par)
    s = unreal.load_asset(F + "/" + f[:-4])
    slots = list(s.static_materials)
    for q in slots:
        k = str(q.material_slot_name)
        k = "goods_old" if k.startswith("goods") and f.endswith("_mess.obj") else k
        x = next((unreal.load_asset(D + p + k) for p in ("/MC_", "/MI_") if EAL.does_asset_exist(D + p + k)), None)
        q.set_editor_property("material_interface", x) if x else unknown.add(k)
    s.set_editor_property("static_materials", slots)
    s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(s)
    seen[f] = md5(SRC + "Rooms/" + f)
    new += 1
seen["look"] = LOOK
json.dump(seen, open(REC, "w"))

# a lamp of the grid: bright by day, soft at dusk, dark when the power is gone
k = Kit(F, "BP_RoomLight", unreal.Actor)
root = k.part("Base", unreal.SceneComponent)
k.part("Panel", unreal.RectLightComponent, "Base", mobility=unreal.ComponentMobility.MOVABLE, relative_rotation=unreal.Rotator(roll=0, pitch=-90, yaw=0), intensity_units=unreal.LightUnits.LUMENS, intensity=0.0, attenuation_radius=750.0,
       use_temperature=True, temperature=4000.0, cast_shadows=True, barn_door_length=1.0, max_draw_distance=3800.0, max_distance_fade_range=900.0, specular_scale=.5)
k.vars(Day="Float", Dusk="Float")
k.begin()
k.event()
k.shared("night", "Night")
k.shared("power", "Power")
k.fn("level", KM + "Lerp", A=k.get("Day"), B=k.get("Dusk"), Alpha="night")
k.math("lit", "Multiply", "level", "power")
k.do("set", "LightComponent.SetIntensity", self=k.get("Panel"), NewIntensity="lit")
cdo = unreal.get_default_object(k.done())
t = cdo.get_editor_property("primary_actor_tick")
t.set_editor_property("tick_interval", 0.1)
cdo.set_editor_property("primary_actor_tick", t)
BT.compile_blueprint(k.bp)
EAL.save_loaded_asset(k.bp)

# a door that swings in when you come near and closes behind you
k = Kit(F, "BP_RoomDoor", unreal.Actor)
k.part("Base", unreal.SceneComponent)
k.part("Leaf", unreal.StaticMeshComponent, "Base", mobility=unreal.ComponentMobility.MOVABLE).set_collision_profile_name("NoCollision")
k.vars(Angle="Float")
k.begin()
k.event()
k.fn("who", GS + "GetPlayerPawn", PlayerIndex=0)
k.fn("gap", "Actor.GetDistanceTo", OtherActor="who")
k.fn("near", KM + "Less_DoubleDouble", A="gap", B=260.0)
k.fn("goal", KM + "SelectFloat", A=-98.0, B=0.0, bPickA="near")
k.fn("step", KM + "FInterpTo", Current=k.get("Angle"), Target="goal", DeltaTime=("tick", "DeltaSeconds"), InterpSpeed=4.5)
k.set("Angle", "step")
k.fn("turn", KM + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=k.get("Angle"))
k.do("swing", "SceneComponent.K2_SetRelativeRotation", self=k.get("Leaf"), NewRotation="turn")
k.done()
bad = {}
for n in ("goods", "goods_shiny", "goods_metal", "goods_glow", "deli_meat", "deli_green", "plastic", "pane", "room_pie", "room_hex", "room_vinyl", "room_ceiling", "room_panel", "room_pics", "room_tag", "steel"):
    e = [str(v) for v in MEL.get_material_compile_errors(unreal.load_asset(D + "/MC_" + n))] if hasattr(MEL, "get_material_compile_errors") else []
    if e:
        bad[n] = e[:2]
"room meshes %d | no material for %s | compile errors %s" % (new, unknown or "none", bad or "none reported")
