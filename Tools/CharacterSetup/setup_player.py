"""Remplace le mannequin du template par le personnage Mannequin_Medium_Clean.

Cree /Game/Characters/Player/BS_Player_IdleWalkRun et ABP_Player (copie de ABP_Unarmed
sur le squelette du personnage), puis les branche sur BP_TopDownCharacter.

Usage (editeur ferme sur ce projet) :
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<chemin absolu du projet>/Tools/CharacterSetup/setup_player.py"
"""
import unreal

LOG = []
def p(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    unreal.log("[setup_player] " + s)

EAL = unreal.EditorAssetLibrary
AL = unreal.AnimationLibrary
BEL = unreal.BlueprintEditorLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

DST = "/Game/Characters/Player"
ANIMS = "/Game/KayKit/Animations/Medium/"
MESH = "/Game/KayKit/Characters/Medium/Mannequin_Medium_Clean"
SKEL = "/Game/KayKit/Characters/Medium/Mannequin_Medium_Skeleton"
SRC_ABP = "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"
SRC_BS = "/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run"
CHAR_BP = "/Game/TopDown/Blueprints/BP_TopDownCharacter"

WALK_SPEED = 250.0
RUN_SPEED = 550.0
MESH_SCALE = 0.82  # ~1,80 m, comme le mannequin du template (capsule inchangee)

def anim(name):
    a = EAL.load_asset(ANIMS + name)
    if a is None:
        raise RuntimeError("anim introuvable " + name)
    return a

mesh = EAL.load_asset(MESH)
skel = EAL.load_asset(SKEL)
EAL.make_directory(DST)

# --- Blend space idle / marche / course (memes axes que le template) ---
bs_path = DST + "/BS_Player_IdleWalkRun"
if EAL.does_asset_exist(bs_path):
    bs = EAL.load_asset(bs_path)  # relance : on met a jour l'asset existant
else:
    f = unreal.BlendSpaceFactoryNew()
    f.set_editor_property("target_skeleton", skel)
    bs = tools.create_asset("BS_Player_IdleWalkRun", DST, unreal.BlendSpace, f)
src_bs = EAL.load_asset(SRC_BS)
params = []
for i, sp in enumerate(src_bs.get_editor_property("blend_parameters")):
    np_ = unreal.BlendParameter()
    for k in ("display_name", "min", "max", "grid_num", "snap_to_grid", "wrap_input"):
        np_.set_editor_property(k, sp.get_editor_property(k))
    params.append(np_)
bs.set_editor_property("blend_parameters", params)
rows = [(0.0, anim("Rig_Medium_General_Idle_A")),
        (WALK_SPEED, anim("Rig_Medium_MovementBasic_Walking_A")),
        (RUN_SPEED, anim("Rig_Medium_MovementBasic_Running_A"))]
samples = []
for speed, a in rows:
    for d in range(-180, 181, 45):
        s = unreal.BlendSample()
        s.set_editor_property("animation", a)
        s.set_editor_property("sample_value", unreal.Vector(float(d), speed, 0.0))
        s.set_editor_property("rate_scale", 1.0)
        samples.append(s)
bs.set_editor_property("sample_data", samples)
# l'axe Speed du template s'arrete a 600 : on garde
try:
    bs.set_editor_property("target_weight_interpolation_speed_per_sec", src_bs.get_editor_property("target_weight_interpolation_speed_per_sec"))
except Exception as e:
    p("interp", e)
bs.modify()
try:
    bs.call_method("ValidateSampleData")
except Exception:
    pass
EAL.save_asset(bs_path, only_if_is_dirty=False)
p("blendspace", bs_path, len(bs.get_editor_property("sample_data")), "samples")

# --- Anim Blueprint : copie de ABP_Unarmed sur le nouveau squelette ---
abp_path = DST + "/ABP_Player"
if EAL.does_asset_exist(abp_path):
    abp = EAL.load_asset(abp_path)
else:
    abp = EAL.duplicate_asset(SRC_ABP, abp_path)
abp.set_editor_property("target_skeleton", skel)

seq_map = {
    "Idle": ("Rig_Medium_General_Idle_A", True),
    "Jump": ("Rig_Medium_MovementBasic_Jump_Start", False),
    "Fall Loop": ("Rig_Medium_MovementBasic_Jump_Idle", True),
    "Land": ("Rig_Medium_MovementBasic_Jump_Land", False),
}
for n in AL.get_nodes_of_class(abp, unreal.AnimGraphNode_Base, True):
    cls = type(n).__name__
    owner = n.get_outer().get_name()
    if cls == "AnimGraphNode_SequencePlayer":
        st = n.get_editor_property("node")
        name, loop = seq_map[owner]
        st.set_editor_property("sequence", anim(name))
        st.set_editor_property("loop_animation", loop)
        n.set_editor_property("node", st)
        p("sequence", owner, "->", n.get_editor_property("node").get_editor_property("sequence").get_name())
    elif cls == "AnimGraphNode_BlendSpacePlayer":
        st = n.get_editor_property("node")
        st.set_editor_property("blend_space", bs)
        n.set_editor_property("node", st)
        p("blendspace node ->", n.get_editor_property("node").get_editor_property("blend_space").get_name())
    elif cls == "AnimGraphNode_ControlRig":
        # Foot IK du mannequin UE : incompatible avec ce squelette -> neutralise
        st = n.get_editor_property("node")
        st.set_editor_property("alpha", 0.0)
        n.set_editor_property("node", st)
        p("control rig neutralise, alpha", n.get_editor_property("node").get_editor_property("alpha"))

BEL.compile_blueprint(abp)
p("abp status", abp.get_editor_property("status"))
EAL.save_asset(abp_path, only_if_is_dirty=False)

# --- Character ---
char_bp = EAL.load_asset(CHAR_BP)
gen = BEL.generated_class(char_bp)
cdo = unreal.get_default_object(gen)
m = cdo.get_editor_property("mesh")
m.set_editor_property("skeletal_mesh_asset", mesh)
m.set_editor_property("anim_class", BEL.generated_class(abp))
m.set_editor_property("relative_location", unreal.Vector(0, 0, -96.0))
m.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0))
m.set_editor_property("relative_scale3d", unreal.Vector(MESH_SCALE, MESH_SCALE, MESH_SCALE))
BEL.compile_blueprint(char_bp)
p("char status", char_bp.get_editor_property("status"))
cdo = unreal.get_default_object(BEL.generated_class(char_bp))
m = cdo.get_editor_property("mesh")
p("char mesh", m.get_editor_property("skeletal_mesh_asset").get_name(), m.get_editor_property("anim_class"), m.get_editor_property("relative_scale3d"))
EAL.save_asset(CHAR_BP, only_if_is_dirty=False)

