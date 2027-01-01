"""Light and camera for the city, tuned at eye level: a real late-June afternoon, 17:10, and a camera that adapts.

Replaces the look in city_light.py. Sun from azimuth 265, 38 degrees up: one side of an avenue in sun, the other in
sky light, long shadows on the road. The camera exposes like a phone or film camera would, within street limits.
"""
import unreal

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
by = {str(a.get_actor_label()): a for a in actors.get_all_level_actors() if str(a.get_folder_path()) == "Lighting"}
C = unreal.LinearColor
by["Sun"].set_actor_rotation(unreal.Rotator(roll=0, pitch=-38, yaw=-34), False)
sun = by["Sun"].get_component_by_class(unreal.DirectionalLightComponent)
for k, v in dict(intensity=98000.0, light_source_angle=.55, contact_shadow_length=.035, volumetric_scattering_intensity=1.0, cast_cloud_shadows=False).items():
    sun.set_editor_property(k, v)
sky = by["Sky Light"].get_component_by_class(unreal.SkyLightComponent)
sky.set_editor_property("intensity", 1.5)                       # the old 2.2 lit the shade flat, without contact with the ground
air = by["Sky Atmosphere"].get_component_by_class(unreal.SkyAtmosphereComponent)
air.set_editor_property("other_absorption_scale", .0005)          # ozone takes out green: more of it turned dusk purple (round 5), so use less than the usual .0019
air.set_editor_property("mie_scattering_scale", .008)             # summer haze: the horizon pales instead of staying dark blue (usual .004)
fog = by["Haze"].get_component_by_class(unreal.ExponentialHeightFogComponent)
for k, v in dict(fog_density=.0065, fog_height_falloff=.035, start_distance=1200.0, fog_max_opacity=.92, directional_inscattering_exponent=7.0, enable_volumetric_fog=False).items():
    fog.set_editor_property(k, v)
pp = by["Camera Look"]
s = unreal.PostProcessSettings()


def put(k, v):
    s.set_editor_property("override_" + k, True)
    s.set_editor_property(k, v)


put("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
put("auto_exposure_apply_physical_camera_exposure", False)
put("auto_exposure_bias", -.2)
put("auto_exposure_min_brightness", 3.0)          # dusk stays dusk
put("auto_exposure_max_brightness", 14.2)
put("auto_exposure_speed_up", 2.2)
put("auto_exposure_speed_down", 1.4)
put("local_exposure_highlight_contrast_scale", .58)
put("local_exposure_shadow_contrast_scale", .62)
put("local_exposure_detail_strength", 1.08)
put("bloom_intensity", .38)
put("lens_flare_intensity", 0.0)
put("vignette_intensity", .34)
put("scene_fringe_intensity", .05)
put("film_grain_intensity", .22)
put("motion_blur_amount", .28)
put("motion_blur_max", 2.5)
put("film_slope", .90)
put("film_toe", .60)
put("film_shoulder", .30)
put("sharpen", .55)
put("white_temp", 6500.0)
put("color_saturation", unreal.Vector4(.94, .94, .94, 1.0))
put("color_contrast", unreal.Vector4(1.05, 1.05, 1.05, 1.0))
put("color_gain_shadows", unreal.Vector4(1.02, 1.0, .97, 1.0))
put("color_gain_highlights", unreal.Vector4(1.03, 1.0, .96, 1.0))
put("ambient_occlusion_intensity", .6)
put("lumen_scene_lighting_quality", 1.0)
put("lumen_final_gather_quality", 1.0)
put("lumen_reflection_quality", 1.0)
pp.set_editor_property("settings", s)
"look set, saved %s" % unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)