"""Nova Vision / NovaEditor feature core (original implementation).

No app source exists here and none was extracted.  What is implemented
is the part that can be implemented honestly without model weights:

* An **AI-tool pipeline contract**: background removal, upscale and
  slow-motion expressed as ML passes with typed frame specs, validated
  parameters, a backend protocol, deterministic job planning (tiling
  for upscale, source-frame pairing for slow-mo), cache keys, a
  fallback chain when no backend is registered, and result validation.
  A classical reference backend (chroma/luma key, bilinear upscale,
  frame blend) implements the same contract on small in-memory frames
  so the pipeline is executable and testable end-to-end; a host swaps
  in a real model backend (ncnn/CoreML/…) behind the same interface.
  This mirrors the editor's existing ML-pass design (patch 0004,
  ``editor/batches/ai.md``) at the app-feature level: planning,
  post-processing and job management, not inference.
* Mask post-processing on alpha grids (feather, erode/dilate, despill
  estimate) — the deterministic half of background removal.
* A **template project generator**: parameterised templates (intro,
  outro, slideshow, lyric video, product promo) that produce a
  concrete project document (scenes/layers/keyframes) for a chosen
  aspect ratio, with text-slot fitting (font size shrunk to fit the
  slot width by a glyph-width estimate) and media-slot timing.

Frames in the reference backend are rows of ``(r, g, b, a)`` floats in
0..1.  Nothing here claims model quality; see README limits.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

Pixel = tuple[float, float, float, float]
Frame = list[list[Pixel]]


def frame_size(frame: Frame) -> tuple[int, int]:
    return (len(frame[0]) if frame else 0, len(frame))


def _clamp01(v: float) -> float:
    return min(1.0, max(0.0, v))


# ------------------------------------------------------------ ML contract

@dataclass(frozen=True)
class FrameSpec:
    width: int
    height: int
    fps: float = 30.0
    has_alpha: bool = True

    def validate(self) -> list[str]:
        problems = []
        if self.width <= 0 or self.height <= 0:
            problems.append("frame size must be positive")
        if self.fps <= 0:
            problems.append("fps must be positive")
        return problems


TASKS = ("background_remove", "upscale", "slow_motion")

# parameter schema per task: name -> (kind, default, lo, hi)
PARAM_SCHEMAS: dict[str, dict[str, tuple]] = {
    "background_remove": {
        "feather_px": ("float", 2.0, 0.0, 32.0),
        "erode_px": ("int", 0, -16, 16),
        "despill": ("float", 0.5, 0.0, 1.0),
        "edge_refine": ("bool", True, None, None),
    },
    "upscale": {
        "factor": ("float", 2.0, 1.0, 4.0),
        "tile_px": ("int", 512, 64, 2048),
        "overlap_px": ("int", 32, 0, 256),
        "sharpen": ("float", 0.3, 0.0, 1.0),
    },
    "slow_motion": {
        "factor": ("float", 2.0, 1.0, 8.0),   # 2 = half speed
        "scene_cut_guard": ("bool", True, None, None),
        "cut_threshold": ("float", 0.35, 0.0, 1.0),
    },
}


@dataclass
class MLRequest:
    task: str
    spec: FrameSpec
    frame_count: int = 1
    params: dict[str, Any] = field(default_factory=dict)
    source_id: str = ""            # host media reference / content hash

    def resolved_params(self) -> dict[str, Any]:
        """Validate + fill defaults; unknown/out-of-range params raise."""
        if self.task not in PARAM_SCHEMAS:
            raise ValueError(f"unknown AI task {self.task!r}")
        schema = PARAM_SCHEMAS[self.task]
        unknown = set(self.params) - set(schema)
        if unknown:
            raise ValueError(f"{self.task}: unknown params "
                             f"{sorted(unknown)}")
        out: dict[str, Any] = {}
        for name, (kind, default, lo, hi) in schema.items():
            value = self.params.get(name, default)
            if kind == "bool":
                value = bool(value)
            elif kind == "int":
                value = int(value)
            else:
                value = float(value)
            if lo is not None and not lo <= value <= hi:
                raise ValueError(f"{self.task}.{name}={value} outside "
                                 f"{lo}..{hi}")
            out[name] = value
        problems = self.spec.validate()
        if problems:
            raise ValueError("; ".join(problems))
        if self.frame_count < 1:
            raise ValueError("frame_count must be >= 1")
        return out

    def cache_key(self) -> str:
        """Deterministic key: same source+task+params => same result."""
        payload = json.dumps({
            "task": self.task, "source": self.source_id,
            "spec": [self.spec.width, self.spec.height, self.spec.fps],
            "frames": self.frame_count,
            "params": self.resolved_params(),
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:24]

    def output_spec(self) -> FrameSpec:
        p = self.resolved_params()
        if self.task == "upscale":
            return FrameSpec(round(self.spec.width * p["factor"]),
                             round(self.spec.height * p["factor"]),
                             self.spec.fps, self.spec.has_alpha)
        if self.task == "slow_motion":
            return FrameSpec(self.spec.width, self.spec.height,
                             self.spec.fps, self.spec.has_alpha)
        return FrameSpec(self.spec.width, self.spec.height,
                         self.spec.fps, True)

    def output_frame_count(self) -> int:
        if self.task == "slow_motion":
            factor = self.resolved_params()["factor"]
            return max(1, round((self.frame_count - 1) * factor) + 1)
        return self.frame_count


class MLBackend(Protocol):
    """Host inference backend.  ``run`` receives the request plus the
    plan from :func:`plan_job` and returns output frames (host frame
    handles in production; ``Frame`` grids in the reference backend).
    Raising :class:`BackendUnavailable` triggers the fallback chain."""

    name: str
    tasks: tuple[str, ...]

    def run(self, request: MLRequest, plan: dict,
            frames: list) -> list: ...


class BackendUnavailable(Exception):
    pass


# ---------------------------------------------------------------- planning

def tile_plan(width: int, height: int, tile: int,
              overlap: int) -> list[dict]:
    """Split a frame into overlapping tiles with stitch weights.

    Tiles step by ``tile - overlap``; the last tile is pulled back to
    the edge so coverage is exact.  Each tile carries a linear ramp
    weight description (``ramp`` = overlap) the stitcher uses to blend
    seams instead of hard-cutting them.
    """
    if tile <= 0 or overlap < 0 or overlap >= tile:
        raise ValueError("need 0 <= overlap < tile")
    def starts(length: int) -> list[int]:
        if length <= tile:
            return [0]
        step = tile - overlap
        out = list(range(0, length - tile + 1, step))
        if out[-1] != length - tile:
            out.append(length - tile)
        return out

    tiles = []
    for y in starts(height):
        for x in starts(width):
            tiles.append({"x": x, "y": y,
                          "w": min(tile, width - x),
                          "h": min(tile, height - y),
                          "ramp": overlap})
    return tiles


def slowmo_plan(frame_count: int, factor: float) -> list[dict]:
    """Output-frame schedule: each output frame is either a source
    frame (``alpha`` 0) or an interpolation between ``a`` and ``b``."""
    if frame_count < 1 or factor < 1:
        raise ValueError("frame_count >= 1 and factor >= 1 required")
    out_count = max(1, round((frame_count - 1) * factor) + 1)
    plan = []
    for i in range(out_count):
        pos = i / factor
        a = min(frame_count - 1, int(math.floor(pos)))
        b = min(frame_count - 1, a + 1)
        plan.append({"out": i, "a": a, "b": b,
                     "alpha": 0.0 if a == b else pos - a})
    return plan


def plan_job(request: MLRequest) -> dict:
    """Deterministic execution plan a backend (or the UI) can inspect
    before any inference runs: tiles / frame schedule / pass list,
    output spec and a rough work estimate in megapixel-frames."""
    p = request.resolved_params()
    out_spec = request.output_spec()
    plan: dict[str, Any] = {
        "task": request.task, "params": p,
        "input": {"w": request.spec.width, "h": request.spec.height,
                  "frames": request.frame_count},
        "output": {"w": out_spec.width, "h": out_spec.height,
                   "frames": request.output_frame_count(),
                   "fps": out_spec.fps},
        "cache_key": request.cache_key(),
    }
    if request.task == "upscale":
        tiles = tile_plan(request.spec.width, request.spec.height,
                          p["tile_px"], p["overlap_px"])
        plan["tiles_per_frame"] = len(tiles)
        plan["tiles"] = tiles
        plan["passes"] = ["tile_infer", "stitch", "sharpen"]
    elif request.task == "slow_motion":
        plan["schedule"] = slowmo_plan(request.frame_count, p["factor"])
        plan["passes"] = ["flow_estimate", "warp_blend"]
    else:
        plan["passes"] = ["segment", "mask_refine", "despill",
                          "composite_alpha"]
    plan["work_megapixel_frames"] = round(
        out_spec.width * out_spec.height
        * request.output_frame_count() / 1e6, 3)
    return plan


# ------------------------------------------------------- mask post-process

def feather_alpha(alpha: list[list[float]], radius: int
                  ) -> list[list[float]]:
    """Box-blur an alpha grid (separable, edge-clamped)."""
    if radius <= 0:
        return [row[:] for row in alpha]
    h = len(alpha)
    w = len(alpha[0]) if h else 0

    def blur_rows(grid):
        out = []
        for row in grid:
            acc = []
            for x in range(w):
                vals = [row[min(w - 1, max(0, x + d))]
                        for d in range(-radius, radius + 1)]
                acc.append(sum(vals) / len(vals))
            out.append(acc)
        return out

    tmp = blur_rows(alpha)
    cols = [[tmp[y][x] for y in range(h)] for x in range(w)]
    blurred_cols = []
    for col in cols:
        blurred_cols.append([
            sum(col[min(h - 1, max(0, y + d))]
                for d in range(-radius, radius + 1)) / (2 * radius + 1)
            for y in range(h)])
    return [[blurred_cols[x][y] for x in range(w)] for y in range(h)]


def morph_alpha(alpha: list[list[float]], amount: int
                ) -> list[list[float]]:
    """Erode (amount > 0, min-filter) or dilate (amount < 0, max)."""
    if amount == 0:
        return [row[:] for row in alpha]
    r = abs(amount)
    h = len(alpha)
    w = len(alpha[0]) if h else 0
    pick = min if amount > 0 else max
    return [[pick(alpha[min(h - 1, max(0, y + dy))]
                       [min(w - 1, max(0, x + dx))]
                  for dy in range(-r, r + 1)
                  for dx in range(-r, r + 1))
             for x in range(w)] for y in range(h)]


def refine_mask(alpha: list[list[float]], feather_px: float,
                erode_px: int) -> list[list[float]]:
    out = morph_alpha(alpha, erode_px)
    return feather_alpha(out, round(feather_px))


def despill(frame: Frame, alpha: list[list[float]],
            strength: float) -> Frame:
    """Pull edge pixels toward grey where the mask is partial.

    The dominant-channel excess (classic green/blue spill) is reduced
    in proportion to ``strength * (1 - alpha)`` — fully opaque interior
    pixels are untouched.
    """
    out: Frame = []
    for y, row in enumerate(frame):
        new_row = []
        for x, (r, g, b, a) in enumerate(row):
            k = strength * (1.0 - alpha[y][x])
            if k <= 0:
                new_row.append((r, g, b, a))
                continue
            grey = (r + g + b) / 3
            new_row.append(tuple(_clamp01(c + (grey - c) * k)
                                 for c in (r, g, b)) + (a,))  # type: ignore
        out.append(new_row)
    return out


# --------------------------------------------------- classical reference ML

class ClassicalBackend:
    """Reference backend implementing the ML contract classically.

    Background removal = border-colour distance key; upscale =
    bilinear; slow-mo = cross-blend with a scene-cut guard (large
    frame difference => hold nearest frame instead of ghosting).
    Quality is *not* model quality — it exists so the pipeline,
    planning, caching and validation are real and testable, and as the
    documented fallback when no model backend is registered.
    """

    name = "classical-reference"
    tasks = TASKS

    def run(self, request: MLRequest, plan: dict,
            frames: list[Frame]) -> list[Frame]:
        p = request.resolved_params()
        if request.task == "background_remove":
            return [self._key(f, p) for f in frames]
        if request.task == "upscale":
            return [self._upscale(f, p["factor"], p["sharpen"])
                    for f in frames]
        return self._slowmo(frames, p)

    @staticmethod
    def _key(frame: Frame, p: dict) -> Frame:
        w, h = frame_size(frame)
        border = ([frame[0][x] for x in range(w)]
                  + [frame[h - 1][x] for x in range(w)]
                  + [frame[y][0] for y in range(h)]
                  + [frame[y][w - 1] for y in range(h)])
        bg = tuple(sum(px[i] for px in border) / len(border)
                   for i in range(3))
        alpha = []
        for row in frame:
            arow = []
            for r, g, b, _a in row:
                dist = math.sqrt((r - bg[0]) ** 2 + (g - bg[1]) ** 2
                                 + (b - bg[2]) ** 2)
                arow.append(_clamp01((dist - 0.08) / 0.25))
            alpha.append(arow)
        alpha = refine_mask(alpha, p["feather_px"], p["erode_px"])
        out = [[(r, g, b, alpha[y][x])
                for x, (r, g, b, _a) in enumerate(row)]
               for y, row in enumerate(frame)]
        if p["despill"] > 0:
            out = despill(out, alpha, p["despill"])
            out = [[(r, g, b, alpha[y][x])
                    for x, (r, g, b, _a) in enumerate(row)]
                   for y, row in enumerate(out)]
        return out

    @staticmethod
    def _upscale(frame: Frame, factor: float, sharpen: float) -> Frame:
        w, h = frame_size(frame)
        ow, oh = round(w * factor), round(h * factor)
        out: Frame = []
        for oy in range(oh):
            sy = (oy + 0.5) / factor - 0.5
            y0 = max(0, min(h - 1, int(math.floor(sy))))
            y1 = min(h - 1, y0 + 1)
            fy = _clamp01(sy - y0)
            row = []
            for ox in range(ow):
                sx = (ox + 0.5) / factor - 0.5
                x0 = max(0, min(w - 1, int(math.floor(sx))))
                x1 = min(w - 1, x0 + 1)
                fx = _clamp01(sx - x0)
                px = []
                for c in range(4):
                    top = frame[y0][x0][c] * (1 - fx) \
                        + frame[y0][x1][c] * fx
                    bot = frame[y1][x0][c] * (1 - fx) \
                        + frame[y1][x1][c] * fx
                    px.append(_clamp01(top * (1 - fy) + bot * fy))
                row.append(tuple(px))  # type: ignore
            out.append(row)
        if sharpen > 0:      # unsharp mask against a 3x3 box blur
            blurred = [[tuple(
                sum(out[min(oh - 1, max(0, y + dy))]
                    [min(ow - 1, max(0, x + dx))][c]
                    for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
                for c in range(4)) for x in range(ow)] for y in range(oh)]
            out = [[tuple(_clamp01(out[y][x][c] + sharpen
                                   * (out[y][x][c] - blurred[y][x][c]))
                          for c in range(4))  # type: ignore
                    for x in range(ow)] for y in range(oh)]
        return out

    @staticmethod
    def _frame_diff(a: Frame, b: Frame) -> float:
        w, h = frame_size(a)
        total = 0.0
        for y in range(h):
            for x in range(w):
                total += sum(abs(a[y][x][c] - b[y][x][c])
                             for c in range(3)) / 3
        return total / max(1, w * h)

    def _slowmo(self, frames: list[Frame], p: dict) -> list[Frame]:
        schedule = slowmo_plan(len(frames), p["factor"])
        out: Frame = []
        result: list[Frame] = []
        for step in schedule:
            a, b, alpha = frames[step["a"]], frames[step["b"]], \
                step["alpha"]
            if alpha == 0.0:
                result.append([row[:] for row in a])
                continue
            if p["scene_cut_guard"] and \
                    self._frame_diff(a, b) > p["cut_threshold"]:
                # across a cut, blending ghosts; hold the nearer frame
                src = a if alpha < 0.5 else b
                result.append([row[:] for row in src])
                continue
            w, h = frame_size(a)
            result.append([[tuple(  # type: ignore
                a[y][x][c] * (1 - alpha) + b[y][x][c] * alpha
                for c in range(4)) for x in range(w)] for y in range(h)])
        return result


# ------------------------------------------------------------- job pipeline

@dataclass
class JobResult:
    request: MLRequest
    plan: dict
    frames: list
    backend: str
    from_cache: bool = False
    warnings: list[str] = field(default_factory=list)


def validate_result(request: MLRequest, frames: list) -> list[str]:
    """Check a backend actually returned what the contract promised."""
    problems = []
    expected = request.output_frame_count()
    if len(frames) != expected:
        problems.append(f"frame count {len(frames)} != {expected}")
    spec = request.output_spec()
    for i, frame in enumerate(frames):
        if isinstance(frame, list) and frame and \
                isinstance(frame[0], list):
            w, h = frame_size(frame)
            if (w, h) != (spec.width, spec.height):
                problems.append(f"frame {i} size {w}x{h} != "
                                f"{spec.width}x{spec.height}")
                break
            bad = any(not (0.0 <= c <= 1.0)
                      for row in frame for px in row for c in px)
            if bad:
                problems.append(f"frame {i} has channels outside 0..1")
                break
    return problems


class AIPipeline:
    """Backend registry + fallback chain + result cache.

    Backends are tried in registration order for a task; a backend
    raising :class:`BackendUnavailable` falls through to the next.
    The classical reference backend is registered last by default so a
    job always completes, with a warning saying so — never silently.
    """

    def __init__(self, backends: list | None = None,
                 use_classical_fallback: bool = True):
        self.backends = list(backends or [])
        if use_classical_fallback:
            self.backends.append(ClassicalBackend())
        self._cache: dict[str, JobResult] = {}

    def register(self, backend: Any, front: bool = True) -> None:
        if front:
            self.backends.insert(0, backend)
        else:
            self.backends.append(backend)

    def available_tasks(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {t: [] for t in TASKS}
        for b in self.backends:
            for t in b.tasks:
                out[t].append(b.name)
        return out

    def run(self, request: MLRequest, frames: list) -> JobResult:
        plan = plan_job(request)
        key = plan["cache_key"]
        if key in self._cache and request.source_id:
            cached = self._cache[key]
            return JobResult(request, plan, cached.frames,
                             cached.backend, from_cache=True,
                             warnings=list(cached.warnings))
        warnings: list[str] = []
        last_error: Exception | None = None
        for backend in self.backends:
            if request.task not in backend.tasks:
                continue
            try:
                out = backend.run(request, plan, frames)
            except BackendUnavailable as exc:
                warnings.append(f"backend {backend.name} unavailable: "
                                f"{exc}")
                last_error = exc
                continue
            problems = validate_result(request, out)
            if problems:
                warnings.append(f"backend {backend.name} result "
                                f"rejected: {problems}")
                last_error = ValueError("; ".join(problems))
                continue
            if backend.name == ClassicalBackend.name and \
                    len(self.backends) > 1:
                warnings.append("model backend unavailable; classical "
                                "reference fallback used (not model "
                                "quality)")
            result = JobResult(request, plan, out, backend.name,
                               warnings=warnings)
            if request.source_id:
                self._cache[key] = result
            return result
        raise BackendUnavailable(
            f"no backend could run {request.task}: {last_error}")


# ------------------------------------------------------- template generator

ASPECTS = {"9:16": (1080, 1920), "16:9": (1920, 1080),
           "1:1": (1080, 1080), "4:5": (1080, 1350)}

# average glyph advance as a fraction of font size (rough, by script)
_GLYPH_W = {"latin": 0.52, "cjk": 1.0, "space": 0.30}


def estimate_text_width(text: str, font_px: float) -> float:
    width = 0.0
    for ch in text:
        if ch == " ":
            width += _GLYPH_W["space"]
        elif ord(ch) >= 0x1100:      # CJK / Hangul / kana blocks
            width += _GLYPH_W["cjk"]
        else:
            width += _GLYPH_W["latin"]
    return width * font_px


def fit_font_size(text: str, slot_w: float, base_px: float,
                  min_px: float = 18.0) -> float:
    """Shrink the font until the (estimated) text fits the slot."""
    size = base_px
    while size > min_px and estimate_text_width(text, size) > slot_w:
        size = max(min_px, size * slot_w
                   / estimate_text_width(text, size))
        if estimate_text_width(text, size) <= slot_w:
            break
        size -= 1.0
    return round(size, 1)


@dataclass
class TemplateSlot:
    name: str
    kind: str                    # text|media|logo
    required: bool = True
    default: str = ""


@dataclass
class Template:
    id: str
    name: str
    duration: float
    slots: list[TemplateSlot]
    build: Callable[[dict, tuple[int, int]], list[dict]]


def _kf(time: float, value: Any, easing: str = "ease_in_out") -> dict:
    return {"time": round(time, 3), "value": value, "easing": easing}


def _text_layer(name: str, text: str, cx: float, cy: float,
                slot_w: float, base_px: float, t_in: float,
                t_out: float, color: str = "#ffffff") -> dict:
    return {
        "name": name, "kind": "text", "text": text,
        "font_px": fit_font_size(text, slot_w, base_px),
        "color": color, "in": t_in, "out": t_out,
        "position": [_kf(t_in, [cx, cy + 40]), _kf(t_in + 0.5, [cx, cy])],
        "opacity": [_kf(t_in, 0.0), _kf(t_in + 0.4, 1.0),
                    _kf(max(t_in + 0.4, t_out - 0.4), 1.0),
                    _kf(t_out, 0.0)],
    }


def _media_layer(name: str, asset: str, w: int, h: int,
                 t_in: float, t_out: float, zoom: float = 1.08) -> dict:
    return {
        "name": name, "kind": "media", "asset": asset,
        "in": t_in, "out": t_out, "fit": "cover",
        "scale": [_kf(t_in, zoom, "linear"), _kf(t_out, 1.0, "linear")],
        "position": [_kf(t_in, [w / 2, h / 2], "linear")],
        "opacity": [_kf(t_in, 1.0, "linear")],
    }


def _build_intro(values: dict, size: tuple[int, int]) -> list[dict]:
    w, h = size
    layers = []
    if values.get("background"):
        layers.append(_media_layer("background", values["background"],
                                   w, h, 0.0, 3.0))
    layers.append(_text_layer("title", values["title"], w / 2, h * 0.46,
                              w * 0.86, h * 0.055, 0.2, 3.0))
    if values.get("subtitle"):
        layers.append(_text_layer("subtitle", values["subtitle"],
                                  w / 2, h * 0.56, w * 0.8, h * 0.028,
                                  0.6, 3.0, "#d8d8e0"))
    return layers


def _build_slideshow(values: dict, size: tuple[int, int]) -> list[dict]:
    w, h = size
    photos = values["photos"]
    per = float(values.get("seconds_per_photo", 2.5))
    layers = []
    for i, photo in enumerate(photos):
        t0 = i * per
        layer = _media_layer(f"photo_{i + 1}", photo, w, h,
                             t0, t0 + per + 0.4)   # overlap for xfade
        layer["opacity"] = [_kf(t0, 0.0), _kf(t0 + 0.4, 1.0),
                            _kf(t0 + per, 1.0), _kf(t0 + per + 0.4, 0.0)]
        layers.append(layer)
    if values.get("caption"):
        layers.append(_text_layer("caption", values["caption"], w / 2,
                                  h * 0.88, w * 0.86, h * 0.03, 0.3,
                                  per * len(photos)))
    return layers


def _build_lyric(values: dict, size: tuple[int, int]) -> list[dict]:
    w, h = size
    lines = values["lines"]           # list of (start, end, text)
    layers = []
    if values.get("background"):
        dur = max(end for _s, end, _t in lines)
        layers.append(_media_layer("background", values["background"],
                                   w, h, 0.0, dur, zoom=1.04))
    for i, (start, end, text) in enumerate(lines):
        layers.append(_text_layer(f"line_{i + 1}", text, w / 2,
                                  h * 0.72, w * 0.88, h * 0.04,
                                  float(start), float(end)))
    return layers


def _build_promo(values: dict, size: tuple[int, int]) -> list[dict]:
    w, h = size
    layers = [_media_layer("product", values["product"], w, h,
                           0.0, 5.0, zoom=1.12),
              _text_layer("headline", values["headline"], w / 2,
                          h * 0.16, w * 0.86, h * 0.05, 0.3, 5.0)]
    if values.get("price"):
        layers.append(_text_layer("price", values["price"], w / 2,
                                  h * 0.86, w * 0.7, h * 0.045, 1.2, 5.0,
                                  "#ffd166"))
    if values.get("cta"):
        layers.append(_text_layer("cta", values["cta"], w / 2,
                                  h * 0.93, w * 0.7, h * 0.026, 1.8, 5.0))
    return layers


TEMPLATES: dict[str, Template] = {
    t.id: t for t in [
        Template("intro_title", "Title Intro", 3.0,
                 [TemplateSlot("title", "text"),
                  TemplateSlot("subtitle", "text", required=False),
                  TemplateSlot("background", "media", required=False)],
                 _build_intro),
        Template("slideshow", "Photo Slideshow", 0.0,
                 [TemplateSlot("photos", "media"),
                  TemplateSlot("caption", "text", required=False)],
                 _build_slideshow),
        Template("lyric_video", "Lyric Video", 0.0,
                 [TemplateSlot("lines", "text"),
                  TemplateSlot("background", "media", required=False)],
                 _build_lyric),
        Template("product_promo", "Product Promo", 5.0,
                 [TemplateSlot("product", "media"),
                  TemplateSlot("headline", "text"),
                  TemplateSlot("price", "text", required=False),
                  TemplateSlot("cta", "text", required=False)],
                 _build_promo),
    ]}


def generate_project(template_id: str, values: dict,
                     aspect: str = "9:16", fps: float = 30.0) -> dict:
    """Instantiate a template into a concrete project document.

    Missing required slots raise; the returned document is plain data
    (scenes/layers/keyframes) a host maps onto its timeline model.
    Duration is derived from the layers, so variable-length templates
    (slideshow, lyric) report their real length.
    """
    template = TEMPLATES.get(template_id)
    if template is None:
        raise ValueError(f"unknown template {template_id!r} "
                         f"(have {sorted(TEMPLATES)})")
    if aspect not in ASPECTS:
        raise ValueError(f"unknown aspect {aspect!r} "
                         f"(have {sorted(ASPECTS)})")
    missing = [s.name for s in template.slots
               if s.required and not values.get(s.name)]
    if missing:
        raise ValueError(f"template {template_id}: missing required "
                         f"slots {missing}")
    size = ASPECTS[aspect]
    layers = template.build(values, size)
    duration = max((layer["out"] for layer in layers), default=0.0)
    return {
        "format": "nova-template-project/1",
        "template": template_id, "aspect": aspect,
        "width": size[0], "height": size[1], "fps": fps,
        "duration": round(duration, 3),
        "scenes": [{"name": template.name, "layers": layers}],
    }
