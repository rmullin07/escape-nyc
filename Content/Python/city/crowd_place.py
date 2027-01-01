"""Put the crowd of the busy streets (SourceData/areas/<area>/busy.json, see plan_busy.py) into the open map. Replaces the earlier crowd."""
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
VISITS = job.get("only") == "visits"                 # only the people who go in and out of shops (plan_visits.py)
GROUPS = job.get("only") == "groups"                 # only those who stand and talk
PART, PARTS = job.get("part", [0, 1])                # a big area is done in shares by plan number, each in a fresh editor


def mine(i):
    return i % PARTS == PART


def ours(label):
    """Is this one of the actors that the current share replaces?"""
    k = re.search(r"\d+", label)
    return label.startswith("Crowd ") and ("visitor" in label) == VISITS and (not GROUPS or " group " in label) and (not k or mine(int(k.group())))


plan = json.load(open(ROOT + "SourceData/areas/%s/busy.json" % AREA)) if not VISITS else dict(walkers=[], routes=[], groups=[], crossers=json.load(open(ROOT + "SourceData/areas/%s/visits.json" % AREA))["visits"])
if GROUPS:
    plan.update(walkers=[], routes=[], crossers=[])
clips = json.load(open(ROOT + "Saved/people_clips.json"))
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
wp = unreal.WorldPartitionBlueprintLibrary
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
folder = lambda d: str(getattr(d, "folder_path", "")) if hasattr(d, "folder_path") else None      # only this area's people, to save memory
wp.load_actors([d.guid for d in descs if ours(str(d.label)) and folder(d) in (None, "City/%s/Crowd" % AREA)])
for a in actors.get_all_level_actors():
    if ours(str(a.get_actor_label())) and str(a.get_folder_path()) == "City/%s/Crowd" % AREA:
        actors.destroy_actor(a)
rnd, n = random.Random(80 + PART), dict(walk=0, cross=0, stand=0)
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
    a.set_actor_label("Crowd " + label)
    a.set_folder_path("City/%s/Crowd" % AREA)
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
STREET = "/Game/People/Street/"
walks = {g: [(k, v["speed"]) for k, v in clips.items() if k.startswith(g + "_walk") and "dog" not in k] for g in "mf"}
runs = {g: [(k, v["speed"]) for k, v in clips.items() if k.startswith(g + "_run")] for g in "mf"}
SPORT = {g: [b for b in folk[g] if "Sports" in b] for g in "mf"}
WORK = ("Delivery", "Wood", "Construction", "Chef", "Medical", "Business", "Sports")     # these are recognised at once, so there are few of them
bag = {"m": [], "f": []}


def someone(g=None):
    g = g or rnd.choice("mf")
    if not bag[g]:
        bag[g] = [b for b in folk[g] if not any(w in b for w in WORK)] * 2 + [b for b in folk[g] if "Business" in b or any(w in b for w in WORK) and rnd.random() < .5]
        rnd.shuffle(bag[g])
    return g, bag[g].pop()


def blend(clip):
    """Standing to walking (people_moves.py)."""
    return load(STREET + "BS_" + clip[:-5])


def gait(g, pace, kind="one"):
    """A way of walking whose natural speed is near this pace: the feet slide least. Returns the clip and how much faster it has to play."""
    pool = runs[g] if kind == "run" else walks[g]
    if kind == "slow":
        pool = [w for w in pool if "slow" in w[0] or "stroll" in w[0]] or pool
    near = [w for w in pool if .86 < pace / w[1] < 1.16] or sorted(pool, key=lambda w: abs(math.log(pace / w[1])))[:2]
    w = rnd.choice(near)
    return w[0], pace / w[1]


def rest():
    """Save what stands and unload it again: thousands of loaded people fill the memory and the page file."""
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    ds = wp.get_actor_descs()
    ds = ds[-1] if isinstance(ds, tuple) else ds
    wp.unload_actors([d.guid for d in ds if str(d.label).startswith("Crowd ")])
    unreal.SystemLibrary.collect_garbage()


last = 0
for wi, (ri, start, pace, rank, kind, side) in enumerate(plan["walkers"]):
    r = plan["routes"][ri]
    if not mine(wi) or not all(here(x, y) for x, y, _ in r["points"]):
        continue
    if n["walk"] - last >= 400:
        last = n["walk"]
        rest()
        await asyncio.sleep(0)
    g, body = someone()
    if kind == "run":
        body = rnd.choice(SPORT[g] or [body])
    x0, y0 = sum(p[0] for p in r["points"]) / len(r["points"]), sum(p[1] for p in r["points"]) / len(r["points"])
    # the resting place is the seed for the clothes, so no two share it
    a = actors.spawn_actor_from_class(mover, unreal.Vector((x0 + rnd.uniform(-15, 15)) * 100, (y0 + rnd.uniform(-15, 15)) * 100, r["points"][0][2] * 100))
    tidy(a, "walker %d" % wi)
    clip, rate = ("%s_walk_dog_loop" % g, pace / clips["%s_walk_dog_loop" % g]["speed"]) if kind == "dog" else gait(g, pace, kind)
    put = dict(Rank=rank, Speed=pace * 100, Start=start * r["length"] * 100, Points=[unreal.Vector(x * 100, y * 100, z * 100) for x, y, z in r["points"]], Body=load(body),
               Clip=load(STREET + clip), Blend=blend(clip), ClipRate=rate, ClipAt=rnd.uniform(0, 1), Side=side * 100, Restless={"stop": .008, "slow": .003, "dog": .004, "two": .0015}.get(kind, 0.0))
    if kind == "two":                                # side by side, 62 cm apart, the lane between them
        h, other = someone({"m": "f", "f": "m"}[g] if rnd.random() < .62 else g)
        while other == body:
            h, other = someone(g)
        c2, r2 = gait(h, pace)
        put.update(MateBody=load(other), MateBlend=blend(c2), MateRate=r2, MateAt=rnd.uniform(0, 1), Mid=31.0, Wide=31.0, Side=-31.0)
    if kind == "dog":
        c, dog = clips[g + "_walk_dog_loop"], rnd.choice(("Dog_Beagle_01", "Dog_GermanShepard_01"))
        neck, h = (16, 36) if "Beagle" in dog else (40, 58), c["hand"]
        p, q = unreal.Vector(h[1] + 5, -h[0], h[2] - 6), unreal.Vector(55 + neck[0], 45, neck[1])
        put.update(DogBody=load("/Game/People/%s/%s" % (dog, dog)), DogClip=load("/Game/People/%s/%s_walk" % (dog, dog)), DogBlend=load(STREET + "BS_" + dog), DogRate=pace / 1.2, Mid=22.5, Wide=22.5, Side=-22.5,
                   ExtraMesh=load("/Game/People/SM_Leash"), ExtraPlace=unreal.Transform((p + q) * .5, unreal.MathLibrary.make_rot_from_z(q - p), unreal.Vector(.012, .012, (q - p).length() / 100)))
    for k, v in put.items():
        a.set_editor_property(k, v)
    n["walk"] += 1
    if wi % 40 == 0:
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
    a = actors.spawn_actor_from_class(crosser, unreal.Vector((r["at"][0] + rnd.uniform(-9, 9)) * 100, (r["at"][1] + rnd.uniform(-9, 9)) * 100, r["points"][0][2] * 100))
    tidy(a, ("visitor %d" if VISITS else "crosser %d") % ci)
    log, legs, k = [], r["legs"] + [[r["period"] + 9, r["legs"][-1][1]]], 0
    for i in range(int(r["period"] / st) + 3):
        while legs[k + 1][0] < i * st:
            k += 1
        (t0, s0), (t1, s1) = legs[k], legs[k + 1]
        log.append(100 * (s0 + (s1 - s0) * (i * st - t0) / max(.01, t1 - t0)))
    pts = fine(r["points"])
    log = on_curve(a, pts, log)
    w, idle_clip = gait(g, r["speed"]), "%s_%s" % (g, rnd.choice(("idle_neutral_01", "idle_neutral_02", "idle_waiting_01", "idle_look_around_01")))
    for k, v in dict(Rank=r["rank"], Points=pts, Dist=log, Period=r["period"], Offset=(r["late"] * 90.0 - r["go"]) % r["period"], Body=load(body),
                     Clip=load(STREET + w[0]), Blend=blend(w[0]), IdleClip=load("/Game/People/Anim/%s/%s_max" % (idle_clip, idle_clip)), ClipAt=rnd.uniform(0, 1), ClipRate=w[1]).items():
        a.set_editor_property(k, v)
    n["cross"] += 1
    if ci % 20 == 0:
        await asyncio.sleep(0)


talker = EAL.load_blueprint_class("/Game/City/BP_Talk") if plan["groups"] else None
scripts = {k: sorted({q.split(".")[0].split("_")[-2] for q in EAL.list_assets("/Game/People/Talk", False) if "m_talk%d_" % k in q}) for k in (2, 4)}
alone = {g: [q.split(".")[0] for q in EAL.list_assets("/Game/People/Talk", False) if "/%s_alone_" % g in q] for g in "mf"}
for i, p in enumerate(plan["groups"]):
    k = len(p["folk"])
    if not mine(i) or not all(here(q[0], q[1]) for q in p["folk"]):
        continue
    x, y, z = (sum(q[j] for q in p["folk"]) / k for j in range(3))
    a = actors.spawn_actor_from_class(talker, unreal.Vector(x * 100, y * 100, z * 100))
    tidy(a, "group %d" % i)
    a.set_editor_property("Rank", p["rank"])
    a.set_editor_property("At", rnd.uniform(0, 24))
    size = 2 if k == 2 else 4
    script, parts, seen = rnd.choice(scripts[size]), rnd.sample(range(size), k), set()
    for j, (u, v, w, yaw) in enumerate(p["folk"]):
        g, body = someone()
        while body in seen:
            g, body = someone()
        seen.add(body)
        a.set_editor_property("Body%d" % j, load(body))
        a.set_editor_property("Clip%d" % j, load(rnd.choice([q for q in alone[g] if "_%s_" % p["solo"] in q] or [q for q in alone[g] if "_wait_" in q]) if k == 1 else "/Game/People/Talk/%s_talk%d_%s_%d" % (g, size, script, parts[j])))
        a.set_editor_property("Spot%d" % j, unreal.Transform(unreal.Vector((u - x) * 100, (v - y) * 100, (w - z) * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw - 90), unreal.Vector(1, 1, 1)))
    if k > 1 or p["solo"] == "phone":
        a.set_editor_property("Voice", load("/Game/City/Sound/talk_" + ("d" if k > 2 else rnd.choice("abc"))))
        a.set_editor_property("Loud", .55 if k > 1 else .32)
    n["stand"] += k
    if i % 20 == 0:
        await asyncio.sleep(0)
"crowd %s | saved %s" % (n, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
