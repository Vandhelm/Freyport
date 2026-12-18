"""Imports the trash bin ("Dustbin" from Pack+1.fbx) into /Game/Storage.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<this script> <SM_TrashBin.fbx>"
The commandlet splits -script on spaces and rejects quotes: when a path has
spaces, pass the script as its lowercase 8.3 short path with forward slashes
and the FBX through the TRASHBIN_FBX environment variable.

The source pack holds 11 unrelated props; only "Dustbin" is kept. It was
prepared in Blender before import: isolated, decimated from 4.09M to ~20k
faces (no visible loss), transforms applied, pivot moved to the bottom centre
and exported as SM_TrashBin.fbx (38 x 38 x 51 cm).
Its only material (dark grey metal, no texture) is rebuilt here as M_TrashBin.

The script is only used for the import: the created assets are saved in
Content/ and the project does not depend on it.
"""
import os
import sys

import unreal

# The FBX path comes from argv, or from TRASHBIN_FBX when it contains spaces
# (the commandlet splits -script arguments on spaces).
SRC = os.environ.get("TRASHBIN_FBX") or " ".join(sys.argv[1:]).strip('"')
DEST = "/Game/Storage"

tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def fbx_options():
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    sm = ui.static_mesh_import_data
    sm.combine_meshes = True
    sm.generate_lightmap_u_vs = True
    sm.auto_generate_collision = True
    return ui


def make_material():
    path = DEST + "/Materials/M_TrashBin"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    mat = tools.create_asset("M_TrashBin", DEST + "/Materials",
                             unreal.Material, unreal.MaterialFactoryNew())
    color = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, 0)
    color.constant = unreal.LinearColor(0.177, 0.177, 0.177, 1.0)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
    metal.r = 1.0
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 300)
    rough.r = 0.4
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def main():
    if not os.path.isfile(SRC):
        raise RuntimeError(f"Invalid source file: {SRC}")

    task = unreal.AssetImportTask()
    task.filename = SRC
    task.destination_path = DEST + "/Meshes"
    task.destination_name = "SM_TrashBin"
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = fbx_options()
    tools.import_asset_tasks([task])
    paths = list(task.imported_object_paths)
    unreal.log(f"[TrashBin] {SRC} -> {paths}")
    if not paths:
        raise RuntimeError(f"Import failed: {SRC}")

    mat = make_material()
    sm = unreal.load_asset(paths[0])
    for i in range(len(sm.static_materials)):
        sm.set_material(i, mat)
    # Interchange ignores auto_generate_collision: add a simple hull that
    # follows the tapered body. The subsystem is missing in commandlets.
    meshlib = unreal.EditorStaticMeshLibrary
    meshlib.remove_collisions(sm)
    meshlib.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.NDOP18)
    lib.save_loaded_asset(sm)
    b = sm.get_bounding_box()
    unreal.log(f"[TrashBin] OK, bounds {b.min} .. {b.max}, "
               f"tris {sm.get_num_triangles(0)}, materials {len(sm.static_materials)}")


main()
