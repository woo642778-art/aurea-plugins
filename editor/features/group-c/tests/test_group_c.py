import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from group_c import (AssetLibrary, CycleError, DownloadQueue,
                     DownloadState, GraphError, HomeConfig, InvalidTransition,
                     NodeGraph, contrast_ratio, parse_ae_json, parse_lottie,
                     sanitize_filename)
from group_c.downloads import DownloadError
from group_c.lottie import LottieError
from group_c.ae_json import AeJsonError


class NodeGraphTest(unittest.TestCase):
    def build(self):
        g = NodeGraph()
        g.add_node("constant", "a", {"value": 3})
        g.add_node("constant", "b", {"value": 4})
        g.add_node("add", "sum")
        g.add_node("multiply", "prod")
        g.connect("a", "out", "sum", "a")
        g.connect("b", "out", "sum", "b")
        g.connect("sum", "out", "prod", "a")
        g.connect("b", "out", "prod", "b")
        return g

    def test_evaluate_and_topo(self):
        g = self.build()
        order = g.topological_order()
        self.assertLess(order.index("a"), order.index("sum"))
        self.assertLess(order.index("sum"), order.index("prod"))
        self.assertEqual(g.output_value("prod"), 28.0)

    def test_cycle_rejected_and_wire_rolled_back(self):
        g = self.build()
        with self.assertRaises(CycleError):
            g.connect("prod", "out", "sum", "a")
        self.assertEqual(g.output_value("prod"), 28.0)

    def test_type_mismatch(self):
        g = NodeGraph()
        g.add_node("color", "c")
        g.add_node("smoothstep", "s")
        with self.assertRaises(GraphError):
            g.connect("c", "out", "s", "a")

    def test_float_broadcast_and_vec(self):
        g = NodeGraph()
        g.add_node("constant", "k", {"value": 2})
        g.add_node("normalize", "n")
        g.connect("k", "out", "n", "a")  # float -> vec3 broadcast
        out = g.output_value("n")
        self.assertAlmostEqual(out[0], 1 / 3 ** 0.5)

    def test_incremental_dirty(self):
        g = self.build()
        g.evaluate()
        self.assertEqual(g.dirty_nodes, set())
        g.set_param("a", "value", 10)
        self.assertEqual(g.dirty_nodes, {"a", "sum", "prod"})
        self.assertEqual(g.output_value("prod"), 56.0)

    def test_time_node(self):
        g = NodeGraph()
        g.add_node("time", "t")
        g.add_node("sin", "s")
        g.connect("t", "out", "s", "a")
        self.assertAlmostEqual(g.output_value("s", time=0.0), 0.0)
        import math
        self.assertAlmostEqual(g.output_value("s", time=math.pi / 2), 1.0)

    def test_mute_bypass_and_remove(self):
        g = self.build()
        g.set_muted("sum", True)
        self.assertEqual(g.output_value("prod"), 12.0)  # a passes through
        g.remove_node("prod")
        self.assertNotIn("prod", g.nodes)

    def test_serialize_roundtrip(self):
        g = self.build()
        g2 = NodeGraph.from_dict(json.loads(json.dumps(g.to_dict())))
        self.assertEqual(g2.output_value("prod"), 28.0)

    def test_mix_clamp_smoothstep(self):
        g = NodeGraph()
        g.add_node("mix", "m", {"a": 0, "b": 10, "t": 0.25})
        self.assertEqual(g.output_value("m"), 2.5)


LOTTIE = {
    "v": "5.7.4", "fr": 30, "ip": 0, "op": 60, "w": 512, "h": 512,
    "nm": "demo",
    "assets": [{"id": "img1", "w": 100, "h": 100, "u": "images/",
                "p": "logo.png", "e": 0},
               {"id": "pre1", "layers": [
                   {"ind": 1, "ty": 1, "nm": "bg", "sc": "#ff0000",
                    "sw": 10, "sh": 10, "ip": 0, "op": 60, "ks": {}}]}],
    "layers": [
        {"ind": 1, "ty": 4, "nm": "shape", "ip": 0, "op": 60, "parent": 2,
         "ks": {"o": {"a": 1, "k": [
                    {"t": 0, "s": [0], "o": {"x": [0.42], "y": [0]},
                     "i": {"x": [0.58], "y": [1]}},
                    {"t": 30, "s": [100]}]},
                "r": {"a": 0, "k": 45},
                "p": {"a": 1, "k": [
                    {"t": 0, "s": [0, 0], "to": [50, -50],
                     "o": {"x": [0], "y": [0]}, "i": {"x": [1], "y": [1]}},
                    {"t": 60, "s": [100, 0], "ti": [-50, -50]}]},
                "s": {"a": 0, "k": [50, 50, 100]},
                "a": {"a": 0, "k": [10, 10, 0]}},
         "shapes": [{"ty": "gr", "nm": "g", "it": [
             {"ty": "rc", "s": {"a": 0, "k": [100, 50]},
              "p": {"a": 0, "k": [0, 0]}, "r": {"a": 0, "k": 8}},
             {"ty": "fl", "c": {"a": 0, "k": [1, 0, 0, 1]},
              "o": {"a": 0, "k": 80}},
             {"ty": "tr", "p": {"a": 0, "k": [5, 5]},
              "s": {"a": 0, "k": [100, 100]}, "o": {"a": 0, "k": 100}}]}]},
        {"ind": 2, "ty": 3, "nm": "ctrl", "ip": 0, "op": 60, "ks": {}},
        {"ind": 3, "ty": 2, "nm": "pic", "refId": "img1", "ip": 0,
         "op": 60, "ks": {"o": {"a": 1, "k": [
             {"t": 0, "s": [100], "h": 1}, {"t": 30, "s": [0]}]}}},
        {"ind": 4, "ty": 5, "nm": "label", "ip": 0, "op": 60, "ks": {},
         "t": {"d": {"k": [{"s": {"t": "Hello"}}]}}},
    ],
    "markers": [{"tm": 15, "cm": "mid", "dr": 0}],
}


class LottieTest(unittest.TestCase):
    def test_parse(self):
        comp = parse_lottie(json.dumps(LOTTIE))
        self.assertEqual((comp.width, comp.fps, comp.duration),
                         (512, 30.0, 2.0))
        self.assertEqual(comp.validate(), [])
        shape = comp.layers[0]
        self.assertEqual(shape.parent_id, "2")
        self.assertEqual(shape.opacity.keyframes[0].value, 0.0)
        self.assertAlmostEqual(shape.opacity.value_at(0.5), 0.5, places=6)
        self.assertEqual(shape.scale.static, (0.5, 0.5, 1.0))
        # Spatial bezier midpoint rises above the straight line.
        mid = shape.position.value_at(1.0)
        self.assertAlmostEqual(mid[0], 50.0)
        self.assertLess(mid[1], 0.0)
        self.assertEqual(shape.shapes[0].children[0].kind, "rect")
        self.assertEqual(shape.shapes[0].children[1].data["opacity"], 0.8)
        pic = comp.layers[2]
        self.assertEqual(pic.asset_id, "img1")
        self.assertEqual(pic.opacity.value_at(0.5), 1.0)   # hold
        self.assertEqual(pic.opacity.value_at(1.0), 0.0)
        self.assertEqual(comp.layers[3].text, "Hello")
        self.assertEqual(comp.markers[0].time, 0.5)
        pre = [a for a in comp.assets if a.kind == "precomp"][0]
        self.assertEqual(pre.layers[0].solid_color, (1.0, 0.0, 0.0, 1.0))
        img = [a for a in comp.assets if a.id == "img1"][0]
        self.assertEqual(img.path, "images/logo.png")

    def test_rejects_non_lottie(self):
        with self.assertRaises(LottieError):
            parse_lottie({"hello": 1})
        with self.assertRaises(LottieError):
            parse_lottie("not json")


AE = {"compositions": [{
    "name": "Main", "width": 1920, "height": 1080, "frameRate": 25,
    "duration": 4.0, "backgroundColor": [0.1, 0.1, 0.1],
    "layers": [
        {"name": "Title", "type": "text", "text": "Hi", "inPoint": 0,
         "outPoint": 4, "parent": "Ctrl",
         "transform": {
             "opacity": {"keyframes": [
                 {"time": 0, "value": 0,
                  "easing": {"influence": 50}},
                 {"time": 1, "value": 100}]},
             "position": {"value": [960, 540]},
             "scale": {"value": [100, 100]}},
         "effects": [{"name": "Glow", "matchName": "ADBE Glo2"}]},
        {"name": "Ctrl", "type": "null", "inPoint": 0, "outPoint": 4,
         "transform": {"rotation": {"keyframes": [
             {"time": 0, "value": 0, "interpolationType": "hold"},
             {"time": 2, "value": 90}]}}},
    ]}]}


class AeJsonTest(unittest.TestCase):
    def test_parse(self):
        comps = parse_ae_json(AE)
        self.assertEqual(len(comps), 1)
        comp = comps[0]
        self.assertEqual(comp.validate(), [])
        title = comp.layers[0]
        self.assertEqual(title.parent_id, comp.layers[1].id)
        self.assertEqual(title.opacity.value_at(1.0), 1.0)
        self.assertEqual(title.scale.static, (1.0, 1.0))
        self.assertEqual(title.effects[0]["match_name"], "ADBE Glo2")
        ctrl = comp.layers[1]
        self.assertEqual(ctrl.rotation.value_at(1.0), 0.0)  # hold
        self.assertEqual(ctrl.rotation.value_at(2.0), 90.0)

    def test_lottie_delegation_and_errors(self):
        self.assertEqual(parse_ae_json(LOTTIE)[0].source_format, "lottie")
        with self.assertRaises(AeJsonError):
            parse_ae_json({"nope": []})


class AssetsTest(unittest.TestCase):
    def setUp(self):
        self.lib = AssetLibrary()
        self.lib.add_path("media/red flare.png", 1000, "a" * 64,
                          tags=["Flare", "overlay"])
        self.lib.add_path("media/blue-flare.mp4", 5000, "b" * 64,
                          tags=["flare"])
        self.lib.add_path("audio/beat loop.wav", 2000, "a" * 64,
                          tags=["music"])

    def test_search_and_filters(self):
        hits = self.lib.search("flare")
        self.assertEqual(len(hits), 2)
        self.assertEqual(self.lib.search("fla", kind="video")[0].kind,
                         "video")
        self.assertEqual(len(self.lib.search("", tags=["flare"])), 2)
        self.assertEqual(self.lib.search("zzz"), [])
        self.assertEqual(self.lib.all_tags()["flare"], 2)

    def test_duplicates_collections_prune(self):
        self.assertEqual(len(self.lib.duplicates()), 1)
        rec = self.lib.search("beat")[0]
        self.lib.create_collection("fav")
        self.lib.add_to_collection("fav", rec.id)
        self.lib.mark_used(rec.id, when=123.0)
        self.assertEqual(self.lib.collection_assets("fav")[0].use_count, 1)
        removed = self.lib.prune_missing({"media/red flare.png"})
        self.assertEqual(len(removed), 2)
        self.assertEqual(self.lib.collection_assets("fav"), [])

    def test_import_plan(self):
        plan = self.lib.plan_import(
            [{"path": "x/red flare.png", "sha256": "c" * 64},
             {"path": "y/other.png", "sha256": "a" * 64},
             {"path": "z/red flare.png", "sha256": "d" * 64}], "assets")
        self.assertEqual(plan[0]["dest"], "assets/red flare (2).png")
        self.assertEqual(plan[1]["action"], "skip")
        self.assertEqual(plan[2]["dest"], "assets/red flare (3).png")

    def test_persistence(self):
        lib2 = AssetLibrary.from_dict(
            json.loads(json.dumps(self.lib.to_dict())))
        self.assertEqual(len(lib2.assets), 3)
        self.assertEqual(lib2.total_bytes(), 8000)


class DownloadsTest(unittest.TestCase):
    def test_happy_path_with_hash(self):
        payload = b"hello material" * 100
        q = DownloadQueue(max_concurrent=1)
        item = q.enqueue("https://example.com/pack.zip",
                         total_bytes=len(payload),
                         expected_sha256=hashlib.sha256(payload).hexdigest())
        self.assertEqual(q.start_next(), [item])
        q.resolved(item.id)
        q.receive(item.id, payload[:500])
        self.assertAlmostEqual(item.progress, 500 / len(payload))
        q.receive(item.id, payload[500:])
        q.finish(item.id)
        self.assertEqual(item.state, DownloadState.COMPLETED)

    def test_hash_mismatch_fails_then_retry_reset(self):
        q = DownloadQueue()
        item = q.enqueue("https://example.com/a.bin", total_bytes=3,
                         expected_sha256="0" * 64)
        q.start_next(); q.resolved(item.id); q.receive(item.id, b"abc")
        q.finish(item.id)
        self.assertEqual(item.state, DownloadState.FAILED)
        self.assertIn("sha256", item.error)
        q.retry(item.id, reset=True)
        self.assertEqual(item.received_bytes, 0)

    def test_priority_concurrency_pause_resume(self):
        q = DownloadQueue(max_concurrent=1)
        low = q.enqueue("https://e.com/low.bin", priority=0)
        high = q.enqueue("https://e.com/high.bin", priority=10)
        self.assertEqual(q.start_next(), [high])
        self.assertEqual(q.next_runnable(), [])
        q.resolved(high.id)
        q.receive(high.id, b"12345")
        q.pause(high.id)
        self.assertTrue(high.resumable)
        started = q.start_next()
        self.assertEqual(started, [low])
        q.cancel(low.id)
        q.resume(high.id)
        q.start_next(); q.resolved(high.id)
        q.prime_hash(high.id, b"12345")     # resumed prefix
        q.receive(high.id, b"678")
        item = q.finish(high.id)
        self.assertEqual(item.actual_sha256,
                         hashlib.sha256(b"12345678").hexdigest())
        self.assertEqual(item.state, DownloadState.COMPLETED)

    def test_invalid_transitions_and_urls(self):
        q = DownloadQueue()
        item = q.enqueue("https://e.com/x.bin")
        with self.assertRaises(InvalidTransition):
            q.receive(item.id, b"data")
        with self.assertRaises(DownloadError):
            q.enqueue("ftp://e.com/x")
        with self.assertRaises(DownloadError):
            q.enqueue("https://user:pass@e.com/x")
        with self.assertRaises(DownloadError):
            q.enqueue("https://e.com/y", expected_sha256="zz")

    def test_quota_filename_dedupe_persistence(self):
        q = DownloadQueue(quota_bytes=100)
        q.enqueue("https://e.com/a.zip", total_bytes=80)
        with self.assertRaises(DownloadError):
            q.enqueue("https://e.com/b.zip", total_bytes=30)
        dup = q.enqueue("https://e.com/a.zip")
        self.assertEqual(dup.filename, "a (2).zip")
        self.assertEqual(sanitize_filename("../../etc/pa ss?.png"),
                         "pa ss_.png")
        q.start_next()
        q2 = DownloadQueue.from_dict(json.loads(json.dumps(q.to_dict())))
        states = {i.state for i in q2.items.values()}
        self.assertIn(DownloadState.PAUSED, states)  # active -> paused

    def test_retry_limit_and_backoff(self):
        q = DownloadQueue()
        item = q.enqueue("https://e.com/x.bin", max_attempts=1)
        q.start_next()
        q.fail(item.id, "boom")
        self.assertEqual(item.backoff_seconds(), 1.0)
        with self.assertRaises(DownloadError):
            q.retry(item.id)


class HomeTest(unittest.TestCase):
    def test_edit_and_validate(self):
        cfg = HomeConfig()
        self.assertEqual(cfg.validate(), [])
        cfg.move_section("tools", 0)
        self.assertEqual(cfg.visible_sections()[0], "tools")
        cfg.set_section_visible("tips", False)
        self.assertNotIn("tips", cfg.visible_sections())
        cfg.pin_tool("node_editor", 0)
        cfg.pin_tool("node_editor")          # re-pin moves, no duplicate
        self.assertEqual(cfg.pinned_tools.count("node_editor"), 1)
        self.assertTrue(cfg.toggle_widget("storage"))
        self.assertFalse(cfg.toggle_widget("storage"))

    def test_contrast(self):
        self.assertAlmostEqual(contrast_ratio("#000000", "#ffffff"), 21.0,
                               places=1)
        cfg = HomeConfig()
        cfg.theme.text = cfg.theme.background
        self.assertTrue(any("contrast" in p for p in cfg.validate()))

    def test_load_sanitise_and_migrate(self):
        cfg, notes = HomeConfig.from_dict({
            "version": 2, "section_order": ["tools", "bogus", "tools"],
            "widgets": ["storage", "nope"], "columns": 99,
            "density": "weird"})
        self.assertEqual(cfg.section_order[0], "tools")
        self.assertEqual(cfg.columns, 4)
        self.assertEqual(cfg.density, "comfortable")
        self.assertTrue(notes)
        old, notes2 = HomeConfig.from_dict(
            {"version": 1, "order": ["assets"], "hidden": ["tips"],
             "dark": False, "accent": "#ff8800"})
        self.assertEqual(old.section_order[0], "assets")
        self.assertEqual(old.theme.accent, "#ff8800")
        self.assertIn("tips", old.hidden_sections)


if __name__ == "__main__":
    unittest.main()
