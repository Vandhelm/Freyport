"""Removes the shop floor (BP_ShopFloor) from /Game/Maps/Lvl_Medieval.

The shop floor was a hand-placed sand path that did not come from the hex tiles. Customers
now walk on the hex roads only (storages stand next to the road, see store_layout.py).
Once no level actor uses it, the BP_ShopFloor asset is deleted too, unless something else
still references it.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="Tools/LevelGen/remove_shop_floor.py"
then road_nav.py (the nav changed).
"""
import unreal

MAP_PATH = "/Game/Maps/Lvl_Medieval"
SHOP_FLOOR = "/Game/Storage/Blueprints/BP_ShopFloor"

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
lib = unreal.EditorAssetLibrary


def log(msg):
    unreal.log_warning("OUT " + msg)


def main():
    if not level_editor.load_level(MAP_PATH):
        raise RuntimeError(f"cannot load {MAP_PATH}")
    floors = [a for a in actors.get_all_level_actors()
              if a.get_class().get_name().startswith("BP_ShopFloor")]
    log(f"{len(floors)} shop floor actor(s): {[a.get_actor_label() for a in floors]}")
    if floors:
        actors.destroy_actors(floors)
        if not level_editor.save_current_level():
            raise RuntimeError("level save failed")

    if lib.does_asset_exist(SHOP_FLOOR):
        refs = [r for r in lib.find_package_referencers_for_asset(SHOP_FLOOR, True)
                if r != SHOP_FLOOR]
        if refs:
            log(f"BP_ShopFloor kept, still referenced by {refs}")
        elif lib.delete_asset(SHOP_FLOOR):
            log("BP_ShopFloor asset deleted")
        else:
            raise RuntimeError("BP_ShopFloor delete failed")


main()
