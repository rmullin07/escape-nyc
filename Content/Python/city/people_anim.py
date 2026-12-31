"""Prepare the Rocketbox clips for the street and write Saved/people_clips.json.

walk_*      : forward travel removed (the route moves the person), natural speed recorded
walk_dog    : as walk_neutral_01 with the leash arm held still
ground_sit_*: sitting on the ground, made from the chair clips by solving the legs again
"""
import asyncio
import json
import math
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, ML, A = unreal.EditorAssetLibrary, unreal.MathLibrary, unreal.AnimPoseExtensions
W, L = unreal.AnimPoseSpaces.WORLD, unreal.AnimPoseSpaces.LOCAL
D, OUT = "/Game/People/Anim/", "/Game/People/Street/"
opt, report = unreal.AnimPoseEvaluationOptions(), []
REC = ROOT + "Saved/people_clips.json"
clips = json.load(open(REC)) if os.path.exists(REC) else {}     # what is there stays: thousands of people in the map use it
V = unreal.Vector


def sample(s, fps):
    n = int(round(s.get_play_length() * fps))
    return n, [A.get_anim_pose_at_time(s, min(s.get_play_length(), i / fps), opt) for i in range(n + 1)]


def write(name, src, fps, n, tracks):
    p = OUT + name
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    fac = unreal.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", src.get_editor_property("skeleton"))
    s = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, OUT[:-1], unreal.AnimSequence, fac)
    c = s.controller
    c.open_bracket("street", False)
    c.set_frame_rate(unreal.FrameRate(fps, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n), False)
    for b, (t, q, k) in tracks.items():
        for i in range(1, len(q)):
            o, m = q[i - 1], q[i]
            if o.x * m.x + o.y * m.y + o.z * m.z + o.w * m.w < 0:
                q[i] = unreal.Quat(-m.x, -m.y, -m.z, -m.w)
        c.add_bone_track(b, False)
        c.set_bone_track_keys(b, t, q, k, False)
    c.close_bracket(False)
    EAL.save_loaded_asset(s)
    return s


def rx(tr, a, piv):
    q = unreal.Quat(math.sin(a / 2), 0, 0, math.cos(a / 2))
    return unreal.Transform(q.rotate_vector(tr.translation - piv) + piv, (q * tr.rotation).rotator(), tr.scale3d)


for g in "mf":
    for w in ("neutral", "neutral_01", "neutral_02", "neutral_03", "neutral_04", "slow_01", "slow_02", "stroll_01", "stroll_02", "fast_01", "dog",
              "fast_02", "cool_01", "cool_02", "self-assured", "run_neutral_01", "run_neutral_02", "run_slow_01", "run_slow_02"):
        base = "%s_%s" % (g, w) if w.startswith("run") else "%s_walk_%s" % (g, "neutral_01" if w == "dog" else w)
        name = ("%s_%s_loop" if w.startswith("run") else "%s_walk_%s_loop") % (g, w)
        if name in clips and EAL.does_asset_exist(OUT + name):
            continue
        s = unreal.load_asset("%s%s/%s_max" % (D, base, base))
        if not s:
            continue
        n, P = sample(s, 30)
        names = [str(b) for b in A.get_bone_names(P[0])]
        root = names[0]
        loc = {b: [A.get_bone_pose(p, b, L) for p in P] for b in names}
        a, b = loc[root][0].translation, loc[root][-1].translation
        go = b - a
        tr = {}
        for k, v in loc.items():
            t = [x.translation for x in v]
            if k == root:
                t = [x - V(go.x, go.y, 0) * (i / n) for i, x in enumerate(t)]
            q = [x.rotation for x in v]
            if w == "dog" and "-R-" in k and any(e in k for e in ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger")):
                q = [q[0]] * len(q)
            tr[k] = (t, q, [x.scale3d for x in v])
        write(name, s, 30, n, tr)
        clips[name] = dict(speed=round(math.hypot(go.x, go.y) / s.get_play_length() / 100, 3), length=s.get_play_length())
        if w == "dog":
            h = A.get_bone_pose(P[0], [x for x in names if x.endswith("R-Hand")][0], W).translation
            clips[name]["hand"] = [h.x - a.x, h.y - a.y, h.z]
        await asyncio.sleep(0)
    for var, base in (("a", "sit_table_idle_relaxed_01"), ("b", "sit_table_breathe_01")):
        s = unreal.load_asset("%s%s_%s/%s_%s_max" % (D, g, base, g, base))
        if not s or "%s_ground_sit_%s" % (g, var) in clips:
            continue
        fps = 10
        n, P = sample(s, fps)
        names = [str(b) for b in A.get_bone_names(P[0])]
        par = {}
        w0 = {b: A.get_bone_pose(P[0], b, W) for b in names}
        for i, b in enumerate(names):
            l = A.get_bone_pose(P[0], b, L)
            for m in reversed(names[:i]):
                if (ML.compose_transforms(l, w0[m]).translation - w0[b].translation).length() < 0.02:
                    par[b] = m
                    break
        sub = {}
        for b in names:
            m = b
            while m:
                sub.setdefault(m, []).append(b)
                m = par.get(m)
        find = lambda e: next(x for x in names if x.endswith(e))
        pel = find("Pelvis")
        c0 = w0[pel].translation
        tr = {b: ([], [], []) for b in names}
        for p in P:
            w = {b: A.get_bone_pose(p, b, W) for b in names}
            mv = V(-c0.x, -c0.y, 13 - c0.z)
            w = {b: unreal.Transform(t.translation + mv, t.rotation.rotator(), t.scale3d) for b, t in w.items()}
            for side, reach in (("L", 50.0), ("R", 50.0 if var == "a" else 74.0)):
                th, ca, ft = find(side + "-Thigh"), find(side + "-Calf"), find(side + "-Foot")
                h, k, f = (w[x].translation for x in (th, ca, ft))
                l1, l2 = math.hypot(k.y - h.y, k.z - h.z), math.hypot(f.y - k.y, f.z - k.z)
                ty, tz = reach, 9.0
                dd = min(math.hypot(ty - h.y, tz - h.z), l1 + l2 - .3)
                aim = math.atan2(tz - h.z, ty - h.y) + math.acos(max(-1, min(1, (l1 * l1 + dd * dd - l2 * l2) / (2 * l1 * dd))))
                da = aim - math.atan2(k.z - h.z, k.y - h.y)
                for b in sub[th]:
                    w[b] = rx(w[b], da, h)
                k, f = w[ca].translation, w[ft].translation
                db = math.atan2(tz - k.z, ty - k.y) - math.atan2(f.z - k.z, f.y - k.y)
                for b in sub[ca]:
                    w[b] = rx(w[b], db, k)
                f = w[ft].translation
                for b in sub[ft]:                    # sole flat again
                    w[b] = rx(w[b], -da - db + (.5 if reach > 60 else 0), f)
            for b in names:
                l = ML.make_relative_transform(w[b], w[par[b]]) if b in par else w[b]
                tr[b][0].append(l.translation)
                tr[b][1].append(l.rotation)
                tr[b][2].append(l.scale3d)
        name = "%s_ground_sit_%s" % (g, var)
        write(name, s, fps, n, tr)
        clips[name] = dict(length=s.get_play_length())
        await asyncio.sleep(0)
json.dump(clips, open(REC, "w"), indent=1)
"\n".join("%s %s" % (k, {a: b for a, b in v.items() if a != "length"}) for k, v in clips.items())