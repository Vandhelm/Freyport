"""Builds the HUD: imports the icons, creates the HUD Blueprints and sets the
HUD class of the game mode (which keeps its own graph: it is not rebuilt here).

Run with the editor closed:
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/HUD/build_hud.py"

Each Blueprint gets its layout and variables here; its Event Graph logic is
then pasted from export_graph.py (see that script). The log ends with the
few manual steps Python cannot do (ticking "Is Variable" on text widgets
used by a graph). Existing HUD assets are
left alone unless FORCE is True, which deletes and rebuilds them (pasted
graphs included).
"""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import hud_config as cfg  # noqa: E402
import umg  # noqa: E402
import widgets  # noqa: E402

FORCE = False
EAL = unreal.EditorAssetLibrary


def import_icons():
    """Imports Tools/HUD/Icons/*.png as UI textures (no mips, uncompressed UI format)."""
    folder = os.path.join(HERE, "Icons")
    tasks = []
    for file in sorted(os.listdir(folder)):
        if not file.endswith(".png"):
            continue
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", os.path.join(folder, file))
        task.set_editor_property("destination_path", cfg.ICONS_DIR)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        tasks.append(task)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for task in tasks:
        for path in task.get_editor_property("imported_object_paths"):
            tex = unreal.load_asset(path)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            EAL.save_loaded_asset(tex, only_if_is_dirty=False)
            unreal.log("[build_hud] icon " + path)


def build_widgets():
    for module in widgets.BUILD_ORDER:
        if EAL.does_asset_exist(module.ASSET):
            if not FORCE:
                unreal.log("[build_hud] keep " + module.ASSET)
                continue
            EAL.delete_asset(module.ASSET)
        module.build()
        unreal.log("[build_hud] built " + module.ASSET)


def drop_money_pill():
    """An older WBP_HUD had its own money pill (MoneyScale > MoneyPill, fed by SetMoney): the money
    is WBP_MoneyCounter's job, so the pill and its event go."""
    wbp = unreal.load_asset(cfg.HUD_WIDGET)
    name = cfg.HUD_WIDGET.rsplit("/", 1)[1]
    scale = unreal.find_object(None, "%s.%s:WidgetTree.MoneyScale" % (cfg.HUD_WIDGET, name))
    ge = unreal.BlueprintGraphEditor.get_graph_editor(unreal.BlueprintEditorLibrary.find_event_graph(wbp))
    doomed = [n for n in ge.list_all_nodes()
              if unreal.BlueprintEditorLibrary.get_node_title(n) in ("SetMoney", "SetAmount", "Get MoneyPill")]
    if scale is None and not doomed:
        return
    if doomed:
        ge.remove_nodes(doomed)
    if scale is not None and scale.get_parent() is not None:
        scale.remove_from_parent()
    unreal.BlueprintEditorLibrary.compile_blueprint(wbp)
    if wbp.get_editor_property("status") == unreal.BlueprintStatus.BS_ERROR:
        raise RuntimeError(cfg.HUD_WIDGET + " does not compile")
    EAL.save_loaded_asset(wbp, only_if_is_dirty=False)
    unreal.log("[build_hud] money pill removed from " + cfg.HUD_WIDGET)


def use_hud_in_game_mode():
    game_mode = unreal.load_asset(cfg.GAME_MODE)
    cdo = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(game_mode))
    cdo.set_editor_property("hud_class", unreal.BlueprintEditorLibrary.generated_class(unreal.load_asset(cfg.HUD_ACTOR)))
    unreal.BlueprintEditorLibrary.compile_blueprint(game_mode)
    EAL.save_loaded_asset(game_mode, only_if_is_dirty=False)
    unreal.log("[build_hud] HUD class set on " + cfg.GAME_MODE)


import_icons()
build_widgets()
drop_money_pill()
use_hud_in_game_mode()
for step in umg.MANUAL_STEPS:
    unreal.log_warning("[build_hud] manual step - " + step)
