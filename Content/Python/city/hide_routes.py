"""Hide the routes of people and cars in the Blueprints that are already placed: test builds spend time on drawing them. New ones are built hidden."""
import unreal
EAL, B, out = unreal.EditorAssetLibrary, unreal.SubobjectDataBlueprintFunctionLibrary, []
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
for p in EAL.list_assets("/Game/City", True):
    p = p.split(".")[0]
    if not p.split("/")[-1].startswith("BP_"):
        continue
    bp = unreal.load_asset(p)
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        c = B.get_object(B.get_data(h))
        if isinstance(c, unreal.SplineComponent):
            c.set_editor_property("visible", False)
            unreal.BlueprintEditorLibrary.compile_blueprint(bp)
            EAL.save_loaded_asset(bp)
            out.append(p.split("/")[-1])
"routes hidden in %s" % out
