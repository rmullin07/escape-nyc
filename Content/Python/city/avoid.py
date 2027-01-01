"""People look where they go: they step aside for each other and for the player, slow down, wait, and set off again.
Used by mover_blueprint.py and traffic_blueprint.py; it replaced step_aside.py, which only knew the player.

A person's place comes from the clock, so waiting means falling behind it (Lag), and stepping aside is a shift to the right or left of
the planned line. They see each other 5 to 6 m ahead and ease over like something on a soft spring, never at a fixed speed; a shoulder turns
as they pass, they slow a little, then drift back. If two do brush, each gives way at once, and close to the player some of them stop for a
moment, turn to the other and lift a hand (people_bump.py). The player counts as one more person in all of this. Within 34 m of the player's eyes everybody has a body others can feel (a capsule of type Pawn) and looks ahead about five
times a second with one sphere trace. Tools/city/watch_crowd.py plays the same rule on paper to count how often people still meet.

    Side    where on the lane this one walks            Wide   half the extra width of a couple or a dog
    Mid     from the first person to the middle         Restless   how likely, at each look, to stop and look around
"""
import unreal

BT, KM, KS = unreal.BlueprintToolset, "KismetMathLibrary.", "KismetSystemLibrary."
NEAR, ROOM, SPRING = 3400.0, 78.0, 3.4                            # how far from the eyes; centimetres kept between two people's middles
VARS = {"Side": "Float", "Wide": "Float", "Mid": "Float", "Restless": "Float"}
OWN = {"Shift": "Float", "Goal": "Float", "Held": "Float", "Brake": "Float", "Lag": "Float", "LookAt": "Float", "Till": "Float", "Pause": "Float", "Legs": "Float", "Slide": "Float", "Twist": "Float", "TwistTo": "Float", "Sorry": "Float", "Calm": "Float", "Hand": "Float", "Firm": "Boolean", "Posed": "Boolean", "CalmAt": "Float", "FarNow": "Float", "Went": "Float", "Spot": "Transform",
       "Here": "Vector Structure", "Ahead": "Vector Structure", "Right": "Vector Structure"}


def prepare(bp, has):
    for v, k in list(VARS.items()) + list(OWN.items()):
        if not has(v):
            BT.add_variable(bp, v, k)
        if v in VARS:
            unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, v, True)


def bodies(add, mover, names=("Block",)):
    """The capsules others feel. They answer to people and to the player only."""
    for n in names:
        h, c = add(unreal.CapsuleComponent, n, mover)
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("capsule_radius", 21.0)
        c.set_editor_property("capsule_half_height", 86.0)
        c.set_editor_property("relative_location", unreal.Vector(0, 0, 88))
        c.set_editor_property("generate_overlap_events", False)
        c.set_collision_object_type(unreal.CollisionChannel.ECC_PAWN)
        c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
        c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)


def keep(node, wire, enter):
    """A pure node is worked out again for everyone who asks. The place on the route costs most and was asked for a dozen times a tick, so it
    is stored first: goes after the node enter, takes "at" and "eye", gives "loc" and "far". Goes on at "keepfar"."""
    node("keepspot", "set self.Spot")
    wire("at", "ReturnValue", "keepspot", "Spot")
    wire(enter, "then", "keepspot", "execute")
    node("spot", "get self.Spot")
    wire("spot", "Spot", "loc", "InTransform")
    node("far0", "KismetMathLibrary.Vector_Distance")
    wire("loc", "Location", "far0", "V1")
    wire("eye", "ReturnValue", "far0", "V2")
    node("keepfar", "set self.FarNow")
    wire("far0", "ReturnValue", "keepfar", "FarNow")
    wire("keepspot", "then", "keepfar", "execute")
    node("farnow", "get self.FarNow")
    wire("farnow", "FarNow", "far", "A")


def wake(node, wire, setpin, after):
    """When a block streams in, dozens would think for the first time in the same frame. Each waits a moment of its own first. after: (node, exit)
    of everything that ends the start-up."""
    node("asleep", "Actor.SetActorTickEnabled")
    setpin("asleep", "Enabled", "false")
    for a, out in after:
        wire(a, out, "asleep", "execute")
    node("nap", "KismetMathLibrary.RandomFloatInRange")
    setpin("nap", "Min", "0.0")
    setpin("nap", "Max", "0.6")
    node("napping", "KismetSystemLibrary.Delay")
    wire("nap", "ReturnValue", "napping", "Duration")
    wire("asleep", "then", "napping", "execute")
    node("awake", "Actor.SetActorTickEnabled")
    setpin("awake", "Enabled", "true")
    wire("napping", "then", "awake", "execute")


def join(g, made, pin, wire, mover, figures, blocks=("Block",), clock=False, legs=None):
    """Goes between the nodes "keepfar" and "slow", around "set": everything is worked out first and the body moved once. Needs "loc", "eye", "far", "shown", "time" and "tick". figures: the walking bodies, each with the names of
    its blend (standing to walking), and its pace. legs: a node that says whether the plan has this one walking now.
    clock: this one has to keep an appointment with a traffic light, so it makes up lost time."""
    n, later, R, last = [0], [], "ReturnValue", ["keepfar", "then"]

    def node(key, fn, **v):
        made[key] = BT.create_node(g, "|IfThenElse" if fn == "Branch" else fn if "." in fn or fn[0] == "|" or " " in fn else KM + fn, unreal.IntPoint(1200 + 220 * (n[0] % 14), 3600 + 200 * (n[0] // 14)))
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
        k = "av_%s%d" % (name, n[0])
        node(k, "self." + name)
        return k, name

    def do(key, fn, **v):
        node(key, fn, **v)
        wire(last[0], last[1], key, "execute")
        last[:] = [key, "then"]
        return key

    def put(name, value):
        return do("av_set%s%d" % (name, n[0]), "set self." + name, **{name: value})
    dt = ("tick", "DeltaSeconds")
    node("av_close0", "Less_DoubleDouble", A="far", B=NEAR)
    node("av_close", "BooleanAND", A="av_close0", B="shown")
    node("av_new", "BooleanXOR", A="av_close", B=get("Firm"))
    do("av_ifnew", "Branch", Condition="av_new")
    put("Firm", "av_close")
    do("av_iffirm", "Branch", Condition=get("Firm"))
    for on in (True, False):
        last[:] = ["av_iffirm", "then" if on else "else"]
        for b in blocks:
            do("av_%s%d" % (b, on), "PrimitiveComponent.SetCollisionEnabled", self=get(b), NewType="QueryOnly" if on else "NoCollision")
    ends = [("av_ifnew", "else"), ("av_%s1" % blocks[-1], "then"), ("av_%s0" % blocks[-1], "then")]
    node("av_near", "Branch", Condition=get("Firm"))
    for e in ends:
        wire(e[0], e[1], "av_near", "execute")
    # move towards the goal, brake or set off, fall behind the clock
    last[:] = ["av_near", "then"]
    put("Here", ("loc", "Location"))
    put("Ahead", node("av_f", "GetForwardVector", InRot=("loc", "Rotation")))
    put("Right", node("av_r", "GetRightVector", InRot=("loc", "Rotation")))
    node("av_dt", "FMin", A=dt, B=.1)
    node("av_d", "Subtract_DoubleDouble", A=get("Goal"), B=get("Shift"))
    node("av_k0", "Multiply_DoubleDouble", A="av_d", B=SPRING ** 2)
    node("av_k1", "Multiply_DoubleDouble", A=get("Slide"), B=2 * SPRING)
    node("av_k2", "Subtract_DoubleDouble", A="av_k0", B="av_k1")
    node("av_k3", "Multiply_DoubleDouble", A="av_k2", B="av_dt")
    node("av_k4", "Add_DoubleDouble", A=get("Slide"), B="av_k3")
    put("Slide", node("av_sl", "FClamp", Value="av_k4", Min=-100.0, Max=100.0))
    node("av_k5", "Multiply_DoubleDouble", A=get("Slide"), B="av_dt")
    put("Shift", node("av_k6", "Add_DoubleDouble", A=get("Shift"), B="av_k5"))
    node("av_sorry", "Less_DoubleDouble", A="time", B=get("Sorry"))
    node("av_brk", "SelectFloat", A=1.0, B=get("Brake"), bPickA="av_sorry")
    put("Held", node("av_h", "FInterpTo", Current=get("Held"), Target="av_brk", DeltaTime=dt, InterpSpeed=4.5))
    node("av_tw0", "SelectFloat", A=2.0, B=1.0, bPickA="av_sorry")
    node("av_tw1", "Multiply_DoubleDouble", A=get("TwistTo"), B="av_tw0")
    put("Twist", node("av_tw2", "FInterpTo", Current=get("Twist"), Target="av_tw1", DeltaTime=dt, InterpSpeed=5.0))
    node("av_hd0", "SelectFloat", A=1.0, B=0.0, bPickA="av_sorry")
    put("Hand", node("av_hd1", "FInterpTo_Constant", Current=get("Hand"), Target="av_hd0", DeltaTime=dt, InterpSpeed=3.0))
    node("av_l0", "Multiply_DoubleDouble", A=get("Held"), B=dt)
    node("av_l1", "Add_DoubleDouble", A=get("Lag"), B="av_l0")
    put("Lag", node("av_l2", "FMax", A="av_l1", B=0.0))
    node("av_go0", "Subtract_DoubleDouble", A=1.0, B=get("Held"))
    node("av_go4", "Subtract_DoubleDouble", A="av_go0", B=get("Hand"))
    node("av_go1", "FClamp", Value="av_go4", Min=-1.0, Max=1.0)
    # everybody: off the middle of the lane by their own bit
    wire(last[0], last[1], "set", "execute")
    wire("av_near", "else", "set", "execute")
    node("av_o0", "Add_DoubleDouble", A=get("Side"), B=get("Shift"))
    node("av_o1", "SelectFloat", A="av_o0", B=get("Side"), bPickA=get("Firm"))
    node("av_rt", "GetRightVector", InRot=("loc", "Rotation"))
    node("av_o", "Multiply_VectorFloat", A="av_rt", B="av_o1")
    node("av_at", "Add_VectorVector", A=("loc", "Location"), B="av_o")
    node("av_y0", "Multiply_DoubleDouble", A=get("Slide"), B=.24)
    node("av_y2", "Add_DoubleDouble", A="av_y0", B=get("Twist"))
    node("av_y1", "SelectFloat", A="av_y2", B=0.0, bPickA=get("Firm"))
    node("av_y", "MakeRotator", Roll=0.0, Pitch=0.0, Yaw="av_y1")
    node("av_rot", "ComposeRotators", A=("loc", "Rotation"), B="av_y")
    node("av_whole", "MakeTransform", Location="av_at", Rotation="av_rot", Scale="1.0,1.0,1.0")
    wire("av_whole", R, "set", "NewTransform")
    last[:] = ["set", "then"]
    if not legs:                                     # far away nobody changes their step
        node("av_pose0", "BooleanOR", A=get("Firm"), B=get("Posed"))
        do("av_ifpose", "Branch", Condition="av_pose0")
        wire("av_ifpose", "else", "slow", "execute")
    go = node("av_go2", "SelectFloat", A="av_go1", B=1.0, bPickA=get("Firm"))
    if legs:
        node("av_leg0", "SelectFloat", A=1.0, B=0.0, bPickA=legs)
        put("Legs", node("av_leg1", "FInterpTo_Constant", Current=get("Legs"), Target="av_leg0", DeltaTime=dt, InterpSpeed=2.6))
        go = node("av_go3", "Multiply_DoubleDouble", A="av_go2", B=get("Legs"))
    node("av_go", "MakeVector", X=go, Y=0.0, Z=0.0)
    open_ends = []
    for f, blend, rate in figures:
        node("av_any_" + f, "SkeletalMeshComponent.GetAnimInstance", self=get(f))
        do("av_if_" + f, "cast AnimSingleNodeInstance", Object="av_any_" + f)
        one = ("av_if_" + f, "AsAnimSingleNodeInstance")
        for e in open_ends:
            wire(e[0], e[1], "av_if_" + f, "execute")
        open_ends = []
        do("av_pose_" + f, "AnimSingleNodeInstance.SetBlendSpacePosition", self=one, InPosition="av_go")
        # somebody placed before the blends were made has only a walk: that one stands still in the step
        node("av_new_" + f, KS + "IsValid", Object=get(blend))
        node("av_r0_" + f, "Multiply_DoubleDouble", A=go, B=get(rate))
        node("av_r1_" + f, "SelectFloat", A=get(rate), B="av_r0_" + f, bPickA="av_new_" + f)
        do("av_rate_" + f, "AnimSingleNodeInstance.SetPlayRate", self=one, InPlayRate="av_r1_" + f)
        open_ends.append(("av_if_" + f, "CastFailed"))
    p = put("Posed", get("Firm"))
    for e in open_ends:
        wire(e[0], e[1], p, "execute")
    open_ends = []
    # look ahead, each at their own moments
    node("av_due0", "Greater_DoubleDouble", A="time", B=get("LookAt"))
    node("av_due", "BooleanAND", A="av_due0", B=get("Firm"))
    do("av_ifdue", "Branch", Condition="av_due")
    for e in open_ends:
        wire(e[0], e[1], "av_ifdue", "execute")
    wire("av_ifdue", "else", "slow", "execute")
    node("av_fine", "Less_DoubleDouble", A="far", B=1900.0)
    node("av_w0", "SelectFloat", A=.17, B=.42, bPickA="av_fine")
    node("av_w1", "RandomFloatInRange", Min=.8, Max=1.2)
    node("av_w2", "Multiply_DoubleDouble", A="av_w0", B="av_w1")
    put("LookAt", node("av_w3", "Add_DoubleDouble", A="time", B="av_w2"))
    node("av_m0", "Add_DoubleDouble", A="av_o0", B=get("Mid"))
    node("av_m1", "Multiply_VectorFloat", A=get("Right"), B="av_m0")
    node("av_m2", "Add_VectorVector", A=get("Here"), B="av_m1")
    node("av_up", "MakeVector", X=0.0, Y=0.0, Z=92.0)
    node("av_mid", "Add_VectorVector", A="av_m2", B="av_up")                      # the middle of this person or couple, at the height of the belt
    node("av_rad", "Add_DoubleDouble", A=31.0, B=get("Wide"))
    node("av_e1", "Multiply_VectorFloat", A=get("Ahead"), B=570.0)
    node("av_end", "Add_VectorVector", A="av_mid", B="av_e1")
    node("av_people", "|MakeArray", **{"[0]": "ObjectTypeQuery3"})
    do("av_look", KS + "SphereTraceSingleForObjects", Start="av_mid", End="av_end", Radius="av_rad", ObjectTypes=("av_people", "Array"), bTraceComplex="false", bIgnoreSelf="true")
    do("av_ifhit", "Branch", Condition="av_look")
    node("av_hit", "GameplayStatics.BreakHitResult", Hit=("av_look", "OutHit"))
    node("av_who", "SceneComponent.K2_GetComponentLocation", self=("av_hit", "HitComponent"))
    node("av_rel", "Subtract_VectorVector", A="av_who", B="av_mid")
    node("av_s", "Dot_VectorVector", A="av_rel", B=get("Right"))
    node("av_a", "Dot_VectorVector", A="av_rel", B=get("Ahead"))
    node("av_sabs", "Abs", A="av_s")
    node("av_isr", "GreaterEqual_DoubleDouble", A="av_s", B=0.0)
    node("av_sgn", "SelectFloat", A=-1.0, B=1.0, bPickA="av_isr")
    node("av_need", "Add_DoubleDouble", A=ROOM, B=get("Wide"))
    node("av_n1", "Subtract_DoubleDouble", A="av_need", B="av_sabs")
    node("av_n2", "Add_DoubleDouble", A="av_need", B="av_sabs")
    # is there a wall, a tree or a parked car on that side? then the other side
    node("av_t0", "Add_DoubleDouble", A="av_n1", B="av_rad")
    node("av_t1", "Multiply_DoubleDouble", A="av_t0", B="av_sgn")
    node("av_t2", "Multiply_VectorFloat", A=get("Right"), B="av_t1")
    node("av_t3", "Add_VectorVector", A="av_mid", B="av_t2")
    node("av_things", "|MakeArray", **{"[0]": "ObjectTypeQuery1"})
    do("av_wall", KS + "LineTraceSingleForObjects", Start="av_mid", End="av_t3", ObjectTypes=("av_things", "Array"), bTraceComplex="false", bIgnoreSelf="true")
    node("av_g1", "Multiply_DoubleDouble", A="av_n1", B="av_sgn")
    node("av_g2", "Multiply_DoubleDouble", A="av_n2", B="av_sgn")
    node("av_g3", "Multiply_DoubleDouble", A="av_g2", B=-1.0)
    node("av_g4", "SelectFloat", A="av_g3", B="av_g1", bPickA="av_wall")
    node("av_g5", "Add_DoubleDouble", A=get("Shift"), B="av_g4")
    put("Goal", node("av_g", "FClamp", Value="av_g5", Min=-130.0, Max=130.0))
    put("Till", node("av_tl", "Add_DoubleDouble", A="time", B=1.2))
    # someone already clear to the side slows nobody down, and of two side by side neither waits
    node("av_o3", "MapRangeClamped", Value="av_n1", InRangeA=0.0, InRangeB=45.0, OutRangeA=0.0, OutRangeB=1.0)
    node("av_b0", "MapRangeClamped", Value="av_a", InRangeA=70.0, InRangeB=240.0, OutRangeA=1.0, OutRangeB=0.0)
    node("av_b1", "Multiply_DoubleDouble", A="av_b0", B="av_o3")
    node("av_side", "Less_DoubleDouble", A="av_a", B=12.0)
    put("Brake", node("av_b", "SelectFloat", A=0.0, B="av_b1", bPickA="av_side"))
    # the shoulder nearest to the other one goes back
    node("av_q0", "MapRangeClamped", Value="av_a", InRangeA=60.0, InRangeB=260.0, OutRangeA=-26.0, OutRangeB=0.0)
    put("TwistTo", node("av_q1", "Multiply_DoubleDouble", A="av_q0", B="av_sgn"))
    if not clock:                                    # nobody stops for this in the road
        node("av_c0", "VSizeXY", A="av_rel")
        node("av_c1", "Add_DoubleDouble", A=50.0, B=get("Wide"))
        node("av_c2", "Less_DoubleDouble", A="av_c0", B="av_c1")
        node("av_c3", "Greater_DoubleDouble", A="time", B=get("Calm"))
        node("av_c4", "BooleanAND", A="av_c2", B="av_c3")
        node("av_c5", "BooleanAND", A="av_c4", B="av_fine")
        do("av_ifbump", "Branch", Condition="av_c5")
        wire("av_ifbump", "else", "slow", "execute")
        put("Calm", node("av_c6", "Add_DoubleDouble", A="time", B=9.0))
        node("av_c7", "RandomFloatInRange", Min=-1.0, Max=1.6)              # not everybody makes something of it
        put("Sorry", node("av_c8", "Add_DoubleDouble", A="time", B="av_c7"))
    wire(last[0], last[1], "slow", "execute")
    # nobody in the way: back to the line after a moment, now and then a stop to look around
    last[:] = ["av_ifhit", "else"]
    put("TwistTo", 0.0)
    node("av_r0", "RandomFloatInRange", Min=0.0, Max=1.0)
    node("av_r1", "Less_DoubleDouble", A="av_r0", B=get("Restless"))
    do("av_ifstop", "Branch", Condition="av_r1")
    node("av_p0", "RandomFloatInRange", Min=3.0, Max=9.0)
    put("Pause", node("av_p1", "Add_DoubleDouble", A="time", B="av_p0"))
    node("av_still", "Less_DoubleDouble", A="time", B=get("Pause"))
    node("av_lateq", "Greater_DoubleDouble", A=get("Lag"), B=.05)
    node("av_hurry", "SelectFloat", A=-.2 if clock else 0.0, B=0.0, bPickA="av_lateq")
    node("av_b2", "SelectFloat", A=1.0, B="av_hurry", bPickA="av_still")
    k = put("Brake", "av_b2")
    wire("av_ifstop", "else", k, "execute")
    node("av_back", "Greater_DoubleDouble", A="time", B=get("Till"))
    do("av_ifback", "Branch", Condition="av_back")
    put("Goal", 0.0)
    wire(last[0], last[1], "slow", "execute")
    wire("av_ifback", "else", "slow", "execute")
    for key, q, x in later:
        BT.set_pin_value(pin(key, q, False), x)
