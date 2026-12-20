"""Freyport colour palette: "Port ensoleille", mobile version.

Very saturated, high-key colours with a dark navy anchor. Every art script
reads its colours from here so the whole game stays on one palette.
Hex values are sRGB; use linear() to feed them to Unreal materials.
"""

# role -> sRGB hex
AZURE = "#0A9BFF"       # shelves, painted wood
CARAMEL = "#FFB238"     # crates, warm accents
LIGHT_WOOD = "#F3CC8F"  # shelf planks: calm, so the crops stand out
CHERRY = "#FF4A3D"      # awnings, signs, accents
GOLD = "#FFD000"        # money, rewards
APPLE = "#4CD93F"       # grass, positive buttons
WHITE = "#FFFFFF"       # UI text
NAVY = "#16285A"        # outlines, dark anchor

# scenery
ROCK = "#7E93C9"        # rocks, mountains: periwinkle, cool against the warm lawn
LEAF = "#14B8A6"        # tree crowns: saturated teal, bluer than the lawn so trees stand out
LEAF_DARK = "#0B7F86"   # dark tree crowns
TRUNK = "#A4512E"       # trunks, dark wood
SAND = "#D9C29E"        # dirt roads: soft, big surfaces must stay calm
FLOOR_WOOD = "#B8743E"  # shop floor planks: a mid caramel brown, darker than the shelf planks
FLOOR_WOOD_DARK = "#AA6936"  # second plank tint, barely different: the floor must stay calm
FLOOR_GAP = "#8A4F2B"   # joints between the floor planks
SKY_HAZE = "#9FD8FF"    # distant fog
PALE_GREY = "#8A94A6"   # painted metal (trash bin): mid cool grey


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear(hex_color):
    """'#RRGGBB' -> (r, g, b) in linear space, for LinearColor parameters."""
    h = hex_color.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))
