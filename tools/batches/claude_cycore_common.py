#!/usr/bin/env python3
"""Shared plumbing for the Cycore CC rebuild (claude-src/cycore_cc_all).

Effect definitions live in cc_part_a.py .. cc_part_f.py; claude_cycore.py
aggregates and writes them in place. Research: docs/research/claude_cycore.md.
Original CC controls come first (exact names/order/ranges from Adobe docs),
then effect-specific extensions, then the common finishing section last.
"""
import json
import re
import shutil
from pathlib import Path

from other_b_common import (F, I, B, E, C, P, A, COMMON_PARAMS, OWN_COMMON,
                            OWN_FINISH, SHARED, preset)  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "claude-src" / "cycore_cc_all"
VERSION = "3.2.0"


def plug(slug, name, category, summary, params, presets, passes, margin,
         uses=None):
    """params = original controls + extensions (must include a `seed` param;
    the common finish section is appended here). passes = [(scale, body)]
    where the last body defines vec4 aurea_main(vec2 uv) returning the
    effect result (premultiplied); finishing is wrapped around it."""
    all_params = params + [dict(q) for q in COMMON_PARAMS]
    defaults = {q["id"]: q["default"] for q in all_params
                if q["type"] not in ("curve", "gradient", "layerImage")
                and "default" in q}
    for pr in presets:
        if not pr["set"]:
            pr["set"] = dict(defaults)
    return dict(slug=slug, name=name, category=category, summary=summary,
                params=all_params, presets=presets, passes=passes,
                margin=margin, uses=uses)


def descriptions(p):
    en = (f"{p['summary']} Independent counterpart of the Cycore CC effect "
          f"\"{p['name']}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Cycore Systems, Boris FX or Adobe.")
    pt = (f"{p['summary']} Equivalente independente do efeito Cycore CC "
          f"\"{p['name']}\" para o AUREA, escrito do zero. Sem vinculo com "
          f"Cycore Systems, Boris FX ou Adobe.")
    assert len(en) <= 512, (p["slug"], len(en))
    assert len(pt) <= 512, (p["slug"], len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    assert len(p["name"]) <= 64, p["name"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    assert "seed" in ids, (p["slug"], "missing seed param")
    by_id = {q["id"]: q for q in p["params"]}
    bodies = "\n".join(body for _, body in p["passes"]) + OWN_FINISH
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32 and "__" not in q["id"], q
        assert re.search(rf"\b{re.escape(q['id'])}\b", bodies), \
            (p["slug"], "unused param", q["id"])
    for pr in p["presets"]:
        assert pr["set"], (p["slug"], pr["name"], "empty preset set")
        for key, val in pr["set"].items():
            assert key in by_id, (p["slug"], pr["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (p["slug"], key)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (p["slug"], key)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], key, val)


def write_plugins(PLUGINS):
    targets = ["fxa", "fxb", "fxc"]
    for p in PLUGINS:
        validate_local(p)
        folder = OUT / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        # remove stale shader files from the old build
        for old in folder.glob("*.frag"):
            old.unlink()
        passes = []
        n = len(p["passes"])
        assert 1 <= n <= 4, p["slug"]
        for i, (scale, body) in enumerate(p["passes"]):
            shader = f"pass{i + 1}.frag"
            entry = {"shader": shader}
            if scale != 1.0:
                entry["scale"] = scale
            if i > 0:
                entry["inputs"] = {targets[i - 1]: targets[i - 1]}
            if i < n - 1:
                entry["target"] = targets[i]
            passes.append(entry)
            body = OWN_COMMON.rstrip() + "\n" + body.strip()
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 ob_effect_main(vec2 uv)")
                body = body.rstrip() + "\n" + OWN_FINISH
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/claude_cycore.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.ccfx.{p['slug']}",
            "version": VERSION,
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        if p["uses"]:
            manifest["uses"] = p["uses"]
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {n} pass(es), "
              f"margin {p['margin']}")
