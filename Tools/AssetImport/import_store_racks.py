"""Imports the store furniture of Store+Racks+Pack.fbx into /Game/Storage.

Usage (editor closed on this project):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<this script> <folder of SM_*.fbx>"
The commandlet splits -script on spaces and rejects quotes: when a path has
spaces, pass the script as its lowercase 8.3 short path with forward slashes
and the folder through the STORE_RACKS_DIR environment variable.

The source pack holds 12 props made of parented parts. They were prepared in
Blender before import: each prop joined into one mesh, transforms applied,
pivot moved to the bottom centre, exported as one SM_<Name>.fbx per prop.
The pack has no textures, only flat colours: its 16 materials are merged into
13 material instances of M_StoreProp (colour, metallic, roughness).

The script is only used for the import: the created assets are saved in
Content/ and the project does not depend on it.
"""
import os
import sys

import unreal

SRC = os.environ.get("STORE_RACKS_DIR") or " ".join(sys.argv[1:]).strip('"')
DEST = "/Game/Storage"

MESHES = [
    "SM_CheckoutCounter", "SM_ProduceBin", "SM_SignShelf", "SM_CashRegister",
    "SM_WallShelf", "SM_GondolaShelf", "SM_Fridge", "SM_ChestFreezer",
    "SM_DisplayCase", "SM_ChestFreezerSmall", "SM_CrateStack", "SM_DeliCounter",
]

# FBX slot name -> (linear colour, metallic, roughness), from the source pack
COLORS = {
    "Beige": ((1.0, 0.782, 0.459), 0.0, 0.5),
    "RedWood": ((0.565, 0.08, 0.008), 0.0, 0.5),
    "DarkWood": ((0.15, 0.04, 0.023), 0.0, 0.5),
    "Orange": ((0.929, 0.126, 0.011), 0.0, 0.5),
    "Blue": ((0.291, 0.314, 0.8), 0.0, 0.5),
    "Black": ((0.026, 0.026, 0.026), 0.0, 0.55),
    "GlossyBlack": ((0.006, 0.006, 0.006), 0.0, 0.12),
    "Screen": ((0.0, 0.0, 0.0), 0.0, 0.2),
    "DarkGrey": ((0.063, 0.063, 0.063), 0.0, 0.5),
    "LightGrey": ((0.8, 0.8, 0.8), 0.0, 0.7),
    "Glass": ((0.8, 0.8, 0.8), 0.0, 0.12),
    "Chrome": ((0.8, 0.8, 0.8), 1.0, 0.3),
    "Steel": ((0.8, 0.8, 0.8), 1.0, 0.5),
}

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


def fresh(path):
    if lib.does_asset_exist(path):
        lib.delete_asset(path)


def make_master():
    fresh(DEST + "/Materials/M_StoreProp")
    mat = tools.create_asset("M_StoreProp", DEST + "/Materials",
                             unreal.Material, unreal.MaterialFactoryNew())
    color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, 0)
    color.set_editor_property("parameter_name", "BaseColor")
    color.set_editor_property("default_value", unreal.LinearColor(0.5, 0.5, 0.5, 1.0))
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for name, prop, y, value in (("Metallic", unreal.MaterialProperty.MP_METALLIC, 200, 0.0),
                                 ("Roughness", unreal.MaterialProperty.MP_ROUGHNESS, 300, 0.5)):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -400, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", value)
        mel.connect_material_property(p, "", prop)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def make_instances(master):
    out = {}
    for key, (rgb, metal, rough) in COLORS.items():
        name = "MI_Store_" + key
        fresh(f"{DEST}/Materials/{name}")
        mi = tools.create_asset(name, DEST + "/Materials", unreal.MaterialInstanceConstant,
                                unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, master)
        mel.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(*rgb, 1.0))
        mel.set_material_instance_scalar_parameter_value(mi, "Metallic", metal)
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
        lib.save_loaded_asset(mi)
        out[key] = mi
    return out


def import_mesh(name, instances):
    src = os.path.join(SRC, name + ".fbx")
    if not os.path.isfile(src):
        raise RuntimeError(f"Missing source file: {src}")
    task = unreal.AssetImportTask()
    task.filename = src
    task.destination_path = DEST + "/Meshes"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = fbx_options()
    tools.import_asset_tasks([task])
    paths = list(task.imported_object_paths)
    if not paths:
        raise RuntimeError(f"Import failed: {src}")
    sm = unreal.load_asset(paths[0])
    for i, slot in enumerate(sm.static_materials):
        key = str(slot.material_slot_name).replace("M_Store_", "")
        if key not in instances:
            raise RuntimeError(f"{name}: unknown material slot {slot.material_slot_name}")
        sm.set_material(i, instances[key])
    # Interchange ignores auto_generate_collision: a box per prop is enough
    # to bump into the furniture. The subsystem is missing in commandlets.
    meshlib = unreal.EditorStaticMeshLibrary
    meshlib.remove_collisions(sm)
    meshlib.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.BOX)
    lib.save_loaded_asset(sm)
    b = sm.get_bounding_box()
    unreal.log(f"[StoreRacks] {name}: size {b.max - b.min}, tris {sm.get_num_triangles(0)}, "
               f"materials {len(sm.static_materials)}")


def main():
    if not os.path.isdir(SRC):
        raise RuntimeError(f"Invalid source folder: {SRC}")
    instances = make_instances(make_master())
    for name in MESHES:
        import_mesh(name, instances)


main()
