"""Aim the test camera at the spots where two dog walkers will be a few seconds after the game starts."""
import json
import math
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
wp = unreal.WorldPartitionBlueprintLibrary
d = wp.get_actor_descs()
d = d[-1] if isinstance(d, tuple) else d
wp.load_actors([x.guid for x in d if "People walker" in str(x.label)])
out, seen = [], set()
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if not str(a.get_actor_label()).startswith("People walker") or not a.get_editor_property("DogBody"):
        continue
    kind = a.get_editor_property("DogBody").get_name()
    if kind in seen:
        continue
    seen.add(kind)
    p = [(v.x / 100, v.y / 100, v.z / 100) for v in a.get_editor_property("Points")]
    p.append(p[0])
    L = sum(math.dist(u, v) for u, v in zip(p, p[1:]))

    def at(s):
        s %= L
        for u, v in zip(p, p[1:]):
            w = math.dist(u, v)
            if s <= w:
                return [u[i] + (v[i] - u[i]) * s / w for i in range(3)]
            s -= w
        return list(p[0])
    t = 9.0 if not out else 23.0
    s = t * a.get_editor_property("Speed") / 100 + a.get_editor_property("Start") / 100
    q, c = at(s), at(s + 3.6)
    out.append([round(c[0], 2), round(c[1], 2), round(c[2] + 1.0, 2), round(math.degrees(math.atan2(q[1] - c[1], q[0] - c[0])), 1), 14.0])
json.dump({"speed": 5000, "points": out}, open(ROOT + "Saved/perf.json", "w"))
str(out)