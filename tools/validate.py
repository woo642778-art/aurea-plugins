#!/usr/bin/env python3
"""Validate every plugin under plugins/: manifest rules (pack_plugin --check),
duplicate ids / searchable names, preset references and ranges, description
and category length limits, and unused parameters (warning)."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    dirs = sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir())
    if len(sys.argv) > 1:
        wanted = set(sys.argv[1:])
        dirs = [d for d in dirs if d.name in wanted]
    ids, names, errors, warnings = {}, {}, [], []
    for d in dirs:
        r = subprocess.run([sys.executable, str(ROOT / "tools/pack_plugin.py"),
                            "--check", str(d)], capture_output=True, text=True)
        if r.returncode != 0:
            errors.append(f"{d.name}: pack check failed: {r.stdout}{r.stderr}".strip())
            continue
        m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        if m["id"] in ids:
            errors.append(f"{d.name}: duplicate id {m['id']} (also {ids[m['id']]})")
        ids[m["id"]] = d.name
        name = m["name"]["en"] if isinstance(m["name"], dict) else m["name"]
        key = (name.lower(), m.get("category", "").lower())
        if key in names:
            errors.append(f"{d.name}: duplicate name+category {key} (also {names[key]})")
        names[key] = d.name
        if len(m.get("category", "")) > 32:
            errors.append(f"{d.name}: category > 32 chars")
        desc = m.get("description", {})
        for lang, text in (desc.items() if isinstance(desc, dict) else [("en", desc)]):
            if len(text) > 512:
                errors.append(f"{d.name}: description[{lang}] {len(text)} > 512 chars")
        params = {p["id"]: p for p in m.get("params", [])}
        shaders = ""
        for pas in m.get("passes", []):
            shaders += (d / pas["shader"]).read_text(encoding="utf-8")
        for pid in params:
            if not re.search(rf"\b{re.escape(pid)}\b", shaders):
                warnings.append(f"{d.name}: param {pid} never used in shader")
        for preset in m.get("presets", []):
            if not preset.get("set"):
                errors.append(f"{d.name}: preset {preset.get('id')} has empty set (app rejects it)")
            for pid, val in preset.get("set", {}).items():
                if pid not in params:
                    errors.append(f"{d.name}: preset {preset.get('id')} sets unknown param {pid}")
                    continue
                p = params[pid]
                if p["type"] in ("float", "int", "angle") and isinstance(val, (int, float)):
                    if not p.get("min", -1e9) <= val <= p.get("max", 1e9):
                        errors.append(f"{d.name}: preset {preset.get('id')} {pid}={val} out of range")
                if p["type"] == "enum" and not (isinstance(val, int) and 0 <= val < len(p["options"])):
                    errors.append(f"{d.name}: preset {preset.get('id')} {pid}={val} bad enum index")
        print(f"ok {d.name}: {name} ({len(params)} params, "
              f"{len(m.get('presets', []))} presets, {len(m.get('passes', []))} passes)")
    for w in warnings:
        print("WARN", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(dirs)} plugins, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
