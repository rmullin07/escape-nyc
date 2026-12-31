"""Build BP_Talk: one to four people who stand together, or somebody alone, with bodies nobody walks through and the sound of their talk.

Their clips (people_talk.py) are parts of one script and start at the same moment, so they take turns. The figures, places and clips are
saved values that are applied when play begins. It looks at the clock about twice a second: gone when the city empties, slower far away.
"""
import importlib
import unreal
from city import bpkit
importlib.reload(bpkit)
from city.bpkit import BT, KM, KS, GS, Kit, EAL

S = "/Game/City/Sound"
tools = unreal.AssetToolsHelpers.get_asset_tools()
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
for n in ("talk_a", "talk_b", "talk_c", "talk_d"):
    t = unreal.AssetImportTask()
    for k_, v in dict(filename=ROOT + "SourceAssets/Sounds/%s.wav" % n, destination_path=S, automated=True, replace_existing=True, save=True).items():
        t.set_editor_property(k_, v)
    tools.import_asset_tasks([t])
    w = unreal.load_asset(S + "/" + n)
    w.set_editor_property("looping", True)
    EAL.save_loaded_asset(w)
a = unreal.load_asset(S + "/ATT_talk") if EAL.does_asset_exist(S + "/ATT_talk") else tools.create_asset("ATT_talk", S, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
q = a.get_editor_property("attenuation")
q.set_editor_property("attenuation_shape_extents", unreal.Vector(130, 0, 0))
q.set_editor_property("falloff_distance", 1300.0)
q.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
a.set_editor_property("attenuation", q)
EAL.save_loaded_asset(a)

k = Kit("/Game/City", "BP_Talk", unreal.Actor)
k.part("Base", unreal.SceneComponent, mobility=unreal.ComponentMobility.MOVABLE)
for i in range(4):
    c = k.part("Folk%d" % i, unreal.SkeletalMeshComponent, "Base", enable_update_rate_optimizations=True, visibility_based_anim_tick_option=unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED, ld_max_draw_distance=9000.0)
    c.set_collision_profile_name("NoCollision")
    c = k.part("Block%d" % i, unreal.CapsuleComponent, "Base", capsule_radius=23.0, capsule_half_height=86.0, relative_location=unreal.Vector(0, 0, 88), generate_overlap_events=False)
    c.set_collision_object_type(unreal.CollisionChannel.ECC_PAWN)
    c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    c.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
k.part("Voices", unreal.AudioComponent, "Base", relative_location=unreal.Vector(0, 0, 160), attenuation_settings=a, auto_activate=False)
k.vars(Rank="Float", At="Float", Loud="Float", Voice="SoundBase Object Reference", **{n + str(i): kind for i in range(4) for n, kind in (("Body", "SkeletalMesh Object Reference"), ("Clip", "AnimSequence Object Reference"), ("Spot", "Transform"))})
k.begin()
k.event("ReceiveBeginPlay", "begin")
for i in range(4):
    j = str(i)
    k.fn("is" + j, KS + "IsValid", Object=k.get("Body" + j))
    k.fn("solid" + j, KM + "SelectFloat", A=88.0, B=-9000.0, bPickA="is" + j)      # an empty place has its capsule far below the street
    k.fn("spot" + j, KM + "BreakTransform", InTransform=k.get("Spot" + j))
    k.fn("xyz" + j, KM + "BreakVector", InVec=("spot" + j, "Location"))
    k.fn("up" + j, KM + "MakeVector", X=("xyz" + j, "X"), Y=("xyz" + j, "Y"), Z="solid" + j)
    k.do("block" + j, "SceneComponent.K2_SetRelativeLocation", self=k.get("Block" + j), NewLocation="up" + j)
    k.do("body" + j, "SkinnedMeshComponent.SetSkinnedAssetAndUpdate", self=k.get("Folk" + j), NewMesh=k.get("Body" + j))
    k.do("place" + j, "SceneComponent.K2_SetRelativeTransform", self=k.get("Folk" + j), NewTransform=k.get("Spot" + j))
    k.do("play" + j, "SkeletalMeshComponent.OverrideAnimationData", self=k.get("Folk" + j), InAnimToPlay=k.get("Clip" + j), bIsLooping="=true", bIsPlaying="=true", Position=k.get("At"), PlayRate=1.0)
k.fn("speaks", KS + "IsValid", Object=k.get("Voice"))
k.branch("ifspeaks", "speaks")
k.do("sound", "AudioComponent.SetSound", self=k.get("Voices"), NewSound=k.get("Voice"))
k.do("loud", "AudioComponent.SetVolumeMultiplier", self=k.get("Voices"), NewVolumeMultiplier=k.get("Loud"))
k.do("start", "AudioComponent.Play", self=k.get("Voices"), StartTime=k.get("At"))
k.event()
k.shared("much", "Crowd")
k.fn("shown", KM + "Less_DoubleDouble", A=k.get("Rank"), B="much")
k.fn("gone", KM + "Not_PreBool", A="shown")
k.do("hide", "Actor.SetActorHiddenInGame", bNewHidden="gone")
k.do("firm", "Actor.SetActorEnableCollision", bNewActorEnableCollision="shown")
k.do("hush", "AudioComponent.SetPaused", self=k.get("Voices"), bPause="gone")
k.fn("cam", GS + "GetPlayerCameraManager")
k.fn("eye", "PlayerCameraManager.GetCameraLocation", self="cam")
k.fn("me", "Actor.K2_GetActorLocation")
k.fn("far", KM + "Vector_Distance", V1="eye", V2="me")
k.fn("ease", KM + "MapRangeClamped", Value="far", InRangeA=1200.0, InRangeB=9000.0, OutRangeA=0.0, OutRangeB=.15)
k.fn("lost", KM + "Greater_DoubleDouble", A="far", B=9500.0)
k.fn("off", KM + "BooleanOR", A="lost", B="gone")
k.fn("pace", KM + "SelectFloat", A=.5, B="ease", bPickA="off")
for i in range(4):
    k.do("calm%d" % i, "ActorComponent.SetComponentTickInterval", self=k.get("Folk%d" % i), TickInterval="pace")
k.fn("some", KM + "RandomFloatInRange", Min=.4, Max=.7)
k.fn("late", KM + "RandomFloatInRange", Min=2.0, Max=3.5)
k.fn("rest", KM + "SelectFloat", A="late", B="some", bPickA="lost")
k.do("slow", "Actor.SetActorTickInterval", TickInterval="rest")
k.done()
"BP_Talk built"
