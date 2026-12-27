#!/usr/bin/env python3
"""Validate editor template packs and render preview contact sheets.

Usage: python3 tools/template_preview.py [templatesDir] [pngDir]
Renders the first template of each pack at 640x360 from its element
list (settled state, animations not evaluated) and checks every
element of every template for schema sanity. This is an offline
layout check, not a host render.
"""
import glob
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROLES = {"primary", "accent", "bg", "text"}
ANIMS = {"fade", "blurIn", "scalePop", "bounce", "spinIn", "tracking",
         "slideLeft", "slideUp", "maskReveal", "typewriter"}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def check(pack):
    problems = []
    fields = {f["id"] for f in pack["x-template"]["fields"]}
    for t in pack["templates"]:
        for role in ROLES:
            if not t["palette"][role].startswith("#"):
                problems.append(f"{t['name']}: bad palette {role}")
        if t["anim"] not in ANIMS:
            problems.append(f"{t['name']}: unknown anim {t['anim']}")
        for e in t["elements"]:
            if e["color"] not in ROLES and not e["color"].startswith("#"):
                problems.append(f"{t['name']}/{e['name']}: bad colour")
            if e["anim"] not in ANIMS:
                problems.append(f"{t['name']}/{e['name']}: bad anim")
            x, y = e["at"]
            if not (-0.2 <= x <= 1.2 and -0.2 <= y <= 1.2):
                problems.append(f"{t['name']}/{e['name']}: at {e['at']}")
            if e["kind"] == "text":
                if e.get("field") and e["field"] not in fields:
                    problems.append(f"{t['name']}/{e['name']}: field")
                if not e.get("field") and not e.get("literal") \
                        and not e.get("template"):
                    problems.append(f"{t['name']}/{e['name']}: no text")
            if e["kind"] == "rect" and (e["size"][0] <= 0
                                        or e["size"][1] <= 0):
                problems.append(f"{t['name']}/{e['name']}: size")
            if e["kind"] == "shape" and e["diameter"] <= 0:
                problems.append(f"{t['name']}/{e['name']}: diameter")
    return problems


def render(pack, t, w=640, h=360):
    img = Image.new("RGB", (w, h), hex_rgb(t["palette"]["bg"]))
    draw = ImageDraw.Draw(img, "RGBA")
    defaults = {f["id"]: f["default"]
                for f in pack["x-template"]["fields"]}
    base = min(w, h)
    for e in t["elements"]:
        if e.get("slot") and e["slot"]["index"] > 0:
            continue  # slideshow: show first slot only
        col = hex_rgb(t["palette"][e["color"]]
                      if e["color"] in ROLES else e["color"])
        alpha = int(255 * e.get("opacity", 100) / 100)
        fill = col + (alpha,)
        cx, cy = e["at"][0] * w, e["at"][1] * h
        if e["kind"] == "rect":
            ew, eh = e["size"][0] * w, e["size"][1] * h
            if e.get("rotation"):
                r = math.radians(e["rotation"])
                pts = []
                for dx, dy in ((-ew/2, -eh/2), (ew/2, -eh/2),
                               (ew/2, eh/2), (-ew/2, eh/2)):
                    pts.append((cx + dx * math.cos(r) - dy * math.sin(r),
                                cy + dx * math.sin(r) + dy * math.cos(r)))
                draw.polygon(pts, fill=fill)
            else:
                draw.rectangle([cx - ew/2, cy - eh/2, cx + ew/2,
                                cy + eh/2], fill=fill)
        elif e["kind"] == "shape":
            d = e["diameter"] * base
            if e["form"] == "star":
                pts = []
                for i in range(10):
                    ang = -math.pi / 2 + i * math.pi / 5
                    rad = d / 2 if i % 2 == 0 else d / 4.4
                    pts.append((cx + rad * math.cos(ang),
                                cy + rad * math.sin(ang)))
                draw.polygon(pts, fill=fill)
            elif e["form"] == "roundedSquare":
                draw.rounded_rectangle([cx - d/2, cy - d/2, cx + d/2,
                                        cy + d/2], radius=d * 0.2,
                                       fill=fill)
            else:
                draw.ellipse([cx - d/2, cy - d/2, cx + d/2, cy + d/2],
                             fill=fill)
        elif e["kind"] == "text":
            txt = e.get("literal") or defaults.get(e.get("field"), "")
            if e.get("template"):
                txt = e["template"].format(**defaults)
            txt = e.get("prefix", "") + txt
            size = max(8, int(e["fontSize"] * base))
            try:
                font = ImageFont.truetype(
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans"
                    + ("-Bold" if e["bold"] else "") + ".ttf", size)
            except OSError:
                font = ImageFont.load_default()
            anchor = {"left": "lm", "right": "rm"}.get(e["align"], "mm")
            draw.text((cx, cy), txt, font=font, fill=fill, anchor=anchor)
    return img


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    tdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        here, "..", "templates")
    png_dir = sys.argv[2] if len(sys.argv) > 2 else None
    if png_dir:
        os.makedirs(png_dir, exist_ok=True)
    total = problems = 0
    sheet = Image.new("RGB", (640 * 2, 360 * 5), (24, 24, 24))
    for i, path in enumerate(sorted(glob.glob(os.path.join(tdir,
                                                           "*.json")))):
        pack = json.load(open(path))
        bad = check(pack)
        problems += len(bad)
        for b in bad[:5]:
            print("PROBLEM", pack["id"], b)
        total += len(pack["templates"])
        img = render(pack, pack["templates"][0])
        sheet.paste(img, ((i % 2) * 640, (i // 2) * 360))
        if png_dir:
            img.save(os.path.join(
                png_dir, os.path.basename(path)[:-5] + ".png"))
        print(f"{pack['name']}: {len(pack['templates'])} templates, "
              f"preview '{pack['templates'][0]['name']}', "
              f"problems {len(bad)}")
    if png_dir:
        sheet.save(os.path.join(png_dir, "contact-sheet.png"))
    print(f"total {total} templates, problems {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
