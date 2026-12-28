#!/usr/bin/env python3
"""Generate verify/golden_residual.json from the residual reference
cores (slice D).  The Kotlin/C++ ports embed these vectors in their
JUnit/C++ tests; tools/residual_check.py re-runs the Python cores
against them to catch oracle drift."""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from residual import ae_apply, cep, collab, editing, render3d  # noqa: E402
from residual.tests.test_residual import AeApplyTest, CollabTest  # noqa: E402


def main():
    scenes, warnings = ae_apply.apply_change_log(AeApplyTest.LOG)
    merged, conflicts = collab.merge3(
        CollabTest.BASE,
        {"attrs": {"title": "ours", "width": 1920},
         "layers": [{"id": 1, "label": "one", "opacity": 1.0}]},
        {"attrs": {"title": "theirs", "width": 1920},
         "layers": [{"id": 1, "label": "one", "opacity": 1.0},
                    {"id": 2, "label": "two edited", "opacity": 0.2}]})
    camera = {"pos": [50, 50, -200], "right": [1, 0, 0],
              "down": [0, 1, 0], "forward": [0, 0, 1], "focal": 200}
    near = render3d.box_instance([50, 50, 0], [40, 40, 40],
                                 {"baseColor": [1, 0, 0, 1],
                                  "roughness": 0.5, "metallic": 0.0})
    out = render3d.render_scene([near], camera, 100, 100)
    centre = 50 * 100 + 50
    state = {"bodies": [0.5, 0.2, 0.0, 0.0, 0.9, 0.85, 0.1, 0.2],
             "spin": [0, 1, 0, 0, 0, 2, 0, 0],
             "aux": [0.02, 0, 0, 0, 0.03, 0, 0, 0],
             "force": [0.02, 0, 0, 1, 0.03, 0, 0, 1]}
    render3d.step_bodies_cpu(
        state, {"count": 2, "gravity": 1350,
                "gravityAngle": math.pi, "spawnStagger": 0.0},
        1 / 30, 1.0)
    golden = {
        "ae_apply": {"scenes": scenes, "warningCount": len(warnings)},
        "cep": {
            "bridgeHasHostEval": "__cepHostEval" in cep.bridge_script("x"),
            "urlPolicy": [cep.url_policy(u, "index.html") for u in (
                "https://cep.invalid/js/app.js", "https://evil.example/",
                "file:///etc/passwd")],
        },
        "collab": {"merged": merged, "conflicts": conflicts},
        "render3d": {
            "centreDepth": out["depth"][centre],
            "centreColor": list(out["color"][centre]),
            "centreNormal": list(out["normal"][centre]),
            "f16": render3d.linear_surface_pixel([128, 64, 255, 255]),
            "tonemap": [render3d.tonemap_shoulder(x)
                        for x in (0.5, 1.0, 2.0, 10.0)],
            "pbr": render3d.pbr_specular([0, 0, 1], [0, 0, 1],
                                         [0, 0, 1], 0.5, 0.0, [1, 0, 0]),
            "stepBodies": state,
        },
        "editing": {
            "rxStages": editing.rx_connect_stages(
                {"enhanceAmount": 80, "noiseReduction": 50,
                 "clickReduction": 40, "dereverbAmt": 30,
                 "deessAmount": 45}),
            "samDecoder": editing.sam_decoder_point((0.25, 0.75, 1),
                                                    1920, 1080),
            "forceAccel": editing.force_accel(
                editing.force_fields_from_params(
                    {"fieldKind": 1, "fieldCenter": [100, 100],
                     "fieldStrength": 300, "fieldRadius": 200})[0],
                100, 0, 0, 0, 0),
            "lottieSvg": editing.contour_svg_path(
                editing.lottie_path_to_contour({
                    "vertices": [[0, 0], [100, 0], [100, 100]],
                    "inTangents": [[0, 0], [-20, 0], [0, -20]],
                    "outTangents": [[20, 0], [0, 20], [0, 0]],
                    "closed": True})),
            "homeVisible": editing.home_sections_sanitise(
                ["tools", "continue"], ["community"])[0],
        },
    }
    path = os.path.join(ROOT, "verify", "golden_residual.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(golden, fh, indent=1, ensure_ascii=False)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
