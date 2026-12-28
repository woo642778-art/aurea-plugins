#!/usr/bin/env python3
"""Golden vectors for patch 0027 (node graph engine Kotlin port).

Runs the Python originals only:
  features/group-c/group_c/node_graph.py  (typed graph, cycle
    detection, incremental evaluation, 25 builtin node types)
  apps/nodevideo.py EffectGraph/effect_types (14 frame effect node
    types over RGBA float grids)
Writes editor/verify/golden_node_graph.json with full double
precision.  The Kotlin port is
shared/kotlin/app/absentmotion/nodes/NodeGraphCore.kt; its JUnit
test embeds these vectors.

Re-run:  python3 editor/tools/gen_golden_node_graph.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "features" / "group-c"))

from group_c.node_graph import (  # noqa: E402
    CycleError, GraphError, NodeGraph, builtin_types, coerce,
    types_compatible,
)
from apps.nodevideo import EffectGraph, effect_types  # noqa: E402


def plain(v):
    if isinstance(v, tuple):
        return [plain(x) for x in v]
    if isinstance(v, list):
        return [plain(x) for x in v]
    return v


def results_plain(results):
    return {nid: {p: plain(v) for p, v in outs.items()}
            for nid, outs in results.items()}


def scalar_graph():
    """time -> sin -> *0.5+0.5 -> clamp/mix/smoothstep/power chain."""
    g = NodeGraph()
    g.add_node("time", "t")
    g.add_node("constant", "freq", {"value": 2.0})
    g.add_node("multiply", "phase")
    g.connect("t", "out", "phase", "a")
    g.connect("freq", "out", "phase", "b")
    g.add_node("sin", "wave")
    g.connect("phase", "out", "wave", "a")
    g.add_node("constant", "half", {"value": 0.5})
    g.add_node("multiply", "scaled")
    g.connect("wave", "out", "scaled", "a")
    g.connect("half", "out", "scaled", "b")
    g.add_node("add", "lifted")
    g.connect("scaled", "out", "lifted", "a")
    g.connect("half", "out", "lifted", "b")
    g.add_node("clamp", "clamped", {"min": 0.1, "max": 0.9})
    g.connect("lifted", "out", "clamped", "a")
    g.add_node("smoothstep", "smooth", {"edge0": 0.2, "edge1": 0.8})
    g.connect("clamped", "out", "smooth", "a")
    g.add_node("mix", "mixed", {"b": 10.0, "t": 0.25})
    g.connect("smooth", "out", "mixed", "a")
    g.add_node("power", "pow", {"b": 0.5})
    g.connect("clamped", "out", "pow", "a")
    g.add_node("divide", "divzero", {"b": 0.0})
    g.connect("lifted", "out", "divzero", "a")
    g.add_node("output", "out")
    g.connect("mixed", "out", "out", "value")
    return g


def main():
    golden = {}

    pairs = [("float", "float"), ("float", "vec3"), ("float", "color"),
             ("vec3", "float"), ("vec4", "color"), ("color", "vec4"),
             ("vec2", "vec3"), ("bool", "float"), ("any", "vec2"),
             ("vec3", "any"), ("bool", "bool")]
    golden["types_compatible"] = [
        {"src": s, "dst": d, "expected": types_compatible(s, d)}
        for s, d in pairs]

    golden["coerce"] = [
        {"value": plain(v), "dst": d, "expected": plain(coerce(v, d))}
        for v, d in [(2.5, "vec3"), ((1.0, 2.0), "vec4"),
                     ((1.0, 2.0, 3.0, 4.0), "float"), (0.0, "bool"),
                     (3, "bool"), ((), "vec2"), ((7.0,), "vec3"),
                     ("x", "any")]]

    golden["builtin_type_names"] = sorted(builtin_types())
    golden["effect_type_names"] = sorted(effect_types())

    # -- scalar graph: evaluate at several times, incremental dirty --
    g = scalar_graph()
    case = {"topo": g.topological_order(), "evals": []}
    for t in (0.0, 0.25, 1.3):
        case["evals"].append({"time": t,
                              "results": results_plain(g.evaluate(t))})
    # Same time again: nothing dirty, cached results identical.
    case["dirty_after_eval"] = sorted(g.dirty_nodes)
    case["reeval_same_time"] = results_plain(g.evaluate(1.3))
    # Param change dirties exactly the downstream cone.
    g.set_param("freq", "value", 3.0)
    case["dirty_after_param"] = sorted(g.dirty_nodes)
    case["eval_after_param"] = results_plain(g.evaluate(1.3))
    # No-op param set dirties nothing.
    g.set_param("freq", "value", 3.0)
    case["dirty_after_noop_param"] = sorted(g.dirty_nodes)
    # Muted bypass: wave passes phase through.
    g.set_muted("wave", True)
    case["eval_muted"] = results_plain(g.evaluate(1.3))
    g.set_muted("wave", False)
    # Disconnect falls back to the param default (a=0.0).
    case["disconnect_result"] = g.disconnect("scaled", "a")
    case["dirty_after_disconnect"] = sorted(g.dirty_nodes)
    case["eval_after_disconnect"] = results_plain(g.evaluate(1.3))
    case["disconnect_missing"] = g.disconnect("scaled", "a")
    golden["scalar_graph"] = case

    # -- vec / color graph -------------------------------------------
    g = NodeGraph()
    g.add_node("vec2", "v2", {"x": 3.0, "y": 4.0})
    g.add_node("constant", "z", {"value": 12.0})
    g.add_node("color", "col", {"r": 0.2, "g": 0.4, "b": 0.6, "a": 0.8})
    g.add_node("multiply", "tint", {"b": 0.5})
    g.connect("col", "out", "tint", "a")
    # any -> vec3 coerce truncates the RGBA tuple to xyz.
    g.add_node("length", "len")
    g.connect("tint", "out", "len", "a")
    g.add_node("normalize", "norm")
    g.connect("tint", "out", "norm", "a")
    g.add_node("split_vec3", "split")
    g.connect("norm", "out", "split", "a")
    # float -> vec3 broadcast coerce.
    g.add_node("length", "len_broadcast")
    g.connect("z", "out", "len_broadcast", "a")
    g.add_node("add", "broadcast")
    g.connect("col", "out", "broadcast", "a")
    g.connect("z", "out", "broadcast", "b")
    g.add_node("negate", "neg")
    g.connect("v2", "out", "neg", "a")
    g.add_node("fract", "frac", {"a": -1.25})
    g.add_node("floor", "flr", {"a": -1.25})
    g.add_node("sqrt", "root", {"a": -4.0})
    g.add_node("power", "negpow", {"a": -8.0, "b": 1.0 / 3.0})
    g.add_node("min", "mn", {"a": 3.0, "b": -2.0})
    g.add_node("max", "mx", {"a": 3.0, "b": -2.0})
    g.add_node("subtract", "sub", {"a": 1.5, "b": 2.25})
    g.add_node("cos", "cosn", {"a": 0.7})
    g.add_node("abs", "absn", {"a": -0.3})
    golden["vec_graph"] = {"topo": g.topological_order(),
                           "results": results_plain(g.evaluate(0.0))}

    # -- errors --------------------------------------------------------
    errors = {}
    g = NodeGraph()
    g.add_node("add", "a")
    g.add_node("add", "b")
    g.connect("a", "out", "b", "a")
    try:
        g.connect("b", "out", "a", "a")
    except CycleError as e:
        errors["cycle_path"] = e.path
        errors["cycle_message"] = str(e)
    errors["wires_after_failed_cycle"] = [vars(w) for w in g.wires]
    try:
        g.connect("a", "out", "a", "b")
    except CycleError as e:
        errors["self_cycle_path"] = e.path
    g.add_node("vec2", "v")
    g.add_node("length", "l")
    try:
        g.connect("l", "out", "v", "x")   # float -> float is fine
        errors["float_to_float"] = "ok"
    except GraphError as e:
        errors["float_to_float"] = str(e)
    g.add_node("split_vec3", "s")
    try:
        g.connect("v", "out", "s", "a")   # vec2 -> vec3 mismatch
    except GraphError as e:
        errors["type_mismatch"] = str(e)
    for name, fn in [
            ("unknown_type", lambda: g.add_node("nope")),
            ("duplicate_id", lambda: g.add_node("add", "a")),
            ("bad_src_port", lambda: g.connect("a", "zzz", "b", "b")),
            ("bad_dst_port", lambda: g.connect("a", "out", "b", "zzz")),
            ("no_node", lambda: g.set_param("ghost", "x", 1.0)),
            ("remove_ghost", lambda: g.remove_node("ghost"))]:
        try:
            fn()
            errors[name] = "NO ERROR"
        except GraphError as e:
            errors[name] = str(e)
    # Wire replacement: one wire per input.
    g.add_node("constant", "c1", {"value": 1.0})
    g.add_node("constant", "c2", {"value": 2.0})
    g.connect("c1", "out", "b", "b")
    g.connect("c2", "out", "b", "b")
    errors["wires_after_replace"] = [vars(w) for w in g.wires
                                     if w.dst_node == "b"
                                     and w.dst_port == "b"]
    errors["replace_eval_b"] = plain(g.evaluate(0.0)["b"]["out"])
    # remove_node dirties downstream, drops wires/cache.
    g.remove_node("c2")
    errors["dirty_after_remove"] = sorted(g.dirty_nodes)
    errors["eval_after_remove_b"] = plain(g.evaluate(0.0)["b"]["out"])
    golden["errors"] = errors

    # -- serialization round trip --------------------------------------
    g = scalar_graph()
    g.nodes["wave"].label = "wave!"
    g.nodes["wave"].position = (10.0, 20.0)
    g.evaluate(0.5)  # _time param must not serialize
    data = g.to_dict()
    restored = NodeGraph.from_dict(json.loads(json.dumps(data)))
    golden["serial"] = {
        "dict": data,
        "round_trip_dict": restored.to_dict(),
        "eval": results_plain(restored.evaluate(0.25)),
    }
    try:
        NodeGraph.from_dict({"version": 2, "nodes": [], "wires": []})
        golden["serial"]["bad_version"] = "NO ERROR"
    except GraphError as e:
        golden["serial"]["bad_version"] = str(e)

    # -- frame effect graph --------------------------------------------
    def frame_case(build):
        g = EffectGraph()
        out = build(g)
        return {"output": out, "frame": plain(g.render(out))}

    def chain(g):
        g.add_node("solid", "src", {"width": 4, "height": 3,
                                    "r": 0.8, "g": 0.4, "b": 0.2,
                                    "a": 0.9})
        g.add_node("brightness_contrast", "bc",
                   {"brightness": 0.1, "contrast": 1.5})
        g.connect("src", "out", "bc", "image")
        g.add_node("saturation", "sat", {"amount": 0.5})
        g.connect("bc", "out", "sat", "image")
        g.add_node("invert", "inv")
        g.connect("sat", "out", "inv", "image")
        g.add_node("frame_output", "out")
        g.connect("inv", "out", "out", "image")
        return "out"

    def sources(g):
        g.add_node("gradient", "grad", {"width": 4, "height": 2,
                                        "r0": 0.0, "g0": 0.25, "b0": 0.5,
                                        "r1": 1.0, "g1": 0.75, "b1": 0.0})
        g.add_node("checker", "chk", {"width": 4, "height": 4, "cell": 2,
                                      "r0": 0.1, "g0": 0.2, "b0": 0.3,
                                      "r1": 0.9, "g1": 0.8, "b1": 0.7})
        g.add_node("threshold", "thr", {"level": 0.45})
        g.connect("grad", "out", "thr", "image")
        return "thr"

    def blur_case(g):
        g.add_node("checker", "chk", {"width": 5, "height": 5, "cell": 1,
                                      "r0": 0.0, "g0": 0.0, "b0": 0.0,
                                      "r1": 1.0, "g1": 1.0, "b1": 1.0})
        g.add_node("blur", "blr", {"radius": 1.0})
        g.connect("chk", "out", "blr", "image")
        return "blr"

    blends = {}
    for mode in ("normal", "add", "multiply", "screen", "difference",
                 "overlay"):
        def blend_case(g, mode=mode):
            g.add_node("solid", "base", {"width": 3, "height": 2,
                                         "r": 0.3, "g": 0.6, "b": 0.9,
                                         "a": 1.0})
            g.add_node("gradient", "top", {"width": 3, "height": 2,
                                           "vertical": True})
            g.add_node("blend", "mix", {"mode": mode, "opacity": 0.75})
            g.connect("base", "out", "mix", "base")
            g.connect("top", "out", "mix", "top")
            return "mix"
        blends[mode] = frame_case(blend_case)

    def mask_transform_gain(g):
        g.add_node("gradient", "img", {"width": 4, "height": 3})
        g.add_node("gradient", "msk", {"width": 4, "height": 3,
                                       "vertical": True,
                                       "r0": 1.0, "g0": 1.0, "b0": 1.0,
                                       "r1": 0.0, "g1": 0.0, "b1": 0.0})
        g.add_node("luma_mask", "masked")
        g.connect("img", "out", "masked", "image")
        g.connect("msk", "out", "masked", "mask")
        g.add_node("transform", "moved", {"dx": 1.0, "dy": -1.0,
                                          "scale": 2.0})
        g.connect("masked", "out", "moved", "image")
        g.add_node("audio_value", "audio", {"value": 0.5})
        g.add_node("gain", "gained")
        g.connect("moved", "out", "gained", "image")
        g.connect("audio", "out", "gained", "amount")
        return "gained"

    g = EffectGraph()
    out = mask_transform_gain(g)
    mask_case = {"output": out, "frame": plain(g.render(out))}
    g.set_audio_value("audio", 1.5)
    mask_case["frame_after_audio"] = plain(g.render(out))
    mask_case["dirty_after_audio_render"] = sorted(g.dirty_nodes)

    # Muted frame node bypass + render() type error.
    g = EffectGraph()
    g.add_node("solid", "src", {"width": 2, "height": 2, "r": 0.25})
    g.add_node("invert", "inv")
    g.connect("src", "out", "inv", "image")
    g.set_muted("inv", True)
    muted_case = {"frame": plain(g.render("inv"))}
    try:
        g.render("src_missing")
        muted_case["render_missing"] = "NO ERROR"
    except GraphError as e:
        muted_case["render_missing"] = str(e)
    g.add_node("constant", "c", {"value": 1.0})
    try:
        g.render("c")
        muted_case["render_scalar"] = "NO ERROR"
    except GraphError as e:
        muted_case["render_scalar"] = str(e)
    try:
        g2 = EffectGraph()
        g2.add_node("solid", "a", {"width": 2, "height": 2})
        g2.add_node("solid", "b", {"width": 2, "height": 2})
        g2.add_node("blend", "m", {"mode": "bogus"})
        g2.connect("a", "out", "m", "base")
        g2.connect("b", "out", "m", "top")
        g2.render("m")
        muted_case["bad_blend_mode"] = "NO ERROR"
    except GraphError as e:
        muted_case["bad_blend_mode"] = str(e)

    golden["frames"] = {
        "chain": frame_case(chain),
        "sources": frame_case(sources),
        "blur": frame_case(blur_case),
        "blends": blends,
        "mask_transform_gain": mask_case,
        "muted": muted_case,
    }

    out = ROOT / "verify" / "golden_node_graph.json"
    out.write_text(json.dumps(golden, indent=1) + "\n", encoding="utf-8")
    scalars = json.dumps(golden).count(".")
    print(f"wrote {out} ({out.stat().st_size} bytes, ~{scalars} decimals)")


if __name__ == "__main__":
    main()
