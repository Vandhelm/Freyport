"""Draws the HUD icons as PNG files in Tools/HUD/Icons (run outside Unreal).

Menu glyphs are white with a soft drop shadow so they read on any button colour;
currency and resource icons are drawn in full colour.

Usage:
  python Tools/HUD/generate_icons.py
Requires Pillow (pip install pillow).
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

SIZE = 256          # final icon size in pixels
SS = 4              # supersampling factor for smooth edges
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Icons")

WHITE = (255, 255, 255, 255)
SHADOW = (0, 0, 0, 90)
OUTLINE = (60, 40, 30, 255)


# --- helpers -----------------------------------------------------------------
def canvas():
    n = SIZE * SS
    return Image.new("RGBA", (n, n), (0, 0, 0, 0))


def s(v):
    """Scale a coordinate given on a 256 grid to the supersampled canvas."""
    return v * SS


def box(x0, y0, x1, y1):
    return [s(x0), s(y0), s(x1), s(y1)]


def poly(points):
    return [(s(x), s(y)) for x, y in points]


def ellipse_points(cx, cy, rx, ry, angle_deg, steps=48):
    a = math.radians(angle_deg)
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return pts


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


# --- menu glyphs (white) -------------------------------------------------------
def gear():
    img = canvas()
    d = ImageDraw.Draw(img)
    cx = cy = 128
    teeth, r_out, r_in = 8, 100, 76
    pts = []
    for i in range(teeth * 4):
        a = 2 * math.pi * i / (teeth * 4) - math.pi / (teeth * 4)
        r = r_out if (i % 4) in (1, 2) else r_in
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(poly(pts), fill=WHITE)
    d.ellipse(box(cx - 80, cy - 80, cx + 80, cy + 80), fill=WHITE)
    d.ellipse(box(cx - 34, cy - 34, cx + 34, cy + 34), fill=(0, 0, 0, 0))
    return finish(img)


def shop():
    img = canvas()
    d = ImageDraw.Draw(img)
    # building and door
    d.rounded_rectangle(box(48, 110, 208, 216), radius=s(10), fill=WHITE)
    d.rounded_rectangle(box(108, 150, 148, 216), radius=s(8), fill=(0, 0, 0, 0))
    # awning: bar plus scallops
    d.rounded_rectangle(box(32, 52, 224, 100), radius=s(12), fill=WHITE)
    for i in range(4):
        x = 32 + 24 + i * 48
        d.ellipse(box(x - 24, 76, x + 24, 124), fill=WHITE)
    return finish(img)


def upgrade():
    img = canvas()
    d = ImageDraw.Draw(img)
    d.polygon(poly([(128, 28), (220, 128), (166, 128), (166, 186), (90, 186), (90, 128), (36, 128)]), fill=WHITE)
    d.rounded_rectangle(box(70, 200, 186, 228), radius=s(12), fill=WHITE)
    return finish(img)


def sprout():
    img = canvas()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box(118, 110, 138, 224), radius=s(10), fill=WHITE)
    d.polygon(poly(ellipse_points(84, 98, 58, 30, 30)), fill=WHITE)
    d.polygon(poly(ellipse_points(172, 78, 62, 32, -35)), fill=WHITE)
    d.rounded_rectangle(box(70, 206, 186, 230), radius=s(12), fill=WHITE)
    return finish(img)


def worker():
    img = canvas()
    d = ImageDraw.Draw(img)
    d.ellipse(box(88, 30, 168, 110), fill=WHITE)
    d.pieslice(box(44, 124, 212, 292), 180, 360, fill=WHITE)
    return finish(img)


# --- colour icons ----------------------------------------------------------------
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
        star.append((128 + r * math.cos(a), 122 + r * math.sin(a)))
    d.polygon(poly(star), fill=(235, 150, 20, 255))
    d.chord(box(46, 26, 150, 110), 200, 290, fill=(255, 240, 170, 200))  # shine
    return finish(img)


def carrot():
    img = canvas()
    d = ImageDraw.Draw(img)
    for ang in (-30, 0, 30):
        d.polygon(poly(ellipse_points(150 + ang * 0.8, 62 - abs(ang) * 0.2, 46, 16, -60 + ang)), fill=(70, 170, 60, 255))
    d.polygon(poly([(150, 80), (190, 120), (70, 236), (56, 222)]), fill=(255, 130, 30, 255))
    d.ellipse(box(132, 70, 200, 138), fill=(255, 130, 30, 255))
    for t in (0.35, 0.55, 0.75):
        x, y = 190 - (190 - 63) * t, 110 + (229 - 110) * t
        d.line(poly([(x - 14, y - 14), (x + 2, y + 2)]), fill=(210, 90, 20, 255), width=s(6))
    return finish(img)


def corn():
    img = canvas()
    d = ImageDraw.Draw(img)
    d.polygon(poly(ellipse_points(128, 128, 48, 100, 20)), fill=(255, 205, 50, 255))
    for row in range(-4, 5):
        for col in (-1, 0, 1):
            cx = 128 + col * 26 + row * 7
            cy = 128 + row * 19 - col * 9
            d.ellipse(box(cx - 9, cy - 8, cx + 9, cy + 8), fill=(240, 175, 30, 255))
    d.polygon(poly([(72, 236), (60, 120), (120, 210)]), fill=(80, 170, 60, 255))
    d.polygon(poly([(150, 240), (210, 140), (130, 200)]), fill=(60, 150, 50, 255))
    return finish(img)


ICONS = {
    "T_Icon_Settings": gear,
    "T_Icon_Shop": shop,
    "T_Icon_Upgrade": upgrade,
    "T_Icon_Farm": sprout,
    "T_Icon_Workers": worker,
    "T_Icon_Coin": coin,
    "T_Icon_Carrot": carrot,
    "T_Icon_Corn": corn,
}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, draw in ICONS.items():
        path = os.path.join(OUT_DIR, name + ".png")
        draw().save(path)
        print("wrote", path)


if __name__ == "__main__":
    main()
