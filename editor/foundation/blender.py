"""Blender foundation: scene graph, mesh data, modifier stack, material
nodes, actions/NLA and render tiling.

Pure Python reference implementation.  Blender conventions: Z up,
right-handed, Euler XYZ order, frames (not seconds) for animation,
matrices are 4x4 row-major tuples applied as M @ [x, y, z, 1].
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


# --------------------------------------------------------------------------
# math helpers
# --------------------------------------------------------------------------
def mat4_identity():
    return ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


def mat4_mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(4))
                       for j in range(4)) for i in range(4))


def mat4_apply(m, p):
    x, y, z = p
    w = m[3][0] * x + m[3][1] * y + m[3][2] * z + m[3][3]
    return ((m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3]) / w,
            (m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3]) / w,
            (m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3]) / w)


def compose_trs(location=(0, 0, 0), rotation_euler=(0, 0, 0), scale=(1, 1, 1)):
    """T @ Rz @ Ry @ Rx @ S  (Blender 'XYZ' Euler)."""
    rx, ry, rz = rotation_euler
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rot_x = ((1, 0, 0, 0), (0, cx, -sx, 0), (0, sx, cx, 0), (0, 0, 0, 1))
    rot_y = ((cy, 0, sy, 0), (0, 1, 0, 0), (-sy, 0, cy, 0), (0, 0, 0, 1))
    rot_z = ((cz, -sz, 0, 0), (sz, cz, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
    scl = ((scale[0], 0, 0, 0), (0, scale[1], 0, 0),
           (0, 0, scale[2], 0), (0, 0, 0, 1))
    trn = ((1, 0, 0, location[0]), (0, 1, 0, location[1]),
           (0, 0, 1, location[2]), (0, 0, 0, 1))
    return mat4_mul(trn, mat4_mul(rot_z, mat4_mul(rot_y, mat4_mul(rot_x, scl))))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _scale(a, s):
    return tuple(x * s for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(a):
    n = math.sqrt(_dot(a, a))
    if n == 0:
        raise ValueError("zero-length vector")
    return tuple(x / n for x in a)


def _avg(points):
    n = len(points)
    return tuple(sum(p[i] for p in points) / n for i in range(3))


# --------------------------------------------------------------------------
# Mesh data
# --------------------------------------------------------------------------
@dataclass
class Mesh:
    vertices: list = field(default_factory=list)   # [(x,y,z), ...]
    edges: list = field(default_factory=list)      # [(i,j), ...]
    faces: list = field(default_factory=list)      # [(i,j,k,...), ...] polygons

    def validate(self):
        n = len(self.vertices)
        for e in self.edges:
            if len(e) != 2 or not all(0 <= i < n for i in e):
                raise ValueError(f"bad edge {e}")
        for f in self.faces:
            if len(f) < 3 or len(set(f)) != len(f) or not all(0 <= i < n for i in f):
                raise ValueError(f"bad face {f}")
        return True

    @classmethod
    def cube(cls, size=2.0, center=(0, 0, 0)):
        h = size / 2
        cx, cy, cz = center
        v = [(cx + dx, cy + dy, cz + dz)
             for dz in (-h, h) for dy in (-h, h) for dx in (-h, h)]
        # outward-wound quads
        faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4),
                 (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        edges = sorted({tuple(sorted((f[i], f[(i + 1) % len(f)])))
                        for f in faces for i in range(len(f))})
        return cls(v, edges, faces)

    @classmethod
    def from_aabb(cls, lo, hi):
        cx = tuple((lo[i] + hi[i]) / 2 for i in range(3))
        sx, sy, sz = (hi[i] - lo[i] for i in range(3))
        m = cls.cube(2.0, cx)
        m.vertices = [(cx[0] + (v[0] - cx[0]) * sx / 2,
                       cx[1] + (v[1] - cx[1]) * sy / 2,
                       cx[2] + (v[2] - cx[2]) * sz / 2) for v in m.vertices]
        return m

    def bounds(self):
        if not self.vertices:
            raise ValueError("empty mesh")
        lo = tuple(min(v[i] for v in self.vertices) for i in range(3))
        hi = tuple(max(v[i] for v in self.vertices) for i in range(3))
        return lo, hi

    def face_normal(self, face):
        """Newell's method (robust for non-planar polygons)."""
        nx = ny = nz = 0.0
        pts = [self.vertices[i] for i in face]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        n = math.sqrt(nx * nx + ny * ny + nz * nz)
        if n == 0:
            return (0.0, 0.0, 0.0)
        return (nx / n, ny / n, nz / n)

    def face_area(self, face):
        pts = [self.vertices[i] for i in face]
        total = 0.0
        for i in range(1, len(pts) - 1):
            total += 0.5 * math.sqrt(_dot(
                _cross(_sub(pts[i], pts[0]), _sub(pts[i + 1], pts[0])),
                _cross(_sub(pts[i], pts[0]), _sub(pts[i + 1], pts[0]))))
        return total

    def vertex_normals(self):
        acc = [[0.0, 0.0, 0.0] for _ in self.vertices]
        for f in self.faces:
            n = self.face_normal(f)
            w = self.face_area(f)
            for i in f:
                for k in range(3):
                    acc[i][k] += n[k] * w
        out = []
        for a in acc:
            ln = math.sqrt(sum(x * x for x in a))
            out.append(tuple(x / ln for x in a) if ln else (0.0, 0.0, 1.0))
        return out

    def volume(self):
        """Signed volume via divergence theorem (fan triangulation)."""
        total = 0.0
        for f in self.faces:
            p0 = self.vertices[f[0]]
            for i in range(1, len(f) - 1):
                p1, p2 = self.vertices[f[i]], self.vertices[f[i + 1]]
                total += _dot(p0, _cross(p1, p2)) / 6.0
        return total

    def transformed(self, matrix):
        return Mesh([mat4_apply(matrix, v) for v in self.vertices],
                    list(self.edges), list(self.faces))

    def merged(self, other):
        off = len(self.vertices)
        return Mesh(self.vertices + other.vertices,
                    self.edges + [(a + off, b + off) for a, b in other.edges],
                    self.faces + [tuple(i + off for i in f) for f in other.faces])


def _edges_of(mesh):
    es = set()
    for f in mesh.faces:
        for i in range(len(f)):
            es.add(tuple(sorted((f[i], f[(i + 1) % len(f)]))))
    for e in mesh.edges:
        es.add(tuple(sorted(e)))
    return sorted(es)


# --------------------------------------------------------------------------
# Modifiers
# --------------------------------------------------------------------------
def modifier_mirror(mesh: Mesh, axis=0, merge_tolerance=1e-6) -> Mesh:
    """Mirror across the plane coord[axis]=0.  Vertices on the plane are
    shared (merged); mirrored faces flip winding to stay outward."""
    verts = list(mesh.vertices)
    index_map = {}
    for i, v in enumerate(mesh.vertices):
        if abs(v[axis]) <= merge_tolerance:
            index_map[i] = i
        else:
            mv = list(v)
            mv[axis] = -mv[axis]
            index_map[i] = len(verts)
            verts.append(tuple(mv))
    faces = list(mesh.faces)
    for f in mesh.faces:
        faces.append(tuple(index_map[i] for i in reversed(f)))
    out = Mesh(verts, [], faces)
    out.edges = _edges_of(out)
    return out


def modifier_array(mesh: Mesh, count=2, offset=(0.0, 0.0, 0.0),
                   relative_offset=None) -> Mesh:
    """Linear array.  relative_offset multiplies the mesh bounds size
    (Blender's Relative Offset), added to the constant offset."""
    if count < 1:
        raise ValueError("array count must be >= 1")
    step = list(offset)
    if relative_offset is not None:
        lo, hi = mesh.bounds()
        for i in range(3):
            step[i] += relative_offset[i] * (hi[i] - lo[i])
    result = Mesh(list(mesh.vertices), list(mesh.edges), list(mesh.faces))
    for c in range(1, count):
        moved = Mesh([_add(v, _scale(tuple(step), c)) for v in mesh.vertices],
                     list(mesh.edges), list(mesh.faces))
        result = result.merged(moved)
    return result


def _catmull_clark_once(mesh: Mesh) -> Mesh:
    """One Catmull-Clark level (general n-gon form).

    face point F = centroid; edge point E = avg(endpoints, adjacent F);
    vertex point V' = (avg F + 2*avg edge-midpoints + (n-3)V) / n for
    interior vertices of valence n; boundary vertices use the curve rule
    (6V + neighbours)/8.  Output is all quads."""
    mesh.validate()
    face_pts = [_avg([mesh.vertices[i] for i in f]) for f in mesh.faces]
    edge_faces = {}
    vert_faces = {i: [] for i in range(len(mesh.vertices))}
    vert_edges = {i: set() for i in range(len(mesh.vertices))}
    for fi, f in enumerate(mesh.faces):
        for i in f:
            vert_faces[i].append(fi)
        for k in range(len(f)):
            e = tuple(sorted((f[k], f[(k + 1) % len(f)])))
            edge_faces.setdefault(e, []).append(fi)
            vert_edges[e[0]].add(e)
            vert_edges[e[1]].add(e)

    edge_pts = {}
    for e, fis in edge_faces.items():
        pts = [mesh.vertices[e[0]], mesh.vertices[e[1]]] + [face_pts[fi] for fi in fis]
        # boundary edge (1 adjacent face): midpoint rule
        edge_pts[e] = _avg(pts) if len(fis) == 2 else _avg(pts[:2])

    vert_pts = []
    for i, v in enumerate(mesh.vertices):
        boundary = [e for e in vert_edges[i] if len(edge_faces[e]) == 1]
        if boundary:
            neighbours = [mesh.vertices[e[0] if e[1] == i else e[1]]
                          for e in boundary]
            if len(neighbours) == 2:
                # boundary curve rule: (6V + both neighbours) / 8
                vert_pts.append(tuple(
                    (6 * v[k] + neighbours[0][k] + neighbours[1][k]) / 8
                    for k in range(3)))
            else:
                vert_pts.append(v)   # corner / non-manifold: keep
            continue
        n = len(vert_faces[i])
        if n == 0:
            vert_pts.append(v)
            continue
        f_avg = _avg([face_pts[fi] for fi in vert_faces[i]])
        mids = [_avg([mesh.vertices[e[0]], mesh.vertices[e[1]]])
                for e in vert_edges[i]]
        r_avg = _avg(mids)
        vert_pts.append(tuple(
            (f_avg[k] + 2 * r_avg[k] + (n - 3) * v[k]) / n for k in range(3)))

    verts = vert_pts + [edge_pts[e] for e in sorted(edge_pts)] + face_pts
    edge_index = {e: len(vert_pts) + j for j, e in enumerate(sorted(edge_pts))}
    face_index = {fi: len(vert_pts) + len(edge_pts) + fi
                  for fi in range(len(mesh.faces))}
    faces = []
    for fi, f in enumerate(mesh.faces):
        for k in range(len(f)):
            cur, nxt = f[k], f[(k + 1) % len(f)]
            prv = f[k - 1]
            e_next = edge_index[tuple(sorted((cur, nxt)))]
            e_prev = edge_index[tuple(sorted((prv, cur)))]
            faces.append((cur, e_next, face_index[fi], e_prev))
    out = Mesh(verts, [], faces)
    out.edges = _edges_of(out)
    return out


def modifier_subdivision(mesh: Mesh, levels=1) -> Mesh:
    if levels < 0:
        raise ValueError("levels must be >= 0")
    result = mesh
    for _ in range(levels):
        result = _catmull_clark_once(result)
    return result


def _aabb_intersect(a_lo, a_hi, b_lo, b_hi):
    lo = tuple(max(a_lo[i], b_lo[i]) for i in range(3))
    hi = tuple(min(a_hi[i], b_hi[i]) for i in range(3))
    if any(hi[i] <= lo[i] for i in range(3)):
        return None
    return lo, hi


def modifier_boolean(mesh: Mesh, other: Mesh, operation="union") -> Mesh:
    """Boolean at AABB level, exact for axis-aligned boxes:
    intersect = overlap box; union = bounding box; difference = exact
    slab decomposition of A\\B (up to 6 boxes) when B overlaps A."""
    a_lo, a_hi = mesh.bounds()
    b_lo, b_hi = other.bounds()
    inter = _aabb_intersect(a_lo, a_hi, b_lo, b_hi)
    if operation == "intersect":
        if inter is None:
            return Mesh([], [], [])
        return Mesh.from_aabb(*inter)
    if operation == "union":
        lo = tuple(min(a_lo[i], b_lo[i]) for i in range(3))
        hi = tuple(max(a_hi[i], b_hi[i]) for i in range(3))
        return Mesh.from_aabb(lo, hi)
    if operation == "difference":
        if inter is None:
            return Mesh.from_aabb(a_lo, a_hi)
        i_lo, i_hi = inter
        slabs = []
        # carve along each axis sequentially
        cur_lo, cur_hi = list(a_lo), list(a_hi)
        for axis in range(3):
            if i_lo[axis] > cur_lo[axis]:
                hi = list(cur_hi); hi[axis] = i_lo[axis]
                slabs.append((tuple(cur_lo), tuple(hi)))
            if i_hi[axis] < cur_hi[axis]:
                lo = list(cur_lo); lo[axis] = i_hi[axis]
                slabs.append((tuple(lo), tuple(cur_hi)))
            cur_lo[axis] = max(cur_lo[axis], i_lo[axis])
            cur_hi[axis] = min(cur_hi[axis], i_hi[axis])
        result = Mesh([], [], [])
        for lo, hi in slabs:
            if all(hi[i] > lo[i] for i in range(3)):
                result = result.merged(Mesh.from_aabb(lo, hi))
        return result
    raise ValueError(f"unknown boolean operation {operation!r}")


MODIFIERS = {
    "mirror": lambda m, p: modifier_mirror(m, p.get("axis", 0),
                                           p.get("merge_tolerance", 1e-6)),
    "array": lambda m, p: modifier_array(m, p.get("count", 2),
                                         tuple(p.get("offset", (0, 0, 0))),
                                         p.get("relative_offset")),
    "subdivision": lambda m, p: modifier_subdivision(m, p.get("levels", 1)),
    "boolean": lambda m, p: modifier_boolean(m, p["object_mesh"],
                                             p.get("operation", "union")),
}


def apply_modifier_stack(mesh: Mesh, stack) -> Mesh:
    """stack: [(type, params_dict, show_viewport_bool?), ...] in order."""
    result = mesh
    for entry in stack:
        mtype, params = entry[0], entry[1]
        enabled = entry[2] if len(entry) > 2 else True
        if not enabled:
            continue
        if mtype not in MODIFIERS:
            raise ValueError(f"unknown modifier {mtype!r}")
        result = MODIFIERS[mtype](result, params)
    return result


# --------------------------------------------------------------------------
# Scene graph
# --------------------------------------------------------------------------
@dataclass
class SceneObject:
    name: str
    type: str = "MESH"                 # MESH | CAMERA | LIGHT | EMPTY | CURVE
    location: tuple = (0.0, 0.0, 0.0)
    rotation_euler: tuple = (0.0, 0.0, 0.0)
    scale: tuple = (1.0, 1.0, 1.0)
    parent: str | None = None
    mesh: Mesh | None = None
    modifiers: list = field(default_factory=list)
    material: object = None            # MaterialNodes or None
    hide_render: bool = False
    parent_inverse: object = None      # 4x4, Blender parent-inverse matrix

    def local_matrix(self):
        return compose_trs(self.location, self.rotation_euler, self.scale)


@dataclass
class Scene:
    name: str = "Scene"
    objects: list = field(default_factory=list)
    frame_current: int = 1
    fps: float = 24.0
    resolution: tuple = (1920, 1080)
    camera: str | None = None

    def object(self, name):
        for o in self.objects:
            if o.name == name:
                return o
        raise KeyError(f"no object {name!r}")

    def evaluation_order(self):
        """Parents before children (depsgraph topological order)."""
        by_name = {o.name: o for o in self.objects}
        if len(by_name) != len(self.objects):
            raise ValueError("duplicate object names")
        order, state = [], {}

        def visit(o, stack):
            if state.get(o.name) == 2:
                return
            if state.get(o.name) == 1:
                raise ValueError(f"parent cycle: {' -> '.join(stack + [o.name])}")
            state[o.name] = 1
            if o.parent is not None:
                if o.parent not in by_name:
                    raise ValueError(f"{o.name}: unknown parent {o.parent!r}")
                visit(by_name[o.parent], stack + [o.name])
            state[o.name] = 2
            order.append(o)

        for o in self.objects:
            visit(o, [])
        return order

    def world_matrices(self):
        world = {}
        for o in self.evaluation_order():
            m = o.local_matrix()
            if o.parent is not None:
                pm = world[o.parent]
                if o.parent_inverse is not None:
                    pm = mat4_mul(pm, o.parent_inverse)
                m = mat4_mul(pm, m)
            world[o.name] = m
        return world

    def evaluated_meshes(self):
        """{name: world-space mesh after modifier stack} for renderable
        mesh objects."""
        world = self.world_matrices()
        out = {}
        for o in self.objects:
            if o.type != "MESH" or o.mesh is None or o.hide_render:
                continue
            m = apply_modifier_stack(o.mesh, o.modifiers)
            out[o.name] = m.transformed(world[o.name])
        return out


# --------------------------------------------------------------------------
# Material node evaluation
# --------------------------------------------------------------------------
@dataclass
class ShaderNode:
    type: str
    params: dict = field(default_factory=dict)
    inputs: dict = field(default_factory=dict)  # socket -> (node_name, socket)


class MaterialNodes:
    """Small but real shader graph: value/rgb/texcoord/mapping/math/mix/
    color-ramp/principled/output, evaluated per shading point."""

    def __init__(self, nodes: dict, output="output"):
        self.nodes = nodes          # name -> ShaderNode
        self.output = output

    def evaluate(self, uv=(0.0, 0.0), object_coord=(0.0, 0.0, 0.0),
                 normal=(0.0, 0.0, 1.0), view_dir=(0.0, 0.0, 1.0),
                 light_dir=(0.0, 0.0, 1.0), light_color=(1.0, 1.0, 1.0)):
        ctx = {"uv": uv, "object": object_coord, "normal": _norm(normal),
               "view": _norm(view_dir), "light": _norm(light_dir),
               "light_color": light_color}
        return self._eval(self.output, ctx, {}, ())

    def _input(self, node, socket, default, ctx, cache, stack):
        if socket in node.inputs:
            src_name, src_socket = node.inputs[socket]
            return self._eval(src_name, ctx, cache, stack)[src_socket]
        return node.params.get(socket, default)

    def _eval(self, name, ctx, cache, stack):
        if name in cache:
            return cache[name]
        if name in stack:
            raise ValueError(f"material node cycle at {name!r}")
        if name not in self.nodes:
            raise KeyError(f"no node {name!r}")
        node = self.nodes[name]
        stack = stack + (name,)
        inp = lambda s, d: self._input(node, s, d, ctx, cache, stack)
        t = node.type
        if t == "value":
            out = {"value": float(node.params.get("value", 0.0))}
        elif t == "rgb":
            out = {"color": tuple(node.params.get("color", (1, 1, 1)))}
        elif t == "texcoord":
            out = {"uv": ctx["uv"], "object": ctx["object"],
                   "normal": ctx["normal"]}
        elif t == "mapping":
            v = inp("vector", ctx["uv"])
            loc = node.params.get("location", (0, 0, 0))
            scl = node.params.get("scale", (1, 1, 1))
            rot = node.params.get("rotation_z", 0.0)
            x = (v[0] - 0.5) * scl[0]
            y = (v[1] - 0.5) * scl[1]
            c, s = math.cos(rot), math.sin(rot)
            out = {"vector": (x * c - y * s + 0.5 + loc[0],
                              x * s + y * c + 0.5 + loc[1])}
        elif t == "checker":
            v = inp("vector", ctx["uv"])
            scale = float(inp("scale", 5.0))
            cell = (math.floor(v[0] * scale) + math.floor(v[1] * scale)) % 2
            c1 = inp("color1", (0.8, 0.8, 0.8))
            c2 = inp("color2", (0.2, 0.2, 0.2))
            out = {"color": c1 if cell == 0 else c2, "fac": float(cell)}
        elif t == "math":
            a, b = float(inp("a", 0.0)), float(inp("b", 0.0))
            op = node.params.get("operation", "add")
            ops = {"add": a + b, "subtract": a - b, "multiply": a * b,
                   "divide": a / b if b else 0.0, "power": a ** b,
                   "min": min(a, b), "max": max(a, b),
                   "sin": math.sin(a), "cos": math.cos(a),
                   "abs": abs(a), "sqrt": math.sqrt(max(a, 0.0)),
                   "floor": math.floor(a), "fract": a - math.floor(a),
                   "modulo": a % b if b else 0.0,
                   "smoothstep": (lambda x: x * x * (3 - 2 * x))(
                       max(0.0, min(1.0, a)))}
            if op not in ops:
                raise ValueError(f"unknown math operation {op!r}")
            v = ops[op]
            if node.params.get("clamp"):
                v = max(0.0, min(1.0, v))
            out = {"value": float(v)}
        elif t == "mix":
            fac = max(0.0, min(1.0, float(inp("fac", 0.5))))
            a, b = inp("a", (0, 0, 0)), inp("b", (1, 1, 1))
            if isinstance(a, (int, float)):
                out = {"result": a + (b - a) * fac}
            else:
                out = {"result": tuple(a[i] + (b[i] - a[i]) * fac
                                       for i in range(3))}
        elif t == "color_ramp":
            fac = max(0.0, min(1.0, float(inp("fac", 0.5))))
            stops = sorted(node.params.get("stops",
                                            [(0.0, (0, 0, 0)), (1.0, (1, 1, 1))]))
            color = stops[-1][1]
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if p0 <= fac <= p1:
                    u = 0.0 if p1 == p0 else (fac - p0) / (p1 - p0)
                    color = tuple(c0[i] + (c1[i] - c0[i]) * u for i in range(3))
                    break
            out = {"color": color, "alpha": 1.0}
        elif t == "principled":
            out = {"bsdf": self._principled(node, inp, ctx)}
        elif t == "output":
            out = {"color": inp("surface", (0.0, 0.0, 0.0))}
        else:
            raise ValueError(f"unknown node type {t!r}")
        cache[name] = out
        return out

    def _principled(self, node, inp, ctx):
        """Lambert diffuse + GGX specular for one directional light."""
        base = inp("base_color", (0.8, 0.8, 0.8))
        roughness = max(0.01, min(1.0, float(inp("roughness", 0.5))))
        metallic = max(0.0, min(1.0, float(inp("metallic", 0.0))))
        alpha = float(inp("alpha", 1.0))
        n, v, l = ctx["normal"], ctx["view"], ctx["light"]
        ndl = max(0.0, _dot(n, l))
        if ndl <= 0.0:
            return (0.0, 0.0, 0.0)
        ndv = max(1e-6, _dot(n, v))
        h = _norm(_add(v, l))
        ndh = max(0.0, _dot(n, h))
        vdh = max(0.0, _dot(v, h))
        a2 = (roughness * roughness) ** 2
        denom = ndh * ndh * (a2 - 1) + 1
        d_ggx = a2 / (math.pi * denom * denom) if denom else 0.0
        k = (roughness + 1) ** 2 / 8
        g = (ndl / (ndl * (1 - k) + k)) * (ndv / (ndv * (1 - k) + k)) \
            if ndl > 0 else 0.0
        f0 = tuple(0.04 * (1 - metallic) + base[i] * metallic for i in range(3))
        fresnel = tuple(f0[i] + (1 - f0[i]) * (1 - vdh) ** 5 for i in range(3))
        spec = tuple(d_ggx * g * fresnel[i] / max(4 * ndv * ndl, 1e-9)
                     if ndl > 0 else 0.0 for i in range(3))
        diffuse = tuple(base[i] * (1 - metallic) / math.pi for i in range(3))
        lc = ctx["light_color"]
        return tuple((diffuse[i] + spec[i]) * ndl * lc[i] * alpha
                     for i in range(3))


# --------------------------------------------------------------------------
# Actions & NLA
# --------------------------------------------------------------------------
@dataclass
class FKeyframe:
    frame: float
    value: float
    interp: str = "bezier"             # constant | linear | bezier
    handle_left: tuple | None = None   # absolute (frame, value)
    handle_right: tuple | None = None


class FCurve:
    def __init__(self, data_path, index=0, keyframes=()):
        self.data_path = data_path
        self.index = index
        self.keyframes = sorted(keyframes, key=lambda k: k.frame)

    def value_at(self, frame):
        kfs = self.keyframes
        if not kfs:
            return None
        if frame <= kfs[0].frame:
            return kfs[0].value
        if frame >= kfs[-1].frame:
            return kfs[-1].value
        for a, b in zip(kfs, kfs[1:]):
            if a.frame <= frame < b.frame:
                if a.interp == "constant":
                    return a.value
                if a.interp == "linear":
                    u = (frame - a.frame) / (b.frame - a.frame)
                    return a.value + (b.value - a.value) * u
                # bezier with absolute handles (auto handles = thirds)
                span = b.frame - a.frame
                p1 = a.handle_right or (a.frame + span / 3,
                                        a.value + (b.value - a.value) / 3)
                p2 = b.handle_left or (b.frame - span / 3,
                                       b.value - (b.value - a.value) / 3)
                # solve x(u)=frame by bisection (monotonic for sane handles)
                lo, hi = 0.0, 1.0
                for _ in range(60):
                    u = (lo + hi) / 2
                    w = 1 - u
                    x = (w ** 3 * a.frame + 3 * w * w * u * p1[0]
                         + 3 * w * u * u * p2[0] + u ** 3 * b.frame)
                    if x < frame:
                        lo = u
                    else:
                        hi = u
                u = (lo + hi) / 2
                w = 1 - u
                return (w ** 3 * a.value + 3 * w * w * u * p1[1]
                        + 3 * w * u * u * p2[1] + u ** 3 * b.value)
        return kfs[-1].value


@dataclass
class Action:
    name: str
    fcurves: list = field(default_factory=list)

    @property
    def frame_range(self):
        frames = [k.frame for fc in self.fcurves for k in fc.keyframes]
        return (min(frames), max(frames)) if frames else (0.0, 0.0)

    def evaluate(self, frame):
        """{(data_path, index): value} at a frame."""
        return {(fc.data_path, fc.index): fc.value_at(frame)
                for fc in self.fcurves if fc.keyframes}


@dataclass
class NLAStrip:
    action: Action
    start_frame: float
    scale: float = 1.0                 # strip length = action length * scale
    repeat: float = 1.0
    blend_type: str = "replace"        # replace | add
    influence: float = 1.0
    blend_in: float = 0.0              # frames
    blend_out: float = 0.0
    muted: bool = False

    @property
    def length(self):
        a0, a1 = self.action.frame_range
        return (a1 - a0) * self.scale * self.repeat

    @property
    def end_frame(self):
        return self.start_frame + self.length

    def influence_at(self, frame):
        if self.muted or not (self.start_frame <= frame <= self.end_frame):
            return 0.0
        w = self.influence
        if self.blend_in > 0:
            w *= max(0.0, min(1.0, (frame - self.start_frame) / self.blend_in))
        if self.blend_out > 0:
            w *= max(0.0, min(1.0, (self.end_frame - frame) / self.blend_out))
        return w

    def action_frame(self, frame):
        a0, a1 = self.action.frame_range
        span = a1 - a0
        if span == 0:
            return a0
        local = (frame - self.start_frame) / self.scale
        return a0 + (local % span if self.repeat > 1 else min(local, span))


def evaluate_nla(strips, frame, base_pose=None):
    """Blend strips bottom-to-top over a base pose dict."""
    pose = dict(base_pose or {})
    for strip in strips:
        w = strip.influence_at(frame)
        if w <= 0:
            continue
        values = strip.action.evaluate(strip.action_frame(frame))
        for key, v in values.items():
            if strip.blend_type == "add":
                pose[key] = pose.get(key, 0.0) + v * w
            elif strip.blend_type == "replace":
                pose[key] = pose.get(key, v) * (1 - w) + v * w
            else:
                raise ValueError(f"unknown blend type {strip.blend_type!r}")
    return pose


def apply_pose_to_object(obj: SceneObject, pose):
    """Write location/rotation_euler/scale channels of a pose onto an
    object (returns the object)."""
    for (path, index), v in pose.items():
        if path in ("location", "rotation_euler", "scale") and 0 <= index < 3:
            cur = list(getattr(obj, path))
            cur[index] = v
            setattr(obj, path, tuple(cur))
    return obj


# --------------------------------------------------------------------------
# Render tiling
# --------------------------------------------------------------------------
@dataclass
class Tile:
    x: int
    y: int
    width: int
    height: int

    @property
    def area(self):
        return self.width * self.height


def render_tiles(width, height, tile_size=256, order="center"):
    """Split a frame into tiles covering it exactly once.  Order:
    'center' (middle out, Cycles-like), 'top_to_bottom', 'left_to_right'."""
    if width <= 0 or height <= 0 or tile_size <= 0:
        raise ValueError("width/height/tile_size must be positive")
    tiles = []
    for y in range(0, height, tile_size):
        for x in range(0, width, tile_size):
            tiles.append(Tile(x, y, min(tile_size, width - x),
                              min(tile_size, height - y)))
    if order == "center":
        cx, cy = width / 2, height / 2
        tiles.sort(key=lambda t: ((t.x + t.width / 2 - cx) ** 2
                                  + (t.y + t.height / 2 - cy) ** 2, t.y, t.x))
    elif order == "top_to_bottom":
        tiles.sort(key=lambda t: (t.y, t.x))
    elif order == "left_to_right":
        tiles.sort(key=lambda t: (t.x, t.y))
    else:
        raise ValueError(f"unknown tile order {order!r}")
    return tiles


def distribute_tiles(tiles, workers):
    """Greedy longest-processing-time assignment by tile area.
    Returns list of per-worker tile lists (order preserved within)."""
    if workers < 1:
        raise ValueError("workers must be >= 1")
    loads = [0] * workers
    buckets = [[] for _ in range(workers)]
    for tile in sorted(tiles, key=lambda t: -t.area):
        i = min(range(workers), key=lambda j: loads[j])
        buckets[i].append(tile)
        loads[i] += tile.area
    return buckets
