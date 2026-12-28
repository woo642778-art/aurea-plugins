#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0025 Kotlin port.

Re-runs the Python original (foundation/flstudio.py) through the case
builders in tools/gen_golden_fl_seq.py and compares against the
recorded verify/golden_fl_seq.json.  This guards the numeric oracle
the Kotlin FlSequencerCoreTest embeds; it does NOT execute Kotlin
(no JVM locally -- Kotlin compile/JUnit are not-run until CI).
Regenerate the oracle with tools/gen_golden_fl_seq.py only when the
Python original changes on purpose, and update the Kotlin test in
the same change.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import gen_golden_fl_seq as gen  # noqa: E402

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
    if isinstance(b, dict):
        return (isinstance(a, dict) and set(a) == set(b)
                and all(close(a[k], b[k], tol) for k in b))
    if isinstance(b, list):
        return (isinstance(a, list) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    if isinstance(b, float) or isinstance(a, float):
        return abs(float(a) - float(b)) <= tol
    return a == b


def main():
    path = os.path.join(ROOT, "verify", "golden_fl_seq.json")
    golden = json.load(open(path, encoding="utf-8"))
    cases = [
        ("tempo map (ramp integral, inverse, bar/beat)", gen.tempo_case()),
        ("notes_to_midi (overlap/slide/muted ordering)", gen.midi_case()),
        ("quantize/transpose/arpeggiate edits", gen.edit_cases()),
        ("pattern step notes + swing", gen.pattern_case()),
        ("playlist flatten/automation/overlaps", gen.playlist_case()),
        ("automation clip curves", gen.automation_case()),
        ("delay + delay_samples quirk", gen.delay_case()),
        ("mixer sends/solo/mute/cycle", gen.mixer_case()),
        ("note rendering waveforms", gen.render_case()),
    ]
    keys = ["tempo", "midi", "edits", "pattern", "playlist",
            "automation", "delay", "mixer", "render"]
    for (name, fresh), key in zip(cases, keys):
        check(name, close(fresh, golden[key]))
    print(f"golden_fl_seq_check: {PASS} pass, {FAIL} fail")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
