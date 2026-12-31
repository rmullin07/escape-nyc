"""Give the street trees a trunk to bump into: a thin box, so nobody is stopped by the leaves."""
import unreal

EAL, GC, ME = unreal.EditorAssetLibrary, unreal.GeometryScript_Collision, unreal.GeometryScript_Primitives
o = unreal.GeometryScriptCollisionFromMeshOptions()
o.set_editor_property("method", unreal.GeometryScriptCollisionGenerationMethod.ALIGNED_BOXES)
o.set_editor_property("emit_transaction", False)
seen = []
for p in EAL.list_assets("/Game/City/Trees", False):
    if "SM_Tree_" not in p:
        continue
    s, m = unreal.load_asset(p.split(".")[0]), unreal.DynamicMesh()
    # the meshes are 10 m tall and scaled per tree
    ME.append_box(m, unreal.GeometryScriptPrimitiveOptions(), unreal.Transform(unreal.Vector(0, 0, 150)), 34, 34, 300, 0, 0, 0, unreal.GeometryScriptPrimitiveOriginMode.CENTER)
    GC.set_static_mesh_collision_from_mesh(m, s, o)
    b = s.get_editor_property("body_setup")
    b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    EAL.save_loaded_asset(s)
    seen.append((s.get_name(), str(b.get_editor_property("agg_geom").export_text()).count("Center="), round(s.get_bounds().box_extent.z * 2)))
"trunks: %s" % seen
