#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0024 Kotlin port
(features/TrueMotionCore.kt + the particles.json preset library).

Re-runs the Python originals (features/group-a) on the inputs
recorded in verify/golden_truemotion.json and compares against the
recorded outputs. This guards the numeric oracle the Kotlin
TrueMotionCoreTest embeds; it does NOT execute Kotlin (no JVM
locally -- Kotlin compile/JUnit are not-run until CI). Regenerate
the oracle with tools/gen_golden_truemotion.py only when the Python
original changes on purpose, and update the Kotlin test and the
host particles.json presets in the same change.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "features", "group-a"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import audio_anim as aa  # noqa: E402
import color_grade as cg  # noqa: E402
import particles as pt  # noqa: E402
from gen_golden_truemotion import host_preset  # noqa: E402

PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name}")


def close(a, b, tol=1e-12):
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    if isinstance(b, str):
        return a == b
    return abs(float(a) - float(b)) <= tol


def main():
    path = os.path.join(ROOT, "verify", "golden_truemotion.json")
    golden = json.load(open(path, encoding="utf-8"))

    check("s-curve samples match",
          close([cg.Curve.s_curve(0.35)(x / 10.0) for x in range(11)],
                golden["curve_s"]))
    points = [tuple(p) for p in golden["curve_points"]["points"]]
    check("monotone curve samples match",
          close([cg.Curve(points)(x / 10.0) for x in range(11)],
                golden["curve_points"]["samples"]))
    check("rgb curves / hue curve match",
          close(list(cg.RGBCurves(master=cg.Curve.s_curve(0.2),
                                  r=cg.Curve([(0, 0.05), (1, 0.95)]))
                     .apply((0.25, 0.5, 0.75))), golden["rgb_curves"])
          and close(list(cg.hue_curve_apply(
              (0.8, 0.3, 0.2),
              hue_vs_hue=[(0.0, 0.05), (0.5, -0.03), (1.0, 0.05)],
              hue_vs_sat=[(0.0, 1.2), (1.0, 1.2)],
              hue_vs_luma=[(0.0, 0.9), (1.0, 0.9)])), golden["hue_curve"]))
    check("wheel / lift-gamma-gain / white balance / qualifier match",
          close([list(cg.wheel_rgb(x, y)) for x, y in
                 [(0.5, 0.0), (0.0, 0.8), (-0.3, -0.4), (0.0, 0.0), (2.0, 0.0)]],
                golden["wheel_rgb"])
          and close(list(cg.lift_gamma_gain(
              (0.25, 0.5, 0.75), lift=(0.4, 0.1), gamma=(-0.2, 0.3),
              gain=(0.1, -0.5), lift_level=0.02, gamma_level=0.1,
              gain_level=-0.05, offset_level=0.01)),
              golden["lift_gamma_gain"])
          and close(list(cg.white_balance((0.4, 0.5, 0.6), 0.6, -0.4)),
                    golden["white_balance"])
          and close([cg.hsl_qualifier(px, hue_center=0.0, hue_width=0.08)
                     for px in [(0.9, 0.1, 0.1), (0.1, 0.9, 0.1),
                                (0.5, 0.5, 0.5)]],
                    golden["qualifier"]))
    recorded = golden["scopes"]
    scopes = cg.scopes([tuple(p) for p in recorded["pixels"]],
                       width=recorded["width"], bins=recorded["bins"])
    check("scopes counts match",
          scopes["histogram"] == recorded["histogram"]
          and scopes["waveform"] == recorded["waveform"]
          and scopes["parade"] == recorded["parade"]
          and scopes["vectorscope"] == recorded["vectorscope"])

    sr = 8000
    samples = [0.0] * (sr * 3)
    for beat in range(6):
        start = int(beat * 0.5 * sr)
        for n in range(400):
            samples[start + n] = (0.9 * math.exp(-n / 60.0)
                                  * math.sin(2 * math.pi * 120 * n / sr))
    onsets = aa.detect_onsets(samples, sr)
    check("envelope / band energy match",
          close([list(p) for p in aa.envelope(samples, sr)[::25]],
                golden["envelope"])
          and close([list(p) for p in aa.band_energy(samples, sr, 120.0)[::25]],
                    golden["band_energy"]))
    check("onsets / bpm match",
          close([list(p) for p in onsets], golden["onsets"])
          and close(aa.estimate_bpm(onsets), golden["bpm"]))
    curve_in = [(i * 0.01, abs(math.sin(i * 0.35)) ** 2) for i in range(120)]
    baked = aa.bake_keyframes(curve_in, out_min=100.0, out_max=118.0,
                              gate=0.25, gamma=1.4, smoothing_ms=30.0,
                              fps=30.0)
    check("baked keyframes match",
          close([[f, v] for f, v, _ in baked],
                [[f, v] for f, v, _ in golden["bake"]]))
    levels, peaks, state = aa.spectrum_bars([0.2, 0.9, 0.5, 0.0])
    levels2, peaks2, _ = aa.spectrum_bars([0.1, 0.3, 0.8, 0.4], state=state)
    check("spectrum bars match",
          close([levels, peaks], golden["spectrum"]["first"])
          and close([levels2, peaks2], golden["spectrum"]["second"]))
    check("force-field accel / collide match",
          close([list(pt.ForceField(kind, center=(100.0, 50.0),
                                    strength=200.0, radius=300.0)
                      .accel(160.0, 90.0, 10.0, -20.0, 0.7))
                 for kind in ("attractor", "repeller", "vortex",
                              "turbulence", "dragzone")],
                golden["force_accel"])
          and close(_collide("floor", (10.0, 1090.0, 30.0, 120.0)),
                    golden["collide_floor"])
          and close(_collide("walls", (-5.0, 2000.0, -80.0, 60.0)),
                    golden["collide_walls"]))
    check("particle preset host mapping matches",
          {name: host_preset(over) for name, over in pt.PRESETS.items()}
          == golden["particle_presets"]
          and len(golden["particle_presets"]) == 14)

    print(f"golden_truemotion_check: {PASS} pass, {FAIL} fail")
    return 1 if FAIL else 0


def _collide(kind, particle):
    class P:
        pass
    p = P()
    p.x, p.y, p.vx, p.vy = particle
    pt.ForceField(kind).collide(p)
    return [p.x, p.y, p.vx, p.vy]


if __name__ == "__main__":
    sys.exit(main())
