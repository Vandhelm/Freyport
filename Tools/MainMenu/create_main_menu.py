"""Creates the title screen assets.

/Game/UI/MainMenu/WBP_MainMenu          empty widget (its layout and button events are
                                        pasted in the editor: the widget tree is not
                                        reachable from Python)
/Game/UI/MainMenu/BP_MainMenuController PlayerController with the mouse cursor shown
/Game/UI/MainMenu/BP_MainMenuGameMode   no pawn, the menu controller
/Game/Maps/Lvl_MainMenu                 blank map that uses BP_MainMenuGameMode

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/MainMenu/create_main_menu.py"
"""
import unreal

def out(*a):
    unreal.log_warning("OUT " + " ".join(str(x) for x in a))

EAL = unreal.EditorAssetLibrary
BEL = unreal.BlueprintEditorLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/UI/MainMenu"
MAP = "/Game/Maps/Lvl_MainMenu"

if not EAL.does_directory_exist(DIR):
    EAL.make_directory(DIR)


def blueprint(name, parent):
    path = DIR + "/" + name
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", parent)
    return tools.create_asset(name, DIR, unreal.Blueprint, f)


# widget
wpath = DIR + "/WBP_MainMenu"
if not EAL.does_asset_exist(wpath):
    tools.create_asset("WBP_MainMenu", DIR, unreal.WidgetBlueprint, unreal.WidgetBlueprintFactory())
EAL.save_asset(wpath)
out("widget", EAL.does_asset_exist(wpath))

# controller: cursor visible, clicks on the menu buttons
ctrl = blueprint("BP_MainMenuController", unreal.PlayerController)
BEL.compile_blueprint(ctrl)
cdo = unreal.get_default_object(BEL.generated_class(ctrl))
cdo.set_editor_property("show_mouse_cursor", True)
EAL.save_loaded_asset(ctrl)

# game mode: no pawn, the menu controller
gm = blueprint("BP_MainMenuGameMode", unreal.GameModeBase)
BEL.compile_blueprint(gm)
gcdo = unreal.get_default_object(BEL.generated_class(gm))
gcdo.set_editor_property("default_pawn_class", None)
gcdo.set_editor_property("player_controller_class", BEL.generated_class(ctrl))
EAL.save_loaded_asset(gm)
out("gm", gcdo.get_editor_property("player_controller_class"), gcdo.get_editor_property("default_pawn_class"))

# map
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if not EAL.does_asset_exist(MAP):
    ok = les.new_level(MAP, False)
    out("new_level", ok)
else:
    les.load_level(MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
ws = world.get_world_settings()
ws.set_editor_property("default_game_mode", BEL.generated_class(gm))
les.save_current_level()
out("map", EAL.does_asset_exist(MAP), ws.get_editor_property("default_game_mode"))
