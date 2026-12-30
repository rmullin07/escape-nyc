"""Build BP_Walker (the default way to move) and BP_CityMode, and use them in the open map.

On foot: eyes at 1.68 m, 1.5 m/s, a small step motion. Mouse looks, WASD or arrows walk, Shift jogs, Space jumps.
F switches flying on and off (E up, Q down, Shift fast). Keys are read every tick, so no input assets are needed.
"""
import unreal

EAL, BT = unreal.EditorAssetLibrary, unreal.BlueprintToolset
D = "/Game/City/Player"
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
settings = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.WorldSettings)[0]
settings.set_editor_property("default_game_mode", None)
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
have = [str(v) for v in unreal.BlueprintEditorLibrary.list_member_variable_names(bp)]
for v, k in (("Flying", "Boolean"), ("Stride", "Float"), ("Dusk", "Boolean"), ("Begun", "Boolean")):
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
for k in ("F", "SpaceBar", "T"):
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
let("usual", A=0.8, B=0.9)          # 0.9 is the most that keeps the slowest 1% above 45 fps by day
wire("dusk", "usual", "bPickA", "Dusk")
node("crowd", KM + "SelectFloat")
wire("askpart", "crowd", "A")
wire("usual", "crowd", "B")
wire("isasked", "crowd", "bPickA")
then("setcrowd", "KismetMaterialLibrary.SetScalarParameterValue")
let("setcrowd", Collection="/Game/City/Player/MPC_City.MPC_City", ParameterName="Crowd")
wire("crowd", "setcrowd", "ParameterValue")
then("sun", "GameplayStatics.GetActorOfClass")
let("sun", ActorClass="/Script/Engine.DirectionalLight")
node("sunday", KM + "SelectRotator")
let("sunday", A="3.4,-28,0", B="-38,-34,0")
wire("dusk", "sunday", "bPickA", "Dusk")
then("setsun", "Actor.K2_SetActorRotation")
wire("sun", "setsun", "self")
wire("sunday", "setsun", "NewRotation")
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
EAL.save_loaded_asset(mode)
settings.set_editor_property("default_game_mode", mode.generated_class())
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.PlayerStart):
        a.set_actor_location(unreal.Vector(3400, 620, 150), False, False)
        a.set_actor_rotation(unreal.Rotator(roll=0, pitch=0, yaw=-4), False)
"walker built, compiler said %s | saved %s" % (msgs or "clean", unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
