#!/usr/bin/env python3
"""V3 pass, Sapphire group 2 (18 effects in claude-src/sx_all).

Research: Boris FX Sapphire AE documentation (borisfx.com/documentation/
sapphire/ae/<effect>/) for full original control sets, order, defaults,
ranges, enum options and inputs; see docs/research/sx_v3_part2.md.
Existing plugins already carried most original controls; this script
audits them against the docs, fixes the problems found, reorders so the
original controls come first in documented order (extensions after),
adds missing original controls wired in GLSL plus the Sapphire-common
Crop Input section, then applies the shared V3 extension via
claude_sx_v3_common.transform() and writes the AEP mapping
docs/aep/sapphire_part2.json. Idempotent (skips version 5.0.0 plugins,
still regenerates the mapping).

Fixes vs the pre-V3 plugins:
 * Glow/Glint/Rays family: Expand Borders default corrected to the
   documented off (was on).
 * S_GlowNoise: Noise Octaves default 1 (was 2), Jitter Frames 1 (was 0).
 * S_Gradient: Hue Shift range widened (documented "any"), Pre Offset
   Darks range -8..2 like Offset Darks.
 * S_Grain: Color/Bw Octaves default 1 (was 2), Bw Amplitude 0 (was
   0.05); frequency minimums per docs; missing Mask input + Mask Use /
   Blur Mask / Invert Mask / Opacity added and wired.
 * S_Grid: Grid Opacity range 0..1, Tele Lens Width 0.2..3, Z Dist
   min 0.01; Latitude/Swing/Roll labels without "(deg)".
 * S_HalfTone: Smooth Source 0 (was 0.02), labels Color1/Color0 and
   Dots Angle; Mask/Opacity added as for Grain.
 * S_HalfToneColor: Smooth Source 0, Saturation 1 (was 1.15);
   Mask/Opacity added.
 * S_KaleidoPolar: labels Rotate/Filter, Z Dist min 0.001, Angle
   Repeats min 0.01, Wrap options renamed No/Extend/Tile/Reflect
   (documented default Reflect); Mask/Opacity added.
 * S_LensFlare: Lens is a numeric flare-design selector in the
   original, not a named popup: changed to int 0..63 (preset values
   0..7 unchanged, shader already branches on the number). Added
   Hotspots, Atmosphere Detail, Flicker Randomness, Shift Out, Edge
   Scale Widths, Occlusion Scale Widths (wired); Occlusion Softness
   default 0.0224 (was 0.05), Diffraction Glow 0 (was 0.35).
 * S_LightLeak: added Offset Darks, Hue Shift, Flicker Freq, Random
   Motion, Random Frequency and per-element Speed/Midpoint/Noise Freq
   (all wired in both passes); Angle labels without "(deg)".
 * S_Mosaic: Pixel Frequency 40 (was 36), Smooth Colors 0 (was 0.35),
   Wrap options renamed as above, Mask label.
 * S_RackDefocus: Shape options are Circle/3 Sides/4 Sides/... in the
   original (was Circle/Polygon/Star/Square): options + shader mapping
   fixed, preset values remapped (Polygon->6 Sides, Star->6 Sides,
   Square->4 Sides); Bokeh default 0 (was 0.35) and label, Use Gamma
   1 (was 1.6), Rotate/Mask labels.
 * S_Rays: Use Source Chroma label, Rays Res options Full/1/2/1/4.
 * All: Sapphire-common Crop Input (Crop Top/Bottom/Left/Right) added,
   wired as a post-core mask back to the source outside the crop rect.
AE on-screen widget toggles (Show Glow Width, Show Glint Size, Show
Defocus Width, Show Rays Length, ...) have no render effect and are
omitted; documented in the research notes. Promo-visible defaults that
intentionally differ from the original (S_LightLeak Element1 centre in
the corner, S_RackDefocus Boost Highlights) are kept and documented.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_v3_common import transform  # noqa: E402

SLUGS = ("glint glint-rainbow glow glow-aura glow-darks glow-noise "
         "glow-rings gradient grain grid halftone halftone-color kaleido "
         "lens-flare light-leak mosaic rack-defocus rays").split()

# Original (documented) param ids per effect, in documented order. Used
# both to reorder params (originals first) and for the AEP mapping's
# extension flag. Everything else (fin*, v3* extensions, invented deep
# controls) is an extension. Crop + the v3 matte/background inputs map
# to documented Sapphire-common controls.
_GLOW_TAIL = ("showMode combine affectAlpha fromAlpha underSource lightBg "
              "srcOpacity bgBright invertMatte matteType expandBorders "
              "opacityMode atmoAmp atmoFreq atmoDetail atmoSeed")
_GLINT = ("bgLayer matteLayer brightness hueShift scaleColors brightX "
          "brightY brightD1 brightD2 threshold thrAdd thrBlur size sizeX "
          "sizeY sizeD1 sizeD2 {rgb} blurGlint affectAlpha fromAlpha "
          "underSource srcOpacity bgBright invertMatte matteType "
          "expandBorders opacityMode swapDiag")
ORIGINAL = {
    "glint": _GLINT.format(rgb="sizeRed sizeGreen sizeBlue"),
    "glint-rainbow": _GLINT.format(rgb="shiftOut shiftRed shiftBlue"),
    "glow": "bgLayer matteLayer brightness glowColor threshold thrAdd "
            "glowWidth widthX widthY widthRed widthGreen widthBlue "
            "subpixel " + _GLOW_TAIL,
    "glow-aura": "bgLayer matteLayer brightness glowColor outerBright "
                 "glowSat threshold thrAdd glowWidth frequency freqRed "
                 "freqGreen freqBlue phase phaseSpeed phaseRed phaseGreen "
                 "phaseBlue twist " + _GLOW_TAIL,
    "glow-darks": "bgLayer matteLayer darkness threshold glowSat glowWidth "
                  "widthX widthY showMode fromAlpha underSource srcOpacity "
                  "bgBright invertMatte matteType expandBorders opacityMode",
    "glow-noise": "bgLayer matteLayer brightness glowColor threshold thrAdd "
                  "glowWidth widthX widthY widthRed widthGreen widthBlue "
                  "subpixel noiseAmp noiseFreq noiseOctaves noiseSeed "
                  "noiseShift spreadSpeed jitterFrames " + _GLOW_TAIL,
    "glow-rings": "bgLayer matteLayer brightness glowColor threshold thrAdd "
                  "glowWidth widthX widthY widthRed widthGreen widthBlue "
                  "subpixel thickRed thickGreen thickBlue " + _GLOW_TAIL,
    "gradient": "startPoint endPoint preScaleLights preOffsetDarks startColor "
                "midEn1 midColor1 midEn2 midColor2 midEn3 midColor3 endColor "
                "scaleLights offsetDarks hueShift saturation swapColors "
                "brightness addNoise smoothCurve bgBright combine inOpacity "
                "outOpacity maskLayer maskUse maskBlur maskInvert",
    "grain": "colorScale colorAmp colorFreq redFreq greenFreq blueFreq "
             "colorOctaves bwAmp bwFreq bwOctaves seed jitterFrames "
             "maskLayer maskUse maskBlur maskInvert opacityMode",
    "grid": "boxes gridSize gridSizeX gridSizeY shift lineWidth "
            "hLineRelWidth vLineRelWidth majorSpacing majorLineWidth "
            "brightness gridColor gridOpacity latitude swing roll zDist "
            "teleLensWidth bgBright combine opacityMode maskLayer maskUse "
            "maskBlur maskInvert",
    "halftone": "dots dotsFreq dotsAngle dotsRelWidth dotsSharpness "
                "dotsLighten smoothSource color1 color0 dotsShift maskLayer "
                "maskUse maskBlur maskInvert opacityMode",
    "halftone-color": "dotsColor dotsFreq dotsAngle dotsRelWidth "
                      "dotsSharpness dotsLighten smoothSource saturation "
                      "dotsShift shiftRed shiftGreen shiftBlue maskLayer "
                      "maskUse maskBlur maskInvert opacityMode",
    "kaleido": "center zDist rotateAmt stretchX stretchY insideShiftY "
               "angleRepeats kaleidoAmt filterOn wrapMode maskLayer maskUse "
               "maskBlur maskInvert opacityMode",
    "lens-flare": "matteLayer lens scaleWidths relHeights raysRotate "
                  "hotspot hotspots pivot brightness flareColor gamma "
                  "saturation hueShift hotspotBright hotspotColor raysBright "
                  "raysNumScale raysLength raysThickness otherBright "
                  "otherColor otherWidth atmoAmp atmoFreq atmoDetail "
                  "atmoSeed atmoSpeed flickerAmp flickerSpeed "
                  "flickerRandomness blurFlare bgBright combine tintWhites "
                  "affectAlpha edgeWidth edgeFalloff edgeShiftOut "
                  "edgeScaleBright edgeScaleWidths occlusionSoftness "
                  "occlusionFrom invertOcclusion useColor diffractionGlow "
                  "glowWidth glowColor glowRadius occlusionScaleBright "
                  "occlusionScaleWidths performance opacityMode",
    "light-leak": "scaleLights offsetDarks leakColor hueShift saturation "
                  "gamma speed shift flickerAmp flickerFreq randomMotion "
                  "randomFreq seed bgBright combine affectAlpha glowBright "
                  "glowWidth glowThreshold "
                  + " ".join(
                      f"el{n}Enable size{n} relHeight{n} brightness{n} "
                      f"speed{n} angle{n} center{n} outerColor{n} "
                      f"midColor{n} centerColor{n} midpoint{n} softness{n} "
                      f"noiseAmp{n} noiseFreq{n}" for n in (1, 2, 3))
                  + " maskLayer maskUse maskBlur maskInvert",
    "mosaic": "pixFreq pixRelH pixShift smoothColors mixSrc wrapMode "
              "maskLayer maskUse maskInvert",
    "rack-defocus": "defocusMode defocusWidth relHeight irisShape roundness "
                    "irisRotate bokeh gaussBlur useGamma boostHi chromaDist "
                    "lensNoise edgeMode maskLayer maskUse maskInvert",
    "rays": "bgLayer matteLayer raysMode center raysLength lengthRed "
            "lengthGreen lengthBlue reverseRays raysBright raysDarkness "
            "blurRays blurRel raysColor darkColor biasOuter raysRes "
            "threshold thrAdd shimmerAmp shimmerFreq shimmerSeed "
            "shimmerShift shimmerSpeed atmoAmp atmoFreq atmoDetail atmoSeed "
            "affectAlpha fromAlpha underSource srcOpacity bgBright useChroma "
            "matteType blurMatte invertMatte expandBorders opacityMode "
            "showMode",
}
# v3-common params that correspond to documented Sapphire-common controls.
V3_ORIGINAL = {"v3Matte": "Matte", "v3Background": "Background",
               "v3MochaOpacity": "Mocha Opacity",
               "v3CombineMasks": "Combine Masks",
               "v3MatteUse": "Matte Use", "v3MatteInvert": "Invert Matte",
               "v3MatteFeather": "Blur Matte"}
CROP = [("cropTop", "Crop Top"), ("cropBottom", "Crop Bottom"),
        ("cropLeft", "Crop Left"), ("cropRight", "Crop Right")]
MASK_SLUGS = {"grain", "halftone", "halftone-color", "kaleido"}

# Post-core wrapper: Sapphire-common Crop Input for every effect, plus
# the original Mask/Opacity tail for effects that had no mask input, and
# an extra-hotspots approximation for S_LensFlare (AE lights have no
# equivalent here; shifted screen-blended copies, neutral at 0).
WRAP_HEAD = """
// ---- V3 part2 post-core (own maths): Crop Input subsection selection.
vec4 sx_p2_crop(vec4 q_c, vec2 q_uv) {
    float q_in = step(cropLeft, q_uv.x) * step(q_uv.x, 1.0 - cropRight)
               * step(cropTop, q_uv.y) * step(q_uv.y, 1.0 - cropBottom);
    if (q_in > 0.5) return q_c;
    return textureLod(aurea_source, q_uv, 0.0);
}
"""
WRAP_MASK = """
float sx_p2_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    vec2 q_o = vec2(maskBlur * 0.05);
    vec4 q_m = textureLod(maskLayer, aurea_layer_uv(q_uv), 0.0) * 0.4
        + textureLod(maskLayer, aurea_layer_uv(q_uv + vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(maskLayer, aurea_layer_uv(q_uv - vec2(q_o.x, 0.0)), 0.0) * 0.15
        + textureLod(maskLayer, aurea_layer_uv(q_uv + vec2(0.0, q_o.y)), 0.0) * 0.15
        + textureLod(maskLayer, aurea_layer_uv(q_uv - vec2(0.0, q_o.y)), 0.0) * 0.15;
    float q_v = (maskUse > 0.5) ? q_m.a
              : dot(max(q_m.rgb, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722));
    if (maskInvert > 0.5) q_v = 1.0 - q_v;
    return clamp(q_v, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_c = sx_p2_core(uv);
    q_c = mix(textureLod(aurea_source, uv, 0.0), q_c, sx_p2_mask(uv));
    if (opacityMode < 0.5) q_c.a = 1.0;  // All Opaque
    return sx_p2_crop(q_c, uv);
}
"""
WRAP_LENS = """
vec4 aurea_main(vec2 uv) {
    vec4 q_c = sx_p2_core(uv);
    float q_h = clamp(float(hotspots), 0.0, 2.0) * 0.5;
    if (q_h > 0.001) {
        vec4 q_a = sx_p2_core(uv + vec2(0.09, 0.035));
        vec4 q_b = sx_p2_core(uv - vec2(0.07, 0.05));
        q_c.rgb = max(q_c.rgb, max(q_a.rgb, q_b.rgb) * q_h);
        q_c.a = max(q_c.a, max(q_a.a, q_b.a) * q_h);
    }
    return sx_p2_crop(q_c, uv);
}
"""
WRAP_PLAIN = """
vec4 aurea_main(vec2 uv) { return sx_p2_crop(sx_p2_core(uv), uv); }
"""


def load(d):
    return json.loads((d / "plugin.json").read_text(encoding="utf-8"))


def save(d, m):
    (d / "plugin.json").write_text(json.dumps(m, indent=1), encoding="utf-8")


def param(m, pid):
    return next(p for p in m["params"] if p["id"] == pid)


def has(m, pid):
    return any(p["id"] == pid for p in m["params"])


def set_default(m, pid, value):
    """Set a param default and keep the Default preset in sync."""
    param(m, pid)["default"] = value
    for preset in m["presets"]:
        if preset["id"] == "default" and pid in preset["set"]:
            preset["set"][pid] = value


def add_params(m, new):
    """Append params (reorder() places them) + preset defaults."""
    for p in new:
        if has(m, p["id"]):
            continue
        m["params"].append(p)
        if p["type"] != "layerImage":
            for preset in m["presets"]:
                preset["set"].setdefault(p["id"], p["default"])


def flt(pid, label, default, lo, hi):
    return {"id": pid, "type": "float", "label": label,
            "default": default, "min": lo, "max": hi}


def patch(d, fname, pairs, slug):
    frag = d / fname
    g = frag.read_text(encoding="utf-8")
    for old, new in pairs:
        if new in g:
            continue
        assert old in g, (slug, fname, old[:60])
        g = g.replace(old, new, 1)
    frag.write_text(g, encoding="utf-8")


def fix(slug, d, m):
    ids = {p["id"] for p in m["params"]}
    # Documented Expand Borders default is off (glow/glint/rays family).
    if "expandBorders" in ids:
        set_default(m, "expandBorders", False)
    # Wrap/edge option naming (original: No / Tile / Reflect; the
    # Extend entry is ours). Indices/semantics unchanged.
    for pid in ("wrapMode", "edgeMode"):
        if pid in ids:
            param(m, pid)["options"] = ["No", "Extend", "Tile", "Reflect"]

    if slug == "glow-noise":
        set_default(m, "noiseOctaves", 1)
        param(m, "noiseOctaves")["max"] = 10
        set_default(m, "jitterFrames", 1)
    elif slug == "gradient":
        p = param(m, "hueShift"); p["min"], p["max"] = -5.0, 5.0
        p = param(m, "preOffsetDarks"); p["min"], p["max"] = -8.0, 2.0
    elif slug == "grain":
        set_default(m, "colorOctaves", 1)
        param(m, "colorOctaves")["max"] = 10
        set_default(m, "bwAmp", 0.0)
        set_default(m, "bwOctaves", 1)
        param(m, "bwOctaves")["max"] = 10
        param(m, "colorFreq")["min"] = 0.1
        param(m, "bwFreq")["min"] = 0.1
        for pid in ("redFreq", "greenFreq", "blueFreq"):
            param(m, pid)["min"] = 0.01
    elif slug == "grid":
        param(m, "gridOpacity")["max"] = 1.0
        p = param(m, "teleLensWidth"); p["min"], p["max"] = 0.2, 3.0
        param(m, "zDist")["min"] = 0.01
        for pid, label in (("latitude", "Latitude"), ("swing", "Swing"),
                           ("roll", "Roll")):
            param(m, pid)["label"] = label
    elif slug in ("halftone", "halftone-color"):
        set_default(m, "smoothSource", 0.0)
        param(m, "dotsAngle")["label"] = "Dots Angle"
        param(m, "dotsRelWidth")["min"] = 0.01
        if slug == "halftone":
            param(m, "color1")["label"] = "Color1"
            param(m, "color0")["label"] = "Color0"
        else:
            set_default(m, "saturation", 1.0)
    elif slug == "kaleido":
        param(m, "rotateAmt")["label"] = "Rotate"
        param(m, "filterOn")["label"] = "Filter"
        param(m, "zDist")["min"] = 0.001
        param(m, "angleRepeats")["min"] = 0.01
    elif slug == "lens-flare":
        lens = param(m, "lens")
        lens.update(type="int", default=0, min=0, max=63)
        lens.pop("options", None)
        set_default(m, "occlusionSoftness", 0.0224)
        set_default(m, "diffractionGlow", 0.0)
        add_params(m, [
            {"id": "hotspots", "type": "int", "label": "Hotspots",
             "default": 0, "min": 0, "max": 16},
            flt("atmoDetail", "Atmosphere Detail", 0.6, 0.0, 1.0),
            flt("flickerRandomness", "Flicker Randomness", 0.6, 0.0, 1.0),
            flt("edgeShiftOut", "Shift Out", 0.0, -1.0, 1.0),
            flt("edgeScaleWidths", "Edge Scale Widths", 1.2, 0.0, 10.0),
            flt("occlusionScaleWidths", "Occlusion Scale Widths", 1.0,
                0.0, 10.0),
        ])
        patch(d, "pass2.frag", [
            ("float q_edge_d = min(min(hotspot.x, 1.0 - hotspot.x), "
             "min(hotspot.y, 1.0 - hotspot.y));",
             "float q_edge_d = min(min(hotspot.x, 1.0 - hotspot.x), "
             "min(hotspot.y, 1.0 - hotspot.y)) + edgeShiftOut;"),
            ("float q_edge_scale = mix(1.0, edgeScaleBright, q_edge * 0.35);",
             "float q_edge_scale = mix(1.0, edgeScaleBright, q_edge * 0.35);\n"
             "    q_w *= mix(1.0, edgeScaleWidths, q_edge * 0.35)\n"
             "         * mix(1.0, occlusionScaleWidths, clamp(q_occ, 0.0, 1.0));"),
            ("float q_flick = 1.0 + flickerAmp * (0.6 * sin("
             "aurea.time.x * flickerSpeed * 6.2831)\n"
             "        + 0.4 * (fx_hash(",
             "float q_flick = 1.0 + flickerAmp * ("
             "1.5 * (1.0 - flickerRandomness) * sin("
             "aurea.time.x * flickerSpeed * 6.2831)\n"
             "        + (0.4 / 0.6) * flickerRandomness * (fx_hash("),
            ("+ vec2(aurea.time.x * atmoSpeed * 0.15, 0.0), 4);",
             "+ vec2(aurea.time.x * atmoSpeed * 0.15, 0.0),\n"
             "                            int(clamp(atmoDetail * 6.0 + 1.0, "
             "1.0, 8.0)));"),
        ], slug)
    elif slug == "light-leak":
        for n in (1, 2, 3):
            param(m, f"angle{n}")["label"] = f"Angle{n}"
        add_params(m, [
            flt("offsetDarks", "Offset Darks", 0.0, -8.0, 2.0),
            flt("hueShift", "Hue Shift", 0.0, -5.0, 5.0),
            flt("flickerFreq", "Flicker Freq", 4.0, 0.0, 40.0),
            flt("randomMotion", "Random Motion", 0.0, 0.0, 4.0),
            flt("randomFreq", "Random Frequency", 4.0, 0.0, 40.0),
        ] + [p for n in (1, 2, 3) for p in (
            flt(f"speed{n}", f"Speed{n}", 1.0, 0.0, 8.0),
            flt(f"midpoint{n}", f"Midpoint{n}", 0.5, 0.0, 1.0),
            flt(f"noiseFreq{n}", f"Noise Freq{n}", 1.5, 0.0, 20.0))])
        for fname in ("pass1.frag", "pass2.frag"):
            pairs = [
                ("float q_soft, float q_noise, float q_seed_off) {",
                 "float q_soft, float q_noise, float q_seed_off,\n"
                 "               float q_speed, float q_midpt, "
                 "float q_nfreq) {"),
                ("float q_t = aurea.time.x * speed;",
                 "float q_t = aurea.time.x * speed * q_speed;"),
                ("vec2 q_ctr = q_center + shift + q_dir * "
                 "sin(q_t * 0.16 + q_seed_off * 2.1) * 0.16;",
                 "vec2 q_ctr = q_center + shift + q_dir * "
                 "sin(q_t * 0.16 + q_seed_off * 2.1) * 0.16\n"
                 "        + randomMotion * 0.1 * vec2(\n"
                 "            sin(aurea.time.x * randomFreq + q_seed_off * 3.1),\n"
                 "            cos(aurea.time.x * randomFreq * 0.83 "
                 "+ q_seed_off * 1.7));"),
                ("float q_warp = sx_fbm(q_p(q_uv) * 2.2 +",
                 "float q_warp = sx_fbm(q_p(q_uv) * (2.2 * q_nfreq / 1.5) +"),
                ("vec3 q_col = (q_r < 0.5) ? mix(q_cen, q_mid, "
                 "q_soft01(q_r * 2.0))\n"
                 "                             : mix(q_mid, q_outer, "
                 "q_soft01((q_r - 0.5) * 2.0));",
                 "float q_mp = clamp(q_midpt, 0.01, 0.99);\n"
                 "    vec3 q_col = (q_r < q_mp) ? mix(q_cen, q_mid, "
                 "q_soft01(q_r / q_mp))\n"
                 "                             : mix(q_mid, q_outer, "
                 "q_soft01((q_r - q_mp) / (1.0 - q_mp)));"),
                ("sin(aurea.time.x * speed * 2.3 + seed * 20.0)",
                 "sin(aurea.time.x * speed * flickerFreq * 0.575 "
                 "+ seed * 20.0)"),
                ("sx_fbm(vec2(aurea.time.x * speed * 0.8, seed * 9.0), 3)",
                 "sx_fbm(vec2(aurea.time.x * speed * flickerFreq * 0.2, "
                 "seed * 9.0), 3)"),
                ("q_leak = sx_sat(q_leak, max(saturation, 0.0));\n"
                 "    return q_leak;",
                 "q_leak = q_huesat(q_leak, hueShift, 1.0);\n"
                 "    q_leak = sx_sat(q_leak, max(saturation, 0.0));\n"
                 "    return q_leak + vec3(offsetDarks);"),
            ]
            for n, off in ((1, "0.0"), (2, "1.0"), (3, "2.0")):
                pairs.append((
                    f"softness{n}, noiseAmp{n}, {off});",
                    f"softness{n}, noiseAmp{n}, {off}, speed{n}, "
                    f"midpoint{n}, noiseFreq{n});"))
            patch(d, fname, pairs, slug)
    elif slug == "mosaic":
        set_default(m, "pixFreq", 40.0)
        set_default(m, "smoothColors", 0.0)
        param(m, "maskLayer")["label"] = "Mask"
    elif slug == "rack-defocus":
        param(m, "irisShape")["options"] = (
            ["Circle"] + [f"{n} Sides" for n in range(3, 11)])
        for preset in m["presets"]:
            v = preset["set"].get("irisShape")
            if v in (1, 2, 3):  # Polygon/Star -> 6 Sides, Square -> 4
                preset["set"]["irisShape"] = 4 if v in (1, 2) else 2
        param(m, "irisRotate")["label"] = "Rotate"
        param(m, "bokeh")["label"] = "Bokeh"
        set_default(m, "bokeh", 0.0)
        set_default(m, "useGamma", 1.0)
        param(m, "maskLayer")["label"] = "Mask"
        patch(d, "pass2.frag", [(
            "float q_poly = cos(3.14159265 / max(float(irisPoints), 3.0))\n"
            "        / max(cos(mod(q_ang, 6.2831853 / max(float(irisPoints), "
            "3.0))\n"
            "              - 3.14159265 / max(float(irisPoints), 3.0)), 0.2);\n"
            "    int q_s = int(floor(irisShape + 0.5));\n"
            "    float q_r = 1.0;\n"
            "    if (q_s == 1) q_r = q_poly;\n"
            "    if (q_s == 2) q_r = 0.72 + 0.38 * "
            "abs(cos(q_ang * float(irisPoints) * 0.5));\n"
            "    if (q_s == 3) q_r = 1.0 / max(max(abs(cos(q_ang)), "
            "abs(sin(q_ang))), 0.2) * 0.82;",
            "int q_s = int(floor(irisShape + 0.5));\n"
            "    // Shape: 0 = Circle, n >= 1 = (n + 2) Sides; Iris Points\n"
            "    // (extension) sets the side count for Circle-blend looks.\n"
            "    float q_sides = (q_s == 0) ? max(float(irisPoints), 3.0)\n"
            "                                : float(q_s + 2);\n"
            "    float q_poly = cos(3.14159265 / q_sides)\n"
            "        / max(cos(mod(q_ang, 6.2831853 / q_sides)\n"
            "              - 3.14159265 / q_sides), 0.2);\n"
            "    float q_r = (q_s == 0) ? 1.0 : q_poly;")], slug)
    elif slug == "rays":
        param(m, "useChroma")["label"] = "Use Source Chroma"
        param(m, "useChroma")["max"] = 4.0
        param(m, "raysRes")["options"] = ["Full", "1/2", "1/4"]

    # Missing original Mask input + tail (grain/halftone/kaleido).
    if slug in MASK_SLUGS:
        add_params(m, [
            {"id": "maskLayer", "type": "layerImage", "label": "Mask",
             "default": None},
            {"id": "maskUse", "type": "enum", "label": "Mask Use",
             "default": 0, "options": ["Luma", "Alpha"]},
            flt("maskBlur", "Blur Mask", 0.05, 0.0, 2.0),
            {"id": "maskInvert", "type": "bool", "label": "Invert Mask",
             "default": False},
            {"id": "opacityMode", "type": "enum", "label": "Opacity",
             "default": 1, "options": ["All Opaque", "Normal",
                                        "As Premult"]},
        ])

    # Sapphire-common Crop Input section.
    add_params(m, [flt(pid, label, 0.0, 0.0, 0.49) for pid, label in CROP])

    # Reorder: original controls first in documented order (crop right
    # after them), then extensions, finishing section last.
    order = ORIGINAL[slug].split() + [c[0] for c in CROP]
    by_id = {p["id"]: p for p in m["params"]}
    missing = [pid for pid in order if pid not in by_id]
    assert not missing, (slug, missing)
    rest = [p for p in m["params"] if p["id"] not in set(order)]
    m["params"] = [by_id[pid] for pid in order] + rest

    # Pre-wrap final pass so transform() can wrap it again.
    frag = d / m["passes"][-1]["shader"]
    g = frag.read_text(encoding="utf-8")
    if "sx_p2_core" not in g:
        g, nsub = re.subn(r"vec4 aurea_main\(vec2 (\w+)\)",
                          r"vec4 sx_p2_core(vec2 \1)", g, count=1)
        assert nsub == 1, slug
        wrap = (WRAP_MASK if slug in MASK_SLUGS
                else WRAP_LENS if slug == "lens-flare" else WRAP_PLAIN)
        g += "\n" + WRAP_HEAD + wrap
        frag.write_text(g, encoding="utf-8")


_DEG_IDS = {"latitude", "swing", "roll", "angle1", "angle2", "angle3"}


def unit_scale(p):
    label = p["label"]
    if p["type"] == "angle" or p["id"] in _DEG_IDS or "(deg" in label:
        return "deg", 1
    if p["type"] == "point":
        return "screen", 1
    if "(%)" in label or label.endswith("%"):
        return "%", 1
    if "(px)" in label:
        return "px", 1
    if "(s)" in label:
        return "s", 1
    return None, 1


def main():
    mapping = []
    for slug in SLUGS:
        d = ROOT / "claude-src/sx_all" / slug
        m = load(d)
        if m.get("version") != "5.0.0":
            fix(slug, d, m)
            save(d, m)
        name, n = transform(d)
        assert 80 <= n <= 160, (slug, n)
        m = load(d)
        assert len(m["presets"]) == 14 and all(p["set"] for p in m["presets"])
        original = set(ORIGINAL[slug].split()) | {c[0] for c in CROP}
        params = []
        seq = 0
        for p in m["params"]:
            ext = p["id"] not in original and p["id"] not in V3_ORIGINAL
            unit, scale = unit_scale(p)
            if ext:
                params.append({"id": p["id"], "aeMatchName": None,
                               "aeLabel": None, "unit": unit, "scale": scale,
                               "extension": True})
            else:
                seq += 1
                label = V3_ORIGINAL.get(p["id"], p["label"])
                params.append({
                    "id": p["id"],
                    "aeMatchName": f"{name}-{seq:04d}",
                    "aeLabel": label, "unit": unit, "scale": scale,
                    "extension": False})
        mapping.append({
            "pluginId": m["id"], "slug": slug, "aeMatchName": name,
            "aeName": name,
            "matchNameConfidence": "AE display name verified in Boris FX "
            "Sapphire AE documentation; matchName assumed equal to the "
            "display name and param matchNames are a sequential pattern "
            "(low confidence) - needs sample AEP verification",
            "params": params})
        print(f"{slug}: {name} {n} params, 14 presets")
    out = ROOT / "docs/aep/sapphire_part2.json"
    out.write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
