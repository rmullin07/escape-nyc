"""Dress the street: trees and lamps at their real positions, plus cars, trash and hydrants."""
import asyncio
import json
import math
import random
import unreal

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
block = json.load(open("D:/EscapeNewYork/SourceData/block.json", encoding="utf-8"))
L, rnd = block["length_m"], random.Random(11)
for a in actors.get_all_level_actors():
    if a.get_folder_path() == "Props":
        actors.destroy_actor(a)


def mat(folder, slot, stem, leaf=False, alpha=None):
    p = "/Game/Materials/MI_" + slot
    if not EAL.does_asset_exist(p):
        tools.create_asset("MI_" + slot, "/Game/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    i = unreal.load_asset(p)
    MEL.set_material_instance_parent(i, unreal.load_asset("/Game/Materials/" + ("M_Leaf" if leaf else "M_Prop")))
    for par, k in (("Diffuse", "diff"), ("Normal", "nor_gl"), ("Rough", "rough"), ("Metal", "metal"), ("Alpha", "alpha")):
        tp = "/Game/Props/%s/T_%s_%s_2k" % (folder, stem, k)
        if EAL.does_asset_exist(tp):
            MEL.set_material_instance_texture_parameter_value(i, par, unreal.load_asset(tp))
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
    return i


def dress(folder, mesh, table):
    m = unreal.load_asset("/Game/Props/%s/%s" % (folder, mesh))
    slots = list(m.static_materials)
    for s in slots:
        s.set_editor_property("material_interface", table[str(s.material_slot_name)])
    m.set_editor_property("static_materials", slots)
    EAL.save_loaded_asset(m)
    return m


hyd = mat("fire_hydrant", "fire_hydrant_aged", "fire_hydrant_aged")
can = mat("metal_trash_can", "metal_trash_can", "metal_trash_can")
canr = mat("metal_trash_can", "metal_trash_can_rust", "metal_trash_can_rust")
T = "tree_small_02"
tree = dress(T, T + "_2k", {T + "_branches": mat(T, T + "_branches", T + "_branch"), T + "_trunk": mat(T, T + "_trunk", T),
                            T + "_leaves": mat(T, T + "_leaves", T + "_leaves", True)})
await asyncio.sleep(0)
one = lambda f: dress(f, f + "_2k", {f: mat(f, f, f)})
bag, box, util = one("trashbag"), one("cardboard_box_01"), one("utility_box_01")
hydrant = [dress("fire_hydrant", "fire_hydrant%s_aged" % s, {"fire_hydrant_aged": hyd}) for s in ("", "_cap_01", "_cap_02", "_cap_03", "_chain")]
cans = [[dress("metal_trash_can", n + s, {n: mm}) for s in ("", "_handle_left", "_handle_right")]
        for n, mm in (("metal_trash_can", can), ("metal_trash_can_rust", canr))]
await asyncio.sleep(0)


def put(mesh, x, y, z=0.15, yaw=0.0, scale=1.0, label="", roll=0.0, pitch=0.0):
    a = actors.spawn_actor_from_object(mesh, unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw))
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    a.set_folder_path("Props")
    a.set_actor_label(label or mesh.get_name())
    return a


for t in block["trees"]:                              # real positions, sized from the recorded trunk
    h = min(10.5, 5.5 + t["trunk_cm"] * 0.12)
    put(tree, t["x"], math.copysign(6.05, t["y"]), 0.14, rnd.uniform(0, 360), h / 4.56, "Tree " + str(t["species"]))
lamp = unreal.load_asset("/Game/Block/SM_CobraLamp")
for p in block["props"]:
    if p["kind"] == "street_lamp" and 15 < p["x"] < L - 15:
        s = 1 if p["y"] > 0 else -1
        put(lamp, p["x"], s * 5.65, 0.15, 180 if s > 0 else 0, 1, "Street lamp")
hyd_at = ((64.0, 1), (150.0, -1))
for x, s in hyd_at:
    for m in hydrant:
        put(m, x, s * 5.75, 0.15, 90 if s < 0 else -90, 1, "Hydrant")
put(util, 112, 5.8, 0.15, 90, 1, "Utility box")
fronts = [b for b in block["buildings"] if b["street_front"]]
for b in fronts:
    xs = [q[0] for w in b["street_walls"] for q in w]
    if not xs:
        continue
    s, x0, x1 = (1 if b["side"] == "south" else -1), min(xs), max(xs)
    if rnd.random() < 0.45:                           # cans against the wall
        kind = rnd.choice(cans)
        for k in range(rnd.randint(1, 3)):
            x, yaw = x0 + 0.6 + k * 0.72, rnd.uniform(0, 360)
            if not b["shop"]:
                for m in kind:
                    put(m, x, s * (b["setback_m"] - 0.42), 0.15, yaw, 1, "Trash can")
    if rnd.random() < 0.38:                           # collection-day bags at the kerb
        cx = rnd.uniform(x0 + 1.5, max(x0 + 1.6, x1 - 1.5))
        if all(abs(cx - t["x"]) > 1.8 for t in block["trees"] if t["y"] * s > 0):
            for k in range(rnd.randint(3, 8)):
                put(bag, cx + rnd.uniform(-1.1, 1.1), s * rnd.uniform(5.65, 6.3), 0.14 + (0.33 if k > 4 else 0), rnd.uniform(0, 360),
                    rnd.uniform(0.95, 1.35), "Trash bag", rnd.uniform(-12, 12), rnd.uniform(-12, 12))
            for k in range(rnd.randint(0, 3)):
                put(box, cx + rnd.uniform(-1.4, 1.4), s * rnd.uniform(5.7, 6.5), 0.15, rnd.uniform(0, 360), rnd.uniform(0.9, 1.4), "Box")
    await asyncio.sleep(0)
# Fictional shop names on the sign bands.
NAMES = ["LENA'S DINER", "AVENUE HARDWARE", "MOON DRAGON NOODLES", "SECOND SPIN RECORDS", "KOSTYA SHOE REPAIR", "EAST SIDE PHARMACY",
         "NIGHT OWL DELI", "BLUE DOOR TATTOO", "PAPER LANTERN TEA", "ORCHID LAUNDROMAT", "FOUR CORNERS PIZZA", "GRAND LOCKSMITH",
         "TILLY'S VINTAGE", "SAFFRON KITCHEN", "ROOK & PAWN BOOKS", "HOLLIS BARBER SHOP", "CITY LIQUORS", "UNION CAFE"]
k = 0
for b in fronts:
    if not b["shop"]:
        continue
    for w0, w1 in b["street_walls"]:
        width = abs(w1[0] - w0[0])
        if width <= 3.5 or b["height_m"] < 4.2:
            continue
        s = 1 if b["side"] == "south" else -1
        txt = NAMES[k % len(NAMES)]
        k += 1
        cx, cy = (w0[0] + w1[0]) / 2, (w0[1] + w1[1]) / 2
        a = actors.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(cx * 100, (cy - s * 0.155) * 100, 348), unreal.Rotator(roll=0, pitch=0, yaw=-90 * s))
        c = a.text_render
        c.set_text(txt)
        c.set_editor_property("world_size", min(38.0, width * 100 * 0.8 / (len(txt) * 0.62)))
        c.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
        c.set_editor_property("vertical_alignment", unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
        c.set_text_render_color(rnd.choice((unreal.Color(r=200, g=190, b=165, a=255), unreal.Color(r=165, g=35, b=28, a=255), unreal.Color(r=190, g=145, b=50, a=255))))
        a.set_folder_path("Props")
        a.set_actor_label("Sign " + txt)
# No parked cars yet: the only car shipped with Unreal is a futuristic concept that looks wrong here.
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
"props %d" % sum(a.get_folder_path() == "Props" for a in actors.get_all_level_actors())
