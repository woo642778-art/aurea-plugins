#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0028 Kotlin port.

Re-runs the Python originals (apps/maki.py, apps/nova.py) on the
inputs recorded in verify/golden_maki_rig_nova_template.json and
compares against the recorded outputs, including the host Scene
mapping arithmetic derived from the generated documents.  Guards
the numeric oracle the Kotlin MakiRigTest / NovaTemplateTest /
MakiRigBakeTest embed; it does NOT execute Kotlin (no JVM locally --
Kotlin compile/JUnit are not-run until CI).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from apps import maki, nova  # noqa: E402
from gen_golden_maki_rig_nova_template import (  # noqa: E402
    part_dict, pose_dict, scene_mapping, state_dict)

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
        return isinstance(a, dict) and set(a) == set(b) and \
            all(close(a[k], b[k], tol) for k in b)
    if isinstance(b, (list, tuple)):
        return isinstance(a, (list, tuple)) and len(a) == len(b) and \
            all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(b, bool) or isinstance(b, str) or b is None:
        return a == b
    return abs(float(a) - float(b)) <= tol


def part(d):
    return maki.Part(d["name"], d["parent"], tuple(d["pivot"]),
                     tuple(d["offset"]), tuple(d["size"]),
                     d["rest_rotation"], tuple(d["rest_scale"]),
                     d["z"], d["asset"])


def pose(d):
    return maki.Pose(d["name"], {
        k: maki.PartTransform(v["dx"], v["dy"], v["rotation"],
                              v["scale_x"], v["scale_y"],
                              v["opacity"], v["flip_x"])
        for k, v in d["parts"].items()})


def main():
    path = os.path.join(ROOT, "verify",
                        "golden_maki_rig_nova_template.json")
    golden = json.load(open(path, encoding="utf-8"))

    spec = golden["rig"]
    parts = [part(d) for d in spec["parts"]]
    check("rig parts round-trip",
          close([part_dict(p) for p in parts], spec["parts"]))
    rig = maki.CharacterRig(parts)
    p = pose(spec["pose"])
    check("CharacterRig.evaluate matches (FK, draw order)",
          close([state_dict(s) for s in rig.evaluate(p)],
                spec["evaluate"]))
    check("CharacterRig.evaluate with root transform matches",
          close([state_dict(s) for s in rig.evaluate(
              p, root=(100.0, 50.0), root_rotation=15.0,
              root_scale=1.5)], spec["evaluate_root"]))
    check("CharacterRig.bounds matches",
          close(list(rig.bounds(p)), spec["bounds"]))
    mirrored = p.mirrored()
    check("Pose.mirrored matches (L/R swap, flip toggle)",
          close(pose_dict(mirrored), spec["mirrored_pose"]))
    check("mirrored pose FK evaluation matches",
          close([state_dict(s) for s in rig.evaluate(mirrored)],
                spec["mirrored_evaluate"]))
    errors = {}
    for label, bad in (
            ("duplicate", [maki.Part("a"), maki.Part("a")]),
            ("missing_parent", [maki.Part("a", "ghost")]),
            ("cycle", [maki.Part("a", "b"), maki.Part("b", "a")])):
        try:
            maki.CharacterRig(bad)
            errors[label] = None
        except ValueError as e:
            errors[label] = str(e)
    check("CharacterRig validation errors match",
          errors == spec["errors"])

    nspec = golden["nova"]
    bad = sum(0 if close(nova.estimate_text_width(c["text"],
                                                  c["font_px"]),
                         c["expected"]) else 1
              for c in nspec["estimate_text_width"])
    check("nova estimate_text_width matches (latin/CJK/space)",
          bad == 0)
    bad = sum(0 if close(nova.fit_font_size(c["text"], c["slot_w"],
                                            c["base_px"]),
                         c["expected"]) else 1
              for c in nspec["fit_font_size"])
    check("nova fit_font_size matches (incl. below-min quirk)",
          bad == 0)
    bad = 0
    for case in nspec["templates"]:
        values = dict(case["values"])
        if "lines" in values:
            values["lines"] = [tuple(line) for line in values["lines"]]
        doc = nova.generate_project(case["template"], values,
                                    case["aspect"])
        if not close(doc, case["document"]):
            bad += 1
        if not close(scene_mapping(doc), case["scene_mapping"]):
            bad += 1
    check("nova generate_project documents + Scene mapping match "
          "(intro/slideshow/lyric/promo)", bad == 0)
    errors = {}
    for label, args in (
            ("unknown_template", ("nope", {}, "9:16")),
            ("unknown_aspect", ("intro_title", {"title": "x"}, "3:2")),
            ("missing_slots", ("product_promo", {}, "9:16"))):
        try:
            nova.generate_project(*args)
            errors[label] = None
        except ValueError as e:
            errors[label] = str(e)
    check("nova generate_project errors match",
          errors == nspec["errors"])

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
