"""Shared constants for the HUD: asset paths, palette and sizes.

Pure Python (no `unreal` import) so both the in-editor builder and the
graph exporter can use it.
"""

# --- asset paths ---------------------------------------------------------------
ROOT = "/Game/UI/HUD"
ICONS_DIR = ROOT + "/Icons"
COMPONENTS_DIR = ROOT + "/Components"

RESOURCE_PILL = COMPONENTS_DIR + "/WBP_HUD_ResourcePill"
MENU_BUTTON = COMPONENTS_DIR + "/WBP_HUD_MenuButton"
UNLOCK_CARD = COMPONENTS_DIR + "/WBP_HUD_UnlockCard"
HUD_WIDGET = ROOT + "/WBP_HUD"
HUD_ACTOR = ROOT + "/BP_FreyportHUD"

GAME_MODE = "/Game/TopDown/Blueprints/BP_TopDownGameMode"

FONT = "/Engine/EngineFonts/Roboto"


def icon(name):
    """Asset path of an icon texture imported from Tools/HUD/Icons."""
    return "%s/T_Icon_%s" % (ICONS_DIR, name)


def generated_class(asset_path):
    """Object path of a Blueprint's generated class, e.g. /Game/X/BP_A.BP_A_C."""
    name = asset_path.rsplit("/", 1)[1]
    return "%s.%s_C" % (asset_path, name)


# --- palette (sRGB hex, alpha 0-255) ----------------------------------------------
TEXT = "#FFFFFF"
TEXT_OUTLINE = "#2A1E3A"
PILL_BACKGROUND = ("#1E1B2E", 150)       # dark translucent, like the carry counters
MONEY_BACKGROUND = ("#2FA84F", 235)      # green money pill
CARD_BACKGROUND = "#FFFFFF"
CARD_TITLE = "#3B2F52"
CARD_OUTLINE = "#E3DDF0"

MENU_BUTTONS = [
    # (widget name, icon, colour)
    ("SettingsButton", "Settings", "#9B5CF6"),
    ("ShopButton", "Shop", "#3B82F6"),
    ("FarmButton", "Farm", "#14B8A6"),
    ("UpgradeButton", "Upgrade", "#22C55E"),
    ("WorkersButton", "Workers", "#EAB308"),
]

# --- sizes (Slate units at 1080p) ------------------------------------------------
SCREEN_MARGIN = 24
PILL_HEIGHT = 44
PILL_ICON = 34
PILL_FONT = 20
MONEY_SCALE = 1.35                       # the money pill is a scaled-up resource pill
BUTTON_SIZE = 78
BUTTON_ICON = 50
BUTTON_LIP = 6                           # darker "3D" edge under each button
BUTTON_SPACING = 12
BUTTON_CORNER = 18
CARD_WIDTH = 150
