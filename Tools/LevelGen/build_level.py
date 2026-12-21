"""Construit /Game/Maps/Lvl_Medieval a partir de layout.py et des assets /Game/KayKit.

Usage (apres import_kaykit.py, editeur ferme sur ce projet) :
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="Tools/LevelGen/build_level.py"
puis road_nav.py (la route a change). La progression (progression.py : pads d'achat, parcelles,
etageres, caisse) est replacee apres les tuiles, les terres a vendre (expansions.py) a la fin.
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402
import ambience  # noqa: E402
import water  # noqa: E402
import grass_tufts  # noqa: E402
import cliff_lip  # noqa: E402
import nature_scatter  # noqa: E402
import shop_floor  # noqa: E402
import shop_ramps  # noqa: E402
import expansions  # noqa: E402
import progression  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ArtDirection"))
import outlines  # noqa: E402

MAP_PATH = "/Game/Maps/Lvl_Medieval"
TILES = "/Game/KayKit/Tiles/"
OBJECTS = "/Game/KayKit/Objects/"
FOLDERS = {"tile": "Terrain", "nature": "Nature"}

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def load_mesh(name):
    path = (TILES if name.startswith("hex_") else OBJECTS) + name
    mesh = unreal.EditorAssetLibrary.load_asset(path)
    if mesh is None:
        raise RuntimeError(f"Asset introuvable : {path} (lancer import_kaykit.py d'abord)")
    return mesh


def setup_collisions():
    """Tuiles : collision exacte (complex as simple)."""
    for folder in (TILES, OBJECTS):
        for path in unreal.EditorAssetLibrary.list_assets(folder, recursive=False):
            mesh = unreal.EditorAssetLibrary.load_asset(path)
            if not isinstance(mesh, unreal.StaticMesh):
                continue
            name = mesh.get_name()
            exact = name.startswith("hex_")
            body = mesh.get_editor_property("body_setup")
            flag = (unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if exact
                    else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
            dirty = False
            if body.get_editor_property("collision_trace_flag") != flag:
                body.set_editor_property("collision_trace_flag", flag)
                dirty = True
            if dirty:
                unreal.EditorAssetLibrary.save_loaded_asset(mesh)


def spawn_mesh(mesh, loc, yaw, scale, folder, label):
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(0, 0, yaw))
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    actor.set_folder_path(folder)
    actor.set_actor_label(label)
    return actor


def spawn(cls, loc, rot=None, folder="Monde", label=None):
    actor = actors.spawn_actor_from_class(cls, loc, rot or unreal.Rotator(0, 0, 0))
    actor.set_folder_path(folder)
    if label:
        actor.set_actor_label(label)
    return actor


def place_customer_spawner():
    """The customers come in where the street leaves the island; the trash bin stands by the fields."""
    for a in actors.get_all_level_actors():
        if a.get_actor_label() == "CustomerSpawner":
            x, y = L.to_world(*L.ROAD_EXIT)
            z = a.get_actor_location().z
            ang = math.radians(L.EXIT_ANGLE)
            # a little inside the road end: the road nav area stops short of the tile edge, and a
            # customer spawned off the navmesh finds no path and stands still
            a.set_actor_location(unreal.Vector(x - 30.0 * math.cos(ang), y - 30.0 * math.sin(ang), z),
                                 False, False)
            a.set_actor_rotation(unreal.Rotator(0.0, 0.0, L.EXIT_ANGLE + 180.0), False)
        elif a.get_actor_label() == "TrashBin":
            x, y = L.to_world(*L.TRASH_CELL)
            a.set_actor_location(unreal.Vector(x, y, 0.0), False, False)


def main():
    setup_collisions()
    # regeneration : on recharge le level existant et on retire tout ce qui est genere.
    # Les Blueprints poses a la main (magasin, etageres, parcelles, clients...) restent.
    if unreal.EditorAssetLibrary.does_asset_exist(MAP_PATH) and level_editor.load_level(MAP_PATH):
        actors.destroy_actors([a for a in actors.get_all_level_actors()
                               if not a.get_class().get_name().endswith("_C")])
        place_customer_spawner()
    elif not level_editor.new_level(MAP_PATH, False):
        raise RuntimeError("Impossible de creer le level")

    meshes = {}
    floor_mat = shop_floor.floor_material()
    placements = L.build_layout()
    counts = {}
    for p in placements:
        name = p["asset"]
        mesh = meshes.get(name) or meshes.setdefault(name, load_mesh(name))
        x, y = L.to_world(p["q"], p["r"])
        x += p.get("dx", 0.0)
        y += p.get("dy", 0.0)
        if p["kind"] == "tile":
            z, folder = -L.TILE_HEIGHT, FOLDERS["tile"]
        else:
            z, folder = 0.0, FOLDERS["nature"]
        counts[name] = counts.get(name, 0) + 1
        actor = spawn_mesh(mesh, unreal.Vector(x, y, z), p["yaw"], L.SCALE * p.get("scale", 1.0),
                           folder, f"{name}_{counts[name]:03d}")
        if p.get("floor"):
            shop_floor.paint(actor, floor_mat)

    water.spawn_water()
    shop_floor.seams(floor_mat)
    shop_ramps.build()   # la route remonte jusqu'au plancher de chaque boutique
    # ce que le joueur achete : parcelles, etageres, caisse et leurs pads (avant les touffes, qui les evitent)
    progression.main({c for e in expansions.EXPANSIONS for c in e["cells"]})
    # touffes : apres les props, pour eviter arbres et rochers
    cliff_lip.main()
    nature_scatter.main()
    grass_tufts.main()
    # terres a vendre autour de l'ile (refait aussi le rebord d'herbe face a elles)
    expansions.main()

    # ---------- Eclairage / ambiance ----------
    sun = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 3000),
                unreal.Rotator(0, -42, 35), "Eclairage", "Soleil")
    sun_comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_comp.set_editor_property("atmosphere_sun_light", True)
    sun_comp.set_editor_property("intensity", 8.0)
    sun_comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    spawn(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), folder="Eclairage", label="Atmosphere")
    sky = spawn(unreal.SkyLight, unreal.Vector(0, 0, 2000), folder="Eclairage", label="SkyLight")
    sky_comp = sky.get_component_by_class(unreal.SkyLightComponent)
    sky_comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky_comp.set_editor_property("real_time_capture", True)
    spawn(unreal.ExponentialHeightFog, unreal.Vector(0, 0, -500), folder="Eclairage", label="Brume")
    spawn(unreal.VolumetricCloud, unreal.Vector(0, 0, 0), folder="Eclairage", label="Nuages")
    ppv = spawn(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), folder="Eclairage",
                label="PostProcess")
    ppv.set_editor_property("unbound", True)
    ambience.apply()
    outlines.add_to_post_process(outlines.make_material())

    # ---------- Gameplay ----------
    sx, sy = L.to_world(*L.PLAYER_START_CELL)
    spawn(unreal.PlayerStart, unreal.Vector(sx, sy, 120), unreal.Rotator(0, 0, 180),
          "Gameplay", "PlayerStart")

    extent = L.HEX * (L.RADIUS + 1)
    nav = spawn(unreal.NavMeshBoundsVolume, unreal.Vector(*L.CENTER_WORLD, 0), folder="Gameplay",
                label="NavMeshBounds")
    # la brush par defaut fait 200 uu de cote
    nav.set_actor_scale3d(unreal.Vector(extent / 100.0, extent / 100.0, 20.0))
    b_origin, b_extent = nav.get_actor_bounds(False)
    unreal.log(f"[LevelGen] NavMeshBounds extent={b_extent}")
    recasts = [a for a in actors.get_all_level_actors() if isinstance(a, unreal.RecastNavMesh)]
    unreal.log(f"[LevelGen] RecastNavMesh existants : {len(recasts)}")
    for recast in recasts:
        recast.set_editor_property("runtime_generation", unreal.RuntimeGenerationType.DYNAMIC)

    # zone de mort sous l'ile (si le joueur tombe du bord)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    settings = world.get_world_settings()
    settings.set_editor_property("kill_z", -3000.0)

    if not level_editor.save_current_level():
        raise RuntimeError("Echec de la sauvegarde du level")
    unreal.log(f"[LevelGen] {len(placements)} placements -> {MAP_PATH} ({counts})")


main()
