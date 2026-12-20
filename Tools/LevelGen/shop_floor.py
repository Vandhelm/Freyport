"""Plank floor on the hex cells of the shop storages and the checkout (layout.SHOP_DOORS).

- SM_HexFloor_Base: a thin dark-wood hexagon, the only part with collision, so the
  player and the customers walk on it and the navmesh is built on top.
- SM_HexFloor_Planks: light-wood planks laid along X, with staggered end joints;
  the dark base shows through the gaps.
- "ShopFloorTiles": one instance of each per floor cell, a little inset so a thin
  ring of lawn stays visible around the floor.

road_nav.py marks the whole floor cells as road: the customers leave the road dead end
of each storage and walk on its floor.

Run by build_level.py; on its own, in the open editor (Output Log, Cmd), with the level
open and the game stopped:
  py "Tools/LevelGen/shop_floor.py"
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import meshgen  # noqa: E402
import store_layout as S  # noqa: E402

MESH_DIR = "/Game/Environment/Meshes"
BASE_MAT = "/Game/Storage/Materials/MI_Store_DarkWood"
PLANK_MAT = "/Game/Storage/Materials/MI_Store_Beige"     # LIGHT_WOOD, like the shelf planks
LABEL = "ShopFloorTiles"
FOLDER = "Terrain"

INSET = 6.0              # lawn ring left around the floor
APOTHEM = L.HEX / 2 - INSET
LIFT = 0.5               # above the lawn, against z-fighting
BASE_TOP = 3.0
PLANK_TOP = S.FLOOR_TOP - LIFT
PLANK_W = 46.0           # plank width (along Y)
PLANK_L = 170.0          # plank length (along X), end joints staggered row by row
GAP = 3.5


def hexagon(apothem):
    """Corners of the cell hexagon (flat sides facing the 6 neighbours), counter-clockwise."""
    rc = apothem / math.cos(math.radians(30))
    return [(rc * math.cos(math.radians(30 + 60 * k)), rc * math.sin(math.radians(30 + 60 * k)))
            for k in range(6)]


def clip(poly, nx, ny, d):
    """Keeps the part of a convex polygon where nx*x + ny*y <= d."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = nx * p[0] + ny * p[1] - d, nx * q[0] + ny * q[1] - d
        if fp <= 0:
            out.append(p)
        if (fp < 0) != (fq < 0) and fp != fq:
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def area(poly):
    return 0.5 * sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))


class Mesh:
    def __init__(self):
        self.verts, self.uvs, self.normals, self.tris = [], [], [], []

    def face(self, pts, normal):
        """Convex face (counter-clockwise seen from the normal side), fan-triangulated."""
        i0 = len(self.verts)
        for x, y, z in pts:
            self.verts.append((x, y, z))
            self.normals.append(normal)
            self.uvs.append((x / 100.0, y / 100.0) if normal[2] else ((x + y) / 100.0, z / 100.0))
        for k in range(1, len(pts) - 1):
            self.tris.append((i0, i0 + k, i0 + k + 1))

    def prism(self, poly, z0, z1):
        """Extruded convex polygon: top face and sides (no bottom, it lies on the lawn)."""
        if area(poly) < 0:
            poly = poly[::-1]
        self.face([(x, y, z1) for x, y in poly], (0.0, 0.0, 1.0))
        for p, q in zip(poly, poly[1:] + poly[:1]):
            ex, ey = q[0] - p[0], q[1] - p[1]
            n = math.hypot(ex, ey)
            if n < 1e-3:
                continue
            self.face([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)],
                      (ey / n, -ex / n, 0.0))

    def write(self, name):
        return meshgen.write_obj(name, self.verts, self.uvs, self.normals, self.tris,
                                 double_sided=True)


def base_mesh():
    m = Mesh()
    m.prism(hexagon(APOTHEM), 0.0, BASE_TOP)
    return m


def planks_mesh():
    m = Mesh()
    hexa = hexagon(APOTHEM - GAP)
    ext = APOTHEM / math.cos(math.radians(30))
    row = 0
    y = -ext
    while y < ext:
        strip = clip(clip(hexa, 0, -1, -(y + GAP / 2)), 0, 1, y + PLANK_W - GAP / 2)
        x = -ext - (row * 0.37 % 1.0) * PLANK_L
        while x < ext and len(strip) >= 3:
            piece = clip(clip(strip, -1, 0, -(x + GAP / 2)), 1, 0, x + PLANK_L - GAP / 2)
            if len(piece) >= 3 and abs(area(piece)) > 40.0:
                m.prism(piece, BASE_TOP, PLANK_TOP)
            x += PLANK_L
        y += PLANK_W
        row += 1
    return m


def import_mesh(name, mesh, material, collide):
    sm = meshgen.import_obj(mesh.write(name), MESH_DIR, name)
    sm.set_material(0, unreal.EditorAssetLibrary.load_asset(material))
    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag",
                             unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if collide
                             else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    return sm


def main():
    base = import_mesh("SM_HexFloor_Base", base_mesh(), BASE_MAT, True)
    planks = import_mesh("SM_HexFloor_Planks", planks_mesh(), PLANK_MAT, False)
    xforms = []
    for cell in L.SHOP_DOORS:
        x, y = L.to_world(*cell)
        xforms.append(unreal.Transform(unreal.Vector(x, y, LIFT), unreal.Rotator(0, 0, 0),
                                       unreal.Vector(1, 1, 1)))
    holder = meshgen.spawn_holder(LABEL, FOLDER)
    hb = meshgen.add_hism(holder, "Base", base, base.get_material(0), xforms, cull=0)
    hb.set_collision_profile_name("BlockAll")
    hb.set_editor_property("can_ever_affect_navigation", True)
    meshgen.add_hism(holder, "Planks", planks, planks.get_material(0), xforms, cull=0)
    unreal.log(f"[LevelGen] plank floor on {len(xforms)} shop cells")


if __name__ == "__main__":
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    main()
    if not level_editor.save_current_level():
        raise RuntimeError("Echec de la sauvegarde du level")
