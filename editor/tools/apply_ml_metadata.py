#!/usr/bin/env python3
"""Attach batch-2 (AI) x-compat.ml metadata to converted effects.

Two jobs, both preserving id / parameter order / enum options / preset
ids+values / pass shaders exactly (verified by hash before/after):

1. Catalogue conversion targets (37): edit editor/converted/<id>.json in
   place, adding only x-compat.ml and "ml" in x-compat.uses.
2. Reintroduced removed effects (22, Topaz 21 + Roto Brush): convert the
   restored plugin folders into editor/converted/<id>.json. The folders
   were removed from claude-src on 2026-12-27; restore them from the
   pre-removal source archive (sha256 in source-archive/
   README-mobile-removed.md) into a scratch dir first:

     cat source-archive/aurea-plugins-3181-mobile-removed.tar.xz.b64.part-* \
       | base64 -d > /tmp/aurea3181.tar.xz
     mkdir restored && tar xJf /tmp/aurea3181.tar.xz -C restored \
       claude-src/extra_missing/roto-brush \
       claude-src/extra_missing2/topaz-*
     python3 editor/tools/apply_ml_metadata.py --restored restored

   The plugin source tree (claude-src/) is NOT restored by this script:
   reintroduction here is into the editor catalogue (converted/) only.
   Restoring the AUREA source folders is a separate decision.

Usage:
  apply_ml_metadata.py [--converted DIR] [--restored DIR] [--check]
  --check: report only, write nothing.
Exit 0 = all 59 mapped effects present and preserved; 1 = problem.
"""
import argparse, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ml_mapping

def preservation_hash(effect):
    """Hash of everything ml metadata must not change."""
    payload = {
        "id": effect.get("id"), "name": effect.get("name"),
        "params": effect.get("params"), "presets": effect.get("presets"),
        "passes": [{k: p.get(k) for k in ("target", "scale", "inputs", "shader", "sksl")}
                   for p in effect.get("passes") or []],
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--converted", default=str(HERE.parent / "converted"))
    ap.add_argument("--restored", default=None,
                    help="dir containing restored claude-src/ topaz/roto folders")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    converted = Path(args.converted)
    problems, done = [], []

    # 1. Catalogue targets already in converted/.
    for effect_id in ml_mapping.CATALOGUE:
        path = converted / f"{effect_id}.json"
        if not path.is_file():
            problems.append(f"missing converted file: {path.name}")
            continue
        effect = json.loads(path.read_text())
        before = preservation_hash(effect)
        if not ml_mapping.attach(effect):
            problems.append(f"no mapping for {effect_id}")
            continue
        if preservation_hash(effect) != before:
            problems.append(f"preservation hash changed: {effect_id}")
            continue
        if not args.check:
            path.write_text(json.dumps(effect, ensure_ascii=False))
        done.append(effect_id)

    # 2. Reintroduced effects from restored source folders.
    if args.restored:
        import convert as converter
        root = Path(args.restored)
        folders = {}
        for plugin_json in root.rglob("plugin.json"):
            manifest = json.loads(plugin_json.read_text())
            if manifest.get("id") in ml_mapping.REINTRODUCED:
                folders[manifest["id"]] = plugin_json.parent
        for effect_id in ml_mapping.REINTRODUCED:
            folder = folders.get(effect_id)
            if folder is None:
                problems.append(f"restored folder not found: {effect_id}")
                continue
            manifest = json.loads((folder / "plugin.json").read_text())
            effect = converter.convert(folder)  # attaches ml metadata
            issues = converter.verify_preserved(manifest, effect)
            if issues:
                problems.append(f"{effect_id}: {'; '.join(issues)}")
                continue
            if effect["x-compat"].get("ml") is None:
                problems.append(f"{effect_id}: ml metadata not attached")
                continue
            # Non-affiliation note for reintroduced vendor-named effects.
            if "topaz" in effect_id and "open model" not in effect["description"]:
                effect["description"] = (
                    effect["description"].rstrip() +
                    " Editor reintroduction: runs on open models "
                    "(editor/models/models.json), not Topaz weights; "
                    "not affiliated with Topaz Labs.")
            if not args.check:
                (converted / f"{effect_id}.json").write_text(
                    json.dumps(effect, ensure_ascii=False))
            done.append(effect_id)
    else:
        present = [i for i in ml_mapping.REINTRODUCED
                   if (converted / f"{i}.json").is_file()]
        done.extend(present)
        if len(present) < len(ml_mapping.REINTRODUCED):
            problems.append(
                f"reintroduced {len(present)}/{len(ml_mapping.REINTRODUCED)} "
                "in converted/; pass --restored to convert the rest")

    with_passes = sum(1 for i in done
                      if ml_mapping.EFFECT_ML[i].get("passes"))
    print(f"mapped {len(done)}/59 (catalogue {len(ml_mapping.CATALOGUE)}, "
          f"reintroduced {len(ml_mapping.REINTRODUCED)}); "
          f"ml passes on {with_passes} effects, "
          f"shader-only {len(done) - with_passes}")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
