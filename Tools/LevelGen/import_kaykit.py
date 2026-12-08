"""Importe les assets KayKit Medieval Builder Pack (variante verte uniquement) dans /Game/KayKit.

Usage (editeur ferme sur ce projet) :
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="Tools/LevelGen/import_kaykit.py <dossier Models extrait>"

Seules les tuiles hex "forest" (le set vert) sont importees, plus les elements de
nature du kit (arbres, forets, rochers, collines, montagnes). Pas de batiments.
"""
import os
import sys

import unreal

SRC = sys.argv[-1] if len(sys.argv) > 1 else ""
DEST = "/Game/KayKit"

TILE_NAMES = ["hex_forest", "hex_forest_detail"] + [
    f"hex_forest_road{c}{s}" for c in "ABCDEFGHIJKLM" for s in ("", "_detail")
]
OBJECT_NAMES = [
    "detail_forestA", "detail_forestB", "detail_hill", "detail_rocks",
    "detail_rocks_small", "detail_treeA", "detail_treeB", "detail_treeC",
    "forest", "mountain",
]


def import_folder(files, dest):
    tasks = []
    for f in files:
        t = unreal.AssetImportTask()
        t.filename = f
        t.destination_path = dest
        t.automated = True
        t.replace_existing = True
        t.save = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for t in tasks:
        unreal.log(f"[KayKit] {os.path.basename(t.filename)} -> {list(t.imported_object_paths)}")


def main():
    if not os.path.isdir(SRC):
        raise RuntimeError(f"Dossier source introuvable : {SRC}")
    tiles = [os.path.join(SRC, "tiles", "hex", "fbx", n + ".fbx") for n in TILE_NAMES]
    objs = [os.path.join(SRC, "objects", "fbx", n + ".fbx") for n in OBJECT_NAMES]
    missing = [f for f in tiles + objs if not os.path.isfile(f)]
    if missing:
        raise RuntimeError(f"Fichiers manquants : {missing}")
    import_folder(tiles, DEST + "/Tiles")
    import_folder(objs, DEST + "/Objects")


main()
