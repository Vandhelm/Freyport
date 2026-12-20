"""Painted grass on the hex tiles: colour patches, wind gusts
rolling over the meadow, painted clover clumps, scalloped yellow flower
patches, and brown earth cliffs with a grass rim on the sides.

M_Grass becomes the parent of the KayKit "Green" tile material instance, so every
hex tile (plain and road) picks it up without touching the meshes or the level.

In the open editor (Output Log, Cmd):
  py "Tools/LevelGen/grass.py"
The PNGs come from grass_textures.py (system Python + numpy).
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from water import Graph  # noqa: E402

MAT_DIR = "/Game/Environment/Materials"
MAT_NAME = "M_Grass"
TEX_DIR = "/Game/Environment/Textures"
TILE_MI = "/Game/KayKit/Tiles/Green"
PNG_DIR = os.environ.get("GRASS_PNG_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "Intermediate", "GrassTextures")

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
MASKS = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS


def import_textures():
    tasks = []
    for name in ("T_Grass_Clover", "T_Grass_Noise"):
        png = os.path.abspath(os.path.join(PNG_DIR, name + ".png"))
        if not os.path.isfile(png):
            if lib.does_asset_exist(f"{TEX_DIR}/{name}"):
                continue
            raise RuntimeError(f"{png} introuvable : lancer grass_textures.py d'abord")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = TEX_DIR
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)
    if tasks:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    out = []
    for name in ("T_Grass_Clover", "T_Grass_Noise"):
        tex = lib.load_asset(f"{TEX_DIR}/{name}")
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        lib.save_loaded_asset(tex)
        out.append(tex)
    return out


def grass_material():
    clover_tex, noise_tex = import_textures()
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        mat = lib.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    g = Graph(mat)
    Lerp = unreal.MaterialExpressionLinearInterpolate
    Mul = unreal.MaterialExpressionMultiply
    Add = unreal.MaterialExpressionAdd
    Sub = unreal.MaterialExpressionSubtract
    Div = unreal.MaterialExpressionDivide

    def mask(src, x, y, **chans):
        m = g.node(unreal.MaterialExpressionComponentMask, x, y,
                   r=chans.get("r", False), g=chans.get("g", False),
                   b=chans.get("b", False), a=False)
        g.link(src, m)
        return m

    def sample(tex, uv, x, y):
        s = g.node(unreal.MaterialExpressionTextureSample, x, y, texture=tex, sampler_type=MASKS)
        g.link(uv, s, "UVs")
        return s

    def sat(src, x, y):
        s = g.node(unreal.MaterialExpressionSaturate, x, y)
        g.link(src, s)
        return s

    def lerp(a, b, alpha, x, y):
        e = g.node(Lerp, x, y)
        g.link(a, e, "A")
        g.link(b, e, "B")
        g.link(alpha, e, "Alpha")
        return e

    wp = g.node(unreal.MaterialExpressionWorldPosition, -3000, 0)
    xy = mask(wp, -2800, 0, r=True, g=True)
    wz = mask(wp, -2800, 400, b=True)
    time = g.node(unreal.MaterialExpressionTime, -2800, 200)

    # ---------- dessus : grandes plaques de teinte + touffes + brins ----------
    patches = sample(noise_tex, g.op(Div, xy, g.const(5000.0, -2600, -260), -2400, -300), -2200, -300)
    clumps = sample(noise_tex, g.op(Div, xy, g.const(900.0, -2600, -60), -2400, -100), -2200, -100)
    tint = g.op(Add, patches, clumps, -2000, -250, "R", "G")
    tint = sat(g.op(Sub, tint, g.const(0.5, -2000, -150), -1850, -250), -1700, -250)
    grass = lerp(g.color("GrassDark", (0.012, 0.10, 0.03), -1700, -450),
                 g.color("GrassLight", (0.065, 0.30, 0.035), -1700, -350), tint, -1500, -350)

    # trefles peints : grappes de feuilles rondes au bord festonne
    clover = sample(clover_tex, g.op(Div, xy, g.scalar("CloverScale", 520.0, -2600, 140),
                                     -2400, 100), -2200, 100)
    shade = lerp(g.const(0.55, -1700, 80), g.const(1.3, -1700, 140), clover, -1500, 100)
    clover_amt = g.scalar("CloverContrast", 1.0, -1500, 220)
    shade = lerp(g.const(1.0, -1350, 60), shade, clover_amt, -1250, 100)
    grass = g.op(Mul, grass, shade, -1100, -250)

    # ---------- rafales : une onde claire qui traverse la prairie ----------
    gust_uv = g.op(Add, g.op(Div, xy, g.const(3200.0, -2600, 560), -2400, 520),
                   g.op(Mul, time, g.vec2(0.035, 0.018, -2600, 660), -2400, 620), -2200, 560)
    gust = sample(noise_tex, gust_uv, -2000, 560)
    gust = sat(g.op(Mul, g.op(Sub, gust, g.const(0.55, -1850, 660), -1700, 560, "R", ""),
                    g.const(4.0, -1700, 660), -1550, 560), -1400, 560)
    gust = g.op(Mul, gust, g.scalar("WindGust", 0.22, -1400, 660), -1250, 560)
    gust_col = g.op(Mul, grass, g.color("GustTint", (1.25, 1.25, 0.8), -1250, 440), -1100, 440)
    grass = lerp(grass, gust_col, gust, -950, -100)

    # ---------- plaques de fleurs jaunes, bord festonne par les trefles ----------
    f_uv = g.op(Add, g.op(Div, xy, g.scalar("FlowerPatchScale", 4200.0, -2600, 1500), -2400, 1460),
                g.vec2(0.37, 0.71, -2600, 1600), -2200, 1500)
    f_noise = sample(noise_tex, f_uv, -2000, 1500)
    edge = g.op(Mul, g.op(Sub, clover, g.const(0.5, -1850, 1620), -1700, 1580, "R", ""),
                g.const(0.22, -1700, 1680), -1550, 1600)
    f_raw = g.op(Add, g.op(Sub, f_noise, g.scalar("FlowerThreshold", 0.80, -1850, 1500),
                           -1700, 1480, "G", ""), edge, -1400, 1500)
    flowers = sat(g.op(Mul, f_raw, g.const(30.0, -1400, 1600), -1250, 1500), -1100, 1500)
    flowers = g.op(Mul, flowers, g.scalar("FlowerAmount", 1.0, -1100, 1600), -950, 1500)
    f_col = lerp(g.color("FlowerDark", (0.45, 0.30, 0.02), -1250, 1300),
                 g.color("FlowerLight", (0.85, 0.68, 0.12), -1250, 1380), clover, -1050, 1340)
    grass = lerp(grass, f_col, flowers, -800, -100)

    # ---------- petits points clairs (feuilles et fleurs isolees) ----------
    dots = sample(noise_tex, g.op(Div, xy, g.const(650.0, -2600, 1800), -2400, 1760), -2200, 1760)
    dots = sat(g.op(Mul, g.op(Sub, dots, g.scalar("SpeckleThreshold", 0.9, -2050, 1880),
                              -1900, 1780, "B", ""), g.const(14.0, -1900, 1880), -1750, 1780),
               -1600, 1780)
    grass = lerp(grass, g.color("SpeckleColor", (0.45, 0.62, 0.10), -1600, 1680), dots,
                 -650, -100)

    # ---------- flancs : terre brune en strates, rebord d'herbe ondule ----------
    side_uv_x = g.op(Div, g.op(Add, mask(xy, -2600, 860, r=True), mask(xy, -2600, 920, g=True),
                                -2400, 880), g.const(420.0, -2400, 960), -2200, 880)
    side_uv_y = g.op(Div, wz, g.const(140.0, -2400, 1060), -2200, 1000)
    side_uv = g.node(unreal.MaterialExpressionAppendVector, -2000, 940)
    g.link(side_uv_x, side_uv, "A")
    g.link(side_uv_y, side_uv, "B")
    strata = sample(noise_tex, side_uv, -1800, 940)
    dirt = lerp(g.color("DirtDark", (0.20, 0.08, 0.03), -1600, 820),
                g.color("Dirt", (0.42, 0.19, 0.07), -1600, 900), strata, -1400, 900)
    g.link(strata, dirt, "Alpha", "G")   # canal G : bandes fines

    # rebord : herbe au-dessus de GrassRimZ, frontiere ondulee
    wave = g.op(Mul, g.op(Sub, strata, g.const(0.5, -1600, 1100), -1450, 1060, "B", ""),
                g.const(40.0, -1450, 1160), -1300, 1060)
    rim = g.op(Sub, g.op(Add, wz, wave, -1150, 1000),
               g.scalar("GrassRimZ", -14.0, -1300, 1180), -1000, 1000)
    rim = sat(g.op(Div, rim, g.const(6.0, -1000, 1100), -850, 1000), -700, 1000)
    # leger assombrissement du bas du rebord (ombre portee de l'herbe)
    rim_shade = sat(g.op(Div, g.op(Sub, wz, g.scalar("GrassRimZ_Shadow", -40.0, -1000, 1240),
                                   -850, 1200), g.const(40.0, -850, 1300), -700, 1200), -550, 1200)
    dirt = g.op(Mul, dirt, lerp(g.const(0.55, -550, 1100), g.const(1.0, -550, 1150), rim_shade,
                                -400, 1150), -250, 900)

    # ---------- dessus vs flancs ----------
    n = g.node(unreal.MaterialExpressionVertexNormalWS, -1300, 700)
    nz = mask(n, -1150, 700, b=True)
    top = sat(g.op(Mul, g.op(Sub, nz, g.const(0.6, -1000, 780), -850, 700),
                   g.const(5.0, -850, 780), -700, 700), -550, 700)
    grassy = g.node(unreal.MaterialExpressionMax, -400, 750)
    g.link(top, grassy, "A")
    g.link(rim, grassy, "B")
    base = lerp(dirt, grass, grassy, -100, 300)
    mel.connect_material_property(base, "", MP.MP_BASE_COLOR)

    mel.connect_material_property(g.scalar("Roughness", 0.9, -100, 500), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(g.scalar("Specular", 0.3, -100, 580), "", MP.MP_SPECULAR)

    mel.layout_material_expressions(mat)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def apply_to_tiles(mat):
    mi = lib.load_asset(TILE_MI)
    old = mi.get_editor_property("parent")
    if old != mat:
        mel.set_material_instance_parent(mi, mat)
        mel.update_material_instance(mi)
        lib.save_loaded_asset(mi)
    unreal.log(f"[LevelGen] {TILE_MI}: parent {old.get_path_name() if old else None} -> {MAT_NAME}")


if __name__ == "__main__":
    apply_to_tiles(grass_material())
    # ancienne texture de brins, remplacee par les trefles
    if lib.does_asset_exist(f"{TEX_DIR}/T_Grass_Blades"):
        lib.delete_asset(f"{TEX_DIR}/T_Grass_Blades")
