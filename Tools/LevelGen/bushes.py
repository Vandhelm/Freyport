"""Round puffy bushes scattered over the lawn (cosy-game bushes).

- SM_Bush_A/B/C: clusters of 3 to 6 smooth balls. Their normals blend each
  ball's own normal with the direction from the bush centre, so a bush is
  shaded as one soft puff with a scalloped outline (like the KayKit trees).
- M_Bush: teal-green (matching the trees), a tone per ball (UV U), soft sway
  and the same wind gusts as the grass.
- "Bushes": one actor holding one instanced mesh per bush shape.

In the open editor (Output Log, Cmd), with the level open and the game stopped:
  py "Tools/LevelGen/bushes.py"
"""
import math
import os
import random
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshgen  # noqa: E402
from grass_tufts import free_points  # noqa: E402
from water import Graph  # noqa: E402

MESH_DIR = "/Game/Environment/Meshes"
MAT_DIR = "/Game/Environment/Materials"
MAT_NAME = "M_Bush"
NOISE_TEX = "/Game/Environment/Textures/T_Grass_Noise"
LABEL = "Bushes"
FOLDER = "Nature"

SHAPES = {   # boules : (x, y, z, rayon) ; le buisson est une grappe de boules lisses
    "A": [(0, 0, 20, 26), (20, 8, 14, 18), (-16, 12, 13, 17), (-6, -18, 14, 18), (8, 6, 34, 16)],
    "B": [(0, 0, 15, 19), (14, -6, 11, 13), (-12, 4, 10, 13)],
    "C": [(0, 0, 24, 30), (26, 4, 16, 20), (-22, 10, 15, 19), (4, -24, 16, 20),
          (-14, -14, 30, 17), (12, 12, 40, 16)],
}
SPACING = 420.0
KEEP = 0.42                 # part des cases de la grille qui recoivent un buisson
SEED = 909

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def bush_geometry(balls, seed):
    """Grappe de boules lisses. Normales : celles de chaque boule melangees avec la
    direction depuis le centre du buisson, pour une ombre douce d'un seul tenant.
    UV : U = teinte de la boule, V = 0."""
    rng = random.Random(seed)
    top = max(z + r for _, _, z, r in balls)
    centre = (0.0, 0.0, top * 0.35)
    verts, uvs, normals, tris = [], [], [], []
    rings, segs = 8, 14
    for bx, by, bz, br in balls:
        tone = rng.random()
        base = len(verts)
        for i in range(rings + 1):
            phi = math.pi * i / rings
            for j in range(segs):
                th = 2 * math.pi * j / segs
                d = (math.sin(phi) * math.cos(th), math.sin(phi) * math.sin(th), math.cos(phi))
                p = (bx + d[0] * br, by + d[1] * br, max(-2.0, bz + d[2] * br))
                verts.append(p)
                uvs.append((tone, 0.0))
                sph = _norm(tuple(p[k] - centre[k] for k in range(3)))
                normals.append(_norm(tuple(d[k] * 0.55 + sph[k] * 0.45 for k in range(3))))
        for i in range(rings):
            for j in range(segs):
                a0 = base + i * segs + j
                a1 = base + i * segs + (j + 1) % segs
                b0, b1 = a0 + segs, a1 + segs
                tris.append((a0, b1, b0))      # sens inverse : l'OBJ est miroir en Y
                tris.append((a0, a1, b1))
    return verts, uvs, normals, tris


def bush_material():
    noise_tex = lib.load_asset(NOISE_TEX)
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        mat = lib.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    g = Graph(mat)
    Lerp = unreal.MaterialExpressionLinearInterpolate
    Mul = unreal.MaterialExpressionMultiply
    Add = unreal.MaterialExpressionAdd
    Sub = unreal.MaterialExpressionSubtract
    Div = unreal.MaterialExpressionDivide

    def mask(src, x, y, **c):
        m = g.node(unreal.MaterialExpressionComponentMask, x, y, r=c.get("r", False),
                   g=c.get("g", False), b=c.get("b", False), a=False)
        g.link(src, m)
        return m

    def lerp(a, b, alpha, x, y):
        e = g.node(Lerp, x, y)
        g.link(a, e, "A")
        g.link(b, e, "B")
        g.link(alpha, e, "Alpha")
        return e

    def sat(src, x, y):
        e = g.node(unreal.MaterialExpressionSaturate, x, y)
        g.link(src, e)
        return e

    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -2200, 0)
    tone = mask(uv, -2000, -60, r=True)
    rim = mask(uv, -2000, 60, g=True)
    col = lerp(g.color("LeafDark", (0.02, 0.14, 0.06), -1800, -200),
               g.color("LeafLight", (0.08, 0.36, 0.13), -1800, -100), tone, -1600, -150)
    rim2 = g.op(Mul, rim, rim, -1800, 100)
    edge = lerp(g.scalar("LeafCenter", 1.08, -1600, 40), g.scalar("LeafRim", 1.0, -1600, 120),
                rim2, -1400, 80)
    per_inst = g.node(unreal.MaterialExpressionPerInstanceRandom, -1600, 240)
    inst = lerp(g.const(0.85, -1400, 200), g.const(1.12, -1400, 260), per_inst, -1250, 220)
    col = g.op(Mul, g.op(Mul, col, edge, -1150, -100), inst, -1000, 0)
    mel.connect_material_property(col, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(g.scalar("Roughness", 0.8, -1000, 200), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(g.scalar("Specular", 0.35, -1000, 280), "", MP.MP_SPECULAR)

    # vent : leger balancement + rafales communes avec l'herbe
    wp = g.node(unreal.MaterialExpressionWorldPosition, -2400, 600)
    xy = mask(wp, -2200, 600, r=True, g=True)
    time = g.node(unreal.MaterialExpressionTime, -2200, 760)
    local_z = mask(g.node(unreal.MaterialExpressionLocalPosition, -2400, 900), -2200, 900, b=True)
    phase = g.node(unreal.MaterialExpressionDotProduct, -2000, 600)
    g.link(xy, phase, "A")
    g.link(g.vec2(0.004, 0.003, -2200, 680), phase, "B")
    sway = g.node(unreal.MaterialExpressionSine, -1700, 640, period=6.2831853)
    g.link(g.op(Add, g.op(Mul, time, g.scalar("SwaySpeed", 1.2, -2000, 760), -1850, 720),
                phase, -1800, 640), sway)
    sway = g.op(Mul, sway, g.scalar("SwayAmount", 1.2, -1700, 740), -1550, 640)
    gust_uv = g.op(Add, g.op(Div, xy, g.const(3200.0, -2000, 860), -1850, 820),
                   g.op(Mul, time, g.vec2(0.035, 0.018, -2000, 960), -1850, 920), -1700, 860)
    gs = g.node(unreal.MaterialExpressionTextureSample, -1550, 860, texture=noise_tex,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    g.link(gust_uv, gs, "UVs")
    gust = sat(g.op(Mul, g.op(Sub, gs, g.const(0.55, -1400, 960), -1300, 860, "R", ""),
                    g.const(4.0, -1300, 960), -1150, 860), -1000, 860)
    gust = g.op(Mul, gust, g.scalar("GustBend", 4.0, -1000, 960), -850, 860)
    flex = g.op(Div, local_z, g.const(40.0, -2000, 1000), -1850, 960)
    bend = g.op(Mul, g.op(Add, sway, gust, -700, 700), flex, -550, 760)
    off = g.op(Mul, bend, g.node(unreal.MaterialExpressionConstant3Vector, -550, 880,
                                 constant=unreal.LinearColor(0.89, 0.46, -0.1, 1)), -400, 760)
    mel.connect_material_property(off, "", MP.MP_WORLD_POSITION_OFFSET)

    mel.layout_material_expressions(mat)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def main():
    mat = bush_material()
    meshes = {}
    for k, (name, shape) in enumerate(SHAPES.items()):
        geo = bush_geometry(shape, 300 + k)
        path = meshgen.write_obj(f"SM_Bush_{name}", *geo)
        mesh = meshgen.import_obj(path, MESH_DIR, f"SM_Bush_{name}")
        mesh.set_material(0, mat)
        lib.save_loaded_asset(mesh)
        meshes[name] = mesh

    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if a.get_actor_label() == LABEL]
    if old:
        actors.destroy_actors(old)
    spots, rng = free_points(actors.get_all_level_actors(), SPACING, SEED,
                             density=lambda x, y: KEEP, margin=70.0, road_clear=150.0,
                             rim_keep=0.8)
    groups = {name: [] for name in SHAPES}
    for x, y in spots:
        name = rng.choice(list(SHAPES))
        sc = rng.uniform(1.4, 2.0)
        groups[name].append(unreal.Transform(unreal.Vector(x, y, 0),
                                             unreal.Rotator(0, 0, rng.uniform(0, 360)),
                                             unreal.Vector(sc, sc, sc * rng.uniform(0.85, 1.1))))
    holder = meshgen.spawn_holder(LABEL, FOLDER)
    for name, xforms in groups.items():
        if xforms:
            meshgen.add_hism(holder, f"Bush_{name}", meshes[name], mat, xforms)
    unreal.log(f"[LevelGen] {len(spots)} bushes")


if __name__ == "__main__":
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    main()
    if not level_editor.save_current_level():
        raise RuntimeError("Echec de la sauvegarde du level")
