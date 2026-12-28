#!/usr/bin/env python3
"""Residual slice D check: unit tests + golden drift.

Runs residual/tests (18 tests incl. loopback relay) and re-derives
verify/golden_residual.json values from the Python cores.  This
guards the oracle the Kotlin/C++ ports (patches 0037-0041) embed;
it does NOT execute Kotlin/C++/Metal (not-run until CI/device).
"""
import json
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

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
    if isinstance(b, dict):
        return (isinstance(a, dict) and set(a) == set(b)
                and all(close(a[k], b[k], tol) for k in b))
    if isinstance(b, float) or isinstance(a, float):
        return abs(float(a) - float(b)) <= tol
    return a == b


def main():
    suite = unittest.defaultTestLoader.loadTestsFromName(
        "residual.tests.test_residual")
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    check(f"residual unit tests ({result.testsRun} run)",
          result.wasSuccessful() and result.testsRun >= 18)

    from residual import ae_apply, cep, collab, editing, render3d
    from residual.tests.test_residual import AeApplyTest, CollabTest
    golden = json.load(open(os.path.join(
        ROOT, "verify", "golden_residual.json"), encoding="utf-8"))

    scenes, warnings = ae_apply.apply_change_log(AeApplyTest.LOG)
    check("ae_apply golden", close(scenes, golden["ae_apply"]["scenes"])
          and len(warnings) == golden["ae_apply"]["warningCount"])
    check("cep golden", close(
        [cep.url_policy(u, "index.html") for u in (
            "https://cep.invalid/js/app.js", "https://evil.example/",
            "file:///etc/passwd")], golden["cep"]["urlPolicy"]))
    merged, conflicts = collab.merge3(
        CollabTest.BASE,
        {"attrs": {"title": "ours", "width": 1920},
         "layers": [{"id": 1, "label": "one", "opacity": 1.0}]},
        {"attrs": {"title": "theirs", "width": 1920},
         "layers": [{"id": 1, "label": "one", "opacity": 1.0},
                    {"id": 2, "label": "two edited", "opacity": 0.2}]})
    check("collab golden", close(merged, golden["collab"]["merged"])
          and close(conflicts, golden["collab"]["conflicts"]))
    camera = {"pos": [50, 50, -200], "right": [1, 0, 0],
              "down": [0, 1, 0], "forward": [0, 0, 1], "focal": 200}
    near = render3d.box_instance([50, 50, 0], [40, 40, 40],
                                 {"baseColor": [1, 0, 0, 1],
                                  "roughness": 0.5, "metallic": 0.0})
    out = render3d.render_scene([near], camera, 100, 100)
    centre = 50 * 100 + 50
    check("render3d golden",
          close(out["depth"][centre], golden["render3d"]["centreDepth"])
          and close(list(out["color"][centre]),
                    golden["render3d"]["centreColor"])
          and close(render3d.pbr_specular([0, 0, 1], [0, 0, 1],
                                          [0, 0, 1], 0.5, 0.0, [1, 0, 0]),
                    golden["render3d"]["pbr"]))
    check("editing golden", close(
        editing.rx_connect_stages(
            {"enhanceAmount": 80, "noiseReduction": 50,
             "clickReduction": 40, "dereverbAmt": 30,
             "deessAmount": 45}),
        [tuple(s) for s in golden["editing"]["rxStages"]])
        and close(editing.sam_decoder_point((0.25, 0.75, 1), 1920, 1080),
                  golden["editing"]["samDecoder"]))
    check("metal kernel present",
          "kernel void step_bodies" in render3d.METAL_PARTICLE_KERNEL)
    print(f"residual_check: {PASS} pass, {FAIL} fail")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
