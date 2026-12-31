"""Import the made sounds (Tools/city/make_sounds.py) and build BP_CitySound, BP_Heli and BP_CityHUD.

BP_CitySound: the wash of traffic while there is traffic, sirens while someone still comes, wind when nobody does.
BP_Heli: a police helicopter with a searchlight that circles the neighbourhood from the announcement to the first fires.
BP_CityHUD: the name of the stage for a moment after a test key, and the keys in the first seconds.
Run before collapse_blueprint.py and drive_car.py, which use the fire and engine loops.
"""
import importlib
import unreal
from city import bpkit
importlib.reload(bpkit)
from city.bpkit import BT, KM, KS, GS, Kit, EAL

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
P, S = "/Game/City/Collapse", "/Game/City/Sound"
tools = unreal.AssetToolsHelpers.get_asset_tools()
for n in ("street", "siren", "heli", "fire", "wind", "engine", "horn"):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=ROOT + "SourceAssets/Sounds/%s.wav" % n, destination_path=S, automated=True, replace_existing=True, save=True).items():
        t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    w = unreal.load_asset(S + "/" + n)
    w.set_editor_property("looping", n != "horn")
    EAL.save_loaded_asset(w)
for n, near, far in (("ATT_fire", 150.0, 2200.0), ("ATT_heli", 4000.0, 60000.0), ("ATT_engine", 300.0, 3500.0)):
    a = unreal.load_asset(S + "/" + n) if EAL.does_asset_exist(S + "/" + n) else tools.create_asset(n, S, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    q = a.get_editor_property("attenuation")
    q.set_editor_property("attenuation_shape_extents", unreal.Vector(near, 0, 0))
    q.set_editor_property("falloff_distance", far)
    q.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
    a.set_editor_property("attenuation", q)
    EAL.save_loaded_asset(a)


def ramp(k, key, src, *pts):
    """A value that follows straight lines through (x, y) points."""
    prev = None
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
        q = k.fn("%s_m%d" % (key, i), KM + "MapRangeClamped", Value=src, InRangeA=float(x0), InRangeB=float(x1), OutRangeA=0.0, OutRangeB=float(y1 - y0))
        prev = k.math("%s_s%d" % (key, i), "Add", q, float(y0) if prev is None else prev)
    return prev


k = Kit(P, "BP_CitySound", unreal.Actor)
k.part("Base", unreal.SceneComponent)
for n in ("street", "siren", "wind"):
    k.part(n.capitalize(), unreal.AudioComponent, "Base", sound=unreal.load_asset(S + "/" + n), allow_spatialization=False, auto_activate=True, volume_multiplier=0.01)
k.begin()
k.event()
k.shared("fall", "Collapse")
k.shared("cars", "Traffic")
for n, src, pts in (("Street", "cars", ((0, .06), (1, .55))), ("Siren", "fall", ((.06, .001), (.16, .20), (.5, .16), (.75, .22), (.95, .001))), ("Wind", "fall", ((.5, .001), (.75, .25), (1, .5)))):
    v = ramp(k, "v" + n, src, *pts)
    k.do("loud" + n, "AudioComponent.SetVolumeMultiplier", self=k.get(n), NewVolumeMultiplier=v)
cls = k.done()
cdo = unreal.get_default_object(cls)
t = cdo.get_editor_property("primary_actor_tick")
t.set_editor_property("tick_interval", .25)
cdo.set_editor_property("primary_actor_tick", t)
BT.compile_blueprint(k.bp)
EAL.save_loaded_asset(k.bp)

k = Kit(P, "BP_Heli", unreal.Actor)
k.part("Base", unreal.SceneComponent, mobility=unreal.ComponentMobility.MOVABLE)
for n, m, z in (("Hull", "SM_Fall_heli", 0), ("Rotor", "SM_Fall_rotor", 280)):
    c = k.part(n, unreal.StaticMeshComponent, "Base", static_mesh=unreal.load_asset(P + "/" + m), relative_location=unreal.Vector(0, 0, z), mobility=unreal.ComponentMobility.MOVABLE)
    c.set_collision_profile_name("NoCollision")
k.part("Search", unreal.SpotLightComponent, "Base", relative_location=unreal.Vector(220, 0, 20), relative_rotation=unreal.Rotator(roll=0, pitch=-62, yaw=55), mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.CANDELAS, intensity=900000.0,
       attenuation_radius=22000.0, inner_cone_angle=2.6, outer_cone_angle=3.8, cast_shadows=False, use_temperature=True, temperature=6300.0)
k.part("Blink", unreal.PointLightComponent, "Base", relative_location=unreal.Vector(-300, 0, 60), mobility=unreal.ComponentMobility.MOVABLE, light_color=unreal.Color(r=255, g=20, b=12, a=255), intensity=60000.0, attenuation_radius=1500.0, cast_shadows=False)
k.part("Noise", unreal.AudioComponent, "Base", sound=unreal.load_asset(S + "/heli"), attenuation_settings=unreal.load_asset(S + "/ATT_heli"), volume_multiplier=0.8, auto_activate=True)
k.begin()
k.event()
k.shared("fall", "Collapse")
k.fn("since", KM + "InRange_FloatFloat", Value="fall", Min=.08, Max=.74)
k.fn("gone", KM + "Not_PreBool", A="since")
k.do("hide", "Actor.SetActorHiddenInGame", bNewHidden="gone")
k.do("quiet", "AudioComponent.SetPaused", self=k.get("Noise"), bPause="gone")
k.fn("t", KS + "GetGameTimeInSeconds")
k.math("deg", "Multiply", "t", 7.5)                  # one round in 48 s
k.fn("c", KM + "DegCos", A="deg")
k.fn("s", KM + "DegSin", A="deg")
k.math("x", "Multiply", "c", 17000.0)
k.math("y", "Multiply", "s", 13500.0)
k.math("bob", "Multiply", "s", 900.0)
k.math("z", "Add", "bob", 9500.0)
k.fn("at", KM + "MakeVector", X="x", Y="y", Z="z")
k.math("yaw", "Add", "deg", 90.0)
k.fn("rot", KM + "MakeRotator", Roll=14.0, Pitch=-5.0, Yaw="yaw")
k.do("fly", "Actor.K2_SetActorLocationAndRotation", NewLocation="at", NewRotation="rot")
k.math("spin0", "Multiply", "t", 2150.0)
k.fn("spin1", KM + "Percent_FloatFloat", A="spin0", B=360.0)
k.fn("spin", KM + "MakeRotator", Yaw="spin1")
k.do("turn", "SceneComponent.K2_SetRelativeRotation", self=k.get("Rotor"), NewRotation="spin")
k.fn("sec", KM + "Percent_FloatFloat", A="t", B=1.1)
k.fn("on", KM + "Less_DoubleDouble", A="sec", B=.12)
k.do("blink", "SceneComponent.SetVisibility", self=k.get("Blink"), bNewVisibility="on")
unreal.get_default_object(k.done()).set_editor_property("hidden", True)          # not there until its first look at the clock
BT.compile_blueprint(k.bp)
EAL.save_loaded_asset(k.bp)

k = Kit("/Game/City/Player", "BP_CityHUD", unreal.HUD)
k.vars(Still="Array of SkeletalMeshActor Object Reference", At="Integer", Counting="Boolean", Near="Array of PrimitiveComponent Object Reference", NearAt="Integer", Tested="Float", Touched="Float")
k.begin()
k.event("ReceiveDrawHUD", "draw")
k.shared("fall", "Collapse")
k.shared("jump", "Jump")
k.math("five", "Multiply", "fall", 5.0)
k.math("near", "Add", "five", .5)
k.fn("i", KM + "FFloor", A="near")
names = ("1  A normal day", "2  The announcement", "3  Shortages", "4  Blackout", "5  Looting and fire", "6  The gangs hold the blocks")
prev = None
for i, n in enumerate(names):
    k.fn("is%d" % i, KM + "EqualEqual_IntInt", A="i", B=i)
    prev = k.fn("name%d" % i, KM + "SelectString", A="=" + n, B=prev if prev else "=", bPickA="is%d" % i)
k.branch("showcount", k.get("Counting"))
k.fn("c0", "KismetStringLibrary.Conv_DoubleToString", InDouble=k.get("Touched"))
k.fn("c1", "KismetStringLibrary.Conv_DoubleToString", InDouble=k.get("Tested"))
k.fn("c2", "KismetStringLibrary.Concat_StrStr", A="c0", B="= touching of ")
k.fn("c3", "KismetStringLibrary.Concat_StrStr", A="c2", B="c1")
k.do("drawcount", "HUD.DrawText", Text="c3", TextColor="=(R=1,G=1,B=0,A=1)", ScreenX=60.0, ScreenY=20.0, Scale=2.0)
k.fn("busy", KM + "Greater_DoubleDouble", A="jump", B=.5)
k.branch("ifbusy", "busy")
BT.connect_pins(k.pin("showcount", "else", True), k.pin("ifbusy", "execute", False))
for s, o, c in (("dark", 3, "=(R=0,G=0,B=0,A=0.85)"), ("", 0, "=(R=1,G=0.93,B=0.78,A=1)")):      # a dark copy behind makes it readable on the sky
    k.do("say" + s, "HUD.DrawText", Text=prev, TextColor=c, ScreenX=60.0 + o, ScreenY=70.0 + o, Scale=3.4)
k.last = ("ifbusy", "else")
k.fn("t", KS + "GetGameTimeInSeconds")
k.fn("early", KM + "InRange_FloatFloat", Value="t", Min=1.0, Max=45.0)
k.branch("ifearly", "early")
for i, q in enumerate(("WASD walk    Shift jog    Space jump    F fly    T day or dusk", "L torch    G next to a car: drive it, G again: get out", "C next stage of the collapse    1 to 6 pick a stage    V let the city fall slowly by itself")):
    for s, o, c in (("dark", 2, "=(R=0,G=0,B=0,A=0.85)"), ("", 0, "=(R=1,G=1,B=1,A=1)")):
        k.do("help%s%d" % (s, i), "HUD.DrawText", Text="=" + q, TextColor=c, ScreenX=60.0 + o, ScreenY=150.0 + 44 * i + o, Scale=1.9)
# Start the game with -count to see how often people touch: every body within 40 m is asked in turn whether another one's middle is closer than 40 cm.
AR = "KismetArrayLibrary."
k.event("ReceiveBeginPlay", "begin")
k.do("line", KS + "GetCommandLine")
k.fn("asked", KS + "ParseParam", InString="line", InParam="=count")
k.set("Counting", "asked")
k.event("ReceiveTick", "tick")
k.branch("ifcount", k.get("Counting"))
k.fn("ncam", GS + "GetPlayerCameraManager")
k.fn("neye", "PlayerCameraManager.GetCameraLocation", self="ncam")
k.fn("nlen", AR + "Array_Length", TargetArray=k.get("Near"))
k.fn("nover", KM + "GreaterEqual_IntInt", A=k.get("NearAt"), B="nlen")
k.branch("ifnew", "nover")
k.fn("npawn", "|MakeArray")
k.do("ngather", KS + "SphereOverlapComponents", SpherePos="neye", SphereRadius=4000.0, ObjectTypes=("npawn", "Array"), ComponentClassFilter="=/Script/Engine.CapsuleComponent")
k.let("npawn", **{"[0]": "ObjectTypeQuery3"})
k.set("Near", ("ngather", "OutComponents"))
k.set("NearAt", 0)
newend = k.last
k.last = ("ifnew", "else")
k.fn("nwho", AR + "Array_Get", TargetArray=k.get("Near"), Index=k.get("NearAt"))
k.fn("nnext", KM + "Add_IntInt", A=k.get("NearAt"), B=1)
k.set("NearAt", "nnext")
k.fn("nlive", KS + "IsValid", Object=("nwho", "Item"))
k.branch("ifnlive", "nlive")
k.fn("nwhere", "SceneComponent.K2_GetComponentLocation", self=("nwho", "Item"))
k.fn("nowner", "ActorComponent.GetOwner", self=("nwho", "Item"))
k.fn("nskip", "|MakeArray", **{"[0]": "nowner"})
k.fn("npawn2", "|MakeArray")
k.do("ntouch", KS + "SphereOverlapComponents", SpherePos="nwhere", SphereRadius=17.0, ObjectTypes=("npawn2", "Array"), ActorsToIgnore=("nskip", "Array"))
k.let("npawn2", **{"[0]": "ObjectTypeQuery3"})
k.fn("none", KM + "SelectFloat", A=1.0, B=0.0, bPickA="ntouch")
k.math("nt", "Add", k.get("Touched"), "none")
k.set("Touched", "nt")
k.math("ns", "Add", k.get("Tested"), 1.0)
k.set("Tested", "ns")
counted = [newend, k.last, ("ifnlive", "else"), ("ifcount", "else")]
# People who sit or stand have no logic of their own. Eight of them a frame get a pace by distance: every frame up close, seven times a second far away, almost never beyond sight.
ROUND = 8
k.fn("many", AR + "Array_Length", TargetArray=k.get("Still"))
k.fn("over", KM + "GreaterEqual_IntInt", A=k.get("At"), B="many")
k.last = counted[0]
k.branch("again", "over")
for q in counted[1:]:
    BT.connect_pins(k.pin(q[0], q[1], True), k.pin("again", "execute", False))
k.do("all", "GameplayStatics.GetAllActorsOfClass", ActorClass="=/Script/Engine.SkeletalMeshActor")
k.set("Still", ("all", "OutActors"))
k.set("At", 0)
start = k.last
k.fn("cam", GS + "GetPlayerCameraManager")
k.fn("eye", "PlayerCameraManager.GetCameraLocation", self="cam")
for i in range(ROUND):
    k.fn("n%d" % i, KM + "Add_IntInt", A=k.get("At"), B=i)
    k.fn("in%d" % i, KM + "Less_IntInt", A="n%d" % i, B="many")
    if i:
        k.branch("have%d" % i, "in%d" % i)
        unreal.BlueprintToolset.connect_pins(k.pin("ok%d" % (i - 1), "else", True), k.pin("have%d" % i, "execute", False))
    else:
        k.last = start
        k.branch("have0", "in0")
        unreal.BlueprintToolset.connect_pins(k.pin("again", "else", True), k.pin("have0", "execute", False))
    k.fn("who%d" % i, AR + "Array_Get", TargetArray=k.get("Still"), Index="n%d" % i)
    k.fn("live%d" % i, KS + "IsValid", Object=("who%d" % i, "Item"))
    k.branch("ok%d" % i, "live%d" % i)
    k.fn("pos%d" % i, "Actor.K2_GetActorLocation", self=("who%d" % i, "Item"))
    k.fn("far%d" % i, KM + "Vector_Distance", V1="eye", V2="pos%d" % i)
    k.fn("ease%d" % i, KM + "MapRangeClamped", Value="far%d" % i, InRangeA=1200.0, InRangeB=9000.0, OutRangeA=0.0, OutRangeB=.15)
    k.fn("lost%d" % i, KM + "Greater_DoubleDouble", A="far%d" % i, B=9500.0)
    k.fn("pace%d" % i, KM + "SelectFloat", A=.5, B="ease%d" % i, bPickA="lost%d" % i)
    k.fn("body%d" % i, "Actor.GetComponentByClass", self=("who%d" % i, "Item"), ComponentClass="=/Script/Engine.SkeletalMeshComponent")
    k.do("calm%d" % i, "ActorComponent.SetComponentTickInterval", self="body%d" % i, TickInterval="pace%d" % i)
k.fn("step", KM + "Add_IntInt", A=k.get("At"), B=ROUND)
k.set("At", "step")
end = k.last[0]
for a in ["ok%d" % (ROUND - 1)] + ["have%d" % i for i in range(ROUND)]:
    unreal.BlueprintToolset.connect_pins(k.pin(a, "else", True), k.pin(end, "execute", False))
k.done()
"sounds, helicopter and stage names built | saved %s" % unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
