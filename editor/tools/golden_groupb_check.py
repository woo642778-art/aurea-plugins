#!/usr/bin/env python3
"""Golden-vector drift check for patch 0029 (GroupB morph/rig/pose).

Re-runs the Python originals (features/group-b) via
gen_golden_groupb.compute() and compares against
verify/golden_groupb.json, the oracle GroupBCoreTest embeds. This
does NOT execute Kotlin (no JVM locally -- Kotlin compile/JUnit are
not-run until CI).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from gen_golden_groupb import compute  # noqa: E402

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
    if isinstance(b, (str, bool)):
        return a == b
    return abs(float(a) - float(b)) <= tol


def scalars(o):
    if isinstance(o, dict):
        return sum(scalars(v) for v in o.values())
    if isinstance(o, list):
        return sum(scalars(v) for v in o)
    return 1 if isinstance(o, (int, float)) and not isinstance(o, bool) else 0


def main():
    with open(os.path.join(ROOT, "verify", "golden_groupb.json"),
              encoding="utf-8") as f:
        golden = json.load(f)
    fresh = compute()
    for key in sorted(golden):
        check(f"golden_groupb:{key}", close(fresh.get(key), golden[key]))
    check("golden_groupb:keys", fresh.keys() == golden.keys())
    print(f"golden_groupb_check: {PASS} pass, {FAIL} fail, "
          f"{scalars(golden)} expected scalars")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
