"""After Effects JSON importer (original implementation).

Supports the common AE-to-JSON export shapes (compositions[] with
layers[] carrying transform properties whose keyframes have
time/value plus easing described either as cubic-bezier control points,
AE temporal-ease influence/speed pairs, or an interpolation type), and
delegates Bodymovin/Lottie documents to the Lottie importer.  Field
name variants (frameRate/fps, inPoint/in_time, anchorPoint/anchor...)
are normalised; anything unrecognised is noted in warnings.
"""
from __future__ import annotations

import json
from typing import Any

from .lottie import is_lottie, parse_lottie
from .model import Composition, Easing, Keyframe, Layer, Property


class AeJsonError(ValueError):
    pass


def _first(d: dict, *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in d and d[key] is not None:
            return d[key]
    return default


def parse_ae_json(data: dict | str) -> list[Composition]:
    """Returns every composition in the document (usually one)."""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError as exc:
            raise AeJsonError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise AeJsonError("AE JSON document must be an object")
    if is_lottie(data):
        return [parse_lottie(data)]
    comps_raw = _first(data, "compositions", "comps")
    if comps_raw is None:
        if "layers" in data:
            comps_raw = [data]
        else:
            raise AeJsonError(
                "no compositions[] or layers[] in AE JSON document")
    return [_parse_comp(raw) for raw in comps_raw]


def _parse_comp(raw: dict) -> Composition:
    fps = float(_first(raw, "frameRate", "fps", "frame_rate", default=30))
    if fps <= 0:
        raise AeJsonError("frame rate must be positive")
    duration = _first(raw, "duration", "durationSeconds")
    if duration is None:
        frames = _first(raw, "durationFrames", "frames", "op")
        duration = float(frames) / fps if frames is not None else 0.0
    comp = Composition(
        name=_first(raw, "name", "nm", default="Composition"),
        width=int(_first(raw, "width", "w", default=1920)),
        height=int(_first(raw, "height", "h", default=1080)),
        fps=fps, duration=float(duration), source_format="ae-json")
    bg = _first(raw, "backgroundColor", "bgColor", "bg")
    if isinstance(bg, (list, tuple)) and len(bg) >= 3:
        comp.background = tuple(float(c) for c in bg[:3]) + (1.0,)
    layers_raw = raw.get("layers", [])
    # AE lists top layer first; keep that order (host stacks likewise).
    comp.layers = [_parse_layer(l, idx, fps, comp)
                   for idx, l in enumerate(layers_raw)]
    _resolve_parents(comp, layers_raw)
    for marker in raw.get("markers", []):
        from .model import Marker
        comp.markers.append(Marker(
            time=float(_first(marker, "time", "tm", default=0)),
            duration=float(marker.get("duration", 0)),
            comment=_first(marker, "comment", "cm", default="")))
    return comp


def _resolve_parents(comp: Composition, layers_raw: list[dict]) -> None:
    by_name = {l.name: l.id for l in comp.layers}
    by_index = {i + 1: l.id for i, l in enumerate(comp.layers)}
    for layer, raw in zip(comp.layers, layers_raw):
        parent = _first(raw, "parent", "parentLayer", "parentName")
        if parent is None:
            continue
        if isinstance(parent, int):
            layer.parent_id = by_index.get(parent)
        elif str(parent) in {l.id for l in comp.layers}:
            layer.parent_id = str(parent)
        elif str(parent) in by_name:
            layer.parent_id = by_name[str(parent)]
        else:
            comp.warnings.append(
                f"layer {layer.name!r}: parent {parent!r} not found")


_KIND_MAP = {"solid": "solid", "image": "image", "footage": "image",
             "shape": "shape", "text": "text", "null": "null",
             "precomp": "precomp", "composition": "precomp",
             "audio": "audio", "camera": "null", "light": "null",
             "adjustment": "null"}


def _parse_layer(raw: dict, idx: int, fps: float,
                 comp: Composition) -> Layer:
    raw_kind = str(_first(raw, "type", "kind", "layerType",
                          default="null")).lower()
    kind = _KIND_MAP.get(raw_kind, "null")
    if raw_kind not in _KIND_MAP:
        comp.warnings.append(
            f"unknown AE layer type {raw_kind!r} imported as null")
    if raw_kind in ("camera", "light", "adjustment"):
        comp.warnings.append(
            f"{raw_kind} layer {raw.get('name')!r} imported as null "
            "(host camera/light binding is separate)")
    layer = Layer(
        id=str(_first(raw, "id", "index", default=idx + 1)),
        name=_first(raw, "name", "nm", default=f"Layer {idx + 1}"),
        kind=kind,
        in_time=float(_first(raw, "inPoint", "in_time", "in", default=0)),
        out_time=float(_first(raw, "outPoint", "out_time", "out",
                              default=comp.duration)),
        start_time=float(_first(raw, "startTime", "start_time",
                                default=0)),
        hidden=not bool(_first(raw, "enabled", "visible", default=True))
        if "enabled" in raw or "visible" in raw else bool(raw.get("hd")),
        blend_mode=str(_first(raw, "blendMode", "blendingMode",
                              default="normal")).lower().replace(" ", "_"),
        text=_first(raw, "text", "sourceText"),
        asset_id=_first(raw, "source", "refId", "assetId"))
    if isinstance(layer.asset_id, dict):
        layer.asset_id = layer.asset_id.get("name")
    color = _first(raw, "solidColor", "color")
    if isinstance(color, (list, tuple)) and len(color) >= 3:
        vals = [float(c) for c in color]
        if max(vals) > 1.0:
            vals = [v / 255 for v in vals]
        layer.solid_color = tuple(vals[:3]) + (1.0,)
    transform = _first(raw, "transform", "ks", default={}) or {}
    layer.opacity = _property(
        _first(transform, "opacity", "o"), percent=True, default=1.0)
    layer.rotation = _property(
        _first(transform, "rotation", "r", "zRotation"), default=0.0)
    layer.position = _property(
        _first(transform, "position", "p"), default=(0.0, 0.0), vec=True)
    layer.scale = _property(
        _first(transform, "scale", "s"), percent=True,
        default=(1.0, 1.0), vec=True)
    layer.anchor = _property(
        _first(transform, "anchorPoint", "anchor", "a"),
        default=(0.0, 0.0), vec=True)
    for effect in raw.get("effects", []) or []:
        layer.effects.append({
            "name": _first(effect, "name", "nm", default=""),
            "match_name": _first(effect, "matchName", "mn", default=""),
            "enabled": bool(effect.get("enabled", True)),
            "properties": effect.get("properties", {})})
    if raw.get("masks"):
        layer.extra["masks"] = raw["masks"]
    if raw.get("expressions"):
        comp.warnings.append(
            f"layer {layer.name!r}: expressions recorded, not evaluated")
        layer.extra["expressions"] = raw["expressions"]
    return layer


def _convert(value: Any, percent: bool, vec: bool) -> Any:
    scale = 0.01 if percent else 1.0
    if isinstance(value, (list, tuple)):
        vals = tuple(float(v) * scale for v in value)
        return vals if vec or len(vals) != 1 else vals[0]
    return float(value) * scale


def _easing(raw_kf: dict) -> Easing:
    interp = str(_first(raw_kf, "interpolationType", "interpolation",
                        default="")).lower()
    if interp == "hold" or raw_kf.get("hold"):
        return Easing(hold=True)
    easing = raw_kf.get("easing") or raw_kf.get("easeOut") \
        or raw_kf.get("temporalEaseOut")
    if isinstance(easing, dict):
        if "x1" in easing:
            return Easing(float(easing["x1"]), float(easing.get("y1", 0)),
                          float(easing.get("x2", 1)),
                          float(easing.get("y2", 1)))
        if "influence" in easing:
            # AE temporal ease: influence is % of segment over which the
            # ease applies.  Approximate with bezier x = influence.
            x = min(1.0, max(0.0, float(easing["influence"]) / 100.0))
            return Easing(x, 0.0, 1.0 - x if x else 1.0, 1.0)
    if interp in ("linear", ""):
        return Easing()
    if interp == "bezier":
        return Easing(0.42, 0.0, 0.58, 1.0)
    return Easing()


def _property(raw: Any, percent: bool = False, default: Any = None,
              vec: bool = False) -> Property:
    if raw is None:
        return Property(default)
    if isinstance(raw, (int, float, list, tuple)):
        return Property(_convert(raw, percent, vec))
    if not isinstance(raw, dict):
        return Property(default)
    keyframes_raw = _first(raw, "keyframes", "keys", "k")
    if isinstance(keyframes_raw, list) and keyframes_raw and \
            isinstance(keyframes_raw[0], dict) and \
            ("time" in keyframes_raw[0] or "t" in keyframes_raw[0]):
        keyframes = []
        for kf in keyframes_raw:
            if "value" not in kf and "v" not in kf and "s" not in kf:
                continue
            value = _first(kf, "value", "v", "s")
            keyframes.append(Keyframe(
                time=float(_first(kf, "time", "t", default=0)),
                value=_convert(value, percent, vec),
                easing_out=_easing(kf)))
        keyframes.sort(key=lambda k: k.time)
        if keyframes:
            return Property(keyframes=keyframes)
    value = _first(raw, "value", "v", "k")
    if value is not None and not isinstance(value, list) or \
            (isinstance(value, list) and value
             and isinstance(value[0], (int, float))):
        return Property(_convert(value, percent, vec))
    return Property(default)
