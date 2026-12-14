"""WBP_HUD_UnlockCard: white card announcing the next unlock and its price.

Reuses WBP_HUD_ResourcePill for the price. Variables (instance editable):
Title, Icon, Cost.
"""
import hud_config as cfg
import t3d

ASSET = cfg.UNLOCK_CARD


def build():
    import unreal
    import umg

    pill_class = umg.generated_class(unreal.load_asset(cfg.RESOURCE_PILL))
    wbp = umg.create_widget_blueprint(ASSET)
    frame = umg.add(wbp, unreal.SizeBox, "Frame")
    frame.set_width_override(cfg.CARD_WIDTH)
    frame.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)

    card = umg.add(wbp, unreal.Border, "Card", "Frame")
    card.set_editor_property("background", umg.rounded_brush(16, outline=cfg.CARD_OUTLINE, outline_width=3))
    card.set_editor_property("brush_color", umg.color(cfg.CARD_BACKGROUND))
    card.set_editor_property("padding", umg.margin(10, 8, 10, 10))

    umg.add(wbp, unreal.VerticalBox, "Content", "Card")
    title = umg.add(wbp, unreal.TextBlock, "TitleText", "Content", variable=True)
    title.set_editor_property("font", umg.font(17, outline=0))
    title.set_editor_property("color_and_opacity", umg.slate_color(cfg.CARD_TITLE))
    title.set_editor_property("justification", unreal.TextJustify.CENTER)
    umg.box_slot(title)

    icon = umg.add(wbp, unreal.Image, "IconImage", "Content", variable=True)
    icon.set_editor_property("brush", umg.image_brush(unreal.load_asset(cfg.icon("Shop")), 64))
    icon.set_editor_property("color_and_opacity", umg.color("#3B82F6"))
    umg.box_slot(icon, padding=umg.margin(0, 4, 0, 6), h_align="center")

    cost = umg.add(wbp, pill_class, "CostPill", "Content", variable=True)
    cost.set_editor_property("BackgroundColor", umg.color(cfg.MONEY_BACKGROUND))
    umg.box_slot(cost, h_align="center")

    umg.add_variable(wbp, "Title", "text")
    umg.add_variable(wbp, "Icon", "texture")
    umg.add_variable(wbp, "Cost", "int")
    umg.set_defaults(wbp, Title="Next Market", Icon=unreal.load_asset(cfg.icon("Shop")), Cost=3000)
    umg.clear_event_graph(wbp)
    umg.compile_and_save(wbp)
    return wbp


def graph():
    g = t3d.Graph("UnlockCard")
    image, text = t3d.native_class("UMG", "Image"), t3d.native_class("UMG", "TextBlock")
    pill = t3d.bp_class(cfg.generated_class(cfg.RESOURCE_PILL), widget=True)
    texture = t3d.OBJECT(t3d.native_class("Engine", "Texture2D"))

    pre = g.event(t3d.USER_WIDGET, "PreConstruct", 0, 0)
    set_title = g.call(text, "SetText", 300, 0, inputs=[("InText", t3d.TEXT)], target=True)
    set_icon = g.call(image, "SetBrushFromTexture", 650, 0, inputs=[("Texture", texture)], target=True)
    set_cost = g.call(pill, "SetAmount", 1000, 0, inputs=[("NewAmount", t3d.INT)], target=True)
    g.chain(pre, set_title, set_icon, set_cost)

    g.link(g.get("TitleText", t3d.OBJECT(text), 100, 160)["TitleText"], set_title["self"])
    g.link(g.get("Title", t3d.TEXT, 100, 240)["Title"], set_title["InText"])
    g.link(g.get("IconImage", t3d.OBJECT(image), 450, 160)["IconImage"], set_icon["self"])
    g.link(g.get("Icon", texture, 450, 240)["Icon"], set_icon["Texture"])
    g.link(g.get("CostPill", t3d.OBJECT(pill), 800, 160)["CostPill"], set_cost["self"])
    g.link(g.get("Cost", t3d.INT, 800, 240)["Cost"], set_cost["NewAmount"])
    return g.text()
