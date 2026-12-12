#!/usr/bin/env python3
"""Generate, check and pack the CC-compatible effect plugins for AUREA.

    python3 tools/ccfx/build.py            # write cycore/src, check, pack into cycore/dist
    python3 tools/ccfx/build.py --no-glsl  # skip the offline glslang compile check

Each effect is described in tools/ccfx/fx_*.py. The script writes one plugin
folder per effect (plugin.json + .frag), checks it with tools/pack_plugin.py
(the app's manifest rules), compiles every pass with glslangValidator against
an emulated AUREA header, and packs a .aureaplugin.
"""
import argparse
import importlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))

import lib  # noqa: E402
import pack_plugin  # noqa: E402

MODULES = ["fx_blur", "fx_color", "fx_distort", "fx_generate", "fx_perspective",
           "fx_simulation", "fx_stylize", "fx_time", "fx_transition", "fx_utility"]

VERSION = "1.0.0"
ID_PREFIX = "community.ccfx."
AUTHOR = "aurea-plugins (CC compatible, independent implementation)"
NOTICE_EN = ("Independent re-implementation of the After Effects effect \"{name}\" for AUREA. "
             "Not affiliated with or endorsed by Cycore Systems, Boris FX or Adobe.")
NOTICE_PT = ("Reimplementacao independente do efeito \"{name}\" do After Effects para o AUREA. "
             "Sem vinculo com Cycore Systems, Boris FX ou Adobe.")


def collect():
    effects = []
    for name in MODULES:
        if not (HERE / f"{name}.py").exists():
            print(f"(module {name} not present, skipped)")
            continue
        mod = importlib.import_module(name)
        effects.extend(mod.EFFECTS)
    slugs = [e["slug"] for e in effects]
    dup = {s for s in slugs if slugs.count(s) > 1}
    if dup:
        raise SystemExit(f"duplicate slugs: {sorted(dup)}")
    return effects


def manifest_for(e):
    passes = e.get("passes") or [{"body": e["frag"]}]
    m = {
        "aureaPlugin": e.get("format", 3),
        "id": ID_PREFIX + e["slug"],
        "version": e.get("version", VERSION),
        "author": AUTHOR,
        "name": {"en": e["name"], "pt-BR": e["name"]},
        "description": {
            "en": e["desc"] + " " + NOTICE_EN.format(name=e["name"]),
            "pt-BR": e.get("desc_pt", e["desc"]) + " " + NOTICE_PT.format(name=e["name"]),
        },
        "category": "CC " + e["cat"],
        "kind": e.get("kind", "shader"),
        "params": e["params"],
    }
    if e.get("uses"):
        m["uses"] = e["uses"]
    out_passes = []
    for i, p in enumerate(passes):
        fname = p.get("file") or ("main.frag" if len(passes) == 1 else f"pass{i + 1}.frag")
        entry = {"shader": fname}
        if p.get("target"):
            entry["target"] = p["target"]
        if p.get("scale", 1) != 1:
            entry["scale"] = p["scale"]
        if p.get("inputs"):
            entry["inputs"] = p["inputs"]
        out_passes.append((entry, p))
    m["passes"] = [x[0] for x in out_passes]
    if e.get("margin"):
        m["margin"] = e["margin"]
    return m, out_passes


def glsl_check(m, folder, out_passes, errors):
    for i, (entry, p) in enumerate(out_passes):
        src = (folder / entry["shader"]).read_text(encoding="utf-8")
        header = lib.emulated_header(m, i, list(entry.get("inputs", {}).keys()))
        with tempfile.NamedTemporaryFile("w", suffix=".frag", delete=False) as fh:
            fh.write(header + src + lib.EMULATED_MAIN)
            tmp = fh.name
        r = subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.0", "-o", "/dev/null", tmp],
                           capture_output=True, text=True)
        Path(tmp).unlink()
        if r.returncode != 0:
            hl = header.count("\n")
            msg = r.stdout.strip().replace(tmp, entry["shader"])
            errors.append(f"{m['id']} {entry['shader']} (header lines: {hl}):\n{msg}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-glsl", action="store_true")
    ap.add_argument("--only", help="comma-separated slugs")
    args = ap.parse_args()

    src_root = ROOT / "cycore" / "src"
    dist_root = ROOT / "cycore" / "dist"
    effects = collect()
    if args.only:
        wanted = set(args.only.split(","))
        effects = [e for e in effects if e["slug"] in wanted]
    else:
        for d in (src_root, dist_root):
            if d.exists():
                shutil.rmtree(d)
    src_root.mkdir(parents=True, exist_ok=True)
    dist_root.mkdir(parents=True, exist_ok=True)

    errors = []
    catalog = []
    for e in effects:
        folder = src_root / e["slug"]
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        m, out_passes = manifest_for(e)
        for entry, p in out_passes:
            code = lib.assemble(p["body"], p.get("libs", e.get("libs", ())))
            banner = f"// {e['name']} (CC compatible) - {entry['shader']}\n// Generated by tools/ccfx/build.py; edit the fx_*.py source, not this file.\n"
            (folder / entry["shader"]).write_text(banner + code, encoding="utf-8")
        (folder / "plugin.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        try:
            pack_plugin.check(folder)
        except pack_plugin.Invalid as exc:
            errors.append(f"{m['id']}: manifest: {exc}")
            continue
        if not args.no_glsl:
            glsl_check(m, folder, out_passes, errors)
        pack_plugin.pack(folder, dist_root / f"{e['slug']}.aureaplugin")
        catalog.append({"slug": e["slug"], "name": e["name"], "category": e["cat"], "id": m["id"],
                        "kind": m["kind"], "passes": len(m["passes"]), "params": len(m["params"]),
                        "notes": e.get("notes", "")})

    if not args.only:
        bundle = dist_root / "cycore-cc-all.zip"
        with zipfile.ZipFile(bundle, "w", zipfile.ZIP_STORED) as z:
            for f in sorted(dist_root.glob("*.aureaplugin")):
                z.write(f, f.name)
        (ROOT / "cycore" / "catalog.json").write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
                                                     encoding="utf-8")
    print(f"{len(catalog)} plugins packed, {len(errors)} errors")
    for err in errors:
        print("-" * 70)
        print(err)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
