"""Creates the title screen assets.

/Game/UI/MainMenu/WBP_MainMenu          empty widget (its layout and button events are
                                        pasted in the editor: the widget tree is not
                                        reachable from Python)
/Game/UI/MainMenu/BP_MainMenuController PlayerController with the mouse cursor shown, that keeps
                                        looking through MenuCamera
/Game/UI/MainMenu/BP_MainMenuGameMode   a bare invisible Pawn (island Blueprints such as
                                        BP_CropPlot read the player pawn every frame), the
                                        menu controller
/Game/Maps/Lvl_MainMenu                 map that uses BP_MainMenuGameMode, with MenuCamera
                                        looking at the island; BP_MainMenuController streams
                                        Lvl_Medieval in at runtime (streaming it in the editor
                                        crashes the navigation system)

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/MainMenu/create_main_menu.py"
"""
import math
import unreal

def out(*a):
    unreal.log_warning("OUT " + " ".join(str(x) for x in a))

EAL = unreal.EditorAssetLibrary
BEL = unreal.BlueprintEditorLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/UI/MainMenu"
MAP = "/Game/Maps/Lvl_MainMenu"
TARGET = unreal.Vector(2000.0, 1400.0, 0.0)   # middle of the shop and the fields of Lvl_Medieval
CAMERA_OFFSET = unreal.Vector(-3000.0, -2000.0, 420.0)
CAMERA_YAW_SHIFT = -9.0   # turn left so the island sits on the right, away from the buttons
CAMERA_FOV = 60.0
CAMERA_PITCH_LIFT = 3.0   # look a little above the island: more sky
MENU_PAWN_SPOT = unreal.Vector(-4000.0, -4000.0, 300.0)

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
cdo.set_editor_property("auto_manage_active_camera_target", False)
EAL.save_loaded_asset(ctrl)

# game mode: no pawn, the menu controller
gm = blueprint("BP_MainMenuGameMode", unreal.GameModeBase)
BEL.compile_blueprint(gm)
gcdo = unreal.get_default_object(BEL.generated_class(gm))
gcdo.set_editor_property("default_pawn_class", unreal.Pawn)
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
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cam = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "MenuCamera"), None)
if cam is None:
    cam = eas.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 0))
    cam.set_actor_label("MenuCamera")
loc = TARGET + CAMERA_OFFSET
d = TARGET - loc
yaw = math.degrees(math.atan2(d.y, d.x)) + CAMERA_YAW_SHIFT
pitch = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))) + CAMERA_PITCH_LIFT
cam.set_actor_location_and_rotation(loc, unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False, False)
cam.set_editor_property("auto_activate_for_player", unreal.AutoReceiveInput.PLAYER0)
cc = cam.get_editor_property("camera_component")
cc.set_editor_property("field_of_view", CAMERA_FOV)
cc.set_editor_property("constrain_aspect_ratio", False)
out("camera", loc, pitch, yaw)
# the bare pawn spawns here, far from the plots so none of them reacts to it
if not any(a.get_actor_label() == "MenuPlayerStart" for a in eas.get_all_level_actors()):
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, MENU_PAWN_SPOT)
    ps.set_actor_label("MenuPlayerStart")
ws = world.get_world_settings()
ws.set_editor_property("default_game_mode", BEL.generated_class(gm))
les.save_current_level()
out("map", EAL.does_asset_exist(MAP), ws.get_editor_property("default_game_mode"))
