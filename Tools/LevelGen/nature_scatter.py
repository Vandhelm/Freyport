"""Scatters the nature pack plants (flowers, mushrooms, grass) over the island in clumps.

- Flowers: patches of one species (daisy, lavender or tulip), 5 to 12 plants.
- Mushrooms: small groups of one kind at the foot of some trees.
- Reeds: along the island rim; meadow and dry grass in small loose clumps.

Every spot comes from grass_tufts.free_points (off roads, mountains, objects
and the very edge of the island) and keeps clear of the bushes.
One actor "NatureDecor" (folder Nature) holds one instanced mesh per plant mesh.

In the open editor (Output Log, Cmd), with the level open and the game stopped:
  py "Tools/LevelGen/nature_scatter.py"
"""
import math
import os
import random
import sys
from collections import defaultdict

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import meshgen  # noqa: E402
from grass_tufts import axial_round, free_points, inside_hex  # noqa: E402

MESH_DIR = "/Game/Environment/Nature/Meshes"
LABEL = "NatureDecor"
FOLDER = "Nature"
SEED = 2718
CELL = 40.0                   # pas des emplacements libres

# reglages d'origine pour l'ile de rayon 9 (271 tuiles), ramenes a la surface actuelle
AREA = len(L.island_cells()) / 271.0
FLOWER_PATCHES = round(90 * AREA)
FLOWER_PATCH = (8, 18)
FLOWER_RADIUS = 150.0
MUSHROOM_TREE_SHARE = 0.55    # part des arbres avec des champignons au pied
GRASS_CLUMPS = round(60 * AREA)
REED_CLUMPS = round(26 * AREA)

lib = unreal.EditorAssetLibrary


def load_meshes():
    kinds = defaultdict(list)
    for path in lib.list_assets(MESH_DIR, False, False):
        mesh = lib.load_asset(path.split(".")[0])
        if isinstance(mesh, unreal.StaticMesh):
            kind = mesh.get_name()[3:].rstrip("0123456789")      # SM_FlowerDaisy08 -> FlowerDaisy
            kinds[kind].append(mesh)
    if not kinds:
        raise RuntimeError(f"Aucun mesh dans {MESH_DIR} : lance nature_pack_import.py")
    return kinds


def tree_spots(actors):
    out = []
    for a in actors:
        for comp in a.get_components_by_class(unreal.StaticMeshComponent):
            if isinstance(comp, unreal.InstancedStaticMeshComponent) or comp.static_mesh is None:
                continue
            if "tree" in comp.static_mesh.get_name().lower():
                p = comp.get_world_location()
                out.append((p.x, p.y))
    return out


def bush_spots(actors):
    out = []
    for a in actors:
        if a.get_actor_label() != "Bushes":
            continue
        for h in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            for i in range(h.get_instance_count()):
                t = h.get_instance_transform(i, True)
                out.append((t.translation.x, t.translation.y, 60.0 * t.scale3d.x))
    return out


def main():
    kinds = load_meshes()
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if a.get_actor_label() == LABEL]
    if old:
        actors.destroy_actors(old)
    level = actors.get_all_level_actors()

    spots, rng = free_points(level, CELL, SEED, density=lambda x, y: 1.0, margin=22.0,
                             road_clear=85.0, rim_keep=0.88)
    bushes = bush_spots(level)
    spots = [(x, y) for x, y in spots
             if all((x - bx) ** 2 + (y - by) ** 2 > br * br for bx, by, br in bushes)]
    grid = defaultdict(list)
    for p in spots:
        grid[(int(p[0] // 100), int(p[1] // 100))].append(p)
    used = set()

    def near(x, y, r):
        out = []
        for gx in range(int((x - r) // 100), int((x + r) // 100) + 1):
            for gy in range(int((y - r) // 100), int((y + r) // 100) + 1):
                out += [p for p in grid.get((gx, gy), ())
                        if p not in used and (p[0] - x) ** 2 + (p[1] - y) ** 2 <= r * r]
        return out

    instances = defaultdict(list)          # mesh -> transforms

    def plant(kind, p, scale):
        used.add(p)
        # rayon de 1 case autour pour ne pas empiler deux plantes
        for q in near(p[0], p[1], CELL * 0.9):
            used.add(q)
        mesh = rng.choice(kinds[kind])
        s = rng.uniform(*scale)
        instances[mesh].append(unreal.Transform(
            unreal.Vector(p[0] + rng.uniform(-6, 6), p[1] + rng.uniform(-6, 6), 0),
            unreal.Rotator(0, 0, rng.uniform(0, 360)), unreal.Vector(s, s, s)))

    def clump(kind, cx, cy, radius, count, scale):
        cand = near(cx, cy, radius)
        rng.shuffle(cand)
        cand.sort(key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2 + rng.uniform(0, radius * radius))
        n = 0
        for p in cand:
            if n >= count:
                break
            if p not in used:
                plant(kind, p, scale)
                n += 1
        return n

    counts = defaultdict(int)
    # fleurs : plaques d'une seule espece
    flowers = [k for k in kinds if k.startswith("Flower")]
    for _ in range(FLOWER_PATCHES):
        cx, cy = rng.choice(spots)
        counts["flowers"] += clump(rng.choice(flowers), cx, cy, FLOWER_RADIUS,
                                   rng.randint(*FLOWER_PATCH), (1.4, 1.9))
    # champignons au pied des arbres
    mushrooms = [k for k in kinds if k.startswith("Mushroom")]
    for tx, ty in tree_spots(level):
        if rng.random() < MUSHROOM_TREE_SHARE:
            counts["mushrooms"] += clump(rng.choice(mushrooms), tx, ty, 150.0, rng.randint(2, 4),
                                         (1.4, 1.9))
    # roseaux sur le pourtour de l'ile
    island = set(L.island_cells())
    border = {c for c in island if any((c[0] + dq, c[1] + dr) not in island for dq, dr in L.DIRS)}
    rim = []
    for x, y in spots:
        cell = axial_round(x, y)
        cx, cy = L.to_world(*cell)
        if cell in border and not inside_hex(x - cx, y - cy, 0.72):
            rim.append((x, y))
    for _ in range(REED_CLUMPS if rim else 0):
        cx, cy = rng.choice(rim)
        counts["reeds"] += clump("GrassReed", cx, cy, 70.0, rng.randint(3, 6), (1.3, 1.8))
    # herbes hautes et seches
    for _ in range(GRASS_CLUMPS):
        cx, cy = rng.choice(spots)
        kind = "GrassMeadow" if rng.random() < 0.65 else "GrassDry"
        counts["grass"] += clump(kind, cx, cy, 60.0, rng.randint(2, 4), (1.3, 1.8))

    holder = meshgen.spawn_holder(LABEL, FOLDER)
    for mesh, xforms in sorted(instances.items(), key=lambda kv: kv[0].get_name()):
        meshgen.add_hism(holder, mesh.get_name()[3:], mesh, mesh.get_material(0), xforms,
                         cast_shadow=True, cull=9000)
    unreal.log_warning(f"[LevelGen] nature decor: {dict(counts)} in {len(instances)} meshes")


if __name__ == "__main__":
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    main()
    if not level_editor.save_current_level():
        raise RuntimeError("Echec de la sauvegarde du level")
