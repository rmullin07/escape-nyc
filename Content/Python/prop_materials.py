"""Import the Poly Haven models, build their materials from the supplied maps, save."""
import asyncio
import os
import unreal

ROOT = "D:/EscapeNewYork/SourceAssets/"
MEL, EAL, MP = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty
tools = unreal.AssetToolsHelpers.get_asset_tools()
ST, TC = unreal.MaterialSamplerType, unreal.TextureCompressionSettings


def master(name, masked):
    p = "/Game/Materials/" + name
    m = unreal.load_asset(p) if EAL.does_asset_exist(p) else tools.create_asset(name, "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    y = [0]

    def smp(pn, kind, tex):
        y[0] += 260
        e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -600, y[0])
        e.set_editor_property("parameter_name", pn)
        e.set_editor_property("texture", unreal.load_asset(tex))
        e.set_editor_property("sampler_type", kind)
        return e
    P = "/Game/Surfaces/grey_plaster_02/T_grey_plaster_02_"
    MEL.connect_material_property(smp("Diffuse", ST.SAMPLERTYPE_COLOR, P + "diff"), "RGB", MP.MP_BASE_COLOR)
    MEL.connect_material_property(smp("Normal", ST.SAMPLERTYPE_NORMAL, P + "nor_dx"), "RGB", MP.MP_NORMAL)
    MEL.connect_material_property(smp("Rough", ST.SAMPLERTYPE_MASKS, P + "arm"), "R", MP.MP_ROUGHNESS)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        d = smp("Diffuse", ST.SAMPLERTYPE_COLOR, P + "diff")
        for k, prop in ((0.42, MP.MP_BASE_COLOR), (0.16, MP.MP_SUBSURFACE_COLOR)):   # leaves are dark; light glows through a little
            e = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, y[0])
            e.set_editor_property("const_b", k)
            MEL.connect_material_expressions(d, "RGB", e, "A")
            MEL.connect_material_property(e, "", prop)
        sp = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -250, 0)
        sp.set_editor_property("r", 0.15)
        MEL.connect_material_property(sp, "", MP.MP_SPECULAR)
        MEL.connect_material_property(smp("Alpha", ST.SAMPLERTYPE_MASKS, P + "arm"), "R", MP.MP_OPACITY_MASK)
    else:
        MEL.connect_material_property(smp("Metal", ST.SAMPLERTYPE_MASKS, P + "arm"), "B", MP.MP_METALLIC)
    m.set_editor_property("used_with_nanite", True)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


master("M_Leaf", True)
"leaf material rebuilt"
