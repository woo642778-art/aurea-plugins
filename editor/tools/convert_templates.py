#!/usr/bin/env python3
"""Batch 9: convert restored template panels to editor template packs.

Input: a directory holding the 10 restored panel folders
(<pack>/plugin.json + main.js), recovered from
source-archive/aurea-plugins-3181-mobile-removed.tar.xz.b64.part-*
(sha256 00ef4940...; the 3094 useless-removed archive no longer
contains them). Output: editor/templates/<pack>.json, one
"template-pack" definition per panel.

Each template entry keeps the original catalog fields (name, layout,
anim, motif, palette, sizeRatio, align) and gains a concrete,
self-generated element list: normalized centre coordinates (0..1 of
comp width/height), sizes relative to comp width/height or the short
side ("base"), a colour *role* (primary/accent/bg/text or a literal),
a text field reference (title/subtitle/extra or a literal), and the
entrance animation + delay. The element geometry is the declarative
form of the panel's own tplGenerate/tplMotif layout code, so the host
only needs a generic "insert template" operation (create shape/text
layers from elements, apply anim keyframes) instead of running the
panel script. Dynamic parts (chart bars from the values field, map
stops, slideshow slots) are expanded at the field defaults and carry
a "dynamic" note naming the field that regenerates them.

No vendor assets: every shape is a primitive (rect/ellipse/star/
roundedSquare) and every text is a field default from the panel.
"""
import json
import math
import os
import re
import sys

PACKS = [
    "broadcast-templates", "chart-templates", "logo-reveal-templates",
    "lower-thirds-pack", "map-templates", "slideshow-templates",
    "social-media-templates", "sports-templates", "title-templates",
    "wedding-templates",
]


def rand(seed):
    s = (abs(round(seed)) % 2147483646) + 1
    while True:
        s = (s * 48271) % 2147483647
        yield s / 2147483647


def el(kind, name, x, y, color, anim="fade", delay=0.0, **kw):
    e = {"kind": kind, "name": name, "at": [round(x, 4), round(y, 4)],
         "color": color, "anim": anim, "delay": round(delay, 3)}
    e.update(kw)
    return e


def rect(name, x, y, w, h, color, anim="fade", delay=0.0, **kw):
    return el("rect", name, x, y, color, anim, delay,
              size=[round(w, 4), round(h, 4)], **kw)


def shape(name, form, x, y, d, color, anim="scalePop", delay=0.0, **kw):
    # d: diameter as a fraction of the short side (base = min(W,H)).
    return el("shape", name, x, y, color, anim, delay, form=form,
              diameter=round(d, 4), **kw)


def text(name, field, x, y, size, color, align="center", bold=False,
         anim="fade", delay=0.0, **kw):
    # size: font size as a fraction of the short side.
    return el("text", name, x, y, color, anim, delay, field=field,
              fontSize=round(size, 4), align=align, bold=bold, **kw)


def motif_elements(t, index):
    motif = t["motif"]
    out = []
    if motif == "none":
        return out
    if motif in ("bar", "underline"):
        out.append(rect("Accent Bar", 0.5, 0.59, 0.34, 0.008, "accent",
                        "maskReveal", 0.15))
    elif motif == "frame":
        out += [rect("Frame T", 0.5, 0.11, 0.86, 0.006, "accent", "fade", 0.1),
                rect("Frame B", 0.5, 0.89, 0.86, 0.006, "accent", "fade", 0.2),
                rect("Frame L", 0.07, 0.5, 0.0034, 0.78, "accent", "fade", 0.3),
                rect("Frame R", 0.93, 0.5, 0.0034, 0.78, "accent", "fade", 0.4)]
    elif motif in ("circles", "dots", "blocks"):
        r = rand(7 + index * 13)
        form = "roundedSquare" if motif == "blocks" else "ellipse"
        for i in range(10):  # default count 6 + 4
            x, y, d = next(r), next(r), (18 + next(r) * 70) / 1080
            out.append(shape(f"Motif {i+1}", form, x, y, d,
                             "accent" if i % 2 else "primary",
                             "scalePop", i * 0.06, opacity=70))
    elif motif in ("lines", "diagonal"):
        for i in range(5):
            out.append(rect(f"Line {i+1}", 0.5 + (i - 2) * 0.16, 0.5,
                            0.012, 0.9, "accent" if i % 2 else "primary",
                            "slideUp", i * 0.08, opacity=55,
                            rotation=24 if motif == "diagonal" else 0))
    elif motif == "ring":
        out.append(shape("Ring", "ellipse", 0.5, 0.5, 0.42, "accent",
                         "scalePop", 0, opacity=35))
    return out


def kind_elements(kind, t, fields):
    anim, size, align = t["anim"], t["sizeRatio"], t["align"]
    title = 0.085 * size
    sub = 0.032
    out = []
    if kind in ("title", "wedding"):
        # The panel placed aligned text at comp centre, so left/right
        # aligned titles clipped at the frame edge; anchor by align.
        ax = {"left": 0.08, "right": 0.92}.get(align, 0.5)
        out += [text("Kicker", "extra", ax, 0.33, sub * 0.9, "accent",
                     align, False, anim, 0),
                text("Title", "title", ax, 0.5, title, "text",
                     align, True, anim, 0.12),
                rect("Divider", ax if align == "center" else
                     ax + (0.08 if align == "left" else -0.08),
                     0.585, 0.16, 0.006, "accent", "maskReveal", 0.3),
                text("Subtitle", "subtitle", ax, 0.65, sub, "text",
                     align, False, anim, 0.35)]
    elif kind in ("lower", "broadcast"):
        out += [rect("Strap", 0.30, 0.82, 0.52, 0.13, "primary",
                     "slideLeft", 0),
                rect("Strap Accent", 0.045, 0.82, 0.012, 0.13, "accent",
                     "slideLeft", 0.08),
                text("Name", "title", 0.08, 0.798, 0.045, "text",
                     "left", True, "slideLeft", 0.15),
                text("Role", "subtitle", 0.08, 0.852, 0.026, "accent",
                     "left", False, "slideLeft", 0.25),
                text("Tag", "extra", 0.90, 0.10, 0.028, "accent",
                     "center", True, "scalePop", 0.3)]
        if kind == "broadcast":
            out += [rect("Ticker Bar", 0.5, 0.955, 1.0, 0.055, "accent",
                         "slideUp", 0.2),
                    text("Ticker", "extra", 0.75, 0.955, 0.026, "text",
                         "center", False, "fade", 0.3,
                         expression="scroll-left 220px/s, wrap 1.4*W")]
    elif kind == "social":
        out += [text("Hook", "title", 0.5, 0.16, 0.075 * size, "text",
                     "center", True, "scalePop", 0),
                rect("Caption Bar", 0.5, 0.80, 0.86, 0.10, "primary",
                     "slideUp", 0.15, opacity=88),
                text("Caption", "subtitle", 0.5, 0.80, 0.034, "text",
                     "center", True, "slideUp", 0.25),
                rect("CTA Pill", 0.5, 0.905, 0.52, 0.055, "accent",
                     "bounce", 0.4),
                text("CTA", "extra", 0.5, 0.905, 0.028, "text",
                     "center", True, "bounce", 0.45),
                rect("Progress", 0.02, 0.012, 0.04, 0.008, "accent",
                     "fade", 0, keyframes={"scaleX": [1, 24],
                                           "over": "dur+hold"})]
    elif kind == "logo":
        form = "ellipse" if t["motif"] == "ring" else "star"
        out += [shape("Logo Mark (replace me)", form, 0.5, 0.37, 0.30,
                      "accent", "spinIn", 0),
                text("Company", "title", 0.5, 0.60, title, "text",
                     "center", True, "tracking", 0.35),
                text("Tagline", "subtitle", 0.5, 0.70, sub, "accent",
                     "center", False, "fade", 0.55),
                text("Badge", "extra", 0.5, 0.77, sub * 0.8, "text",
                     "center", False, "fade", 0.7)]
    elif kind == "slideshow":
        n = 6
        out.append(text("Title", "title", 0.5, 0.12, title * 0.8, "text",
                        "center", True, anim, 0))
        for i in range(n):
            out.append(rect(f"Photo {i+1} (replace me)", 0.5, 0.54,
                            0.72, 0.58, "primary" if i % 2 else "accent",
                            "fade", 0, opacity=92,
                            slot={"index": i, "of": n,
                                  "dynamic": "count option"},
                            keyframes={"scale": [104, 112]}))
            out.append(text(f"Caption {i+1}", "subtitle", 0.5, 0.88, sub,
                            "text", "center", False, "slideUp", 0.1,
                            prefix=f"{i+1} / {n}  ",
                            slot={"index": i, "of": n}))
        out.append(text("Date", "extra", 0.5, 0.94, sub * 0.85, "accent",
                        "center", False, "fade", 0.3))
    elif kind == "sports":
        out += [rect("Score Bug", 0.24, 0.88, 0.42, 0.11, "primary",
                     "slideLeft", 0),
                text("Matchup", "title", 0.5, 0.5, title * 0.9, "text",
                     "center", True, "scalePop", 0.1,
                     template="{title}  vs  {subtitle}"),
                text("Score", "extra", 0.24, 0.88, 0.04, "accent",
                     "center", True, "slideLeft", 0.2),
                rect("Slash", 0.5, 0.62, 0.5, 0.02, "accent",
                     "maskReveal", 0.3)]
    elif kind == "chart":
        vals = [float(v) for v in fields["subtitle"][2].split(",")
                if v.strip()] or [40, 70, 55, 90]
        labels = [s.strip() for s in fields["extra"][2].split(",")]
        max_v = max(vals + [1])
        bw = 0.62 / len(vals)
        out += [text("Chart Title", "title", 0.5, 0.14, title * 0.75,
                     "text", "center", True, "fade", 0),
                rect("Axis", 0.5, 0.82, 0.72, 0.005, "accent",
                     "fade", 0.1)]
        for j, v in enumerate(vals):
            bh = (v / max_v) * 0.52
            bx = 0.19 + bw * (j + 0.5)
            out.append(rect(f"Bar {j+1}", bx, 0.82 - bh / 2, bw * 0.62, bh,
                            "accent" if j % 2 else "primary", "fade",
                            0.15 + j * 0.12,
                            dynamic="subtitle values (comma)",
                            keyframes={"scaleY": [0.04, 1]}))
            out.append(text(f"Value {j+1}", None, bx, 0.82 - bh - 0.035,
                            sub, "text", "center", True, "fade",
                            0.3 + j * 0.12, literal=str(int(v))))
            out.append(text(f"Label {j+1}", None, bx, 0.865, sub * 0.9,
                            "accent", "center", False, "fade",
                            0.3 + j * 0.12,
                            literal=labels[j] if j < len(labels)
                            else f"Item {j+1}"))
    elif kind == "map":
        stops = [s.strip() for s in fields["subtitle"][2].split(",")
                 if s.strip()] or ["Start", "Middle", "End"]
        for g in range(9):
            out.append(rect(f"Grid V{g}", (g + 1) / 10, 0.5, 0.001, 0.8,
                            "primary", "fade", 0, opacity=28))
            out.append(rect(f"Grid H{g}", 0.5, (g + 1) / 10, 0.9, 0.002,
                            "primary", "fade", 0, opacity=28))
        r = rand(7)  # seed + template index applied by host
        pts = []
        for s, name in enumerate(stops):
            frac = 0.5 if len(stops) == 1 else s / (len(stops) - 1)
            px = 0.14 + 0.72 * frac
            py = 0.62 - 0.34 * math.sin(s * 1.15) + (next(r) - 0.5) * 0.06
            pts.append((px, py))
            out.append(shape(f"Pin {s+1}", "ellipse", px, py, 0.055,
                             "accent", "bounce", 0.25 + s * 0.35,
                             dynamic="subtitle stops (comma)"))
            out.append(text(f"Stop {s+1}", None, px, py - 0.075, sub,
                            "text", "center", True, "fade",
                            0.4 + s * 0.35, literal=name))
        for s in range(len(pts) - 1):
            for d in range(1, 7):
                fx = pts[s][0] + (pts[s + 1][0] - pts[s][0]) * d / 7
                fy = pts[s][1] + (pts[s + 1][1] - pts[s][1]) * d / 7
                out.append(shape("Route Dot", "ellipse", fx, fy, 0.016,
                                 "primary", "fade",
                                 0.3 + s * 0.35 + d * 0.04))
        out += [text("Route Title", "title", 0.5, 0.12, title * 0.8,
                     "text", "center", True, "fade", 0),
                text("Route Note", "extra", 0.5, 0.90, sub, "accent",
                     "center", False, "fade", 0.4)]
    return out


SIGNATURES = {
    "wedding": [shape("Signature Ring L", "ellipse", 0.445, 0.20, 0.11,
                      "accent", "scalePop", 0.2),
                shape("Signature Ring R", "ellipse", 0.555, 0.20, 0.11,
                      "primary", "scalePop", 0.32),
                rect("Signature Double Rule", 0.5, 0.735, 0.30, 0.003,
                     "accent", "maskReveal", 0.5),
                rect("Signature Double Rule 2", 0.5, 0.75, 0.22, 0.003,
                     "accent", "maskReveal", 0.58)],
    "title": [rect("Signature Chapter Rule", 0.08, 0.5, 0.006, 0.42,
                   "accent", "slideUp", 0.1),
              text("Signature Chapter", None, 0.08, 0.23, 0.04, "accent",
                   "center", True, "fade", 0.25, literal="01")],
    "lower": [rect("Signature Name Sweep", 0.30, 0.895, 0.52, 0.006,
                   "accent", "maskReveal", 0.35),
              shape("Signature Role Dot", "ellipse", 0.075, 0.82, 0.035,
                    "accent", "scalePop", 0.4)],
    "broadcast": [rect("Signature Live Bug", 0.925, 0.075, 0.10, 0.045,
                       "#C8102E", "scalePop", 0.15),
                  text("Signature Live Text", None, 0.925, 0.075, 0.032,
                       "#FFFFFF", "center", True, "fade", 0.25,
                       literal="LIVE"),
                  rect("Signature Clock Strap", 0.925, 0.125, 0.10, 0.04,
                       "primary", "slideUp", 0.3)],
    "social": [rect("Signature Safe Top", 0.5, 0.045, 0.92, 0.004,
                    "accent", "fade", 0.1, opacity=45),
               rect("Signature Safe Bottom", 0.5, 0.955, 0.92, 0.004,
                    "accent", "fade", 0.1, opacity=45),
               text("Signature Handle", None, 0.16, 0.07, 0.028,
                    "accent", "left", True, "slideLeft", 0.3,
                    literal="@yourhandle")],
    "logo": [shape("Signature Reveal Ring", "ellipse", 0.5, 0.37, 0.40,
                   "primary", "scalePop", 0.05, opacity=40)],
    "slideshow": [rect(f"Signature Sprocket T{i}", 0.06 + i * 0.08, 0.03,
                       0.03, 0.02, "text", "fade", 0.1, opacity=50)
                  for i in range(12)],
    "sports": [rect("Signature Diagonal", 0.5, 0.5, 0.9, 0.012, "accent",
                    "maskReveal", 0.2, rotation=-8, opacity=60)],
    "chart": [rect("Signature Gridline", 0.5, 0.56, 0.72, 0.002, "accent",
                   "fade", 0.1, opacity=40)],
    "map": [shape("Signature Compass", "ellipse", 0.92, 0.12, 0.07,
                  "accent", "scalePop", 0.2, opacity=70)],
}


def parse_pack(src_dir, pack):
    manifest = json.load(open(os.path.join(src_dir, pack, "plugin.json")))
    main = open(os.path.join(src_dir, pack, "main.js")).read()
    catalog = json.loads(re.search(r"var TPL_CATALOG = (\[.*?\]);\n",
                                   main, re.S).group(1))
    kind = re.search(r'TPL_KIND = "([^"]+)"', main).group(1)
    field_list = json.loads(re.search(r"TPL_FIELDS = (\[.*?\]);", main,
                                      re.S).group(1))
    fields = {f[0]: f for f in field_list}
    # Option defaults from the panel UI definition.
    options = {}

    def walk(controls):
        for c in controls:
            if c.get("type") in ("ruler", "toggle", "choice", "color"):
                options[c["id"]] = {"label": c.get("label"),
                                    "type": c["type"],
                                    "default": c.get("default")}
            walk(c.get("children", []))
    walk(manifest["ui"]["panels"][0]["controls"])

    templates = []
    for i, entry in enumerate(catalog):
        name, layout, anim, motif, pal, size, align = entry
        t = {"name": name, "layout": layout, "anim": anim, "motif": motif,
             "palette": {"primary": pal[0], "accent": pal[1],
                         "bg": pal[2], "text": pal[3]},
             "sizeRatio": size, "align": align}
        elements = [rect("Background", 0.5, 0.5, 1.0, 1.0, "bg",
                         "fade", 0, optional="showBg")]
        elements += motif_elements(t, i)
        elements += kind_elements(kind, t, fields)
        elements += SIGNATURES.get(kind, [])
        t["elements"] = elements
        templates.append(t)

    return {
        "id": manifest["id"],
        "name": manifest["name"]["en"],
        "category": "Templates",
        "kind": "template-pack",
        "version": manifest["version"],
        "description": manifest["description"]["en"],
        "x-template": {
            "templateKind": kind,
            "source": "restored panel (3181 archive), declarative "
                      "conversion; panel script not carried over",
            "fields": [{"id": f[0], "label": f[1], "default": f[2]}
                       for f in field_list],
            "options": options,
            "insert": "host creates one layer per element ([TPL] "
                      "prefix), resolves colour roles from the "
                      "template palette (or option colours when "
                      "tplUsePal is off), text from fields, entrance "
                      "anim keyframes over tplDur with per-element "
                      "delay, hold tplHold, fade out tplOutDur",
        },
        "templates": templates,
    }


def main():
    src = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "templates")
    os.makedirs(out_dir, exist_ok=True)
    total = 0
    for pack in PACKS:
        definition = parse_pack(src, pack)
        path = os.path.join(out_dir, pack + ".json")
        with open(path, "w") as fh:
            json.dump(definition, fh, ensure_ascii=False, indent=1)
        n = len(definition["templates"])
        total += n
        elems = sum(len(t["elements"]) for t in definition["templates"])
        print(f"{pack}: {n} templates, {elems} elements -> {path}")
    print(f"total {total} templates in {len(PACKS)} packs")


if __name__ == "__main__":
    main()
