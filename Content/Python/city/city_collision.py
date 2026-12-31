"""Turn off collision on facade parts already placed in the open map (one unseen box per front, from city_level.py, blocks instead)."""
import unreal

wp = unreal.WorldPartitionBlueprintLibrary
descs = wp.get_actor_descs()
descs = descs[-1] if isinstance(descs, tuple) else descs
wp.load_actors([d.guid for d in descs if str(d.label).startswith("Facades ")])
n = kept = 0
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if str(a.get_actor_label()).startswith("Facades "):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if c.static_mesh and c.static_mesh.get_name() == "SM_Kit_stoop":
                kept += 1
            else:
                c.modify()
                c.set_collision_profile_name("NoCollision")
                n += 1
"off on %d components, kept on %d, saved %s" % (n, kept, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))