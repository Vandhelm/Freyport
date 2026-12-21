"""Importe le pack NewLua Studios "Stylized Farm Crops 01" dans /Game/FarmCrops.

Usage (editeur ferme sur ce projet) :
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="Tools/AssetImport/import_farm_crops.py <dossier extrait>"

<dossier extrait> contient Models/ et Texture/ tels qu'ils sont dans le .unitypackage
(Assets/NewLua Studios/Stylized Farm Crops/). Le pack Unity n'a qu'un materiau
utile (M_Gradient : une texture degradee en atlas, metallic 0, smoothness 0) ;
il est recree ici en materiau Unreal et assigne a tous les meshes.
Non importes : Plane.fbx et T_PrototypeGrid (sol de la scene de demo Unity).

Apres l'import, lancer strip_crop_collision.py (les plantes ne doivent pas bloquer le joueur).

Le script ne sert qu'a l'import : les assets crees sont sauvegardes dans Content/
et le projet n'en depend pas.
"""
import glob
import os
import sys

import unreal

SRC = sys.argv[-1] if len(sys.argv) > 1 else ""
DEST = "/Game/FarmCrops"

tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def run_tasks(files, dest, options=None):
    tasks = []
    for f in files:
        t = unreal.AssetImportTask()
        t.filename = f
        t.destination_path = dest
        t.automated = True
        t.replace_existing = True
        t.save = True
        if options is not None:
            t.options = options
        tasks.append(t)
    tools.import_asset_tasks(tasks)
    out = []
    for t in tasks:
        paths = list(t.imported_object_paths)
        unreal.log(f"[FarmCrops] {os.path.basename(t.filename)} -> {paths}")
        if not paths:
            raise RuntimeError(f"Echec de l'import : {t.filename}")
        out += paths
    return out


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


def make_material(texture):
    path = DEST + "/Materials/M_FarmCrops_Gradient"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    mat = tools.create_asset("M_FarmCrops_Gradient", DEST + "/Materials",
                             unreal.Material, unreal.MaterialFactoryNew())
    tex = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, 0)
    tex.texture = texture
    mel.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 250)
    rough.r = 1.0
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("two_sided", True)  # feuilles et cordes en simple face
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def main():
    models = os.path.join(SRC, "Models")
    tex_file = os.path.join(SRC, "Texture", "T_GradientTexture.png")
    if not os.path.isdir(models) or not os.path.isfile(tex_file):
        raise RuntimeError(f"Dossier source invalide : {SRC}")

    # Texture : degrade en atlas, pas de mips flous entre les cases de couleur
    tex_path = run_tasks([tex_file], DEST + "/Textures")[0]
    tex = unreal.load_asset(tex_path)
    tex.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    lib.save_loaded_asset(tex)
    mat = make_material(tex)

    root = sorted(glob.glob(os.path.join(models, "SM_*.fbx")))
    crops = [f for f in root if "_Seed" in f or "_Stage" in f]
    plots = [f for f in root if os.path.basename(f).startswith("SM_Plot_")]
    harvest = [f for f in root if f not in crops and f not in plots]
    parts = sorted(glob.glob(os.path.join(models, "Plots", "*.fbx")))

    meshes = []
    meshes += run_tasks(crops, DEST + "/Crops", fbx_options())
    meshes += run_tasks(harvest, DEST + "/Harvest", fbx_options())
    meshes += run_tasks(plots, DEST + "/Plots", fbx_options())
    meshes += run_tasks(parts, DEST + "/Plots/Parts", fbx_options())

    for p in meshes:
        sm = unreal.load_asset(p)
        if not isinstance(sm, unreal.StaticMesh):
            continue
        for i in range(len(sm.static_materials)):
            sm.set_material(i, mat)
        lib.save_loaded_asset(sm)
    unreal.log(f"[FarmCrops] {len(meshes)} meshes importes, materiau assigne.")


main()
