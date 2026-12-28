#!/usr/bin/env python3
"""Golden-vector drift check for patch 0029 (AE comp/mask/camera + Keyflow graph/shortcuts).

Re-runs the Python originals (foundation/ae.py + apps/keyflow.py) via
gen_golden_ae_comp_keyflow.compute() and compares against
verify/golden_ae_comp_keyflow.json, the oracle AeCompKeyflowTest embeds. This
does NOT execute Kotlin (no JVM locally -- Kotlin compile/JUnit are
not-run until CI).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from gen_golden_ae_comp_keyflow import compute  # noqa: E402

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
        return isinstance(a, dict) and a.keys() == b.keys() and all(
            close(a[k], b[k], tol) for k in b)
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    if b is None or isinstance(b, (str, bool)):
        return a == b
    return abs(float(a) - float(b)) <= tol


def scalars(o):
    if isinstance(o, dict):
        return sum(scalars(v) for v in o.values())
    if isinstance(o, list):
        return sum(scalars(v) for v in o)
    return 1 if isinstance(o, (int, float)) and not isinstance(o, bool) else 0


def main():
    with open(os.path.join(ROOT, "verify", "golden_ae_comp_keyflow.json"),
              encoding="utf-8") as f:
        golden = json.load(f)
    fresh = compute()
    for key in sorted(golden):
        check(f"golden_ae_comp_keyflow:{key}", close(fresh.get(key), golden[key]))
    check("golden_ae_comp_keyflow:keys", fresh.keys() == golden.keys())
    print(f"golden_ae_comp_keyflow_check: {PASS} pass, {FAIL} fail, "
          f"{scalars(golden)} expected scalars")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
