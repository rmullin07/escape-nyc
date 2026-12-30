"""Physically based sun, sky and exposure for St Marks Place, plus a street-level camera."""
import unreal

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in actors.get_all_level_actors():
    if a.get_folder_path() == "Lighting":
        actors.destroy_actor(a)


def add(cls, label, loc=(0, 0, 0), rot=None):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), rot or unreal.Rotator(0, 0, 0))
    a.set_actor_label(label)
    a.set_folder_path("Lighting")
    return a


# Real sun for New York in late June, about 11:30: azimuth ~135 degrees, 63 degrees up.
# The street heads about azimuth 119, so the sun shines nearly along it and reaches the pavement.
sun = add(unreal.DirectionalLight, "Sun", (0, 0, 5000), unreal.Rotator(roll=0, pitch=-63, yaw=-164))
c = sun.get_component_by_class(unreal.DirectionalLightComponent)
c.set_mobility(unreal.ComponentMobility.MOVABLE)
c.set_editor_property("intensity", 85000.0)
c.set_editor_property("light_source_angle", 0.53)
c.set_editor_property("atmosphere_sun_light", True)
add(unreal.SkyAtmosphere, "Sky Atmosphere")
sl = add(unreal.SkyLight, "Sky Light").get_component_by_class(unreal.SkyLightComponent)
sl.set_mobility(unreal.ComponentMobility.MOVABLE)
sl.set_editor_property("real_time_capture", True)
cl = add(unreal.VolumetricCloud, "Clouds")
fog = add(unreal.ExponentialHeightFog, "Haze").get_component_by_class(unreal.ExponentialHeightFogComponent)
fog.set_editor_property("fog_density", 0.008)
fog.set_editor_property("fog_height_falloff", 0.05)
fog.set_editor_property("enable_volumetric_fog", False)

pp = add(unreal.PostProcessVolume, "Camera Look")
pp.set_editor_property("unbound", True)
s = pp.get_editor_property("settings")


def put(k, v):
    s.set_editor_property("override_" + k, True)
    s.set_editor_property(k, v)


put("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
put("auto_exposure_apply_physical_camera_exposure", False)
put("auto_exposure_bias", -12.5)       # exposed between the sunlit and shaded sides
put("bloom_intensity", 0.25)
put("vignette_intensity", 0.25)
put("motion_blur_amount", 0.0)
put("film_grain_intensity", 0.12)
put("local_exposure_highlight_contrast_scale", 0.65)
put("local_exposure_shadow_contrast_scale", 0.5)
put("film_toe", 0.5)
put("film_slope", 0.86)
put("color_saturation", unreal.Vector4(0.9, 0.9, 0.9, 1.0))
pp.set_editor_property("settings", s)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
"lighting ready"
