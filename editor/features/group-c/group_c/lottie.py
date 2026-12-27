"""Lottie / Bodymovin JSON importer (original implementation).

Parses the public Lottie format (as exported by Bodymovin from After
Effects) into group_c.model.Composition: layers (precomp/solid/image/
null/shape/text), animated transform properties with cubic-bezier
easing and hold keyframes, spatial tangents, shape groups (rect,
ellipse, path, fill, stroke, trim, group transform), image/precomp
assets, markers, blend modes and track mattes.  Unknown constructs are
reported in Composition.warnings, never silently dropped without note.
"""
from __future__ import annotations

import json
from typing import Any

from .model import (Asset, Composition, Easing, Keyframe, Layer, Marker,
                    Property, Shape)

_LAYER_KINDS = {0: "precomp", 1: "solid", 2: "image", 3: "null",
                4: "shape", 5: "text", 6: "audio"}
_BLEND = {0: "normal", 1: "multiply", 2: "screen", 3: "overlay",
          4: "darken", 5: "lighten", 6: "color_dodge", 7: "color_burn",
          8: "hard_light", 9: "soft_light", 10: "difference",
          11: "exclusion", 12: "hue", 13: "saturation", 14: "color",
          15: "luminosity", 16: "add", 17: "hard_mix"}
_MATTE = {1: "alpha", 2: "alpha_inverted", 3: "luma", 4: "luma_inverted"}


class LottieError(ValueError):
    pass


def is_lottie(data: Any) -> bool:
    return isinstance(data, dict) and "v" in data and "layers" in data \
        and "fr" in data


def parse_lottie(data: dict | str) -> Composition:
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError as exc:
            raise LottieError(f"invalid JSON: {exc}") from exc
    if not is_lottie(data):
        raise LottieError("not a Lottie document (needs v/fr/layers)")
    fps = float(data["fr"])
    if fps <= 0:
        raise LottieError("frame rate must be positive")
    ip, op = float(data.get("ip", 0)), float(data.get("op", 0))
    comp = Composition(
        name=data.get("nm", "Lottie"),
        width=int(data.get("w", 0)), height=int(data.get("h", 0)),
        fps=fps, duration=max(0.0, (op - ip) / fps),
        source_format="lottie")
    if data.get("ddd"):
        comp.warnings.append("3D layers flattened to 2D transforms")

    for raw in data.get("assets", []):
        comp.assets.append(_parse_asset(raw, fps, comp))
    asset_ids = {a.id for a in comp.assets}

    comp.layers = [_parse_layer(raw, fps, ip, comp)
                   for raw in data.get("layers", [])]
    for layer in comp.layers:
        if layer.asset_id and layer.asset_id not in asset_ids \
                and layer.kind in ("image", "precomp"):
            comp.warnings.append(
                f"layer {layer.name!r} references missing asset "
                f"{layer.asset_id!r}")
    for raw in data.get("markers", []):
        comp.markers.append(Marker(
            time=(float(raw.get("tm", 0)) - ip) / fps,
            duration=float(raw.get("dr", 0)) / fps,
            comment=raw.get("cm", "")))
    return comp


def _parse_asset(raw: dict, fps: float, comp: Composition) -> Asset:
    asset = Asset(id=str(raw.get("id", "")), width=int(raw.get("w", 0)),
                  height=int(raw.get("h", 0)))
    if "layers" in raw:
        asset.kind = "precomp"
        asset.layers = [_parse_layer(l, fps, 0.0, comp)
                        for l in raw["layers"]]
    elif raw.get("e") == 1 or str(raw.get("p", "")).startswith("data:"):
        asset.kind, asset.embedded = "image", True
        asset.path = raw.get("p", "")
    else:
        asset.kind = "image"
        folder = raw.get("u", "")
        asset.path = (folder + raw.get("p", "")) if folder \
            else raw.get("p", "")
    return asset


def _parse_layer(raw: dict, fps: float, ip: float,
                 comp: Composition) -> Layer:
    ty = raw.get("ty", 3)
    kind = _LAYER_KINDS.get(ty, "null")
    if ty not in _LAYER_KINDS:
        comp.warnings.append(f"unknown layer type {ty}, imported as null")
    layer = Layer(
        id=str(raw.get("ind", raw.get("nm", "layer"))),
        name=raw.get("nm", f"Layer {raw.get('ind', '')}"),
        kind=kind,
        parent_id=str(raw["parent"]) if "parent" in raw else None,
        in_time=(float(raw.get("ip", ip)) - ip) / fps,
        out_time=(float(raw.get("op", ip)) - ip) / fps,
        start_time=float(raw.get("st", 0)) / fps,
        hidden=bool(raw.get("hd", False)),
        blend_mode=_BLEND.get(raw.get("bm", 0), "normal"),
        matte=_MATTE.get(raw.get("tt")),
        asset_id=str(raw["refId"]) if "refId" in raw else None)
    if kind == "solid":
        layer.solid_color = _hex_color(raw.get("sc", "#000000"))
        layer.extra["solid_size"] = (raw.get("sw"), raw.get("sh"))
    if kind == "text":
        layer.text = _text_of(raw)
    ks = raw.get("ks", {})
    layer.opacity = _property(ks.get("o"), fps, scale=0.01, default=1.0)
    layer.rotation = _property(ks.get("r"), fps, default=0.0)
    if "rz" in ks and "r" not in ks:
        layer.rotation = _property(ks.get("rz"), fps, default=0.0)
    layer.position = _position_property(ks, fps)
    layer.scale = _property(ks.get("s"), fps, scale=0.01,
                            default=(1.0, 1.0), vec=True)
    layer.anchor = _property(ks.get("a"), fps, default=(0.0, 0.0), vec=True)
    for shape_raw in raw.get("shapes", []):
        shape = _parse_shape(shape_raw, fps, comp)
        if shape is not None:
            layer.shapes.append(shape)
    for mask in raw.get("masksProperties", []):
        layer.extra.setdefault("masks", []).append({
            "mode": mask.get("mode", "a"), "inverted": bool(mask.get("inv")),
            "opacity": _property(mask.get("o"), fps, scale=0.01,
                                 default=1.0).static,
            "path": _path_value(mask.get("pt"), fps)})
    if raw.get("ef"):
        comp.warnings.append(
            f"layer {layer.name!r}: {len(raw['ef'])} effect(s) recorded "
            "by name only")
        layer.effects = [{"name": e.get("nm", ""), "match_name": e.get("mn", "")}
                         for e in raw["ef"]]
    return layer


def _hex_color(text: str) -> tuple:
    text = text.lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    if len(text) != 6:
        return (0.0, 0.0, 0.0, 1.0)
    return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (1.0,)


def _text_of(raw: dict) -> str:
    try:
        doc = raw["t"]["d"]["k"][0]["s"]
        return doc.get("t", "")
    except (KeyError, IndexError, TypeError):
        return ""


def _scale_value(value: Any, scale: float, vec: bool) -> Any:
    if isinstance(value, (list, tuple)):
        vals = tuple(float(v) * scale for v in value)
        return vals if vec or len(vals) != 1 else vals[0]
    return float(value) * scale


def _easing_of(kf: dict, nxt: dict | None) -> Easing:
    if kf.get("h") == 1:
        return Easing(hold=True)
    out_t = kf.get("o") or {}
    in_t = (nxt or {}).get("i") or kf.get("i") or {}

    def first(t: dict, key: str, default: float) -> float:
        v = t.get(key, default)
        return float(v[0]) if isinstance(v, list) else float(v)

    return Easing(first(out_t, "x", 0.0), first(out_t, "y", 0.0),
                  first(in_t, "x", 1.0), first(in_t, "y", 1.0))


def _property(raw: Any, fps: float, scale: float = 1.0,
              default: Any = None, vec: bool = False) -> Property:
    if not isinstance(raw, dict) or "k" not in raw:
        return Property(default)
    k = raw["k"]
    if raw.get("a") != 1 or not isinstance(k, list) or not k \
            or not isinstance(k[0], dict) or "t" not in k[0]:
        return Property(_scale_value(k, scale, vec))
    keyframes: list[Keyframe] = []
    for idx, kf in enumerate(k):
        if "s" not in kf:
            continue  # final keyframe may omit s (equals previous e)
        nxt = k[idx + 1] if idx + 1 < len(k) else None
        keyframes.append(Keyframe(
            time=float(kf["t"]) / fps,
            value=_scale_value(kf["s"], scale, vec),
            easing_out=_easing_of(kf, nxt),
            spatial_out=tuple(kf["to"]) if kf.get("to") else None,
            spatial_in=tuple(kf["ti"]) if kf.get("ti") else None))
    if not keyframes:
        return Property(default)
    return Property(keyframes=keyframes)


def _position_property(ks: dict, fps: float) -> Property:
    if ks.get("p", {}).get("s"):  # separated dimensions
        px = _property(ks["p"].get("x"), fps, default=0.0)
        py = _property(ks["p"].get("y"), fps, default=0.0)
        times = sorted({k.time for k in px.keyframes + py.keyframes})
        if not times:
            return Property((px.static or 0.0, py.static or 0.0))
        return Property(keyframes=[
            Keyframe(t, (px.value_at(t), py.value_at(t))) for t in times])
    return _property(ks.get("p"), fps, default=(0.0, 0.0), vec=True)


def _path_value(raw: Any, fps: float) -> Any:
    if not isinstance(raw, dict):
        return None
    k = raw.get("k")
    if raw.get("a") == 1 and isinstance(k, list) and k \
            and isinstance(k[0], dict):
        k = k[0].get("s", [{}])[0]
    if isinstance(k, dict):
        return {"vertices": k.get("v", []), "in": k.get("i", []),
                "out": k.get("o", []), "closed": bool(k.get("c"))}
    return None


def _parse_shape(raw: dict, fps: float, comp: Composition) -> Shape | None:
    ty = raw.get("ty")
    name = raw.get("nm", "")
    if ty == "gr":
        shape = Shape("group", name)
        for child in raw.get("it", []):
            parsed = _parse_shape(child, fps, comp)
            if parsed is not None:
                shape.children.append(parsed)
        return shape
    if ty == "rc":
        return Shape("rect", name, {
            "size": _property(raw.get("s"), fps, vec=True).static,
            "position": _property(raw.get("p"), fps, vec=True).static,
            "radius": _property(raw.get("r"), fps, default=0.0).static})
    if ty == "el":
        return Shape("ellipse", name, {
            "size": _property(raw.get("s"), fps, vec=True).static,
            "position": _property(raw.get("p"), fps, vec=True).static})
    if ty == "sh":
        return Shape("path", name, {"path": _path_value(raw.get("ks"), fps)})
    if ty == "fl":
        return Shape("fill", name, {
            "color": _property(raw.get("c"), fps, vec=True).static,
            "opacity": _property(raw.get("o"), fps, scale=0.01,
                                 default=1.0).static})
    if ty == "st":
        return Shape("stroke", name, {
            "color": _property(raw.get("c"), fps, vec=True).static,
            "opacity": _property(raw.get("o"), fps, scale=0.01,
                                 default=1.0).static,
            "width": _property(raw.get("w"), fps, default=1.0).static,
            "line_cap": raw.get("lc"), "line_join": raw.get("lj")})
    if ty == "tm":
        return Shape("trim", name, {
            "start": _property(raw.get("s"), fps, scale=0.01).static,
            "end": _property(raw.get("e"), fps, scale=0.01).static,
            "offset": _property(raw.get("o"), fps, default=0.0).static})
    if ty == "tr":
        return Shape("transform", name, {
            "position": _property(raw.get("p"), fps, vec=True).static,
            "anchor": _property(raw.get("a"), fps, vec=True).static,
            "scale": _property(raw.get("s"), fps, scale=0.01,
                               vec=True).static,
            "rotation": _property(raw.get("r"), fps, default=0.0).static,
            "opacity": _property(raw.get("o"), fps, scale=0.01,
                                 default=1.0).static})
    if ty in ("gf", "gs"):
        comp.warnings.append(f"gradient {ty} imported as flat colour stop 0")
        stops = raw.get("g", {}).get("k", {}).get("k", [])
        color = tuple(stops[1:4]) if len(stops) >= 4 else (0, 0, 0)
        return Shape("fill", name, {"color": color, "gradient": True})
    comp.warnings.append(f"unsupported shape type {ty!r} skipped")
    return None
