"""Minimal SVG path rasteriser for single-colour icons (no external dependency).

Supports the path commands used by flat icon sets: M L H V C S Z, absolute
and relative. Sub-paths are filled with the even-odd rule, so holes cut
through. Only the first <svg> viewBox and every <path d="..."> are read.
"""
import re

from PIL import Image, ImageChops, ImageDraw

_TOKEN = re.compile(r"[MmLlHhVvCcSsZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?")
_CURVE_STEPS = 16


def _bezier(p0, p1, p2, p3):
    pts = []
    for i in range(1, _CURVE_STEPS + 1):
        t = i / _CURVE_STEPS
        u = 1 - t
        pts.append((u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
                    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]))
    return pts


def parse_path(d):
    """Returns the sub-paths of a path as lists of (x, y) points."""
    tokens = _TOKEN.findall(d)
    subpaths, current = [], []
    x = y = 0.0
    start = (0.0, 0.0)
    last_ctrl = None
    cmd = None
    i = 0

    def num():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if c == "M":
            if current:
                subpaths.append(current)
            x, y = ox + num(), oy + num()
            start, current = (x, y), [(x, y)]
            cmd = "l" if rel else "L"       # extra pairs after M are line-tos
            last_ctrl = None
        elif c == "L":
            x, y = ox + num(), oy + num()
            current.append((x, y))
            last_ctrl = None
        elif c == "H":
            x = ox + num()
            current.append((x, y))
            last_ctrl = None
        elif c == "V":
            y = oy + num()
            current.append((x, y))
            last_ctrl = None
        elif c == "C":
            c1 = (ox + num(), oy + num())
            c2 = (ox + num(), oy + num())
            end = (ox + num(), oy + num())
            current += _bezier((x, y), c1, c2, end)
            last_ctrl, (x, y) = c2, end
        elif c == "S":
            c1 = (2 * x - last_ctrl[0], 2 * y - last_ctrl[1]) if last_ctrl else (x, y)
            c2 = (ox + num(), oy + num())
            end = (ox + num(), oy + num())
            current += _bezier((x, y), c1, c2, end)
            last_ctrl, (x, y) = c2, end
        elif c == "Z":
            if current:
                subpaths.append(current)
            current = []
            x, y = start
            last_ctrl = None
        else:
            raise ValueError("unsupported SVG path command %r" % cmd)
    if current:
        subpaths.append(current)
    return subpaths


def render_mask(svg_text, size, padding=0.0):
    """Renders the icon's shape as an 'L' mask of size x size pixels.

    padding is a fraction of the size kept empty on each side.
    """
    vb = re.search(r'viewBox="([\d.\s-]+)"', svg_text)
    min_x, min_y, w, h = (float(v) for v in vb.group(1).split()) if vb else (0, 0, 512, 512)
    scale = size * (1 - 2 * padding) / max(w, h)
    off = size * padding
    mask = Image.new("L", (size, size), 0)
    for d in re.findall(r'<path[^>]*\sd="([^"]+)"', svg_text):
        for sub in parse_path(d):
            layer = Image.new("L", (size, size), 0)
            ImageDraw.Draw(layer).polygon([((px - min_x) * scale + off, (py - min_y) * scale + off) for px, py in sub], fill=255)
            mask = ImageChops.logical_xor(mask.convert("1"), layer.convert("1")).convert("L")
    return mask
