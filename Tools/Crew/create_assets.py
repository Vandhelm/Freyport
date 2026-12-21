"""The crew: workers the player hires like an upgrade (a purchase pad, or the Upgrade menu).

  BP_Worker              a character with the player's body (same mesh, animations, outline) in
                         another colour, driven by an AI controller. It waits, without moving,
                         until its pad has dropped it in (collision on), then thinks 4 times a
                         second according to its CrewRole:
                           0 cashier  walks to the checkout's cashier spot and serves from there
                           1 carrier  harvests the ripe plants of the plots and brings them to the
                                      shelf of their crop (one crop per load, as much as the
                                      player's stack holds); a full shelf: waits at home 3 s
                         Stopped short of its goal for STUCK_AFTER s (a customer, the player in
                         the way): steps aside for DODGE_FOR s, a carrier also drops its plot.
                         Fallen off the island: back home.
  BP_Worker_Cashier      CrewRole 0, blue outfit (MI_Crew_Cashier)
  BP_Worker_Carrier      CrewRole 1, orange outfit (MI_Crew_Carrier)

Patched gameplay:
  BP_Checkout            IsAttended: the player OR a cashier at the cashier spot (CashierPresent)
  BP_StorageShelf        a worker that walks into range fills the shelf like the player; the
                         carry pose is reset on whoever brought the items
  BP_CropPlot            MatureFor(Crop) and HarvestFor(Carrier): a plot harvested by someone
                         else than the player (one plant per call)
  BP_LandExpansion       BuyFromMenu: pays what is left of the cost at once and buys the pad
                         (the Upgrade menu hires that way)

Every step can be run again: functions are rebuilt, graphs are patched once.

Usage (editor closed on this project), then Tools/LevelGen/progression.py (places the hire pads):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/Crew/create_assets.py"
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LandExpansion"))
import unreal  # noqa: E402
from bpkit import (B, GE, EAL, KML, KAL, KSL, GS, ACT, T_INT, T_BOOL, T_REAL, T_VEC, out, array_of,  # noqa: E402
                   pin_in, pin_out, ex, then, link, chain, call_on, get_on, cast, new_fn, ret, compile_check,
                   add_var, cdo, saved, save_all, ensure_dir, G, make_bp)

DIR = "/Game/Characters/Crew"
WORKER = DIR + "/BP_Worker"
WORKER_C = WORKER + ".BP_Worker_C"
BASE_C = "/Game/Characters/Common/BP_CharacterBase.BP_CharacterBase_C"
PLAYER = "/Game/TopDown/Blueprints/BP_TopDownCharacter"
PLAYER_MAT = "/Game/KayKit/Materials/M_KayKit_Mannequin_Plain"
CHECKOUT = "/Game/Storage/Blueprints/BP_Checkout"
CHECKOUT_C = CHECKOUT + ".BP_Checkout_C"
SHELF = "/Game/Storage/Blueprints/BP_StorageShelf"
SHELF_C = SHELF + ".BP_StorageShelf_C"
SERVICE_C = "/Game/Storage/Blueprints/BP_ServicePoint.BP_ServicePoint_C"
PLOT = "/Game/FarmCrops/Blueprints/BP_CropPlot"
PLOT_C = PLOT + ".BP_CropPlot_C"
STACK_C = "/Game/FarmCrops/Blueprints/BP_CarryStack.BP_CarryStack_C"
ITEM_C = "/Game/FarmCrops/Blueprints/BP_CarriedItem.BP_CarriedItem_C"
CROP_C = "/Game/FarmCrops/Blueprints/PDA_Crop.PDA_Crop_C"
LAND = "/Game/LandExpansion/BP_LandExpansion"
LAND_C = LAND + ".BP_LandExpansion_C"
CMC = "/Script/Engine.CharacterMovementComponent"
AIH = "/Script/AIModule.AIBlueprintHelperLibrary"
NAV = "/Script/NavigationSystem.NavigationSystemV1"
IN_PLACE = f"{ACT}:GetActorEnableCollision"   # false on what a BP_LandExpansion has not sold yet

# role: (blueprint, outfit colour in sRGB). The player is white.
ROLES = {
    0: ("BP_Worker_Cashier", "MI_Crew_Cashier", "#2F7BEA"),
    1: ("BP_Worker_Carrier", "MI_Crew_Carrier", "#F08A1C"),
}
WALK_SPEED = 380.0        # the player runs at 550, customers stroll at 230
THINK_EVERY = 0.25
SPOT_TOLERANCE = 35.0     # cashier: close enough to the cashier spot (the checkout's AttendRadius is 140)
REACH = 20.0              # carrier harvests when its capsule enters the plot's range (like the player)
WAIT_FULL_SHELF = 3.0
STUCK_AFTER = 1.5         # still that long, far from the goal: step aside
STUCK_FAR = 100.0         # "far": the goal is further than this
DODGE_RADIUS = 300.0
DODGE_FOR = 1.0
FALLEN = 300.0            # this far below home: off the island, teleported home
STENCIL_PLAYER = 3        # Tools/ArtDirection/outlines.py: thick plain navy outline


def node_title(n):
    return B.get_node_title(n).replace("\n", " ")


def nodes(graph_editor, title):
    return [n for n in graph_editor.list_all_nodes() if node_title(n) == title]


def linked(pin):
    return list(pin.list_connected_pins())


def unlink(a, b):
    if not a.break_single_pin_link(b):
        raise RuntimeError(f"cannot unlink {a.get_pin_name()} -> {b.get_pin_name()}")


def editor_of(bp, graph="EventGraph"):
    g = G(GE.get_graph_editor(B.find_event_graph(bp) if graph == "EventGraph" else B.find_graph(bp, graph)))
    g.x = 6000
    return g


def obj_t(cls_path):
    return B.get_object_reference_type(unreal.load_class(None, cls_path))


def stub(bp, name, ins=(), outs=(), pure=False):
    """Creates the function once with its signature, so other graphs can call it before it is built."""
    if B.find_graph(bp, name) is None:
        new_fn(bp, name, ins, outs)
        if pure:
            GE.get_graph_editor(B.find_graph(bp, name)).set_is_pure_function(True)


def srgb(hex_):
    h = hex_.lstrip("#")

    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return unreal.LinearColor(*(lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)), 1.0)


def me(name):
    return f"{WORKER_C}:{name}"


def self_loc(g, y=300):
    return pin_out(g.call(f"{ACT}:K2_GetActorLocation", y=y))


def dist2d(g, a, b, y=300):
    return pin_out(g.call(f"{KML}:Distance2D", y=y, V1=a, V2=b))


# ------------------------------------------------------------------ outfits
def outfits():
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    parent = unreal.load_asset(PLAYER_MAT)
    for _, mi_name, colour in ROLES.values():
        path = f"{DIR}/{mi_name}"
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else \
            tools.create_asset(mi_name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", parent)
        unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "Color", srgb(colour))
        unreal.MaterialEditingLibrary.update_material_instance(mi)
        saved.add(path)
    out("outfits " + ", ".join(m for _, m, _ in ROLES.values()))


# ------------------------------------------------------------------ worker blueprint
def worker_bp():
    ensure_dir(DIR)
    bp = make_bp(WORKER, unreal.load_class(None, BASE_C))
    add_var(bp, "CrewRole", T_INT, editable=True, category="Crew")
    add_var(bp, "Home", T_VEC, category="Crew")
    add_var(bp, "Active", T_BOOL, category="Crew")
    add_var(bp, "LastGoal", T_VEC, category="Crew")
    add_var(bp, "WaitUntil", T_REAL, category="Crew")
    add_var(bp, "BestDist", T_REAL, category="Crew")
    add_var(bp, "Best", obj_t(PLOT_C), category="Crew")
    add_var(bp, "Plot", obj_t(PLOT_C), category="Crew")
    add_var(bp, "Carried", obj_t(CROP_C), category="Crew")
    add_var(bp, "StillFor", T_REAL, category="Crew")
    add_var(bp, "DodgeUntil", T_REAL, category="Crew")
    crop_t = obj_t(CROP_C)
    stub(bp, "Think")
    stub(bp, "MoveNear", [("Goal", T_VEC)])
    stub(bp, "CashierThink")
    stub(bp, "CarrierThink")
    stub(bp, "Deliver")
    stub(bp, "ShelfFor", [("InCrop", crop_t)], [("Shelf", obj_t(SHELF_C))])
    stub(bp, "FindPlot", [("InCrop", crop_t)], [("Found", obj_t(PLOT_C))])
    B.compile_blueprint(bp)

    # body: the player's, at the same place in the capsule
    pd = cdo(unreal.load_asset(PLAYER))
    d = cdo(bp)
    pm, m = pd.get_editor_property("mesh"), d.get_editor_property("mesh")
    for prop in ("skeletal_mesh_asset", "anim_class", "relative_location", "relative_rotation", "relative_scale3d"):
        m.set_editor_property(prop, pm.get_editor_property(prop))
    m.set_editor_property("render_custom_depth", True)
    m.set_editor_property("custom_depth_stencil_value", STENCIL_PLAYER)
    mv = d.get_editor_property("character_movement")
    pmv = pd.get_editor_property("character_movement")
    mv.set_editor_property("max_walk_speed", WALK_SPEED)
    mv.set_editor_property("orient_rotation_to_movement", True)
    mv.set_editor_property("rotation_rate", unreal.Rotator(0.0, 0.0, 720.0))
    mv.set_editor_property("walkable_floor_angle", pmv.get_editor_property("walkable_floor_angle"))
    # the seams between the island's hex tiles read as ledges: forbidding them stops the worker
    # dead on some of them. The navmesh keeps it on the island; Think brings it back if it falls.
    mv.set_editor_property("can_walk_off_ledges", True)
    d.set_editor_property("use_controller_rotation_yaw", False)
    d.set_editor_property("ai_controller_class", unreal.AIController.static_class())
    d.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
    return bp


def begin_play(bp):
    """BeginPlay: remember home, stand still (no collision until the pad drops us in: we would fall
    through the island), think 4 times a second."""
    g = editor_of(bp)
    bp_ev = None
    for n in g.ge.list_all_nodes():
        if node_title(n).replace(" ", "") == "EventBeginPlay":
            bp_ev = n
    if bp_ev is None:
        from bpkit import event
        bp_ev = event(g, "BeginPlay")
    if nodes(g.ge, "Set Timer by Function Name"):
        out("worker BeginPlay already wired")
        return
    nxt = linked(then(bp_ev))               # a child Blueprint calls its parent's BeginPlay first
    if nxt:
        bp_ev = nxt[0].get_owning_node()
    home = g.setv("Home", Home=self_loc(g))
    stop = call_on(g, f"{CMC}:DisableMovement", g.v("CharacterMovement"))
    timer = g.call(f"{KSL}:K2_SetTimer", FunctionName="Think", Time=THINK_EVERY, bLooping=True)
    chain(bp_ev, home, stop, timer)


def move_near(bp):
    """Walks to the navmesh point nearest Goal; asks again only for a new goal or when stopped.
    Stopped far from it for STUCK_AFTER s: walks to a random point nearby for DODGE_FOR s (and a
    carrier forgets its plot), then tries again from there."""
    g, ex0, entry = new_fn(bp, "MoveNear")
    goal = pin_out(entry, "Goal")
    dodging = g.branch(g.f("Less_DoubleDouble", A=g.now(), B=g.v("DodgeUntil")))
    chain(ex0, dodging)
    link(then(dodging, "then"), ex(ret(g, y=-300)))
    proj = g.call(f"{NAV}:K2_ProjectPointToNavigation", y=300, Point=goal,
                  QueryExtent=g.vec(250, 250, 400, y=450))
    target = pin_out(g.call(f"{KML}:SelectVector", y=300, A=pin_out(proj, "ProjectedLocation"), B=goal,
                            bPickA=pin_out(proj)))
    moved = g.f("Greater_DoubleDouble", A=pin_out(g.call(f"{KML}:Vector_Distance", y=450, v1=g.v("LastGoal", 600),
                                                         v2=target)), B=30.0)
    still = g.f("Less_DoubleDouble", A=pin_out(g.call(f"{KML}:VSize", y=600, A=pin_out(
        g.call(f"{ACT}:GetVelocity", y=600)))), B=5.0)
    far = g.f("Greater_DoubleDouble", y=750, A=dist2d(g, self_loc(g, 750), target, y=750), B=STUCK_FAR)
    stuck = g.branch(g.f("BooleanAND", A=still, B=far))
    if B.find_execute_pin(proj) and B.find_execute_pin(proj).is_valid():
        link(then(dodging, "else"), ex(proj))
        chain(proj, stuck)
    else:
        link(then(dodging, "else"), ex(stuck))
    more = g.setv("StillFor", StillFor=g.f("Add_DoubleDouble", A=g.v("StillFor"), B=THINK_EVERY))
    reset = g.setv("StillFor", y=200, StillFor=0.0)
    link(then(stuck, "then"), ex(more))
    link(then(stuck, "else"), ex(reset))
    long_ = g.branch(g.f("GreaterEqual_DoubleDouble", A=g.v("StillFor"), B=STUCK_AFTER))
    link(then(more), ex(long_))
    # stuck: step aside to a random reachable point, forget the plot
    rnd = g.call(f"{NAV}:K2_GetRandomReachablePointInRadius", y=300, Origin=self_loc(g, 450), Radius=DODGE_RADIUS)
    spot = pin_out(rnd, "RandomLocation")
    ctrl = pin_out(g.call("/Script/Engine.Pawn:GetController", y=450))
    side = g.call(f"{AIH}:SimpleMoveToLocation", Controller=ctrl, Goal=spot)
    link(then(long_, "then"), ex(side))                 # the random point query is pure
    chain(side,
          g.setv("LastGoal", LastGoal=spot),
          g.setv("StillFor", StillFor=0.0),
          g.setv("DodgeUntil", DodgeUntil=g.f("Add_DoubleDouble", A=g.now(), B=DODGE_FOR)),
          g.setv("Plot"),
          ret(g, y=-300))
    # not stuck (yet): new goal, or stopped (just arrived somewhere, or pushed): ask again
    b = g.branch(g.f("BooleanOR", A=moved, B=still), y=200)
    link(then(long_, "else"), ex(b))
    link(then(reset), ex(b))
    mv = g.call(f"{AIH}:SimpleMoveToLocation", Controller=pin_out(g.call("/Script/Engine.Pawn:GetController", y=450)),
                Goal=target)
    keep = g.setv("LastGoal", LastGoal=target)
    link(then(b, "then"), ex(mv))
    chain(mv, keep)


def think(bp):
    g, ex0, _ = new_fn(bp, "Think")
    hired = g.branch(pin_out(g.call(IN_PLACE, y=300)))
    # fallen off the island (pushed into the water...): back home before the kill Z destroys it
    here_z = pin_out(g.call(f"{KML}:BreakVector", y=450, InVec=self_loc(g, 600)), "Z")
    home_z = pin_out(g.call(f"{KML}:BreakVector", y=600, InVec=g.v("Home", 750)), "Z")
    fell = g.branch(g.f("BooleanAND", y=300, A=g.v("Active", 450),
                        B=g.f("Less_DoubleDouble", y=450, A=here_z,
                              B=g.f("Subtract_DoubleDouble", y=600, A=home_z, B=FALLEN))))
    back = g.call(f"{ACT}:K2_SetActorLocation", y=-300, NewLocation=g.v("Home", -150), bSweep=False, bTeleport=True)
    halt = call_on(g, "/Script/Engine.MovementComponent:StopMovementImmediately",
                   g.v("CharacterMovement", -150), y=-300)
    link(then(hired, "then"), ex(fell))
    link(then(fell, "then"), ex(back))
    chain(back, halt, g.setv("Plot", y=-300), g.setv("StillFor", y=-300, StillFor=0.0))
    awake = g.branch(g.v("Active"))
    walk = call_on(g, f"{CMC}:SetMovementMode", g.v("CharacterMovement", 450), y=200, NewMovementMode="MOVE_Walking")
    on = g.setv("Active", y=200, Active=True)
    role = g.branch(g.f("EqualEqual_IntInt", A=g.v("CrewRole"), B=0))
    chain(ex0, hired)
    link(then(fell, "else"), ex(awake))
    link(then(awake, "else"), ex(walk))
    chain(walk, on, role)
    link(then(awake, "then"), ex(role))
    link(then(role, "then"), ex(g.call(me("CashierThink"))))
    link(then(role, "else"), ex(g.call(me("CarrierThink"), y=200)))


def cashier_think(bp):
    """First checkout in place: walk to its cashier spot, then face the queue."""
    g, ex0, _ = new_fn(bp, "CashierThink")
    all_ = g.call(f"{GS}:GetAllActorsOfClass", ActorClass=CHECKOUT_C)
    lp = g.macro("ForEachLoop", Array=pin_out(all_, "OutActors"))
    chain(ex0, all_, lp)
    co = pin_out(lp, "Array Element")
    placed = g.branch(pin_out(call_on(g, IN_PLACE, co, y=300)))
    link(then(lp, "LoopBody"), ex(placed))
    xf = pin_out(call_on(g, f"{ACT}:GetTransform", co, y=450))
    spot = pin_out(g.call(f"{KML}:TransformLocation", y=450, T=xf,
                          Location=get_on(g, "CashierOffset", CHECKOUT_C, co, y=600)))
    queue = pin_out(g.call(f"{KML}:TransformLocation", y=600, T=xf,
                           Location=get_on(g, "ServiceOffset", SERVICE_C, co, y=750)))
    far = g.branch(g.f("Greater_DoubleDouble", A=dist2d(g, self_loc(g), spot), B=SPOT_TOLERANCE))
    link(then(placed, "then"), ex(far))
    go = g.call(me("MoveNear"), Goal=spot)
    link(then(far, "then"), ex(go))
    link(then(go), ex(ret(g)))
    look = g.call(f"{KML}:FindLookAtRotation", y=450, Start=self_loc(g, 600), Target=queue)
    yaw = pin_out(g.call(f"{KML}:BreakRotator", y=450, InRot=pin_out(look)), "Yaw")
    face = g.call(f"{ACT}:K2_SetActorRotation", y=200,
                  NewRotation=pin_out(g.call(f"{KML}:MakeRotator", y=450, Yaw=yaw)))
    link(then(far, "else"), ex(face))
    link(then(face), ex(ret(g, y=200)))


def shelf_for(bp):
    """The bought shelf of a crop (none for no crop)."""
    g, ex0, entry = new_fn(bp, "ShelfFor")
    all_ = g.call(f"{GS}:GetAllActorsOfClass", ActorClass=SHELF_C)
    lp = g.macro("ForEachLoop", Array=pin_out(all_, "OutActors"))
    chain(ex0, all_, lp)
    sh = pin_out(lp, "Array Element")
    same = pin_out(g.call(f"{KML}:EqualEqual_ObjectObject", y=300, A=get_on(g, "Crop", SHELF_C, sh, y=450),
                          B=pin_out(entry, "InCrop")))
    b = g.branch(g.f("BooleanAND", A=same, B=pin_out(call_on(g, IN_PLACE, sh, y=600))))
    link(then(lp, "LoopBody"), ex(b))
    link(then(b, "then"), ex(ret(g, Shelf=sh)))
    link(then(lp, "Completed"), ex(ret(g, y=600)))


def find_plot(bp):
    """Nearest plot with a ripe plant of InCrop (any crop when none) whose shelf is bought."""
    g, ex0, entry = new_fn(bp, "FindPlot")
    s1 = g.setv("BestDist", BestDist=1.0e9)
    s2 = g.setv("Best")
    all_ = g.call(f"{GS}:GetAllActorsOfClass", ActorClass=PLOT_C)
    lp = g.macro("ForEachLoop", Array=pin_out(all_, "OutActors"))
    chain(ex0, s1, s2, all_, lp)
    pl = pin_out(lp, "Array Element")
    ripe = call_on(g, f"{PLOT_C}:MatureFor", pl, y=0, InCrop=pin_out(entry, "InCrop"))
    link(then(lp, "LoopBody"), ex(ripe))
    b1 = g.branch(pin_out(ripe, "Result"))
    chain(ripe, b1)
    shelf = g.call(me("ShelfFor"), InCrop=get_on(g, "Crop", PLOT_C, pl, y=300))
    link(then(b1, "then"), ex(shelf))
    d = dist2d(g, self_loc(g, 450), pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", pl, y=600)), y=450)
    ok = g.f("BooleanAND", A=pin_out(g.call(f"{KSL}:IsValid", y=300, Object=pin_out(shelf, "Shelf"))),
             B=g.f("Less_DoubleDouble", y=450, A=d, B=g.v("BestDist", 600)))
    b2 = g.branch(ok)
    chain(shelf, b2)
    k1 = g.setv("BestDist", BestDist=d)
    k2 = g.setv("Best", Best=pl)
    link(then(b2, "then"), ex(k1))
    chain(k1, k2)
    link(then(lp, "Completed"), ex(ret(g, y=600, Found=g.v("Best", 750))))


def deliver(bp):
    """To the shelf of the carried crop. Still loaded at its service spot: the shelf is full, so go
    home and come back in a few seconds (walking into its range again fills it)."""
    g, ex0, _ = new_fn(bp, "Deliver")
    shelf = g.call(me("ShelfFor"), InCrop=g.v("Carried"))
    chain(ex0, shelf)
    sh = pin_out(shelf, "Shelf")
    has = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=300, Object=sh)))
    chain(shelf, has)
    home1 = g.call(me("MoveNear"), y=400, Goal=g.v("Home", 550))
    link(then(has, "else"), ex(home1))
    waiting = g.branch(g.f("Less_DoubleDouble", A=g.now(), B=g.v("WaitUntil")))
    link(then(has, "then"), ex(waiting))
    spot = call_on(g, f"{SERVICE_C}:GetServiceLocation", sh, y=0)
    link(then(waiting, "else"), ex(spot))
    # walk from the service spot towards the shelf: its range (the player's) is a little smaller
    # than the service offset. Arrived: in range, or stopped at the end of the path close to it.
    at = pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", sh, y=450))
    goal = pin_out(g.call(f"{KML}:VLerp", y=450, A=pin_out(spot, "Location"), B=at, Alpha=0.6))
    d = dist2d(g, self_loc(g), at)
    r = g.f("Add_DoubleDouble", A=pin_out(call_on(g, "/Script/Engine.SphereComponent:GetScaledSphereRadius",
                                                     get_on(g, "InteractRange", SHELF_C, sh, y=600), y=600)), B=REACH)
    in_range = g.f("LessEqual_DoubleDouble", A=d, B=r)
    stuck = g.f("BooleanAND", y=600,
                A=g.f("Less_DoubleDouble", y=600, A=dist2d(g, self_loc(g, 750), g.v("LastGoal", 750), y=750), B=60.0),
                B=g.f("Less_DoubleDouble", y=750, A=d, B=g.f("Add_DoubleDouble", y=750, A=r, B=200.0)))
    far = g.branch(g.f("Not_PreBool", A=g.f("BooleanOR", A=in_range, B=stuck)))
    chain(spot, far)
    link(then(far, "then"), ex(g.call(me("MoveNear"), Goal=goal)))
    wait = g.setv("WaitUntil", WaitUntil=g.f("Add_DoubleDouble", A=g.now(), B=WAIT_FULL_SHELF))
    link(then(far, "else"), ex(wait))
    chain(wait, g.call(me("MoveNear"), Goal=g.v("Home")))


def carrier_think(bp):
    g, ex0, _ = new_fn(bp, "CarrierThink")
    gs = g.call(f"{BASE_C}:GetCarryStack")
    chain(ex0, gs)
    stack = pin_out(gs, "Stack")
    items = get_on(g, "Items", STACK_C, stack)
    n = g.alen(items)
    loaded = g.branch(g.f("Greater_IntInt", A=n, B=0))
    chain(gs, loaded)
    # Carried: the crop of the load (none when empty)
    c_on = g.setv("Carried", Carried=get_on(g, "Crop", ITEM_C, g.aget(items, 0)))
    c_off = g.setv("Carried", y=300)
    link(then(loaded, "then"), ex(c_on))
    link(then(loaded, "else"), ex(c_off))
    # loaded and no room for one more: deliver
    room = g.f("LessEqual_DoubleDouble", A=g.f("Add_DoubleDouble", A=get_on(g, "Top", STACK_C, stack),
                                              B=get_on(g, "CarryThickness", CROP_C, g.v("Carried"))),
               B=get_on(g, "MaxHeight", STACK_C, stack))
    full = g.branch(room)
    chain(c_on, full)
    link(then(full, "else"), ex(g.call(me("Deliver"), y=-300)))

    # gather: keep the plot while it has ripe plants of the load, else find another
    gather = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=300, Object=g.v("Plot", 450))))
    link(then(full, "then"), ex(gather))
    link(then(c_off), ex(gather))
    still = call_on(g, f"{PLOT_C}:MatureFor", g.v("Plot", 450), InCrop=g.v("Carried", 600))
    link(then(gather, "then"), ex(still))
    keep = g.branch(pin_out(still, "Result"))
    chain(still, keep)
    find = g.call(me("FindPlot"), y=300, InCrop=g.v("Carried", 450))
    link(then(keep, "else"), ex(find))
    link(then(gather, "else"), ex(find))
    set_plot = g.setv("Plot", y=300, Plot=pin_out(find, "Found"))
    chain(find, set_plot)
    work = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=450, Object=g.v("Plot", 600))))
    link(then(keep, "then"), ex(work))
    chain(set_plot, work)
    # nothing ripe anywhere: deliver what we carry, or go home
    idle = g.branch(g.f("Greater_IntInt", y=600, A=n, B=0), y=600)
    link(then(work, "else"), ex(idle))
    link(then(idle, "then"), ex(g.call(me("Deliver"), y=600)))
    link(then(idle, "else"), ex(g.call(me("MoveNear"), y=750, Goal=g.v("Home", 900))))
    # at the plot: harvest one plant, else walk to it
    plot = g.v("Plot", 600)
    radius = pin_out(call_on(g, "/Script/Engine.SphereComponent:GetScaledSphereRadius",
                             get_on(g, "InteractRange", PLOT_C, plot, y=750), y=750))
    close = g.f("LessEqual_DoubleDouble",
                A=dist2d(g, self_loc(g, 600), pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", plot, y=600))),
                B=g.f("Add_DoubleDouble", y=750, A=radius, B=REACH))
    at = g.branch(close)
    link(then(work, "then"), ex(at))
    pick = call_on(g, f"{PLOT_C}:HarvestFor", plot, Carrier=g.self_ref())
    link(then(at, "then"), ex(pick))
    picked = g.branch(pin_out(pick, "Harvested"))
    chain(pick, picked)
    link(then(picked, "else"), ex(g.setv("Plot")))       # gone ripe-less: another next time
    link(then(at, "else"), ex(g.call(me("MoveNear"), y=300,
                                     Goal=pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", plot, y=450)))))


def worker():
    bp = worker_bp()
    begin_play(bp)
    move_near(bp)
    think(bp)
    cashier_think(bp)
    shelf_for(bp)
    find_plot(bp)
    deliver(bp)
    carrier_think(bp)
    compile_check(bp)
    for role, (name, mi_name, _) in ROLES.items():
        path = f"{DIR}/{name}"
        child = make_bp(path, B.generated_class(bp))
        B.compile_blueprint(child)
        d = cdo(child)
        d.set_editor_property("CrewRole", role)
        d.get_editor_property("mesh").set_editor_property("override_materials", [unreal.load_asset(f"{DIR}/{mi_name}")])
        compile_check(child)
    out("workers built")


# ------------------------------------------------------------------ plots
def plot_harvest():
    bp = unreal.load_asset(PLOT)
    crop_t = obj_t(CROP_C)
    stub(bp, "MatureFor", [("InCrop", crop_t)], [("Result", T_BOOL)])
    stub(bp, "HarvestFor", [("Carrier", B.get_object_reference_type(unreal.Actor.static_class()))],
         [("Harvested", T_BOOL)])
    B.compile_blueprint(bp)

    # MatureFor: bought, growing a crop (InCrop when one is given) and a plant of it is ripe
    g, ex0, entry = new_fn(bp, "MatureFor")
    fm = g.call(f"{PLOT_C}:FindMature")
    chain(ex0, fm)
    has = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=300, Object=g.v("Crop", 450))))
    chain(fm, has)
    link(then(has, "else"), ex(ret(g, y=600, Result=False)))
    want = pin_out(entry, "InCrop")
    any_crop = g.f("Not_PreBool", A=pin_out(g.call(f"{KSL}:IsValid", y=300, Object=want)))
    same = pin_out(g.call(f"{KML}:EqualEqual_ObjectObject", y=450, A=want, B=g.v("Crop", 600)))
    ripe = g.f("GreaterEqual_IntInt", A=g.v("HarvestIndex", 600), B=0)
    ok = g.f("BooleanAND", A=g.f("BooleanAND", A=ripe, B=pin_out(g.call(IN_PLACE, y=750))),
             B=g.f("BooleanOR", A=any_crop, B=same))
    link(then(has, "then"), ex(ret(g, Result=ok)))

    # HarvestFor: HarvestOne without the player's menu, into the Carrier's stack
    g, ex0, entry = new_fn(bp, "HarvestFor")
    fm = g.call(f"{PLOT_C}:FindMature")
    chain(ex0, fm)
    ripe = g.branch(g.f("BooleanAND", A=g.f("GreaterEqual_IntInt", A=g.v("HarvestIndex"), B=0),
                        B=pin_out(g.call(f"{KSL}:IsValid", y=450, Object=g.v("Crop", 600)))))
    chain(fm, ripe)
    no = ret(g, y=900, Harvested=False)
    link(then(ripe, "else"), ex(no))
    c, who = cast(g, unreal.load_class(None, BASE_C), pin_out(entry, "Carrier"))
    link(then(ripe, "then"), ex(c))
    link(then(c, "CastFailed"), ex(ret(g, y=900, Harvested=False)))
    gs = call_on(g, f"{BASE_C}:GetCarryStack", who)
    chain(c, gs)
    stack = pin_out(gs, "Stack")
    room = g.f("LessEqual_DoubleDouble", A=g.f("Add_DoubleDouble", A=get_on(g, "Top", STACK_C, stack),
                                              B=get_on(g, "CarryThickness", CROP_C, g.v("Crop", 600))),
               B=get_on(g, "MaxHeight", STACK_C, stack, y=600))
    fits = g.branch(room)
    chain(gs, fits)
    link(then(fits, "else"), ex(ret(g, y=900, Harvested=False)))
    pend = g.setv("PendingCrop", STACK_C, PendingCrop=g.v("Crop", 450))
    link(stack, pin_in(pend, "self"))
    push = call_on(g, f"{STACK_C}:PushItem", stack)
    pop = g.call(f"{GS}:PlaySound2D", Sound="/Game/Audio/SFX/S_HarvestPop.S_HarvestPop", VolumeMultiplier=0.8,
                 PitchMultiplier=pin_out(g.call(f"{KML}:RandomFloatInRange", y=300, Min=0.92, Max=1.15)))
    idx = g.v("HarvestIndex", 450)
    kill = call_on(g, "/Script/Engine.ActorComponent:K2_DestroyComponent", g.aget(g.v("Plants", 450), idx, y=450))
    r1 = g.call(f"{KAL}:Array_Remove", TargetArray=g.v("Plants", 450), IndexToRemove=idx)
    r2 = g.call(f"{KAL}:Array_Remove", TargetArray=g.v("Stages", 450), IndexToRemove=idx)
    empty = g.branch(g.f("EqualEqual_IntInt", A=g.alen(g.v("Plants", 600), y=600), B=0))
    chain(fits, pend, push, pop, kill, r1, r2, empty)
    clear = g.setv("Crop")
    yes = ret(g, Harvested=True)
    link(then(empty, "then"), ex(clear))
    link(then(clear), ex(yes))
    link(then(empty, "else"), ex(yes))
    compile_check(bp)
    out("plots harvest for workers")


# ------------------------------------------------------------------ checkout
def checkout():
    bp = unreal.load_asset(CHECKOUT)
    stub(bp, "CashierPresent", [], [("Present", T_BOOL)], pure=True)
    B.compile_blueprint(bp)
    g, ex0, _ = new_fn(bp, "CashierPresent")
    all_ = g.call(f"{GS}:GetAllActorsOfClass", ActorClass=WORKER_C)
    lp = g.macro("ForEachLoop", Array=pin_out(all_, "OutActors"))
    chain(ex0, all_, lp)
    w = pin_out(lp, "Array Element")
    spot = pin_out(g.call(f"{KML}:TransformLocation", y=450, T=pin_out(g.call(f"{ACT}:GetTransform", y=600)),
                          Location=g.v("CashierOffset", 750)))
    near = g.f("LessEqual_DoubleDouble", A=dist2d(g, pin_out(call_on(g, f"{ACT}:K2_GetActorLocation", w, y=450)),
                                                  spot), B=g.v("AttendRadius", 600))
    cashier = g.f("EqualEqual_IntInt", A=get_on(g, "CrewRole", WORKER_C, w, y=750), B=0)
    b = g.branch(g.f("BooleanAND", A=g.f("BooleanAND", A=near, B=cashier),
                     B=pin_out(call_on(g, IN_PLACE, w, y=900))))
    link(then(lp, "LoopBody"), ex(b))
    link(then(b, "then"), ex(ret(g, Present=True)))
    link(then(lp, "Completed"), ex(ret(g, y=600, Present=False)))

    # IsAttended: Attended = player near the spot OR CashierPresent
    ia = editor_of(bp, "IsAttended")
    target = None
    for r in nodes(ia.ge, "Return Node"):
        src = linked(pin_in(r, "Attended"))
        if src:
            target = (r, src[0])
    if target is None:
        raise RuntimeError("IsAttended: no return fed by the distance test")
    r, src = target
    if node_title(src.get_owning_node()).startswith("OR"):
        out("checkout already served by cashiers")
    else:
        orr = ia.call(f"{KML}:BooleanOR", y=300,
                      B=pin_out(ia.call(f"{CHECKOUT_C}:CashierPresent", y=450), "Present"))
        unlink(src, pin_in(r, "Attended"))
        link(src, pin_in(orr, "A"))
        link(pin_out(orr), pin_in(r, "Attended"))
        out("checkout served by cashiers")
    compile_check(bp)


# ------------------------------------------------------------------ shelves
def shelf():
    bp = unreal.load_asset(SHELF)
    g = editor_of(bp)
    ov = [n for n in g.ge.list_all_nodes() if node_title(n).replace(" ", "") == "EventActorBeginOverlap"][0]
    other = pin_out(ov, "OtherActor")
    gate = linked(then(ov))[0].get_owning_node()                 # Branch(OtherActor == player)
    cond = pin_in(gate, "Condition")
    src = linked(cond)[0]
    if node_title(src.get_owning_node()).startswith("OR"):
        out("shelf already filled by workers")
    else:
        is_worker = pin_out(g.call(f"{KML}:ClassIsChildOf", y=450,
                                   TestClass=pin_out(g.call(f"{GS}:GetObjectClass", y=600, Object=other)),
                                   ParentClass=WORKER_C))
        orr = g.call(f"{KML}:BooleanOR", y=300, B=is_worker)
        unlink(src, cond)
        link(src, pin_in(orr, "A"))
        link(pin_out(orr), cond)
        # the stack comes from whoever walked in, not from the player
        carrier_cast = [n for n in nodes(g.ge, "Cast To BPI_Carrier")
                        if any(node_title(p.get_owning_node()) == "Branch" for p in linked(ex(n)))][0]
        obj = pin_in(carrier_cast, "Object")
        for p in linked(obj):
            unlink(p, obj)
        link(other, obj)
        out("shelf filled by workers")
    # carry pose reset: on the stack's owner, not always on the player
    pc = nodes(g.ge, "GetPlayerCharacter")
    if not pc:
        out("shelf carry pose already reset on the stack's owner")
    else:
        pc = pc[0]
        mesh_get = linked(pin_out(pc))[0].get_owning_node()        # Get Mesh
        abp_cast = [n for n in nodes(g.ge, "Cast To ABP_Player")][0]
        src_exec = linked(ex(abp_cast))
        owner = call_on(g, f"{ACT}:GetOwner", g.v("Stack", 300), y=300)
        cc, as_char = cast(g, unreal.Character.static_class(), pin_out(owner))
        for p in src_exec:
            unlink(p, ex(abp_cast))
            link(p, ex(cc))
        link(then(cc), ex(abp_cast))
        failed_to = linked(then(abp_cast, "CastFailed"))[0]
        link(then(cc, "CastFailed"), failed_to)
        unlink(pin_out(pc), pin_in(mesh_get, "self"))
        link(as_char, pin_in(mesh_get, "self"))
        g.ge.remove_nodes([pc])
        out("shelf resets the carry pose of whoever brought the items")
    compile_check(bp)


# ------------------------------------------------------------------ pads
def land_buy_from_menu():
    bp = unreal.load_asset(LAND)
    stub(bp, "BuyFromMenu", [], [("Done", T_BOOL)])
    B.compile_blueprint(bp)
    g, ex0, _ = new_fn(bp, "BuyFromMenu")
    sold = g.branch(g.v("Bought", 300))
    chain(ex0, sold)
    link(then(sold, "then"), ex(ret(g, y=900, Done=False)))
    avail = g.branch(pin_out(g.call(f"{LAND_C}:IsAvailable", y=300), "Result"))   # pure
    link(then(sold, "else"), ex(avail))
    link(then(avail, "else"), ex(ret(g, y=900, Done=False)))
    c, who = cast(g, unreal.load_class(None, BASE_C), g.pawn())
    link(then(avail, "then"), ex(c))
    link(then(c, "CastFailed"), ex(ret(g, y=900, Done=False)))
    left = g.f("Subtract_IntInt", A=g.v("Cost", 450), B=g.v("Deposited", 600))
    rich = g.branch(g.f("GreaterEqual_IntInt", A=get_on(g, "Money", BASE_C, who, y=600), B=left))
    chain(c, rich)
    link(then(rich, "else"), ex(ret(g, y=900, Done=False)))
    pay = call_on(g, f"{BASE_C}:AddMoney", who, Amount=g.f("Subtract_IntInt", A=0, B=left))
    full = g.setv("Deposited", Deposited=g.v("Cost", 450))
    txt = g.call(f"{LAND_C}:RefreshText")
    buy = g.call(f"{LAND_C}:Buy")
    chain(rich, pay, full, txt, buy, ret(g, Done=True))
    compile_check(bp)
    out("pads can be bought from the menu")


STEPS = [outfits, plot_harvest, worker, checkout, shelf, land_buy_from_menu]

if __name__ == "__main__":
    ONLY = os.environ.get("ONLY", "")
    try:
        for step in STEPS:
            if ONLY and step.__name__ not in ONLY.split(","):
                continue
            out(f"--- {step.__name__}")
            step()
        save_all()
    except Exception:
        out(traceback.format_exc())
        out("NOT SAVED")
