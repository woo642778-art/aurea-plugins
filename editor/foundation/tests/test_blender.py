import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import blender as bl


class TestSceneGraph(unittest.TestCase):
    def test_parent_world_matrix(self):
        scene = bl.Scene(objects=[
            bl.SceneObject("child", location=(1, 0, 0), parent="parent"),
            bl.SceneObject("parent", location=(0, 0, 5),
                           rotation_euler=(0, 0, math.pi / 2)),
        ])
        world = scene.world_matrices()
        # child offset (1,0,0) rotated +90 about Z -> (0,1,0), plus (0,0,5)
        p = bl.mat4_apply(world["child"], (0, 0, 0))
        self.assertAlmostEqual(p[0], 0.0, places=9)
        self.assertAlmostEqual(p[1], 1.0, places=9)
        self.assertAlmostEqual(p[2], 5.0, places=9)
        order = [o.name for o in scene.evaluation_order()]
        self.assertLess(order.index("parent"), order.index("child"))

    def test_scale_and_cycle(self):
        scene = bl.Scene(objects=[
            bl.SceneObject("a", parent="b"), bl.SceneObject("b", parent="a")])
        with self.assertRaises(ValueError):
            scene.world_matrices()
        m = bl.compose_trs((1, 2, 3), (0, 0, 0), (2, 2, 2))
        self.assertEqual(bl.mat4_apply(m, (1, 0, 0)), (3.0, 2.0, 3.0))

    def test_evaluated_meshes_hide_render(self):
        scene = bl.Scene(objects=[
            bl.SceneObject("cube", mesh=bl.Mesh.cube(2),
                           location=(10, 0, 0)),
            bl.SceneObject("hidden", mesh=bl.Mesh.cube(2), hide_render=True),
            bl.SceneObject("cam", type="CAMERA"),
        ])
        meshes = scene.evaluated_meshes()
        self.assertEqual(set(meshes), {"cube"})
        lo, hi = meshes["cube"].bounds()
        self.assertEqual(lo, (9.0, -1.0, -1.0))
        self.assertEqual(hi, (11.0, 1.0, 1.0))


class TestMesh(unittest.TestCase):
    def test_cube_volume_normals_area(self):
        cube = bl.Mesh.cube(2.0)
        cube.validate()
        self.assertAlmostEqual(cube.volume(), 8.0, places=9)  # outward winding
        for f in cube.faces:
            n = cube.face_normal(f)
            self.assertAlmostEqual(math.sqrt(sum(x * x for x in n)), 1.0)
            self.assertAlmostEqual(cube.face_area(f), 4.0)
        vnormals = cube.vertex_normals()
        for v, n in zip(cube.vertices, vnormals):
            # corner normal points outward along the diagonal
            self.assertGreater(sum(v[i] * n[i] for i in range(3)), 0)

    def test_validate_rejects_bad_indices(self):
        with self.assertRaises(ValueError):
            bl.Mesh([(0, 0, 0)], [], [(0, 1, 2)]).validate()


class TestModifiers(unittest.TestCase):
    def test_mirror_merges_plane_vertices(self):
        # half-cube: x in [0, 1]
        half = bl.Mesh.from_aabb((0, -1, -1), (1, 1, 1))
        mirrored = bl.modifier_mirror(half, axis=0)
        lo, hi = mirrored.bounds()
        self.assertEqual(lo[0], -1.0)
        self.assertEqual(hi[0], 1.0)
        # 4 plane vertices shared: 8 + 4 new
        self.assertEqual(len(mirrored.vertices), 12)
        self.assertEqual(len(mirrored.faces), 12)

    def test_array_relative_offset(self):
        cube = bl.Mesh.cube(2.0)
        arr = bl.modifier_array(cube, count=3, relative_offset=(1.1, 0, 0))
        self.assertEqual(len(arr.vertices), 24)
        lo, hi = arr.bounds()
        self.assertAlmostEqual(lo[0], -1.0)
        self.assertAlmostEqual(hi[0], 1.0 + 2 * 2.2)
        self.assertAlmostEqual(abs(arr.volume()), 24.0, places=9)

    def test_subdivision_cube(self):
        cube = bl.Mesh.cube(2.0)
        sub = bl.modifier_subdivision(cube, levels=1)
        # 8 vert points + 12 edge points + 6 face points; 6*4 quads
        self.assertEqual(len(sub.vertices), 26)
        self.assertEqual(len(sub.faces), 24)
        self.assertTrue(all(len(f) == 4 for f in sub.faces))
        # CC pulls corner (vertex) points inside the cage; face points
        # stay on the original face planes, so bounds remain +-1
        corner_max = max(abs(c) for v in sub.vertices[:8] for c in v)
        self.assertLess(corner_max, 1.0)
        self.assertGreater(corner_max, 0.5)
        lo, hi = sub.bounds()
        self.assertAlmostEqual(hi[0], 1.0)
        self.assertLess(abs(sub.volume()), 8.0)
        self.assertGreater(abs(sub.volume()), 3.0)
        sub2 = bl.modifier_subdivision(cube, levels=2)
        self.assertEqual(len(sub2.faces), 96)

    def test_subdivision_flat_grid_stays_flat(self):
        # 2x2 quad grid in z=0 plane: subdivision must keep z=0 and the
        # boundary rule keeps the outline sensible
        verts = [(x, y, 0) for y in range(3) for x in range(3)]
        faces = []
        for y in range(2):
            for x in range(2):
                a = y * 3 + x
                faces.append((a, a + 1, a + 4, a + 3))
        sub = bl.modifier_subdivision(bl.Mesh(verts, [], faces), 1)
        self.assertTrue(all(abs(v[2]) < 1e-12 for v in sub.vertices))
        self.assertEqual(len(sub.faces), 16)

    def test_boolean_aabb(self):
        a = bl.Mesh.from_aabb((0, 0, 0), (2, 2, 2))
        b = bl.Mesh.from_aabb((1, 0, 0), (3, 2, 2))
        inter = bl.modifier_boolean(a, b, "intersect")
        self.assertAlmostEqual(abs(inter.volume()), 4.0, places=9)
        diff = bl.modifier_boolean(a, b, "difference")
        self.assertAlmostEqual(abs(diff.volume()), 4.0, places=9)
        # difference where B punches through the middle: exact volume
        c = bl.Mesh.from_aabb((0.5, 0.5, -1), (1.5, 1.5, 3))
        diff2 = bl.modifier_boolean(a, c, "difference")
        self.assertAlmostEqual(abs(diff2.volume()), 8.0 - 2.0, places=9)
        union = bl.modifier_boolean(a, b, "union")
        lo, hi = union.bounds()
        self.assertEqual((lo, hi), ((0, 0, 0), (3, 2, 2)))
        far = bl.Mesh.from_aabb((10, 0, 0), (11, 1, 1))
        self.assertEqual(bl.modifier_boolean(a, far, "intersect").faces, [])
        self.assertAlmostEqual(
            abs(bl.modifier_boolean(a, far, "difference").volume()), 8.0)

    def test_modifier_stack_order_and_disable(self):
        cube = bl.Mesh.cube(2.0)
        out = bl.apply_modifier_stack(cube, [
            ("array", {"count": 2, "offset": (3, 0, 0)}),
            ("subdivision", {"levels": 1}, False),   # disabled
        ])
        self.assertEqual(len(out.faces), 12)
        out = bl.apply_modifier_stack(cube, [
            ("mirror", {"axis": 0}),
            ("array", {"count": 2, "offset": (0, 5, 0)}),
        ])
        self.assertEqual(len(out.faces), 24)


class TestMaterialNodes(unittest.TestCase):
    def checker_material(self):
        nodes = {
            "coord": bl.ShaderNode("texcoord"),
            "check": bl.ShaderNode(
                "checker", {"scale": 2.0, "color1": (1, 0, 0),
                            "color2": (0, 0, 1)},
                {"vector": ("coord", "uv")}),
            "bsdf": bl.ShaderNode("principled", {"roughness": 1.0},
                                  {"base_color": ("check", "color")}),
            "output": bl.ShaderNode("output", {},
                                    {"surface": ("bsdf", "bsdf")}),
        }
        return bl.MaterialNodes(nodes)

    def test_checker_and_principled_diffuse(self):
        mat = self.checker_material()
        red = mat.evaluate(uv=(0.1, 0.1))["color"]
        blue = mat.evaluate(uv=(0.6, 0.1))["color"]
        # facing light: diffuse = base/pi (+ small specular)
        self.assertGreater(red[0], 0.3)
        self.assertLess(red[2], 0.05)
        self.assertGreater(blue[2], 0.3)
        # back-facing light: black
        dark = mat.evaluate(uv=(0.1, 0.1), light_dir=(0, 0, -1))["color"]
        self.assertEqual(dark, (0.0, 0.0, 0.0))

    def test_metallic_tints_specular_and_kills_diffuse(self):
        def make(metallic):
            nodes = {
                "bsdf": bl.ShaderNode("principled",
                                      {"base_color": (1.0, 0.7, 0.3),
                                       "roughness": 0.2,
                                       "metallic": metallic}),
                "output": bl.ShaderNode("output", {},
                                        {"surface": ("bsdf", "bsdf")}),
            }
            return bl.MaterialNodes(nodes).evaluate()["color"]
        dielectric, metal = make(0.0), make(1.0)
        # metal specular is tinted: R/B ratio much larger than dielectric
        self.assertGreater(metal[0] / max(metal[2], 1e-9),
                           dielectric[0] / max(dielectric[2], 1e-9))

    def test_math_mix_ramp_mapping(self):
        nodes = {
            "v": bl.ShaderNode("value", {"value": 0.25}),
            "ramp": bl.ShaderNode(
                "color_ramp",
                {"stops": [(0.0, (0, 0, 0)), (0.5, (1, 0, 0)),
                           (1.0, (1, 1, 1))]},
                {"fac": ("v", "value")}),
            "output": bl.ShaderNode("output", {},
                                    {"surface": ("ramp", "color")}),
        }
        color = bl.MaterialNodes(nodes).evaluate()["color"]
        self.assertAlmostEqual(color[0], 0.5)
        self.assertAlmostEqual(color[1], 0.0)

    def test_node_cycle_rejected(self):
        nodes = {
            "a": bl.ShaderNode("math", {"operation": "add"},
                               {"a": ("b", "value")}),
            "b": bl.ShaderNode("math", {"operation": "add"},
                               {"a": ("a", "value")}),
            "output": bl.ShaderNode("output", {},
                                    {"surface": ("a", "value")}),
        }
        with self.assertRaises(ValueError):
            bl.MaterialNodes(nodes).evaluate()


def make_action():
    return bl.Action("Walk", [
        bl.FCurve("location", 2, [bl.FKeyframe(1, 0.0, "linear"),
                                  bl.FKeyframe(11, 1.0, "linear"),
                                  bl.FKeyframe(21, 0.0, "linear")]),
        bl.FCurve("rotation_euler", 2, [
            bl.FKeyframe(1, 0.0, "bezier",
                         handle_right=(4, 0.0)),
            bl.FKeyframe(11, 1.0, "bezier", handle_left=(8, 1.0))]),
    ])


class TestActionNLA(unittest.TestCase):
    def test_fcurve_interp_modes(self):
        action = make_action()
        self.assertAlmostEqual(action.evaluate(6)[("location", 2)], 0.5)
        rot = action.fcurves[1]
        self.assertAlmostEqual(rot.value_at(6), 0.5, places=6)
        self.assertLess(rot.value_at(3), 0.2)      # eased start
        const = bl.FCurve("scale", 0, [bl.FKeyframe(1, 2.0, "constant"),
                                       bl.FKeyframe(10, 3.0)])
        self.assertEqual(const.value_at(9), 2.0)
        self.assertEqual(const.value_at(10), 3.0)

    def test_nla_repeat_blend_and_add(self):
        action = make_action()
        strip = bl.NLAStrip(action, start_frame=1, repeat=2)
        self.assertAlmostEqual(strip.length, 40.0)
        pose = bl.evaluate_nla([strip], 26)   # second repeat, local frame 6
        self.assertAlmostEqual(pose[("location", 2)], 0.5)
        # blend-in halves influence at midpoint of the blend
        strip2 = bl.NLAStrip(action, start_frame=1, blend_in=10)
        pose = bl.evaluate_nla([strip2], 6, {("location", 2): 10.0})
        self.assertAlmostEqual(pose[("location", 2)],
                               10.0 * 0.5 + 0.5 * 0.5)
        # additive strip stacks on base
        strip3 = bl.NLAStrip(action, start_frame=1, blend_type="add")
        pose = bl.evaluate_nla([strip3], 11, {("location", 2): 5.0})
        self.assertAlmostEqual(pose[("location", 2)], 6.0)
        # muted / outside range: base untouched
        pose = bl.evaluate_nla([bl.NLAStrip(action, 100)], 6,
                               {("location", 2): 7.0})
        self.assertEqual(pose[("location", 2)], 7.0)

    def test_apply_pose(self):
        obj = bl.SceneObject("o", location=(0, 0, 0))
        bl.apply_pose_to_object(obj, {("location", 2): 3.5,
                                      ("scale", 0): 2.0})
        self.assertEqual(obj.location, (0, 0, 3.5))
        self.assertEqual(obj.scale, (2.0, 1.0, 1.0))


class TestTiles(unittest.TestCase):
    def test_exact_coverage_and_center_order(self):
        tiles = bl.render_tiles(1920, 1080, 256)
        self.assertEqual(sum(t.area for t in tiles), 1920 * 1080)
        seen = set()
        for t in tiles:
            for y in range(t.y, t.y + t.height):
                for x in range(t.x, t.x + t.width):
                    self.assertNotIn((x, y), seen)
                    seen.add((x, y))
        # first tile is near the centre
        first = tiles[0]
        self.assertLess(abs(first.x + first.width / 2 - 960), 256)
        self.assertLess(abs(first.y + first.height / 2 - 540), 256)

    def test_distribute_balances_area(self):
        tiles = bl.render_tiles(1000, 1000, 128)
        buckets = bl.distribute_tiles(tiles, 4)
        loads = [sum(t.area for t in b) for b in buckets]
        self.assertEqual(sum(loads), 1000 * 1000)
        self.assertLess(max(loads) - min(loads), 128 * 128)


if __name__ == "__main__":
    unittest.main()
