"""Bake whole conversations, and the things people do alone on a pavement, from the Rocketbox gesture clips.

A conversation is one script of about 40 s for two, or for three and four: somebody speaks, the others listen, nod or look away, now and then
all of them laugh. Every part becomes one clip of the same length per body type, so a group only has to start together to stay in
step, and the turns in speaking need no logic in the game. Clips are joined with a soft change of half a second, the end into the start too.
Names: <m|f>_talk<people>_<script>_<part> and <m|f>_alone_<what>_<number>. Safe to run again.
"""
import asyncio
import math
import os
import random
import unreal

EAL, A, L = unreal.EditorAssetLibrary, unreal.AnimPoseExtensions, unreal.AnimPoseSpaces.LOCAL
ANIM, OUT, FPS, SOFT = "/Game/People/Anim/", "/Game/People/Talk/", 30, .45
opt, report, lengths = unreal.AnimPoseEvaluationOptions(), [], {}
TALK = ["gestic_talk_" + k for k in ("neutral_01", "neutral_02", "neutral_03", "relaxed_01", "relaxed_02", "excited_01", "excited_02", "cool", "self-assured_01", "self-assured_02", "left_01", "right_01")]
HEAR = ["gestic_listen_" + k for k in ("neutral_01", "neutral_02", "neutral_03", "relaxed_01", "left_01", "right_01", "accept_01", "accept_02", "accept_03", "accept_04", "accept_05", "excited_01")] + ["idle_neutral_02", "idle_neutral_03", "idle_touch_face_01"]
LAUGH = ["gestic_laugh_low", "gestic_laugh_low", "gestic_laugh_loud"]
ALONE = {"text": (["cell_phone_textmessage"] * 4 + ["idle_look_around_01"], 3), "phone": (["cell_phone_talk_01", "cell_phone_listen_01", "cell_phone_talk_01"], 2), "wait": (["idle_neutral_04", "idle_neutral_05", "idle_neutral_06", "idle_look_around_01", "idle_look_around_02", "idle_waiting_01", "idle_yawn_01", "idle_move_01", "idle_stretch_arms_01"], 4),
         "window": (["idle_neutral_03", "gestic_thoughtful_01", "idle_neutral_05", "idle_touch_face_01", "gestic_presentation_left_01", "idle_move_01"], 3), "drink": (["drink_idle", "drink_drinking", "drink_idle", "idle_look_around_02"], 2),
         "photo": (["take_picture", "idle_neutral_02", "take_picture", "idle_look_around_03"], 1), "hail": (["wave_02", "idle_look_around_01", "wave_01", "idle_neutral_02", "idle_look_around_02"], 2)}


def clip(g, k):
    p = "%s%s_%s/%s_%s_max" % (ANIM, g, k, g, k)
    if p not in lengths:
        s = unreal.load_asset(p) if EAL.does_asset_exist(p) else None
        lengths[p] = (s, s.get_play_length()) if s else None
    return lengths[p]


def fill(g, t0, t1, pool, rnd):
    """Pieces of clips one after another from t0 to t1. The long ones (half a minute) start somewhere in the middle. Never the same one twice in a row."""
    pool, out, t = [k for k in pool if clip(g, k)], [], t0
    while pool and t1 - t > .05:
        k = rnd.choice([q for q in pool if not out or q != out[-1][3] or len(set(pool)) == 1])
        room = clip(g, k)[1] - SOFT - .05
        n = min(room, rnd.uniform(4.5, 9.0), t1 - t)
        if t1 - t - n < 1.2:                         # no scraps at the end
            n = min(room, t1 - t)
        out.append((t, n, g, k, rnd.uniform(0, room - n)))
        t += n
    return out


def bake(name, parts, total):
    """parts: (start, length without the soft change, body type, clip, where in the clip), end to end over the whole time."""
    p = OUT + name
    if EAL.does_asset_exist(p):
        return
    n, src = int(total * FPS), clip(parts[0][2], parts[0][3])[0]
    names = [str(b) for b in A.get_bone_names(A.get_anim_pose_at_time(src, 0, opt))]
    T, Q, S = {b: [] for b in names}, {b: [] for b in names}, {b: [] for b in names}

    def pose(i, t):
        t0, m, g, k, off = parts[i]
        s, d = clip(g, k)
        return A.get_anim_pose_at_time(s, max(0, min(d, off + t - t0)), opt)
    for f in range(n + 1):
        t = (f / FPS) % total
        i = max(j for j, q in enumerate(parts) if q[0] <= t + 1e-6)
        a, w = pose(i, t), (t - parts[i][0]) / SOFT
        old = pose(i - 1, t if i else t + total) if w < 1 and len(parts) > 1 else None
        w = w * w * (3 - 2 * w)
        for b in names:
            x = A.get_bone_pose(a, b, L)
            u, q = x.translation, x.rotation
            if old:
                y = A.get_bone_pose(old, b, L)
                v, r = y.translation, y.rotation
                e = -1 if q.x * r.x + q.y * r.y + q.z * r.z + q.w * r.w < 0 else 1
                c = [m * w + o * e * (1 - w) for m, o in ((q.x, r.x), (q.y, r.y), (q.z, r.z), (q.w, r.w))]
                l = math.sqrt(sum(m * m for m in c)) or 1
                q, u = unreal.Quat(*[m / l for m in c]), u * w + v * (1 - w)
            if Q[b] and q.x * Q[b][-1].x + q.y * Q[b][-1].y + q.z * Q[b][-1].z + q.w * Q[b][-1].w < 0:
                q = unreal.Quat(-q.x, -q.y, -q.z, -q.w)
            T[b].append(u)
            Q[b].append(q)
            S[b].append(x.scale3d)
    fac = unreal.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", src.get_editor_property("skeleton"))
    s = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, OUT[:-1], unreal.AnimSequence, fac)
    c = s.controller
    c.open_bracket("talk", False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n), False)
    for b in names:
        c.add_bone_track(b, False)
        c.set_bone_track_keys(b, T[b], Q[b], S[b], False)
    c.close_bracket(False)
    EAL.save_loaded_asset(s)
    report.append(name)


for people, scripts in ((2, 5), (4, 4)):
    for v in range(scripts):
        rnd = random.Random(100 * people + v)
        turns, t, who = [], 0.0, rnd.randrange(people)
        while t < 38:
            if t > 6 and rnd.random() < .22 and turns[-1][2] is not None:
                n, w = rnd.uniform(2.4, 3.2), None   # everybody laughs
            else:
                who = rnd.choice([i for i in range(people) if i != who])
                n, w = rnd.uniform(4.2, 9.5), who
            turns.append((t, t + n, w))
            t += n
        for part in range(people):
            for g in "mf":
                r2, parts = random.Random(1000 * people + 100 * v + 10 * part + (g == "m")), []
                for t0, t1, w in turns:
                    parts += fill(g, t0, t1, LAUGH if w is None else TALK if w == part else HEAR, r2)
                bake("%s_talk%d_%d_%d" % (g, people, v, part), parts, t)
                unreal.SystemLibrary.collect_garbage()
                await asyncio.sleep(0)
for what, (pool, count) in ALONE.items():
    for v in range(count):
        for g in "mf":
            parts = fill(g, 0, 26 + 3 * v, pool, random.Random(what + g + str(v)))
            if parts:
                bake("%s_alone_%s_%d" % (g, what, v), parts, 26 + 3 * v)
            await asyncio.sleep(0)
"talk clips made %d: %s" % (len(report), ", ".join(report)[:300])
