"""Remplace le mannequin du template par le personnage Mannequin_Medium_Clean.

Cree /Game/Characters/Player/BS_Player_Locomotion et ABP_Player (copie de ABP_Unarmed
sur le squelette du personnage), CR_Player_Proportions (reduit la tete a HEAD_SCALE),
puis les branche sur BP_TopDownCharacter (avec un angle de sol marchable releve).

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

WALKABLE_FLOOR_ANGLE = 55.0  # les rebords biseautes des chemins font 45-50 deg (defaut 44,8)
HEAD_SCALE = 0.7  # tete du modele jugee trop grosse : reduite autour de l'os "head"
MESH_SCALE = 0.82  # ~1,80 m, comme le mannequin du template (capsule inchangee)

def anim(name):
    a = EAL.load_asset(ANIMS + name)
    if a is None:
        raise RuntimeError("anim introuvable " + name)
    return a

mesh = EAL.load_asset(MESH)
skel = EAL.load_asset(SKEL)
EAL.make_directory(DST)

# --- Blend space idle / marche / course ---
# Une blend space n'est utilisable qu'avec sa triangulation (BlendSpaceData), que seul
# l'editeur de blend space calcule : creee ou modifiee en Python, elle reste vide et le
# personnage passe en T-pose. On duplique donc celle du template (deja triangulee) sur
# notre squelette avec le retarget IK, puis on ne change que ses animations : les
# positions des echantillons (directions x vitesses 0 / 300 / 600) restent identiques.
bs_path = DST + "/BS_Player_Locomotion"
TMP = DST + "/Tmp"
if not EAL.does_asset_exist(bs_path):
    # retarget ne sait ni ecraser un asset ni reprendre le nom d'un asset supprime : il ne
    # sert qu'a la creation ; une relance met seulement a jour les animations ci-dessous
    src_mesh = EAL.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")

    def make_rig(name, skm):
        rig = tools.create_asset(name, TMP, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
        unreal.IKRigController.get_controller(rig).set_skeletal_mesh(skm)
        return rig

    rtg = tools.create_asset("RTG_Tmp", TMP, unreal.IKRetargeter, unreal.IKRetargetFactory())
    rtg_ctl = unreal.IKRetargeterController.get_controller(rtg)
    rtg_ctl.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, make_rig("IK_TmpSource", src_mesh))
    rtg_ctl.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, make_rig("IK_TmpTarget", mesh))
    unreal.IKRetargetBatchOperation.duplicate_and_retarget(
        [EAL.find_asset_data(SRC_BS)], src_mesh, mesh, rtg,
        search="BS_Idle_Walk_Run", replace="BS_Player_Locomotion",
        target_path=DST, include_referenced_assets=False)
    EAL.delete_directory(TMP)

bs = EAL.load_asset(bs_path)
if bs is None or bs.get_skeleton() != skel:
    raise RuntimeError("blend space non creee sur le squelette du personnage")
by_speed = {0.0: anim("Rig_Medium_General_Idle_A"),
            300.0: anim("Rig_Medium_MovementBasic_Walking_A"),
            600.0: anim("Rig_Medium_MovementBasic_Running_A")}
samples = list(bs.get_editor_property("sample_data"))
for smp in samples:
    smp.set_editor_property("animation", by_speed[smp.get_editor_property("sample_value").y])
# NEVER : une notification ferait recalculer (et vider) la triangulation hors de l'editeur
NO_NOTIFY = unreal.PropertyAccessChangeNotifyMode.NEVER
bs.set_editor_property("sample_data", samples, NO_NOTIFY)
EAL.save_asset(bs_path, only_if_is_dirty=False)
p("blendspace", bs_path, bs.get_skeleton().get_name(), len(samples), "samples")

# --- Control Rig : proportions (taille de la tete) ---
cr_path = DST + "/CR_Player_Proportions"
if EAL.does_asset_exist(cr_path):
    cr = EAL.load_asset(cr_path)
else:
    cr = unreal.ControlRigBlueprintFactory.create_new_control_rig_asset(cr_path)
cr.set_preview_mesh(mesh)
cr.get_hierarchy_controller().import_bones_from_asset(SKEL, "None", True, True, False, False)
ctl = cr.get_controller_by_name("RigVMModel")
for node in list(cr.get_default_model().get_nodes()):
    ctl.remove_node_by_name(node.get_name(), False)
ctl.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_BeginExecution", "Execute", unreal.Vector2D(0, 0), "BeginExecution")
ctl.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_SetScale", "Execute", unreal.Vector2D(300, 0), "SetHeadScale")
ctl.set_pin_default_value("SetHeadScale.Item.Type", "Bone", False)
ctl.set_pin_default_value("SetHeadScale.Item.Name", "head", False)
ctl.set_pin_default_value("SetHeadScale.Space", "LocalSpace", False)
ctl.set_pin_default_value("SetHeadScale.Scale", "(X=%f,Y=%f,Z=%f)" % (HEAD_SCALE, HEAD_SCALE, HEAD_SCALE), False)
ctl.add_link("BeginExecution.ExecuteContext", "SetHeadScale.ExecuteContext")
# ABP_Unarmed lie une entree "Should Do IKTrace" de l'ancien rig : variable publique inutilisee
if "ShouldDoIKTrace" not in [str(v.name) for v in cr.get_member_variables()]:
    cr.add_member_variable("ShouldDoIKTrace", "bool", True, False, "False")
unreal.BlueprintEditorLibrary.compile_blueprint(cr)
EAL.save_asset(cr_path, only_if_is_dirty=False)
p("control rig", cr_path, [n.get_node_path() for n in cr.get_default_model().get_nodes()])
cr_class = BEL.generated_class(cr).get_path_name()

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
        if owner not in seq_map:
            continue  # noeud ajoute ailleurs (ex. pose de portage de la ferme) : on n'y touche pas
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
        # Remplace le Foot IK du mannequin UE (incompatible) par CR_Player_Proportions
        st = n.get_editor_property("node")
        st.import_text('(ControlRigAssetReference=(BlueprintRigClass="%s",ControlRigAsset=None),Alpha=1.000000)' % cr_class)
        st.set_editor_property("alpha", 1.0)
        n.set_editor_property("node", st)
        p("control rig node", n.get_editor_property("node").export_text()[:160])

BEL.compile_blueprint(abp)
p("abp status", abp.get_editor_property("status"))
EAL.save_asset(abp_path, only_if_is_dirty=False)

# ancienne blend space (creee en Python, sans triangulation -> T-pose en marche)
OLD_BS = DST + "/BS_Player_IdleWalkRun"
if EAL.does_asset_exist(OLD_BS):
    EAL.delete_asset(OLD_BS)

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
mv = cdo.get_editor_property("character_movement")
mv.set_editor_property("walkable_floor_angle", WALKABLE_FLOOR_ANGLE)  # met aussi a jour WalkableFloorZ
# mur invisible au bord de l'ile : le joueur ne descend jamais d'un rebord (il tomberait a l'eau) ;
# les terres achetees se posent au niveau de l'ile, donc elles restent accessibles
mv.set_editor_property("can_walk_off_ledges", False)
mv.set_editor_property("can_walk_off_ledges_when_crouching", False)
BEL.compile_blueprint(char_bp)
p("char status", char_bp.get_editor_property("status"))
cdo = unreal.get_default_object(BEL.generated_class(char_bp))
m = cdo.get_editor_property("mesh")
p("char mesh", m.get_editor_property("skeletal_mesh_asset").get_name(), m.get_editor_property("anim_class"), m.get_editor_property("relative_scale3d"))
EAL.save_asset(CHAR_BP, only_if_is_dirty=False)

