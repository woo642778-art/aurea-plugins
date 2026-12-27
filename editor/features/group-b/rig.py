"""2D bone rig: hierarchy, FK, two-bone IK, FABRIK, skinning.

Original implementation. The base editor has bones only for imported
3D glTF models (media/Models.kt) plus puppet pins; there is no 2D rig
for shape/image layers. A rig here is a tree of bones in bind pose
(head/tail in rig space). Posing sets a local rotation (and optional
translation/scale) per bone relative to its parent; FK composes world
transforms, IK solves joint angles for a target, and skinning binds
arbitrary points (path knots, mesh vertices) to bones with
inverse-distance weights along bone segments.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from geom import Pt, add, dist, dot, length, normalize, rotate, sub

# 2D affine as (a, b, c, d, tx, ty): x' = a*x + c*y + tx,
#                                     y' = b*x + d*y + ty
Affine = tuple[float, float, float, float, float, float]
IDENTITY: Affine = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def affine_mul(m: Affine, n: Affine) -> Affine:
    """m after n (apply n first)."""
    a, b, c, d, tx, ty = m
    e, f, g, h, ux, uy = n
    return (a * e + c * f, b * e + d * f,
            a * g + c * h, b * g + d * h,
            a * ux + c * uy + tx, b * ux + d * uy + ty)


def affine_apply(m: Affine, p: Pt) -> Pt:
    a, b, c, d, tx, ty = m
    return (a * p[0] + c * p[1] + tx, b * p[0] + d * p[1] + ty)


def affine_invert(m: Affine) -> Affine:
    a, b, c, d, tx, ty = m
    det = a * d - b * c
    if abs(det) < 1e-12:
        raise ValueError("singular transform")
    ia, ib, ic, idd = d / det, -b / det, -c / det, a / det
    return (ia, ib, ic, idd, -(ia * tx + ic * ty), -(ib * tx + idd * ty))


def make_affine(origin: Pt, angle: float, scale: Pt = (1.0, 1.0)) -> Affine:
    c, s = math.cos(angle), math.sin(angle)
    return (c * scale[0], s * scale[0], -s * scale[1], c * scale[1],
            origin[0], origin[1])


@dataclass
class Bone:
    name: str
    head: Pt                      # bind-pose joint position, rig space
    tail: Pt                      # bind-pose end position, rig space
    parent: str | None = None
    angle_limit: tuple[float, float] | None = None  # local rotation range

    @property
    def length(self) -> float:
        return dist(self.head, self.tail)

    @property
    def bind_angle(self) -> float:
        d = sub(self.tail, self.head)
        return math.atan2(d[1], d[0])


@dataclass
class BonePose:
    angle: float = 0.0            # local rotation added to bind direction
    offset: Pt = (0.0, 0.0)       # local translation of the joint
    scale: Pt = (1.0, 1.0)


@dataclass
class Rig:
    bones: dict[str, Bone] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)   # parents first

    def add(self, bone: Bone) -> Bone:
        if bone.name in self.bones:
            raise ValueError(f"duplicate bone {bone.name!r}")
        if bone.parent is not None and bone.parent not in self.bones:
            raise ValueError(f"parent {bone.parent!r} not added yet")
        if bone.length < 1e-9:
            raise ValueError("bone has zero length")
        self.bones[bone.name] = bone
        self.order.append(bone.name)
        return bone

    def children(self, name: str) -> list[str]:
        return [n for n in self.order if self.bones[n].parent == name]

    def chain(self, root: str, tip: str) -> list[str]:
        """Bone names from root down to tip (inclusive)."""
        path = []
        cur: str | None = tip
        while cur is not None:
            path.append(cur)
            if cur == root:
                return list(reversed(path))
            cur = self.bones[cur].parent
        raise ValueError(f"{tip!r} is not under {root!r}")

    # -- forward kinematics -------------------------------------------
    def world_transforms(self, pose: dict[str, BonePose]
                         ) -> dict[str, Affine]:
        """World affine per bone: maps bind-pose rig space to posed
        space for points skinned rigidly to that bone.

        A bone's posed frame sits at its (posed) head joint with
        direction bind_angle + accumulated local rotations. Children
        attach at their bind head expressed in the parent's frame, so
        a child joint follows the parent exactly (no stretching of the
        parent segment beyond its own scale).
        """
        world: dict[str, Affine] = {}
        frame: dict[str, Affine] = {}   # posed head frame per bone
        for name in self.order:
            bone = self.bones[name]
            p = pose.get(name, BonePose())
            angle = _clamp_angle(p.angle, bone.angle_limit)
            if bone.parent is None:
                head = add(bone.head, p.offset)
                total = bone.bind_angle + angle
                parent_frame = IDENTITY
            else:
                parent = self.bones[bone.parent]
                parent_frame = frame[bone.parent]
                # bind head in parent frame: parent head is frame origin,
                # parent bind direction is frame x-axis.
                rel = rotate(sub(bone.head, parent.head),
                             -parent.bind_angle)
                head = affine_apply(parent_frame, add(rel, p.offset))
                total = _frame_angle(parent_frame) + \
                    (bone.bind_angle - parent.bind_angle) + angle
            frame[name] = make_affine(head, total, p.scale)
            # bind->posed: undo bind frame, apply posed frame
            bind_frame = make_affine(bone.head, bone.bind_angle)
            world[name] = affine_mul(frame[name],
                                     affine_invert(bind_frame))
        return world

    def joint_positions(self, pose: dict[str, BonePose]
                        ) -> dict[str, tuple[Pt, Pt]]:
        """Posed (head, tail) per bone."""
        world = self.world_transforms(pose)
        return {name: (affine_apply(world[name], self.bones[name].head),
                       affine_apply(world[name], self.bones[name].tail))
                for name in self.order}


def _frame_angle(m: Affine) -> float:
    return math.atan2(m[1], m[0])


def _clamp_angle(angle: float, limit: tuple[float, float] | None) -> float:
    if limit is None:
        return angle
    return min(max(angle, limit[0]), limit[1])


def wrap_angle(angle: float) -> float:
    return (angle + math.pi) % (2 * math.pi) - math.pi


# -- inverse kinematics ------------------------------------------------

def two_bone_ik(rig: Rig, root: str, mid: str, target: Pt,
                pose: dict[str, BonePose], bend: int = 1
                ) -> dict[str, BonePose]:
    """Solve local angles of `root` and its child `mid` so mid's tail
    reaches `target`. `bend` picks the elbow side (+1 / -1). Targets
    beyond reach clamp to full extension toward the target; targets
    closer than |L1-L2| clamp likewise. Angle limits are honoured by
    clamping (the tail then lands as close as the limits allow).
    Returns a new pose dict; other bones are copied unchanged.
    """
    if rig.bones[mid].parent != root:
        raise ValueError("mid must be a direct child of root")
    joints = rig.joint_positions(pose)
    origin = joints[root][0]
    l1 = dist(joints[root][0], joints[root][1])
    # mid segment length as posed (scale may differ from bind)
    l2 = dist(joints[mid][0], joints[mid][1])
    # offset of mid head from root tail in root frame (usually zero)
    to_target = sub(target, origin)
    reach = length(to_target)
    max_reach, min_reach = l1 + l2, abs(l1 - l2)
    clamped = min(max(reach, min_reach + 1e-9), max_reach - 1e-9) \
        if max_reach > min_reach else max_reach
    direction = normalize(to_target, (1.0, 0.0))
    # law of cosines: angle at root between target dir and segment 1
    cos_a = (l1 * l1 + clamped ** 2 - l2 * l2) / (2 * l1 * clamped) \
        if l1 > 0 and clamped > 0 else 1.0
    a = math.acos(min(max(cos_a, -1.0), 1.0))
    cos_b = (l1 * l1 + l2 * l2 - clamped ** 2) / (2 * l1 * l2) \
        if l1 > 0 and l2 > 0 else 1.0
    interior = math.acos(min(max(cos_b, -1.0), 1.0))
    # world directions of the two segments
    base = math.atan2(direction[1], direction[0])
    dir1 = base + bend * a
    dir2 = dir1 - bend * (math.pi - interior)
    # convert world directions back to local pose angles
    parent_angle = 0.0
    parent = rig.bones[root].parent
    if parent is not None:
        pj = rig.joint_positions(pose)[parent]
        parent_angle = math.atan2(*(sub(pj[1], pj[0])[::-1]))
        parent_bind = rig.bones[parent].bind_angle
        root_local = wrap_angle(dir1 - parent_angle -
                                (rig.bones[root].bind_angle - parent_bind))
    else:
        root_local = wrap_angle(dir1 - rig.bones[root].bind_angle)
    mid_local = wrap_angle(dir2 - dir1 -
                           (rig.bones[mid].bind_angle -
                            rig.bones[root].bind_angle))
    out = dict(pose)
    rp = out.get(root, BonePose())
    mp = out.get(mid, BonePose())
    out[root] = BonePose(_clamp_angle(root_local,
                                      rig.bones[root].angle_limit),
                         rp.offset, rp.scale)
    out[mid] = BonePose(_clamp_angle(mid_local,
                                     rig.bones[mid].angle_limit),
                        mp.offset, mp.scale)
    return out


def fabrik(rig: Rig, root: str, tip: str, target: Pt,
           pose: dict[str, BonePose], iterations: int = 32,
           tolerance: float = 1e-4) -> dict[str, BonePose]:
    """FABRIK for a chain of any length. Works on joint positions,
    then converts segment directions back to local angles. The chain
    must be connected head-to-tail in bind pose (standard rig)."""
    names = rig.chain(root, tip)
    joints = rig.joint_positions(pose)
    pts = [joints[names[0]][0]] + [joints[n][1] for n in names]
    seg = [dist(pts[i], pts[i + 1]) for i in range(len(names))]
    total = sum(seg)
    origin = pts[0]
    if dist(origin, target) >= total:
        direction = normalize(sub(target, origin), (1.0, 0.0))
        pts = [origin]
        for s in seg:
            pts.append(add(pts[-1], (direction[0] * s, direction[1] * s)))
    else:
        for _ in range(iterations):
            pts[-1] = target
            for i in range(len(pts) - 2, -1, -1):
                d = normalize(sub(pts[i], pts[i + 1]), (1.0, 0.0))
                pts[i] = add(pts[i + 1], (d[0] * seg[i], d[1] * seg[i]))
            pts[0] = origin
            for i in range(len(pts) - 1):
                d = normalize(sub(pts[i + 1], pts[i]), (1.0, 0.0))
                pts[i + 1] = add(pts[i], (d[0] * seg[i], d[1] * seg[i]))
            if dist(pts[-1], target) < tolerance:
                break
    out = dict(pose)
    parent_dir: float | None = None
    parent_bind: float | None = None
    if rig.bones[root].parent is not None:
        pj = joints[rig.bones[root].parent]
        parent_dir = math.atan2(*(sub(pj[1], pj[0])[::-1]))
        parent_bind = rig.bones[rig.bones[root].parent].bind_angle
    for i, name in enumerate(names):
        direction = math.atan2(*(sub(pts[i + 1], pts[i])[::-1]))
        bone = rig.bones[name]
        if parent_dir is None:
            local = wrap_angle(direction - bone.bind_angle)
        else:
            local = wrap_angle(direction - parent_dir -
                               (bone.bind_angle - parent_bind))
        old = out.get(name, BonePose())
        out[name] = BonePose(_clamp_angle(local, bone.angle_limit),
                             old.offset, old.scale)
        parent_dir, parent_bind = direction, bone.bind_angle
    return out


# -- skinning ----------------------------------------------------------

def _segment_distance(p: Pt, a: Pt, b: Pt) -> float:
    ab = sub(b, a)
    denom = dot(ab, ab)
    t = 0.0 if denom < 1e-12 else min(max(dot(sub(p, a), ab) / denom,
                                           0.0), 1.0)
    return dist(p, add(a, (ab[0] * t, ab[1] * t)))


def auto_weights(rig: Rig, points: list[Pt], power: float = 2.0,
                 max_influences: int = 4,
                 falloff: float = 0.0) -> list[list[tuple[str, float]]]:
    """Inverse-distance weights to bone segments. `falloff` adds a
    soft radius: weight = 1 / (d + falloff)^power, so points sitting
    on a bone do not capture everything. Weights are normalised."""
    out = []
    for p in points:
        scored = []
        for name in rig.order:
            bone = rig.bones[name]
            d = _segment_distance(p, bone.head, bone.tail)
            scored.append((name, 1.0 / (d + falloff + 1e-6) ** power))
        scored.sort(key=lambda kv: -kv[1])
        kept = scored[:max_influences]
        total = sum(w for _, w in kept)
        out.append([(name, w / total) for name, w in kept])
    return out


def skin_points(rig: Rig, points: list[Pt],
                weights: list[list[tuple[str, float]]],
                pose: dict[str, BonePose]) -> list[Pt]:
    """Linear blend skinning of bind-pose points under `pose`."""
    world = rig.world_transforms(pose)
    out = []
    for p, influences in zip(points, weights):
        acc = (0.0, 0.0)
        for name, w in influences:
            q = affine_apply(world[name], p)
            acc = (acc[0] + q[0] * w, acc[1] + q[1] * w)
        out.append(acc)
    return out
