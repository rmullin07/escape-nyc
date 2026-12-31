"""Short gestures for when two people brush shoulders: an open hand, a shrug, an annoyed look. Run after people_talk.py, before people_moves.py.

Each is the moment of a longer clip when a hand is highest, held for 1.6 s and closed into a loop, so it can fade in at any time (avoid.py
fades it in and out through the place -1 of each walking blend). Safe to run again.
"""
import unreal

src = open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Content/Python/city/people_talk.py", encoding="utf-8").read()
exec(compile(src[:src.index("\nfor people, scripts in")], "people_talk.py", "exec"))
WORLD, seen = unreal.AnimPoseSpaces.WORLD, []
for g in "mf":
    for k in ("wave_01", "wave_02", "gestic_shrug_01", "gestic_shrug_02", "gestic_listen_deny_01", "gestic_talk_excited_01", "gestic_presentation_right_01"):
        c = clip(g, k)
        if not c:
            continue
        s, d = c
        names = [str(b) for b in A.get_bone_names(A.get_anim_pose_at_time(s, 0, opt))]
        hands, best = [b for b in names if b.lower().endswith("hand")], (0, 0)
        for i in range(int(d / .1)):
            p = A.get_anim_pose_at_time(s, i * .1, opt)
            z = [A.get_bone_pose(p, b, WORLD).translation.z for b in hands]
            if not z:
                raise RuntimeError("no hands among %s" % names)
            if .9 < i * .1 < d - .9 and max(z) > best[0]:
                best = (max(z), i * .1)
        if d > 2.2 and best[0]:
            at = best[1]
            bake("%s_bump_%s" % (g, k), [(0.0, .8, g, k, max(0, at - .4)), (.8, .8, g, k, max(0, at - .4))], 1.6)
        seen.append("%s_%s %.1f s, hand %.0f cm at %.1f" % (g, k, d, best[0], best[1]))
open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Saved/people_bump.txt", "w").write("\n".join(seen))
"\n".join(seen) + "\nmade " + ", ".join(report)
