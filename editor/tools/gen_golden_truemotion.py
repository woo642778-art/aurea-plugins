#!/usr/bin/env python3
"""Generate verify/golden_truemotion.json from the Python originals
(features/group-a: color_grade, audio_anim, particles).

The Kotlin port is shared/kotlin/app/absentmotion/features/
TrueMotionCore.kt (patch 0024); TrueMotionCoreTest embeds these
vectors. Regenerate only when the Python original changes on
purpose, and update the Kotlin test in the same change.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "features", "group-a"))

import audio_anim as aa  # noqa: E402
import color_grade as cg  # noqa: E402
import particles as pt  # noqa: E402

# Host particle-param mapping for the preset library (patch 0024
# adds these to assets/effects/particles.json, where the existing
# presets menu applies them).
EMISSION = {"continuous": 0, "burst": 1, "beats": 2}
EMITTER = {"point": 0, "line": 1, "area": 2, "outline": 3}
FIELD = {
    "direction_deg": "direction", "spread_deg": "spread",
    "life_variation": "lifeVariation", "speed_variation": "speedVariation",
    "size_variation": "sizeVariation", "end_size": "endSize",
    "fade_in": "fadeIn", "fade_out": "fadeOut",
    "swirl_speed": "swirlSpeed", "emitter_size": "emitterSize",
    "beat_every": "beats",
}


def host_preset(overrides):
    out = {}
    for key, value in overrides.items():
        if key == "kind":
            out["kind"] = pt.KINDS.index(value)
        elif key == "emission":
            out["emission"] = EMISSION[value]
        elif key == "emitter":
            out["emitter"] = EMITTER[value]
        elif key in ("color", "color2"):
            out[key] = "#%02x%02x%02x" % tuple(
                round(max(0.0, min(1.0, v)) * 255) for v in value)
        else:
            out[FIELD.get(key, key)] = value
    if "color" in out and "color2" in out:
        out["colorMode"] = 2
    return out


def main():
    sr = 8000
    # 120 BPM click train: short decaying bursts every 0.5 s.
    samples = [0.0] * (sr * 3)
    for beat in range(6):
        start = int(beat * 0.5 * sr)
        for n in range(400):
            samples[start + n] = 0.9 * math.exp(-n / 60.0) * math.sin(2 * math.pi * 120 * n / sr)
    onsets = aa.detect_onsets(samples, sr)
    curve_in = [(i * 0.01, abs(math.sin(i * 0.35)) ** 2) for i in range(120)]
    pixels = [(i / 15.0, (15 - i) / 15.0, (i % 5) / 4.0) for i in range(16)]
    scopes = cg.scopes(pixels, width=4, bins=8)
    levels, peaks, state = aa.spectrum_bars([0.2, 0.9, 0.5, 0.0])
    levels2, peaks2, _ = aa.spectrum_bars([0.1, 0.3, 0.8, 0.4], state=state)
    golden = {
        "curve_s": [cg.Curve.s_curve(0.35)(x / 10.0) for x in range(11)],
        "curve_points": {
            "points": [[0, 0], [0.3, 0.55], [0.7, 0.45], [1, 1]],
            "samples": [cg.Curve([(0, 0), (0.3, 0.55), (0.7, 0.45), (1, 1)])(x / 10.0)
                        for x in range(11)],
        },
        "rgb_curves": list(cg.RGBCurves(
            master=cg.Curve.s_curve(0.2),
            r=cg.Curve([(0, 0.05), (1, 0.95)]),
        ).apply((0.25, 0.5, 0.75))),
        "hue_curve": list(cg.hue_curve_apply(
            (0.8, 0.3, 0.2),
            hue_vs_hue=[(0.0, 0.05), (0.5, -0.03), (1.0, 0.05)],
            hue_vs_sat=[(0.0, 1.2), (1.0, 1.2)],
            hue_vs_luma=[(0.0, 0.9), (1.0, 0.9)],
        )),
        "wheel_rgb": [list(cg.wheel_rgb(x, y)) for x, y in
                      [(0.5, 0.0), (0.0, 0.8), (-0.3, -0.4), (0.0, 0.0), (2.0, 0.0)]],
        "lift_gamma_gain": list(cg.lift_gamma_gain(
            (0.25, 0.5, 0.75), lift=(0.4, 0.1), gamma=(-0.2, 0.3),
            gain=(0.1, -0.5), lift_level=0.02, gamma_level=0.1,
            gain_level=-0.05, offset_level=0.01)),
        "white_balance": list(cg.white_balance((0.4, 0.5, 0.6), 0.6, -0.4)),
        "qualifier": [cg.hsl_qualifier(px, hue_center=0.0, hue_width=0.08)
                      for px in [(0.9, 0.1, 0.1), (0.1, 0.9, 0.1), (0.5, 0.5, 0.5)]],
        "scopes": {
            "pixels": [list(p) for p in pixels], "width": 4, "bins": 8,
            "histogram": scopes["histogram"],
            "waveform": scopes["waveform"],
            "parade": scopes["parade"],
            "vectorscope": scopes["vectorscope"],
        },
        "envelope": [list(p) for p in aa.envelope(samples, sr)[::25]],
        "band_energy": [list(p) for p in aa.band_energy(samples, sr, 120.0)[::25]],
        "onsets": [list(p) for p in onsets],
        "bpm": aa.estimate_bpm(onsets),
        "bake": aa.bake_keyframes(
            curve_in, out_min=100.0, out_max=118.0, gate=0.25,
            gamma=1.4, smoothing_ms=30.0, fps=30.0),
        "spectrum": {"first": [levels, peaks], "second": [levels2, peaks2]},
        "force_accel": [
            list(pt.ForceField(kind, center=(100.0, 50.0), strength=200.0,
                               radius=300.0).accel(160.0, 90.0, 10.0, -20.0, 0.7))
            for kind in ("attractor", "repeller", "vortex", "turbulence", "dragzone")
        ],
        "collide_floor": _collide("floor", (10.0, 1090.0, 30.0, 120.0)),
        "collide_walls": _collide("walls", (-5.0, 2000.0, -80.0, 60.0)),
        "particle_presets": {name: host_preset(over)
                             for name, over in pt.PRESETS.items()},
    }
    path = os.path.join(ROOT, "verify", "golden_truemotion.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(golden, fh, indent=1)
        fh.write("\n")
    scalars = _count(golden)
    print(f"wrote {path}: {scalars} expected scalars, "
          f"{len(golden['particle_presets'])} particle presets, "
          f"{len(onsets)} onsets, bpm={golden['bpm']}")


def _collide(kind, particle):
    class P:
        pass
    p = P()
    p.x, p.y, p.vx, p.vy = particle
    pt.ForceField(kind).collide(p)
    return [p.x, p.y, p.vx, p.vy]


def _count(value):
    if isinstance(value, dict):
        return sum(_count(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return sum(_count(v) for v in value)
    return 1


if __name__ == "__main__":
    main()
