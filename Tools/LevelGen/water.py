"""Sea around the island: a large flat plane with a stylised water material.

Used by build_level.py when the level is rebuilt. It can also be run on its own
in the open editor to add (or refresh) the water in the current level without
rebuilding it — Output Log, Cmd:
  py "Tools/LevelGen/water.py"
or headless (editor closed on this project; the commandlet splits -script on
spaces, so pass the lowercase 8.3 short path with forward slashes):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script=<short path>/water.py
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

MAT_DIR = "/Game/Environment/Materials"
MAT_NAME = "M_Water"
PLANE = "/Engine/BasicShapes/Plane"   # 100 x 100 uu
LABEL = "Water"
SIZE = 200000.0                       # 2 km de cote : l'horizon se perd dans la brume
WATER_Z = -0.3 * L.TILE_HEIGHT        # un peu sous le haut des tuiles : on voit le bord de l'ile

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def water_material():
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())

    deep = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -700, -100)
    deep.set_editor_property("parameter_name", "DeepColor")
    deep.set_editor_property("default_value", unreal.LinearColor(0.02, 0.20, 0.38, 1.0))
    shallow = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -700, 100)
    shallow.set_editor_property("parameter_name", "GrazingColor")
    shallow.set_editor_property("default_value", unreal.LinearColor(0.10, 0.52, 0.66, 1.0))
    fresnel = mel.create_material_expression(mat, unreal.MaterialExpressionFresnel, -700, 300)
    fresnel.set_editor_property("exponent", 3.0)
    lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -350, 0)
    mel.connect_material_expressions(deep, "", lerp, "A")
    mel.connect_material_expressions(shallow, "", lerp, "B")
    mel.connect_material_expressions(fresnel, "", lerp, "Alpha")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)

    for y, (name, value, prop) in enumerate([
        ("Roughness", 0.08, unreal.MaterialProperty.MP_ROUGHNESS),
        ("Specular", 0.6, unreal.MaterialProperty.MP_SPECULAR),
    ]):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter,
                                           -350, 250 + 120 * y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", value)
        mel.connect_material_property(p, "", prop)

    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def spawn_water():
    """Spawns (or replaces) the water plane in the current editor level."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if a.get_actor_label() == LABEL]
    if old:
        actors.destroy_actors(old)

    mesh = lib.load_asset(PLANE)
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor,
                                          unreal.Vector(0, 0, WATER_Z), unreal.Rotator(0, 0, 0))
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_material(0, water_material())
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    # pas de collision : le clic du curseur et la navigation ignorent l'eau
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("cast_shadow", False)
    actor.set_actor_scale3d(unreal.Vector(SIZE / 100.0, SIZE / 100.0, 1.0))
    actor.set_folder_path("Terrain")
    actor.set_actor_label(LABEL)
    unreal.log(f"[LevelGen] Water plane at z={WATER_Z:.1f}, {SIZE:.0f} uu wide")
    return actor


if __name__ == "__main__":
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split(".")[0] != "/Game/Maps/Lvl_Medieval":
        if not level_editor.load_level("/Game/Maps/Lvl_Medieval"):
            raise RuntimeError("Impossible de charger Lvl_Medieval")
    spawn_water()
    if not level_editor.save_current_level():
        raise RuntimeError("Echec de la sauvegarde du level")
