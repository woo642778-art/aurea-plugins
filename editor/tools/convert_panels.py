#!/usr/bin/env python3
"""Panel converter: AUREA panel plugins -> editor panel JSON (batch 7).

Modified/new work for the aurea-plugins editor (2026-12-27), batch 7
(panel API adapter). Reads the 446 panel plugins (plugin.json + main.js,
same discovery rule as tools/convert.py: plugins/ + claude-src/, skipping
_excluded*) and emits one JSON per panel under editor/converted-panels/
(regenerable output, like converted/):

  {format, id, name, version, category, description, permissions,
   panels: [{id,title,icon,placement,onOpen,controls:[tree]}],
   actions, handlers: [{name, refs:[...]}],
   script: {file, sha256, bytes, source},
   api: {globals, hostCalls, methods, properties, effectKeys},
   x-compat: {sourceFolder, controlIds, controlTypes, issues}}

Control trees, ids, order, defaults, options and handler names are copied
verbatim from plugin.json; the script source is embedded verbatim. The
host runtime (host/patches/0007-panel-adapter.patch) prepends
tools/panel_shim.js, which provides the app/ui/storage/clipboard globals
the scripts were written against, then dispatches the named handler.

Also writes index.json (catalogue) and inventory.json (aggregate counts:
control types, permissions, script API usage). --check re-reads the
output and verifies id/order/handler/script preservation against source.

Usage:
  convert_panels.py [--root DIR] [--out DIR] [--check]
"""
import argparse, collections, hashlib, json, re, sys
from pathlib import Path

# Globals the shim provides (panel_shim.js). Anything else a script reads
# as a free global is reported in the inventory as an unknown global.
KNOWN_GLOBALS = {
    "app", "ui", "storage", "clipboard", "prompt", "confirm", "alert",
    # JS intrinsics available in the host QuickJS context (tool_core.c:
    # base objects + RegExp + JSON + Map/Set; Date is polyfilled by shim)
    "Array", "Boolean", "Date", "Error", "Function", "JSON", "Map",
    "Math", "Number", "Object", "RegExp", "Set", "String", "Symbol",
    "parseInt", "parseFloat", "isNaN", "isFinite", "undefined", "NaN",
    "Infinity", "globalThis",
}

# Host calls the shim makes into Kotlin (am.panel.*). Kept in sync with
# PanelCalls in the host patch; the inventory records which panels need
# which capability so coverage can be audited per panel.
CAPABILITY_RULES = [
    ("clipboard", re.compile(r"\bclipboard\s*\.")),
    ("storage", re.compile(r"\bstorage\s*\.")),
    ("renderFrame", re.compile(r"\brenderFrame\s*\(")),
    ("prompt", re.compile(r"\bprompt\s*\(")),
    ("confirm", re.compile(r"\bconfirm\s*\(")),
    ("addEffect", re.compile(r"\baddEffect\s*\(")),
    ("expression", re.compile(r"\.expression\b")),
    ("mask", re.compile(r"\baddMask\s*\(|\.masks?\b")),
    ("marker", re.compile(r"\baddMarker\s*\(|\.markers?\b")),
    ("cameraLight", re.compile(r"\baddCamera\s*\(|\baddLight\s*\(")),
    ("audioLevels", re.compile(r"\.audioLevels?\b")),
]


def discover(root):
    root = Path(root)
    folders = []
    for base in ("plugins", "claude-src"):
        for p in sorted((root / base).rglob("plugin.json")):
            if any(part.startswith("_excluded") for part in p.parts):
                continue
            folders.append(p.parent)
    return folders


def strip_strings_comments(src):
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
    src = re.sub(r"'(?:\\.|[^'\\])*'", "''", src)
    src = re.sub(r"`(?:\\.|[^`\\])*`", "``", src)
    return src


def walk_controls(controls):
    for c in controls or []:
        yield c
        yield from walk_controls(c.get("children"))


def handler_refs(manifest):
    refs = collections.defaultdict(list)
    for panel in manifest["ui"].get("panels") or []:
        if panel.get("onOpen"):
            refs[panel["onOpen"]].append(
                {"panel": panel["id"], "event": "onOpen"})
        for c in walk_controls(panel.get("controls")):
            for event in ("onClick", "onChange", "onSelect"):
                if c.get(event):
                    refs[c[event]].append(
                        {"panel": panel["id"], "control": c["id"],
                         "event": event})
    for action in manifest["ui"].get("actions") or []:
        if action.get("call"):
            refs[action["call"]].append(
                {"action": action["id"], "event": "call"})
    return refs


def defined_names(src):
    names = set(re.findall(r"function\s+([A-Za-z_$][\w$]*)", src))
    names |= set(re.findall(r"\b(?:var\s+)?([A-Za-z_$][\w$]*)\s*=(?!=)", src))
    return names


def script_api(src):
    """Collect actual API usage: known-global member chains, every
    .method( call name, every .property name, addEffect keys."""
    clean = strip_strings_comments(src)
    chains = collections.Counter()
    for m in re.finditer(
            r"\b(app|ui|storage|clipboard|aurea|console)"
            r"((?:\s*\.\s*[A-Za-z_$][\w$]*)+)?", clean):
        chains[m.group(1) + re.sub(r"\s+", "", m.group(2) or "")] += 1
    methods = collections.Counter(
        m.group(1) for m in re.finditer(r"\.([A-Za-z_$][\w$]*)\s*\(", clean))
    props = collections.Counter(
        m.group(1) for m in re.finditer(r"\.([A-Za-z_$][\w$]*)", clean))
    # addEffect keys need the string literal, so scan the comment-stripped
    # (but string-keeping) source.
    uncommented = re.sub(r"//[^\n]*", "", src)
    uncommented = re.sub(r"/\*.*?\*/", "", uncommented, flags=re.S)
    effect_keys = collections.Counter(
        m.group(1) for m in re.finditer(
            r'addEffect\s*\(\s*"([^"]*)"', uncommented))
    caps = [name for name, rule in CAPABILITY_RULES if rule.search(clean)]
    return {
        "globals": dict(sorted(chains.items())),
        "methods": dict(sorted(methods.items())),
        "properties": dict(sorted(props.items())),
        "effectKeys": dict(sorted(effect_keys.items())),
        "capabilities": caps,
    }


def convert(folder, root):
    manifest = json.loads((folder / "plugin.json").read_text())
    script_name = manifest.get("script") or "main.js"
    source = (folder / script_name).read_text()
    refs = handler_refs(manifest)
    defined = defined_names(source)
    issues = []
    for name in sorted(refs):
        if name not in defined:
            issues.append(f"handler not defined in script: {name}")
    control_ids, control_types = [], collections.Counter()
    for panel in manifest["ui"].get("panels") or []:
        for c in walk_controls(panel.get("controls")):
            control_ids.append(c["id"])
            control_types[c.get("type")] += 1
    if len(control_ids) != len(set(control_ids)):
        issues.append("duplicate control ids")
    name = manifest.get("name")
    return {
        "format": "aurea-panel/1",
        "id": manifest["id"],
        "name": name.get("en") if isinstance(name, dict) else name,
        "names": name if isinstance(name, dict) else {"en": name},
        "version": manifest.get("version"),
        "author": manifest.get("author"),
        "category": manifest.get("category"),
        "description": manifest.get("description"),
        "kind": "panel",
        "permissions": manifest.get("permissions") or {},
        "panels": manifest["ui"].get("panels") or [],
        "actions": manifest["ui"].get("actions") or [],
        "handlers": [{"name": n, "refs": refs[n]} for n in sorted(refs)],
        "script": {
            "file": script_name,
            "sha256": hashlib.sha256(source.encode()).hexdigest(),
            "bytes": len(source.encode()),
            "source": source,
        },
        "api": script_api(source),
        "x-compat": {
            "sourceFolder": str(folder.relative_to(Path(root))),
            "controlIds": control_ids,
            "controlTypes": dict(sorted(control_types.items())),
            "issues": issues,
        },
    }


def verify(folder, panel):
    """ID/order/handler/script preservation vs the source plugin."""
    manifest = json.loads((folder / "plugin.json").read_text())
    problems = []
    if panel["id"] != manifest["id"]:
        problems.append("id changed")
    if panel["panels"] != (manifest["ui"].get("panels") or []):
        problems.append("panel/control tree changed")
    if panel["actions"] != (manifest["ui"].get("actions") or []):
        problems.append("actions changed")
    if panel["permissions"] != (manifest.get("permissions") or {}):
        problems.append("permissions changed")
    src_ids = [c["id"] for p in manifest["ui"].get("panels") or []
               for c in walk_controls(p.get("controls"))]
    if panel["x-compat"]["controlIds"] != src_ids:
        problems.append("control id order changed")
    src_handlers = sorted(handler_refs(manifest))
    if [h["name"] for h in panel["handlers"]] != src_handlers:
        problems.append("handler set changed")
    source = (folder / (manifest.get("script") or "main.js")).read_text()
    if panel["script"]["source"] != source:
        problems.append("script source changed")
    if panel["script"]["sha256"] != hashlib.sha256(source.encode()).hexdigest():
        problems.append("script sha256 mismatch")
    return problems


def inventory(panels):
    agg = {
        "panels": len(panels),
        "categories": collections.Counter(),
        "permissions": collections.Counter(),
        "controlTypes": collections.Counter(),
        "controls": 0,
        "handlerRefs": 0,
        "handlers": 0,
        "placements": collections.Counter(),
        "icons": collections.Counter(),
        "actions": 0,
        "scriptBytes": 0,
        "globals": collections.Counter(),
        "globalPlugins": collections.Counter(),
        "methods": collections.Counter(),
        "methodPlugins": collections.Counter(),
        "properties": collections.Counter(),
        "capabilities": collections.Counter(),
        "effectKeys": collections.Counter(),
        "issues": [],
    }
    for p in panels:
        agg["categories"][p["category"]] += 1
        for k, v in p["permissions"].items():
            agg["permissions"][f"{k}={v}"] += 1
        agg["controls"] += len(p["x-compat"]["controlIds"])
        agg["controlTypes"].update(p["x-compat"]["controlTypes"])
        agg["handlers"] += len(p["handlers"])
        agg["handlerRefs"] += sum(len(h["refs"]) for h in p["handlers"])
        agg["actions"] += len(p["actions"])
        agg["scriptBytes"] += p["script"]["bytes"]
        for panel in p["panels"]:
            agg["icons"][panel.get("icon")] += 1
            for place in panel.get("placement") or []:
                agg["placements"][place] += 1
        for table, plugins in (("globals", "globalPlugins"),
                               ("methods", "methodPlugins")):
            for k, v in p["api"][table].items():
                agg[table][k] += v
                agg[plugins][k] += 1
        agg["properties"].update(p["api"]["properties"])
        agg["capabilities"].update(p["api"]["capabilities"])
        agg["effectKeys"].update(p["api"]["effectKeys"])
        for issue in p["x-compat"]["issues"]:
            agg["issues"].append({"id": p["id"], "issue": issue})
    return {k: (dict(v.most_common()) if isinstance(v, collections.Counter)
                else v) for k, v in agg.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path.home() / "workspace/aurea-plugins"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--check", action="store_true",
                    help="verify existing output instead of writing")
    args = ap.parse_args()
    root = Path(args.root)
    out = Path(args.out) if args.out else root / "editor/converted-panels"

    panels, failures = [], []
    for folder in discover(root):
        try:
            manifest = json.loads((folder / "plugin.json").read_text())
        except Exception as e:
            failures.append({"folder": str(folder), "error": str(e)[:300]})
            continue
        if manifest.get("kind") != "panel":
            continue
        try:
            panel = convert(folder, root)
            problems = verify(folder, panel)
            if problems:
                raise ValueError("; ".join(problems))
            panels.append(panel)
        except Exception as e:
            failures.append({"folder": str(folder.relative_to(root)),
                             "id": manifest.get("id"),
                             "error": str(e)[:500]})

    if args.check:
        bad = []
        for panel in panels:
            path = out / f"{panel['id']}.json"
            if not path.exists():
                bad.append(f"missing {path.name}")
                continue
            on_disk = json.loads(path.read_text())
            folder = root / panel["x-compat"]["sourceFolder"]
            problems = verify(folder, on_disk)
            if problems:
                bad.append(f"{panel['id']}: {'; '.join(problems)}")
        print(f"check: {len(panels) - len(bad)}/{len(panels)} ok, "
              f"{len(bad)} bad, {len(failures)} source failures")
        for b in bad[:20]:
            print("BAD", b)
        return 1 if bad or failures else 0

    out.mkdir(parents=True, exist_ok=True)
    index = []
    for panel in panels:
        (out / f"{panel['id']}.json").write_text(
            json.dumps(panel, ensure_ascii=False))
        index.append({
            "id": panel["id"], "name": panel["name"],
            "category": panel["category"], "version": panel["version"],
            "file": f"{panel['id']}.json",
            "folder": panel["x-compat"]["sourceFolder"],
            "controls": len(panel["x-compat"]["controlIds"]),
            "handlers": len(panel["handlers"]),
            "permissions": panel["permissions"],
            "capabilities": panel["api"]["capabilities"],
            "issues": panel["x-compat"]["issues"],
        })
    (out / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1))
    inv = inventory(panels)
    (out / "inventory.json").write_text(
        json.dumps(inv, ensure_ascii=False, indent=1))
    print(f"converted {len(panels)} panels, {len(failures)} failures")
    print(f"controls {inv['controls']}, handler refs {inv['handlerRefs']}, "
          f"script bytes {inv['scriptBytes']}")
    print("control types:", inv["controlTypes"])
    print("permissions:", inv["permissions"])
    print("capabilities:", inv["capabilities"])
    for f in failures[:20]:
        print("FAIL", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
