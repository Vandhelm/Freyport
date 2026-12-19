"""Imports the flowers, mushrooms and grass picked from the low-poly nature pack.

Intermediate/NaturePack/NaturePick.glb is written by nature_pack_pick.py
(system Python, numpy). Every mesh there is coloured by vertex colours, so they
all share one material here, M_NatureVertexColor (two-sided, for the thin
blades and petals).

Result: /Game/Environment/Nature/Meshes/SM_<Kind><Variant> (54 meshes).

In the open editor (Output Log, Cmd):
  py "Tools/LevelGen/nature_pack_import.py"
"""
import os

import unreal

GLB = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                   "Intermediate", "NaturePack", "NaturePick.glb"))
MESH_DIR = "/Game/Environment/Nature/Meshes"
MAT_DIR = "/Game/Environment/Nature/Materials"
MAT_NAME = "M_NatureVertexColor"

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty


def vertex_color_material():
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        mat = lib.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    vc = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -500, 0)
    mel.connect_material_property(vc, "", MP.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -500, 200)
    rough.set_editor_property("r", 0.85)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -500, 300)
    spec.set_editor_property("r", 0.3)
    mel.connect_material_property(spec, "", MP.MP_SPECULAR)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def main():
    if not os.path.exists(GLB):
        raise RuntimeError(f"{GLB} introuvable : lance d'abord nature_pack_pick.py")
    mat = vertex_color_material()
    t = unreal.AssetImportTask()
    t.filename = GLB
    t.destination_path = MESH_DIR
    t.automated = True
    t.replace_existing = True
    t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])

    meshes, extra, sizes = 0, [], []
    for path in lib.list_assets(MESH_DIR, recursive=True, include_folder=False):
        asset = lib.load_asset(path)
        if isinstance(asset, unreal.StaticMesh):
            for k in range(len(asset.static_materials)):
                asset.set_material(k, mat)
            # l'import glTF range tout dans <fichier>/StaticMeshes : on remonte dans MESH_DIR
            name = asset.get_name()
            dest = f"{MESH_DIR}/{name}"
            if path.split(".")[0] != dest:
                if lib.does_asset_exist(dest):
                    lib.delete_asset(dest)
                lib.rename_asset(path.split(".")[0], dest)
                asset = lib.load_asset(dest)
            lib.save_loaded_asset(asset)
            b = asset.get_bounding_box()
            sizes.append((name, b.max.z - b.min.z))
            meshes += 1
        else:
            extra.append(path)
    # materiaux / textures crees par l'import glTF : remplaces par M_NatureVertexColor
    for path in extra:
        lib.delete_asset(path.split(".")[0])
    for sub in ("NaturePick",):
        if lib.does_directory_exist(f"{MESH_DIR}/{sub}"):
            lib.delete_directory(f"{MESH_DIR}/{sub}")
    for name, h in sizes[:3]:
        unreal.log_warning(f"[LevelGen] {name} height {h:.1f} uu")
    unreal.log_warning(f"[LevelGen] nature pack: {meshes} meshes, removed {len(extra)} extra assets")


if __name__ == "__main__":
    main()
