"""Imports the small characters of KayKit Mystery Monthly Series 6 into /Game/KayKit/Characters/Mystery.

Usage (editor closed on this project):
  set MYSTERY_DIR=<extracted "KayKit_Mystery_Monthly_Series_6_(1.1)" folder>
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<this script>"

The pack (Kay Lousberg, CC0) holds 14 characters on two rigs. Only the 10 on the
"Medium" rig are kept (the large Orc Brute, Monstrosity and 4GTN are left out):
they share bone names and proportions with Mannequin_Medium, so they are
imported onto Mannequin_Medium_Skeleton and play the KayKit Medium animations
already in /Game/KayKit/Animations/Medium. Weapons and props live in separate
files of the pack and are not imported.

The Toy Soldier's rig has one extra bone (its wind-up key), which the import
adds to Mannequin_Medium_Skeleton; the other bones and existing animations are
unchanged.

Every colour variant shipped with a character is imported as a texture and
gets its own material instance (MI_<Name>_<Variant>); the mesh uses variant A
(Forest for the Marksman), as in the pack. All instances share M_KayKit_Character:
a texture, a tint and a roughness, with the texture alpha driving opacity for
the masked ghillie foliage and the translucent face net / glasses.

The script is only used for the import: the created assets are saved in
Content/ and the project does not depend on it.
"""
import os

import unreal

SRC = os.environ.get("MYSTERY_DIR", "")
ROOT = "/Game/KayKit/Characters/Mystery"
MATS = ROOT + "/Materials"
SKEL = "/Game/KayKit/Characters/Medium/Mannequin_Medium_Skeleton"
WHITE = "/Engine/EngineResources/WhiteSquareTexture"

tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def out(*a):
    unreal.log_warning("[mystery] " + " ".join(str(x) for x in a))


# Slot: (part name, kind, [(variant, texture path relative to the character's pack folder)])
# kind: opaque | masked (two-sided) | translucent (two-sided); "glass" uses MI_KayKit_Glass.
CHARACTERS = [
    {"name": "Lorekeeper", "dir": "1 - July 2025 - Lorekeeper", "meshes": ["Lorekeeper"],
     "slots": {"lorekeeper": ("", "opaque", [("A", "textures/lorekeeper_texture.png")]),
               "glass": "glass"}},
    {"name": "Cleric", "dir": "3 - September 2025 - Cleric", "meshes": ["Cleric"],
     "slots": {"cleric": ("", "opaque", [("A", "textures/cleric_texture.png"),
                                         ("B", "textures/cleric_texture_B.png")]),
               "glass": "glass"}},
    {"name": "PlantWarrior", "dir": "5 - November 2025 - Plant Warrior", "meshes": ["PlantWarrior"],
     "slots": {"plantcreatures": ("", "opaque", [("A", "textures/plantcreatures_texture.png"),
                                                 ("B", "textures/plantcreatures_texture_B.png")])}},
    {"name": "ToySoldier", "dir": "6 - December 2025 - Toy Soldier", "meshes": ["ToySoldier"],
     "roughness": 0.25,
     "slots": {"toy_soldier": ("", "opaque", [("A", "textures/toy_soldier_texture.png")])}},
    {"name": "Hoarder", "dir": "8 - February 2026 - Hoarder", "meshes": ["Hoarder"], "two_sided": True,
     "slots": {"hoarder": ("", "opaque", [("A", "textures/hoarder_texture.png"),
                                          ("B", "textures/hoarder_texture_B.png")])}},
    {"name": "AvianSwordsman", "dir": "9 - March 2026 - Avian Swordsman", "meshes": ["AvianSwordsman"],
     "slots": {"avian_swordsman": ("", "opaque", [("A", "textures/avianswordsman_texture.png"),
                                                  ("B", "textures/avianswordsman_texture_B.png")])}},
    {"name": "Marksman", "dir": "10 - April 2026 - Marksman", "meshes": ["Marksman"],
     "slots": {
         "marksman": ("Body", "opaque", [("Forest", "textures/marksman_texture.png"),
                                         ("Desert", "extra textures/marksman_texture_desert.png"),
                                         ("Snow", "extra textures/marksman_texture_snow.png")]),
         "marksman_ghillie": ("Ghillie", "masked", [
             ("Forest", "textures/marksman_foliage_texture.png"),
             ("Desert", "extra textures/marksman_foliage_texture_desert.png"),
             ("Snow", "extra textures/marksman_foliage_texture_snow.png")]),
         "marksman_ghillie_facenet": ("FaceNet", "translucent", [
             ("Forest", "textures/marksman_face_net_texture.png"),
             ("Desert", "extra textures/marksman_face_net_texture_desert.png"),
             ("Snow", "extra textures/marksman_face_net_texture_snow.png")])}},
    {"name": "MagicalGirl", "dir": "11 - May 2026 - Magical Girl", "meshes": ["MagicalGirl"],
     "slots": {"magicalgirl": ("", "opaque", [("A", "textures/magical_girl_texture_A.png"),
                                              ("B", "textures/magical_girl_texture_B.png"),
                                              ("C", "textures/magical_girl_texture_C.png"),
                                              ("D", "textures/magical_girl_texture_D.png")])}},
    {"name": "Farmer", "dir": "12 - June 2026 - Farmers", "meshes": ["Farmer_A", "Farmer_B"],
     "slots": {"farmer": ("", "opaque", [("A", "textures/farmer_texture_A.png"),
                                         ("B", "textures/farmer_texture_B.png")])}},
]


def save(asset):
    lib.save_loaded_asset(asset, only_if_is_dirty=False)


def import_file(filename, dest, name, options=None):
    task = unreal.AssetImportTask()
    task.filename = filename
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    if options is not None:
        task.options = options
    tools.import_asset_tasks([task])
    asset = lib.load_asset(dest + "/" + name)
    if asset is None:
        raise RuntimeError("import failed: " + filename)
    return asset


def node(mat, cls, x, y):
    return mel.create_material_expression(mat, cls, x, y)


def parent_material():
    path = MATS + "/M_KayKit_Character"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    mat = tools.create_asset("M_KayKit_Character", MATS, unreal.Material, unreal.MaterialFactoryNew())
    tex = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -700, 0)
    tex.set_editor_property("parameter_name", "BaseColor")
    tex.set_editor_property("texture", lib.load_asset(WHITE))
    tint = node(mat, unreal.MaterialExpressionVectorParameter, -700, 260)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    mul = node(mat, unreal.MaterialExpressionMultiply, -350, 0)
    mel.connect_material_expressions(tex, "RGB", mul, "A")
    mel.connect_material_expressions(tint, "RGB", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(mat, unreal.MaterialExpressionScalarParameter, -350, 200)
    rough.set_editor_property("parameter_name", "Roughness")
    rough.set_editor_property("default_value", 0.5)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    op = node(mat, unreal.MaterialExpressionScalarParameter, -700, 420)
    op.set_editor_property("parameter_name", "Opacity")
    op.set_editor_property("default_value", 1.0)
    opm = node(mat, unreal.MaterialExpressionMultiply, -350, 380)
    mel.connect_material_expressions(tex, "A", opm, "A")
    mel.connect_material_expressions(op, "", opm, "B")
    mel.connect_material_property(opm, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(tex, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(mat)
    save(mat)
    return mat


def instance(name, dest, parent, texture=None, roughness=None, kind="opaque", two_sided=False, opacity=None):
    path = dest + "/" + name
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    mi = tools.create_asset(name, dest, unreal.MaterialInstanceConstant,
                            unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    if texture is not None:
        mel.set_material_instance_texture_parameter_value(mi, "BaseColor", texture)
    if roughness is not None:
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", roughness)
    if opacity is not None:
        mel.set_material_instance_scalar_parameter_value(mi, "Opacity", opacity)
    o = mi.get_editor_property("base_property_overrides")
    if kind != "opaque":
        o.set_editor_property("override_blend_mode", True)
        o.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if kind == "masked"
                              else unreal.BlendMode.BLEND_TRANSLUCENT)
    if two_sided or kind != "opaque":
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
    mi.set_editor_property("base_property_overrides", o)
    mel.update_material_instance(mi)
    save(mi)
    return mi


def fbx_options(skeleton):
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = True
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    ui.skeleton = skeleton
    ui.create_physics_asset = True
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    data = ui.skeletal_mesh_import_data
    data.set_editor_property("update_skeleton_reference_pose", False)
    data.set_editor_property("use_t0_as_ref_pose", False)
    data.set_editor_property("convert_scene_unit", True)  # the pack is in metres
    return ui


def bounds_height(mesh):
    return round(mesh.get_bounds().box_extent.z * 2, 1)


def main():
    if not os.path.isdir(SRC):
        raise RuntimeError("set MYSTERY_DIR to the extracted pack folder, got " + repr(SRC))
    # The legacy FBX importer honours FbxImportUI (target skeleton, no materials).
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    skeleton = lib.load_asset(SKEL)
    ref = lib.load_asset("/Game/KayKit/Characters/Medium/Mannequin_Medium_Clean")
    out("reference Mannequin_Medium_Clean height", bounds_height(ref))
    parent = parent_material()
    glass = instance("MI_KayKit_Glass", MATS, parent, kind="translucent", opacity=0.2, roughness=0.1)

    for c in CHARACTERS:
        name = c["name"]
        dest = ROOT + "/" + name
        pack = os.path.join(SRC, c["dir"])
        default_mis = {}
        for slot, spec in c["slots"].items():
            if spec == "glass":
                default_mis[slot] = glass
                continue
            part, kind, variants = spec
            for i, (variant, rel) in enumerate(variants):
                stem = "_".join(x for x in (name, part, variant) if x)
                tex = import_file(os.path.join(pack, rel), dest + "/Textures", "T_" + stem)
                mi = instance("MI_" + stem, dest, parent, texture=tex, roughness=c.get("roughness"),
                              kind=kind, two_sided=c.get("two_sided", False))
                if i == 0:
                    default_mis[slot] = mi
        for mesh_name in c["meshes"]:
            fbx = os.path.join(pack, "characters", mesh_name + ".fbx")
            mesh = import_file(fbx, dest, "SK_" + mesh_name, fbx_options(skeleton))
            if mesh.get_editor_property("skeleton") != skeleton:
                raise RuntimeError(mesh_name + " was not imported onto " + SKEL)
            mats = mesh.get_editor_property("materials")
            slots = []
            for i in range(len(mats)):
                m = mats[i]  # struct copy: written back below
                slot = str(m.get_editor_property("material_slot_name"))
                mi = default_mis.get(slot) or default_mis.get(slot.lower())
                if mi is None:
                    raise RuntimeError("%s: no material for slot %s" % (mesh_name, slot))
                m.set_editor_property("material_interface", mi)
                mats[i] = m
                slots.append("%s=%s" % (slot, mi.get_name()))
            mesh.set_editor_property("materials", mats)
            save(mesh)
            out(mesh_name, "height", bounds_height(mesh), "slots", ", ".join(slots))
    # A character with an extra bone (the Toy Soldier's wind-up key) adds it to the
    # shared skeleton: save it, or the mesh would not match its skeleton on load.
    for pkg in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages():
        out("saving dirty package", pkg.get_name())
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
    out("done")


main()
