"""Marks the road surface of /Game/Maps/Lvl_Medieval as NavArea_Road.

Customers walk with the NQF_RoadsOnly query filter, which excludes the default nav area:
anything that is not road (or a shop floor) is out of bounds for them.

The road tiles (hex_forest_road*) mix grass and road faces, so the road is found by tracing
down a 25 cm grid over every road tile and keeping the cells whose hit face uses the road
material. The cells are merged into rectangles of one road height each, and each rectangle
becomes a nav-only box component of a single "RoadNav" actor (BP_RoadNav), rebuilt from scratch
on every run.

Recast grows every nav area by the agent radius. So that the road area does not spill onto the
grass, the border cells of the road are dropped, and each box stays within a few centimetres of
its road height: next to a sunken road, the grass is out of the box's height range.

The shop floor cells (layout.SHOP_DOORS, plank tiles from shop_floor.py) are road too, whole: the
customers step from the road dead end of each storage onto its floor. Their area overlaps the
neighbouring tiles a little, so it joins the end of the road.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="Tools/LevelGen/road_nav.py"
"""
import math
import os
import sys
import time

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

MAP_PATH = "/Game/Maps/Lvl_Medieval"
ROAD_MESH_PREFIX = "hex_forest_road"
ROAD_MATERIAL = "Beige"
ROAD_NAV_CLASS = "/Game/Navigation/BP_RoadNav.BP_RoadNav_C"
ROAD_AREA = "/Game/Navigation/NavArea_Road.NavArea_Road_C"
LABEL = "RoadNav"
RAMP_LABEL = "ShopDoorRamps"   # shop_ramps.py
STEP = 25.0          # grid cell size (cm)
HALF_HEIGHT = 18.0   # vertical half size of the boxes around the road surface (sunken roads: 27 cm)
LEVEL = 10.0         # road heights are grouped by this step
FLOOR_Z = 0.0        # shop floor tiles: lawn level
FLOOR_OVERLAP = 20.0 # the floor area reaches this far over the cell edge, onto the road end

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(msg):
    unreal.log_warning("OUT " + msg)


def road_cells(world):
    """Grid cells (i, j) whose centre lies on a road face, with the road height of each cell."""
    roads = [a for a in actors.get_all_level_actors()
             if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
             and a.static_mesh_component.static_mesh.get_name().startswith(ROAD_MESH_PREFIX)]
    # the shop furniture and the plots (Blueprints) stand on the road ends: trace through them,
    # or the road in front of a shelf, where the customers are served, would be lost
    placed = [a for a in actors.get_all_level_actors() if a.get_class().get_name().endswith("_C")]
    cells, materials = {}, {}
    for a in roads:
        comp = a.static_mesh_component
        origin, extent = a.get_actor_bounds(False)
        for i in range(int((origin.x - extent.x) // STEP), int((origin.x + extent.x) // STEP) + 1):
            for j in range(int((origin.y - extent.y) // STEP), int((origin.y + extent.y) // STEP) + 1):
                if (i, j) in cells:
                    continue
                x, y = (i + 0.5) * STEP, (j + 0.5) * STEP
                hit = unreal.SystemLibrary.line_trace_single(
                    world, unreal.Vector(x, y, 500), unreal.Vector(x, y, -500),
                    unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, placed, unreal.DrawDebugTrace.NONE, True)
                if not hit:
                    continue
                t = hit.to_tuple()
                if t[10] and t[10].get_owner() and t[10].get_owner().get_actor_label() == RAMP_LABEL:
                    cells[(i, j)] = round(t[4].z / LEVEL) * LEVEL   # shop_ramps.py: road up to a floor
                    continue
                if t[10] != comp:      # something else covers the road: not walkable anyway
                    continue
                key = (comp.static_mesh.get_name(), t[15])
                if key not in materials:
                    m = comp.get_material_from_collision_face_index(t[15])
                    m = m[0] if isinstance(m, tuple) else m
                    materials[key] = m.get_name() if m else ""
                if materials[key] == ROAD_MATERIAL:
                    cells[(i, j)] = round(t[4].z / LEVEL) * LEVEL
    log(f"{len(roads)} road tiles, {len(cells)} road cells")
    floor = 0
    lim = L.HEX / 2 + FLOOR_OVERLAP
    for cell in L.SHOP_DOORS:
        cx, cy = L.to_world(*cell)
        for i in range(int((cx - lim) // STEP) - 1, int((cx + lim) // STEP) + 2):
            for j in range(int((cy - lim) // STEP) - 1, int((cy + lim) // STEP) + 2):
                dx, dy = (i + 0.5) * STEP - cx, (j + 0.5) * STEP - cy
                if (i, j) not in cells and all(
                        abs(dx * math.cos(math.radians(60 * k)) + dy * math.sin(math.radians(60 * k))) <= lim
                        for k in range(3)):
                    cells[(i, j)] = FLOOR_Z
                    floor += 1
    log(f"{len(L.SHOP_DOORS)} shop floor cells, {floor} floor grid cells")
    return cells


def erode(cells):
    """Drops the border cells of the road."""
    keep = {c: z for c, z in cells.items()
            if all((c[0] + di, c[1] + dj) in cells for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
    log(f"{len(keep)} road cells once the border is dropped")
    return keep


def rectangles(cells):
    """Greedy cover of same-height cells by axis-aligned rectangles (i0, j0, i1, j1 inclusive)."""
    out = []
    for z in sorted(set(cells.values())):
        out += [(r, z) for r in cover({c for c, cz in cells.items() if cz == z})]
    return out


def cover(left):
    out = []
    while left:
        i, j = min(left)
        j1 = j
        while (i, j1 + 1) in left:
            j1 += 1
        i1 = i
        while all((i1 + 1, y) in left for y in range(j, j1 + 1)):
            i1 += 1
        for x in range(i, i1 + 1):
            for y in range(j, j1 + 1):
                left.discard((x, y))
        out.append((i, j, i1, j1))
    return out


def rebuild_actor(rects):
    for a in actors.get_all_level_actors():
        if a.get_actor_label() == LABEL:
            actors.destroy_actor(a)
    actor = actors.spawn_actor_from_class(unreal.load_class(None, ROAD_NAV_CLASS), unreal.Vector(0, 0, 0))
    actor.set_actor_label(LABEL)
    actor.set_folder_path("Navigation")

    area = unreal.load_class(None, ROAD_AREA)
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    root = sds.k2_gather_subobject_data_for_instance(actor)[0]
    for n, ((i0, j0, i1, j1), z) in enumerate(rects):
        handle, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(
            parent_handle=root, new_class=unreal.BoxComponent, blueprint_context=None))
        if not fail.is_empty():
            raise RuntimeError(f"cannot add box {n}: {fail}")
        sds.rename_subobject(handle, unreal.Text(f"Road{n:03d}"))
        box = lib.get_associated_object(lib.get_data(handle))
        box.set_world_location(unreal.Vector((i0 + i1 + 1) * STEP / 2, (j0 + j1 + 1) * STEP / 2, z),
                               False, False)
        box.set_box_extent(unreal.Vector((i1 - i0 + 1) * STEP / 2, (j1 - j0 + 1) * STEP / 2, HALF_HEIGHT))
        box.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        box.set_editor_property("can_ever_affect_navigation", True)
        box.set_editor_property("dynamic_obstacle", True)
        box.set_editor_property("area_class_override", area)
        box.set_editor_property("use_system_default_obstacle_area_class", False)
        box.set_editor_property("hidden_in_game", True)
    log(f"{LABEL}: {len(rects)} boxes, road heights {sorted(set(z for _, z in rects))}")


def main():
    level_editor.load_level(MAP_PATH)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    t0 = time.time()
    rects = rectangles(erode(road_cells(world)))
    rebuild_actor(rects)
    level_editor.save_current_level()
    log(f"done in {time.time() - t0:.1f}s")


main()
