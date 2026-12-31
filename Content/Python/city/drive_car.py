"""BP_DriveCar: a parked car the player can drive. Stand next to it and press G to get in, G again to get out.

W and S drive and brake, A and D steer, Space is the handbrake, the mouse looks around the car. It rides on what is under its
axles, stops against walls and other cars, and its headlights come on at dusk. Needs sample_cars.py first.
Saved/drive_cars.json lists where they stand: [[x, y, yaw, paint, height], ...] in metres.
"""
import importlib
import json
import os
import unreal
from city import bpkit
importlib.reload(bpkit)
from city.bpkit import EAL, BT, KM, PC, KS, GS, Kit

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
P, NO = "/Game/City/Player", "03"
car = json.load(open(ROOT + "Saved/sample_car_facts.json"))[NO]
V, R = unreal.Vector, lambda p=0, y=0, r=0: unreal.Rotator(roll=r, pitch=p, yaw=y)
k = Kit(P, "BP_DriveCar", unreal.Pawn)
L, W, mid = car["length"] * 50, car["width"] * 50, car["mid"] * 100
box = k.part("Hull", unreal.BoxComponent, box_extent=V(L - 6, W - 6, 48), relative_location=V(0, 0, 0))
box.set_collision_profile_name("BlockAllDynamic")
box.set_collision_object_type(unreal.CollisionChannel.ECC_VEHICLE)             # what the other cars look out for (give_way.py)
# everything hangs 90 cm below the middle of the box, so the box clears kerbs
body = k.part("Body", unreal.StaticMeshComponent, "Hull", static_mesh=unreal.load_asset(car["body"]), relative_location=V(-mid, 0, -90))
body.set_collision_profile_name("NoCollision")
for i, w in enumerate(car["wheels"]):
    c = k.part("Wheel%d" % i, unreal.StaticMeshComponent, "Hull", static_mesh=unreal.load_asset(car["wheel"][i]), relative_location=V(w[1] * 100 - mid, w[0] * 100, w[2] * 100 - 90))
    c.set_collision_profile_name("NoCollision")
k.part("Arm", unreal.SpringArmComponent, "Hull", target_arm_length=620.0, relative_location=V(0, 0, 70), relative_rotation=R(-10), enable_camera_lag=True, camera_lag_speed=9.0, enable_camera_rotation_lag=True,
       camera_rotation_lag_speed=5.0, do_collision_test=True, use_pawn_control_rotation=False, inherit_roll=False, inherit_pitch=False)
k.part("Chase", unreal.CameraComponent, "Arm", field_of_view=80.0, use_pawn_control_rotation=False)
for n, y in (("LampL", -W * .68), ("LampR", W * .68)):
    k.part(n, unreal.SpotLightComponent, "Hull", relative_location=V(L + 4, y, -22), relative_rotation=R(-4), mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.LUMENS, intensity=2600.0,
           attenuation_radius=3500.0, inner_cone_angle=14.0, outer_cone_angle=36.0, use_temperature=True, temperature=4300.0, cast_shadows=False, visible=False)
k.part("Motor", unreal.AudioComponent, "Hull", sound=unreal.load_asset("/Game/City/Sound/engine"), attenuation_settings=unreal.load_asset("/Game/City/Sound/ATT_engine"), volume_multiplier=0.45, auto_activate=False)
k.ref("Walker", unreal.Pawn)
k.vars(Speed="Float", Steer="Float", Spin="Float", Look="Float", Paint="Float")
k.begin()
k.event("ReceiveBeginPlay", "start")
k.do("paint", "PrimitiveComponent.SetCustomPrimitiveDataFloat", self=k.get("Body"), DataIndex=0, Value=k.get("Paint"))
k.event()
k.node("pc", GS + "GetPlayerController")
k.node("dt", GS + "GetWorldDeltaSeconds")
for q in ("W", "S", "A", "D", "Up", "Down", "Left", "Right", "SpaceBar"):
    k.fn("k" + q, PC + "IsInputKeyDown", self="pc", Key="=" + q)
    k.fn("f" + q, KM + "Conv_BoolToDouble", InBool="k" + q)
k.fn("kG", PC + "WasInputKeyJustPressed", self="pc", Key="=G")
k.node("mine", "Pawn.IsPlayerControlled")
k.search("me", "Get a reference to self", "Self-Reference", "Self")
ME = ("me", [str(p.name) for p in BT.get_node_infos([k.made["me"]])[0].output_pins][0])
# G: get in when the walker stands beside the car, get out when driving. The choice is made once, before anything changes hands
k.node("pawn", GS + "GetPlayerPawn")
k.fn("far", "Actor.GetDistanceTo", OtherActor="pawn")
k.fn("near", KM + "Less_DoubleDouble", A="far", B=560.0)
k.fn("enter", KM + "BooleanAND", A="near", B="kG")
k.branch("driving", "mine")
k.branch("ifOut", "kG")
# out: the walker stands beside the driver's door again
k.fn("spot", "Actor.GetTransform")
k.fn("door", KM + "MakeVector", Y=-(W + 75), Z=30.0)
k.fn("stand", KM + "TransformLocation", T="spot", Location="door")
k.fn("facing", "Actor.K2_GetActorRotation")
k.do("bring", "Actor.K2_TeleportTo", self=k.get("Walker"), DestLocation="stand", DestRotation="facing")
k.do("hard", "Actor.SetActorEnableCollision", self=k.get("Walker"), bNewActorEnableCollision="=true")
k.do("show", "Actor.SetActorHiddenInGame", self=k.get("Walker"), bNewHidden="=false")
k.set("Speed", 0.0)
k.do("stop", "AudioComponent.Stop", self=k.get("Motor"))
for n in ("LampL", "LampR"):
    k.do("off" + n, "SceneComponent.SetVisibility", self=k.get(n), bNewVisibility="=false")
k.do("walkon", "Controller.Possess", self="pc", InPawn=k.get("Walker"))
k.last = ("driving", "else")
k.branch("ifIn", "enter")
k.set("Walker", "pawn")
k.do("hide", "Actor.SetActorHiddenInGame", self=k.get("Walker"), bNewHidden="=true")
k.do("soft", "Actor.SetActorEnableCollision", self=k.get("Walker"), bNewActorEnableCollision="=false")
k.set("Look", 0.0)
k.do("start_", "AudioComponent.Play", self=k.get("Motor"))
k.do("drive", "Controller.Possess", self="pc", InPawn=ME)
# driving
k.last = ("ifOut", "else")
k.math("go0", "Subtract", "fW", "fS")
k.math("go1", "Subtract", "fUp", "fDown")
k.math("go", "Add", "go0", "go1")
k.math("st0", "Subtract", "fD", "fA")
k.math("st1", "Subtract", "fRight", "fLeft")
k.math("st", "Add", "st0", "st1")
k.math("against", "Multiply", "go", k.get("Speed"))
k.fn("braking", KM + "Less_DoubleDouble", A="against", B=0.0)
k.fn("force", KM + "SelectFloat", A=1250.0, B=430.0, bPickA="braking")
k.math("push0", "Multiply", "go", "force")
k.math("drag0", "Multiply", "fSpaceBar", 2.6)
k.math("drag1", "Add", "drag0", 0.22)
k.math("drag", "Multiply", "drag1", k.get("Speed"))
k.math("push1", "Subtract", "push0", "drag")
k.math("push", "Multiply", "push1", "dt")
k.math("fast", "Add", "push", k.get("Speed"))
k.fn("speed", KM + "FClamp", Value="fast", Min=-520.0, Max=2300.0)
k.set("Speed", "speed")
k.fn("steer", KM + "FInterpTo", Current=k.get("Steer"), Target="st", DeltaTime="dt", InterpSpeed=4.5)
k.set("Steer", "steer")
k.math("step", "Multiply", k.get("Speed"), "dt")
k.math("spin0", "Multiply", "step", 57.2958 / (car["wheels"][0][3] * 100))
k.math("spin1", "Add", "spin0", k.get("Spin"))
k.fn("spin", KM + "Percent_FloatFloat", A="spin1", B=360.0)
k.set("Spin", "spin")
# a turn follows from the wheelbase and is gentler at speed, so it never spins like a toy
base = abs(car["wheels"][0][1] - car["wheels"][2][1]) * 100
k.fn("abs", KM + "Abs", A=k.get("Speed"))
k.math("calm0", "Divide", "abs", 760.0)
k.math("calm", "Add", "calm0", 1.0)
k.math("yaw0", "Multiply", "step", k.get("Steer"))
k.math("yaw1", "Multiply", "yaw0", 57.2958 * .58 / base)
k.math("yaw", "Divide", "yaw1", "calm")
k.fn("turned", KM + "MakeRotator", Yaw="yaw")
# Each step is tried, then looked at: if the car would stand in something it goes back to where it was. A swept move is not
# enough, because a turn can put a corner into a wall and a sweep that starts inside one goes on through it.
def inside(key, grow):
    k.fn(key + "a", "Actor.K2_GetActorLocation")
    k.fn(key + "u", KM + "MakeVector", Z=1.0)
    k.fn(key + "b", KM + "Add_VectorVector", A=key + "a", B=key + "u")
    k.fn(key + "r", "Actor.K2_GetActorRotation")
    k.fn(key + "h", KM + "MakeVector", X=L - 8 + grow, Y=W - 14 + grow, Z=34.0)
    k.do(key, KS + "BoxTraceSingle", Start=key + "a", End=key + "b", HalfSize=key + "h", Orientation=key + "r", bIgnoreSelf="=true")


inside("before", 0)                          # something drove into it: let it get away
k.do("turn", "Actor.K2_AddActorWorldRotation", DeltaRotation="turned")
k.fn("move", KM + "MakeVector", X="step")
k.do("roll", "Actor.K2_AddActorLocalOffset", DeltaLocation="move")
inside("after", 4)
k.fn("free", KM + "Not_PreBool", A="before")
k.fn("stuck", KM + "BooleanAND", A="after", B="free")
k.branch("bumped", "stuck")
k.math("less", "Multiply", "step", -1.0)
k.fn("unmove", KM + "MakeVector", X="less")
k.do("unroll", "Actor.K2_AddActorLocalOffset", DeltaLocation="unmove")
k.math("yawless", "Multiply", "yaw", -1.0)
k.fn("unturned", KM + "MakeRotator", Yaw="yawless")
k.do("unturn", "Actor.K2_AddActorWorldRotation", DeltaRotation="unturned")
k.math("back", "Multiply", k.get("Speed"), -0.18)
k.set("Speed", "back")
k.last = ("bumped", "else")
# height and pitch from the ground under both axles
for n, off in (("f", base / 2), ("b", -base / 2)):
    k.fn(n + "at", "Actor.GetTransform")
    k.fn(n + "hi", KM + "MakeVector", X=off, Z=40.0)
    k.fn(n + "lo", KM + "MakeVector", X=off, Z=-400.0)
    k.fn(n + "a", KM + "TransformLocation", T=n + "at", Location=n + "hi")
    k.fn(n + "z", KM + "TransformLocation", T=n + "at", Location=n + "lo")
    k.do(n + "ray", KS + "LineTraceSingle", Start=n + "a", End=n + "z", bIgnoreSelf="=true")
    k.fn(n + "hit", GS + "BreakHitResult", Hit=(n + "ray", "OutHit"))
    k.fn(n + "zz", KM + "BreakVector", InVec=(n + "hit", "ImpactPoint"))
k.fn("both", KM + "BooleanAND", A="fray", B="bray")
k.branch("onroad", "both")
k.math("sum", "Add", ("fzz", "Z"), ("bzz", "Z"))
k.math("half", "Multiply", "sum", 0.5)
k.math("want", "Add", "half", 90.0)
k.fn("now", "Actor.K2_GetActorLocation")
k.fn("nowb", KM + "BreakVector", InVec="now")
k.fn("z", KM + "FInterpTo", Current=("nowb", "Z"), Target="want", DeltaTime="dt", InterpSpeed=11.0)
k.fn("at", KM + "MakeVector", X=("nowb", "X"), Y=("nowb", "Y"), Z="z")
k.do("sit", "Actor.K2_SetActorLocation", NewLocation="at")
k.math("rise", "Subtract", ("fzz", "Z"), ("bzz", "Z"))
k.fn("tilt", KM + "DegAtan2", Y="rise", X=base)
k.fn("rotnow", "Actor.K2_GetActorRotation")
k.fn("rotb", KM + "BreakRotator", InRot="rotnow")
k.fn("pitch", KM + "FInterpTo", Current=("rotb", "Pitch"), Target="tilt", DeltaTime="dt", InterpSpeed=8.0)
k.fn("rot", KM + "MakeRotator", Pitch="pitch", Yaw=("rotb", "Yaw"))
k.do("lean", "Actor.K2_SetActorRotation", NewRotation="rot")
# the body leans in a turn and dips when braking, the wheels turn and steer
k.math("ln0", "Multiply", k.get("Steer"), k.get("Speed"))
k.math("ln", "Multiply", "ln0", -0.0016)
k.math("dip", "Multiply", "push0", 0.0011)
k.fn("body", KM + "MakeRotator", Roll="ln", Pitch="dip")
k.do("setbody", "SceneComponent.K2_SetRelativeRotation", self=k.get("Body"), NewRotation="body")
k.math("roll0", "Multiply", k.get("Spin"), -1.0)
k.math("aim", "Multiply", k.get("Steer"), 28.0)
for i in range(4):
    k.fn("w%d" % i, KM + "MakeRotator", Pitch="roll0", **({"Yaw": "aim"} if i < 2 else {}))
    k.do("setw%d" % i, "SceneComponent.K2_SetRelativeRotation", self=k.get("Wheel%d" % i), NewRotation="w%d" % i)
# the mouse swings the view round the car; it drifts back behind while driving
k.fn("mouse", PC + "GetInputMouseDelta", self="pc")
k.math("mx", "Multiply", ("mouse", "DeltaX"), 1.6)
k.math("look0", "Add", "mx", k.get("Look"))
k.math("home", "Divide", "abs", 900.0)
k.fn("look", KM + "FInterpTo", Current="look0", Target=0.0, DeltaTime="dt", InterpSpeed="home")
k.set("Look", "look")
k.fn("armr", KM + "MakeRotator", Pitch=-10.0, Yaw=k.get("Look"))
k.do("arm", "SceneComponent.K2_SetRelativeRotation", self=k.get("Arm"), NewRotation="armr")
k.math("rev0", "Divide", "abs", 900.0)
k.fn("rev1", KM + "Fraction", A="rev0")               # the tone climbs, then falls back at each gear
k.math("rev2", "Multiply", "rev0", 0.28)
k.math("rev3", "Add", "rev1", "rev2")
k.math("rev", "Add", "rev3", 0.75)
k.do("tone", "AudioComponent.SetPitchMultiplier", self=k.get("Motor"), NewPitchMultiplier="rev")
k.shared("night", "Night")
k.fn("dark", KM + "Greater_DoubleDouble", A="night", B=0.5)
for n in ("LampL", "LampR"):
    k.do("on" + n, "SceneComponent.SetVisibility", self=k.get(n), bNewVisibility="dark")
cls = k.done()
cdo = unreal.get_default_object(cls)
cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.DISABLED)
BT.compile_blueprint(k.bp)
EAL.save_loaded_asset(k.bp)
f, made = ROOT + "Saved/drive_cars.json", 0
if os.path.exists(f) and "EastVillage" in unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name():      # without the map only the Blueprint is built
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in actors.get_all_level_actors():
        if str(a.get_folder_path()) == "City/Drive":
            actors.destroy_actor(a)
    for x, y, yaw, paint, up in json.load(open(f)):
        a = actors.spawn_actor_from_class(cls, V(x * 100, y * 100, up * 100 + 90), R(0, yaw))
        a.set_actor_label("Drive car %d" % made)
        a.set_folder_path("City/Drive")
        a.set_editor_property("is_spatially_loaded", False)     # it must not vanish when it leaves its first block
        a.set_editor_property("Paint", float(paint))
        made += 1
"drive car built, %d placed | saved %s" % (made, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
