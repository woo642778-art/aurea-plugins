#!/usr/bin/env python3
"""Golden vectors for patch 0030 (template catalog insert execution).

Reference implementation of the host insert mapping for the template
packs in editor/templates/ (10 packs, 296 templates, 5,652 elements):
template element -> host layer spec (geometry in comp pixels, timing,
resolved colour, text content, entrance/hold/out keyframes).  The
Kotlin port is library/TemplateInsert.kt; its JUnit test embeds values
from verify/golden_template_insert.json, drift-checked by
tools/golden_template_insert_check.py.  Kotlin is not executed here
(no JVM locally -- compile/JUnit are not-run until CI).

Mapping contract (x-template.insert, made concrete):
* one layer per element, label "[TPL] <element name>", in element
  order (later elements on top); optional=showBg elements are skipped
  when showBg is off, motif elements (Motif/Accent Bar/Frame/Ring/
  Line, exactly the converter's motif_elements names) when showMotif
  is off.
* geometry: at is a normalized centre; rect size is a fraction of
  comp W/H; shape diameter and text fontSize are fractions of the
  short side.  Overall scale scales positions about the comp centre
  and sizes uniformly; offset is a fraction of comp W/H.
* colour roles resolve from the template palette, or from the option
  colours when usePalette is off; literal colours pass through.
  Element opacity and the layer-opacity option multiply into the
  opacity keyframe base value.
* text content: prefix + (template "{field}" substitution | literal |
  field value).  Host text size is font_px/3 (renderer multiplies by
  3, see NovaTemplate.kt); bold selects font weight 700.
* timing: entrance over dur starting at the element delay, hold,
  fade out over outDur.  Slideshow slot elements sequence: slot i
  occupies [i*(dur+hold), (i+1)*(dur+hold)+outDur] and non-slot
  elements span the whole sequence.  Keyframe times are normalized
  to each layer's span; easing lives on the arrival key.
* entrance anims: fade (opacity), slideLeft/slideUp (location +
  opacity), scalePop (scale overshoot + opacity), maskReveal
  (scaleX 0->1), bounce (location drop with back easing), tracking
  (scaleX 1.3->1 + opacity; host has no letter-spacing property),
  spinIn (rotation -180deg->rest + scale + opacity), blurIn (scale
  1.15->1 + opacity; no per-layer blur without an effect), typewriter
  (stepped opacity).  Element keyframes (scale percent, scaleY,
  scaleX over dur+hold) replace the entrance scale track.
* expression "scroll-left Npx/s": location keys from the element
  centre to centre - N*span; wrap is not representable as keyframes
  and is dropped (recorded residual).

Re-run: python3 editor/tools/gen_golden_template_insert.py
"""
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS = [
    "broadcast-templates", "chart-templates", "logo-reveal-templates",
    "lower-thirds-pack", "map-templates", "slideshow-templates",
    "social-media-templates", "sports-templates", "title-templates",
    "wedding-templates",
]
MOTIF_PREFIXES = ("Motif ", "Accent Bar", "Frame ", "Ring", "Line ")
EASE_OUT = "cubicBezier 0.0 0.0 0.58 1.0"
HOLD_EASING = "step 1 0"


def load_pack(name):
    with open(os.path.join(ROOT, "templates", name + ".json")) as fh:
        return json.load(fh)


def default_options(pack):
    opts = pack["x-template"]["options"]
    return {
        "fields": {f["id"]: f["default"]
                   for f in pack["x-template"]["fields"]},
        "usePalette": opts["tplUsePal"]["default"],
        "primary": opts["tplPrimary"]["default"],
        "accent": opts["tplAccent"]["default"],
        "bg": opts["tplBg"]["default"],
        "textColor": opts["tplTextColor"]["default"],
        "showBg": opts["tplShowBg"]["default"],
        "showMotif": opts["tplShowMotif"]["default"],
        "opacity": opts["tplOpacity"]["default"],
        "fontSize": opts["tplFontSize"]["default"],
        "scale": opts["tplScale"]["default"],
        "offX": opts["tplOffX"]["default"] / 100.0,
        "offY": opts["tplOffY"]["default"] / 100.0,
        "dur": opts["tplDur"]["default"],
        "hold": opts["tplHold"]["default"],
        "out": opts["tplOutDur"]["default"],
        "ease": EASE_OUT,
    }


def resolve_color(element, template, options):
    role = element["color"]
    if role in ("primary", "accent", "bg", "text"):
        if options["usePalette"]:
            return template["palette"][role]
        return {"primary": options["primary"],
                "accent": options["accent"], "bg": options["bg"],
                "text": options["textColor"]}[role]
    return role


def text_content(element, options):
    if "template" in element:
        body = re.sub(r"\{(\w+)\}",
                      lambda m: options["fields"].get(m.group(1), ""),
                      element["template"])
    elif "literal" in element:
        body = element["literal"]
    else:
        body = options["fields"].get(element.get("field", ""), "")
    return element.get("prefix", "") + body


def layer_specs(pack, template, width, height, start_ms, options):
    """Reference mapping; returns one spec dict per inserted layer."""
    dur, hold, out = options["dur"], options["hold"], options["out"]
    elements = [e for e in template["elements"]
                if not (e.get("optional") == "showBg"
                        and not options["showBg"])
                and not (not options["showMotif"]
                         and e["name"].startswith(MOTIF_PREFIXES))]
    slots = max([e["slot"]["of"] for e in elements if "slot" in e],
                default=0)
    max_delay = max([e["delay"] for e in elements], default=0.0)
    total = (slots * (dur + hold) + out if slots
             else max_delay + dur + hold + out)
    scale = options["scale"] / 100.0
    short = min(width, height)
    specs = []
    for e in elements:
        if "slot" in e:
            layer_start = start_ms + e["slot"]["index"] * (dur + hold) * 1000
            span = dur + hold + out
        else:
            layer_start = start_ms
            span = total
        layer_end = layer_start + span * 1000
        cx = (width / 2 + (e["at"][0] * width - width / 2) * scale
              + options["offX"] * width)
        cy = (height / 2 + (e["at"][1] * height - height / 2) * scale
              + options["offY"] * height)
        base_opacity = (e.get("opacity", 100) / 100.0
                        * options["opacity"] / 100.0)
        spec = {
            "label": "[TPL] " + e["name"],
            "kind": e["kind"],
            "startMs": round(layer_start),
            "endMs": round(layer_end),
            "center": [cx, cy],
            "color": resolve_color(e, template, options),
            "baseOpacity": base_opacity,
            "rotation": e.get("rotation", 0),
        }
        if e["kind"] == "rect":
            spec["size"] = [e["size"][0] * width * scale,
                            e["size"][1] * height * scale]
            spec["shape"] = ".rect"
        elif e["kind"] == "shape":
            d = e["diameter"] * short * scale
            spec["size"] = [d, d]
            spec["shape"] = {"ellipse": ".circle",
                             "roundedSquare": ".roundrect",
                             "star": ".star"}[e["form"]]
        else:
            spec["content"] = text_content(e, options)
            spec["fontPx"] = (e["fontSize"] * short * scale
                              * options["fontSize"] / 100.0)
            spec["align"] = e["align"]
            spec["bold"] = e["bold"]

        def t(sec):
            return sec / span if span > 0 else 0.0

        delay = e["delay"]
        ease = options["ease"]
        # Opacity: entrance fade (or typewriter steps), hold, fade out.
        opacity = []
        if e["anim"] == "typewriter":
            steps = 4
            for i in range(steps + 1):
                opacity.append([t(delay + dur * i / steps),
                                base_opacity * i / steps,
                                HOLD_EASING if i else None])
        else:
            if delay > 0:
                opacity.append([0.0, 0.0, None])
                opacity.append([t(delay), 0.0, None])
            else:
                opacity.append([0.0, 0.0, None])
            opacity.append([t(delay + dur), base_opacity, ease])
        if out > 0:
            opacity.append([t(span - out), base_opacity, None])
            opacity.append([1.0, 0.0, ease])
        spec["opacityKeys"] = opacity

        # Location entrance / ticker scroll.
        location = None
        if "expression" in e:
            m = re.search(r"scroll-left ([\d.]+)px/s", e["expression"])
            speed = float(m.group(1)) if m else 0.0
            location = [[0.0, [cx, cy], None],
                        [1.0, [cx - speed * span, cy], None]]
        elif e["anim"] in ("slideLeft", "slideUp", "bounce"):
            if e["anim"] == "slideLeft":
                start = [cx - 0.08 * width, cy]
            elif e["anim"] == "slideUp":
                start = [cx, cy + 0.06 * height]
            else:
                start = [cx, cy - 0.12 * height]
            location = []
            if delay > 0:
                location.append([0.0, start, None])
            location.append([t(delay), start, None])
            location.append([t(delay + dur), [cx, cy], ease])
        if location:
            spec["locationKeys"] = location

        # Scale entrance / element keyframes.
        scale_keys = None
        kf = e.get("keyframes") or {}
        if "scale" in kf:
            a, b = kf["scale"][0] / 100.0, kf["scale"][1] / 100.0
            scale_keys = [[t(delay), [a, a], None],
                          [t(delay + dur + hold), [b, b], None]]
        elif "scaleY" in kf:
            scale_keys = [[t(delay), [1.0, kf["scaleY"][0]], None],
                          [t(delay + dur), [1.0, kf["scaleY"][1]], ease]]
        elif "scaleX" in kf:
            scale_keys = [[t(delay), [kf["scaleX"][0], 1.0], None],
                          [t(delay + dur + hold),
                           [kf["scaleX"][1], 1.0], None]]
        elif e["anim"] == "scalePop":
            scale_keys = [[t(delay), [0.0, 0.0], None],
                          [t(delay + dur * 0.7), [1.08, 1.08], ease],
                          [t(delay + dur), [1.0, 1.0], ease]]
        elif e["anim"] == "maskReveal":
            scale_keys = [[t(delay), [0.0, 1.0], None],
                          [t(delay + dur), [1.0, 1.0], ease]]
        elif e["anim"] == "tracking":
            scale_keys = [[t(delay), [1.3, 1.0], None],
                          [t(delay + dur), [1.0, 1.0], ease]]
        elif e["anim"] == "blurIn":
            scale_keys = [[t(delay), [1.15, 1.15], None],
                          [t(delay + dur), [1.0, 1.0], ease]]
        elif e["anim"] == "spinIn":
            scale_keys = [[t(delay), [0.5, 0.5], None],
                          [t(delay + dur), [1.0, 1.0], ease]]
            spec["rotationKeys"] = [
                [t(delay), spec["rotation"] - 180.0, None],
                [t(delay + dur), float(spec["rotation"]), ease]]
        if scale_keys:
            spec["scaleKeys"] = scale_keys
        specs.append(spec)
    return specs


def main():
    samples = {}
    for name in PACKS:
        pack = load_pack(name)
        template = pack["templates"][0]
        samples[name] = {
            "template": template["name"],
            "layers": layer_specs(pack, template, 1920, 1080, 1000,
                                  default_options(pack)),
        }
    # Variants exercising options, slots, element keyframes, ticker.
    title = load_pack("title-templates")
    opts = default_options(title)
    opts["fields"] = {"title": "Hello", "subtitle": "World",
                      "extra": "2026"}
    opts["showBg"] = False
    opts["showMotif"] = False
    opts["usePalette"] = False
    opts["scale"] = 50
    opts["opacity"] = 80
    samples["title-variant"] = {
        "template": title["templates"][0]["name"],
        "layers": layer_specs(title, title["templates"][0], 1080, 1920,
                              0, opts),
    }
    # Aggregate over all 296 templates at defaults.
    total_templates = total_elements = total_layers = 0
    anims = {}
    for name in PACKS:
        pack = load_pack(name)
        for template in pack["templates"]:
            total_templates += 1
            total_elements += len(template["elements"])
            specs = layer_specs(pack, template, 1920, 1080, 0,
                                default_options(pack))
            total_layers += len(specs)
            for e in template["elements"]:
                anims[e["anim"]] = anims.get(e["anim"], 0) + 1
            for s in specs:
                assert all(math.isfinite(v) for v in s["center"])
                assert s["endMs"] > s["startMs"]
    golden = {
        "samples": samples,
        "aggregate": {
            "packs": len(PACKS),
            "templates": total_templates,
            "elements": total_elements,
            "layersAtDefaults": total_layers,
            "anims": anims,
        },
    }
    out = os.path.join(ROOT, "verify", "golden_template_insert.json")
    with open(out, "w") as fh:
        json.dump(golden, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {out}: {total_templates} templates, "
          f"{total_elements} elements, {total_layers} layers at defaults")


if __name__ == "__main__":
    main()
