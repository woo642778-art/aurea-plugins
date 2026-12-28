#!/usr/bin/env python3
"""Golden vectors for patch 0021 (AUREA core Kotlin port).

Runs the Python original (apps/aurea.py) only; writes
editor/verify/golden_aurea.json.  Inputs are recorded in the oracle so
tools/golden_aurea_check.py can re-run the original on them and detect
drift; the Kotlin AureaCoreTest embeds the same synthetic cases.

Scope of the port: catalog token search/ranking/filters/facets/
pagination, favourites/recents boosting, preset coerce/validate/blend
application, and the parameter UI schema (sections from ``when``
gates, visibility, in-panel search).  Real-index queries are recorded
as a search-quality oracle over editor/catalog/catalog-index.json.

Re-run:  python3 editor/tools/gen_golden_aurea.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps"))

import aurea  # noqa: E402

# Synthetic catalog: exact/prefix/token-prefix/substring/unavailable
# ranking tiers, two kinds, vendors, categories, preset counts.
ENTRIES = [
    {"id": "x.blur", "name": "Blur", "kind": "shader", "category": "Blur",
     "vendor": "AE", "status": "available", "params": 5, "presets": 3,
     "search": "ae blur"},
    {"id": "x.gaussian-blur", "name": "Gaussian Blur", "kind": "shader",
     "category": "Blur", "vendor": "AE", "status": "available",
     "params": 8, "presets": 9, "search": "ae blur gaussian"},
    {"id": "x.blur-dissolve", "name": "BCC Blur Dissolve", "kind": "shader",
     "category": "Blur", "vendor": "BCC", "status": "available",
     "params": 20, "presets": 1, "search": "bcc blur dissolve"},
    {"id": "x.lens-flare", "name": "Lens Flare", "kind": "shader",
     "category": "Light", "vendor": "AE", "status": "available",
     "params": 12, "presets": 6, "search": "ae flare lens"},
    {"id": "x.anamorphic", "name": "Anamorphic Lens Flares",
     "kind": "shader", "category": "Light", "vendor": "Sapphire",
     "status": "available", "params": 40, "presets": 12,
     "search": "anamorphic flares lens sapphire"},
    {"id": "x.deep-glow", "name": "Deep Glow", "kind": "shader",
     "category": "Glow", "vendor": "PluginEverything",
     "status": "available", "params": 30, "presets": 20,
     "search": "deep glow plugineverything"},
    {"id": "x.glow-audio", "name": "Glow Tone", "kind": "audio",
     "category": "Audio", "vendor": "AE", "status": "available",
     "params": 4, "presets": 2, "search": "ae audio glow tone"},
    {"id": "x.old-blur", "name": "Blur (Legacy)", "kind": "shader",
     "category": "Blur", "vendor": "AE", "status": "pending",
     "params": 3, "presets": 0, "search": "ae blur legacy"},
    {"id": "x.unblur", "name": "Unblur", "kind": "shader",
     "category": "Sharpen", "vendor": "REVision", "status": "available",
     "params": 6, "presets": 4, "search": "revision sharpen unblur"},
    {"id": "x.halftone", "name": "Halftone", "kind": "panel",
     "category": "Stylize", "vendor": "4i", "status": "available",
     "params": 102, "presets": 14, "search": "4i halftone panel stylize"},
]

SEARCH_CASES = [
    {"query": "blur"},
    {"query": "lens fl"},
    {"query": "Lens Flare"},
    {"query": "glow", "kind": "shader"},
    {"query": "blur", "vendor": "BCC"},
    {"query": "", "sort": "presets", "page_size": 4, "page": 1},
    {"query": "", "sort": "name", "page_size": 3, "page": 9},
    {"query": "blur", "min_presets": 5},
    {"query": "zzqq"},
    {"query": "blur", "favourites": ["x.unblur"],
     "recents": ["x.gaussian-blur", "x.blur"]},
    {"query": "", "favourites_only": True, "favourites": ["x.deep-glow"]},
    {"query": "blur", "status": "pending"},
]

REAL_QUERIES = ["lens flare", "lens fl", "blur", "glow",
                "sapphire blur", "halftone", "deep glow", "zzqq"]

PARAMS = [
    {"id": "amount", "label": "Amount", "type": "float", "default": 0.5,
     "min": 0.0, "max": 1.0, "step": 0.05},
    {"id": "radius", "label": "Radius", "type": "float", "default": 10.0,
     "min": 0.0, "max": 100.0},
    {"id": "enabled", "label": "Enabled", "type": "switch",
     "default": True},
    {"id": "mode", "label": "Mode", "type": "choice", "default": 1,
     "options": ["Fast", "Quality", "Ultra"]},
    {"id": "tint", "label": "Tint", "type": "color", "default": "#FF8000"},
    {"id": "center", "label": "Center", "type": "point",
     "default": [0.5, 0.5], "min": -1.0, "max": 2.0},
    {"id": "v3ShowColor", "label": "Show: Color", "type": "switch",
     "default": False},
    {"id": "hue", "label": "Hue Shift", "type": "float", "default": 0.0,
     "min": -180.0, "max": 180.0, "when": {"v3ShowColor": [1]}},
    {"id": "sat", "label": "Saturation", "type": "float", "default": 1.0,
     "min": 0.0, "max": 2.0, "when": {"v3ShowColor": [1], "mode": [1, 2]}},
    {"id": "orphan", "label": "Orphan Knob", "type": "float",
     "default": 0.25, "when": {"noSuchGate": [1]}},
    {"id": "layer", "label": "Layer", "type": "layerImage",
     "default": ""},
]

DEFINITION = {
    "id": "x.test", "name": "Test Effect", "params": PARAMS,
    "presets": [
        {"id": "soft", "values": {"amount": 0.25, "radius": 250.0,
                                  "mode": "Ultra", "tint": [1.0, 0.0, 0.5],
                                  "center": [3.0, 0.25], "enabled": 0,
                                  "bogus": 1, "hue": "loud"}},
        {"id": "hard", "values": {"amount": 1.0, "mode": 7,
                                  "tint": "#00FF0080"}},
    ],
}

COERCE_CASES = [
    ("amount", 0.53), ("amount", 2.0), ("amount", -1.0),
    ("amount", True), ("amount", "high"),
    ("radius", 33.333), ("enabled", 0), ("enabled", 2.5),
    ("enabled", "yes"), ("mode", "Quality"), ("mode", 7), ("mode", -2),
    ("mode", 1.9), ("mode", "Nope"), ("tint", "#ff8000"),
    ("tint", "#FF800080"), ("tint", [0.5, 0.25, 1.0]),
    ("tint", "red"), ("center", [3.0, -5.0]), ("center", [0.1]),
    ("layer", "layer-7"),
]


def search_out(cat, case):
    r = cat.search(
        case.get("query", ""), kind=case.get("kind"),
        category=case.get("category"), vendor=case.get("vendor"),
        status=case.get("status"), min_presets=case.get("min_presets", 0),
        favourites_only=case.get("favourites_only", False),
        page=case.get("page", 0), page_size=case.get("page_size", 50),
        sort=case.get("sort", "relevance"))
    return {"ids": [e.id for e in r.entries], "total": r.total,
            "page": r.page, "pages": r.pages, "facets": r.facets}


def main():
    out = {"entries": ENTRIES, "search_cases": [], "real_queries": [],
           "definition": DEFINITION, "coerce_cases": [],
           "apply_cases": [], "validate_cases": [], "schema_cases": [],
           "tokens_cases": [], "color_cases": []}

    for case in SEARCH_CASES:
        cat = aurea.Catalog.from_dicts(ENTRIES)
        for fav in case.get("favourites", []):
            cat.set_favourite(fav)
        for rid in reversed(case.get("recents", [])):
            cat.mark_used(rid)
        out["search_cases"].append({"case": case, "expected":
                                    search_out(cat, case)})

    cat = aurea.Catalog.from_dicts(ENTRIES)
    out["categories"] = [list(c) for c in cat.categories()]
    out["categories_shader"] = [list(c) for c in cat.categories("shader")]

    real = aurea.Catalog.from_index_file(
        ROOT / "catalog" / "catalog-index.json")
    for q in REAL_QUERIES:
        r = real.search(q, page_size=10)
        out["real_queries"].append(
            {"query": q, "total": r.total,
             "top_ids": [e.id for e in r.entries],
             "top_names": [e.name for e in r.entries],
             "facets_kind": r.facets["kind"]})

    params = {p["id"]: p for p in PARAMS}
    for pid, value in COERCE_CASES:
        try:
            coerced, note = aurea.coerce_value(params[pid], value)
            expected = {"value": coerced, "note": note}
        except ValueError as exc:
            expected = {"error": str(exc)}
        out["coerce_cases"].append({"param": pid, "value": value,
                                    "expected": expected})

    for raw in ["#FF8000", "#ff800080", "#FFF", [0.5, 0.25, 1.0, 0.5],
                [2.0, -1.0, 0.5]]:
        rgba = aurea.parse_color(raw)
        out["color_cases"].append(
            {"value": raw, "rgba": list(rgba) if rgba else None,
             "formatted": aurea.format_color(rgba) if rgba else None})

    for preset_id, current, strength in [
            ("soft", None, 1.0), ("soft", {"amount": 0.9, "mode": 0,
                                           "tint": "#000000",
                                           "center": [0.0, 0.0]}, 0.5),
            ("hard", None, 1.0), ("soft", None, 0.25)]:
        values, report = aurea.apply_preset(DEFINITION, preset_id,
                                            current, strength)
        out["apply_cases"].append({
            "preset": preset_id, "current": current,
            "strength": strength, "values": values,
            "report": {"applied": report.applied,
                       "clamped": report.clamped,
                       "type_fixed": report.type_fixed,
                       "unknown": report.unknown,
                       "rejected": report.rejected}})

    for values in [{"amount": 5.0, "nope": 1, "mode": "x"},
                   {"amount": 0.5, "mode": 2}]:
        out["validate_cases"].append(
            {"values": values,
             "problems": aurea.validate_values(DEFINITION, values)})

    for values, query in [(None, ""), ({"v3ShowColor": True}, ""),
                          ({"v3ShowColor": True, "mode": 0}, ""),
                          (None, "hue"), (None, "zzz")]:
        out["schema_cases"].append(
            {"values": values, "query": query,
             "schema": aurea.param_ui_schema(DEFINITION, values, query)})

    for text in ["BCC Lens Flare 3D!", "Uni.Directional Blur",
                 "S_BlurChannels", ""]:
        out["tokens_cases"].append({"text": text,
                                    "tokens": aurea.tokens(text)})

    path = ROOT / "verify" / "golden_aurea.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {path}: {len(out['search_cases'])} search, "
          f"{len(out['real_queries'])} real queries, "
          f"{len(out['coerce_cases'])} coerce, "
          f"{len(out['apply_cases'])} apply, "
          f"{len(out['schema_cases'])} schema cases")


if __name__ == "__main__":
    main()
