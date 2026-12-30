"""Add (or, with Saved/perf.txt = "remove", delete) a camera that drives through the map when the game starts.

Route in Saved/perf.json: {"speed": metres per second, "points": [[x, y, z, yaw, hold seconds], ...]}.
World Partition streams around the driving camera, as it would around a player.
"""
import json
import math
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in actors.get_all_level_actors():
    if str(a.get_actor_label()).startswith("PerfDrive"):
        actors.destroy_actor(a)
mode = open(ROOT + "Saved/perf.txt").read().strip() if os.path.exists(ROOT + "Saved/perf.txt") else "add"
import time
NAME = "PerfDrive_%d" % (time.time() % 1e7)          # a new name each time: the old one can still be in use
old = [p for p in unreal.EditorAssetLibrary.list_assets("/Game/City", False) if "/PerfDrive" in p]
msg = "removed"
if mode != "remove":
    job = json.load(open(ROOT + "Saved/perf.json"))
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, "/Game/City", unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    pts, t, keys = job["points"], 0.0, []
    for i, p in enumerate(pts):
        if i:
            t += math.dist(p[:2], pts[i - 1][:2]) / job["speed"] + abs(p[3] - pts[i - 1][3]) / 60.0
        keys.append((t, p))
        if len(p) > 4:
            t += p[4]
            keys.append((t, p))
    fps = 30
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start_seconds(0)
    seq.set_playback_end_seconds(t)
    cam = actors.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*[v * 100 for v in pts[0][:3]]))
    cam.set_actor_label("PerfDrive Camera")
    cam.set_editor_property("is_spatially_loaded", False)
    cam.camera_component.set_editor_property("field_of_view", 85.0)
    b = seq.add_possessable(cam)
    tr = b.add_track(unreal.MovieScene3DTransformTrack)
    s = tr.add_section()
    s.set_range_seconds(0, t)
    ch = s.get_all_channels()
    for sec, p in keys:
        fr = unreal.FrameNumber(int(round(sec * fps)))
        for c, v in zip(ch, (p[0] * 100, p[1] * 100, p[2] * 100, 0, 0, p[3], 1, 1, 1)):
            c.add_key(fr, v, 0.0, unreal.MovieSceneTimeUnit.DISPLAY_RATE, unreal.MovieSceneKeyInterpolation.LINEAR)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range_seconds(0, t)
    cut.set_camera_binding_id(seq.get_binding_id(b))
    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    la = actors.spawn_actor_from_class(unreal.LevelSequenceActor, unreal.Vector())
    la.set_actor_label("PerfDrive Sequence")
    la.set_editor_property("is_spatially_loaded", False)
    la.set_sequence(seq)
    st = la.get_editor_property("playback_settings")
    st.set_editor_property("auto_play", True)
    la.set_editor_property("playback_settings", st)
    msg = "drive %.0f m in %.1f s" % (sum(math.dist(a[:2], b[:2]) for a, b in zip(pts, pts[1:])), t)
for p in old:
    unreal.EditorAssetLibrary.delete_asset(p)
"%s, saved %s" % (msg, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
