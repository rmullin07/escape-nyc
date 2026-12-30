"""Make walk and stand animations for the dogs, which come without any.

Each paw follows a planted-then-lifted path and the leg joints are solved to reach it, so the
paws do not slide at SPEED. Order of steps: left hind, left fore, right hind, right fore.
"""
import math
import unreal

EAL, ML, A = unreal.EditorAssetLibrary, unreal.MathLibrary, unreal.AnimPoseExtensions
FPS, SPEED, STANCE = 30, 120.0, 0.62             # cm per second
W, L = unreal.AnimPoseSpaces.WORLD, unreal.AnimPoseSpaces.LOCAL
report = []


def rx(a):
    return unreal.Quat(math.sin(a / 2), 0, 0, math.cos(a / 2))


def turn(tr, a, pivot):
    """Rotate a world transform by angle a about the sideways axis through pivot."""
    q = rx(a)
    p = q.rotate_vector(tr.translation - pivot) + pivot
    r = q * tr.rotation
    return unreal.Transform(p, r.rotator(), tr.scale3d)


for name, pre, period in (("Dog_Beagle_01", "beagle-", 0.4), ("Dog_GermanShepard_01", "dog-", 0.5334)):
    mesh = unreal.load_asset("/Game/People/%s/%s" % (name, name))
    ref = A.get_reference_pose(mesh.skeleton)
    names = [str(n) for n in A.get_bone_names(ref)]
    world = {n: A.get_bone_pose(ref, n, W) for n in names}
    # parents, found by matching world = local * parent world
    par = {}
    for i, n in enumerate(names):
        l = A.get_bone_pose(ref, n, L)
        for m in reversed(names[:i]):
            if (ML.compose_transforms(l, world[m]).translation - world[n].translation).length() < 0.02:
                par[n] = m
                break
    legs = []
    for side in "LR":
        legs.append([pre + side + "-" + b for b in ("Thigh", "Calf", "Foot", "Toe0")] + [0.0 if side == "L" else 0.5])
        legs.append([pre + side + "-" + b for b in ("UpperArm", "Forearm", "Hand", "Finger0")] + [0.25 if side == "L" else 0.75])
    missing = [b for g in legs for b in g[:4] if b not in world]
    if missing:
        report.append("%s missing %s" % (name, missing))
        continue
    kids = lambda n: [m for m in names if par.get(m) == n]

    def subtree(n):
        out = [n]
        for m in kids(n):
            out += subtree(m)
        return out
    for clip, moving in (("walk", True), ("stand", False)):
        frames = int(round((period if moving else 4.0) * FPS))
        tracks = {n: ([], [], []) for n in names}
        worst = 0.0
        for f in range(frames + 1):
            ph = f / frames
            w = dict(world)
            bob = math.sin(4 * math.pi * ph) * (0.9 if moving else 0.0) - (0.05 * world[legs[0][0]].translation.z if moving else 0.0)
            for n in names:
                w[n] = unreal.Transform(w[n].translation + unreal.Vector(0, 0, bob), w[n].rotation.rotator(), w[n].scale3d)
            for up, lo, ft, paw, shift in legs:
                home = world[paw].translation
                q = (ph + shift) % 1.0
                travel = SPEED * period * STANCE if moving else 0.0
                if q < STANCE:
                    dy, dz, flex = travel * (.5 - q / STANCE), 0.0, 0.0
                else:
                    s = (q - STANCE) / (1 - STANCE)
                    dy, dz = travel * (-.5 + s * s * (3 - 2 * s)), math.sin(math.pi * s) * 0.13 * world[up].translation.z
                    flex = math.sin(math.pi * s) * 0.5
                if not moving:
                    dy = dz = flex = 0.0
                ty, tz = home.y + dy, home.z + dz
                a = [0.0, 0.0, 0.0]

                def place(a):
                    t = {b: w[b] for b in subtree(up)}
                    for joint, ang in zip((up, lo, ft), a):
                        piv = t[joint].translation
                        for b in subtree(joint):
                            t[b] = turn(t[b], ang, piv)
                    return t
                for _ in range(14):
                    t = place(a)
                    p = t[paw].translation
                    ey, ez = ty - p.y, tz - p.z
                    if math.hypot(ey, ez) < 0.05:
                        break
                    J = []                           # moving a paw by turning about X at each joint
                    for joint in (up, lo, ft):
                        piv = t[joint].translation
                        J.append((-(p.z - piv.z), p.y - piv.y))
                    wt = (1.0, 1.0, 0.35)
                    m11 = sum(k * j[0] * j[0] for k, j in zip(wt, J)) + 2.0
                    m22 = sum(k * j[1] * j[1] for k, j in zip(wt, J)) + 2.0
                    m12 = sum(k * j[0] * j[1] for k, j in zip(wt, J))
                    det = m11 * m22 - m12 * m12
                    u, v = (m22 * ey - m12 * ez) / det, (m11 * ez - m12 * ey) / det
                    a = [q0 + max(-.3, min(.3, k * (j[0] * u + j[1] * v))) for q0, k, j in zip(a, wt, J)]
                t = place(a)
                p = t[paw].translation
                worst = max(worst, math.hypot(ty - p.y, tz - p.z))
                for b in subtree(paw):               # keep the paw flat while planted, let it hang in the swing
                    t[b] = turn(t[b], -sum(a) - flex * 0.8, p)
                w.update(t)
            wag = math.sin(2 * math.pi * ph * (1 if moving else 3)) * (.22 if moving else .12)
            tail = pre + "Tail"
            if tail in w:
                piv, qz = w[tail].translation, unreal.Quat(0, 0, math.sin(wag / 2), math.cos(wag / 2))
                for b in subtree(tail):
                    w[b] = unreal.Transform(qz.rotate_vector(w[b].translation - piv) + piv, (qz * w[b].rotation).rotator(), w[b].scale3d)
            nod = pre + "Neck1"
            if nod in w:
                piv, ang = w[nod].translation, math.sin((4 if moving else 2) * math.pi * ph + .6) * (.05 if moving else .03)
                for b in subtree(nod):
                    w[b] = turn(w[b], ang, piv)
            for n in names:
                l = ML.make_relative_transform(w[n], w[par[n]]) if n in par else w[n]
                q = l.rotation
                old = tracks[n][1][-1] if tracks[n][1] else q
                if old.x * q.x + old.y * q.y + old.z * q.z + old.w * q.w < 0:
                    q = unreal.Quat(-q.x, -q.y, -q.z, -q.w)
                tracks[n][0].append(l.translation)
                tracks[n][1].append(q)
                tracks[n][2].append(l.scale3d)
        path = "/Game/People/%s/%s_%s" % (name, name, clip)
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        fac = unreal.AnimSequenceFactory()
        fac.set_editor_property("target_skeleton", mesh.skeleton)
        s = unreal.AssetToolsHelpers.get_asset_tools().create_asset("%s_%s" % (name, clip), "/Game/People/" + name, unreal.AnimSequence, fac)
        c = s.controller
        c.open_bracket("dog", False)
        c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
        c.set_number_of_frames(unreal.FrameNumber(frames), False)
        for n in names:
            c.add_bone_track(n, False)
            c.set_bone_track_keys(n, tracks[n][0], tracks[n][1], tracks[n][2], False)
        c.close_bracket(False)
        EAL.save_loaded_asset(s)
        report.append("%s %s: %d frames, %.2f s, paw off target by at most %.1f cm, roots %s" % (name, clip, frames, s.get_play_length(), worst, [n for n in names if n not in par]))
"\n".join(report)