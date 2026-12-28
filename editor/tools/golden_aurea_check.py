#!/usr/bin/env python3
"""Golden-vector drift check for the patch 0021 Kotlin port.

Re-runs the Python original (apps/aurea.py) on the inputs recorded in
verify/golden_aurea.json and compares against the recorded outputs,
including the real catalog index queries. This guards the oracle the
Kotlin AureaCoreTest embeds; it does NOT execute Kotlin (no JVM
locally -- Kotlin compile/JUnit are not-run until CI). Regenerate the
oracle with tools/gen_golden_aurea.py only when the Python original
changes on purpose, and update the Kotlin test in the same change.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "apps"))

import aurea  # noqa: E402

PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name}")


def close(a, b, tol=1e-12):
    if isinstance(b, dict):
        return (isinstance(a, dict) and a.keys() == b.keys()
                and all(close(a[k], b[k], tol) for k in b))
    if isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and len(a) == len(b)
                and all(close(x, y, tol) for x, y in zip(a, b)))
    if isinstance(b, bool) or isinstance(a, bool):
        return a is b
    if isinstance(b, (int, float)) and isinstance(a, (int, float)):
        return abs(float(a) - float(b)) <= tol
    return a == b


def main():
    path = os.path.join(ROOT, "verify", "golden_aurea.json")
    golden = json.load(open(path, encoding="utf-8"))
    entries = golden["entries"]
    definition = golden["definition"]
    params = {p["id"]: p for p in definition["params"]}

    bad = 0
    for item in golden["search_cases"]:
        case = item["case"]
        cat = aurea.Catalog.from_dicts(entries)
        for fav in case.get("favourites", []):
            cat.set_favourite(fav)
        for rid in reversed(case.get("recents", [])):
            cat.mark_used(rid)
        r = cat.search(
            case.get("query", ""), kind=case.get("kind"),
            category=case.get("category"), vendor=case.get("vendor"),
            status=case.get("status"),
            min_presets=case.get("min_presets", 0),
            favourites_only=case.get("favourites_only", False),
            page=case.get("page", 0), page_size=case.get("page_size", 50),
            sort=case.get("sort", "relevance"))
        got = {"ids": [e.id for e in r.entries], "total": r.total,
               "page": r.page, "pages": r.pages, "facets": r.facets}
        if not close(got, item["expected"]):
            bad += 1
    cat = aurea.Catalog.from_dicts(entries)
    if [list(c) for c in cat.categories()] != golden["categories"]:
        bad += 1
    if [list(c) for c in cat.categories("shader")] != \
            golden["categories_shader"]:
        bad += 1
    check("catalog search/ranking/facets/categories match", bad == 0)

    real = aurea.Catalog.from_index_file(
        os.path.join(ROOT, "catalog", "catalog-index.json"))
    bad = 0
    for item in golden["real_queries"]:
        r = real.search(item["query"], page_size=10)
        if ([e.id for e in r.entries] != item["top_ids"]
                or r.total != item["total"]
                or r.facets["kind"] != item["facets_kind"]):
            bad += 1
    check("real catalog index queries match", bad == 0)

    bad = 0
    for item in golden["coerce_cases"]:
        try:
            coerced, note = aurea.coerce_value(params[item["param"]],
                                               item["value"])
            got = {"value": coerced, "note": note}
        except ValueError as exc:
            got = {"error": str(exc)}
        if not close(got, item["expected"]):
            bad += 1
    for item in golden["color_cases"]:
        rgba = aurea.parse_color(item["value"])
        got = {"rgba": list(rgba) if rgba else None,
               "formatted": aurea.format_color(rgba) if rgba else None}
        if not close(got, {"rgba": item["rgba"],
                           "formatted": item["formatted"]}):
            bad += 1
    check("coerce/colour cases match", bad == 0)

    bad = 0
    for item in golden["apply_cases"]:
        values, report = aurea.apply_preset(
            definition, item["preset"], item["current"], item["strength"])
        got_report = {"applied": report.applied,
                      "clamped": report.clamped,
                      "type_fixed": report.type_fixed,
                      "unknown": report.unknown,
                      "rejected": report.rejected}
        if not close(values, item["values"]) or \
                got_report != item["report"]:
            bad += 1
    for item in golden["validate_cases"]:
        if aurea.validate_values(definition, item["values"]) != \
                item["problems"]:
            bad += 1
    check("preset apply/blend/validate match", bad == 0)

    bad = 0
    for item in golden["schema_cases"]:
        schema = aurea.param_ui_schema(definition, item["values"],
                                       item["query"])
        if not close(schema, item["schema"]):
            bad += 1
    for item in golden["tokens_cases"]:
        if aurea.tokens(item["text"]) != item["tokens"]:
            bad += 1
    check("parameter UI schema/tokens match", bad == 0)

    print(f"{'ALL PASS' if FAIL == 0 else 'FAILURES'}: "
          f"PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
