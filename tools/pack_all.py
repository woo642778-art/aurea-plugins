#!/usr/bin/env python3
"""Pack every plugin into dist/<Vendor>/<slug>.aureaplugin and bundle each
vendor folder into dist/<Vendor>.zip (flat zip of .aureaplugin files, same
shape as the ElementSupply_Co.zip reference bundle)."""
import json
import subprocess
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

# id prefix -> bundle name
VENDORS = {
    "irrealix": "Irrealix",
    "andrewyang": "AndrewYang",
    "bgra-entertainment": "BGRA_Entertainment",
    "dragoy": "Dragoy",
    "blace-plugins": "Blace_Plugins",
    "filmconvert": "FilmConvert",
    "frischluft": "Frischluft",
    "baskl": "BASKl",
    "vimager": "Vimager",
}
# Single-effect vendors from the "Other AE Plugins" list share one bundle.
OTHER_VENDORS = {"bendio", "color-llama", "colour-scheme-generator",
                 "composite-brush", "dehancerpro", "despill-maestro",
                 "diopter", "dust-transition", "fluidmap", "furikake",
                 "lockdown", "memleak", "neat-video-pro", "newton",
                 "pathblurfx", "pixdither", "pixel-extender",
                 "superluminal-stardust", "thesaucecode", "varifont",
                 "xcloner", "chris-vranos", "motion-boutique", "neat-video",
                 "superluminal"}


# Scripts/extensions batch shares one bundle.
SCRIPTS = {"fxconsole","reach-aessential-kit","neslayers","project-sorter",
 "rollback8-pro","ez-tools","ae-viewer-pro","imgpaster","pro-io","anubis",
 "gifgun","railcut","3dfypro","face-3d","geolayers-3","datamosh-2",
 "dojo-glitch","matrix","crt-emulator","lofi","fredpelle-vhscam","vhscam",
 "bleed","mxm","ray-dynamic-color","dynamic-shadow","matte-tool","chromefx",
 "dresser","fractal-noise-browser","beat-edit","universal-audio","novelpro"}


def vendor_of(plugin_id, slug=""):
    if slug in SCRIPTS:
        return "Scripts_Extensions"
    parts = plugin_id.split(".")
    key = parts[1] if len(parts) > 2 else "misc"
    if key in OTHER_VENDORS:
        return "Other_AE_Plugins"
    return VENDORS.get(key, key.replace("-", "_").title())


def main():
    bundles = defaultdict(list)
    for d in sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir()):
        m = json.loads((d / "plugin.json").read_text(encoding="utf-8"))
        vendor = vendor_of(m["id"], d.name)
        out_dir = DIST / vendor
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{d.name}.aureaplugin"
        r = subprocess.run([sys.executable, str(ROOT / "tools/pack_plugin.py"),
                            str(d), "-o", str(out)], capture_output=True, text=True)
        if r.returncode != 0:
            print(f"FAIL {d.name}: {r.stdout}{r.stderr}")
            return 1
        bundles[vendor].append(out)
        print(f"packed {vendor}/{out.name}")
    for vendor, files in sorted(bundles.items()):
        zpath = DIST / f"{vendor}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                z.write(f, f.name)
        print(f"bundle {zpath.name}: {len(files)} plugins, {zpath.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
