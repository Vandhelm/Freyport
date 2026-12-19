"""Generates the tileable water textures (plain Python + numpy, no Unreal).

  python Tools/LevelGen/water_textures.py <output dir>

Writes:
  T_Water_Normal.png    soft rolling ripples, tangent-space normal map
  T_Water_Caustics.png  bright interlaced light lines (voronoi cell edges)
Both tile seamlessly: the noise is built in the frequency domain and the
voronoi distances wrap around the borders.
"""
import os
import sys

import numpy as np
from PIL import Image

SIZE = 512
rng = np.random.default_rng(20261218)


def fft_noise(size, k_min, k_max, slope):
    """Periodic noise whose spectrum lives in the ring [k_min, k_max]."""
    k = np.fft.fftfreq(size) * size
    kx, ky = np.meshgrid(k, k)
    kr = np.hypot(kx, ky)
    amp = np.where((kr >= k_min) & (kr <= k_max), (kr + 1e-6) ** -slope, 0.0)
    phase = np.exp(2j * np.pi * rng.random((size, size)))
    h = np.real(np.fft.ifft2(amp * phase))
    return (h - h.mean()) / h.std()


def normal_map():
    h = fft_noise(SIZE, 3, 16, 1.5) + 0.2 * fft_noise(SIZE, 16, 40, 1.2)
    # crests a little sharper than troughs, like small wind ripples
    h = np.sign(h) * np.abs(h) ** 0.8
    strength = 6.0
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).round().astype(np.uint8), "RGB")


def caustics():
    cells = 9
    pts = rng.random((cells * cells, 2)) * SIZE
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    # warp the lookup so the cells are wobbly, not straight polygons
    wx = fft_noise(SIZE, 2, 6, 1.0) * 9.0
    wy = fft_noise(SIZE, 2, 6, 1.0) * 9.0
    x, y = x + wx, y + wy
    d1 = np.full((SIZE, SIZE), 1e9, np.float32)
    d2 = np.full((SIZE, SIZE), 1e9, np.float32)
    for px, py in pts:
        dx = np.abs(x - px)
        dy = np.abs(y - py)
        dx = np.minimum(dx, SIZE - dx)
        dy = np.minimum(dy, SIZE - dy)
        d = np.hypot(dx, dy)
        d2 = np.where(d < d1, d1, np.minimum(d2, d))
        d1 = np.minimum(d1, d)
    edge = d2 - d1                         # 0 on the cell borders
    lines = np.exp(-edge / 5.0)            # thin bright lines with a soft glow
    lines = lines ** 1.4
    lines = (lines - lines.min()) / (lines.max() - lines.min())
    return Image.fromarray((lines * 255).round().astype(np.uint8), "L")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    normal_map().save(os.path.join(out, "T_Water_Normal.png"))
    caustics().save(os.path.join(out, "T_Water_Caustics.png"))
    print("written to", out)


if __name__ == "__main__":
    main()
