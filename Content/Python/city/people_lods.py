"""Give every person and dog lighter versions for use at a distance."""
import asyncio
import unreal

EAL = unreal.EditorAssetLibrary
S = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
report = []
for p in sorted(EAL.list_assets("/Game/People", True)):
    q = p.split(".")[0].split("/")
    if q[-1] != q[-2]:
        continue
    m = unreal.load_asset(p)
    if not isinstance(m, unreal.SkeletalMesh) or S.get_lod_count(m) >= 4:
        continue
    ok = S.regenerate_lod(m, 4, True, False)
    EAL.save_loaded_asset(m)
    report.append("%s %s: %s" % (q[-1], "ok" if ok else "FAILED", [S.get_num_verts(m, i) for i in range(S.get_lod_count(m))]))
    await asyncio.sleep(0)
"\n".join(report) or "all have them"
