"""Land for sale around the island: groups of hex tiles bought on a deposit pad (BP_LandExpansion).

Each group in EXPANSIONS is placed in the folder "Expansions/<name>":
- Land_<name>_Tile<i>: the hex tiles (movable, hidden until bought), each carrying its own grass
  lip, grass tufts and flowers (the tufts and flowers, tagged LandGrow, spring up on landing)
- Land_<name>_Ghost<i>: hologram of each tile on the water while the land is for sale
- CropPlot_<name>_<i>: crop plots of the group, dropped from the sky once the tiles are in place
- Land_<name>_ShoreLip: the island's grass lip on the sides facing the group, hidden when the
  first tile lands (GrassLip is rebuilt without those sides)
- Land_<name>: the BP_LandExpansion, its pad on the island side facing the group

Groups never share a side with each other's lips: sides between two groups have no lip.
The NavMeshBounds grows to cover every group.
A group shows up once what it `requires` is bought: another group, or a step of progression.py
(its pad, Pad_<name>, must be placed first).

Usage (after create_assets.py, editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/LevelGen/expansions.py"
build_level.py calls main() after rebuilding the island.
"""
import math
import os
import random
import sys
from collections import defaultdict

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import cliff_lip  # noqa: E402
from grass_tufts import SHAPES, SPACING, inside_hex, meadow_density  # noqa: E402

MAP_PATH = "/Game/Maps/Lvl_Medieval"
FOLDER = "Expansions"
LAND_C = "/Game/LandExpansion/BP_LandExpansion.BP_LandExpansion_C"
GHOST_MAT = "/Game/LandExpansion/M_LandGhost"
PLOT_C = "/Game/FarmCrops/Blueprints/BP_CropPlot.BP_CropPlot_C"
PLOT_DATA = "/Game/FarmCrops/Data/"
TUFT_MESH = "/Game/Environment/Meshes/SM_GrassTuft_"
TUFT_MAT = "/Game/Environment/Materials/MI_GrassTuft_"
NATURE_DIR = "/Game/Environment/Nature/Meshes"
GHOST_Z = -55.0                # a little above the water (z -80)
PAD_INSET = 0.30               # pad distance from its cell's centre, in HEX, towards the land
PLOT_CLEAR = 0.47              # no tufts within this radius (in HEX) of a plot's centre
SEED = 31337

LABEL = "NEW LAND"

# name, cells (axial q, r), cost, pad cell, plots {cell: plot data}, required group or progression step
C = L.cell
EXPANSIONS = [
    # more farmland in front of the fields, then further along the shore
    dict(name="FrontFields", cells=[C(0, -4), C(1, -4), C(2, -4), C(3, -4)], cost=250, pad=C(0, -3),
         plots={C(1, -4): "DA_Plot_Field_1", C(2, -4): "DA_Plot_RaisedBed_1"}, requires="Shelf_Tomato"),
    dict(name="EastMeadow", cells=[C(8, 0), C(8, -1), C(8, -2), C(7, -3), C(8, -3)], cost=300, pad=C(7, -2),
         plots={C(8, -1): "DA_Plot_Field_1", C(7, -3): "DA_Plot_Trellis_1"}, requires="Shelf_Pumpkin"),
    dict(name="SouthShore", cells=[C(4, -4), C(5, -4), C(6, -4), C(4, -5), C(5, -5)], cost=500, pad=C(3, -4),
         plots={C(5, -4): "DA_Plot_RaisedBed_1", C(4, -5): "DA_Plot_Bed_1"}, requires="FrontFields"),
    dict(name="FarEast", cells=[C(9, -1), C(9, -2), C(9, -3), C(10, -2), C(10, -3)], cost=700, pad=C(8, -2),
         plots={C(9, -2): "DA_Plot_Field_1", C(10, -3): "DA_Plot_Trellis_1"}, requires="EastMeadow"),
]

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lib = unreal.EditorAssetLibrary


def out(s):
    unreal.log_warning("[LevelGen] " + str(s))


def neighbours(c):
    return [(c[0] + dq, c[1] + dr) for dq, dr in L.DIRS]


def validate():
    island = set(L.island_cells())
    owner = {}
    names = {e["name"]: e for e in EXPANSIONS}
    for e in EXPANSIONS:
        for c in e["cells"]:
            if c in island:
                raise RuntimeError(f"{e['name']}: {c} is already island")
            if c in owner:
                raise RuntimeError(f"{e['name']}: {c} also in {owner[c]}")
            owner[c] = e["name"]
        req = e.get("requires")
        if req and req not in names and req not in progression_steps():
            raise RuntimeError(f"{e['name']}: unknown requirement {req}")
        ground = island | (set(names[req]["cells"]) if req in names else set())
        if e["pad"] not in ground:
            raise RuntimeError(f"{e['name']}: pad {e['pad']} is not on land owned before")
        if not any(n in e["cells"] for n in neighbours(e["pad"])):
            raise RuntimeError(f"{e['name']}: pad {e['pad']} does not touch the group")
        if e["pad"] in plot_cells():
            raise RuntimeError(f"{e['name']}: pad {e['pad']} stands on a plot")
        for c in e["plots"]:
            if c not in e["cells"]:
                raise RuntimeError(f"{e['name']}: plot {c} outside the group")
    return owner


def plot_cells():
    import progression
    return ({st["cell"] for st in progression.STEPS if st["kind"] == "plot"}
            | {c for e in EXPANSIONS for c in e["plots"]})


def progression_steps():
    import progression
    return {st["name"] for st in progression.STEPS}


def clear_old():
    old = [a for a in actors.get_all_level_actors() if str(a.get_folder_path()).startswith(FOLDER)]
    if old:
        actors.destroy_actors(old)
    out(f"removed {len(old)} old expansion actors")


def nature_meshes():
    kinds = defaultdict(list)
    for path in lib.list_assets(NATURE_DIR, False, False):
        mesh = lib.load_asset(path.split(".")[0])
        if isinstance(mesh, unreal.StaticMesh):
            kinds[mesh.get_name()[3:].rstrip("0123456789")].append(mesh)
    return kinds


def tuft_tint(x, y, rng):
    n = (math.sin(x * 0.0031 + 0.7) * math.cos(y * 0.0026 + 1.9) + 0.5 * math.sin((x - y) * 0.0061))
    r = rng.random()
    if n > 0.75 or r < 0.04:
        return "Dry"
    if n < -0.7 or r > 0.9:
        return "Fresh"
    return "Green"


def decor(cell, has_plot, rng, kinds):
    """{(mesh, material or None): [transforms relative to the cell centre]} for one tile."""
    cx, cy = L.to_world(*cell)
    groups = defaultdict(list)
    shapes = list(SHAPES)
    weights = [SHAPES[k]["weight"] for k in shapes]
    half = L.HEX * 0.5
    n = int(2 * half / SPACING)
    for i in range(n):
        for j in range(n):
            dx = -half + (i + rng.random()) * SPACING
            dy = -half + (j + rng.random()) * SPACING
            if rng.random() > meadow_density(cx + dx, cy + dy) or not inside_hex(dx, dy, 0.9):
                continue
            if has_plot and math.hypot(dx, dy) < PLOT_CLEAR * L.HEX:
                continue
            s = rng.uniform(0.85, 1.3)
            shape = rng.choices(shapes, weights)[0]
            groups[(f"{TUFT_MESH}{shape}", f"{TUFT_MAT}{tuft_tint(cx + dx, cy + dy, rng)}")].append(
                unreal.Transform(unreal.Vector(dx, dy, 0), unreal.Rotator(0, 0, rng.uniform(0, 360)),
                                 unreal.Vector(s, s, s)))
    spots = []

    def free(dx, dy):
        if not inside_hex(dx, dy, 0.85):
            return False
        if has_plot and math.hypot(dx, dy) < PLOT_CLEAR * L.HEX:
            return False
        return all((dx - a) ** 2 + (dy - b) ** 2 > 30.0 ** 2 for a, b in spots)

    def clump(kind, count, radius, scale):
        for _ in range(12):
            ox, oy = rng.uniform(-0.3, 0.3) * L.HEX, rng.uniform(-0.3, 0.3) * L.HEX
            if free(ox, oy):
                break
        placed = 0
        for _ in range(count * 6):
            if placed >= count:
                break
            a, r = rng.uniform(0, 2 * math.pi), radius * math.sqrt(rng.random())
            dx, dy = ox + math.cos(a) * r, oy + math.sin(a) * r
            if not free(dx, dy):
                continue
            spots.append((dx, dy))
            mesh = rng.choice(kinds[kind])
            s = rng.uniform(*scale)
            groups[(mesh.get_path_name().split(".")[0], None)].append(
                unreal.Transform(unreal.Vector(dx, dy, 0), unreal.Rotator(0, 0, rng.uniform(0, 360)),
                                 unreal.Vector(s, s, s)))
            placed += 1

    flowers = [k for k in kinds if k.startswith("Flower")]
    if flowers and rng.random() < (0.35 if has_plot else 0.7):
        clump(rng.choice(flowers), rng.randint(8, 14), 130.0, (1.4, 1.9))
    for _ in range(rng.randint(1, 2)):
        if "GrassMeadow" in kinds:
            clump("GrassMeadow" if rng.random() < 0.65 else "GrassDry", rng.randint(2, 4), 60.0, (1.3, 1.8))
    return groups


def add_hism(actor, name, mesh, material, xforms, top, yaw, grow, shadow):
    """Instanced mesh on the tile, laid out around the cell centre on the lawn (unscaled, unrotated
    in world space whatever the tile's scale and yaw)."""
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    sd = unreal.SubobjectDataBlueprintFunctionLibrary
    root = sds.k2_gather_subobject_data_for_instance(actor)[0]
    handle, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent))
    if str(fail):
        raise RuntimeError(f"cannot add {name}: {fail}")
    sds.rename_subobject(handle, name)
    h = sd.get_associated_object(sd.get_data(handle))
    h.set_mobility(unreal.ComponentMobility.MOVABLE)
    h.set_static_mesh(mesh)
    if material:
        h.set_material(0, material)
    h.set_collision_profile_name("NoCollision")
    h.set_editor_property("can_ever_affect_navigation", False)
    h.set_editor_property("cast_shadow", shadow)
    h.set_editor_property("instance_end_cull_distance", 9000)
    h.set_editor_property("relative_location", unreal.Vector(0, 0, top))
    h.set_editor_property("relative_rotation", unreal.Rotator(0, 0, -yaw))
    h.set_editor_property("relative_scale3d", unreal.Vector(1 / L.SCALE, 1 / L.SCALE, 1 / L.SCALE))
    if grow:
        h.set_editor_property("component_tags", ["LandGrow"])
    h.add_instances(xforms, False, False)
    return h


def spawn_tile(e, i, cell, rng, owner, lip, kinds):
    island = set(L.island_cells())
    name = "hex_forest_detail" if rng.random() < 0.3 else "hex_forest"
    mesh = lib.load_asset(f"/Game/KayKit/Tiles/{name}")
    top = mesh.get_bounding_box().max.z
    yaw = rng.randrange(6) * 60
    x, y = L.to_world(*cell)
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, -L.TILE_HEIGHT),
                                      unreal.Rotator(0, 0, yaw))
    smc = a.static_mesh_component
    smc.set_mobility(unreal.ComponentMobility.MOVABLE)
    smc.set_static_mesh(mesh)
    a.set_actor_scale3d(unreal.Vector(L.SCALE, L.SCALE, L.SCALE))
    a.set_folder_path(f"{FOLDER}/{e['name']}")
    a.set_actor_label(f"Land_{e['name']}_Tile{i}")
    # lip only where the tile meets open water (not the island, not another group)
    sides = [cliff_lip.edge_xform(cell, k, (x, y)) for k, nb in enumerate(neighbours(cell))
             if nb not in island and nb not in owner]
    if sides:
        add_hism(a, "Lip", lip[0], lip[1], sides, top, yaw, grow=False, shadow=True)
    for k, ((mpath, mat), xforms) in enumerate(sorted(decor(cell, cell in e["plots"], rng, kinds).items(),
                                                      key=lambda kv: kv[0][0])):
        m = lib.load_asset(mpath)
        add_hism(a, f"Decor{k}_{m.get_name()[3:]}", m, lib.load_asset(mat) if mat else m.get_material(0),
                 xforms, top, yaw, grow=True, shadow=mat is None)
    return a


def spawn_ghost(e, i, cell):
    x, y = L.to_world(*cell)
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, GHOST_Z))
    smc = a.static_mesh_component
    smc.set_mobility(unreal.ComponentMobility.MOVABLE)
    smc.set_static_mesh(lib.load_asset("/Engine/BasicShapes/Plane"))
    smc.set_material(0, lib.load_asset(GHOST_MAT))
    smc.set_collision_profile_name("NoCollision")
    smc.set_editor_property("cast_shadow", False)
    smc.set_editor_property("can_ever_affect_navigation", False)
    smc.set_editor_property("translucency_sort_priority", 1)
    s = L.HEX / 100.0 * 0.97
    a.set_actor_scale3d(unreal.Vector(s, s, 1))
    a.set_folder_path(f"{FOLDER}/{e['name']}")
    a.set_actor_label(f"Land_{e['name']}_Ghost{i}")
    return a


def spawn_plot(e, i, cell, data):
    x, y = L.to_world(*cell)
    a = actors.spawn_actor_from_class(unreal.load_class(None, PLOT_C), unreal.Vector(x, y, 0))
    a.set_editor_property("Plot", lib.load_asset(PLOT_DATA + data))
    a.set_editor_property("Crop", None)
    try:
        a.rerun_construction_scripts()
    except Exception:
        pass
    a.set_folder_path(f"{FOLDER}/{e['name']}")
    a.set_actor_label(f"CropPlot_{e['name']}_{i}")
    return a


def shore_lip(e, lip):
    """The island's lip on the sides facing this group: hidden when the land arrives."""
    cells = set(e["cells"])
    xforms = [cliff_lip.edge_xform(c, k) for c, k, nb in cliff_lip.island_edges() if nb in cells]
    if not xforms:
        return None
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
    a.set_folder_path(f"{FOLDER}/{e['name']}")
    a.set_actor_label(f"Land_{e['name']}_ShoreLip")
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    sd = unreal.SubobjectDataBlueprintFunctionLibrary
    handle, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=sds.k2_gather_subobject_data_for_instance(a)[0],
        new_class=unreal.HierarchicalInstancedStaticMeshComponent))
    sds.rename_subobject(handle, "Lip")
    h = sd.get_associated_object(sd.get_data(handle))
    h.set_static_mesh(lip[0])
    h.set_material(0, lip[1])
    h.set_mobility(unreal.ComponentMobility.STATIC)
    h.set_collision_profile_name("NoCollision")
    h.set_editor_property("can_ever_affect_navigation", False)
    h.add_instances(xforms, False, True)
    return a


def pad_location(e):
    px, py = L.to_world(*e["pad"])
    near = [L.to_world(*n) for n in neighbours(e["pad"]) if n in e["cells"]]
    tx = sum(p[0] for p in near) / len(near) - px
    ty = sum(p[1] for p in near) / len(near) - py
    d = math.hypot(tx, ty)
    return unreal.Vector(px + tx / d * PAD_INSET * L.HEX, py + ty / d * PAD_INSET * L.HEX, 0.0)


def grow_nav_bounds():
    cells = set(L.island_cells()) | {c for e in EXPANSIONS for c in e["cells"]}
    pts = [L.to_world(*c) for c in cells]
    lo_x, hi_x = min(p[0] for p in pts) - L.HEX, max(p[0] for p in pts) + L.HEX
    lo_y, hi_y = min(p[1] for p in pts) - L.HEX, max(p[1] for p in pts) + L.HEX
    for a in actors.get_all_level_actors():
        if a.get_actor_label() == "NavMeshBounds":
            a.set_actor_location(unreal.Vector((lo_x + hi_x) / 2, (lo_y + hi_y) / 2, 0), False, False)
            # the default brush is 200 uu wide
            a.set_actor_scale3d(unreal.Vector((hi_x - lo_x) / 200.0, (hi_y - lo_y) / 200.0, 20.0))
            out(f"nav bounds {lo_x:.0f}..{hi_x:.0f} x {lo_y:.0f}..{hi_y:.0f}")


def main():
    owner = validate()
    clear_old()
    lip = cliff_lip.main(skip=frozenset(owner), reimport=False)
    kinds = nature_meshes()
    placed = {a.get_actor_label()[len("Pad_"):]: a for a in actors.get_all_level_actors()
              if a.get_actor_label().startswith("Pad_")}
    for e in EXPANSIONS:
        rng = random.Random(f"{SEED}-{e['name']}")
        pad = pad_location(e)
        order = sorted(e["cells"], key=lambda c: math.hypot(L.to_world(*c)[0] - pad.x, L.to_world(*c)[1] - pad.y))
        tiles = [spawn_tile(e, i, c, rng, owner, lip, kinds) for i, c in enumerate(order)]
        ghosts = [spawn_ghost(e, i, c) for i, c in enumerate(order)]
        plots = [spawn_plot(e, i, c, e["plots"][c])
                 for i, c in enumerate([c for c in order if c in e["plots"]])]
        shore = shore_lip(e, lip)
        land = actors.spawn_actor_from_class(unreal.load_class(None, LAND_C), pad)
        land.set_folder_path(f"{FOLDER}/{e['name']}")
        land.set_actor_label(f"Land_{e['name']}")
        land.set_editor_property("Cost", e["cost"])
        land.set_editor_property("Tiles", tiles)
        land.set_editor_property("Ghosts", ghosts)
        land.set_editor_property("Drops", plots)
        land.set_editor_property("HideOnBuy", [shore] if shore else [])
        land.set_editor_property("Label", LABEL)
        if e.get("requires"):
            if e["requires"] not in placed:
                raise RuntimeError(f"{e['name']}: {e['requires']} is not placed (run progression.py first)")
            land.set_editor_property("Requires", placed[e["requires"]])
        placed[e["name"]] = land
        out(f"{e['name']}: {len(tiles)} tiles, {len(plots)} plots, cost {e['cost']}, pad {pad.x:.0f},{pad.y:.0f}")
    grow_nav_bounds()


if __name__ == "__main__":
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split(".")[0] != MAP_PATH:
        if not level_editor.load_level(MAP_PATH):
            raise RuntimeError(f"cannot load {MAP_PATH}")
    main()
    if not level_editor.save_current_level():
        raise RuntimeError("level not saved")
