#!/usr/bin/env python3
"""Generate verify/golden_groupb.json from the Python originals
(features/group-b: morph.py, rig.py, pose.py).

The Kotlin side is features/GroupB.kt (patch 0014 core, extended by
patch 0029 with morph easing/arc/multi-contour matching) plus the
0029 wiring (PointActions morph bake, PuppetPose capture/apply/
mirror/IK). GroupBCoreTest embeds these vectors. Regenerate only
when the Python original changes on purpose, and update the Kotlin
test in the same change.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "features", "group-b"))

from geom import Contour, Knot, centroid, flatten, signed_area  # noqa: E402
from morph import ease, morph_contour, morph_shapes, morph_travel  # noqa: E402
from pose import additive, bake_sequence, blend, mirror_pose  # noqa: E402
from rig import Bone, BonePose, Rig, fabrik, two_bone_ik  # noqa: E402


def square(x=0.0, y=0.0, s=10.0, start=0, ccw=True):
    pts = [(x, y), (x + s, y), (x + s, y + s), (x, y + s)]
    if not ccw:
        pts = list(reversed(pts))
    pts = pts[start:] + pts[:start]
    return Contour([Knot(p) for p in pts], closed=True)


def circle(cx=0.0, cy=0.0, r=10.0, n=32):
    return Contour([Knot((cx + r * math.cos(2 * math.pi * i / n),
                          cy + r * math.sin(2 * math.pi * i / n)))
                    for i in range(n)], closed=True)


def arm_rig():
    rig = Rig()
    rig.add(Bone("upper.L", (0, 0), (10, 0)))
    rig.add(Bone("fore.L", (10, 0), (20, 0), parent="upper.L"))
    rig.add(Bone("hand.L", (20, 0), (25, 0), parent="fore.L"))
    rig.add(Bone("upper.R", (0, 0), (-10, 0)))
    rig.add(Bone("fore.R", (-10, 0), (-20, 0), parent="upper.R"))
    return rig


def pose_map(p):
    return {k: [v.angle, list(v.offset), list(v.scale)]
            for k, v in sorted(p.items())}


def compute():
    out = {}
    out["ease"] = {name: [ease(name, t) for t in (0, 0.25, 0.5, 0.75, 1)]
                   for name in ("linear", "smooth", "ease-in",
                                "ease-out", "ease-in-out")}
    # morphContour with easing + arc (patch 0029 port of morph.py;
    # the 0014 Kotlin core only had smooth, no arc, single contour)
    mid = morph_contour(square(), circle(30, 5, 8), 0.35, count=16,
                        easing="ease-in-out", arc=0.4)
    out["morph_contour"] = [list(k.p) for k in mid.knots]
    out["morph_travel_rotated"] = morph_travel(square(start=0),
                                               square(start=1), count=40)
    out["morph_travel_circle"] = morph_travel(square(), circle(30, 5, 8),
                                              count=40)
    # multi-contour matching: outer+hole move, extra contour grows in
    shapes = morph_shapes(
        [square(s=40), square(x=15, y=15, s=10)],
        [square(x=50, s=40), square(x=65, y=15, s=10),
         circle(140, 60, 5)],
        0.5, count=12)
    out["morph_shapes"] = [
        {"closed": c.closed, "exclude": c.exclude,
         "centroid": list(centroid(flatten(c))),
         "area": signed_area(flatten(c)),
         "first": list(c.knots[0].p), "last": list(c.knots[-1].p)}
        for c in shapes]
    # rig IK / FABRIK (0014 Kotlin core; 0029 wires it to puppet pins)
    rig = arm_rig()
    for bend in (1, -1):
        solved = two_bone_ik(rig, "upper.L", "fore.L", (12.0, 8.0),
                             {}, bend=bend)
        joints = rig.joint_positions(solved)
        out[f"ik_bend{bend:+d}"] = {
            "angles": [solved["upper.L"].angle, solved["fore.L"].angle],
            "elbow": list(joints["fore.L"][0]),
            "tip": list(joints["fore.L"][1])}
    far = two_bone_ik(rig, "upper.L", "fore.L", (100.0, 0.0), {})
    out["ik_unreachable_tip"] = list(
        rig.joint_positions(far)["fore.L"][1])
    fab = fabrik(rig, "upper.L", "hand.L", (10.0, 12.0), {})
    out["fabrik"] = {
        "angles": [fab[n].angle for n in ("upper.L", "fore.L", "hand.L")],
        "tip": list(rig.joint_positions(fab)["hand.L"][1])}
    # pose blend / additive / mirror / bake (0029 puppet pose wiring)
    a = {"upper.L": BonePose(math.radians(170), (1, 2), (0.5, 2)),
         "fore.L": BonePose(0.3, (0, 0), (1, 1))}
    b = {"upper.L": BonePose(math.radians(-170), (3, -2), (2, 0.5)),
         "hand.L": BonePose(-0.6, (4, 4), (1.5, 1.5))}
    out["blend"] = pose_map(blend(a, b, 0.5))
    out["additive"] = pose_map(additive(a, b, 0.5))
    out["mirror"] = pose_map(mirror_pose(a))
    baked = bake_sequence([(0.0, a), (2.0, b)], [0.0, 1.0, 2.0])
    out["bake"] = {name: [[t, p.angle] for t, p in keys]
                   for name, keys in sorted(baked.items())}
    return out


def main():
    path = os.path.join(ROOT, "verify", "golden_groupb.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(compute(), f, indent=1, sort_keys=True)
        f.write("\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
