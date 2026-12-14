"""BP_FreyportHUD: the game's AHUD; creates WBP_HUD and adds it to the viewport.

Set as HUD Class of BP_TopDownGameMode by build_hud.py. The widget stays
reachable through the HUDWidget variable.
"""
import hud_config as cfg
import t3d

ASSET = cfg.HUD_ACTOR


def build():
    import unreal
    import umg

    bp = umg.create_blueprint(ASSET, unreal.HUD)
    hud_class = umg.generated_class(unreal.load_asset(cfg.HUD_WIDGET))
    umg.add_variable(bp, "HUDWidget", hud_class, editable=False)
    umg.clear_event_graph(bp)
    umg.compile_and_save(bp)
    return bp


def graph():
    g = t3d.Graph("FreyportHUD")
    hud_widget = t3d.bp_class(cfg.generated_class(cfg.HUD_WIDGET), widget=True)
    controller = t3d.OBJECT(t3d.native_class("Engine", "PlayerController"))

    begin = g.event(t3d.ACTOR, "ReceiveBeginPlay", 0, 0)
    create = g.create_widget(hud_widget, 300, 0)
    store = g.set("HUDWidget", t3d.OBJECT(hud_widget), 650, 0)
    show = g.call(t3d.USER_WIDGET, "AddToViewport", 950, 0, target=True)
    g.chain(begin, create, store, show)

    owner = g.call(t3d.native_class("Engine", "HUD"), "GetOwningPlayerController", 60, 200, output=controller, pure=True)
    g.link(owner["ReturnValue"], create["OwningPlayer"])
    g.link(create["ReturnValue"], store["HUDWidget"])
    g.link(store["Output_Get"], show["self"])
    return g.text()
