"""Grass lip along the island cliffs: the lawn spills a little over the edge with
a scalloped border and casts a soft shadow on the earth below (the "cake"
look of cosy island games).

- SM_GrassLip: one strip for one hex side. Seen from above its outer border is
  a row of round scallops; its front drops a little, also scalloped.
- "GrassLip": one instance per outer hex side of the island (road exits kept
  clear), with the tile material (/Game/KayKit/Tiles/Green, child of M_Grass)
  so the lip matches the lawn exactly.

In the open editor (Output Log, Cmd), with the level open and the game stopped:
  py "Tools/LevelGen/cliff_lip.py"
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import meshgen  # noqa: E402

MESH_DIR = "/Game/Environment/Meshes"
MESH_NAME = "SM_GrassLip"
TILE_MAT = "/Game/KayKit/Tiles/Green"
LABEL = "GrassLip"
FOLDER = "Terrain"

SIDE = L.HEX / math.sqrt(3)        # longueur d'un cote d'hexagone
OVERLAP = 10.0                     # depasse aux coins pour que les cotes se rejoignent
INNER = -12.0                      # le dessus commence un peu a l'interieur de la tuile
REACH = 9.0                        # debord vers l'exterieur
SCALLOP = 26.0                     # largeur d'un feston
TOP_Z = 1.5
STEP = 3.0


def bump(y, phase=0.0):
    return abs(math.sin(math.pi * (y + phase) / SCALLOP))


def lip_geometry():
    verts, uvs, normals, tris = [], [], [], []
    half = SIDE / 2 + OVERLAP
    n = int(2 * half / STEP)
    rows = []
    for i in range(n + 1):
        y = -half + 2 * half * i / n
        out = REACH + 6.0 * bump(y)                       # festons vus du dessus
        bottom = -11.0 - 7.0 * bump(y, SCALLOP * 0.5)     # festons du bas
        ring = [
            ((INNER, y, TOP_Z), (0.0, 0.0, 1.0)),
            ((out - 3.0, y, TOP_Z), (0.0, 0.0, 1.0)),
            ((out + 1.0, y, -3.0), (0.55, 0.0, 0.83)),
            ((out - 1.0, y, bottom), (0.45, 0.0, 0.89)),
        ]
        idx = []
        for pos, nrm in ring:
            verts.append(pos)
            normals.append(nrm)
            uvs.append((i / n, 0.0))
            idx.append(len(verts) - 1)
        rows.append(idx)
    for a, b in zip(rows, rows[1:]):
        for k in range(3):
            tris.append((a[k], a[k + 1], b[k + 1]))
            tris.append((a[k], b[k + 1], b[k]))
    return verts, uvs, normals, tris


def edge_xform(cell, k, origin=(0.0, 0.0)):
    """Lip on side k (angle 60 * k) of cell, relative to origin."""
    cx, cy = L.to_world(*cell)
    a = math.radians(60 * k)
    return unreal.Transform(
        unreal.Vector(cx - origin[0] + math.cos(a) * L.HEX / 2, cy - origin[1] + math.sin(a) * L.HEX / 2, 0.0),
        unreal.Rotator(0, 0, 60 * k), unreal.Vector(1, 1, 1))


def island_edges():
    """(cell, k, neighbour) for every cliff side of the island that gets a lip."""
    island = set(L.island_cells())
    roads = L.road_links()
    edges = []
    for cell in island:
        if cell in L.SHOP_DOORS:      # sol du magasin : pas de rebord d'herbe
            continue
        for k, (dq, dr) in enumerate(L.DIRS):
            nb = (cell[0] + dq, cell[1] + dr)
            if nb in island:
                continue
            if 60 * k in roads.get(cell, ()):     # la route sort de l'ile ici
                continue
            edges.append((cell, k, nb))
    return edges


def lip_mesh(reimport=True):
    if not reimport and unreal.EditorAssetLibrary.does_asset_exist(f"{MESH_DIR}/{MESH_NAME}"):
        return (unreal.EditorAssetLibrary.load_asset(f"{MESH_DIR}/{MESH_NAME}"),
                unreal.EditorAssetLibrary.load_asset(TILE_MAT))
    path = meshgen.write_obj(MESH_NAME, *lip_geometry(), double_sided=True)
    mesh = meshgen.import_obj(path, MESH_DIR, MESH_NAME)
    mat = unreal.EditorAssetLibrary.load_asset(TILE_MAT)
    mesh.set_material(0, mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    return mesh, mat


def main(skip=frozenset(), reimport=True):
    """skip: cells next to the island whose sides get no lip here (land for sale: the
    expansion carries those lips, see expansions.py). reimport=False keeps the existing
    SM_GrassLip (importing crashes the 5.8 commandlet)."""
    mesh, mat = lip_mesh(reimport)
    xforms = [edge_xform(cell, k) for cell, k, nb in island_edges() if nb not in skip]
    holder = meshgen.spawn_holder(LABEL, FOLDER)
    meshgen.add_hism(holder, "Lip", mesh, mat, xforms, cast_shadow=True, cull=0)
    unreal.log(f"[LevelGen] grass lip on {len(xforms)} cliff edges")
    return mesh, mat


if __name__ == "__main__":
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    main()
    if not level_editor.save_current_level():
        raise RuntimeError("Echec de la sauvegarde du level")
