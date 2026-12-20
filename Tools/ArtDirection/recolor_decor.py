"""Recolours the KayKit scenery (rocks, trees, trunks, roads) with the Freyport palette.

The KayKit pack came with muted colours (grey stone, blue-green trees). Its
material instances only hold a DiffuseColor parameter and are shared by every
placed tile and object, so changing them recolours the whole island at once.
Grass, bushes, water and flowers have their own procedural materials
(Tools/LevelGen) and are left alone.

Run in the open editor (Output Log, Cmd):
  py "Tools/ArtDirection/recolor_decor.py"
"""
import importlib
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import palette as P  # noqa: E402

importlib.reload(P)  # the editor keeps modules loaded between runs

# material instance -> sRGB hex
RECOLOR = {
    "/Game/KayKit/Objects/Stone": P.ROCK,
    "/Game/KayKit/Objects/Green": P.LEAF,
    "/Game/KayKit/Objects/GreenDark": P.LEAF_DARK,
    "/Game/KayKit/Objects/BrownDark": P.TRUNK,
    "/Game/KayKit/Tiles/BrownDark": P.TRUNK,
    "/Game/KayKit/Tiles/Beige": P.SAND,
}

mel = unreal.MaterialEditingLibrary


def apply():
    for path, hex_color in RECOLOR.items():
        mi = unreal.EditorAssetLibrary.load_asset(path)
        if mi is None:
            raise RuntimeError(f"Asset introuvable : {path}")
        mel.set_material_instance_vector_parameter_value(
            mi, "DiffuseColor", unreal.LinearColor(*P.linear(hex_color), 1.0))
        mel.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        unreal.log(f"[ArtDirection] {path} -> {hex_color}")


if __name__ == "__main__":
    apply()
