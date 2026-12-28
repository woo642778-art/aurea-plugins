#!/usr/bin/env python3
"""Golden vectors for patch 0022 (Blender foundation Kotlin port).

Runs the Python original (foundation/blender.py) only; writes
editor/verify/golden_blender.json with full double precision
(json.dump uses repr -> shortest round-trip representation).

Scope of the port: mat4/TRS, Mesh (cube/AABB/bounds/normals/volume/
transformed/merged) and the modifier stack (mirror/array/Catmull-Clark
subdivision/boolean AABB), wired into the host model-import path.
Scene/SceneObject, MaterialNodes, FCurve/Action/NLA and render tiling
stay Python-only for now: pose evaluation and shading run in C++
(shared/cpp/model.cpp), and the host has no NLA strip authoring or
material-node graph entry point yet.

Re-run:  python3 editor/tools/gen_golden_blender.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "foundation"))

import blender as bl  # noqa: E402


def mesh_case(mesh, vertices=True):
    lo, hi = mesh.bounds()
    case = {
        "vertex_count": len(mesh.vertices),
        "edge_count": len(mesh.edges),
        "face_count": len(mesh.faces),
        "bounds_lo": list(lo),
        "bounds_hi": list(hi),
        "volume": mesh.volume(),
    }
    if vertices:
        case["vertices"] = [list(v) for v in mesh.vertices]
        case["faces"] = [list(f) for f in mesh.faces]
    return case


def main():
    trs_matrix = bl.compose_trs((1.0, 2.0, 3.0), (0.3, -0.2, 0.5),
                                (2.0, 0.5, 1.5))
    cube = bl.Mesh.cube(2.0)
    offset_cube = bl.Mesh.cube(2.0, (1.5, 0.0, 0.0))
    other = bl.Mesh.cube(2.0, (1.0, 0.0, 0.0))
    far = bl.Mesh.cube(2.0, (10.0, 0.0, 0.0))

    subdiv1 = bl.modifier_subdivision(cube, 1)
    subdiv2 = bl.modifier_subdivision(cube, 2)
    subdiv2_case = mesh_case(subdiv2, vertices=False)
    subdiv2_case["vertex_0"] = list(subdiv2.vertices[0])
    subdiv2_case["vertex_50"] = list(subdiv2.vertices[50])
    subdiv2_case["vertex_normals_0"] = list(subdiv2.vertex_normals()[0])

    golden = {
        "source": "foundation/blender.py",
        "trs": {
            "location": [1.0, 2.0, 3.0],
            "rotation_euler": [0.3, -0.2, 0.5],
            "scale": [2.0, 0.5, 1.5],
            "matrix": [list(row) for row in trs_matrix],
            "applied": [list(bl.mat4_apply(trs_matrix, p))
                        for p in [(1.0, 0.0, 0.0), (0.25, -0.5, 2.0),
                                  (0.0, 0.0, 0.0)]],
            "points": [[1.0, 0.0, 0.0], [0.25, -0.5, 2.0], [0.0, 0.0, 0.0]],
        },
        "cube": dict(mesh_case(cube),
                     vertex_normals=[list(n) for n in cube.vertex_normals()],
                     face_areas=[cube.face_area(f) for f in cube.faces],
                     face_normals=[list(cube.face_normal(f))
                                   for f in cube.faces]),
        "transformed_cube": mesh_case(cube.transformed(trs_matrix)),
        "mirror": mesh_case(bl.modifier_mirror(offset_cube, axis=0)),
        "mirror_on_plane": mesh_case(bl.modifier_mirror(
            bl.Mesh.cube(2.0, (1.0, 0.0, 0.0)), axis=0)),
        "array_relative": mesh_case(bl.modifier_array(
            cube, count=3, offset=(0.0, 0.5, 0.0),
            relative_offset=(1.0, 0.0, 0.0))),
        "array_constant": mesh_case(bl.modifier_array(
            cube, count=2, offset=(3.0, 0.0, 0.0))),
        "subdivision_1": dict(mesh_case(subdiv1),
                              vertex_normals=[list(n) for n in
                                              subdiv1.vertex_normals()]),
        "subdivision_2": subdiv2_case,
        "boolean_intersect": mesh_case(
            bl.modifier_boolean(cube, other, "intersect")),
        "boolean_union": mesh_case(
            bl.modifier_boolean(cube, other, "union")),
        "boolean_difference": mesh_case(
            bl.modifier_boolean(cube, other, "difference")),
        "boolean_difference_disjoint": mesh_case(
            bl.modifier_boolean(cube, far, "difference")),
        "stack_mirror_subdivision": mesh_case(bl.apply_modifier_stack(
            offset_cube,
            [("mirror", {"axis": 0}), ("subdivision", {"levels": 1})]),
            vertices=False),
        "stack_disabled_skipped": mesh_case(bl.apply_modifier_stack(
            cube,
            [("array", {"count": 4, "offset": (3.0, 0.0, 0.0)}, False),
             ("mirror", {"axis": 1})]),
            vertices=False),
    }
    out = ROOT / "verify" / "golden_blender.json"
    out.write_text(json.dumps(golden, indent=1) + "\n", encoding="utf-8")
    scalars = 0

    def count(value):
        nonlocal scalars
        if isinstance(value, (int, float)):
            scalars += 1
        elif isinstance(value, list):
            for item in value:
                count(item)
        elif isinstance(value, dict):
            for item in value.values():
                count(item)

    count(golden)
    print(f"wrote {out} ({scalars} numeric scalars)")


if __name__ == "__main__":
    main()
