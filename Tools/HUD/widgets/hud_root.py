"""WBP_HUD: full-screen layout assembling the HUD components.

  top-left    carried resources (CarrotPill, CornPill)
  top-right   money (MoneyPill) and the next unlock (NextUnlockCard)
  left        column of menu buttons (Settings, Shop, Farm, Upgrade, Workers)

The canvas lets clicks through to the game except on the buttons.
Call SetMoney(NewAmount) to update the money counter; every component is
also exposed as a variable.
"""
import hud_config as cfg
import t3d

ASSET = cfg.HUD_WIDGET

RESOURCES = [
    # (widget name, icon, amount, capacity) - placeholder values until gameplay drives them
    ("CarrotPill", "Carrot", 1, 6),
    ("CornPill", "Corn", 2, 6),
]
START_MONEY = 169


def build():
    import unreal
    import umg

    pill = umg.generated_class(unreal.load_asset(cfg.RESOURCE_PILL))
    button = umg.generated_class(unreal.load_asset(cfg.MENU_BUTTON))
    card = umg.generated_class(unreal.load_asset(cfg.UNLOCK_CARD))
    m = cfg.SCREEN_MARGIN

    wbp = umg.create_widget_blueprint(ASSET)
    root = umg.add(wbp, unreal.CanvasPanel, "Root")
    root.set_visibility(unreal.SlateVisibility.SELF_HIT_TEST_INVISIBLE)

    # top-left: carried resources
    bar = umg.add(wbp, unreal.HorizontalBox, "ResourceBar", "Root")
    umg.canvas_slot(bar, anchor=(0, 0), alignment=(0, 0), position=(m, m))
    for name, icon, amount, capacity in RESOURCES:
        w = umg.add(wbp, pill, name, "ResourceBar", variable=True)
        w.set_editor_property("Icon", unreal.load_asset(cfg.icon(icon)))
        w.set_editor_property("Amount", amount)
        w.set_editor_property("Capacity", capacity)
        umg.box_slot(w, padding=umg.margin(0, 0, 10, 0))

    # top-right: money and next unlock
    column = umg.add(wbp, unreal.VerticalBox, "TopRight", "Root")
    umg.canvas_slot(column, anchor=(1, 0), alignment=(1, 0), position=(-m, m))
    scale = umg.add(wbp, unreal.ScaleBox, "MoneyScale", "TopRight")
    scale.set_editor_property("stretch", unreal.Stretch.USER_SPECIFIED)
    scale.set_editor_property("user_specified_scale", cfg.MONEY_SCALE)
    umg.box_slot(scale, h_align="right")
    money = umg.add(wbp, pill, "MoneyPill", "MoneyScale", variable=True)
    money.set_editor_property("Amount", START_MONEY)
    money.set_editor_property("BackgroundColor", umg.color(cfg.MONEY_BACKGROUND))
    unlock = umg.add(wbp, card, "NextUnlockCard", "TopRight", variable=True)
    umg.box_slot(unlock, padding=umg.margin(0, 14, 0, 0), h_align="right")

    # left: menu buttons
    menu = umg.add(wbp, unreal.VerticalBox, "MenuBar", "Root")
    umg.canvas_slot(menu, anchor=(0, 0.5), alignment=(0, 0.5), position=(m, 0))
    for name, icon, colour in cfg.MENU_BUTTONS:
        b = umg.add(wbp, button, name, "MenuBar", variable=True)
        b.set_editor_property("Icon", unreal.load_asset(cfg.icon(icon)))
        b.set_editor_property("ButtonColor", umg.color(colour))
        umg.box_slot(b, padding=umg.margin(0, 0, 0, cfg.BUTTON_SPACING), h_align="left")

    umg.clear_event_graph(wbp)
    umg.compile_and_save(wbp)
    return wbp


def graph():
    g = t3d.Graph("HUD")
    pill = t3d.bp_class(cfg.generated_class(cfg.RESOURCE_PILL), widget=True)

    set_money = g.custom_event("SetMoney", 0, 0, params=[("NewAmount", t3d.INT)])
    set_amount = g.call(pill, "SetAmount", 350, 0, inputs=[("NewAmount", t3d.INT)], target=True)
    g.chain(set_money, set_amount)
    g.link(g.get("MoneyPill", t3d.OBJECT(pill), 150, 160)["MoneyPill"], set_amount["self"])
    g.link(set_money["NewAmount"], set_amount["NewAmount"])
    return g.text()
