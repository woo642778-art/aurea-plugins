import hashlib
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.maki import (CharacterRig, PackDownloader, PackFile, Part,
                       PartTransform, Pose, PoseKey, PoseTrack,
                       drop_target_index, gait_cycle, idle_cycle,
                       import_ae_project, layout_home)
from apps._reuse import DownloadState, HomeConfig


def hero_rig():
    return CharacterRig([
        Part("torso", pivot=(0, 0), size=(60, 80), z=2),
        Part("head", parent="torso", pivot=(0, -50), size=(40, 40), z=3),
        Part("arm_l", parent="torso", pivot=(-32, -30), size=(16, 60), z=1),
        Part("arm_r", parent="torso", pivot=(32, -30), size=(16, 60), z=1),
        Part("leg_l", parent="torso", pivot=(-16, 42), size=(18, 70), z=1),
        Part("leg_r", parent="torso", pivot=(16, 42), size=(18, 70), z=1),
    ])


class TestCharacterAnimator(unittest.TestCase):
    def test_fk_parent_rotation_moves_child(self):
        rig = hero_rig()
        rest = {s.name: s for s in rig.evaluate(Pose())}
        bent = {s.name: s for s in rig.evaluate(Pose(parts={
            "torso": PartTransform(rotation=90)}))}
        # head pivot (0,-50) rotated 90deg about torso origin -> (50, 0)
        self.assertAlmostEqual(bent["head"].centre[0], 50.0, places=5)
        self.assertAlmostEqual(bent["head"].centre[1], 0.0, places=5)
        self.assertAlmostEqual(rest["head"].centre[1], -50.0, places=5)
        self.assertAlmostEqual(bent["head"].world_rotation, 90.0)

    def test_draw_order_and_opacity_inheritance(self):
        rig = hero_rig()
        states = rig.evaluate(Pose(parts={
            "torso": PartTransform(opacity=0.5)}))
        self.assertEqual([s.name for s in states[:2]],
                         ["arm_l", "arm_r"])  # z=1 first
        self.assertEqual(states[-1].name, "head")
        self.assertTrue(all(abs(s.opacity - 0.5) < 1e-9
                            for s in states))

    def test_pose_blend_shortest_arc(self):
        a = Pose(parts={"arm_l": PartTransform(rotation=350)})
        b = Pose(parts={"arm_l": PartTransform(rotation=10)})
        mid = a.blend(b, 0.5)
        self.assertAlmostEqual(mid.get("arm_l").rotation % 360, 0.0,
                               places=6)

    def test_pose_track_interpolation_and_loop(self):
        track = PoseTrack([
            PoseKey(0.0, Pose("a", {"arm_l": PartTransform(rotation=0)}),
                    easing="linear"),
            PoseKey(1.0, Pose("b", {"arm_l": PartTransform(rotation=90)}),
                    easing="linear"),
        ], loop=True)
        self.assertAlmostEqual(
            track.pose_at(0.5).get("arm_l").rotation, 45.0)
        self.assertAlmostEqual(
            track.pose_at(1.5).get("arm_l").rotation, 45.0)  # loops
        baked = track.bake(10)
        self.assertEqual(len(baked), 11)

    def test_mirror_swaps_limbs(self):
        pose = Pose(parts={"arm_l": PartTransform(rotation=30, dx=5),
                           "torso": PartTransform(rotation=10)})
        mirrored = pose.mirrored()
        self.assertIn("arm_r", mirrored.parts)
        self.assertEqual(mirrored.parts["arm_r"].rotation, -30)
        self.assertEqual(mirrored.parts["arm_r"].dx, -5)
        self.assertTrue(mirrored.parts["arm_r"].flip_x)
        self.assertEqual(mirrored.parts["torso"].rotation, -10)

    def test_gait_cycle_opposite_legs(self):
        track = gait_cycle({"leg_l": 0.0, "leg_r": 0.5,
                            "arm_l": 0.5, "arm_r": 0.0}, period=0.8)
        pose = track.pose_at(0.2)          # quarter cycle
        self.assertGreater(pose.get("leg_l").rotation, 30)
        self.assertLess(pose.get("leg_r").rotation, -30)
        self.assertLess(pose.get("arm_l").rotation, -30)  # counter-swing
        rig = hero_rig()
        states = rig.evaluate(track.pose_at(0.1))
        self.assertEqual(len(states), 6)

    def test_idle_and_bounds(self):
        rig = hero_rig()
        track = idle_cycle(["torso"], amount=0.05)
        self.assertGreater(track.pose_at(0.6).get("torso").scale_x, 1.0)
        x0, y0, x1, y1 = rig.bounds(Pose())
        self.assertLess(x0, -30)
        self.assertGreater(y1, 70)

    def test_rig_validation(self):
        with self.assertRaises(ValueError):
            CharacterRig([Part("a", parent="ghost")])
        with self.assertRaises(ValueError):
            CharacterRig([Part("a", parent="b"), Part("b", parent="a")])


AE_DOC = {
    "compositions": [{
        "name": "Hero", "width": 1080, "height": 1920,
        "frameRate": 30, "duration": 2.0,
        "layers": [
            {"name": "arm", "type": "image", "parent": "body",
             "inPoint": 0, "outPoint": 2,
             "transform": {
                 "position": {"keyframes": [
                     {"time": 0, "value": [400, 800]},
                     {"time": 1, "value": [500, 800]}]},
                 "rotation": 15, "opacity": 90},
             "effects": [{"name": "Glow"}]},
            {"name": "body", "type": "image", "inPoint": 0,
             "outPoint": 2,
             "transform": {"position": [540, 960]}},
            {"name": "title", "type": "text", "text": "HELLO",
             "inPoint": 0.5, "outPoint": 2,
             "transform": {"position": [540, 200]}},
        ],
    }],
}


class TestAeImport(unittest.TestCase):
    def test_import_converts_scenes_clips_and_rig(self):
        project = import_ae_project(AE_DOC)
        self.assertEqual(len(project.scenes), 1)
        scene = project.scenes[0]
        self.assertEqual((scene.width, scene.height), (1080, 1920))
        arm = next(c for c in scene.clips if c.name == "arm")
        self.assertEqual(arm.parent, "body")
        self.assertEqual(len(arm.track), 2)          # two key samples
        self.assertAlmostEqual(arm.track[0][1], 400)  # x at t=0
        self.assertAlmostEqual(arm.track[1][1], 500)
        self.assertAlmostEqual(arm.track[0][3], 15)   # rotation
        self.assertAlmostEqual(arm.track[0][6], 0.9)  # opacity 90%
        self.assertIsNotNone(scene.rig)
        states = scene.rig.evaluate(Pose())
        self.assertEqual(len(states), 3)
        # effects are reported, not silently dropped
        self.assertTrue(any("Glow" in u for u in project.unsupported))
        doc = project.to_dict()
        self.assertEqual(doc["format"], "maki-project/1")
        self.assertEqual(doc["scenes"][0]["clips"][0]["effects"],
                         ["Glow"])


class TestHomeLayout(unittest.TestCase):
    def test_layout_rects_no_overlap_and_hidden(self):
        config = HomeConfig(columns=2)
        config.set_section_visible("tips", False)
        rects = layout_home(config, 800)
        self.assertNotIn("tips", rects)
        self.assertIn("greeting", rects)
        items = list(rects.items())
        for i, (name_a, a) in enumerate(items):
            for name_b, b in items[i + 1:]:
                overlap = (a.x < b.x + b.w and b.x < a.x + a.w
                           and a.y < b.y + b.h and b.y < a.y + a.h)
                self.assertFalse(overlap, f"{name_a} overlaps {name_b}")
        # full-span section takes the inner width
        self.assertAlmostEqual(rects["greeting"].w, 800 - 32)

    def test_compact_density_shrinks(self):
        comfy = layout_home(HomeConfig(density="comfortable"), 800)
        compact = layout_home(HomeConfig(density="compact"), 800)
        self.assertLess(compact["greeting"].h, comfy["greeting"].h)

    def test_drop_target_reorders(self):
        config = HomeConfig(columns=1)
        rects = layout_home(config, 400)
        first = config.visible_sections()[0]
        last = config.visible_sections()[-1]
        cx, cy = rects[last].centre
        idx = drop_target_index(config, 400, first, cx, cy + 500)
        self.assertEqual(idx, len(config.section_order) - 1)
        config.move_section(first, idx)
        self.assertEqual(config.visible_sections()[-1], first)


class TestPackDownloader(unittest.TestCase):
    def _drive(self, downloader, item_id, payload):
        q = downloader.queue
        q.start_next()
        q.resolved(item_id, total_bytes=len(payload))
        q.receive(item_id, payload)
        return q.finish(item_id)

    def test_pack_installs_only_when_all_verified(self):
        dl = PackDownloader()
        a, b = b"hello pack", b"second file!"
        pack = dl.enqueue_pack("intro-pack", [
            PackFile("https://example.com/a.zip", "a.zip",
                     hashlib.sha256(a).hexdigest(), len(a)),
            PackFile("https://example.com/b.zip", "b.zip",
                     hashlib.sha256(b).hexdigest(), len(b)),
        ], version="1.2")
        self.assertFalse(dl.pack_status("intro-pack")["installed"])
        self._drive(dl, pack.item_ids[0], a)
        status = dl.pack_status("intro-pack")
        self.assertFalse(status["installed"])
        self.assertEqual(status["files_done"], 1)
        self.assertAlmostEqual(status["progress"],
                               len(a) / (len(a) + len(b)))
        # corrupt second file -> hash verification fails the item
        self._drive(dl, pack.item_ids[1], b"X" * len(b))
        status = dl.pack_status("intro-pack")
        self.assertFalse(status["installed"])
        self.assertEqual(status["failed"][0]["filename"], "b.zip")
        self.assertIn("sha256", status["failed"][0]["error"])
        # retry with correct bytes -> installed
        self.assertEqual(dl.retry_failed("intro-pack"), ["b.zip"])
        self._drive(dl, pack.item_ids[1], b)
        self.assertTrue(dl.pack_status("intro-pack")["installed"])
        # on-disk re-verification catches later corruption
        ok = dl.verify_pack("intro-pack", {"a.zip": a, "b.zip": b})
        self.assertTrue(ok["ok"])
        bad = dl.verify_pack("intro-pack", {"a.zip": a,
                                            "b.zip": b"tampered!!"})
        self.assertFalse(bad["ok"])

    def test_enqueue_is_all_or_nothing(self):
        dl = PackDownloader()
        with self.assertRaises(Exception):
            dl.enqueue_pack("bad", [
                PackFile("https://example.com/a.zip", "a.zip"),
                PackFile("https://user:pass@example.com/b.zip", "b.zip"),
            ])
        self.assertEqual(dl.queue.items, {})
        self.assertNotIn("bad", dl.packs)


if __name__ == "__main__":
    unittest.main()
