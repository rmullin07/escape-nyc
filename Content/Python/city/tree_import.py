"""Import the street trees from Tools/city/make_trees.py and use them for every tree in the city plans."""
import asyncio
import hashlib
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
base = open(ROOT + "Content/Python/build_materials.py", encoding="utf-8").read()
exec(base[:base.index('s = fresh("M_Surface")')])
SRC, DST, CR = ROOT + "SourceAssets/Trees/", "/Game/City/Trees", unreal.LinearColor
REC = ROOT + "Saved/trees_imported.json"
seen = json.load(open(REC)) if os.path.exists(REC) else {}


def custom(g, code, out, pins):
    e = g.n("Custom", code=code, output_type=out)
    arr = []
    for name in pins:
        c = unreal.CustomInput()
        c.set_editor_property("input_name", name)
        arr.append(c)
    e.set_editor_property("inputs", arr)
    for name, v in pins.items():
        g.link(v[0], e, name, v[1]) if isinstance(v, tuple) else g.link(v, e, name)
    return e


F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
m = fresh("MC_leaves")
g = G(m)
# U is a random number per leaf, V how deep in the crown it sits: outer leaves are lighter, a few are yellowing
col = custom(g, """float3 a = lerp(float3(.018, .030, .012), float3(.044, .062, .022), UV.y); a = lerp(a, a.gbr * float3(.9, .8, .6) + float3(.03, .02, 0), 0);
a *= .7 + .65 * frac(UV.x * 7.3); if (UV.x > .985) a = float3(.17, .13, .02); return a * lerp(float3(1.12, .96, .8), float3(.82, 1.02, 1.05), R);""", F3, {"UV": g.n("TextureCoordinate"), "R": g.n("PerInstanceRandom")})
g.out(col, MP.MP_BASE_COLOR)
g.out(g.op("Multiply", col, g.n("Constant3Vector", constant=CR(1.1, 1.15, .6, 1))), MP.MP_SUBSURFACE_COLOR)
g.out(g.n("Constant", r=.62), MP.MP_ROUGHNESS)
g.out(g.n("Constant", r=.25), MP.MP_SPECULAR)
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
m.set_editor_property("two_sided", True)
for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
    m.set_editor_property(f, True)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
b = fresh("MC_bark")
g = G(b)
uv = custom(g, "float a = atan2(N.y, N.x); return float2(a * .35, P.z / 90);", unreal.CustomMaterialOutputType.CMOT_FLOAT2, {"P": g.n("WorldPosition"), "N": g.n("VertexNormalWS")})
d, n, a = g.sample("Diffuse", tex("concrete_floor_02", "diff"), uv, ST.SAMPLERTYPE_COLOR), g.sample("Normal", tex("brown_brick_02", "nor_dx"), uv, ST.SAMPLERTYPE_NORMAL), g.sample("ARM", tex("grey_plaster_02", "arm"), uv, ST.SAMPLERTYPE_MASKS)
g.out(custom(g, "float k = dot(D, .333); return lerp(float3(.07, .055, .042), float3(.21, .18, .145), saturate(k * 1.6 - .1)) * (.7 + .6 * M);", F3, {"D": (d, "RGB"), "M": (a, "G")}), MP.MP_BASE_COLOR)
g.out(g.n("Constant", r=.85), MP.MP_ROUGHNESS)
for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
    b.set_editor_property(f, True)
MEL.recompile_material(b)
EAL.save_loaded_asset(b)
await asyncio.sleep(0)
pipe = unreal.InterchangeGenericAssetsPipeline()
pipe.material_pipeline.set_editor_property("import_materials", False)
pipe.mesh_pipeline.set_editor_property("build_nanite", True)
pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
mgr, new, names = unreal.InterchangeManager.get_interchange_manager_scripted(), 0, []
for f in sorted(os.listdir(SRC)):
    p, h = DST + "/" + f[:-4], hashlib.md5(open(SRC + f, "rb").read()).hexdigest()
    names.append(p)
    if seen.get(p) != h or not EAL.does_asset_exist(p):
        par = unreal.ImportAssetParameters()
        for k, v in dict(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]).items():
            par.set_editor_property(k, v)
        mgr.import_asset(DST, unreal.InterchangeManager.create_source_data(SRC + f), par)
        s = unreal.load_asset(p)
        ns = s.get_editor_property("nanite_settings")
        for k, v in (("shape_preservation", getattr(getattr(unreal, "NaniteShapePreservation", None), "PRESERVE_AREA", None)), ("preserve_area", True)):
            try:
                ns.set_editor_property(k, v)         # keeps crowns full at a distance
                break
            except Exception:
                pass
        s.set_editor_property("nanite_settings", ns)
        seen[p] = h
        new += 1
    s = unreal.load_asset(p)
    slots = list(s.static_materials)
    for q in slots:
        q.set_editor_property("material_interface", m if str(q.material_slot_name) == "leaf" else b)
    s.set_editor_property("static_materials", slots)
    EAL.save_loaded_asset(s)
    json.dump(seen, open(REC, "w"))
    await asyncio.sleep(0)
props = json.load(open(ROOT + "Saved/city_props.json"))
T = lambda *n: dict(meshes=[], alts=[DST + "/SM_Tree_" + x for x in n], unit=.1, turn=0.0)
props["tree_a"] = T("locust_1", "pear_1", "locust_2", "pear_2", "locust_1", "bare_1")
props["tree_b"] = T("plane_1", "plane_2", "locust_2")
props["tree_c"] = T("pear_1", "locust_1", "pear_2", "locust_2", "pear_1", "plane_2", "pear_2", "locust_1")
json.dump(props, open(ROOT + "Saved/city_props.json", "w"), indent=1)
"imported %d of %d trees" % (new, len(names))