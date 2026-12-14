"""WBP_HUD_MenuButton: candy-style rounded square button with a white glyph.

A darker "lip" under the face gives the 3D look; the face sinks onto it when
pressed. Variables (instance editable): Icon, ButtonColor.
Event dispatcher: OnPressed, fired on click.
"""
import hud_config as cfg
import t3d

ASSET = cfg.MENU_BUTTON


def build():
    import unreal
    import umg

    wbp = umg.create_widget_blueprint(ASSET)
    frame = umg.add(wbp, unreal.SizeBox, "Frame")
    frame.set_width_override(cfg.BUTTON_SIZE)
    frame.set_height_override(cfg.BUTTON_SIZE + cfg.BUTTON_LIP)
    frame.set_visibility(unreal.SlateVisibility.SELF_HIT_TEST_INVISIBLE)

    umg.add(wbp, unreal.Overlay, "Stack", "Frame")

    lip = umg.add(wbp, unreal.Image, "Lip", "Stack", variable=True)
    lip.set_editor_property("brush", umg.rounded_brush(cfg.BUTTON_CORNER))
    lip.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)
    umg.box_slot(lip, padding=umg.margin(0, cfg.BUTTON_LIP, 0, 0), v_align="fill")

    button = umg.add(wbp, unreal.Button, "ClickButton", "Stack", variable=True)
    style = button.get_editor_property("widget_style")
    style.set_editor_property("normal", umg.rounded_brush(cfg.BUTTON_CORNER, fill="#EDEDED"))
    style.set_editor_property("hovered", umg.rounded_brush(cfg.BUTTON_CORNER, fill="#FFFFFF"))
    style.set_editor_property("pressed", umg.rounded_brush(cfg.BUTTON_CORNER, fill="#D4D4D4"))
    style.set_editor_property("normal_padding", umg.margin(0))
    style.set_editor_property("pressed_padding", umg.margin(0, cfg.BUTTON_LIP / 2, 0, 0))
    button.set_editor_property("widget_style", style)
    umg.box_slot(button, padding=umg.margin(0, 0, 0, cfg.BUTTON_LIP), v_align="fill")

    icon = umg.add(wbp, unreal.Image, "IconImage", "ClickButton", variable=True)
    icon.set_editor_property("brush", umg.image_brush(unreal.load_asset(cfg.icon("Settings")), cfg.BUTTON_ICON))
    icon.set_visibility(unreal.SlateVisibility.HIT_TEST_INVISIBLE)
    umg.box_slot(icon, h_align="center")

    umg.add_variable(wbp, "Icon", "texture")
    umg.add_variable(wbp, "ButtonColor", "color")
    unreal.BlueprintEditorLibrary.add_event_dispatcher(wbp, "OnPressed")
    umg.set_defaults(wbp, Icon=unreal.load_asset(cfg.icon("Settings")), ButtonColor=umg.color(cfg.MENU_BUTTONS[0][2]))
    umg.clear_event_graph(wbp)
    umg.compile_and_save(wbp)
    umg.MANUAL_STEPS.append("%s: after pasting the graph, add 'On Clicked' from the ClickButton variable "
                            "(Details > Events > +) and wire it to 'Call OnPressed'" % wbp.get_name())
    return wbp


def graph():
    g = t3d.Graph("MenuButton")
    image, button = t3d.native_class("UMG", "Image"), t3d.native_class("UMG", "Button")
    texture = t3d.OBJECT(t3d.native_class("Engine", "Texture2D"))

    # PreConstruct: glyph, face colour and darker lip colour
    pre = g.event(t3d.USER_WIDGET, "PreConstruct", 0, 0)
    set_icon = g.call(image, "SetBrushFromTexture", 300, 0, inputs=[("Texture", texture)], target=True)
    set_face = g.call(button, "SetBackgroundColor", 650, 0, inputs=[("InBackgroundColor", t3d.COLOR)], target=True)
    set_lip = g.call(image, "SetColorAndOpacity", 1000, 0, inputs=[("InColorAndOpacity", t3d.COLOR)], target=True)
    g.chain(pre, set_icon, set_face, set_lip)

    g.link(g.get("IconImage", t3d.OBJECT(image), 100, 160)["IconImage"], set_icon["self"])
    g.link(g.get("Icon", texture, 100, 240)["Icon"], set_icon["Texture"])
    g.link(g.get("ClickButton", t3d.OBJECT(button), 450, 160)["ClickButton"], set_face["self"])
    color = g.get("ButtonColor", t3d.COLOR, 450, 240)
    g.link(color["ButtonColor"], set_face["InBackgroundColor"])
    g.link(g.get("Lip", t3d.OBJECT(image), 800, 160)["Lip"], set_lip["self"])
    darker = g.call(t3d.MATH, "Multiply_LinearColorFloat", 800, 260,
                    inputs=[("A", t3d.COLOR), ("B", t3d.FLOAT, "0.650000")], output=t3d.COLOR, pure=True)
    g.link(color["ButtonColor"], darker["A"])
    g.link(darker["ReturnValue"], set_lip["InColorAndOpacity"])

    # Fired by "On Clicked (ClickButton)", which cannot be pasted: see MANUAL_STEPS in build()
    g.call_dispatcher("OnPressed", 350, 420)
    return g.text()
