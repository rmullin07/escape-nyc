"""Build the master materials and one instance per surface used by the generated meshes."""
import asyncio
import json
import unreal

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
D = "/Game/Materials"
MP = unreal.MaterialProperty
dims = json.load(open("D:/EscapeNewYork/SourceAssets/dimensions.json", encoding="utf-8-sig"))


def tex(s, k):
    return unreal.load_asset("/Game/Surfaces/%s/T_%s_%s" % (s, s, k))


def fresh(name):
    p = "%s/%s" % (D, name)
    m = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset(name, D, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    return m


class G:
    """Thin helper for wiring a material graph."""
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

    def op(self, cls, a, b, oa="", ob="", **kw):
        e = self.n(cls, **kw)
        self.link(a, e, "A", oa)
        self.link(b, e, "B", ob)
        return e

    def scalar(self, name, v, cpd=None):
        e = self.n("ScalarParameter", parameter_name=name, default_value=v)
        if cpd is not None:
            e.set_editor_property("use_custom_primitive_data", True)
            e.set_editor_property("primitive_data_index", cpd)
        return e

    def sample(self, name, t, uv, kind):
        e = self.n("TextureSampleParameter2D", parameter_name=name, texture=t, sampler_type=kind)
        return self.link(uv, e, "UVs")

    def lerp(self, a, b, alpha, oa="", ob="", oc=""):
        e = self.op("LinearInterpolate", a, b, oa, ob)
        return self.link(alpha, e, "Alpha", oc)

    def out(self, e, prop, pin=""):
        if not MEL.connect_material_property(e, pin, prop):
            raise RuntimeError("output failed")


ST = unreal.MaterialSamplerType
s = fresh("M_Surface")
g = G(s)
uv = g.op("Divide", g.n("TextureCoordinate"), g.scalar("SizeM", 1.0))
diff = g.sample("Diffuse", tex("red_brick_03", "diff"), uv, ST.SAMPLERTYPE_COLOR)
nor = g.sample("Normal", tex("red_brick_03", "nor_dx"), uv, ST.SAMPLERTYPE_NORMAL)
arm = g.sample("ARM", tex("red_brick_03", "arm"), uv, ST.SAMPLERTYPE_MASKS)
# Large soft stains break up tiling: a plaster scan sampled at 11 m and 4.3 m.
macro_t = tex("grey_plaster_02", "arm")
big = g.sample("MacroA", macro_t, g.op("Divide", g.n("TextureCoordinate"), g.n("Constant", r=11.0)), ST.SAMPLERTYPE_MASKS)
mid = g.sample("MacroB", macro_t, g.op("Divide", g.n("TextureCoordinate"), g.n("Constant", r=4.3)), ST.SAMPLERTYPE_MASKS)
stain = g.op("Multiply", big, mid, "G", "G")
stain = g.op("Divide", stain, g.scalar("MacroMean", 0.5))
one = g.n("Constant", r=1.0)
stain = g.lerp(one, stain, g.scalar("MacroAmount", 0.35))
# Soot and splash dirt near the pavement.
z = g.n("ComponentMask", r=False, g=False, b=True, a=False)
g.link(g.n("WorldPosition"), z)
h = g.n("Saturate")
g.link(g.op("Divide", z, g.n("Constant", r=220.0)), h)
grime = g.lerp(g.scalar("GrimeAtGround", 0.62), one, h)
tint = g.n("VectorParameter", parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
grey = g.link(diff, g.n("Desaturation"), "", "RGB")
g.link(g.scalar("Desaturate", 0.0), grey, "Fraction")
c = g.op("Multiply", grey, tint, "", "")
c = g.op("Multiply", c, stain)
c = g.op("Multiply", c, grime)
c = g.op("Multiply", c, g.scalar("BuildingBrightness", 1.0, 0))
g.out(c, MP.MP_BASE_COLOR)
flat = g.n("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0))
g.out(g.lerp(flat, nor, g.scalar("NormalAmount", 1.0), "", "RGB"), MP.MP_NORMAL)
rough = g.n("Saturate")
g.link(g.op("Multiply", arm, g.scalar("RoughMul", 1.0), "G"), rough)
g.out(rough, MP.MP_ROUGHNESS)
g.out(g.scalar("Metallic", 0.0), MP.MP_METALLIC)
g.out(arm, MP.MP_AMBIENT_OCCLUSION, "R")
s.set_editor_property("used_with_nanite", True)
MEL.recompile_material(s)
await asyncio.sleep(0)

w = fresh("M_Glass")
g = G(w)
g.out(g.n("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(0.012, 0.014, 0.016, 1)), MP.MP_BASE_COLOR)
g.out(g.scalar("Roughness", 0.05), MP.MP_ROUGHNESS)
g.out(g.scalar("Specular", 0.7), MP.MP_SPECULAR)
# Old panes are never quite flat, so reflections wobble slightly.
nm = g.sample("Waves", tex("grey_plaster_02", "nor_dx"), g.op("Divide", g.n("TextureCoordinate"), g.n("Constant", r=2.7)), ST.SAMPLERTYPE_NORMAL)
g.out(g.lerp(g.n("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0)), nm, g.scalar("WaveAmount", 0.05), "", "RGB"), MP.MP_NORMAL)
w.set_editor_property("used_with_nanite", True)
MEL.recompile_material(w)
await asyncio.sleep(0)

# slot: (scan, tint, extra scalars). Trim and metal reuse scans so nothing is a flat colour.
S = {
    "brick_red": ("red_brick_03", (.85, .78, .75), {}), "brick_red2": ("red_bricks_04", (.85, .8, .78), {}),
    "brick_brown": ("brown_brick_02", (.8, .78, .76), {}), "brick_yellow": ("yellow_brick", (.8, .76, .7), {}),
    "brick_painted": ("painted_brick", (1.0, .95, .86), {"Desaturate": .95}),
    "brownstone": ("red_sandstone_wall", (.62, .5, .45), {"Desaturate": .3}),
    "plaster": ("grey_plaster_02", (.8, .78, .74), {}),
    "stone": ("concrete_floor_02", (.85, .82, .77), {"NormalAmount": .6, "Desaturate": .5}),
    "painttrim": ("grey_plaster_02", (.95, .92, .85), {"NormalAmount": .5, "RoughMul": .8}),
    "cornice": ("rusty_painted_metal", (.35, .38, .34), {"Desaturate": .75, "RoughMul": 1.0, "MacroAmount": .5}),
    "iron": ("concrete_floor_02", (.085, .08, .075), {"Desaturate": .5, "RoughMul": .8, "Metallic": .2}),
    "metal": ("grey_plaster_02", (.09, .09, .095), {"RoughMul": .6, "NormalAmount": .2, "Metallic": .5}),
    "frame": ("grey_plaster_02", (.16, .155, .15), {"RoughMul": .7, "NormalAmount": .3}),
    "door": ("grey_plaster_02", (.13, .06, .04), {"RoughMul": .6, "NormalAmount": .3}),
    "sign": ("rusty_painted_metal", (.16, .2, .17), {"Desaturate": .8, "NormalAmount": .4, "RoughMul": .8}),
    "shoptrim": ("grey_plaster_02", (.14, .14, .14), {"RoughMul": .7, "NormalAmount": .4}),
    "acunit": ("grey_plaster_02", (.62, .6, .55), {"NormalAmount": .3, "MacroAmount": .6}),
    "roof": ("asphalt_02", (.6, .6, .6), {}),
    "asphalt": ("asphalt_02", (.42, .42, .43), {"GrimeAtGround": 1.0, "MacroAmount": .55}),
    "sidewalk": ("concrete_pavement", (.56, .555, .54), {"Desaturate": .4, "GrimeAtGround": 1.0, "MacroAmount": .55}),
    "curb": ("concrete_floor_02", (.55, .545, .53), {"Desaturate": .7, "GrimeAtGround": .9, "MacroAmount": .6}),
    "grass": ("leafy_grass", (.15, .21, .075), {"Desaturate": .15, "MacroAmount": .6, "RoughMul": 1.1}),
    "soil": ("asphalt_02", (.5, .36, .25), {"GrimeAtGround": 1.0}),
    "asphalt_patch": ("asphalt_02", (.25, .25, .26), {"GrimeAtGround": 1.0, "RoughMul": .9}),
    "castiron": ("concrete_floor_02", (.16, .15, .14), {"Desaturate": .6, "Metallic": .6, "GrimeAtGround": 1.0}),
    "galv": ("grey_plaster_02", (.42, .43, .43), {"NormalAmount": .2, "RoughMul": .75, "Metallic": .5}),
    "shutter": ("rusty_metal_shutter", (.8, .8, .8), {"Desaturate": .5}),
    "paint": ("asphalt_02", (3.2, 3.2, 3.1), {"GrimeAtGround": 1.0, "Desaturate": 1.0, "MacroAmount": .6}),
}


def inst(name, parent):
    p = "%s/MI_%s" % (D, name)
    i = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset("MI_" + name, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(i, parent)
    return i


for name, (scan, t, extra) in S.items():
    i = inst(name, s)
    for param, k in (("Diffuse", "diff"), ("Normal", "nor_dx"), ("ARM", "arm")):
        MEL.set_material_instance_texture_parameter_value(i, param, tex(scan, k))
    MEL.set_material_instance_scalar_parameter_value(i, "SizeM", dims[scan][0] / 1000.0)
    MEL.set_material_instance_vector_parameter_value(i, "Tint", unreal.LinearColor(t[0], t[1], t[2], 1))
    for k, v in extra.items():
        MEL.set_material_instance_scalar_parameter_value(i, k, v)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
for name, col, r in (("glass", (.012, .014, .016), .05), ("glass_blind", (.2, .185, .155), .12), ("glass_curtain", (.09, .08, .07), .15)):
    i = inst(name, w)
    MEL.set_material_instance_vector_parameter_value(i, "Color", unreal.LinearColor(*col, 1))
    MEL.set_material_instance_scalar_parameter_value(i, "Roughness", r)
    MEL.update_material_instance(i)
    EAL.save_loaded_asset(i)
for m in (s, w):
    EAL.save_loaded_asset(m)
"materials ready: %d instances" % (len(S) + 3)
