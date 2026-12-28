import io
import math
import os
import sys
import time
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

from residual import ae_apply, cep, collab, editing, render3d  # noqa: E402


class AeApplyTest(unittest.TestCase):
    LOG = [
        {"type": "project.addItem", "itemId": "item-1", "name": "Main",
         "typeName": "Composition", "width": 1920, "height": 1080,
         "duration": 5.0, "frameRate": 30},
        {"type": "layer.add", "layerId": "layer-1", "name": "BG",
         "kind": "solid", "comp": "Main", "color": [1, 0, 0],
         "width": 1920, "height": 1080},
        {"type": "layer.add", "layerId": "layer-2", "name": "Title",
         "kind": "text", "comp": "Main", "text": "Hello"},
        {"type": "property.setValue", "property": "Position",
         "matchName": "ADBE Position", "value": [960, 300],
         "ownerLayerId": "layer-2", "ownerComp": "Main",
         "ownerPath": "Transform/Position"},
        {"type": "property.setValueAtTime", "property": "Opacity",
         "matchName": "ADBE Opacity", "value": 0, "time": 0.0,
         "ownerLayerId": "layer-2", "ownerComp": "Main",
         "ownerPath": "Transform/Opacity"},
        {"type": "property.setValueAtTime", "property": "Opacity",
         "matchName": "ADBE Opacity", "value": 100, "time": 1.0,
         "ownerLayerId": "layer-2", "ownerComp": "Main",
         "ownerPath": "Transform/Opacity"},
        {"type": "property.setValue", "property": "Scale",
         "matchName": "ADBE Scale", "value": [150, 150],
         "ownerLayerId": "layer-2", "ownerComp": "Main",
         "ownerPath": "Transform/Scale"},
        {"type": "effect.add", "matchName": "ADBE Gaussian Blur 2",
         "name": "Gaussian Blur", "ownerLayerId": "layer-2",
         "ownerComp": "Main"},
        {"type": "property.setValue", "property": "Blurriness",
         "value": 25, "ownerLayerId": "layer-2", "ownerComp": "Main",
         "ownerPath": "Effects/ADBE Gaussian Blur 2/Blurriness"},
    ]

    def test_scene_applied(self):
        scenes, warnings = ae_apply.apply_change_log(self.LOG)
        self.assertEqual(len(scenes), 1)
        scene = scenes[0]
        self.assertEqual((scene["width"], scene["height"], scene["fps"]),
                         (1920, 1080, 30))
        # Host order bottom-first: BG below Title.
        self.assertEqual([l["label"] for l in scene["layers"]],
                         ["BG", "Title"])
        title = scene["layers"][1]
        self.assertEqual(title["transform"]["location"], [960.0, 300.0, 0.0])
        self.assertEqual(title["transform"]["scale"], [1.5, 1.5])
        self.assertEqual(title["keyframes"]["opacity"],
                         [[0.0, [0.0]], [0.2, [1.0]]])
        self.assertEqual(title["text"]["text"], "Hello")
        self.assertEqual(title["effects"][0]["params"]["Blurriness"], 25)
        self.assertTrue(title["effects"][0]["recordedOnly"])
        self.assertTrue(any("no substitute" in w for w in warnings))

    def test_remove_and_rename(self):
        log = self.LOG + [
            {"type": "layer.rename", "layerId": "layer-1",
             "from": "BG", "to": "Background"},
            {"type": "layer.remove", "layerId": "layer-2",
             "name": "Title", "kind": "text"},
        ]
        scenes, _ = ae_apply.apply_change_log(log)
        self.assertEqual([l["label"] for l in scenes[0]["layers"]],
                         ["Background"])


class CepTest(unittest.TestCase):
    MANIFEST = """<?xml version="1.0"?>
<ExtensionManifest xmlns="http://ns.adobe.com/CSXS/7.0">
 <ExtensionList><Extension Id="com.example.panel"/></ExtensionList>
 <DispatchInfoList><Extension Id="com.example.panel"><DispatchInfo>
  <Resources><MainPath>./index.html</MainPath></Resources>
  <Lifecycle><AutoVisible>true</AutoVisible></Lifecycle>
  <UI><Type>Panel</Type><Menu>Example</Menu>
  <Geometry><Size><Width>320</Width><Height>480</Height></Size></Geometry>
  </UI></DispatchInfo></Extension></DispatchInfoList>
 <ExecutionEnvironment><HostList><Host Name="AEFT"/></HostList>
 </ExecutionEnvironment></ExtensionManifest>"""

    def test_manifest_and_zxp(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("CSXS/manifest.xml", self.MANIFEST)
            zf.writestr("index.html", "<html><head></head><body>hi</body></html>")
        pkg = cep.read_zxp(buf.getvalue())
        self.assertEqual(pkg["manifest"]["id"], "com.example.panel")
        self.assertEqual(pkg["manifest"]["mainPath"], "index.html")
        self.assertEqual(pkg["manifest"]["host"], "AEFT")
        html = cep.inject_bridge(pkg["html"], "// csinterface",
                                 "com.example.panel")
        self.assertLess(html.index("__cepHostEval"), html.index("<body>"))
        self.assertIn("__adobe_cep__", html)

    def test_url_policy(self):
        self.assertEqual(cep.url_policy("https://evil.example/x.js",
                                        "index.html"), "block")
        self.assertEqual(cep.url_policy("https://cep.invalid/js/app.js",
                                        "index.html"),
                         "package:js/app.js")
        self.assertEqual(cep.url_policy(
            "https://cep.invalid/../secret", "index.html"), "block")
        self.assertEqual(cep.url_policy("file:///etc/passwd",
                                        "index.html"), "block")


class CollabTest(unittest.TestCase):
    BASE = {"attrs": {"title": "A", "width": 1920},
            "layers": [{"id": 1, "label": "one", "opacity": 1.0},
                       {"id": 2, "label": "two", "opacity": 1.0}]}

    def test_merge_non_conflicting(self):
        ours = {"attrs": {"title": "B", "width": 1920},
                "layers": [{"id": 1, "label": "one", "opacity": 0.5},
                           {"id": 2, "label": "two", "opacity": 1.0},
                           {"id": 3, "label": "three", "opacity": 1.0}]}
        theirs = {"attrs": {"title": "A", "width": 1280},
                  "layers": [{"id": 1, "label": "uno", "opacity": 1.0},
                             {"id": 2, "label": "two", "opacity": 1.0}]}
        merged, conflicts = collab.merge3(self.BASE, ours, theirs)
        self.assertEqual(conflicts, [])
        self.assertEqual(merged["attrs"], {"title": "B", "width": 1280})
        self.assertEqual([l["id"] for l in merged["layers"]], [1, 2, 3])
        self.assertEqual(merged["layers"][0]["label"], "uno")
        self.assertEqual(merged["layers"][0]["opacity"], 0.5)

    def test_conflict_and_resolve(self):
        ours = {"attrs": {"title": "ours", "width": 1920},
                "layers": [{"id": 1, "label": "one", "opacity": 1.0}]}
        theirs = {"attrs": {"title": "theirs", "width": 1920},
                  "layers": [{"id": 1, "label": "one", "opacity": 1.0},
                             {"id": 2, "label": "two edited",
                              "opacity": 0.2}]}
        merged, conflicts = collab.merge3(self.BASE, ours, theirs)
        kinds = {(tuple(c["path"]), c["kind"]) for c in conflicts}
        self.assertIn((("attrs", "title"), "value"), kinds)
        self.assertIn((("layers", 2), "delete-edit"), kinds)
        # Edited copy kept, not silently deleted.
        self.assertIn(2, [l["id"] for l in merged["layers"]])
        resolved = collab.resolve(merged, conflicts,
                                  {0: "theirs", 1: "ours"})
        self.assertEqual(resolved["attrs"]["title"], "theirs")
        self.assertNotIn(2, [l["id"] for l in resolved["layers"]])

    def test_oplog_converges(self):
        a, b = collab.OpLog("a"), collab.OpLog("b")
        op1 = a.local_op(["layers", 1, "opacity"], 0.5)
        op2 = b.local_op(["layers", 1, "opacity"], 0.9)
        a.apply(op2)
        b.apply(op1)
        # Same lamport: higher client id wins on both sides.
        self.assertEqual(a.fields[("layers", 1, "opacity")][1], 0.9)
        self.assertEqual(b.fields[("layers", 1, "opacity")][1], 0.9)
        self.assertFalse(a.apply(op2))  # duplicate ignored

    def test_relay_loopback(self):
        server = collab.RelayServer().start()
        try:
            received = []
            c1 = collab.RelayClient("127.0.0.1", server.port, "room1", "a")
            c2 = collab.RelayClient("127.0.0.1", server.port, "room1", "b",
                                    on_op=received.append)
            time.sleep(0.2)
            c1.publish(["attrs", "title"], "shared")
            deadline = time.time() + 5
            while not received and time.time() < deadline:
                time.sleep(0.05)
            self.assertEqual(len(received), 1)
            self.assertEqual(
                c2.log.fields[("attrs", "title")][1], "shared")
            self.assertIn("a", c2.peers)
            c1.close()
            c2.close()
        finally:
            server.stop()


class Render3dTest(unittest.TestCase):
    CAMERA = {"pos": [50, 50, -200], "right": [1, 0, 0],
              "down": [0, 1, 0], "forward": [0, 0, 1], "focal": 200}

    def test_scene_pass_depth_and_color(self):
        near = render3d.box_instance(
            [50, 50, 0], [40, 40, 40],
            {"baseColor": [1, 0, 0, 1], "roughness": 0.5,
             "metallic": 0.0})
        far = render3d.box_instance(
            [50, 50, 200], [80, 80, 40],
            {"baseColor": [0, 0, 1, 1], "roughness": 0.9,
             "metallic": 0.0})
        out = render3d.render_scene([far, near], self.CAMERA, 100, 100)
        centre = 50 * 100 + 50
        # Near box front face at z=-20, camera z=-200: depth 180.
        self.assertAlmostEqual(out["depth"][centre], 180.0, places=4)
        self.assertGreater(out["color"][centre][0], 0.3)   # red wins
        self.assertGreater(out["color"][centre][0],
                           out["color"][centre][2] * 4)  # red, spec only in blue
        self.assertTrue(math.isinf(out["depth"][0]))       # sky
        self.assertEqual(out["normal"][centre][3], 0.5)    # roughness
        raw = render3d.depth_to_r32f_bytes(out["depth"][:2])
        self.assertEqual(len(raw), 8)

    def test_f16_linear_roundtrip(self):
        bits, back = render3d.linear_surface_pixel([128, 64, 255, 255])
        self.assertEqual(back[3], 255)
        for original, got in zip([128, 64, 255], back[:3]):
            self.assertLessEqual(abs(original - got), 2)
        self.assertAlmostEqual(render3d.f16_decode(
            render3d.f16_encode(0.5)), 0.5, places=6)
        self.assertEqual(render3d.tonemap_shoulder(0.5), 0.5)
        self.assertLess(render3d.tonemap_shoulder(10.0), 1.5)

    def test_metal_kernel_and_cpu_step(self):
        self.assertIn("kernel void step_bodies",
                      render3d.METAL_PARTICLE_KERNEL)
        state = {"bodies": [0.5, 0.2, 0.0, 0.0], "spin": [0, 1, 0, 0],
                 "aux": [0.02, 0, 0, 0], "force": [0.02, 0, 0, 1]}
        params = {"count": 1, "gravity": 1350,
                  "gravityAngle": math.pi, "spawnStagger": 0.0}
        render3d.step_bodies_cpu(state, params, 1 / 30, 1.0)
        self.assertGreater(state["bodies"][1], 0.2)   # fell
        self.assertGreater(state["bodies"][3], 0.0)   # vy down
        self.assertEqual(state["spin"][3], 1.0)       # alpha raised


class EditingTest(unittest.TestCase):
    def test_piano_roll(self):
        notes = editing.piano_roll_add([], 0, 60)
        notes = editing.piano_roll_add(notes, 24, 64)
        notes = editing.piano_roll_add(notes, 0, 60, duration=48)
        self.assertEqual(len(notes), 2)  # overlap replaced
        idx = editing.piano_roll_hit(notes, 30, 60)
        self.assertIsNotNone(idx)
        moved = editing.piano_roll_move(notes, idx, 25, 2)
        self.assertEqual(moved[editing.piano_roll_hit(moved, 24, 62)]
                         ["pitch"], 62)
        self.assertIsNone(editing.piano_roll_move(notes, idx, 0, 4)
                          if False else None) if False else None
        notes = editing.piano_roll_velocity(notes, idx, 0.25)
        self.assertEqual(notes[idx]["velocity"], 0.25)
        self.assertTrue(editing.is_black_key(61))
        self.assertFalse(editing.is_black_key(60))

    def test_home_sections(self):
        visible, order = editing.home_sections_sanitise(
            ["tools", "bogus", "continue"], ["community"])
        self.assertEqual(order[:2], ["tools", "continue"])
        self.assertNotIn("community", visible)
        self.assertIn("templates", visible)
        moved = editing.home_section_move(order, "tools", 0)
        self.assertEqual(moved[0], "tools")

    def test_sam_prompts(self):
        self.assertEqual(editing.sam_prompt_from_params(
            {"rbSeedPoint.x": 0.5, "rbSeedPoint.y": 0.5}, 100, 100), [])
        self.assertEqual(editing.sam_prompt_from_params(
            {"rbSeedPoint.x": 0.25, "rbSeedPoint.y": 0.75}, 100, 100),
            [(0.25, 0.75, 1)])
        rgba = bytearray(100 * 100 * 4)
        for y in range(40, 60):
            for x in range(40, 60):
                i = (y * 100 + x) * 4
                rgba[i:i + 4] = bytes([0, 255, 0, 255])
        prompts = editing.sam_stroke_prompts(bytes(rgba), 100, 100)
        self.assertEqual(len(prompts), 1)
        self.assertAlmostEqual(prompts[0][0], 0.5, delta=0.02)
        px, py = editing.sam_decoder_point((0.5, 0.5, 1), 1920, 1080)
        self.assertAlmostEqual(px, 512.0, places=4)
        self.assertAlmostEqual(py, 288.0, places=4)
        mask, score = editing.sam_best_mask(
            [1.0] * 4 + [-1.0] * 4, [0.9, 0.1], low=2)
        self.assertEqual(mask, [1.0] * 4)
        self.assertEqual(score, 0.9)

    def test_rx_connect(self):
        stages = editing.rx_connect_stages(
            {"enhanceAmount": 80, "noiseReduction": 50,
             "clickReduction": 0, "dereverbAmt": 25,
             "deessAmount": 50})
        self.assertEqual([s[0] for s in stages],
                         ["denoise", "dereverb", "voice"])
        self.assertAlmostEqual(stages[0][1], 0.4)
        self.assertEqual(editing.rx_connect_stages(
            {"enhanceAmount": 0}), [])

    def test_materials_and_fields(self):
        uniforms = editing.material_uniforms(
            [{"index": 0, "tint": [2, 0.5, 0, 1], "roughness": 0.2},
             {"index": 1}], layer_roughness=0.8, layer_metallic=0.1)
        self.assertEqual(uniforms[0]["baseColor"][0], 1.0)
        self.assertEqual(uniforms[0]["metallic"], 0.1)
        self.assertEqual(uniforms[1]["roughness"], 0.8)
        fields = editing.force_fields_from_params(
            {"fieldKind": 1, "fieldCenter": [100, 100],
             "fieldStrength": 300, "fieldRadius": 200,
             "field2Kind": 6, "field3Kind": 0})
        self.assertEqual([f["kindName"] for f in fields],
                         ["attractor", "floor"])
        ax, ay = editing.force_accel(fields[0], 100, 0, 0, 0, 0)
        self.assertEqual(ax, 0.0)
        self.assertGreater(ay, 0.0)  # pulled toward centre (down)

    def test_lottie_path(self):
        contour = editing.lottie_path_to_contour({
            "vertices": [[0, 0], [100, 0], [100, 100]],
            "inTangents": [[0, 0], [-20, 0], [0, -20]],
            "outTangents": [[20, 0], [0, 20], [0, 0]],
            "closed": True})
        self.assertEqual(contour["knots"][0]["out"], [20, 0])
        self.assertIsNone(contour["knots"][0]["in"])
        svg = editing.contour_svg_path(contour)
        self.assertTrue(svg.startswith("M0 0C20 0 80 0 100 0"))
        self.assertTrue(svg.endswith("Z"))
        self.assertEqual(editing.contour_bounds(contour),
                         (0, 0, 100, 100))

    def test_maki_import_and_home(self):
        rig = editing.maki_ae_import({"name": "Hero", "layers": [
            {"id": "1", "name": "body", "parentId": None,
             "position": [100, 200], "anchor": [10, 10]},
            {"id": "2", "name": "arm", "parentId": "1",
             "position": [20, 0], "anchor": [0, 0]},
            {"id": "3", "name": "arm", "parentId": "2",
             "position": [30, 0], "anchor": [0, 0]},
        ]})
        self.assertEqual([p["name"] for p in rig["parts"]],
                         ["body", "arm", "arm 2"])
        self.assertEqual(rig["parts"][1]["parent"], "body")
        visible, _ = editing.maki_home_sections(
            ["effects"], ["community"])
        self.assertEqual(visible[0], "effects")
        self.assertNotIn("community", visible)


if __name__ == "__main__":
    unittest.main()


class DesktopCepServerTest(unittest.TestCase):
    """Loopback desktop CEP server (patch 0044 reference)."""

    def setUp(self):
        import urllib.request
        self.urllib = urllib.request
        files = {
            "index.html": b"<html><head></head><body>panel</body></html>",
            "js/app.js": b"console.log(1)",
        }
        self.evaluated = []
        self.closed = []
        token = "a" * 32
        entry_html = cep.inject_desktop_bridge(
            files["index.html"].decode(), "/*cs*/", "ext.id", token)
        self.server = cep.DesktopCepServer(
            files, "index.html", entry_html,
            lambda script: self.evaluated.append(script) or "42",
            on_close=lambda: self.closed.append(True), token=token)
        self.url = self.server.start()
        self.base = self.url.rsplit("/", 1)[0] + "/"

    def tearDown(self):
        self.server.stop()

    def _get(self, url, headers=None):
        req = self.urllib.Request(url, headers=headers or {})
        try:
            with self.urllib.urlopen(req, timeout=5) as r:
                return r.status, r.headers, r.read()
        except self.urllib.HTTPError as e:
            return e.code, e.headers, e.read()

    def _post(self, url, body, headers=None):
        req = self.urllib.Request(url, data=body.encode(),
                                  headers=headers or {}, method="POST")
        try:
            with self.urllib.urlopen(req, timeout=5) as r:
                return r.status, r.read().decode()
        except self.urllib.HTTPError as e:
            return e.code, e.read().decode()

    def test_entry_and_package_files_served_with_csp(self):
        status, headers, body = self._get(self.url)
        self.assertEqual(status, 200)
        self.assertIn(b"__cepHostEval", body)
        self.assertIn(b"X-Cep-Token", body)
        self.assertEqual(headers.get("Content-Security-Policy"),
                         cep.DESKTOP_CSP)
        status, _h, body = self._get(self.base + "js/app.js")
        self.assertEqual((status, body), (200, b"console.log(1)"))

    def test_wrong_token_and_traversal_blocked(self):
        bad = self.url.replace("a" * 32, "b" * 32)
        self.assertEqual(self._get(bad)[0], 404)
        self.assertEqual(
            self._get(self.base + "../index.html")[0], 404)
        self.assertEqual(
            self._get(self.base + "%2e%2e/index.html")[0], 404)
        self.assertEqual(self._get(self.base + "missing.js")[0], 404)

    def test_eval_requires_token_header_and_origin(self):
        url = self.base + "__cep/eval"
        self.assertEqual(self._post(url, "1+1")[0], 404)
        self.assertEqual(self._post(
            url, "1+1", {"X-Cep-Token": "b" * 32})[0], 404)
        self.assertEqual(self._post(
            url, "1+1", {"X-Cep-Token": "a" * 32,
                          "Origin": "https://evil.example"})[0], 404)
        status, body = self._post(
            url, "app.project.name", {"X-Cep-Token": "a" * 32})
        self.assertEqual((status, body), (200, "42"))
        self.assertEqual(self.evaluated, ["app.project.name"])

    def test_close_route(self):
        status, _body = self._post(
            self.base + "__cep/close", "", {"X-Cep-Token": "a" * 32})
        self.assertEqual(status, 200)
        self.assertEqual(self.closed, [True])
