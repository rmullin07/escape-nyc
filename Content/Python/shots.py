"""Place eye-level cameras and take one screenshot. The view is chosen by Saved/shot.txt:
name x y z yaw pitch fov (metres, degrees)"""
import asyncio
import os
import unreal

line = open("D:/EscapeNewYork/Saved/shot.txt", encoding="utf-8-sig").read().split()
name, v = line[0], [float(q) for q in line[1:]]
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cam = next((a for a in actors.get_all_level_actors() if a.get_actor_label() == "Shot Camera"), None)
if not cam:
    cam = actors.spawn_actor_from_class(unreal.CameraActor, unreal.Vector())
    cam.set_actor_label("Shot Camera")
loc, rot = unreal.Vector(v[0] * 100, v[1] * 100, v[2] * 100), unreal.Rotator(roll=0, pitch=v[4], yaw=v[3])
cam.set_actor_location_and_rotation(loc, rot, False, True)
cam.camera_component.set_editor_property("field_of_view", v[5])
cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(loc, rot)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_invalidate_viewports()
for _ in range(120):                      # let Lumen, shadows and textures settle
    await asyncio.sleep(0.1)
out = "D:/EscapeNewYork/Screenshots/%s.png" % name
if os.path.exists(out):
    os.remove(out)
unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, out, cam)
for _ in range(200):
    await asyncio.sleep(0.1)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        break
"%s: %s" % (out, os.path.exists(out))
