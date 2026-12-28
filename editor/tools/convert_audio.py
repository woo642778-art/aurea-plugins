#!/usr/bin/env python3
"""Converter: AUREA audio plugins -> editor audio graph JSON (batch 8).

Added 2026-12-27 (aurea-plugins editor). Reads the 115 kind=audio
plugin folders (plugin.json with an "audio" node graph) and emits one
JSON per plugin into editor/converted-audio/: parameters and presets
preserved verbatim (id/order/defaults/preset sets verified), the DSP
node graph rewritten to the editor format (explicit inputs list +
controls bindings) that host/patches/0007-audio-dsp.patch executes and
tools/audio_dsp.py references.

Honesty note: the source graphs are built from 11 node types
(input/gain/mix/eq/highpass/lowpass/compressor/limiter/delay/allpass/
convolution) even for effects whose originals are ML or offline
(denoise, demix, auto-tune, backwards...). The converter therefore
classifies every plugin by family and records in x-audio.status how
faithfully the graph can represent the original:
  reference     graph nodes genuinely implement the effect class
  approximation classical stand-in, audible difference from original
  ml-required   original is a learned model and no classical
                stand-in is honest (slice 0033: only RX Connect,
                a bridge to the external app); graph is a placeholder
Slice 0033: 29 of the 30 former ml-required effects get an explicit
"restore" node (classical STFT restoration, tools/classical_restore.py,
host ClassicalRestoreStage) inserted after the input node, amount
bound to the plugin's own amount parameter, and status
"approximation".  Node/param/preset ids are otherwise preserved.
  offline-only  needs clip-level processing (reverse, time stretch)
  generator     synthesises audio, no input processing
Nothing is silently upgraded: status is data, not marketing.

Usage: convert_audio.py [--root DIR] [--out DIR] [--check]
  --check additionally renders every graph at defaults through
  audio_dsp.run_graph (0.5 s sine+noise) and reports finite/peak/RMS
  plus a neutralised-identity probe.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# ------------------------------------------------------------- classify
# (family, status, keyword regex on the English name, note)
RULES = [
    ("denoise-ml", "ml-required", r"room tone",
     "learned separation/restoration; graph is a placeholder"),
    ("generator", "generator", r"\btone\b",
     "synthesises a tone; graph cannot generate, host tone node needed"),
    ("offline", "offline-only", r"backwards|stretch and pitch",
     "clip-level reverse/time-stretch; realtime graph cannot do it"),
    ("pitch", "approximation", r"pitch|voice deepener|auto-tune",
     "granular pitch stand-in; auto-tune needs pitch tracking + correction"),
    ("denoise-ml", "ml-required",
     r"denoise|de-noise|noise ?remover|noise reduction|adaptive noise|clarity|ns1|"
     r"rustle|traffic|wind ?remover|audio ?denoise|studio sound|"
     r"dialogue isolate|voice isolation|dialogue separator|demix|xtrax|"
     r"\bidc\b|music remixer|spectral repair|rx connect|breath|mouth|"
     r"room tone|echo ?remover|de-reverb|dereverb|reverb remover",
     "learned separation/restoration; graph is a placeholder"),
    ("restoration", "approximation",
     r"click remover|de-click|deesser|de-esser|dehummer|de-hummer|de-hum",
     "classical notch/band dynamics stand-in"),
    ("eq-filter", "reference",
     r"equalizer|parametric eq|bass & treble|high-low|bandpass|highpass|"
     r"lowpass|notch|fft filter|scientific filter|lfe|fairlight eq",
     "biquad EQ/filter graph"),
    ("dynamics", "reference",
     r"compressor|limiter|dynamics|gate|expander|ducker|soft clipper|waves l2|"
     r"levelmatic|dialogue leveler|vocal rider|loudness",
     "envelope dynamics graph (leveler/rider are slow-AGC approximations)"),
    ("delay-reverb", "reference",
     r"delay|echo|reverb",
     "feedback delay / allpass-diffusion graph; convolution IR synthetic"),
    ("modulation", "approximation",
     r"flange|chorus|phaser|modulator|modulation",
     "graph approximates with delay/allpass taps; host has chorus/flanger/phaser nodes"),
    ("distortion", "approximation", r"distortion|guitar",
     "waveshaper stand-in; amp modelling not represented"),
    ("channel", "reference",
     r"amplify|balance|channel volume|mute|swap|depanner|stereo|mixer",
     "gain/channel graph"),
    ("channel-strip", "approximation",
     r"mastering|vocal enhancer|dialogue processor|vocal channel|jack audio",
     "multi-stage EQ+dynamics chain approximation"),
]
FALLBACK = ("other", "approximation", "unclassified; graph as-is")


def classify(name):
    low = name.lower()
    for family, status, pattern, note in RULES:
        if re.search(pattern, low):
            return family, status, note
    return FALLBACK


# -------------------------------------------------------------- convert
def discover(root):
    folders = []
    for base in ("plugins", "claude-src"):
        for p in sorted((root / base).rglob("plugin.json")):
            if any(part.startswith("_excluded") for part in p.parts):
                continue
            folders.append(p.parent)
    return folders


def convert(manifest, folder_rel):
    name = manifest["name"]
    name_en = name["en"] if isinstance(name, dict) else name
    family, status, note = classify(name_en)
    src = manifest["audio"]
    from classical_restore import RESTORE_MAP, LATENCY
    restore = RESTORE_MAP.get(manifest["id"])
    latency_frames = 0
    nodes = []
    for n in src["nodes"]:
        controls = {}
        inputs = []
        for key, value in n.items():
            if key in ("id", "type"):
                continue
            if key == "input":
                inputs = [value]
            elif key == "inputs":
                inputs = list(value)
            elif key == "impulse":
                pass  # carried as node["impulse"] below, not a control
            else:
                controls[key] = value
        node = {"id": n["id"], "type": n["type"], "inputs": inputs,
                "controls": controls}
        if "impulse" in n:
            node["impulse"] = n["impulse"]
        nodes.append(node)
    # Tail estimate from default delay/allpass times (host keeps a 10 s
    # tail like FxRack; this is the declared minimum worth rendering).
    defaults = {p["id"]: p.get("default") for p in manifest["params"]}

    def ev(binding):
        if isinstance(binding, dict):
            v = defaults.get(binding["param"], 0) or 0
            if isinstance(v, bool):
                v = 1.0 if v else 0.0
            return float(v) * binding.get("scale", 1.0) + binding.get("offset", 0.0)
        return float(binding)

    tail_ms = 0.0
    for n in nodes:
        if n["type"] in ("delay", "allpass", "convolution"):
            t = ev(n["controls"].get("timeMs", 0))
            fb = abs(ev(n["controls"].get("feedback", 0)))
            # time for feedback decay to -60 dB, capped at host tail
            decay = t * (math_log60(fb)) if 0 < fb < 1 else t
            tail_ms = max(tail_ms, min(decay, 10000.0))
    if restore is not None:
        mode, amount_param = restore
        input_ids = [n["id"] for n in nodes if n["type"] == "input"]
        if input_ids:
            src_id = input_ids[0]
            restore_node = {
                "id": "restore", "type": "restore", "mode": mode,
                "inputs": [src_id],
                "controls": {"amount": {"param": amount_param,
                                        "scale": 0.01}},
            }
            for n in nodes:
                if n["id"] != src_id:
                    n["inputs"] = ["restore" if i == src_id else i
                                   for i in n["inputs"]]
            at = [n["id"] for n in nodes].index(src_id) + 1
            nodes.insert(at, restore_node)
            status = "approximation"
            note = (f"classical {mode} restoration node (slice 0033, "
                    "STFT spectral processing, not a learned model); "
                    "EQ/dynamics chain retained after it")
            latency_frames = LATENCY
    bound = set()

    def walk(v):
        if isinstance(v, dict):
            if "param" in v:
                bound.add(v["param"])
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(src)
    unbound = [p["id"] for p in manifest["params"] if p["id"] not in bound]
    effect = {
        "id": manifest["id"],
        "name": manifest["name"],
        "description": manifest.get("description"),
        "category": manifest.get("category"),
        "kind": "audio",
        "version": manifest.get("version"),
        "author": manifest.get("author"),
        "params": manifest["params"],
        "presets": manifest["presets"],
        "audio": {
            "sampleRate": "host",
            "channels": 2,
            "latencyFrames": latency_frames,
            "tailMs": round(tail_ms, 1),
            "nodes": nodes,
            "output": src["output"],
            "spectrumTap": {"node": src["output"], "bands": 64,
                            "fminHz": 20, "fmaxHz": 20000},
        },
        "x-audio": {
            "source": folder_rel,
            "family": family,
            "status": status,
            "note": note,
            "nodeTypes": dict(collections.Counter(n["type"] for n in nodes)),
            "unboundParams": unbound,
        },
    }
    if "impulses" in src:
        effect["audio"]["impulses"] = src["impulses"]
        effect["x-audio"]["impulseNote"] = (
            "declared impulse file is not present in the source folder; "
            "host synthesises a decaying-noise IR (audio_dsp.synth_impulse)")
    return effect


def math_log60(fb):
    import math
    return min(60.0 / max(1e-6, -20 * math.log10(fb)), 200.0)


def verify(manifest, effect):
    problems = []
    if effect["id"] != manifest["id"]:
        problems.append("id changed")
    sp, ep = manifest["params"], effect["params"]
    if [p["id"] for p in sp] != [p["id"] for p in ep]:
        problems.append("param id order changed")
    for a, b in zip(sp, ep):
        if a.get("default") != b.get("default") or a.get("type") != b.get("type"):
            problems.append(f"param changed: {a['id']}")
        if a.get("options") != b.get("options"):
            problems.append(f"enum options changed: {a['id']}")
    if [p["id"] for p in manifest["presets"]] != \
            [p["id"] for p in effect["presets"]]:
        problems.append("preset id order changed")
    for a, b in zip(manifest["presets"], effect["presets"]):
        if a.get("set") != b.get("set"):
            problems.append(f"preset set changed: {a['id']}")
    src_nodes = manifest["audio"]["nodes"]
    dst_nodes = effect["audio"]["nodes"]
    # Slice 0033 inserts one "restore" node after the input node for
    # mapped plugins; every source node must otherwise survive in order.
    kept = [n for n in dst_nodes if n["type"] != "restore"]
    if [n["id"] for n in src_nodes] != [n["id"] for n in kept]:
        problems.append("node id order changed")
    if [n["type"] for n in src_nodes] != [n["type"] for n in kept]:
        problems.append("node types changed")
    if len(dst_nodes) - len(kept) > 1:
        problems.append("more than one restore node inserted")
    if effect["audio"]["output"] != manifest["audio"]["output"]:
        problems.append("output node changed")
    node_ids = {n["id"] for n in dst_nodes}
    param_ids = {p["id"] for p in sp}
    for n in dst_nodes:
        for i in n["inputs"]:
            if i not in node_ids:
                problems.append(f"{n['id']} input {i} unknown")
        def walk(v):
            if isinstance(v, dict):
                if "param" in v and v["param"] not in param_ids:
                    problems.append(f"binding to unknown param {v['param']}")
                for x in v.values():
                    walk(x)
            elif isinstance(v, list):
                for x in v:
                    walk(x)
        walk(n["controls"])
    return problems


def neutralise(manifest):
    """Best-effort neutral values: wet paths off, EQ flat, dynamics open.
    Used only as an identity probe; promo defaults are not neutral.
    Suffix-based so frequency/time/damping params are never zeroed."""
    values = {}
    from classical_restore import RESTORE_MAP
    restore_param = RESTORE_MAP.get(manifest["id"], (None, None))[1]
    for p in manifest["params"]:
        pid, default = p["id"], p.get("default")
        low = pid.lower()
        v = default
        if p["id"] == restore_param:
            v = 0  # slice 0033 restore node amount: neutral = off
        elif p["type"] == "bool":
            v = default
        elif re.search(r"(drymix|dryout|dry|directlevel)$", low):
            v = 100 if (p.get("max") or 0) > 2 else 1
        elif re.search(r"(tap\dlevel|wetout|wet|mixamt|mix|amount|depth|"
                       r"feedback|fb|smear|drive|reduction|strength)$", low):
            v = 0
        elif re.search(r"(makeup|makeupgain|airgain)$", low):
            v = 0
        elif re.search(r"(gain|boostcut)$", low) and \
                not re.search(r"(input|output)", low):
            # Percent-scale series gains neutralise at 100, dB gains at 0.
            v = 100 if (p.get("max") or 0) >= 50 else 0
        elif re.search(r"(threshold|thresh|thr|ceildb|ceiling)$", low) \
                or "threshold" in low:
            v = 0
        elif low.endswith("ratio"):
            v = 1
        elif re.search(r"(inputgain|outputgain|ingain|outgain|"
                       r"outputtrim|masterlevel|level)$", low):
            v = 100 if (p.get("max") or 0) > 2 else 1
        elif "highpass" in low or low.endswith(("lowcut", "hpfreq")):
            v = p.get("min", 20)
        elif "lowpass" in low or low.endswith(("wetdamp", "dampinghz", "lpfreq")):
            v = p.get("max", 20000)
        values[pid] = v
    return values


def check_render(effects):
    import numpy as np
    import audio_dsp
    sr = audio_dsp.SR
    rng = np.random.default_rng(11)
    t = np.arange(sr // 4) / sr
    sig = 0.3 * np.sin(2 * np.pi * 440 * t) + 0.05 * rng.standard_normal(len(t))
    x = np.stack([sig, sig], axis=1)
    rows = []
    for manifest, effect in effects:
        defaults = {p["id"]: p.get("default") for p in manifest["params"]}
        row = {"id": effect["id"], "family": effect["x-audio"]["family"],
               "status": effect["x-audio"]["status"]}
        try:
            y = audio_dsp.run_graph(effect["audio"], defaults, x, sr)
            row["finite"] = bool(np.isfinite(y).all())
            row["peak_db"] = float(audio_dsp.lin_to_db(np.abs(y).max()))
            row["rms_db"] = float(audio_dsp._rms_db(y))
            row["rms_in_db"] = float(audio_dsp._rms_db(x))
        except Exception as e:  # noqa: BLE001 - report, don't hide
            row["error"] = str(e)[:200]
        try:
            y = audio_dsp.run_graph(effect["audio"], neutralise(manifest), x, sr)
            row["neutral_max_err"] = float(np.abs(y - x).max())
            row["neutral_rms_ratio_db"] = float(
                audio_dsp._rms_db(y) - audio_dsp._rms_db(x))
        except Exception as e:  # noqa: BLE001
            row["neutral_error"] = str(e)[:200]
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path.home() / "workspace/aurea-plugins"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    root = Path(args.root)
    out = Path(args.out) if args.out else root / "editor" / "converted-audio"
    out.mkdir(parents=True, exist_ok=True)
    index, failures, pairs = [], [], []
    for folder in discover(root):
        try:
            manifest = json.loads((folder / "plugin.json").read_text())
        except Exception:
            continue
        if manifest.get("kind") != "audio":
            continue
        rel = str(folder.relative_to(root))
        effect = convert(manifest, rel)
        problems = verify(manifest, effect)
        if problems:
            failures.append({"id": manifest["id"], "folder": rel,
                             "problems": problems})
            continue
        slug = effect["id"].replace("/", "_")
        (out / f"{slug}.json").write_text(
            json.dumps(effect, ensure_ascii=False))
        pairs.append((manifest, effect))
        index.append({
            "id": effect["id"],
            "name": effect["name"]["en"] if isinstance(effect["name"], dict)
                    else effect["name"],
            "category": effect["category"], "folder": rel,
            "file": f"{slug}.json",
            "params": len(effect["params"]),
            "presets": len(effect["presets"]),
            "nodes": len(effect["audio"]["nodes"]),
            "family": effect["x-audio"]["family"],
            "status": effect["x-audio"]["status"],
            "unboundParams": len(effect["x-audio"]["unboundParams"]),
        })
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1))
    (out / "failures.json").write_text(
        json.dumps(failures, ensure_ascii=False, indent=1))
    print(f"converted {len(index)} audio plugins, failures {len(failures)}")
    print("families", collections.Counter(e["family"] for e in index))
    print("status", collections.Counter(e["status"] for e in index))
    print("params", sum(e["params"] for e in index),
          "presets", sum(e["presets"] for e in index),
          "nodes", sum(e["nodes"] for e in index),
          "unbound", sum(e["unboundParams"] for e in index))
    for f in failures[:10]:
        print("FAIL", f)
    if args.check:
        rows = check_render(pairs)
        render_dir = root / "editor" / "render"
        render_dir.mkdir(parents=True, exist_ok=True)
        (render_dir / "audio-graph-results.json").write_text(
            json.dumps(rows, indent=1, ensure_ascii=False))
        ok = [r for r in rows if r.get("finite")]
        print(f"default render finite {len(ok)}/{len(rows)}",
              "errors", [r["id"] for r in rows if "error" in r])
        print("peak_db range", min(r["peak_db"] for r in ok),
              max(r["peak_db"] for r in ok))
        ident = [r for r in rows if r.get("neutral_max_err", 9) < 0.02]
        print(f"neutral identity (max err < 0.02): {len(ident)}/{len(rows)}")
        worst = sorted(rows, key=lambda r: -r.get("neutral_max_err", 0))[:8]
        for r in worst:
            print("  neutral worst", r["id"], r.get("neutral_max_err"),
                  r.get("neutral_rms_ratio_db"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
