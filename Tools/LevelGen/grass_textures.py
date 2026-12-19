"""Generates the tileable grass textures (plain Python + numpy, no Unreal).

  python Tools/LevelGen/grass_textures.py <output dir>

Writes:
  T_Grass_Blades.png  hundreds of short painted blade strokes (grey, 0.5 = neutral)
  T_Grass_Noise.png   R: broad patches, G: medium clumps, B: fine speckle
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


def blades(size=512, count=5200):
    img = np.full((size, size), 0.5, np.float32)
    weight = np.zeros((size, size), np.float32)
    for _ in range(count):
        x0, y0 = rng.random(2) * size
        length = rng.uniform(7, 20)
        # surtout "debout" dans l'image, comme des brins vus d'en haut couches par le vent
        ang = rng.normal(-np.pi / 2 + 0.35, 0.45)
        value = rng.choice([rng.uniform(0.15, 0.4), rng.uniform(0.62, 0.95)], p=[0.45, 0.55])
        steps = int(length * 2)
        for i in range(steps):
            t = i / steps
            px = int(x0 + np.cos(ang) * length * t) % size
            py = int(y0 + np.sin(ang) * length * t) % size
            w = 1.0 - t * 0.6                      # le brin s'affine vers la pointe
            img[py, px] += (value - 0.5) * w
            weight[py, px] += 1
            if t < 0.5:                            # base plus epaisse
                img[py, (px + 1) % size] += (value - 0.5) * w * 0.6
    img = np.clip(img, 0, 1)
    out = Image.fromarray((img * 255).astype(np.uint8), "L")
    # flou leger, en tuilant pour garder les bords raccord
    tiled = Image.new("L", (size * 3, size * 3))
    for i in range(3):
        for j in range(3):
            tiled.paste(out, (i * size, j * size))
    tiled = tiled.filter(ImageFilter.GaussianBlur(0.7))
    return tiled.crop((size, size, size * 2, size * 2))


def noise(size=256):
    r = fft_noise(size, 1, 4, 1.2)
    g = fft_noise(size, 4, 14, 1.2)
    b = fft_noise(size, 20, 60, 0.5)
    rgb = np.stack([r, g, b], axis=-1)
    return Image.fromarray((rgb * 255).round().astype(np.uint8), "RGB")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    blades().save(os.path.join(out, "T_Grass_Blades.png"))
    noise().save(os.path.join(out, "T_Grass_Noise.png"))
    print("written to", out)


if __name__ == "__main__":
    main()
