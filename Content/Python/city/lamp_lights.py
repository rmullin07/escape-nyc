"""Light for the street lamps at dusk: BP_LampLight, one per lamp in the cells of Saved/city.json.

Each looks at the Night number once a second and shows or hides its light. No shadows, a short reach and nothing
beyond 90 m, so a street of lamps stays cheap on a small graphics card.
"""
import asyncio
import json
import math
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, BT, P = unreal.EditorAssetLibrary, unreal.BlueprintToolset, "/Game/City/Player"
job = json.load(open(ROOT + "Saved/city.json"))
AREA = job["area"]
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds, BFL = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
old = EAL.does_asset_exist(P + "/BP_LampLight")
bp = unreal.load_asset(P + "/BP_LampLight") if old else BT.create(P, "BP_LampLight", unreal.Actor)
if True:
    par = unreal.AddNewSubobjectParams()
    par.set_editor_property("parent_handle", sds.k2_gather_subobject_data_for_blueprint(bp)[0])
    par.set_editor_property("new_class", unreal.SpotLightComponent)
    par.set_editor_property("blueprint_context", bp)
    h = next((h for h in sds.k2_gather_subobject_data_for_blueprint(bp) if str(BFL.get_variable_name(BFL.get_data(h))) == "Lamp"), None)
    if not h:
        h, why = sds.add_new_subobject(par)
        sds.rename_subobject(h, unreal.Text("Lamp"))
    c = BFL.get_object(BFL.get_data(h))
    c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    for k, v in dict(intensity_units=unreal.LightUnits.LUMENS, intensity=5200.0, attenuation_radius=1700.0, inner_cone_angle=38.0, outer_cone_angle=74.0, use_temperature=True, temperature=3000.0,
                     cast_shadows=False, max_draw_distance=9000.0, max_distance_fade_range=2000.0, source_radius=12.0, specular_scale=.6, visible=False).items():
        c.set_editor_property(k, v)
    c.set_editor_property("relative_rotation", unreal.Rotator(roll=0, pitch=-90, yaw=0))
    BT.compile_blueprint(bp)
    g = BT.get_graph(bp, "EventGraph")
    for n in BT.find_nodes(g, "") if old else []:
        BT.delete_node(n)
    N = lambda ref, x, y=0: BT.create_node(g, ref, unreal.IntPoint(x, y))

    def pin(n, name, out):
        i = BT.get_node_infos([n])[0]
        return next(p.pin_id for p in (i.output_pins if out else i.input_pins) if str(p.name).lower().replace(" ", "") in (name.lower(), "b" + name.lower()))

    tick, get, more, lamp, show = BT.add_event(bp, "ReceiveTick", unreal.IntPoint(0, 0)), N("KismetMaterialLibrary.GetScalarParameterValue", 200, 200), N("KismetMathLibrary.Conv_IntToBool", 600, 200), N("self.Lamp", 500, 350), N("SceneComponent.SetVisibility", 800)
    whole = N("KismetMathLibrary.FTrunc", 400, 200)
    BT.set_pin_value(pin(get, "Collection", False), P + "/MPC_City.MPC_City")
    BT.set_pin_value(pin(get, "ParameterName", False), "Night")
    grid, both = N("KismetMaterialLibrary.GetScalarParameterValue", 300, 0), N("KismetMathLibrary.Multiply_DoubleDouble", 350, 300)      # Night times Power
    BT.set_pin_value(pin(grid, "Collection", False), P + "/MPC_City.MPC_City")
    BT.set_pin_value(pin(grid, "ParameterName", False), "Power")
    BT.connect_pins(pin(get, "ReturnValue", True), pin(both, "A", False))
    BT.connect_pins(pin(grid, "ReturnValue", True), pin(both, "B", False))
    BT.connect_pins(pin(both, "ReturnValue", True), pin(whole, "A", False))
    BT.connect_pins(pin(whole, "ReturnValue", True), pin(more, "InInt", False))
    BT.connect_pins(pin(more, "ReturnValue", True), pin(show, "NewVisibility", False))
    BT.connect_pins(pin(lamp, "Lamp", True), pin(show, "self", False))
    BT.connect_pins(pin(tick, "then", True), pin(get, "execute", False))
    BT.connect_pins(pin(get, "then", True), pin(grid, "execute", False))
    BT.connect_pins(pin(grid, "then", True), pin(show, "execute", False))
    said = [str(q) for q in BT.compile_blueprint(bp)]
    if said:
        raise RuntimeError("lamp blueprint: %s" % said)
    t = unreal.get_default_object(bp.generated_class()).get_editor_property("primary_actor_tick")
    t.set_editor_property("tick_interval", 1.0)
    unreal.get_default_object(bp.generated_class()).set_editor_property("primary_actor_tick", t)
    BT.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
cls, made, F = unreal.load_asset(P + "/BP_LampLight").generated_class(), 0, "City/%s/Lamps" % AREA
for a in actors.get_all_level_actors():
    if str(a.get_folder_path()) == F:
        actors.destroy_actor(a)
mesh = json.load(open(ROOT + "Saved/city_props.json"))["lamp"]
b = unreal.load_asset(mesh["meshes"][0]).get_bounding_box()
# the head of the cobra lamp hangs at the far end of its arm
ax = (b.max.x if abs(b.max.x) > abs(b.min.x) else b.min.x) * .92 / 100
ay = (b.max.y if abs(b.max.y) > abs(b.min.y) else b.min.y) * .92 / 100
ax, ay = (ax, 0) if abs(ax) > abs(ay) else (0, ay)
for i, j in job["cells"]:
    for q in json.load(open(ROOT + "SourceData/areas/%s/plan/cell_%d_%d.json" % (AREA, i, j))).get("props", []):
        if q[0] != "lamp":
            continue
        w = math.radians(q[4] + mesh["turn"])
        a = actors.spawn_actor_from_class(cls, unreal.Vector((q[1] + ax * math.cos(w) - ay * math.sin(w)) * 100, (q[2] + ax * math.sin(w) + ay * math.cos(w)) * 100, q[3] * 100 + b.max.z - 45))
        a.set_actor_label("Lamp light %d" % made)
        a.set_folder_path(F)
        a.set_editor_property("is_spatially_loaded", True)
        made += 1
    await asyncio.sleep(0)
"lamp lights %d, arm %.1f %.1f m, top %.1f m | saved %s" % (made, ax, ay, b.max.z / 100, unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))