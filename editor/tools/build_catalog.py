#!/usr/bin/env python3
"""Build the AUREA compat catalog index (and optionally the definition pack).

The converted definitions in editor/converted/ are ~215 MB of JSON across
2,555 effects; parsing all of them at app start is not viable. The app
therefore ships two artifacts, both produced here:

  catalog-index.json  small index the app loads eagerly: id, name,
                      category, kind, status, preset/param/pass counts,
                      definition file name, byte size and sha256, plus
                      normalized search tokens. Category and kind
                      aggregates (with counts) are included so the
                      browser UI never has to scan entries to draw its
                      category list.
  catalog.zip         (only with --pack) every available definition,
                      deflate-compressed (~35 MB). The app extracts a
                      definition on first use and caches it; see
                      editor/docs/CATALOG.md for the bundle vs
                      on-demand decision and the pack layout.

Panel (446), audio (115) and template effects are not converted yet.
They enter the index as status="pending" entries (from
converted/index.json, the converter's own inventory) so the catalog
structure, counts and UI already cover them; when an adapter batch
produces a definition JSON for one, dropping it into an --extra
directory (or converted/) flips it to "available" with no schema
change. Extra directories accept the same definition shape as
converted/ (id/name/category/params/presets + x-compat.sourceKind in
shader|shader3d|panel|audio|template).

Usage:
  python3 editor/tools/build_catalog.py [--converted DIR]
      [--extra DIR ...] [--out editor/catalog/catalog-index.json]
      [--pack editor/catalog/catalog.zip] [--check]

--check re-reads the written index and verifies counts, uniqueness,
hashes and (with --pack) zip contents against the sources; exit 1 on
any mismatch. Output is deterministic: sorted entries, fixed zip
timestamps, no wall-clock fields (the source hash identifies a build).
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
import unicodedata
import zipfile

SKIP_FILES = {"index.json", "failures.json"}
KINDS = ("shader", "shader3d", "panel", "audio", "template")
ZIP_DATE = (2026, 12, 27, 0, 0, 0)


def tokens(*texts):
    out = []
    for text in texts:
        if not text:
            continue
        norm = unicodedata.normalize("NFKD", str(text)).lower()
        out.extend(t for t in re.split(r"[^a-z0-9]+", norm) if t)
    return sorted(set(out))


def vendor_of(effect_id):
    parts = effect_id.split(".")
    return parts[1] if len(parts) > 2 and parts[0] == "community" else ""


def entry_from_definition(path, data, raw):
    compat = data.get("x-compat") or {}
    kind = compat.get("sourceKind") or data.get("kind") or "shader"
    if kind == "template-pack":
        kind = "template"
    if kind not in KINDS:
        kind = "shader"
    effect_id = data["id"]
    return {
        "id": effect_id,
        # Host runtime id: EffectDefinition.parse prefixes "absent.".
        "runtimeId": "absent." + effect_id,
        "name": data.get("name") or effect_id,
        "category": data.get("category") or "Other",
        "kind": kind,
        "status": "available",
        "vendor": vendor_of(effect_id),
        "file": os.path.basename(path),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "params": len(data.get("params") or []),
        "presets": len(data.get("presets") or []),
        "passes": len(data.get("passes") or []),
        "search": " ".join(tokens(data.get("name"), effect_id,
                                   data.get("category"), vendor_of(effect_id))),
    }


def entry_from_pending(row, root):
    effect_id = row["id"]
    kind = row.get("kind") or "shader"
    if kind not in KINDS:
        kind = "shader"
    # Enrich from the source plugin.json so pending panel/audio entries
    # already sit in their real category with real counts.
    category = row.get("category")
    params = row.get("params") or 0
    presets = row.get("presets") or 0
    folder = row.get("folder")
    if folder:
        manifest = os.path.join(root, folder, "plugin.json")
        if os.path.isfile(manifest):
            try:
                with open(manifest, encoding="utf-8") as fh:
                    src = json.load(fh)
                category = category or src.get("category")
                params = params or len(src.get("params") or
                                       src.get("parameters") or [])
                presets = presets or len(src.get("presets") or [])
            except (OSError, json.JSONDecodeError):
                pass
    return {
        "id": effect_id,
        "runtimeId": "absent." + effect_id,
        "name": row.get("name") or effect_id,
        "category": category or "Pending adapters",
        "kind": kind,
        "status": "pending",
        "vendor": vendor_of(effect_id),
        "file": None,
        "bytes": 0,
        "sha256": None,
        "params": params,
        "presets": presets,
        "passes": row.get("passes") or 0,
        "search": " ".join(tokens(row.get("name"), effect_id, kind,
                                   category, vendor_of(effect_id))),
    }


def collect(converted, extras, root):
    entries = {}
    sources = {}  # id -> source path (available only)
    for directory in [converted, *extras]:
        if not directory or not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".json") or name in SKIP_FILES:
                continue
            path = os.path.join(directory, name)
            with open(path, "rb") as fh:
                raw = fh.read()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(data, dict) or "id" not in data:
                continue
            entry = entry_from_definition(path, data, raw)
            entries[entry["id"]] = entry
            sources[entry["id"]] = path
    # Pending panel/audio/template rows from the converter inventory.
    inventory = os.path.join(converted, "index.json")
    if os.path.isfile(inventory):
        with open(inventory, encoding="utf-8") as fh:
            for row in json.load(fh):
                if row.get("status") == "converted":
                    continue
                entry = entry_from_pending(row, root)
                entries.setdefault(entry["id"], entry)
    return [entries[k] for k in sorted(entries)], sources


def build_index(entries):
    categories = collections.Counter()
    kinds = collections.Counter()
    statuses = collections.Counter()
    for e in entries:
        categories[e["category"]] += 1
        kinds[e["kind"]] += 1
        statuses[e["status"]] += 1
    digest = hashlib.sha256(
        "".join(e["sha256"] or e["id"] for e in entries).encode()).hexdigest()
    return {
        "format": 1,
        "sourceHash": digest,
        "counts": {
            "total": len(entries),
            "available": statuses.get("available", 0),
            "pending": statuses.get("pending", 0),
            "presets": sum(e["presets"] for e in entries),
            "params": sum(e["params"] for e in entries),
            "definitionBytes": sum(e["bytes"] for e in entries),
        },
        "categories": [{"name": n, "count": c} for n, c in
                       sorted(categories.items(), key=lambda kv: (-kv[1], kv[0]))],
        "kinds": [{"name": n, "count": kinds.get(n, 0)} for n in KINDS],
        "entries": entries,
    }


def write_pack(entries, sources, pack_path):
    os.makedirs(os.path.dirname(os.path.abspath(pack_path)), exist_ok=True)
    with zipfile.ZipFile(pack_path, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as zf:
        for e in entries:
            if e["status"] != "available":
                continue
            info = zipfile.ZipInfo(e["file"], date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(sources[e["id"]], "rb") as fh:
                zf.writestr(info, fh.read())


def check(index, sources, pack_path):
    problems = []
    entries = index["entries"]
    ids = [e["id"] for e in entries]
    if len(ids) != len(set(ids)):
        problems.append("duplicate ids")
    if index["counts"]["total"] != len(entries):
        problems.append("counts.total mismatch")
    if sum(c["count"] for c in index["categories"]) != len(entries):
        problems.append("category counts do not sum to total")
    if sum(k["count"] for k in index["kinds"]) != len(entries):
        problems.append("kind counts do not sum to total")
    for e in entries:
        if e["status"] != "available":
            if e["file"] is not None:
                problems.append(f"pending entry has file: {e['id']}")
            continue
        path = sources.get(e["id"])
        if not path:
            problems.append(f"available entry without source: {e['id']}")
            continue
        with open(path, "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != e["sha256"]:
            problems.append(f"sha256 mismatch: {e['id']}")
        if len(raw) != e["bytes"]:
            problems.append(f"bytes mismatch: {e['id']}")
    if pack_path:
        with zipfile.ZipFile(pack_path) as zf:
            names = zf.namelist()
            expected = [e["file"] for e in entries if e["status"] == "available"]
            if sorted(names) != sorted(expected):
                problems.append("pack contents != available entries")
            bad = zf.testzip()
            if bad:
                problems.append(f"pack CRC failure: {bad}")
            by_file = {e["file"]: e for e in entries}
            for name in names[::257]:  # sampled content hash check
                raw = zf.read(name)
                if hashlib.sha256(raw).hexdigest() != by_file[name]["sha256"]:
                    problems.append(f"pack sha256 mismatch: {name}")
    return problems


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    editor = os.path.dirname(here)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--converted", default=os.path.join(editor, "converted"))
    ap.add_argument("--extra", action="append", default=[],
                    help="extra definition directory (panel/audio/template)")
    ap.add_argument("--out", default=os.path.join(editor, "catalog",
                                                  "catalog-index.json"))
    ap.add_argument("--pack", default=None,
                    help="also write the definition pack zip here")
    ap.add_argument("--check", action="store_true",
                    help="verify the written index (and pack) afterwards")
    args = ap.parse_args(argv)

    root = os.path.dirname(os.path.dirname(os.path.abspath(args.converted)))
    entries, sources = collect(args.converted, args.extra, root)
    index = build_index(entries)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    if args.pack:
        write_pack(entries, sources, args.pack)

    c = index["counts"]
    print(f"entries {c['total']} (available {c['available']}, "
          f"pending {c['pending']}) categories {len(index['categories'])} "
          f"presets {c['presets']} params {c['params']} "
          f"definitionBytes {c['definitionBytes']}")
    print("kinds " + " ".join(f"{k['name']}={k['count']}" for k in index["kinds"]))
    print(f"index {args.out} ({os.path.getsize(args.out)} bytes) "
          f"sourceHash {index['sourceHash'][:16]}")
    if args.pack:
        print(f"pack {args.pack} ({os.path.getsize(args.pack)} bytes)")
    if args.check:
        with open(args.out, encoding="utf-8") as fh:
            written = json.load(fh)
        problems = check(written, sources, args.pack)
        if problems:
            for p in problems:
                print("CHECK FAIL:", p, file=sys.stderr)
            return 1
        print("check ok: counts, uniqueness, hashes"
              + (", pack contents/CRC/sampled hashes" if args.pack else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
