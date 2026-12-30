"""Parked taxis: join the split body and wheels into one mesh with two materials, so only the body is yellow. Run city_level.py (props) afterwards."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, REC = unreal.EditorAssetLibrary, ROOT + "Saved/city_props.json"
actors, meshes = unreal.get_editor_subsystem(unreal.EditorActorSubsystem), unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
props = json.load(open(REC))
e = props["car_white_taxi_sedan"]
base = "/Game/Props/cars/white_taxi_sedan/white_taxi_sedan_parked"      # the merge puts SM_ in front of the name
out = base.replace("/white_taxi_sedan_parked", "/SM_white_taxi_sedan_parked")
wp = unreal.WorldPartitionBlueprintLibrary                 # loose parts of an earlier attempt that was saved half done
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
wp.load_actors([d.guid for d in descs if str(d.label).startswith(("SM_white_taxi_sedan_body", "SM_white_taxi_sedan_wheel"))])
loose = [a for a in actors.get_all_level_actors() if str(a.get_actor_label()).startswith(("SM_white_taxi_sedan_body", "SM_white_taxi_sedan_wheel"))]
for a in loose:
    actors.destroy_actor(a)
parts = [actors.spawn_actor_from_object(unreal.load_asset(e["body"]), unreal.Vector(0, 0, 0))]
for p, w in zip(e["wheel"], e["wheels"]):
    parts.append(actors.spawn_actor_from_object(unreal.load_asset(p), unreal.Vector(w[1] * 100, w[0] * 100, w[2] * 100)))
if EAL.does_asset_exist(out):
    EAL.delete_asset(out)
o = unreal.MergeStaticMeshActorsOptions()
o.set_editor_property("base_package_name", base)
o.set_editor_property("destroy_source_actors", False)
o.set_editor_property("spawn_merged_actor", False)
s = o.get_editor_property("mesh_merging_settings")
for k, v in (("pivot_point_at_zero", True), ("merge_materials", False)):
    try:
        s.set_editor_property(k, v)
    except Exception:                                      # the name differs between engine versions; the first part sits at zero anyway
        pass
o.set_editor_property("mesh_merging_settings", s)
try:
    meshes.merge_static_mesh_actors(parts, o)
finally:
    for a in parts:
        actors.destroy_actor(a)
m = unreal.load_asset(out)
n = m.get_editor_property("nanite_settings")
n.set_editor_property("enabled", True)
meshes.set_nanite_settings(m, n, True)
m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
meshes.add_simple_collisions(m, unreal.ScriptCollisionShapeType.BOX)
EAL.save_loaded_asset(m)
b = m.get_bounding_box()
e.update(meshes=[out], scale=[1.0, 1.0, 1.0], turn=-90.0, drop=round(-b.min.z / 100, 4))
json.dump(props, open(REC, "w"), indent=1)
"loose parts removed %d | taxi %s to %s | materials %s | saved True" % (len(loose), [round(v) for v in (b.min.x, b.min.y, b.min.z)], [round(v) for v in (b.max.x, b.max.y, b.max.z)], [str(q.material_interface.get_name()) for q in m.static_materials])