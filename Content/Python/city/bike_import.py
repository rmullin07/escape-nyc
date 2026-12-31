"""Import the bicycles of Tools/city/make_bike.py and make the two pedalling clips (/Game/People/Street/m_ride, f_ride).

A clip is one turn of the crank in one second. It starts with the right pedal at the top, like the crank model.
The rider is a seated clip with the arms and legs solved again: hands on the grips, feet on the pedals.
"""
import asyncio
import json
import math
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL, ML, A = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MathLibrary, unreal.AnimPoseExtensions
W, L, V = unreal.AnimPoseSpaces.WORLD, unreal.AnimPoseSpaces.LOCAL, unreal.Vector
D, SRC, OUT = "/Game/Props/cars/bike", ROOT + "SourceAssets/Bike/", "/Game/People/Street/"
B, tools, report = json.load(open(SRC + "bike.json")), unreal.AssetToolsHelpers.get_asset_tools(), []
LOOK = {"bike_blue": ((.01, .07, .22), .3, .1, 0), "bike_red": ((.3, .012, .01), .3, .1, 0), "bike_black": ((.015, .015, .016), .35, .1, 0), "bike_white": ((.6, .6, .58), .3, 0, 0),
        "bike_grip": ((.015, .015, .015), .8, 0, 0), "bike_tyre": ((.018, .018, .018), .9, 0, 0), "bike_metal": ((.45, .46, .48), .3, .9, 0), "bike_bag": ((.012, .06, .05), .75, 0, 0),
        "bike_strip": ((.6, .6, .6), .3, .2, 0), "bike_red_light": ((.6, .01, .01), .4, 0, 3), "bike_lamp": ((.9, .9, .85), .3, 0, 4)}
for n, (rgb, rough, metal, glow) in LOOK.items():    # same plain material as the bus: bus_import.py makes it
    q = "%s/MI_%s" % (D, n)
    i = unreal.load_asset(q) if EAL.does_asset_exist(q) else tools.create_asset("MI_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, unreal.load_asset("/Game/Props/cars/city_bus/M_Bus"))
    MEL.set_material_instance_vector_parameter_value(i, "Paint", unreal.LinearColor(*rgb, 1))
    for k, v in (("Rough", rough), ("Metal", metal), ("Glow", glow)):
        MEL.set_material_instance_scalar_parameter_value(i, k, float(v))
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr, unknown = unreal.InterchangeManager.get_interchange_manager_scripted(), set()
for n in B["looks"] + ["wheel", "crank"]:
    par = unreal.ImportAssetParameters()
    for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
        par.set_editor_property(k, v)
    mgr.import_asset(D, unreal.InterchangeManager.create_source_data(SRC + "SM_Bike_%s.obj" % n), par)
    s = unreal.load_asset("%s/SM_Bike_%s" % (D, n))
    slots = list(s.static_materials)
    for q in slots:
        k = "%s/MI_%s" % (D, q.material_slot_name)
        q.set_editor_property("material_interface", unreal.load_asset(k)) if EAL.does_asset_exist(k) else unknown.add(str(q.material_slot_name))
    s.set_editor_property("static_materials", slots)
    if n in B["looks"]:
        s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        (unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary).add_simple_collisions(s, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(s)
    await asyncio.sleep(0)
report.append("no material for %s" % (unknown or "none"))


def turn(w, bones, piv, u, v):
    """Swing these bones about piv so that direction u becomes v."""
    u, v = u * (1 / u.length()), v * (1 / v.length())
    c, d = V(u.y * v.z - u.z * v.y, u.z * v.x - u.x * v.z, u.x * v.y - u.y * v.x), u.x * v.x + u.y * v.y + u.z * v.z
    k = math.sqrt(c.x ** 2 + c.y ** 2 + c.z ** 2 + (1 + d) ** 2)
    q = unreal.Quat(c.x / k, c.y / k, c.z / k, (1 + d) / k)
    for b in bones:
        t = w[b]
        w[b] = unreal.Transform(q.rotate_vector(t.translation - piv) + piv, (q * t.rotation).rotator(), t.scale3d)


def reach(w, sub, a, b, c, goal, pole):
    """Two-bone solve: the end c goes to goal, the joint b towards pole. Returns how far c stays away."""
    s, k, e = w[a].translation, w[b].translation, w[c].translation
    l1, l2, d = (k - s).length(), (e - k).length(), goal - s
    far = d.length()
    n, use = d * (1 / far), min(far, l1 + l2 - .3)
    co = max(-1, min(1, (l1 * l1 + use * use - l2 * l2) / (2 * l1 * use)))
    p = pole - n * (pole.x * n.x + pole.y * n.y + pole.z * n.z)
    knee = s + n * (l1 * co) + p * (l1 * math.sqrt(1 - co * co) / p.length())
    turn(w, sub[a], s, k - s, knee - s)
    k = w[b].translation
    turn(w, sub[b], k, w[c].translation - k, s + n * use - k)
    return far - use


FPS = 30
for g in "mf":
    src = unreal.load_asset("/Game/People/Anim/%s_sit_table_idle_relaxed_01/%s_sit_table_idle_relaxed_01_max" % (g, g))
    pose = A.get_anim_pose_at_time(src, 0.0, unreal.AnimPoseEvaluationOptions())
    names = [str(b) for b in A.get_bone_names(pose)]
    w0, par, sub = {b: A.get_bone_pose(pose, b, W) for b in names}, {}, {}
    for i, b in enumerate(names):
        l = A.get_bone_pose(pose, b, L)
        for m in reversed(names[:i]):
            if (ML.compose_transforms(l, w0[m]).translation - w0[b].translation).length() < 0.02:
                par[b] = m
                break
    for b in names:
        m = b
        while m:
            sub.setdefault(m, []).append(b)
            m = par.get(m)
    find = lambda e: next(x for x in names if x.endswith(e))
    at = lambda b: w0[b].translation
    thigh, calf, foot = ({s: find("%s-%s" % (s, e)) for s in "LR"} for e in ("Thigh", "Calf", "Foot"))
    legs = set(sub[thigh["L"]]) | set(sub[thigh["R"]])
    leg = (at(calf["L"]) - at(thigh["L"])).length() + (at(foot["L"]) - at(calf["L"])).length()
    by, bz = B["bb"][0] * 100, B["bb"][1] * 100
    low = bz - B["arm"] * 100 + 10                   # ankle when the pedal is down
    hip = low + math.sqrt((.965 * leg) ** 2 - 4 ** 2)
    move = V(-at(find("Pelvis")).x, B["saddle"][0] * 100 + 2 - at(find("Pelvis")).y, hip - at(thigh["L"]).z)
    keys, short = {b: ([], [], []) for b in names}, 0.0
    for i in range(FPS + 1):
        w = {b: unreal.Transform(t.translation + move, t.rotation.rotator(), t.scale3d) for b, t in w0.items()}
        up = [b for b in sub[find("Spine")] if b not in legs]
        turn(w, up, w[find("Spine")].translation, V(0, 0, 1), V(0, math.sin(.42), math.cos(.42)))
        turn(w, sub[find("Neck")], w[find("Neck")].translation, V(0, math.sin(.3), math.cos(.3)), V(0, 0, 1))
        for s in "LR":
            x = 1 if w[thigh[s]].translation.x > 0 else -1       # the right side is -X
            t = 2 * math.pi * i / FPS + (math.pi if x > 0 else 0)
            py, pz = by + B["arm"] * 100 * math.sin(t), bz + B["arm"] * 100 * math.cos(t)
            short = max(short, reach(w, sub, thigh[s], calf[s], foot[s], V(x * B["pedal"] * 100, py - 11, pz + 10), V(x * .12, 1, .5)))
            f = w[foot[s]].translation
            for b in sub[foot[s]]:                   # the sole stays level
                w[b] = unreal.Transform(w0[b].translation - w0[foot[s]].translation + f, w0[b].rotation.rotator(), w0[b].scale3d)
            short = max(short, reach(w, sub, find(s + "-UpperArm"), find(s + "-Forearm"), find(s + "-Hand"), V(x * (B["grip"][2] - .03) * 100, B["grip"][0] * 100 - 8, B["grip"][1] * 100 + 4), V(x * .7, -.3, -.6)))
        for b in names:
            l = ML.make_relative_transform(w[b], w[par[b]]) if b in par else w[b]
            for k, v in zip(keys[b], (l.translation, l.rotation, l.scale3d)):
                k.append(v)
    p = OUT + g + "_ride"
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    fac = unreal.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", src.get_editor_property("skeleton"))
    s = tools.create_asset(g + "_ride", OUT[:-1], unreal.AnimSequence, fac)
    c = s.controller
    c.open_bracket("ride", False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(FPS), False)
    for b, (t, q, k) in keys.items():
        for i in range(1, len(q)):
            o, m = q[i - 1], q[i]
            if o.x * m.x + o.y * m.y + o.z * m.z + o.w * m.w < 0:
                q[i] = unreal.Quat(-m.x, -m.y, -m.z, -m.w)
        c.add_bone_track(b, False)
        c.set_bone_track_keys(b, t, q, k, False)
    c.close_bracket(False)
    EAL.save_loaded_asset(s)
    report.append("%s: legs %.0f cm, pelvis at %.0f cm (saddle %.0f), hands or feet miss by at most %.1f cm, clip %.2f s" % (g, leg, at(find("Pelvis")).z + move.z, B["saddle"][1] * 100, short, s.get_play_length()))
"\n".join(report)