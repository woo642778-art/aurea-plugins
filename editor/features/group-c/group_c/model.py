"""Shared composition model for Group C importers (original implementation).

A small, host-neutral layer/keyframe model that Lottie and AE-JSON
importers convert into, and that a host adapter can map onto
AbsentMotion's Scene/Layer model.  Times are seconds, positions are
pixels in composition space, opacity is 0..1, rotation is degrees,
scale is a unitless factor (1.0 == 100%).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Easing:
    """Cubic-bezier easing with control points in unit space."""
    x1: float = 0.0
    y1: float = 0.0
    x2: float = 1.0
    y2: float = 1.0
    hold: bool = False

    def sample(self, u: float) -> float:
        if self.hold:
            return 0.0 if u < 1.0 else 1.0
        u = min(1.0, max(0.0, u))
        if (self.x1, self.y1, self.x2, self.y2) == (0.0, 0.0, 1.0, 1.0):
            return u
        # Solve x(t)=u by Newton iteration with bisection fallback.
        lo, hi, t = 0.0, 1.0, u
        for _ in range(32):
            mt = 1.0 - t
            x = 3 * mt * mt * t * self.x1 + 3 * mt * t * t * self.x2 + t ** 3
            if abs(x - u) < 1e-7:
                break
            if x < u:
                lo = t
            else:
                hi = t
            dx = 3 * mt * mt * self.x1 + 6 * mt * t * (self.x2 - self.x1) \
                + 3 * t * t * (1.0 - self.x2)
            t = t - (x - u) / dx if dx > 1e-7 else (lo + hi) / 2
            if not lo <= t <= hi:
                t = (lo + hi) / 2
        mt = 1.0 - t
        return 3 * mt * mt * t * self.y1 + 3 * mt * t * t * self.y2 + t ** 3


LINEAR = Easing()
EASY_EASE = Easing(0.42, 0.0, 0.58, 1.0)


@dataclass
class Keyframe:
    time: float                      # seconds
    value: Any                       # float | tuple[float, ...]
    easing_out: Easing = field(default_factory=lambda: Easing())
    spatial_out: tuple | None = None  # bezier tangent offset (position)
    spatial_in: tuple | None = None


@dataclass
class Property:
    """A possibly-animated property: static value or keyframe list."""
    static: Any = None
    keyframes: list[Keyframe] = field(default_factory=list)

    @property
    def animated(self) -> bool:
        return bool(self.keyframes)

    def value_at(self, time: float) -> Any:
        if not self.keyframes:
            return self.static
        kfs = self.keyframes
        if time <= kfs[0].time:
            return kfs[0].value
        if time >= kfs[-1].time:
            return kfs[-1].value
        for a, b in zip(kfs, kfs[1:]):
            if a.time <= time <= b.time:
                span = b.time - a.time
                u = 0.0 if span <= 0 else (time - a.time) / span
                e = a.easing_out.sample(u)
                return _interp(a, b, u, e)
        return kfs[-1].value  # pragma: no cover


def _interp(a: Keyframe, b: Keyframe, u: float, e: float) -> Any:
    va, vb = a.value, b.value
    if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
        return va + (vb - va) * e
    if isinstance(va, (tuple, list)) and isinstance(vb, (tuple, list)):
        if a.spatial_out is not None and b.spatial_in is not None \
                and len(va) >= 2:
            # Cubic bezier through spatial tangents, eased parameter.
            p0 = va[:2]
            p1 = (va[0] + a.spatial_out[0], va[1] + a.spatial_out[1])
            p3 = vb[:2]
            p2 = (vb[0] + b.spatial_in[0], vb[1] + b.spatial_in[1])
            mt = 1.0 - e
            xy = tuple(
                mt ** 3 * p0[i] + 3 * mt * mt * e * p1[i]
                + 3 * mt * e * e * p2[i] + e ** 3 * p3[i] for i in range(2))
            rest = tuple(va[i] + (vb[i] - va[i]) * e
                         for i in range(2, min(len(va), len(vb))))
            return xy + rest
        return tuple(x + (y - x) * e for x, y in zip(va, vb))
    return va if u < 1.0 else vb


@dataclass
class Shape:
    kind: str                        # rect|ellipse|path|group|fill|stroke|trim
    name: str = ""
    data: dict = field(default_factory=dict)
    children: list["Shape"] = field(default_factory=list)


@dataclass
class Layer:
    id: str
    name: str
    kind: str = "null"               # solid|image|shape|text|null|precomp|audio
    parent_id: str | None = None
    in_time: float = 0.0
    out_time: float = 0.0
    start_time: float = 0.0
    opacity: Property = field(default_factory=lambda: Property(1.0))
    rotation: Property = field(default_factory=lambda: Property(0.0))
    position: Property = field(default_factory=lambda: Property((0.0, 0.0)))
    scale: Property = field(default_factory=lambda: Property((1.0, 1.0)))
    anchor: Property = field(default_factory=lambda: Property((0.0, 0.0)))
    shapes: list[Shape] = field(default_factory=list)
    text: str | None = None
    solid_color: tuple | None = None  # RGBA 0..1
    asset_id: str | None = None
    blend_mode: str = "normal"
    matte: str | None = None          # alpha|alpha_inverted|luma|luma_inverted
    effects: list[dict] = field(default_factory=list)
    hidden: bool = False
    extra: dict = field(default_factory=dict)


@dataclass
class Asset:
    id: str
    kind: str = "image"              # image|precomp|audio|font
    path: str = ""
    width: int = 0
    height: int = 0
    embedded: bool = False           # data: URI payload kept in `path`
    layers: list[Layer] = field(default_factory=list)  # precomp contents


@dataclass
class Marker:
    time: float
    duration: float = 0.0
    comment: str = ""


@dataclass
class Composition:
    name: str = "Composition"
    width: int = 1920
    height: int = 1080
    fps: float = 30.0
    duration: float = 0.0            # seconds
    layers: list[Layer] = field(default_factory=list)
    assets: list[Asset] = field(default_factory=list)
    markers: list[Marker] = field(default_factory=list)
    background: tuple | None = None
    source_format: str = ""
    warnings: list[str] = field(default_factory=list)

    def layer_by_id(self, layer_id: str) -> Layer | None:
        return next((l for l in self.layers if l.id == layer_id), None)

    def validate(self) -> list[str]:
        """Structural problems that would break host import."""
        problems: list[str] = []
        ids = [l.id for l in self.layers]
        if len(ids) != len(set(ids)):
            problems.append("duplicate layer ids")
        idset = set(ids)
        for layer in self.layers:
            if layer.parent_id is not None and layer.parent_id not in idset:
                problems.append(f"layer {layer.id}: missing parent "
                                f"{layer.parent_id}")
            if layer.out_time < layer.in_time:
                problems.append(f"layer {layer.id}: out before in")
            for prop_name in ("opacity", "rotation", "position",
                              "scale", "anchor"):
                prop: Property = getattr(layer, prop_name)
                times = [k.time for k in prop.keyframes]
                if times != sorted(times):
                    problems.append(f"layer {layer.id}: {prop_name} "
                                    "keyframes unsorted")
                if any(not math.isfinite(t) for t in times):
                    problems.append(f"layer {layer.id}: {prop_name} "
                                    "non-finite keyframe time")
        # Parent cycle check.
        for layer in self.layers:
            seen, cur = set(), layer
            while cur is not None and cur.parent_id is not None:
                if cur.parent_id in seen:
                    problems.append(f"parent cycle at layer {layer.id}")
                    break
                seen.add(cur.parent_id)
                cur = self.layer_by_id(cur.parent_id)
        if self.fps <= 0:
            problems.append("non-positive fps")
        return problems

    def to_dict(self) -> dict:
        return asdict(self)
