import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.keyflow import (EASING_PRESETS, GraphView, Key, KeyTrack,
                          ShortcutMap, bezier_ease, normalize_chord,
                          stagger_tracks)


def track():
    return KeyTrack([Key(0.0, 0.0), Key(1.0, 10.0), Key(2.0, 0.0),
                     Key(3.0, 10.0)])


class TestEvaluation(unittest.TestCase):
    def test_easing_presets_endpoints_and_shape(self):
        for name, pts in EASING_PRESETS.items():
            self.assertAlmostEqual(bezier_ease(pts, 0), 0.0, places=6,
                                   msg=name)
            self.assertAlmostEqual(bezier_ease(pts, 1), 1.0, places=6,
                                   msg=name)
        # ease_out is ahead of linear mid-segment; ease_in behind
        self.assertGreater(bezier_ease(EASING_PRESETS["ease_out"], 0.5),
                           0.5)
        self.assertLess(bezier_ease(EASING_PRESETS["ease_in"], 0.5), 0.5)
        # back easing overshoots
        self.assertGreater(
            bezier_ease(EASING_PRESETS["ease_out_back"], 0.8), 1.0)

    def test_value_at_modes(self):
        t = track()
        self.assertAlmostEqual(t.value_at(0.5), 5.0, places=5)
        t.set_tangent_mode("hold", keys=[t.keys[0]])
        self.assertEqual(t.value_at(0.9), 0.0)
        t.set_tangent_mode("linear", keys=[t.keys[0]])
        self.assertAlmostEqual(t.value_at(0.25), 2.5)
        t.apply_easing("ease_out", keys=[t.keys[0]])
        self.assertGreater(t.value_at(0.5), 5.0)
        self.assertEqual(t.keys[0].mode, "auto")   # easing un-holds

    def test_add_samples_current_curve(self):
        t = track()
        before = t.value_at(0.5)
        key = t.add(0.5)
        self.assertAlmostEqual(key.value, before)


class TestGraphOps(unittest.TestCase):
    def test_stagger(self):
        t = track()
        t.select([0.0, 1.0, 2.0])
        t.stagger(0.1)
        times = [k.time for k in t.keys]
        self.assertEqual(times, [0.0, 1.1, 2.2, 3.0])
        t2 = track()
        t2.stagger(0.1, order="reverse")
        for got, want in zip([k.time for k in t2.keys],
                             [0.3, 1.2, 2.1, 3.0]):
            self.assertAlmostEqual(got, want)

    def test_offset_ripple(self):
        t = track()
        t.select([1.0])
        t.offset(0.5, ripple=True)
        self.assertEqual([k.time for k in t.keys],
                         [0.0, 1.5, 2.5, 3.5])
        t2 = track()
        t2.select([1.0])
        t2.offset(0.5)
        self.assertEqual([k.time for k in t2.keys],
                         [0.0, 1.5, 2.0, 3.0])

    def test_scale_time_about_anchor(self):
        t = track()
        t.scale_time(2.0, anchor=1.0)
        self.assertEqual([k.time for k in t.keys],
                         [-1.0, 1.0, 3.0, 5.0])

    def test_reverse(self):
        t = KeyTrack([Key(0, 0), Key(1, 5), Key(3, 10)])
        t.reverse()
        self.assertEqual([(k.time, k.value) for k in t.keys],
                         [(0, 10), (2, 5), (3, 0)])

    def test_quantize_and_distribute(self):
        t = KeyTrack([Key(0.04, 0), Key(0.51, 1), Key(0.97, 2)])
        t.quantize(10)
        self.assertEqual([k.time for k in t.keys], [0.0, 0.5, 1.0])
        t2 = KeyTrack([Key(0, 0), Key(0.2, 1), Key(2, 2)])
        t2.distribute()
        self.assertEqual([k.time for k in t2.keys], [0, 1.0, 2])

    def test_value_ops(self):
        t = track()
        t.mirror_values()
        self.assertEqual([k.value for k in t.keys], [10, 0, 10, 0])
        t.scale_values(2.0, centre=5.0)
        self.assertEqual([k.value for k in t.keys], [15, -5, 15, -5])
        t.select([0.0])
        t.offset_values(100)
        self.assertEqual(t.keys[0].value, 115)

    def test_drag_handle_continuous_vs_broken(self):
        t = track()
        key = t.keys[1]
        key.mode = "continuous"
        t.drag_handle(key, "out", influence=0.5, slope=20.0)
        self.assertEqual(key.influence_in, 0.5)    # mirrored
        self.assertEqual(key.influence_out, 0.5)
        # steep out-slope: value rises fast after the key
        self.assertGreater(t.value_at(1.1), 10.0)
        key2 = t.keys[2]
        key2.mode = "broken"
        before_in = key2.influence_in
        t.drag_handle(key2, "out", influence=0.8, slope=0.0)
        self.assertEqual(key2.influence_in, before_in)  # untouched

    def test_easy_ease_and_delete(self):
        t = track()
        t.select([1.0, 2.0])
        t.easy_ease()
        self.assertTrue(all(k.mode == "auto" for k in t.selected()))
        self.assertEqual(t.delete_selected(), 2)
        self.assertEqual(len(t), 2)

    def test_stagger_tracks_and_serialization(self):
        tracks = [track(), track(), track()]
        stagger_tracks(tracks, 0.25)
        self.assertEqual(tracks[0].keys[0].time, 0.0)
        self.assertEqual(tracks[1].keys[0].time, 0.25)
        self.assertEqual(tracks[2].keys[0].time, 0.5)
        clone = KeyTrack.from_dict(tracks[1].to_dict())
        self.assertAlmostEqual(clone.value_at(1.25),
                               tracks[1].value_at(1.25))


class TestGraphView(unittest.TestCase):
    def test_transform_round_trip_and_zoom_anchor(self):
        view = GraphView(t_min=0, t_max=4, v_min=-10, v_max=10,
                         width_px=800, height_px=400)
        x, y = view.to_screen(1.0, 5.0)
        self.assertEqual((x, y), (200.0, 100.0))
        self.assertEqual(view.to_data(x, y), (1.0, 5.0))
        view.zoom(2.0, (200, 100))
        # data under the zoom centre stays under it
        self.assertEqual(view.to_data(200, 100), (1.0, 5.0))
        self.assertAlmostEqual(view.t_max - view.t_min, 2.0)

    def test_fit_and_hit_test(self):
        t = track()
        view = GraphView()
        view.fit(t)
        self.assertLess(view.t_min, 0)
        self.assertGreater(view.t_max, 3)
        x, y = view.to_screen(1.0, 10.0)
        self.assertIs(view.hit_test(t, x + 3, y - 2), t.keys[1])
        self.assertIsNone(view.hit_test(t, x + 100, y))


class TestShortcuts(unittest.TestCase):
    def test_normalize_chord(self):
        self.assertEqual(normalize_chord("Shift+Cmd+K"), "shift+meta+k")
        self.assertEqual(normalize_chord("⌘+⇧+k"), "shift+meta+k")
        self.assertEqual(normalize_chord("ctrl+alt+del"),
                         "control+option+delete")
        self.assertEqual(normalize_chord("F9"), "f9")
        with self.assertRaises(ValueError):
            normalize_chord("cmd+shift")

    def test_dispatch_context_precedence(self):
        smap = ShortcutMap()
        self.assertEqual(smap.dispatch("space", "graph"), "play_pause")
        self.assertEqual(smap.dispatch("f9", "graph"), "easy_ease")
        self.assertIsNone(smap.dispatch("f9", "timeline"))
        self.assertEqual(smap.dispatch("cmd+z", "timeline"), "undo")

    def test_conflicts_and_remap(self):
        smap = ShortcutMap()
        # same chord, different non-global context: allowed
        smap.bind("timeline_easy", "f9", "timeline")
        # same chord+context: conflict
        with self.assertRaises(ValueError):
            smap.bind("other", "F9", "graph")
        # global chord conflicts everywhere
        with self.assertRaises(ValueError):
            smap.bind("other2", "cmd+z", "graph")
        # explicit replace steals it
        smap.bind("my_undo", "cmd+z", "global", replace=True)
        self.assertEqual(smap.dispatch("cmd+z", "graph"), "my_undo")
        self.assertEqual(smap.all_conflicts(), [])

    def test_round_trip(self):
        smap = ShortcutMap()
        smap.bind("custom", "cmd+shift+k", "graph")
        clone = ShortcutMap.from_dict(smap.to_dict())
        self.assertEqual(clone.dispatch("cmd+shift+k", "graph"),
                         "custom")
        self.assertEqual(clone.chord_for("easy_ease", "graph"), "f9")
        self.assertTrue(clone.unbind("custom", "graph"))
        self.assertIsNone(clone.dispatch("cmd+shift+k", "graph"))


if __name__ == "__main__":
    unittest.main()
