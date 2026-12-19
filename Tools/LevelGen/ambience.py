"""Soft, painterly lighting for Lvl_Medieval.

- Fixed exposure: the auto exposure brightened the lawn into lime green whenever
  the camera saw mostly grass. Min = max brightness pins it to one EV100.
- Softer sun: wider light source angle (softer shadow edges), warm tint.
- Brighter, slightly green-bounced sky light, so shadows are never dead grey.
- Colour grading: shadows pushed towards blue-green, a touch more saturation,
  warm highlights - the "painted" look of cosy games.

Used by build_level.py; can also be run in the open editor (Output Log, Cmd):
  py "Tools/LevelGen/ambience.py"
"""
import unreal

EXPOSURE_EV100 = 0.6        # plus haut = image plus sombre
EXPOSURE_BIAS = 0.0

SUN_ANGLE = 3.0             # degres : bords d'ombre plus doux
SUN_COLOR = unreal.Color(r=255, g=243, b=222, a=255)
SKY_INTENSITY = 1.6
SKY_BOUNCE = unreal.LinearColor(0.04, 0.10, 0.05, 1.0)   # rebond vert sous l'horizon

SHADOW_GAIN = unreal.Vector4(0.80, 0.95, 1.15, 1.0)      # ombres vers le bleu-vert
SHADOW_SATURATION = unreal.Vector4(1.0, 1.0, 1.0, 1.2)
MID_SATURATION = unreal.Vector4(1.0, 1.0, 1.0, 1.08)
HIGHLIGHT_GAIN = unreal.Vector4(1.04, 1.0, 0.93, 1.0)    # lumiere chaude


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
    unreal.log(f"[LevelGen] ambience: EV100 {EXPOSURE_EV100}, sun angle {SUN_ANGLE}, sky {SKY_INTENSITY}")


if __name__ == "__main__":
    apply()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
