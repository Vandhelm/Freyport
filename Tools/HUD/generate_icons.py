"""Draws the HUD icons as PNG files in Tools/HUD/Icons (run outside Unreal).

Menu glyphs come from the white SVG icons in Icons/Source and get a soft drop
shadow so they read on any button colour; the coin is drawn in full colour.

Usage:
  python Tools/HUD/generate_icons.py
Requires Pillow (pip install pillow).
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

import svg_icon

SIZE = 256          # final icon size in pixels
SS = 4              # supersampling factor for smooth edges
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "Icons")
SOURCE_DIR = os.path.join(OUT_DIR, "Source")

SHADOW = (0, 0, 0, 90)


# --- helpers -----------------------------------------------------------------
def canvas():
    n = SIZE * SS
    return Image.new("RGBA", (n, n), (0, 0, 0, 0))


def s(v):
    """Scale a coordinate given on a 256 grid to the supersampled canvas."""
    return v * SS


def box(x0, y0, x1, y1):
    return [s(x0), s(y0), s(x1), s(y1)]


def finish(img, shadow=True):
    """Adds a soft drop shadow under the glyph, then downsamples."""
    if shadow:
        alpha = img.getchannel("A")
        sh = Image.new("RGBA", img.size, SHADOW[:3] + (0,))
        sh.putalpha(alpha.point(lambda a: a * SHADOW[3] // 255))
        sh = sh.filter(ImageFilter.GaussianBlur(s(3)))
        base = Image.new("RGBA", img.size, (0, 0, 0, 0))
        base.alpha_composite(sh, (0, s(8)))
        base.alpha_composite(img)
        img = base
    return img.resize((SIZE, SIZE), Image.LANCZOS)


# --- icons -----------------------------------------------------------------------
def svg_glyph(name):
    """White glyph from Icons/Source/<name>.svg."""
    def draw():
        with open(os.path.join(SOURCE_DIR, name + ".svg"), encoding="utf8") as f:
            mask = svg_icon.render_mask(f.read(), SIZE * SS, padding=0.06)
        img = canvas()
        img.paste((255, 255, 255, 255), (0, 0), mask)
        return finish(img)
    return draw


def coin():
    img = canvas()
    d = ImageDraw.Draw(img)
    d.ellipse(box(20, 28, 236, 244), fill=(196, 120, 20, 255))       # rim shadow
    d.ellipse(box(20, 14, 236, 230), fill=(255, 196, 40, 255))       # face
    d.ellipse(box(46, 40, 210, 204), fill=(240, 160, 25, 255))       # inner ring
    d.ellipse(box(56, 50, 200, 194), fill=(255, 205, 60, 255))
    star = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 54 if i % 2 == 0 else 24
        star.append((s(128 + r * math.cos(a)), s(122 + r * math.sin(a))))
    d.polygon(star, fill=(235, 150, 20, 255))
    d.chord(box(46, 26, 150, 110), 200, 290, fill=(255, 240, 170, 200))  # shine
    return finish(img)


ICONS = {
    "T_Icon_Settings": svg_glyph("settings"),
    "T_Icon_Upgrade": svg_glyph("upgrade"),
    "T_Icon_Coin": coin,
}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, draw in ICONS.items():
        path = os.path.join(OUT_DIR, name + ".png")
        draw().save(path)
        print("wrote", path)


if __name__ == "__main__":
    main()
