#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0030 template insert port.

Re-runs the reference mapping in gen_golden_template_insert.py over
editor/templates/ and compares against verify/golden_template_insert
.json (per-pack first-template layer specs, an options variant, and
the 296-template aggregate).  Guards the oracle the Kotlin
TemplateInsertTest embeds; it does NOT execute Kotlin (no JVM
locally -- Kotlin compile/JUnit are not-run until CI).  Also verifies
the catalog index still lists the 10 template packs as available
with file/sha256 matching editor/templates/, i.e. the data the host
loads from the bundled catalog pack.
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from gen_golden_template_insert import (  # noqa: E402
    PACKS, default_options, layer_specs, load_pack)

PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name}")


def close(a, b, tol=1e-9):
    if isinstance(b, dict):
        return isinstance(a, dict) and set(a) == set(b) and \
            all(close(a[k], b[k], tol) for k in b)
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and \
            all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(b, (bool, str)) or b is None:
        return a == b
    return abs(float(a) - float(b)) <= tol


def main():
    with open(os.path.join(ROOT, "verify",
                           "golden_template_insert.json")) as fh:
        golden = json.load(fh)

    for name in PACKS:
        pack = load_pack(name)
        sample = golden["samples"][name]
        specs = layer_specs(pack, pack["templates"][0], 1920, 1080,
                            1000, default_options(pack))
        check(f"sample:{name}",
              sample["template"] == pack["templates"][0]["name"]
              and close(specs, sample["layers"]))

    title = load_pack("title-templates")
    opts = default_options(title)
    opts["fields"] = {"title": "Hello", "subtitle": "World",
                      "extra": "2026"}
    opts["showBg"] = False
    opts["showMotif"] = False
    opts["usePalette"] = False
    opts["scale"] = 50
    opts["opacity"] = 80
    specs = layer_specs(title, title["templates"][0], 1080, 1920, 0,
                        opts)
    check("sample:title-variant",
          close(specs, golden["samples"]["title-variant"]["layers"]))

    templates = elements = layers = 0
    anims = {}
    for name in PACKS:
        pack = load_pack(name)
        for template in pack["templates"]:
            templates += 1
            elements += len(template["elements"])
            layers += len(layer_specs(pack, template, 1920, 1080, 0,
                                      default_options(pack)))
            for e in template["elements"]:
                anims[e["anim"]] = anims.get(e["anim"], 0) + 1
    check("aggregate:296-templates",
          golden["aggregate"] == {
              "packs": len(PACKS), "templates": templates,
              "elements": elements, "layersAtDefaults": layers,
              "anims": anims})

    # Catalog index: the 10 template packs are available entries whose
    # file/sha256 match editor/templates/ (what CI stages into
    # catalog.zip via build_catalog.py --extra editor/templates).
    with open(os.path.join(ROOT, "catalog", "catalog-index.json")) as fh:
        index = json.load(fh)
    entries = [e for e in index["entries"] if e["kind"] == "template"]
    ok = len(entries) == len(PACKS)
    for entry in entries:
        path = os.path.join(ROOT, "templates", entry["file"] or "")
        if entry["status"] != "available" or not os.path.isfile(path):
            ok = False
            continue
        with open(path, "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"] \
                or len(raw) != entry["bytes"]:
            ok = False
    check("catalog:template-entries-match-templates-dir", ok)

    print(f"golden_template_insert_check: {PASS} pass, {FAIL} fail")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
