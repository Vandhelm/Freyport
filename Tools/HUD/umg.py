"""Helpers to author Widget Blueprints from Python inside the Unreal editor.

Wraps the verbose parts of the API: creating Widget Blueprints, adding
widgets to their tree, slot layout, rounded brushes, fonts and Blueprint
variables.
"""
import unreal

import hud_config as cfg

EAL = unreal.EditorAssetLibrary
BEL = unreal.BlueprintEditorLibrary
EUL = unreal.EditorUtilityLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


# --- colours ---------------------------------------------------------------------
def color(hex_or_pair, alpha=255):
    """'#RRGGBB' (or ('#RRGGBB', alpha)) in sRGB to a LinearColor."""
    if isinstance(hex_or_pair, tuple):
        hex_or_pair, alpha = hex_or_pair
    h = hex_or_pair.lstrip("#")

    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))
    return unreal.LinearColor(r, g, b, alpha / 255.0)


def slate_color(hex_or_pair):
    return unreal.SlateColor(specified_color=color(hex_or_pair))


def margin(left, top=None, right=None, bottom=None):
    top = left if top is None else top
    right = left if right is None else right
    bottom = top if bottom is None else bottom
    return unreal.Margin(left=left, top=top, right=right, bottom=bottom)


def slate_vector(x, y):
    """Vector type used by Slate brush sizes."""
    v = unreal.DeprecateSlateVector2D()
    v.set_editor_property("x", x)
    v.set_editor_property("y", y)
    return v


# --- brushes and fonts ---------------------------------------------------------------
def rounded_brush(radius, fill="#FFFFFF", outline=None, outline_width=0.0):
    """White-tinted rounded box; the widget's own colour (BrushColor, BackgroundColor) tints it."""
    settings = unreal.SlateBrushOutlineSettings()
    settings.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
    settings.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
    settings.set_editor_property("width", outline_width)
    if outline:
        settings.set_editor_property("color", slate_color(outline))
    brush = unreal.SlateBrush()
    brush.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX)
    brush.set_editor_property("tint_color", slate_color(fill))
    brush.set_editor_property("outline_settings", settings)
    return brush


def image_brush(texture, size):
    brush = unreal.SlateBrush()
    brush.set_editor_property("resource_object", texture)
    brush.set_editor_property("image_size", slate_vector(size, size))
    return brush


def font(size, typeface="Bold", outline=2):
    info = unreal.SlateFontInfo()
    info.set_editor_property("font_object", unreal.load_asset(cfg.FONT))
    info.set_editor_property("typeface_font_name", typeface)
    info.set_editor_property("size", size)
    if outline:
        o = unreal.FontOutlineSettings()
        o.set_editor_property("outline_size", outline)
        o.set_editor_property("outline_color", color(cfg.TEXT_OUTLINE))
        info.set_editor_property("outline_settings", o)
    return info


# --- assets ----------------------------------------------------------------------------
def create_widget_blueprint(path):
    """Creates an empty Widget Blueprint (fails if it already exists)."""
    folder, name = path.rsplit("/", 1)
    if EAL.does_asset_exist(path):
        raise RuntimeError("%s already exists: delete it or run build_hud.py with FORCE = True" % path)
    EAL.make_directory(folder)
    factory = unreal.WidgetBlueprintFactory()
    factory.set_editor_property("parent_class", unreal.UserWidget)
    return TOOLS.create_asset(name, folder, unreal.WidgetBlueprint, factory)


def create_blueprint(path, parent_class):
    folder, name = path.rsplit("/", 1)
    if EAL.does_asset_exist(path):
        raise RuntimeError("%s already exists" % path)
    EAL.make_directory(folder)
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    return TOOLS.create_asset(name, folder, unreal.Blueprint, factory)


def compile_and_save(bp):
    BEL.compile_blueprint(bp)
    EAL.save_loaded_asset(bp, only_if_is_dirty=False)


def generated_class(bp):
    return BEL.generated_class(bp)


def clear_event_graph(bp):
    """Removes the greyed-out placeholder events (PreConstruct, Construct, Tick...)."""
    BEL.remove_unused_nodes(bp)


# --- widget tree ---------------------------------------------------------------------------
# Widget classes whose "Is Variable" flag is off by default. Python cannot change
# that flag, so when the graph needs one of them it must be ticked in the designer.
_NOT_VARIABLE_BY_DEFAULT = ("TextBlock", "Border", "CanvasPanel", "HorizontalBox", "VerticalBox",
                            "Overlay", "SizeBox", "ScaleBox")
MANUAL_STEPS = []


def add(wbp, widget_class, name, parent=None, variable=False):
    """Adds a widget under `parent` (a widget name, or None for the root).

    variable=True means the Event Graph uses it; if its class is not a variable by
    default, a manual step is recorded (see MANUAL_STEPS).
    """
    w = EUL.add_source_widget(wbp, widget_class, name, parent or "None")
    if w is None:
        raise RuntimeError("could not add %s under %s in %s" % (name, parent, wbp.get_name()))
    class_name = getattr(widget_class, "__name__", None) or widget_class.get_name()
    if variable and class_name in _NOT_VARIABLE_BY_DEFAULT:
        MANUAL_STEPS.append("%s: tick 'Is Variable' on %s" % (wbp.get_name(), name))
    return w


def canvas_slot(widget, anchor, alignment, position=(0, 0)):
    """Places a widget on a canvas: anchor/alignment are (x, y) in 0..1, auto-sized."""
    slot = widget.slot
    slot.set_anchors(unreal.Anchors(minimum=unreal.Vector2D(*anchor), maximum=unreal.Vector2D(*anchor)))
    slot.set_alignment(unreal.Vector2D(*alignment))
    slot.set_position(unreal.Vector2D(*position))
    slot.set_auto_size(True)


def box_slot(widget, padding=None, h_align="fill", v_align="center"):
    """Layout for a widget inside a horizontal/vertical box, overlay, border or button."""
    slot = widget.slot
    if padding is not None:
        slot.set_padding(padding if isinstance(padding, unreal.Margin) else margin(padding))
    slot.set_horizontal_alignment(getattr(unreal.HorizontalAlignment, "H_ALIGN_" + h_align.upper()))
    slot.set_vertical_alignment(getattr(unreal.VerticalAlignment, "V_ALIGN_" + v_align.upper()))


# --- blueprint variables -------------------------------------------------------------------
PIN_TYPES = {
    "int": lambda: BEL.get_basic_type_by_name("int"),
    "text": lambda: BEL.get_basic_type_by_name("text"),
    "color": lambda: BEL.get_struct_type(unreal.LinearColor.static_struct()),
    "texture": lambda: BEL.get_object_reference_type(unreal.Texture2D.static_class()),
}


def add_variable(bp, name, kind, category="HUD", editable=True):
    """Adds a Blueprint variable; kind is a PIN_TYPES key or a UClass for object references."""
    typ = BEL.get_object_reference_type(kind) if isinstance(kind, unreal.Class) else PIN_TYPES[kind]()
    if not BEL.add_member_variable(bp, name, typ):
        raise RuntimeError("could not add variable %s to %s" % (name, bp.get_name()))
    BEL.set_blueprint_variable_category(bp, name, category)
    BEL.set_blueprint_variable_instance_editable(bp, name, editable)


def set_defaults(bp, **values):
    """Sets variable defaults on the compiled class default object."""
    BEL.compile_blueprint(bp)
    cdo = unreal.get_default_object(generated_class(bp))
    for k, v in values.items():
        cdo.set_editor_property(k, v)
