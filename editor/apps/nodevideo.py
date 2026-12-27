"""NodeVideo feature core (original implementation, no app source).

The node-graph *engine* already exists in ``features/group-c``
(typed ports, cycle detection, dirty-propagation evaluation) — this
module extends it with what a node-based video editor actually puts
in the graph, instead of duplicating the engine:

* **Effect nodes over frames**: sources (solid/gradient/checker),
  colour ops (brightness/contrast, saturation, invert, threshold),
  box blur, blend modes, luma mask, translate/scale, and an
  audio-reactive value node.  Frames are small RGBA float grids in
  the reference implementation; the host binds the same node types to
  GPU textures.
* **Keyframe curve editor data**: a curve track with in/out tangents
  (value + time handles), cubic-Hermite evaluation, auto-tangent
  (Catmull-Rom) recomputation, insert/delete/move with tangent
  preservation, baking to samples and RDP simplification of a baked
  curve back to keys.
* **Audio-reactive parameter mapping**: a stateful live mapper
  (band energy -> gate -> attack/release smoothing -> shaping curve
  -> min/max range, plus a beat-pulse decay channel).  Group A
  already covers offline analysis + keyframe baking; this is the
  per-frame live path a node graph consumes, exposed as a node type
  whose value the host pushes each frame.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ._reuse import GraphError, NodeGraph, NodeType, builtin_types

Pixel = tuple[float, float, float, float]
Frame = list[list[Pixel]]


def _c01(v: float) -> float:
    return min(1.0, max(0.0, v))


def frame_size(frame: Frame) -> tuple[int, int]:
    return (len(frame[0]) if frame else 0, len(frame))


def _map_frame(frame: Frame, fn) -> Frame:
    return [[fn(px) for px in row] for row in frame]


# ------------------------------------------------------------- effect nodes

def _solid(_inp, p):
    w, h = int(p["width"]), int(p["height"])
    px = (_c01(p["r"]), _c01(p["g"]), _c01(p["b"]), _c01(p["a"]))
    return {"out": [[px for _ in range(w)] for _ in range(h)]}


def _gradient(_inp, p):
    w, h = int(p["width"]), int(p["height"])
    c0 = (p["r0"], p["g0"], p["b0"], 1.0)
    c1 = (p["r1"], p["g1"], p["b1"], 1.0)
    vertical = bool(p.get("vertical", False))
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            u = (y / max(1, h - 1)) if vertical else (x / max(1, w - 1))
            row.append(tuple(_c01(c0[i] + (c1[i] - c0[i]) * u)
                             for i in range(4)))
        out.append(row)
    return {"out": out}


def _checker(_inp, p):
    w, h, cell = int(p["width"]), int(p["height"]), max(1, int(p["cell"]))
    a = (p["r0"], p["g0"], p["b0"], 1.0)
    b = (p["r1"], p["g1"], p["b1"], 1.0)
    return {"out": [[a if (x // cell + y // cell) % 2 == 0 else b
                     for x in range(w)] for y in range(h)]}


def _brightness_contrast(inp, p):
    bright, contrast = p["brightness"], p["contrast"]
    return {"out": _map_frame(inp["image"], lambda px: tuple(
        _c01((c - 0.5) * contrast + 0.5 + bright) if i < 3 else c
        for i, c in enumerate(px)))}


def _saturation(inp, p):
    s = p["amount"]

    def fn(px):
        luma = 0.2126 * px[0] + 0.7152 * px[1] + 0.0722 * px[2]
        return tuple(_c01(luma + (c - luma) * s) if i < 3 else c
                     for i, c in enumerate(px))
    return {"out": _map_frame(inp["image"], fn)}


def _invert(inp, _p):
    return {"out": _map_frame(inp["image"], lambda px: (
        1 - px[0], 1 - px[1], 1 - px[2], px[3]))}


def _threshold(inp, p):
    level = p["level"]

    def fn(px):
        luma = 0.2126 * px[0] + 0.7152 * px[1] + 0.0722 * px[2]
        v = 1.0 if luma >= level else 0.0
        return (v, v, v, px[3])
    return {"out": _map_frame(inp["image"], fn)}


def _blur(inp, p):
    frame, radius = inp["image"], max(0, int(round(p["radius"])))
    if radius == 0:
        return {"out": [row[:] for row in frame]}
    w, h = frame_size(frame)
    # separable box blur, edge-clamped
    tmp = []
    for y in range(h):
        row = []
        for x in range(w):
            acc = [0.0] * 4
            for d in range(-radius, radius + 1):
                px = frame[y][min(w - 1, max(0, x + d))]
                for c in range(4):
                    acc[c] += px[c]
            row.append(tuple(v / (2 * radius + 1) for v in acc))
        tmp.append(row)
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            acc = [0.0] * 4
            for d in range(-radius, radius + 1):
                px = tmp[min(h - 1, max(0, y + d))][x]
                for c in range(4):
                    acc[c] += px[c]
            row.append(tuple(v / (2 * radius + 1) for v in acc))
        out.append(row)
    return {"out": out}


_BLENDS = {
    "normal": lambda a, b: b,
    "add": lambda a, b: a + b,
    "multiply": lambda a, b: a * b,
    "screen": lambda a, b: 1 - (1 - a) * (1 - b),
    "difference": lambda a, b: abs(a - b),
    "overlay": lambda a, b: 2 * a * b if a < 0.5
    else 1 - 2 * (1 - a) * (1 - b),
}


def _blend(inp, p):
    base, top = inp["base"], inp["top"]
    mode = _BLENDS.get(p.get("mode", "normal"))
    if mode is None:
        raise GraphError(f"unknown blend mode {p.get('mode')!r}")
    opacity = _c01(p.get("opacity", 1.0))
    w, h = frame_size(base)
    tw, th = frame_size(top)
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            a = base[y][x]
            b = top[min(th - 1, y)][min(tw - 1, x)]
            k = opacity * b[3]
            row.append(tuple(
                _c01(a[c] + (mode(a[c], b[c]) - a[c]) * k)
                if c < 3 else _c01(a[3] + (1 - a[3]) * k)
                for c in range(4)))
        out.append(row)
    return {"out": out}


def _luma_mask(inp, p):
    frame, mask = inp["image"], inp["mask"]
    invert = bool(p.get("invert", False))
    mw, mh = frame_size(mask)
    out = []
    for y, row in enumerate(frame):
        new = []
        for x, px in enumerate(row):
            m = mask[min(mh - 1, y)][min(mw - 1, x)]
            luma = 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]
            if invert:
                luma = 1 - luma
            new.append((px[0], px[1], px[2], px[3] * luma))
        out.append(new)
    return {"out": out}


def _transform(inp, p):
    frame = inp["image"]
    w, h = frame_size(frame)
    dx, dy = int(round(p["dx"])), int(round(p["dy"]))
    scale = p["scale"] if p["scale"] != 0 else 1.0
    cx, cy = (w - 1) / 2, (h - 1) / 2
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            sx = int(round(cx + (x - dx - cx) / scale))
            sy = int(round(cy + (y - dy - cy) / scale))
            if 0 <= sx < w and 0 <= sy < h:
                row.append(frame[sy][sx])
            else:
                row.append((0.0, 0.0, 0.0, 0.0))
        out.append(row)
    return {"out": out}


def _gain(inp, p):
    """Multiply an image by a wired float (audio-reactive hook)."""
    amount = float(inp["amount"])
    return {"out": _map_frame(inp["image"], lambda px: tuple(
        _c01(c * amount) if i < 3 else c for i, c in enumerate(px)))}


def effect_types() -> dict[str, NodeType]:
    """Group C builtins + NodeVideo effect node types (``any`` ports
    carry frames; float ports carry scalars, so value nodes from the
    base graph wire straight into effect parameters)."""
    types = builtin_types()

    def add(nt: NodeType):
        types[nt.name] = nt

    size = {"width": 64, "height": 64}
    add(NodeType("solid", {}, {"out": "any"},
                 {**size, "r": 0.0, "g": 0.0, "b": 0.0, "a": 1.0},
                 _solid, "source"))
    add(NodeType("gradient", {}, {"out": "any"},
                 {**size, "r0": 0.0, "g0": 0.0, "b0": 0.0,
                  "r1": 1.0, "g1": 1.0, "b1": 1.0, "vertical": False},
                 _gradient, "source"))
    add(NodeType("checker", {}, {"out": "any"},
                 {**size, "cell": 8, "r0": 0.0, "g0": 0.0, "b0": 0.0,
                  "r1": 1.0, "g1": 1.0, "b1": 1.0},
                 _checker, "source"))
    add(NodeType("brightness_contrast", {"image": "any"}, {"out": "any"},
                 {"brightness": 0.0, "contrast": 1.0},
                 _brightness_contrast, "color"))
    add(NodeType("saturation", {"image": "any"}, {"out": "any"},
                 {"amount": 1.0}, _saturation, "color"))
    add(NodeType("invert", {"image": "any"}, {"out": "any"}, {},
                 _invert, "color"))
    add(NodeType("threshold", {"image": "any"}, {"out": "any"},
                 {"level": 0.5}, _threshold, "color"))
    add(NodeType("blur", {"image": "any"}, {"out": "any"},
                 {"radius": 2.0}, _blur, "filter"))
    add(NodeType("blend", {"base": "any", "top": "any"}, {"out": "any"},
                 {"mode": "normal", "opacity": 1.0}, _blend, "composite"))
    add(NodeType("luma_mask", {"image": "any", "mask": "any"},
                 {"out": "any"}, {"invert": False}, _luma_mask,
                 "composite"))
    add(NodeType("transform", {"image": "any"}, {"out": "any"},
                 {"dx": 0.0, "dy": 0.0, "scale": 1.0}, _transform,
                 "transform"))
    add(NodeType("gain", {"image": "any", "amount": "float"},
                 {"out": "any"}, {"amount": 1.0}, _gain, "color"))
    add(NodeType("audio_value", {}, {"out": "float"}, {"value": 0.0},
                 lambda i, p: {"out": float(p["value"])}, "input"))
    add(NodeType("frame_output", {"image": "any"}, {"out": "any"}, {},
                 lambda i, p: {"out": i["image"]}, "output"))
    return types


class EffectGraph(NodeGraph):
    """NodeGraph pre-registered with the effect node types."""

    def __init__(self):
        super().__init__(effect_types())

    @classmethod
    def from_dict(cls, data: dict, types=None) -> "EffectGraph":
        graph = cls()
        for nd in data.get("nodes", []):
            node = graph.add_node(nd["type"], nd["id"], nd.get("params"),
                                  tuple(nd.get("position", (0, 0))))
            node.label = nd.get("label", "")
            node.muted = bool(nd.get("muted", False))
        for wd in data.get("wires", []):
            graph.connect(wd["src_node"], wd["src_port"],
                          wd["dst_node"], wd["dst_port"])
        return graph

    def render(self, output_node: str, time: float = 0.0) -> Frame:
        """Evaluate and return the frame at ``output_node``."""
        results = self.evaluate(time)
        if output_node not in results:
            raise GraphError(f"no node {output_node!r}")
        frame = next(iter(results[output_node].values()))
        if not (isinstance(frame, list) and frame
                and isinstance(frame[0], list)):
            raise GraphError(f"node {output_node!r} did not produce "
                             "a frame")
        return frame

    def set_audio_value(self, node_id: str, value: float) -> None:
        """Push a live audio-reactive value (marks downstream dirty)."""
        self.set_param(node_id, "value", float(value))


# ------------------------------------------------------- curve editor data

@dataclass
class CurveKey:
    time: float
    value: float
    # tangent handles as (dt, dv) offsets from the key; dt > 0 for out,
    # dt < 0 for in.  None = auto (Catmull-Rom) at evaluation time.
    tangent_in: tuple[float, float] | None = None
    tangent_out: tuple[float, float] | None = None
    mode: str = "auto"          # auto|linear|hold|broken|continuous


class CurveTrack:
    """Editable keyframe curve: cubic-Hermite segments from tangents.

    The slope at a key is dv/dt of its handle; auto keys derive the
    slope from neighbours (Catmull-Rom), so inserting/moving keys
    keeps the curve smooth without stored handles going stale.
    """

    def __init__(self, keys: list[CurveKey] | None = None):
        self.keys: list[CurveKey] = sorted(keys or [],
                                           key=lambda k: k.time)

    # -- editing ------------------------------------------------------
    def insert(self, time: float, value: float | None = None,
               mode: str = "auto") -> CurveKey:
        """Insert a key; default value samples the current curve so the
        shape does not jump."""
        if value is None:
            value = self.value_at(time) if self.keys else 0.0
        existing = self.key_at(time)
        if existing is not None:
            existing.value = value
            return existing
        key = CurveKey(time, value, mode=mode)
        self.keys.append(key)
        self.keys.sort(key=lambda k: k.time)
        return key

    def key_at(self, time: float, eps: float = 1e-9) -> CurveKey | None:
        return next((k for k in self.keys
                     if abs(k.time - time) <= eps), None)

    def delete(self, time: float) -> bool:
        key = self.key_at(time)
        if key is None:
            return False
        self.keys.remove(key)
        return True

    def move(self, time: float, new_time: float,
             new_value: float | None = None) -> CurveKey:
        key = self.key_at(time)
        if key is None:
            raise KeyError(f"no key at {time}")
        clash = self.key_at(new_time)
        if clash is not None and clash is not key:
            raise ValueError(f"key already exists at {new_time}")
        key.time = new_time
        if new_value is not None:
            key.value = new_value
        self.keys.sort(key=lambda k: k.time)
        return key

    def set_tangent(self, time: float, side: str,
                    dt: float, dv: float) -> CurveKey:
        key = self.key_at(time)
        if key is None:
            raise KeyError(f"no key at {time}")
        if side == "out":
            if dt <= 0:
                raise ValueError("out tangent dt must be > 0")
            key.tangent_out = (dt, dv)
            if key.mode == "continuous" and key.tangent_in:
                key.tangent_in = (-key.tangent_in[0],
                                  -key.tangent_in[0] * dv / dt)
        elif side == "in":
            if dt >= 0:
                raise ValueError("in tangent dt must be < 0")
            key.tangent_in = (dt, dv)
            if key.mode == "continuous" and key.tangent_out:
                key.tangent_out = (key.tangent_out[0],
                                   -key.tangent_out[0] * dv / dt)
        else:
            raise ValueError("side must be 'in' or 'out'")
        if key.mode == "auto":
            key.mode = "broken"
        return key

    def set_mode(self, time: float, mode: str) -> CurveKey:
        if mode not in ("auto", "linear", "hold", "broken",
                        "continuous"):
            raise ValueError(f"unknown tangent mode {mode!r}")
        key = self.key_at(time)
        if key is None:
            raise KeyError(f"no key at {time}")
        key.mode = mode
        if mode == "auto":
            key.tangent_in = key.tangent_out = None
        return key

    # -- evaluation ---------------------------------------------------
    def _slope(self, idx: int, side: str) -> float:
        key = self.keys[idx]
        handle = key.tangent_out if side == "out" else key.tangent_in
        if handle is not None and key.mode in ("broken", "continuous"):
            return handle[1] / handle[0]
        if key.mode == "linear":
            other = self.keys[idx + 1] if side == "out" and \
                idx + 1 < len(self.keys) else \
                self.keys[idx - 1] if idx > 0 else None
            if other is None or other.time == key.time:
                return 0.0
            return (other.value - key.value) / (other.time - key.time)
        # auto: Catmull-Rom slope from neighbours
        prev_k = self.keys[idx - 1] if idx > 0 else key
        next_k = self.keys[idx + 1] if idx + 1 < len(self.keys) else key
        if next_k.time == prev_k.time:
            return 0.0
        return (next_k.value - prev_k.value) / (next_k.time - prev_k.time)

    def value_at(self, time: float) -> float:
        if not self.keys:
            return 0.0
        if time <= self.keys[0].time:
            return self.keys[0].value
        if time >= self.keys[-1].time:
            return self.keys[-1].value
        for i, (a, b) in enumerate(zip(self.keys, self.keys[1:])):
            if a.time <= time <= b.time:
                if a.mode == "hold":
                    return a.value
                span = b.time - a.time
                u = (time - a.time) / span
                m0 = self._slope(i, "out") * span
                m1 = self._slope(i + 1, "in") * span
                u2, u3 = u * u, u * u * u
                return ((2 * u3 - 3 * u2 + 1) * a.value
                        + (u3 - 2 * u2 + u) * m0
                        + (-2 * u3 + 3 * u2) * b.value
                        + (u3 - u2) * m1)
        return self.keys[-1].value  # pragma: no cover

    def bake(self, start: float, end: float,
             fps: float) -> list[tuple[float, float]]:
        if fps <= 0 or end < start:
            raise ValueError("need fps > 0 and end >= start")
        n = max(1, round((end - start) * fps))
        return [(start + i / fps, self.value_at(start + i / fps))
                for i in range(n + 1)]

    def bounds(self) -> tuple[float, float, float, float]:
        """(t_min, t_max, v_min, v_max) incl. sampled overshoot."""
        if not self.keys:
            return (0.0, 1.0, 0.0, 1.0)
        samples = self.bake(self.keys[0].time, self.keys[-1].time, 240)
        values = [v for _t, v in samples] or [self.keys[0].value]
        return (self.keys[0].time, self.keys[-1].time,
                min(values), max(values))

    def to_dict(self) -> dict:
        return {"keys": [{"time": k.time, "value": k.value,
                          "mode": k.mode,
                          "tangent_in": list(k.tangent_in)
                          if k.tangent_in else None,
                          "tangent_out": list(k.tangent_out)
                          if k.tangent_out else None}
                         for k in self.keys]}

    @classmethod
    def from_dict(cls, data: dict) -> "CurveTrack":
        return cls([CurveKey(
            time=k["time"], value=k["value"], mode=k.get("mode", "auto"),
            tangent_in=tuple(k["tangent_in"]) if k.get("tangent_in")
            else None,
            tangent_out=tuple(k["tangent_out"])
            if k.get("tangent_out") else None)
            for k in data.get("keys", [])])


def simplify_samples(samples: list[tuple[float, float]],
                     tolerance: float) -> CurveTrack:
    """RDP-simplify baked samples back into an editable curve."""
    if len(samples) < 3 or tolerance <= 0:
        return CurveTrack([CurveKey(t, v) for t, v in samples])

    def rdp(pts):
        if len(pts) < 3:
            return pts
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        dx, dy = x1 - x0, y1 - y0
        norm = math.hypot(dx, dy) or 1.0
        worst_i, worst_d = -1, 0.0
        for i in range(1, len(pts) - 1):
            d = abs(dy * pts[i][0] - dx * pts[i][1]
                    + x1 * y0 - y1 * x0) / norm
            if d > worst_d:
                worst_i, worst_d = i, d
        if worst_d <= tolerance:
            return [pts[0], pts[-1]]
        return rdp(pts[:worst_i + 1])[:-1] + rdp(pts[worst_i:])

    return CurveTrack([CurveKey(t, v) for t, v in rdp(samples)])


# -------------------------------------------------- audio-reactive mapping

@dataclass
class AudioMapping:
    """Live spectrum -> parameter mapping state machine.

    Per frame the host pushes band energies (0..1 each); the mapper
    selects a band range, applies a noise gate, attack/release
    smoothing (fast rise, slow fall by default), a shaping exponent,
    and maps into ``[out_min, out_max]``.  A separate beat-pulse
    channel decays exponentially and re-triggers on onsets, for
    scale-flash style reactions.
    """
    band_lo: int = 0
    band_hi: int = 4                # exclusive
    gate: float = 0.05
    attack: float = 0.7             # smoothing coeff when rising
    release: float = 0.15           # ... when falling
    exponent: float = 1.0
    out_min: float = 0.0
    out_max: float = 1.0
    invert: bool = False
    _level: float = field(default=0.0, repr=False)
    _pulse: float = field(default=0.0, repr=False)
    _prev_energy: float = field(default=0.0, repr=False)

    def band_energy(self, bands: list[float]) -> float:
        if not bands:
            return 0.0
        lo = max(0, min(self.band_lo, len(bands) - 1))
        hi = max(lo + 1, min(self.band_hi, len(bands)))
        return max(0.0, min(1.0, sum(bands[lo:hi]) / (hi - lo)))

    def update(self, bands: list[float], dt: float = 1 / 30,
               pulse_decay: float = 6.0,
               onset_threshold: float = 0.25) -> dict[str, float]:
        energy = self.band_energy(bands)
        gated = 0.0 if energy < self.gate else \
            (energy - self.gate) / max(1e-9, 1.0 - self.gate)
        coeff = self.attack if gated > self._level else self.release
        self._level += (gated - self._level) * min(1.0, max(0.0, coeff))
        shaped = self._level ** self.exponent
        if self.invert:
            shaped = 1.0 - shaped
        value = self.out_min + (self.out_max - self.out_min) * shaped
        # beat pulse: onset = sharp energy rise
        if energy - self._prev_energy > onset_threshold:
            self._pulse = 1.0
        else:
            self._pulse *= math.exp(-pulse_decay * max(0.0, dt))
        self._prev_energy = energy
        return {"value": value, "level": self._level,
                "energy": energy, "pulse": self._pulse}

    def reset(self) -> None:
        self._level = self._pulse = self._prev_energy = 0.0


MAPPING_PRESETS: dict[str, AudioMapping] = {
    "bass_pulse_scale": AudioMapping(0, 3, gate=0.08, attack=0.9,
                                     release=0.25, out_min=1.0,
                                     out_max=1.25),
    "vocal_glow": AudioMapping(4, 12, gate=0.04, attack=0.5,
                               release=0.1, exponent=1.4,
                               out_min=0.2, out_max=1.0),
    "hat_flicker": AudioMapping(20, 32, gate=0.1, attack=1.0,
                                release=0.5, out_min=0.0, out_max=1.0),
    "full_spectrum_hue": AudioMapping(0, 32, gate=0.02, attack=0.3,
                                      release=0.05, out_min=0.0,
                                      out_max=360.0),
}
