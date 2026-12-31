"""BP_Stage, BP_StageLight and BP_StageFolk: pieces, fires and people that come and go with the shared number Collapse.

Each has a moment From and a moment To. It looks once a second, and changes only when the player is far off or has turned
away, so the street is different when you look back but nothing pops up in front of you. Jump = 1 (the test keys) changes all at once.
"""
import importlib
import unreal
from city import bpkit
importlib.reload(bpkit)
from city.bpkit import BT, KM, KS, GS, Kit, EAL

P = "/Game/City/Collapse"
said = []


def build(name, sort):
    k = Kit(P, name, unreal.Actor)
    root = k.part("Base", unreal.SceneComponent)
    root.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE if sort != "part" else unreal.ComponentMobility.STATIC)
    if sort == "light":
        k.part("Glow", unreal.PointLightComponent, "Base", mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.LUMENS, intensity=5000.0, attenuation_radius=900.0, use_temperature=True, temperature=1850.0,
               cast_shadows=False, source_radius=22.0, max_draw_distance=9000.0, max_distance_fade_range=2000.0)
        k.part("Crackle", unreal.AudioComponent, "Base", sound=unreal.load_asset("/Game/City/Sound/fire"), attenuation_settings=unreal.load_asset("/Game/City/Sound/ATT_fire"), volume_multiplier=0.7, auto_activate=True)
        k.vars(Power="Float", Reach="Float", Seed="Float")
    if sort == "folk":
        c = k.part("Person", unreal.SkeletalMeshComponent, "Base", relative_rotation=unreal.Rotator(roll=0, pitch=0, yaw=-90), enable_update_rate_optimizations=True,
                   visibility_based_anim_tick_option=unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED, ld_max_draw_distance=9000.0)
        c.set_collision_profile_name("NoCollision")
        c = k.part("Block", unreal.CapsuleComponent, "Base", capsule_radius=22.0, capsule_half_height=86.0, relative_location=unreal.Vector(0, 0, 88), generate_overlap_events=False)      # nobody walks through them
        c.set_collision_object_type(unreal.CollisionChannel.ECC_PAWN)
        c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
        c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
        c.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
        k.vars(Body="SkeletalMesh Object Reference", Clip="AnimSequence Object Reference", ClipAt="Float")
    k.vars(From="Float", To="Float", Shown="Boolean", Begun="Boolean")
    k.begin()
    k.event("ReceiveBeginPlay", "start")
    if sort != "light":                              # each looks at its own pace: a thousand looking in the same frame is a visible hitch
        k.fn("pace", KM + "RandomFloatInRange", Min=0.7, Max=1.4)
        k.do("setpace", "Actor.SetActorTickInterval", TickInterval="pace")
    if sort != "part":
        if sort == "light":
            k.do("reach", "LocalLightComponent.SetAttenuationRadius", self=k.get("Glow"), NewRadius=k.get("Reach"))
        else:
            k.do("body", "SkinnedMeshComponent.SetSkinnedAssetAndUpdate", self=k.get("Person"), NewMesh=k.get("Body"))
            k.do("clip", "SkeletalMeshComponent.OverrideAnimationData", self=k.get("Person"), InAnimToPlay=k.get("Clip"), bIsLooping="=true", bIsPlaying="=true", Position=k.get("ClipAt"), PlayRate=1.0)
    k.event()
    k.shared("now", "Collapse")
    k.shared("jump", "Jump")
    k.fn("late", KM + "GreaterEqual_DoubleDouble", A="now", B=k.get("From"))
    k.fn("early", KM + "Less_DoubleDouble", A="now", B=k.get("To"))
    k.fn("want", KM + "BooleanAND", A="late", B="early")
    k.fn("differs", KM + "BooleanXOR", A="want", B=k.get("Shown"))
    k.fn("cam", GS + "GetPlayerCameraManager")
    k.fn("eye", "PlayerCameraManager.GetCameraLocation", self="cam")
    k.fn("ahead", "Actor.GetActorForwardVector", self="cam")
    k.fn("me", "Actor.K2_GetActorLocation")
    k.fn("far", KM + "Vector_Distance", V1="eye", V2="me")
    k.fn("to", KM + "Subtract_VectorVector", A="me", B="eye")
    k.fn("side", KM + "Dot_VectorVector", A="to", B="ahead")
    k.fn("distant", KM + "Greater_DoubleDouble", A="far", B=7500.0)
    k.fn("off", KM + "Greater_DoubleDouble", A="far", B=2800.0 if sort == "part" else 500.0)
    k.fn("behind", KM + "Less_DoubleDouble", A="side", B=-900.0 if sort == "part" else -150.0)
    k.fn("unseen", KM + "BooleanAND", A="off", B="behind")
    k.fn("free0", KM + "BooleanOR", A="distant", B="unseen")
    k.fn("jumps", KM + "Greater_DoubleDouble", A="jump", B=0.5)
    k.fn("free", KM + "BooleanOR", A="free0", B="jumps")
    k.fn("change0", KM + "BooleanAND", A="differs", B="free")
    k.fn("fresh", KM + "Not_PreBool", A=k.get("Begun"))
    k.fn("change", KM + "BooleanOR", A="change0", B="fresh")
    k.fn("gone", KM + "Not_PreBool", A="want")
    k.branch("if", "change")
    k.do("hide", "Actor.SetActorHiddenInGame", bNewHidden="gone")
    k.do("solid", "Actor.SetActorEnableCollision", bNewActorEnableCollision="want")
    if sort == "light":
        k.do("quiet", "AudioComponent.SetPaused", self=k.get("Crackle"), bPause="gone")
    if sort == "folk":
        k.do("still", "ActorComponent.SetComponentTickEnabled", self=k.get("Person"), bEnabled="want")
    k.set("Shown", "want")
    k.set("Begun", "=true")
    if sort == "light":                              # an uneasy flame: two waves of noise
        k.last = ("if", "else")
        k.fn("t", KS + "GetGameTimeInSeconds")
        k.math("t0", "Add", "t", k.get("Seed"))
        k.math("t1", "Multiply", "t0", 3.1)
        k.math("t2", "Multiply", "t0", 9.7)
        k.fn("n1", KM + "PerlinNoise1D", Value="t1")
        k.fn("n2", KM + "PerlinNoise1D", Value="t2")
        k.math("m1", "Multiply", "n1", 0.30)
        k.math("m2", "Multiply", "n2", 0.18)
        k.math("sum", "Add", "m1", "m2")
        k.math("one", "Add", "sum", 1.0)
        k.shared("night", "Night")
        k.fn("day", KM + "Lerp", A=2.5, B=1.0, Alpha="night")
        k.math("base", "Multiply", "one", k.get("Power"))
        k.math("bright", "Multiply", "base", "day")
        k.do("glow", "LightComponent.SetIntensity", self=k.get("Glow"), NewIntensity="bright")
    cls = k.done()
    cdo = unreal.get_default_object(cls)
    t = cdo.get_editor_property("primary_actor_tick")
    t.set_editor_property("tick_interval", 0.05 if sort == "light" else 1.0)
    cdo.set_editor_property("primary_actor_tick", t)
    cdo.set_editor_property("hidden", True)
    BT.compile_blueprint(k.bp)
    EAL.save_loaded_asset(k.bp)
    said.append(name)


build("BP_Stage", "part")
build("BP_StageLight", "light")
build("BP_StageFolk", "folk")
"built %s | saved %s" % (said, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
