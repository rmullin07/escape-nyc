"""Make street cars out of Epic's City Sample Vehicles (the pack must be in /Game/CitySampleVehicles, see README).

The pack's own layered materials are too heavy for an 8 GB card. Each vehicle becomes: a body with its glass merged in,
four wheels turning round their own middle, and a parked version in one piece, all Nanite, with plain paint, glass and
lights that follow the Night number. Goes to /Game/Props/cars/cs, which is not in the repository.
Saved/sample_cars.json may hold {"only": ["02"], "materials_only": true}.
"""
import asyncio
import json
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
CO, CR, ST = unreal.CustomMaterialOutputType, unreal.LinearColor, unreal.MaterialSamplerType
R, D = "/Game/CitySampleVehicles", "/Game/Props/cars/cs"
tools = unreal.AssetToolsHelpers.get_asset_tools()
F = ROOT + "Saved/sample_cars.json"
opts = json.load(open(F)) if os.path.exists(F) else {}
# number: folder, name inside, kind of vehicle on the street, paint numbers it may have
CARS = {"01": ("vehicle01_Van", "vehVan_vehicle01", "van"), "02": ("vehicle02_Car", "vehCar_vehicle02", "suv"), "03": ("vehicle03_Car", "vehCar_vehicle03", "sedan"), "04": ("vehicle04_Truck", "vehTruck_vehicle04", "pickup"),
        "05": ("vehicle05_Car", "vehCar_vehicle05", "suv"), "06": ("vehicle06_Car", "vehCar_vehicle06", "sport"), "07": ("vehicle07_Car", "vehCar_vehicle07", "hatchback"), "09": ("vehicle09_Van", "vehVan_vehicle09", "bigvan"),
        "11": ("vehicle11_Truck", "vehTruck_vehicle11", "truck"), "12": ("vehicle12_Car", "vehCar_vehicle12", "taxi"), "13": ("vehicle13_Car", "vehCar_vehicle13", "police"), "10": ("vehicle10_Bus", "vehBus_vehicle10", "bus")}
todo = opts.get("only") or list(CARS)
report = []
STEPS = ROOT + "Saved/sample_cars_steps.txt"


def step(*a):
    open(STEPS, "a").write(" ".join(map(str, a)) + "\n")



def fresh(name):
    p = "%s/%s" % (D, name)
    m = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset(name, D, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    return m


class G:
    def __init__(self, m):
        self.m, self.y = m, 0

    def n(self, cls, **kw):
        self.y += 120
        e = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -900, self.y)
        for k, v in kw.items():
            e.set_editor_property(k, v)
        return e

    def link(self, a, b, pin="", out=""):
        if not MEL.connect_material_expressions(a, out, b, pin):
            raise RuntimeError("link failed: %s.%s -> %s.%s" % (a.get_name(), out, b.get_name(), pin))
        return b

    def custom(self, code, out, pins):
        e, arr = self.n("Custom", code=code, output_type=out), []
        for k in pins:
            c = unreal.CustomInput()
            c.set_editor_property("input_name", k)
            arr.append(c)
        e.set_editor_property("inputs", arr)
        for k, v in pins.items():
            self.link(v[0], e, k, v[1]) if isinstance(v, tuple) else self.link(v, e, k)
        return e

    def s(self, name, v):
        return self.n("ScalarParameter", parameter_name=name, default_value=v)

    def out(self, e, prop, pin=""):
        if not MEL.connect_material_property(e, pin, prop):
            raise RuntimeError("output failed")


NIGHT = lambda g: g.n("CollectionParameter", collection=unreal.load_asset("/Game/City/Player/MPC_City"), parameter_name="Night")
NOISE = """struct NF { float h(float3 p) { p = frac(p * float3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return frac((p.x + p.y) * p.z); }
 float n(float3 p) { float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
  return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y), lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z); } } F;
"""
# New York street colours: mostly black, white, silver and grey, now and then blue, red or green
PAINTS = ["float3(%.3f,%.3f,%.3f)" % c for c in ((.010, .010, .011), (.62, .62, .60), (.30, .31, .32), (.10, .105, .11), (.012, .012, .014), (.45, .46, .47), (.012, .022, .055), (.12, .011, .012), (.055, .058, .060), (.60, .59, .55), (.02, .045, .035), (.24, .20, .15), (.70, .32, .012))]


def where(g):
    """Position on the car itself, so dirt sticks to it when it drives or is one of many copies."""
    p = g.n("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    return g.link(g.n("WorldPosition"), p)


def normal(g):
    t = g.n("TextureSampleParameter2D", parameter_name="Normal", texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"), sampler_type=ST.SAMPLERTYPE_NORMAL)
    g.out(t, MP.MP_NORMAL, "RGB")


def finish(m):
    for f in ("used_with_nanite", "used_with_instanced_static_meshes"):
        m.set_editor_property(f, True)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def masters():
    m = fresh("M_CarPaint")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    g = G(m)
    pick = {"I": g.n("PerInstanceCustomData", data_index=0, const_default_value=-1.0), "Q": g.n("ScalarParameter", parameter_name="PaintNumber", default_value=2.0, use_custom_primitive_data=True, primitive_data_index=0), "P": where(g), "Fix": g.s("FixedPaint", -1.0),
            "Burnt": g.s("Burnt", 0.0)}
    c = g.custom(NOISE + """const float3 T[%d] = { %s }; float q = Fix > -.5 ? Fix : I > -.5 ? I : Q; int i = (int)fmod(floor(q), %d); float3 c = T[i] * (.88 + .24 * frac(q * 7.13));
float low = saturate(1 - P.z / 62); float n = F.n(P / 9) * .6 + F.n(P / 3) * .4; float age = frac(q * 3.77);
float dust = saturate(low * low * .9 * (.4 + n) + (.02 + .08 * age) * n); c = lerp(c, float3(.21, .195, .17), dust * .55);
if (Burnt > .5) c = lerp(float3(.018, .016, .015), lerp(float3(.16, .06, .025), float3(.30, .27, .24), F.n(P / 17)), smoothstep(.42, .62, n));
return float4(c, dust);""" % (len(PAINTS), ", ".join(PAINTS), len(PAINTS)), CO.CMOT_FLOAT4, pick)
    rgb, a = g.n("ComponentMask", r=True, g=True, b=True, a=False), g.n("ComponentMask", r=False, g=False, b=False, a=True)
    g.link(c, rgb), g.link(c, a)
    g.out(rgb, MP.MP_BASE_COLOR)
    b = g.s("Burnt", 0.0)
    g.out(g.custom("return B > .5 ? .9 : lerp(.30, .75, D);", CO.CMOT_FLOAT1, {"D": a, "B": b}), MP.MP_ROUGHNESS)
    g.out(g.custom("return B > .5 ? .2 : .25 * (1 - D);", CO.CMOT_FLOAT1, {"D": a, "B": b}), MP.MP_METALLIC)
    g.out(g.custom("return B > .5 ? 0 : saturate(1 - 1.2 * D);", CO.CMOT_FLOAT1, {"D": a, "B": b}), MP.MP_CUSTOM_DATA0)
    g.out(g.custom("return lerp(.04, .35, D);", CO.CMOT_FLOAT1, {"D": a}), MP.MP_CUSTOM_DATA1)
    normal(g)
    finish(m)
    m = fresh("M_CarPart")
    g = G(m)
    col, p = g.n("VectorParameter", parameter_name="Color", default_value=CR(.1, .1, .1, 1)), where(g)
    c = g.custom(NOISE + """float low = saturate(1 - P.z / 60); float n = F.n(P / 8) * .6 + F.n(P / 2.7) * .4; float d = saturate(low * (.35 + .6 * n) * .55 + .035 * n) * Dirt; float3 c = lerp(C.rgb, float3(.17, .155, .135), d * .6);
if (Burnt > .5) c = lerp(float3(.014, .013, .012), float3(.13, .055, .028), smoothstep(.45, .7, n)); return c;""", CO.CMOT_FLOAT3, {"C": col, "P": p, "Dirt": g.s("Dirt", 1.0), "Burnt": g.s("Burnt", 0.0)})
    g.out(c, MP.MP_BASE_COLOR)
    g.out(g.s("Rough", .5), MP.MP_ROUGHNESS)
    g.out(g.s("Metal", 0.0), MP.MP_METALLIC)
    # lamps: weak by day, on at dusk. Parked cars are copies that carry a paint number of their own: their lamps are off
    g.out(g.custom("return I > -.5 ? 0 : G.rgb * lerp(Day, Dusk, N);", CO.CMOT_FLOAT3, {"I": g.n("PerInstanceCustomData", data_index=0, const_default_value=-1.0), "G": g.n("VectorParameter", parameter_name="Glow", default_value=CR(0, 0, 0, 1)), "Day": g.s("GlowDay", 0.0), "Dusk": g.s("GlowDusk", 0.0), "N": NIGHT(g)}), MP.MP_EMISSIVE_COLOR)
    normal(g)
    finish(m)
    m = fresh("M_CarInside")
    g = G(m)
    for n, t, k, prop, pin in (("Color", "/Engine/EngineResources/DefaultTexture", ST.SAMPLERTYPE_COLOR, MP.MP_BASE_COLOR, "RGB"), ("AORM", "/Engine/EngineMaterials/DefaultWhiteGrid", ST.SAMPLERTYPE_LINEAR_COLOR, MP.MP_ROUGHNESS, "G")):
        g.out(g.n("TextureSampleParameter2D", parameter_name=n, texture=unreal.load_asset(t), sampler_type=k), prop, pin)
    normal(g)
    finish(m)


# slot name contains: material, colour, roughness, metal, dirt, glow colour, glow by day, glow at dusk
PARTS = (("carpaint", "paint"), ("graphic", "paint"), ("interior", "inside"), ("licenseplate", "plate"), ("glass_red_inner", None), ("glass_amber_inner", None), ("glass_inner", None),
         ("glass_red", ("lampred", (.22, .004, .004), .08, 0, .3, (1, .03, .015), 0, 260)), ("glass_amber", ("lampamber", (.26, .07, .004), .08, 0, .3, (1, .3, .02), 0, 20)), ("lightbar", ("lampbar", (.05, .06, .30), .1, 0, .2, (.1, .2, 1), 0, 60)),
         ("windshield", ("window", (.010, .012, .013), .03, 0, .25)), ("window", ("window", (.010, .012, .013), .03, 0, .25)), ("glass", ("lampwhite", (.42, .43, .44), .05, .5, .15, (1, .88, .70), 0, 900)),
         ("bulb", ("bulb", (.7, .7, .7), .1, .6, 0)), ("light", ("reflector", (.6, .6, .62), .18, .9, .3)), ("chrome", ("chrome", (.62, .63, .64), .12, 1, .7)), ("mirror", ("mirror", (.75, .76, .78), .03, 1, .2)),
         ("steel", ("steel", (.28, .28, .29), .35, .9, 1)), ("rim", ("rim", (.30, .31, .32), .30, .85, .3)), ("tire", ("tyre", (.014, .014, .015), .86, 0, .18)), ("rubber", ("rubber", (.014, .014, .015), .7, 0, .8)),
         ("gloss", ("gloss", (.013, .013, .014), .22, 0, .7)), ("matte", ("matte", (.022, .022, .023), .6, 0, 1)), ("caliper", ("steel", (.28, .28, .29), .35, .9, 1)), ("undercar", ("under", (.020, .020, .021), .75, .2, 1.5)), ("engine", ("under", (.020, .020, .021), .75, .2, 1.5)))


def kind(slot):
    s = slot.lower()
    return next((v for k, v in PARTS if k in s), ("matte", (.022, .022, .023), .6, 0, 1))


def instance(name, parent, normal_map, vec={}, num={}, maps={}):
    p = "%s/%s" % (D, name)
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset(p.split("/")[-1], p[:p.rindex("/")], unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, unreal.load_asset(D + "/" + parent))
    for k, v in vec.items():
        MEL.set_material_instance_vector_parameter_value(i, k, CR(*v, 1))
    for k, v in num.items():
        MEL.set_material_instance_scalar_parameter_value(i, k, float(v))
    for k, v in dict(maps, **({"Normal": normal_map} if normal_map else {})).items():
        MEL.set_material_instance_texture_parameter_value(i, k, v)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    return i


def texture(src, name):
    """A plain streamed copy, 2048 at most: the project does not use virtual textures."""
    p = "%s/T/%s" % (D, name)
    step("texture", name)
    if not EAL.does_asset_exist(p):
        if not EAL.does_asset_exist(src):
            return None
        t = EAL.duplicate_asset(src, p)
        t.set_editor_property("virtual_texture_streaming", False)
        t.set_editor_property("max_texture_size", 2048)
        report.append("%s %s" % (name, t.get_editor_property("compression_settings")))
        EAL.save_loaded_asset(t)
        del t
        unreal.SystemLibrary.collect_garbage()
    return unreal.load_asset(p)


AU, ME, MT, MA = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshEdits, unreal.GeometryScript_MeshTransforms, unreal.GeometryScript_Materials
ZERO = unreal.Transform()


def take(path, names):
    """Read a mesh and give its pieces the numbers of our own materials. Inner lamp glass is thrown away."""
    m = unreal.DynamicMesh()
    s = unreal.load_asset(path)
    lod = unreal.GeometryScriptMeshReadLOD()
    if LIGHT:                                        # the drawn version instead of the full one: the big vehicles fill the memory otherwise
        lod.set_editor_property("lod_type", unreal.GeometryScriptLODType.RENDER_DATA)
    AU.copy_mesh_from_static_mesh_v2(s, m, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod)
    slots = [str(q.material_slot_name) for q in s.static_materials]
    ids = AU.get_section_material_list_from_static_mesh(s, lod)
    slot_names = [str(v) for v in ids[2]] if len(ids) > 2 else slots
    for i, slot in enumerate(slot_names):
        k = kind(slot)
        if k is None:
            MA.delete_triangles_by_material_id(m, i)
            continue
        k = k if isinstance(k, str) else k[0]
        if k not in names:
            names.append(k)
        MA.remap_material_i_ds(m, i, 100 + names.index(k))
    for j in range(len(names)):
        MA.remap_material_i_ds(m, 100 + j, j)
    b = s.get_bounding_box()
    return m, (b.min, b.max)


def make(mesh, name, names, mats, solid):
    step("mesh", name)
    p = "%s/%s" % (D, name)
    if EAL.does_asset_exist(p):
        s = unreal.load_asset(p)
    else:
        s, why = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh, p, unreal.GeometryScriptCreateNewStaticMeshAssetOptions())
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    o.set_editor_property("enable_recompute_normals", False)
    o.set_editor_property("enable_recompute_tangents", False)
    o.set_editor_property("replace_materials", True)
    o.set_editor_property("new_materials", [mats[k] for k in names])
    o.set_editor_property("new_material_slot_names", [unreal.Name(k) for k in names])
    o.set_editor_property("apply_nanite_settings", True)
    ns = unreal.MeshNaniteSettings()
    ns.set_editor_property("enabled", True)
    o.set_editor_property("new_nanite_settings", ns)
    AU.copy_mesh_to_static_mesh(mesh, s, o, unreal.GeometryScriptMeshWriteLOD(), False)
    if solid:
        s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary     # no subsystem without a window
        E.remove_collisions(s)
        E.add_simple_collisions(s, unreal.ScriptCollisionShapeType.BOX)
    EAL.save_loaded_asset(s)
    return p


step("start")
if opts.get("materials_only") or not all(EAL.does_asset_exist(D + "/" + k) for k in ("M_CarPaint", "M_CarPart", "M_CarInside")):
    masters()
REC = ROOT + "Saved/sample_car_facts.json"
facts = json.load(open(REC)) if os.path.exists(REC) else {}
for no in todo:
    folder, name, sort = CARS[no]
    LIGHT = no in ("09", "10", "11")
    M = "%s/%s/Mesh/" % (R, folder)
    t = {k: texture("%s/%s/Texture/T_%s_%s" % (R, folder, name, k), "T_%s_%s" % (no, k)) for k in ("N", "C", "AORM")}
    mats = {}
    for _, k in PARTS:
        if k is None:
            continue
        if k == "paint":
            mats[k] = instance("MI/MI_%s_paint" % no, "M_CarPaint", t["N"], num={"FixedPaint": {"taxi": 12.35, "police": 1.4, "bus": 1.4}.get(sort, -1.0)})
        elif k == "plate":
            pl = {a: texture("%s/Texture/LicensePlate/T_LicensePlate_%s%s" % (R, "Police_" if sort == "police" else "", b), "T_plate_%s%s" % ("police_" if sort == "police" else "", b)) for a, b in (("Color", "C"), ("AORM", "AORM"))}
            mats[k] = instance("MI/MI_%s_plate2" % no, "M_CarInside", None, maps=pl)
        elif k == "inside":
            mats[k] = instance("MI/MI_%s_inside" % no, "M_CarInside", t["N"], maps={a: b for a, b in (("Color", t["C"]), ("AORM", t["AORM"])) if b})
        else:
            q = list(k) + [(0, 0, 0), 0, 0][len(k) - 5:]
            mats[k[0]] = instance("MI/MI_%s_%s" % (no, q[0]), "M_CarPart", None if q[0] in ("window", "plate") else t["N"], vec={"Color": q[1], "Glow": q[5]}, num={"Rough": q[2], "Metal": q[3], "Dirt": q[4], "GlowDay": q[6], "GlowDusk": q[7]})
    if opts.get("materials_only"):
        continue
    names = []
    body, box = take(M + "SM_%s_No_Wheel" % name, names)
    glass = next(p for p in ("SM_All_Trans_%s" % name, "SM_%s_Trans" % name) if EAL.does_asset_exist(M + p))
    pane, _ = take(M + glass, names)
    ME.append_mesh(body, pane, ZERO)
    wheels, turned = [], []
    for w in ("Front_L", "Front_R", "Rear_L", "Rear_R"):
        p = M + "SM_Wheel_%s_%s" % (w, name)
        if not EAL.does_asset_exist(p):
            report.append("%s has no %s" % (no, p))
            continue
        turned.append((w, p))
    whole = unreal.DynamicMesh()
    wn = []
    ME.append_mesh(whole, body, ZERO)
    paths = []
    for w, p in turned:
        own = []
        m, (lo, hi) = take(p, own)
        c = unreal.Vector((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2)
        both, _ = take(p, names)
        ME.append_mesh(whole, both, ZERO)
        MT.translate_mesh(m, unreal.Vector(-c.x, -c.y, -c.z))
        paths.append(make(m, "SM_%s_%s" % (no, w), own, mats, False))
        wheels.append([round(v / 100, 4) for v in (c.y, c.x, c.z, (hi.z - lo.z) / 2)])
    # ids used by the body only: names grew while the wheels were read, and the body keeps the longer list
    b = make(body, "SM_%s_body" % no, names, mats, True)
    a = make(whole, "SM_%s_parked" % no, names, mats, True)
    facts[no] = dict(sort=sort, body=b, parked=a, wheel=paths, wheels=wheels, length=round((box[1].x - box[0].x) / 100, 2), width=round((box[1].y - box[0].y) / 100, 2), mid=round((box[1].x + box[0].x) / 200, 3), slots=len(names))
    json.dump(facts, open(REC, "w"), indent=1)
    report.append("%s %s: %s" % (no, sort, {k: facts[no][k] for k in ("length", "width", "mid", "slots", "wheels")}))
    unreal.SystemLibrary.collect_garbage()
    await asyncio.sleep(0.2)
"\n".join(report)
