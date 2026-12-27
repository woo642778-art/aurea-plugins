"""Node editor core: typed graph model, cycle detection, topological
evaluation with incremental (dirty) re-evaluation.  Original code.

Values flowing on wires are floats, vec2/3/4 tuples, RGBA colour tuples
or booleans.  Port types: "float", "vec2", "vec3", "vec4", "color",
"bool", "any".  A float may feed a vec/color port (broadcast); nothing
else coerces implicitly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

PORT_TYPES = {"float", "vec2", "vec3", "vec4", "color", "bool", "any"}
_VEC_LEN = {"vec2": 2, "vec3": 3, "vec4": 4, "color": 4}


class GraphError(Exception):
    pass


class CycleError(GraphError):
    def __init__(self, path: list[str]):
        self.path = path
        super().__init__("cycle: " + " -> ".join(path))


def types_compatible(src: str, dst: str) -> bool:
    if src == dst or "any" in (src, dst):
        return True
    if src == "float" and dst in _VEC_LEN:
        return True
    return {src, dst} == {"vec4", "color"}


def coerce(value: Any, dst: str) -> Any:
    if dst == "float":
        return float(value[0]) if isinstance(value, (tuple, list)) \
            else float(value)
    if dst in _VEC_LEN:
        n = _VEC_LEN[dst]
        if isinstance(value, (int, float)):
            return tuple(float(value) for _ in range(n))
        vals = [float(v) for v in value]
        if len(vals) < n:
            vals += [vals[-1] if vals else 0.0] * (n - len(vals))
        return tuple(vals[:n])
    if dst == "bool":
        return bool(value)
    return value


@dataclass
class NodeType:
    name: str
    inputs: dict[str, str]                 # port -> type
    outputs: dict[str, str]
    defaults: dict[str, Any] = field(default_factory=dict)
    fn: Callable[[dict, dict], dict] | None = None  # (inputs, params)->outs
    category: str = "math"


@dataclass
class Node:
    id: str
    type: str
    params: dict[str, Any] = field(default_factory=dict)
    position: tuple[float, float] = (0.0, 0.0)
    label: str = ""
    muted: bool = False


@dataclass(frozen=True)
class Wire:
    src_node: str
    src_port: str
    dst_node: str
    dst_port: str


def _unary(f):
    def fn(inp, _p):
        v = inp["a"]
        if isinstance(v, tuple):
            return {"out": tuple(f(x) for x in v)}
        return {"out": f(v)}
    return fn


def _binary(f):
    def fn(inp, _p):
        a, b = inp["a"], inp["b"]
        if isinstance(a, tuple) or isinstance(b, tuple):
            n = max(len(a) if isinstance(a, tuple) else 1,
                    len(b) if isinstance(b, tuple) else 1)
            av = a if isinstance(a, tuple) else (a,) * n
            bv = b if isinstance(b, tuple) else (b,) * n
            return {"out": tuple(f(x, y) for x, y in zip(av, bv))}
        return {"out": f(a, b)}
    return fn


def builtin_types() -> dict[str, NodeType]:
    t: dict[str, NodeType] = {}

    def add(nt: NodeType):
        t[nt.name] = nt

    add(NodeType("constant", {}, {"out": "float"}, {"value": 0.0},
                 lambda i, p: {"out": float(p["value"])}, "input"))
    add(NodeType("time", {}, {"out": "float"}, {},
                 lambda i, p: {"out": float(p.get("_time", 0.0))}, "input"))
    add(NodeType("vec2", {"x": "float", "y": "float"}, {"out": "vec2"},
                 {"x": 0.0, "y": 0.0},
                 lambda i, p: {"out": (i["x"], i["y"])}, "input"))
    add(NodeType("color", {}, {"out": "color"},
                 {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0},
                 lambda i, p: {"out": (p["r"], p["g"], p["b"], p["a"])},
                 "input"))
    for name, f in [("add", lambda a, b: a + b),
                    ("subtract", lambda a, b: a - b),
                    ("multiply", lambda a, b: a * b),
                    ("divide", lambda a, b: a / b if b != 0 else 0.0),
                    ("min", min), ("max", max),
                    ("power", lambda a, b: math.copysign(
                        abs(a) ** b, a) if a < 0 and b != int(b) else a ** b)]:
        add(NodeType(name, {"a": "any", "b": "any"}, {"out": "any"},
                     {"a": 0.0, "b": 0.0 if name != "multiply" else 1.0},
                     _binary(f)))
    for name, f in [("negate", lambda a: -a), ("abs", abs),
                    ("sin", math.sin), ("cos", math.cos),
                    ("sqrt", lambda a: math.sqrt(max(a, 0.0))),
                    ("floor", lambda a: float(math.floor(a))),
                    ("fract", lambda a: a - math.floor(a))]:
        add(NodeType(name, {"a": "any"}, {"out": "any"}, {"a": 0.0},
                     _unary(f)))
    add(NodeType("clamp", {"a": "any"}, {"out": "any"},
                 {"a": 0.0, "min": 0.0, "max": 1.0},
                 lambda i, p: _unary(
                     lambda x: min(p["max"], max(p["min"], x)))(i, p)))
    add(NodeType("mix", {"a": "any", "b": "any", "t": "float"},
                 {"out": "any"}, {"a": 0.0, "b": 1.0, "t": 0.5},
                 lambda i, p: _binary(
                     lambda a, b: a + (b - a) * i["t"])(
                     {"a": i["a"], "b": i["b"]}, p)))
    add(NodeType("smoothstep", {"a": "float"}, {"out": "float"},
                 {"a": 0.0, "edge0": 0.0, "edge1": 1.0},
                 lambda i, p: {"out": _smoothstep(
                     p["edge0"], p["edge1"], i["a"])}))
    add(NodeType("length", {"a": "vec3"}, {"out": "float"}, {},
                 lambda i, p: {"out": math.sqrt(
                     sum(x * x for x in i["a"]))}, "vector"))
    add(NodeType("normalize", {"a": "vec3"}, {"out": "vec3"}, {},
                 lambda i, p: {"out": _normalize(i["a"])}, "vector"))
    add(NodeType("split_vec3", {"a": "vec3"},
                 {"x": "float", "y": "float", "z": "float"}, {},
                 lambda i, p: {"x": i["a"][0], "y": i["a"][1],
                               "z": i["a"][2]}, "vector"))
    add(NodeType("output", {"value": "any"}, {"value": "any"}, {},
                 lambda i, p: {"value": i["value"]}, "output"))
    return t


def _smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    u = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return u * u * (3 - 2 * u)


def _normalize(v):
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v) if n > 0 else tuple(0.0 for _ in v)


class NodeGraph:
    def __init__(self, types: dict[str, NodeType] | None = None):
        self.types = types if types is not None else builtin_types()
        self.nodes: dict[str, Node] = {}
        self.wires: list[Wire] = []
        self._counter = 0
        self._cache: dict[str, dict] = {}
        self._dirty: set[str] = set()

    # -- construction -------------------------------------------------
    def register_type(self, nt: NodeType) -> None:
        self.types[nt.name] = nt

    def add_node(self, type_name: str, node_id: str | None = None,
                 params: dict | None = None,
                 position: tuple[float, float] = (0.0, 0.0)) -> Node:
        if type_name not in self.types:
            raise GraphError(f"unknown node type {type_name!r}")
        if node_id is None:
            self._counter += 1
            node_id = f"{type_name}_{self._counter}"
            while node_id in self.nodes:
                self._counter += 1
                node_id = f"{type_name}_{self._counter}"
        if node_id in self.nodes:
            raise GraphError(f"duplicate node id {node_id!r}")
        merged = dict(self.types[type_name].defaults)
        merged.update(params or {})
        node = Node(node_id, type_name, merged, position)
        self.nodes[node_id] = node
        self._dirty.add(node_id)
        return node

    def remove_node(self, node_id: str) -> None:
        self._require(node_id)
        downstream = self.downstream(node_id)
        self.wires = [w for w in self.wires
                      if node_id not in (w.src_node, w.dst_node)]
        del self.nodes[node_id]
        self._cache.pop(node_id, None)
        self._dirty.discard(node_id)
        self._dirty |= downstream & set(self.nodes)

    def connect(self, src: str, src_port: str, dst: str,
                dst_port: str) -> Wire:
        s, d = self._require(src), self._require(dst)
        st, dt = self.types[s.type], self.types[d.type]
        if src_port not in st.outputs:
            raise GraphError(f"{src} has no output {src_port!r}")
        if dst_port not in dt.inputs:
            raise GraphError(f"{dst} has no input {dst_port!r}")
        if not types_compatible(st.outputs[src_port], dt.inputs[dst_port]):
            raise GraphError(
                f"type mismatch {st.outputs[src_port]} -> "
                f"{dt.inputs[dst_port]}")
        # One wire per input: replacing is the editor convention.
        replaced = [w for w in self.wires
                    if w.dst_node == dst and w.dst_port == dst_port]
        self.wires = [w for w in self.wires if w not in replaced]
        wire = Wire(src, src_port, dst, dst_port)
        self.wires.append(wire)
        cycle = self.find_cycle()
        if cycle:
            self.wires.remove(wire)
            self.wires.extend(replaced)
            raise CycleError(cycle)
        self._mark_dirty(dst)
        return wire

    def disconnect(self, dst: str, dst_port: str) -> bool:
        before = len(self.wires)
        self.wires = [w for w in self.wires
                      if not (w.dst_node == dst and w.dst_port == dst_port)]
        if len(self.wires) != before:
            self._mark_dirty(dst)
            return True
        return False

    def set_param(self, node_id: str, key: str, value: Any) -> None:
        node = self._require(node_id)
        if node.params.get(key) != value:
            node.params[key] = value
            self._mark_dirty(node_id)

    def set_muted(self, node_id: str, muted: bool) -> None:
        self._require(node_id).muted = muted
        self._mark_dirty(node_id)

    # -- structure queries --------------------------------------------
    def _require(self, node_id: str) -> Node:
        if node_id not in self.nodes:
            raise GraphError(f"no node {node_id!r}")
        return self.nodes[node_id]

    def _edges(self) -> dict[str, list[str]]:
        edges: dict[str, list[str]] = {n: [] for n in self.nodes}
        for w in self.wires:
            edges[w.src_node].append(w.dst_node)
        return edges

    def downstream(self, node_id: str) -> set[str]:
        edges, seen, stack = self._edges(), set(), [node_id]
        while stack:
            cur = stack.pop()
            for nxt in edges.get(cur, []):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return seen

    def find_cycle(self) -> list[str] | None:
        edges = self._edges()
        state: dict[str, int] = {}   # 0 unvisited handled by absence
        stack: list[str] = []

        def visit(n: str) -> list[str] | None:
            state[n] = 1
            stack.append(n)
            for m in edges.get(n, []):
                if state.get(m) == 1:
                    return stack[stack.index(m):] + [m]
                if state.get(m) is None:
                    found = visit(m)
                    if found:
                        return found
            stack.pop()
            state[n] = 2
            return None

        for n in self.nodes:
            if state.get(n) is None:
                found = visit(n)
                if found:
                    return found
        return None

    def topological_order(self) -> list[str]:
        cycle = self.find_cycle()
        if cycle:
            raise CycleError(cycle)
        indeg = {n: 0 for n in self.nodes}
        edges = self._edges()
        for w in self.wires:
            indeg[w.dst_node] += 1
        # Kahn, stable in insertion order for deterministic output.
        ready = [n for n in self.nodes if indeg[n] == 0]
        order: list[str] = []
        while ready:
            cur = ready.pop(0)
            order.append(cur)
            for nxt in edges[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    ready.append(nxt)
        return order

    # -- evaluation ----------------------------------------------------
    def _mark_dirty(self, node_id: str) -> None:
        self._dirty.add(node_id)
        self._dirty |= self.downstream(node_id)

    @property
    def dirty_nodes(self) -> set[str]:
        return set(self._dirty)

    def evaluate(self, time: float = 0.0,
                 force: bool = False) -> dict[str, dict]:
        """Evaluate all nodes; only dirty nodes recompute unless the
        graph contains a time node and time changed (then its whole
        downstream is dirty).  Returns {node_id: {port: value}}."""
        if force:
            self._dirty = set(self.nodes)
        for node in self.nodes.values():
            if node.type == "time" and \
                    node.params.get("_time") != time:
                node.params["_time"] = time
                self._mark_dirty(node.id)
        incoming: dict[tuple[str, str], Wire] = {
            (w.dst_node, w.dst_port): w for w in self.wires}
        results: dict[str, dict] = {}
        for node_id in self.topological_order():
            node = self.nodes[node_id]
            if node_id not in self._dirty and node_id in self._cache:
                results[node_id] = self._cache[node_id]
                continue
            nt = self.types[node.type]
            inputs: dict[str, Any] = {}
            for port, ptype in nt.inputs.items():
                wire = incoming.get((node_id, port))
                if wire is not None:
                    raw = results[wire.src_node][wire.src_port]
                elif port in node.params:
                    raw = node.params[port]
                else:
                    raw = 0.0
                inputs[port] = coerce(raw, ptype) if ptype != "any" else raw
            if node.muted:
                # Pass first input through to every output (bypass).
                passthrough = next(iter(inputs.values()), 0.0)
                out = {p: coerce(passthrough, t) if t != "any"
                       else passthrough for p, t in nt.outputs.items()}
            elif nt.fn is None:
                raise GraphError(f"node type {node.type!r} has no function")
            else:
                out = nt.fn(inputs, node.params)
            for port, ptype in nt.outputs.items():
                if port not in out:
                    raise GraphError(f"{node_id} missing output {port!r}")
                if ptype != "any":
                    out[port] = coerce(out[port], ptype)
            self._cache[node_id] = out
            results[node_id] = out
        self._dirty.clear()
        return results

    def output_value(self, node_id: str, time: float = 0.0) -> Any:
        outs = self.evaluate(time)[node_id]
        return next(iter(outs.values()))

    # -- serialization -------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "version": 1,
            "nodes": [{"id": n.id, "type": n.type,
                       "params": {k: v for k, v in n.params.items()
                                  if not k.startswith("_")},
                       "position": list(n.position), "label": n.label,
                       "muted": n.muted}
                      for n in self.nodes.values()],
            "wires": [vars(w) for w in self.wires],
        }

    @classmethod
    def from_dict(cls, data: dict,
                  types: dict[str, NodeType] | None = None) -> "NodeGraph":
        if data.get("version") != 1:
            raise GraphError(f"unsupported graph version "
                             f"{data.get('version')!r}")
        graph = cls(types)
        for nd in data.get("nodes", []):
            node = graph.add_node(nd["type"], nd["id"], nd.get("params"),
                                  tuple(nd.get("position", (0, 0))))
            node.label = nd.get("label", "")
            node.muted = bool(nd.get("muted", False))
        for wd in data.get("wires", []):
            graph.connect(wd["src_node"], wd["src_port"],
                          wd["dst_node"], wd["dst_port"])
        return graph
