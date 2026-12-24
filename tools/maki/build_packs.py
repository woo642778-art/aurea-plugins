#!/usr/bin/env python3
"""Convert every AUREA shader plugin and pack the results as Maki Motion .abmfx files.

usage: build_packs.py --plugins DIR --out DIR [--modes modes.json] [--exclude exclude.json] [--shard i/n]
       build_packs.py --out DIR --pack          (after all shards are done)

--plugins holds one folder per plugin with a `.vendor` file that names its bundle.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

import glsl2sksl

MAX_PER_PACK = 230
TITLES = {
    "AE_Native_Effects": "After Effects Native", "Animation_Rigging_Tools": "Animation Rigging Tools", "AutoKroma_Mocha": "AutoKroma Mocha",
    "BorisFX_Continuum": "BorisFX Continuum", "BorisFX_Sapphire": "BorisFX Sapphire", "BorisFX_Silhouette": "BorisFX Silhouette",
    "RedGiant": "Red Giant", "REVisionFX": "RE:VisionFX", "IgnitePro": "Ignite Pro", "ProductionCrate_LaForge": "ProductionCrate LaForge",
    "GenArts_Monsters_GT": "GenArts Monsters GT", "Cycore_CC": "Cycore CC", "Tiffen_Dfx": "Tiffen Dfx",
}
SLUGS = {"RedGiant": "red-giant", "IgnitePro": "ignite-pro", "BorisFX_Continuum": "borisfx-continuum", "BorisFX_Sapphire": "borisfx-sapphire",
         "NewBlueFX": "newbluefx", "REVisionFX": "revisionfx"}
CATEGORY = [
    ("opacity", r"transition|dissolve|wipe|fade|reveal|swish pan|iris|crossfade|\bcut\b"),
    ("key", r"key|matte|chroma ?key|spill|garbage|unmult|unmultiply|despill|rotobrush|roto|primatte|keylight|green ?screen|mask"),
    ("text", r"\btext|type(writer| )|title|caption|letter|font|glyph"),
    ("blur", r"blur|defocus|bokeh|lens ?care|depth of field|smear|smooth|median|denois|noise reduction|deflicker|glow|bloom|halation|diffus|soft"),
    ("3d", r"3d|sphere|cube|cylinder|extru|perspective|skybox|vr |panoram|primitiv|\bbox\b"),
    ("repeat", r"tile|kaleid|repeat|echo|mirror|replic|trail|grid|clone"),
    ("procedural", r"generat|particle|noise|fractal|rays|light|flare|lightning|snow|rain|fire|smoke|cloud|star|spark|beam|plasma|texture|caustic|gradient|ramp|pattern|water|laser|aurora|fluid|electric"),
    ("move", r"shake|wiggle|jitter|stabili|transform|motion|zoom|swing|bounce|time|speed|retime|flicker|camera|track"),
    ("distort", r"distort|warp|displace|ripple|wave|twirl|bulge|lens|glitch|bend|liquify|refract|glass|turbul|vhs|crt|pixel|mosaic|sort|morph|puppet|heat"),
    ("stylize", r"cartoon|sketch|paint|halftone|emboss|edge|outline|stroke|dither|film|grain|vintage|retro|style|poster|toon|engrav|ascii"),
    ("color", r"colou?r|tone|hue|satur|grade|lut|level|curve|exposure|contrast|tint|bright|white balance|look|gamma|photo filter|channel|invert|hdr|cine"),
]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def pack_name(vendor):
    return SLUGS.get(vendor, slug(vendor))[:28].strip("-")


def category(m):
    name = m["name"]["en"].lower()
    for text in (name, m["id"].split(".")[-1].replace("-", " "), m["description"]["en"].split(". Independent")[0].lower()):
        for c, pat in CATEGORY:
            if re.search(pat, text):
                return c
    return "other"


def tidy(x):
    x = float(x)
    return int(x) if x == int(x) else round(x, 6)


def step(lo, hi, dv, integer):
    if integer:
        return 1
    r = hi - lo
    s = 0.001 if r <= 0.5 else 0.01 if r <= 10 else 0.1 if r <= 60 else 0.5 if r <= 400 else 1
    while s > 0.0001 and any(abs(v / s - round(v / s)) > 1e-6 for v in (lo, dv)):
        s = round(s / (5 if str(s)[-1] == "5" else 10), 6)
    return s


def colour(v):
    """AUREA writes #RRGGBBAA, the app reads #AARRGGBB."""
    if isinstance(v, (list, tuple)):
        v = "#" + "".join(f"{round(max(0, min(1, float(x))) * 255):02X}" for x in v)
    v = v.lstrip("#").upper()
    return "#" + (v[6:] + v[:6] if len(v) == 8 and v[6:] != "FF" else v[:6])


def section(label):
    s = re.sub(r"\b(show|enable|section|controls?|toggle)\b", " ", label, flags=re.I).replace(":", " ")
    s = re.sub(r"\s+", " ", s).strip(" -")
    return (s or "Extended")[:40]


def params(conv, used):
    m, out, by = conv.m, [], {}
    vis = {}
    alive = {i for i in used} | {i[:-10] for i in used if i.endswith("_connected")}
    for p in m["params"]:
        v = p.get("visible_if")
        if v and v["param"] == p["id"]:
            v = None   # a switch that is only shown while it is on could never be turned on (12 plugins)
        if v and p["type"] not in ("curve", "gradient"):
            vis[p["id"]] = (v["param"], v["equals"])
    need = set()
    for p in m["params"]:
        i = p["id"]
        hit = i in alive or p["type"] == "gradient" and i + "Start" in alive
        while hit and i in vis and vis[i][0] not in need:
            need.add(vis[i][0])
            i = vis[i][0]
    src = {p["id"]: p for p in m["params"]}
    order = []

    def add(i):
        if i in order or i not in src:
            return
        if i in vis and vis[i][0] in src:
            add(vis[i][0])
        order.append(i)

    for p in m["params"]:
        if p["id"] in alive or p["id"] in need or p["type"] == "gradient" and p["id"] + "Start" in alive:
            add(p["id"])
    # Keep every section in one run, in the order the sections first appear.
    sec = {}
    for i in order:
        p = src[i]
        if i in need and p["type"] == "bool":
            sec[i] = section(p["label"])
        elif i in vis and src.get(vis[i][0], {}).get("type") == "bool":
            sec[i] = sec.get(vis[i][0])
        elif i in vis:
            sec[i] = sec.get(vis[i][0])
        else:
            sec[i] = None
    names = list(dict.fromkeys([None, *sec.values()]))
    order.sort(key=lambda i: names.index(sec[i]))
    for i in order:
        p, t = src[i], src[i]["type"]
        label = p["label"].strip()
        s = sec[i]
        if s and ":" in label:
            head, rest = label.split(":", 1)
            if head.strip().lower() == s.lower() and rest.strip() and i not in need:
                label = rest.strip()
        q = {"id": conv.pid.get(i, i), "label": label[:50]}
        if t in ("float", "int", "angle"):
            dv = tidy(p.get("default") or 0)
            lo, hi = p.get("min", -360 if t == "angle" else 0), p.get("max", 360 if t == "angle" else max(1, dv))
            lo, hi = min(tidy(lo), dv), max(tidy(hi), dv)
            if hi <= lo:
                hi = lo + 1
            q.update(type="angle" if t == "angle" else "float", default=dv, min=lo, max=hi, step=step(lo, hi, dv, t == "int"))
        elif t == "bool":
            q.update(type="switch", default=bool(p.get("default")))
        elif t == "enum":
            q.update(type="choice", default=int(p.get("default") or 0), options=[str(o)[:50] or "-" for o in p["options"]])
        elif t == "color":
            q.update(type="color", default=colour(p["default"]))
        elif t == "point":
            q.update(type="point", default=[tidy(x) for x in p.get("default", [0.5, 0.5])], min=-1, max=2, reach=[1.0, 1.0])
        elif t == "layerImage":
            q.update(label=(label[:26] + ": Use Layers Behind"), type="switch", default=False)
        elif t == "gradient":
            for e, d in (("Start", "#000000"), ("End", "#FFFFFF")):
                r = {"id": conv.pid[i + e], "label": f"{label[:42]} {e}", "type": "color", "default": d}
                if s:
                    r["section"] = s
                out.append(r)
            continue
        else:
            continue
        if s:
            q["section"] = s
        if i in vis:
            c, eq = vis[i]
            if c in src and src[c]["type"] in ("bool", "enum"):
                q["when"] = {conv.pid[c]: [int(eq)]}
        by[i] = q
        out.append(q)
    return out, by, [conv.pid[i] for i in need]


def presets(m, by):
    out = []
    src = {p["id"]: p for p in m["params"]}
    for p in m.get("presets") or []:
        if p["id"] == "default":
            continue
        s = {}
        for i, v in p["set"].items():
            if i not in by:
                continue
            t = src[i]["type"]
            v = colour(v) if t == "color" else bool(v) if t == "bool" else int(v) if t == "enum" else [tidy(x) for x in v] if t == "point" else tidy(v)
            q = by[i]
            if q["type"] in ("float", "angle") and abs(v - q["default"]) <= 0.0015 * (q["max"] - q["min"]):
                continue   # 0.1 % nudges carry no look
            if q["type"] in ("float", "angle"):
                g = q["step"] if (q["max"] - q["min"]) / q["step"] >= 100 else q["step"] / 10
                v = tidy(round(round(v / g) * g, 6))
            if v != q["default"]:
                s[by[i]["id"]] = v
                if by[i]["type"] in ("float", "angle"):
                    by[i]["min"], by[i]["max"] = min(by[i]["min"], v), max(by[i]["max"], v)
        if s:
            name = p["name"] if isinstance(p["name"], str) else p["name"].get("en", p["id"])
            out.append({"name": name[:50], "params": s})
    return out


def build(folder, modes=None):
    conv, stages, used = glsl2sksl.effect(folder, modes)
    m = conv.m
    ps, by, toggles = params(conv, used)
    # Section switches steer the panel, the shader only has to know them.
    declared = {x for g in re.findall(r"uniform \w+ ([\w,]+);", stages[-1]) for x in g.split(",")}
    head = ",".join(t for t in toggles if t not in declared)
    if head:
        stages[-1] = stages[-1].replace("uniform float2 size", f"uniform float {head};\nuniform float2 size", 1)
    desc = m["description"]["en"]
    e = {"id": slug(m["id"].split(".")[-1])[:40].strip("-"), "name": m["name"]["en"], "category": category(m), "description": desc[:500],
         "author": "aurea-plugins", "licence": "Independent implementation, no licence given", "version": 2}
    e["params"] = ps
    pr = presets(m, by)
    if pr:
        e["presets"] = pr
    if len(stages) > 1:
        e["passes"] = []
        for pas, s in zip(conv.plan, stages[:-1]):
            x = {"target": "T_" + pas["target"]}
            if conv.down[pas["target"]] > 1:
                x["downsample"] = conv.down[pas["target"]]
            x["sksl"] = s
            e["passes"].append(x)
    e["sksl"] = stages[-1]
    return e, conv


def run(a):
    i, n = map(int, a.shard.split("/"))
    modes = json.loads(Path(a.modes).read_text()) if a.modes else {}
    drop = json.loads(Path(a.exclude).read_text()) if a.exclude else {}
    out, log = Path(a.out) / "effects", []
    ids = sorted(p for p in Path(a.plugins).iterdir() if (p / "plugin.json").exists())[i::n]
    for p in ids:
        vendor = (p / ".vendor").read_text().strip()
        row = {"plugin": p.name, "vendor": vendor}
        try:
            if p.name in drop:
                raise glsl2sksl.Skip(drop[p.name])
            e, _ = build(p, modes.get(p.name))
            d = out / pack_name(vendor)
            d.mkdir(parents=True, exist_ok=True)
            text = json.dumps(e, ensure_ascii=False, separators=(",", ":"))
            (d / f"{p.name}.json").write_text(text)
            row.update(ok=True, params=len(e["params"]), bytes=len(text), category=e["category"])
        except glsl2sksl.Skip as x:
            row["skip"] = str(x)
        log.append(row)
    (Path(a.out) / f"log{i}.json").write_text(json.dumps(log))


def pack(a):
    out = Path(a.out)
    title = {}
    for f in sorted(out.glob("log*.json")):
        for r in json.loads(f.read_text()):
            title[pack_name(r["vendor"])] = (TITLES.get(r["vendor"], r["vendor"].replace("_", " ")), r["vendor"])
    items = []
    (out / "packs").mkdir(exist_ok=True)
    for d in sorted((out / "effects").iterdir()):
        files = sorted(d.glob("*.json"))
        parts = max(1, -(-len(files) // MAX_PER_PACK))
        size = -(-len(files) // parts)
        for k in range(parts):
            name = d.name + (f"-{'abcdefgh'[k]}" if parts > 1 else "")
            t, _ = title[d.name]
            contents, seen = [], set()
            path = out / "packs" / f"{name}.abmfx"
            cats = {}
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                for f in files[k * size:(k + 1) * size]:
                    e = json.loads(f.read_text())
                    s, q = e["id"], 2
                    while s in seen:
                        s, q = f"{e['id'][:37]}-{q}", q + 1
                    seen.add(s)
                    e["id"] = s
                    cats[e["category"]] = cats.get(e["category"], 0) + 1
                    info = zipfile.ZipInfo(f"{s}.json", (2026, 1, 1, 0, 0, 0))
                    info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                    z.writestr(info, json.dumps(e, ensure_ascii=False, separators=(",", ":")), compresslevel=9)
                    contents.append({"id": f"{name}.{s}", "name": e["name"], "version": e["version"], "plugin": f.stem})
            data = path.read_bytes()
            items.append({"kind": "effect", "name": name, "title": t + (f" {k + 1}" if parts > 1 else ""), "creator": "aurea-plugins",
                          "description": f"{len(contents)} effects of the {t} bundle from aurea-plugins, converted from AUREA GLSL to SkSL. "
                                         "Independent implementations, not affiliated with the named vendors.",
                          "tags": [c.capitalize() if c != "3d" else "3D" for c in sorted(cats, key=lambda c: -cats[c])[:6]],
                          "added": "2026-12-24T00:00:00Z", "file": f"effects/{name}/{name}.abmfx", "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest(), "minVersion": 86,
                          "credit": "aurea-plugins, independent implementations written from scratch", "contents": contents, "official": True})
    (out / "items.json").write_text(json.dumps(items, ensure_ascii=False, indent=1))
    print(len(items), "packs,", sum(len(i["contents"]) for i in items), "effects,", sum(i["bytes"] for i in items) >> 20, "MB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plugins")
    ap.add_argument("--out", required=True)
    ap.add_argument("--modes")
    ap.add_argument("--exclude")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--pack", action="store_true")
    a = ap.parse_args()
    pack(a) if a.pack else run(a)
