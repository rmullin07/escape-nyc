"""Make a blend for every way of walking: a gesture after a bump at -1, standing at 0, that walk at 1. So people slow down, stop and set off again instead of freezing.

The mover sets the place on that line every frame (avoid.py). Run after people_anim.py; safe to run again.
"""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, OUT = unreal.EditorAssetLibrary, "/Game/People/Street/"
tools, made, bad = unreal.AssetToolsHelpers.get_asset_tools(), 0, []
clips = json.load(open(ROOT + "Saved/people_clips.json"))
jobs = [("BS_" + n[:-5], OUT + n, "/Game/People/Anim/{0}/{0}_max".format("%s_idle_neutral_0%d" % (n[0], 1 + i % 3))) for i, n in enumerate(sorted(clips)) if n.endswith("_loop")]
jobs += [("BS_" + d, "/Game/People/%s/%s_walk" % (d, d), "/Game/People/%s/%s_stand" % (d, d)) for d in ("Dog_Beagle_01", "Dog_GermanShepard_01")]
BUMP = ("gestic_shrug_02", "wave_01", "gestic_listen_deny_01", "gestic_shrug_02", "gestic_talk_excited_01")
for j, (to, walk, idle) in enumerate(jobs):
    hand = "/Game/People/Talk/%s_bump_%s" % (to[3], BUMP[j % len(BUMP)])
    walk, idle = unreal.load_asset(walk), unreal.load_asset(idle)
    hand = unreal.load_asset(hand) if "Dog" not in to and EAL.does_asset_exist(hand) else idle
    if EAL.does_asset_exist(OUT + to):
        b = unreal.load_asset(OUT + to)
    else:
        fac = unreal.BlendSpaceFactory1D()
        fac.set_editor_property("target_skeleton", walk.get_editor_property("skeleton"))
        b = tools.create_asset(to, OUT[:-1], unreal.BlendSpace1D, fac)
    par = list(b.get_editor_property("blend_parameters"))
    for k, v in (("display_name", "Go"), ("min", -1.0), ("max", 1.0), ("grid_num", 8)):
        par[0].set_editor_property(k, v)
    b.set_editor_property("blend_parameters", par)
    s = []
    for a, x in ((hand, -1.0), (idle, 0.0), (walk, 1.0)):
        q = unreal.BlendSample()
        q.set_editor_property("animation", a)
        q.set_editor_property("sample_value", unreal.Vector(x, 0, 0))
        q.set_editor_property("rate_scale", 1.0)
        s.append(q)
    b.set_editor_property("sample_data", s)
    got = [(q.get_editor_property("animation").get_name(), q.get_editor_property("sample_value").x) for q in b.get_editor_property("sample_data")]
    if len(got) != 3:
        bad.append((to, got))
    EAL.save_loaded_asset(b)
    made += 1
"blends %d | wrong %s | example %s" % (made, bad or "none", got)
