#!/usr/bin/env python3
"""V3 PASS group 3: BorisFX Continuum (14 plugins).

Original BCC/BCC+ control sets first (exact AE labels/order/enum options as
documented on borisfx.com/documentation/continuum/*, researched 2026-12-19),
then functional extension sections behind visible_if toggles (neutral
defaults, gated in shader), total 80-160 params, 14 non-empty presets,
version 3.0.0. Final pass wraps every effect (finishing/glow/texture/mask/
animation/output extensions). Mapping: docs/aep/continuum_g3.json
(AE matchNames are UNVERIFIED best guesses; see notes there).

Honesty notes:
- "BCC Fisheye" and "BCC Pixel Dissolve" have no documented Continuum
  original (names appear invented in an earlier bundle). Their original
  sections use the closest documented counterparts (BCC Lens Correction /
  BCC+ Dissolve + BCC+ Mosaic Dissolve) and are flagged in the mapping.
- BCC Glow / BCC Lens Flare / BCC Three Strip Color / BCC Magic Sharp keep
  their existing searchable names; control sets follow the current
  BCC+ Glow / BCC+ Lens Flare / BCC+ Three Strip / BCC+ Magic Sharp docs.
- Defaults/ranges are documented only in a few cases (noted in mapping);
  the rest are plausible BCC-style values, unverified.
Writes claude-src/cx_all/<slug> and claude-src/cx_missing/<slug> for the
14 group-3 plugins only. Does not touch dist/, git or Drive.
"""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
EDGE = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY = ["Fast", "Medium", "High", "Ultra"]
COMPARE = ["Off", "Side By Side", "Wipe"]
GPU = ["Default", "16 Bit Float", "32 Bit Float", "Disabled"]
CC_LABELS = ["Hue", "Saturation", "Brightness", "Contrast", "Gamma",
             "Temperature", "Cyan/Magenta", "Red", "Green", "Blue"]


def _p(i, label, typ, default=None, lo=None, hi=None, options=None, vis=None,
       unit="", scale=1, ae=None):
    d = {"id": i, "type": typ, "label": label}
    if options is not None:
        d["options"] = options
    if default is not None:
        d["default"] = default
    if lo is not None:
        d["min"] = lo
    if hi is not None:
        d["max"] = hi
    if vis is not None:
        d["visible_if"] = vis
    d["_unit"] = unit
    d["_scale"] = scale
    d["_ae"] = ae  # unverified AE param matchName guess (originals only)
    return d


def F(i, label, d, lo, hi, **kw): return _p(i, label, "float", d, lo, hi, **kw)
def I(i, label, d, lo, hi, **kw): return _p(i, label, "int", d, lo, hi, **kw)
def B(i, label, d=False, **kw): return _p(i, label, "bool", d, **kw)
def E(i, label, options, d=0, **kw): return _p(i, label, "enum", d, options=options, **kw)
def C(i, label, d, **kw): return _p(i, label, "color", d, **kw)
def P(i, label, d, **kw): return _p(i, label, "point", d, **kw)
def A(i, label, d=0, **kw): return _p(i, label, "angle", d, -360, 360, unit="deg", **kw)
def L(i, label, **kw): return _p(i, label, "layerImage", **kw)


def vis(toggle, equals=True):
    return {"param": toggle, "equals": equals}


def cc_params(prefix="cc", vis_=None):
    """Documented BCC+ Color Correct group (exact labels/order)."""
    return [
        A(prefix + "Hue", "Hue", 0, vis=vis_),
        F(prefix + "Saturation", "Saturation", 0, -100, 100, vis=vis_),
        F(prefix + "Brightness", "Brightness", 0, -100, 100, vis=vis_),
        F(prefix + "Contrast", "Contrast", 0, -100, 100, vis=vis_),
        F(prefix + "Gamma", "Gamma", 0, -100, 100, vis=vis_),
        F(prefix + "Temperature", "Temperature", 0, -100, 100, vis=vis_),
        F(prefix + "CyanMagenta", "Cyan/Magenta", 0, -100, 100, vis=vis_),
        F(prefix + "Red", "Red", 0, -100, 100, vis=vis_),
        F(prefix + "Green", "Green", 0, -100, 100, vis=vis_),
        F(prefix + "Blue", "Blue", 0, -100, 100, vis=vis_),
    ]


# ---------------------------------------------------------------- extensions
# Shared extension sections (52 params). Toggles default OFF and gate the
# shader; every default is neutral so the default look is the original's.
def shared_ext():
    v = lambda t: vis(t, True)
    return [
        B("extFinishOn", "Ext: Finishing"),
        F("extBrightness", "Ext: Brightness", 0, -100, 100, vis=v("extFinishOn")),
        F("extContrast", "Ext: Contrast", 0, -100, 100, vis=v("extFinishOn")),
        F("extSaturation", "Ext: Saturation", 0, -100, 100, vis=v("extFinishOn")),
        A("extHue", "Ext: Hue Shift", 0, vis=v("extFinishOn")),
        F("extGamma", "Ext: Gamma", 1, 0.2, 3, vis=v("extFinishOn")),
        F("extTemperature", "Ext: Temperature", 0, -100, 100, vis=v("extFinishOn")),
        C("extTintColor", "Ext: Tint Color", "#ffffff", vis=v("extFinishOn")),
        F("extTintAmount", "Ext: Tint Amount", 0, 0, 100, vis=v("extFinishOn")),
        F("extLift", "Ext: Lift", 0, -100, 100, vis=v("extFinishOn")),
        F("extGain", "Ext: Gain", 100, 0, 300, vis=v("extFinishOn")),
        B("extGlowOn", "Ext: Glow"),
        F("extGlowAmount", "Ext: Glow Amount", 0, 0, 300, vis=v("extGlowOn")),
        F("extGlowRadius", "Ext: Glow Radius (px)", 24, 0, 200, vis=v("extGlowOn")),
        F("extGlowThreshold", "Ext: Glow Threshold", 60, 0, 100, vis=v("extGlowOn")),
        C("extGlowColor", "Ext: Glow Color", "#ffffff", vis=v("extGlowOn")),
        F("extGlowColorize", "Ext: Glow Colorize", 0, 0, 100, vis=v("extGlowOn")),
        F("extGlowSoftness", "Ext: Glow Softness", 50, 0, 100, vis=v("extGlowOn")),
        B("extTextureOn", "Ext: Texture"),
        F("extGrainAmount", "Ext: Grain Amount", 0, 0, 100, vis=v("extTextureOn")),
        F("extGrainSize", "Ext: Grain Size (px)", 1.5, 0.5, 8, vis=v("extTextureOn")),
        F("extGrainChroma", "Ext: Grain Chroma", 0, 0, 100, vis=v("extTextureOn")),
        F("extVignette", "Ext: Vignette", 0, -100, 100, vis=v("extTextureOn")),
        F("extVignetteSize", "Ext: Vignette Size", 60, 0, 150, vis=v("extTextureOn")),
        F("extVignetteSoftness", "Ext: Vignette Softness", 50, 0, 100, vis=v("extTextureOn")),
        F("extChromaShift", "Ext: Chromatic Shift (px)", 0, 0, 20, vis=v("extTextureOn")),
        B("extMaskOn", "Ext: Mask (Pixel Chooser)"),
        E("extMaskMode", "Ext: Mask Mode", ["Luma", "Alpha", "Color", "Radial", "Linear"], 0, vis=v("extMaskOn")),
        B("extMaskInvert", "Ext: Mask Invert", False, vis=v("extMaskOn")),
        F("extMaskPosition", "Ext: Mask Position", 50, 0, 100, vis=v("extMaskOn")),
        F("extMaskRange", "Ext: Mask Range", 50, 0, 100, vis=v("extMaskOn")),
        F("extMaskFeather", "Ext: Mask Feather", 20, 0, 100, vis=v("extMaskOn")),
        C("extMaskColor", "Ext: Mask Color", "#ffffff", vis=v("extMaskOn")),
        P("extMaskCenter", "Ext: Mask Center", [0.5, 0.5], vis=v("extMaskOn")),
        F("extMaskSize", "Ext: Mask Size", 50, 0, 150, vis=v("extMaskOn")),
        B("extAnimOn", "Ext: Animation"),
        F("extAnimSpeed", "Ext: Animation Speed", 1, 0, 4, vis=v("extAnimOn")),
        F("extAnimPhase", "Ext: Animation Phase (s)", 0, 0, 60, vis=v("extAnimOn")),
        F("extHueCycle", "Ext: Hue Cycle (deg/s)", 0, 0, 180, vis=v("extAnimOn")),
        F("extGlowPulse", "Ext: Glow Pulse", 0, 0, 100, vis=v("extAnimOn")),
        F("extFlicker", "Ext: Flicker", 0, 0, 100, vis=v("extAnimOn")),
        B("extGrainAnimate", "Ext: Animate Grain", True, vis=v("extAnimOn")),
        B("extOutputOn", "Ext: Output"),
        E("extBlendMode", "Ext: Blend Mode", BLEND, 0, vis=v("extOutputOn")),
        F("extBlendAmount", "Ext: Blend Amount", 100, 0, 100, vis=v("extOutputOn")),
        F("extMixOriginal", "Ext: Mix with Original", 0, 0, 100, vis=v("extOutputOn")),
        F("extOpacity", "Ext: Opacity", 100, 0, 100, vis=v("extOutputOn")),
        E("extCompareMode", "Ext: Compare Mode", COMPARE, 0, vis=v("extOutputOn")),
        F("extComparePos", "Ext: Compare Position", 50, 0, 100, vis=v("extOutputOn")),
        E("extEdgeMode", "Ext: Edge Mode", EDGE, 1, vis=v("extOutputOn")),
        E("extQuality", "Ext: Quality", QUALITY, 2, vis=v("extOutputOn")),
        F("extSeed", "Ext: Random Seed", 7, 0, 999, vis=v("extOutputOn")),
    ]


# GLSL helpers for core passes (ids referenced: extAnimOn/Speed/Phase,
# extOutputOn/EdgeMode/Quality/Seed -- always present via shared_ext).
CORE_COMMON = r"""
float cx_time() { return extAnimOn > 0.5 ? aurea.time.x * extAnimSpeed + extAnimPhase : aurea.time.x; }
int cx_taps() { int q = int(floor(extQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec2 cx_edge_uv(vec2 q_uv) {
    float q_mode = extOutputOn > 0.5 ? extEdgeMode : 1.0;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cx_src(vec2 q_uv) { return fx_src(cx_edge_uv(q_uv)); }
vec4 cx_straight(vec2 q_uv) { return fx_straight(cx_src(q_uv)); }
vec3 cx_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cx_hue(vec3 q_c, float q_a) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_a / 6.2831853);
    return fx_hsv2rgb(q_h);
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cx_temp(vec3 q_c, float q_t) {
    return max(q_c * vec3(1.0 + 0.35 * q_t, 1.0 + 0.08 * q_t, 1.0 - 0.35 * q_t), vec3(0.0));
}
vec4 cx_quantize(vec4 q_c, float q_gpu) {
    int q_m = int(floor(q_gpu + 0.5));
    if (q_m == 3) { vec3 q_s = fx_srgb(q_c.rgb); return vec4(fx_lin(floor(q_s * 255.0 + 0.5) / 255.0), q_c.a); }
    if (q_m == 1) return vec4(floor(q_c.rgb * 1024.0 + 0.5) / 1024.0, q_c.a);
    return q_c;
}
"""

# Color Correct group helper; only prepended when the effect has cc* params.
CC_GLSL = r"""
vec3 cx_colorcorrect(vec3 q_c) {
    vec3 q = cx_hue(q_c, ccHue);
    q = cx_sat(q, 1.0 + ccSaturation / 100.0);
    q = q * (1.0 + ccBrightness / 100.0);
    q = (q - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
    q = pow(max(q, vec3(0.0)), vec3(exp2(-ccGamma / 100.0)));
    q = cx_temp(q, ccTemperature / 100.0);
    q = max(q + vec3(-ccCyanMagenta, ccCyanMagenta, -ccCyanMagenta) * 0.002, vec3(0.0));
    q = max(q + vec3(ccRed, ccGreen, ccBlue) * 0.004, vec3(0.0));
    return q;
}
"""

# Matte (Position/Range/Blur) helper; ids mattePosition/matteRange/matteBlur.
MATTE_GLSL = r"""
float cx_matte(vec2 q_uv) {
    vec4 q_b = fx_blur_src(q_uv, matteBlur * 0.6, 20);
    float q_l = fx_luma(fx_straight(q_b).rgb);
    float q_d = abs(q_l - mattePosition / 100.0);
    return 1.0 - smoothstep(matteRange / 200.0, matteRange / 100.0 + 0.001, q_d);
}
"""

# Final wrap pass: applies every shared extension section over the core
# result (input sampler fxa) and the original source.
WRAP_GLSL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 core = textureLod(fxa, uv, 0.0);
    if (extTextureOn > 0.5 && extChromaShift > 0.01) {
        vec2 q_off = fx_uv(vec2(extChromaShift, 0.0));
        core.r = textureLod(fxa, uv + q_off, 0.0).r;
        core.b = textureLod(fxa, uv - q_off, 0.0).b;
    }
    vec4 col = fx_straight(core);
    vec4 orig = fx_straight(src);
    float t = cx_time();
    if (extMaskOn > 0.5) {
        float q_m = 1.0;
        int q_mode = int(floor(extMaskMode + 0.5));
        float q_range = max(extMaskRange, 1.0) / 100.0;
        float q_feather = max(extMaskFeather, 0.5) / 100.0;
        if (q_mode == 0) {
            float q_d = abs(fx_luma(orig.rgb) - extMaskPosition / 100.0);
            q_m = 1.0 - smoothstep(q_range * 0.5, q_range * 0.5 + q_feather, q_d);
        } else if (q_mode == 1) {
            float q_d = abs(orig.a - extMaskPosition / 100.0);
            q_m = 1.0 - smoothstep(q_range * 0.5, q_range * 0.5 + q_feather, q_d);
        } else if (q_mode == 2) {
            float q_d = length(orig.rgb - extMaskColor.rgb);
            q_m = 1.0 - smoothstep(q_range, q_range + q_feather, q_d);
        } else if (q_mode == 3) {
            vec2 q_p = (uv - extMaskCenter) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float q_d = length(q_p) * 2.0;
            q_m = 1.0 - smoothstep(extMaskSize / 100.0, extMaskSize / 100.0 + q_feather, q_d);
        } else {
            float q_d = abs(uv.x - extMaskPosition / 100.0);
            q_m = 1.0 - smoothstep(q_range * 0.5, q_range * 0.5 + q_feather, q_d);
        }
        if (extMaskInvert > 0.5) q_m = 1.0 - q_m;
        col = mix(orig, col, clamp(q_m, 0.0, 1.0));
    }
    if (extOutputOn > 0.5) {
        if (extBlendMode > 0.5) {
            vec3 q_blended = fx_blend(orig.rgb, col.rgb, extBlendMode);
            col.rgb = mix(col.rgb, q_blended, extBlendAmount / 100.0 * orig.a);
        }
        col = mix(col, orig, extMixOriginal / 100.0);
        col.a *= extOpacity / 100.0;
    }
    if (extFinishOn > 0.5) {
        float q_hue = extHue + (extAnimOn > 0.5 ? radians(extHueCycle) * t : 0.0);
        col.rgb = cx_hue(col.rgb, q_hue);
        col.rgb = cx_sat(col.rgb, 1.0 + extSaturation / 100.0);
        col.rgb = col.rgb * (1.0 + extBrightness / 100.0) * (extGain / 100.0);
        col.rgb = (col.rgb - 0.18) * (1.0 + extContrast / 100.0) + 0.18;
        col.rgb = pow(max(col.rgb, vec3(0.0)), vec3(1.0 / max(extGamma, 0.05)));
        col.rgb = cx_temp(col.rgb, extTemperature / 100.0);
        col.rgb = mix(col.rgb, col.rgb * extTintColor.rgb * 1.6, extTintAmount / 100.0);
        col.rgb = max(col.rgb + extLift / 100.0 * 0.25, vec3(0.0));
    } else if (extAnimOn > 0.5 && extHueCycle > 0.01) {
        col.rgb = cx_hue(col.rgb, radians(extHueCycle) * t);
    }
    if (extAnimOn > 0.5 && extFlicker > 0.01) {
        float q_fl = fx_hash1(floor(t * 24.0) + extSeed);
        col.rgb *= 1.0 + (q_fl - 0.5) * extFlicker / 100.0;
    }
    if (extGlowOn > 0.5 && extGlowAmount > 0.01) {
        float q_amt = extGlowAmount / 100.0;
        if (extAnimOn > 0.5) q_amt *= 1.0 + extGlowPulse / 100.0 * sin(t * 6.2831853);
        vec4 q_blur = fx_blur_tex(fxa, uv, extGlowRadius, cx_taps());
        vec4 q_bright = fx_bright(q_blur, extGlowThreshold / 100.0,
                                   mix(0.02, 0.6, extGlowSoftness / 100.0));
        vec3 q_glow = q_bright.rgb;
        q_glow = mix(q_glow, vec3(fx_luma(q_glow)) * extGlowColor.rgb * 1.6,
                     extGlowColorize / 100.0);
        col.rgb += q_glow * q_amt;
        col.a = clamp(col.a + fx_luma(q_glow) * q_amt * 0.5, 0.0, 1.0);
    }
    if (extTextureOn > 0.5) {
        if (extGrainAmount > 0.01) {
            float q_seed = extSeed + ((extAnimOn > 0.5 && extGrainAnimate > 0.5)
                                      ? floor(t * 24.0) * 13.73 : 0.0);
            vec2 q_gp = fx_px(uv) / max(extGrainSize, 0.25) + q_seed;
            float q_g = fx_hash(floor(q_gp)) - 0.5;
            vec3 q_gc = vec3(fx_hash(floor(q_gp) + 7.1), fx_hash(floor(q_gp) + 13.7),
                             fx_hash(floor(q_gp) + 29.3)) - 0.5;
            col.rgb += mix(vec3(q_g), q_gc, extGrainChroma / 100.0)
                       * extGrainAmount / 100.0 * 0.35;
        }
        if (abs(extVignette) > 0.01) {
            vec2 q_p = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
            float q_d = length(q_p) * 2.0;
            float q_v = smoothstep(extVignetteSize / 100.0,
                                   extVignetteSize / 100.0 + mix(0.05, 1.2, extVignetteSoftness / 100.0),
                                   q_d);
            col.rgb *= 1.0 - q_v * extVignette / 100.0 * 0.85;
        }
    }
    vec4 outc = fx_out(col);
    if (extOutputOn > 0.5 && extCompareMode > 0.5) {
        int q_cm = int(floor(extCompareMode + 0.5));
        float q_pos = extComparePos / 100.0;
        if (q_cm == 1) {
            vec2 q_uv2 = vec2(fract(uv.x * 2.0), uv.y);
            outc = uv.x < 0.5 ? fx_src(q_uv2) : textureLod(fxa, q_uv2, 0.0);
            if (abs(uv.x - 0.5) < 0.002) outc = vec4(vec3(1.0), 1.0);
        } else {
            outc = uv.x < q_pos ? src : outc;
            if (abs(uv.x - q_pos) < 0.002) outc = vec4(vec3(1.0), 1.0);
        }
    }
    return outc;
}
"""


EFFECTS = []


def effect(group, slug, margin, original, ext, passes, presets, ae_match,
           doc, notes="", helpers=""):
    EFFECTS.append(dict(group=group, slug=slug, margin=margin,
                        original=original, ext=ext, passes=passes,
                        presets=presets, ae_match=ae_match, doc=doc,
                        notes=notes, helpers=helpers))


# ------------------------------------------------------------- BCC Burnt Film
effect(
    "cx_all", "burnt-film", 192,
    original=[
        E("animation", "Animation", ["Manual", "Auto", "Percent Done"], 0, ae="BCC3BurntFilm-0001"),
        L("layerToReveal", "Layer to Reveal"),
        F("percentDone", "Percent Done", 40, 0, 100, vis=vis("animation", 2)),
        F("burnAmount", "Burn Amount", 0.4, 0, 1, scale=100),
        C("burnColor", "Burn Color", "#1a0d05"),
        C("flareColor", "Flare Color", "#ffb347"),
        C("charColor", "Char Color", "#2b1a3a"),
        L("burnLayer", "Burn Layer"),
        L("flareLayer", "Flare Layer"),
        L("charLayer", "Char Layer"),
        F("flareAmount", "Flare Amount", 30, 0, 100),
        F("charAmount", "Char Amount", 30, 0, 100),
        P("position", "Position", [0.5, 0.5]),
        B("lockToScaleX", "Lock to Scale X", True),
        F("scaleX", "Scale X", 100, 1, 1000),
        F("scaleY", "Scale Y", 100, 1, 1000, vis=vis("lockToScaleX", False)),
        E("layerFunction", "Layer Function", ["None", "Alpha Layer", "Luma Gradient"], 0),
        L("mapLayer", "Map Layer", vis=vis("layerFunction", [1, 2])),
        F("mapLayerLevel", "Map Layer Level", 0.8, 0, 1, vis=vis("layerFunction", [1, 2]), scale=100),
        F("blend", "Blend", 20, 0, 100, vis=vis("layerFunction", [1, 2])),
        F("choke", "Choke", 0, -100, 100, vis=vis("layerFunction", [1, 2])),
        F("randomSeed", "Random Seed", 7, 0, 999),
        E("shape", "Shape", ["Burnt Film", "Burnt Radial", "Burnt Horizontal", "Burnt Vertical"], 0),
        F("ripple", "Ripple", 0, 0, 100),
        F("easeIn", "Ease In", 0, 0, 100),
        F("easeOut", "Ease Out", 0, 0, 100),
        B("viewEaseCurve", "View Ease Curve", False),
    ],
    ext=[
        B("extBurnOn", "Ext: Burn Detail"),
        F("extBurnDetail", "Ext: Noise Detail", 50, 0, 100, vis=vis("extBurnOn")),
        F("extBurnRoughness", "Ext: Edge Roughness", 50, 0, 100, vis=vis("extBurnOn")),
        F("extFlareGlow", "Ext: Flare Glow", 40, 0, 200, vis=vis("extBurnOn")),
        F("extFlareFlicker", "Ext: Flare Flicker", 30, 0, 100, vis=vis("extBurnOn")),
        F("extCharTexture", "Ext: Char Texture", 50, 0, 100, vis=vis("extBurnOn")),
        F("extSmokeAmount", "Ext: Smoke Amount", 0, 0, 100, vis=vis("extBurnOn")),
        C("extSmokeColor", "Ext: Smoke Color", "#333333", vis=vis("extBurnOn")),
        F("extEmberAmount", "Ext: Ember Amount", 0, 0, 100, vis=vis("extBurnOn")),
        F("extEmberSize", "Ext: Ember Size (px)", 3, 0.5, 12, vis=vis("extBurnOn")),
        F("extHeatWarp", "Ext: Heat Warp (px)", 0, 0, 40, vis=vis("extBurnOn")),
        F("extBurnSpeed", "Ext: Burn Evolution Speed", 20, 0, 200, vis=vis("extBurnOn")),
        F("extEdgeDarken", "Ext: Edge Darken", 30, 0, 100, vis=vis("extBurnOn")),
        F("extRevealBrighten", "Ext: Reveal Brighten", 0, -100, 100, vis=vis("extBurnOn")),
        B("extFilmOn", "Ext: Film Damage"),
        F("extScratches", "Ext: Scratches", 0, 0, 100, vis=vis("extFilmOn")),
        F("extDust", "Ext: Dust", 0, 0, 100, vis=vis("extFilmOn")),
        F("extGateWeave", "Ext: Gate Weave (px)", 0, 0, 10, vis=vis("extFilmOn")),
        F("extSprocketDarken", "Ext: Edge Burn Darken", 0, 0, 100, vis=vis("extFilmOn")),
        F("extColorFade", "Ext: Color Fade", 0, 0, 100, vis=vis("extFilmOn")),
    ],
    passes=[(None, None, r"""
float ease_amt(float q_x) {
    float q_i = easeIn / 100.0; float q_o = easeOut / 100.0;
    float q_y = q_x;
    q_y = mix(q_y, q_y * q_y, q_i * 0.7);
    q_y = mix(q_y, 1.0 - (1.0 - q_y) * (1.0 - q_y), q_o * 0.7);
    return clamp(q_y, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec2 q_uv = uv;
    if (extFilmOn > 0.5 && extGateWeave > 0.01) {
        q_uv += fx_uv(vec2(fx_hash1(floor(t * 12.0)) - 0.5,
                           fx_hash1(floor(t * 12.0) + 31.0) - 0.5) * extGateWeave);
    }
    if (extBurnOn > 0.5 && extHeatWarp > 0.01) {
        float q_w = fx_noise(fx_px(uv) * 0.02 + vec2(0.0, -t * 2.0));
        q_uv += fx_uv(vec2(q_w - 0.5, 0.0) * extHeatWarp);
    }
    vec4 src = cx_straight(q_uv);
    float q_prog = burnAmount;
    int q_anim = int(floor(animation + 0.5));
    if (q_anim == 1) q_prog = clamp(t / 4.0, 0.0, 1.0);
    if (q_anim == 2) q_prog = percentDone / 100.0;
    q_prog = ease_amt(clamp(q_prog, 0.0, 1.0));
    float q_sy = lockToScaleX > 0.5 ? scaleX : scaleY;
    vec2 q_np = (uv - position) * vec2(600.0 / max(scaleX, 1.0), 600.0 / max(q_sy, 1.0));
    float q_detail = extBurnOn > 0.5 ? extBurnDetail / 100.0 : 0.5;
    float q_evol = extBurnOn > 0.5 ? t * extBurnSpeed / 100.0 : 0.0;
    float q_n = fx_fbm(q_np + randomSeed * 0.37 + q_evol, 5);
    q_n = mix(q_n, fx_fbm(q_np * 3.1 + randomSeed, 4), q_detail * 0.45);
    int q_shape = int(floor(shape + 0.5));
    vec2 q_c = uv - position;
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    if (q_shape == 1) q_n = mix(q_n, 1.0 - length(q_c * vec2(q_aspect, 1.0)) * 1.4, 0.65);
    if (q_shape == 2) q_n = mix(q_n, 1.0 - abs(q_c.y) * 2.0, 0.65);
    if (q_shape == 3) q_n = mix(q_n, 1.0 - uv.x, 0.65);
    if (ripple > 0.01) {
        q_n += sin(length(q_c * vec2(q_aspect, 1.0)) * 40.0 - t * 3.0) * ripple / 100.0 * 0.08;
    }
    int q_lf = int(floor(layerFunction + 0.5));
    if (q_lf > 0 && mapLayer_connected) {
        vec4 q_map = fx_straight(textureLod(mapLayer, uv, 0.0));
        float q_mv = q_lf == 1 ? q_map.a : fx_luma(q_map.rgb);
        q_mv = clamp((q_mv - 0.5) * (1.0 + choke / 50.0) + 0.5, 0.0, 1.0);
        q_n = mix(q_n, q_mv, mapLayerLevel);
        q_n += (fx_noise(fx_px(uv) * 0.05) - 0.5) * blend / 100.0 * 0.15;
    }
    float q_thresh = 1.05 - q_prog * 1.15;
    float q_rough = extBurnOn > 0.5 ? extBurnRoughness / 100.0 : 0.5;
    float q_soft = mix(0.01, 0.09, q_rough);
    float q_hole = smoothstep(q_thresh, q_thresh + q_soft, q_n);
    float q_flare_w = flareAmount / 100.0 * 0.16;
    float q_char_w = charAmount / 100.0 * 0.16;
    float q_flare = smoothstep(q_thresh - q_flare_w, q_thresh, q_n) * (1.0 - q_hole);
    float q_char = smoothstep(q_thresh - q_flare_w - q_char_w, q_thresh - q_flare_w, q_n)
                   * (1.0 - q_hole) * (1.0 - q_flare);
    vec4 reveal = vec4(0.0);
    if (layerToReveal_connected) reveal = fx_straight(textureLod(layerToReveal, uv, 0.0));
    if (extBurnOn > 0.5) reveal.rgb *= 1.0 + extRevealBrighten / 100.0;
    vec3 q_burn_rgb = burnColor.rgb;
    if (burnLayer_connected) q_burn_rgb = fx_straight(textureLod(burnLayer, uv, 0.0)).rgb;
    vec3 q_flare_rgb = flareColor.rgb;
    if (flareLayer_connected) q_flare_rgb = fx_straight(textureLod(flareLayer, uv, 0.0)).rgb;
    vec3 q_char_rgb = charColor.rgb;
    if (charLayer_connected) q_char_rgb = fx_straight(textureLod(charLayer, uv, 0.0)).rgb;
    vec4 col = src;
    float q_char_tex = extBurnOn > 0.5
        ? mix(1.0, 0.55 + 0.7 * fx_fbm(fx_px(uv) * 0.11 + randomSeed, 4), extCharTexture / 100.0)
        : 1.0;
    col.rgb = mix(col.rgb, q_char_rgb * q_char_tex, q_char * src.a);
    float q_flick = 1.0;
    if (extBurnOn > 0.5) {
        q_flick = 1.0 + (fx_noise(vec2(t * 9.0, q_n * 20.0)) - 0.5) * extFlareFlicker / 100.0;
        col.rgb += q_flare_rgb * q_flare * extFlareGlow / 100.0 * q_flick;
    }
    col.rgb = mix(col.rgb, q_flare_rgb * 1.8 * q_flick, q_flare * 0.85 * src.a);
    col.rgb = mix(col.rgb, q_burn_rgb, q_hole * 0.25);
    col = mix(col, reveal, q_hole);
    if (extBurnOn > 0.5 && extEdgeDarken > 0.01) {
        col.rgb *= 1.0 - (q_char + q_flare) * extEdgeDarken / 100.0 * 0.4;
    }
    if (extBurnOn > 0.5 && extSmokeAmount > 0.01) {
        float q_smoke = fx_fbm(fx_px(uv) * 0.008 + vec2(0.0, -t * 0.35) + randomSeed, 4);
        float q_sa = smoothstep(0.45, 0.85, q_smoke) * extSmokeAmount / 100.0
                     * (q_hole + q_flare) * 0.8;
        col.rgb = mix(col.rgb, extSmokeColor.rgb, q_sa);
        col.a = clamp(col.a + q_sa * 0.6, 0.0, 1.0);
    }
    if (extBurnOn > 0.5 && extEmberAmount > 0.01) {
        vec2 q_ep = fx_px(uv) / max(extEmberSize, 0.5) + vec2(0.0, t * 6.0);
        float q_e = step(1.0 - extEmberAmount / 100.0 * 0.08, fx_hash(floor(q_ep)));
        col.rgb += vec3(1.0, 0.45, 0.1) * q_e * (q_hole + q_flare);
        col.a = clamp(col.a + q_e * 0.5, 0.0, 1.0);
    }
    if (extFilmOn > 0.5) {
        if (extScratches > 0.01) {
            float q_sx = floor(uv.x * aurea.region.z / 3.0);
            float q_sc = step(1.0 - extScratches / 100.0 * 0.05,
                              fx_hash(vec2(q_sx, floor(t * 8.0))));
            col.rgb += vec3(q_sc * 0.25);
        }
        if (extDust > 0.01) {
            float q_du = step(1.0 - extDust / 100.0 * 0.03,
                              fx_hash(floor(fx_px(uv) / 2.0) + floor(t * 10.0)));
            col.rgb *= 1.0 - q_du * 0.6;
        }
        col.rgb = cx_sat(col.rgb, 1.0 - extColorFade / 100.0 * 0.7);
        col.rgb *= 1.0 + extColorFade / 100.0 * 0.12;
        float q_edge = smoothstep(0.32, 0.72, length((uv - 0.5) * vec2(q_aspect, 1.0)));
        col.rgb *= 1.0 - q_edge * extSprocketDarken / 100.0 * 0.8;
    }
    if (viewEaseCurve > 0.5) {
        float q_curve = ease_amt(uv.x);
        float q_line = 1.0 - smoothstep(0.0, 0.006, abs(uv.y - (1.0 - q_curve)));
        col.rgb = mix(col.rgb, vec3(0.0, 1.0, 0.3), q_line);
        col.a = max(col.a, q_line);
    }
    return fx_out(col);
}
""")],
    presets=[
        ("Default", {}),
        ("First Holes", {"burnAmount": 0.18, "flareAmount": 45, "charAmount": 20}),
        ("Half Burned", {"burnAmount": 0.55, "scaleX": 160, "flareColor": "#ffcc66"}),
        ("Almost Gone", {"burnAmount": 0.85, "charAmount": 55, "flareAmount": 15}),
        ("Radial Burn", {"shape": 1, "burnAmount": 0.45, "position": [0.5, 0.5]}),
        ("Horizontal Sweep", {"shape": 2, "burnAmount": 0.5, "ripple": 40}),
        ("Vertical Sweep", {"shape": 3, "burnAmount": 0.5, "scaleX": 60}),
        ("Fine Grain Burn", {"scaleX": 45, "burnAmount": 0.4, "flareAmount": 18, "charAmount": 45}),
        ("Big Blotches", {"scaleX": 320, "burnAmount": 0.42, "randomSeed": 42}),
        ("Purple Char", {"charColor": "#4a1060", "flareColor": "#ff8830", "burnAmount": 0.38}),
        ("White Hot", {"flareColor": "#fff2cc", "charColor": "#140a06", "flareAmount": 60, "burnAmount": 0.35}),
        ("Glowing Embers", {"extBurnOn": True, "extEmberAmount": 70, "extFlareGlow": 120, "burnAmount": 0.45}),
        ("Smoky Old Film", {"extBurnOn": True, "extSmokeAmount": 65, "extFilmOn": True,
                            "extScratches": 45, "extDust": 50, "extColorFade": 55, "burnAmount": 0.4}),
        ("Auto Transition", {"animation": 1, "easeIn": 35, "easeOut": 35, "scaleX": 130}),
    ],
    ae_match="BCC3BurntFilm",
    doc="https://ls--borisfx.netlify.app/documentation/continuum/bcc-burnt-film/",
    notes="Shape options unverified (from Title Studio wipe variants); "
          "Burn Amount 0..1 documented, default unverified.",
)

# ------------------------------------------------------- BCC Displacement Map
effect(
    "cx_all", "displacement-map", 320,
    original=[
        B("processAlphaOnly", "Process Alpha Channel Only", False),
        L("mapLayer", "Map Layer"),
        F("preBlur", "Pre Blur", 10, 0, 100),
        F("blurThreshold", "Blur Threshold", 0, 0, 100),
        F("mapBlackLevel", "Map Black Level", 0, 0, 255),
        F("mapWhiteLevel", "Map White Level", 255, 0, 255),
        F("mapGamma", "Map Gamma", 1, 0.1, 5),
        B("viewMap", "View Map", False),
        F("masterDisplacement", "Master Displacement", 100, 0, 400),
        E("horizChannel", "Horiz. Channel", ["Red", "Green", "Blue", "Luma", "White", "Gray", "Black"], 0),
        F("maxHorizDisplacement", "Max. Horiz. Displacement", 75, -500, 500),
        F("horizReferenceLevel", "Horiz. Reference Level", 128, 0, 255),
        E("vertChannel", "Vert. Channel", ["Red", "Green", "Blue", "Luma", "White", "Gray", "Black"], 1),
        F("maxVertDisplacement", "Max Vert. Displacement", 75, -500, 500),
        F("vertReferenceLevel", "Vert. Reference Level", 128, 0, 255),
        E("mapBehavior", "Map Behavior", ["Center Map", "Stretch Map to Fit", "Tile Map"], 1),
    ],
    ext=[
        B("extMapOn", "Ext: Procedural Map"),
        E("extMapType", "Ext: Map Type", ["Source", "Noise", "Gradient", "Radial", "Checker", "Waves"], 1, vis=vis("extMapOn")),
        F("extMapScale", "Ext: Map Scale", 50, 1, 400, vis=vis("extMapOn")),
        F("extMapDetail", "Ext: Map Detail", 50, 0, 100, vis=vis("extMapOn")),
        F("extMapContrast", "Ext: Map Contrast", 100, 0, 300, vis=vis("extMapOn")),
        F("extMapInvert", "Ext: Map Invert", 0, 0, 100, vis=vis("extMapOn")),
        F("extMapAnimate", "Ext: Map Animation Speed", 0, 0, 200, vis=vis("extMapOn")),
        A("extMapAngle", "Ext: Map Angle", 0, vis=vis("extMapOn")),
        P("extMapOffset", "Ext: Map Offset", [0.5, 0.5], vis=vis("extMapOn")),
        F("extMapPosterize", "Ext: Map Posterize", 0, 0, 32, vis=vis("extMapOn")),
        B("extDispOn", "Ext: Displacement Detail"),
        F("extDispSmooth", "Ext: Displacement Smoothing (px)", 0, 0, 60, vis=vis("extDispOn")),
        F("extDispCurve", "Ext: Displacement Curve", 100, 10, 400, vis=vis("extDispOn")),
        F("extDispClamp", "Ext: Displacement Clamp (px)", 500, 1, 1000, vis=vis("extDispOn")),
        F("extChromaDisp", "Ext: Chromatic Displacement (px)", 0, 0, 60, vis=vis("extDispOn")),
        F("extEdgeStretch", "Ext: Edge Stretch", 0, 0, 100, vis=vis("extDispOn")),
        F("extAlphaDisp", "Ext: Alpha Displacement", 100, 0, 200, vis=vis("extDispOn")),
        F("extDispMix", "Ext: Displacement Mix", 100, 0, 100, vis=vis("extDispOn")),
        B("extGlassOn", "Ext: Glass / Refraction"),
        F("extRefraction", "Ext: Refraction Strength", 0, 0, 200, vis=vis("extGlassOn")),
        F("extFresnel", "Ext: Fresnel Highlight", 0, 0, 100, vis=vis("extGlassOn")),
        C("extFresnelColor", "Ext: Fresnel Color", "#cfe8ff", vis=vis("extGlassOn")),
        F("extDispersion", "Ext: Dispersion (px)", 0, 0, 40, vis=vis("extGlassOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    if (mapLayer_connected) return textureLod(mapLayer, uv, 0.0);
    return fx_src(uv);
}
"""), (None, {"fxa": "fxa"}, r"""
float map_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_c.r; if (q_m == 1) return q_c.g; if (q_m == 2) return q_c.b;
    if (q_m == 3) return fx_luma(q_c.rgb);
    if (q_m == 4) return 1.0; if (q_m == 5) return 0.5;
    return 0.0;
}
vec4 proc_map(vec2 uv) {
    float t = cx_time();
    int q_type = int(floor(extMapType + 0.5));
    vec2 q_p = fx_rot(uv - extMapOffset, extMapAngle) + 0.5;
    float q_s = 400.0 / max(extMapScale, 1.0);
    float q_v = 0.5;
    if (q_type == 0) { vec4 q_s4 = cx_straight(uv); return q_s4; }
    if (q_type == 1) {
        q_v = fx_fbm(q_p * q_s + vec2(t * extMapAnimate / 100.0, 0.0), 5);
        q_v = mix(q_v, fx_fbm(q_p * q_s * 3.0, 4), extMapDetail / 100.0 * 0.5);
    } else if (q_type == 2) {
        q_v = clamp(q_p.x, 0.0, 1.0);
    } else if (q_type == 3) {
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        q_v = clamp(1.0 - length((uv - extMapOffset) * vec2(q_aspect, 1.0)) * 2.0, 0.0, 1.0);
    } else if (q_type == 4) {
        vec2 q_g = floor(q_p * q_s);
        q_v = mod(q_g.x + q_g.y, 2.0);
    } else {
        q_v = 0.5 + 0.5 * sin((q_p.x * q_s + t * extMapAnimate / 50.0) * 6.2831853);
    }
    q_v = clamp((q_v - 0.5) * extMapContrast / 100.0 + 0.5, 0.0, 1.0);
    q_v = mix(q_v, 1.0 - q_v, extMapInvert / 100.0);
    if (extMapPosterize > 0.5) {
        q_v = floor(q_v * extMapPosterize) / max(extMapPosterize - 1.0, 1.0);
    }
    vec3 q_rgb = vec3(q_v, fx_fbm(q_p * q_s + 17.3, 4), 1.0 - q_v);
    q_rgb = clamp((q_rgb - 0.5) * extMapContrast / 100.0 + 0.5, 0.0, 1.0);
    return vec4(q_rgb, 1.0);
}
vec4 sample_map(vec2 uv) {
    vec2 q_uv = uv;
    int q_b = int(floor(mapBehavior + 0.5));
    if (q_b == 0) q_uv = uv * 0.8 + 0.1;
    if (q_b == 2) q_uv = fract(uv * 2.0);
    vec4 q_raw;
    if (extMapOn > 0.5) q_raw = proc_map(q_uv);
    else if (mapLayer_connected) {
        vec4 q_blur = fx_blur_tex(fxa, q_uv, preBlur * 0.8, cx_taps());
        vec4 q_orig = textureLod(fxa, q_uv, 0.0);
        float q_bt = blurThreshold / 100.0;
        q_raw = fx_straight(mix(q_orig, q_blur, clamp(preBlur / 50.0, 0.0, 1.0)
                                * (1.0 - q_bt * 0.7)));
        if (q_bt > 0.01) {
            vec3 q_d = q_raw.rgb - fx_straight(q_orig).rgb;
            q_raw.rgb -= q_d * q_bt * smoothstep(0.0, 0.4, length(q_d));
        }
    } else {
        vec4 q_blur = fx_blur_src(q_uv, preBlur * 0.8, cx_taps());
        q_raw = fx_straight(mix(fx_src(q_uv), q_blur, clamp(preBlur / 50.0, 0.0, 1.0)));
    }
    float q_lo = mapBlackLevel / 255.0;
    float q_hi = max(mapWhiteLevel / 255.0, q_lo + 0.004);
    q_raw.rgb = clamp((q_raw.rgb - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_raw.rgb = pow(q_raw.rgb, vec3(1.0 / max(mapGamma, 0.05)));
    return q_raw;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_map = sample_map(uv);
    if (viewMap > 0.5) return fx_out(vec4(q_map.rgb, max(q_map.a, 0.001)));
    float q_h = map_chan(q_map, horizChannel);
    float q_v = map_chan(q_map, vertChannel);
    float q_href = horizReferenceLevel / 255.0;
    float q_vref = vertReferenceLevel / 255.0;
    vec2 q_disp = vec2((q_h - q_href) * 2.0 * maxHorizDisplacement,
                       -(q_v - q_vref) * 2.0 * maxVertDisplacement);
    q_disp *= masterDisplacement / 100.0 * q_map.a;
    if (extDispOn > 0.5) {
        float q_curve = extDispCurve / 100.0;
        q_disp = sign(q_disp) * pow(abs(q_disp) / 100.0, vec2(q_curve)) * 100.0;
        float q_len = length(q_disp);
        if (q_len > extDispClamp) q_disp *= extDispClamp / q_len;
    }
    if (extGlassOn > 0.5 && extRefraction > 0.01) {
        float q_e = 0.01;
        float q_gx = fx_luma(sample_map(uv + vec2(q_e, 0.0)).rgb)
                   - fx_luma(sample_map(uv - vec2(q_e, 0.0)).rgb);
        float q_gy = fx_luma(sample_map(uv + vec2(0.0, q_e)).rgb)
                   - fx_luma(sample_map(uv - vec2(0.0, q_e)).rgb);
        q_disp += vec2(q_gx, q_gy) * extRefraction * 2.0;
    }
    vec2 q_suv = uv - fx_uv(q_disp);
    vec4 col;
    float q_chroma = extDispOn > 0.5 ? extChromaDisp : 0.0;
    if (extGlassOn > 0.5) q_chroma += extDispersion;
    if (q_chroma > 0.01) {
        vec2 q_off = fx_uv(normalize(q_disp + vec2(0.001)) * q_chroma);
        col.r = cx_straight(q_suv + q_off).r;
        col.g = cx_straight(q_suv).g;
        col.b = cx_straight(q_suv - q_off).b;
        col.a = cx_straight(q_suv).a;
    } else if (extDispOn > 0.5 && extDispSmooth > 0.5) {
        col = fx_straight(fx_blur_src(q_suv, extDispSmooth * 0.4, cx_taps()));
    } else {
        col = cx_straight(q_suv);
    }
    if (processAlphaOnly > 0.5) {
        vec4 q_orig = cx_straight(uv);
        float q_a = col.a;
        if (extDispOn > 0.5) q_a = mix(q_orig.a, q_a, extAlphaDisp / 100.0);
        col = vec4(q_orig.rgb, q_a);
    }
    if (extDispOn > 0.5) {
        col = mix(cx_straight(uv), col, extDispMix / 100.0);
        if (extEdgeStretch > 0.01) {
            float q_edge = smoothstep(0.35, 0.75, length(uv - 0.5));
            col.rgb = mix(col.rgb, cx_straight(clamp(q_suv, vec2(0.001), vec2(0.999))).rgb,
                          q_edge * extEdgeStretch / 100.0);
        }
    }
    if (extGlassOn > 0.5 && extFresnel > 0.01) {
        float q_grad = length(vec2(dFdx(fx_luma(q_map.rgb)), dFdy(fx_luma(q_map.rgb))));
        col.rgb += extFresnelColor.rgb * clamp(q_grad * 8.0, 0.0, 1.0)
                   * extFresnel / 100.0;
    }
    return fx_out(col);
}
""")],
    presets=[
        ("Default", {}),
        ("Gentle Warp", {"masterDisplacement": 45, "preBlur": 35}),
        ("Extreme Melt", {"masterDisplacement": 220, "maxHorizDisplacement": 160, "maxVertDisplacement": 160}),
        ("Horizontal Only", {"vertChannel": 5, "maxHorizDisplacement": 140}),
        ("Vertical Only", {"horizChannel": 5, "maxVertDisplacement": 140}),
        ("Luma Map", {"horizChannel": 3, "vertChannel": 3, "mapGamma": 1.6}),
        ("High Contrast Map", {"mapBlackLevel": 70, "mapWhiteLevel": 185, "preBlur": 20}),
        ("Alpha Only Warp", {"processAlphaOnly": True, "masterDisplacement": 160}),
        ("Procedural Noise", {"extMapOn": True, "extMapType": 1, "extMapScale": 35, "masterDisplacement": 130}),
        ("Animated Waves", {"extMapOn": True, "extMapType": 5, "extMapAnimate": 60, "extMapScale": 25}),
        ("Checker Glitch", {"extMapOn": True, "extMapType": 4, "extMapScale": 18, "extDispOn": True, "extChromaDisp": 18}),
        ("Glass Refraction", {"extMapOn": True, "extMapType": 1, "extGlassOn": True,
                               "extRefraction": 90, "extFresnel": 55, "extDispersion": 10}),
        ("Radial Lens", {"extMapOn": True, "extMapType": 3, "masterDisplacement": 150, "preBlur": 5}),
        ("Posterized Steps", {"extMapOn": True, "extMapType": 1, "extMapPosterize": 6, "masterDisplacement": 180}),
    ],
    ae_match="BCC3DisplacementMap",
    doc="https://borisfx.com/documentation/continuum/bcc-displacement-map/",
    notes="Master Displacement default 100 and Map Black/White 0/255 documented; "
          "other defaults unverified. No map layer: source used as map.",
)

# ---------------------------------------------------------------- BCC Fisheye
# No documented Continuum "BCC Fisheye"; original section = BCC Lens
# Correction (closest documented counterpart), flagged in mapping.
effect(
    "cx_all", "fish-eye", 256,
    original=[
        F("correction", "Correction", -55, -200, 200),
        F("scaleMaster", "Scale Master", 100, 10, 400),
        F("scaleX", "Scale X", 100, 10, 400),
        F("scaleY", "Scale Y", 100, 10, 400),
        A("rotation", "Rotation", 0),
        F("verticalPerspective", "Vertical Perspective", 0, -100, 100),
        F("horizontalPerspective", "Horizontal Perspective", 0, -100, 100),
        P("pan", "Pan", [0.5, 0.5]),
        P("lensCenter", "Lens Center", [0.5, 0.5]),
    ],
    ext=[
        B("extLensOn", "Ext: Fisheye Lens"),
        E("extProjection", "Ext: Projection", ["Equidistant", "Equisolid", "Orthographic", "Stereographic", "Thoby"], 0, vis=vis("extLensOn")),
        F("extFieldOfView", "Ext: Field of View (deg)", 180, 30, 360, vis=vis("extLensOn")),
        F("extRadius", "Ext: Lens Radius", 100, 10, 200, vis=vis("extLensOn")),
        F("extAspect", "Ext: Aspect Ratio", 100, 25, 400, vis=vis("extLensOn")),
        F("extFalloff", "Ext: Edge Falloff", 30, 0, 100, vis=vis("extLensOn")),
        C("extOutsideColor", "Ext: Outside Color", "#000000", vis=vis("extLensOn")),
        F("extOutsideOpacity", "Ext: Outside Opacity", 0, 0, 100, vis=vis("extLensOn")),
        F("extEdgeSoftness", "Ext: Edge Softness", 20, 0, 100, vis=vis("extLensOn")),
        F("extChromaAberration", "Ext: Chromatic Aberration (px)", 0, 0, 30, vis=vis("extLensOn")),
        F("extVignetteAmt", "Ext: Lens Vignette", 25, 0, 100, vis=vis("extLensOn")),
        F("extGlassHighlight", "Ext: Glass Highlight", 0, 0, 100, vis=vis("extLensOn")),
        P("extLightPosition", "Ext: Light Position", [0.35, 0.3], vis=vis("extLensOn")),
        F("extHighlightSize", "Ext: Highlight Size", 30, 1, 100, vis=vis("extLensOn")),
        C("extHighlightColor", "Ext: Highlight Color", "#ffffff", vis=vis("extLensOn")),
        F("extRimReflection", "Ext: Rim Reflection", 0, 0, 100, vis=vis("extLensOn")),
        B("extOpticsOn", "Ext: Optics"),
        F("extK1", "Ext: Distortion K1", 0, -100, 100, vis=vis("extOpticsOn")),
        F("extK2", "Ext: Distortion K2", 0, -100, 100, vis=vis("extOpticsOn")),
        F("extK3", "Ext: Distortion K3", 0, -100, 100, vis=vis("extOpticsOn")),
        F("extTangentialX", "Ext: Tangential X", 0, -50, 50, vis=vis("extOpticsOn")),
        F("extTangentialY", "Ext: Tangential Y", 0, -50, 50, vis=vis("extOpticsOn")),
        F("extDefocusEdge", "Ext: Edge Defocus (px)", 0, 0, 40, vis=vis("extOpticsOn")),
        F("extAnamorphic", "Ext: Anamorphic Squeeze", 100, 50, 200, vis=vis("extOpticsOn")),
        F("extBreathing", "Ext: Focus Breathing", 0, 0, 100, vis=vis("extOpticsOn")),
        F("extZoomPulse", "Ext: Zoom Pulse", 0, 0, 100, vis=vis("extOpticsOn")),
    ],
    passes=[(None, None, r"""
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_p = uv - lensCenter;
    q_p.x *= q_aspect;
    q_p = fx_rot(q_p, rotation);
    float q_r = length(q_p) * 2.0;
    float q_k = -correction / 100.0;
    float q_fov = extLensOn > 0.5 ? extFieldOfView : 180.0;
    float q_radius = extLensOn > 0.5 ? extRadius / 100.0 : 1.0;
    float q_rn = q_r / max(q_radius, 0.05);
    float q_theta = q_rn * radians(q_fov) * 0.5;
    int q_proj = extLensOn > 0.5 ? int(floor(extProjection + 0.5)) : 0;
    float q_mapped = q_rn;
    if (q_proj == 0) q_mapped = sin(min(q_theta, 1.55));
    else if (q_proj == 1) q_mapped = 2.0 * sin(min(q_theta, 1.55) * 0.5);
    else if (q_proj == 2) q_mapped = sin(min(q_theta, 1.55));
    else if (q_proj == 3) q_mapped = 2.0 * tan(min(q_theta, 1.45) * 0.5);
    else q_mapped = pow(q_rn, 0.65);
    float q_mix_amt = clamp(abs(q_k), 0.0, 1.0);
    float q_target = q_k >= 0.0 ? q_mapped : pow(q_rn, 1.0 + abs(q_k) * 0.9);
    float q_new_r = mix(q_rn, q_target, q_mix_amt) * q_radius;
    if (extOpticsOn > 0.5) {
        float q_r2 = q_new_r * q_new_r;
        q_new_r *= 1.0 + extK1 / 100.0 * 0.3 * q_r2
                   + extK2 / 100.0 * 0.15 * q_r2 * q_r2
                   + extK3 / 100.0 * 0.08 * q_r2 * q_r2 * q_r2;
    }
    vec2 q_dir = q_r > 0.0001 ? q_p / (q_r * 0.5) : vec2(0.0);
    vec2 q_q = q_dir * q_new_r * 0.5;
    if (extLensOn > 0.5) q_q.x *= 100.0 / max(extAspect, 1.0);
    if (extOpticsOn > 0.5) {
        q_q += vec2(extTangentialX, extTangentialY) / 100.0 * 0.05 * q_r;
        q_q.x *= 100.0 / max(extAnamorphic, 1.0);
        float q_breath = 1.0 + sin(t * 1.4) * extBreathing / 100.0 * 0.03
                         + sin(t * 6.2831853) * extZoomPulse / 100.0 * 0.05;
        q_q /= q_breath;
    }
    q_q.x /= q_aspect;
    vec2 q_suv = lensCenter + q_q;
    q_suv = (q_suv - 0.5) / vec2(scaleMaster * scaleX, scaleMaster * scaleY) * 100.0 + 0.5;
    q_suv += (pan - 0.5);
    q_suv.x += verticalPerspective / 100.0 * (uv.y - 0.5) * 0.35;
    q_suv.y += horizontalPerspective / 100.0 * (uv.x - 0.5) * 0.35;
    vec4 col;
    float q_ca = extLensOn > 0.5 ? extChromaAberration : 0.0;
    if (q_ca > 0.01) {
        vec2 q_off = fx_uv(q_dir * q_ca * q_rn);
        col.r = cx_straight(q_suv + q_off).r;
        col.g = cx_straight(q_suv).g;
        col.b = cx_straight(q_suv - q_off).b;
        col.a = cx_straight(q_suv).a;
    } else if (extOpticsOn > 0.5 && extDefocusEdge > 0.5) {
        float q_blur_r = extDefocusEdge * smoothstep(0.4, 1.1, q_rn);
        col = fx_straight(fx_blur_src(q_suv, q_blur_r, cx_taps()));
    } else {
        col = cx_straight(q_suv);
    }
    if (extLensOn > 0.5) {
        float q_out = smoothstep(1.0, 1.0 + mix(0.01, 0.35, extEdgeSoftness / 100.0), q_rn);
        float q_fall = smoothstep(1.0 - extFalloff / 100.0 * 0.6, 1.05, q_rn);
        col.rgb = mix(col.rgb, extOutsideColor.rgb, q_out * extOutsideOpacity / 100.0);
        col.a = mix(col.a, extOutsideOpacity / 100.0, q_out);
        col.rgb *= 1.0 - q_fall * extVignetteAmt / 100.0 * 0.75;
        if (extGlassHighlight > 0.01) {
            float q_hd = length((uv - extLightPosition) * vec2(q_aspect, 1.0));
            float q_hl = exp(-q_hd * q_hd / max(extHighlightSize / 100.0 * 0.12, 0.001));
            col.rgb += extHighlightColor.rgb * q_hl * extGlassHighlight / 100.0
                       * (1.0 - q_out);
            col.a = clamp(col.a + q_hl * extGlassHighlight / 100.0 * 0.4, 0.0, 1.0);
        }
        if (extRimReflection > 0.01) {
            float q_rim = smoothstep(0.82, 0.99, q_rn) * (1.0 - smoothstep(0.99, 1.08, q_rn));
            col.rgb += vec3(0.7, 0.85, 1.0) * q_rim * extRimReflection / 100.0;
        }
    }
    return fx_out(col);
}
""")],
    presets=[
        ("Default", {}),
        ("Subtle Barrel", {"correction": -22, "scaleMaster": 108}),
        ("Extreme Fisheye", {"correction": -120, "scaleMaster": 88}),
        ("Defish GoPro", {"correction": 65, "scaleMaster": 125}),
        ("Pincushion", {"correction": 45, "scaleMaster": 92}),
        ("Circular Lens", {"extLensOn": True, "extRadius": 72, "extOutsideOpacity": 100,
                           "extVignetteAmt": 45, "correction": -80}),
        ("Stereographic", {"extLensOn": True, "extProjection": 3, "extFieldOfView": 220, "correction": -70}),
        ("Orthographic Ball", {"extLensOn": True, "extProjection": 2, "extFieldOfView": 200, "correction": -90}),
        ("Glass Orb", {"extLensOn": True, "extGlassHighlight": 70, "extRimReflection": 60,
                       "extRadius": 80, "extOutsideOpacity": 100, "correction": -85}),
        ("Chromatic Edge", {"extLensOn": True, "extChromaAberration": 14, "correction": -75}),
        ("Anamorphic", {"extOpticsOn": True, "extAnamorphic": 133, "correction": -40}),
        ("Perspective Fix", {"correction": 30, "verticalPerspective": 25, "horizontalPerspective": -18, "scaleMaster": 115}),
        ("Off-Center Lens", {"lensCenter": [0.35, 0.4], "correction": -70, "pan": [0.55, 0.5]}),
        ("Breathing Zoom", {"extOpticsOn": True, "extBreathing": 60, "extZoomPulse": 35, "correction": -50}),
    ],
    ae_match="BCC3LensCorrection",
    doc="https://borisfx.com/documentation/continuum/bcc-lens-correction/",
    notes="NO documented BCC Fisheye original found; original section is the "
          "BCC Lens Correction control set (Correction negative = barrel/"
          "fisheye). Default Correction -55 chosen for a fisheye look.",
)

# ------------------------------------------------------------------- BCC Glow
# Control set: BCC+ Glow (current docs); searchable name kept as BCC Glow.
effect(
    "cx_all", "glow", 384,
    original=[
        E("view", "View", ["Output", "Matte"], 0),
        E("blend", "Blend", ["Add", "Screen"], 0),
        F("glowBrightness", "Brightness", 60, 0, 300),
        F("blurX", "Blur X", 40, 0, 300),
        F("blurY", "Blur Y", 40, 0, 300, vis=vis("blurGang", False)),
        B("blurGang", "Blur Gang", True),
        C("glowColor", "Color", "#ffffff"),
    ] + cc_params() + [
        F("mattePosition", "Position", 75, 0, 100),
        F("matteRange", "Range", 45, 0, 100),
        F("matteBlur", "Blur", 20, 0, 100),
        F("glowFromAlpha", "Glow From Alpha", 0, 0, 100),
        F("glowUnderSource", "Glow Under Source", 0, 0, 100),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ],
    ext=[
        B("extGlowDetailOn", "Ext: Glow Detail"),
        F("extThresholdSoft", "Ext: Threshold Softness", 50, 0, 100, vis=vis("extGlowDetailOn")),
        F("extRadiusSpread", "Ext: Radius Spread", 55, 0, 100, vis=vis("extGlowDetailOn")),
        F("extColorizeAmt", "Ext: Colorize Amount", 15, 0, 100, vis=vis("extGlowDetailOn")),
        F("extRedAmount", "Ext: Red Amount", 100, 0, 200, vis=vis("extGlowDetailOn")),
        F("extGreenAmount", "Ext: Green Amount", 100, 0, 200, vis=vis("extGlowDetailOn")),
        F("extBlueAmount", "Ext: Blue Amount", 100, 0, 200, vis=vis("extGlowDetailOn")),
        E("extGlowShape", "Ext: Glow Shape", ["Round", "Horizontal Streak", "Vertical Streak", "Cross", "Diamond"], 0, vis=vis("extGlowDetailOn")),
        F("extStreakLength", "Ext: Streak Length (px)", 90, 0, 400, vis=vis("extGlowDetailOn")),
        F("extStreakAmount", "Ext: Streak Amount", 35, 0, 100, vis=vis("extGlowDetailOn")),
        A("extStreakAngle", "Ext: Streak Angle", 90, vis=vis("extGlowDetailOn")),
        F("extHighlightRolloff", "Ext: Highlight Rolloff", 30, 0, 100, vis=vis("extGlowDetailOn")),
        F("extGlowSaturation", "Ext: Glow Saturation", 0, -100, 100, vis=vis("extGlowDetailOn")),
        F("extSourceOpacity", "Ext: Source Opacity", 100, 0, 100, vis=vis("extGlowDetailOn")),
        F("extGlowOpacity", "Ext: Glow Opacity", 100, 0, 100, vis=vis("extGlowDetailOn")),
        B("extGlowOnly", "Ext: Glow Only View", False, vis=vis("extGlowDetailOn")),
        B("extHaloOn", "Ext: Halo / Bloom"),
        F("extHaloAmount", "Ext: Halo Amount", 0, 0, 200, vis=vis("extHaloOn")),
        F("extHaloRadius", "Ext: Halo Radius (px)", 120, 0, 500, vis=vis("extHaloOn")),
        C("extHaloColor", "Ext: Halo Color", "#ffd9a0", vis=vis("extHaloOn")),
        F("extBloomThreshold", "Ext: Bloom Threshold", 70, 0, 100, vis=vis("extHaloOn")),
        F("extDiffusion", "Ext: Diffusion", 0, 0, 100, vis=vis("extHaloOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    float q_matte = cx_matte(uv);
    vec4 q_src = cx_src(uv);
    vec4 q_straight = fx_straight(q_src);
    float q_alpha_glow = glowFromAlpha / 100.0 * q_straight.a;
    vec3 q_emit = q_straight.rgb * q_matte + vec3(q_alpha_glow);
    return vec4(q_emit * q_straight.a, q_straight.a);
}
"""), (None, {"fxa": "fxa"}, r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = cx_straight(uv);
    if (view > 0.5) {
        float q_m = cx_matte(uv);
        return fx_out(vec4(vec3(q_m), max(src.a, 0.001)));
    }
    float q_by = blurGang > 0.5 ? blurX : blurY;
    float q_radius = (blurX + q_by) * 0.5;
    vec4 q_emit = textureLod(fxa, uv, 0.0);
    vec4 q_blur = fx_blur_tex(fxa, uv, q_radius, cx_taps());
    vec3 q_glow = q_blur.rgb;
    if (extGlowDetailOn > 0.5) {
        vec4 q_wide = fx_blur_tex(fxa, uv, q_radius * (1.0 + extRadiusSpread / 50.0), cx_taps());
        q_glow = mix(q_glow, q_wide.rgb, extRadiusSpread / 100.0 * 0.6);
        float q_soft = mix(0.02, 0.7, extThresholdSoft / 100.0);
        q_glow *= smoothstep(0.0, q_soft, fx_luma(q_glow) + 0.001);
        q_glow *= vec3(extRedAmount, extGreenAmount, extBlueAmount) / 100.0;
        q_glow = cx_sat(q_glow, 1.0 + extGlowSaturation / 100.0);
        q_glow = q_glow / (1.0 + q_glow * extHighlightRolloff / 100.0);
        int q_shape = int(floor(extGlowShape + 0.5));
        if (q_shape > 0 && extStreakAmount > 0.01) {
            vec2 q_dir = fx_dir(extStreakAngle);
            if (q_shape == 2) q_dir = vec2(0.0, 1.0);
            vec3 q_streak = vec3(0.0);
            for (int q_i = 1; q_i <= 8; ++q_i) {
                float q_f = float(q_i) / 8.0;
                vec2 q_off = fx_uv(q_dir * extStreakLength * q_f);
                q_streak += textureLod(fxa, uv + q_off, 0.0).rgb * (1.0 - q_f);
                q_streak += textureLod(fxa, uv - q_off, 0.0).rgb * (1.0 - q_f);
                if (q_shape == 3 || q_shape == 4) {
                    vec2 q_off2 = fx_uv(vec2(-q_dir.y, q_dir.x) * extStreakLength * q_f * 0.6);
                    q_streak += textureLod(fxa, uv + q_off2, 0.0).rgb * (1.0 - q_f) * 0.7;
                    q_streak += textureLod(fxa, uv - q_off2, 0.0).rgb * (1.0 - q_f) * 0.7;
                }
            }
            q_glow += q_streak / 8.0 * extStreakAmount / 100.0;
        }
    }
    float q_colorize = extGlowDetailOn > 0.5 ? extColorizeAmt / 100.0 : 0.35;
    q_glow = mix(q_glow, vec3(fx_luma(q_glow)) * glowColor.rgb * 1.7, q_colorize);
    q_glow *= glowBrightness / 100.0;
    if (extGlowDetailOn > 0.5) q_glow *= extGlowOpacity / 100.0;
    if (extHaloOn > 0.5 && extHaloAmount > 0.01) {
        vec4 q_halo = fx_blur_tex(fxa, uv, extHaloRadius, cx_taps());
        vec4 q_hb = fx_bright(q_halo, extBloomThreshold / 100.0, 0.35);
        q_glow += mix(q_hb.rgb, vec3(fx_luma(q_hb.rgb)) * extHaloColor.rgb * 1.6, 0.5)
                  * extHaloAmount / 100.0;
    }
    if (extHaloOn > 0.5 && extDiffusion > 0.01) {
        vec4 q_diff = fx_blur_src(uv, 18.0, cx_taps());
        src.rgb = mix(src.rgb, fx_straight(q_diff).rgb, extDiffusion / 100.0 * 0.55);
    }
    vec3 q_base = cx_colorcorrect(src.rgb);
    float q_src_op = extGlowDetailOn > 0.5 ? extSourceOpacity / 100.0 : 1.0;
    vec3 col;
    float q_under = glowUnderSource / 100.0;
    if (blend < 0.5) col = q_base * q_src_op + q_glow * mix(1.0, 1.0 - src.a, q_under);
    else col = fx_blend(q_base * q_src_op, q_glow, 3.0);
    float q_a = clamp(src.a + fx_luma(q_glow) * (1.0 - src.a), 0.0, 1.0);
    if (extGlowDetailOn > 0.5 && extGlowOnly > 0.5) {
        col = q_glow;
        q_a = clamp(fx_luma(q_glow), 0.0, 1.0);
    }
    vec4 outc = vec4(col, q_a);
    outc = mix(outc, src, mixWithOriginal / 100.0);
    outc = cx_quantize(outc, gpuRendering);
    return fx_out(outc);
}
""")],
    presets=[
        ("Default", {}),
        ("Soft Bloom", {"glowBrightness": 45, "blurX": 90, "mattePosition": 65, "blend": 1}),
        ("Hot Highlights", {"glowBrightness": 130, "blurX": 22, "mattePosition": 85, "matteRange": 30}),
        ("Dreamy Diffusion", {"glowBrightness": 70, "blurX": 140, "mattePosition": 55, "matteRange": 70, "blend": 1}),
        ("Golden Glow", {"glowColor": "#ffbe78", "glowBrightness": 85, "blurX": 60}),
        ("Blue Neon", {"glowColor": "#4da6ff", "glowBrightness": 110, "blurX": 35, "mattePosition": 60}),
        ("Pink Romance", {"glowColor": "#ff9ecb", "glowBrightness": 65, "blurX": 80, "blend": 1}),
        ("Alpha Edge Glow", {"glowFromAlpha": 80, "mattePosition": 90, "glowBrightness": 90, "blurX": 28}),
        ("Anamorphic Streak", {"extGlowDetailOn": True, "extGlowShape": 1, "extStreakAmount": 80,
                               "extStreakLength": 260, "glowBrightness": 80}),
        ("Cross Sparkle", {"extGlowDetailOn": True, "extGlowShape": 3, "extStreakAmount": 65, "mattePosition": 82}),
        ("Halo Bloom", {"extHaloOn": True, "extHaloAmount": 90, "extHaloRadius": 220, "glowBrightness": 50}),
        ("Matte View", {"view": 1, "mattePosition": 70, "matteRange": 40}),
        ("Warm Grade Glow", {"ccTemperature": 35, "ccSaturation": 20, "glowColor": "#ffd2a0", "glowBrightness": 75}),
        ("Subtle Polish", {"glowBrightness": 28, "blurX": 55, "mattePosition": 80, "mixWithOriginal": 25}),
    ],
    ae_match="BCCPlusGlow",
    doc="https://borisfx.com/documentation/continuum/bcc-glow/",
    notes="Control set follows BCC+ Glow docs; name kept 'BCC Glow'. "
          "Matte Position/Range examples 100/25, 50/25 documented; defaults unverified.",
    helpers="cc matte",
)

# -------------------------------------------------------------- BCC Lens Flare
# Control set: BCC+ Lens Flare (Flare/Occlusion groups + documented element
# list as enable toggles); name kept as BCC Lens Flare.
_FLARE_ELEMENTS = ["Caustic", "Chroma Bands", "Chroma Ring", "Circle", "Circles",
                   "Disc", "Edge Streak", "Ellipse", "Fan Rays", "Hot Spot",
                   "Polygon", "Polygons", "Radial Streaks", "Random Spikes",
                   "Ring", "Spikes", "Spiral Rays", "Star", "Star Caustic", "Stripe"]
_FLARE_IDS = ["elCaustic", "elChromaBands", "elChromaRing", "elCircle", "elCircles",
              "elDisc", "elEdgeStreak", "elEllipse", "elFanRays", "elHotSpot",
              "elPolygon", "elPolygons", "elRadialStreaks", "elRandomSpikes",
              "elRing", "elSpikes", "elSpiralRays", "elStar", "elStarCaustic", "elStripe"]
_FLARE_ON = {"elHotSpot", "elDisc", "elRing", "elCircles", "elPolygon", "elStripe", "elSpikes"}
effect(
    "cx_all", "lens-flare", 640,
    original=[
        B("inputIsLinear", "Input is Linear", False),
        E("blend", "Blend", ["Add", "Screen"], 0),
        C("flareColor", "Color", "#ffffff"),
        F("brightness", "Brightness", 100, 0, 400),
        P("position", "Position", [0.72, 0.28]),
        P("pivot", "Pivot", [0.5, 0.5]),
        F("scale", "Scale", 100, 1, 400),
        F("aspect", "Aspect", 100, 10, 400),
        A("angle", "Angle", 0),
        F("softness", "Softness", 30, 0, 100),
        L("occlusionSource", "Occlusion Source"),
        E("occlusionChannel", "Occlusion Channel", ["Luma", "Red", "Green", "Blue", "Alpha"], 0),
        B("occlusionInvert", "Occlusion Invert", False),
        F("occlusionThreshold", "Occlusion Threshold", 50, 0, 100),
        F("occlusionSoftness", "Occlusion Softness", 30, 0, 100),
        F("flickerAmount", "Flicker Amount", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed", 50, 0, 200),
    ] + [B(i, "Element: " + n, i in _FLARE_ON) for i, n in zip(_FLARE_IDS, _FLARE_ELEMENTS)],
    ext=[
        B("extFlareOn", "Ext: Flare Detail"),
        F("extGhostCount", "Ext: Ghost Count", 6, 0, 16, vis=vis("extFlareOn")),
        F("extGhostSize", "Ext: Ghost Size", 60, 1, 300, vis=vis("extFlareOn")),
        F("extGhostSpread", "Ext: Ghost Spread", 100, 0, 300, vis=vis("extFlareOn")),
        F("extGhostSaturation", "Ext: Ghost Saturation", 60, 0, 200, vis=vis("extFlareOn")),
        F("extHaloWidth", "Ext: Halo Width", 30, 1, 100, vis=vis("extFlareOn")),
        F("extStreakLength", "Ext: Streak Length", 160, 0, 600, vis=vis("extFlareOn")),
        F("extStreakAmount", "Ext: Streak Amount", 50, 0, 200, vis=vis("extFlareOn")),
        I("extIrisBlades", "Ext: Iris Blades", 6, 3, 16, vis=vis("extFlareOn")),
        F("extIrisRotation", "Ext: Iris Rotation", 0, -180, 180, vis=vis("extFlareOn")),
        F("extChromaAmount", "Ext: Chroma Amount", 50, 0, 200, vis=vis("extFlareOn")),
        F("extDirtAmount", "Ext: Lens Dirt", 0, 0, 100, vis=vis("extFlareOn")),
        F("extDirtSize", "Ext: Dirt Size", 50, 5, 200, vis=vis("extFlareOn")),
        F("extSeedFlare", "Ext: Flare Seed", 7, 0, 999, vis=vis("extFlareOn")),
        F("extWarmth", "Ext: Flare Warmth", 0, -100, 100, vis=vis("extFlareOn")),
        F("extPreserveAlpha", "Ext: Preserve Alpha", 100, 0, 100, vis=vis("extFlareOn")),
        F("extMixOriginalFlare", "Ext: Mix with Original", 0, 0, 100, vis=vis("extFlareOn")),
    ],
    passes=[(None, None, r"""
float poly_shape(vec2 q_p, float q_sides, float q_rot) {
    float q_a = atan(q_p.y, q_p.x) + q_rot;
    float q_seg = 6.2831853 / q_sides;
    float q_d = cos(mod(q_a, q_seg) - q_seg * 0.5);
    return length(q_p) * q_d;
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    if (inputIsLinear < 0.5) src.rgb = fx_lin(fx_srgb(src.rgb));
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_p = (uv - position) * vec2(q_aspect, 1.0);
    q_p = fx_rot(q_p, angle);
    q_p.x *= 100.0 / max(aspect, 1.0);
    float q_scale = scale / 100.0;
    float q_r = length(q_p) / max(q_scale, 0.01);
    float q_ang = atan(q_p.y, q_p.x);
    float q_soft = mix(0.6, 3.0, softness / 100.0);
    vec3 q_flare = vec3(0.0);
    vec3 q_tint = flareColor.rgb;
    if (extFlareOn > 0.5) q_tint = cx_temp(q_tint, extWarmth / 100.0);
    float q_seed = extFlareOn > 0.5 ? extSeedFlare : 7.0;
    float q_blades = extFlareOn > 0.5 ? float(extIrisBlades) : 6.0;
    if (elHotSpot > 0.5) {
        q_flare += q_tint * exp(-q_r * q_r * 90.0 / q_soft) * 2.2;
        q_flare += q_tint * exp(-q_r * 7.0 / q_soft) * 0.55;
    }
    if (elDisc > 0.5) {
        float q_d = smoothstep(0.34, 0.30, q_r) * (0.35 + 0.65 * smoothstep(0.05, 0.32, q_r));
        q_flare += mix(q_tint, vec3(0.45, 0.65, 1.0), 0.45) * q_d * 0.35;
    }
    if (elRing > 0.5) {
        float q_hw = extFlareOn > 0.5 ? extHaloWidth / 30.0 : 1.0;
        float q_ring = exp(-pow((q_r - 0.42) * 14.0 / (q_soft * q_hw), 2.0));
        q_flare += mix(q_tint, vec3(1.0, 0.6, 0.35), 0.4) * q_ring * 0.5;
    }
    if (elChromaRing > 0.5) {
        float q_ca = extFlareOn > 0.5 ? extChromaAmount / 100.0 : 0.5;
        vec3 q_cr = vec3(exp(-pow((q_r - 0.50) * 16.0, 2.0)),
                         exp(-pow((q_r - 0.53) * 16.0, 2.0)),
                         exp(-pow((q_r - 0.56) * 16.0, 2.0)));
        q_flare += q_cr * q_ca * 0.6;
    }
    if (elChromaBands > 0.5) {
        float q_bands = 0.5 + 0.5 * sin(q_r * 46.0);
        q_flare += fx_hsv2rgb(vec3(fract(q_r * 1.7), 0.75, 1.0)) * q_bands
                   * exp(-q_r * 2.4) * 0.22;
    }
    if (elCircle > 0.5) {
        vec2 q_c = (uv - mix(position, pivot, 0.55)) * vec2(q_aspect, 1.0);
        float q_cr2 = length(q_c) / max(q_scale, 0.01);
        q_flare += vec3(0.5, 0.75, 1.0) * exp(-pow((q_cr2 - 0.16) * 22.0, 2.0)) * 0.4;
    }
    float q_ghosts = extFlareOn > 0.5 ? extGhostCount : 6.0;
    if (elCircles > 0.5 || elPolygons > 0.5) {
        for (int q_i = 0; q_i < 16; ++q_i) {
            if (float(q_i) >= q_ghosts) break;
            float q_f = (float(q_i) + 1.0) / (q_ghosts + 1.0);
            float q_spread = extFlareOn > 0.5 ? extGhostSpread / 100.0 : 1.0;
            vec2 q_c = (uv - mix(position, pivot * 2.0 - position, q_f * q_spread))
                       * vec2(q_aspect, 1.0);
            float q_gs = (extFlareOn > 0.5 ? extGhostSize / 100.0 : 0.6)
                         * (0.10 + 0.16 * fx_hash1(float(q_i) + q_seed));
            float q_d = elPolygons > 0.5
                ? poly_shape(q_c, q_blades, float(q_i) * 0.4)
                : length(q_c);
            float q_g = smoothstep(q_gs, q_gs * 0.72, q_d / max(q_scale, 0.01));
            vec3 q_gc = fx_hsv2rgb(vec3(fract(0.55 + float(q_i) * 0.13 + q_seed * 0.01),
                                        extFlareOn > 0.5 ? extGhostSaturation / 160.0 : 0.4, 1.0));
            q_flare += q_gc * q_g * 0.16 * (1.0 - q_f * 0.45);
        }
    }
    if (elPolygon > 0.5) {
        vec2 q_c = (uv - mix(position, pivot, 1.35)) * vec2(q_aspect, 1.0);
        float q_d = poly_shape(q_c, q_blades,
                               extFlareOn > 0.5 ? radians(extIrisRotation) : 0.0);
        q_flare += mix(q_tint, vec3(0.4, 0.9, 0.6), 0.5)
                   * smoothstep(0.20, 0.16, q_d / max(q_scale, 0.01)) * 0.28;
    }
    if (elEllipse > 0.5) {
        float q_e = length(q_p * vec2(0.55, 1.6)) / max(q_scale, 0.01);
        q_flare += q_tint * exp(-pow((q_e - 0.3) * 10.0, 2.0)) * 0.3;
    }
    if (elCaustic > 0.5) {
        float q_ca2 = pow(abs(sin(q_ang * 3.0 + q_r * 9.0)), 6.0) * exp(-q_r * 3.2);
        q_flare += q_tint * q_ca2 * 0.5;
    }
    if (elStarCaustic > 0.5) {
        float q_sc = pow(abs(cos(q_ang * q_blades * 0.5)), 24.0) * exp(-q_r * 2.2);
        q_flare += q_tint * q_sc * 0.7;
    }
    if (elStar > 0.5 || elSpikes > 0.5 || elRandomSpikes > 0.5) {
        float q_n = elStar > 0.5 ? q_blades : 4.0;
        float q_spike = pow(abs(cos(q_ang * q_n * 0.5)), 60.0);
        if (elRandomSpikes > 0.5) {
            q_spike *= 0.5 + fx_hash(vec2(floor((q_ang + 3.14159) * 4.0), q_seed));
        }
        q_flare += q_tint * q_spike * exp(-q_r * 1.7) * 0.85;
    }
    if (elFanRays > 0.5) {
        float q_fan = pow(0.5 + 0.5 * sin(q_ang * 18.0 + q_seed), 3.0);
        q_flare += q_tint * q_fan * exp(-q_r * 2.6) * 0.35;
    }
    if (elRadialStreaks > 0.5) {
        float q_rs = pow(0.5 + 0.5 * sin(q_ang * 42.0), 8.0);
        q_flare += q_tint * q_rs * exp(-q_r * 3.4) * 0.4;
    }
    if (elSpiralRays > 0.5) {
        float q_sp = pow(0.5 + 0.5 * sin(q_ang * 5.0 + q_r * 22.0), 4.0);
        q_flare += q_tint * q_sp * exp(-q_r * 2.8) * 0.35;
    }
    if (elStripe > 0.5 || elEdgeStreak > 0.5) {
        float q_len = extFlareOn > 0.5 ? extStreakLength / 100.0 : 1.6;
        float q_amt = extFlareOn > 0.5 ? extStreakAmount / 100.0 : 0.5;
        float q_streak = exp(-abs(q_p.y) * 90.0 / q_soft)
                         * exp(-abs(q_p.x) / max(q_len * q_scale, 0.01));
        q_flare += mix(q_tint, vec3(0.55, 0.75, 1.0), 0.45) * q_streak * q_amt * 1.4;
        if (elEdgeStreak > 0.5) {
            float q_edge = exp(-abs(uv.y - position.y) * 60.0)
                           * smoothstep(0.0, 0.25, abs(uv.x - position.x));
            q_flare += vec3(0.6, 0.8, 1.0) * q_edge * 0.3;
        }
    }
    if (extFlareOn > 0.5 && extDirtAmount > 0.01) {
        float q_dirt = fx_fbm(fx_px(uv) / max(extDirtSize, 1.0) + q_seed, 4);
        q_flare *= 1.0 + smoothstep(0.55, 0.9, q_dirt) * extDirtAmount / 100.0 * 1.6
                   * exp(-q_r * 1.5);
    }
    float q_occ = 1.0;
    vec4 q_occ_src = occlusionSource_connected
        ? fx_straight(textureLod(occlusionSource, position, 0.0)) : cx_straight(position);
    float q_occ_v = cx_chan(q_occ_src, occlusionChannel == 4.0 ? 4.0 : occlusionChannel + 0.0);
    if (occlusionChannel < 0.5) q_occ_v = fx_luma(q_occ_src.rgb);
    if (occlusionInvert > 0.5) q_occ_v = 1.0 - q_occ_v;
    q_occ = smoothstep(occlusionThreshold / 100.0 - occlusionSoftness / 200.0,
                       occlusionThreshold / 100.0 + occlusionSoftness / 200.0 + 0.001,
                       q_occ_v);
    q_occ = mix(0.25, 1.0, q_occ);
    float q_flick = 1.0 + (fx_noise(vec2(t * flickerSpeed / 10.0, q_seed)) - 0.5)
                    * flickerAmount / 100.0;
    q_flare *= brightness / 100.0 * q_occ * q_flick;
    vec3 col = blend < 0.5 ? src.rgb + q_flare : fx_blend(src.rgb, q_flare, 3.0);
    float q_a = src.a;
    if (extFlareOn > 0.5) {
        q_a = clamp(src.a + fx_luma(q_flare) * extPreserveAlpha / 100.0 * (1.0 - src.a), 0.0, 1.0);
        col = mix(col, src.rgb, extMixOriginalFlare / 100.0);
    } else {
        q_a = clamp(src.a + fx_luma(q_flare) * (1.0 - src.a), 0.0, 1.0);
    }
    return fx_out(vec4(col, q_a));
}
""")],
    presets=[
        ("Default", {}),
        ("Sun Burst", {"position": [0.5, 0.42], "brightness": 150, "flareColor": "#ffe6b8", "elStar": True}),
        ("Anamorphic Blue", {"flareColor": "#7db8ff", "brightness": 120, "extFlareOn": True,
                             "extStreakLength": 340, "extStreakAmount": 110, "elDisc": False}),
        ("Warm Vintage", {"flareColor": "#ffb37a", "brightness": 85, "softness": 65, "elChromaRing": True}),
        ("Sci-Fi Spikes", {"elSpikes": True, "elStarCaustic": True, "elRadialStreaks": True,
                           "flareColor": "#bfe2ff", "brightness": 130}),
        ("Ghost Trail", {"extFlareOn": True, "extGhostCount": 12, "extGhostSpread": 170,
                         "elPolygons": True, "brightness": 90}),
        ("Rainbow Rings", {"elChromaRing": True, "elChromaBands": True, "extFlareOn": True,
                           "extChromaAmount": 130, "brightness": 95}),
        ("Subtle Glint", {"brightness": 45, "scale": 60, "elCircles": False, "elPolygon": False}),
        ("Huge Halo", {"scale": 220, "brightness": 110, "elEllipse": True, "softness": 55}),
        ("Fan Rays", {"elFanRays": True, "elSpiralRays": True, "brightness": 115, "flareColor": "#fff0d0"}),
        ("Dirty Lens", {"extFlareOn": True, "extDirtAmount": 75, "extDirtSize": 34, "brightness": 125}),
        ("Flickering Source", {"flickerAmount": 55, "flickerSpeed": 90, "brightness": 120}),
        ("Corner Flare", {"position": [0.08, 0.1], "pivot": [0.6, 0.6], "brightness": 135, "elEdgeStreak": True}),
        ("Screen Blend Soft", {"blend": 1, "brightness": 80, "softness": 80, "scale": 140}),
    ],
    ae_match="BCCPlusLensFlare",
    doc="https://borisfx.com/documentation/continuum/bcc-lens-flare/",
    notes="Flare/Occlusion groups + 20 documented element names; per-element "
          "editor params approximated by toggles + Ext detail. Flicker group "
          "param names unverified.",
)

# ----------------------------------------------------------- BCC Pixel Dissolve
# No documented Continuum original found; original section = BCC+ Dissolve +
# BCC+ Mosaic Dissolve documented controls, flagged in mapping.
effect(
    "cx_all", "pixel-dissolve", 192,
    original=[
        E("animation", "Animation", ["Auto", "Manual"], 1),
        L("layerToReveal", "Layer to Reveal"),
        F("percentDone", "Percent Done", 45, 0, 100, vis=vis("animation", 1)),
        E("style", "Style", ["Mosaic", "Blocks", "Pixels", "Scramble"], 0),
        F("colorSmoothness", "Color Smoothness", 20, 0, 100),
        F("size", "Size", 24, 1, 200),
        F("sizeX", "Size X", 100, 10, 400),
        F("sizeY", "Size Y", 100, 10, 400),
        F("shiftX", "Shift X", 0, -100, 100),
        F("shiftY", "Shift Y", 0, -100, 100),
        F("scramble", "Scramble", 30, 0, 100),
        B("prismEnable", "Prism Enable", False),
        F("prismDepthDelta", "Depth Delta", 50, 0, 200, vis=vis("prismEnable", True)),
        E("prismSmoothMode", "Smooth Mode", ["Linear", "Smooth", "Sharp"], 1, vis=vis("prismEnable", True)),
    ] + cc_params() + [
        F("easeIn", "Ease In", 0, 0, 100),
        F("easeMid", "Ease Mid", 0, 0, 100),
        F("easeOut", "Ease Out", 0, 0, 100),
        F("dissolveDuration", "Dissolve Duration", 100, 1, 200),
    ],
    ext=[
        B("extDissolveOn", "Ext: Dissolve Detail"),
        E("extOrder", "Ext: Dissolve Order", ["Random", "Left to Right", "Right to Left",
           "Top to Bottom", "Bottom to Top", "Radial Out", "Radial In", "Luma"], 0, vis=vis("extDissolveOn")),
        A("extOrderAngle", "Ext: Order Angle", 0, vis=vis("extDissolveOn")),
        P("extCenter", "Ext: Center", [0.5, 0.5], vis=vis("extDissolveOn")),
        F("extCellSoftness", "Ext: Cell Softness", 20, 0, 100, vis=vis("extDissolveOn")),
        F("extEdgeGlow", "Ext: Edge Glow Amount", 0, 0, 200, vis=vis("extDissolveOn")),
        C("extEdgeColor", "Ext: Edge Color", "#66ccff", vis=vis("extDissolveOn")),
        F("extChromaSplit", "Ext: Chromatic Split (px)", 0, 0, 40, vis=vis("extDissolveOn")),
        F("extBlockScaleAnim", "Ext: Block Scale Animation", 0, 0, 100, vis=vis("extDissolveOn")),
        F("extBlockRotation", "Ext: Block Rotation (deg)", 0, -180, 180, vis=vis("extDissolveOn")),
        F("extBrightnessPeak", "Ext: Brightness Peak", 0, 0, 200, vis=vis("extDissolveOn")),
        F("extSaturationPeak", "Ext: Saturation Peak", 0, 0, 200, vis=vis("extDissolveOn")),
        F("extDigitalNoise", "Ext: Digital Noise", 0, 0, 100, vis=vis("extDissolveOn")),
        F("extScanlines", "Ext: Scanline Amount", 0, 0, 100, vis=vis("extDissolveOn")),
        F("extRandomSeed", "Ext: Random Seed", 7, 0, 999, vis=vis("extDissolveOn")),
        F("extMidpoint", "Ext: Midpoint", 50, 0, 100, vis=vis("extDissolveOn")),
        B("extMosaicOn", "Ext: Mosaic Look"),
        F("extPixelAspect", "Ext: Pixel Aspect", 100, 25, 400, vis=vis("extMosaicOn")),
        F("extGridLines", "Ext: Grid Lines", 0, 0, 100, vis=vis("extMosaicOn")),
        C("extGridColor", "Ext: Grid Color", "#000000", vis=vis("extMosaicOn")),
        F("extColorQuantize", "Ext: Color Quantize", 0, 0, 32, vis=vis("extMosaicOn")),
        F("extDither", "Ext: Dither", 0, 0, 100, vis=vis("extMosaicOn")),
    ],
    passes=[(None, None, r"""
float ease_prog(float q_x) {
    float q_y = q_x;
    q_y = mix(q_y, q_y * q_y, easeIn / 100.0 * 0.6);
    q_y = mix(q_y, q_y * q_y * (3.0 - 2.0 * q_y), easeMid / 100.0 * 0.6);
    q_y = mix(q_y, 1.0 - (1.0 - q_y) * (1.0 - q_y), easeOut / 100.0 * 0.6);
    return clamp(q_y, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    float q_prog = animation < 0.5 ? clamp(t / 4.0, 0.0, 1.0) : percentDone / 100.0;
    q_prog = ease_prog(clamp(q_prog * 100.0 / max(dissolveDuration, 1.0), 0.0, 1.0));
    vec2 q_cell = vec2(size * sizeX / 100.0, size * sizeY / 100.0);
    if (extMosaicOn > 0.5) q_cell.x *= extPixelAspect / 100.0;
    q_cell = max(q_cell, vec2(1.0));
    vec2 q_px = fx_px(uv) + vec2(shiftX, shiftY);
    vec2 q_id = floor(q_px / q_cell);
    vec2 q_cell_uv = fx_uv((q_id + 0.5) * q_cell - vec2(shiftX, shiftY));
    float q_seed = extDissolveOn > 0.5 ? extRandomSeed : 7.0;
    float q_rand = fx_hash(q_id + q_seed);
    float q_order = q_rand;
    if (extDissolveOn > 0.5) {
        int q_om = int(floor(extOrder + 0.5));
        vec2 q_dir = fx_dir(extOrderAngle);
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        if (q_om == 1) q_order = q_cell_uv.x;
        else if (q_om == 2) q_order = 1.0 - q_cell_uv.x;
        else if (q_om == 3) q_order = q_cell_uv.y;
        else if (q_om == 4) q_order = 1.0 - q_cell_uv.y;
        else if (q_om == 5) q_order = clamp(length((q_cell_uv - extCenter) * vec2(q_aspect, 1.0)) * 1.6, 0.0, 1.0);
        else if (q_om == 6) q_order = 1.0 - clamp(length((q_cell_uv - extCenter) * vec2(q_aspect, 1.0)) * 1.6, 0.0, 1.0);
        else if (q_om == 7) q_order = fx_luma(cx_straight(q_cell_uv).rgb);
        q_order = clamp(q_order + dot(q_cell_uv - 0.5, q_dir) * 0.15
                        + (q_rand - 0.5) * 0.25, 0.0, 1.0);
        float q_mid = extMidpoint / 100.0;
        q_order = q_order < q_mid ? q_order / max(q_mid, 0.01) * 0.5
                                  : 0.5 + (q_order - q_mid) / max(1.0 - q_mid, 0.01) * 0.5;
    }
    float q_soft = extDissolveOn > 0.5 ? mix(0.005, 0.22, extCellSoftness / 100.0) : 0.04;
    float q_reveal = smoothstep(q_order - q_soft, q_order + q_soft, q_prog);
    int q_style = int(floor(style + 0.5));
    vec2 q_sample_uv = uv;
    float q_scramble_amt = scramble / 100.0 * sin(q_prog * 3.14159);
    if (q_style == 0 || q_style == 1) {
        q_sample_uv = mix(uv, q_cell_uv, clamp(sin(q_prog * 3.14159) * 1.4, 0.0, 1.0));
    }
    if (q_style == 3 || q_scramble_amt > 0.01) {
        vec2 q_off = (fx_hash2(q_id + q_seed + 3.0) - 0.5) * q_scramble_amt * 0.24;
        q_sample_uv += q_off;
    }
    if (extDissolveOn > 0.5) {
        float q_peak = sin(q_prog * 3.14159);
        if (extBlockScaleAnim > 0.01) {
            q_sample_uv = mix(q_sample_uv, q_cell_uv, q_peak * extBlockScaleAnim / 100.0);
        }
        if (abs(extBlockRotation) > 0.01) {
            vec2 q_local = fx_rot(uv - q_cell_uv, radians(extBlockRotation) * q_peak
                                  * (q_rand - 0.5) * 2.0);
            q_sample_uv = q_cell_uv + q_local;
        }
    }
    vec4 q_src;
    if (colorSmoothness > 0.5) {
        q_src = fx_straight(fx_blur_src(q_sample_uv, colorSmoothness * 0.25, cx_taps()));
        q_src = mix(cx_straight(q_sample_uv), q_src, clamp(sin(q_prog * 3.14159) * 1.3, 0.0, 1.0));
    } else {
        q_src = cx_straight(q_sample_uv);
    }
    vec4 q_reveal_img = vec4(0.0);
    if (layerToReveal_connected) {
        q_reveal_img = fx_straight(textureLod(layerToReveal, q_sample_uv, 0.0));
    }
    vec4 col = mix(q_src, q_reveal_img, q_reveal);
    if (prismEnable > 0.5) {
        float q_prism = prismDepthDelta / 100.0 * sin(q_prog * 3.14159);
        vec2 q_off = fx_uv(vec2(q_prism * 14.0, 0.0));
        if (prismSmoothMode > 1.5) q_off *= 1.8;
        col.r = mix(col.r, cx_straight(q_sample_uv + q_off).r, 0.65);
        col.b = mix(col.b, cx_straight(q_sample_uv - q_off).b, 0.65);
    }
    if (extDissolveOn > 0.5) {
        float q_peak = sin(q_prog * 3.14159);
        float q_edge = q_reveal * (1.0 - q_reveal) * 4.0;
        col.rgb += extEdgeColor.rgb * q_edge * extEdgeGlow / 100.0;
        if (extChromaSplit > 0.01) {
            vec2 q_off = fx_uv(vec2(extChromaSplit * q_peak, 0.0));
            col.r = mix(col.r, cx_straight(uv + q_off).r, 0.7);
            col.b = mix(col.b, cx_straight(uv - q_off).b, 0.7);
        }
        col.rgb *= 1.0 + q_peak * extBrightnessPeak / 100.0 * 0.6;
        col.rgb = cx_sat(col.rgb, 1.0 + q_peak * extSaturationPeak / 100.0 * 0.7);
        if (extDigitalNoise > 0.01) {
            float q_n = fx_hash(floor(fx_px(uv) / 3.0) + floor(t * 18.0));
            col.rgb += (q_n - 0.5) * extDigitalNoise / 100.0 * q_peak * 0.5;
        }
        if (extScanlines > 0.01) {
            col.rgb *= 1.0 - extScanlines / 100.0 * 0.35
                       * (0.5 + 0.5 * sin(fx_px(uv).y * 3.14159));
        }
    }
    if (extMosaicOn > 0.5) {
        if (extColorQuantize > 0.5) {
            col.rgb = floor(col.rgb * extColorQuantize + 0.5) / extColorQuantize;
        }
        if (extDither > 0.01) {
            float q_d = fx_hash(floor(fx_px(uv))) - 0.5;
            col.rgb += q_d * extDither / 100.0 * 0.12;
        }
        if (extGridLines > 0.01) {
            vec2 q_g = fract(q_px / q_cell);
            float q_line = 1.0 - smoothstep(0.0, 0.06, min(min(q_g.x, 1.0 - q_g.x),
                                                           min(q_g.y, 1.0 - q_g.y)));
            col.rgb = mix(col.rgb, extGridColor.rgb, q_line * extGridLines / 100.0);
        }
    }
    col.rgb = cx_colorcorrect(col.rgb);
    return fx_out(col);
}
""")],
    presets=[
        ("Default", {}),
        ("Early Dissolve", {"percentDone": 18, "size": 16, "scramble": 15}),
        ("Late Dissolve", {"percentDone": 78, "size": 30, "scramble": 45}),
        ("Big Blocks", {"size": 64, "style": 1, "percentDone": 50}),
        ("Fine Pixels", {"size": 6, "style": 2, "percentDone": 50, "scramble": 10}),
        ("Scramble Storm", {"style": 3, "scramble": 90, "percentDone": 50, "size": 20}),
        ("Prism Dissolve", {"prismEnable": True, "prismDepthDelta": 110, "percentDone": 50}),
        ("Left Sweep", {"extDissolveOn": True, "extOrder": 1, "percentDone": 50, "size": 18}),
        ("Radial Reveal", {"extDissolveOn": True, "extOrder": 5, "percentDone": 50, "extEdgeGlow": 90}),
        ("Luma Dissolve", {"extDissolveOn": True, "extOrder": 7, "percentDone": 50}),
        ("Glitch Peak", {"extDissolveOn": True, "extDigitalNoise": 70, "extChromaSplit": 16,
                         "extScanlines": 45, "percentDone": 50}),
        ("Mosaic Grid", {"extMosaicOn": True, "extGridLines": 70, "size": 28, "percentDone": 35}),
        ("Retro Quantize", {"extMosaicOn": True, "extColorQuantize": 5, "extDither": 60, "size": 12}),
        ("Auto Transition", {"animation": 0, "easeIn": 30, "easeOut": 30, "size": 22}),
    ],
    ae_match="BCCPlusMosaicDissolve",
    doc="https://borisfx.com/documentation/continuum/bcc-mosaic-dissolve/",
    notes="NO documented BCC Pixel Dissolve original found; original section "
          "combines BCC+ Dissolve + BCC+ Mosaic Dissolve documented controls. "
          "Style options unverified.",
    helpers="cc",
)

# -------------------------------------------------------------- BCC Rays Puffy
effect(
    "cx_all", "rays-puffy", 640,
    original=[
        P("lightSource", "Light Source", [0.5, 0.42]),
        F("intensity", "Intensity", 120, 0, 1000),
        F("rayLength", "Ray Length", 120, 0, 600),
        E("rayStyle", "Ray Style", ["Detailed", "Fat"], 1),
        E("look", "Look", ["Custom", "Puffy", "Soft", "Hard", "Dreamy"], 0),
        F("extendRays", "Extend Rays", 50, 0, 200, vis=vis("look", 0)),
        F("contractRays", "Contract Rays", 20, 0, 200, vis=vis("look", 0)),
        F("holdoutRadius", "Holdout Radius", 0, -100, 300, vis=vis("look", 0)),
        E("colorMode", "Color", ["Colorize", "Image", "Light Matte", "Inverse Light Matte",
                                 "Alpha", "View Source"], 1, vis=vis("look", 0)),
        L("colorSource", "Color Source", vis=vis("look", 0)),
        E("colorPreset", "Color Preset", ["Warm", "Cool", "Rainbow", "Fire", "Ice", "Gold"], 0,
          vis=vis("look", 0)),
        C("gradientColor1", "Gradient Color 1", "#1a0d2e", vis=vis("look", 0)),
        C("gradientColor2", "Gradient Color 2", "#7a2e8f", vis=vis("look", 0)),
        C("gradientColor3", "Gradient Color 3", "#e85d3d", vis=vis("look", 0)),
        C("gradientColor4", "Gradient Color 4", "#ffb347", vis=vis("look", 0)),
        C("gradientColor5", "Gradient Color 5", "#fff2cc", vis=vis("look", 0)),
        C("gradientColor6", "Gradient Color 6", "#ffffff", vis=vis("look", 0)),
        E("applyMode", "Apply Mode", BLEND, 1, vis=vis("look", 0)),
        F("sourceThreshold", "Source Threshold", 10, 0, 100),
        F("lightThreshold", "Light Threshold", 0, 0, 100),
        F("sourceOpacity", "Source Opacity", 100, 0, 100),
        F("lightOpacity", "Light Opacity", 100, 0, 100),
        E("reduceFlicker", "Reduce Flicker", ["Off", "1-2-1", "2-3-2", "1-1-1"], 0),
        F("mixWithOriginal", "Mix With Original", 0, 0, 100),
        E("lightFrom", "Light From", ["Luma", "Red", "Green", "Blue", "Luma Inverse",
           "Unmultiplied Luma", "Alpha", "Luma Cartoon Edges", "Alpha Cartoon Edges",
           "Luma Edges", "Alpha Edges", "PixelChooser"], 0),
        F("edgeThickness", "Thickness/Intensity", 50, 0, 200),
        F("smoothDetails", "Smooth Details", 20, 0, 100),
        F("edgeBloom", "Edge Bloom", 30, 0, 100),
        F("cartoonThreshold", "Cartoon Threshold", 50, 0, 100),
        F("textureIntensity", "Texture Intensity", 30, 0, 200),
        F("stringiness", "Stringiness", 40, 0, 100),
        F("stringSoftness", "String Softness", 50, 0, 100),
        F("stringSeed", "String Seed", 7, 0, 999),
        F("stringMorphRate", "String Morph Rate", 20, 0, 200),
        F("shimmerIntensity", "Shimmer Intensity", 25, 0, 100),
        F("shimmerDetail", "Shimmer Detail", 50, 0, 100),
        A("shimmerRotate", "Shimmer Rotate", 0),
        F("shimmerSeed", "Shimmer Seed", 3, 0, 999),
        F("shimmerMorphRate", "Shimmer Morph Rate", 20, 0, 200),
        F("expandSource", "Expand Source %", 100, 0, 300),
    ],
    ext=[
        B("extRaysOn", "Ext: Rays Detail"),
        F("extRayFalloff", "Ext: Ray Falloff", 60, 0, 200, vis=vis("extRaysOn")),
        F("extRaySoftness", "Ext: Ray Softness (px)", 8, 0, 60, vis=vis("extRaysOn")),
        F("extSourceGlow", "Ext: Source Glow", 60, 0, 300, vis=vis("extRaysOn")),
        F("extSourceGlowSize", "Ext: Source Glow Size (px)", 60, 0, 300, vis=vis("extRaysOn")),
        C("extRayTint", "Ext: Ray Tint", "#ffffff", vis=vis("extRaysOn")),
        F("extRayTintAmt", "Ext: Ray Tint Amount", 0, 0, 100, vis=vis("extRaysOn")),
        F("extDustInLight", "Ext: Dust in Light", 0, 0, 100, vis=vis("extRaysOn")),
        F("extRaySteps", "Ext: Ray Quality Steps", 24, 4, 48, vis=vis("extRaysOn")),
        F("extOcclusionBoost", "Ext: Occlusion Boost", 50, 0, 200, vis=vis("extRaysOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = cx_src(uv);
    vec4 q_st = fx_straight(q_src);
    int q_from = int(floor(lightFrom + 0.5));
    float q_v = 0.0;
    if (q_from == 0) q_v = fx_luma(q_st.rgb) * q_st.a;
    else if (q_from == 1) q_v = q_st.r * q_st.a;
    else if (q_from == 2) q_v = q_st.g * q_st.a;
    else if (q_from == 3) q_v = q_st.b * q_st.a;
    else if (q_from == 4) q_v = (1.0 - fx_luma(q_st.rgb)) * q_st.a;
    else if (q_from == 5) q_v = fx_luma(q_st.rgb);
    else if (q_from == 6) q_v = q_st.a;
    else {
        float q_e = 0.004 + smoothDetails / 100.0 * 0.02;
        vec4 q_l = cx_straight(uv - vec2(q_e, 0.0));
        vec4 q_r = cx_straight(uv + vec2(q_e, 0.0));
        vec4 q_u = cx_straight(uv - vec2(0.0, q_e));
        vec4 q_d = cx_straight(uv + vec2(0.0, q_e));
        bool q_alpha_edge = (q_from == 8 || q_from == 10);
        float q_gl = q_alpha_edge ? q_l.a : fx_luma(q_l.rgb);
        float q_gr = q_alpha_edge ? q_r.a : fx_luma(q_r.rgb);
        float q_gu = q_alpha_edge ? q_u.a : fx_luma(q_u.rgb);
        float q_gd = q_alpha_edge ? q_d.a : fx_luma(q_d.rgb);
        q_v = length(vec2(q_gr - q_gl, q_gd - q_gu)) * edgeThickness / 25.0;
        if (q_from == 7 || q_from == 8) {
            q_v = smoothstep(cartoonThreshold / 200.0, cartoonThreshold / 100.0 + 0.01, q_v);
        }
    }
    q_v = max(q_v - sourceThreshold / 100.0, 0.0);
    vec3 q_col = colorSource_connected
        ? fx_straight(textureLod(colorSource, uv, 0.0)).rgb : q_st.rgb;
    return vec4(q_col * q_v, q_v);
}
"""), (None, {"fxa": "fxa"}, r"""
vec3 grad6(float q_t) {
    vec3 q_c1 = gradientColor1.rgb; vec3 q_c2 = gradientColor2.rgb;
    vec3 q_c3 = gradientColor3.rgb; vec3 q_c4 = gradientColor4.rgb;
    vec3 q_c5 = gradientColor5.rgb; vec3 q_c6 = gradientColor6.rgb;
    int q_preset = int(floor(colorPreset + 0.5));
    if (q_preset == 1) { q_c1 = vec3(0.01, 0.03, 0.12); q_c3 = vec3(0.1, 0.4, 0.9); q_c6 = vec3(0.9, 0.98, 1.0); }
    if (q_preset == 2) { q_c2 = vec3(0.5, 0.1, 0.9); q_c3 = vec3(0.1, 0.8, 0.3); q_c4 = vec3(1.0, 0.9, 0.1); }
    if (q_preset == 3) { q_c1 = vec3(0.05, 0.0, 0.0); q_c3 = vec3(0.9, 0.15, 0.0); q_c5 = vec3(1.0, 0.75, 0.2); }
    if (q_preset == 4) { q_c1 = vec3(0.0, 0.05, 0.12); q_c3 = vec3(0.35, 0.75, 0.95); q_c6 = vec3(1.0); }
    if (q_preset == 5) { q_c1 = vec3(0.08, 0.04, 0.0); q_c3 = vec3(0.85, 0.55, 0.1); q_c6 = vec3(1.0, 0.92, 0.65); }
    float q_x = clamp(q_t, 0.0, 1.0) * 5.0;
    vec3 q_out = q_c1;
    q_out = mix(q_out, q_c2, clamp(q_x, 0.0, 1.0));
    q_out = mix(q_out, q_c3, clamp(q_x - 1.0, 0.0, 1.0));
    q_out = mix(q_out, q_c4, clamp(q_x - 2.0, 0.0, 1.0));
    q_out = mix(q_out, q_c5, clamp(q_x - 3.0, 0.0, 1.0));
    q_out = mix(q_out, q_c6, clamp(q_x - 4.0, 0.0, 1.0));
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    float q_extend = extendRays; float q_contract = contractRays;
    float q_holdout = holdoutRadius;
    int q_look = int(floor(look + 0.5));
    if (q_look == 1) { q_extend = 90.0; q_contract = 10.0; q_holdout = 20.0; }
    if (q_look == 2) { q_extend = 40.0; q_contract = 45.0; q_holdout = 0.0; }
    if (q_look == 3) { q_extend = 130.0; q_contract = 0.0; q_holdout = -20.0; }
    if (q_look == 4) { q_extend = 70.0; q_contract = 60.0; q_holdout = 45.0; }
    float q_len = rayLength / 100.0 * (0.6 + q_extend / 100.0)
                  / (1.0 + q_contract / 120.0) * expandSource / 100.0;
    int q_steps = extRaysOn > 0.5 ? int(extRaySteps) : 24;
    if (rayStyle > 0.5) q_steps = min(q_steps, 16);
    vec2 q_to_src = lightSource - uv;
    float q_dist = length(q_to_src * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0));
    vec3 q_light = vec3(0.0);
    float q_wsum = 0.0;
    float q_falloff = extRaysOn > 0.5 ? extRayFalloff / 100.0 : 0.6;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_f = float(q_i) / float(q_steps);
        vec2 q_suv = uv + q_to_src * q_f * clamp(q_len, 0.0, 1.6);
        vec4 q_s = textureLod(fxa, q_suv, 0.0);
        float q_w = pow(1.0 - q_f, 1.0 + q_falloff * 2.0);
        if (rayStyle > 0.5) q_w = pow(q_w, 0.55);
        q_light += q_s.rgb * q_w;
        q_wsum += q_w;
    }
    q_light /= max(q_wsum, 0.001);
    float q_hold = smoothstep(q_holdout / 300.0, q_holdout / 300.0 + 0.25, q_dist);
    q_light *= mix(0.25, 1.0, q_hold);
    float q_atten = exp(-q_dist * mix(1.6, 0.35, clamp(q_len, 0.0, 1.4)));
    q_light *= q_atten * intensity / 100.0;
    if (edgeBloom > 0.5 && lightFrom > 6.5) {
        q_light += fx_blur_tex(fxa, uv, edgeBloom * 0.5, 16).rgb * 0.4 * intensity / 100.0;
    }
    float q_luma_light = fx_luma(q_light);
    q_light = max(q_light - lightThreshold / 100.0, vec3(0.0));
    if (textureIntensity > 0.5) {
        vec2 q_sp = fx_rot(uv - lightSource, shimmerRotate);
        float q_string = fx_fbm(vec2(atan(q_sp.y, q_sp.x) * 14.0 + stringSeed,
                                     q_dist * 3.0 - t * stringMorphRate / 60.0), 3);
        q_string = mix(1.0, smoothstep(0.25, 0.85, q_string),
                       stringiness / 100.0 * textureIntensity / 100.0);
        q_string = mix(q_string, 1.0, stringSoftness / 100.0 * 0.5);
        float q_shimmer = fx_fbm(fx_px(uv) * 0.02 * (0.4 + shimmerDetail / 60.0)
                                 + shimmerSeed + t * shimmerMorphRate / 80.0, 3);
        q_shimmer = mix(1.0, 0.55 + q_shimmer, shimmerIntensity / 100.0
                        * textureIntensity / 100.0);
        q_light *= q_string * q_shimmer;
    }
    if (extRaysOn > 0.5) {
        if (extRaySoftness > 0.5) {
            q_light = mix(q_light, fx_blur_tex(fxa, uv, extRaySoftness, 16).rgb
                          * intensity / 100.0 * q_atten, 0.35);
        }
        q_light = mix(q_light, vec3(fx_luma(q_light)) * extRayTint.rgb * 1.6,
                      extRayTintAmt / 100.0);
        if (extDustInLight > 0.01) {
            float q_dust = fx_hash(floor(fx_px(uv) / 2.5) + floor(t * 6.0));
            q_light += vec3(step(1.0 - extDustInLight / 100.0 * 0.05, q_dust))
                       * q_luma_light * 0.8;
        }
        q_light *= 0.6 + extOcclusionBoost / 100.0 * 0.4;
    }
    int q_cm = int(floor(colorMode + 0.5));
    vec3 q_light_col = q_light;
    if (q_cm == 0) q_light_col = grad6(clamp(q_luma_light * 1.6, 0.0, 1.0))
                                 * clamp(q_luma_light * 2.2, 0.0, 1.6);
    vec4 col;
    if (q_cm == 2) {
        float q_m = clamp(q_luma_light * lightOpacity / 100.0, 0.0, 1.0);
        col = vec4(vec3(q_m), max(src.a, 0.001));
    } else if (q_cm == 3) {
        float q_m = 1.0 - clamp(q_luma_light * lightOpacity / 100.0, 0.0, 1.0);
        col = vec4(vec3(q_m), max(src.a, 0.001));
    } else if (q_cm == 5) {
        vec4 q_emit = textureLod(fxa, uv, 0.0);
        col = vec4(q_emit.rgb, max(src.a, 0.001));
    } else {
        vec3 q_base = src.rgb * sourceOpacity / 100.0;
        vec3 q_applied = fx_blend(q_base, q_base + q_light_col, applyMode);
        col = vec4(mix(q_base, q_applied, lightOpacity / 100.0), src.a);
        if (q_cm == 4) {
            col.a = clamp(src.a + q_luma_light * lightOpacity / 100.0, 0.0, 1.0);
        } else {
            col.a = clamp(src.a + q_luma_light * 0.35 * (1.0 - src.a), 0.0, 1.0);
        }
    }
    if (extRaysOn > 0.5 && extSourceGlow > 0.01) {
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        float q_sd = length((uv - lightSource) * vec2(q_aspect, 1.0));
        float q_glow = exp(-q_sd * q_sd / max(extSourceGlowSize / 100.0 * 0.08, 0.0005));
        col.rgb += vec3(1.0, 0.95, 0.88) * q_glow * extSourceGlow / 100.0;
        col.a = clamp(col.a + q_glow * 0.4, 0.0, 1.0);
    }
    int q_rf = int(floor(reduceFlicker + 0.5));
    if (q_rf > 0) {
        vec2 q_off = fx_uv(vec2(0.0, 1.0));
        vec3 q_up = cx_straight(uv - q_off).rgb;
        vec3 q_dn = cx_straight(uv + q_off).rgb;
        float q_amt = q_rf == 1 ? 0.25 : (q_rf == 2 ? 0.375 : 0.333);
        col.rgb = mix(col.rgb, (q_up + q_dn) * 0.5, q_amt);
    }
    col = mix(col, src, mixWithOriginal / 100.0);
    return fx_out(col);
}
""")],
    presets=[
        ("Default", {}),
        ("Puffy Dream", {"look": 1, "intensity": 150, "rayLength": 170}),
        ("Detailed Rays", {"rayStyle": 0, "intensity": 110, "textureIntensity": 15}),
        ("Fat Soft Light", {"rayStyle": 1, "look": 2, "intensity": 95, "rayLength": 200}),
        ("Colorize Sunset", {"colorMode": 0, "colorPreset": 0, "intensity": 140}),
        ("Colorize Ice", {"colorMode": 0, "colorPreset": 4, "intensity": 130, "lightSource": [0.3, 0.35]}),
        ("Edge Rays", {"lightFrom": 9, "edgeThickness": 90, "intensity": 160, "edgeBloom": 55}),
        ("Cartoon Edge Light", {"lightFrom": 7, "cartoonThreshold": 35, "intensity": 150}),
        ("Alpha Rays", {"lightFrom": 6, "intensity": 140, "rayLength": 180}),
        ("Light Matte", {"colorMode": 2, "intensity": 160}),
        ("Stringy Texture", {"stringiness": 85, "textureIntensity": 90, "shimmerIntensity": 60}),
        ("God Rays Dust", {"extRaysOn": True, "extDustInLight": 70, "extSourceGlow": 110,
                           "intensity": 135, "lightSource": [0.62, 0.2]}),
        ("Holdout Ring", {"holdoutRadius": 120, "extendRays": 110, "intensity": 145}),
        ("Subtle Atmosphere", {"intensity": 55, "rayLength": 90, "mixWithOriginal": 30, "look": 4}),
    ],
    ae_match="BCC3RaysPuffy",
    doc="https://borisfx.com/documentation/continuum/bcc-rays-puffy/",
    notes="Look/Color Preset/Apply Mode option lists unverified (docs name the "
          "menus only); Gradient approximated as 6 color chips.",
)

# ------------------------------------------------------- BCC Three Strip Color
# Control set: BCC+ Three Strip; name kept as BCC Three Strip Color.
effect(
    "cx_all", "three-strip-color", 160,
    original=[
        E("view", "View", ["Output", "Red", "Green", "Blue"], 0),
        F("opacity", "Opacity", 100, 0, 100),
        F("redIntensity", "Red Intensity", 115, 0, 300),
        F("redSmooth", "Red Smooth", 20, 0, 100),
        F("greenIntensity", "Green Intensity", 110, 0, 300),
        F("greenSmooth", "Green Smooth", 20, 0, 100),
        F("blueIntensity", "Blue Intensity", 115, 0, 300),
        F("blueSmooth", "Blue Smooth", 20, 0, 100),
    ] + cc_params() + [
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
    ],
    ext=[
        B("extStripOn", "Ext: Strip Process"),
        F("extCyanDye", "Ext: Cyan Dye", 100, 0, 200, vis=vis("extStripOn")),
        F("extMagentaDye", "Ext: Magenta Dye", 100, 0, 200, vis=vis("extStripOn")),
        F("extYellowDye", "Ext: Yellow Dye", 100, 0, 200, vis=vis("extStripOn")),
        F("extBlackDensity", "Ext: Black Density", 50, 0, 100, vis=vis("extStripOn")),
        F("extRegistration", "Ext: Registration Offset (px)", 0, 0, 20, vis=vis("extStripOn")),
        A("extRegistrationAngle", "Ext: Registration Angle", 0, vis=vis("extStripOn")),
        F("extHighlightWarmth", "Ext: Highlight Warmth", 30, 0, 100, vis=vis("extStripOn")),
        F("extShadowCoolness", "Ext: Shadow Coolness", 30, 0, 100, vis=vis("extStripOn")),
        F("extSkinProtection", "Ext: Skin Protection", 40, 0, 100, vis=vis("extStripOn")),
        F("extSaturationCurve", "Ext: Saturation Curve", 50, 0, 100, vis=vis("extStripOn")),
        F("extKeyDensity", "Ext: Key Layer Density", 10, 0, 100, vis=vis("extStripOn")),
        F("extFade", "Ext: Print Fade", 0, 0, 100, vis=vis("extStripOn")),
        C("extFadeColor", "Ext: Fade Color", "#d8b98a", vis=vis("extStripOn")),
        B("extFilmOn", "Ext: Film Finish"),
        F("extGrainAmt", "Ext: Grain Amount", 25, 0, 100, vis=vis("extFilmOn")),
        F("extGrainSz", "Ext: Grain Size (px)", 1.6, 0.5, 8, vis=vis("extFilmOn")),
        F("extHalation", "Ext: Halation Amount", 30, 0, 200, vis=vis("extFilmOn")),
        C("extHalationColor", "Ext: Halation Color", "#ff5a3c", vis=vis("extFilmOn")),
        F("extBloomAmt", "Ext: Bloom Amount", 20, 0, 200, vis=vis("extFilmOn")),
        F("extVignetteAmt", "Ext: Vignette", 20, 0, 100, vis=vis("extFilmOn")),
        F("extGateWeave", "Ext: Gate Weave (px)", 0, 0, 8, vis=vis("extFilmOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_blur = fx_blur_src(uv, 14.0, cx_taps());
    return q_blur;
}
"""), (None, {"fxa": "fxa"}, r"""
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec2 q_uv = uv;
    if (extFilmOn > 0.5 && extGateWeave > 0.01) {
        q_uv += fx_uv(vec2(fx_hash1(floor(t * 12.0)) - 0.5,
                           fx_hash1(floor(t * 12.0) + 47.0) - 0.5) * extGateWeave);
    }
    vec4 src = cx_straight(q_uv);
    vec4 q_smooth = fx_straight(textureLod(fxa, q_uv, 0.0));
    vec3 q_rec = src.rgb;
    q_rec.r = mix(src.r, q_smooth.r, redSmooth / 100.0 * 0.8);
    q_rec.g = mix(src.g, q_smooth.g, greenSmooth / 100.0 * 0.8);
    q_rec.b = mix(src.b, q_smooth.b, blueSmooth / 100.0 * 0.8);
    if (extStripOn > 0.5 && extRegistration > 0.01) {
        vec2 q_off = fx_uv(fx_dir(extRegistrationAngle) * extRegistration);
        q_rec.r = cx_straight(q_uv + q_off).r;
        q_rec.b = cx_straight(q_uv - q_off).b;
    }
    vec3 q_intensity = vec3(redIntensity, greenIntensity, blueIntensity) / 100.0;
    vec3 q_dye = vec3(1.0);
    if (extStripOn > 0.5) {
        q_dye = vec3(extCyanDye, extMagentaDye, extYellowDye) / 100.0;
    }
    vec3 q_strip = pow(clamp(q_rec, 0.0, 1.6), vec3(0.82)) * q_intensity;
    q_strip = q_strip / (q_strip + 0.32) * 1.32;
    vec3 q_cmy = 1.0 - clamp(q_strip, 0.0, 1.0);
    q_cmy *= q_dye;
    vec3 col = 1.0 - q_cmy;
    float q_luma = fx_luma(col);
    col = cx_sat(col, 1.28);
    if (extStripOn > 0.5) {
        float q_curve = extSaturationCurve / 100.0;
        col = cx_sat(col, 1.0 + q_curve * sin(clamp(q_luma, 0.0, 1.0) * 3.14159) * 0.55);
        col = mix(col, col * vec3(1.0 - extBlackDensity / 100.0 * 0.25),
                  smoothstep(0.35, 0.0, q_luma));
        col += vec3(0.10, 0.045, -0.05) * extHighlightWarmth / 100.0
               * smoothstep(0.55, 1.0, q_luma);
        col += vec3(-0.04, 0.01, 0.09) * extShadowCoolness / 100.0
               * smoothstep(0.45, 0.0, q_luma);
        float q_skin = smoothstep(0.12, 0.02, abs(src.r - src.g * 1.35))
                       * smoothstep(0.05, 0.3, src.r) * step(src.b, src.g);
        col = mix(col, src.rgb * vec3(1.05, 0.98, 0.92),
                  q_skin * extSkinProtection / 100.0 * 0.55);
        col *= 1.0 - extKeyDensity / 100.0 * 0.18 * (1.0 - q_luma);
        col = mix(col, mix(col, extFadeColor.rgb, 0.45), extFade / 100.0 * 0.6);
    }
    col = cx_colorcorrect(col);
    if (extFilmOn > 0.5) {
        vec4 q_bright = fx_bright(textureLod(fxa, q_uv, 0.0), 0.55, 0.4);
        col += extHalationColor.rgb * fx_luma(q_bright.rgb) * extHalation / 100.0 * 0.35;
        col += q_bright.rgb * extBloomAmt / 100.0 * 0.4;
        float q_grain = fx_hash(floor(fx_px(uv) / max(extGrainSz, 0.25))
                                + floor(t * 18.0)) - 0.5;
        col += q_grain * extGrainAmt / 100.0 * 0.16 * (1.2 - q_luma);
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        float q_d = length((uv - 0.5) * vec2(q_aspect, 1.0)) * 2.0;
        col *= 1.0 - smoothstep(0.55, 1.35, q_d) * extVignetteAmt / 100.0 * 0.7;
    }
    vec4 outc = vec4(mix(src.rgb, col, opacity / 100.0), src.a);
    int q_view = int(floor(view + 0.5));
    if (q_view == 1) outc.rgb = vec3(q_rec.r);
    if (q_view == 2) outc.rgb = vec3(q_rec.g);
    if (q_view == 3) outc.rgb = vec3(q_rec.b);
    outc = mix(outc, src, mixWithOriginal / 100.0);
    return fx_out(outc);
}
""")],
    presets=[
        ("Default", {}),
        ("Technicolor Pop", {"redIntensity": 145, "greenIntensity": 130, "blueIntensity": 145, "ccSaturation": 25}),
        ("Muted Archive", {"redIntensity": 88, "greenIntensity": 92, "blueIntensity": 85,
                           "ccSaturation": -25, "extStripOn": True, "extFade": 45}),
        ("Golden Age", {"extStripOn": True, "extHighlightWarmth": 75, "extShadowCoolness": 45,
                        "extFilmOn": True, "extHalation": 55, "extGrainAmt": 40}),
        ("Cool Shadows", {"extStripOn": True, "extShadowCoolness": 85, "blueIntensity": 135}),
        ("Skin First", {"extStripOn": True, "extSkinProtection": 85, "redIntensity": 125}),
        ("Registration Error", {"extStripOn": True, "extRegistration": 7, "extRegistrationAngle": 35}),
        ("Deep Blacks", {"extStripOn": True, "extBlackDensity": 90, "extKeyDensity": 45, "ccContrast": 20}),
        ("Faded Print", {"extStripOn": True, "extFade": 80, "ccContrast": -18, "ccBrightness": 8}),
        ("Red Record View", {"view": 1}),
        ("Green Record View", {"view": 2}),
        ("Blue Record View", {"view": 3}),
        ("Heavy Grain Cinema", {"extFilmOn": True, "extGrainAmt": 75, "extVignetteAmt": 45,
                                "extBloomAmt": 45, "ccSaturation": 15}),
        ("Half Strength", {"opacity": 50, "mixWithOriginal": 20}),
    ],
    ae_match="BCCPlusThreeStrip",
    doc="https://borisfx.com/documentation/continuum/bcc-three-strip/",
    notes="Blue Smooth assumed by symmetry with Red/Green Smooth in docs.",
    helpers="cc",
)

# -------------------------------------------------------------- BCC Water Color
effect(
    "cx_all", "watercolor", 160,
    original=[
        E("view", "View", ["Output", "Background", "Lines", "Cartoon Matte"], 0),
        E("temporalSmoothing", "Temporal Smoothing", ["Off", "On", "Lines Only"], 1),
        F("boostContrast", "Boost Contrast", 15, -100, 100),
        F("soften", "Soften", 35, 0, 100),
        B("cartoonOn", "Cartoon On", True),
        F("cartoonMix", "Cartoon Mix", 70, 0, 100, vis=vis("cartoonOn", True)),
        F("cartoonLevels", "Cartoon Levels", 12, 2, 64, vis=vis("cartoonOn", True)),
        B("linesOn", "Lines On", True),
        E("lineStyle", "Line Style", ["Light", "Medium", "Heavy"], 1, vis=vis("linesOn", True)),
        F("lineThreshold", "Line Threshold", 30, 0, 100, vis=vis("linesOn", True)),
        F("lineWidth", "Line Width", 50, 0, 100, vis=vis("linesOn", True)),
        F("lineSoften", "Line Soften", 40, 0, 100, vis=vis("linesOn", True)),
        F("paintMix", "Paint Mix", 80, 0, 100),
        F("whiteBoost", "White Boost", 20, 0, 100),
        F("softenMaxDeviation", "Soften Max Deviation", 50, 0, 100),
        I("softenIterations", "Soften Iterations", 2, 1, 8),
        E("softenOrder", "Soften Order", ["Before Cartoon", "After Cartoon", "Both"], 0),
        B("onlyBackground", "Only Background", False),
        B("useMatte", "Use Matte", False),
        F("minimumMix", "Minimum Mix", 20, 0, 100, vis=vis("useMatte", True)),
        F("matteThreshold", "Matte Threshold", 50, 0, 100, vis=vis("useMatte", True)),
        F("expandMatte", "Expand Matte", 20, 0, 100, vis=vis("useMatte", True)),
        F("hardenMatte", "Harden Matte", 30, 0, 100, vis=vis("useMatte", True)),
        F("softerCartoon", "Softer Cartoon", 30, 0, 100),
        F("lineIntensity", "Intensity", 80, 0, 200, vis=vis("linesOn", True)),
        F("lineGamma", "Gamma", 50, 0, 100, vis=vis("linesOn", True)),
        F("lineThicken", "Thicken", 30, 0, 100, vis=vis("linesOn", True)),
        F("lineBlur", "Blur", 20, 0, 100, vis=vis("linesOn", True)),
        F("lineMedian", "Median", 20, 0, 100, vis=vis("linesOn", True)),
        F("contractExpand", "Contract/Expand", 0, -100, 100, vis=vis("linesOn", True)),
        B("invertLines", "Invert Lines", False, vis=vis("linesOn", True)),
        C("lineColor", "Line Color", "#2a2118", vis=vis("linesOn", True)),
        F("lineOpacity", "Opacity", 85, 0, 100, vis=vis("linesOn", True)),
        F("mixWithOriginal", "Mix With Original", 0, 0, 100),
    ],
    ext=[
        B("extPaintOn", "Ext: Paint Detail"),
        F("extPaperTexture", "Ext: Paper Texture", 35, 0, 100, vis=vis("extPaintOn")),
        F("extPaperScale", "Ext: Paper Scale (px)", 3, 0.5, 16, vis=vis("extPaintOn")),
        C("extPaperColor", "Ext: Paper Color", "#f5eedd", vis=vis("extPaintOn")),
        F("extPigmentPooling", "Ext: Pigment Pooling", 40, 0, 100, vis=vis("extPaintOn")),
        F("extEdgeDarkening", "Ext: Edge Darkening", 45, 0, 100, vis=vis("extPaintOn")),
        F("extWashBleed", "Ext: Wash Bleed (px)", 6, 0, 40, vis=vis("extPaintOn")),
        F("extDryBrush", "Ext: Dry Brush", 0, 0, 100, vis=vis("extPaintOn")),
        F("extGranulation", "Ext: Granulation", 30, 0, 100, vis=vis("extPaintOn")),
        F("extSaturationBoost", "Ext: Pigment Saturation", 20, -100, 100, vis=vis("extPaintOn")),
        F("extHueVariation", "Ext: Hue Variation", 15, 0, 100, vis=vis("extPaintOn")),
        B("extStrokeOn", "Ext: Brush Strokes"),
        F("extStrokeAmount", "Ext: Stroke Amount", 0, 0, 100, vis=vis("extStrokeOn")),
        F("extStrokeScale", "Ext: Stroke Scale (px)", 14, 2, 60, vis=vis("extStrokeOn")),
        A("extStrokeAngle", "Ext: Stroke Angle", 25, vis=vis("extStrokeOn")),
        F("extStrokeWarp", "Ext: Stroke Warp (px)", 8, 0, 40, vis=vis("extStrokeOn")),
        F("extBoilAmount", "Ext: Line Boil", 0, 0, 100, vis=vis("extStrokeOn")),
        F("extBoilRate", "Ext: Boil Rate", 8, 1, 24, vis=vis("extStrokeOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    float q_r = soften * 0.55 * (0.4 + softenMaxDeviation / 100.0)
                * float(softenIterations) * 0.6;
    vec4 q_blur = fx_blur_src(uv, max(q_r, 0.5), cx_taps());
    return q_blur;
}
"""), (None, {"fxa": "fxa"}, r"""
vec3 posterize_soft(vec3 q_c, float q_levels, float q_soft) {
    vec3 q_x = clamp(q_c, 0.0, 1.4) * q_levels;
    vec3 q_f = fract(q_x);
    vec3 q_s = smoothstep(0.5 - q_soft * 0.45, 0.5 + q_soft * 0.45, q_f);
    return (floor(q_x) + q_s) / q_levels;
}
float edge_at(vec2 uv, float q_e) {
    float q_l = fx_luma(cx_straight(uv - vec2(q_e, 0.0)).rgb);
    float q_r = fx_luma(cx_straight(uv + vec2(q_e, 0.0)).rgb);
    float q_u = fx_luma(cx_straight(uv - vec2(0.0, q_e)).rgb);
    float q_d = fx_luma(cx_straight(uv + vec2(0.0, q_e)).rgb);
    return length(vec2(q_r - q_l, q_d - q_u));
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec2 q_uv = uv;
    if (extStrokeOn > 0.5 && extBoilAmount > 0.01) {
        float q_frame = floor(t * extBoilRate);
        q_uv += fx_uv((fx_hash2(vec2(q_frame, 3.0)) - 0.5) * extBoilAmount / 100.0 * 4.0);
    }
    if (extStrokeOn > 0.5 && extStrokeAmount > 0.01) {
        vec2 q_sp = fx_rot(fx_px(q_uv), extStrokeAngle);
        float q_warp = fx_noise(vec2(q_sp.x / max(extStrokeScale, 1.0),
                                     q_sp.y / max(extStrokeScale, 1.0) * 0.25)) - 0.5;
        q_uv += fx_uv(fx_dir(extStrokeAngle) * q_warp * extStrokeWarp
                      * extStrokeAmount / 100.0);
    }
    vec4 src = cx_straight(q_uv);
    vec4 q_soft_img = fx_straight(textureLod(fxa, q_uv, 0.0));
    float q_temporal = temporalSmoothing > 0.5 ? 0.35 : 0.0;
    vec3 q_base = mix(src.rgb, q_soft_img.rgb,
                      clamp(soften / 100.0 + q_temporal, 0.0, 1.0));
    if (extPaintOn > 0.5 && extWashBleed > 0.5) {
        vec4 q_bleed = fx_blur_src(q_uv, extWashBleed, cx_taps());
        q_base = mix(q_base, fx_straight(q_bleed).rgb, 0.45);
    }
    vec3 q_cartoon = q_base;
    if (cartoonOn > 0.5) {
        vec3 q_in = softenOrder < 0.5 || softenOrder > 1.5 ? q_base : src.rgb;
        q_cartoon = posterize_soft(q_in, cartoonLevels, softerCartoon / 100.0);
        if (softenOrder > 0.5) {
            q_cartoon = mix(q_cartoon, q_soft_img.rgb, soften / 160.0);
        }
        float q_mix_amt = cartoonMix / 100.0;
        if (useMatte > 0.5) {
            vec4 q_matte_src = fx_blur_src(q_uv, expandMatte * 0.4, 16);
            float q_m = smoothstep(matteThreshold / 100.0 - 0.25,
                                   matteThreshold / 100.0 + 0.25,
                                   fx_luma(fx_straight(q_matte_src).rgb));
            q_m = mix(q_m, step(0.5, q_m), hardenMatte / 100.0);
            q_mix_amt = mix(minimumMix / 100.0, q_mix_amt, q_m);
        }
        q_cartoon = mix(q_base, q_cartoon, q_mix_amt);
    }
    vec3 q_paint = mix(q_cartoon, q_base, 1.0 - paintMix / 100.0);
    q_paint = (q_paint - 0.18) * (1.0 + boostContrast / 100.0) + 0.18;
    q_paint = mix(q_paint, vec3(1.0), whiteBoost / 100.0
                  * smoothstep(0.45, 1.0, fx_luma(q_paint)) * 0.55);
    float q_line = 0.0;
    if (linesOn > 0.5) {
        float q_style_w = lineStyle < 0.5 ? 0.6 : (lineStyle < 1.5 ? 1.0 : 1.7);
        float q_e = (0.0016 + lineWidth / 100.0 * 0.006) * q_style_w
                    * (1.0 + lineThicken / 100.0) * (1.0 + contractExpand / 100.0);
        vec2 q_line_uv = onlyBackground > 0.5 ? q_uv : q_uv;
        q_line = edge_at(q_line_uv, max(q_e, 0.0008));
        float q_med = edge_at(q_line_uv, max(q_e * 2.2, 0.0016));
        q_line = mix(q_line, q_med, lineMedian / 100.0 * 0.6);
        q_line = pow(clamp(q_line * lineIntensity / 28.0, 0.0, 1.6),
                     exp2(-lineGamma / 60.0));
        q_line = smoothstep(lineThreshold / 160.0,
                            lineThreshold / 160.0 + mix(0.02, 0.4, lineSoften / 100.0)
                            + lineBlur / 100.0 * 0.15, q_line);
        if (temporalSmoothing > 1.5) q_line *= 0.85;
    }
    vec3 col = q_paint;
    if (extPaintOn > 0.5) {
        col = cx_sat(col, 1.0 + extSaturationBoost / 100.0);
        float q_hue_var = fx_fbm(fx_px(uv) * 0.012, 3) - 0.5;
        col = cx_hue(col, q_hue_var * extHueVariation / 100.0 * 0.7);
        float q_pool = smoothstep(0.25, 0.75, fx_fbm(fx_px(uv) * 0.02 + 9.0, 4));
        col *= 1.0 - q_pool * extPigmentPooling / 100.0 * 0.22;
        col *= 1.0 - q_line * extEdgeDarkening / 100.0 * 0.35;
        float q_paper = fx_fbm(fx_px(uv) / max(extPaperScale, 0.5), 4);
        float q_gran = fx_hash(floor(fx_px(uv) / 1.7)) - 0.5;
        col = mix(col, col * extPaperColor.rgb * 1.25,
                  extPaperTexture / 100.0 * (0.35 + q_paper * 0.65));
        col += q_gran * extGranulation / 100.0 * 0.10;
        if (extDryBrush > 0.01) {
            float q_dry = smoothstep(0.55, 0.9, fx_fbm(fx_px(uv) * vec2(0.008, 0.06), 3));
            col = mix(col, extPaperColor.rgb, q_dry * extDryBrush / 100.0 * 0.7);
        }
    }
    if (linesOn > 0.5) {
        if (invertLines > 0.5) {
            col = mix(lineColor.rgb, col, q_line * lineOpacity / 100.0);
        } else {
            col = mix(col, lineColor.rgb, q_line * lineOpacity / 100.0);
        }
    }
    vec4 outc = vec4(col, src.a);
    int q_view = int(floor(view + 0.5));
    if (q_view == 1) outc.rgb = q_paint;
    if (q_view == 2) outc.rgb = mix(vec3(1.0), lineColor.rgb, q_line);
    if (q_view == 3) outc.rgb = q_cartoon;
    outc = mix(outc, src, mixWithOriginal / 100.0);
    return fx_out(outc);
}
""")],
    presets=[
        ("Default", {}),
        ("Light Wash", {"paintMix": 95, "whiteBoost": 45, "cartoonLevels": 8, "lineStyle": 0}),
        ("Bold Ink", {"lineStyle": 2, "lineIntensity": 130, "lineThreshold": 18, "cartoonLevels": 10}),
        ("No Lines", {"linesOn": False, "paintMix": 90, "soften": 55}),
        ("Cartoon Flat", {"paintMix": 25, "cartoonMix": 95, "cartoonLevels": 7, "boostContrast": 30}),
        ("Oil Painting", {"view": 3, "mixWithOriginal": 35, "soften": 60, "cartoonLevels": 16}),
        ("Paper Texture", {"extPaintOn": True, "extPaperTexture": 75, "extGranulation": 55}),
        ("Pigment Pools", {"extPaintOn": True, "extPigmentPooling": 85, "extEdgeDarkening": 80,
                           "extSaturationBoost": 40}),
        ("Dry Brush", {"extPaintOn": True, "extDryBrush": 70, "lineStyle": 0, "whiteBoost": 35}),
        ("Brush Strokes", {"extStrokeOn": True, "extStrokeAmount": 80, "extStrokeScale": 20}),
        ("Boiling Lines", {"extStrokeOn": True, "extBoilAmount": 65, "extBoilRate": 10, "lineStyle": 2}),
        ("Inverted Lines", {"invertLines": True, "lineColor": "#f2e8d5", "paintMix": 60}),
        ("Lines Only View", {"view": 2, "lineIntensity": 120}),
        ("Soft Portrait", {"soften": 65, "cartoonLevels": 18, "lineThreshold": 55,
                           "lineOpacity": 45, "whiteBoost": 30}),
    ],
    ae_match="BCC3WaterColor",
    doc="https://borisfx.com/documentation/continuum/bcc-water-color/",
    notes="All documented controls in doc order; defaults unverified "
          "(tutorial values: Boost Contrast 10, Soften 2, Cartoon Mix 40, "
          "Levels 10, Line Threshold 6, Width 10, Soften 4, Paint Mix 90, "
          "White Boost 15 -- scales differ, not used as defaults).",
)

# ---------------------------------------------------------------- BCC Colorize
effect(
    "cx_missing", "colorize", 96,
    original=[
        E("inputChannel", "Input", ["Luma", "Red", "Green", "Blue", "Luma Inverse",
           "Red Inverse", "Green Inverse", "Blue Inverse", "PixelChooser"], 0),
        E("colorPreset", "Color Preset", ["Custom", "Sepia", "Thermal", "Rainbow",
           "Duotone Blue", "Duotone Red", "Night Vision", "Sunset"], 0),
        E("colorSpace", "Color Space", ["RGB", "HSL", "HSV"], 0),
        C("color1", "Color 1", "#0b0620"),
        B("color2On", "Color 2 On", True),
        C("color2", "Color 2", "#5b2a86", vis=vis("color2On", True)),
        B("color3On", "Color 3 On", True),
        C("color3", "Color 3", "#c93a5e", vis=vis("color3On", True)),
        B("color4On", "Color 4 On", True),
        C("color4", "Color 4", "#f08a3c", vis=vis("color4On", True)),
        B("color5On", "Color 5 On", True),
        C("color5", "Color 5", "#f7d154", vis=vis("color5On", True)),
        C("color6", "Color 6", "#fff6e0"),
        F("blackPoint", "Black Point", 0, -100, 100),
        F("whitePoint", "White Point", 100, 0, 200),
        F("squeeze", "Squeeze", 0, -100, 100),
        E("loopMode", "Loop Mode", ["Off", "Forward Loop", "Back and Forth Loop"], 0),
        F("loopCount", "Loop Count", 1, -8, 8, vis=vis("loopMode", [1, 2])),
        F("gradientOffset", "Gradient Offset", 0, -400, 400, vis=vis("loopMode", [1, 2])),
        F("colorEase", "Color Ease", 50, -100, 100),
        F("crossfadeEndColors", "Crossfade End Colors", 0, 0, 100, vis=vis("loopMode", [1, 2])),
        A("hslHue", "Hue", 0),
        F("hslSaturation", "Saturation", 0, -100, 100),
        F("hslLightness", "Lightness", 0, -100, 100),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
    ],
    ext=[
        B("extColorizeOn", "Ext: Colorize Detail"),
        F("extInputGamma", "Ext: Input Gamma", 100, 10, 400, vis=vis("extColorizeOn")),
        F("extInputContrast", "Ext: Input Contrast", 100, 0, 300, vis=vis("extColorizeOn")),
        F("extPreBlur", "Ext: Pre Blur (px)", 0, 0, 40, vis=vis("extColorizeOn")),
        E("extBlendModeC", "Ext: Blend Mode", BLEND, 0, vis=vis("extColorizeOn")),
        F("extBlendAmtC", "Ext: Blend Amount", 100, 0, 100, vis=vis("extColorizeOn")),
        F("extLumaPreserve", "Ext: Preserve Luma Detail", 30, 0, 100, vis=vis("extColorizeOn")),
        F("extPosterize", "Ext: Posterize Steps", 0, 0, 32, vis=vis("extColorizeOn")),
        F("extAnimateOffset", "Ext: Animate Offset (deg/s)", 0, -180, 180, vis=vis("extColorizeOn")),
        F("extDitherAmt", "Ext: Dither", 0, 0, 100, vis=vis("extColorizeOn")),
        B("extStopsOn", "Ext: Extra Stops"),
        C("extColor7", "Ext: Color 7", "#2ec4b6", vis=vis("extStopsOn")),
        F("extColor7Pos", "Ext: Color 7 Position", 85, 0, 100, vis=vis("extStopsOn")),
        C("extColor0", "Ext: Color 0", "#000000", vis=vis("extStopsOn")),
        F("extColor0Pos", "Ext: Color 0 Position", 8, 0, 100, vis=vis("extStopsOn")),
        F("extStopSoftness", "Ext: Stop Softness", 50, 0, 100, vis=vis("extStopsOn")),
    ],
    passes=[(None, None, r"""
vec3 apply_hsl(vec3 q_c) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + hslHue / 6.2831853);
    q_h.y = clamp(q_h.y * (1.0 + hslSaturation / 100.0), 0.0, 1.0);
    q_h.z = clamp(q_h.z * (1.0 + hslLightness / 100.0), 0.0, 1.0);
    return fx_hsv2rgb(q_h);
}
vec3 grad_color(float q_t) {
    vec3 q_cols[6];
    q_cols[0] = color1.rgb; q_cols[1] = color2.rgb; q_cols[2] = color3.rgb;
    q_cols[3] = color4.rgb; q_cols[4] = color5.rgb; q_cols[5] = color6.rgb;
    int q_preset = int(floor(colorPreset + 0.5));
    if (q_preset == 1) { q_cols[0] = vec3(0.04, 0.02, 0.01); q_cols[2] = vec3(0.35, 0.2, 0.1); q_cols[5] = vec3(0.98, 0.9, 0.75); }
    if (q_preset == 2) { q_cols[0] = vec3(0.0, 0.0, 0.25); q_cols[2] = vec3(0.0, 0.75, 0.3); q_cols[3] = vec3(1.0, 0.85, 0.0); q_cols[5] = vec3(1.0); }
    if (q_preset == 3) { q_cols[0] = vec3(0.35, 0.0, 0.6); q_cols[1] = vec3(0.0, 0.3, 1.0); q_cols[2] = vec3(0.0, 0.85, 0.3); q_cols[3] = vec3(1.0, 0.9, 0.0); q_cols[4] = vec3(1.0, 0.45, 0.0); q_cols[5] = vec3(1.0, 0.1, 0.1); }
    if (q_preset == 4) { q_cols[0] = vec3(0.01, 0.03, 0.1); q_cols[5] = vec3(0.75, 0.9, 1.0); }
    if (q_preset == 5) { q_cols[0] = vec3(0.08, 0.0, 0.02); q_cols[5] = vec3(1.0, 0.82, 0.7); }
    if (q_preset == 6) { q_cols[0] = vec3(0.0, 0.03, 0.0); q_cols[3] = vec3(0.1, 0.75, 0.15); q_cols[5] = vec3(0.85, 1.0, 0.85); }
    if (q_preset == 7) { q_cols[0] = vec3(0.05, 0.02, 0.18); q_cols[2] = vec3(0.85, 0.25, 0.35); q_cols[4] = vec3(1.0, 0.65, 0.25); q_cols[5] = vec3(1.0, 0.95, 0.8); }
    bool q_on[6];
    q_on[0] = true; q_on[1] = color2On > 0.5; q_on[2] = color3On > 0.5;
    q_on[3] = color4On > 0.5; q_on[4] = color5On > 0.5; q_on[5] = true;
    vec3 q_active[6];
    int q_count = 0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        if (q_on[q_i]) { q_active[q_count] = q_cols[q_i]; q_count++; }
    }
    float q_x = clamp(q_t, 0.0, 1.0) * float(q_count - 1);
    int q_idx = int(floor(q_x));
    float q_f = fract(q_x);
    float q_ease = colorEase / 100.0;
    q_f = mix(q_f, q_f * q_f * (3.0 - 2.0 * q_f), clamp(q_ease, 0.0, 1.0));
    if (q_ease < 0.0) q_f = mix(q_f, step(0.5, q_f), -q_ease * 0.8);
    vec3 q_a = q_active[q_idx];
    vec3 q_b = q_active[min(q_idx + 1, q_count - 1)];
    int q_space = int(floor(colorSpace + 0.5));
    vec3 q_out;
    if (q_space == 0) {
        q_out = mix(q_a, q_b, q_f);
    } else {
        vec3 q_ha = fx_rgb2hsv(max(q_a, vec3(0.0)));
        vec3 q_hb = fx_rgb2hsv(max(q_b, vec3(0.0)));
        float q_dh = q_hb.x - q_ha.x;
        if (q_dh > 0.5) q_dh -= 1.0;
        if (q_dh < -0.5) q_dh += 1.0;
        vec3 q_h = vec3(fract(q_ha.x + q_dh * q_f), mix(q_ha.y, q_hb.y, q_f),
                        mix(q_ha.z, q_hb.z, q_f));
        if (q_space == 1) q_h.z = clamp(q_h.z * (1.0 - q_h.y * 0.25), 0.0, 1.0);
        q_out = fx_hsv2rgb(q_h);
    }
    return apply_hsl(q_out);
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec4 q_in_src = src;
    if (extColorizeOn > 0.5 && extPreBlur > 0.5) {
        q_in_src = fx_straight(fx_blur_src(uv, extPreBlur, cx_taps()));
    }
    int q_in = int(floor(inputChannel + 0.5));
    float q_v = fx_luma(q_in_src.rgb);
    if (q_in == 1) q_v = q_in_src.r;
    if (q_in == 2) q_v = q_in_src.g;
    if (q_in == 3) q_v = q_in_src.b;
    if (q_in == 4) q_v = 1.0 - fx_luma(q_in_src.rgb);
    if (q_in == 5) q_v = 1.0 - q_in_src.r;
    if (q_in == 6) q_v = 1.0 - q_in_src.g;
    if (q_in == 7) q_v = 1.0 - q_in_src.b;
    if (q_in == 8) q_v = q_in_src.a;
    if (extColorizeOn > 0.5) {
        q_v = pow(clamp(q_v, 0.0, 1.0), 100.0 / max(extInputGamma, 1.0));
        q_v = clamp((q_v - 0.5) * extInputContrast / 100.0 + 0.5, 0.0, 1.0);
        if (extDitherAmt > 0.01) {
            q_v += (fx_hash(floor(fx_px(uv))) - 0.5) * extDitherAmt / 100.0 * 0.08;
        }
    }
    float q_lo = blackPoint / 100.0;
    float q_hi = max(whitePoint / 100.0, q_lo + 0.01);
    float q_t = clamp((q_v - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    q_t = clamp(q_t + squeeze / 100.0 * (q_t - 0.5) * 0.8, 0.0, 1.0);
    int q_loop = int(floor(loopMode + 0.5));
    if (q_loop > 0) {
        float q_off = gradientOffset / 100.0;
        if (extColorizeOn > 0.5) q_off += radians(extAnimateOffset) * t / 6.2831853;
        q_t = q_t * loopCount + q_off;
        if (q_loop == 1) q_t = fract(q_t);
        else q_t = abs(fract(q_t * 0.5) * 2.0 - 1.0);
        if (crossfadeEndColors > 0.01) {
            float q_edge = smoothstep(0.0, crossfadeEndColors / 200.0, min(q_t, 1.0 - q_t));
            q_t = mix(0.5, q_t, q_edge);
        }
    } else if (extColorizeOn > 0.5 && abs(extAnimateOffset) > 0.01) {
        q_t = fract(q_t + radians(extAnimateOffset) * t / 6.2831853);
    }
    if (extColorizeOn > 0.5 && extPosterize > 0.5) {
        q_t = floor(q_t * extPosterize) / max(extPosterize - 1.0, 1.0);
    }
    vec3 col = grad_color(q_t);
    if (extStopsOn > 0.5) {
        float q_soft = mix(0.01, 0.3, extStopSoftness / 100.0);
        float q_w7 = exp(-pow((q_t - extColor7Pos / 100.0) / q_soft, 2.0));
        float q_w0 = exp(-pow((q_t - extColor0Pos / 100.0) / q_soft, 2.0));
        col = mix(col, extColor7.rgb, clamp(q_w7, 0.0, 1.0) * 0.85);
        col = mix(col, extColor0.rgb, clamp(q_w0, 0.0, 1.0) * 0.85);
    }
    if (extColorizeOn > 0.5) {
        float q_detail = fx_luma(src.rgb) - fx_luma(col);
        col += q_detail * extLumaPreserve / 100.0;
        if (extBlendModeC > 0.5) {
            col = mix(col, fx_blend(src.rgb, col, extBlendModeC), extBlendAmtC / 100.0);
        }
    }
    vec4 outc = vec4(max(col, vec3(0.0)), src.a);
    outc = mix(outc, src, mixWithOriginal / 100.0);
    return fx_out(outc);
}
""")],
    presets=[
        ("Default", {}),
        ("Sepia Tone", {"colorPreset": 1}),
        ("Thermal Camera", {"colorPreset": 2, "extColorizeOn": True, "extPosterize": 24}),
        ("Rainbow Map", {"colorPreset": 3, "colorSpace": 2}),
        ("Blue Duotone", {"colorPreset": 4, "color2On": False, "color3On": False,
                          "color4On": False, "color5On": False}),
        ("Red Duotone", {"colorPreset": 5, "color2On": False, "color3On": False,
                         "color4On": False, "color5On": False}),
        ("Night Vision", {"colorPreset": 6, "extColorizeOn": True, "extDitherAmt": 40}),
        ("Sunset Gradient", {"colorPreset": 7, "hslSaturation": 20}),
        ("Looping Palette", {"loopMode": 1, "loopCount": 3, "gradientOffset": 25}),
        ("Back Forth Loop", {"loopMode": 2, "loopCount": 2, "colorEase": 80}),
        ("Hard Bands", {"colorEase": -85, "extColorizeOn": True, "extPosterize": 6}),
        ("Inverted Luma", {"inputChannel": 4, "colorPreset": 7}),
        ("Animated Cycle", {"extColorizeOn": True, "extAnimateOffset": 45, "loopMode": 1, "loopCount": 1}),
        ("Extra Stops", {"extStopsOn": True, "extColor7": "#2ec4b6", "extColor0": "#12041f"}),
    ],
    ae_match="BCC3Colorize",
    doc="https://borisfx.com/documentation/continuum/bcc-colorize/",
    notes="Input options + Gradient tool controls documented (BCC Gradient "
          "page); Color Preset option list unverified.",
)

# ----------------------------------------------------------------- BCC+ Frost
effect(
    "cx_missing", "frost", 320,
    original=[
        E("view", "View", ["Output", "Matte"], 0),
        F("detailSmoothing", "Detail Smoothing", 45, 0, 100),
        E("blend", "Blend", ["Add", "Screen"], 1),
        F("mistBrightness", "Brightness", 55, 0, 300),
        F("blurX", "Blur X", 45, 0, 300),
        F("blurY", "Blur Y", 45, 0, 300, vis=vis("blurGang", False)),
        B("blurGang", "Blur Gang", True),
        C("mistColor", "Color", "#ffffff"),
    ] + cc_params() + [
        F("mattePosition", "Position", 80, 0, 100),
        F("matteRange", "Range", 40, 0, 100),
        F("matteBlur", "Blur", 25, 0, 100),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ],
    ext=[
        B("extFrostOn", "Ext: Frost Detail"),
        F("extSkinSmoothRadius", "Ext: Skin Smooth Radius (px)", 14, 0, 60, vis=vis("extFrostOn")),
        F("extEdgeProtect", "Ext: Edge Protection", 65, 0, 100, vis=vis("extFrostOn")),
        F("extTextureRestore", "Ext: Texture Restore", 30, 0, 100, vis=vis("extFrostOn")),
        F("extMistSaturation", "Ext: Mist Saturation", 0, -100, 100, vis=vis("extFrostOn")),
        F("extMistWarmth", "Ext: Mist Warmth", 0, -100, 100, vis=vis("extFrostOn")),
        F("extHighlightSoft", "Ext: Highlight Softness", 50, 0, 100, vis=vis("extFrostOn")),
        F("extContrastReduce", "Ext: Contrast Reduction", 25, 0, 100, vis=vis("extFrostOn")),
        F("extShadowLift", "Ext: Shadow Lift", 15, 0, 100, vis=vis("extFrostOn")),
        B("extBeautyOn", "Ext: Beauty Finish"),
        F("extEyeSharpen", "Ext: Detail Sharpen", 0, 0, 100, vis=vis("extBeautyOn")),
        F("extTeethWhiten", "Ext: Highlight Whiten", 0, 0, 100, vis=vis("extBeautyOn")),
        F("extBlush", "Ext: Warm Blush", 0, 0, 100, vis=vis("extBeautyOn")),
        C("extBlushColor", "Ext: Blush Color", "#ff9e8a", vis=vis("extBeautyOn")),
        F("extGlowSkin", "Ext: Skin Glow", 25, 0, 100, vis=vis("extBeautyOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    float q_matte = cx_matte(uv);
    vec4 q_src = cx_src(uv);
    vec4 q_st = fx_straight(q_src);
    return vec4(q_st.rgb * q_matte * q_st.a, q_st.a);
}
"""), (None, {"fxa": "fxa"}, r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = cx_straight(uv);
    if (view > 0.5) {
        float q_m = cx_matte(uv);
        return fx_out(vec4(vec3(q_m), max(src.a, 0.001)));
    }
    float q_smooth_r = extFrostOn > 0.5 ? extSkinSmoothRadius
                                        : detailSmoothing * 0.35;
    vec4 q_blur_small = fx_blur_src(uv, max(q_smooth_r, 0.5), cx_taps());
    vec3 q_smooth = fx_straight(q_blur_small).rgb;
    float q_edge = length(vec2(dFdx(fx_luma(src.rgb)), dFdy(fx_luma(src.rgb))));
    float q_protect = extFrostOn > 0.5 ? extEdgeProtect / 100.0 : 0.65;
    float q_smooth_amt = detailSmoothing / 100.0
                         * (1.0 - clamp(q_edge * 14.0, 0.0, 1.0) * q_protect);
    vec3 q_base = mix(src.rgb, q_smooth, clamp(q_smooth_amt, 0.0, 1.0));
    if (extFrostOn > 0.5 && extTextureRestore > 0.01) {
        vec3 q_detail = src.rgb - q_smooth;
        q_base += q_detail * extTextureRestore / 100.0 * 0.6;
    }
    float q_by = blurGang > 0.5 ? blurX : blurY;
    float q_radius = (blurX + q_by) * 0.5;
    vec3 q_mist = fx_blur_tex(fxa, uv, q_radius, cx_taps()).rgb;
    float q_soft = extFrostOn > 0.5 ? mix(0.02, 0.7, extHighlightSoft / 100.0) : 0.3;
    q_mist *= smoothstep(0.0, q_soft, fx_luma(q_mist) + 0.001);
    q_mist = mix(q_mist, vec3(fx_luma(q_mist)) * mistColor.rgb * 1.7, 0.4);
    if (extFrostOn > 0.5) {
        q_mist = cx_sat(q_mist, 1.0 + extMistSaturation / 100.0);
        q_mist = cx_temp(q_mist, extMistWarmth / 100.0);
    }
    q_mist *= mistBrightness / 100.0;
    vec3 col = cx_colorcorrect(q_base);
    if (extFrostOn > 0.5) {
        col = mix(col, vec3(0.35) + (col - 0.35) * (1.0 - extContrastReduce / 100.0 * 0.5),
                  0.8);
        col += extShadowLift / 100.0 * 0.08 * smoothstep(0.4, 0.0, fx_luma(col));
    }
    col = blend < 0.5 ? col + q_mist : fx_blend(col, q_mist, 3.0);
    if (extBeautyOn > 0.5) {
        if (extEyeSharpen > 0.01) {
            vec3 q_detail = src.rgb - q_smooth;
            col += q_detail * extEyeSharpen / 100.0 * 0.9;
        }
        float q_hi = smoothstep(0.55, 0.95, fx_luma(col));
        col = mix(col, vec3(fx_luma(col)) * 1.12, q_hi * extTeethWhiten / 100.0 * 0.6);
        float q_skin = smoothstep(0.14, 0.03, abs(src.r - src.g * 1.32))
                       * smoothstep(0.06, 0.35, src.r);
        col = mix(col, col * extBlushColor.rgb * 1.5, q_skin * extBlush / 100.0 * 0.5);
        col += q_mist * extGlowSkin / 100.0 * q_skin;
    }
    vec4 outc = vec4(col, clamp(src.a + fx_luma(q_mist) * 0.3 * (1.0 - src.a), 0.0, 1.0));
    outc = mix(outc, src, mixWithOriginal / 100.0);
    outc = cx_quantize(outc, gpuRendering);
    return fx_out(outc);
}
""")],
    presets=[
        ("Default", {}),
        ("Soft Portrait", {"detailSmoothing": 65, "mistBrightness": 40, "blurX": 60, "mattePosition": 75}),
        ("Strong Mist", {"mistBrightness": 110, "blurX": 95, "mattePosition": 65, "blend": 0}),
        ("Subtle Polish", {"detailSmoothing": 30, "mistBrightness": 25, "mixWithOriginal": 30}),
        ("Warm Frost", {"mistColor": "#ffd9b0", "ccTemperature": 25, "mistBrightness": 65}),
        ("Cool Frost", {"mistColor": "#bcd8ff", "ccTemperature": -25, "mistBrightness": 60}),
        ("Beauty Retouch", {"extFrostOn": True, "extEdgeProtect": 85, "extTextureRestore": 45,
                            "extBeautyOn": True, "extEyeSharpen": 55, "detailSmoothing": 70}),
        ("Blush Glow", {"extBeautyOn": True, "extBlush": 65, "extGlowSkin": 60, "mistBrightness": 50}),
        ("Highlight Whiten", {"extBeautyOn": True, "extTeethWhiten": 70, "mattePosition": 85}),
        ("Low Contrast Dream", {"extFrostOn": True, "extContrastReduce": 70, "extShadowLift": 45,
                                "mistBrightness": 80, "blend": 1}),
        ("Matte View", {"view": 1, "mattePosition": 75, "matteRange": 35}),
        ("Add Blend Glow", {"blend": 0, "mistBrightness": 85, "blurX": 35}),
        ("Skin Texture Keep", {"detailSmoothing": 55, "extFrostOn": True, "extTextureRestore": 80}),
        ("Half Strength", {"mixWithOriginal": 50, "detailSmoothing": 50}),
    ],
    ae_match="BCCPlusFrost",
    doc="https://borisfx.com/documentation/continuum/bcc-frost/",
    notes="Detail/Mist/Color Correct/Matte groups documented; Mix/GPU tail "
          "assumed from BCC+ common pattern.",
    helpers="cc matte",
)

# ------------------------------------------------------------ BCC Magic Sharp
effect(
    "cx_missing", "magic-sharp", 128,
    original=[
        F("sharpenAmount", "Sharpen Amount", 60, 0, 300),
        F("sharpenThreshold", "Sharpen Threshold", 50, 0, 100),
        F("sharpenRadius", "Sharpen Radius", 50, 1, 200),
        F("edgeSensitivity", "Edge Sensitivity", 50, 0, 100),
        B("finePass", "Fine Pass", True),
        F("fineSharpen", "Fine Sharpen", 100, 0, 300, vis=vis("finePass", True)),
        B("smallPass", "Small Pass", True),
        F("smallSharpen", "Small Sharpen", 100, 0, 300, vis=vis("smallPass", True)),
        B("mediumPass", "Medium Pass", True),
        F("mediumSharpen", "Medium Sharpen", 80, 0, 300, vis=vis("mediumPass", True)),
        B("coarsePass", "Coarse Pass", False),
        F("coarseSharpen", "Coarse Sharpen", 60, 0, 300, vis=vis("coarsePass", True)),
        F("chanLuma", "Luma", 100, 0, 300),
        F("chanChroma", "Chroma", 60, 0, 300),
        F("chanRed", "Red", 100, 0, 300),
        F("chanGreen", "Green", 100, 0, 300),
        F("chanBlue", "Blue", 100, 0, 300),
        B("rangeOn", "High/Mid/Shad Sharpen On", False),
        E("rangePreview", "Range Preview", ["Off", "Highlights", "Midtones", "Shadows"], 0,
          vis=vis("rangeOn", True)),
        F("highlightThreshold", "Highlight Threshold", 80, 0, 100, vis=vis("rangeOn", True)),
        F("midtoneHighThreshold", "Midtone High Threshold", 65, 0, 100, vis=vis("rangeOn", True)),
        F("midtoneLowThreshold", "Midtone Low Threshold", 35, 0, 100, vis=vis("rangeOn", True)),
        F("shadowThreshold", "Shadow Threshold", 20, 0, 100, vis=vis("rangeOn", True)),
        F("rangeHighlight", "Highlight", 100, 0, 300, vis=vis("rangeOn", True)),
        F("rangeMidtone", "Midtone", 100, 0, 300, vis=vis("rangeOn", True)),
        F("rangeShadow", "Shadow", 60, 0, 300, vis=vis("rangeOn", True)),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ],
    ext=[
        B("extSharpOn", "Ext: Sharpen Detail"),
        F("extNoiseSuppress", "Ext: Noise Suppression", 30, 0, 100, vis=vis("extSharpOn")),
        F("extHaloSuppress", "Ext: Halo Suppression", 40, 0, 100, vis=vis("extSharpOn")),
        F("extClarity", "Ext: Clarity (Local Contrast)", 0, -100, 100, vis=vis("extSharpOn")),
        F("extTexture", "Ext: Texture", 0, -100, 100, vis=vis("extSharpOn")),
        F("extDehaze", "Ext: Dehaze", 0, 0, 100, vis=vis("extSharpOn")),
        F("extMicroContrast", "Ext: Micro Contrast", 20, 0, 100, vis=vis("extSharpOn")),
        F("extEdgeMaskBlur", "Ext: Edge Mask Blur (px)", 6, 0, 40, vis=vis("extSharpOn")),
        F("extOutputGamma", "Ext: Output Gamma", 100, 20, 300, vis=vis("extSharpOn")),
        B("extUpscaleOn", "Ext: Upscale Feel"),
        F("extDetailSynthesis", "Ext: Detail Synthesis", 0, 0, 100, vis=vis("extUpscaleOn")),
        F("extGrainAdd", "Ext: Add Grain", 0, 0, 100, vis=vis("extUpscaleOn")),
        F("extRingingControl", "Ext: Ringing Control", 50, 0, 100, vis=vis("extUpscaleOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    float q_r = sharpenRadius / 100.0;
    vec4 q_b1 = fx_blur_src(uv, max(1.5 * q_r, 0.5), 16);
    vec4 q_b2 = fx_blur_src(uv, max(4.0 * q_r, 0.5), 16);
    vec4 q_b3 = fx_blur_src(uv, max(10.0 * q_r, 0.5), 16);
    vec4 q_b4 = fx_blur_src(uv, max(24.0 * q_r, 0.5), 16);
    return vec4(fx_luma(fx_straight(q_b1).rgb), fx_luma(fx_straight(q_b2).rgb),
                fx_luma(fx_straight(q_b3).rgb), fx_luma(fx_straight(q_b4).rgb));
}
"""), (None, {"fxa": "fxa"}, r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = cx_straight(uv);
    float q_r = sharpenRadius / 100.0;
    vec3 q_b_fine = fx_straight(fx_blur_src(uv, max(1.5 * q_r, 0.5), 16)).rgb;
    vec3 q_b_small = fx_straight(fx_blur_src(uv, max(4.0 * q_r, 0.5), 16)).rgb;
    vec3 q_b_med = fx_straight(fx_blur_src(uv, max(10.0 * q_r, 0.5), 16)).rgb;
    vec3 q_b_coarse = fx_straight(fx_blur_src(uv, max(24.0 * q_r, 0.5), 16)).rgb;
    vec4 q_lumas = textureLod(fxa, uv, 0.0);
    float q_master = sharpenAmount / 100.0;
    vec3 q_detail = vec3(0.0);
    if (finePass > 0.5) q_detail += (src.rgb - q_b_fine) * fineSharpen / 100.0;
    if (smallPass > 0.5) q_detail += (q_b_fine - q_b_small) * smallSharpen / 100.0;
    if (mediumPass > 0.5) q_detail += (q_b_small - q_b_med) * mediumSharpen / 100.0;
    if (coarsePass > 0.5) q_detail += (q_b_med - q_b_coarse) * coarseSharpen / 100.0;
    float q_edge = length(q_detail);
    float q_thresh_gate = 1.0 - smoothstep(sharpenThreshold / 100.0 * 0.55,
                                           sharpenThreshold / 100.0 * 0.55 + 0.35, q_edge);
    float q_sens = smoothstep(0.0, mix(0.02, 0.22, 1.0 - edgeSensitivity / 100.0), q_edge);
    q_detail *= q_master * mix(0.35, 1.0, q_thresh_gate) * mix(0.4, 1.0, q_sens);
    float q_luma_detail = fx_luma(q_detail);
    vec3 q_chroma_detail = q_detail - vec3(q_luma_detail);
    q_detail = vec3(q_luma_detail) * chanLuma / 100.0
               + q_chroma_detail * chanChroma / 100.0;
    q_detail *= vec3(chanRed, chanGreen, chanBlue) / 100.0;
    float q_luma = fx_luma(src.rgb);
    if (rangeOn > 0.5) {
        float q_hi_w = smoothstep(midtoneHighThreshold / 100.0,
                                  highlightThreshold / 100.0 + 0.001, q_luma);
        float q_sh_w = 1.0 - smoothstep(shadowThreshold / 100.0,
                                        midtoneLowThreshold / 100.0 + 0.001, q_luma);
        float q_mid_w = clamp(1.0 - q_hi_w - q_sh_w, 0.0, 1.0);
        float q_range_amt = (q_hi_w * rangeHighlight + q_mid_w * rangeMidtone
                             + q_sh_w * rangeShadow) / 100.0;
        q_detail *= q_range_amt;
        int q_prev = int(floor(rangePreview + 0.5));
        if (q_prev > 0) {
            float q_w = q_prev == 1 ? q_hi_w : (q_prev == 2 ? q_mid_w : q_sh_w);
            vec3 q_ruby = vec3(0.55, 0.05, 0.12);
            return fx_out(vec4(mix(q_ruby, src.rgb, q_w), max(src.a, 0.001)));
        }
    }
    vec3 col = src.rgb + q_detail;
    if (extSharpOn > 0.5) {
        if (extNoiseSuppress > 0.01) {
            float q_noise_gate = smoothstep(0.0, 0.05, q_edge);
            col = mix(q_b_fine, col, mix(1.0, q_noise_gate, extNoiseSuppress / 100.0 * 0.7));
        }
        if (extHaloSuppress > 0.01) {
            col = clamp(col, min(src.rgb, q_b_med) - 0.06 * (1.0 - extHaloSuppress / 100.0),
                        max(src.rgb, q_b_med) + 0.06 * (1.0 - extHaloSuppress / 100.0));
        }
        col += (src.rgb - q_b_coarse) * extClarity / 100.0 * 0.8;
        col += (src.rgb - q_b_small) * extTexture / 100.0 * 0.6;
        col += (src.rgb - q_b_fine) * extMicroContrast / 100.0 * 0.5;
        if (extDehaze > 0.01) {
            float q_dark = min(min(col.r, col.g), col.b);
            col = (col - q_dark * extDehaze / 100.0 * 0.35)
                  / max(1.0 - extDehaze / 100.0 * 0.3, 0.2);
            col = cx_sat(col, 1.0 + extDehaze / 100.0 * 0.35);
        }
        if (extEdgeMaskBlur > 0.5) {
            vec3 q_masked = fx_straight(fx_blur_src(uv, extEdgeMaskBlur * 0.4, 12)).rgb;
            col = mix(col, q_masked + q_detail * 0.5, 0.18);
        }
        col = pow(max(col, vec3(0.0)), vec3(100.0 / max(extOutputGamma, 1.0)));
    }
    if (extUpscaleOn > 0.5) {
        if (extDetailSynthesis > 0.01) {
            float q_synth = fx_fbm(fx_px(uv) * 0.35, 3) - 0.5;
            col += q_synth * extDetailSynthesis / 100.0 * 0.08
                   * smoothstep(0.01, 0.12, q_edge);
        }
        if (extGrainAdd > 0.01) {
            col += (fx_hash(floor(fx_px(uv))) - 0.5) * extGrainAdd / 100.0 * 0.09;
        }
        if (extRingingControl > 0.01) {
            col = clamp(col, src.rgb - 0.22 * (1.0 - extRingingControl / 100.0) - 0.02,
                        src.rgb + 0.22 * (1.0 - extRingingControl / 100.0) + 0.02);
        }
    }
    vec4 outc = vec4(max(col, vec3(0.0)), src.a);
    outc = mix(outc, src, mixWithOriginal / 100.0);
    outc = cx_quantize(outc, gpuRendering);
    return fx_out(outc);
}
""")],
    presets=[
        ("Default", {}),
        ("Gentle Enhance", {"sharpenAmount": 35, "sharpenThreshold": 65, "edgeSensitivity": 35}),
        ("Strong Rescue", {"sharpenAmount": 130, "sharpenRadius": 80, "coarsePass": True}),
        ("Fine Detail Only", {"smallPass": False, "mediumPass": False, "fineSharpen": 160}),
        ("Coarse Clarity", {"finePass": False, "mediumSharpen": 150, "coarsePass": True, "coarseSharpen": 120}),
        ("Luma Only", {"chanChroma": 0, "chanRed": 100, "chanGreen": 100, "chanBlue": 100}),
        ("Chroma Detail", {"chanLuma": 40, "chanChroma": 160}),
        ("Shadow Safe", {"rangeOn": True, "rangeShadow": 25, "rangeHighlight": 120}),
        ("Highlight Guard", {"rangeOn": True, "rangeHighlight": 35, "sharpenThreshold": 35}),
        ("Range Preview Mid", {"rangeOn": True, "rangePreview": 2}),
        ("Noisy Footage", {"edgeSensitivity": 20, "extSharpOn": True, "extNoiseSuppress": 75,
                           "sharpenAmount": 75}),
        ("Clarity Punch", {"extSharpOn": True, "extClarity": 65, "extTexture": 40, "extDehaze": 35}),
        ("Upscale Feel", {"extUpscaleOn": True, "extDetailSynthesis": 60, "extGrainAdd": 35,
                          "sharpenAmount": 90}),
        ("Half Strength", {"mixWithOriginal": 50, "sharpenAmount": 80}),
    ],
    ae_match="BCCPlusMagicSharp",
    doc="https://borisfx.com/documentation/continuum/bcc-plus-magic-sharp/",
    notes="All documented groups; name kept 'BCC Magic Sharp'.",
)

# -------------------------------------------------------------------- BCC Rain
effect(
    "cx_missing", "rain", 256,
    original=[
        F("rainAmount", "Rain Amount", 55, 0, 200),
        A("rainAngle", "Rain Angle", 12),
        F("rainSpeed", "Rain Speed", 220, 0, 1000),
        F("rainDepth", "Rain Depth", 140, 0, 400),
        F("blur", "Blur", 0.8, 0, 10),
        B("compositeOnAlpha", "Composite on Alpha", False),
        P("panXY", "Pan XY", [0.5, 0.5]),
        L("compositeLayer", "Composite Layer"),
        F("compositeDepth", "Composite Depth", 100, 0, 400),
        F("randomSeed", "Random Seed", 42, 0, 999),
        C("dropColor", "Color", "#cfe4ff"),
        L("colorSourceLayer", "Color Source Layer"),
        F("dropSize", "Size", 60, 1, 300),
        F("dropOpacity", "Opacity", 65, 0, 100),
        F("brightnessVariance", "Brightness Variance", 50, 0, 100),
        E("dropShape", "Drop Shape", ["Line", "Streak"], 1),
        F("particleLifespan", "Particle Lifespan", 100, 1, 400),
        F("generationWidth", "Generation Width", 100, 10, 400),
        F("tileWidth", "Tile Width", 100, 10, 400),
        F("speedVariance", "Speed Variance", 40, 0, 100),
        F("directionVariance", "Direction Variance", 25, 0, 100),
        L("splashOnLayer", "Splash on Layer"),
        E("layerUseChannel", "Layer Use Channel", ["Alpha", "Luma", "Red", "Green", "Blue"], 0),
        E("pixelChooserInteraction", "Pixel Chooser Interaction",
          ["None", "Use PC Layer", "Use PC Layer Inverted",
           "Use PC Layer and Pixel Choice", "Use PC Layer Inverted and Pixel Choice"], 0),
        E("layerMode", "Layer Mode", ["Binary", "Gradient"], 0),
        A("splashAngle", "Splash Angle", 35),
        F("splashHeight", "Splash Height", 40, 0, 200),
        F("fallthruPercent", "Fallthru Percent", 10, 0, 100),
        I("fallthruMaximum", "Fallthru Maximum", 1, 0, 16),
        B("splashOnGround", "Splash on Ground", False),
        B("viewGround", "View Ground", False, vis=vis("splashOnGround", True)),
        F("groundHeight", "Ground Height", 85, 0, 100, vis=vis("splashOnGround", True)),
    ],
    ext=[
        B("extRainOn", "Ext: Rain Detail"),
        F("extLayers", "Ext: Depth Layers", 3, 1, 5, vis=vis("extRainOn")),
        F("extWindGust", "Ext: Wind Gust", 0, 0, 100, vis=vis("extRainOn")),
        F("extGustRate", "Ext: Gust Rate", 30, 0, 100, vis=vis("extRainOn")),
        F("extMistAmount", "Ext: Mist Amount", 20, 0, 100, vis=vis("extRainOn")),
        C("extMistColor", "Ext: Mist Color", "#aebfd0", vis=vis("extRainOn")),
        F("extWetLook", "Ext: Wet Look Darken", 15, 0, 100, vis=vis("extRainOn")),
        F("extSplashAmount", "Ext: Splash Amount", 40, 0, 100, vis=vis("extRainOn")),
        F("extSplashSize", "Ext: Splash Size (px)", 8, 1, 40, vis=vis("extRainOn")),
        F("extDropGlow", "Ext: Drop Glow", 25, 0, 100, vis=vis("extRainOn")),
        F("extBacklight", "Ext: Backlight", 30, 0, 100, vis=vis("extRainOn")),
        B("extLensOn", "Ext: Lens Drops"),
        F("extLensDrops", "Ext: Lens Drop Amount", 0, 0, 100, vis=vis("extLensOn")),
        F("extLensDropSize", "Ext: Lens Drop Size (px)", 18, 2, 80, vis=vis("extLensOn")),
        F("extLensRefraction", "Ext: Lens Refraction", 50, 0, 100, vis=vis("extLensOn")),
        F("extLensTrails", "Ext: Lens Trails", 30, 0, 100, vis=vis("extLensOn")),
    ],
    passes=[(None, None, r"""
float rain_layer(vec2 uv, float q_layer, float t) {
    float q_depth_f = 0.45 + q_layer * 0.38 * rainDepth / 140.0;
    float q_angle = rainAngle + (fx_hash1(q_layer * 7.0 + randomSeed) - 0.5)
                    * directionVariance / 100.0 * 0.35;
    if (extRainOn > 0.5) {
        q_angle += sin(t * extGustRate / 22.0 + q_layer) * extWindGust / 100.0 * 0.28;
    }
    vec2 q_dir = vec2(sin(q_angle), cos(q_angle));
    vec2 q_perp = vec2(q_dir.y, -q_dir.x);
    vec2 q_px = fx_px(uv - panXY + 0.5);
    float q_along = dot(q_px, q_dir);
    float q_across = dot(q_px, q_perp);
    float q_tile = max(tileWidth, 5.0) * q_depth_f;
    float q_gen = max(generationWidth, 5.0);
    float q_col = floor(q_across / (q_tile * 0.16) * (100.0 / q_gen));
    float q_col_x = (q_col + 0.5) * q_tile * 0.16 * q_gen / 100.0;
    float q_speed = rainSpeed * q_depth_f
                    * (1.0 + (fx_hash(vec2(q_col, q_layer + randomSeed)) - 0.5)
                       * speedVariance / 50.0);
    float q_cycle = max(particleLifespan * 4.0, 40.0);
    float q_fall = mod(q_along + t * q_speed
                       + fx_hash(vec2(q_col, q_layer * 3.0 + randomSeed)) * q_cycle,
                       q_cycle);
    float q_len = dropSize * q_depth_f * (0.7 + 0.6 * fx_hash(vec2(q_col, 9.0 + randomSeed)));
    float q_head = q_fall;
    float q_tail = q_fall - q_len;
    float q_in_streak = smoothstep(q_tail, q_head, 0.0) * step(0.0, q_head);
    float q_along_mask = smoothstep(-q_len, 0.0, -q_tail) * step(q_tail, 0.0)
                         * step(0.0, q_head);
    float q_dist_across = abs(q_across - q_col_x);
    float q_width = (dropShape > 0.5 ? 1.15 : 0.75) * q_depth_f + blur * 0.9;
    float q_drop = exp(-q_dist_across * q_dist_across / max(q_width * q_width, 0.05));
    float q_fade = clamp(q_head / max(q_len, 1.0), 0.0, 1.0);
    float q_density = step(fx_hash(vec2(q_col, q_layer * 13.0 + randomSeed)),
                           rainAmount / 130.0);
    float q_bright = 1.0 - brightnessVariance / 100.0
                     * fx_hash(vec2(q_col, 21.0 + randomSeed));
    float q_splash_cut = 1.0;
    if (splashOnGround > 0.5) {
        float q_ground_px = groundHeight / 100.0 * aurea.region.w;
        q_splash_cut = step(fx_px(uv).y, q_ground_px);
    }
    if (splashOnLayer_connected) {
        vec4 q_sl = fx_straight(textureLod(splashOnLayer, uv, 0.0));
        float q_sv = layerUseChannel < 0.5 ? q_sl.a
                     : (layerUseChannel < 1.5 ? fx_luma(q_sl.rgb)
                        : cx_chan(q_sl, layerUseChannel - 1.0));
        if (layerMode < 0.5) q_sv = step(0.5, q_sv);
        float q_fallthru = step(fallthruPercent / 100.0,
                                fx_hash(vec2(q_col, 31.0 + randomSeed)));
        float q_pc = pixelChooserInteraction > 0.5 ? q_sv : 0.0;
        q_splash_cut *= 1.0 - q_sv * q_fallthru
                        * clamp(float(fallthruMaximum) * 0.5 + 0.5, 0.0, 1.0)
                        * (0.5 + q_pc * 0.5);
    }
    return q_drop * q_along_mask * q_fade * q_density * q_bright * q_splash_cut;
}
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    vec4 q_bg = src;
    if (compositeLayer_connected) {
        vec2 q_bg_uv = (uv - 0.5) * (100.0 / max(compositeDepth, 1.0)) + 0.5;
        q_bg = fx_straight(textureLod(compositeLayer, q_bg_uv, 0.0));
    }
    if (compositeOnAlpha > 0.5 && !compositeLayer_connected) q_bg = vec4(0.0);
    vec3 q_drop_rgb = dropColor.rgb;
    if (colorSourceLayer_connected) {
        q_drop_rgb = fx_straight(textureLod(colorSourceLayer, uv, 0.0)).rgb;
    }
    float q_layers = extRainOn > 0.5 ? extLayers : 3.0;
    float q_rain = 0.0;
    for (int q_i = 0; q_i < 5; ++q_i) {
        if (float(q_i) >= q_layers) break;
        q_rain += rain_layer(uv, float(q_i), t) * (0.55 + 0.3 * float(q_i));
    }
    q_rain = clamp(q_rain, 0.0, 1.6) * dropOpacity / 100.0;
    vec3 col = q_bg.rgb;
    float q_back = extRainOn > 0.5 ? extBacklight / 100.0 : 0.3;
    vec3 q_rain_col = q_drop_rgb * (0.55 + q_back * fx_luma(q_bg.rgb) * 1.4);
    if (extRainOn > 0.5) {
        col *= 1.0 - extWetLook / 100.0 * 0.35;
        col = cx_sat(col, 1.0 - extWetLook / 100.0 * 0.25);
        float q_mist = fx_fbm(fx_px(uv) * 0.006 + vec2(t * 0.05, 0.0), 4);
        col = mix(col, extMistColor.rgb, q_mist * extMistAmount / 100.0 * 0.4);
        q_rain_col += vec3(extDropGlow / 100.0 * 0.25);
    }
    col = mix(col, q_rain_col, clamp(q_rain, 0.0, 1.0));
    float q_a = clamp(q_bg.a + q_rain * (1.0 - q_bg.a), 0.0, 1.0);
    if (extRainOn > 0.5 && extSplashAmount > 0.01) {
        float q_ground_y = splashOnGround > 0.5 ? groundHeight / 100.0 : 0.92;
        float q_band = exp(-abs(uv.y - q_ground_y) * 46.0);
        vec2 q_sp = vec2(fx_px(uv).x / max(extSplashSize, 1.0), floor(t * 14.0));
        float q_splash = step(0.86, fx_hash(vec2(floor(q_sp.x), q_sp.y)));
        float q_crown = q_band * q_splash * extSplashAmount / 100.0
                        * (0.4 + splashHeight / 100.0)
                        * (0.5 + abs(sin(splashAngle)) * 0.5);
        col += q_drop_rgb * q_crown * 0.8;
        q_a = clamp(q_a + q_crown * 0.5, 0.0, 1.0);
    }
    if (splashOnGround > 0.5 && viewGround > 0.5) {
        float q_gy = groundHeight / 100.0;
        float q_grid = step(0.96, fract(uv.x * 24.0)) + step(0.96, fract(uv.y * 24.0));
        float q_plane = smoothstep(q_gy, q_gy + 0.01, uv.y);
        col = mix(col, vec3(0.75, 0.25, 0.95), q_plane * clamp(q_grid, 0.0, 1.0) * 0.8);
        col = mix(col, vec3(1.0, 0.2, 0.9), (1.0 - smoothstep(0.0, 0.004, abs(uv.y - q_gy))) * 0.9);
        q_a = max(q_a, q_plane * 0.6);
    }
    if (extLensOn > 0.5 && extLensDrops > 0.01) {
        vec2 q_cell = fx_px(uv) / max(extLensDropSize, 2.0);
        vec2 q_id = floor(q_cell);
        vec2 q_center = q_id + 0.25 + 0.5 * fx_hash2(q_id + randomSeed);
        q_center.y += fract(t * 0.03 * (1.0 + extLensTrails / 40.0)
                            + fx_hash(q_id)) * extLensTrails / 100.0 * 2.0;
        float q_d = length((q_cell - q_center) * extLensDropSize);
        float q_drop_mask = smoothstep(extLensDropSize * 0.42, extLensDropSize * 0.30, q_d)
                            * step(fx_hash(q_id + 5.0), extLensDrops / 100.0);
        vec2 q_refract = normalize(q_cell - q_center + vec2(0.001))
                         * fx_uv(vec2(extLensRefraction * 0.12));
        vec3 q_refracted = cx_straight(uv - q_refract).rgb * 1.15;
        col = mix(col, q_refracted, q_drop_mask * 0.85);
        col += vec3(0.35) * pow(q_drop_mask, 3.0);
    }
    return fx_out(vec4(col, q_a));
}
""")],
    presets=[
        ("Default", {}),
        ("Light Drizzle", {"rainAmount": 22, "rainSpeed": 150, "dropSize": 38, "dropOpacity": 45}),
        ("Heavy Storm", {"rainAmount": 130, "rainSpeed": 340, "rainAngle": 24, "dropSize": 85}),
        ("Wind Blown", {"rainAngle": 38, "extRainOn": True, "extWindGust": 70, "extGustRate": 45}),
        ("Night Rain", {"dropColor": "#9fc4ff", "extRainOn": True, "extBacklight": 85,
                        "extDropGlow": 60, "extMistAmount": 45}),
        ("Mist And Wet", {"extRainOn": True, "extMistAmount": 70, "extWetLook": 55, "rainAmount": 70}),
        ("Ground Splashes", {"splashOnGround": True, "groundHeight": 88, "extRainOn": True,
                             "extSplashAmount": 85, "splashHeight": 80}),
        ("Lens Drops", {"extLensOn": True, "extLensDrops": 65, "extLensDropSize": 24,
                        "rainAmount": 35}),
        ("Alpha Rain", {"compositeOnAlpha": True, "rainAmount": 80, "dropOpacity": 85}),
        ("Deep Layers", {"rainDepth": 320, "extRainOn": True, "extLayers": 5, "rainAmount": 90}),
        ("Slow Cinematic", {"rainSpeed": 110, "dropSize": 95, "blur": 2.2, "dropOpacity": 55}),
        ("Line Drops", {"dropShape": 0, "blur": 0.2, "rainAmount": 85}),
        ("Golden Backlight", {"dropColor": "#ffd9a0", "extRainOn": True, "extBacklight": 95,
                              "rainAngle": -14}),
        ("View Ground Setup", {"splashOnGround": True, "viewGround": True, "groundHeight": 80}),
    ],
    ae_match="BCC3Rain",
    doc="https://borisfx.com/documentation/continuum/bcc-rain/",
    notes="Drop Shape / Layer Use Channel option lists unverified; Rain "
          "Amount/Angle/Speed/Depth/Blur/Pan XY/Random Seed labels confirmed "
          "in AE screenshots.",
)

# ------------------------------------------------------------------ BCC+ X-Ray
effect(
    "cx_missing", "x-ray", 96,
    original=[
        E("bwFilter", "Filter", ["Normal", "Red", "Green", "Blue", "Yellow", "Orange"], 0),
        F("brightness", "Brightness", 10, -100, 100),
        F("contrast", "Contrast", 25, -100, 100),
        F("gamma", "Gamma", 10, -100, 100),
        F("colorOpacity", "Opacity", 55, 0, 100),
        C("xrayColor", "Color", "#3d7bff"),
    ],
    ext=[
        B("extXrayOn", "Ext: X-Ray Detail"),
        F("extInvert", "Ext: Invert", 100, 0, 100, vis=vis("extXrayOn")),
        F("extBoneBoost", "Ext: Bone Boost", 45, 0, 100, vis=vis("extXrayOn")),
        F("extSoftTissue", "Ext: Soft Tissue", 40, 0, 100, vis=vis("extXrayOn")),
        F("extEdgeEnhance", "Ext: Edge Enhance", 35, 0, 100, vis=vis("extXrayOn")),
        F("extEdgeRadius", "Ext: Edge Radius (px)", 6, 0, 30, vis=vis("extXrayOn")),
        F("extGlowAmt", "Ext: X-Ray Glow", 30, 0, 100, vis=vis("extXrayOn")),
        F("extNoiseAmt", "Ext: Film Noise", 18, 0, 100, vis=vis("extXrayOn")),
        F("extScanlines", "Ext: Scanlines", 12, 0, 100, vis=vis("extXrayOn")),
        F("extVignetteAmt", "Ext: Vignette", 35, 0, 100, vis=vis("extXrayOn")),
        F("extLevelsBlack", "Ext: Input Black", 0, 0, 100, vis=vis("extXrayOn")),
        F("extLevelsWhite", "Ext: Input White", 100, 0, 100, vis=vis("extXrayOn")),
        F("extSolarize", "Ext: Solarize", 0, 0, 100, vis=vis("extXrayOn")),
        C("extBoneColor", "Ext: Bone Color", "#eaf4ff", vis=vis("extXrayOn")),
        F("extBoneColorAmt", "Ext: Bone Color Amount", 30, 0, 100, vis=vis("extXrayOn")),
        F("extCurve", "Ext: Density Curve", 50, 0, 100, vis=vis("extXrayOn")),
        F("extAlphaFromDensity", "Ext: Alpha From Density", 0, 0, 100, vis=vis("extXrayOn")),
        B("extPlateOn", "Ext: Plate / Frame"),
        C("extPlateColor", "Ext: Plate Color", "#0a1420", vis=vis("extPlateOn")),
        F("extPlateBorder", "Ext: Plate Border", 4, 0, 25, vis=vis("extPlateOn")),
        F("extCornerMarks", "Ext: Corner Marks", 50, 0, 100, vis=vis("extPlateOn")),
        F("extFlickerAmt", "Ext: Fluoroscope Flicker", 0, 0, 100, vis=vis("extPlateOn")),
        F("extDosePulse", "Ext: Dose Pulse", 0, 0, 100, vis=vis("extPlateOn")),
        F("extMixOriginalX", "Ext: Mix with Original", 0, 0, 100, vis=vis("extPlateOn")),
    ],
    passes=[(0.5, None, r"""
vec4 aurea_main(vec2 uv) {
    return fx_blur_src(uv, 10.0, cx_taps());
}
"""), (None, {"fxa": "fxa"}, r"""
vec4 aurea_main(vec2 uv) {
    float t = cx_time();
    vec4 src = cx_straight(uv);
    int q_f = int(floor(bwFilter + 0.5));
    vec3 q_w = vec3(0.2126, 0.7152, 0.0722);
    if (q_f == 1) q_w = vec3(0.75, 0.2, 0.05);
    if (q_f == 2) q_w = vec3(0.15, 0.75, 0.1);
    if (q_f == 3) q_w = vec3(0.1, 0.25, 0.65);
    if (q_f == 4) q_w = vec3(0.55, 0.5, 0.02);
    if (q_f == 5) q_w = vec3(0.7, 0.32, 0.02);
    float q_v = dot(src.rgb, q_w);
    float q_invert = extXrayOn > 0.5 ? extInvert / 100.0 : 1.0;
    q_v = mix(q_v, 1.0 - q_v, q_invert);
    if (extXrayOn > 0.5) {
        float q_lo = extLevelsBlack / 100.0;
        float q_hi = max(extLevelsWhite / 100.0, q_lo + 0.01);
        q_v = clamp((q_v - q_lo) / (q_hi - q_lo), 0.0, 1.0);
        float q_bone = smoothstep(0.55, 0.95, q_v);
        q_v = clamp(q_v + q_bone * extBoneBoost / 100.0 * 0.3, 0.0, 1.0);
        float q_soft = smoothstep(0.15, 0.6, q_v) * (1.0 - q_bone);
        q_v = clamp(q_v + q_soft * extSoftTissue / 100.0 * 0.12, 0.0, 1.0);
        if (extSolarize > 0.01) {
            float q_sol = q_v > 0.5 ? 1.0 - q_v : q_v;
            q_v = mix(q_v, q_sol * 1.6, extSolarize / 100.0);
        }
        if (extEdgeEnhance > 0.01) {
            vec4 q_blur = fx_blur_src(uv, max(extEdgeRadius, 0.5), 16);
            float q_blur_v = 1.0 - dot(fx_straight(q_blur).rgb, q_w);
            q_v = clamp(q_v + (q_v - q_blur_v) * extEdgeEnhance / 100.0 * 1.4, 0.0, 1.0);
        }
    }
    q_v = clamp(q_v * (1.0 + brightness / 100.0), 0.0, 1.4);
    q_v = (q_v - 0.5) * (1.0 + contrast / 100.0) + 0.5;
    q_v = pow(clamp(q_v, 0.0, 1.4), exp2(-gamma / 100.0));
    if (extXrayOn > 0.5) {
        q_v = pow(clamp(q_v, 0.0, 1.4), mix(1.6, 0.55, extCurve / 100.0));
    }
    vec3 col = mix(vec3(q_v), vec3(q_v) * xrayColor.rgb * 1.9, colorOpacity / 100.0);
    if (extXrayOn > 0.5 && extBoneColorAmt > 0.01) {
        float q_bone_w = smoothstep(0.6, 1.0, q_v);
        col = mix(col, extBoneColor.rgb * q_v * 1.25,
                  q_bone_w * extBoneColorAmt / 100.0);
    }
    if (extXrayOn > 0.5) {
        vec4 q_glow_src = textureLod(fxa, uv, 0.0);
        float q_glow_v = 1.0 - dot(fx_straight(q_glow_src).rgb, q_w);
        col += xrayColor.rgb * smoothstep(0.45, 1.0, q_glow_v)
               * extGlowAmt / 100.0 * 0.35;
        col += (fx_hash(floor(fx_px(uv) / 1.6) + floor(t * 12.0)) - 0.5)
               * extNoiseAmt / 100.0 * 0.16;
        col *= 1.0 - extScanlines / 100.0 * 0.3
               * (0.5 + 0.5 * sin(fx_px(uv).y * 3.14159));
        float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
        float q_d = length((uv - 0.5) * vec2(q_aspect, 1.0)) * 2.0;
        col *= 1.0 - smoothstep(0.5, 1.35, q_d) * extVignetteAmt / 100.0 * 0.8;
    }
    if (extPlateOn > 0.5) {
        float q_b = extPlateBorder / 100.0;
        float q_border = step(uv.x, q_b) + step(1.0 - q_b, uv.x)
                         + step(uv.y, q_b) + step(1.0 - q_b, uv.y);
        col = mix(col, extPlateColor.rgb, clamp(q_border, 0.0, 1.0));
        float q_corner = 0.0;
        vec2 q_c1 = abs(uv - vec2(0.06, 0.06));
        vec2 q_c2 = abs(uv - vec2(0.94, 0.94));
        q_corner = max(step(max(q_c1.x, q_c1.y), 0.035), step(max(q_c2.x, q_c2.y), 0.035));
        float q_ring = 1.0 - smoothstep(0.0, 0.006, abs(max(q_c1.x, q_c1.y) - 0.035));
        col = mix(col, vec3(0.85), q_ring * extCornerMarks / 100.0);
        col *= 1.0 + (fx_hash1(floor(t * 24.0)) - 0.5) * extFlickerAmt / 100.0 * 0.35;
        col *= 1.0 + sin(t * 6.2831853) * extDosePulse / 100.0 * 0.12;
        col = mix(col, src.rgb, extMixOriginalX / 100.0);
    }
    float q_alpha = src.a;
    if (extXrayOn > 0.5 && extAlphaFromDensity > 0.01) {
        q_alpha = mix(src.a, clamp(q_v, 0.0, 1.0), extAlphaFromDensity / 100.0);
    }
    return fx_out(vec4(max(col, vec3(0.0)), q_alpha));
}
""")],
    presets=[
        ("Default", {}),
        ("Classic Blue", {"colorOpacity": 70, "xrayColor": "#2e6bff", "contrast": 35}),
        ("Mono Plate", {"colorOpacity": 0, "contrast": 30, "brightness": 5}),
        ("Green Fluoroscope", {"xrayColor": "#37e08b", "colorOpacity": 65,
                               "extPlateOn": True, "extFlickerAmt": 40}),
        ("Bone Detail", {"extXrayOn": True, "extBoneBoost": 85, "extEdgeEnhance": 70, "contrast": 40}),
        ("Soft Tissue", {"extXrayOn": True, "extSoftTissue": 85, "extBoneBoost": 20, "contrast": 10}),
        ("Red Filter", {"bwFilter": 1, "xrayColor": "#ff5a4d", "colorOpacity": 50}),
        ("Yellow Filter", {"bwFilter": 4, "xrayColor": "#ffd24d", "colorOpacity": 45}),
        ("High Contrast Scan", {"contrast": 70, "gamma": -25, "extXrayOn": True, "extNoiseAmt": 35}),
        ("Solarized", {"extXrayOn": True, "extSolarize": 80, "xrayColor": "#b04dff"}),
        ("No Invert", {"extXrayOn": True, "extInvert": 0, "colorOpacity": 40}),
        ("Plate Frame", {"extPlateOn": True, "extPlateBorder": 7, "extCornerMarks": 90}),
        ("Dose Pulse Live", {"extPlateOn": True, "extDosePulse": 60, "extFlickerAmt": 25,
                             "xrayColor": "#4dd2ff"}),
        ("Faint Ghost", {"colorOpacity": 30, "brightness": 30, "contrast": -15,
                         "extPlateOn": True, "extMixOriginalX": 35}),
    ],
    ae_match="BCCPlusXRay",
    doc="https://ls--borisfx.netlify.app/documentation/continuum/bcc-x-ray/",
    notes="Only 6 documented original controls (Filter/Brightness/Contrast/"
          "Gamma/Color Opacity+Color, blue default documented).",
)


# ------------------------------------------------------------------- builder
RESERVED = set("""attribute const uniform varying buffer shared coherent volatile
restrict readonly writeonly atomic_uint layout centroid flat smooth noperspective
patch sample break continue do for while switch case default if else subroutine
in out inout float double int void bool true false invariant precise discard
return lowp mediump highp precision struct uint vec2 vec3 vec4 ivec2 ivec3 ivec4
uvec2 uvec3 uvec4 bvec2 bvec3 bvec4 dvec2 dvec3 dvec4 mat2 mat3 mat4 mat2x2
mat2x3 mat2x4 mat3x2 mat3x3 mat3x4 mat4x2 mat4x3 mat4x4 sampler2D sampler3D
samplerCube sampler2DShadow texture texture2D textureLod textureSize texelFetch
textureGrad textureOffset radians degrees sin cos tan asin acos atan sinh cosh
tanh asinh acosh atanh pow exp log exp2 log2 sqrt inversesqrt abs sign floor
trunc round roundEven ceil fract mod modf min max clamp mix step smoothstep
isnan isinf length distance dot cross normalize faceforward reflect refract
matrixCompMult outerProduct transpose determinant inverse lessThan lessThanEqual
greaterThan greaterThanEqual equal notEqual any all not dFdx dFdy fwidth fma
main uv v_uv o_color source time RENDERSIZE TIME TIMEDELTA FRAMEINDEX DATE
PASSINDEX floatBitsToInt floatBitsToUint intBitsToFloat uintBitsToFloat
packUnorm2x16 unpackUnorm2x16 bitfieldExtract bitCount findLSB findMSB frexp
ldexp color input output filter""".split())


def strip_meta(params):
    out = []
    for p in params:
        out.append({k: v for k, v in p.items() if not k.startswith("_")})
    return out


def build(eff):
    folder = ROOT / "claude-src" / eff["group"] / eff["slug"]
    old = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
    original = eff["original"]
    ext = eff["ext"] + shared_ext()
    params = original + ext
    # ---- asserts: structure
    assert 80 <= len(params) <= 160, (eff["slug"], len(params))
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), (eff["slug"], "duplicate ids")
    for p in params:
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,31}", p["id"]), p["id"]
        assert p["id"] not in RESERVED, p["id"]
        assert "__" not in p["id"] and not p["id"].startswith(("gl_", "aurea")), p["id"]
        assert len(p["label"]) <= 48, p["label"]
        if "visible_if" in p:
            assert p["visible_if"]["param"] in ids, (eff["slug"], p["id"], "vis ref")
        if p["type"] in ("float", "int", "angle"):
            assert p["min"] < p["max"] and p["min"] <= p["default"] <= p["max"], p
        if p["type"] == "enum":
            assert 0 <= p["default"] < len(p["options"]), p
    # extension toggles default off (neutral), sections gated
    for p in ext:
        if p["type"] == "bool" and p["label"].startswith("Ext:") and "visible_if" not in p:
            assert p["default"] is False, (eff["slug"], p["id"])
    # ---- passes: core passes + final wrap
    helpers = CORE_COMMON
    if "cc" in eff["helpers"]:
        helpers += CC_GLSL
    if "matte" in eff["helpers"]:
        helpers += MATTE_GLSL
    pass_defs = []
    shaders = []
    targets = ["fxa", "fxb", "fxc", "fxd"]
    for i, (scale, inputs, code) in enumerate(eff["passes"]):
        is_last_core = i == len(eff["passes"]) - 1
        pd = {"shader": f"pass{i + 1}.frag"}
        if inputs:
            pd["inputs"] = inputs
        if scale:
            pd["scale"] = scale
        if not is_last_core:
            pd["target"] = targets[i]
        else:
            pd["target"] = targets[i]
        pass_defs.append(pd)
        shaders.append(SHARED + helpers + code)
    wrap_inputs = {"fxa": targets[len(eff["passes"]) - 1]}
    pass_defs.append({"shader": f"pass{len(eff['passes']) + 1}.frag",
                      "inputs": wrap_inputs})
    shaders.append(SHARED + helpers + WRAP_GLSL)
    # ---- asserts: every param used in some shader
    all_glsl = "\n".join(shaders)
    for p in params:
        assert re.search(rf"\b{re.escape(p['id'])}\b", all_glsl), \
            (eff["slug"], "unused param", p["id"])
    # ---- presets: 14, non-empty, valid
    assert len(eff["presets"]) == 14, (eff["slug"], len(eff["presets"]))
    by_id = {p["id"]: p for p in params}
    defaults = {p["id"]: p["default"] for p in params if "default" in p}
    presets = []
    for name, overrides in eff["presets"]:
        assert overrides is not None
        s = dict(defaults) if name == "Default" else dict(overrides)
        assert s, (eff["slug"], name, "empty preset")
        for pid, val in s.items():
            assert pid in by_id, (eff["slug"], name, pid)
            p = by_id[pid]
            if p["type"] in ("float", "int", "angle"):
                assert isinstance(val, (int, float)) and p["min"] <= val <= p["max"], \
                    (eff["slug"], name, pid, val)
            if p["type"] == "enum":
                assert isinstance(val, int) and 0 <= val < len(p["options"]), \
                    (eff["slug"], name, pid, val)
            if p["type"] == "bool":
                assert isinstance(val, bool), (eff["slug"], name, pid)
            if p["type"] == "color":
                assert re.fullmatch(r"#[0-9a-fA-F]{6}", val), (eff["slug"], name, pid)
            if p["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (eff["slug"], name, pid)
        presets.append({"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                        "name": name, "set": s})
    assert presets[0]["name"] == "Default" and len(presets[0]["set"]) >= 60
    manifest = {
        "aureaPlugin": 3.1,
        "id": old["id"],
        "version": "3.0.0",
        "author": old.get("author", "aurea-plugins (independent implementation)"),
        "name": old["name"],
        "description": old["description"],
        "category": old["category"],
        "kind": "shader",
        "params": strip_meta(params),
        "presets": presets,
        "passes": pass_defs,
        "margin": eff["margin"],
    }
    assert len(manifest["category"]) <= 32
    for lang, text in manifest["description"].items():
        assert len(text) <= 512, (eff["slug"], lang, len(text))
    # ---- write (only this plugin's folder; drop stale pass files)
    for stale in folder.glob("pass*.frag"):
        stale.unlink()
    (folder / "plugin.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for pd, code in zip(pass_defs, shaders):
        (folder / pd["shader"]).write_text(code, encoding="utf-8")
    # ---- mapping entry
    def ae_guess(p):
        if p.get("_ae"):
            return p["_ae"]
        base = re.sub(r"[^A-Za-z0-9]", "", p["label"])
        return f"{eff['ae_match']}-{base}"
    mapping = {
        "pluginId": old["id"],
        "slug": f"{eff['group']}/{eff['slug']}",
        "name": old["name"]["en"],
        "aeMatchName": eff["ae_match"],
        "aeMatchNameVerified": False,
        "docSource": eff["doc"],
        "notes": eff["notes"],
        "originalParamCount": len(original),
        "totalParamCount": len(params),
        "params": [
            {"id": p["id"],
             "aeMatchName": ae_guess(p) if i < len(original) else None,
             "aeMatchNameVerified": False,
             "aeLabel": p["label"] if i < len(original) else None,
             "unit": p.get("_unit", ""),
             "scale": p.get("_scale", 1),
             "original": i < len(original)}
            for i, p in enumerate(params)
        ],
    }
    print(f"ok {eff['group']}/{eff['slug']}: {len(original)} original + "
          f"{len(ext)} ext = {len(params)} params, {len(presets)} presets, "
          f"{len(pass_defs)} passes")
    return mapping


def main():
    assert len(EFFECTS) == 14, len(EFFECTS)
    mappings = [build(eff) for eff in EFFECTS]
    out = ROOT / "docs" / "aep" / "continuum_g3.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "bundle": "BorisFX Continuum group 3 (V3 pass)",
        "generatedBy": "tools/batches/cx_v3_g3.py",
        "verified": False,
        "notes": ("AE matchNames (effect and param) are UNVERIFIED best "
                  "guesses following legacy BCC naming patterns; no AE "
                  "install was available to confirm. Original labels/order/"
                  "enum options follow borisfx.com Continuum docs per "
                  "plugin docSource. scale converts AUREA value to AE value "
                  "(ae = aurea * scale). Extension params have no AE "
                  "counterpart (aeMatchName null)."),
        "plugins": mappings,
    }
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({len(mappings)} plugins)")


if __name__ == "__main__":
    main()
