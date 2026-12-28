#!/usr/bin/env python3
"""Golden vectors for patch 0023 (Maki pose cycles + Nova despill).

Runs the Python originals (apps/maki.py, apps/nova.py) only; writes
editor/verify/golden_maki_nova.json with full double precision.

Scope of the port (host entry points that actually exist):
* Maki: easings, PartTransform.lerp, Pose.blend, PoseTrack.pose_at /
  bake, gait_cycle, idle_cycle.  Baked into a sprite layer's
  location/scale keyframes from the Sprite Controller panel.
  CharacterRig FK, Pose.mirrored, AE import, home layout and the pack
  downloader stay Python-only (no host part-rig / home-section /
  pack-queue entry point).
* Nova: despill (the one mask post-process the host cut-out path
  lacks; feather/morph already exist there as MatteEdge softness/grow
  with a distance-field implementation).  ML planning, the classical
  backend and the template generator stay Python-only (native tiling,
  host slow-mo planning, no Scene mapping for generated templates).

Re-run:  python3 editor/tools/gen_golden_maki_nova.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from apps import maki, nova  # noqa: E402


def transform_dict(t):
    return {"dx": t.dx, "dy": t.dy, "rotation": t.rotation,
            "scale_x": t.scale_x, "scale_y": t.scale_y,
            "opacity": t.opacity, "flip_x": t.flip_x}


def pose_dict(p):
    return {k: transform_dict(v) for k, v in sorted(p.parts.items())}


def main():
    a = maki.PartTransform(dx=10.0, dy=-4.0, rotation=350.0,
                           scale_x=0.5, scale_y=2.0, opacity=0.8)
    b = maki.PartTransform(dx=-6.0, dy=8.0, rotation=10.0,
                           scale_x=2.0, scale_y=0.25, opacity=0.2,
                           flip_x=True)
    neg = maki.PartTransform(scale_x=-1.0, scale_y=0.0)
    lerp_cases = [
        {"a": transform_dict(a), "b": transform_dict(b), "u": u,
         "expected": transform_dict(a.lerp(b, u))}
        for u in (0.0, 0.25, 0.5, 0.75, 1.0)]
    lerp_cases.append(
        {"a": transform_dict(neg), "b": transform_dict(b), "u": 0.3,
         "expected": transform_dict(neg.lerp(b, 0.3))})

    track = maki.PoseTrack([
        maki.PoseKey(0.0, maki.Pose("rest", {
            "arm_l": maki.PartTransform(rotation=-20.0)}),
            easing="ease_in_out"),
        maki.PoseKey(0.4, maki.Pose("raise", {
            "arm_l": maki.PartTransform(rotation=60.0, dy=-5.0),
            "head": maki.PartTransform(rotation=15.0)}),
            easing="hold"),
        maki.PoseKey(0.8, maki.Pose("rest2", {
            "arm_l": maki.PartTransform(rotation=-20.0)}),
            easing="linear"),
    ], loop=True)
    track_times = [-0.1, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.6, 2.2]

    gait = maki.gait_cycle({"leg_l": 0.0, "leg_r": 0.5,
                            "arm_l": 0.5, "arm_r": 0.0})
    gait_times = [0.0, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0]
    idle = maki.idle_cycle(["torso", "head"])
    idle_times = [0.0, 0.6, 1.2, 1.8, 2.4, 3.0]

    frame = [[(0.2, 0.9, 0.3, 1.0), (0.8, 0.7, 0.6, 0.5),
              (0.1, 0.2, 0.95, 0.25)],
             [(0.5, 0.5, 0.5, 0.0), (1.0, 0.0, 0.0, 0.75),
              (0.33, 0.66, 0.99, 1.0)]]
    alpha = [[1.0, 0.5, 0.25], [0.0, 0.75, 1.0]]
    despill_cases = [
        {"frame": [[list(px) for px in row] for row in frame],
         "alpha": alpha, "strength": s,
         "expected": [[list(px) for px in row]
                      for row in nova.despill(frame, alpha, s)]}
        for s in (0.0, 0.5, 1.0)]

    golden = {
        "source": ["apps/maki.py", "apps/nova.py"],
        "easings": [{"name": name, "u": u,
                     "expected": maki.EASINGS[name](u)}
                    for name in ("linear", "ease_in", "ease_out",
                                 "ease_in_out", "ease_out_back", "hold")
                    for u in (0.0, 0.3, 0.5, 0.9, 1.0)],
        "transform_lerp": lerp_cases,
        "pose_track": {
            "times": track_times,
            "expected": [pose_dict(track.pose_at(t))
                         for t in track_times],
            "bake_fps": 10.0,
            "bake": [[t, pose_dict(p)] for t, p in track.bake(10.0)],
        },
        "gait": {
            "times": gait_times,
            "expected": [pose_dict(gait.pose_at(t)) for t in gait_times],
        },
        "idle": {
            "times": idle_times,
            "expected": [pose_dict(idle.pose_at(t)) for t in idle_times],
        },
        "despill": despill_cases,
    }
    out = ROOT / "verify" / "golden_maki_nova.json"
    out.write_text(json.dumps(golden, indent=1) + "\n",
                   encoding="utf-8")
    scalars = json.dumps(golden).count(".")
    print(f"wrote {out} ({out.stat().st_size} bytes, ~{scalars} floats)")


if __name__ == "__main__":
    main()
