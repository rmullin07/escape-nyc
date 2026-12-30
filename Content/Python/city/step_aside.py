"""People walk round the player instead of through them. Used by mover_blueprint.py and traffic_blueprint.py.

Only within 6 m of the player's eyes: the body eases sideways, away from the player, until there is
room to pass, and drifts back to its own line afterwards. The route itself never changes.
"""
import unreal

BT = unreal.BlueprintToolset
ROOM = 90.0                                          # centimetres between the player and the line a person walks


def prepare(bp, has):
    if not has("Shift"):
        BT.add_variable(bp, "Shift", "Float")


def join(g, made, pin, wire, mover):
    """Goes between the nodes "set" (new place) and "slow". Needs "loc", "eye", "far" and "tick" to exist."""
    n, later = [0], []                               # some nodes take a number only after they are wired

    def node(key, fn, **v):
        name = "|IfThenElse" if fn == "Branch" else fn if "." in fn else "KismetMathLibrary." + fn
        made[key] = BT.create_node(g, name, unreal.IntPoint(1200 + 220 * (n[0] % 10), 1500 + 200 * (n[0] // 10)))
        n[0] += 1
        later.extend((key, q, x) for q, x in v.items())
    R = "ReturnValue"
    node("sa_close", "Less_DoubleDouble", B=600.0)
    wire("far", R, "sa_close", "A")
    node("sa_if", "Branch")
    wire("sa_close", R, "sa_if", "Condition")
    node("sa_from", "Subtract_VectorVector")
    wire("loc", "Location", "sa_from", "A")
    wire("eye", R, "sa_from", "B")
    for k, fn in (("sa_right", "GetRightVector"), ("sa_ahead", "GetForwardVector")):
        node(k, fn)
        wire("loc", "Rotation", k, "InRot")
    for k, axis in (("sa_side", "sa_right"), ("sa_along", "sa_ahead")):
        node(k, "Dot_VectorVector")
        wire("sa_from", R, k, "A")
        wire(axis, R, k, "B")
        node(k + "abs", "Abs")
        wire(k, R, k + "abs", "A")
    node("sa_gap", "MapRangeClamped", InRangeA=0.0, InRangeB=ROOM, OutRangeA=ROOM, OutRangeB=0.0)
    wire("sa_sideabs", R, "sa_gap", "Value")
    node("sa_when", "MapRangeClamped", InRangeA=80.0, InRangeB=380.0, OutRangeA=1.0, OutRangeB=0.0)
    wire("sa_alongabs", R, "sa_when", "Value")
    node("sa_want", "Multiply_DoubleDouble")
    wire("sa_gap", R, "sa_want", "A")
    wire("sa_when", R, "sa_want", "B")
    node("sa_minus", "Multiply_DoubleDouble", B=-1.0)
    wire("sa_want", R, "sa_minus", "A")
    node("sa_isright", "GreaterEqual_DoubleDouble", B=0.0)
    wire("sa_side", R, "sa_isright", "A")
    node("sa_goal", "SelectFloat")
    wire("sa_want", R, "sa_goal", "A")
    wire("sa_minus", R, "sa_goal", "B")
    wire("sa_isright", R, "sa_goal", "bPickA")
    node("sa_was", "self.Shift")
    node("sa_ease", "FInterpTo", InterpSpeed=5.0)
    wire("sa_was", "Shift", "sa_ease", "Current")
    wire("sa_goal", R, "sa_ease", "Target")
    wire("tick", "DeltaSeconds", "sa_ease", "DeltaTime")
    node("sa_keep", "set self.Shift")
    wire("sa_ease", R, "sa_keep", "Shift")
    node("sa_now", "self.Shift")
    node("sa_step", "Multiply_VectorFloat")
    wire("sa_right", R, "sa_step", "A")
    wire("sa_now", "Shift", "sa_step", "B")
    node("sa_move", "SceneComponent.K2_AddWorldOffset")
    wire(mover, "Mover", "sa_move", "self")
    wire("sa_step", R, "sa_move", "DeltaLocation")
    wire("set", "then", "sa_if", "execute")
    wire("sa_if", "then", "sa_keep", "execute")
    wire("sa_keep", "then", "sa_move", "execute")
    wire("sa_move", "then", "slow", "execute")
    wire("sa_if", "else", "slow", "execute")
    for key, q, x in later:
        BT.set_pin_value(pin(key, q, False), str(x))
