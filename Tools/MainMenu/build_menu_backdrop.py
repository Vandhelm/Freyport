"""Builds /Game/Maps/Lvl_MenuBackdrop, the scenery behind the title screen.

A copy of Lvl_Medieval (terrain, nature, water, lighting) without the shop: shelves,
checkout, trash bin, customer spawner, navigation and the purchase pads are removed, the land
for sale (folder Expansions) too. The plots of the progression (all empty in the game) are
planted, and planted fields fill the cells the shelves stood on. BP_MainMenuController loads it
as a level instance at runtime.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/MainMenu/build_menu_backdrop.py"
Run it again after Lvl_Medieval changes.
"""
import os

import unreal

SRC = "/Game/Maps/Lvl_Medieval"
DST = "/Game/Maps/Lvl_MenuBackdrop"
MENU = "/Game/Maps/Lvl_MainMenu"
REMOVE_CLASSES = ("BP_Shelf_", "BP_Checkout", "BP_TrashBin", "BP_CustomerSpawner", "BP_RoadNav",
                  "NavMeshBoundsVolume", "RecastNavMesh", "PlayerStart", "BP_LandExpansion")
DATA = "/Game/FarmCrops/Data/"
# crop grown on each plot type of the backdrop, ripe (last growth stage)
CROP_FOR = {"RAISED_BED": "DA_Carrot", "FIELD": "DA_Corn", "TRELLIS": "DA_Tomato", "BED": "DA_Pumpkin"}
SHOP_FIELDS = [("DA_Plot_Field_2", "DA_Wheat"), ("DA_Plot_Field_2", "DA_Corn"), ("DA_Plot_Bed_2", "DA_Pumpkin")]
RIPE = 3


def out(*a):
    unreal.log_warning("OUT " + " ".join(str(x) for x in a))


EAL = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def main():
    # EditorAssetLibrary.delete_asset reports success on the old backdrop but leaves it in place, and
    # the copy then fails: remove its file before anything loads it, and let the registry forget it
    old = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()),
                       "Maps", DST.rsplit("/", 1)[1] + ".umap")
    if os.path.exists(old):
        os.remove(old)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Maps"], True)
    les.load_level(MENU)  # never duplicate a map that is open
    if not EAL.duplicate_asset(SRC, DST):
        raise RuntimeError(f"cannot copy {SRC} to {DST}")
    les.load_level(DST)

    actors = eas.get_all_level_actors()
    shop_spots = []
    plots = []
    for_sale = [a for a in actors if str(a.get_folder_path()).startswith("Expansions")]   # land for sale
    for a in actors:
        if a in for_sale:
            continue
        cls = a.get_class().get_name()
        if cls.startswith("BP_Shelf_"):
            shop_spots.append(a.get_actor_location())
        if cls == "BP_CropPlot_C":
            plots.append(a)
    gone = [a for a in actors if a.get_class().get_name().startswith(REMOVE_CLASSES)] + for_sale
    for a in gone:
        eas.destroy_actor(a)
    out("removed", len(gone))

    def plant(plot, crop):
        plot.set_editor_property("Crop", EAL.load_asset(DATA + crop))
        plot.set_editor_property("StartStage", RIPE)
        try:
            plot.rerun_construction_scripts()
        except Exception:
            pass

    # the progression plots, ripe
    for plot in plots:
        kind = str(plot.get_editor_property("Plot").get_editor_property("PlotType")).split(".")[-1].split(":")[0]
        plant(plot, CROP_FOR.get(kind, "DA_Carrot"))
    out("plots planted", len(plots))

    # planted fields on the freed shop cells
    # (duplicate_actor crashes in a commandlet: spawn fresh plots)
    plot_class = unreal.load_class(None, "/Game/FarmCrops/Blueprints/BP_CropPlot.BP_CropPlot_C")
    for i, spot in enumerate(shop_spots):
        plot_data, crop = SHOP_FIELDS[i % len(SHOP_FIELDS)]
        plot = eas.spawn_actor_from_class(plot_class, unreal.Vector(spot.x, spot.y, 0.0))
        plot.set_editor_property("Plot", EAL.load_asset(DATA + plot_data))
        plant(plot, crop)
        plot.set_actor_label("Field_%d" % i)
    out("fields added", len(shop_spots))

    les.save_current_level()


# every actor reference lives in main(): switching maps while one is held is a fatal leak
main()
import gc
gc.collect()
les.load_level(MENU)
out("backdrop", EAL.does_asset_exist(DST))
