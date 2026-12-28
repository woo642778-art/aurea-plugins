#!/usr/bin/env python3
"""Golden vectors for patch 0019 (FL Studio mixer DSP Kotlin port).

Runs the Python original (foundation/flstudio.py) only; writes
editor/verify/golden_fl_dsp.json with full double precision
(json.dump uses repr -> shortest round-trip representation).

Scope of the port: db/gain conversion, GainEffect, PanEffect, Biquad
(all six kinds), Compressor.  TempoMap/Pattern/Playlist/Mixer/Delay/
note rendering stay Python-only for now (no host entry point yet).

Re-run:  python3 editor/tools/gen_golden_fl_dsp.py
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "foundation"))

import flstudio as fl  # noqa: E402

SR = 48000


def biquad_case(kind, freq, q, gain_db):
    bq = fl.Biquad(kind, freq, q, gain_db)
    coeffs = list(bq.coefficients(SR))
    probes = [50.0, 200.0, 1000.0, 5000.0, 15000.0]
    magnitude = [bq.magnitude_response(f, SR) for f in probes]
    # Impulse on L, step on R: exercises both channel states.
    frames = [[1.0 if i == 0 else 0.0, 0.5] for i in range(16)]
    bq.reset()
    processed = bq.process([list(f) for f in frames], SR)
    return {
        "kind": kind, "freq": freq, "q": q, "gain_db": gain_db,
        "sample_rate": SR, "coefficients": coeffs,
        "magnitude_probes_hz": probes, "magnitude": magnitude,
        "input": frames, "output": processed,
    }


def compressor_case(threshold_db, ratio, attack_ms, release_ms,
                    knee_db, makeup_db):
    comp = fl.Compressor(threshold_db, ratio, attack_ms, release_ms,
                         knee_db, makeup_db)
    levels = [-40.0, -21.0, -18.0, -15.0, -6.0, 0.0]
    static = [comp._static_curve(lv) for lv in levels]
    frames = []
    for i in range(32):
        # Quiet -> loud -> quiet, L/R asymmetric (linked envelope).
        amp = 0.02 if i < 8 else (0.9 if i < 24 else 0.05)
        frames.append([amp * math.sin(i * 0.7), amp * 0.6 * math.cos(i * 0.5)])
    comp.reset()
    out = comp.process([list(f) for f in frames], SR)
    return {
        "threshold_db": threshold_db, "ratio": ratio,
        "attack_ms": attack_ms, "release_ms": release_ms,
        "knee_db": knee_db, "makeup_db": makeup_db,
        "sample_rate": SR, "static_levels_db": levels,
        "static_curve_db": static, "input": frames, "output": out,
        "final_gain_reduction_db": comp.gain_reduction_db,
    }


def main():
    golden = {
        "source": "foundation/flstudio.py",
        "db_to_gain": [{"db": db, "expected": fl.db_to_gain(db)}
                       for db in (-60.0, -18.0, -6.0, 0.0, 6.0, 12.0)],
        "gain_to_db": [{"gain": g, "expected": fl.gain_to_db(g)}
                       for g in (1e-12, 0.001, 0.5, 1.0, 2.0, 4.0)],
        "pan": [],
        "gain_effect": [],
        "biquad": [
            biquad_case("peaking", 1000.0, 1.0, 6.0),
            biquad_case("lowpass", 5000.0, 0.7071, 0.0),
            biquad_case("highpass", 200.0, 0.7071, 0.0),
            biquad_case("lowshelf", 200.0, 0.7071, 8.0),
            biquad_case("highshelf", 8000.0, 0.9, -6.0),
            biquad_case("notch", 1000.0, 8.0, 0.0),
        ],
        "compressor": [
            compressor_case(-18.0, 4.0, 10.0, 100.0, 6.0, 3.0),
            compressor_case(-12.0, 20.0, 1.0, 50.0, 0.0, 0.0),
        ],
    }
    for pan in (-1.0, -0.5, 0.0, 0.3, 1.0):
        fx = fl.PanEffect(pan)
        frames = [[1.0, 1.0], [0.5, -0.25]]
        golden["pan"].append({
            "pan": pan, "gains": list(fx.gains()),
            "input": frames, "output": fx.process(frames, SR),
        })
    for gain_db in (-12.0, 0.0, 6.0):
        fx = fl.GainEffect(gain_db)
        frames = [[0.5, -0.5], [1.0, 0.25]]
        golden["gain_effect"].append({
            "gain_db": gain_db, "input": frames,
            "output": fx.process(frames, SR),
        })

    out_path = ROOT / "verify" / "golden_fl_dsp.json"
    out_path.write_text(json.dumps(golden, indent=1) + "\n",
                        encoding="utf-8")

    def count(o):
        if isinstance(o, dict):
            return sum(count(v) for v in o.values())
        if isinstance(o, list):
            return sum(count(v) for v in o)
        if isinstance(o, (int, float)):
            return 1
        return 0

    print(f"wrote {out_path} ({count(golden)} numeric values)")


if __name__ == "__main__":
    main()
