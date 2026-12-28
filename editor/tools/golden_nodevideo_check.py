#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0020 Kotlin port.

Re-runs the Python original (apps/nodevideo.py) on the inputs recorded
in verify/golden_nodevideo.json and compares against the recorded
outputs. This guards the numeric oracle the Kotlin NodeVideoCoreTest
embeds; it does NOT execute Kotlin (no JVM locally -- Kotlin
compile/JUnit are not-run until CI). Regenerate the oracle with
tools/gen_golden_nodevideo.py only when the Python original changes on
purpose, and update the Kotlin test in the same change.
"""
import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from apps.nodevideo import (  # noqa: E402
    AudioMapping, CurveKey, CurveTrack, simplify_samples,
)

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
    if isinstance(b, bool):
        return a is b
    return abs(float(a) - float(b)) <= tol


def key_of(d):
    return CurveKey(
        time=d["time"], value=d["value"], mode=d["mode"],
        tangent_in=tuple(d["tangent_in"]) if d["tangent_in"] else None,
        tangent_out=tuple(d["tangent_out"]) if d["tangent_out"] else None)


def keys_close(track, recorded):
    if len(track.keys) != len(recorded):
        return False
    for k, d in zip(track.keys, recorded):
        if k.mode != d["mode"] or not close(k.time, d["time"]) \
                or not close(k.value, d["value"]):
            return False
        for handle, rec in ((k.tangent_in, d["tangent_in"]),
                            (k.tangent_out, d["tangent_out"])):
            if (handle is None) != (rec is None):
                return False
            if handle is not None and not close(list(handle), rec):
                return False
    return True


def main():
    path = os.path.join(ROOT, "verify", "golden_nodevideo.json")
    golden = json.load(open(path, encoding="utf-8"))

    bad = 0
    for case in golden["curve_tracks"]:
        track = CurveTrack([key_of(k) for k in case["keys"]])
        if not close([track.value_at(t) for t in case["probes"]],
                     case["values"]):
            bad += 1
        if not close(list(track.bounds()), case["bounds"]):
            bad += 1
        if "bake" in case:
            b = case["bake"]
            baked = [list(s) for s in
                     track.bake(b["start"], b["end"], b["fps"])]
            if not close(baked, b["samples"]):
                bad += 1
    check("curve track value_at/bounds/bake match Python original",
          bad == 0)

    # Replay the recorded edit sequence from its starting track.
    bad = 0
    track = CurveTrack([CurveKey(0.0, 0.0), CurveKey(2.0, 1.0)])
    for edit in golden["curve_edits"]:
        op = edit["op"]
        if op == "insert_sampled":
            inserted = track.insert(1.0)
            if not close(inserted.value, edit["inserted_value"]):
                bad += 1
        elif op == "insert_existing":
            track.insert(1.0, 0.3)
        elif op == "move":
            track.move(1.0, 1.25, 0.9)
        elif op == "delete_hit":
            if track.delete(1.25) is not edit["result"]:
                bad += 1
        elif op == "delete_miss":
            if track.delete(9.0) is not edit["result"]:
                bad += 1
        elif op == "set_tangent_auto_to_broken":
            track = CurveTrack([CurveKey(0.0, 0.0), CurveKey(1.0, 1.0),
                                CurveKey(2.0, 0.0)])
            track.set_tangent(1.0, "out", 0.5, 0.25)
        elif op == "set_tangent_continuous_mirror":
            track.set_mode(1.0, "continuous")
            track.set_tangent(1.0, "in", -0.5, -0.5)
        elif op == "set_mode_auto_clears":
            track.set_mode(1.0, "auto")
        else:
            bad += 1
        if not keys_close(track, edit["keys"]):
            bad += 1
        if "values" in edit and not close(
                [track.value_at(t) for t in edit["probes"]],
                edit["values"]):
            bad += 1
    check("curve edit operations match", bad == 0)

    serial = golden["curve_serial"]
    restored = CurveTrack.from_dict(copy.deepcopy(serial["dict"]))
    check("curve to_dict/from_dict round trip matches",
          close([restored.value_at(t) for t in serial["probes"]],
                serial["values"])
          and restored.to_dict() == serial["dict"])

    bad = 0
    for case in golden["simplify"]:
        out = simplify_samples([tuple(s) for s in case["samples"]],
                               case["tolerance"])
        if not keys_close(out, case["keys"]):
            bad += 1
    check("simplify_samples (RDP) matches", bad == 0)

    bad = 0
    for case in golden["mappings"]:
        m = AudioMapping(**case["params"])
        for frame, expected in zip(case["frames"], case["outputs"]):
            got = m.update(list(frame), case["dt"])
            if not all(close(got[k], expected[k]) for k in expected):
                bad += 1
    check("audio mapping update sequences (incl. presets) match",
          bad == 0)

    bad = 0
    for case in golden["band_energy"]:
        m = AudioMapping(case["band_lo"], case["band_hi"])
        if not close(m.band_energy(list(case["bands"])),
                     case["expected"]):
            bad += 1
    check("band_energy clamping matches", bad == 0)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
