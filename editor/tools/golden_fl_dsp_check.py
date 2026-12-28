#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0019 Kotlin port.

Re-runs the Python original (foundation/flstudio.py) on the inputs
recorded in verify/golden_fl_dsp.json and compares against the recorded
outputs. This guards the numeric oracle the Kotlin FlDspCoreTest
embeds; it does NOT execute Kotlin (no JVM locally -- Kotlin
compile/JUnit are not-run until CI). Regenerate the oracle with
tools/gen_golden_fl_dsp.py only when the Python original changes on
purpose, and update the Kotlin test in the same change.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "foundation"))

import flstudio as fl  # noqa: E402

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
    return abs(float(a) - float(b)) <= tol


def main():
    path = os.path.join(ROOT, "verify", "golden_fl_dsp.json")
    golden = json.load(open(path, encoding="utf-8"))

    bad = sum(0 if close(fl.db_to_gain(c["db"]), c["expected"]) else 1
              for c in golden["db_to_gain"])
    bad += sum(0 if close(fl.gain_to_db(c["gain"]), c["expected"]) else 1
               for c in golden["gain_to_db"])
    check("db/gain conversions match Python original", bad == 0)

    bad = 0
    for case in golden["pan"]:
        fx = fl.PanEffect(case["pan"])
        if not close(list(fx.gains()), case["gains"]):
            bad += 1
        if not close(fx.process(case["input"], 48000), case["output"]):
            bad += 1
    check("pan gains/process match", bad == 0)

    bad = 0
    for case in golden["gain_effect"]:
        fx = fl.GainEffect(case["gain_db"])
        if not close(fx.process(case["input"], 48000), case["output"]):
            bad += 1
    check("gain effect process matches", bad == 0)

    bad = 0
    for case in golden["biquad"]:
        bq = fl.Biquad(case["kind"], case["freq"], case["q"],
                       case["gain_db"])
        if not close(list(bq.coefficients(case["sample_rate"])),
                     case["coefficients"]):
            bad += 1
        mag = [bq.magnitude_response(f, case["sample_rate"])
               for f in case["magnitude_probes_hz"]]
        if not close(mag, case["magnitude"]):
            bad += 1
        bq.reset()
        if not close(bq.process([list(f) for f in case["input"]],
                                case["sample_rate"]), case["output"]):
            bad += 1
    check("biquad coefficients/magnitude/process (6 kinds) match",
          bad == 0)

    bad = 0
    for case in golden["compressor"]:
        comp = fl.Compressor(case["threshold_db"], case["ratio"],
                             case["attack_ms"], case["release_ms"],
                             case["knee_db"], case["makeup_db"])
        static = [comp._static_curve(lv)
                  for lv in case["static_levels_db"]]
        if not close(static, case["static_curve_db"]):
            bad += 1
        comp.reset()
        if not close(comp.process([list(f) for f in case["input"]],
                                  case["sample_rate"]), case["output"]):
            bad += 1
        if not close(comp.gain_reduction_db,
                     case["final_gain_reduction_db"]):
            bad += 1
    check("compressor static curve/process match", bad == 0)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
