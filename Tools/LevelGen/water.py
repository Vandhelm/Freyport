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

TEX_DIR = "/Game/Environment/Textures"
# PNGs written by water_textures.py (system Python + numpy, Unreal has no numpy)
PNG_DIR = os.environ.get("WATER_PNG_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "Intermediate", "WaterTextures")

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty


def import_textures():
    """Imports (or reimports) the PNGs, with linear / normal-map settings."""
    tasks = []
    for name in ("T_Water_Normal", "T_Water_Caustics"):
        png = os.path.abspath(os.path.join(PNG_DIR, name + ".png"))
        if not os.path.isfile(png):
            if lib.does_asset_exist(f"{TEX_DIR}/{name}"):
                continue
            raise RuntimeError(f"{png} introuvable : lancer water_textures.py d'abord")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = TEX_DIR
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)
    if tasks:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    normal = lib.load_asset(f"{TEX_DIR}/T_Water_Normal")
    normal.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    normal.set_editor_property("srgb", False)
    caustics = lib.load_asset(f"{TEX_DIR}/T_Water_Caustics")
    caustics.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    caustics.set_editor_property("srgb", False)
    for tex in (normal, caustics):
        lib.save_loaded_asset(tex)
    return normal, caustics


class Graph:
    """Small helper to lay material expressions out column by column."""

    def __init__(self, mat):
        self.mat = mat

    def node(self, cls, x, y, **props):
        e = mel.create_material_expression(self.mat, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(self, src, dst, dst_input="", src_output=""):
        mel.connect_material_expressions(src, src_output, dst, dst_input)

    def op(self, cls, a, b, x, y, a_out="", b_out=""):
        e = self.node(cls, x, y)
        self.link(a, e, "A", a_out)
        self.link(b, e, "B", b_out)
        return e

    def scalar(self, name, value, x, y):
        return self.node(unreal.MaterialExpressionScalarParameter, x, y,
                         parameter_name=name, default_value=value)

    def color(self, name, rgb, x, y):
        return self.node(unreal.MaterialExpressionVectorParameter, x, y,
                         parameter_name=name, default_value=unreal.LinearColor(*rgb, 1.0))

    def const(self, value, x, y):
        return self.node(unreal.MaterialExpressionConstant, x, y, r=value)

    def vec2(self, a, b, x, y):
        return self.node(unreal.MaterialExpressionConstant2Vector, x, y, r=a, g=b)


def water_material():
    """Stylised clear sea: two drifting ripple layers, moving caustic light lines,
    light turquoise shallows and a foam rim along the island cliffs.

    The shallows and the foam come from DistanceToNearestSurface (global
    distance field), so the water plane itself must not affect distance fields.
    """
    normal_tex, caustic_tex = import_textures()
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        mat = lib.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    g = Graph(mat)

    # ---------- coordonnees monde (le plan fait 2 km : UV monde, pas d'UV mesh) ----------
    wp = g.node(unreal.MaterialExpressionWorldPosition, -2600, 0)
    xy = g.node(unreal.MaterialExpressionComponentMask, -2400, 0, r=True, g=True, b=False, a=False)
    g.link(wp, xy)
    time = g.node(unreal.MaterialExpressionTime, -2400, 200)

    def panner(scale, speed, y):
        """world XY / scale + time * speed"""
        uv = g.op(unreal.MaterialExpressionDivide, xy, g.const(scale, -2200, y + 60), -2000, y)
        drift = g.op(unreal.MaterialExpressionMultiply, time, g.vec2(*speed, -2200, y + 140),
                     -2000, y + 100)
        return g.op(unreal.MaterialExpressionAdd, uv, drift, -1800, y)

    # ---------- ondulations : deux couches de normales qui derivent en sens oppose ----------
    normals = []
    for i, (scale, speed) in enumerate([(3000.0, (0.010, 0.006)), (1900.0, (-0.007, 0.011))]):
        uv = panner(scale, speed, -900 + 260 * i)
        s = g.node(unreal.MaterialExpressionTextureSample, -1600, -900 + 260 * i,
                   texture=normal_tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        g.link(uv, s, "UVs")
        normals.append(s)
    n_sum = g.op(unreal.MaterialExpressionAdd, normals[0], normals[1], -1400, -800, "RGB", "RGB")
    n_norm = g.node(unreal.MaterialExpressionNormalize, -1250, -800)
    g.link(n_sum, n_norm, "VectorInput")
    flat = g.node(unreal.MaterialExpressionConstant3Vector, -1250, -950,
                  constant=unreal.LinearColor(0, 0, 1, 1))
    n_final = g.node(unreal.MaterialExpressionLinearInterpolate, -1050, -850)
    g.link(flat, n_final, "A")
    g.link(n_norm, n_final, "B")
    g.link(g.scalar("RippleStrength", 0.3, -1250, -700), n_final, "Alpha")
    mel.connect_material_property(n_final, "", MP.MP_NORMAL)

    # distorsion des caustiques par les vagues
    n_xy = g.node(unreal.MaterialExpressionComponentMask, -1250, -580, r=True, g=True, b=False, a=False)
    g.link(n_sum, n_xy)
    wobble = g.op(unreal.MaterialExpressionMultiply, n_xy, g.const(0.03, -1250, -500), -1050, -560)

    # ---------- caustiques : deux reseaux de lignes lumineuses qui se croisent ----------
    caus = []
    for i, (scale, speed) in enumerate([(1300.0, (0.008, 0.003)), (1800.0, (-0.004, -0.007))]):
        uv = panner(scale, speed, -300 + 260 * i)
        uvw = g.op(unreal.MaterialExpressionAdd, uv, wobble, -1600, -300 + 260 * i)
        s = g.node(unreal.MaterialExpressionTextureSample, -1400, -300 + 260 * i,
                   texture=caustic_tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        g.link(uvw, s, "UVs")
        caus.append(s)
    c_sum = g.op(unreal.MaterialExpressionAdd, caus[0], caus[1], -1150, -200, "R", "R")
    c_half = g.op(unreal.MaterialExpressionMultiply, c_sum, g.const(0.5, -1150, -100), -1000, -200)
    c_pow = g.node(unreal.MaterialExpressionPower, -850, -200)
    g.link(c_half, c_pow, "Base")
    g.link(g.const(1.6, -1000, -80), c_pow, "Exponent")

    # ---------- haut-fond : distance aux falaises de l'ile ----------
    dist = g.node(unreal.MaterialExpressionDistanceToNearestSurface, -1400, 400)
    d_norm = g.op(unreal.MaterialExpressionDivide, dist, g.scalar("ShoreWidth", 700.0, -1400, 500),
                  -1200, 400)
    d_sat = g.node(unreal.MaterialExpressionSaturate, -1050, 400)
    g.link(d_norm, d_sat)
    shore = g.op(unreal.MaterialExpressionSubtract, g.const(1.0, -1050, 500), d_sat, -900, 420)
    shore_soft = g.node(unreal.MaterialExpressionPower, -750, 420)
    g.link(shore, shore_soft, "Base")
    g.link(g.const(1.8, -900, 520), shore_soft, "Exponent")

    water = g.node(unreal.MaterialExpressionLinearInterpolate, -550, 200)
    g.link(g.color("DeepColor", (0.0, 0.24, 0.36), -800, 120), water, "A")
    g.link(g.color("ShallowColor", (0.12, 0.78, 0.72), -800, 260), water, "B")
    g.link(shore_soft, water, "Alpha")

    # caustiques plus fortes en eau peu profonde, jamais nulles au large
    c_depth = g.op(unreal.MaterialExpressionAdd, shore_soft, g.const(0.45, -750, 560), -600, 480)
    c_amount = g.op(unreal.MaterialExpressionMultiply, c_pow,
                    g.scalar("CausticStrength", 0.7, -850, -40), -650, -150)
    c_amount = g.op(unreal.MaterialExpressionMultiply, c_amount, c_depth, -500, -100)
    c_col = g.op(unreal.MaterialExpressionMultiply, c_amount,
                 g.color("CausticColor", (0.75, 1.0, 0.95), -650, -40), -350, -100)
    lit = g.op(unreal.MaterialExpressionAdd, water, c_col, -200, 100)

    # ---------- ecume : liseré casse par les caustiques le long des falaises ----------
    f_noise = g.op(unreal.MaterialExpressionMultiply, caus[1], g.const(0.25, -900, 700),
                   -700, 680, "R", "")
    f_raw = g.op(unreal.MaterialExpressionAdd, shore, f_noise, -550, 640)
    f_shift = g.op(unreal.MaterialExpressionSubtract, f_raw,
                   g.scalar("FoamStart", 0.86, -700, 780), -400, 640)
    f_sharp = g.op(unreal.MaterialExpressionMultiply, f_shift, g.const(12.0, -400, 760), -250, 640)
    foam = g.node(unreal.MaterialExpressionSaturate, -100, 640)
    g.link(f_sharp, foam)

    base = g.node(unreal.MaterialExpressionLinearInterpolate, 50, 200)
    g.link(lit, base, "A")
    g.link(g.color("FoamColor", (0.92, 0.98, 1.0), -100, 330), base, "B")
    g.link(foam, base, "Alpha")
    mel.connect_material_property(base, "", MP.MP_BASE_COLOR)

    # un peu de lueur sur les lignes de caustiques (l'eau "scintille" meme a l'ombre)
    glow = g.op(unreal.MaterialExpressionMultiply, c_col, g.const(0.25, -200, -20), 50, -100)
    mel.connect_material_property(glow, "", MP.MP_EMISSIVE_COLOR)

    rough = g.node(unreal.MaterialExpressionLinearInterpolate, 50, 450)
    g.link(g.scalar("Roughness", 0.04, -100, 420), rough, "A")
    g.link(g.const(0.7, -100, 500), rough, "B")
    g.link(foam, rough, "Alpha")
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.connect_material_property(g.scalar("Specular", 0.6, -100, 580), "", MP.MP_SPECULAR)

    mel.layout_material_expressions(mat)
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
    # sinon le plan est dans le champ de distance et le haut-fond / l'ecume disparaissent
    comp.set_editor_property("affect_distance_field_lighting", False)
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
