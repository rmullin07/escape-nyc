"""Give the light cars and the bike a simple box to bump into. Works without a window, where the editor's own tool for it is missing."""
import json
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, GC, ME = unreal.EditorAssetLibrary, unreal.GeometryScript_Collision, unreal.GeometryScript_Primitives
o = unreal.GeometryScriptCollisionFromMeshOptions()
o.set_editor_property("method", unreal.GeometryScriptCollisionGenerationMethod.ALIGNED_BOXES)
o.set_editor_property("emit_transaction", False)
paths = [f[k] for f in json.load(open(ROOT + "Saved/sample_car_facts.json")).values() for k in ("body", "parked")]
seen = []
for p in paths:
    s = unreal.load_asset(p)
    b = s.get_bounds()
    e, c, m = b.box_extent, b.origin, unreal.DynamicMesh()
    # mirrors stick out, so the box is a little narrower than the bounds
    ME.append_box(m, unreal.GeometryScriptPrimitiveOptions(), unreal.Transform(unreal.Vector(c.x, c.y, c.z)), e.x * 2 - 6, e.y * 1.76, e.z * 2 - 4, 0, 0, 0, unreal.GeometryScriptPrimitiveOriginMode.CENTER)
    GC.set_static_mesh_collision_from_mesh(m, s, o)
    EAL.save_loaded_asset(s)
    seen.append(str(s.get_editor_property("body_setup").get_editor_property("agg_geom").export_text()).count("Center="))
    del s
    unreal.SystemLibrary.collect_garbage()
"boxes per car mesh: %s" % seen
