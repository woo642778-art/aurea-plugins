#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0017 Kotlin port.

Re-runs the Python originals (apps/keyflow.py, foundation/ae.py) on the
inputs recorded in verify/golden_keyflow_ae.json and compares against the
recorded outputs. This guards the numeric oracle the Kotlin
KeyframeCoreTest embeds; it does NOT execute Kotlin (no JVM locally --
Kotlin compile/JUnit are not-run until CI). Regenerate the oracle with
tools/gen_golden_keyflow_ae.py only when the Python originals change on
purpose, and update the Kotlin test in the same change.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "foundation"))

from apps import keyflow as kf  # noqa: E402
import ae  # noqa: E402

PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name}")


def close(a, b, tol=1e-9):
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    return abs(float(a) - float(b)) <= tol


def main():
    path = os.path.join(ROOT, "verify", "golden_keyflow_ae.json")
    golden = json.load(open(path, encoding="utf-8"))

    bad = 0
    total = 0
    for name, entry in golden["easing_presets"].items():
        pts = tuple(entry["points"])
        if tuple(kf.EASING_PRESETS[name]) != pts:
            bad += 1
        for sample in entry["samples"]:
            u, expected = sample["u"], sample["expected"]
            total += 1
            if not close(kf.bezier_ease(pts, u), expected, 1e-12):
                bad += 1
    check(f"easing presets {total} samples match Python original", bad == 0)

    bad = 0
    for case in golden["bezier_ease_custom"]:
        for sample in case["samples"]:
            if not close(kf.bezier_ease(tuple(case["points"]), sample["u"]),
                         sample["expected"], 1e-12):
                bad += 1
    check("custom bezier_ease cases match", bad == 0)

    bad = 0
    for case in golden["keyflow_tracks"]:
        keys = []
        for k in case["keys"]:
            k = dict(k)
            if isinstance(k.get("ease_out"), list):
                k["ease_out"] = tuple(k["ease_out"])
            keys.append(kf.Key(**k))
        track = kf.KeyTrack(keys)
        for q in case["queries"]:
            t, expected = q["t"], q["expected"]
            if not close(track.value_at(t), expected, 1e-12):
                bad += 1
    check("keyflow track queries match (incl. hold-boundary quirk)", bad == 0)

    bad = 0
    for case in golden["ae_tracks"]:
        keys = []
        for k in case["keyframes"]:
            k = dict(k)
            if isinstance(k.get("value"), list):
                k["value"] = tuple(k["value"])
            for h in ("out_handle", "in_handle"):
                if isinstance(k.get(h), list):
                    dt, dv = k[h]
                    k[h] = (dt, tuple(dv) if isinstance(dv, list) else dv)
            keys.append(ae.Keyframe(**k))
        static = case.get("static")
        if isinstance(static, list):
            static = tuple(static)
        track = ae.PropertyTrack(static=static, keyframes=keys)
        if case.get("easy_ease"):
            track = ae.easy_ease(track)
        for q in case["queries"]:
            t, expected = q["t"], q["expected"]
            if not close(track.value_at(t), expected):
                bad += 1
        for q in case.get("velocity_queries", []):
            t, expected = q["t"], q["expected"]
            if not close(track.velocity_at(t), expected, 1e-6):
                bad += 1
    check("AE track queries match", bad == 0)

    bad = 0
    for case in golden["expressions"]:
        c = case["context"]
        track = None
        if c.get("track"):
            track = ae.PropertyTrack(static=c["track"].get("static"), keyframes=[
                ae.Keyframe(k["time"],
                            tuple(k["value"]) if isinstance(k["value"], list)
                            else k["value"],
                            k.get("interp", "linear"))
                for k in c["track"]["keyframes"]])
        comp = None
        if c.get("comp"):
            comp = ae.Composition(**c["comp"])
        value = c["value"]
        if isinstance(value, list):
            value = tuple(value)
        ctx = ae.ExpressionContext(
            time=c["time"], value=value, index=c["index"], track=track,
            comp=comp, seed=c["seed"], variables=c.get("variables") or {})
        got = ae.evaluate_expression(case["src"], ctx)
        if not close(got, case["expected"]):
            bad += 1
            print(f"  expr mismatch: {case['src']} got {got} "
                  f"want {case['expected']}")
    check("expression cases match (wiggle/loop/random deterministic)",
          bad == 0)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
