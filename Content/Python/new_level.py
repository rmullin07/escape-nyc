"""Create (or open) the St Marks Place level."""
import unreal

P = "/Game/Maps/StMarksPlace"
sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(P):
    ok = sub.load_level(P)
else:
    ok = sub.new_level(P, False)
unreal.SystemLibrary.collect_garbage()
"level ready: %s, actors %d" % (ok, len(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()))
