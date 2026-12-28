#!/usr/bin/env python3
"""Golden vectors for patch 0020 (NodeVideo core Kotlin port).

Runs the Python original (apps/nodevideo.py) only; writes
editor/verify/golden_nodevideo.json with full double precision.

Scope of the port: CurveKey/CurveTrack/simplify_samples (keyframe
curve editor data) and AudioMapping/MAPPING_PRESETS (live
audio-reactive parameter mapping).  The effect-node graph
(EffectGraph/effect_types and the frame ops) stays Python-only: the
host has no node-graph entry point for it yet.

Re-run:  python3 editor/tools/gen_golden_nodevideo.py
"""
import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from apps.nodevideo import (  # noqa: E402
    MAPPING_PRESETS, AudioMapping, CurveKey, CurveTrack, simplify_samples,
)


def key_dict(k):
    return {"time": k.time, "value": k.value, "mode": k.mode,
            "tangent_in": list(k.tangent_in) if k.tangent_in else None,
            "tangent_out": list(k.tangent_out) if k.tangent_out else None}


def track_case(name, keys, probes, bake=None):
    track = CurveTrack([CurveKey(**k) for k in keys])
    case = {"name": name, "keys": [key_dict(k) for k in track.keys],
            "probes": probes,
            "values": [track.value_at(t) for t in probes],
            "bounds": list(track.bounds())}
    if bake:
        case["bake"] = {"start": bake[0], "end": bake[1], "fps": bake[2],
                        "samples": [list(s) for s in track.bake(*bake)]}
    return case


def mapping_case(name, mapping, frames, dt=1 / 30):
    m = copy.deepcopy(mapping)
    m.reset()
    return {
        "name": name,
        "params": {"band_lo": m.band_lo, "band_hi": m.band_hi,
                   "gate": m.gate, "attack": m.attack,
                   "release": m.release, "exponent": m.exponent,
                   "out_min": m.out_min, "out_max": m.out_max,
                   "invert": m.invert},
        "dt": dt, "frames": frames,
        "outputs": [m.update(list(f), dt) for f in frames],
    }


def band_frame(level, lo=0, hi=32, base=0.0):
    frame = [base] * 32
    for i in range(lo, min(hi, 32)):
        frame[i] = level
    return frame


def main():
    probes = [-0.5, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 2.9, 3.0, 3.5]
    curve_tracks = [
        track_case("auto", [
            {"time": 0.0, "value": 0.0}, {"time": 1.0, "value": 1.0},
            {"time": 2.0, "value": 0.5}, {"time": 3.0, "value": 2.0},
        ], probes, bake=(0.0, 3.0, 4.0)),
        track_case("linear", [
            {"time": 0.0, "value": 0.0, "mode": "linear"},
            {"time": 1.0, "value": 2.0, "mode": "linear"},
            {"time": 3.0, "value": -1.0, "mode": "linear"},
        ], probes),
        track_case("hold", [
            {"time": 0.0, "value": 0.25, "mode": "hold"},
            {"time": 1.0, "value": 0.75, "mode": "hold"},
            {"time": 2.0, "value": 0.5},
        ], probes),
        track_case("broken", [
            {"time": 0.0, "value": 0.0, "mode": "broken",
             "tangent_out": (0.5, 1.5)},
            {"time": 1.0, "value": 1.0, "mode": "broken",
             "tangent_in": (-0.25, -0.5), "tangent_out": (0.4, -0.8)},
            {"time": 2.0, "value": 0.0, "mode": "broken",
             "tangent_in": (-0.5, 1.0)},
        ], probes),
        track_case("single", [{"time": 1.5, "value": 0.7}], probes),
        track_case("empty", [], probes),
    ]

    # Editing operations, recorded as resulting key lists + probes.
    edits = []
    track = CurveTrack([CurveKey(0.0, 0.0), CurveKey(2.0, 1.0)])
    inserted = track.insert(1.0)  # value sampled from the curve
    edits.append({"op": "insert_sampled", "inserted_value": inserted.value,
                  "keys": [key_dict(k) for k in track.keys],
                  "probes": probes,
                  "values": [track.value_at(t) for t in probes]})
    track.insert(1.0, 0.3)  # existing key: value replaced
    edits.append({"op": "insert_existing",
                  "keys": [key_dict(k) for k in track.keys]})
    track.move(1.0, 1.25, 0.9)
    edits.append({"op": "move", "keys": [key_dict(k) for k in track.keys],
                  "probes": probes,
                  "values": [track.value_at(t) for t in probes]})
    edits.append({"op": "delete_hit", "result": track.delete(1.25),
                  "keys": [key_dict(k) for k in track.keys]})
    edits.append({"op": "delete_miss", "result": track.delete(9.0),
                  "keys": [key_dict(k) for k in track.keys]})

    track = CurveTrack([CurveKey(0.0, 0.0), CurveKey(1.0, 1.0),
                        CurveKey(2.0, 0.0)])
    track.set_tangent(1.0, "out", 0.5, 0.25)  # auto -> broken
    edits.append({"op": "set_tangent_auto_to_broken",
                  "keys": [key_dict(k) for k in track.keys],
                  "probes": probes,
                  "values": [track.value_at(t) for t in probes]})
    track.set_mode(1.0, "continuous")
    track.set_tangent(1.0, "in", -0.5, -0.5)  # mirrors out handle slope
    edits.append({"op": "set_tangent_continuous_mirror",
                  "keys": [key_dict(k) for k in track.keys]})
    track.set_mode(1.0, "auto")  # clears handles
    edits.append({"op": "set_mode_auto_clears",
                  "keys": [key_dict(k) for k in track.keys]})

    # Serialisation round trip.
    source = CurveTrack([
        CurveKey(0.0, 0.0, tangent_out=(0.5, 1.0), mode="broken"),
        CurveKey(1.0, 2.0, mode="hold"),
        CurveKey(2.5, -1.0, tangent_in=(-0.5, 0.5), mode="continuous"),
    ])
    restored = CurveTrack.from_dict(source.to_dict())
    serial = {"dict": source.to_dict(),
              "probes": probes,
              "values": [restored.value_at(t) for t in probes]}

    # RDP simplification.
    sine = [(i / 20.0, math.sin(i / 20.0 * math.pi * 2)) for i in range(41)]
    ramp = [(i / 10.0, i / 10.0) for i in range(11)]
    simplify = []
    for name, samples, tol in [
            ("sine_0.01", sine, 0.01), ("sine_0.1", sine, 0.1),
            ("sine_0.5", sine, 0.5), ("ramp_0.01", ramp, 0.01),
            ("two_points", sine[:2], 0.1), ("zero_tol", sine[:5], 0.0)]:
        out = simplify_samples(list(samples), tol)
        simplify.append({"name": name, "samples": [list(s) for s in samples],
                         "tolerance": tol,
                         "keys": [key_dict(k) for k in out.keys]})

    # Audio-reactive mapping: quiet -> loud -> quiet, band-localised.
    frames = [band_frame(0.0), band_frame(0.02), band_frame(0.4, 0, 4),
              band_frame(0.9, 0, 4), band_frame(0.85, 0, 4),
              band_frame(0.1, 0, 4), band_frame(0.0),
              band_frame(1.0, 0, 32), band_frame(0.0)]
    mappings = [mapping_case("default", AudioMapping(), frames)]
    for name, preset in MAPPING_PRESETS.items():
        pframes = [band_frame(0.0), band_frame(0.6, preset.band_lo,
                                               preset.band_hi),
                   band_frame(0.95, preset.band_lo, preset.band_hi),
                   band_frame(0.3, preset.band_lo, preset.band_hi),
                   band_frame(0.0), band_frame(0.0)]
        mappings.append(mapping_case(name, preset, pframes))
    mappings.append(mapping_case(
        "invert_exponent",
        AudioMapping(2, 6, gate=0.1, attack=0.4, release=0.2,
                     exponent=2.0, out_min=-5.0, out_max=5.0, invert=True),
        frames))
    mappings.append(mapping_case(
        "clamped_bands", AudioMapping(30, 99), frames))
    mappings.append(mapping_case(
        "empty_bands", AudioMapping(), [[], [0.5], []]))

    band_energy = []
    for lo, hi, bands in [(0, 4, [0.5] * 32), (4, 12, [0.25] * 32),
                          (30, 99, [1.0] * 32), (0, 4, []),
                          (0, 4, [2.0, -1.0, 0.5, 0.5]),
                          (5, 5, [0.5] * 32), (-3, 2, [0.5] * 32)]:
        m = AudioMapping(lo, hi)
        band_energy.append({"band_lo": lo, "band_hi": hi, "bands": bands,
                            "expected": m.band_energy(list(bands))})

    golden = {"source": "apps/nodevideo.py",
              "curve_tracks": curve_tracks, "curve_edits": edits,
              "curve_serial": serial, "simplify": simplify,
              "mappings": mappings, "band_energy": band_energy}

    out_path = ROOT / "verify" / "golden_nodevideo.json"
    out_path.write_text(json.dumps(golden, indent=1) + "\n",
                        encoding="utf-8")

    def count(o):
        if isinstance(o, dict):
            return sum(count(v) for v in o.values())
        if isinstance(o, list):
            return sum(count(v) for v in o)
        if isinstance(o, (int, float)) and not isinstance(o, bool):
            return 1
        return 0

    print(f"wrote {out_path} ({count(golden)} numeric values)")


if __name__ == "__main__":
    main()
