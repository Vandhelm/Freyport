"""Recolours the store furniture (MI_Store_*) with the Freyport palette.

The store pack came with its own supermarket colours (red-brown wood, beige,
violet blue). Its material instances are shared by every store prop, so
changing them here recolours shelves, bins, crates and counters at once.
Matte roughness keeps the saturated colours from washing out in highlights.

Run in the open editor (Output Log, Cmd):
  py "Tools/ArtDirection/recolor_store.py"
"""
import importlib
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import palette as P  # noqa: E402

importlib.reload(P)  # the editor keeps modules loaded between runs

FOLDER = "/Game/Storage/Materials/"

# MI name -> (sRGB hex, roughness); metallic is left as imported
RECOLOR = {
    "MI_Store_RedWood": (P.AZURE, 0.7),     # shelf frames, counters
    "MI_Store_Beige": (P.LIGHT_WOOD, 0.75), # shelf planks, bodies
    "MI_Store_Orange": (P.AZURE, 0.7),      # produce bin fronts, same as frames
    "MI_Store_Blue": (P.CARAMEL, 0.75),     # crates
}

mel = unreal.MaterialEditingLibrary


def apply():
    for name, (hex_color, rough) in RECOLOR.items():
        path = FOLDER + name
        mi = unreal.EditorAssetLibrary.load_asset(path)
        if mi is None:
            raise RuntimeError(f"Asset introuvable : {path}")
        mel.set_material_instance_vector_parameter_value(
            mi, "BaseColor", unreal.LinearColor(*P.linear(hex_color), 1.0))
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        mel.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        unreal.log(f"[ArtDirection] {name} -> {hex_color}, roughness {rough}")


if __name__ == "__main__":
    apply()
