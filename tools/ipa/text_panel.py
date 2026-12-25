#!/usr/bin/env python3
"""Pack the text effects of True Motion (scripts that change el.text) as one AUREA panel plugin.

usage: text_panel.py --tm APP --out DIR
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import port_all as A
from port_sksl import clean

HERE = Path(__file__).resolve().parent


def is_text(d):
    return bool(re.search(r"\bel\.text\b", re.sub(r"//[^\n]*", "", d.get("legacyScript") or "")))


def build(tm, out):
    root = Path(tm) / "assets/effects"
    fx = [d for k in json.load(open(root / "index.json")) if is_text(d := json.load(open(root / f"{k}.json")))]
    code = json.loads(subprocess.run(["node", str(HERE / "aureascript.mjs")], input=json.dumps({d["id"]: d["legacyScript"] for d in fx}),
                                     capture_output=True, text=True, check=True).stdout)
    controls, rows = [], []
    for n, d in enumerate(fx):
        c = code[d["id"]]
        if c["issues"] or not c["code"]:
            raise SystemExit(f"{d['name']}: {c['issues']}")
        ps = []
        for k, q in enumerate(d["params"]):
            i, lab, dv = f"v{n}_{k}", q["label"][:48], q["default"]
            if q["type"] == "float":
                lo, hi, dv = clean(q["min"]), clean(q["max"]), clean(dv)
                controls.append({"id": i, "type": "slider" if hi - lo <= 1000 else "ruler", "label": lab, "min": min(lo, dv), "max": max(hi, dv),
                                 "step": clean(q.get("step") or 0), "default": dv})
                ps.append({"id": q["id"], "c": i, "t": "n", "label": lab})
            elif q["type"] == "switch":
                controls.append({"id": i, "type": "toggle", "label": lab, "default": bool(dv)})
                ps.append({"id": q["id"], "c": i, "t": "b", "label": lab})
            elif q["type"] == "choice":
                vals = q.get("optionValues") or list(range(len(q["options"])))
                controls.append({"id": i, "type": "choice", "label": lab, "options": [str(o)[:48].strip() or "-" for o in q["options"]], "default": vals.index(dv) if dv in vals else 0})
                ps.append({"id": q["id"], "c": i, "t": "c", "label": lab, "values": vals})
            else:
                raise SystemExit(f"{d['name']}: control {q['type']}")
        timed = bool(re.search(r"\benv\.(time|absTime|frame|inTime|endTime|prevFrameTime)\b", c["code"]))
        rows.append(f"FX.push({{ name: {json.dumps(d['name'])}, about: {json.dumps(d.get('description') or '')}, timed: {json.dumps(timed)}, params: {json.dumps(ps, ensure_ascii=False)},\n"
                    f"  animate: (function () {{\n{c['code'].strip()}\nreturn animate; }})() }});")
    js = A.AM_JS + "\n" + (HERE / "text_panel.js").read_text() + "\n// ---- the effects, as the app has them ----\nconst FX = [];\n" + "\n".join(rows) + "\n"
    head = [{"id": "search", "type": "text", "label": "Search", "default": "", "placeholder": "Typewriter, Glitch, Bold ...", "onChange": "filter"},
            {"id": "fx", "type": "list", "label": f"Effect ({len(fx)})", "items": [], "onSelect": "choose"}, {"id": "info", "type": "label", "text": "Select a text layer, choose an effect, tap Apply."}]
    tail = [{"id": "animate", "type": "toggle", "label": "Animate one value over the clip", "default": False}, {"id": "which", "type": "ruler", "label": "Animated value", "min": 1, "max": 7, "step": 1, "default": 1},
            {"id": "from", "type": "ruler", "label": "From", "default": 0}, {"id": "to", "type": "ruler", "label": "To", "default": 1},
            {"id": "rate", "type": "slider", "label": "Changes per second", "min": 1, "max": 60, "step": 1, "default": 15},
            {"id": "apply", "type": "button", "label": "Apply", "style": "primary", "onClick": "applyFx"},
            {"id": "words", "type": "text", "label": "New text", "default": "True Motion", "maxLength": 2000}, {"id": "add", "type": "button", "label": "Add text layer", "style": "secondary", "onClick": "newText"}]
    man = {"aureaPlugin": 2, "id": "community.true-motion-text", "version": "1.0.0", "author": "True Motion", "name": {"en": "True Motion Text", "pt-BR": "True Motion Text"},
           "description": {"en": f"The {len(fx)} text effects of True Motion with their own controls: typewriter, glitch, ciphers, letter styles, counters, clocks and more.",
                           "pt-BR": f"Os {len(fx)} efeitos de texto do True Motion com seus controles."},
           "kind": "panel", "script": "main.js",
           "ui": {"panels": [{"id": "main", "title": "True Motion Text", "icon": "text", "placement": ["editor.panel"], "onOpen": "opened", "controls": head + controls + tail}],
                  "actions": [{"id": "open", "title": "True Motion Text", "icon": "text", "placement": "editor.menu", "panel": "main"},
                              {"id": "openLayer", "title": "True Motion Text", "icon": "text", "placement": "layer.toolbar", "panel": "main"}]}}
    dst = Path(out) / "panel--true-motion-text"
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "main.js").write_text(js)
    (dst / "plugin.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))
    print(len(fx), "text effects,", len(controls), "controls,", len(js), "bytes")
    return len(fx)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tm", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    build(a.tm, a.out)
