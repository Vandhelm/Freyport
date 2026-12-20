"""Navy cartoon outlines on the important objects (shelves, store props, characters,
crop plots and crops).

Only objects that render into Custom Depth get an outline, so grass, flowers and
terrain stay clean. A post-process material compares each pixel's Custom Depth
with its neighbours: where a marked object sits clearly in front of what the
pixel shows, the pixel is painted navy. That draws the silhouette and the inner
breaks of an object (shelf planks, arms) but never through an occluder.

What it does:
- creates /Game/ArtDirection/M_Outline (post process, before depth of field:
  colour and depth buffers share the render resolution there);
- turns on Render CustomDepth on every primitive of the Blueprints in TARGETS and
  writes their stencil: furniture (1) gets a thick outline, the player (3) a thick
  plain navy one, everything else (2: customers, plots, crops) a thin one. Needs r.CustomDepth=3 (DefaultEngine.ini);
- creates BP_OutlinedMeshComponent, a static mesh component that renders into
  Custom Depth by default: meshes added at runtime with "Add Component by Class"
  (the crops of BP_CropPlot) use it as their class to get an outline;
- adds the material to the "PostProcess" volume of the open level.

Run in the open editor (Output Log, Cmd):
  py "Tools/ArtDirection/outlines.py"            everything
  py "Tools/ArtDirection/outlines.py" material   only rebuild the outline material
"""
import importlib
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import palette as P  # noqa: E402

importlib.reload(P)  # the editor keeps modules loaded between runs

MAT_DIR = "/Game/ArtDirection"
MAT_NAME = "M_Outline"
THICKNESS = 2.0     # furniture outline, pixels at the render resolution
THIN_THICKNESS = 1.0  # outline of everything else
DEPTH_TOL = 0.04    # relative depth gap that counts as an edge
# Tinted outline: a dark, richer version of the object's own colour
# (dark blue on azure shelves, dark brown on soil, dark green on sprouts),
# pulled a little towards navy so the whole game shares one ink colour.
DARKEN = 0.3        # outline brightness relative to the object
SATURATION = 1.5    # outline saturation relative to the object
NAVY_MIX = 0.25    # 0 = pure object tint, 1 = plain navy

STENCIL_FURNITURE = 1   # thick outline
STENCIL_OTHER = 2       # thin outline
STENCIL_PLAYER = 3      # thick outline in plain navy (a white body would give a grey tint)

# Blueprint -> stencil
TARGETS = {
    "/Game/Storage/Blueprints/BP_Shelf_BulkBin": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_Shelf_Gondola": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_Shelf_PumpkinBin": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_Shelf_SignShelf": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_Shelf_Wall": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_StorageShelf": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_Checkout": STENCIL_FURNITURE,
    "/Game/Storage/Blueprints/BP_TrashBin": STENCIL_FURNITURE,
    "/Game/Characters/Common/BP_CharacterBase": STENCIL_OTHER,
    "/Game/Characters/Customer/BP_Customer": STENCIL_OTHER,
    "/Game/TopDown/Blueprints/BP_TopDownCharacter": STENCIL_PLAYER,
    "/Game/FarmCrops/Blueprints/BP_CropPlot": STENCIL_OTHER,
    "/Game/FarmCrops/Blueprints/BP_CarriedItem": STENCIL_OTHER,
}

OUTLINED_COMPONENT = "/Game/ArtDirection/BP_OutlinedMeshComponent"

# Scene texture ids (ESceneTextureId): SceneDepth 1, CustomDepth 13, PostProcessInput0 14,
# CustomStencil 25
HLSL = """
float2 uv = GetSceneTextureUV(Parameters);
float2 inv = View.BufferSizeAndInvSize.zw;
float cd = CD.r;
float sd = SD.r;
// is a marked object the visible surface here?
bool marked = (cd < 1e5) && (cd <= sd * 1.01);
float edge = 0;
float best = 1e6;
float2 bestP = uv;
const float2 offs[8] = {float2(1,0), float2(-1,0), float2(0,1), float2(0,-1),
                        float2(1,1), float2(-1,1), float2(1,-1), float2(-1,-1)};
// ring 0: thin, any marked object; ring 1: thick, furniture (stencil 1) and player (3)
for (int r = 0; r < 2; r++)
for (int i = 0; i < 8; i++)
{
    float2 p = uv + offs[i] * inv * (r == 0 ? ThinThickness : Thickness);
    float n = SceneTextureLookup(p, 13, false).r;
    if (n > 1e5) continue;                                  // neighbour not marked
    float st = SceneTextureLookup(p, 25, false).r;
    if (r == 1 && (st < 0.5 || abs(st - 2.0) < 0.5)) continue;  // thick ring: not for stencil 0 or 2
    bool hit = marked ? (n < cd * (1.0 - DepthTol))   // inner break of an object
                      : (n < sd - 5.0);              // silhouette, unless occluded
    if (hit && n < best) { edge = 1; best = n; bestP = p; }
}
if (edge == 0) return SceneColor.rgb + ST.r * 0.0;
// the player is outlined in plain navy
if (abs(SceneTextureLookup(bestP, 25, false).r - 3.0) < 0.5) return OutlineColor;
// colour of the object the outline belongs to, darkened and saturated
float3 obj = SceneTextureLookup(uv + (bestP - uv) * 2.0, 14, false).rgb;
float luma = dot(obj, float3(0.2126, 0.7152, 0.0722));
float3 tint = max(lerp(luma.xxx, obj, Saturation), 0.0) * Darken;
return lerp(tint, OutlineColor, NavyMix);
"""

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def scene_texture(mat, tex_id, y):
    node = mel.create_material_expression(mat, unreal.MaterialExpressionSceneTexture, -700, y)
    node.set_editor_property("scene_texture_id", tex_id)
    return node


def make_material():
    path = f"{MAT_DIR}/{MAT_NAME}"
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location",
                            unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)

    custom = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -300, 0)
    custom.set_editor_property("code", HLSL)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "Outline")
    names = ["SceneColor", "CD", "SD", "ST", "Thickness", "ThinThickness", "DepthTol",
             "OutlineColor", "Darken", "Saturation", "NavyMix"]
    inputs = []
    for n in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)

    color = scene_texture(mat, unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0, -200)
    cdepth = scene_texture(mat, unreal.SceneTextureId.PPI_CUSTOM_DEPTH, 0)
    sdepth = scene_texture(mat, unreal.SceneTextureId.PPI_SCENE_DEPTH, 200)
    mel.connect_material_expressions(color, "Color", custom, "SceneColor")
    mel.connect_material_expressions(cdepth, "Color", custom, "CD")
    mel.connect_material_expressions(sdepth, "Color", custom, "SD")
    stencil = scene_texture(mat, unreal.SceneTextureId.PPI_CUSTOM_STENCIL, 300)
    mel.connect_material_expressions(stencil, "Color", custom, "ST")

    params = [("Thickness", THICKNESS, 400), ("ThinThickness", THIN_THICKNESS, 450),
              ("DepthTol", DEPTH_TOL, 500),
              ("Darken", DARKEN, 800), ("Saturation", SATURATION, 900), ("NavyMix", NAVY_MIX, 1000)]
    for name, value, y in params:
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", value)
        mel.connect_material_expressions(p, "", custom, name)

    # before tonemapping the scene colour is linear
    navy = P.linear(P.NAVY)
    c = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -700, 600)
    c.set_editor_property("parameter_name", "OutlineColor")
    c.set_editor_property("default_value", unreal.LinearColor(*navy, 1.0))
    mel.connect_material_expressions(c, "", custom, "OutlineColor")

    mel.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    unreal.log(f"[ArtDirection] {path} created")
    return mat


def mark_blueprints():
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for path, stencil in TARGETS.items():
        bp = lib.load_asset(path)
        if bp is None:
            raise RuntimeError(f"Asset introuvable : {path}")
        count = 0
        lib_sub = unreal.SubobjectDataBlueprintFunctionLibrary
        get_obj = getattr(lib_sub, "get_associated_object", None) or lib_sub.get_object
        for handle in sds.k2_gather_subobject_data_for_blueprint(bp):
            data = sds.k2_find_subobject_data_from_handle(handle)
            comp = get_obj(data)
            if isinstance(comp, unreal.PrimitiveComponent) and not isinstance(
                    comp, (unreal.WidgetComponent, unreal.ShapeComponent)):
                comp.set_editor_property("render_custom_depth", True)
                comp.set_editor_property("custom_depth_stencil_value", stencil)
                count += 1
        # components inherited from C++ (the Character mesh) live on the class default object
        cdo = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
        if isinstance(cdo, unreal.Character):
            mesh = cdo.get_editor_property("mesh")
            mesh.set_editor_property("render_custom_depth", True)
            mesh.set_editor_property("custom_depth_stencil_value", stencil)
            count += 1
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        lib.save_loaded_asset(bp, only_if_is_dirty=False)
        unreal.log(f"[ArtDirection] {path}: custom depth (stencil {stencil}) on {count} component(s)")


def make_outlined_component():
    """Static mesh component class with Render CustomDepth on by default (created once)."""
    if lib.does_asset_exist(OUTLINED_COMPONENT):
        bp = lib.load_asset(OUTLINED_COMPONENT)
    else:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", unreal.StaticMeshComponent)
        folder, name = OUTLINED_COMPONENT.rsplit("/", 1)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, None, factory)
    cdo = unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
    cdo.set_editor_property("render_custom_depth", True)
    cdo.set_editor_property("custom_depth_stencil_value", STENCIL_OTHER)  # crops: thin outline
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    lib.save_loaded_asset(bp, only_if_is_dirty=False)
    unreal.log(f"[ArtDirection] {OUTLINED_COMPONENT} ready")


def add_to_post_process(mat):
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if a.get_actor_label() == "PostProcess":
            s = a.get_editor_property("settings")
            wb = unreal.WeightedBlendable(weight=1.0, object=mat)
            s.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[wb]))
            a.set_editor_property("settings", s)
            unreal.log("[ArtDirection] outline added to PostProcess")
            return
    raise RuntimeError("Acteur introuvable : PostProcess")


def apply():
    mat = make_material()
    make_outlined_component()
    mark_blueprints()
    add_to_post_process(mat)


if __name__ == "__main__":
    unreal.SystemLibrary.execute_console_command(None, "r.CustomDepth 3")  # stencil in this session
    if "material" in sys.argv[1:]:
        add_to_post_process(make_material())
    else:
        apply()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
