"""Measure the seated clips: where the hips, feet and hands are, in metres. Writes Saved/sit.json."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
opt, out = unreal.AnimPoseEvaluationOptions(), {}
for g in "mf":
    for k in ("breathe_01", "idle_look_around", "idle_neutral_01", "idle_relaxed_01"):
        n = "%s_sit_table_%s" % (g, k)
        s = unreal.load_asset("/Game/People/Anim/%s/%s_max" % (n, n))
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(s, 1.0, opt)
        names = [str(b) for b in unreal.AnimPoseExtensions.get_bone_names(pose)]
        row = dict(length=s.get_play_length())
        for want in ("Pelvis", "L Foot", "R Foot", "L Hand", "R Hand", "Head"):
            b = next((x for x in names if x.lower().replace("_", " ").endswith(want.lower())), None)
            if b:
                p = unreal.AnimPoseExtensions.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD).translation
                row[want] = [round(v / 100, 3) for v in (p.x, p.y, p.z)]
        out[n] = row
json.dump(out, open(ROOT + "Saved/sit.json", "w"), indent=1)
"\n".join("%s %s" % q for q in out.items())