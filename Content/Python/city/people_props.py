"""Blanket mesh and the plain cloth, cardboard and leash materials."""
import math
import os
import random
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
tools = unreal.AssetToolsHelpers.get_asset_tools()
rnd = random.Random(3)
# body-shaped mound, 1.5 m long, folds from summed waves, edge lying on the ground
nx, ny, v, f = 60, 36, [], []
waves = [(rnd.uniform(3, 14), rnd.uniform(3, 16), rnd.uniform(0, 6.3), rnd.uniform(.003, .009)) for _ in range(9)]
for i in range(nx + 1):
    for j in range(ny + 1):
        s, t = i / nx * 2 - 1, j / ny * 2 - 1
        body = max(0.0, 1 - abs(t * 1.45) ** 2.4) ** .5
        h = .025 + .23 * body * (1 - .35 * max(0, -s) ** 2) * (1 if abs(s) < .93 else max(.1, 1 - (abs(s) - .93) * 9))
        h += sum(a * math.sin(p * s + q * t + o) for p, q, o, a in waves) * (.4 + body)
        v.append((s * .78 * 100, t * (.44 + .03 * math.sin(5 * s)) * 100, max(1.0, h * 100)))
for i in range(nx):
    for j in range(ny):
        a = i * (ny + 1) + j + 1
        f.append((a, a + ny + 1, a + ny + 2, a + 1))
os.makedirs(ROOT + "SourceAssets/People", exist_ok=True)
src = ROOT + "SourceAssets/People/SM_Blanket.obj"
with open(src, "w") as o:
    # OBJ is read as Y up here like the kit: write x, z, y
    for x, y, z in v:
        o.write("v %.3f %.3f %.3f\n" % (x, y, z))
    for i in range(nx + 1):
        for j in range(ny + 1):
            o.write("vt %.4f %.4f\n" % (i / nx * 3, j / ny * 2))
    for q in f:
        o.write("f " + " ".join("%d/%d" % (k, k) for k in q) + "\n")
p = "/Game/People/M_Plain"
if EAL.does_asset_exist(p):
    m = unreal.load_asset(p)
    MEL.delete_all_material_expressions(m)
else:
    m = tools.create_asset("M_Plain", "/Game/People", unreal.Material, unreal.MaterialFactoryNew())
if True:
    m.set_editor_property("two_sided", True)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, 0)
    c.set_editor_property("parameter_name", "Colour")
    nz = MEL.create_material_expression(m, unreal.MaterialExpressionNoise, -700, 250)
    nz.set_editor_property("scale", 0.9)
    nz.set_editor_property("output_min", 0.8)
    nz.set_editor_property("output_max", 1.08)
    x = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, 0)
    MEL.connect_material_expressions(c, "", x, "A")
    MEL.connect_material_expressions(nz, "", x, "B")
    MEL.connect_material_property(x, "", MP.MP_BASE_COLOR)
    k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -350, 300)
    k.set_editor_property("r", 0.93)
    MEL.connect_material_property(k, "", MP.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
for n, col in (("Blanket_a", (.10, .12, .16)), ("Blanket_b", (.20, .17, .13)), ("Blanket_c", (.16, .07, .06)), ("Card", (.33, .23, .14)), ("Leash", (.02, .02, .025))):
    q = "/Game/People/MI_" + n
    i = unreal.load_asset(q) if EAL.does_asset_exist(q) else tools.create_asset("MI_" + n, "/Game/People", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, unreal.load_asset(p))
    MEL.set_material_instance_vector_parameter_value(i, "Colour", unreal.LinearColor(*col, 1))
    EAL.save_loaded_asset(i)
if not EAL.does_asset_exist("/Game/People/SM_Leash"):
    l = EAL.duplicate_asset("/Engine/BasicShapes/Cylinder", "/Game/People/SM_Leash")
    l.set_material(0, unreal.load_asset("/Game/People/MI_Leash"))
    EAL.save_loaded_asset(l)
t = unreal.AssetImportTask()
t.filename, t.destination_path, t.destination_name, t.automated, t.save, t.replace_existing = src, "/Game/People", "SM_Blanket", True, True, True
tools.import_asset_tasks([t])
b = unreal.load_asset("/Game/People/SM_Blanket").get_bounding_box()
"blanket min %s max %s" % (b.min, b.max)