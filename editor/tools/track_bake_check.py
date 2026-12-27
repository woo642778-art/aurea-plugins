#!/usr/bin/env python3
"""Offline numeric check for the tracking bake math (batch 3).

The shipped implementation is Kotlin
(shared/kotlin/app/absentmotion/editor/TrackBake.kt in host patch
0005-tracking.patch); there is no Kotlin toolchain in this environment,
so this script re-implements the same formulas independently and
verifies them on synthetic tracks with known ground truth. The in-tree
Kotlin version of these checks is TrackBakeTest.kt, run by CI. A pass
here verifies the mathematics, not the Kotlin compilation.

Usage: python3 tools/track_bake_check.py
Exit 0 = all checks pass.
"""
import math
import sys

FAILURES = []


def check(name, condition, detail=""):
    print(f"{'PASS' if condition else 'FAIL'} {name} {detail}")
    if not condition:
        FAILURES.append(name)


def near(a, b, tol):
    return abs(a - b) <= tol


# --- similarityBetween (least squares, TrackBake.kt) -------------------
def similarity_between(frm, to):
    n = min(len(frm), len(to))
    if n == 1:
        return (1.0, 0.0, to[0][0] - frm[0][0], to[0][1] - frm[0][1])
    fx = sum(p[0] for p in frm[:n]) / n
    fy = sum(p[1] for p in frm[:n]) / n
    tx = sum(p[0] for p in to[:n]) / n
    ty = sum(p[1] for p in to[:n]) / n
    cross = dot = norm = 0.0
    for i in range(n):
        ax, ay = frm[i][0] - fx, frm[i][1] - fy
        bx, by = to[i][0] - tx, to[i][1] - ty
        cross += ax * by - ay * bx
        dot += ax * bx + ay * by
        norm += ax * ax + ay * ay
    a, b = dot / norm, cross / norm
    return (a, b, tx - (a * fx - b * fy), ty - (b * fx + a * fy))


def sim_map(s, p):
    a, b, tx, ty = s
    return (a * p[0] - b * p[1] + tx, b * p[0] + a * p[1] + ty)


r = math.radians(30.0)
seed = [(100, 100), (300, 100), (300, 300), (100, 300)]
moved = [(1.5 * (x * math.cos(r) - y * math.sin(r)) + 40,
          1.5 * (x * math.sin(r) + y * math.cos(r)) - 25) for x, y in seed]
s = similarity_between(seed, moved)
check("similarity rotation", near(math.degrees(math.atan2(s[1], s[0])), 30.0, 1e-9),
      f"deg={math.degrees(math.atan2(s[1], s[0])):.6f}")
check("similarity scale", near(math.hypot(s[0], s[1]), 1.5, 1e-12),
      f"scale={math.hypot(s[0], s[1]):.9f}")
err = max(math.hypot(sim_map(s, a)[0] - b[0], sim_map(s, a)[1] - b[1])
          for a, b in zip(seed, moved))
check("similarity reprojection", err < 1e-9, f"max err={err:.3g}px")

# noisy points: least squares must beat the 2-point fit
noise = [(0.8, -0.5), (-0.6, 0.9), (0.4, 0.7), (-0.9, -0.3)]
noisy = [(m[0] + noise[i][0], m[1] + noise[i][1]) for i, m in enumerate(moved)]
lsq = similarity_between(seed, noisy)
two = similarity_between(seed[:2], noisy[:2])
rms = lambda sim: math.sqrt(sum(
    (sim_map(sim, a)[0] - b[0]) ** 2 + (sim_map(sim, a)[1] - b[1]) ** 2
    for a, b in zip(seed, noisy)) / 4)
check("similarity LSQ beats 2-point under noise", rms(lsq) < rms(two),
      f"rms lsq={rms(lsq):.4f} 2pt={rms(two):.4f}")

# --- repaired(): confidence gating + interpolation --------------------
def repaired(samples, min_conf=0.6):
    good = [s for s in samples if not s[3] and s[1] >= min_conf]
    if len(good) < 2:
        return good
    out, gi = [], 0
    for s in samples:
        if s[0] < good[0][0] or s[0] > good[-1][0]:
            continue
        while gi + 1 < len(good) and good[gi + 1][0] <= s[0]:
            gi += 1
        a = good[gi]
        if a[0] == s[0]:
            out.append(a)
            continue
        b = good[gi + 1]
        u = (s[0] - a[0]) / (b[0] - a[0])
        pts = [(a[2][i][0] + (b[2][i][0] - a[2][i][0]) * u,
                a[2][i][1] + (b[2][i][1] - a[2][i][1]) * u)
               for i in range(min(len(a[2]), len(b[2])))]
        out.append((s[0], min(a[1], b[1]), pts, False))
    return out


samples = [(0, 0.9, [(0, 0)], False), (1, 0.2, [(999, 999)], False),
           (2, 0.9, [(20, 10)], False), (3, 0.1, [(999, 999)], True)]
rep = repaired(samples)
check("repair frames", [x[0] for x in rep] == [0, 1, 2], str([x[0] for x in rep]))
check("repair interpolation", rep[1][2][0] == (10.0, 5.0), str(rep[1][2][0]))

# --- homography (DLT) ---------------------------------------------------
def solve(matrix, rhs):
    n = len(rhs)
    a = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(a[row][col]))
        if abs(a[pivot][col]) < 1e-12:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        for row in range(n):
            if row == col:
                continue
            f = a[row][col] / a[col][col]
            for j in range(col, n + 1):
                a[row][j] -= f * a[col][j]
    return [a[i][n] / a[i][i] for i in range(n)]


def homography(frm, to):
    a, rhs = [], []
    for (x, y), (u, v) in zip(frm, to):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); rhs.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); rhs.append(v)
    h = solve(a, rhs)
    return h + [1.0] if h else None


def apply_h(h, p):
    w = h[6] * p[0] + h[7] * p[1] + h[8]
    return ((h[0] * p[0] + h[1] * p[1] + h[2]) / w,
            (h[3] * p[0] + h[4] * p[1] + h[5]) / w)


frm = [(0, 0), (100, 0), (100, 100), (0, 100)]
to = [(10, 20), (130, 5), (120, 140), (0, 110)]
h = homography(frm, to)
err = max(math.hypot(apply_h(h, a)[0] - b[0], apply_h(h, a)[1] - b[1])
          for a, b in zip(frm, to))
check("homography reprojection", err < 1e-9, f"max err={err:.3g}px")
centre = apply_h(h, (50, 50))
check("homography centre inside quad",
      0 < centre[0] < 130 and 0 < centre[1] < 140, str(centre))
check("homography degenerate rejected",
      homography([(0, 0)] * 4, to) is None)

# --- stabilize: smoothing + inverse fix + cover zoom --------------------
def smooth_path(raw, sigma):
    reach = max(1, math.ceil(3 * sigma))
    kernel = [math.exp(-((k) ** 2) / (2 * sigma * sigma))
              for k in range(-reach, reach + 1)]
    out = []
    for i in range(len(raw)):
        acc, total = [0.0] * 3, 0.0
        for ki, k in enumerate(range(-reach, reach + 1)):
            j = min(max(i + k, 0), len(raw) - 1)
            total += kernel[ki]
            for c in range(3):
                acc[c] += kernel[ki] * raw[j][c]
        out.append([v / total for v in acc])
    return out


def steady_fix(shaky, smooth):
    turn = smooth[2] - shaky[2]
    c, sn = math.cos(turn), math.sin(turn)
    return [smooth[0] - (c * shaky[0] - sn * shaky[1]),
            smooth[1] - (sn * shaky[0] + c * shaky[1]), turn]


def steady_zoom(fix, aspect):
    c, sn = math.cos(fix[2]), math.sin(fix[2])

    def covered(z):
        for sx in (-0.5, 0.5):
            for sy in (-0.5 * aspect, 0.5 * aspect):
                ax, ay = sx / z - fix[0], sy / z - fix[1]
                if abs(c * ax + sn * ay) > 0.5 + 1e-5:
                    return False
                if abs(-sn * ax + c * ay) > 0.5 * aspect + 1e-5:
                    return False
        return True

    if covered(1.0):
        return 1.0
    lo, hi = 1.0, 4.0
    if not covered(hi):
        return hi
    for _ in range(24):
        mid = (lo + hi) / 2
        if covered(mid):
            hi = mid
        else:
            lo = mid
    return hi


raw = [[0.01 * math.sin(f * 0.9), 0.008 * math.cos(f * 0.7),
        0.01 * math.sin(f * 0.5)] for f in range(31)]
smooth = smooth_path(raw, 6.0)
fixes = [steady_fix(raw[i], smooth[i]) for i in range(len(raw))]
# residual shake after fix: shaky + fix should track the smooth path
resid = []
for i in range(len(raw)):
    turn = fixes[i][2]
    c, sn = math.cos(turn), math.sin(turn)
    x = c * raw[i][0] - sn * raw[i][1] + fixes[i][0]
    y = sn * raw[i][0] + c * raw[i][1] + fixes[i][1]
    resid.append(math.hypot(x - smooth[i][0], y - smooth[i][1]))
check("stabilize fix lands on smooth path", max(resid) < 1e-9,
      f"max resid={max(resid):.3g}")
shake_amp = max(math.hypot(p[0], p[1]) for p in raw)
smooth_amp = max(math.hypot(p[0], p[1]) for p in smooth)
check("stabilize smoothing reduces amplitude", smooth_amp < shake_amp * 0.5,
      f"raw={shake_amp:.5f} smooth={smooth_amp:.5f}")
zoom = min(max(steady_zoom(f, 1080 / 1920) for f in fixes), 1.6)
check("stabilize zoom covers", 1.0 < zoom <= 1.6, f"zoom={zoom:.4f}")
check("stabilize zero fix needs no zoom", steady_zoom([0, 0, 0], 0.5625) == 1.0)

# --- corner-pin bake through a comp transform ---------------------------
# media quad tracked, comp transform = scale 0.5 + translate (10, 20)
def to_scene(p):
    return (p[0] * 0.5 + 10, p[1] * 0.5 + 20)


corners = [to_scene(p) for p in [(200, 100), (600, 100), (600, 400), (200, 400)]]
check("corner-pin comp conversion",
      corners == [(110.0, 70.0), (310.0, 70.0), (310.0, 220.0), (110.0, 220.0)],
      str(corners))

print(f"\n{len(FAILURES)} failure(s)" if FAILURES else "\nall checks passed")
sys.exit(1 if FAILURES else 0)
