"""WBP_HUD_ResourcePill: rounded counter with an icon and an amount ("12" or "1/6").

Variables (instance editable): Icon, Amount, Capacity (0 = no capacity shown),
BackgroundColor. Call SetAmount(NewAmount) to update it at runtime.
"""
import hud_config as cfg
import t3d

ASSET = cfg.RESOURCE_PILL


def build():
    import unreal
    import umg

    wbp = umg.create_widget_blueprint(ASSET)
    frame = umg.add(wbp, unreal.SizeBox, "Frame")
    frame.set_height_override(cfg.PILL_HEIGHT)
    frame.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)

    umg.add(wbp, unreal.Overlay, "Stack", "Frame")
    bg = umg.add(wbp, unreal.Image, "Background", "Stack", variable=True)
    bg.set_editor_property("brush", umg.rounded_brush(cfg.PILL_HEIGHT / 2))
    umg.box_slot(bg, v_align="fill")

    content = umg.add(wbp, unreal.HorizontalBox, "Content", "Stack")
    umg.box_slot(content, padding=umg.margin(6, 4, 16, 4))
    icon = umg.add(wbp, unreal.Image, "IconImage", "Content", variable=True)
    icon.set_editor_property("brush", umg.image_brush(unreal.load_asset(cfg.icon("Coin")), cfg.PILL_ICON))
    umg.box_slot(icon)

    amount = umg.add(wbp, unreal.TextBlock, "AmountText", "Content", variable=True)
    amount.set_editor_property("font", umg.font(cfg.PILL_FONT))
    amount.set_editor_property("text", "0")
    amount.set_editor_property("color_and_opacity", umg.slate_color(cfg.TEXT))
    umg.box_slot(amount, padding=umg.margin(8, 0, 0, 0))

    umg.add_variable(wbp, "Icon", "texture")
    umg.add_variable(wbp, "Amount", "int")
    umg.add_variable(wbp, "Capacity", "int")
    umg.add_variable(wbp, "BackgroundColor", "color")
    umg.set_defaults(wbp, Icon=unreal.load_asset(cfg.icon("Coin")), BackgroundColor=umg.color(cfg.PILL_BACKGROUND))
    umg.clear_event_graph(wbp)
    umg.compile_and_save(wbp)
    return wbp


def graph():
    g = t3d.Graph("Pill")
    image, text = t3d.native_class("UMG", "Image"), t3d.native_class("UMG", "TextBlock")

    # PreConstruct -> Refresh (designer preview and first display)
    pre = g.event(t3d.USER_WIDGET, "PreConstruct", 0, 0)
    call_refresh = g.call(None, "Refresh", 300, 0)
    g.chain(pre, call_refresh)

    # SetAmount(NewAmount): store then refresh
    set_ev = g.custom_event("SetAmount", 0, 200, params=[("NewAmount", t3d.INT)])
    set_amount = g.set("Amount", t3d.INT, 300, 200)
    refresh_again = g.call(None, "Refresh", 560, 200)
    g.chain(set_ev, set_amount, refresh_again)
    g.link(set_ev["NewAmount"], set_amount["Amount"])

    # Refresh: icon, background colour, "Amount" or "Amount/Capacity"
    refresh = g.custom_event("Refresh", 0, 480)
    set_icon = g.call(image, "SetBrushFromTexture", 400, 480, inputs=[("Texture", t3d.OBJECT(t3d.native_class("Engine", "Texture2D")))], target=True)
    set_bg = g.call(image, "SetColorAndOpacity", 750, 480, inputs=[("InColorAndOpacity", t3d.COLOR)], target=True)
    set_text = g.call(text, "SetText", 1100, 480, inputs=[("InText", t3d.TEXT)], target=True)
    g.chain(refresh, set_icon, set_bg, set_text)

    g.link(g.get("IconImage", t3d.OBJECT(image), 200, 620)["IconImage"], set_icon["self"])
    g.link(g.get("Icon", t3d.OBJECT(t3d.native_class("Engine", "Texture2D")), 200, 700)["Icon"], set_icon["Texture"])
    g.link(g.get("Background", t3d.OBJECT(image), 560, 620)["Background"], set_bg["self"])
    g.link(g.get("BackgroundColor", t3d.COLOR, 560, 700)["BackgroundColor"], set_bg["InColorAndOpacity"])
    g.link(g.get("AmountText", t3d.OBJECT(text), 900, 620)["AmountText"], set_text["self"])

    amount = g.get("Amount", t3d.INT, 200, 860)
    capacity = g.get("Capacity", t3d.INT, 200, 1000)
    amount_str = g.call(t3d.STRING, "Conv_IntToString", 400, 860, inputs=[("InInt", t3d.INT)], output=t3d.STR, pure=True)
    capacity_str = g.call(t3d.STRING, "Conv_IntToString", 400, 1000, inputs=[("InInt", t3d.INT)], output=t3d.STR, pure=True)
    with_slash = g.call(t3d.STRING, "Concat_StrStr", 640, 860, inputs=[("A", t3d.STR), ("B", t3d.STR, "/")], output=t3d.STR, pure=True)
    full = g.call(t3d.STRING, "Concat_StrStr", 860, 900, inputs=[("A", t3d.STR), ("B", t3d.STR)], output=t3d.STR, pure=True)
    has_capacity = g.call(t3d.MATH, "Greater_IntInt", 640, 1080, inputs=[("A", t3d.INT), ("B", t3d.INT, "0")], output=t3d.BOOL, pure=True)
    pick = g.call(t3d.MATH, "SelectString", 1080, 860, inputs=[("A", t3d.STR), ("B", t3d.STR), ("bPickA", t3d.BOOL)], output=t3d.STR, pure=True)
    to_text = g.call(t3d.TEXT_LIB, "Conv_StringToText", 1300, 760, inputs=[("InString", t3d.STR)], output=t3d.TEXT, pure=True)

    g.link(amount["Amount"], amount_str["InInt"])
    g.link(capacity["Capacity"], capacity_str["InInt"])
    g.link(capacity["Capacity"], has_capacity["A"])
    g.link(amount_str["ReturnValue"], with_slash["A"])
    g.link(with_slash["ReturnValue"], full["A"])
    g.link(capacity_str["ReturnValue"], full["B"])
    g.link(full["ReturnValue"], pick["A"])
    g.link(amount_str["ReturnValue"], pick["B"])
    g.link(has_capacity["ReturnValue"], pick["bPickA"])
    g.link(pick["ReturnValue"], to_text["InString"])
    g.link(to_text["ReturnValue"], set_text["InText"])
    return g.text()
