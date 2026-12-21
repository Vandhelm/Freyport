"""Imports the game music and the sound effects the game uses.

  /Game/Audio/Music/MS_MainTheme   "Garden Fight" chiptune by ncone, looping
  /Game/Audio/SFX/S_*              picked from "Cozy Farm SFX" and "Cozy Jingles" (Bramble & Byte)

The source files are not in the repository: point FREYPORT_AUDIO_SRC at a folder holding
  ncone-chiptune-garden-fight-535721.mp3, cozy-farm-sfx/sfx/*.wav and cozy-jingles/sfx/*.wav
(the two zips unpacked as they come).

Usage (editor closed on this project):
  set FREYPORT_AUDIO_SRC=<folder>
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/Audio/import_sounds.py"
"""
import os
import traceback

import unreal

EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

MUSIC_DIR = "/Game/Audio/Music"
SFX_DIR = "/Game/Audio/SFX"
MUSIC = ("MS_MainTheme", "ncone-chiptune-garden-fight-535721.mp3")
FARM = "cozy-farm-sfx/sfx/"
JINGLE = "cozy-jingles/sfx/"
SFX = {
    "S_SeedPlant": FARM + "seed-plant.wav",          # a seed goes in a plot
    "S_HarvestPop": FARM + "harvest-pop.wav",        # a plant is picked up
    "S_MenuOpen": FARM + "menu-open.wav",            # the seed badges show over a plot
    "S_PlotUpgrade": JINGLE + "level-up-bright.wav",  # a plot reaches its next level
    "S_PlaceItem": FARM + "place-item.wav",          # an item lands on a shelf
    "S_TrashItem": FARM + "bush-rustle.wav",         # an item falls in the trash bin
    "S_PickupItem": FARM + "pickup-item.wav",        # a customer takes an item from a shelf
    "S_CustomerArrive": FARM + "shop-bell.wav",      # a customer walks in
    "S_CustomerPay": FARM + "buy.wav",               # a customer pays at the checkout
    "S_CollectCash": FARM + "sell-coins.wav",        # the player picks up the cash pile
    "S_CustomerAngry": FARM + "ui-error.wav",        # a customer leaves with nothing
    "S_UIHover": FARM + "ui-hover.wav",
    "S_UIClick": FARM + "ui-click.wav",
}


def out(s):
    unreal.log_warning("OUT " + str(s))


def task(src, dest_dir, name):
    if not os.path.exists(src):
        raise RuntimeError(f"missing {src}")
    t = unreal.AssetImportTask()
    t.filename = src
    t.destination_path = dest_dir
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.save = False
    return t


def main():
    root = os.environ.get("FREYPORT_AUDIO_SRC", "")
    if not root:
        raise RuntimeError("set FREYPORT_AUDIO_SRC")
    for d in (MUSIC_DIR, SFX_DIR):
        if not EAL.does_directory_exist(d):
            EAL.make_directory(d)
    tasks = [task(os.path.join(root, MUSIC[1]), MUSIC_DIR, MUSIC[0])]
    tasks += [task(os.path.join(root, f), SFX_DIR, n) for n, f in SFX.items()]
    tools.import_asset_tasks(tasks)

    paths = [f"{MUSIC_DIR}/{MUSIC[0]}"] + [f"{SFX_DIR}/{n}" for n in SFX]
    for p in paths:
        s = unreal.load_asset(p)
        if not isinstance(s, unreal.SoundWave):
            raise RuntimeError(f"import failed {p}: {s}")
        if p.endswith(MUSIC[0]):
            s.set_editor_property("looping", True)
        out(f"{p} {s.get_editor_property('duration'):.2f} s")
        EAL.save_asset(p, only_if_is_dirty=False)
    out("SAVED")


try:
    main()
except Exception:
    out(traceback.format_exc())
    out("NOT SAVED")
