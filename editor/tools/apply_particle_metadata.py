#!/usr/bin/env python3
"""Attach batch-6 x-compat.simulation metadata to converted effects.

For the 107 inventoried particle/compute/state effects
(particle_mapping.py), edit editor/converted/<id>.json in place adding
only x-compat.simulation and "simulation" in x-compat.uses, verifying
by hash that id / params / presets / passes are preserved. The one
exception is Newton: its converted shader changes (state-buffer
uniforms + runtime aurea_sim_valid_f gate, convert.py), so it is
reconverted from its plugin folder (--newton-folder, default
plugins/newton) and preservation is checked against the manifest
instead. DustTransition (irrealix) is inventoried but never rewritten.

Usage: apply_particle_metadata.py [--converted DIR] [--root DIR]
       [--check]   report only, write nothing
Exit 0 = all inventoried effects present and preserved; 1 = problem.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import particle_mapping as pm


def preservation_hash(effect):
    payload = {
        "id": effect.get("id"), "name": effect.get("name"),
        "params": effect.get("params"), "presets": effect.get("presets"),
        "passes": [{k: p.get(k) for k in ("target", "scale", "inputs",
                                           "shader", "sksl")}
                   for p in effect.get("passes") or []],
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True)
        .encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--converted", default=str(HERE.parent / "converted"))
    ap.add_argument("--root",
                    default=str(Path.home() / "workspace/aurea-plugins"))
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    converted = Path(args.converted)
    problems, done, skipped = [], [], []

    for effect_id in sorted(pm.ALL):
        if effect_id in pm.EXCLUDED_FROM_METADATA:
            skipped.append(effect_id)
            continue
        path = converted / f"{effect_id}.json"
        if not path.is_file():
            problems.append(f"missing converted file: {path.name}")
            continue
        effect = json.loads(path.read_text())
        if effect_id in pm.COMPUTE:
            # Reconvert: the shader itself gains the state-buffer
            # interface. Manifest preservation is the check here.
            import convert as converter
            folder = Path(args.root) / "plugins" / "newton"
            manifest = json.loads((folder / "plugin.json").read_text())
            fresh = converter.convert(folder)
            issues = converter.verify_preserved(manifest, fresh)
            if issues:
                problems.append(f"{effect_id}: {'; '.join(issues)}")
                continue
            if not fresh["x-compat"].get("simulation"):
                problems.append(f"{effect_id}: simulation not attached")
                continue
            if not args.check:
                path.write_text(json.dumps(fresh, ensure_ascii=False))
            done.append(effect_id)
            continue
        before = preservation_hash(effect)
        if not pm.attach(effect):
            problems.append(f"no mapping for {effect_id}")
            continue
        if preservation_hash(effect) != before:
            problems.append(f"preservation hash changed: {effect_id}")
            continue
        if not args.check:
            path.write_text(json.dumps(effect, ensure_ascii=False))
        done.append(effect_id)

    from collections import Counter
    tiers = Counter(pm.tier_of(i) for i in done)
    print(f"simulation metadata on {len(done)}/{len(pm.ALL)} inventoried "
          f"(skipped {skipped}); by tier {dict(tiers)}")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
