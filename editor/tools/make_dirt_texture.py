#!/usr/bin/env python3
"""Procedural lens-dirt texture for the editor host (batch 1 remainder).

Original work for aurea-plugins editor (2026-12-27). Generates a tileable
grayscale dirt map from scratch (periodic value noise + wrapped blotches,
speckles and scratches, fixed seed) for Optical Flares' `dirtTex` package
texture. No vendor/original texture is copied or traced; the shader only
reads the red channel as a reveal mask near the flare source, so the map
is mostly dark with soft bright deposits.

Tileability matters: the manifest declares wrap=repeat and the shader
samples fract(uv), so every component is periodic on the canvas.

Usage: make_dirt_texture.py [out.png] [--size 512] [--seed 20261227]
"""
import argparse

import numpy as np
from PIL import Image


def periodic_noise(rng, size, cells):
    """Value noise on a wrapping lattice, bilinear with smoothstep."""
    lattice = rng.random((cells, cells)).astype(np.float32)
    pos = np.arange(size, dtype=np.float32) / size * cells
    i0 = np.floor(pos).astype(int) % cells
    i1 = (i0 + 1) % cells
    f = pos - np.floor(pos)
    u = f * f * (3 - 2 * f)
    # rows then columns
    rows = lattice[i0] * (1 - u)[:, None] + lattice[i1] * u[:, None]
    return rows[:, i0] * (1 - u)[None, :] + rows[:, i1] * u[None, :]


def wrapped_gaussians(rng, size, count, r_lo, r_hi, amp_lo, amp_hi):
    """Soft deposits stamped with wrap-around so the map tiles."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    out = np.zeros((size, size), dtype=np.float32)
    for _ in range(count):
        cx, cy = rng.random(2) * size
        r = rng.uniform(r_lo, r_hi)
        amp = rng.uniform(amp_lo, amp_hi)
        # distance on the torus
        dx = np.abs(xx - cx)
        dx = np.minimum(dx, size - dx)
        dy = np.abs(yy - cy)
        dy = np.minimum(dy, size - dy)
        out += amp * np.exp(-(dx * dx + dy * dy) / (2 * r * r))
    return out


def wrapped_scratches(rng, size, count):
    """Faint thin arcs/lines, stamped at all 9 tile offsets."""
    img = np.zeros((size, size), dtype=np.float32)
    for _ in range(count):
        x0, y0 = rng.random(2) * size
        ang = rng.uniform(0, np.pi)
        length = rng.uniform(0.15, 0.55) * size
        curve = rng.uniform(-0.6, 0.6)
        amp = rng.uniform(0.05, 0.22)
        steps = int(length * 2)
        t = np.linspace(-0.5, 0.5, steps)
        xs = x0 + np.cos(ang) * t * length - np.sin(ang) * curve * (t * length) ** 2 / size
        ys = y0 + np.sin(ang) * t * length + np.cos(ang) * curve * (t * length) ** 2 / size
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                xi = np.round(xs + ox).astype(int)
                yi = np.round(ys + oy).astype(int)
                ok = (xi >= 0) & (xi < size) & (yi >= 0) & (yi < size)
                np.add.at(img, (yi[ok], xi[ok]), amp * 0.35)
    # soften by 3x3 wrap blur, twice
    for _ in range(2):
        img = (img + np.roll(img, 1, 0) + np.roll(img, -1, 0)
               + np.roll(img, 1, 1) + np.roll(img, -1, 1)) / 5.0
    return img


def make(size=512, seed=20261227):
    rng = np.random.default_rng(seed)
    # broad uneven film: low-frequency periodic noise, kept dark
    film = (0.55 * periodic_noise(rng, size, 4)
            + 0.30 * periodic_noise(rng, size, 8)
            + 0.15 * periodic_noise(rng, size, 16))
    film = np.clip((film - 0.32) / 0.55, 0, 1) ** 1.6
    dirt = 0.16 * film
    # soft smudge deposits (large, faint) and dust spots (small, brighter)
    dirt += wrapped_gaussians(rng, size, 90, size * 0.03, size * 0.10, 0.03, 0.13)
    dirt += wrapped_gaussians(rng, size, 260, size * 0.004, size * 0.02, 0.10, 0.55)
    dirt += wrapped_gaussians(rng, size, 900, 0.7, 2.2, 0.15, 0.7)
    dirt += wrapped_scratches(rng, size, 26)
    # fine grain so large reveals do not look airbrushed
    dirt += 0.05 * periodic_noise(rng, size, 128)
    dirt = np.clip(dirt, 0, 1)
    return dirt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="editor/assets/optical-flares-dirt.png")
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--seed", type=int, default=20261227)
    args = ap.parse_args()
    dirt = make(args.size, args.seed)
    # tile check: opposite edges must match under wrap sampling of the
    # periodic components (gaussians/scratches are torus-stamped).
    edge = max(float(np.abs(dirt[:, 0] - dirt[:, -1]).max()),
               float(np.abs(dirt[0, :] - dirt[-1, :]).max()))
    Image.fromarray((dirt * 255 + 0.5).astype(np.uint8), mode="L").save(
        args.out, optimize=True)
    print(f"{args.out}: {args.size}x{args.size} mean={dirt.mean():.4f} "
          f"p50={np.median(dirt):.4f} p95={np.percentile(dirt, 95):.4f} "
          f"max={dirt.max():.4f} edgeJump={edge:.4f}")


if __name__ == "__main__":
    main()
