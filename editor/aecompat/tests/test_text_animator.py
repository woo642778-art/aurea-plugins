import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import text_animator as ta


class TestRangeSelector(unittest.TestCase):
    def test_square_percent_window(self):
        sel = ta.RangeSelector(start=0, end=50)
        amounts = sel.amounts("abcd")
        # unit centres at 12.5/37.5/62.5/87.5 percent
        self.assertEqual(amounts, [100.0, 100.0, 0.0, 0.0])

    def test_offset_shifts_window(self):
        sel = ta.RangeSelector(start=0, end=50, offset=50)
        self.assertEqual(sel.amounts("abcd"), [0.0, 0.0, 100.0, 100.0])

    def test_ramp_and_triangle_shapes(self):
        ramp = ta.RangeSelector(start=0, end=100, shape="ramp_up")
        amounts = ramp.amounts("abcd")
        self.assertAlmostEqual(amounts[0], 12.5)
        self.assertAlmostEqual(amounts[3], 87.5)
        tri = ta.RangeSelector(start=0, end=100, shape="triangle")
        amounts = tri.amounts("abcd")
        self.assertAlmostEqual(amounts[0], 25.0)
        self.assertAlmostEqual(amounts[1], 75.0)
        self.assertAlmostEqual(amounts[3], 25.0)
        down = ta.RangeSelector(start=0, end=100, shape="ramp_down")
        self.assertAlmostEqual(down.amounts("abcd")[0], 87.5)

    def test_index_units_and_amount(self):
        sel = ta.RangeSelector(start=1, end=2, units="index", amount=50)
        self.assertEqual(sel.amounts("abcd"), [0.0, 50.0, 50.0, 0.0])

    def test_based_on_words_and_lines(self):
        sel = ta.RangeSelector(start=0, end=50, based_on="words")
        # "aa bb": word centres 25/75 percent, trailing space follows "aa"
        self.assertEqual(sel.amounts("aa bb"), [100.0, 100.0, 100.0, 0.0, 0.0])
        lines = ta.RangeSelector(start=50, end=100, based_on="lines")
        self.assertEqual(lines.amounts("a\nb"), [0.0, 0.0, 100.0])

    def test_randomize_order_is_deterministic_permutation(self):
        sel = ta.RangeSelector(start=0, end=50, randomize_order=True, seed=7)
        a = sel.amounts("abcdefgh")
        b = sel.amounts("abcdefgh")
        self.assertEqual(a, b)
        self.assertEqual(sorted(a), [0.0] * 4 + [100.0] * 4)

    def test_bad_shape_rejected(self):
        with self.assertRaises(ValueError):
            ta.RangeSelector(shape="zigzag")


class TestWigglySelector(unittest.TestCase):
    def test_bounds_and_determinism(self):
        sel = ta.WigglySelector(max_amount=80, min_amount=20, seed=3)
        a = sel.amounts("hello world", t=1.25)
        b = sel.amounts("hello world", t=1.25)
        self.assertEqual(a, b)
        self.assertTrue(all(20.0 <= v <= 80.0 for v in a))
        self.assertNotEqual(a, sel.amounts("hello world", t=2.5))

    def test_full_correlation_same_amount(self):
        sel = ta.WigglySelector(correlation=100, seed=1)
        amounts = sel.amounts("abcdef", t=0.7)
        self.assertTrue(all(v == amounts[0] for v in amounts))

    def test_zero_correlation_varies(self):
        sel = ta.WigglySelector(correlation=0, seed=1)
        amounts = sel.amounts("abcdefghij", t=0.7)
        self.assertGreater(len(set(round(v, 6) for v in amounts)), 3)


class TestExpressionSelector(unittest.TestCase):
    def test_string_expression(self):
        sel = ta.ExpressionSelector("(textIndex % 2) * 100")
        self.assertEqual(sel.amounts("abcd"), [100.0, 0.0, 100.0, 0.0])
        ramp = ta.ExpressionSelector("textIndex / textTotal * 100")
        self.assertEqual(ramp.amounts("ab"), [50.0, 100.0])
        cond = ta.ExpressionSelector("textIndex > 2")
        self.assertEqual(cond.amounts("abc"), [0.0, 0.0, 100.0])

    def test_callable_expression(self):
        sel = ta.ExpressionSelector(lambda i, total, t, ch: 100.0 if ch.isupper() else 0.0)
        self.assertEqual(sel.amounts("aBc"), [0.0, 100.0, 0.0])

    def test_unsafe_expression_rejected(self):
        with self.assertRaises(ValueError):
            ta.ExpressionSelector("__import__('os')").amounts("a")


class TestEvaluate(unittest.TestCase):
    def test_identity_without_animators(self):
        out = ta.evaluate("Hi", [], t=0)
        self.assertEqual([c.char for c in out], ["H", "i"])
        self.assertEqual(out[0].position_offset, (0.0, 0.0))
        self.assertEqual(out[0].scale, (100.0, 100.0))
        self.assertEqual(out[0].opacity, 100.0)
        self.assertIsNone(out[0].fill_color)

    def test_position_rotation_opacity_scaled_by_amount(self):
        anim = ta.Animator(
            properties=ta.AnimatorProperties(
                position=(10, -20), rotation=90, opacity=0),
            selectors=[ta.RangeSelector(start=0, end=50)])
        out = ta.evaluate("abcd", [anim])
        self.assertEqual(out[0].position_offset, (10.0, -20.0))
        self.assertEqual(out[0].rotation, 90.0)
        self.assertEqual(out[0].opacity, 0.0)
        self.assertEqual(out[3].position_offset, (0.0, 0.0))
        self.assertEqual(out[3].opacity, 100.0)

    def test_partial_amount_interpolates_scale_and_fill(self):
        anim = ta.Animator(
            properties=ta.AnimatorProperties(
                scale=(200, 50), fill_color=(1, 0, 0)),
            selectors=[ta.ExpressionSelector("50")])
        out = ta.evaluate("a", [anim], base_fill=(0, 0, 1))
        self.assertEqual(out[0].scale, (150.0, 75.0))
        self.assertEqual(out[0].fill_color, (0.5, 0.0, 0.5, 1.0))

    def test_tracking_converts_em_to_px(self):
        anim = ta.Animator(
            properties=ta.AnimatorProperties(tracking=200),
            selectors=[ta.RangeSelector()])
        out = ta.evaluate("ab", [anim], font_size=50)
        # 200/1000 em * 50px = 10px extra advance
        self.assertEqual(out[0].tracking_offset, 10.0)

    def test_animators_accumulate_selectors_multiply(self):
        rise = ta.Animator(
            properties=ta.AnimatorProperties(position=(0, -10)),
            selectors=[ta.RangeSelector(start=0, end=100, shape="ramp_up")])
        extra = ta.Animator(
            properties=ta.AnimatorProperties(position=(5, 0), scale=(200, 200)),
            selectors=[ta.RangeSelector(), ta.ExpressionSelector("50")])
        out = ta.evaluate("ab", [rise, extra])
        # char 0: ramp amount 25% -> y -2.5; extra amount 50% -> x 2.5, scale 150
        self.assertAlmostEqual(out[0].position_offset[0], 2.5)
        self.assertAlmostEqual(out[0].position_offset[1], -2.5)
        self.assertEqual(out[0].scale, (150.0, 150.0))
        self.assertEqual(out[0].amounts, (25.0, 50.0))

    def test_wiggly_animator_end_to_end(self):
        anim = ta.Animator(
            properties=ta.AnimatorProperties(rotation=30),
            selectors=[ta.RangeSelector(start=0, end=50),
                       ta.WigglySelector(seed=5)])
        out = ta.evaluate("abcd", [anim], t=0.5)
        self.assertEqual(out[3].rotation, 0.0)       # outside range
        self.assertTrue(0.0 <= out[0].rotation <= 30.0)


class TestTrackMatte(unittest.TestCase):
    def test_alpha_and_inverted(self):
        self.assertEqual(ta.matte_factor((0, 0, 0, 0.25), "alpha"), 0.25)
        self.assertEqual(ta.matte_factor((0, 0, 0, 0.25), "Alpha Inverted Matte"), 0.75)

    def test_luma_premultiplied_and_inverted(self):
        white = (1.0, 1.0, 1.0, 1.0)
        self.assertAlmostEqual(ta.matte_factor(white, "Luma Matte"), 1.0)
        self.assertAlmostEqual(ta.matte_factor(white, "luma_inverted"), 0.0)
        half_alpha_white = (1.0, 1.0, 1.0, 0.5)
        self.assertAlmostEqual(ta.matte_factor(half_alpha_white, "luma"), 0.5)
        red = (1.0, 0.0, 0.0, 1.0)
        self.assertAlmostEqual(ta.matte_factor(red, "luma"), 0.2126)

    def test_apply_rows_and_flat(self):
        pixels = [[(1, 0, 0, 1.0), (0, 1, 0, 0.8)]]
        matte = [[(0, 0, 0, 0.5), (0, 0, 0, 0.0)]]
        out = ta.apply_track_matte(pixels, matte, "alpha")
        self.assertEqual(out, [[(1, 0, 0, 0.5), (0, 1, 0, 0.0)]])
        flat = ta.apply_track_matte([(1, 1, 1, 1.0)], [(1, 1, 1, 1.0)],
                                     "Luma Matte Inverted")
        self.assertEqual(flat, [(1, 1, 1, 0.0)])

    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            ta.normalize_matte_mode("Chroma Matte")


class TestMaskFeather(unittest.TestCase):
    def test_feather_centred_on_edge(self):
        self.assertEqual(ta.feather_alpha(0, 20), 0.5)
        self.assertEqual(ta.feather_alpha(-10, 20), 1.0)
        self.assertEqual(ta.feather_alpha(10, 20), 0.0)
        self.assertAlmostEqual(ta.feather_alpha(-5, 20), 0.84375)
        self.assertAlmostEqual(ta.feather_alpha(5, 20), 1 - 0.84375)

    def test_hard_edge_expansion_inverted_opacity(self):
        self.assertEqual(ta.feather_alpha(-1, 0), 1.0)
        self.assertEqual(ta.feather_alpha(1, 0), 0.0)
        # expansion grows the mask: a point 3px outside is on the new edge
        self.assertEqual(ta.feather_alpha(3, 20, expansion=3), 0.5)
        self.assertEqual(ta.feather_alpha(-10, 20, inverted=True), 0.0)
        self.assertEqual(ta.feather_alpha(-10, 20, opacity=0.5), 0.5)

    def test_linear_and_gaussian_profiles(self):
        self.assertAlmostEqual(ta.feather_alpha(-5, 20, profile="linear"), 0.75)
        self.assertAlmostEqual(ta.feather_alpha(0, 20, profile="gaussian"), 0.5)
        self.assertGreater(ta.feather_alpha(-10, 20, profile="gaussian"), 0.97)
        self.assertLess(ta.feather_alpha(10, 20, profile="gaussian"), 0.03)
        with self.assertRaises(ValueError):
            ta.feather_alpha(0, 20, profile="cosine")

    def test_polygon_mask_alpha(self):
        square = [(0, 0), (100, 0), (100, 100), (0, 100)]
        self.assertEqual(ta.signed_distance_to_polygon((50, 50), square), -50.0)
        self.assertEqual(ta.signed_distance_to_polygon((150, 50), square), 50.0)
        self.assertEqual(ta.mask_alpha((50, 50), square, feather=20), 1.0)
        self.assertEqual(ta.mask_alpha((100, 50), square, feather=20), 0.5)
        self.assertEqual(ta.mask_alpha((120, 50), square, feather=20), 0.0)


if __name__ == "__main__":
    unittest.main()
