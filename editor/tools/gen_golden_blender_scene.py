#!/usr/bin/env python3
"""Golden vectors for patch 0026 (Blender scene/material/NLA Kotlin port).

Runs the Python original (foundation/blender.py) only; writes
editor/verify/golden_blender_scene.json with full double precision.

Scope: Scene/SceneObject (parent chain, parent-inverse, evaluation
order, world matrices, evaluated meshes through the modifier stack),
MaterialNodes (value/rgb/texcoord/mapping/checker/math/mix/color-ramp/
principled/output) and FCurve/Action/NLAStrip/evaluate_nla/
apply_pose_to_object.  Render tiling stays Python-only (no host entry
point reaches it).

Re-run:  python3 editor/tools/gen_golden_blender_scene.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "foundation"))

import blender as bl  # noqa: E402


def flat(matrix):
    return [v for row in matrix for v in row]


def error_of(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001 - recording the oracle message
        return f"{type(e).__name__}: {e}"
    return None


def scene_case():
    scene = bl.Scene(name="Golden", frame_current=7, fps=30.0,
                     resolution=(1280, 720), camera="Cam", objects=[
        bl.SceneObject("Child", "MESH", location=(0.5, -1.0, 2.0),
                       rotation_euler=(0.0, 0.0, 0.7), scale=(1.0, 2.0, 1.0),
                       parent="Root",
                       mesh=bl.Mesh.cube(2.0, (1.5, 0.0, 0.0)),
                       modifiers=[("mirror", {"axis": 0})]),
        bl.SceneObject("Root", "EMPTY", location=(1.0, 2.0, 3.0),
                       rotation_euler=(0.1, 0.2, 0.3), scale=(2.0, 1.0, 1.0)),
        bl.SceneObject("GrandChild", "MESH", location=(1.0, 0.0, 0.0),
                       parent="Child", mesh=bl.Mesh.cube(1.0),
                       parent_inverse=bl.compose_trs((0.0, 1.0, 0.0),
                                                     (0.0, 0.0, 0.5))),
        bl.SceneObject("Hidden", "MESH", parent="Root",
                       mesh=bl.Mesh.cube(1.0), hide_render=True),
        bl.SceneObject("Cam", "CAMERA", location=(0.0, -6.0, 2.0),
                       parent="Root"),
        bl.SceneObject("NoMesh", "MESH", parent="Root"),
    ])
    world = scene.world_matrices()
    evaluated = scene.evaluated_meshes()
    return {
        "evaluation_order": [o.name for o in scene.evaluation_order()],
        "world_matrices": {name: flat(m) for name, m in world.items()},
        "local_matrices": {o.name: flat(o.local_matrix())
                           for o in scene.objects},
        "evaluated": {name: {"vertices": [list(v) for v in mesh.vertices],
                             "faces": [list(f) for f in mesh.faces]}
                      for name, mesh in evaluated.items()},
        "errors": {
            "duplicate": error_of(lambda: bl.Scene(objects=[
                bl.SceneObject("A"), bl.SceneObject("A")]).evaluation_order()),
            "unknown_parent": error_of(lambda: bl.Scene(objects=[
                bl.SceneObject("A", parent="B")]).evaluation_order()),
            "cycle": error_of(lambda: bl.Scene(objects=[
                bl.SceneObject("A", parent="B"),
                bl.SceneObject("B", parent="A")]).evaluation_order()),
            "unknown_object": error_of(lambda: scene.object("Nope")),
        },
    }


def material_graph():
    return bl.MaterialNodes({
        "coord": bl.ShaderNode("texcoord"),
        "map": bl.ShaderNode("mapping",
                             {"location": (0.1, -0.2, 0.0),
                              "scale": (2.0, 3.0, 1.0), "rotation_z": 0.4},
                             {"vector": ("coord", "uv")}),
        "scaleVal": bl.ShaderNode("value", {"value": 3.5}),
        "check": bl.ShaderNode("checker",
                               {"color1": (0.9, 0.2, 0.1),
                                "color2": (0.1, 0.3, 0.8)},
                               {"vector": ("map", "vector"),
                                "scale": ("scaleVal", "value")}),
        "ramp": bl.ShaderNode("color_ramp",
                              {"stops": [(0.0, (0.0, 0.0, 0.0)),
                                         (0.5, (1.0, 0.5, 0.0)),
                                         (1.0, (1.0, 1.0, 1.0))]},
                              {"fac": ("check", "fac")}),
        "facVal": bl.ShaderNode("value", {"value": 0.25}),
        "rgbnode": bl.ShaderNode("rgb", {"color": (0.2, 0.4, 0.6)}),
        "mixnode": bl.ShaderNode("mix", {},
                                 {"fac": ("facVal", "value"),
                                  "a": ("ramp", "color"),
                                  "b": ("rgbnode", "color")}),
        "principled": bl.ShaderNode("principled",
                                    {"roughness": 0.35, "metallic": 0.8,
                                     "alpha": 0.9},
                                    {"base_color": ("mixnode", "result")}),
        "output": bl.ShaderNode("output", {},
                                {"surface": ("principled", "bsdf")}),
    })


def material_case():
    graph = material_graph()
    samples = [
        {"uv": (0.3, 0.7)},
        {"uv": (0.9, 0.1), "normal": (0.2, 0.3, 1.0),
         "view_dir": (0.5, 0.0, 1.0), "light_dir": (-0.4, 0.2, 1.0),
         "light_color": (1.0, 0.8, 0.6)},
        {"uv": (0.0, 0.0), "normal": (0.0, 0.0, 1.0),
         "light_dir": (0.0, 0.0, -1.0)},
        {"uv": (-0.4, 1.3)},
    ]
    out = {"samples": [], "math": {}, "nodes": {}, "principled": [],
           "errors": {}}
    for s in samples:
        result = graph.evaluate(**s)
        out["samples"].append({"input": {k: list(v) for k, v in s.items()},
                               "color": list(result["color"])})

    math_cases = [
        ("add", 1.5, 2.25, False), ("subtract", 1.5, 2.25, False),
        ("multiply", -3.0, 0.5, False), ("divide", 7.0, 2.0, False),
        ("divide_zero", 7.0, 0.0, False), ("power", 2.0, 0.5, False),
        ("min", 3.0, -1.0, False), ("max", 3.0, -1.0, False),
        ("sin", 0.7, 0.0, False), ("cos", 0.7, 0.0, False),
        ("abs", -2.5, 0.0, False), ("sqrt", 2.0, 0.0, False),
        ("sqrt_negative", -2.0, 0.0, False), ("floor", -1.25, 0.0, False),
        ("fract", -1.25, 0.0, False), ("modulo", -7.0, 3.0, False),
        ("modulo_negative_divisor", 7.0, -3.0, False),
        ("modulo_zero", 7.0, 0.0, False),
        ("smoothstep_mid", 0.25, 0.0, False),
        ("smoothstep_below", -0.5, 0.0, False),
        ("smoothstep_above", 1.5, 0.0, False),
        ("add_clamped", 1.5, 2.25, True),
        ("subtract_clamped", -1.5, 2.25, True),
    ]
    for name, a, b, clamp in math_cases:
        op = name.split("_")[0]
        node = bl.MaterialNodes(
            {"m": bl.ShaderNode("math", {"operation": op, "a": a, "b": b,
                                         "clamp": clamp})}, output="m")
        out["math"][name] = {"a": a, "b": b, "clamp": clamp,
                             "value": node.evaluate()["value"]}

    def single(node, **kw):
        return bl.MaterialNodes({"n": node}, output="n").evaluate(**kw)

    checker = bl.ShaderNode("checker", {"scale": 5.0,
                                        "color1": (0.8, 0.8, 0.8),
                                        "color2": (0.2, 0.2, 0.2)})
    out["nodes"]["checker"] = [
        {"uv": list(uv), "color": list(single(checker, uv=uv)["color"]),
         "fac": single(checker, uv=uv)["fac"]}
        for uv in [(0.1, 0.1), (0.3, 0.1), (-0.1, 0.1), (1.0, 1.0)]]
    mapping = bl.ShaderNode("mapping", {"location": (0.1, -0.2, 0.0),
                                        "scale": (2.0, 3.0, 1.0),
                                        "rotation_z": 0.4})
    out["nodes"]["mapping"] = [
        {"uv": list(uv), "vector": list(single(mapping, uv=uv)["vector"])}
        for uv in [(0.5, 0.5), (0.0, 0.0), (1.0, 0.25)]]
    ramp = bl.ShaderNode("color_ramp",
                         {"stops": [(1.0, (1.0, 1.0, 1.0)),
                                    (0.0, (0.0, 0.0, 0.0)),
                                    (0.5, (1.0, 0.5, 0.0))]})
    out["nodes"]["color_ramp"] = []
    for fac in (-0.5, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5):
        node = bl.ShaderNode("color_ramp",
                             {"stops": ramp.params["stops"], "fac": fac})
        result = single(node)
        out["nodes"]["color_ramp"].append(
            {"fac": fac, "color": list(result["color"]),
             "alpha": result["alpha"]})
    mix_scalar = bl.ShaderNode("mix", {"fac": 0.3, "a": 2.0, "b": 5.0})
    out["nodes"]["mix_scalar"] = single(mix_scalar)["result"]
    mix_color = bl.ShaderNode("mix", {"fac": 1.5, "a": (0.0, 0.0, 0.0),
                                      "b": (1.0, 0.5, 0.25)})
    out["nodes"]["mix_color_clamped"] = list(single(mix_color)["result"])
    texcoord = single(bl.ShaderNode("texcoord"), uv=(0.2, 0.8),
                      object_coord=(1.0, 2.0, 3.0), normal=(0.0, 3.0, 4.0))
    out["nodes"]["texcoord"] = {k: list(v) for k, v in texcoord.items()}

    principled_cases = [
        {"base_color": (0.8, 0.2, 0.1), "roughness": 0.3, "metallic": 0.9,
         "alpha": 0.8},
        {"base_color": (0.8, 0.2, 0.1), "roughness": 1.0, "metallic": 0.0},
        {"base_color": (1.0, 1.0, 1.0), "roughness": 0.01, "metallic": 1.0},
        {"base_color": (0.5, 0.5, 0.5), "roughness": 0.5, "metallic": 0.0},
    ]
    dirs = [
        {},
        {"normal": (0.0, 0.0, 1.0), "view_dir": (1.0, 0.0, 1.0),
         "light_dir": (-1.0, 0.0, 1.0), "light_color": (2.0, 1.0, 0.5)},
        {"light_dir": (0.0, 0.0, -1.0)},
        {"normal": (1.0, 0.0, 0.0), "view_dir": (0.0, 0.0, 1.0),
         "light_dir": (1.0, 1.0, 0.0)},
    ]
    for params in principled_cases:
        for d in dirs:
            node = bl.ShaderNode("principled", dict(params))
            result = single(node, **d)["bsdf"]
            out["principled"].append(
                {"params": {k: (list(v) if isinstance(v, tuple) else v)
                            for k, v in params.items()},
                 "dirs": {k: list(v) for k, v in d.items()},
                 "bsdf": list(result)})

    out["errors"] = {
        "cycle": error_of(lambda: bl.MaterialNodes({
            "a": bl.ShaderNode("mix", {}, {"a": ("b", "result")}),
            "b": bl.ShaderNode("mix", {}, {"a": ("a", "result")}),
            "output": bl.ShaderNode("output", {},
                                    {"surface": ("a", "result")}),
        }).evaluate()),
        "unknown_node": error_of(lambda: bl.MaterialNodes(
            {}, output="nope").evaluate()),
        "unknown_type": error_of(lambda: single(bl.ShaderNode("bogus"))),
        "unknown_math": error_of(lambda: single(
            bl.ShaderNode("math", {"operation": "bogus"}))),
        "zero_normal": error_of(lambda: graph.evaluate(normal=(0, 0, 0))),
    }
    return out


def fcurve_case():
    frames = [-5.0, 0.0, 2.5, 5.0, 7.5, 10.0, 15.0, 20.0, 25.0]
    curves = {
        "bezier_auto": bl.FCurve("location", 0, [
            bl.FKeyframe(0.0, 0.0), bl.FKeyframe(10.0, 5.0),
            bl.FKeyframe(20.0, 5.0)]),
        "bezier_handles": bl.FCurve("location", 1, [
            bl.FKeyframe(0.0, 0.0, handle_right=(2.0, 4.0)),
            bl.FKeyframe(10.0, 10.0, handle_left=(8.0, 6.0))]),
        "linear": bl.FCurve("scale", 0, [
            bl.FKeyframe(0.0, 1.0, "linear"),
            bl.FKeyframe(10.0, 3.0, "linear"),
            bl.FKeyframe(20.0, 2.0, "linear")]),
        "constant": bl.FCurve("scale", 1, [
            bl.FKeyframe(0.0, 1.0, "constant"),
            bl.FKeyframe(10.0, 3.0, "constant")]),
        "single": bl.FCurve("scale", 2, [bl.FKeyframe(4.0, 9.0)]),
        "empty": bl.FCurve("scale", 2, []),
        "unsorted": bl.FCurve("location", 2, [
            bl.FKeyframe(10.0, 10.0, "linear"),
            bl.FKeyframe(0.0, 0.0, "linear")]),
    }
    return {"frames": frames,
            "values": {name: [fc.value_at(f) for f in frames]
                       for name, fc in curves.items()}}


def nla_case():
    action = bl.Action("Wave", [
        bl.FCurve("location", 0, [bl.FKeyframe(0.0, 0.0, "linear"),
                                  bl.FKeyframe(10.0, 10.0, "linear")]),
        bl.FCurve("rotation_euler", 2, [bl.FKeyframe(0.0, 0.0),
                                        bl.FKeyframe(10.0, 1.0)]),
        bl.FCurve("scale", 0, []),
    ])
    add_action = bl.Action("Lift", [
        bl.FCurve("location", 0, [bl.FKeyframe(0.0, 2.0, "linear"),
                                  bl.FKeyframe(5.0, 4.0, "linear")]),
        bl.FCurve("location", 1, [bl.FKeyframe(0.0, -1.0, "constant"),
                                  bl.FKeyframe(5.0, 3.0, "constant")]),
    ])
    strips = [
        bl.NLAStrip(action, start_frame=5.0, scale=2.0, influence=0.5,
                    blend_in=4.0, blend_out=4.0),
        bl.NLAStrip(add_action, start_frame=0.0, repeat=3.0,
                    blend_type="add", influence=0.25),
        bl.NLAStrip(action, start_frame=0.0, muted=True),
    ]
    frames = [0.0, 5.0, 7.0, 10.0, 15.0, 21.0, 25.0, 30.0]
    base = {("location", 0): 100.0, ("scale", 1): 2.0}
    poses = []
    for frame in frames:
        pose = bl.evaluate_nla(strips, frame, base)
        poses.append({f"{path}[{index}]": value
                      for (path, index), value in sorted(pose.items())})
    obj = bl.SceneObject("Posed", location=(1.0, 2.0, 3.0),
                         rotation_euler=(0.1, 0.2, 0.3), scale=(1.0, 1.0, 1.0))
    bl.apply_pose_to_object(obj, {("location", 1): 9.0,
                                  ("rotation_euler", 0): -0.5,
                                  ("scale", 2): 4.0,
                                  ("bogus", 0): 7.0, ("location", 5): 7.0})
    return {
        "action_range": list(action.frame_range),
        "empty_action_range": list(bl.Action("Empty").frame_range),
        "action_evaluate": {f"{p}[{i}]": v for (p, i), v in
                            sorted(action.evaluate(5.0).items())},
        "strips": [{"length": s.length, "end_frame": s.end_frame,
                    "influence": [s.influence_at(f) for f in frames],
                    "action_frame": [s.action_frame(f) for f in frames]}
                   for s in strips],
        "frames": frames,
        "poses": poses,
        "applied_pose": {"location": list(obj.location),
                         "rotation_euler": list(obj.rotation_euler),
                         "scale": list(obj.scale)},
        "errors": {
            "unknown_blend": error_of(lambda: bl.evaluate_nla(
                [bl.NLAStrip(action, 0.0, blend_type="bogus")], 1.0)),
        },
    }


def main():
    golden = {
        "source": "foundation/blender.py",
        "scene": scene_case(),
        "material": material_case(),
        "fcurve": fcurve_case(),
        "nla": nla_case(),
    }
    path = ROOT / "verify" / "golden_blender_scene.json"
    path.write_text(json.dumps(golden, indent=1) + "\n", encoding="utf-8")

    def count(value):
        if isinstance(value, dict):
            return sum(count(v) for v in value.values())
        if isinstance(value, list):
            return sum(count(v) for v in value)
        return 1 if isinstance(value, (int, float)) else 0

    print(f"wrote {path} numeric scalars={count(golden)}")


if __name__ == "__main__":
    main()
