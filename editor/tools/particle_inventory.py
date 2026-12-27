#!/usr/bin/env python3
"""Batch 6 inventory: particle / compute / state-simulation effects.

Scans every AUREA plugin folder (plugins/ + claude-src/, 3,094 total)
and records, for the effects classified in particle_mapping.py, the
evidence behind the classification -- not just the name:

  * manifest: kind, passes (target/scale/inputs), uses, compute,
    buffers, parameter count, original-control label evidence
    (emitter/birth/physics/collision/...; generic v3 "X / Y" labels
    are excluded because they appear on unrelated effects);
  * shader: aurea_history sampling, AUREA_COMPUTE_VALID gate,
    aurea_load_<buffer>() reads, for-loop count (particle loops).

Global counts cover the whole catalogue so the judgement "exactly one
compute effect" etc. is measured, not asserted. Panel/audio kinds are
scanned too (no particle system among them).

Usage: particle_inventory.py [--root DIR] [--out FILE]
Default out: editor/batches/particle-compute-inventory.json
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import particle_mapping as pm

LABEL_EVIDENCE = [
    "emitter", "particles/sec", "birth rate", "particle:", "particles in",
    "physics:", "gravity", "collision", "turbulence", "life (sec)",
    "spawn", "deposit", "decay", "diffusion",
]


def discover(root):
    folders = []
    for base in ("plugins", "claude-src"):
        for p in sorted((root / base).rglob("plugin.json")):
            if any(part.startswith("_excluded") for part in p.parts):
                continue
            folders.append(p.parent)
    return folders


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path.home() / "workspace/aurea-plugins"))
    ap.add_argument("--out", default=str(
        HERE.parent / "batches" / "particle-compute-inventory.json"))
    args = ap.parse_args()
    root = Path(args.root)

    kinds = collections.Counter()
    uses = collections.Counter()
    compute_ids, buffer_ids = [], []
    history_declared, history_in_shader = [], []
    panel_audio_particle = []
    entries = []
    total = 0
    for folder in discover(root):
        try:
            m = json.loads((folder / "plugin.json").read_text())
        except Exception:
            continue
        total += 1
        kind = m.get("kind")
        kinds[kind] += 1
        for u in m.get("uses") or []:
            uses[u] += 1
        name = m["name"]["en"] if isinstance(m["name"], dict) else m["name"]
        if m.get("compute"):
            compute_ids.append(m["id"])
        if m.get("buffers"):
            buffer_ids.append(m["id"])
        if "history" in (m.get("uses") or []):
            history_declared.append(m["id"])
        if kind in ("panel", "audio"):
            if re.search(r"particle|newton|physics|fluid|cloth|"
                         r"particular|stardust|plexus",
                         (name + " " + m["id"]).lower()):
                panel_audio_particle.append(m["id"])
            continue
        # Shader text is only read for inventoried effects and for the
        # history-mention census of history-declared effects; reading
        # all 2,533 shaders is what the census below avoids claiming.
        tier = pm.tier_of(m["id"])
        if tier is None and "history" not in (m.get("uses") or []):
            continue
        shader = ""
        for ps in m.get("passes") or []:
            try:
                shader += (folder / ps["shader"]).read_text() + "\n"
            except Exception:
                pass
        if "aurea_history" in shader:
            history_in_shader.append(m["id"])
        if tier is None:
            continue
        labels = [str(p.get("label", "")) for p in m.get("params") or []
                  if " / " not in str(p.get("label", ""))]
        joined = " | ".join(labels).lower()
        entries.append({
            "id": m["id"], "name": name, "tier": tier,
            "category": m.get("category", ""), "kind": kind,
            "folder": str(folder.relative_to(root)),
            "passes": len(m.get("passes") or []),
            "passTargets": [p.get("target") for p in m.get("passes") or []],
            "params": len(m.get("params") or []),
            "uses": m.get("uses") or [],
            "compute": bool(m.get("compute")),
            "buffers": m.get("buffers") or [],
            "labelEvidence": [k for k in LABEL_EVIDENCE if k in joined],
            "shader": {
                "historySample": "aurea_history" in shader,
                "computeGate": "AUREA_COMPUTE_VALID" in shader,
                "bufferLoads": sorted(set(
                    re.findall(r"aurea_load_(\w+)\s*\(", shader))),
                "loops": len(re.findall(r"\bfor\s*\(", shader)),
            },
            "metadataExcluded": m["id"] in pm.EXCLUDED_FROM_METADATA,
        })

    entries.sort(key=lambda e: (e["tier"], e["id"]))
    by_tier = collections.Counter(e["tier"] for e in entries)
    report = {
        "tool": "particle_inventory",
        "catalogueTotal": total,
        "kinds": dict(kinds),
        "uses": dict(uses),
        "computeDeclared": compute_ids,
        "buffersDeclared": buffer_ids,
        "historyDeclared": len(history_declared),
        "historyDeclaredWithShaderSample": len(
            set(history_declared) & set(history_in_shader)),
        "panelAudioParticleNamed": panel_audio_particle,
        "inventoried": len(entries),
        "byTier": dict(by_tier),
        "missingFromCatalogue": sorted(
            pm.ALL - {e["id"] for e in entries}),
        "effects": entries,
    }
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"catalogue {total} kinds={dict(kinds)} uses={dict(uses)}")
    print(f"compute {compute_ids} buffers {buffer_ids}")
    print(f"history declared {len(history_declared)}, "
          f"with shader sample {report['historyDeclaredWithShaderSample']}")
    print(f"inventoried {len(entries)} byTier={dict(by_tier)} "
          f"missing={report['missingFromCatalogue']}")
    print(f"wrote {args.out}")
    return 1 if report["missingFromCatalogue"] else 0


if __name__ == "__main__":
    sys.exit(main())
