#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0026 Kotlin port.

Re-runs the Python original (foundation/blender.py) through the case
builders in tools/gen_golden_blender_scene.py and compares against
verify/golden_blender_scene.json, plus independent spot checks whose
expected values are known by construction.  This guards the numeric
oracle the Kotlin BlenderSceneCoreTest embeds; it does NOT execute
Kotlin (no JVM locally -- Kotlin compile/JUnit are not-run until CI).
Regenerate the oracle with tools/gen_golden_blender_scene.py only when
the Python original changes on purpose, and update the Kotlin test in
the same change.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "foundation"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import blender as bl  # noqa: E402
import gen_golden_blender_scene as gen  # noqa: E402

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
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    if isinstance(b, float) or isinstance(a, float):
        return a is not None and b is not None and abs(float(a) - float(b)) <= tol
    return a == b


def main():
    path = os.path.join(ROOT, "verify", "golden_blender_scene.json")
    golden = json.load(open(path, encoding="utf-8"))

    check("scene case matches Python original",
          close(gen.scene_case(), golden["scene"]))
    check("material case matches Python original",
          close(gen.material_case(), golden["material"]))
    check("fcurve case matches Python original",
          close(gen.fcurve_case(), golden["fcurve"]))
    check("nla case matches Python original",
          close(gen.nla_case(), golden["nla"]))

    # Independent spot checks (expected values known by construction).
    linear = bl.FCurve("location", 0, [bl.FKeyframe(0.0, 0.0, "linear"),
                                       bl.FKeyframe(10.0, 10.0, "linear")])
    check("linear fcurve midpoint is exact", linear.value_at(5.0) == 5.0)
    check("empty fcurve is None", bl.FCurve("x").value_at(1.0) is None)
    dark = bl.MaterialNodes(
        {"p": bl.ShaderNode("principled", {"base_color": (1.0, 1.0, 1.0)}),
         "output": bl.ShaderNode("output", {}, {"surface": ("p", "bsdf")})}
    ).evaluate(light_dir=(0.0, 0.0, -1.0))["color"]
    check("principled is black with light behind", dark == (0.0, 0.0, 0.0))
    scene = bl.Scene(objects=[bl.SceneObject("Kid", parent="Root",
                                             location=(1.0, 0.0, 0.0)),
                              bl.SceneObject("Root", location=(2.0, 0.0, 0.0))])
    world = scene.world_matrices()
    check("parent translation composes",
          math.isclose(world["Kid"][0][3], 3.0, abs_tol=1e-12))
    strip = bl.NLAStrip(bl.Action("A", [linear]), start_frame=0.0, repeat=2.0)
    check("nla repeat wraps action frame",
          math.isclose(strip.action_frame(15.0), 5.0, abs_tol=1e-12))
    pose = bl.evaluate_nla([bl.NLAStrip(bl.Action("A", [linear]), 0.0,
                                        blend_type="add")],
                           5.0, {("location", 0): 100.0})
    check("nla add blends over base pose", pose[("location", 0)] == 105.0)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
