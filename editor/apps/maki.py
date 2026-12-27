"""Maki Motion feature core (original implementation, no app source).

Four pieces, each a real computation rather than a stub:

1. Character animator — a sprite-part rig (named image parts with a
   pivot, a parent part and a draw-order slot; this is the cut-out /
   paper-doll model mobile character animators use, distinct from the
   bone+skinning rig in ``features/group-b``).  Poses are per-part
   transform deltas; a pose track interpolates between keyed poses
   (shortest-arc angles, per-segment easing) and ``evaluate`` runs FK
   down the part hierarchy producing world affine matrices + draw
   order.  Pose blending, left/right mirroring and a procedural
   walk/idle cycle generator are included.
2. AE project import — JSON structure parsing is delegated to the
   existing Group C AE-JSON importer (no duplicate parser); this layer
   converts the parsed compositions into a Maki-style project: scenes,
   layer clips with sampled transform tracks, a part rig auto-built
   from parented layers, and an explicit unsupported-feature report
   (effects, expressions, masks are recorded, never silently dropped).
3. Home customisation layout — extends the Group C ``HomeConfig``
   model with the geometry it lacks: a grid layout solver that turns
   section order/visibility/columns into concrete rectangles for a
   viewport, plus drag-reorder hit-testing (drop point -> new order).
4. Downloader queue — extends the Group C hash-verifying
   ``DownloadQueue`` with *packs*: a manifest of files that only counts
   as installed when every file verified, with aggregate progress and
   a pack-level integrity re-check.

Angles are degrees, positions pixels, opacity 0..1, scale unitless.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, Iterable

from ._reuse import (Composition, DownloadError, DownloadQueue,
                     DownloadState, HomeConfig, parse_ae_json)

# ---------------------------------------------------------------- easing

EASINGS = {
    "linear": lambda u: u,
    "ease_in": lambda u: u * u,
    "ease_out": lambda u: 1 - (1 - u) ** 2,
    "ease_in_out": lambda u: u * u * (3 - 2 * u),
    "ease_out_back": lambda u: 1 + 2.70158 * (u - 1) ** 3
    + 1.70158 * (u - 1) ** 2,
    "hold": lambda u: 0.0 if u < 1.0 else 1.0,
}


def _angle_lerp(a: float, b: float, u: float) -> float:
    """Interpolate degrees along the shortest arc (350 -> 10 passes 0)."""
    d = (b - a + 180.0) % 360.0 - 180.0
    return a + d * u


# ------------------------------------------------------- character animator

@dataclass
class PartTransform:
    """Delta applied on top of a part's rest transform."""
    dx: float = 0.0
    dy: float = 0.0
    rotation: float = 0.0          # degrees, added to rest rotation
    scale_x: float = 1.0           # multiplied with rest scale
    scale_y: float = 1.0
    opacity: float = 1.0           # multiplied down the hierarchy
    flip_x: bool = False

    def lerp(self, other: "PartTransform", u: float) -> "PartTransform":
        return PartTransform(
            dx=self.dx + (other.dx - self.dx) * u,
            dy=self.dy + (other.dy - self.dy) * u,
            rotation=_angle_lerp(self.rotation, other.rotation, u),
            # geometric interpolation keeps scale positive and symmetric
            scale_x=self.scale_x * (other.scale_x / self.scale_x) ** u
            if self.scale_x > 0 and other.scale_x > 0
            else self.scale_x + (other.scale_x - self.scale_x) * u,
            scale_y=self.scale_y * (other.scale_y / self.scale_y) ** u
            if self.scale_y > 0 and other.scale_y > 0
            else self.scale_y + (other.scale_y - self.scale_y) * u,
            opacity=self.opacity + (other.opacity - self.opacity) * u,
            flip_x=self.flip_x if u < 0.5 else other.flip_x)


@dataclass
class Part:
    name: str
    parent: str | None = None
    pivot: tuple[float, float] = (0.0, 0.0)    # joint, in parent space
    offset: tuple[float, float] = (0.0, 0.0)   # sprite centre rel. pivot
    size: tuple[float, float] = (64.0, 64.0)
    rest_rotation: float = 0.0
    rest_scale: tuple[float, float] = (1.0, 1.0)
    z: float = 0.0                              # draw-order slot
    asset: str = ""                             # sprite image reference


@dataclass
class Pose:
    name: str = ""
    parts: dict[str, PartTransform] = field(default_factory=dict)

    def get(self, part: str) -> PartTransform:
        return self.parts.get(part, PartTransform())

    def blend(self, other: "Pose", u: float, name: str = "") -> "Pose":
        keys = set(self.parts) | set(other.parts)
        return Pose(name or f"{self.name}+{other.name}",
                    {k: self.get(k).lerp(other.get(k), u) for k in keys})

    def mirrored(self, swap: dict[str, str] | None = None) -> "Pose":
        """Mirror across the vertical axis, swapping L/R part names.

        Default swap recognises ``_l``/``_r``, ``L``/``R`` suffixes and
        ``left``/``right`` infixes; anything else keeps its name.
        """
        def swapped(name: str) -> str:
            if swap and name in swap:
                return swap[name]
            for a, b in (("_l", "_r"), ("_L", "_R"), ("left", "right"),
                         ("Left", "Right")):
                if name.endswith(a):
                    return name[:-len(a)] + b
                if name.endswith(b):
                    return name[:-len(b)] + a
                if a in name:
                    return name.replace(a, b, 1)
                if b in name:
                    return name.replace(b, a, 1)
            return name

        out: dict[str, PartTransform] = {}
        for name, t in self.parts.items():
            out[swapped(name)] = PartTransform(
                dx=-t.dx, dy=t.dy, rotation=-t.rotation,
                scale_x=t.scale_x, scale_y=t.scale_y,
                opacity=t.opacity, flip_x=not t.flip_x)
        return Pose(self.name + " (mirrored)", out)


# 2D affine as (a, b, c, d, e, f): x' = a*x + c*y + e, y' = b*x + d*y + f
Affine = tuple[float, float, float, float, float, float]
IDENTITY: Affine = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _compose(m: Affine, n: Affine) -> Affine:
    a, b, c, d, e, f = m
    g, h, i, j, k, l = n
    return (a * g + c * h, b * g + d * h, a * i + c * j,
            b * i + d * j, a * k + c * l + e, b * k + d * l + f)


def _trs(x: float, y: float, rot_deg: float,
         sx: float, sy: float) -> Affine:
    r = math.radians(rot_deg)
    cos_r, sin_r = math.cos(r), math.sin(r)
    return (cos_r * sx, sin_r * sx, -sin_r * sy, cos_r * sy, x, y)


def apply_affine(m: Affine, x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


@dataclass
class PartState:
    """Evaluated world state of one part at one instant."""
    name: str
    matrix: Affine               # pivot-space -> world
    centre: tuple[float, float]  # sprite centre in world space
    world_rotation: float
    opacity: float
    z: float
    flip_x: bool
    corners: list[tuple[float, float]]   # sprite quad, world space


class CharacterRig:
    def __init__(self, parts: Iterable[Part]):
        self.parts: dict[str, Part] = {}
        for p in parts:
            if p.name in self.parts:
                raise ValueError(f"duplicate part {p.name!r}")
            self.parts[p.name] = p
        for p in self.parts.values():
            if p.parent is not None and p.parent not in self.parts:
                raise ValueError(f"part {p.name!r}: missing parent "
                                 f"{p.parent!r}")
        self._order = self._topo()

    def _topo(self) -> list[str]:
        order, seen = [], set()

        def visit(name: str, stack: tuple[str, ...]) -> None:
            if name in seen:
                return
            if name in stack:
                raise ValueError("part parent cycle: "
                                 + " -> ".join(stack + (name,)))
            parent = self.parts[name].parent
            if parent is not None:
                visit(parent, stack + (name,))
            seen.add(name)
            order.append(name)

        for name in self.parts:
            visit(name, ())
        return order

    def evaluate(self, pose: Pose,
                 root: tuple[float, float] = (0.0, 0.0),
                 root_rotation: float = 0.0,
                 root_scale: float = 1.0) -> list[PartState]:
        """FK-evaluate a pose; returns states in draw order (z, depth)."""
        world: dict[str, Affine] = {}
        opacity: dict[str, float] = {}
        rotation: dict[str, float] = {}
        depth: dict[str, int] = {}
        states: list[PartState] = []
        root_m = _trs(root[0], root[1], root_rotation,
                      root_scale, root_scale)
        for name in self._order:
            part = self.parts[name]
            t = pose.get(name)
            parent_m = world[part.parent] if part.parent else root_m
            depth[name] = depth[part.parent] + 1 if part.parent else 0
            local = _trs(part.pivot[0] + t.dx, part.pivot[1] + t.dy,
                         part.rest_rotation + t.rotation,
                         part.rest_scale[0] * t.scale_x
                         * (-1.0 if t.flip_x else 1.0),
                         part.rest_scale[1] * t.scale_y)
            m = _compose(parent_m, local)
            world[name] = m
            rotation[name] = (rotation.get(part.parent, root_rotation)
                              + part.rest_rotation + t.rotation)
            opacity[name] = opacity.get(part.parent, 1.0) * t.opacity
            hw, hh = part.size[0] / 2, part.size[1] / 2
            ox, oy = part.offset
            corners = [apply_affine(m, ox + sx * hw, oy + sy * hh)
                       for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            states.append(PartState(
                name=name, matrix=m,
                centre=apply_affine(m, ox, oy),
                world_rotation=rotation[name] % 360.0,
                opacity=max(0.0, min(1.0, opacity[name])),
                z=part.z, flip_x=t.flip_x, corners=corners))
        states.sort(key=lambda s: (s.z, depth[s.name]))
        return states

    def bounds(self, pose: Pose, **kw: Any) -> tuple[float, float,
                                                     float, float]:
        pts = [c for s in self.evaluate(pose, **kw) for c in s.corners]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))


@dataclass
class PoseKey:
    time: float
    pose: Pose
    easing: str = "ease_in_out"     # easing of the segment *leaving* here


class PoseTrack:
    """Keyframe track of poses with per-segment easing and looping."""

    def __init__(self, keys: Iterable[PoseKey], loop: bool = False):
        self.keys = sorted(keys, key=lambda k: k.time)
        if not self.keys:
            raise ValueError("pose track needs at least one key")
        for k in self.keys:
            if k.easing not in EASINGS:
                raise ValueError(f"unknown easing {k.easing!r}")
        self.loop = loop

    @property
    def duration(self) -> float:
        return self.keys[-1].time - self.keys[0].time

    def pose_at(self, time: float) -> Pose:
        keys = self.keys
        if len(keys) == 1 or self.duration <= 0:
            return keys[0].pose
        t = time
        if self.loop:
            t = keys[0].time + (time - keys[0].time) % self.duration
        if t <= keys[0].time:
            return keys[0].pose
        if t >= keys[-1].time:
            return keys[-1].pose
        for a, b in zip(keys, keys[1:]):
            if a.time <= t <= b.time:
                u = (t - a.time) / (b.time - a.time)
                return a.pose.blend(b.pose, EASINGS[a.easing](u),
                                    name=f"{a.pose.name}->{b.pose.name}")
        return keys[-1].pose  # pragma: no cover

    def bake(self, fps: float) -> list[tuple[float, Pose]]:
        """Sample the track at a frame rate (host timeline injection)."""
        if fps <= 0:
            raise ValueError("fps must be positive")
        n = max(1, round(self.duration * fps))
        t0 = self.keys[0].time
        return [(t0 + i / fps, self.pose_at(t0 + i / fps))
                for i in range(n + 1)]


def gait_cycle(limbs: dict[str, float], period: float = 0.8,
               swing_deg: float = 35.0, bob_px: float = 6.0,
               torso: str | None = "torso",
               steps: int = 8) -> PoseTrack:
    """Procedural walk cycle: limbs swing sinusoidally at phase offsets.

    ``limbs`` maps part name -> phase in cycles (left leg 0, right leg
    0.5, arms opposite their same-side leg).  The torso bobs twice per
    cycle.  Returns a looping track the caller can retime/scale.
    """
    if period <= 0 or steps < 2:
        raise ValueError("period > 0 and steps >= 2 required")
    keys = []
    for i in range(steps + 1):
        phase = i / steps
        parts = {name: PartTransform(
            rotation=swing_deg * math.sin(2 * math.pi * (phase + ph)))
            for name, ph in limbs.items()}
        if torso:
            parts[torso] = PartTransform(
                dy=-bob_px * abs(math.sin(math.pi * phase * 2)) / 1.0
                + bob_px / 2)
        keys.append(PoseKey(time=phase * period,
                            pose=Pose(f"gait@{phase:.2f}", parts),
                            easing="linear"))
    return PoseTrack(keys, loop=True)


def idle_cycle(parts_breathe: list[str], period: float = 2.4,
               amount: float = 0.02) -> PoseTrack:
    """Gentle breathing loop: scale swell on the named parts."""
    keys = []
    for i, (phase, s) in enumerate(((0.0, 1.0),
                                    (0.5, 1.0 + amount),
                                    (1.0, 1.0))):
        keys.append(PoseKey(
            time=phase * period,
            pose=Pose(f"idle{i}", {p: PartTransform(scale_x=s, scale_y=s)
                                   for p in parts_breathe}),
            easing="ease_in_out"))
    return PoseTrack(keys, loop=True)


# ---------------------------------------------------------- AE import layer

@dataclass
class MakiClip:
    name: str
    kind: str
    parent: str | None
    in_time: float
    out_time: float
    # sampled transform track: (time, x, y, rotation, scale_x, scale_y,
    # opacity); static layers get a single sample at in_time
    track: list[tuple[float, float, float, float, float, float, float]]
    asset: str = ""
    text: str | None = None
    effects: list[str] = field(default_factory=list)


@dataclass
class MakiScene:
    name: str
    width: int
    height: int
    fps: float
    duration: float
    clips: list[MakiClip] = field(default_factory=list)
    rig: CharacterRig | None = None      # built from parented layers
    warnings: list[str] = field(default_factory=list)


@dataclass
class MakiProject:
    scenes: list[MakiScene]
    source_format: str = "ae-json"
    unsupported: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "format": "maki-project/1", "source": self.source_format,
            "unsupported": self.unsupported,
            "scenes": [{
                "name": s.name, "width": s.width, "height": s.height,
                "fps": s.fps, "duration": s.duration,
                "warnings": s.warnings,
                "clips": [{
                    "name": c.name, "kind": c.kind, "parent": c.parent,
                    "in": c.in_time, "out": c.out_time, "asset": c.asset,
                    "text": c.text, "effects": c.effects,
                    "track": [list(t) for t in c.track],
                } for c in s.clips],
            } for s in self.scenes],
        }


def _sample_track(layer: Any, fps: float) -> list[tuple]:
    props = (layer.position, layer.rotation, layer.scale, layer.opacity)
    times = sorted({k.time for p in props for k in p.keyframes})
    if not times:
        times = [layer.in_time]

    def sample(t: float) -> tuple:
        pos = layer.position.value_at(t) or (0.0, 0.0)
        scale = layer.scale.value_at(t) or (1.0, 1.0)
        return (t, float(pos[0]), float(pos[1]),
                float(layer.rotation.value_at(t) or 0.0),
                float(scale[0]), float(scale[1] if len(scale) > 1
                                       else scale[0]),
                float(layer.opacity.value_at(t)
                      if layer.opacity.value_at(t) is not None else 1.0))

    return [sample(t) for t in times]


def import_ae_project(data: dict | str,
                      build_rig: bool = True) -> MakiProject:
    """Convert an AE-to-JSON export into a Maki-style project.

    Parsing (field variants, easing, parents, Lottie delegation) is the
    Group C importer; this conversion samples every layer's transform
    track, auto-builds a part rig from the parent hierarchy, and
    reports everything that cannot be represented (effects are listed
    by name, expressions/masks surface via importer warnings).
    """
    comps: list[Composition] = parse_ae_json(data)
    project = MakiProject(scenes=[])
    for comp in comps:
        scene = MakiScene(name=comp.name, width=comp.width,
                          height=comp.height, fps=comp.fps,
                          duration=comp.duration,
                          warnings=list(comp.warnings))
        scene.warnings.extend(comp.validate())
        by_id = {l.id: l for l in comp.layers}
        for layer in comp.layers:
            effect_names = [str(e.get("name", e.get("matchName", "?")))
                            if isinstance(e, dict) else str(e)
                            for e in layer.effects]
            for name in effect_names:
                project.unsupported.append(
                    f"{comp.name}/{layer.name}: effect {name!r} recorded, "
                    "not evaluated")
            if layer.matte:
                project.unsupported.append(
                    f"{comp.name}/{layer.name}: track matte "
                    f"{layer.matte!r} recorded, not evaluated")
            scene.clips.append(MakiClip(
                name=layer.name, kind=layer.kind,
                parent=by_id[layer.parent_id].name
                if layer.parent_id in by_id else None,
                in_time=layer.in_time,
                out_time=layer.out_time or comp.duration,
                track=_sample_track(layer, comp.fps),
                asset=layer.asset_id or "", text=layer.text,
                effects=effect_names))
        if build_rig and any(l.parent_id for l in comp.layers):
            parts = []
            for idx, layer in enumerate(comp.layers):
                pos = layer.position.value_at(layer.in_time) or (0, 0)
                parent_pos = (0.0, 0.0)
                if layer.parent_id in by_id:
                    parent_pos = by_id[layer.parent_id].position.value_at(
                        layer.in_time) or (0.0, 0.0)
                parts.append(Part(
                    name=layer.name,
                    parent=by_id[layer.parent_id].name
                    if layer.parent_id in by_id else None,
                    pivot=(float(pos[0]) - float(parent_pos[0]),
                           float(pos[1]) - float(parent_pos[1])),
                    z=float(len(comp.layers) - idx),   # AE: top first
                    asset=layer.asset_id or ""))
            try:
                scene.rig = CharacterRig(parts)
            except ValueError as exc:
                scene.warnings.append(f"rig build skipped: {exc}")
        project.scenes.append(scene)
    return project


# ------------------------------------------------------------- home layout

SECTION_HEIGHTS = {          # design heights at comfortable density
    "greeting": 72.0, "quick_actions": 96.0, "recent_projects": 220.0,
    "templates": 180.0, "tools": 140.0, "assets": 160.0,
    "downloads": 120.0, "community": 200.0, "tips": 90.0,
}
FULL_SPAN = {"greeting", "recent_projects", "community"}


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px < self.x + self.w and \
            self.y <= py < self.y + self.h

    @property
    def centre(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h / 2)


def layout_home(config: HomeConfig, viewport_w: float,
                margin: float = 16.0, gap: float = 12.0
                ) -> dict[str, Rect]:
    """Solve section rectangles for a viewport width.

    Full-span sections take the whole row; the rest flow into
    ``config.columns`` columns (row height = tallest cell in the row).
    Compact density scales heights by 0.8.  Hidden sections get no
    rectangle.  This is the geometry layer the Group C model lacks.
    """
    if viewport_w <= 2 * margin:
        raise ValueError("viewport too narrow for margins")
    scale = 0.8 if config.density == "compact" else 1.0
    cols = max(1, min(4, config.columns))
    inner = viewport_w - 2 * margin
    col_w = (inner - gap * (cols - 1)) / cols
    rects: dict[str, Rect] = {}
    y = margin
    row: list[str] = []

    def flush_row() -> None:
        nonlocal y, row
        if not row:
            return
        h = max(SECTION_HEIGHTS.get(s, 120.0) for s in row) * scale
        for i, s in enumerate(row):
            rects[s] = Rect(margin + i * (col_w + gap), y, col_w, h)
        y += h + gap
        row = []

    for section in config.visible_sections():
        if section in FULL_SPAN or cols == 1:
            flush_row()
            h = SECTION_HEIGHTS.get(section, 120.0) * scale
            rects[section] = Rect(margin, y, inner, h)
            y += h + gap
        else:
            row.append(section)
            if len(row) == cols:
                flush_row()
    flush_row()
    return rects


def drop_target_index(config: HomeConfig, viewport_w: float,
                      dragged: str, px: float, py: float) -> int:
    """Index in ``section_order`` a drag ending at (px, py) lands on.

    Uses the solved layout: the drop index is the position of the first
    visible section whose centre is below/right of the drop point, so
    the host can call ``config.move_section(dragged, index)``.
    """
    rects = layout_home(config, viewport_w)
    visible = [s for s in config.visible_sections() if s != dragged]
    for i, section in enumerate(visible):
        cx, cy = rects[section].centre
        if py < cy - rects[section].h / 4 or \
                (abs(py - cy) <= rects[section].h / 2 and px < cx):
            return config.section_order.index(section)
    return len(config.section_order) - 1


# ------------------------------------------------------------ pack downloads

@dataclass
class PackFile:
    url: str
    filename: str
    sha256: str = ""
    total_bytes: int | None = None


@dataclass
class Pack:
    name: str
    item_ids: list[str] = field(default_factory=list)
    version: str = ""


class PackDownloader:
    """Pack layer over the Group C hash-verifying download queue.

    A pack (template bundle, asset set, model files) is installed only
    when *every* file reached COMPLETED — which in the underlying queue
    already means size + SHA-256 verified.  Partial packs report their
    aggregate progress and the exact files still missing/failed.
    """

    def __init__(self, queue: DownloadQueue | None = None):
        self.queue = queue or DownloadQueue()
        self.packs: dict[str, Pack] = {}

    def enqueue_pack(self, name: str, files: list[PackFile],
                     version: str = "", priority: int = 0) -> Pack:
        if name in self.packs:
            raise DownloadError(f"pack {name!r} already queued")
        if not files:
            raise DownloadError("pack needs at least one file")
        pack = Pack(name=name, version=version)
        try:
            for f in files:
                item = self.queue.enqueue(
                    f.url, filename=f.filename,
                    total_bytes=f.total_bytes,
                    expected_sha256=f.sha256, priority=priority,
                    dest_dir=f"packs/{name}", tags=[f"pack:{name}"])
                pack.item_ids.append(item.id)
        except Exception:
            for item_id in pack.item_ids:      # all-or-nothing enqueue
                self.queue.remove(item_id)
            raise
        self.packs[name] = pack
        return pack

    def pack_status(self, name: str) -> dict[str, Any]:
        pack = self.packs[name]
        items = [self.queue.get(i) for i in pack.item_ids]
        done = [i for i in items if i.state == DownloadState.COMPLETED]
        failed = [i for i in items if i.state == DownloadState.FAILED]
        total = sum(i.total_bytes or 0 for i in items)
        received = sum(i.received_bytes for i in items)
        return {
            "name": name, "version": pack.version,
            "installed": len(done) == len(items),
            "files_done": len(done), "files_total": len(items),
            "progress": (received / total) if total else
            (len(done) / len(items)),
            "failed": [{"filename": i.filename, "error": i.error}
                       for i in failed],
            "pending": [i.filename for i in items
                        if i.state not in (DownloadState.COMPLETED,
                                           DownloadState.FAILED)],
        }

    def verify_pack(self, name: str,
                    contents: dict[str, bytes]) -> dict[str, Any]:
        """Re-verify installed pack files against the manifest hashes.

        ``contents`` maps filename -> bytes as read back from storage;
        catches on-disk corruption after download.  Files without a
        manifest hash are checked by size only and reported as such.
        """
        pack = self.packs[name]
        problems, unchecked = [], []
        for item_id in pack.item_ids:
            item = self.queue.get(item_id)
            data = contents.get(item.filename)
            if data is None:
                problems.append(f"{item.filename}: missing on disk")
                continue
            if item.total_bytes is not None and \
                    len(data) != item.total_bytes:
                problems.append(f"{item.filename}: size {len(data)} != "
                                f"{item.total_bytes}")
            if item.expected_sha256:
                digest = hashlib.sha256(data).hexdigest()
                if digest != item.expected_sha256:
                    problems.append(f"{item.filename}: sha256 mismatch")
            else:
                unchecked.append(item.filename)
        return {"name": name, "ok": not problems,
                "problems": problems, "hash_unchecked": unchecked}

    def retry_failed(self, name: str) -> list[str]:
        retried = []
        for item_id in self.packs[name].item_ids:
            item = self.queue.get(item_id)
            if item.state == DownloadState.FAILED:
                self.queue.retry(item_id, reset=True)
                retried.append(item.filename)
        return retried
