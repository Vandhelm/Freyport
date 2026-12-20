"""Places the shop storages of /Game/Maps/Lvl_Medieval, one per hex cell (see store_layout.py).

Fails, without saving, if a storage would share its cell with another storage, the checkout,
a crop plot or the trash bin.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="Tools/LevelGen/place_storage.py"
after build_level.py when the roads changed (the storages follow their road door), then
road_nav.py.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store_layout as S  # noqa: E402

MAP_PATH = "/Game/Maps/Lvl_Medieval"
OCCUPANTS = ("StorageShelf", "Shelf_", "Checkout", "CropPlot", "TrashBin")

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(msg):
    unreal.log_warning("OUT " + msg)


def main():
    level_editor.load_level(MAP_PATH)
    by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    wanted = {**S.STORAGE_CELLS, "Checkout": S.CHECKOUT_CELL}
    missing = [n for n in wanted if n not in by_label]
    if missing:
        raise RuntimeError(f"missing actors: {missing}")

    for name, cell in wanted.items():
        a = by_label[name]
        a.set_actor_rotation(unreal.Rotator(0.0, 0.0, S.YAW), False)
        # the storage stands so that its service location lands on the service point
        loc, served = a.get_actor_location(), a.call_method("GetServiceLocation")
        sx, sy = S.service_point(cell)
        x, y = sx - (served.x - loc.x), sy - (served.y - loc.y)
        a.set_actor_location(unreal.Vector(x, y, 0.0), False, False)
        log(f"{name}: cell {cell} at ({x:.0f}, {y:.0f}), served at ({sx:.0f}, {sy:.0f})")

    taken = {}
    for a in actors.get_all_level_actors():
        if not any(k in a.get_class().get_name() for k in OCCUPANTS):
            continue
        loc = a.get_actor_location()
        c = S.cell_of(loc.x, loc.y)
        if c in taken:
            raise RuntimeError(f"{a.get_actor_label()} and {taken[c]} share cell {c}: one storage per cell")
        taken[c] = a.get_actor_label()

    level_editor.save_current_level()
    log("storages placed, one per cell")


main()
