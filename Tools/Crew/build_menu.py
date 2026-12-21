"""The crew menu, opened by the HUD's Upgrade button: one card per worker to hire.

  WBP_CrewCard   colour swatch, name, price (or HIRED / LOCKED) and a HIRE button. It finds its
                 pad by tag (PadTag, set by Tools/LevelGen/progression.py HIRES) and refreshes
                 every frame while shown; HIRE calls the pad's BuyFromMenu (pays what is left of
                 the cost at once, then the worker drops in like any purchase).
  WBP_CrewMenu   a "CREW" panel with one card per entry of CARDS.
  WBP_HUD        gets a collapsed CrewMenu next to the menu buttons; the Upgrade button toggles it.

Layout and graphs are both built here (no graph to paste). Rebuilds the two crew widgets on every
run; WBP_HUD is patched once.

Usage (editor closed on this project), after Tools/Crew/create_assets.py:
  UnrealEditor-Cmd.exe Freyport.uproject -run=pythonscript -script="<project>/Tools/Crew/build_menu.py"
"""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "LandExpansion"))
sys.path.insert(0, os.path.join(HERE, "..", "HUD"))
import unreal  # noqa: E402
import hud_config as cfg  # noqa: E402
import umg  # noqa: E402
from bpkit import (B, GE, EAL, KML, KSL, GS, out, pin_in, pin_out, ex, then, link, chain, call_on, get_on,  # noqa: E402
                   cast, new_fn, ret, compile_check, cdo, G, event)

CARD = "/Game/UI/HUD/Components/WBP_CrewCard"
MENU = "/Game/UI/HUD/WBP_CrewMenu"
CARD_C = CARD + ".WBP_CrewCard_C"
LAND_C = "/Game/LandExpansion/BP_LandExpansion.BP_LandExpansion_C"
BASE_C = "/Game/Characters/Common/BP_CharacterBase.BP_CharacterBase_C"
MENU_BUTTON_C = cfg.generated_class(cfg.MENU_BUTTON)
UW = "/Script/UMG.UserWidget"
WG = "/Script/UMG.Widget"
TB = "/Script/UMG.TextBlock"
TXT = "/Script/Engine.KismetTextLibrary"

# (widget name, title, colour = the worker's outfit, pad tag)
CARDS = [
    ("CashierCard", "CASHIER", "#2F7BEA", "Hire_Cashier"),
    ("CarrierCard", "CARRIER", "#F08A1C", "Hire_Carrier"),
]
PANEL = ("#1E1B2E", 210)
PANEL_BUTTON = "#22A04E"     # the card (a button): green when the worker can be hired
CARD_WIDTH = 380
SWATCH = 52


def text(wbp, name, parent, size, value):
    t = umg.add(wbp, unreal.TextBlock, name, parent)
    t.set_editor_property("font", umg.font(size))
    t.set_text(unreal.Text(value))
    t.set_editor_property("color_and_opacity", umg.slate_color(cfg.TEXT))
    return t


def named(g, name, cls, y=300):
    """NameText / PriceText: HireButton > Row > Info > [NameText, PriceText]. Returns the first and
    last casts of the exec chain, and the text block."""
    def child(parent, i):
        return pin_out(call_on(g, "/Script/UMG.PanelWidget:GetChildAt", parent, y=y, Index=i))
    panel = unreal.PanelWidget.static_class()
    c1, row = cast(g, panel, child(g.v("HireButton", y), 0), y=y)
    c2, info = cast(g, panel, child(row, 1), y=y)
    c3, as_ = cast(g, cls, child(info, 0 if name == "NameText" else 1), y=y)
    chain(c1, c2, c3)
    return (c1, c3), as_


def fresh(path):
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return umg.create_widget_blueprint(path)


# ------------------------------------------------------------------ card
def card_layout():
    """The whole card is the HIRE button (greyed when it cannot be bought): HireButton > Row >
    [Swatch, Info > [NameText, PriceText]]. Text blocks are reached through the button's children
    (Python cannot tick their 'Is Variable')."""
    wbp = fresh(CARD)
    frame = umg.add(wbp, unreal.SizeBox, "Frame")
    frame.set_width_override(CARD_WIDTH)
    button = umg.add(wbp, unreal.Button, "HireButton", "Frame", variable=True)
    style = button.get_editor_property("widget_style")
    style.set_editor_property("normal", umg.rounded_brush(16, fill="#FFFFFF"))
    style.set_editor_property("hovered", umg.rounded_brush(16, fill="#FFFFFF", outline="#FFFFFF", outline_width=3))
    style.set_editor_property("pressed", umg.rounded_brush(16, fill="#D4D4D4"))
    style.set_editor_property("disabled", umg.rounded_brush(16, fill="#8A8A8A"))
    style.set_editor_property("normal_padding", umg.margin(0))
    style.set_editor_property("pressed_padding", umg.margin(0, 2, 0, 0))
    button.set_editor_property("widget_style", style)
    button.set_editor_property("background_color", umg.color(PANEL_BUTTON))
    row = umg.add(wbp, unreal.HorizontalBox, "Row", "HireButton")
    umg.box_slot(row, padding=umg.margin(12), h_align="fill")
    swatch = umg.add(wbp, unreal.Image, "Swatch", "Row", variable=True)
    brush = umg.rounded_brush(SWATCH / 2)
    brush.set_editor_property("image_size", umg.slate_vector(SWATCH, SWATCH))
    swatch.set_editor_property("brush", brush)
    umg.box_slot(swatch, padding=umg.margin(0, 0, 14, 0), h_align="left")
    col = umg.add(wbp, unreal.VerticalBox, "Info", "Row")
    umg.box_slot(col, h_align="fill")
    col.slot.set_size(unreal.SlateChildSize(1.0, unreal.SlateSizeRule.FILL))
    umg.box_slot(text(wbp, "NameText", "Info", 22, "WORKER"), h_align="left")
    umg.box_slot(text(wbp, "PriceText", "Info", 18, "HIRE  0"), h_align="left")
    umg.add_variable(wbp, "Title", "text", category="Crew")
    umg.add_variable(wbp, "Tint", "color", category="Crew")
    B.add_member_variable(wbp, "PadTag", B.get_basic_type_by_name("name"))
    B.set_blueprint_variable_instance_editable(wbp, "PadTag", True)
    B.set_blueprint_variable_category(wbp, "PadTag", "Crew")
    B.compile_blueprint(wbp)
    return wbp


def card_graph(wbp):
    land = unreal.load_class(None, LAND_C)
    text_cls = unreal.TextBlock.static_class()
    # FindPad: first actor carrying the tag
    new_fn(wbp, "FindPad", [], [("Pad", B.get_object_reference_type(land))])
    new_fn(wbp, "Refresh")
    B.compile_blueprint(wbp)
    g, ex0, _ = new_fn(wbp, "FindPad")
    found = g.call(f"{GS}:GetAllActorsWithTag", Tag=g.v("PadTag", 450))
    chain(ex0, found)
    arr = pin_out(found, "OutActors")
    has = g.branch(g.f("Greater_IntInt", A=g.alen(arr), B=0))
    chain(found, has)
    c, pad = cast(g, land, g.aget(arr, 0))
    link(then(has, "then"), ex(c))
    link(then(c), ex(ret(g, Pad=pad)))
    link(then(has, "else"), ex(ret(g, y=600)))
    link(then(c, "CastFailed"), ex(ret(g, y=750)))

    # Refresh: price text and HIRE button state
    g, ex0, _ = new_fn(wbp, "Refresh")
    fp = g.call(f"{CARD_C}:FindPad")
    (pn0, pn), price_txt = named(g, "PriceText", text_cls)
    chain(ex0, fp, pn0)
    pad = pin_out(fp, "Pad")
    button = g.v("HireButton", 600)

    def show(after, msg, enabled_pin_or_bool, y):
        st = call_on(g, f"{TB}:SetText", price_txt, y=y,
                     InText=pin_out(g.call(f"{TXT}:Conv_StringToText", y=y + 150, InString=msg))
                     if isinstance(msg, str) else msg)
        en = call_on(g, f"{WG}:SetIsEnabled", button, y=y, bInIsEnabled=enabled_pin_or_bool)
        link(after, ex(st))
        chain(st, en)

    valid = g.branch(pin_out(g.call(f"{KSL}:IsValid", y=300, Object=pad)))
    link(then(pn), ex(valid))
    show(then(valid, "else"), "-", False, 900)
    bought = g.branch(get_on(g, "Bought", LAND_C, pad, y=450))
    link(then(valid, "then"), ex(bought))
    show(then(bought, "then"), "HIRED", False, 1200)
    avail = g.branch(pin_out(call_on(g, f"{LAND_C}:IsAvailable", pad, y=450), "Result"))
    link(then(bought, "else"), ex(avail))
    show(then(avail, "else"), "LOCKED", False, 1500)
    left = g.f("Subtract_IntInt", A=get_on(g, "Cost", LAND_C, pad, y=450), B=get_on(g, "Deposited", LAND_C, pad, y=600))
    pc, who = cast(g, unreal.load_class(None, BASE_C), g.pawn(y=450), y=0)
    link(then(avail, "then"), ex(pc))
    as_text = pin_out(g.call(f"{TXT}:Conv_StringToText", y=450, InString=pin_out(
        g.call("/Script/Engine.KismetStringLibrary:Concat_StrStr", y=450, A="HIRE  ",
               B=pin_out(g.call("/Script/Engine.KismetStringLibrary:Conv_IntToString", y=600, InInt=left))))))
    show(then(pc), as_text, g.f("GreaterEqual_IntInt", A=get_on(g, "Money", BASE_C, who, y=600), B=left), 0)
    show(then(pc, "CastFailed"), as_text, False, 1800)

    eg = G(GE.get_graph_editor(B.find_event_graph(wbp)))
    umg.clear_event_graph(wbp)
    # PreConstruct: name and swatch colour
    pre = event(eg, "PreConstruct")
    (nn0, nn), name_txt = named(eg, "NameText", text_cls)
    st = call_on(eg, f"{TB}:SetText", name_txt, InText=eg.v("Title"))
    sw = call_on(eg, "/Script/UMG.Image:SetColorAndOpacity", eg.v("Swatch"), InColorAndOpacity=eg.v("Tint"))
    chain(pre, nn0)
    chain(nn, st, sw)
    # Construct: HIRE -> Hire
    con = event(eg, "Construct")
    con_node = eg.at(con, y=600)
    hire = eg.ge.add_custom_event_node("Hire")
    eg.at(hire, y=900)
    bind = eg.ge.create_node_from_name("Button|Event|BindEventtoOnClicked", unreal.Vector2D(0, 0), [],
                                       unreal.Button.static_class())
    if bind is None:
        raise RuntimeError("no 'Bind Event to OnClicked' node")
    eg.at(bind, y=600)
    link(eg.v("HireButton", 750), pin_in(bind, "self"))
    link(pin_out(hire, "OutputDelegate"), pin_in(bind, "Delegate"))
    chain(con_node, bind)
    fp = eg.call(f"{CARD_C}:FindPad", y=900)
    link(then(hire), ex(fp))
    ok = eg.branch(pin_out(eg.call(f"{KSL}:IsValid", y=1050, Object=pin_out(fp, "Pad"))), y=900)
    chain(fp, ok)
    link(then(ok, "then"), ex(call_on(eg, f"{LAND_C}:BuyFromMenu", pin_out(fp, "Pad"), y=900)))
    # Tick: refresh while shown
    tick = event(eg, "Tick")
    link(then(tick), ex(eg.call(f"{CARD_C}:Refresh", y=1200)))
    compile_check(wbp)
    EAL.save_loaded_asset(wbp, only_if_is_dirty=False)


# ------------------------------------------------------------------ menu
def menu():
    wbp = fresh(MENU)
    panel = umg.add(wbp, unreal.Border, "Panel")
    panel.set_editor_property("background", umg.rounded_brush(20))
    panel.set_editor_property("brush_color", umg.color(("#2A1E3A", 235)))
    panel.set_editor_property("padding", umg.margin(16))
    col = umg.add(wbp, unreal.VerticalBox, "Cards", "Panel")
    title = text(wbp, "Title", "Cards", 28, "CREW")
    umg.box_slot(title, padding=umg.margin(4, 0, 0, 10), h_align="left")
    card_cls = umg.generated_class(unreal.load_asset(CARD))
    for name, title_, colour, tag in CARDS:
        c = umg.add(wbp, card_cls, name, "Cards", variable=True)
        c.set_editor_property("Title", unreal.Text(title_))
        c.set_editor_property("Tint", umg.color(colour))
        c.set_editor_property("PadTag", tag)
        umg.box_slot(c, padding=umg.margin(0, 0, 0, 8), h_align="fill")
    umg.clear_event_graph(wbp)
    umg.compile_and_save(wbp)
    return wbp


# ------------------------------------------------------------------ HUD
def hud():
    wbp = unreal.load_asset(cfg.HUD_WIDGET)
    name = cfg.HUD_WIDGET.rsplit("/", 1)[1]
    existing = unreal.find_object(None, f"{cfg.HUD_WIDGET}.{name}:WidgetTree.CrewMenu")
    if existing is None:
        m = umg.add(wbp, umg.generated_class(unreal.load_asset(MENU)), "CrewMenu", "Root", variable=True)
        umg.canvas_slot(m, anchor=(0, 0.5), alignment=(0, 0.5),
                        position=(cfg.SCREEN_MARGIN + cfg.BUTTON_SIZE + 16, 0))
        m.set_visibility(unreal.SlateVisibility.COLLAPSED)
        out("crew menu added to the HUD")
    B.compile_blueprint(wbp)
    eg = G(GE.get_graph_editor(B.find_event_graph(wbp)))
    if any(B.get_node_title(n).replace("\n", " ").startswith("ToggleCrew") for n in eg.ge.list_all_nodes()):
        out("Upgrade button already opens the crew menu")
    else:
        con = event(eg, "Construct")
        toggle = eg.ge.add_custom_event_node("ToggleCrew")
        eg.at(toggle, y=600)
        bind = eg.ge.create_node_from_name("Button|Event|BindEventtoOnClicked", unreal.Vector2D(0, 0), [],
                                           unreal.Button.static_class())
        eg.at(bind)
        link(get_on(eg, "ClickButton", MENU_BUTTON_C, eg.v("UpgradeButton")), pin_in(bind, "self"))
        link(pin_out(toggle, "OutputDelegate"), pin_in(bind, "Delegate"))
        chain(con, bind)
        menu_ = eg.v("CrewMenu", 750)
        shown = eg.branch(pin_out(call_on(eg, f"{WG}:IsVisible", menu_, y=750)), y=600)
        link(then(toggle), ex(shown))
        hide = call_on(eg, f"{WG}:SetVisibility", menu_, y=600, InVisibility="Collapsed")
        show = call_on(eg, f"{WG}:SetVisibility", menu_, y=900, InVisibility="SelfHitTestInvisible")
        link(then(shown, "then"), ex(hide))
        link(then(shown, "else"), ex(show))
        sound = eg.call(f"{GS}:PlaySound2D", y=600, Sound="/Game/Audio/SFX/S_MenuOpen.S_MenuOpen",
                        VolumeMultiplier=0.5)
        link(then(show), ex(sound))
        out("Upgrade button opens the crew menu")
    compile_check(wbp)
    EAL.save_loaded_asset(wbp, only_if_is_dirty=False)


if __name__ == "__main__":
    try:
        wbp = card_layout()
        card_graph(wbp)
        menu()
        hud()
        for step in umg.MANUAL_STEPS:
            out("note - " + step)
        out("crew menu built")
    except Exception:
        out(traceback.format_exc())
        out("NOT SAVED (crew menu)")
