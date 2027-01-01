"""Build BP_TrafficCar, BP_Cyclist and BP_Crosser: they move along Points, looking up how far they are at each half second in Dist.

The tables come from Tools/city/traffic.py and plan_people.py. Far from the camera both only
think about once a second, each at its own moment. Cars have four wheels that turn with the road; a crosser swaps
between a walking body and a waiting body.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Python", "city"))
import give_way
import importlib
import avoid
importlib.reload(avoid)

EAL, BT = unreal.EditorAssetLibrary, unreal.BlueprintToolset
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
bp = g = None
made = {}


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


OWNER = {"SetSplinePoints": "SplineComponent", "SetClosedLoop": "SplineComponent", "SetSkinnedAssetAndUpdate": "SkinnedMeshComponent", "OverrideAnimationData": "SkeletalMeshComponent",
         "SetStaticMesh": "StaticMeshComponent", "SetPosition": "SkeletalMeshComponent", "K2_SetRelativeTransform": "SceneComponent",
         "GetGameTimeInSeconds": "KismetSystemLibrary", "GetScalarParameterValue": "KismetMaterialLibrary", "SetActorHiddenInGame": "Actor", "SetCustomPrimitiveDataFloat": "PrimitiveComponent", "GetPlayerCameraManager": "GameplayStatics", "GetCameraLocation": "PlayerCameraManager", "SetActorTickInterval": "Actor", "SetComponentTickEnabled": "ActorComponent", "SetComponentTickInterval": "ActorComponent", "K2_SetRelativeRotation": "SceneComponent", "Array_Get": "KismetArrayLibrary", "SetVisibility": "SceneComponent", "GetSplineLength": "SplineComponent", "GetTransformAtDistanceAlongSpline": "SplineComponent", "K2_SetWorldTransform": "SceneComponent"}


def ref(q, want):
    if want.startswith(("Actor.", "KismetSystemLibrary.", "KismetMathLibrary.", "set self.")):
        return want
    return want[4:] if want.startswith("get self.") else OWNER.get(want, "KismetMathLibrary") + "." + want

def node(key, q, want, x, y):
    made[key] = BT.create_node(g, ref(q, want), unreal.IntPoint(x, y))


def pin(key, name, out):
    i = BT.get_node_infos([made[key]])[0]
    ps = i.output_pins if out else i.input_pins
    for p in ps:
        if str(p.name).lower().replace(" ", "") in (name.lower(), "b" + name.lower()):
            return p.pin_id
    raise RuntimeError("%s has pins %s" % (key, [str(p.name) for p in ps]))


wires = []


def wire(a, an, b, bn):
    BT.connect_pins(pin(a, an, True), pin(b, bn, False))
    wires.append((b, bn))


def lost():
    out = []
    for b, bn in wires:
        if bn != "execute":
            for p in BT.get_node_infos([made[b]])[0].input_pins:
                if str(p.name).lower().replace(" ", "") in (bn.lower(), "b" + bn.lower()) and not len(p.connected_pins):
                    out.append(b + "." + bn)
    return out


def var(key, name, x, y):
    node(key, name, "get self." + name, x, y)


def build(name, car, bike=False):
    global bp, g
    P = "/Game/City/" + name
    old = EAL.does_asset_exist(P)
    made.clear()
    wires.clear()
    bp = unreal.load_asset(P) if old else BT.create("/Game/City", name, unreal.Actor)
    top = sds.k2_gather_subobject_data_for_blueprint(bp)[0]
    rh, root = add(unreal.SceneComponent, "Base", top)
    sh, spline = add(unreal.SplineComponent, "Route", rh)
    spline.set_editor_property("visible", False)          # an unseen path still costs time to draw in test builds
    mh, mover = add(unreal.SceneComponent, "Mover", rh)
    move = [root, spline, mover]
    if car:
        ch, c = add(unreal.StaticMeshComponent, "Car", mh)
        c.set_collision_profile_name("BlockAllDynamic")
        c.set_editor_property("ld_max_draw_distance", 9000.0 if bike else 22000.0)
        move.append(c)
        for i in range(4):
            h, c = add(unreal.StaticMeshComponent, "Wheel%d" % i, ch)
            c.set_collision_profile_name("NoCollision")
            c.set_editor_property("ld_max_draw_distance", 9000.0 if bike else 22000.0)
            move.append(c)
    if bike or not car:
        for n in ("Rider",) if bike else ("Walker", "Waiter"):
            h, c = add(unreal.SkeletalMeshComponent, n, mh)
            c.set_collision_profile_name("NoCollision")
            c.set_editor_property("enable_update_rate_optimizations", True)
            c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
            c.set_editor_property("ld_max_draw_distance", 9000.0)
            c.set_editor_property("relative_rotation", unreal.Rotator(roll=0, pitch=0, yaw=-90))
    if not car:
        avoid.bodies(add, mh)
    for c in move:
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    V = {"Rank": "Float", "Points": "Array of Vector Structure", "Dist": "Array of Float", "Period": "Float", "Offset": "Float", "Moving": "Float"}
    V.update({"Mesh": "StaticMesh Object Reference", "Place": "Transform", "Spin": "Float", "SpinPitch": "Float", "Paint": "Float"} if car else
             {"Body": "SkeletalMesh Object Reference", "Clip": "AnimSequence Object Reference", "IdleClip": "AnimSequence Object Reference", "Blend": "BlendSpace Object Reference", "ClipAt": "Float", "ClipRate": "Float"})
    if bike:                                         # Turns: turns of the crank per centimetre
        V.update({"Body": "SkeletalMesh Object Reference", "Clip": "AnimSequence Object Reference", "Turns": "Float"})
    if car:
        for i in range(4):
            V["WheelMesh%d" % i], V["WheelAt%d" % i] = "StaticMesh Object Reference", "Transform"

    def has(v):
        try:
            unreal.get_default_object(bp.generated_class()).get_editor_property(v)
            return True
        except Exception:
            return False
    for v, k in V.items():
        if not has(v):
            BT.add_variable(bp, v, k)
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, v, True)
    if not car:
        avoid.prepare(bp, has)
    else:
        give_way.prepare(bp, has)
    BT.compile_blueprint(bp)
    g = BT.get_graph(bp, "EventGraph")
    for q in BT.find_nodes(g, "") if old else []:
        BT.delete_node(q)
    made["tick"] = BT.add_event(bp, "ReceiveTick", unreal.IntPoint(0, 0))
    M = [("time", "GetGameTimeInSeconds"), ("add", "Add_DoubleDouble"), ("mod", "Percent_FloatFloat"), ("half", "Multiply_DoubleDouble"), ("floor", "FFloor"), ("frac", "Fraction"),
         ("next", "Add_IntInt"), ("g0", "Array_Get"), ("g1", "Array_Get"), ("lerp", "Lerp"), ("at", "GetTransformAtDistanceAlongSpline"), ("set", "K2_SetWorldTransform"),
         ("cam", "GetPlayerCameraManager"), ("eye", "GetCameraLocation"), ("loc", "BreakTransform"), ("far", "FMax"), ("isfar", "Greater_DoubleDouble"), ("rest", "SelectFloat"), ("slow", "SetActorTickInterval")]
    for i, (k, fn) in enumerate(M):
        node(k, fn, fn, 200 * i, 250 if k not in ("set", "slow") else 0)
    for i, v in enumerate(("Offset", "Period", "Dist", "Route", "Mover")):
        var("v" + v, v, 200 * i, 600)
    wire("time", "ReturnValue", "add", "A")
    wire("vOffset", "Offset", "add", "B")
    if True:                                         # whoever had to wait is behind the clock
        node("behind", "Subtract_DoubleDouble", "Subtract_DoubleDouble", 500, 450)
        var("vLag", "Lag", 300, 750)
        wire("add", "ReturnValue", "behind", "A")
        wire("vLag", "Lag", "behind", "B")
        wire("behind", "ReturnValue", "mod", "A")
    wire("vPeriod", "Period", "mod", "B")
    wire("mod", "ReturnValue", "half", "A")
    BT.set_pin_value(pin("half", "B", False), "2.0")          # two samples a second
    wire("half", "ReturnValue", "floor", "A")
    wire("half", "ReturnValue", "frac", "A")
    wire("floor", "ReturnValue", "next", "A")
    BT.set_pin_value(pin("next", "B", False), "1")
    for k, i in (("g0", "floor"), ("g1", "next")):
        wire("vDist", "Dist", k, "TargetArray")
        wire(i, "ReturnValue", k, "Index")
    wire("g0", "Item", "lerp", "A")
    wire("g1", "Item", "lerp", "B")
    wire("frac", "ReturnValue", "lerp", "Alpha")
    wire("vRoute", "Route", "at", "self")
    node("keepwent", "set self.Went", "set self.Went", 2000, 900)      # stored: five wheels and the place on the road all ask for it
    wire("lerp", "ReturnValue", "keepwent", "Went")
    var("went", "Went", 2100, 900)
    wire("went", "Went", "at", "Distance")
    BT.set_pin_value(pin("at", "CoordinateSpace", False), "World")
    wire("vMover", "Mover", "set", "self")
    wire("cam", "ReturnValue", "eye", "self")
    avoid.keep(lambda k, fn: node(k, fn, fn, 2200, 1100), wire, "keepwent")
    if car:
        wire("spot", "Spot", "set", "NewTransform")
        wire("keepfar", "then", "set", "execute")
    wire("far", "ReturnValue", "isfar", "A")
    BT.set_pin_value(pin("isfar", "B", False), "25000.0" if car and not bike else "11000.0")
    node("some", "RandomFloatInRange", "RandomFloatInRange", 3300, 450)        # so they never all wake in the same frame
    BT.set_pin_value(pin("some", "Min", False), "0.6")
    BT.set_pin_value(pin("some", "Max", False), "1.4")
    # the farther away, the longer it sleeps: thousands of cars across the city woke up every second for nothing
    node("depth", "MapRangeClamped", "MapRangeClamped", 1400, 900)
    wire("far", "ReturnValue", "depth", "Value")
    for q, v in ((("InRangeA", "30000.0"), ("InRangeB", "70000.0"), ("OutRangeA", "1.0"), ("OutRangeB", "8.0")) if car and not bike else (("InRangeA", "15000.0"), ("InRangeB", "30000.0"), ("OutRangeA", "1.0"), ("OutRangeB", "4.0"))):
        BT.set_pin_value(pin("depth", q, False), v)
    node("sleep", "Multiply_DoubleDouble", "Multiply_DoubleDouble", 1700, 900)
    wire("some", "ReturnValue", "sleep", "A")
    wire("depth", "ReturnValue", "sleep", "B")
    wire("sleep", "ReturnValue", "rest", "A")
    # farther away a new position every few frames is enough: nobody can see a 5 cm step at 80 m
    node("ease", "MapRangeClamped", "MapRangeClamped", 1400, 700)
    wire("far", "ReturnValue", "ease", "Value")
    for q, v in ((("InRangeA", "3000.0"), ("InRangeB", "22000.0"), ("OutRangeA", "0.0"), ("OutRangeB", "0.09")) if car and not bike else (("InRangeA", "1500.0"), ("InRangeB", "7500.0"), ("OutRangeA", "0.0"), ("OutRangeB", "0.1"))):
        BT.set_pin_value(pin("ease", q, False), v)
    wire("ease", "ReturnValue", "rest", "B")
    # there only while this one's rank is below the shared number: that is how the city fills up and empties
    for i, (k, fn) in enumerate((("much", "GetScalarParameterValue"), ("shown", "Less_DoubleDouble"), ("gone", "Not_PreBool"), ("hide", "SetActorHiddenInGame"), ("away", "BooleanOR"))):
        node(k, fn, fn, 200 * i, -300)
    node("rank", "Rank", "get self.Rank", 0, -450)
    BT.set_pin_value(pin("much", "Collection", False), "/Game/City/Player/MPC_City.MPC_City")
    BT.set_pin_value(pin("much", "ParameterName", False), "Traffic" if car else "Crowd")
    wire("rank", "Rank", "shown", "A")
    wire("much", "ReturnValue", "shown", "B")
    wire("shown", "ReturnValue", "gone", "A")
    wire("gone", "ReturnValue", "hide", "NewHidden")
    wire("tick", "then", "much", "execute")
    wire("much", "then", "hide", "execute")
    if car:                                          # a hidden car must not be an unseen wall
        node("less", "Less_DoubleDouble", "Less_DoubleDouble", 3900, 250)
        var("vMoving", "Moving", 3700, 600)
        wire("mod", "ReturnValue", "less", "A")
        wire("vMoving", "Moving", "less", "B")
        node("isthere", "BooleanAND", "BooleanAND", 700, -300)
        wire("shown", "ReturnValue", "isthere", "A")
        wire("less", "ReturnValue", "isthere", "B")
        node("firm", "Actor.SetActorEnableCollision", "Actor.SetActorEnableCollision", 900, 0)
        wire("isthere", "ReturnValue", "firm", "NewActorEnableCollision")
        wire("hide", "then", "firm", "execute")
        wire("firm", "then", "keepwent", "execute")
    else:
        wire("hide", "then", "keepwent", "execute")
    wire("isfar", "ReturnValue", "away", "A")
    wire("gone", "ReturnValue", "away", "B")
    wire("away", "ReturnValue", "rest", "bPickA")
    wire("rest", "ReturnValue", "slow", "TickInterval")
    if car:
        give_way.join(g, made, pin, wire, "/Game/City/Sound/horn.horn")
    else:
        node("step", "Subtract_DoubleDouble", "Subtract_DoubleDouble", 3700, 250)
        node("go", "Greater_DoubleDouble", "Greater_DoubleDouble", 3900, 250)
        wire("g1", "Item", "step", "A")
        wire("g0", "Item", "step", "B")
        wire("step", "ReturnValue", "go", "A")
        BT.set_pin_value(pin("go", "B", False), "3.0")
        avoid.join(g, made, pin, wire, "vMover", (("Walker", "Blend", "ClipRate"),), clock=True, legs="go")
    last = "slow"
    if car:
        node("roll", "Multiply_DoubleDouble", "Multiply_DoubleDouble", 3900, 420)
        var("vSpin", "Spin", 3700, 700)
        wire("went", "Went", "roll", "A")
        wire("vSpin", "Spin", "roll", "B")
        node("rot", "MakeRotator", "MakeRotator", 4100, 420)
        # SpinPitch 0: the car model looks along Y and its wheels roll; 1: it looks along X and they pitch
        var("vAxis", "SpinPitch", 3700, 900)
        for k, fn, a, b in (("noaxis", "Subtract_DoubleDouble", None, ("vAxis", "SpinPitch")), ("rollpart", "Multiply_DoubleDouble", ("roll", "ReturnValue"), ("noaxis", "ReturnValue")),
                            ("pitchpos", "Multiply_DoubleDouble", ("roll", "ReturnValue"), ("vAxis", "SpinPitch")), ("pitchneg", "Multiply_DoubleDouble", ("pitchpos", "ReturnValue"), None)):
            node(k, fn, fn, 3900, 900)
            if a:
                wire(a[0], a[1], k, "A")
            if b:
                wire(b[0], b[1], k, "B")
        BT.set_pin_value(pin("noaxis", "A", False), "1.0")
        BT.set_pin_value(pin("pitchneg", "B", False), "-1.0")
        wire("rollpart", "ReturnValue", "rot", "Roll")
        wire("pitchneg", "ReturnValue", "rot", "Pitch")
        for i, n in enumerate(["Car"] + ["Wheel%d" % i for i in range(4)]):
            k = "vis%d" % i
            node(k, "SetVisibility", "SetVisibility", 4300 + 300 * i, 0)
            var(k + "c", n, 4300 + 300 * i, 600)
            wire(k + "c", n, k, "self")
            wire("less", "ReturnValue", k, "NewVisibility")
            wire(last, "then", k, "execute")
            last = k
        for i in range(4):
            k = "turn%d" % i
            node(k, "K2_SetRelativeRotation", "K2_SetRelativeRotation", 5900 + 300 * i, 0)
            wire("vis%dc" % (i + 1), "Wheel%d" % i, k, "self")
            if not (bike and i == 2):                # the third wheel of a bike is the crank
                wire("rot", "ReturnValue", k, "NewRotation")
            wire(last, "then", k, "execute")
            last = k
        if bike:                                     # crank and legs follow the road together
            var("vTurns", "Turns", 3700, 1800)
            for i, (k, fn) in enumerate((("pushed", "Multiply_DoubleDouble"), ("part", "Fraction"), ("deg", "Multiply_DoubleDouble"), ("crot", "MakeRotator"))):
                node(k, fn, fn, 3900 + 200 * i, 1800)
            wire("went", "Went", "pushed", "A")
            wire("vTurns", "Turns", "pushed", "B")
            wire("pushed", "ReturnValue", "part", "A")
            wire("part", "ReturnValue", "deg", "A")
            BT.set_pin_value(pin("deg", "B", False), "360.0")
            wire("deg", "ReturnValue", "crot", "Roll")
            wire("crot", "ReturnValue", "turn2", "NewRotation")
            var("vRider", "Rider", 5900, 1800)
            node("near", "Not_PreBool", "Not_PreBool", 5700, 1800)
            wire("away", "ReturnValue", "near", "A")
            for i, (k, fn, a, b, c) in enumerate((("rvis", "SetVisibility", "less", "ReturnValue", "NewVisibility"), ("rtick", "SetComponentTickEnabled", "near", "ReturnValue", "bEnabled"), ("rpos", "SetPosition", "part", "ReturnValue", "InPos"))):
                node(k, fn, fn, 7200 + 300 * i, 0)
                wire("vRider", "Rider", k, "self")
                wire(a, b, k, c)
                wire(last, "then", k, "execute")
                last = k
    else:
        node("stop", "Not_PreBool", "Not_PreBool", 4100, 250)
        # with a blend one body does both; people placed before have a second body that waits
        var("vBlend", "Blend", 3700, 420)
        node("one", "KismetSystemLibrary.IsValid", "KismetSystemLibrary.IsValid", 3900, 420)
        node("walks", "BooleanOR", "BooleanOR", 4000, 350)
        wire("vBlend", "Blend", "one", "Object")
        wire("go", "ReturnValue", "walks", "A")
        wire("one", "ReturnValue", "walks", "B")
        wire("walks", "ReturnValue", "stop", "A")
        node("near", "Not_PreBool", "Not_PreBool", 4100, 420)
        wire("away", "ReturnValue", "near", "A")
        node("waits", "BooleanAND", "BooleanAND", 4200, 420)      # the unseen second body rests
        wire("near", "ReturnValue", "waits", "A")
        wire("stop", "ReturnValue", "waits", "B")
        for i, n in enumerate(("Walker", "Waiter")):
            k = "calm%d" % i
            node(k, "SetComponentTickEnabled", "SetComponentTickEnabled", 5000 + 300 * i, 0)
            var(k + "c", n, 5000 + 300 * i, 600)
            wire(k + "c", n, k, "self")
            wire("near" if n == "Walker" else "waits", "ReturnValue", k, "bEnabled")
            wire(last, "then", k, "execute")
            last = k
            k = "pace%d" % i                         # far away the pose needs no more turns than the steps
            node(k, "SetComponentTickInterval", "SetComponentTickInterval", 5150 + 300 * i, 0)
            wire("calm%dc" % i, n, k, "self")
            wire("ease", "ReturnValue", k, "TickInterval")
            wire(last, "then", k, "execute")
            last = k
        for i, (n, src) in enumerate((("Walker", "walks"), ("Waiter", "stop"))):
            k = "vis%d" % i
            node(k, "SetVisibility", "SetVisibility", 4300 + 300 * i, 0)
            var(k + "c", n, 4300 + 300 * i, 600)
            wire(k + "c", n, k, "self")
            wire(src, "ReturnValue", k, "NewVisibility")
            wire(last, "then", k, "execute")
            last = k
    made["begin"] = BT.add_event(bp, "ReceiveBeginPlay", unreal.IntPoint(0, 1100))
    S = [("SetSplinePoints", "Route", {"Points": "Points", "CoordinateSpace": "=World"})]
    if car:
        S += [("SetStaticMesh", "Car", {"NewMesh": "Mesh"}), ("K2_SetRelativeTransform", "Car", {"NewTransform": "Place"}), ("SetCustomPrimitiveDataFloat", "Car", {"DataIndex": "=0", "Value": "Paint"})]
        for i in range(4):
            S += [("SetStaticMesh", "Wheel%d" % i, {"NewMesh": "WheelMesh%d" % i}), ("K2_SetRelativeTransform", "Wheel%d" % i, {"NewTransform": "WheelAt%d" % i})]
        if bike:
            S += [("SetSkinnedAssetAndUpdate", "Rider", {"NewMesh": "Body"}), ("OverrideAnimationData", "Rider", {"InAnimToPlay": "Clip", "IsLooping": "=true", "IsPlaying": "=false", "Position": "=0.0", "PlayRate": "=1.0"})]
    else:
        for n, clip, rate in (("Waiter", "IdleClip", "=1.0"), ("Walker", "Clip", "ClipRate")):
            S += [("SetSkinnedAssetAndUpdate", n, {"NewMesh": "Body"}), ("OverrideAnimationData", n, {"InAnimToPlay": clip, "IsLooping": "=true", "IsPlaying": "=true", "Position": "ClipAt", "PlayRate": rate})]
        S.append(("OverrideAnimationData", "Walker", {"InAnimToPlay": "Blend", "IsLooping": "=true", "IsPlaying": "=true", "Position": "ClipAt", "PlayRate": "ClipRate"}))
    last, x = "begin", 300
    for i, (fn, comp, pins) in enumerate(S):
        k = "b%d" % i
        node(k, fn, fn, x, 1100)
        var(k + "c", comp, x - 200, 1300)
        wire(k + "c", comp, k, "self")
        for j, (pn, val) in enumerate(pins.items()):
            if val.startswith("="):
                BT.set_pin_value(pin(k, pn, False), val[1:])
            else:
                var(k + pn, val, x - 200, 1380 + 80 * j)
                wire(k + pn, val, k, pn)
        if not car and i == len(S) - 2:              # the blend if there is one, otherwise the clip: never one after the other (see mover_blueprint.py)
            node("hasblend", "KismetSystemLibrary.IsValid", "KismetSystemLibrary.IsValid", x - 100, 1500)
            var("theblend", "Blend", x - 300, 1500)
            wire("theblend", "Blend", "hasblend", "Object")
            made["ifblend"] = BT.create_node(g, "|IfThenElse", unreal.IntPoint(x - 100, 1100))
            wire("hasblend", "ReturnValue", "ifblend", "Condition")
            wire(last, "then", "ifblend", "execute")
            wire("ifblend", "else", k, "execute")
            clipped = k
        else:
            wire("ifblend" if not car and i == len(S) - 1 else last, "then", k, "execute")
        last, x = k, x + 420
    avoid.wake(lambda k, fn: node(k, fn, fn, x, 1100), wire, lambda k, q, v: BT.set_pin_value(pin(k, q, False), v), [(last, "then")] + ([] if car else [(clipped, "then")]))
    if lost():
        raise RuntimeError("%s lost wires: %s" % (name, lost()))
    msgs = [str(q) for q in BT.compile_blueprint(bp)]
    if msgs:
        raise RuntimeError("%s: %s" % (name, msgs))
    EAL.save_loaded_asset(bp)
    return "built %s, compiler said: %s" % (P, list(msgs) or "clean")


"\n".join((build("BP_TrafficCar", True), build("BP_Cyclist", True, True), build("BP_Crosser", False)))
