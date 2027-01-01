"""Build BP_StreetMover: carries a person, a dog or a vehicle round its route for ever.

Every tick: distance = (game time * Speed + Start) mod route length, and the Mover follows the
spline there. Route, body, clip and dog are saved variables, applied when play begins (values set
directly on the components of a placed actor are not kept). Nothing else is stored, so an actor that streams out and back in is where it should be.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Python", "city"))
import importlib
import avoid
importlib.reload(avoid)

EAL, BT = unreal.EditorAssetLibrary, unreal.BlueprintToolset
P = "/Game/City/BP_StreetMover"
old = EAL.does_asset_exist(P)
bp = unreal.load_asset(P) if old else BT.create("/Game/City", "BP_StreetMover", unreal.Actor)
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary


def add(cls, name, parent):
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):          # rebuilt in place: the map already holds thousands of these
        if str(BFL.get_variable_name(BFL.get_data(h))) == name:
            return h, BFL.get_object(BFL.get_data(h))
    par = unreal.AddNewSubobjectParams()
    par.set_editor_property("parent_handle", parent)
    par.set_editor_property("new_class", cls)
    par.set_editor_property("blueprint_context", bp)
    h, why = sds.add_new_subobject(par)
    sds.rename_subobject(h, unreal.Text(name))
    return h, BFL.get_object(BFL.get_data(h))


top = sds.k2_gather_subobject_data_for_blueprint(bp)[0]
rh, root = add(unreal.SceneComponent, "Base", top)
sh, spline = add(unreal.SplineComponent, "Route", rh)
spline.set_editor_property("visible", False)          # an unseen path still costs time to draw in test builds
mh, mover = add(unreal.SceneComponent, "Mover", rh)
for c in (root, spline, mover):
    c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
for name in ("Person", "Mate", "Dog"):
    h, c = add(unreal.SkeletalMeshComponent, name, mh)
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("enable_update_rate_optimizations", True)
    c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
    c.set_editor_property("ld_max_draw_distance", 9000.0)
h, c = add(unreal.StaticMeshComponent, "Extra", mh)
c.set_collision_profile_name("NoCollision")
c.set_editor_property("ld_max_draw_distance", 4000.0)
avoid.bodies(add, mh, ("Block", "Block2"))
for n, k in (("Person", (0, 0, 0)), ("Mate", (0, 0, 0)), ("Dog", (55, 45, 0))):
    c = next(BFL.get_object(BFL.get_data(h)) for h in sds.k2_gather_subobject_data_for_blueprint(bp) if str(BFL.get_variable_name(BFL.get_data(h))) == n)
    c.set_editor_property("relative_location", unreal.Vector(*k))
    c.set_editor_property("relative_rotation", unreal.Rotator(roll=0, pitch=0, yaw=-90))
VARS = {"Rank": "Float", "Speed": "Float", "Start": "Float", "Points": "Array of Vector Structure", "Body": "SkeletalMesh Object Reference", "Clip": "AnimSequence Object Reference", "ClipAt": "Float", "ClipRate": "Float",
        "DogBody": "SkeletalMesh Object Reference", "DogClip": "AnimSequence Object Reference", "DogRate": "Float", "ExtraMesh": "StaticMesh Object Reference", "ExtraPlace": "Transform",
        "Blend": "BlendSpace Object Reference", "MateBody": "SkeletalMesh Object Reference", "MateBlend": "BlendSpace Object Reference", "MateAt": "Float", "MateRate": "Float", "DogBlend": "BlendSpace Object Reference"}


def has(v):
    try:
        unreal.get_default_object(bp.generated_class()).get_editor_property(v)
        return True
    except Exception:
        return False


for v, k in VARS.items():
    if not has(v):
        BT.add_variable(bp, v, k)
    unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, v, True)
avoid.prepare(bp, has)
BT.compile_blueprint(bp)
g = BT.get_graph(bp, "EventGraph")
for q in BT.find_nodes(g, "") if old else []:
    BT.delete_node(q)
made = {}


OWNER = {"SetSplinePoints": "SplineComponent", "SetClosedLoop": "SplineComponent", "SetSkinnedAssetAndUpdate": "SkinnedMeshComponent", "OverrideAnimationData": "SkeletalMeshComponent",
         "SetStaticMesh": "StaticMeshComponent", "K2_SetRelativeLocation": "SceneComponent", "K2_SetRelativeTransform": "SceneComponent",
         "GetGameTimeInSeconds": "KismetSystemLibrary", "GetScalarParameterValue": "KismetMaterialLibrary", "SetActorHiddenInGame": "Actor", "GetPlayerCameraManager": "GameplayStatics", "GetCameraLocation": "PlayerCameraManager", "SetActorTickInterval": "Actor", "SetComponentTickEnabled": "ActorComponent", "SetComponentTickInterval": "ActorComponent", "IsValid": "KismetSystemLibrary", "GetSplineLength": "SplineComponent", "GetTransformAtDistanceAlongSpline": "SplineComponent", "K2_SetWorldTransform": "SceneComponent"}


def ref(q, want):
    return want[4:] if want.startswith("get self.") else want if want.startswith("set self.") or "." in want else OWNER.get(want, "KismetMathLibrary") + "." + want

def node(key, q, want, x, y):
    made[key] = BT.create_node(g, ref(q, want), unreal.IntPoint(x, y))


def pin(key, name, out):
    i = BT.get_node_infos([made[key]])[0]
    ps = i.output_pins if out else i.input_pins
    for p in ps:
        if str(p.name).lower().replace(" ", "") in (name.lower(), "b" + name.lower()):
            return p.pin_id
    raise RuntimeError("%s has pins %s" % (key, [str(p.name) for p in ps]))


def wire(a, an, b, bn):
    BT.connect_pins(pin(a, an, True), pin(b, bn, False))


made["tick"] = BT.add_event(bp, "ReceiveTick", unreal.IntPoint(0, 0))
node("time", "GetGameTimeInSeconds", "GetGameTimeInSeconds", 0, 200)
node("speed", "Speed", "get self.Speed", 0, 300)
node("start", "Start", "get self.Start", 0, 400)
node("mul", "Multiply_DoubleDouble", "Multiply_DoubleDouble", 250, 200)
node("add", "Add_DoubleDouble", "Add_DoubleDouble", 450, 250)
node("route", "Route", "get self.Route", 0, 520)
node("len", "GetSplineLength", "GetSplineLength", 250, 520)
node("mod", "Percent_FloatFloat", "Percent_FloatFloat", 650, 300)
node("at", "GetTransformAtDistanceAlongSpline", "GetTransformAtDistanceAlongSpline", 850, 300)
node("mover", "Mover", "get self.Mover", 850, 560)
node("set", "SetWorldTransform", "K2_SetWorldTransform", 1200, 0)
node("clock", "Subtract_DoubleDouble", "Subtract_DoubleDouble", 150, 100)        # whoever had to wait is behind the clock
node("lag", "Lag", "get self.Lag", 0, 120)
wire("time", "ReturnValue", "clock", "A")
wire("lag", "Lag", "clock", "B")
wire("clock", "ReturnValue", "mul", "A")
wire("speed", "Speed", "mul", "B")
wire("mul", "ReturnValue", "add", "A")
wire("start", "Start", "add", "B")
wire("route", "Route", "len", "self")
wire("add", "ReturnValue", "mod", "A")
wire("len", "ReturnValue", "mod", "B")
wire("route", "Route", "at", "self")
wire("mod", "ReturnValue", "at", "Distance")
BT.set_pin_value(pin("at", "CoordinateSpace", False), "World")
wire("mover", "Mover", "set", "self")
# beyond 110 m (people are drawn to 90 m): no animation, and a new position only about once a second
for i, (k, fn) in enumerate((("cam", "GetPlayerCameraManager"), ("eye", "GetCameraLocation"), ("loc", "BreakTransform"), ("far", "FMax"), ("isfar", "Greater_DoubleDouble"),
                             ("some", "RandomFloatInRange"), ("rest", "SelectFloat"), ("near", "Not_PreBool"), ("dog", "IsValid"), ("both", "BooleanAND"))):
    node(k, fn, fn, 1200 + 200 * i, 300)
node("slow", "SetActorTickInterval", "SetActorTickInterval", 1600, 0)
wire("cam", "ReturnValue", "eye", "self")
wire("far", "ReturnValue", "isfar", "A")
BT.set_pin_value(pin("isfar", "B", False), "11000.0")
BT.set_pin_value(pin("some", "Min", False), "0.6")
BT.set_pin_value(pin("some", "Max", False), "1.4")
# the farther away, the longer it sleeps: thousands of cars across the city woke up every second for nothing
node("depth", "MapRangeClamped", "MapRangeClamped", 1400, 900)
wire("far", "ReturnValue", "depth", "Value")
for q, v in (("InRangeA", "15000.0"), ("InRangeB", "30000.0"), ("OutRangeA", "1.0"), ("OutRangeB", "4.0")):
    BT.set_pin_value(pin("depth", q, False), v)
node("sleep", "Multiply_DoubleDouble", "Multiply_DoubleDouble", 1700, 900)
wire("some", "ReturnValue", "sleep", "A")
wire("depth", "ReturnValue", "sleep", "B")
wire("sleep", "ReturnValue", "rest", "A")
# farther away a new position every few frames is enough: nobody can see a 5 cm step at 80 m
node("ease", "MapRangeClamped", "MapRangeClamped", 1400, 700)
wire("far", "ReturnValue", "ease", "Value")
for q, v in (("InRangeA", "1500.0"), ("InRangeB", "7500.0"), ("OutRangeA", "0.0"), ("OutRangeB", "0.1")):
    BT.set_pin_value(pin("ease", q, False), v)
wire("ease", "ReturnValue", "rest", "B")
# there only while this one's rank is below the shared number: that is how the city fills up and empties
for i, (k, fn) in enumerate((("much", "GetScalarParameterValue"), ("shown", "Less_DoubleDouble"), ("gone", "Not_PreBool"), ("hide", "SetActorHiddenInGame"), ("away", "BooleanOR"))):
    node(k, fn, fn, 200 * i, -300)
node("rank", "Rank", "get self.Rank", 0, -450)
BT.set_pin_value(pin("much", "Collection", False), "/Game/City/Player/MPC_City.MPC_City")
BT.set_pin_value(pin("much", "ParameterName", False), "Crowd")
wire("rank", "Rank", "shown", "A")
wire("much", "ReturnValue", "shown", "B")
wire("shown", "ReturnValue", "gone", "A")
wire("gone", "ReturnValue", "hide", "NewHidden")
wire("tick", "then", "much", "execute")
wire("much", "then", "hide", "execute")
avoid.keep(lambda k, fn: node(k, k, fn, 0, 1100), wire, "hide")
wire("isfar", "ReturnValue", "away", "A")
wire("gone", "ReturnValue", "away", "B")
wire("away", "ReturnValue", "rest", "bPickA")
wire("rest", "ReturnValue", "slow", "TickInterval")
avoid.join(g, made, pin, wire, "mover", (("Person", "Blend", "ClipRate"), ("Mate", "MateBlend", "MateRate"), ("Dog", "DogBlend", "DogRate")), ("Block", "Block2"))
wire("away", "ReturnValue", "near", "A")
node("dogbody", "DogBody", "get self.DogBody", 2600, 500)
wire("dogbody", "DogBody", "dog", "Object")
wire("near", "ReturnValue", "both", "A")
wire("dog", "ReturnValue", "both", "B")
node("matebody", "MateBody", "get self.MateBody", 2600, 700)
node("mate", "IsValid", "IsValid", 2800, 700)
node("both2", "BooleanAND", "BooleanAND", 3000, 700)
wire("matebody", "MateBody", "mate", "Object")
wire("near", "ReturnValue", "both2", "A")
wire("mate", "ReturnValue", "both2", "B")
# these change slowly: three times a second is enough
node("calmwhen", "CalmAt", "get self.CalmAt", 1800, 200)
node("calmdue", "Greater_DoubleDouble", "Greater_DoubleDouble", 1900, 200)
wire("time", "ReturnValue", "calmdue", "A")
wire("calmwhen", "CalmAt", "calmdue", "B")
made["ifcalm"] = BT.create_node(g, "|IfThenElse", unreal.IntPoint(1950, 0))
wire("calmdue", "ReturnValue", "ifcalm", "Condition")
wire("slow", "then", "ifcalm", "execute")
node("calmnext", "Add_DoubleDouble", "Add_DoubleDouble", 1900, 300)
wire("time", "ReturnValue", "calmnext", "A")
BT.set_pin_value(pin("calmnext", "B", False), "0.3")
node("calmset", "CalmAt", "set self.CalmAt", 2000, 0)
wire("calmnext", "ReturnValue", "calmset", "CalmAt")
wire("ifcalm", "then", "calmset", "execute")
for i, (n, src, prev) in enumerate((("Person", "near", "calmset"), ("Dog", "both", "calm0"), ("Mate", "both2", "calm1"))):
    k = "calm%d" % i
    node(k, "SetComponentTickEnabled", "SetComponentTickEnabled", 2000 + 400 * i, 0)
    node(k + "c", n, "get self." + n, 2000 + 400 * i, 600)
    wire(k + "c", n, k, "self")
    wire(src, "ReturnValue", k, "bEnabled")
    wire(prev, "then", k, "execute")
# the pose of someone far away needs no more turns than their steps
for i, n in enumerate(("Person", "Mate")):
    k = "pace%d" % i
    node(k, "SetComponentTickInterval", "SetComponentTickInterval", 3200 + 300 * i, 0)
    node(k + "c", n, "get self." + n, 3200 + 300 * i, 600)
    wire(k + "c", n, k, "self")
    wire("ease", "ReturnValue", k, "TickInterval")
    wire("pace0" if i else "calm2", "then", k, "execute")
made["begin"] = BT.add_event(bp, "ReceiveBeginPlay", unreal.IntPoint(0, 800))
last, x, loose, go_in = "begin", 300, [], {}
# the second of two, or the dog, is twice Mid to the right
node("mid", "Mid", "get self.Mid", 0, 1500)
node("mid2", "Multiply_DoubleDouble", "Multiply_DoubleDouble", 200, 1500)
wire("mid", "Mid", "mid2", "A")
BT.set_pin_value(pin("mid2", "B", False), "2.0")
for k, z in (("matespot", "0.0"), ("blockspot", "88.0")):
    node(k, "MakeVector", "MakeVector", 400, 1500)
    wire("mid2", "ReturnValue", k, "Y")
    BT.set_pin_value(pin(k, "Z", False), z)
# function, component, {input pin: variable or literal}. "Clip!Blend": the clip, but only without a blend. A body takes its animation once:
# most of those who got the clip first and the blend after it kept the clip and walked on the spot when they stood
for i, (fn, comp, pins) in enumerate((
        ("SetSplinePoints", "Route", {"Points": "Points", "CoordinateSpace": "=World"}),
        ("SetClosedLoop", "Route", {"InClosedLoop": "=true"}),
        ("SetSkinnedAssetAndUpdate", "Person", {"NewMesh": "Body"}),
        ("OverrideAnimationData", "Person", {"InAnimToPlay": "Clip!Blend", "IsLooping": "=true", "IsPlaying": "=true", "Position": "ClipAt", "PlayRate": "ClipRate"}),
        ("OverrideAnimationData", "Person", {"InAnimToPlay": "?Blend", "IsLooping": "=true", "IsPlaying": "=true", "Position": "ClipAt", "PlayRate": "ClipRate"}),
        ("SetSkinnedAssetAndUpdate", "Mate", {"NewMesh": "MateBody"}),
        ("K2_SetRelativeLocation", "Mate", {"NewLocation": "@matespot"}),
        ("K2_SetRelativeLocation", "Block2", {"NewLocation": "@blockspot"}),
        ("OverrideAnimationData", "Mate", {"InAnimToPlay": "?MateBlend", "IsLooping": "=true", "IsPlaying": "=true", "Position": "MateAt", "PlayRate": "MateRate"}),
        ("SetSkinnedAssetAndUpdate", "Dog", {"NewMesh": "DogBody"}),
        ("OverrideAnimationData", "Dog", {"InAnimToPlay": "DogClip!DogBlend", "IsLooping": "=true", "IsPlaying": "=true", "Position": "ClipAt", "PlayRate": "DogRate"}),
        ("OverrideAnimationData", "Dog", {"InAnimToPlay": "?DogBlend", "IsLooping": "=true", "IsPlaying": "=true", "Position": "ClipAt", "PlayRate": "DogRate"}),
        ("SetStaticMesh", "Extra", {"NewMesh": "ExtraMesh"}),
        ("K2_SetRelativeTransform", "Extra", {"NewTransform": "ExtraPlace"}))):
    k = "b%d" % i
    node(k, fn, fn, x, 800)
    node(k + "c", comp, "get self." + comp, x - 200, 1000)
    wire(k + "c", comp, k, "self")
    for j, (pn, val) in enumerate(pins.items()):
        if val.startswith("="):
            BT.set_pin_value(pin(k, pn, False), val[1:])
        elif val.startswith("@"):
            wire(val[1:], "ReturnValue", k, pn)
        else:
            ask = val.startswith("?")                # only if there is one
            val, _, unless = val.strip("?").partition("!")
            node(k + pn, val, "get self." + val, x - 200, 1080 + 80 * j)
            wire(k + pn, val, k, pn)
            if ask or unless:
                node(k + "ok", "IsValid", "IsValid", x - 200, 1400)
                if unless:
                    node(k + "un", unless, "get self." + unless, x - 200, 1480)
                    wire(k + "un", unless, k + "ok", "Object")
                    go_in[k] = ("else", "then")
                else:
                    wire(k + pn, val, k + "ok", "Object")
                made[k + "if"] = BT.create_node(g, "|IfThenElse", unreal.IntPoint(x - 100, 800))
                wire(k + "ok", "ReturnValue", k + "if", "Condition")
    for p in loose + ([last] if last else []):
        wire(p, "then" if p == last else go_in.get(p[:-2], ("then", "else"))[1], k + "if" if k + "if" in made else k, "execute")
    loose = []
    if k + "if" in made:
        wire(k + "if", go_in.get(k, ("then", "else"))[0], k, "execute")
        loose = [k + "if"]
    last, x = k, x + 420
avoid.wake(lambda k, fn: node(k, k, fn, x, 800), wire, lambda k, q, v: BT.set_pin_value(pin(k, q, False), v), [(last, "then")] + [(q, go_in.get(q[:-2], ("then", "else"))[1]) for q in loose])
msgs = [str(q) for q in BT.compile_blueprint(bp)]
if msgs:
    raise RuntimeError("mover blueprint: %s" % msgs)
EAL.save_loaded_asset(bp)
"built %s, compiler said: %s, components %s" % (P, list(msgs) or "clean", [str(BFL.get_variable_name(BFL.get_data(h))) for h in sds.k2_gather_subobject_data_for_blueprint(bp)])