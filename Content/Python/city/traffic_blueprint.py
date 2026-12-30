"""Build BP_TrafficCar: drives along Points, looking up how far it is at each second in Dist (see Tools/city/traffic.py)."""
import unreal

EAL, BT = unreal.EditorAssetLibrary, unreal.BlueprintToolset
P = "/Game/City/BP_TrafficCar"
if EAL.does_asset_exist(P):
    EAL.delete_asset(P)
bp = BT.create("/Game/City", "BP_TrafficCar", unreal.Actor)
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary


def add(cls, name, parent):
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
mh, mover = add(unreal.SceneComponent, "Mover", rh)
ch, car = add(unreal.StaticMeshComponent, "Car", mh)
for c in (root, spline, mover, car):
    c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
car.set_collision_profile_name("BlockAllDynamic")
car.set_editor_property("ld_max_draw_distance", 22000.0)
for v, k in {"Points": "Array of Vector Structure", "Dist": "Array of Float", "Period": "Float", "Offset": "Float", "Moving": "Float", "Mesh": "StaticMesh Object Reference", "Place": "Transform"}.items():
    BT.add_variable(bp, v, k)
    unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, v, True)
BT.compile_blueprint(bp)
g = BT.get_graph(bp, "EventGraph")
made = {}


OWNER = {"SetSplinePoints": "SplineComponent", "SetClosedLoop": "SplineComponent", "SetSkinnedAssetAndUpdate": "SkinnedMeshComponent", "OverrideAnimationData": "SkeletalMeshComponent",
         "SetStaticMesh": "StaticMeshComponent", "K2_SetRelativeTransform": "SceneComponent",
         "GetGameTimeInSeconds": "KismetSystemLibrary", "Array_Get": "KismetArrayLibrary", "SetVisibility": "SceneComponent", "GetSplineLength": "SplineComponent", "GetTransformAtDistanceAlongSpline": "SplineComponent", "K2_SetWorldTransform": "SceneComponent"}


def ref(q, want):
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


def wire(a, an, b, bn):
    BT.connect_pins(pin(a, an, True), pin(b, bn, False))


def var(key, name, x, y):
    node(key, name, "get self." + name, x, y)


made["tick"] = BT.add_event(bp, "ReceiveTick", unreal.IntPoint(0, 0))
M = [("time", "GetGameTimeInSeconds"), ("add", "Add_DoubleDouble"), ("mod", "Percent_FloatFloat"), ("half", "Multiply_DoubleDouble"), ("floor", "FFloor"), ("frac", "Fraction"),
     ("next", "Add_IntInt"), ("g0", "Array_Get"), ("g1", "Array_Get"), ("lerp", "Lerp"), ("less", "Less_DoubleDouble"), ("at", "GetTransformAtDistanceAlongSpline"), ("set", "K2_SetWorldTransform"), ("vis", "SetVisibility")]
for i, (k, fn) in enumerate(M):
    node(k, fn, fn, 200 * i, 250 if k not in ("set", "vis") else 0)
for i, v in enumerate(("Offset", "Period", "Dist", "Moving", "Route", "Mover", "Car")):
    var("v" + v, v, 200 * i, 600)
wire("time", "ReturnValue", "add", "A")
wire("vOffset", "Offset", "add", "B")
wire("add", "ReturnValue", "mod", "A")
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
wire("lerp", "ReturnValue", "at", "Distance")
BT.set_pin_value(pin("at", "CoordinateSpace", False), "World")
wire("vMover", "Mover", "set", "self")
wire("at", "ReturnValue", "set", "NewTransform")
wire("mod", "ReturnValue", "less", "A")
wire("vMoving", "Moving", "less", "B")
wire("vCar", "Car", "vis", "self")
wire("less", "ReturnValue", "vis", "NewVisibility")
wire("tick", "then", "set", "execute")
wire("set", "then", "vis", "execute")
made["begin"] = BT.add_event(bp, "ReceiveBeginPlay", unreal.IntPoint(0, 900))
last, x = "begin", 300
for i, (fn, comp, pins) in enumerate((("SetSplinePoints", "Route", {"Points": "Points", "CoordinateSpace": "=World"}), ("SetStaticMesh", "Car", {"NewMesh": "Mesh"}),
                                      ("K2_SetRelativeTransform", "Car", {"NewTransform": "Place"}))):
    k = "b%d" % i
    node(k, fn, fn, x, 900)
    var(k + "c", comp, x - 200, 1100)
    wire(k + "c", comp, k, "self")
    for j, (pn, val) in enumerate(pins.items()):
        if val.startswith("="):
            BT.set_pin_value(pin(k, pn, False), val[1:])
        else:
            var(k + pn, val, x - 200, 1180 + 80 * j)
            wire(k + pn, val, k, pn)
    wire(last, "then", k, "execute")
    last, x = k, x + 420
msgs = BT.compile_blueprint(bp)
EAL.save_loaded_asset(bp)
"built %s, compiler said: %s" % (P, list(msgs) or "clean")
