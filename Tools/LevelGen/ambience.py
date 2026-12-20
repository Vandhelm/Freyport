"""Bright, high-key "mobile" lighting for Lvl_Medieval (palette "Port ensoleille").

- Fixed exposure: the auto exposure brightened the lawn into lime green whenever
  the camera saw mostly grass. Min = max brightness pins it to one EV100.
  Set a little brighter than before for a sunny, high-key image.
- Near-white sun: a yellow sun dirties the azure shelves; soft shadow edges.
- Strong sky light, so shadows stay coloured and readable, never dead grey.
- Colour grading: shadows pushed towards blue, more saturation in the
  midtones, neutral highlights - saturated colours without going neon.

Used by build_level.py; can also be run in the open editor (Output Log, Cmd):
  py "Tools/LevelGen/ambience.py"
"""
import unreal

EXPOSURE_EV100 = 0.4        # plus haut = image plus sombre
EXPOSURE_BIAS = 0.0

SUN_ANGLE = 3.0             # degres : bords d'ombre plus doux
SUN_COLOR = unreal.Color(r=255, g=251, b=242, a=255)     # ~6000 K, presque blanc
SKY_INTENSITY = 1.9
SKY_BOUNCE = unreal.LinearColor(0.04, 0.10, 0.05, 1.0)   # rebond vert sous l'horizon

SHADOW_GAIN = unreal.Vector4(0.82, 0.92, 1.22, 1.0)      # ombres bleutees
SHADOW_SATURATION = unreal.Vector4(1.0, 1.0, 1.0, 1.25)
MID_SATURATION = unreal.Vector4(1.0, 1.0, 1.0, 1.15)
HIGHLIGHT_GAIN = unreal.Vector4(1.02, 1.0, 0.98, 1.0)    # hautes lumieres neutres

# Ciel : la camera vue de dessus voit peu le ciel, mais il colore la lumiere du ciel
# (ombres) et les reflets de l'eau. Plus de diffusion de Rayleigh = bleu plus franc.
RAYLEIGH_SCALE = 0.045      # defaut Unreal 0.0331
FOG_DENSITY = 0.008         # brume legere : les lointains restent nets
FOG_COLOR = unreal.LinearColor(0.35, 0.69, 1.0, 1.0)    # bleu ciel (#9FD8FF)


def _actor(label):
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if a.get_actor_label() == label:
            return a
    raise RuntimeError(f"Acteur introuvable : {label}")


def apply():
    sun = _actor("Soleil").get_component_by_class(unreal.DirectionalLightComponent)
    sun.set_editor_property("light_source_angle", SUN_ANGLE)
    sun.set_editor_property("light_color", SUN_COLOR)

    sky = _actor("SkyLight").get_component_by_class(unreal.SkyLightComponent)
    sky.set_editor_property("intensity", SKY_INTENSITY)
    sky.set_editor_property("lower_hemisphere_color", SKY_BOUNCE)

    atmo = _actor("Atmosphere").get_component_by_class(unreal.SkyAtmosphereComponent)
    atmo.set_editor_property("rayleigh_scattering_scale", RAYLEIGH_SCALE)

    fog = _actor("Brume").get_component_by_class(unreal.ExponentialHeightFogComponent)
    fog.set_editor_property("fog_density", FOG_DENSITY)
    for prop in ("fog_inscattering_luminance", "fog_inscattering_color"):
        try:
            fog.set_editor_property(prop, FOG_COLOR)
            break
        except Exception:
            continue

    ppv = _actor("PostProcess")
    s = ppv.get_editor_property("settings")
    for prop, value in [
        ("auto_exposure_min_brightness", EXPOSURE_EV100),
        ("auto_exposure_max_brightness", EXPOSURE_EV100),
        ("auto_exposure_bias", EXPOSURE_BIAS),
        ("color_gain_shadows", SHADOW_GAIN),
        ("color_saturation_shadows", SHADOW_SATURATION),
        ("color_saturation_midtones", MID_SATURATION),
        ("color_gain_highlights", HIGHLIGHT_GAIN),
    ]:
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, value)
    ppv.set_editor_property("settings", s)
    unreal.log(f"[LevelGen] ambience: EV100 {EXPOSURE_EV100}, sun angle {SUN_ANGLE}, sky {SKY_INTENSITY}, "
               f"rayleigh {RAYLEIGH_SCALE}, fog {FOG_DENSITY}")


if __name__ == "__main__":
    apply()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
