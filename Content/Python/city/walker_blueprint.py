"""Build BP_Walker (the default way to move) and BP_CityMode, and use them in the open map.

On foot: eyes at 1.68 m, 1.5 m/s, a small step motion. Mouse looks, WASD or arrows walk, Shift jogs, Space jumps.
F switches flying on and off (E up, Q down, Shift fast). T: day or dusk.
C: next stage of the collapse, 1 to 6: straight to a stage, V: the slow fall by itself, about 30 minutes from start to end.
"-stage=60" on the command line starts at 60 percent, "-fall" starts the slow fall. Keys are read every tick, so no input assets are needed.
"""
import unreal

EAL, BT = unreal.EditorAssetLibrary, unreal.BlueprintToolset
SUN, SUNCOL = 0.0, (1.0, 1.0)                          # read from the map below, so the walker puts back exactly what the map has
D = "/Game/City/Player"
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
settings = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.WorldSettings)[0]
settings.set_editor_property("default_game_mode", None)
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        q = a.get_component_by_class(unreal.DirectionalLightComponent)
        SUN, col = q.get_editor_property("intensity"), q.get_editor_property("light_color")
        SUNCOL = tuple((v / 255.0) ** 2.2 for v in (col.g, col.b))
if not SUN and "EastVillage" in world.get_path_name():
    raise RuntimeError("no sun in this map: open the city first")
# an earlier version is emptied and built again: the editor does not let go of a Blueprint class it has used
old = EAL.does_asset_exist(D + "/BP_Walker")
bp = unreal.load_asset(D + "/BP_Walker") if old else BT.create(D, "BP_Walker", unreal.Character)
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
top = sds.k2_gather_subobject_data_for_blueprint(bp)
h = next((h for h in top if str(BFL.get_variable_name(BFL.get_data(h))) == "Eyes"), None)
par = unreal.AddNewSubobjectParams()
par.set_editor_property("parent_handle", next(h for h in top if isinstance(BFL.get_object(BFL.get_data(h)), unreal.CapsuleComponent)))
par.set_editor_property("new_class", unreal.CameraComponent)
par.set_editor_property("blueprint_context", bp)
if not h:
    h, why = sds.add_new_subobject(par)
    sds.rename_subobject(h, unreal.Text("Eyes"))
cam = BFL.get_object(BFL.get_data(h))
cam.set_editor_property("relative_location", unreal.Vector(0, 0, 80))
cam.set_editor_property("use_pawn_control_rotation", True)
cam.set_editor_property("field_of_view", 84.0)
# a pocket torch, L: the only light there is in a dark stairwell
th = next((q for q in top if str(BFL.get_variable_name(BFL.get_data(q))) == "Torch"), None)
if not th:
    par.set_editor_property("parent_handle", h)
    par.set_editor_property("new_class", unreal.SpotLightComponent)
    th, why = sds.add_new_subobject(par)
    sds.rename_subobject(th, unreal.Text("Torch"))
torch = BFL.get_object(BFL.get_data(th))
for q, v in dict(relative_location=unreal.Vector(12, 16, -22), mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.LUMENS, intensity=260.0, attenuation_radius=1600.0, inner_cone_angle=9.0, outer_cone_angle=27.0,
                 use_temperature=True, temperature=5200.0, source_radius=1.5, cast_shadows=True, visible=False).items():
    torch.set_editor_property(q, v)
have = [str(v) for v in unreal.BlueprintEditorLibrary.list_member_variable_names(bp)]
for v, k in (("Flying", "Boolean"), ("Stride", "Float"), ("Dusk", "Boolean"), ("Begun", "Boolean"), ("Goal", "Float"), ("Fall", "Float"), ("Auto", "Boolean"), ("Busy", "Float"), ("Started", "Boolean")):
    if v not in have:
        BT.add_variable(bp, v, k)
BT.compile_blueprint(bp)
g, made, x = BT.get_graph(bp, "EventGraph"), {}, [0]
for n in BT.find_nodes(g, "") if old else []:
    BT.delete_node(n)
KM, PC, KS = "KismetMathLibrary.", "PlayerController.", "KismetSystemLibrary."


def node(key, ref):
    x[0] += 1
    at, why = unreal.IntPoint(260 * (x[0] % 14), 180 * (x[0] // 14) + 200), None
    for name in ("|IfThenElse",) if ref == "Branch" else (ref,):
        try:
            made[key] = BT.create_node(g, name, at)
            return key
        except Exception as e:
            why = e
    raise why
    return key


def pin(key, name, out):
    i = BT.get_node_infos([made[key]])[0]
    ps = i.output_pins if out else i.input_pins
    for p in ps:
        if str(p.name).lower().replace(" ", "") in (name.lower(), "b" + name.lower()):
            return p.pin_id
    raise RuntimeError("%s has pins %s" % (key, [str(p.name) for p in ps]))


def wire(a, b, bn, an="ReturnValue"):
    BT.connect_pins(pin(a, an, True), pin(b, bn, False))


def let(key, **v):
    for n, q in v.items():
        BT.set_pin_value(pin(key, n, False), str(q))


def calc(key, ref, a=None, b=None, an="ReturnValue", bn="ReturnValue"):
    node(key, KM + ref)
    for side, val, vn in (("A", a, an), ("B", b, bn)):
        if val is None:
            continue
        wire(val, key, side, vn) if isinstance(val, str) else let(key, **{side: val})
    return key


node("pc", "GameplayStatics.GetPlayerController")
for k in ("W", "S", "A", "D", "Up", "Down", "Left", "Right", "E", "Q", "LeftShift"):
    node("k" + k, PC + "IsInputKeyDown")
    wire("pc", "k" + k, "self")
    let("k" + k, Key=k)
    node("f" + k, KM + "Conv_BoolToDouble")
    wire("k" + k, "f" + k, "InBool")
DIGITS = ("One", "Two", "Three", "Four", "Five", "Six")
for k in ("F", "SpaceBar", "T", "C", "V", "L") + DIGITS:
    node("k" + k, PC + "WasInputKeyJustPressed")
    wire("pc", "k" + k, "self")
    let("k" + k, Key=k)
calc("ahead0", "Subtract_DoubleDouble", "fW", "fS")
calc("ahead1", "Subtract_DoubleDouble", "fUp", "fDown")
calc("ahead", "Add_DoubleDouble", "ahead0", "ahead1")
calc("side", "Subtract_DoubleDouble", "fD", "fA")
calc("turn", "Subtract_DoubleDouble", "fRight", "fLeft")
calc("lift", "Subtract_DoubleDouble", "fE", "fQ")
node("flying", "self.Flying")
made["tick"] = BT.add_event(bp, "ReceiveTick", unreal.IntPoint(0, 0))
last = ["tick"]


def then(key, ref):
    node(key, ref)
    BT.connect_pins(pin(last[0], "then", True), pin(key, "execute", False))
    last[0] = key
    return key


# look
node("mouse", PC + "GetInputMouseDelta")
wire("pc", "mouse", "self")
node("dt", "GameplayStatics.GetWorldDeltaSeconds")
calc("yaw0", "Multiply_DoubleDouble", "mouse", 1.0, "DeltaX")
calc("yaw1", "Multiply_DoubleDouble", "turn", 45.0)
calc("yaw2", "Multiply_DoubleDouble", "yaw1", "dt")
calc("yaw", "Add_DoubleDouble", "yaw0", "yaw2")
calc("pitch", "Multiply_DoubleDouble", "mouse", -1.0, "DeltaY")
then("addyaw", "Pawn.AddControllerYawInput")
wire("yaw", "addyaw", "Val")
then("addpitch", "Pawn.AddControllerPitchInput")
wire("pitch", "addpitch", "Val")
node("torch", "self.Torch")
node("islit", "SceneComponent.IsVisible")
wire("torch", "islit", "self", "Torch")
calc("torchon", "BooleanXOR", "islit", "kL")
then("settorch", "SceneComponent.SetVisibility")
wire("torch", "settorch", "self", "Torch")
wire("torchon", "settorch", "NewVisibility")
# F: flying on or off
calc("flip", "BooleanXOR", "kF", "flying", bn="Flying")
then("setfly", "set self.Flying")
BT.connect_pins(pin("flip", "ReturnValue", True), pin("setfly", "Flying", False))
node("move", "self.CharacterMovement")
node("modes", KM + "SelectInt")
let("modes", A=5, B=1)
wire("flying", "modes", "bPickA", "Flying")             # value nodes run again on every read: after a switch is set, read the switch
# speeds: walk 1.5, jog 4.2, fly 12, fast 45 m/s
for k, a, b in (("walk", 420, 150), ("fly", 4500, 1200)):
    node(k, KM + "SelectFloat")
    let(k, A=a, B=b)
    wire("kLeftShift", k, "bPickA")
then("wspeed", "set CharacterMovementComponent.MaxWalkSpeed")
wire("move", "wspeed", "self", "CharacterMovement")
wire("walk", "wspeed", "MaxWalkSpeed")
then("fspeed", "set CharacterMovementComponent.MaxFlySpeed")
wire("move", "fspeed", "self", "CharacterMovement")
wire("fly", "fspeed", "MaxFlySpeed")
node("look", "Pawn.GetControlRotation")
node("flat", KM + "BreakRotator")
wire("look", "flat", "InRot")
node("level", KM + "MakeRotator")
wire("flat", "level", "Yaw", "Yaw")
node("dir", KM + "SelectRotator")
wire("look", "dir", "A")
wire("level", "dir", "B")
wire("flying", "dir", "bPickA", "Flying")
for k, fn, amount in (("fwd", "GetForwardVector", "ahead"), ("rgt", "GetRightVector", "side")):
    node(k, KM + fn)
    wire("dir", k, "InRot")
    then("go" + k, "Pawn.AddMovementInput")
    wire(k, "go" + k, "WorldDirection")
    wire(amount, "go" + k, "ScaleValue")
node("fl", KM + "Conv_BoolToDouble")
wire("flying", "fl", "InBool", "Flying")
calc("rise", "Multiply_DoubleDouble", "lift", "fl")
then("goup", "Pawn.AddMovementInput")
let("goup", WorldDirection="0,0,1")
wire("rise", "goup", "ScaleValue")
# step motion: about 0.75 m a step, 1.4 cm up and down, 0.8 cm from side to side
node("vel", "Actor.GetVelocity")
node("pace", KM + "VSizeXY")
wire("vel", "pace", "A")
calc("walked", "Multiply_DoubleDouble", "pace", "dt")
calc("angle", "Divide_DoubleDouble", "walked", 48.0)
node("stride", "self.Stride")
calc("next", "Add_DoubleDouble", "stride", "angle", "Stride")
then("setstride", "set self.Stride")
BT.connect_pins(pin("next", "ReturnValue", True), pin("setstride", "Stride", False))
calc("share", "Divide_DoubleDouble", "pace", 150.0)
node("amount", KM + "FClamp")
wire("share", "amount", "Value")
let("amount", Min=0, Max=1.6)
calc("notfly", "Not_PreBool", "flying", an="Flying")
node("ground", KM + "Conv_BoolToDouble")
wire("notfly", "ground", "InBool")
calc("amp", "Multiply_DoubleDouble", "amount", "ground")
calc("twice", "Multiply_DoubleDouble", "stride", 2.0, "Stride")
for k, fn, src, size in (("up", "Sin", "twice", 1.4), ("sway", "Sin", "stride", .8)):
    node(k + "0", KM + fn)
    wire(src, k + "0", "A", "Stride" if src == "stride" else "ReturnValue")
    calc(k + "1", "Multiply_DoubleDouble", k + "0", size)
    calc(k, "Multiply_DoubleDouble", k + "1", "amp")
calc("eyez", "Add_DoubleDouble", "up", 80.0)
node("eye", KM + "MakeVector")
wire("sway", "eye", "Y")
wire("eyez", "eye", "Z")
node("eyes", "self.Eyes")
then("seteye", "SceneComponent.K2_SetRelativeLocation")
wire("eyes", "seteye", "self", "Eyes")
wire("eye", "seteye", "NewLocation")
# T: day or dusk. Starting the game with -dusk begins at dusk. The sun sinks and one number tells every lamp and window.
node("dusk", "self.Dusk")
node("begun", "self.Begun")
then("line", KS + "GetCommandLine")
node("asked", "KismetStringLibrary.Contains")
wire("line", "asked", "SearchIn")
let("asked", Substring="-dusk")
calc("first", "Not_PreBool", "begun", an="Begun")
calc("startdusk", "BooleanAND", "first", "asked")
calc("change", "BooleanOR", "kT", "startdusk")
calc("newdusk", "BooleanXOR", "change", "dusk", bn="Dusk")
then("setdusk", "set self.Dusk")
BT.connect_pins(pin("newdusk", "ReturnValue", True), pin("setdusk", "Dusk", False))
then("setbegun", "set self.Begun")
let("setbegun", Begun="true")
node("night", KM + "SelectFloat")
let("night", A=1, B=0)
wire("dusk", "night", "bPickA", "Dusk")
then("setnight", "KismetMaterialLibrary.SetScalarParameterValue")
let("setnight", Collection="/Game/City/Player/MPC_City.MPC_City", ParameterName="Night")
wire("night", "setnight", "ParameterValue")
# how full the streets are: a little emptier at dusk; "-crowd=40" on the command line forces 40 percent for tests
node("ask", KS + "ParseParamValue")
wire("line", "ask", "InString")
let("ask", InParam="crowd=")
node("asknum", "KismetStringLibrary.Conv_StringToDouble")
wire("ask", "asknum", "InString", "OutValue")
calc("askpart", "Divide_DoubleDouble", "asknum", 100.0)
node("askint", KM + "FTrunc")
wire("asknum", "askint", "A")
node("isasked", KM + "Conv_IntToBool")
wire("askint", "isasked", "InInt")
node("usual", KM + "SelectFloat")
let("usual", A=0.65, B=0.9)          # dusk, day: sized to keep the slowest 1% above 45 fps
wire("dusk", "usual", "bPickA", "Dusk")
node("crowd", KM + "SelectFloat")
wire("askpart", "crowd", "A")
wire("usual", "crowd", "B")
wire("isasked", "crowd", "bPickA")
# the fall of the city: one number from 0 to 1 that everything else follows
MPC = "/Game/City/Player/MPC_City.MPC_City"
for v in ("Goal", "Fall", "Auto", "Busy", "Started"):
    node("v" + v, "self." + v)


def pick(key, cond, a, b, cn="ReturnValue", an="ReturnValue", bn="ReturnValue"):
    node(key, KM + "SelectFloat")
    wire(cond, key, "bPickA", cn)
    for side, val, vn in (("A", a, an), ("B", b, bn)):
        wire(val, key, side, vn) if isinstance(val, str) else let(key, **{side: val})
    return key


def share(name, src, an="ReturnValue"):
    then("give" + name, "KismetMaterialLibrary.SetScalarParameterValue")
    let("give" + name, Collection=MPC, ParameterName=name)
    wire(src, "give" + name, "ParameterValue", an)


def assign(name, src, an="ReturnValue"):
    k = "keep%s%d" % (name, x[0])
    then(k, "set self." + name)
    BT.connect_pins(pin(src, an, True), pin(k, name, False))


# at the start: "-stage=NN" and "-fall"
node("askst", KS + "ParseParamValue")
wire("line", "askst", "InString")
let("askst", InParam="stage=")
node("askstn", "KismetStringLibrary.Conv_StringToDouble")
wire("askst", "askstn", "InString", "OutValue")
calc("startat", "Divide_DoubleDouble", "askstn", 100.0)
node("askfall", "KismetStringLibrary.Contains")
wire("line", "askfall", "SearchIn")
let("askfall", Substring="-fall")
pick("goal0", "askfall", 1.0, "startat")
pick("goal1", "vStarted", "vGoal", "goal0", "Started", "Goal")
pick("fall1", "vStarted", "vFall", "startat", "Started", "Fall")
calc("fresh", "Not_PreBool", "vStarted", an="Started")
calc("autostart", "BooleanAND", "fresh", "askfall")
calc("auto1", "BooleanOR", "vAuto", "autostart", "Auto")
assign("Auto", "auto1")
assign("Goal", "goal1")
assign("Fall", "fall1")
then("isstarted", "set self.Started")
let("isstarted", Started="true")
# C steps on, the digits jump, V hands over to time
calc("five", "Multiply_DoubleDouble", "vGoal", 5.0, "Goal")
calc("half1", "Add_DoubleDouble", "five", 1.5)
node("whole", KM + "FFloor")
wire("half1", "whole", "A")
node("wrap", KM + "Percent_IntInt")
wire("whole", "wrap", "A")
let("wrap", B=6)
node("wrapf", KM + "Conv_IntToDouble")
wire("wrap", "wrapf", "InInt")
calc("onestep", "Divide_DoubleDouble", "wrapf", 5.0)
pick("want", "kC", "onestep", "vGoal", bn="Goal")
last_, any_ = "want", "kC"
for i, q in enumerate(DIGITS):
    last_ = pick("want" + q, "k" + q, i / 5, last_)
    any_ = calc("any" + q, "BooleanOR", any_, "k" + q)
calc("flipauto", "BooleanXOR", "vAuto", "kV", "Auto")
calc("nokey", "Not_PreBool", any_)
calc("newauto", "BooleanAND", "flipauto", "nokey")
pick("vgoal", "flipauto", 1.0, "vFall", bn="Fall")
pick("newgoal", "kV", "vgoal", last_)
assign("Goal", "newgoal")
assign("Auto", "newauto")
pick("pacef", "vAuto", 1.0 / 1800, .2, "Auto")
node("fallon", KM + "FInterpTo_Constant")
wire("vFall", "fallon", "Current", "Fall")
wire("vGoal", "fallon", "Target", "Goal")
wire("dt", "fallon", "DeltaTime")
wire("pacef", "fallon", "InterpSpeed")
assign("Fall", "fallon")
calc("gap", "Subtract_DoubleDouble", "vFall", "vGoal", "Fall", "Goal")
node("gapabs", KM + "Abs")
wire("gap", "gapabs", "A")
calc("moving", "Greater_DoubleDouble", "gapabs", .0005)
calc("byhand", "Not_PreBool", "vAuto", an="Auto")
calc("handmove", "BooleanAND", "moving", "byhand")
calc("press", "BooleanOR", any_, "handmove")
calc("less", "Subtract_DoubleDouble", "vBusy", "dt", "Busy")
calc("floor0", "FMax", "less", 0.0)
pick("busy", "press", 2.5, "floor0")
assign("Busy", "busy")
calc("isbusy", "Greater_DoubleDouble", "vBusy", 0.0, "Busy")
pick("jumpv", "isbusy", 1.0, 0.0)
share("Jump", "jumpv")
share("Collapse", "vFall", "Fall")


def falls(key, start, *steps):
    """start minus a smooth step for each (from, to, how much)."""
    prev = None
    for i, (a, b, d) in enumerate(steps):
        k = "%s%d" % (key, i)
        node(k + "m", KM + "MapRangeClamped")
        wire("vFall", k + "m", "Value", "Fall")
        let(k + "m", InRangeA=a, InRangeB=b, OutRangeA=0.0, OutRangeB=d)
        if prev is None:
            calc(k, "Subtract_DoubleDouble", None, k + "m")
            let(k, A=start)
        else:
            calc(k, "Subtract_DoubleDouble", prev, k + "m")
        prev = k
    return prev


calc("crowdnow", "Multiply_DoubleDouble", "crowd", falls("cr", 1.0, (.22, .42, .40), (.42, .60, .24), (.62, .80, .12), (.80, 1.0, .14)))
share("Crowd", "crowdnow")
# cars of the two main streets have the ranks above .8: they stop first and stand there as the jam
share("Traffic", falls("tr", 1.0, (.10, .27, .2), (.30, .50, .5), (.50, .66, .3)))
# the grid flickers, then it is gone
node("clock", KS + "GetGameTimeInSeconds")
calc("beat", "Multiply_DoubleDouble", "clock", 2.7)
node("noise", KM + "PerlinNoise1D")
wire("beat", "noise", "Value")
node("limit", KM + "MapRangeClamped")
wire("vFall", "limit", "Value", "Fall")
let("limit", InRangeA=.555, InRangeB=.598, OutRangeA=-1.1, OutRangeB=1.1)
calc("alive", "Greater_DoubleDouble", "noise", "limit")
pick("power", "alive", 1.0, 0.0)
share("Power", "power")
then("sun", "GameplayStatics.GetActorOfClass")
let("sun", ActorClass="/Script/Engine.DirectionalLight")
# without power the evening is a real one: the sun stands lower and only fires, candles and headlights are left
node("sunlow", KM + "MapRangeClamped")
wire("vFall", "sunlow", "Value", "Fall")
let("sunlow", InRangeA=.58, InRangeB=.66, OutRangeA=3.4, OutRangeB=4.8)
node("sundusk", KM + "MakeRotator")
let("sundusk", Yaw=-28.0)
wire("sunlow", "sundusk", "Pitch")
node("sunday", KM + "SelectRotator")
let("sunday", B="-38,-34,0")
wire("sundusk", "sunday", "A")
wire("dusk", "sunday", "bPickA", "Dusk")
then("setsun", "Actor.K2_SetActorRotation")
wire("sun", "setsun", "self")
wire("sunday", "setsun", "NewRotation")
# smoke in the air dims and reddens the sun and thickens the haze
node("suncomp", "Actor.GetComponentByClass")
wire("sun", "suncomp", "self")
let("suncomp", ComponentClass="/Script/Engine.DirectionalLightComponent")
then("shine", "LightComponent.SetIntensity")
wire("suncomp", "shine", "self")
calc("sunnow", "Multiply_DoubleDouble", None, falls("sn", 1.0, (.60, .80, .50), (.80, 1.0, .14)))
let("sunnow", A=SUN)
wire("sunnow", "shine", "NewIntensity")
node("redden", KM + "MapRangeClamped")
wire("vFall", "redden", "Value", "Fall")
let("redden", InRangeA=.60, InRangeB=.95, OutRangeA=0.0, OutRangeB=1.0)
node("tone", KM + "LinearColorLerp")
let("tone", A="(R=1.0,G=%.3f,B=%.3f,A=1.0)" % SUNCOL, B="(R=1.0,G=0.66,B=0.38,A=1.0)")
wire("redden", "tone", "Alpha")
then("tint", "LightComponent.SetLightColor")
wire("suncomp", "tint", "self")
wire("tone", "tint", "NewLightColor")
then("haze", "GameplayStatics.GetActorOfClass")
let("haze", ActorClass="/Script/Engine.ExponentialHeightFog")
node("hazec", "Actor.GetComponentByClass")
wire("haze", "hazec", "self")
let("hazec", ComponentClass="/Script/Engine.ExponentialHeightFogComponent")
node("thick", KM + "MapRangeClamped")
wire("vFall", "thick", "Value", "Fall")
let("thick", InRangeA=.60, InRangeB=.92, OutRangeA=.0065, OutRangeB=.050)
then("sethaze", "ExponentialHeightFogComponent.SetFogDensity")
wire("hazec", "sethaze", "self")
wire("thick", "sethaze", "Value")
# mode changes only when F is pressed, jump only on foot
br = then("ifF", "Branch")
wire("kF", "ifF", "Condition")
node("mode", "CharacterMovementComponent.SetMovementMode")
wire("move", "mode", "self", "CharacterMovement")
node("pick", KM + "Conv_IntToByte")
wire("modes", "pick", "InInt")
wire("pick", "mode", "NewMovementMode")
BT.connect_pins(pin("ifF", "then", True), pin("mode", "execute", False))
node("ifJ", "Branch")
calc("hop", "BooleanAND", "kSpaceBar", "notfly")
wire("hop", "ifJ", "Condition")
BT.connect_pins(pin("ifF", "else", True), pin("ifJ", "execute", False))
node("jump", "Character.Jump")
BT.connect_pins(pin("ifJ", "then", True), pin("jump", "execute", False))
msgs = [str(q) for q in BT.compile_blueprint(bp)]
if msgs:
    raise RuntimeError("walker blueprint: %s" % msgs)
cdo = unreal.get_default_object(bp.generated_class())
cdo.capsule_component.set_editor_property("capsule_half_height", 88.0)
cdo.capsule_component.set_editor_property("capsule_radius", 28.0)
mv = cdo.character_movement
for k, v in dict(max_acceleration=900.0, braking_deceleration_walking=700.0, braking_deceleration_flying=4000.0, jump_z_velocity=330.0, max_step_height=48.0, air_control=.3).items():
    mv.set_editor_property(k, v)
BT.compile_blueprint(bp)
EAL.save_loaded_asset(bp)
mode = unreal.load_asset(D + "/BP_CityMode") if EAL.does_asset_exist(D + "/BP_CityMode") else BT.create(D, "BP_CityMode", unreal.GameModeBase)
BT.compile_blueprint(mode)
unreal.get_default_object(mode.generated_class()).set_editor_property("default_pawn_class", bp.generated_class())
if EAL.does_asset_exist(D + "/BP_CityHUD"):
    unreal.get_default_object(mode.generated_class()).set_editor_property("hud_class", EAL.load_blueprint_class(D + "/BP_CityHUD"))
for n, p in (("BP_CitySound", (0, 0, 200)), ("BP_Heli", (0, 0, 9000))):      # one of each in the whole map
    for a in actors.get_all_level_actors():
        if str(a.get_actor_label()) == n:
            actors.destroy_actor(a)
    if EAL.does_asset_exist("/Game/City/Collapse/" + n):
        a = actors.spawn_actor_from_class(EAL.load_blueprint_class("/Game/City/Collapse/" + n), unreal.Vector(*p))
        a.set_actor_label(n)
        a.set_editor_property("is_spatially_loaded", False)
EAL.save_loaded_asset(mode)
settings.set_editor_property("default_game_mode", mode.generated_class())
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.PlayerStart):
        a.set_actor_location(unreal.Vector(3400, 620, 150), False, False)
        a.set_actor_rotation(unreal.Rotator(roll=0, pitch=0, yaw=-4), False)
"walker built, compiler said %s | saved %s" % (msgs or "clean", unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
