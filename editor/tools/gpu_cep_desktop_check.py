#!/usr/bin/env python3
"""GPU CPU-fallback + desktop CEP check (2026-12-29).

Runs the GPU-fallback contract tests (own PE sample through the
interpreter) and the desktop CEP loopback-server reference tests,
syntax-checks the injected desktop bridge JS with node when
available, and statically verifies patch 0044 mirrors the reference
contract (CSP, token header, routes, jdk.httpserver module, system
browser).  It does NOT compile Kotlin (no JVM here) or run a real
browser/GPU -- those stay not-run until CI/device.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "aecompat", "hostemu"))

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name} {detail}")


def main():
    suite = unittest.TestLoader().loadTestsFromName("test_gpu_fallback")
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    check(f"gpu fallback tests ({result.testsRun} run, "
          f"{len(result.skipped)} skipped)",
          result.wasSuccessful() and result.testsRun >= 6)

    suite = unittest.TestLoader().loadTestsFromName("test_gpu_kernel")
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    check(f"gpu kernel dispatch tests ({result.testsRun} run, "
          f"{len(result.skipped)} skipped)",
          result.wasSuccessful() and result.testsRun >= 11)

    suite = unittest.TestLoader().loadTestsFromName(
        "residual.tests.test_residual.DesktopCepServerTest")
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    check(f"desktop cep server tests ({result.testsRun} run)",
          result.wasSuccessful() and result.testsRun >= 4)

    from residual import cep
    bridge = cep.desktop_bridge_script("ext.id", "a" * 32)
    node = None
    if _which("node"):
        import tempfile
        with tempfile.NamedTemporaryFile(
                "w", suffix=".js", delete=False) as f:
            f.write(bridge)
            bridge_path = f.name
        try:
            node = subprocess.run(
                ["node", "--check", bridge_path],
                capture_output=True, text=True)
        finally:
            os.unlink(bridge_path)
    if node is None:
        print("SKIP bridge JS syntax (node unavailable, not-run)")
    else:
        check("desktop bridge JS syntax", node.returncode == 0,
              node.stderr[:200])

    patch_path = os.path.join(
        ROOT, "host", "patches",
        "0044-cep-desktop-loopback-browser.patch")
    patch = open(patch_path, encoding="utf-8").read() \
        if os.path.isfile(patch_path) else ""
    for needle in (cep.DESKTOP_CSP.split("; ")[0],
                   "frame-ancestors 'none'",
                   cep.DESKTOP_TOKEN_HEADER, "__cep/eval",
                   "__cep/close", "jdk.httpserver",
                   "Desktop.getDesktop().browse",
                   "127.0.0.1", "SecureRandom",
                   "cep_panel_desktop_hint"):
        check(f"patch 0044 mirrors {needle!r}", needle in patch)
    check("patch 0044 drops desktop-unsupported dialog",
          "cep_panel_desktop_unsupported" not in patch
          or patch.count("cep_panel_desktop_unsupported") <= 2)

    # Known mismatch owned by another worker: the C++ native host
    # still models GPU selectors as 26/27/28.  Warn, do not fail --
    # but never let it pass silently.
    native = os.path.join(
        ROOT, "aecompat", "hostemu", "native", "pe_pf.cpp")
    if os.path.isfile(native):
        body = open(native, encoding="utf-8", errors="replace").read()
        if '"GPU_DEVICE_SETUP", 26' in body:
            print("WARN native/pe_pf.cpp GPU selector values still "
                  "26/27/28 (real: 32/33/31) -- other worker's file, "
                  "not fixed here")
    print(f"gpu_cep_desktop_check: {PASS} pass, {FAIL} fail")
    return 0 if FAIL == 0 else 1


def _which(name):
    import shutil
    return shutil.which(name)


if __name__ == "__main__":
    sys.exit(main())
