#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0022 Kotlin port.

Re-runs the Python original (foundation/blender.py) on the inputs
recorded in verify/golden_blender.json and compares against the
recorded outputs. This guards the numeric oracle the Kotlin
BlenderCoreTest embeds; it does NOT execute Kotlin (no JVM locally --
Kotlin compile/JUnit are not-run until CI). Regenerate the oracle with
tools/gen_golden_blender.py only when the Python original changes on
purpose, and update the Kotlin test in the same change.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "foundation"))

import blender as bl  # noqa: E402

PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name}")


def close(a, b, tol=1e-12):
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    return abs(float(a) - float(b)) <= tol


def mesh_matches(mesh, case):
    lo, hi = mesh.bounds()
    ok = (len(mesh.vertices) == case["vertex_count"]
          and len(mesh.edges) == case["edge_count"]
          and len(mesh.faces) == case["face_count"]
          and close(list(lo), case["bounds_lo"])
          and close(list(hi), case["bounds_hi"])
          and close(mesh.volume(), case["volume"]))
    if "vertices" in case:
        ok = ok and close([list(v) for v in mesh.vertices],
                          case["vertices"])
        ok = ok and [list(f) for f in mesh.faces] == case["faces"]
    return ok


def main():
    path = os.path.join(ROOT, "verify", "golden_blender.json")
    golden = json.load(open(path, encoding="utf-8"))

    trs = golden["trs"]
    matrix = bl.compose_trs(tuple(trs["location"]),
                            tuple(trs["rotation_euler"]),
                            tuple(trs["scale"]))
    ok = close([list(row) for row in matrix], trs["matrix"])
    ok = ok and close([list(bl.mat4_apply(matrix, tuple(p)))
                       for p in trs["points"]], trs["applied"])
    check("compose_trs/mat4_apply match Python original", ok)

    cube = bl.Mesh.cube(2.0)
    offset_cube = bl.Mesh.cube(2.0, (1.5, 0.0, 0.0))
    other = bl.Mesh.cube(2.0, (1.0, 0.0, 0.0))
    far = bl.Mesh.cube(2.0, (10.0, 0.0, 0.0))
    ok = mesh_matches(cube, golden["cube"])
    ok = ok and close([list(n) for n in cube.vertex_normals()],
                      golden["cube"]["vertex_normals"])
    ok = ok and close([cube.face_area(f) for f in cube.faces],
                      golden["cube"]["face_areas"])
    ok = ok and close([list(cube.face_normal(f)) for f in cube.faces],
                      golden["cube"]["face_normals"])
    ok = ok and mesh_matches(cube.transformed(matrix),
                             golden["transformed_cube"])
    check("cube mesh/bounds/normals/volume/transformed match", ok)

    ok = mesh_matches(bl.modifier_mirror(offset_cube, axis=0),
                      golden["mirror"])
    ok = ok and mesh_matches(
        bl.modifier_mirror(bl.Mesh.cube(2.0, (1.0, 0.0, 0.0)), axis=0),
        golden["mirror_on_plane"])
    ok = ok and mesh_matches(bl.modifier_array(
        cube, count=3, offset=(0.0, 0.5, 0.0),
        relative_offset=(1.0, 0.0, 0.0)), golden["array_relative"])
    ok = ok and mesh_matches(bl.modifier_array(
        cube, count=2, offset=(3.0, 0.0, 0.0)),
        golden["array_constant"])
    check("mirror/array modifiers match", ok)

    subdiv1 = bl.modifier_subdivision(cube, 1)
    ok = mesh_matches(subdiv1, golden["subdivision_1"])
    ok = ok and close([list(n) for n in subdiv1.vertex_normals()],
                      golden["subdivision_1"]["vertex_normals"])
    subdiv2 = bl.modifier_subdivision(cube, 2)
    case = golden["subdivision_2"]
    ok = ok and mesh_matches(subdiv2, case)
    ok = ok and close(list(subdiv2.vertices[0]), case["vertex_0"])
    ok = ok and close(list(subdiv2.vertices[50]), case["vertex_50"])
    ok = ok and close(list(subdiv2.vertex_normals()[0]),
                      case["vertex_normals_0"])
    check("Catmull-Clark subdivision levels 1-2 match", ok)

    ok = mesh_matches(bl.modifier_boolean(cube, other, "intersect"),
                      golden["boolean_intersect"])
    ok = ok and mesh_matches(bl.modifier_boolean(cube, other, "union"),
                             golden["boolean_union"])
    ok = ok and mesh_matches(
        bl.modifier_boolean(cube, other, "difference"),
        golden["boolean_difference"])
    ok = ok and mesh_matches(bl.modifier_boolean(cube, far, "difference"),
                             golden["boolean_difference_disjoint"])
    check("boolean AABB operations match", ok)

    ok = mesh_matches(bl.apply_modifier_stack(
        offset_cube,
        [("mirror", {"axis": 0}), ("subdivision", {"levels": 1})]),
        golden["stack_mirror_subdivision"])
    ok = mesh_matches(bl.apply_modifier_stack(
        cube,
        [("array", {"count": 4, "offset": (3.0, 0.0, 0.0)}, False),
         ("mirror", {"axis": 1})]),
        golden["stack_disabled_skipped"])
    check("modifier stack order/disabled handling matches", ok)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
