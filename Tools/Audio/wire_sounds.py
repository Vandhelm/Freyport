"""Plays the music and the sound effects imported by import_sounds.py.

  BP_TopDownGameMode / BP_MainMenuGameMode   BeginPlay starts MS_MainTheme (looping, 2D)
  BP_CropPlot          seed planted, seed menu shown, plant harvested, upgrade coin, plot upgraded
  BP_StorageShelf      an item lands on the shelf, a customer takes one
  BP_TrashBin          an item falls in the bin
  BP_CustomerSpawner   a customer walks in
  BTT_TakeFromSource   a customer gives up with nothing
  BTT_PayAtCheckout    a customer pays
  BP_Checkout          the player picks up the cash pile
  WBP_MainMenu         hover and click sounds on the buttons

Each sound is a PlaySound2D node spliced into an exec wire of the existing graph. Running the
script again changes nothing: a splice is skipped when the sound is already there.

Usage (editor closed on this project), after import_sounds.py:
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/Audio/wire_sounds.py"
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LandExpansion"))
import unreal  # noqa: E402
from bpkit import (B, GE, KML, GS, out, pin_in, pin_out, ex, then, link, compile_check, saved,  # noqa: E402
                   save_all, G, event)

SFX = "/Game/Audio/SFX/"
MUSIC = "/Game/Audio/Music/MS_MainTheme"
MUSIC_VOLUME = 0.45
COIN = "/Game/LandExpansion/Sounds/S_LandCoin"


def title(n):
    return B.get_node_title(n).replace("\n", " ")


def linked(pin):
    return list(pin.list_connected_pins())


def graph(bp, name=None):
    g = G(GE.get_graph_editor(B.find_graph(bp, name) if name else B.find_event_graph(bp)))
    g.x = 6000
    return g


def find(g, name, pred=None):
    found = [n for n in g.ge.list_all_nodes() if title(n) == name and (pred is None or pred(n))]
    if len(found) != 1:
        raise RuntimeError(f"expected one '{name}' node, found {len(found)}")
    return found[0]


def has_exec_in(n):
    return any(str(p.get_pin_name()) == "execute" for p in B.list_all_pins(n))


def plays(n, sound):
    if title(n) != "Play Sound 2D" and "PlaySound2D" not in title(n).replace(" ", ""):
        return False
    return sound.rsplit("/", 1)[1] in str(pin_in(n, "Sound").get_pin_value())


def sound_node(g, sound, volume, pitch):
    """PlaySound2D; pitch is a number or a (min, max) range picked at random each time."""
    n = g.call(f"{GS}:PlaySound2D", y=-300, Sound=sound, VolumeMultiplier=volume)
    if isinstance(pitch, tuple):
        link(g.f("RandomFloatInRange", y=-150, Min=pitch[0], Max=pitch[1]), pin_in(n, "PitchMultiplier"))
    elif isinstance(pitch, unreal.BlueprintGraphPin):
        link(pitch, pin_in(n, "PitchMultiplier"))
    else:
        pin_in(n, "PitchMultiplier").set_pin_value(str(pitch))
    return n


def after(g, out_pin, sound, volume=1.0, pitch=1.0, what=""):
    """Splices a sound between an exec output and whatever it led to."""
    targets = linked(out_pin)
    if any(plays(t.get_owning_node(), sound) for t in targets):
        out(f"  {what}: already there")
        return
    n = sound_node(g, sound, volume, pitch)
    for t in targets:
        if not out_pin.break_single_pin_link(t):
            raise RuntimeError(f"cannot unlink {what}")
    link(out_pin, ex(n))
    for t in targets:
        link(then(n), t)
    out(f"  {what}: {sound.rsplit('/', 1)[1]}")


def before(g, node, sound, volume=1.0, pitch=1.0, what=""):
    """Splices a sound in front of a node (all the exec wires that lead to it)."""
    sources = linked(ex(node))
    if any(plays(s.get_owning_node(), sound) for s in sources):
        out(f"  {what}: already there")
        return
    n = sound_node(g, sound, volume, pitch)
    for s in sources:
        if not s.break_single_pin_link(ex(node)):
            raise RuntimeError(f"cannot unlink {what}")
        link(s, ex(n))
    link(then(n), ex(node))
    out(f"  {what}: {sound.rsplit('/', 1)[1]}")


def load(path):
    bp = unreal.load_asset(path)
    if bp is None:
        raise RuntimeError(f"missing {path}")
    return bp


# ------------------------------------------------------------------ music
def music():
    for path in ("/Game/TopDown/Blueprints/BP_TopDownGameMode", "/Game/UI/MainMenu/BP_MainMenuGameMode"):
        bp = load(path)
        g = graph(bp)
        bp_ev = event(g, "BeginPlay")
        targets = linked(then(bp_ev))
        if any("SpawnSound2D" in title(t.get_owning_node()).replace(" ", "") for t in targets):
            out(f"  {bp.get_name()}: music already there")
        else:
            n = g.call(f"{GS}:SpawnSound2D", Sound=MUSIC, VolumeMultiplier=MUSIC_VOLUME)
            for t in targets:
                then(bp_ev).break_single_pin_link(t)
                link(then(n), t)
            link(then(bp_ev), ex(n))
            out(f"  {bp.get_name()}: music on BeginPlay")
        compile_check(bp)


# ------------------------------------------------------------------ farming
def crop_plot():
    bp = load("/Game/FarmCrops/Blueprints/BP_CropPlot")
    g = graph(bp, "Plant")
    after(g, then(find(g, "Set Timer by Function Name")), SFX + "S_SeedPlant", 0.9, (0.95, 1.1), "seed planted")

    g = graph(bp)
    after(g, then(find(g, "ShowChoices", lambda n: not has_exec_in(n))), SFX + "S_MenuOpen", 0.5, 1.0,
          "seed menu shown")
    after(g, then(find(g, "PushItem")), SFX + "S_HarvestPop", 0.8, (0.92, 1.15), "plant harvested")

    # a coin for each deposit on the upgrade pad, higher as the price fills (as on the land pads)
    g = graph(bp, "DepositStep")
    dep = find(g, "Set Deposited")
    if any(plays(t.get_owning_node(), COIN) for t in linked(then(dep))):
        out("  upgrade coin: already there")
    else:
        cost = pin_out([n for n in g.ge.list_all_nodes() if title(n) == "Get UpgradeCost"][0], "UpgradeCost")
        ratio = g.f("SafeDivide", y=-150, A=g.f("Conv_IntToDouble", y=-150, InInt=pin_out(dep, "Output_Get")),
                    B=g.f("Conv_IntToDouble", y=-150, InInt=cost))
        pitch = g.f("Add_DoubleDouble", y=-150, A=0.85, B=g.f("Multiply_DoubleDouble", y=-150, A=ratio, B=0.8))
        after(g, then(dep), COIN, 0.55, pitch, "upgrade coin")

    g = graph(bp, "CompleteUpgrade")
    after(g, then(find(g, "Upgrade")), SFX + "S_PlotUpgrade", 0.8, 1.0, "plot upgraded")
    compile_check(bp)


# ------------------------------------------------------------------ storage
def storage():
    bp = load("/Game/Storage/Blueprints/BP_StorageShelf")
    g = graph(bp)
    after(g, then(find(g, "Attach Actor To Component")), SFX + "S_PlaceItem", 0.6, (0.95, 1.2), "item on shelf")
    g = graph(bp, "TakeItemFor")
    after(g, then(find(g, "PushItem")), SFX + "S_PickupItem", 0.45, (0.95, 1.1), "customer takes item")
    compile_check(bp)

    bp = load("/Game/Storage/Blueprints/BP_TrashBin")
    g = graph(bp)
    before(g, find(g, "Destroy Actor"), SFX + "S_TrashItem", 0.7, (0.9, 1.15), "item in trash")
    compile_check(bp)

    bp = load("/Game/Storage/Blueprints/BP_Checkout")
    g = graph(bp)
    before(g, find(g, "Clear"), SFX + "S_CollectCash", 0.85, 1.0, "cash collected")
    compile_check(bp)


# ------------------------------------------------------------------ customers
def customers():
    bp = load("/Game/Characters/Customer/BP_CustomerSpawner")
    g = graph(bp)
    after(g, then(find(g, "SpawnActor BP Customer")), SFX + "S_CustomerArrive", 0.45, 1.0, "customer arrives")
    compile_check(bp)

    bp = load("/Game/Characters/Customer/Tasks/BTT_PayAtCheckout")
    g = graph(bp)
    after(g, then(find(g, "ReceiveCash")), SFX + "S_CustomerPay", 0.8, 1.0, "customer pays")
    compile_check(bp)

    # patience over: Branch(Taken > 0) -> ShowMood (goes to pay) / else leaves with nothing
    bp = load("/Game/Characters/Customer/Tasks/BTT_TakeFromSource")
    g = graph(bp)
    br = find(g, "Branch", lambda n: any(title(t.get_owning_node()) == "ShowMood" for t in linked(then(n)))
              and any(title(s.get_owning_node()) == "Cast To BP_Customer" for s in linked(ex(n))))
    after(g, then(br, "else"), SFX + "S_CustomerAngry", 0.6, 1.0, "customer gives up")
    compile_check(bp)


# ------------------------------------------------------------------ main menu
def menu():
    path = "/Game/UI/MainMenu/WBP_MainMenu"
    wbp = load(path)
    hover = unreal.load_asset(SFX + "S_UIHover")
    click = unreal.load_asset(SFX + "S_UIClick")
    for name in ("PlayButton", "QuitButton"):
        btn = unreal.find_object(None, f"{path}.WBP_MainMenu:WidgetTree.{name}")
        if btn is None:
            raise RuntimeError(f"no {name} in the widget tree")
        style = btn.get_editor_property("widget_style")
        for prop, snd in (("hovered_slate_sound", hover), ("pressed_slate_sound", click)):
            s = unreal.SlateSound()
            s.set_editor_property("resource_object", snd)
            style.set_editor_property(prop, s)
        btn.set_editor_property("widget_style", style)
        out(f"  {name}: hover and click sounds")
    compile_check(wbp)


STEPS = [music, crop_plot, storage, customers, menu]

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
