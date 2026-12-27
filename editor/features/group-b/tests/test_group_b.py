"""Numeric tests for group-B reference implementation.

Run: python3 -m unittest discover -s tests -v   (from group-b/)
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from geom import Contour, Knot, dist, flatten, resample, signed_area
from morph import best_correspondence, ease, morph_contour, morph_shapes, \
    morph_travel
from pose import Pose, PoseLibrary, additive, bake_sequence, blend, \
    mirror_name, mirror_pose
from rig import Bone, BonePose, Rig, auto_weights, fabrik, skin_points, \
    two_bone_ik
from vector_ops import align_knots, arc_length, close_contour, \
    delete_knot, distribute_knots, insert_knot, join, make_corner, \
    make_smooth, node_type, point_at, reverse, simplify, \
    smooth_polyline, split_open_at, tight_bounds, transform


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


class MorphTest(unittest.TestCase):
    def test_easing_endpoints(self):
        for name in ("linear", "smooth", "ease-in", "ease-out",
                     "ease-in-out"):
            self.assertEqual(ease(name, 0), 0)
            self.assertEqual(ease(name, 1), 1)
        self.assertAlmostEqual(ease("smooth", 0.5), 0.5)

    def test_morph_endpoints_exact(self):
        a, b = square(), circle(30, 5, 8)
        at0 = morph_contour(a, b, 0, count=40)
        at1 = morph_contour(a, b, 1, count=40)
        src = resample(a, 40)
        for knot, p in zip(at0.knots, src):
            self.assertAlmostEqual(dist(knot.p, p), 0, places=9)
        dst = best_correspondence(src, resample(b, 40), True)
        for knot, p in zip(at1.knots, dst):
            self.assertAlmostEqual(dist(knot.p, p), 0, places=9)

    def test_correspondence_undoes_start_rotation(self):
        # same square, start vertex rotated by one corner: naive index
        # morph would rotate the square through itself; correspondence
        # must find ~zero travel.
        a = square(start=0)
        b = square(start=1)
        self.assertLess(morph_travel(a, b, count=40), 1e-6)
        mid = morph_contour(a, b, 0.5, count=40)
        self.assertAlmostEqual(abs(signed_area(flatten(mid))), 100,
                               delta=2)

    def test_correspondence_undoes_winding(self):
        a = square(ccw=True)
        b = square(ccw=False)
        self.assertLess(morph_travel(a, b, count=40), 1e-6)

    def test_morph_midpoint_area_between(self):
        a, b = square(s=10), square(x=20, s=20)
        mid = morph_contour(a, b, 0.5, count=64, easing="linear")
        area = abs(signed_area(flatten(mid)))
        self.assertGreater(area, 100)
        self.assertLess(area, 400)

    def test_arc_bows_sideways_but_ends_exact(self):
        a, b = square(), square(x=30)
        straight = morph_contour(a, b, 0.5, count=16, easing="linear")
        bowed = morph_contour(a, b, 0.5, count=16, easing="linear",
                              arc=0.6)
        dy = max(abs(p.p[1] - q.p[1])
                 for p, q in zip(straight.knots, bowed.knots))
        self.assertGreater(dy, 0.5)
        end = morph_contour(a, b, 1, count=16, arc=0.6)
        plain_end = morph_contour(a, b, 1, count=16)
        for p, q in zip(end.knots, plain_end.knots):
            self.assertAlmostEqual(dist(p.p, q.p), 0, places=9)

    def test_multi_contour_match_and_grow(self):
        outer = square(s=40)
        hole = square(x=15, y=15, s=10)
        moved_outer = square(x=50, s=40)
        moved_hole = square(x=65, y=15, s=10)
        extra = circle(140, 60, 5)
        out = morph_shapes([outer, hole], [moved_outer, moved_hole,
                                            extra], 1.0, count=32)
        self.assertEqual(len(out), 3)
        # at t=1 the grown contour equals its target resample
        grown = flatten(out[2])
        self.assertAlmostEqual(abs(signed_area(grown)),
                               math.pi * 25, delta=3)
        at0 = morph_shapes([outer, hole], [moved_outer, moved_hole,
                                            extra], 0.0, count=32)
        self.assertAlmostEqual(abs(signed_area(flatten(at0[2]))), 0,
                               delta=1e-6)


class RigTest(unittest.TestCase):
    def test_fk_identity(self):
        rig = arm_rig()
        joints = rig.joint_positions({})
        self.assertEqual(joints["fore.L"], ((10, 0), (20, 0)))

    def test_fk_rotation_propagates(self):
        rig = arm_rig()
        pose = {"upper.L": BonePose(angle=math.pi / 2)}
        joints = rig.joint_positions(pose)
        self.assertAlmostEqual(joints["upper.L"][1][0], 0, places=9)
        self.assertAlmostEqual(joints["upper.L"][1][1], 10, places=9)
        self.assertAlmostEqual(joints["hand.L"][1][1], 25, places=9)

    def test_fk_child_local_angle(self):
        rig = arm_rig()
        pose = {"fore.L": BonePose(angle=math.pi / 2)}
        joints = rig.joint_positions(pose)
        self.assertAlmostEqual(joints["fore.L"][1][0], 10, places=9)
        self.assertAlmostEqual(joints["fore.L"][1][1], 10, places=9)
        # hand follows forearm direction
        self.assertAlmostEqual(joints["hand.L"][1][1], 15, places=9)

    def test_angle_limit_clamps(self):
        rig = Rig()
        rig.add(Bone("a", (0, 0), (10, 0),
                     angle_limit=(-0.2, 0.2)))
        joints = rig.joint_positions({"a": BonePose(angle=2.0)})
        self.assertAlmostEqual(
            math.atan2(joints["a"][1][1], joints["a"][1][0]), 0.2,
            places=9)

    def test_two_bone_ik_reaches_target(self):
        rig = arm_rig()
        for bend in (1, -1):
            pose = two_bone_ik(rig, "upper.L", "fore.L", (12, 8), {},
                               bend=bend)
            tail = rig.joint_positions(pose)["fore.L"][1]
            self.assertAlmostEqual(dist(tail, (12, 8)), 0, places=6)
            elbow = rig.joint_positions(pose)["fore.L"][0]
            self.assertAlmostEqual(dist(elbow, (0, 0)), 10, places=6)
            self.assertAlmostEqual(dist(elbow, (12, 8)), 10, places=6)
        # bend sign flips elbow side
        p1 = two_bone_ik(rig, "upper.L", "fore.L", (12, 0), {}, bend=1)
        p2 = two_bone_ik(rig, "upper.L", "fore.L", (12, 0), {}, bend=-1)
        e1 = rig.joint_positions(p1)["fore.L"][0]
        e2 = rig.joint_positions(p2)["fore.L"][0]
        self.assertGreater(e1[1] * e2[1], -1e9)  # sanity
        self.assertLess(e1[1] * e2[1], 0)        # opposite sides

    def test_two_bone_ik_unreachable_clamps(self):
        rig = arm_rig()
        pose = two_bone_ik(rig, "upper.L", "fore.L", (100, 0), {})
        tail = rig.joint_positions(pose)["fore.L"][1]
        self.assertAlmostEqual(tail[0], 20, places=4)
        self.assertAlmostEqual(tail[1], 0, places=4)

    def test_fabrik_three_bones(self):
        rig = arm_rig()
        pose = fabrik(rig, "upper.L", "hand.L", (10, 12), {})
        tail = rig.joint_positions(pose)["hand.L"][1]
        self.assertLess(dist(tail, (10, 12)), 1e-3)
        joints = rig.joint_positions(pose)
        for name, want in (("upper.L", 10), ("fore.L", 10),
                           ("hand.L", 5)):
            head, end = joints[name]
            self.assertAlmostEqual(dist(head, end), want, places=6)

    def test_skinning_weights_normalised_and_follow(self):
        rig = arm_rig()
        pts = [(5, 0), (15, 0), (10, 3)]
        weights = auto_weights(rig, pts, falloff=1.0)
        for influences in weights:
            self.assertAlmostEqual(sum(w for _, w in influences), 1,
                                   places=9)
        # identity pose: skinned == original
        same = skin_points(rig, pts, weights, {})
        for p, q in zip(pts, same):
            self.assertAlmostEqual(dist(p, q), 0, places=9)
        # rotate upper arm 90deg: point on upper arm mostly follows
        posed = skin_points(rig, pts, weights,
                            {"upper.L": BonePose(angle=math.pi / 2)})
        self.assertGreater(posed[0][1], 3)
        self.assertLess(abs(posed[0][0]), 3)

    def test_rig_validation(self):
        rig = Rig()
        with self.assertRaises(ValueError):
            rig.add(Bone("x", (0, 0), (1, 0), parent="nope"))
        rig.add(Bone("x", (0, 0), (1, 0)))
        with self.assertRaises(ValueError):
            rig.add(Bone("x", (0, 0), (2, 0)))


class VectorOpsTest(unittest.TestCase):
    def curved(self):
        return Contour([
            Knot((0, 0), None, (0, 10)),
            Knot((10, 10), (0, 10), (20, 10)),
            Knot((20, 0), (20, 10), None),
        ])

    def test_insert_preserves_shape(self):
        c = self.curved()
        before = flatten(c, 64)
        inserted = insert_knot(c, 0, 0.37)
        self.assertEqual(len(inserted.knots), 4)
        after = flatten(inserted, 64)
        # every before-sample lies on the after polyline (approx)
        from vector_ops import _deviation
        self.assertLess(_deviation(c, inserted), 0.05)
        self.assertLess(_deviation(inserted, c), 0.05)
        self.assertTrue(before and after)

    def test_node_types_and_conversion(self):
        c = smooth_polyline([(0, 0), (10, 5), (20, 0), (30, 5)])
        self.assertEqual(node_type(c.knots[1]), "symmetric")
        corner = make_corner(c, 1)
        self.assertEqual(node_type(corner.knots[1]), "corner")
        smooth = make_smooth(corner, 1)
        self.assertIn(node_type(smooth.knots[1]),
                      ("smooth", "symmetric"))

    def test_simplify_removes_collinear_and_keeps_shape(self):
        pts = [(float(i), 0.0) for i in range(11)] + \
              [(10.0, 10.0), (0.0, 10.0)]
        c = Contour([Knot(p) for p in pts], closed=True)
        simple = simplify(c, tolerance=0.01)
        self.assertEqual(len(simple.knots), 4)
        self.assertAlmostEqual(
            abs(signed_area(flatten(simple))), 100, places=6)
        # tolerance 0 keeps a genuinely curved contour intact-ish
        circ = circle(n=24)
        kept = simplify(circ, tolerance=0.001)
        self.assertGreaterEqual(len(kept.knots), 12)

    def test_reverse_flips_area_sign(self):
        c = square()
        self.assertAlmostEqual(
            signed_area(flatten(reverse(c))),
            -signed_area(flatten(c)), places=6)

    def test_split_and_join_roundtrip(self):
        c = square()
        opened = split_open_at(c, 1)
        self.assertFalse(opened.closed)
        self.assertEqual(opened.knots[0].p, (10, 0))
        self.assertEqual(opened.knots[-1].p, (10, 0))
        closed = close_contour(opened)
        self.assertTrue(closed.closed)
        self.assertEqual(len(closed.knots), 4)
        a = Contour([Knot((0, 0)), Knot((10, 0))])
        b = Contour([Knot((20, 0)), Knot((10, 0))])  # reversed join
        joined = join(a, b)
        self.assertEqual([k.p for k in joined.knots],
                         [(0, 0), (10, 0), (20, 0)])

    def test_arc_length_and_point_at(self):
        c = square(s=10)
        self.assertAlmostEqual(arc_length(c), 40, places=6)
        self.assertEqual(point_at(c, 15), (10.0, 5.0))
        circ = circle(r=10, n=128)
        self.assertAlmostEqual(arc_length(circ), 2 * math.pi * 10,
                               delta=0.05)

    def test_tight_bounds_includes_curve_peak(self):
        c = Contour([Knot((0, 0), None, (0, 20)),
                     Knot((20, 0), (20, 20), None)])
        lo, hi = tight_bounds(c)
        self.assertAlmostEqual(hi[1], 15, places=6)  # cubic peak 3/4*20
        self.assertAlmostEqual(lo[1], 0, places=9)

    def test_align_distribute_transform(self):
        c = Contour([Knot((0, 3)), Knot((5, 9)), Knot((20, 1))])
        aligned = align_knots(c, [0, 1, 2], "top")
        self.assertTrue(all(k.p[1] == 1 for k in aligned.knots))
        spread = distribute_knots(c, [0, 1, 2], axis=0)
        self.assertEqual([k.p[0] for k in spread.knots], [0, 10, 20])
        moved = transform(c, (1, 0, 0, 1, 100, 50))
        self.assertEqual(moved.knots[0].p, (100, 53))

    def test_delete_knot_opens_small_closed(self):
        c = Contour([Knot((0, 0)), Knot((1, 0)), Knot((1, 1))],
                    closed=True)
        self.assertFalse(delete_knot(c, 0).closed)


class PoseTest(unittest.TestCase):
    def test_blend_shortest_arc(self):
        a = {"arm": BonePose(angle=math.radians(170))}
        b = {"arm": BonePose(angle=math.radians(-170))}
        mid = blend(a, b, 0.5)
        # passes through 180, not back through 0
        self.assertAlmostEqual(abs(math.degrees(mid["arm"].angle)),
                               180, places=6)

    def test_blend_partial_and_scale_geometric(self):
        a = {"arm": BonePose(scale=(0.5, 0.5)), "leg": BonePose(0.3)}
        b = {"arm": BonePose(scale=(2.0, 2.0))}
        mid = blend(a, b, 0.5)
        self.assertAlmostEqual(mid["arm"].scale[0], 1.0, places=9)
        self.assertEqual(mid["leg"].angle, 0.3)

    def test_additive(self):
        base = {"arm": BonePose(angle=0.5, scale=(2, 2))}
        delta = {"arm": BonePose(angle=0.25, scale=(1.5, 1.0))}
        out = additive(base, delta, weight=2)
        self.assertAlmostEqual(out["arm"].angle, 1.0)
        self.assertAlmostEqual(out["arm"].scale[0], 4.0)

    def test_mirror_names_and_angles(self):
        self.assertEqual(mirror_name("upper.L"), "upper.R")
        self.assertEqual(mirror_name("fore_R"), "fore_L")
        self.assertEqual(mirror_name("LeftArm"), "LeftArm")  # no marker
        self.assertEqual(mirror_name("left arm"), "right arm")
        pose = {"upper.L": BonePose(angle=0.7, offset=(2, 3)),
                "spine": BonePose(angle=0.1)}
        mirrored = mirror_pose(pose)
        self.assertAlmostEqual(mirrored["upper.R"].angle, -0.7)
        self.assertEqual(mirrored["upper.R"].offset, (-2, 3))
        self.assertAlmostEqual(mirrored["spine"].angle, -0.1)
        # double mirror is identity
        twice = mirror_pose(mirrored)
        self.assertAlmostEqual(twice["upper.L"].angle, 0.7)

    def test_library_capture_apply_json(self):
        rig = arm_rig()
        lib = PoseLibrary(rig)
        lib.capture("wave", {"upper.L": BonePose(angle=1.0),
                             "fore.L": BonePose(angle=0.5)})
        applied = lib.apply("wave", {}, weight=0.5)
        self.assertAlmostEqual(applied["upper.L"].angle, 0.5)
        restored = PoseLibrary.from_json(rig, lib.to_json())
        self.assertEqual(restored.names(), ["wave"])
        self.assertAlmostEqual(
            restored.poses["wave"].bones["fore.L"].angle, 0.5)
        with self.assertRaises(ValueError):
            lib.capture("bad", {}, only=["nope"])

    def test_pose_json_roundtrip(self):
        pose = Pose("x", {"a": BonePose(0.25, (1, 2), (2, 3))})
        back = Pose.from_json(pose.to_json())
        self.assertEqual(back.bones["a"].offset, (1.0, 2.0))
        self.assertEqual(back.bones["a"].scale, (2.0, 3.0))

    def test_bake_sequence(self):
        seq = [(0.0, {"arm": BonePose(angle=0.0)}),
               (1.0, {"arm": BonePose(angle=1.0)}),
               (2.0, {"arm": BonePose(angle=1.0)})]
        baked = bake_sequence(seq, [0.0, 0.5, 1.0, 1.5, 3.0],
                              easing="linear")
        angles = [p.angle for _, p in baked["arm"]]
        self.assertEqual(angles, [0.0, 0.5, 1.0, 1.0, 1.0])

    def test_mirrored_pose_drives_rig_symmetrically(self):
        rig = arm_rig()
        left = {"upper.L": BonePose(angle=0.6),
                "fore.L": BonePose(angle=-0.4)}
        right = mirror_pose(left)
        lj = rig.joint_positions(left)["fore.L"][1]
        rj = rig.joint_positions(right)["fore.R"][1]
        self.assertAlmostEqual(rj[0], -lj[0], places=9)
        self.assertAlmostEqual(rj[1], lj[1], places=9)


if __name__ == "__main__":
    unittest.main()
