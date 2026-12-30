"""Remove leftover meshes from earlier passes and set where the player starts."""
import json
import unreal

EAL = unreal.EditorAssetLibrary
keep = {e["name"] for e in json.load(open("D:/EscapeNewYork/SourceAssets/Generated/manifest.json"))}
old = [p for p in EAL.list_assets("/Game/Block") if p.split(".")[-1] not in keep]
for p in old:
    EAL.delete_asset(p)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.PlayerStart):
        actors.destroy_actor(a)
s = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(6200, 740, 170), unreal.Rotator(roll=0, pitch=0, yaw=-9))
s.set_actor_label("Player Start")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
"removed %d old meshes, player start set, actors %d" % (len(old), len(actors.get_all_level_actors()))