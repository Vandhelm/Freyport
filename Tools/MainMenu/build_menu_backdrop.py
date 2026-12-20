"""Builds /Game/Maps/Lvl_MenuBackdrop, the scenery behind the title screen.

A copy of Lvl_Medieval (terrain, nature, water, lighting) without the shop: shelves,
checkout, trash bin, customer spawner and navigation are removed, the empty plots and the land
for sale (folder Expansions) too, and
planted fields fill the cells the shelves stood on. BP_MainMenuController loads it as a
level instance at runtime.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/MainMenu/build_menu_backdrop.py"
Run it again after Lvl_Medieval changes.
"""
import unreal

SRC = "/Game/Maps/Lvl_Medieval"
DST = "/Game/Maps/Lvl_MenuBackdrop"
MENU = "/Game/Maps/Lvl_MainMenu"
REMOVE_CLASSES = ("BP_Shelf_", "BP_Checkout", "BP_TrashBin", "BP_CustomerSpawner", "BP_RoadNav",
                  "NavMeshBoundsVolume", "RecastNavMesh", "PlayerStart")


def out(*a):
    unreal.log_warning("OUT " + " ".join(str(x) for x in a))


EAL = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def main():
    les.load_level(MENU)  # never duplicate or delete a map that is open
    if EAL.does_asset_exist(DST):
        EAL.delete_asset(DST)
    EAL.duplicate_asset(SRC, DST)
    les.load_level(DST)

    actors = eas.get_all_level_actors()
    shop_spots = []
    planted, empty = [], []
    for_sale = [a for a in actors if str(a.get_folder_path()).startswith("Expansions")]   # land for sale
    for a in actors:
        if a in for_sale:
            continue
        cls = a.get_class().get_name()
        if cls.startswith("BP_Shelf_"):
            shop_spots.append(a.get_actor_location())
        if cls == "BP_CropPlot_C":
            (empty if "Empty" in a.get_actor_label() else planted).append(a)
    gone = [a for a in actors if a.get_class().get_name().startswith(REMOVE_CLASSES)] + empty + for_sale
    for a in empty:
        shop_spots.append(a.get_actor_location())
    for a in gone:
        eas.destroy_actor(a)
    out("removed", len(gone))

    # planted fields on the freed cells, cycling through the planted plots' settings
    # (duplicate_actor crashes in a commandlet: spawn fresh plots and copy what defines them)
    for i, spot in enumerate(shop_spots):
        src = planted[i % len(planted)]
        plot = eas.spawn_actor_from_class(src.get_class(), unreal.Vector(spot.x, spot.y, src.get_actor_location().z))
        for prop in ("Plot", "Crop", "StartStage"):
            plot.set_editor_property(prop, src.get_editor_property(prop))
        plot.set_actor_label("Field_%d" % i)
    out("fields added", len(shop_spots))

    les.save_current_level()


# every actor reference lives in main(): switching maps while one is held is a fatal leak
main()
import gc
gc.collect()
les.load_level(MENU)
out("backdrop", EAL.does_asset_exist(DST))
