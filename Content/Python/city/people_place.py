"""Put people and dogs into the open city map for the cells in Saved/city.json. Replaces earlier ones."""
import asyncio
import bisect
import json
import math
import random
import re
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL = unreal.EditorAssetLibrary
job = json.load(open(ROOT + "Saved/city.json"))
AREA = job["area"]
cells = {tuple(c) for c in job["cells"]}
PART, PARTS = job.get("part", [0, 1])                # a big area is done in shares by plan number, each in a fresh editor


def mine(i):
    return i % PARTS == PART


def ours(label):
    """Is this one of the actors that the current share replaces?"""
    k = re.search(r"\d+", label)
    return label.startswith("People ") and (not k or mine(int(k.group())))


plan = json.load(open(ROOT + "SourceData/areas/%s/people.json" % AREA))
clips = json.load(open(ROOT + "Saved/people_clips.json"))
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
wp = unreal.WorldPartitionBlueprintLibrary
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
folder = lambda d: str(getattr(d, "folder_path", "")) if hasattr(d, "folder_path") else None      # only this area's people, to save memory
wp.load_actors([d.guid for d in descs if ours(str(d.label)) and folder(d) in (None, "City/%s/People" % AREA)])
for a in actors.get_all_level_actors():
    if ours(str(a.get_actor_label())) and str(a.get_folder_path()) == "City/%s/People" % AREA:
        actors.destroy_actor(a)
rnd, n = random.Random(8 + PART), dict(walk=0, dogs=0, cross=0, stand=0, sit=0, sleep=0)
folk = {"m": [], "f": []}
for p in sorted(EAL.list_assets("/Game/People", True)):
    q = p.split(".")[0].split("/")
    # Male_Adult_17 wears a real sportswear logo, and this city uses no real brands
    if q[-1] == q[-2] and not q[-1].startswith("Dog") and q[-1] != "Male_Adult_17":
        folk["f" if "Female" in q[-1] else "m"].append("/".join(q))
cache = {}


def load(p):
    if p not in cache:
        cache[p] = unreal.load_asset(p)
    return cache[p]


def here(x, y):
    return (math.floor(x / 128), math.floor(y / 128)) in cells


def tidy(a, label):
    a.set_actor_label("People " + label)
    a.set_folder_path("City/%s/People" % AREA)
    a.set_editor_property("is_spatially_loaded", True)


def dress(c, body, clip, rate=1.0):
    """Only set_editor_property survives on Blueprint components; plain setter calls are lost on the next rebuild."""
    s = load(clip)
    d = unreal.SingleAnimationPlayData()
    for k, v in (("anim_to_play", s), ("saved_looping", True), ("saved_playing", True), ("saved_position", rnd.uniform(0, s.get_play_length())), ("saved_play_rate", rate)):
        d.set_editor_property(k, v)
    c.set_editor_property("skeletal_mesh_asset", load(body))
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    c.set_editor_property("animation_data", d)

mover = EAL.load_blueprint_class("/Game/City/BP_StreetMover")
walks = {g: [(k, v["speed"]) for k, v in clips.items() if k.startswith(g + "_walk") and "dog" not in k] for g in "mf"}
bag = {"m": [], "f": []}


def someone(g=None):
    g = g or rnd.choice("mf")
    if not bag[g]:
        bag[g] = folk[g][:]
        rnd.shuffle(bag[g])
    return g, bag[g].pop()


def rest():
    """Save what stands and unload it again: thousands of loaded people fill the memory and the page file."""
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    ds = wp.get_actor_descs()
    ds = ds[-1] if isinstance(ds, tuple) else ds
    wp.unload_actors([d.guid for d in ds if str(d.label).startswith("People ")])
    unreal.SystemLibrary.collect_garbage()


last = 0
for ri, r in enumerate(plan["routes"]):
    if n["walk"] - last > 400:
        last = n["walk"]
        rest()
        await asyncio.sleep(0)
    if not mine(ri) or not all(here(x, y) for x, y, _ in r["points"]):     # the whole loop must be on finished blocks
        continue
    v = rnd.uniform(1.05, 1.35)                      # one pace per lane, so nobody walks through the person ahead
    k = max(2, int(r["length"] / 62))
    for i in range(k):
        g, body = someone()
        cx, cy = r["centre"]
        a = actors.spawn_actor_from_class(mover, unreal.Vector(cx * 100, cy * 100, r["points"][0][2] * 100))
        tidy(a, "walker %d-%d" % (ri, i))
        a.set_editor_property("Speed", v * 100)
        a.set_editor_property("Start", (i + rnd.uniform(-.3, .3)) * r["length"] * 100 / k)
        put = a.set_editor_property
        put("Points", [unreal.Vector(x * 100, y * 100, z * 100) for x, y, z in r["points"]])
        put("Body", load(body))
        if r["dogs"] and rnd.random() < 0.26:      # only where the dog is on the kerb side
            c = clips[g + "_walk_dog_loop"]
            put("Clip", load("/Game/People/Street/%s_walk_dog_loop" % g))
            put("Blend", load("/Game/People/Street/BS_%s_walk_dog" % g))
            put("ClipRate", v / c["speed"])
            for name, val in (("Mid", 22.5), ("Wide", 22.5), ("Restless", .004)):
                put(name, val)
            kind = rnd.choice(("Dog_Beagle_01", "Dog_GermanShepard_01"))
            put("DogBody", load("/Game/People/%s/%s" % (kind, kind)))
            put("DogClip", load("/Game/People/%s/%s_walk" % (kind, kind)))
            put("DogBlend", load("/Game/People/Street/BS_" + kind))
            put("DogRate", v / 1.2)
            neck, h = (16, 36) if "Beagle" in kind else (40, 58), c["hand"]
            p, q = unreal.Vector(h[1] + 5, -h[0], h[2] - 6), unreal.Vector(55 + neck[0], 45, neck[1])
            put("ExtraMesh", load("/Game/People/SM_Leash"))
            put("ExtraPlace", unreal.Transform((p + q) * .5, unreal.MathLibrary.make_rot_from_z(q - p), unreal.Vector(.012, .012, (q - p).length() / 100)))
            n["dogs"] += 1
        else:
            near = [w for w in walks[g] if .75 < v / w[1] < 1.3] or walks[g]
            w = rnd.choice(near)
            put("Clip", load("/Game/People/Street/" + w[0]))
            put("Blend", load("/Game/People/Street/BS_" + w[0][:-5]))
            put("ClipRate", v / w[1])
        put("ClipAt", rnd.uniform(0, 1))
        n["walk"] += 1
    await asyncio.sleep(0)




def on_curve(a, pts, log):
    """The game follows a smooth curve through the points, a little longer than the straight lines the plan measured. Convert."""
    c = a.get_component_by_class(unreal.SplineComponent)
    c.set_spline_points(pts, unreal.SplineCoordinateSpace.WORLD)
    flat, real = [0.0], [0.0]
    for i in range(1, len(pts)):
        flat.append(flat[-1] + math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y))
        real.append(c.get_distance_along_spline_at_spline_point(i))
    out = []
    for s in log:
        i = max(1, min(len(flat) - 1, bisect.bisect_left(flat, s)))
        out.append(real[i - 1] + (real[i] - real[i - 1]) * min(1.0, max(0.0, (s - flat[i - 1]) / max(.01, flat[i] - flat[i - 1]))))
    return out


def fine(p, step=2.0):
    """Extra points on long straight parts, so the curve does not swing out at the corners."""
    out = [p[0]]
    for a, b in zip(p, p[1:]):
        n = max(1, int(math.dist(a[:2], b[:2]) / step))
        out += [[u + (v - u) * k / n for u, v in zip(a, b)] for k in range(1, n + 1)]
    return [unreal.Vector(x * 100, y * 100, z * 100) for x, y, z in out]


rest()
await asyncio.sleep(0)
crosser, st = EAL.load_blueprint_class("/Game/City/BP_Crosser"), .5
for ci, r in enumerate(plan["crossers"]):
    if not mine(ci) or not all(here(x, y) for x, y, _ in r["points"]):
        continue
    g, body = someone()
    a = actors.spawn_actor_from_class(crosser, unreal.Vector(r["at"][0] * 100, r["at"][1] * 100, r["points"][0][2] * 100))
    tidy(a, "crosser %d" % ci)
    log, legs, k = [], r["legs"] + [[r["period"] + 9, r["legs"][-1][1]]], 0
    for i in range(int(r["period"] / st) + 3):
        while legs[k + 1][0] < i * st:
            k += 1
        (t0, s0), (t1, s1) = legs[k], legs[k + 1]
        log.append(100 * (s0 + (s1 - s0) * (i * st - t0) / max(.01, t1 - t0)))
    pts = fine(r["points"])
    log = on_curve(a, pts, log)
    near = [w for w in walks[g] if .75 < r["speed"] / w[1] < 1.3] or walks[g]
    w, idle_clip = rnd.choice(near), "%s_%s" % (g, rnd.choice(("idle_neutral_01", "idle_neutral_02", "idle_waiting_01", "idle_look_around_01")))
    for k, v in dict(Points=pts, Dist=log, Period=r["period"], Offset=(r["late"] * 90.0 - r["go"]) % r["period"], Body=load(body),
                     Clip=load("/Game/People/Street/" + w[0]), Blend=load("/Game/People/Street/BS_" + w[0][:-5]), IdleClip=load("/Game/People/Anim/%s/%s_max" % (idle_clip, idle_clip)), ClipAt=rnd.uniform(0, 1), ClipRate=r["speed"] / w[1]).items():
        a.set_editor_property(k, v)
    n["cross"] += 1
    if ci % 20 == 0:
        await asyncio.sleep(0)


talker = EAL.load_blueprint_class("/Game/City/BP_Talk")


def still(x, y, z, rot, g, body, clip, label):
    """Somebody who stays where they are, with a body nobody walks through (talk_blueprint.py)."""
    a = actors.spawn_actor_from_class(talker, unreal.Vector(x * 100, y * 100, z * 100))
    tidy(a, label)
    s = load(clip)
    for k, v in dict(Rank=-1.0, At=rnd.uniform(0, s.get_play_length() * .95), Body0=load(body), Clip0=s, Spot0=unreal.Transform(unreal.Vector(0, 0, 0), rot, unreal.Vector(1, 1, 1))).items():
        a.set_editor_property(k, v)
    return a


def prop(mesh, x, y, z, yaw, s, label, mat=None):
    a = actors.spawn_actor_from_object(load(mesh), unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    a.set_actor_scale3d(unreal.Vector(*s))
    tidy(a, label)
    c = a.static_mesh_component
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("ld_max_draw_distance", 9000.0)
    if mat:
        c.set_material(0, load(mat))
    return a


idle = [k for k in ("idle_neutral_01", "idle_neutral_02", "idle_neutral_05", "idle_neutral_08", "idle_waiting_01", "idle_look_around_01", "cell_phone_textmessage", "cell_phone_talk_01")]
for i, (x, y, z, yaw) in enumerate(plan["standing"]):
    if mine(i) and here(x, y):
        g, body = someone()
        k = "%s_%s" % (g, rnd.choice(idle))
        still(x, y, z, unreal.Rotator(roll=0, pitch=0, yaw=yaw), g, body, "/Game/People/Anim/%s/%s_max" % (k, k), "standing %d" % i)
        n["stand"] += 1
warm = {"m": [b for b in folk["m"] if b.endswith(("Adult_05", "Adult_06", "Adult_18", "Wood_Male_01", "Adult_12"))], "f": [b for b in folk["f"] if b.endswith(("Adult_07", "Adult_09", "Adult_13", "Adult_08"))]}
for i, (x, y, z, yaw, how) in enumerate(plan["living"]):
    if not mine(i) or not here(x, y):
        continue
    g = rnd.choice("mmf")
    body = rnd.choice(warm[g] or folk[g])
    o, u = (-math.sin(math.radians(yaw)), math.cos(math.radians(yaw))), (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)))
    at = lambda s, d: (x + u[0] * s + o[0] * d, y + u[1] * s + o[1] * d)
    cloth = "/Game/People/MI_Blanket_%s" % rnd.choice("abc")
    if how == "sit":
        px, py = at(0, .16)
        still(px, py, z + .02, unreal.Rotator(roll=0, pitch=0, yaw=yaw), g, body, "/Game/People/Street/%s_ground_sit_%s" % (g, rnd.choice("ab")), "sitting %d" % i)
        px, py = at(0, .4)
        prop("/Engine/BasicShapes/Cube", px, py, z + .012, yaw + 2, (1.0, .8, .012), "mat %d" % i, "/Game/People/MI_Card")
    else:
        px, py = at(-.85, .42)
        # on their back along the wall, head to one side, covered to the chest
        r = unreal.MathLibrary.make_rot_from_zy(unreal.Vector(u[0], u[1], 0) * -1, unreal.Vector(0, 0, 1))
        hx, hy = at(.9, .42)
        still(hx, hy, z + .11, r, g, body, "/Game/People/Anim/%s_idle_breathe_01/%s_idle_breathe_01_max" % (g, g), "sleeping %d" % i)
        px, py = at(0, .42)
        prop("/Engine/BasicShapes/Cube", px, py, z + .02, yaw, (1.95, .8, .03), "mat %d" % i, "/Game/People/MI_Card")
        px, py = at(.2, .42)
        prop("/Game/People/SM_Blanket", px, py, z + .02, yaw, (1.05, 1.12, 1.32), "blanket %d" % i, cloth)
    sd = rnd.choice((-1, 1)) * (.95 if how == "sit" else 1.35)
    px, py = at(sd, .35)
    prop("/Game/Props/trashbag/trashbag_2k", px, py, z, rnd.uniform(0, 360), (1.1, 1.1, 1.0), "bag %d" % i)
    px, py = at(sd * 1.45, .4)
    prop("/Game/Props/cardboard_box_01/cardboard_box_01_2k", px, py, z, yaw + rnd.uniform(-20, 20), (1.1, 1.1, 1.1), "box %d" % i)
    n[how] += 1
saved = unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
# prove it: unload a few walkers, load them again from disk and look
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
some = [d.guid for d in descs if "People walker" in str(d.label)][::60]
wp.unload_actors(some)
await asyncio.sleep(0)
wp.load_actors(some)
check = []
for a in actors.get_all_level_actors():
    if a.get_actor_guid() in some if hasattr(a, "get_actor_guid") else str(a.get_actor_label()).startswith("People walker") and len(check) < 6:
        b = a.get_editor_property("Body")
        check.append("%d points, %s" % (len(a.get_editor_property("Points")), b.get_name() if b else "NO BODY"))
"after reload: %s\n%s | %d different people | saved %s" % (check, n, len(folk["m"]) + len(folk["f"]), saved)