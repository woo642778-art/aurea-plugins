#!/usr/bin/env python3
"""Golden vectors for patch 0028 (Maki CharacterRig FK + Nova templates).

Runs the Python originals (apps/maki.py, apps/nova.py) only; writes
editor/verify/golden_maki_rig_nova_template.json with full double
precision.

Scope of the port (host entry points that actually exist):
* Maki: Part / PartState / CharacterRig.evaluate+bounds and
  Pose.mirrored, completing the character core 0023 left half-ported.
  editor/MakiRigBake.kt builds a rig from a layer subtree (parent
  attributes), FK-evaluates gait/idle pose tracks and bakes world
  transforms into each part layer's location/rotation/scale/opacity
  keyframes (gen="maki-rig", parent + rest values recorded on the
  first key so clearing restores the hierarchy).  AE import, home
  layout and the pack downloader stay Python-only.
* Nova: estimate_text_width / fit_font_size, the four template
  builders and generate_project.  library/NovaTemplate.kt maps the
  generated document onto a host Scene (text/media layers, keyframes
  normalised to each layer span, font_px/3 = host text size, easing
  names to host cubicBezier strings) and TemplatesTab offers the
  templates as starter cards feeding TemplateStore.createProject via
  the existing onProject path.  ML planning and the classical backend
  stay Python-only (native tiling / host slow-mo already own them).

The "scene_mapping" section records the mapping arithmetic derived
from the generated documents (layer span ms, normalised key times,
host text size, ARGB colour) so the Kotlin mapping is checked
against numbers computed here, not against itself.

Re-run:  python3 editor/tools/gen_golden_maki_rig_nova_template.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from apps import maki, nova  # noqa: E402


def transform_dict(t):
    return {"dx": t.dx, "dy": t.dy, "rotation": t.rotation,
            "scale_x": t.scale_x, "scale_y": t.scale_y,
            "opacity": t.opacity, "flip_x": t.flip_x}


def pose_dict(p):
    return {"name": p.name,
            "parts": {k: transform_dict(v)
                      for k, v in sorted(p.parts.items())}}


def part_dict(p):
    return {"name": p.name, "parent": p.parent,
            "pivot": list(p.pivot), "offset": list(p.offset),
            "size": list(p.size), "rest_rotation": p.rest_rotation,
            "rest_scale": list(p.rest_scale), "z": p.z,
            "asset": p.asset}


def state_dict(s):
    return {"name": s.name, "matrix": list(s.matrix),
            "centre": list(s.centre),
            "world_rotation": s.world_rotation, "opacity": s.opacity,
            "z": s.z, "flip_x": s.flip_x,
            "corners": [list(c) for c in s.corners]}


RIG_PARTS = [
    maki.Part("torso", None, (540.0, 960.0), (0.0, 0.0),
              (200.0, 300.0), 0.0, (1.0, 1.0), 1.0, "torso.png"),
    maki.Part("head", "torso", (0.0, -180.0), (0.0, -40.0),
              (120.0, 120.0), 0.0, (1.0, 1.0), 3.0, "head.png"),
    maki.Part("arm_l", "torso", (-110.0, -120.0), (-20.0, 60.0),
              (60.0, 180.0), 10.0, (1.0, 1.0), 2.0, "arm.png"),
    maki.Part("arm_r", "torso", (110.0, -120.0), (20.0, 60.0),
              (60.0, 180.0), -10.0, (1.0, 1.0), 0.0, "arm.png"),
    maki.Part("leg_l", "torso", (-50.0, 150.0), (0.0, 90.0),
              (70.0, 220.0), 0.0, (1.0, 1.0), 0.0, "leg.png"),
    maki.Part("leg_r", "torso", (50.0, 150.0), (0.0, 90.0),
              (70.0, 220.0), 0.0, (0.9, 1.1), 0.0, "leg.png"),
]

POSE = maki.Pose("stride", {
    "torso": maki.PartTransform(dy=-6.0, rotation=5.0, opacity=0.95),
    "head": maki.PartTransform(rotation=12.0, opacity=0.9),
    "arm_l": maki.PartTransform(rotation=-40.0),
    "arm_r": maki.PartTransform(rotation=30.0, flip_x=True),
    "leg_l": maki.PartTransform(rotation=25.0, scale_y=1.05),
    "leg_r": maki.PartTransform(rotation=-25.0),
})


def rig_golden():
    rig = maki.CharacterRig(RIG_PARTS)
    mirrored = POSE.mirrored()
    errors = {}
    for label, parts in (
            ("duplicate", [maki.Part("a"), maki.Part("a")]),
            ("missing_parent", [maki.Part("a", "ghost")]),
            ("cycle", [maki.Part("a", "b"), maki.Part("b", "a")])):
        try:
            maki.CharacterRig(parts)
            errors[label] = None
        except ValueError as e:
            errors[label] = str(e)
    return {
        "parts": [part_dict(p) for p in RIG_PARTS],
        "pose": pose_dict(POSE),
        "evaluate": [state_dict(s) for s in rig.evaluate(POSE)],
        "evaluate_root": [state_dict(s) for s in rig.evaluate(
            POSE, root=(100.0, 50.0), root_rotation=15.0,
            root_scale=1.5)],
        "bounds": list(rig.bounds(POSE)),
        "mirrored_pose": pose_dict(mirrored),
        "mirrored_evaluate": [state_dict(s)
                              for s in rig.evaluate(mirrored)],
        "errors": errors,
    }


TEMPLATE_CASES = [
    ("intro_title",
     {"title": "Hello World", "subtitle": "A subtitle here",
      "background": "file:///media/bg.png"}, "9:16"),
    ("intro_title", {"title": "Solo"}, "1:1"),
    ("slideshow",
     {"photos": ["file:///media/a.jpg", "file:///media/b.jpg",
                 "file:///media/c.jpg"],
      "caption": "Our trip"}, "4:5"),
    ("lyric_video",
     {"lines": [[0.0, 1.5, "line one"], [1.5, 3.0, "둘째 줄 가사"]],
      "background": "file:///media/stage.png"}, "16:9"),
    ("product_promo",
     {"product": "file:///media/product.png",
      "headline": "Big Sale Today", "price": "$19.99",
      "cta": "Shop now"}, "9:16"),
]


def scene_mapping(doc):
    """Host Scene mapping arithmetic, derived from the document.

    Mirrors library/NovaTemplate.kt: layer span in ms (round half
    away from zero via int(x*1000+0.5) for non-negative times),
    keyframe t normalised to the layer span, host text size =
    font_px/3 (renderer multiplies size by 3), colour #rrggbb ->
    #aarrggbb with alpha ff, media scale key = [zoom, zoom].
    """
    layers = []
    for layer in doc["scenes"][0]["layers"]:
        start_ms = int(layer["in"] * 1000 + 0.5)
        end_ms = int(layer["out"] * 1000 + 0.5)
        span = max(1, end_ms - start_ms)
        entry = {"name": layer["name"], "kind": layer["kind"],
                 "start_ms": start_ms, "end_ms": end_ms}
        if layer["kind"] == "text":
            entry["text"] = layer["text"]
            entry["host_size"] = layer["font_px"] / 3
            entry["host_color"] = "#ff" + layer["color"][1:]
        else:
            entry["asset"] = layer["asset"]
        for prop in ("position", "opacity", "scale"):
            if prop in layer:
                entry[prop] = [
                    {"t": (int(k["time"] * 1000 + 0.5) - start_ms)
                     / span,
                     "value": k["value"], "easing": k["easing"]}
                    for k in layer[prop]]
        layers.append(entry)
    return {"title": doc["scenes"][0]["name"], "width": doc["width"],
            "height": doc["height"], "fps": doc["fps"],
            "duration": doc["duration"], "layers": layers}


def nova_golden():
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
    cases = []
    for template_id, values, aspect in TEMPLATE_CASES:
        # lyric lines are (start, end, text) tuples in the original
        vals = dict(values)
        if "lines" in vals:
            vals["lines"] = [tuple(line) for line in vals["lines"]]
        doc = nova.generate_project(template_id, vals, aspect)
        cases.append({"template": template_id, "values": values,
                      "aspect": aspect, "document": doc,
                      "scene_mapping": scene_mapping(doc)})
    return {
        "estimate_text_width": [
            {"text": t, "font_px": px,
             "expected": nova.estimate_text_width(t, px)}
            for t, px in (("Hello", 100.0), ("Hello World", 55.0),
                          ("안녕하세요", 80.0), ("a b c", 40.0),
                          ("", 100.0))],
        "fit_font_size": [
            {"text": t, "slot_w": w, "base_px": b,
             "expected": nova.fit_font_size(t, w, b)}
            for t, w, b in (("Hello", 900.0, 105.6),
                            ("A very long headline indeed", 400.0,
                             96.0),
                            ("안녕하세요 세상", 500.0, 76.8),
                            ("x" * 60, 200.0, 90.0))],
        "templates": cases,
        "errors": errors,
    }


def main():
    golden = {"source": ["apps/maki.py", "apps/nova.py"],
              "rig": rig_golden(), "nova": nova_golden()}
    out = ROOT / "verify" / "golden_maki_rig_nova_template.json"
    out.write_text(json.dumps(golden, indent=1, ensure_ascii=False)
                   + "\n", encoding="utf-8")
    scalars = json.dumps(golden).count(".")
    print(f"wrote {out} ({out.stat().st_size} bytes, ~{scalars} floats)")


if __name__ == "__main__":
    main()
