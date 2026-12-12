#!/usr/bin/env python3
"""Generate the package textures used by the v2 plugins (deterministic, no external images).

    python3 tools/ccfx/assets.py          # writes tools/ccfx/assets/*.png (skips existing)
    python3 tools/ccfx/assets.py --force  # regenerate everything

Every texture is tileable (wrap: repeat) unless noted, stored as 8-bit PNG and read as "data".

  bluenoise_128.png  128x128 RGBA, four independent void-and-cluster blue-noise ranks (dither, jitter)
  grain_1024.png     1024x1024 RGBA, film grain plates: R/G/B dye layers (fine 35 mm), A coarse 16 mm
  dust_2048.png      2048x2048 RGBA, R dust specks, G hairs and fibres, B scratches, A soft stains
  paper_2048.png     2048x2048 RGBA, R fibre height, G mottling, B cold-press tooth, A canvas weave
  lensdirt_2048.png  2048x1152 RGBA (clamp), R smudges, G dust discs, B streak wipes, A fingerprints
"""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent / "assets"


def to8(a):
    return np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)


def norm01(a):
    a = a - a.min()
    return a / max(a.max(), 1e-12)


def fft_blur(a, sigma):
    """Toroidal gaussian blur via FFT."""
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def band_noise(rng, n, sigma_lo, sigma_hi=None):
    """Tileable noise containing scales between sigma_lo and sigma_hi px (difference of gaussians)."""
    w = rng.standard_normal((n, n))
    a = fft_blur(w, sigma_lo)
    if sigma_hi:
        a = a - fft_blur(w, sigma_hi)
    return a / (a.std() + 1e-12)


def fbm(rng, n, base_sigma, octaves, gain=0.55):
    acc = np.zeros((n, n))
    amp, s = 1.0, base_sigma
    for _ in range(octaves):
        acc += amp * band_noise(rng, n, s, s * 2.0)
        amp *= gain
        s *= 0.5
        if s < 0.5:
            break
    return acc / (acc.std() + 1e-12)


def gauss_rank(a):
    """Map to a uniform 0..1 distribution by rank (histogram equalisation)."""
    flat = a.ravel()
    r = np.empty(flat.size)
    r[np.argsort(flat, kind="stable")] = (np.arange(flat.size) + 0.5) / flat.size
    return r.reshape(a.shape)


# ---------------------------------------------------------------- blue noise
def void_and_cluster(n, seed, sigma=1.5):
    rng = np.random.default_rng(seed)
    yy, xx = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    dy = np.minimum(yy, n - yy)
    dx = np.minimum(xx, n - xx)
    K = np.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma))

    def add(E, y, x, s):
        E += s * np.roll(np.roll(K, y, 0), x, 1)

    total = n * n
    ones = int(total * 0.1)
    B = np.zeros((n, n), bool)
    idx = rng.choice(total, ones, replace=False)
    B.flat[idx] = True
    E = np.real(np.fft.ifft2(np.fft.fft2(B.astype(float)) * np.fft.fft2(K)))
    # relax the initial pattern
    for _ in range(total):
        e1 = np.where(B, E, -np.inf)
        c = np.unravel_index(np.argmax(e1), B.shape)
        B[c] = False
        add(E, c[0], c[1], -1.0)
        e0 = np.where(~B, E, np.inf)
        v = np.unravel_index(np.argmin(e0), B.shape)
        if v == c:
            B[c] = True
            add(E, c[0], c[1], 1.0)
            break
        B[v] = True
        add(E, v[0], v[1], 1.0)
    rank = np.zeros((n, n), np.int64)
    B0, E0 = B.copy(), E.copy()
    # phase 1: remove clusters
    Bp, Ep = B0.copy(), E0.copy()
    for r in range(ones - 1, -1, -1):
        e1 = np.where(Bp, Ep, -np.inf)
        c = np.unravel_index(np.argmax(e1), Bp.shape)
        Bp[c] = False
        add(Ep, c[0], c[1], -1.0)
        rank[c] = r
    # phase 2/3: fill voids
    Bp, Ep = B0.copy(), E0.copy()
    for r in range(ones, total):
        e0 = np.where(~Bp, Ep, np.inf)
        v = np.unravel_index(np.argmin(e0), Bp.shape)
        Bp[v] = True
        add(Ep, v[0], v[1], 1.0)
        rank[v] = r
    return (rank + 0.5) / total


def make_bluenoise():
    n = 128
    ch = [void_and_cluster(n, 100 + i) for i in range(4)]
    Image.fromarray(to8(np.stack(ch, -1)), "RGBA").save(OUT / "bluenoise_128.png", optimize=True)


# ---------------------------------------------------------------- film grain
def make_grain():
    n = 1024
    rng = np.random.default_rng(2026)
    shared = band_noise(rng, n, 0.55) * 0.6 + band_noise(rng, n, 1.1) * 0.4
    clump = np.exp(0.22 * fbm(rng, n, 24.0, 4))  # grain clumps: slow log-normal variation of grain strength
    chans = []
    for k, s in enumerate((0.6, 0.55, 0.75)):
        own = band_noise(rng, n, s) * 0.7 + band_noise(rng, n, s * 2.2) * 0.3
        g = (0.55 * shared + 0.75 * own) * clump
        g = g / g.std()
        chans.append(np.clip(0.5 + g * 0.16, 0, 1))
    coarse = band_noise(rng, n, 1.3) * 0.6 + band_noise(rng, n, 2.8) * 0.4
    coarse = coarse * np.exp(0.25 * fbm(rng, n, 30.0, 3))
    chans.append(np.clip(0.5 + coarse / coarse.std() * 0.16, 0, 1))
    Image.fromarray(to8(np.stack(chans, -1)), "RGBA").save(OUT / "grain_1024.png", optimize=True)


# ---------------------------------------------------------------- tileable drawing helpers
class TileCanvas:
    """Supersampled grayscale canvas that wraps shapes across the edges."""

    def __init__(self, n, ss=2, w=None):
        self.n, self.ss = n, ss
        self.w = w or n
        self.img = Image.new("L", (self.w * ss, n * ss), 0)
        self.d = ImageDraw.Draw(self.img)

    def _offsets(self, wrap):
        if not wrap:
            return [(0, 0)]
        return [(dx, dy) for dx in (-self.w, 0, self.w) for dy in (-self.n, 0, self.n)]

    def polygon(self, pts, fill, wrap=True):
        for dx, dy in self._offsets(wrap):
            self.d.polygon([((x + dx) * self.ss, (y + dy) * self.ss) for x, y in pts], fill=fill)

    def line(self, pts, width, fill, wrap=True):
        for dx, dy in self._offsets(wrap):
            self.d.line([((x + dx) * self.ss, (y + dy) * self.ss) for x, y in pts], fill=fill,
                        width=max(1, int(round(width * self.ss))), joint="curve")

    def ellipse(self, cx, cy, rx, ry, fill, wrap=True):
        for dx, dy in self._offsets(wrap):
            self.d.ellipse(((cx - rx + dx) * self.ss, (cy - ry + dy) * self.ss,
                            (cx + rx + dx) * self.ss, (cy + ry + dy) * self.ss), fill=fill)

    def array(self, blur=0.0):
        im = self.img.resize((self.w, self.n), Image.LANCZOS)
        a = np.asarray(im).astype(np.float64) / 255.0
        if blur > 0:
            a = fft_blur(a, blur) if self.w == self.n else np.asarray(
                im.filter(ImageFilter.GaussianBlur(blur))).astype(np.float64) / 255.0
        return a


def blob(rng, cx, cy, r, irregular=0.35, pts=24):
    ph = rng.uniform(0, 2 * math.pi, 3)
    out = []
    for i in range(pts):
        t = 2 * math.pi * i / pts
        rr = r * (1 + irregular * (0.5 * math.sin(2 * t + ph[0]) + 0.3 * math.sin(3 * t + ph[1])
                                   + 0.2 * math.sin(5 * t + ph[2])) + irregular * 0.3 * rng.uniform(-1, 1))
        out.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
    return out


def random_walk(rng, x, y, length, step, curl):
    ang = rng.uniform(0, 2 * math.pi)
    turn = 0.0
    pts = [(x, y)]
    for _ in range(int(length / step)):
        turn = turn * 0.9 + rng.normal(0, curl)
        ang += turn
        x += math.cos(ang) * step
        y += math.sin(ang) * step
        pts.append((x, y))
    return pts


# ---------------------------------------------------------------- dust / hair / scratches
def make_dust():
    n = 2048
    rng = np.random.default_rng(77)
    # R: dust specks, mostly tiny, a few large
    c = TileCanvas(n)
    for _ in range(2600):
        r = 0.6 + rng.pareto(2.2) * 0.9
        r = min(r, 9.0)
        x, y = rng.uniform(0, n, 2)
        c.polygon(blob(rng, x, y, r, 0.45, 16 if r < 3 else 28), int(150 + rng.uniform(0, 105)))
    for _ in range(60):  # clumps of grit
        x, y = rng.uniform(0, n, 2)
        for _ in range(int(rng.integers(3, 9))):
            ox, oy = rng.normal(0, 4, 2)
            c.polygon(blob(rng, x + ox, y + oy, rng.uniform(0.6, 2.2), 0.5, 12), int(rng.uniform(140, 255)))
    R = c.array()
    # G: hairs and fibres
    c = TileCanvas(n)
    for _ in range(140):
        x, y = rng.uniform(0, n, 2)
        L = rng.uniform(40, 420)
        pts = random_walk(rng, x, y, L, 2.0, rng.uniform(0.01, 0.06))
        c.line(pts, rng.uniform(0.7, 2.2), int(rng.uniform(150, 255)))
    for _ in range(500):  # short lint
        x, y = rng.uniform(0, n, 2)
        pts = random_walk(rng, x, y, rng.uniform(6, 40), 1.5, 0.2)
        c.line(pts, rng.uniform(0.6, 1.2), int(rng.uniform(100, 220)))
    G = c.array()
    # B: vertical scratches (film running through the gate) with varying strength along y
    c = TileCanvas(n)
    for _ in range(46):
        x = rng.uniform(0, n)
        y0 = rng.uniform(0, n)
        L = rng.uniform(200, 2048)
        pts, xx = [], x
        for k in range(int(L / 8)):
            xx += rng.normal(0, 0.15)
            pts.append((xx, y0 + k * 8))
        c.line(pts, rng.uniform(0.6, 1.8), int(rng.uniform(120, 255)))
    for _ in range(30):  # diagonal nicks
        x, y = rng.uniform(0, n, 2)
        a = rng.uniform(0, math.pi)
        L = rng.uniform(10, 90)
        c.line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], rng.uniform(0.6, 1.4), int(rng.uniform(120, 230)))
    B = c.array()
    B *= 0.55 + 0.45 * norm01(fbm(rng, n, 60.0, 3))
    # A: soft stains / water marks
    c = TileCanvas(n, ss=1)
    for _ in range(70):
        x, y = rng.uniform(0, n, 2)
        c.polygon(blob(rng, x, y, rng.uniform(12, 70), 0.5, 40), int(rng.uniform(60, 200)))
    A = c.array(blur=6.0)
    ring = np.abs(np.gradient(fft_blur(A, 2.0))[0]) + np.abs(np.gradient(fft_blur(A, 2.0))[1])
    A = np.clip(A * 0.7 + norm01(ring) * 0.8, 0, 1)
    Image.fromarray(to8(np.stack([R, G, B, A], -1)), "RGBA").save(OUT / "dust_2048.png", optimize=True)


# ---------------------------------------------------------------- paper / canvas
def make_paper():
    n = 2048
    rng = np.random.default_rng(31)
    # R: fibre height: fine fbm plus long thin fibres
    base = fbm(rng, n, 3.0, 5)
    c = TileCanvas(n)
    for _ in range(9000):
        x, y = rng.uniform(0, n, 2)
        pts = random_walk(rng, x, y, rng.uniform(8, 60), 2.0, 0.08)
        c.line(pts, rng.uniform(0.5, 1.4), int(rng.uniform(40, 140)))
    fib = c.array(blur=0.6)
    R = norm01(gauss_rank(base) * 0.45 + fib * 1.1)
    # G: mottling (cloudy density variation)
    G = gauss_rank(fbm(rng, n, 64.0, 5, 0.6))
    # B: cold-press tooth: smoothed cellular bumps
    pts = rng.uniform(0, n, (9000, 2))
    yy, xx = np.mgrid[0:n:4, 0:n:4]
    from scipy.spatial import cKDTree
    tree = cKDTree(pts, boxsize=n)
    d, _ = tree.query(np.stack([yy.ravel() % n, xx.ravel() % n], -1), k=2)
    cell = (d[:, 1] - d[:, 0]).reshape(yy.shape)
    cell = np.asarray(Image.fromarray(to8(norm01(cell))).resize((n, n), Image.BICUBIC)).astype(float) / 255
    B = norm01(fft_blur(cell, 1.5) * 0.8 + band_noise(rng, n, 1.2) * 0.04)
    # A: canvas weave (period 16 px, both directions, slightly irregular threads)
    y, x = np.mgrid[0:n, 0:n].astype(float)
    jx = fft_blur(rng.standard_normal((n, n)), 30.0)
    jx = jx / jx.std() * 1.2
    per = 16.0
    u = (x + jx) / per * 2 * math.pi
    v = (y - jx) / per * 2 * math.pi
    warp = np.sin(u) * 0.5 + 0.5
    weft = np.sin(v) * 0.5 + 0.5
    over = (np.floor((x + jx) / per) + np.floor((y - jx) / per)) % 2
    weave = np.where(over > 0, warp ** 0.6 * (0.6 + 0.4 * weft), weft ** 0.6 * (0.6 + 0.4 * warp))
    weave = weave * (0.85 + 0.15 * norm01(band_noise(rng, n, 1.0)))
    A = norm01(weave)
    Image.fromarray(to8(np.stack([R, G, B, A], -1)), "RGBA").save(OUT / "paper_2048.png", optimize=True)


# ---------------------------------------------------------------- lens dirt
def make_lensdirt():
    w, h = 2048, 1152
    rng = np.random.default_rng(55)
    # R: smudges, soft irregular patches
    c = TileCanvas(h, ss=1, w=w)
    for _ in range(45):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        c.polygon(blob(rng, x, y, rng.uniform(40, 220), 0.6, 48), int(rng.uniform(30, 120)), wrap=False)
    Rr = np.asarray(c.img.filter(ImageFilter.GaussianBlur(28))).astype(float) / 255
    # G: dust discs (out-of-focus specks become soft rings/discs)
    c = TileCanvas(h, ss=2, w=w)
    for _ in range(420):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        r = 2 + rng.pareto(1.8) * 5
        r = min(r, 45)
        v = rng.uniform(40, 200)
        c.ellipse(x, y, r, r, int(v), wrap=False)
        if r > 4:
            c.ellipse(x, y, r * 0.86, r * 0.86, int(v * rng.uniform(0.35, 0.7)), wrap=False)
    Gg = np.asarray(c.img.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.6))).astype(float) / 255
    # B: wipe streaks (curved arcs)
    c = TileCanvas(h, ss=1, w=w)
    for _ in range(36):
        cx, cy = rng.uniform(-200, w + 200), rng.uniform(-200, h + 200)
        r = rng.uniform(150, 700)
        a0 = rng.uniform(0, 2 * math.pi)
        span = rng.uniform(0.3, 1.2)
        pts = [(cx + r * math.cos(a0 + span * t / 40), cy + r * math.sin(a0 + span * t / 40)) for t in range(41)]
        c.line(pts, rng.uniform(3, 14), int(rng.uniform(30, 110)), wrap=False)
    Bb = np.asarray(c.img.filter(ImageFilter.GaussianBlur(5))).astype(float) / 255
    # A: fingerprints (concentric ridges in elliptic patches)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    Aa = np.zeros((h, w))
    pert = fft_blur(rng.standard_normal((h, w)), 14.0)
    pert /= pert.std()
    breaks = fft_blur(rng.standard_normal((h, w)), 2.5)
    breaks /= breaks.std()
    for _ in range(7):
        cx, cy = rng.uniform(150, w - 150), rng.uniform(150, h - 150)
        rx, ry = rng.uniform(70, 140), rng.uniform(90, 170)
        ang = rng.uniform(0, math.pi)
        ca, sa = math.cos(ang), math.sin(ang)
        dx, dy = xx - cx, yy - cy
        u = (dx * ca + dy * sa) / rx
        v = (-dx * sa + dy * ca) / ry
        rr = np.sqrt(u * u + v * v)
        ph = np.arctan2(v, u)
        ridges = 0.5 + 0.5 * np.sin(rr * 2 * math.pi * 13 + 1.6 * np.sin(ph * 2 + rr * 3) + 2.5 * pert)
        env = np.clip(1 - rr, 0, 1) ** 0.7 * np.clip(0.6 + breaks, 0, 1)
        Aa = np.maximum(Aa, ridges * env * rng.uniform(0.4, 0.9))
    Aa = np.asarray(Image.fromarray(to8(Aa)).filter(ImageFilter.GaussianBlur(1.2))).astype(float) / 255
    Image.fromarray(to8(np.stack([Rr, Gg, Bb, Aa], -1)), "RGBA").save(OUT / "lensdirt_2048.png", optimize=True)


ASSETS = {
    "bluenoise_128.png": make_bluenoise,
    "grain_1024.png": make_grain,
    "dust_2048.png": make_dust,
    "paper_2048.png": make_paper,
    "lensdirt_2048.png": make_lensdirt,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    for name, fn in ASSETS.items():
        if args.only and name not in args.only.split(","):
            continue
        if (OUT / name).exists() and not args.force:
            continue
        print("generating", name, flush=True)
        fn()
        print("  ", (OUT / name).stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
