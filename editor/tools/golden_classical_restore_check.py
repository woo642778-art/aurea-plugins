#!/usr/bin/env python3
"""Golden drift check for slice 0033 classical restoration.

Re-runs tools/classical_restore.py on the recorded fixture and
compares verify/golden_classical_restore.json; also verifies the
converted-audio status counts (ml-required 30 -> 1) and that every
mapped plugin's amount param exists in its converted graph.  Does
NOT execute Kotlin/C++ (not-run locally; CI + the g++ registry
check in tools/ml_ncnn_registry_check.py cover what they can).
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import classical_restore as cr  # noqa: E402
import gen_golden_classical_restore as gen  # noqa: E402

PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name}")


def main():
    golden = json.load(open(os.path.join(
        ROOT, "verify", "golden_classical_restore.json")))
    buf = gen.fixture()
    bad = 0
    for mode, expected in golden["modes"].items():
        stage = cr.ClassicalRestore(gen.RATE, mode, gen.AMOUNT)
        out = []
        for at in range(0, gen.FRAMES, 1024):
            out += stage.process(buf[2 * at:2 * (at + 1024)], 1024)
        for idx, pair in expected["samples"].items():
            i = int(idx)
            if abs(out[2 * i] - pair[0]) > 1e-12 or \
                    abs(out[2 * i + 1] - pair[1]) > 1e-12:
                bad += 1
        if abs(cr._rms(out) - expected["rms"]) > 1e-12:
            bad += 1
    check("golden samples/rms match Python reference", bad == 0)
    check("plugin map matches golden",
          {k: list(v) for k, v in sorted(cr.RESTORE_MAP.items())} ==
          golden["pluginModes"])
    check("29 mapped, rx-connect unmapped",
          len(cr.RESTORE_MAP) == 29 and not any(
              "rx-connect" in k for k in cr.RESTORE_MAP))

    statuses = {}
    restore_nodes = 0
    amount_ok = True
    for path in glob.glob(os.path.join(ROOT, "converted-audio", "*.json")):
        if "index" in path or "failures" in path:
            continue
        d = json.load(open(path))
        statuses[d["x-audio"]["status"]] = \
            statuses.get(d["x-audio"]["status"], 0) + 1
        nodes = [n for n in d["audio"]["nodes"] if n["type"] == "restore"]
        restore_nodes += len(nodes)
        if d["id"] in cr.RESTORE_MAP:
            mode, param = cr.RESTORE_MAP[d["id"]]
            params = {p["id"] for p in d["params"]}
            if param not in params or len(nodes) != 1 or \
                    nodes[0].get("mode") != mode or \
                    d["audio"]["latencyFrames"] != cr.LATENCY:
                amount_ok = False
    # Patch 0041: RX Connect resolved as classical chain, so no
    # ml-required placeholders remain.
    check("converted status ml-required == 0 (rx-connect classical)",
          statuses.get("ml-required", 0) == 0)
    check("29 restore nodes inserted", restore_nodes == 29)
    check("restore mode/amount-param/latency wired in graphs", amount_ok)

    metrics = cr.run_tests()
    check("denoise SNR improves > 3 dB",
          metrics["denoise_snr_out"] > metrics["denoise_snr_in"] + 3.0)
    check("amount 0 identity", metrics["identity_max_err"] < 1e-6)
    print(f"classical_restore golden: {PASS} pass, {FAIL} fail")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
