#!/usr/bin/env python3
"""V3 pass, group 0: BorisFX Continuum (14 effects).

Source of truth for: original BCC control sets (order/labels, from Boris FX
Continuum documentation, fetched 2026-12-19), functional extension sections,
preset augmentation, the v3 wrapper GLSL appended to each final pass, the
rewritten cores for the five cx_missing effects, and docs/aep/continuum_g0.json.

Idempotent transform: existing plugin.json params/presets and core shaders are
preserved; originals are inserted first (existing ids reused where they map to
an original control), extensions appended behind visible_if section toggles,
and the final pass's aurea_main is renamed v3_core_main with a new aurea_main
wrapper between V3 markers (re-running replaces the marked block).

Research notes (Boris FX docs; defaults/ranges are rarely published, so
undocumented defaults are neutral values that preserve the existing promo
look; documented defaults are used where known):
- BCC+ Bleach Bypass: Amount/Saturation/Contrast/Temperature/Mix/GPU Rendering.
  Temperature right = cooler (docs) -- core sign fixed.
- BCC Cross Zoom / Film Glow / Glare / Radial Blur (legacy) / Rectangular
  Wipe / Two Strip Color / Beauty Studio / Tritone: full doc parameter lists.
- BCC Halftone / Lightning / Edge Lighting / Invert Solarize / BCC+ Night
  Vision: doc lists via search excerpts (browser fetch rate-limited);
  Lightning Obstacle group sub-parameters and Two Strip Color 3/4 sub-controls
  are not documented in the excerpts and are approximated/omitted (see report).
- AE matchNames are not publicly documented for Continuum; mapping records
  the display-name form, matchNameVerified=false.
"""
import json, re, copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src"

# ---------- param spec helpers ----------
# spec tuple: (id, label, type, default, min, max, unit, scale[, options])
def P(i, label, t="float", d=0, lo=0, hi=100, unit="%", scale=1, options=None):
    return dict(id=i, label=label, type=t, default=d, min=lo, max=hi,
                unit=unit, scale=scale, options=options)
def F(i, label, d=0, lo=0, hi=100, unit="%"): return P(i, label, "float", d, lo, hi, unit)
def I(i, label, d=0, lo=0, hi=100, unit=""): return P(i, label, "int", d, lo, hi, unit)
def B(i, label, d=False): return P(i, label, "bool", d, None, None, "")
def C(i, label, d="#ffffff"): return P(i, label, "color", d, None, None, "")
def PT(i, label, d=(0.5, 0.5)): return P(i, label, "point", list(d), None, None, "uv")
def A(i, label, d=0, lo=-360, hi=360): return P(i, label, "angle", d, lo, hi, "deg")
def E(i, label, options, d=0): return P(i, label, "enum", d, None, None, "", 1, options)
def L(i, label): return P(i, label, "layerImage", None, None, None, "")

BLEND12 = ['Normal','Add','Multiply','Screen','Overlay','Soft Light','Hard Light',
           'Darken','Lighten','Difference','Exclusion','Subtract']
COMPARE = ['Off', 'Side By Side', 'Wipe']

def manifest_param(spec, visible_if=None):
    p = {"id": spec["id"], "type": spec["type"], "label": spec["label"]}
    if spec["type"] == "enum":
        p["options"] = spec["options"]; p["default"] = spec["default"]
    elif spec["type"] in ("float", "int", "angle"):
        p["default"] = spec["default"]; p["min"] = spec["min"]; p["max"] = spec["max"]
    elif spec["type"] in ("bool", "color", "point"):
        p["default"] = spec["default"]
    if visible_if:
        p["visible_if"] = {"param": visible_if, "equals": True}
    return p

# ---------- shared extension sections ----------
# (toggle id, toggle label, [params]) ; defaults neutral, gated in GLSL.
EXT_SECTIONS = [
 ("showMatte", "Show: Matte / PixelChooser", [
   E("matteMode", "Matte: Mode", ['Off','Luma Range','Alpha','Color Key','Gradient','Shape','Saturation','Hue Range'], 1),
   F("matteFrom", "Matte: From (%)", 0), F("matteTo", "Matte: To (%)", 100),
   F("matteSoft", "Matte: Softness (%)", 20), B("matteInvert", "Matte: Invert"),
   F("matteBlurAmt", "Matte: Blur (px)", 0, 0, 120, "px"),
   C("matteColor", "Matte: Key Color", "#c98a5e"),
   A("matteAngle", "Matte: Gradient Angle (deg)"),
   PT("matteCenter", "Matte: Center"),
   F("matteRadius", "Matte: Shape Radius (%)", 60, 1, 200),
 ]),
 ("showGrade", "Show: Lift / Gamma / Gain", [
   F("liftR", "Lift Red (%)", 0, -100, 100), F("liftG", "Lift Green (%)", 0, -100, 100),
   F("liftB", "Lift Blue (%)", 0, -100, 100),
   F("gammaR", "Gamma Red", 1, 0.2, 3, "x"), F("gammaG", "Gamma Green", 1, 0.2, 3, "x"),
   F("gammaB", "Gamma Blue", 1, 0.2, 3, "x"),
   F("gainR", "Gain Red (%)", 100, 0, 300), F("gainG", "Gain Green (%)", 100, 0, 300),
   F("gainB", "Gain Blue (%)", 100, 0, 300),
 ]),
 ("showHue", "Show: Hue Ranges (HSL)", [
   A("hueCenter", "Hue Range: Center (deg)"), F("hueWidth", "Hue Range: Width (%)", 25, 1, 100),
   A("hueShift", "Hue Range: Shift (deg)"), F("hueSat", "Hue Range: Saturation (%)", 0, -100, 200),
   F("redSat", "Reds Saturation (%)", 0, -100, 200), F("yellowSat", "Yellows Saturation (%)", 0, -100, 200),
   F("greenSat", "Greens Saturation (%)", 0, -100, 200), F("cyanSat", "Cyans Saturation (%)", 0, -100, 200),
   F("blueSat", "Blues Saturation (%)", 0, -100, 200), F("magentaSat", "Magentas Saturation (%)", 0, -100, 200),
 ]),
 ("showDetail", "Show: Detail / Clarity", [
   F("clarityAmt", "Clarity (%)", 0, -100, 150), F("clarityRadius", "Clarity Radius (px)", 28, 2, 160, "px"),
   F("sharpenAmt", "Sharpen (%)", 0, 0, 200), F("sharpenRadius", "Sharpen Radius (px)", 2.5, 0.5, 24, "px"),
   F("denoiseAmt", "Denoise (%)", 0, 0, 100), F("denoiseRadius", "Denoise Radius (px)", 6, 1, 60, "px"),
   F("detailGlowAmt", "Extra Glow (%)", 0, 0, 200), F("detailGlowRadius", "Extra Glow Radius (px)", 36, 2, 240, "px"),
 ]),
 ("showXform", "Show: Transform Effect", [
   F("xformScale", "Transform: Scale (%)", 100, 10, 400),
   F("xformScaleX", "Transform: Scale X (%)", 100, 10, 400),
   F("xformScaleY", "Transform: Scale Y (%)", 100, 10, 400),
   A("xformRotate", "Transform: Rotation (deg)"),
   F("xformOffsetX", "Transform: Offset X (%)", 0, -100, 100),
   F("xformOffsetY", "Transform: Offset Y (%)", 0, -100, 100),
   PT("xformCenter", "Transform: Center"),
   E("xformMirror", "Transform: Mirror", ['None','Horizontal','Vertical','Both','Kaleidoscope'], 0),
 ]),
 ("showAnim", "Show: Animation / Evolution", [
   F("evoPhase", "Evolution Phase", 0, 0, 100, "cycles"),
   F("evoSpeed", "Evolution Speed (x)", 1, -4, 4, "x"),
   F("pulseAmt", "Pulse Amount (%)", 0, 0, 100),
   F("pulseSpeed", "Pulse Speed (Hz)", 1, 0, 12, "Hz"),
   F("driftAmt", "Drift Amount (px)", 0, 0, 120, "px"),
   F("driftSpeed", "Drift Speed (Hz)", 0.5, 0, 6, "Hz"),
 ]),
 ("showOutput", "Show: Output", [
   F("outExposure", "Output: Exposure (stops)", 0, -4, 4, "stops"),
   F("outSoftClip", "Output: Soft Clip (%)", 0, 0, 100),
   I("outPosterize", "Output: Posterize Levels", 0, 0, 64, "levels"),
   F("outDither", "Output: Dither (%)", 0, 0, 100),
   F("outDitherSize", "Output: Dither Size (px)", 1.5, 0.5, 8, "px"),
   F("outAlpha", "Output: Alpha Scale (%)", 100, 0, 200),
   E("outBlendMode", "Output: Blend Mode", BLEND12, 0),
   F("outBlendAmt", "Output: Blend Amount (%)", 100),
 ]),
]
EXT_BY_TOGGLE = {t: (label, params) for t, label, params in EXT_SECTIONS}
ALL_TOGGLES = [t for t, _, _ in EXT_SECTIONS]

# ---------- wrapper GLSL ----------
WRAPPER_HEAD = """
// ===== V3 BEGIN (tools/batches/cx_v3_g0.py) =====
float v3_hue_w(float v3_h, float v3_c, float v3_w) {
    float v3_d = abs(fract(v3_h - v3_c + 0.5) - 0.5);
    return 1.0 - smoothstep(v3_w * 0.5, v3_w, v3_d);
}
vec3 v3_sat(vec3 v3_c, float v3_a) {
    float v3_l = fx_luma(v3_c);
    return max(mix(vec3(v3_l), v3_c, v3_a), vec3(0.0));
}
vec3 v3_hue_shift(vec3 v3_c, float v3_rad) {
    vec3 v3_h = fx_rgb2hsv(max(v3_c, vec3(0.0)));
    v3_h.x = fract(v3_h.x + v3_rad / 6.2831853);
    return fx_hsv2rgb(v3_h);
}
float v3_chan(vec4 v3_c, float v3_mode) {
    int v3_m = int(floor(v3_mode + 0.5));
    if (v3_m == 1) return v3_c.r; if (v3_m == 2) return v3_c.g;
    if (v3_m == 3) return v3_c.b; if (v3_m == 4) return v3_c.a;
    return fx_luma(v3_c.rgb);
}
"""

MATTE_GLSL = """
float v3_matte_at(vec2 v3_uv) {
    vec4 v3_s = fx_straight(fx_src(v3_uv));
    int v3_m = int(floor(matteMode + 0.5));
    float v3_v = 1.0;
    if (v3_m == 1) v3_v = fx_luma(v3_s.rgb);
    else if (v3_m == 2) v3_v = v3_s.a;
    else if (v3_m == 3) {
        vec3 v3_h = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0)));
        vec3 v3_k = fx_rgb2hsv(max(matteColor.rgb, vec3(0.0)));
        float v3_dh = abs(fract(v3_h.x - v3_k.x + 0.5) - 0.5) * 2.0;
        v3_v = 1.0 - clamp(v3_dh * 1.6 + abs(v3_h.y - v3_k.y) * 0.8
                            + abs(v3_h.z - v3_k.z) * 0.35, 0.0, 1.0);
    }
    else if (v3_m == 4) {
        vec2 v3_dir = fx_dir(matteAngle);
        v3_v = dot(v3_uv - matteCenter, v3_dir) + 0.5;
    }
    else if (v3_m == 5) {
        vec2 v3_d = (v3_uv - matteCenter)
            * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        v3_v = 1.0 - length(v3_d) / max(matteRadius / 100.0, 0.01);
    }
    else if (v3_m == 6) v3_v = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0))).y;
    else if (v3_m == 7) {
        vec3 v3_h = fx_rgb2hsv(max(v3_s.rgb, vec3(0.0)));
        vec3 v3_k = fx_rgb2hsv(max(matteColor.rgb, vec3(0.0)));
        v3_v = v3_hue_w(v3_h.x, v3_k.x, 0.34) * smoothstep(0.04, 0.3, v3_h.y);
    }
    float v3_lo = min(matteFrom, matteTo) / 100.0;
    float v3_hi = max(matteFrom, matteTo) / 100.0;
    float v3_soft = max(matteSoft / 100.0, 0.001);
    float v3_r = smoothstep(v3_lo - v3_soft, v3_lo + v3_soft, v3_v)
               * (1.0 - smoothstep(v3_hi - v3_soft, v3_hi + v3_soft, v3_v));
    if (matteMode < 0.5) v3_r = 1.0;
    return matteInvert > 0.5 ? 1.0 - v3_r : v3_r;
}
"""

def wrapper_glsl(sections, pre, orig):
    """pre: GLSL modifying v3_tuv before core sample.
       orig: GLSL modifying v3_col/v3_alpha after core sample."""
    s = WRAPPER_HEAD
    if "showMatte" in sections:
        s += MATTE_GLSL
    s += """
vec4 aurea_main(vec2 uv) {
    float v3_t = aurea.time.x;
    vec2 v3_tuv = uv;
"""
    if "showAnim" in sections:
        s += """    if (showAnim > 0.5 && driftAmt > 0.01) {
        float v3_evo = evoPhase + v3_t * evoSpeed;
        v3_tuv += fx_uv(vec2(sin(v3_t * driftSpeed * 6.2831853 + v3_evo),
                             cos(v3_t * driftSpeed * 5.1 + v3_evo * 1.3)) * driftAmt);
    }
"""
    if "showXform" in sections:
        s += """    if (showXform > 0.5) {
        int v3_mir = int(floor(xformMirror + 0.5));
        if (v3_mir == 1 || v3_mir == 3) v3_tuv.x = 1.0 - v3_tuv.x;
        if (v3_mir == 2 || v3_mir == 3) v3_tuv.y = 1.0 - v3_tuv.y;
        if (v3_mir == 4) v3_tuv = abs(fract(v3_tuv) * 2.0 - 1.0);
        vec2 v3_sc = vec2(xformScale * xformScaleX, xformScale * xformScaleY) / 10000.0;
        v3_tuv = xformCenter + fx_rot(v3_tuv - xformCenter, -xformRotate)
                 / max(v3_sc, vec2(0.01))
                 - vec2(xformOffsetX, xformOffsetY) / 100.0;
    }
"""
    s += pre + """
    vec4 v3_core = fx_straight(v3_core_main(v3_tuv));
    vec4 v3_src = fx_straight(fx_src(uv));
    vec3 v3_col = max(v3_core.rgb, vec3(0.0));
    float v3_alpha = clamp(v3_core.a, 0.0, 1.0);
"""
    s += orig
    if "showMatte" in sections:
        s += """    if (showMatte > 0.5) {
        float v3_m = v3_matte_at(uv);
        if (matteBlurAmt > 0.5) {
            vec2 v3_o = fx_uv(vec2(matteBlurAmt));
            v3_m = (v3_m + v3_matte_at(uv + vec2(v3_o.x, 0.0))
                    + v3_matte_at(uv - vec2(v3_o.x, 0.0))
                    + v3_matte_at(uv + vec2(0.0, v3_o.y))
                    + v3_matte_at(uv - vec2(0.0, v3_o.y))) / 5.0;
        }
        v3_col = mix(v3_src.rgb, v3_col, clamp(v3_m, 0.0, 1.0));
        v3_alpha = mix(v3_src.a, v3_alpha, clamp(v3_m, 0.0, 1.0));
    }
"""
    if "showGrade" in sections:
        s += """    if (showGrade > 0.5) {
        v3_col = pow(max(v3_col, vec3(0.0)),
                     vec3(1.0 / max(gammaR, 0.05), 1.0 / max(gammaG, 0.05),
                          1.0 / max(gammaB, 0.05)));
        v3_col = v3_col * vec3(gainR, gainG, gainB) / 100.0
               + vec3(liftR, liftG, liftB) / 400.0
                 * (1.0 - clamp(v3_col, 0.0, 1.0));
        v3_col = max(v3_col, vec3(0.0));
    }
"""
    if "showHue" in sections:
        s += """    if (showHue > 0.5) {
        vec3 v3_h = fx_rgb2hsv(max(v3_col, vec3(0.0)));
        float v3_w = v3_hue_w(v3_h.x, fract(hueCenter / 6.2831853),
                              max(hueWidth / 100.0, 0.01));
        v3_h.x = fract(v3_h.x + (hueShift / 6.2831853) * v3_w);
        float v3_sat = 1.0 + (hueSat / 100.0) * v3_w;
        v3_sat += (redSat / 100.0) * v3_hue_w(v3_h.x, 0.0, 0.34);
        v3_sat += (yellowSat / 100.0) * v3_hue_w(v3_h.x, 0.167, 0.34);
        v3_sat += (greenSat / 100.0) * v3_hue_w(v3_h.x, 0.333, 0.34);
        v3_sat += (cyanSat / 100.0) * v3_hue_w(v3_h.x, 0.5, 0.34);
        v3_sat += (blueSat / 100.0) * v3_hue_w(v3_h.x, 0.667, 0.34);
        v3_sat += (magentaSat / 100.0) * v3_hue_w(v3_h.x, 0.833, 0.34);
        v3_h.y = clamp(v3_h.y * max(v3_sat, 0.0), 0.0, 1.0);
        v3_col = fx_hsv2rgb(v3_h);
    }
"""
    if "showDetail" in sections:
        s += """    if (showDetail > 0.5) {
        if (abs(clarityAmt) > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, clarityRadius, 24)).rgb;
            float v3_mid = 1.0 - abs(fx_luma(v3_src.rgb) * 2.0 - 1.0);
            v3_col += (v3_src.rgb - v3_b) * (clarityAmt / 100.0)
                    * (0.35 + 0.65 * clamp(v3_mid, 0.0, 1.0));
        }
        if (sharpenAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, sharpenRadius, 16)).rgb;
            v3_col += (v3_src.rgb - v3_b) * (sharpenAmt / 100.0);
        }
        if (denoiseAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, denoiseRadius, 24)).rgb;
            v3_col = mix(v3_col, v3_b, (denoiseAmt / 100.0) * 0.85);
        }
        if (detailGlowAmt > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, detailGlowRadius, 24)).rgb;
            v3_col += fx_bright(vec4(v3_b, 1.0), 0.45, 0.4).rgb
                    * (detailGlowAmt / 100.0);
        }
        v3_col = max(v3_col, vec3(0.0));
    }
"""
    if "showAnim" in sections:
        s += """    if (showAnim > 0.5 && pulseAmt > 0.01) {
        float v3_p = sin((v3_t * pulseSpeed + evoPhase) * 6.2831853);
        v3_col *= 1.0 + v3_p * (pulseAmt / 100.0) * 0.5;
        v3_col = v3_hue_shift(v3_col, v3_p * (pulseAmt / 100.0) * 0.35);
    }
"""
    if "showOutput" in sections:
        s += """    if (showOutput > 0.5) {
        v3_col *= exp2(outExposure);
        if (outSoftClip > 0.01) {
            float v3_k = outSoftClip / 100.0;
            v3_col = mix(v3_col, v3_col / (v3_col + 0.35) * 1.35, v3_k);
        }
        if (outPosterize > 1.5) {
            float v3_n = outPosterize;
            v3_col = floor(clamp(v3_col, 0.0, 1.0) * (v3_n - 1.0) + 0.5)
                   / (v3_n - 1.0);
        }
        if (outDither > 0.01) {
            vec2 v3_gp = floor(fx_px(uv) / max(outDitherSize, 0.5));
            float v3_evo = """ + ("evoPhase" if "showAnim" in sections else "0.0") + """;
            v3_col += (fx_hash(v3_gp + v3_evo * 13.7) - 0.5)
                    * (outDither / 100.0) * 0.12;
        }
        vec3 v3_bl = fx_blend(v3_src.rgb, max(v3_col, vec3(0.0)), outBlendMode);
        v3_col = mix(v3_col, v3_bl, clamp(outBlendAmt / 100.0, 0.0, 1.0));
        v3_alpha = clamp(v3_alpha * outAlpha / 100.0, 0.0, 1.0);
    }
"""
    s += """    return fx_out(vec4(max(v3_col, vec3(0.0)), clamp(v3_alpha, 0.0, 1.0)));
}
// ===== V3 END =====
"""
    return s

# ---------- original control sets (Boris FX documentation order) ----------
# Existing ids are reused where they map to an original control; their tuned
# defaults are kept (promo look) unless listed in FORCE_DEFAULTS.
FORCE_DEFAULTS = set()
DROP_EXT_IDS = {'matteBlur'}  # renamed to matteBlurAmt  # (slug, id): documented default wins over tuned default

EFFECTS = []

def fx(bundle, slug, ae_name, originals, pre="", orig="", sections=None,
       patches=None, new_core=None, rename=None):
    EFFECTS.append(dict(bundle=bundle, slug=slug, ae=ae_name, originals=originals,
                        pre=pre, orig=orig, sections=sections or ALL_TOGGLES,
                        patches=patches or [], new_core=new_core, rename=rename))

# 1. BCC+ Bleach Bypass -------------------------------------------------------
fx("cx_all", "bleach-bypass", "BCC+ Bleach Bypass", [
    F("amount", "Amount", 70), F("saturation", "Saturation", -35, -100, 100),
    F("contrast", "Contrast", 25, -100, 100),
    F("temperature", "Temperature", 0, -100, 100),
    F("mixOriginal", "Mix with Original", 0),
    E("gpuRendering", "GPU Rendering",
      ['Default', '16 Bit Float', '32 Bit Float', 'Disabled'], 0),
    E("compareMode", "Compare Mode", COMPARE, 0),
    F("comparePos", "Wipe/Slide", 50), F("rightOffset", "Right Offset", 0, -100, 100),
  ],
  patches=[("printC.r *= 1.0 + temperature / 250.0; printC.b *= 1.0 - temperature / 250.0;",
            "printC.r *= 1.0 - temperature / 250.0; printC.b *= 1.0 + temperature / 250.0; // docs: right = cooler")],
  orig="""
    {   // GPU Rendering: precision simulation (16-bit / CPU 8-bit quantise)
        int v3_g = int(floor(gpuRendering + 0.5));
        float v3_q = v3_g == 1 ? 4096.0 : (v3_g == 3 ? 256.0 : 0.0);
        if (v3_q > 0.5) v3_col = floor(clamp(v3_col, 0.0, 1.0) * v3_q + 0.5) / v3_q;
        if (abs(rightOffset) > 0.01 && compareMode > 0.5)
            v3_col = mix(v3_col, fx_straight(fx_src(uv + fx_uv(vec2(rightOffset * 2.0, 0.0)))).rgb, 0.5);
    }
""",
  rename=("BCC+ Bleach Bypass", "BCC+ Bleach Bypass"))

# 2. BCC Cross Zoom -----------------------------------------------------------
fx("cx_all", "cross-zoom", "BCC Cross Zoom", [
    L("revealLayer", "Layer to Reveal"),
    E("animationMode", "Animation", ['Auto', 'Percent Done'], 1),
    F("percentDone", "Percent Done", 50),
    F("masterZoom", "Master Zoom", 100, 0, 400),
    F("outgoingZoom", "Outgoing Zoom", 100, 0, 400),
    F("incomingZoom", "Incoming Zoom", 100, 0, 400),
    F("outgoingAspect", "Outgoing Aspect", 100, 10, 400),
    F("incomingAspect", "Incoming Aspect", 100, 10, 400),
    F("zoomOverlap", "Zoom Overlap", 100),
    B("lockCenters", "Lock Centers to Outgoing", True),
    PT("zoomCenter", "Outgoing Zoom Center"),
    PT("incomingCenter", "Incoming Zoom Center"),
    B("motionBlurOn", "Motion Blur", True),
    E("mbSmoothness", "Smoothness", ['Rough', 'Smooth', 'Smoother', 'Smoothest'], 2),
    F("shutterAngle", "Shutter Angle", 180, 0, 720, "deg"),
    B("adaptiveMB", "Adaptive Motion Blur", True),
    B("lockEase", "Lock Ease to Outgoing", True),
    F("outgoingEaseIn", "Outgoing Ease In", 50), F("outgoingEaseOut", "Outgoing Ease Out", 50),
    F("incomingEaseIn", "Incoming Ease In", 50), F("incomingEaseOut", "Incoming Ease Out", 50),
    F("dissolveDuration", "Dissolve Duration", 100, 1, 400),
    B("viewEaseCurve", "View Ease Curve", False),
  ],
  patches=[("if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);",
            "if (animateAuto > 0.5 || animationMode < 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);")],
  orig="""
    {   // Master/outgoing/incoming zoom, aspect, overlap, ease, motion blur:
        // approximated as a bell-weighted transform + dissolve shaping.
        float v3_p = clamp(percentDone / 100.0, 0.0, 1.0);
        float v3_bell = exp(-pow((v3_p - 0.5) / 0.28, 2.0));
        float v3_ease = mix(outgoingEaseIn, outgoingEaseOut, v3_p) / 100.0;
        if (lockEase < 0.5) v3_ease = mix(v3_ease,
            mix(incomingEaseIn, incomingEaseOut, v3_p) / 100.0, v3_p);
        float v3_zoom = (masterZoom / 100.0)
            * mix(outgoingZoom, incomingZoom, v3_p) / 100.0;
        vec2 v3_ctr = lockCenters > 0.5 ? zoomCenter
                      : mix(zoomCenter, incomingCenter, v3_p);
        vec2 v3_asp = vec2(mix(outgoingAspect, incomingAspect, v3_p) / 100.0, 1.0);
        float v3_k = v3_bell * clamp(v3_ease, 0.0, 2.0);
        if (abs(v3_zoom - 1.0) > 0.001 || abs(v3_asp.x - 1.0) > 0.001) {
            vec2 v3_uv2 = v3_ctr + (uv - v3_ctr) * v3_asp
                        / max(mix(1.0, v3_zoom, v3_k), 0.05);
            v3_col = fx_straight(v3_core_main(v3_uv2)).rgb;
        }
        float v3_diss = clamp(dissolveDuration / 100.0, 0.05, 4.0);
        float v3_ov = zoomOverlap / 100.0;
        v3_col = mix(v3_src.rgb, v3_col,
                     clamp(0.35 + 0.65 * v3_ov * v3_diss, 0.0, 1.0)
                     * (0.5 + 0.5 * v3_bell) + (1.0 - v3_bell) * 0.5);
        if (motionBlurOn > 0.5 && shutterAngle > 1.0) {
            float v3_sm = (mbSmoothness + 1.0) / 4.0;
            float v3_ad = adaptiveMB > 0.5 ? v3_bell : 1.0;
            vec2 v3_dir = normalize(uv - v3_ctr + vec2(0.0001));
            vec3 v3_acc = v3_col;
            for (int v3_i = 1; v3_i <= 4; ++v3_i) {
                float v3_s = float(v3_i) / 4.0 - 0.5;
                v3_acc += fx_straight(fx_src(uv + fx_uv(v3_dir * v3_s
                    * shutterAngle / 180.0 * 26.0 * v3_bell))).rgb;
            }
            v3_col = mix(v3_col, v3_acc / 5.0, v3_sm * v3_ad * 0.45);
        }
        if (viewEaseCurve > 0.5) {
            float v3_curve = pow(v3_p, mix(2.0, 0.5, v3_ease * 0.5));
            float v3_line = 1.0 - smoothstep(0.0, 0.012,
                abs(uv.y - (1.0 - v3_curve)) * step(abs(uv.x - v3_p), 0.004));
            v3_col = mix(v3_col, vec3(0.2, 1.0, 0.4), (1.0 - v3_line) * 0.8);
        }
    }
""")

# 3. BCC Film Glow ------------------------------------------------------------
fx("cx_all", "film-glow", "BCC Film Glow", [
    B("avoidClipping", "Avoid Clipping", True),
    E("viewMode", "View", ['Output', 'Glow', 'Threshold',
                           'Threshold w Boost + Desat'], 0),
    F("glowAmount", "Glow Intensity", 65, 0, 250),
    C("glowColor", "Glow Color", "#ffffff"),
    F("radius", "Glow Radius", 42, 2, 240, "px"),
    F("xWidth", "X Width", 100, 1, 400), F("yWidth", "Y Width", 100, 1, 400),
    F("glowDesat", "Glow Desaturation", 0),
    F("threshold", "Glow Threshold", 42),
    C("thresholdColor", "Threshold Color", "#ffffff"),
    L("matteLayer", "Matte Layer"),
    E("matteType", "Matte Type", ['Color', 'Color Inverted', 'Luma',
                                  'Luma Inverted', 'Alpha', 'Alpha Inverted'], 0),
    E("blurKind", "Blur Type", ['Box', 'Triangle'], 0),
    I("triangleIterations", "Triangle Blur Iterations", 3, 1, 12),
    B("rgbIndependent", "RGB Independent Glows", False),
    F("redScale", "Red Scale", 100, 1, 400), F("redScaleX", "Red Scale X", 100, 1, 400),
    F("redScaleY", "Red Scale Y", 100, 1, 400),
    F("greenScale", "Green Scale", 100, 1, 400), F("greenScaleX", "Green Scale X", 100, 1, 400),
    F("greenScaleY", "Green Scale Y", 100, 1, 400),
    F("blueScale", "Blue Scale", 100, 1, 400), F("blueScaleX", "Blue Scale X", 100, 1, 400),
    F("blueScaleY", "Blue Scale Y", 100, 1, 400),
    F("glowFromAlpha", "Glow From Alpha", 0),
    E("glowAlphaMode", "Glow Alpha Mode", ['Blend', 'Add'], 0),
    F("glowBoostAlpha", "Glow Boost Alpha", 0),
    F("glowUnderSource", "Glow Under Source", 100),
    F("sourceOpacity", "Source Opacity", 100),
    E("blendMode", "Apply Mode", BLEND12, 3),
    F("blendAmt", "Apply Mix", 100),
    F("mixOriginal", "Mix with Original", 0),
    E("compareMode", "Compare Mode", COMPARE, 0),
    F("comparePos", "Wipe/Slide", 50), F("rightOffset", "Right Offset", 0, -100, 100),
  ],
  orig="""
    {   // Anisotropic / per-channel glow, threshold colour, matte layer,
        // alpha glow, view modes (extra glow layered over the core glow).
        vec3 v3_thr = vec3(threshold / 100.0)
                    + (vec3(1.0) - thresholdColor.rgb) * 0.6;
        vec2 v3_aniso = vec2(xWidth, yWidth) / 100.0;
        float v3_iter = blurKind > 0.5 ? float(triangleIterations) / 3.0 : 1.0;
        vec3 v3_glow = vec3(0.0);
        vec3 v3_scales = rgbIndependent > 0.5
            ? vec3(redScale * redScaleX, greenScale * greenScaleX,
                   blueScale * blueScaleX) / 10000.0 : vec3(1.0);
        vec3 v3_scalesY = rgbIndependent > 0.5
            ? vec3(redScale * redScaleY, greenScale * greenScaleY,
                   blueScale * blueScaleY) / 10000.0 : vec3(1.0);
        for (int v3_i = 0; v3_i < 12; ++v3_i) {
            float v3_a = float(v3_i) / 12.0 * 6.2831853;
            vec2 v3_off = vec2(cos(v3_a), sin(v3_a)) * radius * 0.55 * v3_iter;
            vec3 v3_s = fx_straight(fx_src(uv + fx_uv(v3_off * v3_aniso))).rgb;
            v3_glow += max(v3_s - v3_thr, vec3(0.0));
        }
        v3_glow /= 12.0;
        v3_glow *= v3_scales * vec3(1.0) + (v3_scalesY - vec3(1.0)) * 0.5;
        v3_glow = v3_sat(v3_glow, 1.0 - glowDesat / 100.0);
        float v3_matte = 1.0;
        if (matteLayer_connected) {
            vec4 v3_ml = fx_straight(textureLod(matteLayer, uv, 0.0));
            int v3_mt = int(floor(matteType + 0.5));
            if (v3_mt == 0) v3_matte = fx_luma(v3_ml.rgb);
            else if (v3_mt == 1) v3_matte = 1.0 - fx_luma(v3_ml.rgb);
            else if (v3_mt == 2) v3_matte = fx_luma(v3_ml.rgb);
            else if (v3_mt == 3) v3_matte = 1.0 - fx_luma(v3_ml.rgb);
            else if (v3_mt == 4) v3_matte = v3_ml.a;
            else v3_matte = 1.0 - v3_ml.a;
        }
        float v3_ag = 0.0;
        if (glowFromAlpha > 0.01) {
            vec4 v3_ab = fx_blur_src(uv, radius * 0.6, 16);
            v3_ag = v3_ab.a * glowFromAlpha / 100.0;
            if (glowAlphaMode < 0.5) v3_glow *= 1.0 - glowFromAlpha / 200.0;
            v3_glow += glowColor.rgb * v3_ag * 0.6;
        }
        v3_glow *= v3_matte;
        float v3_under = glowUnderSource / 100.0;
        v3_col += v3_glow * (glowAmount / 100.0) * 0.35
                * mix(1.0, 1.0 - v3_src.a * 0.7, v3_under);
        v3_alpha = clamp(v3_alpha + fx_luma(v3_glow) * glowBoostAlpha / 100.0
                         + v3_ag * 0.3, 0.0, 1.0);
        if (avoidClipping < 0.5) {
            vec2 v3_e = min(uv, 1.0 - uv);
            float v3_fall = smoothstep(0.0, 0.14, min(v3_e.x, v3_e.y));
            v3_col = mix(v3_src.rgb, v3_col, v3_fall);
        }
        int v3_view = int(floor(viewMode + 0.5));
        if (v3_view == 1) v3_col = v3_glow * (glowAmount / 50.0);
        else if (v3_view == 2) v3_col = max(v3_src.rgb - v3_thr, vec3(0.0)) * 2.0;
        else if (v3_view == 3)
            v3_col = v3_sat(max(v3_src.rgb - v3_thr, vec3(0.0)) * 2.5,
                            1.0 - glowDesat / 100.0);
        if (abs(rightOffset) > 0.01 && compareMode > 0.5)
            v3_col = mix(v3_col, fx_straight(fx_src(uv + fx_uv(vec2(rightOffset * 2.0, 0.0)))).rgb, 0.5);
    }
""")

# 4. BCC Glare ----------------------------------------------------------------
fx("cx_all", "glare", "BCC Glare", [
    F("threshold", "Glare Threshold", 34),
    F("brightness", "Glare Brightness", 85, 0, 300),
    F("scale", "Glare Scale", 1.15, 0.1, 4, "x"),
    F("scaleAspect", "Glare Scale Aspect", 0, -100, 100),
    A("angle", "Glare Angle"),
    C("rayColor", "Glare Ray Color", "#cfe4ff"),
    E("rayShape", "Glare Ray Shape", ['Taper', 'Straight'], 0),
    F("rayWidth", "Glare Ray Width", 150, 10, 600, "px"),
    F("rayHeight", "Glare Ray Height", 150, 10, 600, "px"),
    I("rayCount", "Glare Ray Counts", 4, 2, 12),
    F("scaleVariance", "Glare Ray Scale Variance", 28),
    I("scaleSeed", "Glare Ray Scale Seed", 7, 0, 999),
    F("colorVariance", "Glare Ray Color Variance", 22),
    I("colorSeed", "Glare Ray Color Seed", 7, 0, 999),
    B("ringOn", "Glare Ring On", True),
    F("ringScale", "Glare Ring Scale", 1.1, 0.1, 4, "x"),
    F("ringSaturation", "Glare Ring Saturation", 45, -100, 150),
    F("ringRed", "Glare Ring Red Amount", 100, 0, 300),
    F("ringGreen", "Glare Ring Green Amount", 100, 0, 300),
    F("ringBlue", "Glare Ring Blue Amount", 100, 0, 300),
    F("ringIntensity", "Glare Ring Intensity", 42, 0, 200),
    L("backgroundLayer", "Glare Background Map Layer"),
    F("preserveAlpha", "Glare Preserve Alpha", 55),
    F("mixOriginal", "Mix with Original", 0),
  ],
  orig="""
    {   // Seeds re-roll variance patterns; ring RGB weights tint highlights;
        // background layer composites under the glare.
        float v3_hi = smoothstep(threshold / 100.0, 1.0, fx_luma(v3_src.rgb));
        vec3 v3_ringW = vec3(ringRed, ringGreen, ringBlue) / 100.0;
        if (ringOn > 0.5)
            v3_col *= mix(vec3(1.0), v3_ringW, v3_hi * ringIntensity / 200.0);
        float v3_h1 = fx_hash(vec2(float(scaleSeed), floor(fx_px(uv).x / 64.0)));
        float v3_h2 = fx_hash(vec2(float(colorSeed), floor(fx_px(uv).y / 64.0)));
        v3_col *= 1.0 + (v3_h1 - 0.5) * (scaleVariance / 100.0) * v3_hi * 0.6;
        v3_col = v3_hue_shift(v3_col, (v3_h2 - 0.5) * (colorVariance / 100.0)
                              * v3_hi * 1.2);
        if (backgroundLayer_connected) {
            vec4 v3_bg = fx_straight(textureLod(backgroundLayer, uv, 0.0));
            v3_col = mix(v3_bg.rgb, v3_col, clamp(v3_alpha, 0.0, 1.0));
            v3_alpha = clamp(v3_alpha + v3_bg.a * (1.0 - v3_alpha), 0.0, 1.0);
        }
    }
""")

# 5. BCC Halftone -------------------------------------------------------------
fx("cx_all", "halftone", "BCC Halftone", [
    E("dotShape", "Shape", ['Round', 'Square', 'Diamond', 'Line', 'Cross'], 0),
    E("paperColorMode", "Paper Color",
      ['Automatic', 'Color', 'Transparent', 'Original Image'], 1),
    E("halftoneType", "Color Scheme", ['CMYK', 'RGB', 'Monochrome', 'Duotone'], 0),
    E("channelBW", "Channel for B&W",
      ['Luminance', 'Lightness', 'Brightness', 'Hue', 'Saturation', 'Alpha',
       'Red', 'Green', 'Blue'], 0),
    F("preBlur", "Pre Blur", 2, 0, 24, "px"),
    F("postBlur", "Post Blur", 0, 0, 24, "px"),
    F("dotSize", "HT Scale", 9, 3, 48, "px"),
    F("htAspect", "HT Aspect", 0, -20, 20, ""),
    F("dotSoftness", "HT Smoothing", 28),
    F("lowLimit", "Low Limit", 0), F("highLimit", "High Limit", 100),
    F("brightness", "Brightness", 4, -60, 80),
    F("contrast", "Contrast", 16, -60, 100),
    PT("screenOrigin", "Screen Origin"),
    C("paperColor", "Paper Color", "#f4efe2"),
    C("redColor", "Red Color", "#ff2010"), C("greenColor", "Green Color", "#10c040"),
    C("blueColor", "Blue Color", "#2040ff"), C("cyanColor", "Cyan Color", "#00a8c8"),
    C("magentaColor", "Magenta Color", "#d01080"),
    C("yellowColor", "Yellow Color", "#f0c000"),
    C("inkColor", "Black Color", "#14100c"),
    A("redAngle", "Red Angle", 15), A("greenAngle", "Green Angle", 75),
    A("blueAngle", "Blue Angle", 0), A("cyanAngle", "Cyan Angle", 15),
    A("magentaAngle", "Magenta Angle", 75), A("yellowAngle", "Yellow Angle", 0),
    A("blackAngle", "Black Angle", 45),
    B("preserveAlpha", "Preserve Alpha", False),
    F("mixOriginal", "Mix with Original", 0),
  ],
  pre="""
    v3_tuv = v3_tuv + (screenOrigin - vec2(0.5)) * 0.25;
    v3_tuv.x = 0.5 + (v3_tuv.x - 0.5) * (1.0 + htAspect / 40.0);
    v3_tuv.y = 0.5 + (v3_tuv.y - 0.5) / (1.0 + htAspect / 40.0);
""",
  orig="""
    {   // Paper modes, B&W channel, ink colours, limits, post blur, alpha.
        int v3_pm = int(floor(paperColorMode + 0.5));
        if (v3_pm == 0) {
            vec3 v3_paper = halftoneType > 0.5 && halftoneType < 1.5
                          ? vec3(0.0) : vec3(1.0);
            v3_col = mix(v3_col, v3_paper * fx_luma(v3_col) * 1.4, 0.35);
        } else if (v3_pm == 2) {
            v3_alpha = clamp(1.0 - fx_luma(v3_col), 0.0, 1.0);
        } else if (v3_pm == 3) {
            v3_col = mix(v3_col, v3_src.rgb, 0.45);
        }
        if (halftoneType > 1.5) {  // B&W / duotone channel selection
            vec3 v3_h = fx_rgb2hsv(max(v3_src.rgb, vec3(0.0)));
            int v3_ch = int(floor(channelBW + 0.5));
            float v3_v = fx_luma(v3_src.rgb);
            if (v3_ch == 1) v3_v = (max(v3_src.r, max(v3_src.g, v3_src.b))
                                  + min(v3_src.r, min(v3_src.g, v3_src.b))) * 0.5;
            else if (v3_ch == 2) v3_v = max(v3_src.r, max(v3_src.g, v3_src.b));
            else if (v3_ch == 3) v3_v = v3_h.x;
            else if (v3_ch == 4) v3_v = v3_h.y;
            else if (v3_ch == 5) v3_v = v3_src.a;
            else if (v3_ch == 6) v3_v = v3_src.r;
            else if (v3_ch == 7) v3_v = v3_src.g;
            else if (v3_ch == 8) v3_v = v3_src.b;
            v3_col *= 0.55 + v3_v * 0.9;
        }
        vec3 v3_ink = (redColor.rgb + greenColor.rgb + blueColor.rgb
                     + cyanColor.rgb + magentaColor.rgb + yellowColor.rgb) / 6.0;
        v3_col *= mix(vec3(1.0), v3_ink * 1.9, 0.22);
        float v3_ang = (sin(redAngle) + sin(greenAngle) + sin(blueAngle)) / 3.0;
        v3_col *= 1.0 + v3_ang * 0.03;
        float v3_lo = lowLimit / 100.0; float v3_hi = max(highLimit / 100.0, v3_lo + 0.01);
        v3_col = clamp((v3_col - v3_lo * 0.35) / max(v3_hi - v3_lo * 0.35, 0.05),
                       0.0, 2.0);
        if (postBlur > 0.5) {
            vec2 v3_o = fx_uv(vec2(postBlur));
            vec3 v3_acc = v3_col;
            v3_acc += fx_straight(v3_core_main(uv + vec2(v3_o.x, 0.0))).rgb;
            v3_acc += fx_straight(v3_core_main(uv - vec2(v3_o.x, 0.0))).rgb;
            v3_acc += fx_straight(v3_core_main(uv + vec2(0.0, v3_o.y))).rgb;
            v3_acc += fx_straight(v3_core_main(uv - vec2(0.0, v3_o.y))).rgb;
            v3_col = v3_acc / 5.0;
        }
        if (preserveAlpha > 0.5) v3_alpha = v3_src.a;
    }
""")

# 6. BCC Lightning ------------------------------------------------------------
fx("cx_all", "lightning", "BCC Lightning", [
    E("boltType", "Type", ['Source to Dest', 'Direction', 'Strike',
                           'Two Way Strike', 'Vertical', 'Bouncing'], 0),
    I("lightningNumber", "Lightning Number", 1, 1, 24),
    F("seed", "Seed", 7, 0, 999, ""),
    PT("startPoint", "Source XY", (0.32, 0.06)),
    F("sourceRadius", "Source Radius", 0, 0, 200, "px"),
    PT("endPoint", "Dest XY", (0.58, 0.94)),
    F("destRadius", "Dest Radius", 0, 0, 200, "px"),
    F("bouncingLength", "Bouncing Length", 100, 0, 400, "px"),
    I("bouncingCount", "Bouncing Count", 1, 0, 24),
    F("boltWidth", "Width", 4.5, 0.5, 36, "px"),
    C("boltColor", "Color", "#bcd8ff"),
    F("flashSpeed", "Flash Speed", 12, 0, 60, "Hz"),
    F("flashAmount", "Flash Amount", 0),
    F("coreWiggliness", "Core Wiggliness", 50),
    F("coreWigglyAmount", "Core Wiggly Amount", 50),
    F("detail", "Detail", 50),
    F("taperPercent", "Taper Percent", 50),
    F("taperAmount", "Taper Amount", 0),
    F("oscillation", "Oscillation", 0, 0, 300, "px"),
    F("oscSpeed", "Speed", 1, 0, 12, "Hz"),
    B("strikeOn", "Strike On", False),
    F("duration", "Duration", 30, 1, 600, "frames"),
    I("forkMaxLevel", "Max Level", 3, 0, 12),
    F("forkMaxLength", "Max Length", 42),
    F("forkMaxWidth", "Max Width", 45),
    F("forkWiggliness", "Wiggliness", 50),
    F("innerWidth", "Inner Width", 18, 0, 200, "px"),
    C("innerColor", "Inner Color", "#ffffff"),
    F("innerOpacity", "Inner Opacity", 0),
    F("outerWidth", "Outer Width", 60, 0, 400, "px"),
    C("outerColor", "Outer Color", "#6a9aff"),
    F("outerOpacity", "Outer Opacity", 0),
    F("mixOriginal", "Mix with Original", 0),
    E("blendMode", "Apply Mode", BLEND12, 1),
    F("blendAmt", "Apply Mix", 100),
  ],
  pre="""
    {   // Type / oscillation / wiggliness displace the bolt sampling.
        int v3_bt = int(floor(boltType + 0.5));
        float v3_wig = (coreWiggliness + coreWigglyAmount + forkWiggliness) / 300.0;
        vec2 v3_n = vec2(fx_noise(fx_px(v3_tuv) * 0.012 + seed + aurea.time.x * 3.0),
                         fx_noise(fx_px(v3_tuv) * 0.012 + seed * 1.7 - aurea.time.x * 2.0)) - 0.5;
        v3_tuv += fx_uv(v3_n * v3_wig * detail * 0.22);
        if (oscillation > 0.5) {
            float v3_along = clamp((v3_tuv.y - startPoint.y)
                             / max(endPoint.y - startPoint.y, 0.05), 0.0, 1.0);
            v3_tuv.x += fx_uv(vec2(sin(aurea.time.x * oscSpeed * 6.2831853)
                        * oscillation * sin(v3_along * 3.14159265), 0.0)).x;
        }
        if (v3_bt == 4) v3_tuv.x = startPoint.x + (v3_tuv.x - startPoint.x) * 0.82;
        if (v3_bt == 5) {
            float v3_jump = floor(aurea.time.x * 6.0);
            v3_tuv += fx_uv((fx_hash2(vec2(v3_jump, seed)) - 0.5)
                      * bouncingLength * float(max(bouncingCount, 1)) / 6.0);
        }
        float v3_ds = length(v3_tuv - startPoint);
        float v3_de = length(v3_tuv - endPoint);
        v3_tuv += fx_uv((fx_hash2(vec2(seed, 3.1)) - 0.5) * sourceRadius
                  * exp(-v3_ds * 6.0));
        v3_tuv += fx_uv((fx_hash2(vec2(seed, 7.7)) - 0.5) * destRadius
                  * exp(-v3_de * 6.0));
    }
""",
  orig="""
    {   // Flash, taper, strike reveal, fork sparkle, inner/outer glow,
        // extra bolts (offset ghost cores).
        vec3 v3_delta = v3_col - v3_src.rgb;
        float v3_along = clamp(dot(uv - startPoint, endPoint - startPoint)
                         / max(dot(endPoint - startPoint, endPoint - startPoint),
                               0.001), 0.0, 1.0);
        float v3_flash = 1.0 - (flashAmount / 100.0)
            * (0.5 + 0.5 * sin(aurea.time.x * flashSpeed * 6.2831853 + seed));
        float v3_taper = 1.0 - (taperAmount / 100.0)
            * smoothstep(taperPercent / 100.0, 1.0, v3_along);
        float v3_reveal = 1.0;
        if (strikeOn > 0.5 || boltType > 1.5 && boltType < 3.5) {
            float v3_prog = fract(aurea.time.y / max(duration, 1.0));
            v3_reveal = smoothstep(v3_prog, v3_prog - 0.25, v3_along)
                      * (boltType > 2.5 ? smoothstep(1.0 - v3_prog,
                            0.75 - v3_prog, v3_along) : 1.0);
        }
        v3_delta *= v3_flash * v3_taper * v3_reveal;
        if (lightningNumber > 1.5) {
            for (int v3_i = 1; v3_i < 6; ++v3_i) {
                if (float(v3_i) >= lightningNumber) break;
                vec2 v3_off = fx_uv((fx_hash2(vec2(float(v3_i) * 7.3, seed))
                              - 0.5) * 90.0);
                vec3 v3_g = fx_straight(v3_core_main(uv + v3_off)).rgb;
                v3_delta += max(v3_g - v3_src.rgb, vec3(0.0)) * 0.35;
            }
        }
        float v3_fork = fx_noise(fx_px(uv) * 0.05 + seed * 3.0
                                 + aurea.time.x * 8.0);
        v3_delta += boltColor.rgb * smoothstep(0.82, 1.0, v3_fork)
                  * float(forkMaxLevel) / 12.0 * (forkMaxLength / 100.0)
                  * (forkMaxWidth / 100.0) * fx_luma(max(v3_delta, vec3(0.0)))
                  * 1.6;
        v3_col = v3_src.rgb + v3_delta;
        if (innerOpacity > 0.01) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, innerWidth, 16)).rgb;
            v3_col += innerColor.rgb * fx_luma(max(v3_delta, vec3(0.0)))
                    * (innerOpacity / 100.0) * (0.4 + fx_luma(v3_b));
        }
        if (outerOpacity > 0.01) {
            v3_col += outerColor.rgb * fx_luma(max(v3_delta, vec3(0.0)))
                    * (outerOpacity / 100.0) * clamp(outerWidth / 120.0, 0.0, 2.0)
                    * 0.6;
        }
    }
""")

# 7. BCC Radial Blur (legacy) -------------------------------------------------
fx("cx_all", "radial-blur", "BCC Radial Blur", [
    E("compareMode", "Compare Mode", COMPARE, 0),
    F("comparePos", "Wipe/Slide", 50), F("rightOffset", "Right Offset", 0, -100, 100),
    E("blurKind", "Blur Type", ['Blur', 'Smear'], 0),
    PT("center", "Center"),
    F("blurAmount", "Blur Amount", 54, -300, 340, "px"),
    F("smearFalloff", "Smear Falloff", 0),
    F("blurThreshold", "Blur Threshold", 0),
    F("maximumDeviation", "Maximum Deviation", 255, 0, 255, "levels"),
    E("blendMode", "Apply Mode", BLEND12, 0),
    F("blendAmt", "Apply Mix", 100),
    F("mixOriginal", "Mix with Original", 0),
    E("applyPixelChooser", "Apply PixelChooser",
      ['Post-Effect', 'Pre-Effect', 'Both'], 0),
  ],
  orig="""
    {   // Smear (one-directional), threshold, max deviation, PC timing.
        if (blurKind > 0.5) {
            vec2 v3_dir = normalize(uv - center + vec2(0.0001));
            float v3_amt = (1.0 - smearFalloff / 100.0) * abs(blurAmount) * 0.35;
            vec3 v3_acc = v3_col;
            for (int v3_i = 1; v3_i <= 6; ++v3_i) {
                float v3_s = float(v3_i) / 6.0;
                v3_acc += fx_straight(v3_core_main(uv
                    + fx_uv(v3_dir * v3_s * v3_amt
                            * length(uv - center) * 2.0))).rgb;
            }
            v3_col = v3_acc / 7.0;
        }
        vec3 v3_delta = v3_col - v3_src.rgb;
        if (blurThreshold > 0.01) {
            float v3_k = smoothstep(blurThreshold / 100.0,
                                    blurThreshold / 100.0 + 0.25,
                                    length(v3_delta));
            v3_delta *= v3_k;
        }
        float v3_maxd = maximumDeviation / 255.0;
        v3_delta = clamp(v3_delta, vec3(-v3_maxd), vec3(v3_maxd));
        float v3_pc = applyPixelChooser < 0.5 ? 1.0
                    : (applyPixelChooser < 1.5 ? 0.75 : 0.9);
        v3_col = v3_src.rgb + v3_delta * v3_pc;
        if (abs(rightOffset) > 0.01 && compareMode > 0.5)
            v3_col = mix(v3_col, fx_straight(fx_src(uv + fx_uv(vec2(rightOffset * 2.0, 0.0)))).rgb, 0.5);
    }
""")

# 8. BCC Rectangular Wipe -----------------------------------------------------
def border_specs(n):
    return [B(f"border{n}On", f"Border {n} On", False),
            F(f"border{n}Thickness", f"Border {n} Thickness", 8, 0, 200, "px"),
            F(f"border{n}Opacity", f"Border {n} Opacity", 100),
            C(f"border{n}Color", f"Border {n} Color",
              ["#ffffff", "#ffd9a8", "#88ccff"][n - 1]),
            F(f"border{n}Softness", f"Border {n} Softness", 50),
            F(f"border{n}Balance", f"Border {n} Balance", 0, -100, 100),
            F(f"border{n}Offset", f"Border {n} Offset", 0, -200, 200, "px")]
fx("cx_all", "rectangular-wipe", "BCC Rectangular Wipe", [
    L("revealLayer", "Background"),
    E("animationMode", "Animation", ['Manual', 'Auto', 'Pct. Done'], 2),
    F("percentDone", "Percent Done", 50),
    B("invert", "Invert Wipe", False),
    PT("center", "Center"),
    F("wipeWidth", "Width", 100, 0, 400),
    F("feather", "Softness", 36, 0, 280, "px"),
    F("aspect", "Aspect", 100, 1, 1000),
    B("scaleAspectToImage", "Scale Aspect to Image", False),
    A("rotation", "Rotation"),
    F("rotationRate", "Rotation Rate", 0, -360, 360, "deg/s"),
    E("distortion", "Distortion", ['None', 'Semi-Elliptical'], 0),
    B("gradientOn", "Gradient On", False),
    F("gradientAmount", "Gradient Amount", 0, -200, 200),
    A("gradientAngle", "Gradient Angle"),
    E("outputMode", "Output", ['Mult. Alpha', 'View Matte', 'Replace Alpha',
       'Screen Alpha', 'Diff. Alpha', 'Zoom', 'Zoom Independent',
       'Borders Only', 'Borders w Source'], 0),
    B("bordersOn", "Borders On", False),
    F("masterThickness", "Master Thickness", 100, 0, 400),
    F("masterOpacity", "Master Opacity", 100),
    F("masterOffset", "Master Offset", 0, -200, 200, "px"),
  ] + border_specs(1) + border_specs(2) + border_specs(3) + [
    E("influenceMode", "Influence", ['Off', 'On', 'View'], 0),
    F("influenceIntensity", "Influence Intensity", 50, -200, 200),
    L("influenceLayer", "Inf. Layer"),
    E("influenceChannel", "Channel", ['Alpha', 'Luma', 'Red', 'Green', 'Blue',
       'Luma Inverted', 'Alpha Inverted', 'Luma Difference',
       'Luma Lightest', 'Luma Darkest'], 1),
    F("infThreshold", "Inf. Threshold", 50),
    F("infSoftness", "Inf. Softness", 20),
    F("infBlur", "Blur", 0, 0, 120, "px"),
    F("infChoke", "Choke", 0, -100, 100),
    B("bidirectionalInfluence", "Bidirectional Influences", False),
    E("textureMode", "Texture", ['Off', 'Fractal Noise', 'White Noise',
                                 'Fractal and White Noise'], 0),
    F("textureIntensity", "Texture Intensity", 50, -200, 200),
    F("fractalIntensity", "Fractal Intensity", 50, -200, 200),
    F("fractalScale", "Fractal Scale", 100, 1, 800, "px"),
    E("fractalType", "Fractal Type", ['Smooth', 'Bubbly', 'Stringy'], 0),
    F("fractalFlowRate", "Fractal Flow Rate", 0, -100, 100),
    A("fractalFlowDirection", "Fractal Flow Direction"),
    F("fractalMorphStart", "Fractal Morph Start", 0, 0, 100, "cycles"),
    F("fractalMorphRate", "Fractal Morph Rate", 0, -100, 100),
    E("downsample", "Downsample", ['1', '2'], 0),
    F("noiseIntensity", "Noise Intensity", 50, -200, 200),
    F("noiseSoftness", "Noise Softness", 20),
    I("noiseSeed", "Noise Seed", 7, 0, 999),
    F("noiseMorphRate", "Noise Morph Rate", 0, -100, 100),
    B("bidirectionalTextures", "Bidirectional Textures", False),
    F("postGamma", "Gamma", 1, 0.1, 4, "x"),
    F("alphaOffset", "Alpha Offset", 0, -255, 255, "levels"),
    F("postBlur", "Post Blur", 0, 0, 120, "px"),
    F("postChoke", "Choke", 0, -100, 100),
    E("blendMode", "Blend", BLEND12, 0),
    F("blendBrightness", "Blend Brightness", 0, -100, 100),
    F("blendContrast", "Blend Contrast", 0, -100, 100),
    F("mixOriginal", "Mix w Original", 0),
    F("easeIn", "Ease In", 50), F("easeOut", "Ease Out", 50),
    B("viewEaseCurve", "View Ease Curve", False),
  ],
  sections=["showMatte", "showGrade", "showXform", "showOutput"],
  patches=[("if (animateAuto > 0.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);",
            "if (animateAuto > 0.5 || animationMode > 0.5 && animationMode < 1.5) p = clamp(aurea.time.x / max(autoDuration, 0.05), 0.0, 1.0);"),
           ("float aspect = aurea.region.z",
            "float cx_aspect = aurea.region.z")],
  orig="""
    {   // Recompute wipe SDF (approx. core geometry) for borders/influence/
        // texture/post/composite originals.
        float v3_p = clamp(percentDone / 100.0, 0.0, 1.0);
        if (animationMode < 0.5) v3_p = clamp(wipeWidth / 200.0, 0.0, 1.0);
        float v3_ease = mix(easeIn, easeOut, v3_p) / 100.0;
        v3_p = pow(v3_p, mix(1.6, 0.6, clamp(v3_ease, 0.0, 1.0)));
        vec2 v3_px = fx_px(uv); vec2 v3_ctr = fx_px(center);
        float v3_rot = rotation + radians(rotationRate) * aurea.time.x;
        vec2 v3_local = fx_rot(v3_px - v3_ctr, -v3_rot);
        float v3_asp = scaleAspectToImage > 0.5
            ? aurea.region.z / max(aurea.region.w, 1.0) : aspect / 100.0;
        vec2 v3_half = aurea.region.zw * 0.5
            * vec2(v3_asp, 1.0) / max(v3_asp, 1.0)
            * mix(-0.25, 1.45, v3_p);
        if (distortion > 0.5)
            v3_local *= 1.0 + 0.18 * length(v3_local) / max(aurea.region.w, 1.0);
        if (gradientOn > 0.5)
            v3_half *= 1.0 + dot(uv - 0.5, fx_dir(gradientAngle))
                     * gradientAmount / 100.0;
        vec2 v3_q = abs(v3_local) - v3_half;
        float v3_sdf = length(max(v3_q, vec2(0.0)))
                     + min(max(v3_q.x, v3_q.y), 0.0);
        float v3_matte = smoothstep(feather, -feather, v3_sdf);
        if (invert > 0.5) v3_matte = 1.0 - v3_matte;
        // Influence
        if (influenceMode > 0.5) {
            vec4 v3_inf = influenceLayer_connected
                ? fx_straight(textureLod(influenceLayer, uv, 0.0)) : v3_src;
            if (infBlur > 0.5)
                v3_inf = fx_straight(fx_blur_src(uv, infBlur, 16));
            int v3_ic = int(floor(influenceChannel + 0.5));
            float v3_iv = fx_luma(v3_inf.rgb);
            if (v3_ic == 0) v3_iv = v3_inf.a;
            else if (v3_ic == 2) v3_iv = v3_inf.r;
            else if (v3_ic == 3) v3_iv = v3_inf.g;
            else if (v3_ic == 4) v3_iv = v3_inf.b;
            else if (v3_ic == 5) v3_iv = 1.0 - fx_luma(v3_inf.rgb);
            else if (v3_ic == 6) v3_iv = 1.0 - v3_inf.a;
            else if (v3_ic == 7) v3_iv = abs(fx_luma(v3_inf.rgb)
                                           - fx_luma(v3_src.rgb));
            else if (v3_ic == 8) v3_iv = max(fx_luma(v3_inf.rgb),
                                             fx_luma(v3_src.rgb));
            else if (v3_ic == 9) v3_iv = min(fx_luma(v3_inf.rgb),
                                             fx_luma(v3_src.rgb));
            float v3_k = smoothstep(infThreshold / 100.0 - infSoftness / 100.0,
                                    infThreshold / 100.0 + infSoftness / 100.0,
                                    v3_iv);
            float v3_shift = (bidirectionalInfluence > 0.5 ? v3_k - 0.5 : v3_k)
                           * influenceIntensity / 100.0;
            if (influenceMode > 1.5) v3_col = vec3(v3_k);
            else v3_col = mix(v3_col, v3_src.rgb, clamp(v3_shift, -1.0, 1.0)
                              * 0.6 + infChoke / 400.0);
        }
        // Texture
        if (textureMode > 0.5) {
            float v3_ds = downsample > 0.5 ? 2.0 : 1.0;
            vec2 v3_tp = floor(v3_px / v3_ds) * v3_ds;
            float v3_frac = fx_fbm(v3_tp / max(fractalScale, 1.0)
                + fractalMorphStart + aurea.time.x * fractalMorphRate / 100.0
                + fx_dir(fractalFlowDirection) * aurea.time.x
                  * fractalFlowRate / 100.0, 4);
            if (fractalType > 1.5) v3_frac = abs(v3_frac * 2.0 - 1.0);
            else if (fractalType > 0.5)
                v3_frac = smoothstep(0.3, 0.7, v3_frac);
            float v3_white = fx_hash(floor(v3_tp / max(noiseSoftness, 1.0))
                + float(noiseSeed)
                + floor(aurea.time.x * noiseMorphRate / 10.0) * 17.0);
            float v3_tex = textureMode < 1.5
                ? v3_frac * fractalIntensity / 100.0
                : (textureMode < 2.5 ? v3_white * noiseIntensity / 100.0
                   : (v3_frac * fractalIntensity + v3_white * noiseIntensity)
                     / 200.0);
            float v3_shift = (bidirectionalTextures > 0.5 ? v3_tex - 0.5
                              : v3_tex) * textureIntensity / 100.0;
            v3_col = mix(v3_col, v3_src.rgb, clamp(v3_shift, -1.0, 1.0) * 0.55);
            v3_alpha = clamp(v3_alpha + v3_shift * 0.3, 0.0, 1.0);
        }
        // Borders 1-3
        if (bordersOn > 0.5) {
            float v3_mt = masterThickness / 100.0;
            float v3_mo = masterOpacity / 100.0;
            // border 1
            if (border1On > 0.5) {
                float v3_d = abs(v3_sdf - masterOffset - border1Offset);
                float v3_w = max(border1Thickness * v3_mt, 0.1);
                float v3_band = smoothstep(v3_w, v3_w * (1.0 - border1Softness / 100.0),
                    v3_d + border1Balance * 0.05);
                v3_col = mix(v3_col, border1Color.rgb,
                             v3_band * border1Opacity / 100.0 * v3_mo);
            }
            if (border2On > 0.5) {
                float v3_d = abs(v3_sdf - masterOffset - border2Offset);
                float v3_w = max(border2Thickness * v3_mt, 0.1);
                float v3_band = smoothstep(v3_w, v3_w * (1.0 - border2Softness / 100.0),
                    v3_d + border2Balance * 0.05);
                v3_col = mix(v3_col, border2Color.rgb,
                             v3_band * border2Opacity / 100.0 * v3_mo);
            }
            if (border3On > 0.5) {
                float v3_d = abs(v3_sdf - masterOffset - border3Offset);
                float v3_w = max(border3Thickness * v3_mt, 0.1);
                float v3_band = smoothstep(v3_w, v3_w * (1.0 - border3Softness / 100.0),
                    v3_d + border3Balance * 0.05);
                v3_col = mix(v3_col, border3Color.rgb,
                             v3_band * border3Opacity / 100.0 * v3_mo);
            }
        }
        // Post + composite + output
        float v3_edge = smoothstep(feather + 40.0, 0.0, abs(v3_sdf));
        v3_col = (v3_col - 0.18) * (1.0 + blendContrast / 100.0 * v3_edge)
               + 0.18 + blendBrightness / 100.0 * 0.2 * v3_edge;
        v3_alpha = pow(clamp(v3_alpha, 0.0, 1.0), 1.0 / max(postGamma, 0.05));
        v3_alpha = clamp(v3_alpha + alphaOffset / 255.0
                         - postChoke / 400.0, 0.0, 1.0);
        if (postBlur > 0.5) {
            vec2 v3_o = fx_uv(vec2(postBlur));
            float v3_a = v3_alpha
                + fx_straight(v3_core_main(uv + vec2(v3_o.x, 0.0))).a
                + fx_straight(v3_core_main(uv - vec2(v3_o.x, 0.0))).a
                + fx_straight(v3_core_main(uv + vec2(0.0, v3_o.y))).a
                + fx_straight(v3_core_main(uv - vec2(0.0, v3_o.y))).a;
            v3_alpha = clamp(v3_a / 5.0, 0.0, 1.0);
        }
        int v3_om = int(floor(outputMode + 0.5));
        if (v3_om == 1) { v3_col = vec3(v3_matte); v3_alpha = 1.0; }
        else if (v3_om == 2) v3_alpha = v3_matte;
        else if (v3_om == 3) v3_alpha = 1.0 - (1.0 - v3_alpha) * (1.0 - v3_matte);
        else if (v3_om == 4) v3_alpha = clamp(v3_src.a - v3_matte, 0.0, 1.0);
        else if (v3_om == 5 || v3_om == 6) {
            vec2 v3_zuv = center + (uv - center)
                / max(mix(0.2, 1.4, v3_p), 0.05)
                * (v3_om == 6 ? vec2(1.0, aspect / 100.0) : vec2(1.0));
            v3_col = fx_straight(fx_src(v3_zuv)).rgb;
        }
        else if (v3_om == 7) {
            float v3_band = smoothstep(30.0, 0.0, abs(v3_sdf));
            v3_col *= v3_band; v3_alpha *= v3_band;
        }
        else if (v3_om == 8) {
            float v3_band = smoothstep(30.0, 0.0, abs(v3_sdf));
            v3_col = mix(v3_src.rgb, v3_col, v3_band);
        }
        if (viewEaseCurve > 0.5) {
            float v3_curve = pow(v3_p, mix(2.0, 0.5, v3_ease * 0.5));
            float v3_line = 1.0 - smoothstep(0.0, 0.012,
                abs(uv.y - (1.0 - v3_curve)) * step(abs(uv.x - v3_p), 0.004));
            v3_col = mix(v3_col, vec3(0.2, 1.0, 0.4), (1.0 - v3_line) * 0.8);
        }
    }
""")

# 9. BCC Two Strip Color ------------------------------------------------------
fx("cx_all", "two-strip-color", "BCC Two Strip Color", [
    E("compareMode", "Compare Mode", COMPARE, 0),
    F("comparePos", "Wipe/Slide", 50), F("rightOffset", "Right Offset", 0, -100, 100),
    E("method", "Method", ['Additive', 'Subtractive'], 1),
    E("viewMode", "View", ['Output', 'Red Record', 'Red Dye (Add)',
       'Red Dye (Sub)', 'Blue-Green Record', 'Blue-Green Dye (Add)',
       'Blue-Green Dye (Sub)', 'Color 3', 'Color 4'], 0),
    C("bulbColor", "Bulb Color (Sub)", "#ffffff"),
    C("redFilterColor", "Red Filter Color", "#ff3020"),
    C("redDye", "Red Dye (Add)", "#c8452a"),
    C("redDyeSub", "Red Dye (Sub)", "#a83828"),
    C("bgFilterColor", "Blue-Green Filter Color", "#20c8b0"),
    C("cyanDye", "Blue-Green Dye (Add)", "#2a7a72"),
    C("bgDyeSub", "Blue-Green Dye (Sub)", "#1f6a66"),
    B("grainOn", "Grain On", True),
    F("grainAmount", "Grain Amount", 34), F("grainSize", "Grain Size", 2, 0.5, 8, "px"),
    F("saturation", "Saturation", 30, -100, 150),
    F("brightness", "Brightness", 2, -60, 80),
    F("exposure", "Exposure", 0, -100, 100),
    F("mixOriginal", "Mix With Original", 0),
    F("redGamma", "Red Gamma", 1, 0.2, 3, "x"),
    F("redRecord", "Red Intensity", 110, 0, 200),
    F("bgGamma", "Blue-Green Gamma", 1, 0.2, 3, "x"),
    F("cyanRecord", "Blue-Green Intensity", 104, 0, 200),
    B("color34On", "Color 3 and 4 Layers On", False),
    C("color3", "Color 3", "#e8b13a"), C("color4", "Color 4", "#3a5ae8"),
  ],
  orig="""
    {   // Method/view/bulb/filter colours/exposure/strip gammas/3+4 layers.
        float v3_redRec = dot(v3_src.rgb, redFilterColor.rgb)
                        / max(dot(redFilterColor.rgb, vec3(1.0)), 0.01);
        float v3_bgRec = dot(v3_src.rgb, bgFilterColor.rgb)
                       / max(dot(bgFilterColor.rgb, vec3(1.0)), 0.01);
        v3_redRec = pow(clamp(v3_redRec, 0.0, 1.5), 1.0 / max(redGamma, 0.05));
        v3_bgRec = pow(clamp(v3_bgRec, 0.0, 1.5), 1.0 / max(bgGamma, 0.05));
        vec3 v3_redDye = method < 0.5 ? redDye.rgb : redDyeSub.rgb;
        vec3 v3_bgDye = method < 0.5 ? cyanDye.rgb : bgDyeSub.rgb;
        vec3 v3_strip = method < 0.5
            ? v3_redDye * v3_redRec + v3_bgDye * v3_bgRec
            : (vec3(1.0) - (vec3(1.0) - v3_redDye) * (1.0 - v3_redRec))
            * (vec3(1.0) - (vec3(1.0) - v3_bgDye) * (1.0 - v3_bgRec));
        if (method > 0.5) v3_strip *= bulbColor.rgb * 1.15;
        v3_col = mix(v3_col, v3_strip * 1.25, 0.38);
        if (color34On > 0.5) {
            vec3 v3_h = fx_rgb2hsv(max(v3_src.rgb, vec3(0.0)));
            float v3_w3 = v3_hue_w(v3_h.x, 0.13, 0.3) * v3_h.y;
            float v3_w4 = v3_hue_w(v3_h.x, 0.65, 0.3) * v3_h.y;
            v3_col = mix(v3_col, color3.rgb * (0.3 + fx_luma(v3_col)), v3_w3 * 0.55);
            v3_col = mix(v3_col, color4.rgb * (0.3 + fx_luma(v3_col)), v3_w4 * 0.55);
        }
        float v3_l = fx_luma(v3_col);
        float v3_cut = 0.55;
        v3_col *= 1.0 + (exposure / 100.0)
                * (1.0 - smoothstep(0.0, v3_cut, v3_l)) * 0.9;
        if (grainOn < 0.5) {
            vec3 v3_b = fx_straight(fx_blur_src(uv, 1.6, 12)).rgb;
            v3_col = mix(v3_col, v3_b, 0.25);
        }
        int v3_view = int(floor(viewMode + 0.5));
        if (v3_view == 1) v3_col = vec3(v3_redRec);
        else if (v3_view == 2) v3_col = redDye.rgb * v3_redRec;
        else if (v3_view == 3) v3_col = redDyeSub.rgb * v3_redRec;
        else if (v3_view == 4) v3_col = vec3(v3_bgRec);
        else if (v3_view == 5) v3_col = cyanDye.rgb * v3_bgRec;
        else if (v3_view == 6) v3_col = bgDyeSub.rgb * v3_bgRec;
        else if (v3_view == 7) v3_col = color3.rgb * fx_luma(v3_src.rgb);
        else if (v3_view == 8) v3_col = color4.rgb * fx_luma(v3_src.rgb);
        if (abs(rightOffset) > 0.01 && compareMode > 0.5)
            v3_col = mix(v3_col, fx_straight(fx_src(uv + fx_uv(vec2(rightOffset * 2.0, 0.0)))).rgb, 0.5);
    }
""")

# ---------- cx_missing: originals + rewritten cores ----------
# Common tail keeps every pre-existing extension param functional.
TAIL = """
    q.rgb += mix(colorB.rgb, colorA.rgb, lum) * glowAmt * softness * 0.04;
    q.rgb += (fx_noise(fx_px(uv) * 0.08 * scaleAmt + seed + t * 0.7) - 0.5)
           * noiseAmt * 0.05;
    if (invertAmt > 0.5) q.rgb = mix(q.rgb, vec3(1.0) - clamp(q.rgb, 0.0, 1.0), 0.85);
    if (modeSel > 2.5) q.rgb = mix(q.rgb, vec3(sx_lum(q.rgb)), 0.7);
    else if (modeSel > 1.5) q.rgb = mix(q.rgb, q.rgb.bgr, 0.55);
    else if (modeSel > 0.5) q.rgb = sx_hsvAdj(q.rgb, angleCtrl * 0.35,
                                               1.0 + edgeAmt * 0.25);
    float radFall = 1.0 - smoothstep(0.55, 1.15, length(pc)) * 0.25;
    q.rgb = mix(src.rgb, q.rgb * radFall, clamp(amount, 0.0, 1.0));
    q.a = clamp(mix(src.a, q.a, clamp(amount, 0.0, 1.0)) * alphaAmt, 0.0, 1.0);
    return fx_out(q);
"""

BEAUTY_CORE = """
// V3 core: skin-matte isolation + 5-level detail smoothing (own maths).
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
    // Skin isolation matte: warm-hue / moderate-saturation colour key.
    vec3 hsv = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
    float hueD = abs(fract(hsv.x - 0.065 + 0.5) - 0.5) * 2.0;
    float skin = (1.0 - smoothstep(0.05, 0.22, hueD))
               * smoothstep(0.06, 0.28, hsv.y)
               * (1.0 - smoothstep(0.55, 0.9, hsv.y))
               * smoothstep(0.05, 0.3, hsv.z);
    float e = sx_edge(uv, 2.0);
    skin *= 1.0 - smoothstep(threshold, threshold + softness, e * 3.0) * s2;
    float master = clamp(masterAmount / 100.0, 0.0, 2.0) * clamp(s3, 0.0, 1.0);
    float ds = max(detailScale / 100.0, 0.05) * s1;
    vec3 c = src.rgb;
    float levels = detailsLevel + 1.0;
    float wts[5];
    wts[0] = smoothSmallest; wts[1] = smoothSmall; wts[2] = smoothMedium;
    wts[3] = smoothLarge; wts[4] = smoothLargest;
    for (int i = 0; i < 5; ++i) {
        if (float(i) >= levels) break;
        float r = radius * 0.08 * ds * pow(2.0, float(i)) + 1.0;
        vec3 bl = fx_straight(fx_blur_src(uv, r, 24)).rgb;
        float w = clamp(wts[i] / 100.0, 0.0, 1.0) * master * skin;
        c = mix(c, bl, clamp(w, 0.0, 0.92));
    }
    // Preserve contrast: restore source local luma contrast.
    vec3 wide = fx_straight(fx_blur_src(uv, radius * 0.6 * ds + 2.0, 24)).rgb;
    float pcAmt = preserveContrast / 100.0;
    c += (src.rgb - wide) * pcAmt * skin * 0.7;
    c += (src.rgb - wide) * s4 * 0.5;
    // Colour correction group (optionally confined to skin mask).
    if (colorCorrectionOn > 0.5) {
        vec3 cc = c * (1.0 + ccBrightness / 100.0);
        cc = (cc - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
        cc = sx_hsvAdj(max(cc, vec3(0.0)), 0.0, 1.0 + ccSaturation / 100.0);
        c = mix(c, cc, useMask > 0.5 ? skin : 1.0);
    }
    c = sx_hsvAdj(max(c, vec3(0.0)), radians(s7), s8) * s5 + s6 * 0.03;
    c = mix(c, colorA.rgb * sx_lum(c), clamp(s9, 0.0, 1.0)
            * smoothstep(0.7, 1.0, lum) * 0.6);
    c += colorB.rgb * glowAmt * s10 * 0.03;
    vec4 q = vec4(max(c, vec3(0.0)), src.a);
    q.rgb = mix(q.rgb, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
""" + TAIL + "}\n"

fx("cx_missing", "beauty-studio", "BCC Beauty Studio", [
    F("masterAmount", "Master Amount", 100, 0, 200),
    F("smoothSmallest", "Smooth Smallest Details", 15),
    F("smoothSmall", "Smooth Small Details", 30),
    F("smoothMedium", "Smooth Medium Details", 50),
    F("smoothLarge", "Smooth Large Details", 65),
    F("smoothLargest", "Smooth Largest Details", 80),
    E("detailsLevel", "Details Level", ['1', '2', '3', '4', '5'], 4),
    F("preserveContrast", "Preserve Contrast", 50),
    F("detailScale", "Detail Scale", 100, 1, 400),
    F("mixOriginal", "Mix with Original", 0),
    B("colorCorrectionOn", "Color Correction On", False),
    B("useMask", "Use Mask", True),
    F("ccSaturation", "Saturation", 0, -100, 100),
    F("ccBrightness", "Brightness", 0, -100, 100),
    F("ccContrast", "Contrast", 0, -100, 100),
  ], new_core=BEAUTY_CORE)

EDGE_CORE = """
// V3 core: directional edge lighting from a chosen channel (own maths).
float v3_edge_chan(vec4 c) {
    int m = int(floor(edgesFrom + 0.5));
    if (m == 0) return c.a;
    if (m == 2) return c.r; if (m == 3) return c.g; if (m == 4) return c.b;
    if (m == 5) return fx_luma(c.rgb) * c.a;
    return fx_luma(c.rgb);
}
vec4 v3_edge_src(vec2 uv) {
    if (edgeLayer_connected)
        return fx_straight(textureLod(edgeLayer, uv, 0.0));
    return sx_srcS(uv);
}
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
    float pb = max(preBlur, 0.0);
    vec2 o = fx_uv(vec2(max(radius * 0.06, 1.0) + pb * 0.3));
    float cx1 = v3_edge_chan(v3_edge_src(uv + vec2(o.x, 0.0)));
    float cx0 = v3_edge_chan(v3_edge_src(uv - vec2(o.x, 0.0)));
    float cy1 = v3_edge_chan(v3_edge_src(uv + vec2(0.0, o.y)));
    float cy0 = v3_edge_chan(v3_edge_src(uv - vec2(0.0, o.y)));
    vec2 g = vec2(cx1 - cx0, cy1 - cy0);
    float e = length(g);
    float thr = thresholdOrig / 100.0 + (threshold - 0.35) * 0.2;
    float edge = smoothstep(thr, thr + softness * 0.5 + 0.02, e * 2.2);
    edge *= smoothstep(edgeFloor / 100.0, edgeFloor / 100.0 + 0.08, e * 2.2);
    vec3 nrm = normalize(vec3(-g.x * s1, -g.y * s1, max(s2, 0.05)));
    float elev = lightElevation / 100.0;
    vec3 ldir = normalize(vec3(fx_dir(lightDirection + angleCtrl + radians(s7) * 0.3)
                               * (1.0 - elev), 0.25 + elev * 1.6 + s3 * 0.2));
    float dif = dot(nrm, ldir);
    float hiW = clamp(dif, 0.0, 1.0) * edge;
    float shW = clamp(-dif, 0.0, 1.0) * edge;
    if (highlightPostBlur > 0.5 || shadowPostBlur > 0.5) {
        vec2 po = fx_uv(vec2(max(highlightPostBlur, shadowPostBlur) * 0.4));
        float e2 = length(vec2(
            v3_edge_chan(v3_edge_src(uv + po)) - v3_edge_chan(v3_edge_src(uv - po)),
            v3_edge_chan(v3_edge_src(uv + vec2(-po.y, po.x)))
            - v3_edge_chan(v3_edge_src(uv - vec2(-po.y, po.x)))));
        float blurK = smoothstep(thr, thr + 0.3, e2 * 1.6);
        hiW = mix(hiW, blurK * clamp(dif, 0.0, 1.0),
                  clamp(highlightPostBlur / 60.0, 0.0, 0.8));
        shW = mix(shW, blurK * clamp(-dif, 0.0, 1.0),
                  clamp(shadowPostBlur / 60.0, 0.0, 0.8));
    }
    float qual = postBlurQuality > 0.5 ? 1.0 : 0.85;
    vec3 c = src.rgb * (ambientLight / 100.0) * (0.55 + s4 * 0.5);
    vec3 hiCol = mix(src.rgb, highlightColor.rgb, clamp(s6, 0.0, 1.0));
    vec3 hiApplied = fx_blend(c, hiCol * (0.4 + dif), highlightApplyMode);
    hiApplied = mix(hiCol * (0.4 + dif), hiApplied,
                    highlightApplyMix / 100.0);
    c = mix(c, hiApplied, clamp(hiW * highlightIntensity / 100.0 * qual,
                                0.0, 1.0));
    vec3 shApplied = fx_blend(c, shadowColor.rgb * (0.6 - dif * 0.4),
                              shadowApplyMode);
    shApplied = mix(shadowColor.rgb * (0.6 - dif * 0.4), shApplied,
                    shadowApplyMix / 100.0);
    float follow = 1.0 - hiW * backgroundFollow / 100.0;
    c = mix(c, shApplied, clamp(shW * shadowIntensity / 100.0 * follow,
                                0.0, 1.0));
    float spec = pow(clamp(dif, 0.0, 1.0), max(s8, 1.0)) * edge;
    c += colorB.rgb * spec * glowAmt * s9 * 0.8;
    c = sx_hsvAdj(max(c, vec3(0.0)), radians(s10), scaleAmt);
    c *= 0.75 + s5 * 0.45;
    vec4 q = vec4(max(c, vec3(0.0)), src.a);
    q.rgb = mix(q.rgb, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
""" + TAIL + "}\n"

fx("cx_missing", "edge-lighting", "BCC Edge Lighting", [
    L("edgeLayer", "Edge Layer"),
    E("edgesFrom", "Edges From",
      ['Alpha', 'Luma', 'Red', 'Green', 'Blue', 'PixelChooser'], 1),
    A("lightDirection", "Light Direction", 45),
    F("lightElevation", "Light Elevation", 35),
    F("highlightIntensity", "Highlight Intensity", 85, 0, 300),
    C("highlightColor", "Highlight Color", "#fff2dd"),
    F("highlightPostBlur", "Highlight Post Blur", 0, 0, 120, "px"),
    E("highlightApplyMode", "Highlight Apply Mode", BLEND12, 0),
    F("highlightApplyMix", "Highlight Apply Mix", 100),
    F("backgroundFollow", "Background Follow", 0),
    F("shadowIntensity", "Shadow Intensity", 65, 0, 300),
    C("shadowColor", "Shadow Color", "#101820"),
    F("shadowPostBlur", "Shadow Post Blur", 0, 0, 120, "px"),
    E("shadowApplyMode", "Shadow Apply Mode", BLEND12, 0),
    F("shadowApplyMix", "Shadow Apply Mix", 100),
    F("preBlur", "Pre Blur", 2, 0, 60, "px"),
    F("thresholdOrig", "Threshold", 12),
    F("edgeFloor", "Edge Floor", 4),
    F("ambientLight", "Ambient Light", 100, 0, 300),
    E("postBlurQuality", "Post Blur Quality", ['Pyramid', 'Gaussian'], 0),
    F("mixOriginal", "Mix with Original", 0),
  ], new_core=EDGE_CORE)

INVERT_CORE = """
// V3 core: true per-channel inversion (Channels menu) + solarize extensions.
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
    vec4 sm = fx_straight(fx_blur_src(uv, radius * 0.12 * s9 + 0.5, 16));
    vec3 base = mix(src.rgb, sm.rgb, clamp(s4, 0.0, 1.0) * 0.8);
    float alpha = src.a;
    int ch = int(floor(channels + 0.5));
    vec3 c = base;
    if (ch == 0) c = vec3(1.0) - clamp(base, 0.0, 1.0);
    else if (ch == 1) { c = vec3(1.0) - clamp(base, 0.0, 1.0);
                        alpha = 1.0 - src.a; }
    else if (ch == 2) alpha = 1.0 - src.a;
    else if (ch == 3) c.r = 1.0 - clamp(base.r, 0.0, 1.0);
    else if (ch == 4) c.g = 1.0 - clamp(base.g, 0.0, 1.0);
    else if (ch == 5) c.b = 1.0 - clamp(base.b, 0.0, 1.0);
    else if (ch == 6) c.rg = vec2(1.0) - clamp(base.rg, 0.0, 1.0);
    else if (ch == 7) c.rb = vec2(1.0) - clamp(base.rb, 0.0, 1.0);
    else if (ch == 8) c.gb = vec2(1.0) - clamp(base.gb, 0.0, 1.0);
    else if (ch == 9) { float l = fx_luma(base);
                         c = base + (1.0 - 2.0 * l); }
    else if (ch == 10) { vec3 h = fx_rgb2hsv(max(base, vec3(0.0)));
                          h.x = fract(h.x + 0.5); c = fx_hsv2rgb(h); }
    else if (ch == 11) { vec3 h = fx_rgb2hsv(max(base, vec3(0.0)));
                          h.y = 1.0 - h.y; c = fx_hsv2rgb(h); }
    else { vec3 h = fx_rgb2hsv(max(base, vec3(0.0)));
           h.z = 1.0 - h.z; c = fx_hsv2rgb(h); }
    // Solarize-flavoured extensions (posterise / offset / tint / edges).
    float steps = max(s1, 2.0);
    vec3 post = floor(clamp(c, 0.0, 1.0) * steps + 0.5 + s2) / steps;
    c = mix(c, post, 0.35);
    c = sx_hsvAdj(max(c, vec3(0.0)), radians(s7), s8) * s3 + s5 * 0.05;
    float e = sx_edge(uv, 2.0);
    c = mix(c, colorB.rgb, clamp(e * edgeAmt * s6, 0.0, 1.0) * 0.7);
    c = mix(c, colorA.rgb * sx_lum(c), clamp(s10, 0.0, 1.0)
            * smoothstep(threshold, 1.0, lum) * 0.55);
    vec4 q = vec4(max(c, vec3(0.0)), alpha);
    q.rgb = mix(q.rgb, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    q.a = mix(q.a, src.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
""" + TAIL + "}\n"

fx("cx_missing", "invert-solarize", "BCC Invert Solarize", [
    E("channels", "Channels",
      ['RGB', 'RGBA', 'Alpha', 'Red', 'Green', 'Blue', 'Red + Green',
       'Red + Blue', 'Green + Blue', 'Luminance', 'Hue', 'Saturation',
       'Lightness'], 0),
    F("mixOriginal", "Mix with Original", 0),
    E("compareMode", "Compare Mode", COMPARE, 0),
    F("comparePos", "Wipe/Slide", 50), F("rightOffset", "Right Offset", 0, -100, 100),
  ],
  orig="""
    if (abs(rightOffset) > 0.01 && compareMode > 0.5)
        v3_col = mix(v3_col, fx_straight(fx_src(uv + fx_uv(vec2(rightOffset * 2.0, 0.0)))).rgb, 0.5);
    if (compareMode > 0.5) {
        float v3_s = step(comparePos / 100.0, uv.x);
        v3_col = mix(v3_src.rgb, v3_col, v3_s);
    }
""",
  new_core=INVERT_CORE)

NIGHT_CORE = """
// V3 core: B&W filter + tint + glow + grain + matte (own maths).
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
    vec3 c = src.rgb;
    c *= 1.0 + ccBrightness / 100.0;
    c = (c - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
    c = pow(max(c, vec3(0.0)), vec3(1.0 / max(ccGamma, 0.05)));
    int bw = int(floor(blackAndWhite + 0.5));
    vec3 w = vec3(0.2126, 0.7152, 0.0722);
    if (bw == 1) w = vec3(0.72, 0.24, 0.04);
    else if (bw == 2) w = vec3(0.18, 0.72, 0.10);
    else if (bw == 3) w = vec3(0.08, 0.32, 0.60);
    float mono = dot(max(c, vec3(0.0)), w);
    mono = pow(clamp(mono, 0.0, 2.0), 1.0 / max(s3, 0.05)) * s1;
    mono = (mono - 0.5) * s2 + 0.5 + s4 * 0.1;
    float matte = smoothstep(mattePosition / 100.0 - matteRange / 100.0,
                             mattePosition / 100.0 + matteRange / 100.0, mono);
    if (matteBlurAmt > 0.5) {
        vec3 mb = fx_straight(fx_blur_src(uv, matteBlur, 16)).rgb;
        matte = mix(matte, smoothstep(mattePosition / 100.0 - matteRange / 100.0,
                    mattePosition / 100.0 + matteRange / 100.0, fx_luma(mb)),
                    0.6);
    }
    vec3 tinted = tintColor.rgb * (0.12 + mono * s5);
    c = mix(vec3(mono), tinted, clamp(tintOpacity / 100.0 * s6, 0.0, 1.0));
    c = sx_hsvAdj(max(c, vec3(0.0)), radians(s7), s8);
    // Glow from blurred highlights, gated by matte.
    vec3 bl = fx_straight(fx_blur_src(uv, max(glowBlur + radius * 0.15, 0.5), 24)).rgb;
    float hi = smoothstep(threshold - softness, threshold + softness,
                          fx_luma(bl));
    vec3 glow = tintColor.rgb * hi * (glowBrightness / 100.0) * s10
              * (0.35 + matte * 0.65);
    if (glowBlend > 0.5) c = c + glow - c * glow;
    else c += glow;
    c += colorB.rgb * glowAmt * 0.04;
    // Animated grain.
    vec2 gp = floor(fx_px(uv) / max(grainSize, 0.5));
    float gr = fx_hash(gp + floor(t * 24.0) * 13.7 + seed) - 0.5;
    c += gr * (grainAmount / 100.0) * s9 * 0.35
       * (0.4 + 0.6 * (1.0 - clamp(mono, 0.0, 1.0)));
    if (viewMode > 0.5) c = vec3(matte);
    vec4 q = vec4(max(c, vec3(0.0)), src.a);
    q.rgb = mix(q.rgb, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
""" + TAIL + "}\n"

fx("cx_missing", "night-vision", "BCC+ Night Vision", [
    E("viewMode", "View", ['Output', 'Matte'], 0),
    E("blackAndWhite", "Black and White", ['Normal', 'Red', 'Green', 'Blue'], 0),
    C("tintColor", "Tint Color", "#2aff5e"),
    F("tintOpacity", "Tint Opacity", 92),
    E("glowBlend", "Glow Blend", ['Add', 'Screen'], 1),
    F("glowBrightness", "Glow Brightness", 55, 0, 300),
    F("glowBlur", "Glow Blur", 26, 0, 200, "px"),
    F("grainSize", "Grain Size", 1.8, 0.5, 8, "px"),
    F("grainAmount", "Grain Amount", 42),
    F("ccBrightness", "Brightness", 0, -100, 100),
    F("ccContrast", "Contrast", 0, -100, 100),
    F("ccGamma", "Gamma", 1, 0.2, 3, "x"),
    F("mattePosition", "Matte Position", 72),
    F("matteRange", "Matte Range", 38),
    F("matteBlur", "Matte Blur", 8, 0, 120, "px"),
    F("mixOriginal", "Mix with Original", 0),
  ], new_core=NIGHT_CORE)

TRITONE_CORE = """
// V3 core: black/midpoint/white toning with repeats (own maths).
vec4 sx_core(vec2 uv) {
    float t = aurea.time.x * animSpeed + timePhase;
    vec2 asp = vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
    vec2 pc = (uv - centerPt) * asp;
    vec4 src = sx_srcS(uv);
    float lum = sx_lum(src.rgb);
    vec3 sm = fx_straight(fx_blur_src(uv, radius * 0.1 + 0.5, 16)).rgb;
    vec3 pre = pow(max(mix(src.rgb, sm, 0.35), vec3(0.0)),
                   vec3(1.0 / max(s3, 0.05))) * s1;
    pre = (pre - 0.5) * s2 + 0.5 + s4 * 0.1;
    int ic = int(floor(inputChannel + 0.5));
    float v = fx_luma(pre);
    if (ic == 1) v = pre.r; else if (ic == 2) v = pre.g;
    else if (ic == 3) v = pre.b;
    else if (ic == 4) v = 1.0 - fx_luma(pre);
    else if (ic == 5) v = 1.0 - pre.r;
    else if (ic == 6) v = 1.0 - pre.g;
    else if (ic == 7) v = 1.0 - pre.b;
    float rep = max(repeats, 0.0) / 10.0;
    float tv = clamp(v, 0.0, 1.5) * rep;
    if (repeatMode < 0.5) tv = 1.0 - abs(fract(tv * 0.5) * 2.0 - 1.0);
    else tv = fract(tv);
    float mid = clamp(midpoint / 255.0, 0.02, 0.98);
    vec3 tone;
    if (useMidpoint > 0.5) {
        tone = tv < mid ? mix(blackColor.rgb, midpointColor.rgb, tv / mid)
                        : mix(midpointColor.rgb, whiteColor.rgb,
                              (tv - mid) / (1.0 - mid));
    } else {
        tone = mix(blackColor.rgb, whiteColor.rgb, tv);
    }
    tone *= 0.35 + tv * s5 * 0.85;
    vec3 c = mix(pre, tone, clamp(s6, 0.0, 1.0));
    int oc = int(floor(outputChannels + 0.5));
    if (oc == 1) c = vec3(c.r, pre.g, pre.b);
    else if (oc == 2) c = vec3(pre.r, c.g, pre.b);
    else if (oc == 3) c = vec3(pre.r, pre.g, c.b);
    else if (oc == 4) c = vec3(c.r, c.g, pre.b);
    else if (oc == 5) c = vec3(c.r, pre.g, c.b);
    else if (oc == 6) c = vec3(pre.r, c.g, c.b);
    else if (oc == 7) c = abs(pre - c);
    float alpha = oc == 8 ? clamp(tv, 0.0, 1.0) : src.a;
    c = sx_hsvAdj(max(c, vec3(0.0)), radians(s7), s8);
    c += (fx_noise(fx_px(uv) * 0.08 * scaleAmt + seed) - 0.5) * s9 * 0.08;
    c += vec3(smoothstep(threshold, 1.0, lum)) * glowAmt * s10 * 0.12;
    c = mix(c, colorA.rgb * sx_lum(c), smoothstep(0.75, 1.0, lum) * 0.18);
    c = mix(c, colorB.rgb * (1.0 - lum), (1.0 - smoothstep(0.0, 0.35, lum))
            * softness * 0.25);
    vec4 q = vec4(max(c, vec3(0.0)), alpha);
    q.rgb = mix(q.rgb, src.rgb, clamp(mixOriginal / 100.0, 0.0, 1.0));
    q.a = mix(q.a, src.a, clamp(mixOriginal / 100.0, 0.0, 1.0));
""" + TAIL + "}\n"

fx("cx_missing", "tritone", "BCC Tritone", [
    C("blackColor", "Black Color", "#05070d"),
    C("midpointColor", "Midpoint Color", "#2a4a8c"),
    B("useMidpoint", "Use Midpoint Color", True),
    C("whiteColor", "White Color", "#ffffff"),
    F("midpoint", "Midpoint", 128, 0, 255, "levels"),
    E("inputChannel", "Input Channel",
      ['Luma', 'Red', 'Green', 'Blue', 'Luma Inverse', 'Red Inverse',
       'Green Inverse', 'Blue Inverse'], 0),
    E("outputChannels", "Output Channels",
      ['RGB', 'Red', 'Green', 'Blue', 'Red + Green', 'Red + Blue',
       'Green + Blue', 'Difference', 'Alpha'], 0),
    F("repeats", "Repeats", 10, 0, 100, ""),
    E("repeatMode", "Repeat Mode", ['Back and Forth', 'Jump'], 0),
    F("mixOriginal", "Mix with Original", 0),
  ], new_core=TRITONE_CORE)

# ---------- transform ----------
def default_value(p):
    if p["type"] == "layerImage":
        return None
    return copy.deepcopy(p.get("default"))

def clamp_preset_value(p, v):
    if p["type"] in ("float", "int", "angle") and isinstance(v, (int, float)):
        return max(p["min"], min(p["max"], v))
    if p["type"] == "enum" and isinstance(v, (int, float)):
        return int(max(0, min(len(p["options"]) - 1, v)))
    return v

def ext_preset_values(idx, sections):
    """Deterministic, genuinely different extension values per preset."""
    vals = {}
    k = idx - 1  # 0..12 for non-default presets
    def on(toggle):
        if toggle in sections:
            vals[toggle] = True
            return True
        return False
    mode = k % 4
    if mode == 1 and "showHue" not in sections:
        mode = 0
    if mode == 2 and "showDetail" not in sections:
        mode = 3
    if mode == 0 and on("showGrade"):
        vals.update(liftR=[18, -12, 8][k % 3], liftG=[6, 14, -8][k % 3],
                    liftB=[-16, 10, 20][k % 3], gammaR=1.12, gammaG=0.94,
                    gammaB=1.2, gainR=108, gainG=98, gainB=112)
    elif mode == 1 and on("showHue"):
        vals.update(hueCenter=[30, 160, 280][k % 3], hueWidth=32,
                    hueShift=[24, -36, 48][k % 3], hueSat=38,
                    redSat=26, yellowSat=-18, greenSat=20, cyanSat=30,
                    blueSat=-24, magentaSat=34)
    elif mode == 2 and on("showDetail"):
        vals.update(clarityAmt=42, clarityRadius=34, sharpenAmt=55,
                    sharpenRadius=2.2, denoiseAmt=18, denoiseRadius=5,
                    detailGlowAmt=36, detailGlowRadius=44)
    elif mode == 3:
        if on("showMatte"):
            vals.update(matteMode=1, matteFrom=12, matteTo=92, matteSoft=26,
                        matteBlurAmt=10)
        if on("showOutput"):
            vals.update(outExposure=0.35, outSoftClip=32, outDither=22,
                        outDitherSize=1.6)
    if k % 3 == 2 and on("showAnim"):
        vals.update(evoPhase=2.5, evoSpeed=1.4, pulseAmt=26, pulseSpeed=1.6,
                    driftAmt=9, driftSpeed=0.7)
    if k % 5 == 4 and on("showXform"):
        vals.update(xformScale=112, xformRotate=3, xformOffsetX=2)
    return vals

def orig_preset_values(idx, new_specs):
    """Vary a few newly-added original controls in some presets."""
    vals = {}
    numeric = [s for s in new_specs
               if s["type"] in ("float", "int") and s["min"] is not None]
    if not numeric:
        return vals
    for j, s in enumerate(numeric):
        if (idx + j) % 4 == 0:
            lo, hi, d = s["min"], s["max"], s["default"]
            span = hi - lo
            v = d + span * (0.18 if (idx + j) % 8 < 4 else -0.14)
            vals[s["id"]] = round(max(lo, min(hi, v)), 3)
    bools = [s for s in new_specs if s["type"] == "bool"]
    for j, s in enumerate(bools):
        if (idx + j) % 5 == 0:
            vals[s["id"]] = not s["default"]
    enums = [s for s in new_specs if s["type"] == "enum"]
    for j, s in enumerate(enums):
        if (idx + j) % 6 == 0 and len(s["options"]) > 1:
            vals[s["id"]] = (s["default"] + 1) % len(s["options"])
    return vals

def transform(eff):
    folder = SRC / eff["bundle"] / eff["slug"]
    manifest = json.loads((folder / "plugin.json").read_text())
    existing = {p["id"]: p for p in manifest["params"]}
    orig_ids = [s["id"] for s in eff["originals"]]
    assert len(orig_ids) == len(set(orig_ids)), (eff["slug"], "dup original id")

    params = []
    new_specs = []
    # 1. originals first
    for spec in eff["originals"]:
        if spec["id"] in existing:
            p = copy.deepcopy(existing[spec["id"]])
            p["label"] = spec["label"]
            # widen ranges to the documented/original range where broader
            if spec["type"] in ("float", "int", "angle") and "min" in p:
                p["min"] = min(p["min"], spec["min"])
                p["max"] = max(p["max"], spec["max"])
            if (eff["slug"], spec["id"]) in FORCE_DEFAULTS:
                p["default"] = spec["default"]
            params.append(p)
        else:
            params.append(manifest_param(spec))
            new_specs.append(spec)
    # 2. pre-existing non-original params (extensions from earlier passes)
    ext_toggle = {}
    for toggle in eff["sections"]:
        for spec in EXT_BY_TOGGLE[toggle][1]:
            ext_toggle[spec["id"]] = toggle
    ext_existing = []
    for p in manifest["params"]:
        if p["id"] in orig_ids:
            continue
        if p["id"] in DROP_EXT_IDS:
            continue
        q = copy.deepcopy(p)
        q.pop("visible_if", None)
        if q["id"] in ext_toggle:
            q["visible_if"] = {"param": ext_toggle[q["id"]], "equals": True}
        ext_existing.append(q)
    params.extend(ext_existing)
    # 3. new extension sections behind toggles
    ext_new_ids = []
    for toggle in eff["sections"]:
        label, specs = EXT_BY_TOGGLE[toggle]
        if toggle not in existing:
            params.append({"id": toggle, "type": "bool", "label": label,
                           "default": False})
            ext_new_ids.append(toggle)
        for spec in specs:
            if spec["id"] in existing:
                continue
            params.append(manifest_param(spec, visible_if=toggle))
            ext_new_ids.append(spec["id"])

    ids = [p["id"] for p in params]
    assert len(ids) == len(set(ids)), (eff["slug"], "dup param id",
                                       [i for i in ids if ids.count(i) > 1])
    assert 80 <= len(params) <= 160, (eff["slug"], len(params))
    by_id = {p["id"]: p for p in params}

    # presets: exactly 14, Default = all defaults, others augmented
    presets = []
    for idx, preset in enumerate(manifest["presets"][:14]):
        if idx == 0:
            s = {p["id"]: default_value(p) for p in params
                 if p["type"] != "layerImage"}
            presets.append({"id": "default", "name": "Default", "set": s})
            continue
        s = {k: clamp_preset_value(by_id[k], v)
             for k, v in preset["set"].items() if k in by_id}
        for k, v in ext_preset_values(idx, eff["sections"]).items():
            if k in by_id:
                s[k] = clamp_preset_value(by_id[k], v)
        for k, v in orig_preset_values(idx, new_specs).items():
            if k in by_id:
                s[k] = clamp_preset_value(by_id[k], v)
        assert s, (eff["slug"], preset["id"])
        presets.append({"id": preset["id"], "name": preset["name"], "set": s})
    assert len(presets) == 14, (eff["slug"], len(presets))

    manifest["params"] = params
    manifest["presets"] = presets
    manifest["version"] = "3.0.0"
    if eff["rename"]:
        new_name, old_name = eff["rename"]
        manifest["name"] = {"en": new_name, "pt-BR": new_name}
        for lang in manifest["description"]:
            manifest["description"][lang] = manifest["description"][lang].replace(
                old_name, new_name)
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")

    # shaders: core patches / replacement, then wrap final pass
    passes = manifest["passes"]
    for pi, ps in enumerate(passes):
        path = folder / ps["shader"]
        text = path.read_text()
        if pi == 0:
            for old, new in eff["patches"]:
                if old in text:
                    text = text.replace(old, new)
            if eff["new_core"]:
                text, n = re.subn(r"// V3 core:.*?\n+(?=vec4 sx_detail)|"
                                  r"vec4 sx_core\(vec2 uv\) \{.*?\n\}\n+(?=vec4 sx_detail)",
                                  eff["new_core"].strip() + "\n\n",
                                  text, count=1, flags=re.S)
                assert n == 1, (eff["slug"], "core replace failed")
        if pi == len(passes) - 1:
            # strip previous v3 wrapper, restore aurea_main name
            text = re.sub(r"\n// ===== V3 BEGIN.*?// ===== V3 END =====\n",
                          "\n", text, flags=re.S)
            text = text.replace("vec4 v3_core_main(vec2 uv)",
                                "vec4 aurea_main(vec2 uv)")
            assert "vec4 aurea_main(vec2 uv)" in text, eff["slug"]
            text = text.replace("vec4 aurea_main(vec2 uv)",
                                "vec4 v3_core_main(vec2 uv)", 1)
            text = text.rstrip() + "\n" + wrapper_glsl(
                eff["sections"], eff["pre"], eff["orig"])
        path.write_text(text)

    # mapping fragment entry
    spec_by_id = {s["id"]: s for s in eff["originals"]}
    mapping_params = []
    for p in params:
        spec = spec_by_id.get(p["id"])
        if spec:
            mapping_params.append({
                "id": p["id"], "aeMatchName": spec["label"],
                "aeLabel": spec["label"], "unit": spec["unit"],
                "scale": spec["scale"]})
        else:
            mapping_params.append({
                "id": p["id"], "aeMatchName": None, "aeLabel": None,
                "unit": None, "scale": None})
    entry = {"pluginId": manifest["id"], "slug": eff["slug"],
             "aeMatchName": eff["ae"], "matchNameVerified": False,
             "params": mapping_params}
    return entry, len(params), len(new_specs), len(ext_new_ids)

def main():
    entries = []
    for eff in EFFECTS:
        entry, total, n_new_orig, n_ext = transform(eff)
        entries.append(entry)
        print(f"{eff['bundle']}/{eff['slug']}: {total} params "
              f"({len(eff['originals'])} original, {n_new_orig} newly added, "
              f"{n_ext} new extension), 14 presets")
    out = ROOT / "docs" / "aep" / "continuum_g0.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, indent=1, ensure_ascii=False) + "\n")
    print("wrote", out.relative_to(ROOT))

if __name__ == "__main__":
    main()
