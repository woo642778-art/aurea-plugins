#!/usr/bin/env python3
"""Golden vectors for patch 0017 (Keyflow easing/tangent + AE keyframe/
expression foundation Kotlin port). Runs the Python originals only;
writes editor/verify/golden_keyflow_ae.json with full double precision
(json.dump uses repr -> shortest round-trip representation).

Re-run:  python3 editor/tools/gen_golden_keyflow_ae.py
"""
import json
import sys
from pathlib import Path

ROOT = Path.home() / "workspace/aurea-plugins/editor"
sys.path.insert(0, str(ROOT))            # apps.keyflow
sys.path.insert(0, str(ROOT / "foundation"))  # ae

from apps import keyflow as kf           # noqa: E402
import ae                                # noqa: E402


def conv(v):
    """tuple->list recursively; bool/float/str/None pass through."""
    if isinstance(v, (list, tuple)):
        return [conv(x) for x in v]
    return v


def kf_key(k):
    return {"time": k.time, "value": k.value, "mode": k.mode,
            "ease_out": list(k.ease_out),
            "influence_in": k.influence_in,
            "influence_out": k.influence_out,
            "selected": k.selected}


def kf_case(name, track, query_times, op=None, before=None):
    case = {"name": name, "keys": [kf_key(k) for k in track.keys],
            "queries": [{"t": t, "expected": track.value_at(t)}
                        for t in query_times]}
    if op is not None:
        case["op"] = op
        case["keys_before"] = before
    return case


def ae_kf(k):
    return {"time": k.time, "value": conv(k.value), "interp": k.interp,
            "out_handle": conv(k.out_handle), "in_handle": conv(k.in_handle)}


def ae_case(name, track, query_times, velocity_times=()):
    return {"name": name, "static": conv(track.static),
            "keyframes": [ae_kf(k) for k in track.keyframes],
            "queries": [{"t": t, "expected": conv(track.value_at(t))}
                        for t in query_times],
            "velocity_queries": [
                {"t": t, "expected": conv(track.velocity_at(t))}
                for t in velocity_times]}


out = {"meta": {
    "purpose": "patch 0017 Kotlin port numeric-equivalence golden vectors",
    "sources": ["editor/apps/keyflow.py", "editor/foundation/ae.py"],
    "precision": "IEEE-754 double, json repr (shortest round-trip)",
    "suggested_tolerance": {
        "bezier_ease": "1e-6 abs (solver stops at |x-u|<1e-7, max 40 iters)",
        "ae_bezier": "1e-9 abs (solver stops at |err|<1e-12, max 64 iters)",
        "wiggle_random": "1e-9 rel if sin/floor match; else 1e-6 "
                         "(hash uses sin(seed*127.1+i*311.7)*43758.5453)",
        "exact": "linear/hold/tangent-op state: bit-exact expected"},
}}

# ---------------------------------------------------------- 1. easing
us = [i / 10 for i in range(11)]
out["easing_presets"] = {
    name: {"points": list(pts),
           "samples": [{"u": u, "expected": kf.bezier_ease(pts, u)}
                       for u in us]}
    for name, pts in kf.EASING_PRESETS.items()}

custom = [(0.1, 0.9, 0.2, 0.1), (0.9, -0.5, 0.1, 1.5),
          (0.0, 2.0, 1.0, -1.0), (1.0, 0.0, 0.0, 1.0),
          (0.33, 0.0, 0.67, 1.0)]
out["bezier_ease_custom"] = [
    {"points": list(p),
     "samples": [{"u": u, "expected": kf.bezier_ease(p, u)}
                 for u in [-0.5, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5]]}
    for p in custom]

# ------------------------------------------------- 2. keyflow tracks
def base_track():
    return kf.KeyTrack([kf.Key(0.0, 0.0), kf.Key(1.0, 10.0),
                        kf.Key(2.0, 0.0), kf.Key(3.0, 10.0)])

kf_cases = []
Q = [-1.0, 0.0, 0.25, 0.5, 0.9, 1.0, 1.5, 2.75, 3.0, 99.0]
kf_cases.append(kf_case("auto_default_ease_in_out", base_track(), Q))

t = base_track(); t.set_tangent_mode("linear")
kf_cases.append(kf_case("all_linear", t, Q))
t = base_track(); t.set_tangent_mode("hold")
kf_cases.append(kf_case("all_hold", t, Q))
t = kf.KeyTrack([])
kf_cases.append(kf_case("empty_track_returns_0", t, [0.0, 1.5]))
t = kf.KeyTrack([kf.Key(2.0, 7.5)])
kf_cases.append(kf_case("single_key_clamps", t, [0.0, 2.0, 5.0]))
t = base_track(); t.apply_easing("ease_out_back")
kf_cases.append(kf_case("apply_ease_out_back_overshoot", t, Q))
t = base_track(); t.apply_easing("anticipate", keys=[t.keys[0], t.keys[2]])
kf_cases.append(kf_case("apply_anticipate_partial", t, Q))
# negative-going segment + back easing (undershoot below start value)
t = kf.KeyTrack([kf.Key(0.0, 100.0, ease_out=kf.EASING_PRESETS["ease_in_back"]),
                 kf.Key(2.0, -50.0)])
kf_cases.append(kf_case("ease_in_back_negative_segment", t,
                        [0.0, 0.4, 1.0, 1.6, 2.0]))
out["keyflow_tracks"] = kf_cases

# ------------------------------------------- 3. tangent-mode operations
ops = []

def op_case(name, track, op_desc, fn, query_times=Q):
    before = [kf_key(k) for k in track.keys]
    fn(track)
    ops.append(kf_case(name, track, query_times, op=op_desc, before=before))

op_case("set_tangent_hold_key0", base_track(),
        {"fn": "set_tangent_mode", "mode": "hold", "key_indices": [0]},
        lambda t: t.set_tangent_mode("hold", keys=[t.keys[0]]))
op_case("set_tangent_auto_resets_ease_and_influence", base_track(),
        {"fn": "set_tangent_mode", "mode": "auto", "key_indices": [1],
         "note": "pre-state: key1 ease_out=snap, influences 0.9/0.1"},
        lambda t: (setattr(t.keys[1], "ease_out", kf.EASING_PRESETS["snap"]),
                   setattr(t.keys[1], "influence_in", 0.9),
                   setattr(t.keys[1], "influence_out", 0.1),
                   t.set_tangent_mode("auto", keys=[t.keys[1]])))
# NOTE: keys_before above is taken before the pre-state mutation for the
# auto-reset case; fix it up explicitly below.
ops[-1]["keys_before"][1]["ease_out"] = list(kf.EASING_PRESETS["snap"])
ops[-1]["keys_before"][1]["influence_in"] = 0.9
ops[-1]["keys_before"][1]["influence_out"] = 0.1

op_case("apply_easing_unholds_hold_and_linear", base_track(),
        {"fn": "apply_easing", "preset": "ease_out", "key_indices": [0, 1],
         "note": "pre-state: key0 hold, key1 linear -> both become auto"},
        lambda t: (t.set_tangent_mode("hold", keys=[t.keys[0]]),
                   t.set_tangent_mode("linear", keys=[t.keys[1]]),
                   t.apply_easing("ease_out", keys=[t.keys[0], t.keys[1]])))
ops[-1]["keys_before"][0]["mode"] = "hold"
ops[-1]["keys_before"][1]["mode"] = "linear"

def _cont_out(t):
    t.keys[1].mode = "continuous"
    t.drag_handle(t.keys[1], "out", influence=0.5, slope=20.0)
op_case("drag_handle_continuous_out_mirrors_influence", base_track(),
        {"fn": "drag_handle", "key_index": 1, "side": "out",
         "influence": 0.5, "slope": 20.0, "pre_mode": "continuous"},
        _cont_out)
ops[-1]["keys_before"][1]["mode"] = "continuous"

def _broken_out(t):
    t.keys[2].mode = "broken"
    t.drag_handle(t.keys[2], "out", influence=0.8, slope=0.0)
op_case("drag_handle_broken_out_leaves_in", base_track(),
        {"fn": "drag_handle", "key_index": 2, "side": "out",
         "influence": 0.8, "slope": 0.0, "pre_mode": "broken"},
        _broken_out)
ops[-1]["keys_before"][2]["mode"] = "broken"

def _cont_in(t):
    t.keys[1].mode = "continuous"
    t.drag_handle(t.keys[1], "in", influence=0.25, slope=-5.0)
op_case("drag_handle_continuous_in_recurses_out", base_track(),
        {"fn": "drag_handle", "key_index": 1, "side": "in",
         "influence": 0.25, "slope": -5.0, "pre_mode": "continuous",
         "note": "in-drag rewrites prev key ease_out x2/y2, then recurses "
                 "to out-drag with same influence/slope"},
        _cont_in)
ops[-1]["keys_before"][1]["mode"] = "continuous"

def _auto_drag(t):
    t.drag_handle(t.keys[0], "out", influence=2.0, slope=3.0)  # clamps to 1.0
op_case("drag_handle_auto_becomes_broken_influence_clamped", base_track(),
        {"fn": "drag_handle", "key_index": 0, "side": "out",
         "influence": 2.0, "slope": 3.0,
         "note": "influence clamped to [0.01,1.0]; auto -> broken"},
        _auto_drag)

def _flat_drag(t):
    # dv == 0 segment: y1 left unchanged
    t.drag_handle(t.keys[0], "out", influence=0.4, slope=99.0)
flat = kf.KeyTrack([kf.Key(0.0, 5.0), kf.Key(1.0, 5.0), kf.Key(2.0, 9.0)])
op_case("drag_handle_zero_dv_keeps_y1", flat,
        {"fn": "drag_handle", "key_index": 0, "side": "out",
         "influence": 0.4, "slope": 99.0, "note": "dv=0 -> y1 unchanged"},
        _flat_drag, query_times=[0.0, 0.5, 1.0, 1.5, 2.0])

op_case("easy_ease_selected_middle_keys", base_track(),
        {"fn": "easy_ease", "key_indices": [1, 2],
         "note": "also rewrites prev segment ease_out to (x1,y1,0.58,1.0)"},
        lambda t: t.easy_ease(keys=[t.keys[1], t.keys[2]]))

# time/value ops that share the same state machinery (cheap to port)
op_case("stagger_time_order", base_track(),
        {"fn": "stagger", "step": 0.1, "key_indices": [0, 1, 2]},
        lambda t: t.stagger(0.1, keys=[t.keys[0], t.keys[1], t.keys[2]]))
op_case("reverse_keys", kf.KeyTrack([kf.Key(0, 0), kf.Key(1, 5), kf.Key(3, 10)]),
        {"fn": "reverse", "note": "ease_out control points reversed too"},
        lambda t: t.reverse(), query_times=[0.0, 1.0, 2.0, 3.0])
op_case("quantize_10fps",
        kf.KeyTrack([kf.Key(0.04, 0), kf.Key(0.51, 1), kf.Key(0.97, 2)]),
        {"fn": "quantize", "fps": 10.0},
        lambda t: t.quantize(10), query_times=[0.0, 0.25, 0.5, 1.0])
out["tangent_and_edit_ops"] = ops

# ------------------------------------------------------ 4. AE tracks
ae_cases = []
ae_cases.append(ae_case("static_only", ae.PropertyTrack(42.5, []),
                        [-1.0, 0.0, 10.0]))
ae_cases.append(ae_case(
    "linear_scalar_clamped_outside",
    ae.PropertyTrack(0, [ae.Keyframe(0, 0.0), ae.Keyframe(2, 100.0)]),
    [-5.0, 0.0, 0.5, 1.0, 2.0, 99.0], velocity_times=[1.0]))
ae_cases.append(ae_case(
    "hold_then_linear",
    ae.PropertyTrack(0, [ae.Keyframe(0, 10.0, "hold"),
                         ae.Keyframe(1, 20.0), ae.Keyframe(2, 0.0)]),
    [0.0, 0.999, 1.0, 1.5, 2.0]))
ae_cases.append(ae_case(
    "vector_linear_2d",
    ae.PropertyTrack((0, 0), [ae.Keyframe(0, (0.0, 100.0)),
                              ae.Keyframe(1, (200.0, 0.0))]),
    [0.0, 0.25, 0.5, 1.0], velocity_times=[0.5]))
ae_cases.append(ae_case(
    "bezier_default_handles_thirds",
    ae.PropertyTrack(0, [ae.Keyframe(0, 0.0, "bezier"),
                         ae.Keyframe(1, 100.0, "bezier")]),
    [0.0, 0.25, 0.5, 0.75, 1.0]))
ae_cases.append(ae_case(
    "bezier_custom_handles_fast_start",
    ae.PropertyTrack(0, [ae.Keyframe(0, 0.0, "bezier",
                                     out_handle=(0.1, 90.0)),
                         ae.Keyframe(1, 100.0, "bezier",
                                     in_handle=(-0.1, -5.0))]),
    [0.0, 0.1, 0.2, 0.5, 0.9, 1.0], velocity_times=[0.2, 0.5]))
ae_cases.append(ae_case(
    "bezier_overshoot_handles",
    ae.PropertyTrack(0, [ae.Keyframe(0, 0.0, "bezier",
                                     out_handle=(0.3, 150.0)),
                         ae.Keyframe(1, 100.0, "bezier",
                                     in_handle=(-0.3, 20.0))]),
    [0.0, 0.3, 0.5, 0.7, 1.0]))
ae_cases.append(ae_case(
    "bezier_vector_handles",
    ae.PropertyTrack((0, 0),
                     [ae.Keyframe(0, (0.0, 0.0), "bezier",
                                  out_handle=(0.5, (80.0, -20.0))),
                      ae.Keyframe(2, (100.0, 50.0), "bezier",
                                  in_handle=(-0.5, (-10.0, 30.0)))]),
    [0.0, 0.5, 1.0, 1.5, 2.0], velocity_times=[1.0]))
ee = ae.easy_ease(ae.PropertyTrack(0, [ae.Keyframe(0, 0.0),
                                       ae.Keyframe(1, 100.0),
                                       ae.Keyframe(3, 20.0)]))
c = ae_case("easy_ease_result_track", ee,
            [0.0, 0.25, 0.5, 0.75, 1.0, 2.0, 3.0], velocity_times=[0.5, 1.0])
c["op"] = {"fn": "ae.easy_ease", "influence": 0.3333,
           "input_keyframes": [[0, 0.0], [1, 100.0], [3, 20.0]]}
ae_cases.append(c)
eev = ae.easy_ease(ae.PropertyTrack((0, 0),
                                    [ae.Keyframe(0, (0.0, 100.0)),
                                     ae.Keyframe(1, (200.0, 0.0))]),
                   influence=0.5)
c = ae_case("easy_ease_vector_influence_half", eev, [0.0, 0.25, 0.5, 1.0])
c["op"] = {"fn": "ae.easy_ease", "influence": 0.5,
           "input_keyframes": [[0, [0.0, 100.0]], [1, [200.0, 0.0]]]}
ae_cases.append(c)
# mixed interp chain, non-uniform spacing
ae_cases.append(ae_case(
    "mixed_linear_bezier_hold_chain",
    ae.PropertyTrack(0, [ae.Keyframe(0.0, 0.0, "linear"),
                         ae.Keyframe(0.5, 80.0, "bezier",
                                     out_handle=(0.2, 0.0)),
                         ae.Keyframe(1.5, 80.0, "hold",
                                     in_handle=(-0.2, 0.0)),
                         ae.Keyframe(2.0, -40.0)]),
    [0.0, 0.25, 0.5, 0.75, 1.0, 1.49, 1.5, 1.75, 2.0]))
out["ae_tracks"] = ae_cases

# ---------------------------------------------------- 5. expressions
loop_track = ae.PropertyTrack(0, [ae.Keyframe(0, 0.0), ae.Keyframe(1, 100.0)])
loop_track_v = ae.PropertyTrack((0, 0), [ae.Keyframe(0, (0.0, 0.0)),
                                         ae.Keyframe(2, (100.0, 50.0))])
comp = ae.Composition("C", 1920, 1080, fps=30.0, duration=5.0)

def track_desc(tr):
    return {"static": conv(tr.static),
            "keyframes": [ae_kf(k) for k in tr.keyframes]} if tr else None

expr_cases = []
def expr(src, ctx_kw, track=None, use_comp=False):
    ctx = ae.ExpressionContext(track=track,
                               comp=comp if use_comp else None, **ctx_kw)
    expr_cases.append({
        "src": src,
        "context": {"time": ctx.time, "value": conv(ctx.value),
                    "index": ctx.index, "seed": ctx.seed,
                    "variables": ctx.variables,
                    "track": track_desc(track),
                    "comp": ({"name": comp.name, "width": comp.width,
                              "height": comp.height, "fps": comp.fps,
                              "duration": comp.duration}
                             if use_comp else None)},
        "expected": conv(ae.evaluate_expression(src, ctx))})

expr("value + [time*10, -5]", dict(time=2.0, value=(100.0, 50.0)))
expr("2 ** 3 + 10 % 3 - -1", dict())
expr("time > 1 ? [1, 2] : [3, 4]", dict(time=0.5))
expr("sin(pi/2) + cos(0) + sqrt(16) + abs(-3)", dict())
expr("clamp(150, 0, 100) + min(3, 7) * max(2, 5)", dict())
expr("linear(time, 0, 2, [0, 100], [200, 0])", dict(time=0.5))
expr("ease(time, 0, 1, 0, 200)", dict(time=0.25))
expr("easeIn(0.5, 0, 1, 0, 200) + easeOut(0.5, 0, 1, 0, 200)", dict())
expr("length([3, 4]) + dot([1, 2], [3, 4])", dict())
expr("normalize([3, 4]) * 10", dict())
expr("degreesToRadians(180) / pi + radiansToDegrees(pi)", dict())
expr("wiggle(2, 30)", dict(time=0.35, value=(500.0, 500.0), seed=7))
expr("wiggle(2, 30)", dict(time=1.234, value=50.0, seed=7))
expr("wiggle(3, [10, 20], 3, 0.5)", dict(time=0.7, value=(0.0, 0.0), seed=42))
expr("wiggle(1, 100, 1, 0.5, 2.5)", dict(time=9.9, value=0.0, seed=3))
expr("random(10, 20)", dict(time=1.5, index=3, seed=11))
expr("random()", dict(time=0.25, index=1, seed=0))
expr('loopOut("cycle")', dict(time=2.25), track=loop_track)
expr('loopOut("pingpong")', dict(time=1.25), track=loop_track)
expr('loopOut("offset")', dict(time=2.25), track=loop_track)
expr('loopOut("continue")', dict(time=1.5), track=loop_track)
expr('loopOut("offset")', dict(time=5.0), track=loop_track_v)
expr('loopIn("cycle")', dict(time=-0.25), track=loop_track)
expr('loopIn("pingpong")', dict(time=-0.25), track=loop_track)
expr("valueAtTime(0.5) + value", dict(time=3.0, value=5.0), track=loop_track)
expr("thisComp.width / 2 + thisComp.frameDuration * 30 + slider",
     dict(variables={"slider": 42.0}), use_comp=True)
expr("floor(3.7) + ceil(3.2) + round(2.5)", dict())  # py round: banker's
out["expressions"] = expr_cases

counts = {
    "easing_presets": len(out["easing_presets"]),
    "easing_samples": sum(len(v["samples"])
                          for v in out["easing_presets"].values()),
    "bezier_ease_custom_cases": len(out["bezier_ease_custom"]),
    "keyflow_track_cases": len(out["keyflow_tracks"]),
    "tangent_and_edit_op_cases": len(out["tangent_and_edit_ops"]),
    "ae_track_cases": len(out["ae_tracks"]),
    "expression_cases": len(out["expressions"]),
}
out["meta"]["counts"] = counts

Path(str(ROOT / "verify" / "golden_keyflow_ae.json")).write_text(
    json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(json.dumps(counts, indent=1))
print("bytes:", Path(str(ROOT / "verify" / "golden_keyflow_ae.json")).stat().st_size)
