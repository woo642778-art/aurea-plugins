#!/usr/bin/env python3
"""AE compatibility layer check: readers/text animator/hostemu
unittests + ExtendScript DOM and CEP Node tests. Prints PASS lines;
exit 1 on any failure. Offline grade only (no Kotlin/device)."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AE = os.path.join(ROOT, "aecompat")
failures = 0


def run(label, cmd, cwd):
    global failures
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    if proc.returncode == 0:
        print(f"PASS {label}: {tail[-1] if tail else 'ok'}")
    else:
        failures += 1
        print(f"FAIL {label}")
        for line in tail[-15:]:
            print("   ", line)


run("aecompat-unittests",
    [sys.executable, "-m", "unittest", "discover", "-s", "tests"], AE)
run("aecompat-hostemu",
    [sys.executable, "-m", "unittest", "discover", "-s", "hostemu",
     "-p", "test_*.py"], AE)
run("aecompat-extendscript-dom",
    ["node", "extendscript/test_dom.mjs"], AE)
run("aecompat-cep", ["node", "cep/test_cep.mjs"], AE)

if failures:
    print(f"aecompat_check: {failures} FAIL")
    sys.exit(1)
print("aecompat_check: all PASS")
