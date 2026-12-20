"""Plank floor tiles for the shop cells (layout.SHOP_DOORS): the storages and the checkout.

The shop cells keep the plain KayKit hex tile, but its grass material ("Green", child of
M_Grass) is swapped for M_ShopFloor on those actors only. M_ShopFloor is painted like
M_Grass: world-space, so the planks run on from one floor tile to the next, and the
same brown earth cliffs on the sides, under a wooden rim instead of a grass one.

- top: wide, long caramel-brown planks along X (darker than the shelf planks, so the
  storages stand out), fine joints, a barely different tint per plank, almost no grain
- sides: the earth strata of M_Grass
- seams: the KayKit tiles are rounded along their edges, which leaves a small groove where
  two tiles meet. On the lawn the grass hides it; between two floor tiles a thin flat strip
  ("ShopFloorSeams", same world-space material) fills it, so the planks run on.

build_level.py calls paint() on the floor tiles, then seams(). To repaint the material alone, in the
open editor (Output Log, Cmd):
  py "Tools/LevelGen/shop_floor.py"
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from water import Graph  # noqa: E402
import layout as L  # noqa: E402
import meshgen  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ArtDirection"))
import palette as P  # noqa: E402

MAT_DIR = "/Game/Environment/Materials"
MAT_NAME = "M_ShopFloor"
NOISE_TEX = "/Game/Environment/Textures/T_Grass_Noise"
GRASS_SLOT = "Green"          # KayKit tile material swapped on the floor tiles

PLANK_W = 96.0                # plank width (uu, along Y)
PLANK_L = 900.0               # plank length (uu, along X): few end joints
GAP_HALF = 1.2                # half width of a joint (uu)

MESH_DIR = "/Game/Environment/Meshes"
SEAM_MESH = "SM_ShopFloorSeam"
SEAM_LABEL = "ShopFloorSeams"
SEAM_HALF_WIDTH = 16.0        # the tile edges are rounded over ~12 uu on each side
SEAM_Z = 0.3

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
MASKS = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS


def floor_material():
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        mat = lib.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    noise = lib.load_asset(NOISE_TEX)
    if noise is None:
        raise RuntimeError(f"{NOISE_TEX} introuvable : lancer grass.py d'abord")
    g = Graph(mat)
    Lerp = unreal.MaterialExpressionLinearInterpolate
    Mul = unreal.MaterialExpressionMultiply
    Add = unreal.MaterialExpressionAdd
    Sub = unreal.MaterialExpressionSubtract
    Div = unreal.MaterialExpressionDivide
    Min = unreal.MaterialExpressionMin

    def mask(src, x, y, **chans):
        m = g.node(unreal.MaterialExpressionComponentMask, x, y,
                   r=chans.get("r", False), g=chans.get("g", False),
                   b=chans.get("b", False), a=False)
        g.link(src, m)
        return m

    def unary(cls, src, x, y):
        e = g.node(cls, x, y)
        g.link(src, e)
        return e

    def sample(uv, x, y):
        s = g.node(unreal.MaterialExpressionTextureSample, x, y, texture=noise, sampler_type=MASKS)
        g.link(uv, s, "UVs")
        return s

    def sat(src, x, y):
        return unary(unreal.MaterialExpressionSaturate, src, x, y)

    def lerp(a, b, alpha, x, y, alpha_out=""):
        e = g.node(Lerp, x, y)
        g.link(a, e, "A")
        g.link(b, e, "B")
        g.link(alpha, e, "Alpha", alpha_out)
        return e

    def append(a, b, x, y):
        e = g.node(unreal.MaterialExpressionAppendVector, x, y)
        g.link(a, e, "A")
        g.link(b, e, "B")
        return e

    def joint_dist(f, size, x, y):
        """Distance (uu) to the nearest joint, from the fractional position f along a plank."""
        edge = g.op(Min, f, unary(unreal.MaterialExpressionOneMinus, f, x - 150, y + 60), x, y)
        return g.op(Mul, edge, size, x + 150, y)

    wp = g.node(unreal.MaterialExpressionWorldPosition, -3200, 0)
    wx = mask(wp, -3000, -100, r=True)
    wy = mask(wp, -3000, 0, g=True)
    wz = mask(wp, -3000, 400, b=True)
    plank_w = g.scalar("PlankWidth", PLANK_W, -3000, 120)
    plank_l = g.scalar("PlankLength", PLANK_L, -3000, 200)

    # ---------- dessus : rangees de planches, joints de bout decales ----------
    row_f = g.op(Div, wy, plank_w, -2800, 0)
    row = unary(unreal.MaterialExpressionFloor, row_f, -2650, 0)
    fy = unary(unreal.MaterialExpressionFrac, row_f, -2650, 80)
    shift = unary(unreal.MaterialExpressionFrac, g.op(Mul, row, g.const(0.37, -2650, 160),
                                                      -2500, 120), -2350, 120)
    col_f = g.op(Add, g.op(Div, wx, plank_l, -2800, -120), shift, -2200, -100)
    col = unary(unreal.MaterialExpressionFloor, col_f, -2050, -160)
    fx = unary(unreal.MaterialExpressionFrac, col_f, -2050, -80)
    d = g.op(Min, joint_dist(fx, plank_l, -1900, -80), joint_dist(fy, plank_w, -1900, 80),
             -1600, 0)
    gap = g.scalar("GapHalfWidth", GAP_HALF, -1600, 120)
    on_plank = sat(g.op(Div, g.op(Sub, d, gap, -1450, 0), g.const(1.5, -1450, 100), -1300, 0),
                   -1150, 0)
    bevel = sat(g.op(Div, g.op(Sub, d, gap, -1450, 200), g.const(5.0, -1450, 300), -1300, 200),
                -1150, 200)

    # teinte par planche : le bruit lu en un point propre a chaque planche
    plank_id = append(g.op(Add, g.op(Mul, col, g.const(0.173, -1900, -300), -1750, -320),
                           g.op(Mul, row, g.const(0.311, -1900, -220), -1750, -240), -1600, -280),
                      g.op(Mul, row, g.const(0.137, -1750, -160), -1600, -160), -1450, -240)
    tint = sample(plank_id, -1300, -240)
    wood = lerp(g.color("WoodDark", P.linear(P.FLOOR_WOOD_DARK), -1150, -440),
                g.color("WoodLight", P.linear(P.FLOOR_WOOD), -1150, -360), tint, -1000, -360, "R")

    # veinage doux, etire le long des planches
    grain_uv = append(g.op(Div, wx, g.const(1100.0, -1900, 420), -1750, 400),
                      g.op(Div, wy, g.const(70.0, -1900, 520), -1750, 500), -1600, 440)
    grain = sample(grain_uv, -1450, 440)
    grain = lerp(g.const(0.97, -1300, 360), g.const(1.01, -1300, 420), grain, -1150, 420, "G")
    wood = g.op(Mul, wood, grain, -850, -300)
    wood = g.op(Mul, wood, lerp(g.const(0.92, -1000, 140), g.const(1.0, -1000, 200), bevel,
                                -850, 160), -700, -200)
    top = lerp(g.color("GapColor", P.linear(P.FLOOR_GAP), -700, -400), wood, on_plank, -550, -250)

    # ---------- flancs : la terre en strates de M_Grass, sous un rebord de bois ----------
    side_uv = append(g.op(Div, g.op(Add, wx, wy, -2800, 860), g.const(420.0, -2800, 960),
                          -2600, 880),
                     g.op(Div, wz, g.const(140.0, -2800, 1060), -2600, 1000), -2400, 940)
    strata = sample(side_uv, -2200, 940)
    dirt = lerp(g.color("DirtDark", (0.20, 0.08, 0.03), -2000, 820),
                g.color("Dirt", (0.42, 0.19, 0.07), -2000, 900), strata, -1800, 900, "G")
    rim = sat(g.op(Div, g.op(Sub, wz, g.scalar("WoodRimZ", -12.0, -1800, 1100), -1650, 1060),
                   g.const(3.0, -1650, 1160), -1500, 1060), -1350, 1060)
    rim_col = g.color("RimWood", P.linear(P.FLOOR_GAP), -1500, 1200)

    n = g.node(unreal.MaterialExpressionVertexNormalWS, -1300, 700)
    nz = mask(n, -1150, 700, b=True)
    is_top = sat(g.op(Mul, g.op(Sub, nz, g.const(0.6, -1000, 780), -850, 700),
                      g.const(5.0, -850, 780), -700, 700), -550, 700)
    side = lerp(dirt, rim_col, rim, -1100, 960)
    base = lerp(side, top, is_top, -300, 300)
    mel.connect_material_property(base, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(g.scalar("Roughness", 0.8, -300, 500), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(g.scalar("Specular", 0.3, -300, 580), "", MP.MP_SPECULAR)

    mel.layout_material_expressions(mat)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def paint(actor, mat):
    """Swaps the grass material of a placed hex tile for the plank floor."""
    comp = actor.static_mesh_component
    swapped = 0
    for i, m in enumerate(comp.get_materials()):
        if m and m.get_name() == GRASS_SLOT:
            comp.set_material(i, mat)
            swapped += 1
    if not swapped:
        raise RuntimeError(f"{actor.get_actor_label()}: no '{GRASS_SLOT}' material to swap")


def seam_mesh():
    """Flat strip along one hex side, centred on the edge midpoint, side along Y."""
    half_len = L.HEX / math.sqrt(3) / 2
    w = SEAM_HALF_WIDTH
    verts = [(-w, -half_len, 0.0), (w, -half_len, 0.0), (w, half_len, 0.0), (-w, half_len, 0.0)]
    uvs = [(v[0] / 100.0, v[1] / 100.0) for v in verts]
    normals = [(0.0, 0.0, 1.0)] * 4
    path = meshgen.write_obj(SEAM_MESH, verts, uvs, normals, [(0, 1, 2), (0, 2, 3)],
                             double_sided=True)
    return meshgen.import_obj(path, MESH_DIR, SEAM_MESH)


def seams(mat):
    """Fills the groove along every edge shared by two floor tiles."""
    mesh = seam_mesh()
    mesh.set_material(0, mat)
    lib.save_loaded_asset(mesh)
    floor = set(L.SHOP_DOORS)
    xforms = []
    for cell in floor:
        cx, cy = L.to_world(*cell)
        for k, (dq, dr) in enumerate(L.DIRS[:3]):      # each shared edge once
            if (cell[0] + dq, cell[1] + dr) not in floor:
                continue
            a = math.radians(60 * k)
            xforms.append(unreal.Transform(
                unreal.Vector(cx + math.cos(a) * L.HEX / 2, cy + math.sin(a) * L.HEX / 2, SEAM_Z),
                unreal.Rotator(0, 0, 60 * k), unreal.Vector(1, 1, 1)))
    holder = meshgen.spawn_holder(SEAM_LABEL, "Terrain")
    meshgen.add_hism(holder, "Seams", mesh, mat, xforms, cast_shadow=False, cull=0)
    unreal.log(f"[LevelGen] {len(xforms)} floor seams")


if __name__ == "__main__":
    floor_material()
