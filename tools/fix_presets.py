#!/usr/bin/env python3
"""Fix presets with an empty `set` — the AUREA app rejects them at install
("preset \"default\": set precisa listar os parametros do preset"), even
though pack_plugin.py used to allow them. An empty-set preset (the Default
preset) gets every param's default value listed explicitly."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {"curve", "gradient", "layerImage", "layer"}


def defaults(manifest):
    out = {}
    for p in manifest.get("params", []):
        if p["type"] in SKIP or "default" not in p:
            continue
        out[p["id"]] = p["default"]
    return out


def main():
    fixed = 0
    for path in sorted((ROOT / "plugins").glob("*/plugin.json")):
        m = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for preset in m.get("presets", []):
            if not preset.get("set"):
                preset["set"] = defaults(m)
                changed = True
                fixed += 1
        if changed:
            path.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
            print(f"fixed {path.parent.name}")
    print(f"{fixed} empty-set presets fixed")


if __name__ == "__main__":
    main()
