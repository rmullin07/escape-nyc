"""The numbers in MPC_City that steer the whole city at once. Run before the blueprints that read them."""
import unreal

P = "/Game/City/Player/MPC_City"
c = unreal.load_asset(P)
have = list(c.get_editor_property("scalar_parameters"))
names = [str(q.get_editor_property("parameter_name")) for q in have]
# Jump: 1 while a test key moves the city, so everything may change at once. Crowd and Traffic: the share of people and cars that are out. Power: lights that still work. Collapse: 0 normal, 1 fallen
for n, v in (("Night", 0.0), ("Crowd", 1.0), ("Traffic", 1.0), ("Power", 1.0), ("Collapse", 0.0), ("Jump", 0.0)):
    if n not in names:
        q = unreal.CollectionScalarParameter()
        q.set_editor_property("parameter_name", n)
        q.set_editor_property("default_value", v)
        have.append(q)
c.set_editor_property("scalar_parameters", have)
"shared values: %s | saved %s" % ([str(q.get_editor_property("parameter_name")) for q in c.get_editor_property("scalar_parameters")], unreal.EditorAssetLibrary.save_loaded_asset(c))