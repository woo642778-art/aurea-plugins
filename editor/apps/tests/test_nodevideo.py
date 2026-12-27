import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.nodevideo import (AudioMapping, CurveKey, CurveTrack,
                            EffectGraph, MAPPING_PRESETS,
                            simplify_samples)


def build_graph():
    g = EffectGraph()
    g.add_node("gradient", "src", {"width": 16, "height": 16})
    g.add_node("blur", "blur", {"radius": 1})
    g.add_node("frame_output", "out")
    g.connect("src", "out", "blur", "image")
    g.connect("blur", "out", "out", "image")
    return g


class TestEffectGraph(unittest.TestCase):
    def test_render_pipeline(self):
        g = build_graph()
        frame = g.render("out")
        self.assertEqual((len(frame[0]), len(frame)), (16, 16))
        # blurred gradient: left darker than right, interior smooth
        self.assertLess(frame[8][1][0], frame[8][14][0])
        self.assertGreater(frame[8][0][0], 0.0)   # blur pulled edge in

    def test_blend_and_mask(self):
        g = EffectGraph()
        g.add_node("solid", "base", {"width": 8, "height": 8,
                                     "r": 0.2, "g": 0.2, "b": 0.2})
        g.add_node("solid", "top", {"width": 8, "height": 8,
                                    "r": 0.5, "g": 0.5, "b": 0.5})
        g.add_node("blend", "mix", {"mode": "screen", "opacity": 1.0})
        g.add_node("frame_output", "out")
        g.connect("base", "out", "mix", "base")
        g.connect("top", "out", "mix", "top")
        g.connect("mix", "out", "out", "image")
        frame = g.render("out")
        self.assertAlmostEqual(frame[0][0][0], 1 - 0.8 * 0.5, places=6)

        g2 = EffectGraph()
        g2.add_node("solid", "img", {"width": 8, "height": 8,
                                     "r": 1, "g": 0, "b": 0})
        g2.add_node("gradient", "mask", {"width": 8, "height": 8})
        g2.add_node("luma_mask", "masked")
        g2.add_node("frame_output", "out")
        g2.connect("img", "out", "masked", "image")
        g2.connect("mask", "out", "masked", "mask")
        g2.connect("masked", "out", "out", "image")
        frame = g2.render("out")
        self.assertAlmostEqual(frame[0][0][3], 0.0, places=6)
        self.assertAlmostEqual(frame[0][7][3], 1.0, places=6)

    def test_audio_value_drives_gain(self):
        g = EffectGraph()
        g.add_node("solid", "src", {"width": 4, "height": 4,
                                    "r": 0.4, "g": 0.4, "b": 0.4})
        g.add_node("audio_value", "audio", {"value": 1.0})
        g.add_node("gain", "gain")
        g.add_node("frame_output", "out")
        g.connect("src", "out", "gain", "image")
        g.connect("audio", "out", "gain", "amount")
        g.connect("gain", "out", "out", "image")
        self.assertAlmostEqual(g.render("out")[0][0][0], 0.4)
        g.set_audio_value("audio", 0.5)
        self.assertAlmostEqual(g.render("out")[0][0][0], 0.2)

    def test_incremental_reevaluation(self):
        g = build_graph()
        g.render("out")
        self.assertEqual(g.dirty_nodes, set())
        g.set_param("blur", "radius", 3)
        self.assertEqual(g.dirty_nodes, {"blur", "out"})

    def test_serialization_round_trip(self):
        g = build_graph()
        g2 = EffectGraph.from_dict(g.to_dict())
        self.assertEqual(g.render("out"), g2.render("out"))

    def test_transform_translate(self):
        g = EffectGraph()
        g.add_node("checker", "src", {"width": 8, "height": 8,
                                      "cell": 4})
        g.add_node("transform", "move", {"dx": 4, "dy": 0})
        g.add_node("frame_output", "out")
        g.connect("src", "out", "move", "image")
        g.connect("move", "out", "out", "image")
        frame = g.render("out")
        self.assertEqual(frame[0][0][3], 0.0)     # vacated column
        self.assertEqual(frame[0][4][0], 0.0)     # dark cell moved here


class TestCurveTrack(unittest.TestCase):
    def test_auto_curve_passes_through_keys(self):
        track = CurveTrack([CurveKey(0, 0), CurveKey(1, 10),
                            CurveKey(2, 0)])
        self.assertAlmostEqual(track.value_at(0), 0)
        self.assertAlmostEqual(track.value_at(1), 10)
        self.assertAlmostEqual(track.value_at(2), 0)
        self.assertGreater(track.value_at(0.5), 4)
        self.assertLess(track.value_at(0.5), 7)  # Catmull-Rom overshoot

    def test_insert_preserves_shape(self):
        track = CurveTrack([CurveKey(0, 0), CurveKey(2, 10)])
        before = track.value_at(1.0)
        key = track.insert(1.0)                    # sampled value
        self.assertAlmostEqual(key.value, before)
        self.assertAlmostEqual(track.value_at(1.0), before)

    def test_hold_and_linear_modes(self):
        track = CurveTrack([CurveKey(0, 5, mode="hold"),
                            CurveKey(1, 9), CurveKey(2, 9, mode="linear"),
                            CurveKey(3, 3)])
        self.assertEqual(track.value_at(0.99), 5)
        self.assertAlmostEqual(track.value_at(2.5), 6.0)

    def test_tangent_drag_changes_slope(self):
        track = CurveTrack([CurveKey(0, 0), CurveKey(1, 1)])
        flat = track.value_at(0.25)
        track.set_tangent(0, "out", dt=0.3, dv=0.9)   # steep start
        self.assertGreater(track.value_at(0.25), flat)
        self.assertEqual(track.keys[0].mode, "broken")

    def test_move_delete_and_bounds(self):
        track = CurveTrack([CurveKey(0, 0), CurveKey(1, 2),
                            CurveKey(2, 0)])
        track.move(1, 1.5, 3)
        self.assertAlmostEqual(track.value_at(1.5), 3)
        with self.assertRaises(ValueError):
            track.move(1.5, 2.0)                   # collision
        self.assertTrue(track.delete(1.5))
        self.assertFalse(track.delete(1.5))
        t0, t1, v0, v1 = track.bounds()
        self.assertEqual((t0, t1), (0, 2))

    def test_bake_and_simplify(self):
        track = CurveTrack([CurveKey(0, 0), CurveKey(1, 1),
                            CurveKey(2, 0)])
        samples = track.bake(0, 2, 30)
        self.assertEqual(len(samples), 61)
        simplified = simplify_samples(samples, tolerance=0.05)
        self.assertLess(len(simplified.keys), len(samples))
        self.assertGreaterEqual(len(simplified.keys), 3)
        for t, v in samples[::10]:
            self.assertAlmostEqual(simplified.value_at(t), v, delta=0.1)

    def test_serialization(self):
        track = CurveTrack([CurveKey(0, 0), CurveKey(1, 1)])
        track.set_tangent(0, "out", 0.3, 0.5)
        clone = CurveTrack.from_dict(track.to_dict())
        self.assertAlmostEqual(clone.value_at(0.5),
                               track.value_at(0.5), places=9)


class TestAudioMapping(unittest.TestCase):
    def test_gate_and_range_mapping(self):
        m = AudioMapping(band_lo=0, band_hi=2, gate=0.1,
                         attack=1.0, release=1.0,
                         out_min=10, out_max=20)
        quiet = m.update([0.05, 0.05, 0.9])        # band energy 0.05
        self.assertEqual(quiet["value"], 10)
        loud = m.update([1.0, 1.0, 0.0])
        self.assertEqual(loud["value"], 20)

    def test_attack_release_asymmetry(self):
        m = AudioMapping(band_lo=0, band_hi=1, gate=0.0,
                         attack=0.9, release=0.1)
        up = m.update([1.0])["level"]
        self.assertAlmostEqual(up, 0.9)
        down = m.update([0.0])["level"]
        self.assertAlmostEqual(down, 0.9 - 0.9 * 0.1)  # slow fall

    def test_beat_pulse_triggers_and_decays(self):
        m = AudioMapping(band_lo=0, band_hi=2, gate=0.0)
        m.update([0.1, 0.1])
        hit = m.update([0.9, 0.9])                 # onset
        self.assertEqual(hit["pulse"], 1.0)
        decayed = m.update([0.9, 0.9], dt=0.1)
        self.assertLess(decayed["pulse"], 0.6)
        self.assertGreater(decayed["pulse"], 0.0)

    def test_presets_are_valid_ranges(self):
        for name, preset in MAPPING_PRESETS.items():
            out = preset.update([0.5] * 32)
            self.assertGreaterEqual(out["value"],
                                    min(preset.out_min, preset.out_max),
                                    name)
            self.assertLessEqual(out["value"],
                                 max(preset.out_min, preset.out_max),
                                 name)
            preset.reset()


if __name__ == "__main__":
    unittest.main()
