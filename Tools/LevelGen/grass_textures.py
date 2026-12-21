"""Generates the tileable grass textures (plain Python + numpy, no Unreal).

  python Tools/LevelGen/grass_textures.py <output dir>

Writes:
  T_Grass_Noise.png   R: broad patches, G: medium clumps, B: fine speckle
  T_Grass_Clover.png  painted clover clumps with scalloped edges (R: shading,
                      0 = dark rim between clumps, 1 = sunlit leaf top)
Everything wraps around the borders so the textures tile seamlessly.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

rng = np.random.default_rng(20261219)


def fft_noise(size, k_min, k_max, slope):
    k = np.fft.fftfreq(size) * size
    kx, ky = np.meshgrid(k, k)
    kr = np.hypot(kx, ky)
    amp = np.where((kr >= k_min) & (kr <= k_max), (kr + 1e-6) ** -slope, 0.0)
    phase = np.exp(2j * np.pi * rng.random((size, size)))
    h = np.real(np.fft.ifft2(amp * phase))
    h = (h - h.mean()) / h.std()
    return np.clip(h * 0.22 + 0.5, 0.0, 1.0)


def noise(size=256):
    r = fft_noise(size, 1, 4, 1.2)
    g = fft_noise(size, 4, 14, 1.2)
    b = fft_noise(size, 20, 60, 0.5)
    rgb = np.stack([r, g, b], axis=-1)
    return Image.fromarray((rgb * 255).round().astype(np.uint8), "RGB")


def clover(size=512, clumps=560):
    """Overlapping clumps of round leaflets, painted from back to front.

    Each clump has its own flat tone; its leaflets get a soft light top and a
    dark rim on their lower edge, so the clumps read as stacked, scalloped
    leaves like the painted lawns of cosy games. Covers the whole tile.
    """
    img = np.full((size, size), 0.38, np.float32)
    items = []
    for _ in range(clumps):
        cx, cy = rng.random(2) * size
        r = rng.uniform(14, 26)
        tone = rng.uniform(0.62, 1.0)
        for _ in range(rng.integers(3, 6)):
            a = rng.uniform(0, 2 * np.pi)
            d = rng.uniform(0.25, 0.6) * r
            items.append((cx + np.cos(a) * d, cy + np.sin(a) * d,
                          r * rng.uniform(0.45, 0.65), tone))
    items.sort(key=lambda it: it[1])          # les feuilles du bas recouvrent celles du haut
    for x0, y0, rr, tone in items:
        R = int(rr) + 2
        xs = np.arange(int(x0) - R, int(x0) + R + 1)
        ys = np.arange(int(y0) - R, int(y0) + R + 1)
        dx = (xs - x0)[None, :]
        dy = (ys - y0)[:, None]
        d = np.hypot(dx, dy) / rr
        inside = d < 1.0
        light = 0.82 + 0.18 * np.clip(-dy / rr, -1, 1)          # haut un peu plus clair
        rim = np.clip((d - 0.72) / 0.28, 0, 1) * np.clip(dy / rr + 0.45, 0, 1)
        val = tone * light * (1 - 0.7 * rim)
        idx = np.ix_(ys % size, xs % size)
        img[idx] = np.where(inside, val, img[idx])
    img = np.clip(img, 0, 1)
    out = Image.fromarray((img * 255).astype(np.uint8), "L")
    tiled = Image.new("L", (size * 3, size * 3))
    for i in range(3):
        for j in range(3):
            tiled.paste(out, (i * size, j * size))
    tiled = tiled.filter(ImageFilter.GaussianBlur(0.7))
    return tiled.crop((size, size, size * 2, size * 2))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    noise().save(os.path.join(out, "T_Grass_Noise.png"))
    clover().save(os.path.join(out, "T_Grass_Clover.png"))
    print("written to", out)


if __name__ == "__main__":
    main()
