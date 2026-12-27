import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.nova import (AIPipeline, BackendUnavailable, FrameSpec,
                       MLRequest, estimate_text_width, feather_alpha,
                       fit_font_size, generate_project, morph_alpha,
                       plan_job, refine_mask, slowmo_plan, tile_plan,
                       validate_result)


def solid_frame(w, h, px):
    return [[px for _ in range(w)] for _ in range(h)]


def subject_frame():
    # green background, red subject block in the middle
    frame = solid_frame(16, 16, (0.0, 0.8, 0.0, 1.0))
    for y in range(4, 12):
        for x in range(4, 12):
            frame[y][x] = (0.9, 0.1, 0.1, 1.0)
    return frame


class TestContract(unittest.TestCase):
    def test_param_validation(self):
        req = MLRequest("upscale", FrameSpec(100, 100),
                        params={"factor": 2.0})
        self.assertEqual(req.resolved_params()["tile_px"], 512)
        self.assertEqual(req.output_spec().width, 200)
        with self.assertRaises(ValueError):
            MLRequest("upscale", FrameSpec(10, 10),
                      params={"factor": 9}).resolved_params()
        with self.assertRaises(ValueError):
            MLRequest("upscale", FrameSpec(10, 10),
                      params={"nope": 1}).resolved_params()
        with self.assertRaises(ValueError):
            MLRequest("magic", FrameSpec(10, 10)).resolved_params()

    def test_cache_key_deterministic_and_sensitive(self):
        a = MLRequest("upscale", FrameSpec(64, 64), source_id="clip1",
                      params={"factor": 2})
        b = MLRequest("upscale", FrameSpec(64, 64), source_id="clip1",
                      params={"factor": 2.0})
        c = MLRequest("upscale", FrameSpec(64, 64), source_id="clip1",
                      params={"factor": 3})
        self.assertEqual(a.cache_key(), b.cache_key())
        self.assertNotEqual(a.cache_key(), c.cache_key())

    def test_tile_plan_covers_exactly(self):
        tiles = tile_plan(1000, 700, 512, 64)
        covered = [[False] * 1000 for _ in range(700)]
        for t in tiles:
            self.assertLessEqual(t["x"] + t["w"], 1000)
            self.assertLessEqual(t["y"] + t["h"], 700)
            for y in range(t["y"], t["y"] + t["h"]):
                for x in range(t["x"], t["x"] + t["w"]):
                    covered[y][x] = True
        self.assertTrue(all(all(row) for row in covered))
        self.assertEqual(tile_plan(100, 100, 512, 32),
                         [{"x": 0, "y": 0, "w": 100, "h": 100,
                           "ramp": 32}])

    def test_slowmo_plan(self):
        plan = slowmo_plan(3, 2.0)
        self.assertEqual(len(plan), 5)
        self.assertEqual([p["alpha"] for p in plan],
                         [0.0, 0.5, 0.0, 0.5, 0.0])
        self.assertEqual(plan[3]["a"], 1)
        self.assertEqual(plan[3]["b"], 2)

    def test_plan_job_shape(self):
        plan = plan_job(MLRequest("background_remove",
                                  FrameSpec(1920, 1080), frame_count=90))
        self.assertEqual(plan["output"]["frames"], 90)
        self.assertIn("segment", plan["passes"])
        self.assertGreater(plan["work_megapixel_frames"], 100)


class TestMaskPost(unittest.TestCase):
    def test_feather_and_morph(self):
        alpha = [[0.0] * 5 for _ in range(5)]
        alpha[2][2] = 1.0
        feathered = feather_alpha(alpha, 1)
        self.assertLess(feathered[2][2], 1.0)
        self.assertGreater(feathered[2][1], 0.0)
        self.assertAlmostEqual(sum(map(sum, feathered)), 1.0, places=6)
        block = [[1.0 if 1 <= x <= 3 and 1 <= y <= 3 else 0.0
                  for x in range(5)] for y in range(5)]
        eroded = morph_alpha(block, 1)
        self.assertEqual(eroded[2][2], 1.0)
        self.assertEqual(eroded[1][1], 0.0)
        dilated = morph_alpha(block, -1)
        self.assertEqual(dilated[0][0], 1.0)
        refined = refine_mask(block, feather_px=1, erode_px=1)
        self.assertLess(refined[1][1], 0.5)


class TestPipeline(unittest.TestCase):
    def test_background_remove_reference(self):
        pipe = AIPipeline()
        req = MLRequest("background_remove", FrameSpec(16, 16),
                        params={"feather_px": 0, "despill": 0.0})
        result = pipe.run(req, [subject_frame()])
        out = result.frames[0]
        self.assertEqual(out[0][0][3], 0.0)        # bg transparent
        self.assertEqual(out[8][8][3], 1.0)        # subject opaque
        self.assertEqual(result.backend, "classical-reference")

    def test_upscale_reference_size_and_range(self):
        pipe = AIPipeline()
        frame = [[(x / 7, y / 7, 0.5, 1.0) for x in range(8)]
                 for y in range(8)]
        req = MLRequest("upscale", FrameSpec(8, 8),
                        params={"factor": 2, "sharpen": 0.5})
        result = pipe.run(req, [frame])
        out = result.frames[0]
        self.assertEqual((len(out[0]), len(out)), (16, 16))
        self.assertTrue(all(0 <= c <= 1 for row in out
                            for px in row for c in px))

    def test_slowmo_blend_and_cut_guard(self):
        pipe = AIPipeline()
        black = solid_frame(4, 4, (0, 0, 0, 1))
        white = solid_frame(4, 4, (1, 1, 1, 1))
        grey = solid_frame(4, 4, (0.5, 0.5, 0.5, 1))
        req = MLRequest("slow_motion", FrameSpec(4, 4), frame_count=3,
                        params={"factor": 2, "scene_cut_guard": False})
        result = pipe.run(req, [black, grey, white])
        self.assertEqual(len(result.frames), 5)
        self.assertAlmostEqual(result.frames[1][0][0][0], 0.25)
        # with guard, black->white jump holds instead of ghosting
        req2 = MLRequest("slow_motion", FrameSpec(4, 4), frame_count=2,
                         params={"factor": 2, "scene_cut_guard": True,
                                 "cut_threshold": 0.35})
        result2 = pipe.run(req2, [black, white])
        self.assertEqual(result2.frames[1][0][0][0], 1.0)  # nearer=b

    def test_fallback_chain_and_cache(self):
        class DeadBackend:
            name = "dead-model"
            tasks = ("upscale",)

            def run(self, request, plan, frames):
                raise BackendUnavailable("weights not downloaded")

        pipe = AIPipeline(backends=[DeadBackend()])
        frame = solid_frame(4, 4, (0.2, 0.4, 0.6, 1.0))
        req = MLRequest("upscale", FrameSpec(4, 4), source_id="clip9",
                        params={"factor": 2})
        result = pipe.run(req, [frame])
        self.assertEqual(result.backend, "classical-reference")
        self.assertTrue(any("unavailable" in w
                            for w in result.warnings))
        again = pipe.run(req, [frame])
        self.assertTrue(again.from_cache)

    def test_no_backend_raises(self):
        pipe = AIPipeline(use_classical_fallback=False)
        with self.assertRaises(BackendUnavailable):
            pipe.run(MLRequest("upscale", FrameSpec(4, 4)),
                     [solid_frame(4, 4, (0, 0, 0, 1))])

    def test_validate_result_catches_bad_backend(self):
        req = MLRequest("upscale", FrameSpec(4, 4),
                        params={"factor": 2})
        problems = validate_result(req, [solid_frame(4, 4, (2, 0, 0, 1))])
        self.assertTrue(any("size" in p for p in problems))


class TestTemplates(unittest.TestCase):
    def test_intro_project(self):
        doc = generate_project("intro_title",
                               {"title": "My Channel",
                                "subtitle": "new videos weekly"},
                               aspect="16:9")
        self.assertEqual((doc["width"], doc["height"]), (1920, 1080))
        self.assertEqual(doc["duration"], 3.0)
        layers = doc["scenes"][0]["layers"]
        self.assertEqual([l["name"] for l in layers],
                         ["title", "subtitle"])
        title = layers[0]
        self.assertLessEqual(
            estimate_text_width("My Channel", title["font_px"]),
            1920 * 0.86 + 1)

    def test_slideshow_timing_and_duration(self):
        doc = generate_project("slideshow",
                               {"photos": ["a.jpg", "b.jpg", "c.jpg"],
                                "seconds_per_photo": 2.0})
        self.assertAlmostEqual(doc["duration"], 6.4)
        layers = doc["scenes"][0]["layers"]
        self.assertEqual(layers[1]["in"], 2.0)
        # crossfade overlap: photo 1 still fading out as photo 2 starts
        self.assertGreater(layers[0]["out"], layers[1]["in"])

    def test_lyric_lines(self):
        doc = generate_project("lyric_video", {
            "lines": [(0.0, 2.0, "first line"), (2.0, 4.5, "둘째 줄")]})
        self.assertEqual(doc["duration"], 4.5)
        self.assertEqual(len(doc["scenes"][0]["layers"]), 2)

    def test_missing_slot_and_unknown_template(self):
        with self.assertRaises(ValueError):
            generate_project("intro_title", {})
        with self.assertRaises(ValueError):
            generate_project("nope", {})

    def test_font_fitting_cjk_wider(self):
        latin = fit_font_size("Hello World", 300, 60)
        hangul = fit_font_size("안녕하세요 세상", 300, 60)
        self.assertLess(hangul, latin)
        self.assertLessEqual(estimate_text_width("안녕하세요 세상",
                                                 hangul), 300 + 1)


if __name__ == "__main__":
    unittest.main()
