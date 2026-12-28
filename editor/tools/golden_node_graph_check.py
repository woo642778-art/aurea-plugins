#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0027 Kotlin port.

Re-runs the Python originals (features/group-c/group_c/node_graph.py
and apps/nodevideo.py EffectGraph/effect_types) on the inputs
recorded in verify/golden_node_graph.json and compares against the
recorded outputs.  This guards the numeric oracle the Kotlin
NodeGraphCoreTest embeds; it does NOT execute Kotlin (no JVM
locally -- Kotlin compile/JUnit are not-run until CI).  Regenerate
the oracle with tools/gen_golden_node_graph.py only when a Python
original changes on purpose, and update the Kotlin test in the
same change.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "features", "group-c"))

from group_c.node_graph import (  # noqa: E402
    CycleError, GraphError, NodeGraph, builtin_types, coerce,
    types_compatible,
)
from apps.nodevideo import EffectGraph, effect_types  # noqa: E402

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
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    if isinstance(b, bool):
        return a is b
    if isinstance(b, str):
        return a == b
    return abs(float(a) - float(b)) <= tol


def plain(v):
    if isinstance(v, (tuple, list)):
        return [plain(x) for x in v]
    return v


def results_close(results, recorded):
    if set(results) != set(recorded):
        return False
    return all(set(results[n]) == set(recorded[n]) and
               all(close(plain(results[n][p]), recorded[n][p])
                   for p in recorded[n])
               for n in recorded)


def scalar_graph():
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
    path = os.path.join(ROOT, "verify", "golden_node_graph.json")
    golden = json.load(open(path, encoding="utf-8"))

    check("types_compatible matrix matches", all(
        types_compatible(c["src"], c["dst"]) is c["expected"]
        for c in golden["types_compatible"]))
    check("coerce cases match", all(
        close(plain(coerce(tuple(c["value"]) if isinstance(c["value"], list)
                           else c["value"], c["dst"])), c["expected"])
        for c in golden["coerce"]))
    check("builtin/effect type inventories match",
          sorted(builtin_types()) == golden["builtin_type_names"]
          and sorted(effect_types()) == golden["effect_type_names"])

    case = golden["scalar_graph"]
    g = scalar_graph()
    ok = g.topological_order() == case["topo"]
    for ev in case["evals"]:
        ok = ok and results_close(g.evaluate(ev["time"]), ev["results"])
    ok = ok and sorted(g.dirty_nodes) == case["dirty_after_eval"]
    ok = ok and results_close(g.evaluate(1.3), case["reeval_same_time"])
    g.set_param("freq", "value", 3.0)
    ok = ok and sorted(g.dirty_nodes) == case["dirty_after_param"]
    ok = ok and results_close(g.evaluate(1.3), case["eval_after_param"])
    g.set_param("freq", "value", 3.0)
    ok = ok and sorted(g.dirty_nodes) == case["dirty_after_noop_param"]
    g.set_muted("wave", True)
    ok = ok and results_close(g.evaluate(1.3), case["eval_muted"])
    g.set_muted("wave", False)
    ok = ok and g.disconnect("scaled", "a") is case["disconnect_result"]
    ok = ok and sorted(g.dirty_nodes) == case["dirty_after_disconnect"]
    ok = ok and results_close(g.evaluate(1.3),
                              case["eval_after_disconnect"])
    ok = ok and g.disconnect("scaled", "a") is case["disconnect_missing"]
    check("scalar graph evaluate/incremental/muted/disconnect match", ok)

    g = NodeGraph()
    g.add_node("vec2", "v2", {"x": 3.0, "y": 4.0})
    g.add_node("constant", "z", {"value": 12.0})
    g.add_node("color", "col", {"r": 0.2, "g": 0.4, "b": 0.6, "a": 0.8})
    g.add_node("multiply", "tint", {"b": 0.5})
    g.connect("col", "out", "tint", "a")
    g.add_node("length", "len")
    g.connect("tint", "out", "len", "a")
    g.add_node("normalize", "norm")
    g.connect("tint", "out", "norm", "a")
    g.add_node("split_vec3", "split")
    g.connect("norm", "out", "split", "a")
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
    check("vec/color graph matches",
          g.topological_order() == golden["vec_graph"]["topo"]
          and results_close(g.evaluate(0.0),
                            golden["vec_graph"]["results"]))

    errors = golden["errors"]
    g = NodeGraph()
    g.add_node("add", "a")
    g.add_node("add", "b")
    g.connect("a", "out", "b", "a")
    ok = True
    try:
        g.connect("b", "out", "a", "a")
        ok = False
    except CycleError as e:
        ok = ok and e.path == errors["cycle_path"] \
            and str(e) == errors["cycle_message"]
    ok = ok and [vars(w) for w in g.wires] == \
        errors["wires_after_failed_cycle"]
    try:
        g.connect("a", "out", "a", "b")
        ok = False
    except CycleError as e:
        ok = ok and e.path == errors["self_cycle_path"]
    g.add_node("vec2", "v")
    g.add_node("length", "l")
    g.connect("l", "out", "v", "x")
    g.add_node("split_vec3", "s")
    for name, fn in [
            ("type_mismatch", lambda: g.connect("v", "out", "s", "a")),
            ("unknown_type", lambda: g.add_node("nope")),
            ("duplicate_id", lambda: g.add_node("add", "a")),
            ("bad_src_port", lambda: g.connect("a", "zzz", "b", "b")),
            ("bad_dst_port", lambda: g.connect("a", "out", "b", "zzz")),
            ("no_node", lambda: g.set_param("ghost", "x", 1.0)),
            ("remove_ghost", lambda: g.remove_node("ghost"))]:
        try:
            fn()
            ok = False
        except GraphError as e:
            ok = ok and str(e) == errors[name]
    g.add_node("constant", "c1", {"value": 1.0})
    g.add_node("constant", "c2", {"value": 2.0})
    g.connect("c1", "out", "b", "b")
    g.connect("c2", "out", "b", "b")
    ok = ok and [vars(w) for w in g.wires
                 if w.dst_node == "b" and w.dst_port == "b"] == \
        errors["wires_after_replace"]
    ok = ok and close(g.evaluate(0.0)["b"]["out"],
                      errors["replace_eval_b"])
    g.remove_node("c2")
    ok = ok and sorted(g.dirty_nodes) == errors["dirty_after_remove"]
    ok = ok and close(g.evaluate(0.0)["b"]["out"],
                      errors["eval_after_remove_b"])
    check("cycle/type errors, wire replacement, remove match", ok)

    serial = golden["serial"]
    restored = NodeGraph.from_dict(json.loads(json.dumps(serial["dict"])))
    ok = restored.to_dict() == serial["round_trip_dict"] \
        and results_close(restored.evaluate(0.25), serial["eval"])
    try:
        NodeGraph.from_dict({"version": 2, "nodes": [], "wires": []})
        ok = False
    except GraphError as e:
        ok = ok and str(e) == serial["bad_version"]
    check("serialization round trip matches", ok)

    frames = golden["frames"]

    def frame_ok(build, recorded):
        g = EffectGraph()
        out = build(g)
        return out == recorded["output"] and close(
            plain(g.render(out)), recorded["frame"])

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

    ok = frame_ok(chain, frames["chain"]) \
        and frame_ok(sources, frames["sources"]) \
        and frame_ok(blur_case, frames["blur"])
    check("frame chain/sources/blur match", ok)

    ok = True
    for mode, recorded in frames["blends"].items():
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
        ok = ok and frame_ok(blend_case, recorded)
    check("blend modes match", ok)

    g = EffectGraph()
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
    recorded = frames["mask_transform_gain"]
    ok = close(plain(g.render("gained")), recorded["frame"])
    g.set_audio_value("audio", 1.5)
    ok = ok and close(plain(g.render("gained")),
                      recorded["frame_after_audio"])
    ok = ok and sorted(g.dirty_nodes) == \
        recorded["dirty_after_audio_render"]
    check("luma_mask/transform/gain+audio_value match", ok)

    muted = frames["muted"]
    g = EffectGraph()
    g.add_node("solid", "src", {"width": 2, "height": 2, "r": 0.25})
    g.add_node("invert", "inv")
    g.connect("src", "out", "inv", "image")
    g.set_muted("inv", True)
    ok = close(plain(g.render("inv")), muted["frame"])
    for name, fn in [("render_missing", lambda: g.render("src_missing"))]:
        try:
            fn()
            ok = False
        except GraphError as e:
            ok = ok and str(e) == muted[name]
    g.add_node("constant", "c", {"value": 1.0})
    try:
        g.render("c")
        ok = False
    except GraphError as e:
        ok = ok and str(e) == muted["render_scalar"]
    g2 = EffectGraph()
    g2.add_node("solid", "a", {"width": 2, "height": 2})
    g2.add_node("solid", "b", {"width": 2, "height": 2})
    g2.add_node("blend", "m", {"mode": "bogus"})
    g2.connect("a", "out", "m", "base")
    g2.connect("b", "out", "m", "top")
    try:
        g2.render("m")
        ok = False
    except GraphError as e:
        ok = ok and str(e) == muted["bad_blend_mode"]
    check("muted frame bypass and render errors match", ok)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
