"""Moving cars notice the player: they brake, wait, sound the horn, and make up the lost time afterwards. Used by traffic_blueprint.py.

A car's place is looked up from the clock, so waiting means falling behind the clock: Held is how firmly it brakes (0 driving, 1 standing,
a little below 0 while it catches up) and Lag how many seconds it is behind. Only cars within 90 m of the player's eyes look ahead. They see
the player, the car the player drives, and each other once standing: a standing car changes its collision type to Vehicle, so those behind
it stop too, while ordinary traffic, which the plan already keeps apart, costs nothing.
"""
import unreal

BT, KM = unreal.BlueprintToolset, "KismetMathLibrary."
NEAR, GAP, TIME = 9000.0, 330.0, .8                  # how near the camera; room kept in front; seconds of driving it looks ahead


def prepare(bp, has):
    for v, k in (("Lag", "Float"), ("Held", "Float"), ("HornAt", "Float"), ("Standing", "Boolean"), ("FarNow", "Float"), ("Spot", "Transform"), ("Went", "Float")):
        if not has(v):
            BT.add_variable(bp, v, k)


def join(g, made, pin, wire, horn):
    """Goes between the nodes "set" and "slow". Needs "far", "loc", "g0", "g1", "less", "shown", "time" and "tick"."""
    n, later, R = [0], [], "ReturnValue"

    def node(key, fn, **v):
        made[key] = BT.create_node(g, "|IfThenElse" if fn == "Branch" else fn if "." in fn or fn[0] == "|" else KM + fn, unreal.IntPoint(1200 + 220 * (n[0] % 12), 2600 + 200 * (n[0] // 12)))
        n[0] += 1
        for q, x in v.items():
            if isinstance(x, tuple):
                wire(x[0], x[1], key, q)
            elif isinstance(x, str) and x in made:
                wire(x, R, key, q)
            else:
                later.append((key, q, str(x)))
        return key

    def get(name):
        k = "gw_%s%d" % (name, n[0])
        node(k, "self." + name)
        return k, name
    node("gw_close", "Less_DoubleDouble", A="far", B=NEAR)
    node("gw_there", "BooleanAND", A="gw_close", B="shown")
    node("gw_live", "BooleanAND", A="gw_there", B="less")
    # a free road is looked at eight times a second, each car at its own moment; once something is in the way, every frame
    node("gw_beat0", "Multiply_DoubleDouble", A="time", B=8.0)
    node("gw_beat1", "Multiply_DoubleDouble", A=get("Offset"), B=.37)
    node("gw_beat2", "Add_DoubleDouble", A="gw_beat0", B="gw_beat1")
    node("gw_beat", "Fraction", A="gw_beat2")
    node("gw_share", "Multiply_DoubleDouble", A=("tick", "DeltaSeconds"), B=8.0)
    node("gw_turn", "Less_DoubleDouble", A="gw_beat", B="gw_share")
    node("gw_calm", "NearlyEqual_FloatFloat", A=get("Held"), B=0.0, ErrorTolerance=.0001)
    node("gw_busy", "Not_PreBool", A="gw_calm")
    node("gw_look_now", "BooleanOR", A="gw_turn", B="gw_busy")
    node("gw_go_on", "BooleanAND", A="gw_live", B="gw_look_now")
    node("gw_if", "Branch", Condition="gw_go_on")
    node("gw_step", "Subtract_DoubleDouble", A=("g1", "Item"), B=("g0", "Item"))
    node("gw_speed", "Multiply_DoubleDouble", A="gw_step", B=2.0 * TIME)
    car = get("Car")
    node("gw_size", "KismetSystemLibrary.GetComponentBounds", Component=car)
    node("gw_reach0", "Add_DoubleDouble", A="gw_speed", B=GAP)
    node("gw_reach", "Add_DoubleDouble", A="gw_reach0", B=("gw_size", "SphereRadius"))
    node("gw_ahead", "GetForwardVector", InRot=("loc", "Rotation"))
    node("gw_go", "Multiply_VectorFloat", A="gw_ahead", B="gw_reach")
    node("gw_up", "MakeVector", X=0.0, Y=0.0, Z=75.0)
    node("gw_from", "Add_VectorVector", A=("loc", "Location"), B="gw_up")
    node("gw_to", "Add_VectorVector", A="gw_from", B="gw_go")
    node("gw_box", "MakeVector", X=20.0, Y=88.0, Z=40.0)
    for i, kind in enumerate((3, 5)):                # people on foot, then vehicles: the array node takes one entry
        node("gw_type_%d" % kind, "|MakeArray", **{"[0]": "ObjectTypeQuery%d" % kind})
        node("gw_look%d" % i, "KismetSystemLibrary.BoxTraceSingleForObjects", Start="gw_from", End="gw_to", HalfSize="gw_box", Orientation=("loc", "Rotation"), ObjectTypes=("gw_type_%d" % kind, "Array"), bIgnoreSelf="true")
    node("gw_seen", "BooleanOR", A="gw_look0", B="gw_look1")
    node("gw_late", "Greater_DoubleDouble", A=get("Lag"), B=.05)
    node("gw_hurry", "SelectFloat", A=-.18, B=0.0, bPickA="gw_late")
    node("gw_goal", "SelectFloat", A=1.0, B="gw_hurry", bPickA="gw_seen")
    node("gw_brake", "FInterpTo_Constant", Current=get("Held"), Target="gw_goal", DeltaTime=("tick", "DeltaSeconds"), InterpSpeed=1.2)
    node("gw_held", "set self.Held", Held="gw_brake")
    node("gw_lose", "Multiply_DoubleDouble", A="gw_brake", B=("tick", "DeltaSeconds"))
    node("gw_sum", "Add_DoubleDouble", A=get("Lag"), B="gw_lose")
    node("gw_lagv", "FMax", A="gw_sum", B=0.0)
    node("gw_lag", "set self.Lag", Lag="gw_lagv")
    node("gw_stands", "Greater_DoubleDouble", A="gw_brake", B=.5)
    node("gw_change", "BooleanXOR", A="gw_stands", B=get("Standing"))
    node("gw_ifchange", "Branch", Condition="gw_change")
    node("gw_stand", "set self.Standing", Standing="gw_stands")
    node("gw_ifstands", "Branch", Condition="gw_stands")
    node("gw_type1", "PrimitiveComponent.SetCollisionObjectType", self=car, Channel="ECC_Vehicle")
    node("gw_type0", "PrimitiveComponent.SetCollisionObjectType", self=car, Channel="ECC_WorldDynamic")
    # the horn: after a moment of patience, then now and again
    node("gw_wait", "RandomFloatInRange", Min=1.4, Max=6.0)
    node("gw_next", "Add_DoubleDouble", A="time", B="gw_wait")
    node("gw_ifblock", "Branch", Condition="gw_stands")
    node("gw_due", "Greater_DoubleDouble", A="time", B=get("HornAt"))
    node("gw_ifdue", "Branch", Condition="gw_due")
    node("gw_again", "RandomFloatInRange", Min=4.0, Max=13.0)
    node("gw_then", "Add_DoubleDouble", A="time", B="gw_again")
    node("gw_pitch", "RandomFloatInRange", Min=.86, Max=1.14)
    node("gw_honk", "GameplayStatics.PlaySoundAtLocation", Sound=horn, Location=("loc", "Location"), VolumeMultiplier=.6, PitchMultiplier="gw_pitch", AttenuationSettings="/Game/City/Sound/ATT_engine.ATT_engine")
    node("gw_horn1", "set self.HornAt", HornAt="gw_then")
    node("gw_horn0", "set self.HornAt", HornAt="gw_next")
    for a, out, b in (("set", "then", "gw_if"), ("gw_if", "then", "gw_look0"), ("gw_if", "else", "slow"), ("gw_look0", "then", "gw_look1"), ("gw_look1", "then", "gw_held"), ("gw_held", "then", "gw_lag"), ("gw_lag", "then", "gw_ifchange"),
                      ("gw_ifchange", "then", "gw_stand"), ("gw_stand", "then", "gw_ifstands"), ("gw_ifstands", "then", "gw_type1"), ("gw_ifstands", "else", "gw_type0"), ("gw_type1", "then", "gw_ifblock"),
                      ("gw_type0", "then", "gw_ifblock"), ("gw_ifchange", "else", "gw_ifblock"), ("gw_ifblock", "then", "gw_ifdue"), ("gw_ifdue", "then", "gw_honk"), ("gw_honk", "then", "gw_horn1"),
                      ("gw_horn1", "then", "slow"), ("gw_ifdue", "else", "slow"), ("gw_ifblock", "else", "gw_horn0"), ("gw_horn0", "then", "slow")):
        wire(a, out, b, "execute")
    for key, q, x in later:
        BT.set_pin_value(pin(key, q, False), x)
    return [k for k in made if k.startswith("gw_")]
