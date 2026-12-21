"""WBP_HUD: full-screen layout assembling the HUD components.

  left        column of menu buttons (SettingsButton, UpgradeButton)

The money is shown by /Game/UI/WBP_MoneyCounter (added by BP_TopDownController), not here.
The crew menu opened by UpgradeButton (CrewMenu and its graph) is added by Tools/Crew/build_menu.py:
run it again after rebuilding this widget.
The canvas lets clicks through to the game except on the buttons; every component is
exposed as a variable.
"""
import hud_config as cfg
import t3d

ASSET = cfg.HUD_WIDGET


def build():
    import unreal
    import umg

    button = umg.generated_class(unreal.load_asset(cfg.MENU_BUTTON))
    m = cfg.SCREEN_MARGIN

    wbp = umg.create_widget_blueprint(ASSET)
    root = umg.add(wbp, unreal.CanvasPanel, "Root")
    root.set_visibility(unreal.SlateVisibility.SELF_HIT_TEST_INVISIBLE)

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
    return t3d.Graph("HUD").text()   # no logic: the buttons fire OnPressed, nothing listens yet
