"""Gameplay side of the progression: what is bought unlocks the next thing.

  PDA_Crop.SellBills        how many 5-coin bills one item of the crop sells for (set on every DA_*)
  BP_TopDownGameMode        UnlockedCrops: the crops the seed menus offer (Carrot at the start);
                            a purchase pad (BP_LandExpansion.UnlockCrops) adds to it
  BP_TopDownCharacter       starts with START_MONEY coins
  BP_CropPlot               the seed menu only lists unlocked crops (IsCropUnlocked); no upgrade
                            before the checkout is bought (ShopOpen), so the start money pays for the first loop
  BTT_PickWish              customers only pick shelves that are bought (collision on: a pad's
                            Drops have none until they land)
  BP_CustomerSpawner        no customer until a checkout is bought (ShopOpen)
  BTT_PayAtCheckout         a customer pays what they carry: items taken x SellBills bills

Every step can be run again: graphs are patched once, functions rebuilt.

Usage (editor closed on this project), before Tools/LandExpansion/create_assets.py (land_bp reads
the game mode's UnlockedCrops):
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/Progression/create_assets.py"
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LandExpansion"))
import unreal  # noqa: E402
from bpkit import (B, GE, EAL, KML, KAL, KSL, GS, ACT, T_INT, T_BOOL, out, array_of, pin_in, pin_out,  # noqa: E402
                   ex, then, link, chain, call_on, get_on, cast, new_fn, ret, compile_check, add_var, cdo,
                   saved, save_all, G)

CROP = "/Game/FarmCrops/Blueprints/PDA_Crop"
CROP_C = CROP + ".PDA_Crop_C"
DATA = "/Game/FarmCrops/Data/"
GAMEMODE = "/Game/TopDown/Blueprints/BP_TopDownGameMode"
GAMEMODE_C = GAMEMODE + ".BP_TopDownGameMode_C"
PLAYER = "/Game/TopDown/Blueprints/BP_TopDownCharacter"
PLOT = "/Game/FarmCrops/Blueprints/BP_CropPlot"
PLOT_C = PLOT + ".BP_CropPlot_C"
PICK = "/Game/Characters/Customer/Tasks/BTT_PickWish"
SPAWNER = "/Game/Characters/Customer/BP_CustomerSpawner"
SPAWNER_C = SPAWNER + ".BP_CustomerSpawner_C"
PAY = "/Game/Characters/Customer/Tasks/BTT_PayAtCheckout"
PAY_C = PAY + ".BTT_PayAtCheckout_C"
CUSTOMER_C = "/Game/Characters/Customer/BP_Customer.BP_Customer_C"
CHECKOUT_C = "/Game/Storage/Blueprints/BP_Checkout.BP_Checkout_C"
AIH = "/Script/AIModule.AIBlueprintHelperLibrary"
BBC = "/Script/AIModule.BlackboardComponent"
IN_PLACE = f"{ACT}:GetActorEnableCollision"   # false on what a BP_LandExpansion has not sold yet

START_MONEY = 50           # first plot 10 + carrot shelf 15 + checkout 20, and a little change
START_CROPS = ["DA_Carrot"]
# bills of 5 coins per item. Crops that fill few slots of their first plot level sell for more.
SELL_BILLS = {
    "Carrot": 1, "Radish": 1, "Garlic": 1, "Lettuce": 2, "Beetroot": 2,
    "Corn": 3, "Wheat": 2, "Potato": 2, "Tomato": 2, "Grape": 2,
    "Pumpkin": 6, "Strawberry": 4, "Pepper": 3, "Eggplant": 3, "Pineapple": 8,
}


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
    g = G(GE.get_graph_editor(B.find_graph(bp, graph) if graph != "EventGraph" else B.find_event_graph(bp)))
    g.x = 4000
    return g


# ------------------------------------------------------------------ data
def crop_prices():
    bp = unreal.load_asset(CROP)
    add_var(bp, "SellBills", T_INT, editable=True, category="Crop")
    compile_check(bp)
    cdo(bp).set_editor_property("SellBills", 2)
    for name, bills in SELL_BILLS.items():
        path = DATA + "DA_" + name
        da = unreal.load_asset(path)
        da.set_editor_property("SellBills", bills)
        saved.add(path)
    out("crop prices set")


def game_mode():
    bp = unreal.load_asset(GAMEMODE)
    add_var(bp, "UnlockedCrops", array_of(B.get_object_reference_type(unreal.load_class(None, CROP_C))),
            editable=True, category="Progression")
    compile_check(bp)
    cdo(bp).set_editor_property("UnlockedCrops", [unreal.load_asset(DATA + n) for n in START_CROPS])
    player = unreal.load_asset(PLAYER)
    cdo(player).set_editor_property("Money", START_MONEY)
    saved.add(PLAYER)
    out(f"unlocked at start {START_CROPS}, start money {START_MONEY}")


# ------------------------------------------------------------------ seed menu
def crop_plot():
    bp = unreal.load_asset(PLOT)
    crop_t = B.get_object_reference_type(unreal.load_class(None, CROP_C))
    if B.find_graph(bp, "IsCropUnlocked") is None:
        new_fn(bp, "IsCropUnlocked", [("InCrop", crop_t)], [("Result", T_BOOL)])
        GE.get_graph_editor(B.find_graph(bp, "IsCropUnlocked")).set_is_pure_function(True)
        B.compile_blueprint(bp)
    # unlocked when the game mode lists it (a level with another game mode offers every crop)
    g, ex0, entry = new_fn(bp, "IsCropUnlocked")
    c, gm = cast(g, unreal.load_class(None, GAMEMODE_C), pin_out(g.call(f"{GS}:GetGameMode", y=300)))
    chain(ex0, c)
    has = g.call(f"{KAL}:Array_Contains", y=300, TargetArray=get_on(g, "UnlockedCrops", GAMEMODE_C, gm, y=450),
                 ItemToFind=pin_out(entry, "InCrop"))
    link(then(c), ex(ret(g, Result=pin_out(has))))
    link(then(c, "CastFailed"), ex(ret(g, y=600, Result=True)))

    # ShowChoices: for each crop of SeedCatalog, Branch(CanPlant AND room left) -> add to Choices.
    # The condition gets "AND IsCropUnlocked".
    eg = editor_of(bp)
    spot = None
    for cp in nodes(eg.ge, "CanPlant"):
        src = linked(pin_in(cp, "InCrop"))
        if not src or node_title(src[0].get_owning_node()) != "For Each Loop":
            continue
        loop = src[0].get_owning_node()
        arr = linked(pin_in(loop, "Array"))
        if arr and node_title(arr[0].get_owning_node()) == "Get SeedCatalog":
            spot = (cp, src[0])
    if spot is None:
        raise RuntimeError("seed menu loop (CanPlant over SeedCatalog) not found")
    cp, element = spot
    and1 = linked(pin_out(cp, "Result"))[0].get_owning_node()
    feeder = and1
    while True:
        nxt = linked(pin_out(feeder))[0].get_owning_node()
        if node_title(nxt) == "Branch":
            break
        feeder = nxt
    cond = pin_in(nxt, "Condition")
    if feeder != and1:
        out("seed menu already filters unlocked crops")
    else:
        unlocked = pin_out(eg.call(f"{PLOT_C}:IsCropUnlocked", y=600, InCrop=element), "Result")
        and2 = eg.call(f"{KML}:BooleanAND", y=600, B=unlocked)
        unlink(pin_out(and1), cond)
        link(pin_out(and1), pin_in(and2, "A"))
        link(pin_out(and2), cond)
        out("seed menu filters unlocked crops")
    compile_check(bp)


# ------------------------------------------------------------------ customers
def pick_wish():
    """GetAllActorsWithInterface(ItemSource) -> [keep the bought ones in Open] -> pick among Open."""
    bp = unreal.load_asset(PICK)
    add_var(bp, "Open", array_of(B.get_object_reference_type(unreal.Actor.static_class())), category="Wish")
    B.compile_blueprint(bp)
    g = editor_of(bp)
    found = nodes(g.ge, "GetAllActorsWithInterface")[0]
    nxt = linked(then(found))
    if nxt and node_title(nxt[0].get_owning_node()) != "Branch":
        out("PickWish already skips shelves not bought")
        return compile_check(bp)
    branch = nxt[0].get_owning_node()
    unlink(then(found), ex(branch))
    all_ = pin_out(found, "OutActors")
    clr = g.call(f"{KAL}:Array_Clear", y=-400, TargetArray=g.v("Open", -250))
    lp = g.macro("ForEachLoop", y=-400, Array=all_)
    el = pin_out(lp, "Array Element")
    free = g.branch(pin_out(call_on(g, IN_PLACE, el, y=-250)), y=-400)
    add = g.call(f"{KAL}:Array_Add", y=-400, TargetArray=g.v("Open", -250), NewItem=el)
    chain(found, clr, lp)
    link(then(lp, "LoopBody"), ex(free))
    link(then(free, "then"), ex(add))
    link(then(lp, "Completed"), ex(branch))
    # the count and the random pick read Open instead of every source
    moved = 0
    for title in ("Length", "Get"):
        for n in nodes(g.ge, title):
            p = pin_in(n, "TargetArray")
            if any(q == all_ for q in linked(p)) or any(q.get_owning_node() == found for q in linked(p)):
                unlink(all_, p)
                link(g.v("Open", 600), p)
                moved += 1
    if moved != 2:
        raise RuntimeError(f"PickWish: expected Length and Get on the sources, rewired {moved}")
    out("PickWish skips shelves not bought")
    compile_check(bp)


def shop_open_fn(bp):
    """Pure ShopOpen -> Open: true once a checkout is bought (in place, collision on)."""
    if B.find_graph(bp, "ShopOpen") is None:
        new_fn(bp, "ShopOpen", [], [("Open", T_BOOL)])
        GE.get_graph_editor(B.find_graph(bp, "ShopOpen")).set_is_pure_function(True)
        B.compile_blueprint(bp)
    g, ex0, _ = new_fn(bp, "ShopOpen")
    all_ = g.call(f"{GS}:GetAllActorsOfClass", ActorClass=CHECKOUT_C)
    chain(ex0, all_)
    lp = g.macro("ForEachLoop", Array=pin_out(all_, "OutActors"))
    chain(all_, lp)
    el = pin_out(lp, "Array Element")
    b = g.branch(pin_out(call_on(g, IN_PLACE, el, y=450)))
    link(then(lp, "LoopBody"), ex(b))
    link(then(b, "then"), ex(ret(g, Open=True)))
    link(then(lp, "Completed"), ex(ret(g, y=600, Open=False)))
    B.compile_blueprint(bp)


def spawner():
    """No customer while no checkout is bought."""
    bp = unreal.load_asset(SPAWNER)
    shop_open_fn(bp)
    eg = editor_of(bp)
    spawn = [n for n in eg.ge.list_all_nodes() if node_title(n).startswith("SpawnActor")][0]
    src = linked(ex(spawn))[0]
    if node_title(src.get_owning_node()) == "Branch" and \
            any(node_title(p.get_owning_node()) == "ShopOpen"
                for p in linked(pin_in(src.get_owning_node(), "Condition"))):
        out("spawner already waits for the checkout")
    else:
        gate = eg.branch(pin_out(eg.call(f"{SPAWNER_C}:ShopOpen", y=300), "Open"))
        unlink(src, ex(spawn))
        link(src, ex(gate))
        link(then(gate, "then"), ex(spawn))
        out("spawner waits for the checkout")
    compile_check(bp)


def plot_upgrades():
    """No plot upgrade before the checkout: the start money must pay for the first loop
    (plot, shelf, checkout), or the player can never earn more."""
    bp = unreal.load_asset(PLOT)
    shop_open_fn(bp)
    ug = editor_of(bp, "UpgradeAvailable")
    first = [n for n in nodes(ug.ge, "Branch")
             if any(node_title(p.get_owning_node()) == "UpgradeAvailable" for p in linked(ex(n)))][0]
    cond = pin_in(first, "Condition")
    src = linked(cond)[0]
    if node_title(src.get_owning_node()).startswith("AND"):
        out("plot upgrades already wait for the checkout")
    else:
        both = ug.call(f"{KML}:BooleanAND", y=300, B=pin_out(ug.call(f"{PLOT_C}:ShopOpen", y=450), "Open"))
        unlink(src, cond)
        link(src, pin_in(both, "A"))
        link(pin_out(both), cond)
        out("plot upgrades wait for the checkout")
    compile_check(bp)


def pay():
    """Bills = items taken x the crop's SellBills, computed right before ReceiveCash."""
    bp = unreal.load_asset(PAY)
    add_var(bp, "CropKey", B.get_basic_type_by_name("name"), editable=True, category="Pay")
    B.compile_blueprint(bp)
    cdo(bp).set_editor_property("CropKey", "WantedCrop")
    ai_t = B.get_object_reference_type(unreal.AIController.static_class())
    pawn_t = B.get_object_reference_type(unreal.Pawn.static_class())
    if B.find_graph(bp, "ComputeBills") is None:
        new_fn(bp, "ComputeBills", [("Controller", ai_t), ("Shopper", pawn_t)], [])
        B.compile_blueprint(bp)
    g, ex0, entry = new_fn(bp, "ComputeBills")
    bb = pin_out(g.call(f"{AIH}:GetBlackboard", y=450, Target=pin_out(entry, "Controller")))
    crop_obj = pin_out(call_on(g, f"{BBC}:GetValueAsObject", bb, y=450, KeyName=g.v("CropKey", 600)))
    c1, crop = cast(g, unreal.load_class(None, CROP_C), crop_obj)
    c2, who = cast(g, unreal.load_class(None, CUSTOMER_C), pin_out(entry, "Shopper"))
    chain(ex0, c1)
    link(then(c1), ex(c2))
    bills = g.f("Max", A=1, B=g.f("Multiply_IntInt", A=get_on(g, "Taken", CUSTOMER_C, who, y=450),
                                  B=get_on(g, "SellBills", CROP_C, crop, y=600)))
    link(then(c2), ex(g.setv("Bills", Bills=bills)))

    eg = editor_of(bp)
    rc = nodes(eg.ge, "ReceiveCash")[0]
    src = linked(ex(rc))[0]
    if node_title(src.get_owning_node()) == "ComputeBills":
        out("PayAtCheckout already computes the bills")
    else:
        tick = [n for n in eg.ge.list_all_nodes() if node_title(n).replace(" ", "") == "EventReceiveTickAI"][0]
        cb = eg.call(f"{PAY_C}:ComputeBills", y=300, Controller=pin_out(tick, "OwnerController"),
                     Shopper=pin_out(tick, "ControlledPawn"))
        unlink(src, ex(rc))
        link(src, ex(cb))
        chain(cb, rc)
        out("PayAtCheckout bills = taken x SellBills")
    compile_check(bp)


STEPS = [crop_prices, game_mode, crop_plot, plot_upgrades, pick_wish, spawner, pay]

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
