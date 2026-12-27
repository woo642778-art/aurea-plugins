"""Character animator: pose library, blending, mirroring, baking.

Original implementation. A pose is a named set of per-bone local
transforms (see rig.BonePose) over a rig, stored as JSON so it can
live in a project file or be shared between projects. Features:

* capture / apply, partial poses (only listed bones),
* blend two poses (shortest-arc angle interpolation),
* additive pose layering (delta over a base pose, weighted),
* mirror a pose across a vertical axis with left/right name swapping,
* pose-to-pose baking: sample a timed sequence of poses with easing
  into per-bone keyframe lists the host timeline can consume.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field

from morph import ease
from rig import BonePose, Rig, wrap_angle

PoseData = dict[str, BonePose]


@dataclass
class Pose:
    name: str
    bones: PoseData = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps({
            "name": self.name,
            "bones": {name: {"angle": p.angle,
                             "offset": list(p.offset),
                             "scale": list(p.scale)}
                      for name, p in sorted(self.bones.items())},
        }, indent=1, sort_keys=True)

    @staticmethod
    def from_json(text: str) -> "Pose":
        raw = json.loads(text)
        bones = {}
        for name, p in raw.get("bones", {}).items():
            offset = p.get("offset", [0.0, 0.0])
            scale = p.get("scale", [1.0, 1.0])
            bones[name] = BonePose(float(p.get("angle", 0.0)),
                                   (float(offset[0]), float(offset[1])),
                                   (float(scale[0]), float(scale[1])))
        return Pose(str(raw.get("name", "pose")), bones)


class PoseLibrary:
    """Named poses for one rig; names unique, overwrite is explicit."""

    def __init__(self, rig: Rig):
        self.rig = rig
        self.poses: dict[str, Pose] = {}

    def capture(self, name: str, current: PoseData,
                only: list[str] | None = None) -> Pose:
        names = only if only is not None else list(current)
        bones = {}
        for bone_name in names:
            if bone_name not in self.rig.bones:
                raise ValueError(f"unknown bone {bone_name!r}")
            p = current.get(bone_name, BonePose())
            bones[bone_name] = BonePose(p.angle, p.offset, p.scale)
        pose = Pose(name, bones)
        self.poses[name] = pose
        return pose

    def apply(self, name: str, current: PoseData,
              weight: float = 1.0) -> PoseData:
        """Blend the stored pose over `current` by weight (1 = full)."""
        pose = self.poses[name]
        return blend(current, pose.bones, weight)

    def names(self) -> list[str]:
        return sorted(self.poses)

    def to_json(self) -> str:
        return json.dumps([json.loads(p.to_json())
                           for p in (self.poses[n] for n in self.names())],
                          indent=1)

    @staticmethod
    def from_json(rig: Rig, text: str) -> "PoseLibrary":
        lib = PoseLibrary(rig)
        for entry in json.loads(text):
            pose = Pose.from_json(json.dumps(entry))
            lib.poses[pose.name] = pose
        return lib


def _blend_bone(a: BonePose, b: BonePose, t: float) -> BonePose:
    angle = a.angle + wrap_angle(b.angle - a.angle) * t
    offset = (a.offset[0] + (b.offset[0] - a.offset[0]) * t,
              a.offset[1] + (b.offset[1] - a.offset[1]) * t)
    # scale blends geometrically so 0.5 -> 2 passes through 1
    def geo(x: float, y: float) -> float:
        if x <= 0 or y <= 0:
            return x + (y - x) * t
        return math.exp(math.log(x) + (math.log(y) - math.log(x)) * t)
    return BonePose(angle, offset,
                    (geo(a.scale[0], b.scale[0]),
                     geo(a.scale[1], b.scale[1])))


def blend(a: PoseData, b: PoseData, t: float) -> PoseData:
    """Blend pose b over pose a. Bones only in a stay; bones only in b
    blend in from identity."""
    t = min(max(t, 0.0), 1.0)
    out = dict(a)
    for name, bp in b.items():
        out[name] = _blend_bone(a.get(name, BonePose()), bp, t)
    return out


def additive(base: PoseData, delta: PoseData, weight: float = 1.0
             ) -> PoseData:
    """Layer a delta pose (angles/offsets add, scales multiply)."""
    out = dict(base)
    for name, dp in delta.items():
        bp = out.get(name, BonePose())
        out[name] = BonePose(
            bp.angle + dp.angle * weight,
            (bp.offset[0] + dp.offset[0] * weight,
             bp.offset[1] + dp.offset[1] * weight),
            (bp.scale[0] * (1 + (dp.scale[0] - 1) * weight),
             bp.scale[1] * (1 + (dp.scale[1] - 1) * weight)))
    return out


_LEFT_RIGHT = [
    (re.compile(r"(?i)\bleft\b"), "right"),
    (re.compile(r"(?i)\bright\b"), "left"),
    (re.compile(r"(?i)(^|[._\- ])l($|[._\- ])"), r"\1r\2"),
    (re.compile(r"(?i)(^|[._\- ])r($|[._\- ])"), r"\1l\2"),
    (re.compile(r"(?i)\.l$"), ".r"),
    (re.compile(r"(?i)\.r$"), ".l"),
    (re.compile(r"(?i)_l$"), "_r"),
    (re.compile(r"(?i)_r$"), "_l"),
]


def mirror_name(name: str) -> str:
    for pattern, replacement in _LEFT_RIGHT:
        match = pattern.search(name)
        if match:
            def swap(m: re.Match) -> str:
                text = m.expand(replacement)
                # keep the marker's capitalisation: upper.L -> upper.R,
                # Left arm -> Right arm
                marker = next((c for c in m.group(0) if c.isalpha()), "")
                if marker.isupper():
                    # capitalise the first letter of the swapped marker,
                    # which may sit after a separator group
                    for i, c in enumerate(text):
                        if c.isalpha():
                            return text[:i] + c.upper() + text[i + 1:]
                return text
            return pattern.sub(swap, name, count=1)
    return name


def mirror_pose(pose: PoseData, axis_x: float = 0.0) -> PoseData:
    """Mirror across a vertical axis: left/right bones swap, angles and
    x-offsets negate. `axis_x` is unused for local angles (kept for
    rigs whose root offset is absolute); root x-offset mirrors about
    it when the bone has no parent marker in the name... in practice
    callers pass root offsets already relative, so axis only shifts
    offsets of bones literally named 'root'/'hips'."""
    out: PoseData = {}
    for name, p in pose.items():
        offset_x = -p.offset[0]
        if name.lower() in ("root", "hips", "pelvis"):
            offset_x = 2 * axis_x - p.offset[0]
        out[mirror_name(name)] = BonePose(-p.angle,
                                          (offset_x, p.offset[1]),
                                          p.scale)
    return out


def bake_sequence(sequence: list[tuple[float, PoseData]],
                  times: list[float], easing: str = "smooth"
                  ) -> dict[str, list[tuple[float, BonePose]]]:
    """Sample a pose-to-pose sequence at `times` (seconds, same clock
    as sequence keys). Returns per-bone (time, BonePose) keyframes.
    Before the first / after the last key the end poses hold."""
    if not sequence:
        raise ValueError("empty sequence")
    keys = sorted(sequence, key=lambda kv: kv[0])
    bones = sorted({name for _, pose in keys for name in pose})
    sampled: dict[str, list[tuple[float, BonePose]]] = {b: []
                                                        for b in bones}
    for time in times:
        if time <= keys[0][0]:
            pose = keys[0][1]
        elif time >= keys[-1][0]:
            pose = keys[-1][1]
        else:
            pose = keys[-1][1]
            for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
                if t0 <= time <= t1:
                    local = 0.0 if t1 == t0 else (time - t0) / (t1 - t0)
                    pose = blend(p0, p1, ease(easing, local))
                    break
        for name in bones:
            sampled[name].append((time, pose.get(name, BonePose())))
    return sampled
