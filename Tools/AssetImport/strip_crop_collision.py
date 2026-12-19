"""Retire la collision simple des plantes de /Game/FarmCrops/Crops.

BP_CropPlot ajoute ses plantes avec AddComponentByClass (StaticMeshComponent,
profil BlockAllDynamic) : avec la collision generee a l'import, une plante qui pousse
bloque le joueur, voire le coince quand elle grandit autour de lui. Sans collision
simple, la capsule du joueur les traverse ; les traces "complexes" (curseur) les
touchent toujours.

Usage (editeur ferme sur ce projet, a relancer apres import_farm_crops.py) :
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<chemin absolu du projet>/Tools/AssetImport/strip_crop_collision.py"
"""
import unreal

CROPS = "/Game/FarmCrops/Crops"

lib = unreal.EditorAssetLibrary
NOTIFY = unreal.PropertyAccessChangeNotifyMode.ALWAYS  # reconstruit les donnees physiques

count = 0
for path in lib.list_assets(CROPS, recursive=False):
    mesh = lib.load_asset(path)
    if not isinstance(mesh, unreal.StaticMesh):
        continue
    body = mesh.get_editor_property("body_setup")
    geom = body.get_editor_property("agg_geom")
    if not any(geom.get_editor_property(k) for k in ("box_elems", "sphyl_elems", "sphere_elems", "convex_elems")):
        continue
    mesh.modify()
    body.set_editor_property("agg_geom", unreal.KAggregateGeom(), NOTIFY)
    lib.save_loaded_asset(mesh, only_if_is_dirty=False)
    count += 1
unreal.log_warning(f"[FarmCrops] collision simple retiree de {count} plantes")
