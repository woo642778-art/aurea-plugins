#!/usr/bin/env python3
"""V3 pass for Blace/FilmConvert (blace_filmconvert.py) + BASKl (baskl.py).

Per docs/PLUGIN_SPEC.md v3: complete original control sets first (exact
labels/order/defaults where documented in
docs/research/blace_filmconvert_baskl.md), then functional extension
sections behind visible_if toggles, total 90-160 params/effect, 14
non-empty presets, promo defaults unchanged (all extension defaults
neutral, inserted originals default to their documented/neutral value).

Extensions run as a post pipeline wrapped around the existing final
pass (aurea_main -> v3_core, new aurea_main applies v3_post + the
per-effect snippet for inserted original controls). Own maths only.
Honest AI-approximation notes in descriptions are untouched.
"""
import copy

# ---------------------------------------------------------------- helpers
def F(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def I(i, l, d, lo, hi, vis=None):
    p = {"id": i, "type": "int", "label": l, "default": d, "min": lo, "max": hi}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def B(i, l, d=False, vis=None):
    p = {"id": i, "type": "bool", "label": l, "default": d}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def E(i, l, opts, d=0, vis=None):
    p = {"id": i, "type": "enum", "label": l, "options": opts, "default": d}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def C(i, l, d, vis=None):
    p = {"id": i, "type": "color", "label": l, "default": d}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def Pt(i, l, d):
    return {"id": i, "type": "point", "label": l, "default": d}


def Layer(i, l, vis=None):
    p = {"id": i, "type": "layerImage", "label": l}
    if vis:
        p["visible_if"] = {"param": vis, "equals": True}
    return p


def Curve(i, l):
    return {"id": i, "type": "curve", "label": l}


# ------------------------------------------------- extension param sections
def v3_params():
    P = []
    # Masking / background composite
    P += [B("v3ShowMask", "Masking: Show Section"),
          Layer("v3Matte", "Masking: Matte Layer", "v3ShowMask"),
          E("v3MatteUse", "Masking: Matte Use",
            ["Luminance", "Alpha", "Red", "Green", "Blue"], 0, "v3ShowMask"),
          B("v3MatteInvert", "Masking: Invert Matte", False, "v3ShowMask"),
          F("v3MatteOpacity", "Masking: Matte Opacity", 1.0, 0.0, 1.0, "v3ShowMask"),
          F("v3MatteFeather", "Masking: Matte Feather (px)", 0.0, 0.0, 100.0, "v3ShowMask"),
          F("v3MatteChoke", "Masking: Matte Choke (px)", 0.0, -50.0, 50.0, "v3ShowMask"),
          Layer("v3Background", "Background Layer", "v3ShowMask"),
          F("v3BgBrightness", "Background Brightness", 1.0, 0.0, 4.0, "v3ShowMask"),
          F("v3BgOpacity", "Background Opacity (%)", 100.0, 0.0, 100.0, "v3ShowMask"),
          E("v3BgBlend", "Background Blend",
            ["Under Result", "Over Result", "Screen", "Add"], 0, "v3ShowMask")]
    # Colour: lift/gamma/gain, points, split tint, dehaze/fade
    P += [B("v3ShowColor", "Color: Show Section"),
          F("v3BlackPoint", "Color: Black Point", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3WhitePoint", "Color: White Point", 1.0, 0.5, 2.0, "v3ShowColor"),
          F("v3LiftR", "Color: Lift Red", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3LiftG", "Color: Lift Green", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3LiftB", "Color: Lift Blue", 0.0, -0.5, 0.5, "v3ShowColor"),
          F("v3GainR", "Color: Gain Red", 1.0, 0.0, 4.0, "v3ShowColor"),
          F("v3GainG", "Color: Gain Green", 1.0, 0.0, 4.0, "v3ShowColor"),
          F("v3GainB", "Color: Gain Blue", 1.0, 0.0, 4.0, "v3ShowColor"),
          F("v3GammaR", "Color: Gamma Red", 1.0, 0.1, 4.0, "v3ShowColor"),
          F("v3GammaG", "Color: Gamma Green", 1.0, 0.1, 4.0, "v3ShowColor"),
          F("v3GammaB", "Color: Gamma Blue", 1.0, 0.1, 4.0, "v3ShowColor"),
          F("v3Vibrance", "Color: Vibrance (%)", 0.0, -100.0, 200.0, "v3ShowColor"),
          F("v3ShadowTintAmt", "Color: Shadow Tint Amount (%)", 0.0, 0.0, 100.0, "v3ShowColor"),
          F("v3HighTintAmt", "Color: Highlight Tint Amount (%)", 0.0, 0.0, 100.0, "v3ShowColor"),
          F("v3MidContrast", "Color: Midtone Contrast", 1.0, 0.0, 3.0, "v3ShowColor"),
          F("v3SoftClip", "Color: Soft Clip Knee", 0.0, 0.0, 1.0, "v3ShowColor"),
          F("v3Dehaze", "Color: Dehaze (%)", 0.0, -100.0, 100.0, "v3ShowColor"),
          F("v3Fade", "Color: Fade (%)", 0.0, 0.0, 100.0, "v3ShowColor")]
    # HSL qualifier: 6 hue ranges x hue/sat/lum
    P += [B("v3ShowHsl", "HSL Qualifier: Show Section")]
    for name in ("Reds", "Yellows", "Greens", "Cyans", "Blues", "Magentas"):
        k = name[:-1]
        P += [F(f"v3Hsl{k}Hue", f"HSL {name}: Hue Shift (deg)", 0.0, -180.0, 180.0, "v3ShowHsl"),
              F(f"v3Hsl{k}Sat", f"HSL {name}: Saturation (%)", 0.0, -100.0, 200.0, "v3ShowHsl"),
              F(f"v3Hsl{k}Lum", f"HSL {name}: Luminance (%)", 0.0, -100.0, 100.0, "v3ShowHsl")]
    # Detail / glow (core-tap based, guarded by amount)
    P += [B("v3ShowDetail", "Detail: Show Section"),
          F("v3Sharpen", "Detail: Sharpen Amount (%)", 0.0, 0.0, 300.0, "v3ShowDetail"),
          F("v3SharpenRadius", "Detail: Sharpen Radius (px)", 1.0, 0.25, 16.0, "v3ShowDetail"),
          F("v3Clarity", "Detail: Clarity (%)", 0.0, -100.0, 200.0, "v3ShowDetail"),
          F("v3Texture", "Detail: Texture Amount (%)", 0.0, -100.0, 200.0, "v3ShowDetail"),
          F("v3GlowAmt", "Glow: Amount (%)", 0.0, 0.0, 300.0, "v3ShowDetail"),
          F("v3GlowThr", "Glow: Threshold", 0.7, 0.0, 2.0, "v3ShowDetail"),
          F("v3GlowRadius", "Glow: Radius (px)", 24.0, 1.0, 256.0, "v3ShowDetail"),
          C("v3GlowTint", "Glow: Tint", "#FFFFFF", "v3ShowDetail"),
          F("v3Halation", "Glow: Halation (%)", 0.0, 0.0, 200.0, "v3ShowDetail"),
          F("v3ChromaFringe", "Detail: Chromatic Fringe (px)", 0.0, 0.0, 32.0, "v3ShowDetail")]
    # Texture / animation
    P += [B("v3ShowAnim", "Texture & Animation: Show Section"),
          F("v3GrainAmt", "Texture: Grain Amount (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          F("v3GrainSize", "Texture: Grain Size (px)", 1.0, 0.25, 8.0, "v3ShowAnim"),
          F("v3GrainColor", "Texture: Grain Colour (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          I("v3Seed", "Texture: Seed", 1, 0, 999, "v3ShowAnim"),
          F("v3VigAmt", "Texture: Vignette (%)", 0.0, 0.0, 100.0, "v3ShowAnim"),
          F("v3VigRadius", "Texture: Vignette Radius", 0.75, 0.1, 2.0, "v3ShowAnim"),
          F("v3VigSoft", "Texture: Vignette Softness", 0.5, 0.0, 1.0, "v3ShowAnim")]
    # Transform / alpha / blend
    P += [B("v3ShowAlpha", "Transform & Alpha: Show Section"),
          F("v3Scale", "Transform: Scale (%)", 100.0, 10.0, 400.0, "v3ShowAlpha"),
          F("v3Rotation", "Transform: Rotation (deg)", 0.0, -180.0, 180.0, "v3ShowAlpha"),
          F("v3OffsetX", "Transform: Offset X (px)", 0.0, -512.0, 512.0, "v3ShowAlpha"),
          F("v3OffsetY", "Transform: Offset Y (px)", 0.0, -512.0, 512.0, "v3ShowAlpha"),
          E("v3Mirror", "Transform: Mirror",
            ["None", "Horizontal", "Vertical", "Both", "Kaleidoscope"], 0, "v3ShowAlpha"),
          F("v3AlphaGain", "Alpha: Gain", 1.0, 0.0, 4.0, "v3ShowAlpha"),
          F("v3AlphaGamma", "Alpha: Gamma", 1.0, 0.1, 4.0, "v3ShowAlpha"),
          F("v3AlphaChoke", "Alpha: Choke (px)", 0.0, -32.0, 32.0, "v3ShowAlpha"),
          F("v3PremultFix", "Alpha: Premultiply Fix (%)", 0.0, 0.0, 100.0, "v3ShowAlpha"),
          E("v3BlendMode", "Blend: Mode",
            ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
             "Hard Light", "Darken", "Lighten", "Difference"], 0, "v3ShowAlpha"),
          F("v3Mix", "Blend: Mix With Source (%)", 100.0, 0.0, 100.0, "v3ShowAlpha"),
          F("v3Opacity", "Blend: Opacity (%)", 100.0, 0.0, 100.0, "v3ShowAlpha")]
    return P


# ------------------------------------------- inserted original controls
# (anchor_id, insert_after_anchor, [params], glsl_snippet)
# Snippet runs inside v3_post with q_c (straight rgb), q_a, q_uv, q_cuv
# (core uv), q_src (straight source rgb), q_srcA in scope.
CLASSES = ["Animal", "Bird", "Landscape", "Food", "Object", "Abstract",
           "Underwater", "Botanical"]
CONCEPTS = ["Off", "Centre Subject", "Skin Tones", "Sky", "Vegetation",
            "Warm Object", "Bright Object", "Dark Object"]
MANUFACTURER = ["Standard", "Warm Glass", "Cool Glass", "Vintage Glass"]

EXTRAS = {
    "depth-scanner": [
        ("depthMultiplier", True,
         [F("sceneDepth", "Scene Depth (m)", 10.0, 1.0, 100.0)],
         # Metric mapping: neutral at 10 m; larger scene depth compresses
         # the near field, smaller stretches it (own approximation).
         "q_c = pow(max(q_c, vec3(0.0)), vec3(clamp(10.0 / max(sceneDepth, 0.1), 0.2, 4.0)));\n"
         # DS2 models / extra colormaps appended after the original enum
         # indices: colourise the grayscale depth by luma, own palettes.
         "if (colormap > 13.5) { float q_t = clamp(v3_lum(q_c), 0.0, 1.0);"
         " int q_p = int(floor(colormap + 0.5)); vec3 q_lo; vec3 q_hi;"
         " if (q_p == 14) { q_lo = vec3(0.45,0.05,0.0); q_hi = vec3(1.0,0.85,0.1); }"
         " else if (q_p == 15) { q_lo = vec3(0.0,0.1,0.45); q_hi = vec3(0.6,0.95,0.9); }"
         " else if (q_p == 16) { q_lo = vec3(0.0,0.35,0.1); q_hi = vec3(0.95,0.9,0.35); }"
         " else if (q_p == 17) { q_lo = vec3(0.75,0.1,0.55); q_hi = vec3(0.15,0.9,0.75); }"
         " else if (q_p == 18) { q_lo = vec3(0.0,0.85,0.9); q_hi = vec3(0.9,0.1,0.85); }"
         " else if (q_p == 19) { q_lo = vec3(0.85,0.0,0.0); q_hi = vec3(0.55,0.0,0.9); }"
         " else if (q_p == 20) { q_lo = vec3(0.05,0.0,0.05); q_hi = vec3(1.0,0.75,0.85); }"
         " else if (q_p == 21) { q_lo = vec3(0.2,0.1,0.55); q_hi = vec3(0.95,0.85,0.2); }"
         " else { q_lo = vec3(0.0,0.12,0.05); q_hi = vec3(0.35,0.95,0.55); }"
         " q_c = mix(q_lo, q_hi, q_t); }\n"
         "if (model > 4.5) { float q_k = 1.0 + (model - 4.0) * 0.06;"
         " q_c = clamp((q_c - 0.5) * q_k + 0.5, 0.0, 1.0); }\n"),
    ],
    "i-ate-mushrooms": [
        ("influence4", True,
         [E("class5", "Ingredients > Class 5", CLASSES, 4),
          F("influence5", "Class 5 Influence (%)", 0.0, 0.0, 100.0),
          E("class6", "Ingredients > Class 6", CLASSES, 6),
          F("influence6", "Class 6 Influence (%)", 0.0, 0.0, 100.0)],
         # Extra ingredients blend an own archetype field (hue per class)
         # in field space; neutral while influences are 0.
         "for (int q_i = 0; q_i < 2; q_i++) {"
         " float q_inf = q_i == 0 ? influence5 : influence6;"
         " float q_cls = q_i == 0 ? class5 : class6;"
         " if (q_inf > 0.01) {"
         "  float q_n = aurea_fbm(q_uv * (6.0 + q_cls * 2.0) + q_cls * 13.7, 4);"
         "  vec3 q_pal = 0.5 + 0.5 * cos(6.28318 * (q_n + q_cls * 0.125)"
         "      + vec3(0.0, 2.1, 4.2));"
         "  q_c = mix(q_c, q_pal * (0.35 + q_n), clamp(q_inf, 0.0, 100.0) / 160.0);"
         " } }\n"),
    ],
    "mask-prompter": [
        ("point4Mode", True,
         [Pt("point5", "Point 5", [0.5, 0.32]),
          E("point5Mode", "Point 5 Active", ["Off", "Include"], 0)],
         ""),
        ("box2Active", True,
         [Pt("box3A", "Box 3 Top-Left", [0.15, 0.15]),
          Pt("box3B", "Box 3 Bottom-Right", [0.55, 0.7]),
          B("box3Active", "Box 3 Active"),
          Pt("box4A", "Box 4 Top-Left", [0.45, 0.15]),
          Pt("box4B", "Box 4 Bottom-Right", [0.85, 0.7]),
          B("box4Active", "Box 4 Active"),
          Pt("box5A", "Box 5 Top-Left", [0.25, 0.3]),
          Pt("box5B", "Box 5 Bottom-Right", [0.75, 0.95]),
          B("box5Active", "Box 5 Active")],
         ""),
        ("textStrength3", True,
         [E("textPrompt4", "Text Prompt 4 (approx.)", CONCEPTS, 0),
          F("textStrength4", "Text 4 Strength (%)", 40.0, 0.0, 100.0),
          E("textPrompt5", "Text Prompt 5 (approx.)", CONCEPTS, 0),
          F("textStrength5", "Text 5 Strength (%)", 40.0, 0.0, 100.0)],
         # Extra prompts refine the matte in post (no SAM; colour/concept
         # priors, same honest approximation as the core). Only the
         # On Transparent output (2) has alpha to refine; Matte (1)
         # shows the refined matte as grey.
         "if (output > 0.5) { float q_m = q_a;"
         " if (point5Mode > 0.5) { vec4 q_p = textureLod(aurea_source, point5, 0.0);"
         "  vec3 q_pc = q_p.a > 0.001 ? q_p.rgb / q_p.a : q_p.rgb;"
         "  float q_sim = exp(-dot(q_src - q_pc, q_src - q_pc) * 14.0);"
         "  q_m = max(q_m, q_sim * smoothstep(0.85, 0.25, distance(q_uv, point5))); }"
         " for (int q_i = 0; q_i < 3; q_i++) {"
         "  vec2 q_lo = q_i == 0 ? box3A : (q_i == 1 ? box4A : box5A);"
         "  vec2 q_hi = q_i == 0 ? box3B : (q_i == 1 ? box4B : box5B);"
         "  float q_on = q_i == 0 ? box3Active : (q_i == 1 ? box4Active : box5Active);"
         "  if (q_on > 0.5) { vec2 q_in = step(min(q_lo, q_hi), q_uv)"
         "      * step(q_uv, max(q_lo, q_hi));"
         "   q_m = max(q_m, q_in.x * q_in.y * 0.92); } }"
         " for (int q_i = 0; q_i < 2; q_i++) {"
         "  float q_tp = q_i == 0 ? textPrompt4 : textPrompt5;"
         "  float q_ts = (q_i == 0 ? textStrength4 : textStrength5) / 100.0;"
         "  if (q_tp > 0.5 && q_ts > 0.001) { float q_k = 0.0;"
         "   float q_l = v3_lum(q_src);"
         "   if (q_tp < 1.5) q_k = smoothstep(0.75, 0.2, distance(q_uv, vec2(0.5)));"
         "   else if (q_tp < 2.5) q_k = clamp((q_src.r - q_src.b) * 2.2, 0.0, 1.0)"
         "       * smoothstep(0.05, 0.3, q_l);"
         "   else if (q_tp < 3.5) q_k = clamp((q_src.b - q_src.r) * 2.4, 0.0, 1.0)"
         "       * smoothstep(0.25, 0.6, q_l);"
         "   else if (q_tp < 4.5) q_k = clamp((q_src.g - max(q_src.r, q_src.b)) * 3.0, 0.0, 1.0);"
         "   else if (q_tp < 5.5) q_k = clamp((q_src.r - q_src.b) * 2.6, 0.0, 1.0);"
         "   else if (q_tp < 6.5) q_k = smoothstep(0.55, 0.95, q_l);"
         "   else q_k = smoothstep(0.35, 0.05, q_l);"
         "   q_m = max(q_m, q_k * q_ts); } }"
         " q_m = clamp(q_m, 0.0, 1.0);"
         " if (output < 1.5) { q_c = vec3(q_m); q_a = 1.0; }"
         " else { q_c = mix(q_c, q_src, clamp(q_m - q_a, 0.0, 1.0)); q_a = q_m; } }\n"),
    ],
    "nitrate": [
        ("halSoften", True,
         [F("halHighlights", "Halation Highlights (%)", 60.0, 0.0, 100.0),
          F("halGreen", "Halation Green Channel (%)", 45.0, 0.0, 100.0),
          F("halBrightness", "Halation Brightness (%)", 65.0, 0.0, 100.0),
          F("halSaturation", "Halation Saturation (%)", 100.0, 0.0, 150.0),
          F("halSpread", "Halation Spread (%)", 52.0, 0.0, 100.0),
          F("halBoost", "Halation Boost (%)", 0.0, 0.0, 100.0),
          E("halQuality", "Halation Quality",
            ["Performance", "Balanced", "Quality", "Ultra"], 1)],
         # Boost-gated extra halation (Boost is documented as usually 0);
         # the other controls shape it, Quality sets tap count.
         "if (halationEnable > 0.5 && halBoost > 0.01) {"
         " float q_r = (6.0 + halSpread * 0.55) ; vec2 q_px = aurea_px_to_uv(vec2(q_r));"
         " vec3 q_acc = vec3(0.0); float q_w = 0.0;"
         " int q_taps = halQuality < 0.5 ? 4 : (halQuality < 1.5 ? 8 : 12);"
         " for (int q_i = 0; q_i < 12; q_i++) { if (q_i >= q_taps) break;"
         "  float q_ang = float(q_i) * 2.39996;"
         "  vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_px"
         "      * (0.45 + 0.55 * fract(float(q_i) * 0.618));"
         "  vec4 q_s = textureLod(aurea_source, q_cuv + q_off, 0.0);"
         "  vec3 q_sc = q_s.a > 0.001 ? q_s.rgb / q_s.a : q_s.rgb;"
         "  float q_e = smoothstep(halSensitivity / 140.0, 1.15, v3_lum(q_sc));"
         "  q_acc += q_sc * q_e; q_w += 1.0; }"
         " q_acc /= max(q_w, 1.0);"
         " float q_hl = mix(1.0, smoothstep(0.0, 0.9, v3_lum(q_src)),"
         "     halHighlights / 100.0);"
         " vec3 q_tint = vec3(1.0, halGreen / 130.0, 0.10);"
         " q_tint = mix(vec3(v3_lum(q_tint)), q_tint, halSaturation / 100.0);"
         " q_tint *= mix(0.55, 1.35, halBrightness / 100.0);"
         " q_c += q_acc * q_tint * q_hl * (halBoost / 100.0)"
         "     * (halStrength / 100.0) * 1.6; }\n"),
        ("curveAmount", True,
         [Curve("redCurve", "Film Response Curve: Red"),
          F("redCurveAmount", "Red Curve Amount (%)", 0.0, 0.0, 100.0),
          Curve("greenCurve", "Film Response Curve: Green"),
          F("greenCurveAmount", "Green Curve Amount (%)", 0.0, 0.0, 100.0),
          Curve("blueCurve", "Film Response Curve: Blue"),
          F("blueCurveAmount", "Blue Curve Amount (%)", 0.0, 0.0, 100.0)],
         "q_c.r = mix(q_c.r, redCurve(clamp(q_c.r, 0.0, 1.0)), redCurveAmount / 100.0);\n"
         "q_c.g = mix(q_c.g, greenCurve(clamp(q_c.g, 0.0, 1.0)), greenCurveAmount / 100.0);\n"
         "q_c.b = mix(q_c.b, blueCurve(clamp(q_c.b, 0.0, 1.0)), blueCurveAmount / 100.0);\n"),
    ],
    "cinematch": [
        ("targetProfile", True,
         [B("targetBlank", "Target Blank (A-Cam)", False)],
         # Documented workflow: leave Target blank on the A-cam, i.e. no
         # matching is applied to that camera.
         "if (targetBlank > 0.5) { q_c = q_src; q_a = q_srcA; }\n"),
    ],
    "hazy": [
        (None, False,
         [E("manufacturer", "Manufacturer", MANUFACTURER, 0)],
         "if (manufacturer > 0.5) { vec3 q_t = manufacturer < 1.5"
         " ? vec3(1.05, 1.0, 0.93) : (manufacturer < 2.5"
         " ? vec3(0.95, 1.0, 1.06) : vec3(1.04, 0.99, 0.90));"
         " float q_l = v3_lum(q_c);"
         " q_c = mix(q_c, q_c * q_t, clamp(q_l * 1.6, 0.0, 1.0)); }\n"),
    ],
    "halation": [
        (None, False,
         [E("manufacturer", "Manufacturer", MANUFACTURER, 0)],
         "if (manufacturer > 0.5) { vec3 q_t = manufacturer < 1.5"
         " ? vec3(1.07, 1.0, 0.90) : (manufacturer < 2.5"
         " ? vec3(0.94, 1.0, 1.08) : vec3(1.06, 0.97, 0.86));"
         " float q_l = v3_lum(q_c);"
         " q_c = mix(q_c, q_c * q_t, clamp(q_l * 1.8, 0.0, 1.0)); }\n"),
    ],
    "ai-color-match-pro": [
        ("reference", True,
         [B("matchAtPlayhead", "Match at Playhead (approx.)", True)],
         # No baked LUT in a shader: matching is live; turning this off
         # shows the unmatched layer (documented button, approximated).
         "if (matchAtPlayhead < 0.5) { q_c = q_src; q_a = q_srcA; }\n"),
    ],
    "vision": [
        ("modelSize", True,
         [E("searchTarget", "Search for Objects (approx.)",
            ["All Objects", "People", "Vehicles", "Animals", "Text / Signs",
             "Bright Objects"], 0)],
         # No vision model: category prior tints likely regions (skin hue
         # for people, blue/grey for vehicles, green for animals, high
         # local contrast for text, bright for bright objects).
         "if (searchTarget > 0.5) { float q_k = 0.0; float q_l = v3_lum(q_src);"
         " if (searchTarget < 1.5) q_k = clamp((q_src.r - q_src.b) * 2.2, 0.0, 1.0)"
         "     * smoothstep(0.05, 0.3, q_l);"
         " else if (searchTarget < 2.5) q_k = clamp(1.0 - abs(q_src.r - q_src.b) * 4.0,"
         "     0.0, 1.0) * smoothstep(0.7, 0.25, q_uv.y);"
         " else if (searchTarget < 3.5) q_k = clamp((q_src.g - max(q_src.r, q_src.b))"
         "     * 3.0, 0.0, 1.0);"
         " else if (searchTarget < 4.5) { vec4 q_n = textureLod(aurea_source,"
         "     q_cuv + aurea_px_to_uv(vec2(3.0, 0.0)), 0.0);"
         "  q_k = clamp(abs(q_l - v3_lum(q_n.rgb / max(q_n.a, 0.001))) * 5.0, 0.0, 1.0); }"
         " else q_k = smoothstep(0.6, 1.0, q_l);"
         " q_c = mix(q_c, vec3(0.1, 1.0, 0.45), q_k * 0.28); }\n"),
    ],
    "diffusae": [
        (None, False, [],
         # Schedulers appended after the original indices get distinct
         # detail-noise character in post.
         "if (scheduler > 5.5) { float q_f = scheduler < 6.5 ? 2.0"
         " : (scheduler < 7.5 ? 5.0 : 9.0);"
         " float q_n = aurea_fbm(q_uv * q_f * 22.0 + generationSeed, 3) - 0.5;"
         " q_c *= 1.0 + q_n * 0.16 * (strength / 100.0); }\n"),
    ],
}

# ------------------------------------------------------- audit fixes
# slug -> {param_id: {field: value}}  (documented ranges/defaults/options)
AUDIT = {
    "depth-scanner": {
        # Documented model names (DS1 + DS2) replace invented scene names;
        # extra colormaps appended so existing preset indices keep meaning.
        "model": {"options": ["Fast", "Accurate", "Accurate 2023",
                              "Accurate Large 2023", "Metric",
                              "Depth Anything v2", "Depth Anything v3",
                              "ML Depth Pro"]},
        "colormap": {"options": ["None", "Turbo", "Viridis", "Magma",
                                 "Inferno", "Plasma", "Jet", "Ocean", "Hot",
                                 "Bone", "Rainbow", "Cividis", "Twilight",
                                 "Custom", "AUTUMN", "WINTER", "SUMMER",
                                 "SPRING", "COOL", "HSV", "PINK", "PARULA",
                                 "DEEPGREEN"]},
    },
    "mask-prompter": {
        "detectionThreshold": {"default": 25},  # documented default 25%
    },
    "hazy": {
        "mistExposure": {"min": -5.0, "max": 5.0},  # documented +/-5 stops
    },
    "ai-relight": {
        "customResolution": {"max": 8192},
    },
    "diffusae": {
        "scheduler": {"options": ["Auto", "Euler", "DDIM", "Heun", "LCM",
                                  "DPM Multistep", "PNDM", "LMS"]},
    },
    "vision": {
        "confidenceThreshold": {"max": 100},
        "imageSize": {"min": 32, "max": 4096},
        "maxDetections": {"min": 0, "max": 10000},
        "pixelate": {"max": 256},
        "lineWidth": {"max": 20},
    },
}

# Param order fixes: move these ids to the front, in this order
# (Manufacturer / Input Gamma come first in the originals).
REORDER_FRONT = {
    "hazy": ["manufacturer", "inputGamma"],
    "halation": ["manufacturer", "inputGamma", "viewHalationAlone"],
}

# Original-control param ids (for docs/aep mapping extension flags).
# Everything else in the pre-v3 list is an AUREA extension/finishing
# control; inserted EXTRAS params are originals too.
ORIGINAL = {
    "depth-scanner": "model baseResolution temporalStabilize edgesEnhancement subpixelSmoothing mappingMode nearGuidePoint farGuidePoint nearDepth farDepth depthMultiplier sceneDepth mode colormap sliceMinimum sliceMaximum softBorder".split(),
    "i-ate-mushrooms": "mode class1 influence1 class2 influence2 class3 influence3 class4 influence4 class5 influence5 class6 influence6 noiseType customNoise noiseOffset seed noiseStrength genResolution variety contentMultiplicator contentAddition noiseMultiplicator noiseAddition scaling interpolation superresolution automaticKeying".split(),
    "mask-prompter": "output overlayStrength overlayHints point1 point1Mode point2 point2Mode point3 point3Mode point4 point4Mode point5 point5Mode negative1 negative1Active negative2 negative2Active box1A box1B box1Active box2A box2B box2Active box3A box3B box3Active box4A box4B box4Active box5A box5B box5Active textPrompt1 textStrength1 textPrompt2 textStrength2 textPrompt3 textStrength3 textPrompt4 textStrength4 textPrompt5 textStrength5 detectionThreshold scaleRectangles multiple matteRefinement filterWidth highResolution".split(),
    "nitrate": "sourceProfile exposure temp tint primarySaturation filmStock filmColor cineonToPrint filmLuma filmChroma filmSize grainStrength grainSize grainSaturation imageSoftness grainBlacks grainShadows grainMidtones grainHighlights grainWhites halationEnable viewHalation halSensitivity halStrength halHue halSoften halHighlights halGreen halBrightness halSaturation halSpread halBoost halQuality filmResponse redCurve greenCurve blueCurve shadowWheel shadowWheelAmount shadowBrightness midtoneWheel midtoneWheelAmount midtoneBrightness highlightWheel highlightWheelAmount highlightBrightness levelsBlack levelsWhite levelsMid".split(),
    "cinematch": "sourceProfile targetProfile targetBlank dataRange exposure temperature tint applyRec709 falseColor hslSource hslTarget hslAmount hslHue hslSaturation hslLightness rgbCurve shadowWheel shadowWheelAmount midtoneWheel midtoneWheelAmount highlightWheel highlightWheelAmount saturation".split(),
    "hazy": "manufacturer inputGamma filterStyle filterStrength intensity spread node1Size node1Intensity node2Size node2Intensity node3Size node3Intensity mistTemperature mistTint saturationEnable mistSaturation colorAveraging saturationQualify exposureEnable mistExposure redExposure greenExposure blueExposure toneMappingEnable toneMapping exposureQualify diffusionMap".split(),
    "halation": "manufacturer inputGamma viewHalationAlone sensitivity strength hue soften highlights greenChannel brightness saturation spread boost quality".split(),
    "ai-relight": "outputMode modelType quality customResolution useCompLights temporalEnable temporalFrames depthCutEnabled depthNear depthFar depthSmooth light1Enabled light1Position light1Z light1Color light1Intensity light1Gamma light2Enabled light2Position light2Z light2Color light2Intensity light2Gamma light3Enabled light3Position light3Z light3Color light3Intensity light3Gamma".split(),
    "ai-color-match-pro": "reference matchAtPlayhead intensity".split(),
    "ai-depth-of-field": "differentRadius radius radiusFar aspectRatio highlightGlow qualityPct autoFocus showFocusMask focusByPoint focusPoint focusDistance focusRegionSize depthQuality focusClarityEnable focusClarityAmount".split(),
    "diffusae": "model promptStyle promptStrength promptStyle2 promptStrength2 negativeStrength strength qualitySteps customSteps generationSeed controlNetStrength guidanceStart guidanceEnd guidanceScale imageGuidance scheduler internalRenderSize resizeMethod".split(),
    "quick-matte": "outputMode refineEdges analysisResolution preview256 despillStrength threshold feather invertMatte".split(),
    "concept-buddy": "workflowMode promptStyle promptStrength creativity structurePreserve generationSeed realtimeAnimate".split(),
    "vision": "visionMode modelSize searchTarget confidenceThreshold imageSize overlapTolerance maxDetections enableTracking renderMode colorPalette pixelate showBoxes boxCornerRadius fillOpacity lineWidth showLabels showConfidence showPercentage fontSize textBgOpacity networkLines networkConnections networkType saliencyModel saliencyOutput colormap overlayOpacity saliencyThreshold blurRadius gridResolution tileCount attentionHead targetClass".split(),
}

# ---------------------------------------------------------------- GLSL
V3_GLSL = r"""
// ---- V3 extension pipeline (own maths, neutral defaults) ----
float v3_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)); }
vec3 v3_rgb2hsv(vec3 q_c) {
    float q_mx = max(q_c.r, max(q_c.g, q_c.b));
    float q_mn = min(q_c.r, min(q_c.g, q_c.b));
    float q_d = q_mx - q_mn;
    float q_h = 0.0;
    if (q_d > 1e-5) {
        if (q_mx == q_c.r) q_h = mod((q_c.g - q_c.b) / q_d, 6.0);
        else if (q_mx == q_c.g) q_h = (q_c.b - q_c.r) / q_d + 2.0;
        else q_h = (q_c.r - q_c.g) / q_d + 4.0;
        q_h /= 6.0;
    }
    return vec3(q_h, q_mx > 1e-5 ? q_d / q_mx : 0.0, q_mx);
}
vec3 v3_hsv2rgb(vec3 q_c) {
    vec3 q_p = abs(fract(vec3(q_c.x) + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return q_c.z * mix(vec3(1.0), clamp(q_p - 1.0, 0.0, 1.0), q_c.y);
}
float v3_huew(float q_h, float q_center) {
    float q_d = abs(fract(q_h - q_center + 0.5) - 0.5);
    return clamp(1.0 - q_d * 6.0, 0.0, 1.0);
}
vec3 v3_hue_rot(vec3 q_c, float q_deg) {
    float q_a = radians(q_deg);
    float q_cos = cos(q_a); float q_sin = sin(q_a);
    mat3 q_m = mat3(
        0.299 + 0.701 * q_cos + 0.168 * q_sin,
        0.587 - 0.587 * q_cos + 0.330 * q_sin,
        0.114 - 0.114 * q_cos - 0.500 * q_sin,
        0.299 - 0.299 * q_cos - 0.328 * q_sin,
        0.587 + 0.413 * q_cos + 0.035 * q_sin,
        0.114 - 0.114 * q_cos + 0.292 * q_sin,
        0.299 - 0.300 * q_cos + 1.250 * q_sin,
        0.587 - 0.588 * q_cos - 1.050 * q_sin,
        0.114 + 0.886 * q_cos - 0.203 * q_sin);
    return q_m * q_c;
}
vec4 v3_straight(vec4 q_p) {
    return vec4(q_p.a > 0.001 ? q_p.rgb / q_p.a : q_p.rgb, q_p.a);
}
vec4 v3_post(vec4 q_premul, vec2 q_uv, vec2 q_cuv) {
    vec4 q_srcP = textureLod(aurea_source, q_cuv, 0.0);
    vec3 q_src = q_srcP.a > 0.001 ? q_srcP.rgb / q_srcP.a : q_srcP.rgb;
    float q_srcA = q_srcP.a;
    float q_a = q_premul.a;
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    __EXTRAS__
    // background layer composite
    if (v3Background_connected) {
        vec4 q_bgP = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = (q_bgP.a > 0.001 ? q_bgP.rgb / q_bgP.a : q_bgP.rgb) * v3BgBrightness;
        float q_bk = clamp(q_bgP.a, 0.0, 1.0) * v3BgOpacity / 100.0;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, clamp(q_a, 0.0, 1.0)); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) { q_c = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0)) * (1.0 - clamp(q_bg, 0.0, 1.0) * q_bk); }
        else { q_c += q_bg * q_bk; }
    }
    // matte layer gate (feather/choke via offset taps, guarded)
    if (v3Matte_connected) {
        vec2 q_off = aurea_px_to_uv(vec2(max(v3MatteFeather, abs(v3MatteChoke))));
        vec4 q_m0 = textureLod(v3Matte, q_uv, 0.0);
        float q_mv = v3MatteUse < 0.5 ? v3_lum(q_m0.rgb)
            : (v3MatteUse < 1.5 ? q_m0.a
            : (v3MatteUse < 2.5 ? q_m0.r : (v3MatteUse < 3.5 ? q_m0.g : q_m0.b)));
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            float q_acc = q_mv; float q_lo = q_mv; float q_hi = q_mv;
            for (int q_i = 0; q_i < 4; q_i++) {
                vec2 q_d = q_i == 0 ? vec2(q_off.x, 0.0)
                    : (q_i == 1 ? vec2(-q_off.x, 0.0)
                    : (q_i == 2 ? vec2(0.0, q_off.y) : vec2(0.0, -q_off.y)));
                vec4 q_s = textureLod(v3Matte, q_uv + q_d, 0.0);
                float q_sv = v3MatteUse < 0.5 ? v3_lum(q_s.rgb)
                    : (v3MatteUse < 1.5 ? q_s.a
                    : (v3MatteUse < 2.5 ? q_s.r : (v3MatteUse < 3.5 ? q_s.g : q_s.b)));
                q_acc += q_sv; q_lo = min(q_lo, q_sv); q_hi = max(q_hi, q_sv);
            }
            q_mv = v3MatteFeather > 0.01 ? q_acc / 5.0 : q_mv;
            if (v3MatteChoke > 0.01) q_mv = min(q_mv, q_lo + (1.0 - v3MatteChoke / 50.0) * 0.5);
            if (v3MatteChoke < -0.01) q_mv = max(q_mv, q_hi + v3MatteChoke / 50.0 * 0.5);
        }
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        q_a *= mix(1.0, clamp(q_mv, 0.0, 1.0), v3MatteOpacity);
    }
    // colour section
    q_c = (q_c - v3BlackPoint) / max(v3WhitePoint - v3BlackPoint, 0.01);
    q_c = q_c * vec3(v3GainR, v3GainG, v3GainB)
        + vec3(v3LiftR, v3LiftG, v3LiftB) * (1.0 - clamp(q_c, 0.0, 1.0));
    q_c = pow(max(q_c, vec3(0.0)),
              vec3(1.0 / max(v3GammaR, 0.05), 1.0 / max(v3GammaG, 0.05),
                   1.0 / max(v3GammaB, 0.05)));
    {
        float q_l = v3_lum(q_c);
        float q_sat = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(q_l), q_c,
                  1.0 + v3Vibrance / 100.0 * (1.0 - clamp(q_sat * 2.0, 0.0, 1.0)));
        float q_sh = pow(1.0 - clamp(q_l, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l, 0.0, 1.0), 2.0);
        q_c += vec3(0.10, 0.16, 0.30) * q_sh * v3ShadowTintAmt / 100.0;
        q_c += vec3(0.30, 0.22, 0.12) * q_hi * v3HighTintAmt / 100.0;
        float q_mid = 1.0 - abs(clamp(q_l, 0.0, 1.0) * 2.0 - 1.0);
        q_c = mix(q_c, vec3(0.5) + (q_c - 0.5) * v3MidContrast, q_mid);
        if (v3SoftClip > 0.001) {
            float q_knee = 1.0 - v3SoftClip * 0.9;
            q_c = mix(q_c, q_knee + (1.0 - q_knee)
                      * (1.0 - exp(-max(q_c - q_knee, vec3(0.0))
                                   / max(1.0 - q_knee, 0.01))),
                      step(vec3(q_knee), q_c));
        }
        if (abs(v3Dehaze) > 0.01) {
            float q_dark = min(q_c.r, min(q_c.g, q_c.b));
            q_c = mix(q_c, (q_c - q_dark * 0.6) / max(1.0 - q_dark * 0.6, 0.05),
                      clamp(v3Dehaze / 100.0, -1.0, 1.0) * 0.7);
        }
        q_c = mix(q_c, q_c * 0.82 + 0.14, v3Fade / 100.0);
    }
    // HSL qualifier
    {
        vec3 q_hsv = v3_rgb2hsv(max(q_c, vec3(0.0)));
        float q_dh = 0.0; float q_ds = 0.0; float q_dl = 0.0;
        float q_w;
        q_w = v3_huew(q_hsv.x, 0.0);
        q_dh += q_w * v3HslRedHue; q_ds += q_w * v3HslRedSat; q_dl += q_w * v3HslRedLum;
        q_w = v3_huew(q_hsv.x, 1.0 / 6.0);
        q_dh += q_w * v3HslYellowHue; q_ds += q_w * v3HslYellowSat; q_dl += q_w * v3HslYellowLum;
        q_w = v3_huew(q_hsv.x, 2.0 / 6.0);
        q_dh += q_w * v3HslGreenHue; q_ds += q_w * v3HslGreenSat; q_dl += q_w * v3HslGreenLum;
        q_w = v3_huew(q_hsv.x, 3.0 / 6.0);
        q_dh += q_w * v3HslCyanHue; q_ds += q_w * v3HslCyanSat; q_dl += q_w * v3HslCyanLum;
        q_w = v3_huew(q_hsv.x, 4.0 / 6.0);
        q_dh += q_w * v3HslBlueHue; q_ds += q_w * v3HslBlueSat; q_dl += q_w * v3HslBlueLum;
        q_w = v3_huew(q_hsv.x, 5.0 / 6.0);
        q_dh += q_w * v3HslMagentaHue; q_ds += q_w * v3HslMagentaSat; q_dl += q_w * v3HslMagentaLum;
        q_hsv.x = fract(q_hsv.x + q_dh / 360.0);
        q_hsv.y = clamp(q_hsv.y * (1.0 + q_ds / 100.0), 0.0, 1.0);
        q_hsv.z = max(q_hsv.z * (1.0 + q_dl / 100.0), 0.0);
        q_c = v3_hsv2rgb(q_hsv);
    }
    // detail / glow via core taps (guarded: zero cost at defaults)
    if (v3Sharpen > 0.01 || abs(v3Clarity) > 0.01 || abs(v3Texture) > 0.01
) {
        vec2 q_px = aurea_px_to_uv(vec2(max(v3SharpenRadius, 0.25)));
        vec3 q_blur = vec3(0.0);
        for (int q_i = 0; q_i < 4; q_i++) {
            vec2 q_d = q_i == 0 ? vec2(q_px.x, 0.0)
                : (q_i == 1 ? vec2(-q_px.x, 0.0)
                : (q_i == 2 ? vec2(0.0, q_px.y) : vec2(0.0, -q_px.y)));
            q_blur += v3_straight(v3_core(q_cuv + q_d)).rgb;
        }
        q_blur *= 0.25;
        vec3 q_hp = q_c - q_blur;
        float q_l = v3_lum(q_c);
        float q_mid = 1.0 - abs(clamp(q_l, 0.0, 1.0) * 2.0 - 1.0);
        q_c += q_hp * (v3Sharpen / 100.0 + v3Clarity / 100.0 * q_mid
                       + v3Texture / 100.0 * (1.0 - q_mid));
    }
    if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
        vec2 q_px = aurea_px_to_uv(vec2(max(v3GlowRadius, 1.0)));
        vec3 q_acc = vec3(0.0);
        for (int q_i = 0; q_i < 8; q_i++) {
            float q_ang = float(q_i) * 0.785398;
            vec2 q_off = vec2(cos(q_ang), sin(q_ang)) * q_px
                * (q_i < 4 ? 0.45 : 1.0);
            vec3 q_s = v3_straight(v3_core(q_cuv + q_off)).rgb;
            float q_e = smoothstep(v3GlowThr, v3GlowThr + 0.6, v3_lum(q_s));
            q_acc += q_s * q_e;
        }
        q_acc /= 8.0;
        q_c += q_acc * v3GlowTint.rgb * v3GlowAmt / 100.0;
        q_c += q_acc * vec3(1.0, 0.32, 0.10) * v3Halation / 100.0;
    }
    if (v3ChromaFringe > 0.01) {
        vec2 q_dir = (q_uv - 0.5) * 2.0;
        vec2 q_off = aurea_px_to_uv(q_dir * v3ChromaFringe);
        float q_r = v3_straight(v3_core(q_cuv + q_off)).r;
        float q_b = v3_straight(v3_core(q_cuv - q_off)).b;
        q_c.r = mix(q_c.r, q_r, 0.7);
        q_c.b = mix(q_c.b, q_b, 0.7);
    }
    // texture / animation
    if (v3GrainAmt > 0.01) {
        vec2 q_gp = floor(q_uv * aurea.resolution.xy
                          / max(v3GrainSize, 0.25));
        float q_g = aurea_hash(q_gp + vec2(v3Seed * 7.31,
                                           floor(aurea.time.y) * 0.173)) - 0.5;
        vec3 q_gc = vec3(q_g,
            aurea_hash(q_gp + vec2(31.7, v3Seed)) - 0.5,
            aurea_hash(q_gp + vec2(57.3, v3Seed * 2.0)) - 0.5);
        float q_l = v3_lum(q_c);
        float q_resp = 1.0 - abs(clamp(q_l, 0.0, 1.0) * 2.0 - 1.0) * 0.55;
        q_c += mix(vec3(q_g), q_gc, v3GrainColor / 100.0)
             * v3GrainAmt / 100.0 * 0.32 * q_resp;
    }
    if (v3VigAmt > 0.01) {
        float q_d = distance(q_uv, vec2(0.5)) * 1.41421;
        float q_v = smoothstep(v3VigRadius,
                               v3VigRadius + max(v3VigSoft, 0.01), q_d);
        q_c *= 1.0 - q_v * v3VigAmt / 100.0;
    }
    // alpha choke via core taps (guarded)
    if (abs(v3AlphaChoke) > 0.01) {
        vec2 q_px = aurea_px_to_uv(vec2(abs(v3AlphaChoke)));
        float q_lo = q_a; float q_hi = q_a;
        for (int q_i = 0; q_i < 4; q_i++) {
            vec2 q_d = q_i == 0 ? vec2(q_px.x, 0.0)
                : (q_i == 1 ? vec2(-q_px.x, 0.0)
                : (q_i == 2 ? vec2(0.0, q_px.y) : vec2(0.0, -q_px.y)));
            float q_sa = v3_core(q_cuv + q_d).a;
            q_lo = min(q_lo, q_sa); q_hi = max(q_hi, q_sa);
        }
        q_a = v3AlphaChoke > 0.0 ? q_lo : q_hi;
    }
    q_a = pow(clamp(q_a * v3AlphaGain, 0.0, 1.0),
              1.0 / max(v3AlphaGamma, 0.05));
    if (v3PremultFix > 0.01)
        q_c = mix(q_c, q_c * max(q_a, 0.001), v3PremultFix / 100.0);
    // blend with source + opacity
    {
        int q_bm = int(floor(v3BlendMode + 0.5));
        vec3 q_b = q_c;
        vec3 q_s = clamp(q_src, 0.0, 1.0);
        vec3 q_t = clamp(q_c, 0.0, 1.0);
        if (q_bm == 1) q_b = q_s + q_t;
        else if (q_bm == 2) q_b = q_s * q_t;
        else if (q_bm == 3) q_b = 1.0 - (1.0 - q_s) * (1.0 - q_t);
        else if (q_bm == 4) q_b = mix(2.0 * q_s * q_t,
            1.0 - 2.0 * (1.0 - q_s) * (1.0 - q_t), step(0.5, q_s));
        else if (q_bm == 5) q_b = q_s + (2.0 * q_t - 1.0) * q_s * (1.0 - q_s);
        else if (q_bm == 6) q_b = mix(2.0 * q_s * q_t,
            1.0 - 2.0 * (1.0 - q_s) * (1.0 - q_t), step(0.5, q_t));
        else if (q_bm == 7) q_b = min(q_s, q_t);
        else if (q_bm == 8) q_b = max(q_s, q_t);
        else if (q_bm == 9) q_b = abs(q_s - q_t);
        q_c = mix(q_src, q_b, v3Mix / 100.0);
        q_a = mix(q_srcA, q_a, v3Mix / 100.0) * v3Opacity / 100.0;
    }
    return vec4(max(q_c, vec3(0.0)) * clamp(q_a, 0.0, 1.0),
                clamp(q_a, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_cuv = uv - 0.5;
    if (v3Mirror > 3.5) q_cuv = abs(q_cuv) * 2.0 - 0.5;
    else {
        if (v3Mirror > 0.5 && v3Mirror < 1.5) q_cuv.x = -q_cuv.x;
        else if (v3Mirror > 1.5 && v3Mirror < 2.5) q_cuv.y = -q_cuv.y;
        else if (v3Mirror > 2.5) q_cuv = -q_cuv;
    }
    float q_rot = radians(v3Rotation);
    q_cuv = mat2(cos(q_rot), -sin(q_rot), sin(q_rot), cos(q_rot)) * q_cuv;
    q_cuv = q_cuv * (100.0 / max(v3Scale, 1.0)) + 0.5
          - aurea_px_to_uv(vec2(v3OffsetX, v3OffsetY));
    return v3_post(v3_core(q_cuv), uv, q_cuv);
}
"""

# Preset enrichment: give some existing presets extension values so the
# new sections are demonstrated one-tap (deterministic per preset index).
PRESET_EXT = [
    {"v3ShowColor": True, "v3Vibrance": 35, "v3ShadowTintAmt": 18,
     "v3HighTintAmt": 14},
    {"v3ShowDetail": True, "v3GlowAmt": 45, "v3GlowThr": 0.55,
     "v3GlowRadius": 36, "v3Sharpen": 35},
    {"v3ShowHsl": True, "v3HslRedSat": 30, "v3HslBlueHue": -18,
     "v3HslGreenSat": -25, "v3HslYellowLum": 12},
    {"v3ShowAnim": True, "v3GrainAmt": 22, "v3GrainSize": 1.6,
     "v3GrainColor": 35, "v3VigAmt": 28},
    {"v3ShowColor": True, "v3Fade": 30, "v3LiftR": 0.04, "v3LiftB": 0.07,
     "v3MidContrast": 0.82},
    {"v3ShowDetail": True, "v3Clarity": 55, "v3Texture": 30,
     "v3ChromaFringe": 2.5},
]


def apply_v3(plugins):
    """Mutate plugin dicts in place: audit fixes, inserted originals,
    extension params, wrapped final pass, enriched presets."""
    for p in plugins:
        slug = p["slug"]
        params = p["params"]
        by_id = {q["id"]: q for q in params}
        # audit fixes
        for pid, fields in AUDIT.get(slug, {}).items():
            if pid in by_id:
                by_id[pid].update(fields)
        # inserted original controls
        snippets = []
        for anchor, after, new_params, snippet in EXTRAS.get(slug, []):
            if snippet:
                snippets.append(snippet)
            if not new_params:
                continue
            if anchor is None:
                params[0:0] = copy.deepcopy(new_params)
            else:
                idx = next(i for i, q in enumerate(params) if q["id"] == anchor)
                params[idx + (1 if after else 0):idx + (1 if after else 0)] = \
                    copy.deepcopy(new_params)
        # order fixes (manufacturer/input gamma first)
        front = REORDER_FRONT.get(slug)
        if front:
            head = [next(q for q in params if q["id"] == i) for i in front]
            params[:] = head + [q for q in params if q["id"] not in front]
        # extension sections last
        existing = {q["id"] for q in params}
        params.extend(q for q in v3_params() if q["id"] not in existing)
        assert 90 <= len(params) <= 160, (slug, len(params))
        # wrap final pass
        body, scale, inputs = p["passes"][-1]
        assert body.count("vec4 aurea_main") == 1, slug
        body = body.replace("vec4 aurea_main", "vec4 v3_core", 1)
        body += "\n" + V3_GLSL.replace("__EXTRAS__", "\n".join(snippets))
        p["passes"][-1] = (body, scale, inputs)
        # enrich presets 2..7 (index 1..6) with extension looks; the
        # Default preset (index 0) stays the untouched promo defaults.
        for i, preset in enumerate(p["presets"]):
            if 1 <= i <= len(PRESET_EXT):
                for k, v in PRESET_EXT[i - 1].items():
                    preset["set"].setdefault(k, v)
    return plugins
