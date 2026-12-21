"""Road ramps up to the shop floor: one per shop cell (layout.SHOP_DOORS).

The KayKit road is sunk ROAD_DEPTH below the lawn, and the road branch of each door cell ends
against the side of the shop floor tile, which stands at lawn level: a step with the earth side of
the tile showing. A ramp of road material ("ShopDoorRamps", HISM) fills the end of that branch,
from the sunken road up to the floor edge. Its sides go down to the road, inside the banks of
the branch, so no gap shows on the sides either.

The ramps block like the ground (complex collision) and road_nav.py marks them as road, so the
customers walk up them. Run road_nav.py after this script.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/LevelGen/shop_ramps.py"
build_level.py calls build() after the shop floor seams.
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import meshgen  # noqa: E402

MAP_PATH = "/Game/Maps/Lvl_Medieval"
MESH_DIR = "/Game/Environment/Meshes"
MESH_NAME = "SM_ShopDoorRamp"
ROAD_MAT = "/Game/KayKit/Tiles/Beige"
LABEL = "ShopDoorRamps"

ROAD_DEPTH = 26.7      # the road surface, below the lawn (uu)
RAMP_LENGTH = 150.0    # along the branch, up to the floor edge: a slope of about 10 degrees
HALF_WIDTH = 54.0      # the branch is ~100 wide at the bottom, its banks reach ~60
TOP_Z = 0.3            # the floor edge strips (shop_floor.SEAM_Z) lie at this height
TOP_OVER = 2.0         # the top reaches just past the edge, under the floor edge strip
BURY = 0.5             # the low end starts this far under the road, no z-fighting


def ramp_mesh():
    """Ramp in local space: +X towards the shop floor, x = 0 on the floor tile edge."""
    x0, x1 = -RAMP_LENGTH, TOP_OVER
    z0, z1 = -ROAD_DEPTH - BURY, TOP_Z
    bottom = -ROAD_DEPTH - BURY
    w = HALF_WIDTH
    verts, normals, tris = [], [], []

    def quad(a, b, c, d, n):
        i = len(verts)
        verts.extend([a, b, c, d])
        normals.extend([n] * 4)
        # same winding as shop_floor.strip_mesh: for a triangle (p, q, r) as written,
        # (q - p) x (r - p) points away from the normal (write_obj flips Y)
        e1 = [c[k] - a[k] for k in range(3)]
        e2 = [b[k] - a[k] for k in range(3)]
        cross = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        if sum(cross[k] * n[k] for k in range(3)) < 0:
            tris.extend([(i, i + 2, i + 1), (i, i + 3, i + 2)])
        else:
            tris.extend([(i, i + 1, i + 2), (i, i + 2, i + 3)])

    # top: slope
    length = math.hypot(x1 - x0, z1 - z0)
    n_top = (-(z1 - z0) / length, 0.0, (x1 - x0) / length)
    quad((x0, -w, z0), (x0, w, z0), (x1, w, z1), (x1, -w, z1), n_top)
    # sides, down to the road
    quad((x0, w, z0), (x0, w, bottom), (x1, w, bottom), (x1, w, z1), (0.0, 1.0, 0.0))
    quad((x1, -w, z1), (x1, -w, bottom), (x0, -w, bottom), (x0, -w, z0), (0.0, -1.0, 0.0))
    # high end, against the floor tile (hidden, closes the collision)
    quad((x1, w, z1), (x1, w, bottom), (x1, -w, bottom), (x1, -w, z1), (1.0, 0.0, 0.0))
    uvs = [(0.5, 0.5)] * len(verts)   # flat colour material
    path = meshgen.write_obj(MESH_NAME, verts, uvs, normals, tris)
    mesh = meshgen.import_obj(path, MESH_DIR, MESH_NAME)
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    mesh.set_material(0, unreal.EditorAssetLibrary.load_asset(ROAD_MAT))
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    return mesh


def build():
    mesh = ramp_mesh()
    xforms = []
    for shop, door in L.SHOP_DOORS.items():
        sx, sy = L.to_world(*shop)
        dx, dy = L.to_world(*door)
        yaw = math.degrees(math.atan2(sy - dy, sx - dx))
        # the edge between the two cells, halfway
        xforms.append(unreal.Transform(unreal.Vector((sx + dx) / 2, (sy + dy) / 2, 0.0),
                                       unreal.Rotator(0, 0, yaw), unreal.Vector(1, 1, 1)))
    holder = meshgen.spawn_holder(LABEL, "Terrain")
    hism = meshgen.add_hism(holder, "Ramps", mesh, mesh.get_material(0), xforms, cast_shadow=False, cull=0)
    hism.set_collision_profile_name("BlockAll")
    hism.set_editor_property("can_ever_affect_navigation", True)
    unreal.log_warning(f"OUT {LABEL}: {len(xforms)} ramps")


if __name__ == "__main__":
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP_PATH)
    build()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
