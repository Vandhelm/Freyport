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

# trash bin: its own material (M_TrashBin, constant nodes). Full metal made it
# reflect the ground and read almost black from above. Half metal on a mid grey keeps
# the highlights that draw its ribs and lid without going dark.
TRASH_BIN = "/Game/Storage/Materials/M_TrashBin"
TRASH_COLOR = P.PALE_GREY
TRASH_METALLIC = 0.6
TRASH_ROUGHNESS = 0.35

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


def apply_trash_bin():
    mat = unreal.EditorAssetLibrary.load_asset(TRASH_BIN)
    if mat is None:
        raise RuntimeError(f"Asset introuvable : {TRASH_BIN}")
    MP = unreal.MaterialProperty
    mel.get_material_property_input_node(mat, MP.MP_BASE_COLOR).set_editor_property(
        "constant", unreal.LinearColor(*P.linear(TRASH_COLOR), 1.0))
    mel.get_material_property_input_node(mat, MP.MP_METALLIC).set_editor_property("r", TRASH_METALLIC)
    mel.get_material_property_input_node(mat, MP.MP_ROUGHNESS).set_editor_property("r", TRASH_ROUGHNESS)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(TRASH_BIN, only_if_is_dirty=False)
    unreal.log(f"[ArtDirection] M_TrashBin -> {TRASH_COLOR}, metallic {TRASH_METALLIC}")


if __name__ == "__main__":
    apply()
    apply_trash_bin()
