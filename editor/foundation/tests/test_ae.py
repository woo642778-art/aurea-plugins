import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ae


class TestKeyframes(unittest.TestCase):
    def test_linear_and_hold(self):
        tr = ae.PropertyTrack(0, [ae.Keyframe(0, 0.0), ae.Keyframe(2, 100.0)])
        self.assertAlmostEqual(tr.value_at(0.5), 25.0)
        self.assertAlmostEqual(tr.value_at(-5), 0.0)
        self.assertAlmostEqual(tr.value_at(99), 100.0)
        hold = ae.PropertyTrack(0, [ae.Keyframe(0, 10.0, "hold"),
                                    ae.Keyframe(1, 20.0)])
        self.assertEqual(hold.value_at(0.999), 10.0)
        self.assertEqual(hold.value_at(1.0), 20.0)

    def test_vector_linear(self):
        tr = ae.PropertyTrack((0, 0), [ae.Keyframe(0, (0.0, 100.0)),
                                       ae.Keyframe(1, (200.0, 0.0))])
        self.assertEqual(tr.value_at(0.25), (50.0, 75.0))

    def test_bezier_easy_ease_symmetric_slow_ends(self):
        tr = ae.easy_ease(ae.PropertyTrack(
            0, [ae.Keyframe(0, 0.0), ae.Keyframe(1, 100.0)]))
        self.assertAlmostEqual(tr.value_at(0.5), 50.0, places=6)
        # slow start: quarter time covers less than quarter value
        self.assertLess(tr.value_at(0.25), 25.0)
        self.assertGreater(tr.value_at(0.75), 75.0)
        self.assertAlmostEqual(tr.value_at(0.25) + tr.value_at(0.75), 100.0,
                               places=6)

    def test_bezier_custom_handles_hit_endpoints(self):
        tr = ae.PropertyTrack(0, [
            ae.Keyframe(0, 0.0, "bezier", out_handle=(0.1, 90.0)),
            ae.Keyframe(1, 100.0, "bezier", in_handle=(-0.1, -5.0))])
        self.assertAlmostEqual(tr.value_at(0), 0.0)
        self.assertAlmostEqual(tr.value_at(1), 100.0)
        self.assertGreater(tr.value_at(0.2), 50.0)  # fast start

    def test_velocity(self):
        tr = ae.PropertyTrack(0, [ae.Keyframe(0, 0.0), ae.Keyframe(2, 100.0)])
        self.assertAlmostEqual(tr.velocity_at(1.0), 50.0, places=3)


def make_project():
    inner = ae.Composition("Inner", 200, 200, layers=[
        ae.Layer("dot", position=(100, 100), opacity=50),
    ])
    outer = ae.Composition("Outer", 1920, 1080, layers=[
        ae.Layer("pre", source_comp="Inner", position=(960, 540),
                 anchor=(100, 100), scale=(200, 200), start_time=1.0,
                 stretch=2.0, in_point=1.0, out_point=5.0),
        ae.Layer("bg", position=(0, 0)),
    ])
    return {"Inner": inner, "Outer": outer}


class TestComp(unittest.TestCase):
    def test_parent_chain_transform_and_opacity(self):
        comp = ae.Composition("C", layers=[
            ae.Layer("child", parent="null", position=(10, 0), opacity=50),
            ae.Layer("null", position=(100, 50), rotation=90, opacity=50),
        ])
        m, op = ae.layer_world_matrix(comp, comp.layer("child"), 0)
        # child offset (10,0) rotated 90deg about null at (100,50) -> (100,60)
        x, y = ae.mat_apply(m, (0, 0))
        self.assertAlmostEqual(x, 100.0, places=6)
        self.assertAlmostEqual(y, 60.0, places=6)
        self.assertAlmostEqual(op, 0.25)

    def test_anchor_and_scale(self):
        ly = ae.Layer("L", position=(500, 500), anchor=(50, 50),
                      scale=(200, 200))
        m = ae.layer_local_matrix(ly, 0)
        self.assertEqual(ae.mat_apply(m, (50, 50)), (500.0, 500.0))
        self.assertEqual(ae.mat_apply(m, (100, 50)), (600.0, 500.0))

    def test_precomp_flatten_stretch_and_visibility(self):
        project = make_project()
        states = ae.evaluate_comp(project, "Outer", 3.0)
        self.assertEqual([s.path[-1] for s in states], ["bg", "dot"])
        dot = states[1]
        self.assertEqual(dot.path, ("Outer", "pre", "Inner", "dot"))
        # dot at inner (100,100) -> precomp anchor maps to (960,540)
        x, y = ae.mat_apply(dot.matrix, (0, 0))
        self.assertAlmostEqual(x, 960.0)
        self.assertAlmostEqual(y, 540.0)
        self.assertAlmostEqual(dot.opacity, 0.5)
        self.assertAlmostEqual(dot.source_time, 1.0)  # (3-1)/2
        # before in_point the precomp is absent
        states = ae.evaluate_comp(project, "Outer", 0.5)
        self.assertEqual([s.path[-1] for s in states], ["bg"])

    def test_precomp_cycle_rejected(self):
        a = ae.Composition("A", layers=[ae.Layer("b", source_comp="B")])
        b = ae.Composition("B", layers=[ae.Layer("a", source_comp="A")])
        with self.assertRaises(ValueError):
            ae.evaluate_comp({"A": a, "B": b}, "A", 0)

    def test_parent_cycle_and_unknown(self):
        comp = ae.Composition("C", layers=[
            ae.Layer("x", parent="y"), ae.Layer("y", parent="x")])
        with self.assertRaises(ValueError):
            comp.validate()

    def test_matte_source_consumed(self):
        comp = ae.Composition("C", layers=[
            ae.Layer("img", track_matte=("matte", "alpha")),
            ae.Layer("matte"),
            ae.Layer("bg"),
        ])
        states = ae.evaluate_comp({"C": comp}, "C", 0)
        self.assertEqual([s.path[-1] for s in states], ["bg", "img"])
        self.assertEqual(states[1].track_matte, ("matte", "alpha"))


class TestMattePixels(unittest.TestCase):
    def test_alpha_and_luma_modes(self):
        px = [[(1, 0, 0, 0.8), (0, 1, 0, 1.0)]]
        matte = [[(1, 1, 1, 0.5), (0, 0, 0, 1.0)]]
        out = ae.apply_track_matte(px, matte, "alpha")
        self.assertAlmostEqual(out[0][0][3], 0.4)
        self.assertAlmostEqual(out[0][1][3], 1.0)
        out = ae.apply_track_matte(px, matte, "alpha_inverted")
        self.assertAlmostEqual(out[0][0][3], 0.4)
        self.assertAlmostEqual(out[0][1][3], 0.0)
        out = ae.apply_track_matte(px, matte, "luma")
        self.assertAlmostEqual(out[0][0][3], 0.8 * 0.5)   # white luma=1 * a
        self.assertAlmostEqual(out[0][1][3], 0.0)          # black luma=0
        out = ae.apply_track_matte(px, matte, "luma_inverted")
        self.assertAlmostEqual(out[0][1][3], 1.0)


def square_mask(**kw):
    v = [ae.MaskVertex((0, 0)), ae.MaskVertex((100, 0)),
         ae.MaskVertex((100, 100)), ae.MaskVertex((0, 100))]
    return ae.MaskPath(v, **kw)


class TestMask(unittest.TestCase):
    def test_hard_edge_and_inverted(self):
        m = square_mask()
        self.assertEqual(m.alpha_at((50, 50)), 1.0)
        self.assertEqual(m.alpha_at((150, 50)), 0.0)
        self.assertEqual(square_mask(inverted=True).alpha_at((150, 50)), 1.0)

    def test_feather_falloff_and_expansion(self):
        m = square_mask(feather=20)
        self.assertAlmostEqual(m.alpha_at((100, 50)), 0.5, places=6)
        self.assertGreater(m.alpha_at((95, 50)), 0.5)
        self.assertLess(m.alpha_at((105, 50)), 0.5)
        self.assertAlmostEqual(m.alpha_at((110, 50)), 0.0, places=6)
        grown = square_mask(expansion=10)
        self.assertEqual(grown.alpha_at((105, 50)), 1.0)
        self.assertEqual(grown.alpha_at((115, 50)), 0.0)

    def test_bezier_outline_flatten(self):
        # circle-ish mask from 4 bezier vertices, kappa handles
        k = 55.2
        verts = [
            ae.MaskVertex((100, 0), in_tangent=(-k, 0), out_tangent=(k, 0)),
            ae.MaskVertex((200, 100), in_tangent=(0, -k), out_tangent=(0, k)),
            ae.MaskVertex((100, 200), in_tangent=(k, 0), out_tangent=(-k, 0)),
            ae.MaskVertex((0, 100), in_tangent=(0, k), out_tangent=(0, -k)),
        ]
        m = ae.MaskPath(verts)
        self.assertEqual(m.alpha_at((100, 100)), 1.0)
        self.assertEqual(m.alpha_at((190, 190)), 0.0)
        # point near diagonal edge of circle r=100: dist from centre 95 in
        p = (100 + 95 / math.sqrt(2), 100 + 95 / math.sqrt(2))
        self.assertEqual(m.alpha_at(p), 1.0)

    def test_combine_modes(self):
        a = square_mask()
        b = ae.MaskPath([ae.MaskVertex((50, 0)), ae.MaskVertex((150, 0)),
                         ae.MaskVertex((150, 100)), ae.MaskVertex((50, 100))],
                        mode="intersect")
        self.assertEqual(ae.combine_masks([a, b], (75, 50)), 1.0)
        self.assertEqual(ae.combine_masks([a, b], (25, 50)), 0.0)
        b.mode = "subtract"
        self.assertEqual(ae.combine_masks([a, b], (75, 50)), 0.0)
        self.assertEqual(ae.combine_masks([a, b], (25, 50)), 1.0)


class TestCamera(unittest.TestCase):
    def test_center_and_perspective(self):
        cam = ae.Camera3D.from_focal_mm(50, 1920, 1080)
        # zoom = 50*1920/36
        self.assertAlmostEqual(cam.zoom, 2666.6667, places=3)
        sx, sy, depth, front = cam.project((960, 540, 0))
        self.assertAlmostEqual(sx, 960)
        self.assertAlmostEqual(sy, 540)
        self.assertTrue(front)
        # point 100px right at z=0 vs twice as far: half the offset
        near = cam.project((1060, 540, 0))[0] - 960
        far = cam.project((1060, 540, cam.zoom))[0] - 960
        self.assertAlmostEqual(near, 100.0, places=6)
        self.assertAlmostEqual(far, 50.0, places=6)
        # below centre in world (y down) projects below centre
        self.assertGreater(cam.project((960, 640, 0))[1], 540)

    def test_behind_camera_and_ray_roundtrip(self):
        cam = ae.Camera3D.from_focal_mm(35, 1920, 1080)
        self.assertFalse(cam.project((960, 540, -2 * cam.zoom))[3])
        origin, direction = cam.ray(1200, 300)
        p = tuple(origin[i] + direction[i] * 3000 for i in range(3))
        sx, sy, _, front = cam.project(p)
        self.assertTrue(front)
        self.assertAlmostEqual(sx, 1200, places=4)
        self.assertAlmostEqual(sy, 300, places=4)

    def test_look_at_and_roll(self):
        cam = ae.Camera3D(position=(0, 0, -1000), target=(100, 0, 0),
                          zoom=1000, comp_width=1000, comp_height=1000)
        sx, sy, _, _ = cam.project((100, 0, 0))
        self.assertAlmostEqual(sx, 500, places=6)
        self.assertAlmostEqual(sy, 500, places=6)
        rolled = ae.Camera3D(position=(500, 500, -1000), target=(500, 500, 0),
                             zoom=1000, roll_deg=90,
                             comp_width=1000, comp_height=1000)
        sx, sy, _, _ = rolled.project((600, 500, 0))
        self.assertAlmostEqual(sx, 500, places=6)
        self.assertAlmostEqual(sy, 600, places=6)


class TestExpression(unittest.TestCase):
    def ctx(self, **kw):
        return ae.ExpressionContext(**kw)

    def test_arithmetic_and_vector(self):
        c = self.ctx(time=2.0, value=(100.0, 50.0))
        self.assertEqual(ae.evaluate_expression("value + [time*10, -5]", c),
                         (120.0, 45.0))
        self.assertEqual(ae.evaluate_expression("value[0] * 2 + 1", c), 201.0)
        self.assertEqual(ae.evaluate_expression("2 ** 3 + 10 % 3", c), 9.0)
        self.assertEqual(ae.evaluate_expression(
            "time > 1 ? [1, 2] : [3, 4]", c), (1.0, 2.0))

    def test_functions(self):
        c = self.ctx(time=0.5)
        self.assertAlmostEqual(ae.evaluate_expression(
            "linear(time, 0, 1, 0, 200)", c), 100.0)
        self.assertAlmostEqual(ae.evaluate_expression(
            "ease(time, 0, 1, 0, 200)", c), 100.0)
        self.assertLess(ae.evaluate_expression(
            "easeIn(0.5, 0, 1, 0, 200)", c), 100.0)
        self.assertAlmostEqual(ae.evaluate_expression(
            "length([3, 4])", c), 5.0)
        self.assertAlmostEqual(ae.evaluate_expression(
            "clamp(150, 0, 100)", c), 100.0)
        self.assertAlmostEqual(ae.evaluate_expression(
            "degreesToRadians(180)", c), math.pi)

    def test_wiggle_deterministic_bounded_smooth(self):
        vals = []
        for i in range(41):
            c = self.ctx(time=i * 0.05, value=(500.0, 500.0), seed=7)
            vals.append(ae.evaluate_expression("wiggle(2, 30)", c))
        for v in vals:
            self.assertLessEqual(abs(v[0] - 500), 30.0 + 1e-9)
            self.assertLessEqual(abs(v[1] - 500), 30.0 + 1e-9)
        # deterministic
        c = self.ctx(time=0.35, value=(500.0, 500.0), seed=7)
        self.assertEqual(ae.evaluate_expression("wiggle(2, 30)", c), vals[7])
        # actually moves, and smoothly (no jumps > amp per step)
        self.assertGreater(max(v[0] for v in vals) - min(v[0] for v in vals), 5)
        for a, b in zip(vals, vals[1:]):
            self.assertLess(abs(b[0] - a[0]), 15)

    def test_loop_out_modes(self):
        track = ae.PropertyTrack(0, [ae.Keyframe(0, 0.0),
                                     ae.Keyframe(1, 100.0)])
        for mode, t, expected in [("cycle", 2.25, 25.0),
                                  ("pingpong", 1.25, 75.0),
                                  ("pingpong", 2.25, 25.0),
                                  ("offset", 2.25, 225.0)]:
            c = self.ctx(time=t, value=track.value_at(t), track=track)
            got = ae.evaluate_expression(f'loopOut("{mode}")', c)
            self.assertAlmostEqual(got, expected, places=6, msg=mode)

    def test_this_comp_and_variables(self):
        comp = ae.Composition("C", 1920, 1080, duration=5)
        c = self.ctx(comp=comp, variables={"slider": 42.0})
        self.assertEqual(ae.evaluate_expression(
            "thisComp.width / 2 + slider", c), 1002.0)

    def test_safety_rejections(self):
        c = self.ctx()
        for bad in ["__import__('os')", "eval('1')", "unknownName + 1",
                    "value.__class__", "open('x')", "1 +", "[1,2][5]"]:
            with self.assertRaises((NameError, SyntaxError, IndexError),
                                   msg=bad):
                ae.evaluate_expression(bad, c)


if __name__ == "__main__":
    unittest.main()
