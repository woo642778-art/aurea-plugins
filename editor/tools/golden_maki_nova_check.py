#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0023 Kotlin port.

Re-runs the Python originals (apps/maki.py, apps/nova.py) on the
inputs recorded in verify/golden_maki_nova.json and compares against
the recorded outputs.  Guards the numeric oracle the Kotlin
MakiCoreTest / NovaCoreTest embed; it does NOT execute Kotlin (no JVM
locally -- Kotlin compile/JUnit are not-run until CI).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from apps import maki, nova  # noqa: E402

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
    if isinstance(b, bool):
        return a is b
    return abs(float(a) - float(b)) <= tol


def transform(d):
    return maki.PartTransform(d["dx"], d["dy"], d["rotation"],
                              d["scale_x"], d["scale_y"], d["opacity"],
                              d["flip_x"])


def transform_dict(t):
    return {"dx": t.dx, "dy": t.dy, "rotation": t.rotation,
            "scale_x": t.scale_x, "scale_y": t.scale_y,
            "opacity": t.opacity, "flip_x": t.flip_x}


def pose_dict(p):
    return {k: transform_dict(v) for k, v in sorted(p.parts.items())}


def main():
    path = os.path.join(ROOT, "verify", "golden_maki_nova.json")
    golden = json.load(open(path, encoding="utf-8"))

    bad = sum(0 if close(maki.EASINGS[c["name"]](c["u"]), c["expected"])
              else 1 for c in golden["easings"])
    check("maki easings match Python original", bad == 0)

    bad = 0
    for c in golden["transform_lerp"]:
        got = transform_dict(transform(c["a"]).lerp(transform(c["b"]),
                                                    c["u"]))
        if not close(got, c["expected"]):
            bad += 1
    check("maki PartTransform.lerp matches (angle wrap, geometric "
          "scale)", bad == 0)

    track = maki.PoseTrack([
        maki.PoseKey(0.0, maki.Pose("rest", {
            "arm_l": maki.PartTransform(rotation=-20.0)}),
            easing="ease_in_out"),
        maki.PoseKey(0.4, maki.Pose("raise", {
            "arm_l": maki.PartTransform(rotation=60.0, dy=-5.0),
            "head": maki.PartTransform(rotation=15.0)}),
            easing="hold"),
        maki.PoseKey(0.8, maki.Pose("rest2", {
            "arm_l": maki.PartTransform(rotation=-20.0)}),
            easing="linear"),
    ], loop=True)
    spec = golden["pose_track"]
    bad = sum(0 if close(pose_dict(track.pose_at(t)), expected) else 1
              for t, expected in zip(spec["times"], spec["expected"]))
    bake = [[t, pose_dict(p)] for t, p in track.bake(spec["bake_fps"])]
    if not close(bake, spec["bake"]):
        bad += 1
    check("maki PoseTrack.pose_at/bake match (loop, hold)", bad == 0)

    gait = maki.gait_cycle({"leg_l": 0.0, "leg_r": 0.5,
                            "arm_l": 0.5, "arm_r": 0.0})
    bad = sum(0 if close(pose_dict(gait.pose_at(t)), expected) else 1
              for t, expected in zip(golden["gait"]["times"],
                                     golden["gait"]["expected"]))
    check("maki gait_cycle matches", bad == 0)

    idle = maki.idle_cycle(["torso", "head"])
    bad = sum(0 if close(pose_dict(idle.pose_at(t)), expected) else 1
              for t, expected in zip(golden["idle"]["times"],
                                     golden["idle"]["expected"]))
    check("maki idle_cycle matches", bad == 0)

    bad = 0
    for c in golden["despill"]:
        frame = [[tuple(px) for px in row] for row in c["frame"]]
        got = [[list(px) for px in row]
               for row in nova.despill(frame, c["alpha"], c["strength"])]
        if not close(got, c["expected"]):
            bad += 1
    check("nova despill matches Python original", bad == 0)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
