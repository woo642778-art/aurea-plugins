#!/usr/bin/env python3
"""Generator: Frischluft batch (12 effects) for AUREA.

Independent, from-scratch shader counterparts written for this repo.
Run: python3 tools/batches/frischluft.py  (from repo root or anywhere)
Writes plugins/<slug>/{plugin.json,passN.frag}; shared.glsl is prepended
to every pass per docs/PLUGIN_SPEC.md.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


# ---- param helpers -------------------------------------------------------
def F(i, label, d, lo, hi):
    return {"id": i, "type": "float", "label": label, "default": d, "min": lo, "max": hi}


def I(i, label, d, lo, hi):
    return {"id": i, "type": "int", "label": label, "default": d, "min": lo, "max": hi}


def B(i, label, d=False):
    return {"id": i, "type": "bool", "label": label, "default": d}


def E(i, label, options, d=0):
    return {"id": i, "type": "enum", "label": label, "options": options, "default": d}


def C(i, label, d):
    return {"id": i, "type": "color", "label": label, "default": d}


def P(i, label, d):
    return {"id": i, "type": "point", "label": label, "default": d}


def A(i, label, d=0):
    return {"id": i, "type": "angle", "label": label, "default": d, "min": -360, "max": 360}


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


BLEND_OPTS = ["Add", "Screen", "Normal", "Overlay", "Soft Light", "Lighten"]
QUALITY_OPTS = ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)", "Ultra (64 taps)"]
EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
BOKEH_OPTS = ["Disc", "Hexagon", "Octagon", "Square", "Triangle"]

# GLSL snippet: map BLEND_OPTS index -> fx_blend mode, saturation adjust.
OWN_COMMON = r"""
float own_blend_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 0) return 1.0;
    if (q_i == 1) return 3.0;
    if (q_i == 2) return 0.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    return 8.0;
}
vec3 own_sat(vec3 q_c, float q_amt) {
    float q_l = fx_luma(q_c);
    return max(mix(vec3(q_l), q_c, q_amt), vec3(0.0));
}
int own_taps(float q_quality) {
    int q_i = int(floor(q_quality + 0.5));
    if (q_i == 0) return 16;
    if (q_i == 1) return 32;
    if (q_i == 2) return 48;
    return 64;
}
"""

OWN_EDGE = r"""
vec2 own_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float own_inside(vec2 q_uv) {
    return step(0.0, q_uv.x) * step(q_uv.x, 1.0) * step(0.0, q_uv.y) * step(q_uv.y, 1.0);
}
"""

# Bokeh gather over the source. Shape: 0 disc 1 hex 2 octagon 3 square 4 triangle.
OWN_BOKEH = r"""
vec2 own_bokeh_off(int q_i, int q_taps, float q_shape, float q_rot) {
    float q_t = (float(q_i) + 0.5) / float(q_taps);
    float q_a = float(q_i) * 2.39996323 + q_rot;
    float q_r = sqrt(q_t);
    int q_s = int(floor(q_shape + 0.5));
    if (q_s > 0) {
        float q_sides = 6.0;
        if (q_s == 2) q_sides = 8.0;
        if (q_s == 3) q_sides = 4.0;
        if (q_s == 4) q_sides = 3.0;
        float q_sector = 6.2831853 / q_sides;
        float q_m = mod(q_a, q_sector) - q_sector * 0.5;
        q_r *= cos(q_sector * 0.5) / max(cos(q_m), 0.2);
    }
    return vec2(cos(q_a), sin(q_a)) * q_r;
}
vec4 own_bokeh(vec2 q_uv, float q_radius, int q_taps, float q_shape, float q_rot,
               float q_hi_boost, float q_hi_thresh, float q_gamma, float q_chroma,
               float q_aspect, float q_edge, float q_onion) {
    if (q_radius < 0.5) return fx_src(q_uv);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    float q_g = max(q_gamma, 0.2);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        vec2 q_off = own_bokeh_off(q_i, q_taps, q_shape, q_rot);
        float q_rn = clamp(length(q_off), 0.0, 1.0);
        q_off.x *= max(q_aspect, 0.05);
        vec4 q_c = fx_src(q_uv + fx_uv(q_off * q_radius));
        float q_l = fx_luma(q_c.rgb);
        float q_hi = smoothstep(q_hi_thresh, 1.0, q_l);
        float q_w = 1.0 + q_hi_boost * q_hi * q_hi;
        q_w *= 1.0 + q_edge * pow(q_rn, 3.0);
        q_w *= 1.0 + q_onion * 0.38 * sin(q_rn * 42.0) * smoothstep(0.15, 0.9, q_rn);
        vec3 q_rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(q_g));
        q_rgb *= 1.0 + q_chroma * (length(q_off) - 0.5) * vec3(1.0, 0.0, -1.0);
        q_sum += vec4(q_rgb, pow(max(q_c.a, 0.0), q_g)) * q_w;
        q_wsum += q_w;
    }
    vec4 q_avg = q_sum / max(q_wsum, 1e-5);
    return vec4(pow(max(q_avg.rgb, vec3(0.0)), vec3(1.0 / q_g)),
                pow(clamp(q_avg.a, 0.0, 1.0), 1.0 / q_g));
}
"""


# ---- common pro section (appended to every effect) -----------------------
# Colour grade, secondary bloom, grain, vignette, pulse animation and a
# master blend/mix against the original layer. Defaults are neutral, so
# each effect's own default look is unchanged; presets use the section.
COMMON_PARAMS = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 300),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 300),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 300),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade: Temperature (%)", 0, -100, 100),
    F("gradeTint", "Grade: Tint G-M (%)", 0, -100, 100),
    F("bloomAmount", "Finish Bloom (%)", 0, 0, 300),
    F("bloomRadius", "Finish Bloom Radius (px)", 36, 0, 300),
    F("bloomThreshold", "Finish Bloom Threshold (%)", 60, 0, 100),
    F("grainAmount", "Film Grain (%)", 0, 0, 100),
    F("grainSize", "Grain Size (px)", 1.5, 0.5, 8),
    B("grainAnimated", "Animated Grain", True),
    F("vignetteAmount", "Vignette (%)", 0, 0, 100),
    F("vignetteRadius", "Vignette Radius (%)", 68, 5, 150),
    F("vignetteSoftness", "Vignette Softness (%)", 45, 0, 100),
    F("pulseAmount", "Pulse Animation (%)", 0, 0, 100),
    F("pulseSpeed", "Pulse Speed (Hz)", 0.5, 0, 10),
    E("masterBlendMode", "Master Blend Mode",
      ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten",
       "Multiply"], 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

OWN_FINISH = r"""
float own_master_mode(float q_m) {
    int q_i = int(floor(q_m + 0.5));
    if (q_i == 1) return 1.0;
    if (q_i == 2) return 3.0;
    if (q_i == 3) return 4.0;
    if (q_i == 4) return 5.0;
    if (q_i == 5) return 8.0;
    if (q_i == 6) return 2.0;
    return 0.0;
}
vec4 own_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    if (bloomAmount > 0.5 && bloomRadius > 0.5) {
        float q_th = bloomThreshold * 0.01;
        vec4 q_b = fx_bright(fx_src(q_uv), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, bloomRadius) * 0.7071)), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, bloomRadius) * 0.7071)), q_th, 0.25);
        q_c.rgb += (q_b.rgb / 7.0) * (bloomAmount * 0.01);
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22,
                    1.0 - q_temp * 0.35);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = own_sat(q_c.rgb, gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c.rgb = fx_hsv2rgb(q_hsv);
    }
    if (pulseAmount > 0.5) {
        float q_p = sin(aurea.time.x * pulseSpeed * 6.2831853
                        + fx_hash1(seed) * 6.2831853);
        q_c.rgb *= 1.0 + q_p * (pulseAmount * 0.01) * 0.45;
    }
    if (vignetteAmount > 0.5) {
        vec2 q_ctr = q_uv - vec2(0.5);
        float q_d = length(q_ctr) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_soft = max(vignetteSoftness * 0.01, 0.01);
        float q_v = smoothstep(q_r, q_r + q_soft, q_d);
        q_c.rgb *= 1.0 - q_v * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        float q_frame = grainAnimated > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.25));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_frame * 7.1, seed));
        vec3 q_grain = vec3(q_g, mix(q_g, q_g2, 0.5), q_g2) - vec3(0.5);
        q_c.rgb += q_grain * (grainAmount * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)),
                              own_master_mode(masterBlendMode));
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) {
    return own_finish(own_effect_main(uv), uv);
}
"""


def preset(name, **kw):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return {"id": slug, "name": name, "set": kw}


def plug(slug, name, category, summary, params, presets, passes, margin):
    """passes: list of (scale, glsl_body). Targets/inputs wired automatically."""
    return dict(slug=slug, name=name, category=category, summary=summary,
                params=params + [dict(q) for q in COMMON_PARAMS],
                presets=presets, passes=passes, margin=margin)


PLUGINS = []

# ==========================================================================
# 1. FL Glow
# ==========================================================================
PLUGINS.append(plug(
    "fl-glow", "FL Glow", "Frischluft Glow",
    "High-quality photographic glow: soft threshold extraction, a large "
    "scaled blur, inner and outer glow, tint, saturation, falloff shaping "
    "and AE-style blend modes.",
    [
        F("threshold", "Threshold (%)", 55, 0, 100),
        F("thresholdSoftness", "Threshold Softness (%)", 35, 0, 100),
        F("radius", "Glow Radius (px)", 90, 0, 500),
        F("intensity", "Glow Intensity (%)", 120, 0, 400),
        F("innerIntensity", "Inner Glow (%)", 60, 0, 300),
        F("outerIntensity", "Outer Glow (%)", 80, 0, 300),
        F("outerSpread", "Outer Spread (px)", 60, 0, 400),
        F("coreIntensity", "Core Intensity (%)", 25, 0, 300),
        F("falloff", "Falloff", 2.2, 0.2, 8),
        C("tintColor", "Glow Tint", "#FFFFFF"),
        F("colorize", "Colorize (%)", 0, 0, 100),
        F("saturation", "Saturation (%)", 115, 0, 300),
        A("hueShift", "Hue Shift"),
        F("highlightClamp", "Highlight Clamp", 2.5, 0.1, 8),
        F("gammaExpand", "Highlight Gamma", 1.4, 0.5, 3),
        E("blendMode", "Blend Mode", BLEND_OPTS, 0),
        E("quality", "Quality", QUALITY_OPTS, 2),
        F("opacity", "Glow Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("glowOnly", "Glow Only (Show Glow)"),
        B("preserveHighlights", "Preserve Highlights", True),
        F("alphaBoost", "Alpha Boost (%)", 40, 0, 200),
        F("chromaSpread", "Chromatic Spread (%)", 0, 0, 100),
        E("thresholdMode", "Threshold Key", ["Luminance", "Brightest Channel",
           "Saturation Weighted"], 0),
        F("radiusAspect", "Glow Radius Aspect (%)", 100, 10, 400),
        A("glowAngle", "Glow Angle"),
        F("midIntensity", "Mid Glow (%)", 45, 0, 300),
        F("midSpread", "Mid Glow Spread (px)", 34, 0, 300),
        F("shadowGlow", "Glow in Shadows (%)", 0, 0, 100),
        F("flickerAmount", "Glow Flicker (%)", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 2, 0, 30),
        F("dirtAmount", "Lens Dirt in Glow (%)", 0, 0, 100),
        F("dirtScale", "Dirt Scale", 1.0, 0.1, 6),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Soft Portrait Glow", threshold=65, radius=140, intensity=80,
               saturation=100, falloff=3.0),
        preset("Neon Bloom", threshold=35, radius=70, intensity=220,
               saturation=180, colorize=35, tintColor="#7FD4FF"),
        preset("Warm Sunset Halation", threshold=50, radius=180, intensity=110,
               colorize=55, tintColor="#FF9A3C", blendMode=1),
        preset("Tight Sparkle Glow", threshold=78, radius=28, intensity=180,
               coreIntensity=90, falloff=1.4),
        preset("Dreamy Haze", threshold=25, radius=260, intensity=70,
               outerIntensity=140, outerSpread=160, blendMode=1),
        preset("Screen Print Glow", threshold=45, radius=55, intensity=140,
               blendMode=3, saturation=140),
        preset("Glow Only Matte", glowOnly=True, threshold=40, intensity=160),
        preset("Anamorphic Horizontal Glow", radiusAspect=32, glowAngle=90,
               radius=150, threshold=42, intensity=150, chromaSpread=40),
        preset("Saturated Colour Bloom", thresholdMode=2, threshold=30,
               saturation=210, radius=80, intensity=170, gradeSaturation=120),
        preset("Dirty Lens Night Glow", dirtAmount=70, dirtScale=1.6,
               threshold=38, radius=120, flickerAmount=18, flickerSpeed=7,
               grainAmount=14),
        preset("Shadow Lift Glow", shadowGlow=75, threshold=60, radius=100,
               intensity=95, blendMode=1, gradeBrightness=108),
        preset("Pulsing Stage Glow", pulseAmount=55, pulseSpeed=1.2,
               threshold=45, intensity=180, colorize=45, tintColor="#FF5CA8",
               bloomAmount=60),
        preset("Film Halation Glow", threshold=58, radius=65, colorize=70,
               tintColor="#FF7A33", grainAmount=22, grainSize=1.8,
               vignetteAmount=35, gradeTemperature=28),
    ],
    [
        (0.25, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int taps = own_taps(quality);
    float thresh = threshold * 0.01;
    float soft = max(thresholdSoftness * 0.01, 0.001);
    vec4 sum = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323 + fx_hash1(seed) * 6.2831853;
        float r = radius * sqrt(t);
        float w = exp(-falloff * t);
        vec2 off = vec2(cos(a), sin(a)) * r;
        off = fx_rot(vec2(off.x, off.y * (radiusAspect * 0.01)), glowAngle);
        vec4 c = fx_src(uv + fx_uv(off));
        c.rgb = min(c.rgb, vec3(highlightClamp));
        int tmode = int(floor(thresholdMode + 0.5));
        float key;
        if (tmode == 1) key = max(c.r, max(c.g, c.b));
        else if (tmode == 2) {
            vec3 hsv = fx_rgb2hsv(max(c.rgb, vec3(0.0)));
            key = fx_luma(c.rgb) * (0.3 + 0.7 * hsv.y);
        } else key = fx_luma(c.rgb);
        float effThresh = thresh * (1.0 - shadowGlow * 0.01 * 0.75);
        c *= smoothstep(effThresh, effThresh + soft, key);
        c.rgb = pow(max(c.rgb, vec3(0.0)), vec3(max(gammaExpand, 0.2)));
        sum += c * w;
        wsum += w;
    }
    vec4 g = sum / max(wsum, 1e-5);
    g.rgb = pow(max(g.rgb, vec3(0.0)), vec3(1.0 / max(gammaExpand, 0.2)));
    return g;
}
"""),
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 base = fx_straight(src);
    vec4 inner = textureLod(fxa, uv, 0.0);
    vec4 outer = vec4(0.0);
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        outer += textureLod(fxa, uv + fx_uv(vec2(cos(a), sin(a)) * outerSpread), 0.0);
    }
    outer /= 8.0;
    vec4 mid = vec4(0.0);
    for (int i = 0; i < 4; ++i) {
        float a = float(i) * 1.5707963 + 0.78539816;
        mid += textureLod(fxa, uv + fx_uv(vec2(cos(a), sin(a)) * midSpread), 0.0);
    }
    mid /= 4.0;
    vec3 glow = inner.rgb * (innerIntensity * 0.01)
              + mid.rgb * (midIntensity * 0.01)
              + outer.rgb * (outerIntensity * 0.01);
    float glowA = clamp(inner.a * (innerIntensity * 0.01)
                      + mid.a * (midIntensity * 0.01)
                      + outer.a * (outerIntensity * 0.01), 0.0, 1.0);
    vec4 core = fx_bright(src, threshold * 0.01,
                          max(thresholdSoftness * 0.01, 0.001));
    glow += core.rgb * (coreIntensity * 0.01);
    glow *= intensity * 0.01;
    glow *= 1.0 + (flickerAmount * 0.01) * 0.5
        * sin(aurea.time.x * flickerSpeed * 6.2831853 + fx_hash1(seed) * 6.2831853);
    if (dirtAmount > 0.5) {
        float dirt = fx_fbm(fx_px(uv) * 0.008 * dirtScale + seed, 4);
        float specks = smoothstep(0.62, 0.92,
            fx_noise(fx_px(uv) * 0.05 * dirtScale + seed * 1.7));
        glow *= max(0.15, 1.0 + (dirt - 0.5) * (dirtAmount * 0.01) * 1.7
                    - specks * (dirtAmount * 0.01) * 0.55);
    }
    glow = own_sat(glow, saturation * 0.01);
    vec3 hsv = fx_rgb2hsv(max(glow, vec3(0.0)));
    hsv.x = fract(hsv.x + hueShift / 6.2831853);
    glow = fx_hsv2rgb(hsv) * step(0.001, fx_luma(glow)) + glow * (1.0 - step(0.001, fx_luma(glow)));
    vec3 tinted = glow * tintColor.rgb * 1.6;
    glow = mix(glow, tinted, colorize * 0.01);
    float chroma = chromaSpread * 0.01;
    glow *= vec3(1.0 + chroma * 0.4, 1.0, 1.0 - chroma * 0.4);
    if (glowOnly > 0.5) {
        float a = clamp(glowA * (opacity * 0.01) * (1.0 + alphaBoost * 0.01), 0.0, 1.0);
        return fx_out(vec4(glow, a));
    }
    vec3 top = base.rgb + glow;
    vec3 blended = fx_blend(base.rgb, top, own_blend_mode(blendMode));
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, blended, k);
    if (preserveHighlights > 0.5) {
        col = max(col, min(base.rgb, vec3(1.0)) * step(0.9, fx_luma(base.rgb)));
    }
    float a = clamp(max(src.a, glowA * k * (1.0 + alphaBoost * 0.01)), 0.0, 1.0);
    return fx_out(vec4(col, a));
}
"""),
    ],
    margin=512,
))

# ==========================================================================
# 2. Flair
# ==========================================================================
PLUGINS.append(plug(
    "flair", "Flair", "Frischluft Lens",
    "Photographic lens flare with a bright core, iris shape, halo ring, "
    "ghost reflections along the optical axis, anamorphic streaks, "
    "chromatic fringing and occlusion by the layer alpha.",
    [
        P("lightPos", "Light Position", [0.72, 0.28]),
        F("intensity", "Intensity (%)", 110, 0, 400),
        F("coreSize", "Core Size (px)", 55, 1, 600),
        F("coreIntensity", "Core Intensity (%)", 160, 0, 500),
        I("irisBlades", "Iris Blades", 6, 0, 16),
        A("irisRotation", "Iris Rotation"),
        F("haloRadius", "Halo Radius (px)", 180, 0, 1200),
        F("haloIntensity", "Halo Intensity (%)", 45, 0, 300),
        F("haloWidth", "Halo Width (px)", 26, 1, 300),
        I("ghostCount", "Ghost Count", 7, 0, 16),
        F("ghostSpacing", "Ghost Spacing (%)", 32, 0, 200),
        F("ghostSize", "Ghost Size (px)", 70, 1, 600),
        F("ghostIntensity", "Ghost Intensity (%)", 55, 0, 300),
        F("ghostRing", "Ghost Ring (%)", 45, 0, 100),
        I("streakCount", "Streak Count", 2, 0, 6),
        F("streakLength", "Streak Length (px)", 420, 0, 2000),
        F("streakThickness", "Streak Thickness (px)", 3, 0.2, 60),
        F("streakIntensity", "Streak Intensity (%)", 70, 0, 300),
        A("streakAngle", "Streak Angle", 90),
        F("chromatic", "Chromatic Aberration (%)", 35, 0, 200),
        C("coreColor", "Core Colour", "#FFF3D6"),
        C("ghostColor", "Ghost Colour", "#7FB2FF"),
        C("haloColor", "Halo Colour", "#FFB37F"),
        F("occlusion", "Occlusion by Layer (%)", 35, 0, 100),
        F("flicker", "Flicker (%)", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 2, 0, 30),
        E("blendMode", "Blend Mode", BLEND_OPTS, 0),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("flareOnly", "Flare Only (Show Flare)"),
        F("coreAspect", "Core Aspect (%)", 100, 15, 400),
        F("ghostHueSpread", "Ghost Hue Spread (deg)", 24, -180, 180),
        F("ghostFalloff", "Ghost Size Falloff (%)", 6, -20, 80),
        F("ghostAxisOffset", "Ghost Axis Offset (%)", 0, -100, 200),
        F("ghostSoftness", "Ghost Softness (%)", 55, 0, 100),
        F("secondaryHalo", "Secondary Halo (%)", 22, 0, 300),
        F("secondaryHaloRadius", "Secondary Halo Radius (%)", 165, 20, 400),
        F("streakGlow", "Streak Glow (%)", 40, 0, 300),
        F("dirtAmount", "Lens Dirt (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Anamorphic Cinema", streakCount=1, streakLength=900,
               streakThickness=2, coreColor="#D6ECFF", ghostColor="#5FA8FF",
               ghostCount=3, haloIntensity=20),
        preset("Sun Through Trees", lightPos=[0.25, 0.2], intensity=150,
               coreSize=90, ghostCount=9, occlusion=70),
        preset("Subtle Window Light", intensity=55, coreSize=140,
               ghostIntensity=25, streakIntensity=25, haloIntensity=30),
        preset("Sci-Fi Blue Flare", coreColor="#BFE6FF", ghostColor="#4D7DFF",
               haloColor="#7FF2FF", chromatic=70, irisBlades=8),
        preset("Warm Vintage Flare", coreColor="#FFE3B0", ghostColor="#FF9A5C",
               haloColor="#FF6B4A", ghostRing=75, streakCount=4),
        preset("Star Burst", streakCount=6, streakLength=650,
               streakThickness=1.5, coreSize=30, coreIntensity=240),
        preset("Flare Only Element", flareOnly=True, intensity=140),
        preset("Rainbow Ghost Chain", ghostCount=12, ghostHueSpread=95,
               ghostSpacing=26, ghostRing=70, chromatic=80, dirtAmount=25),
        preset("Anamorphic Oval Core", coreAspect=260, streakCount=1,
               streakLength=1100, streakGlow=90, coreColor="#D6ECFF",
               ghostCount=2),
        preset("Dirty Vintage Lens", dirtAmount=75, ghostSoftness=85,
               haloIntensity=70, secondaryHalo=55, grainAmount=18,
               gradeTemperature=22),
        preset("Double Halo Eclipse", haloRadius=240, haloWidth=14,
               secondaryHalo=95, secondaryHaloRadius=145, coreSize=36,
               ghostCount=4),
        preset("Breathing Concert Flare", pulseAmount=48, pulseSpeed=0.8,
               flicker=22, flickerSpeed=5, intensity=155, streakCount=4,
               bloomAmount=70),
        preset("Minimal Ghost Optics", ghostCount=5, ghostSoftness=20,
               ghostRing=90, ghostHueSpread=-60, coreIntensity=90,
               opacity=85),
    ],
    [
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 base = fx_straight(src);
    vec2 px = fx_px(uv);
    vec2 lightPx = fx_px(lightPos);
    vec2 centrePx = aurea.region.zw * 0.5;
    vec2 d = px - lightPx;
    float dist = length(d);
    float flick = 1.0 + (flicker * 0.01) * 0.5
        * sin(aurea.time.x * flickerSpeed * 6.2831853 + fx_hash1(seed) * 6.2831853);
    float occA = fx_src(lightPos).a;
    occA += fx_src(lightPos + fx_uv(vec2(coreSize * 0.5, 0.0))).a;
    occA += fx_src(lightPos - fx_uv(vec2(coreSize * 0.5, 0.0))).a;
    occA += fx_src(lightPos + fx_uv(vec2(0.0, coreSize * 0.5))).a;
    occA += fx_src(lightPos - fx_uv(vec2(0.0, coreSize * 0.5))).a;
    occA /= 5.0;
    float atten = flick * (1.0 - occA * occlusion * 0.01 * 0.85);
    vec3 flare = vec3(0.0);
    float ang = atan(d.y, d.x);
    float iris = 1.0;
    if (irisBlades > 2.5) {
        iris = 0.82 + 0.18 * cos(irisBlades * ang + irisRotation);
    }
    float coreDist = length(vec2(d.x / max(coreAspect * 0.01, 0.05), d.y));
    float core = exp(-coreDist * coreDist / max(coreSize * coreSize * iris, 1.0));
    core += 0.35 * exp(-coreDist / max(coreSize * 2.2, 1.0));
    flare += coreColor.rgb * core * (coreIntensity * 0.01);
    float haloD = dist - haloRadius;
    float halo = exp(-haloD * haloD / max(haloWidth * haloWidth, 1.0));
    float chromaH = chromatic * 0.01;
    flare += haloColor.rgb * halo * (haloIntensity * 0.01)
           * vec3(1.0 + chromaH * 0.3, 1.0, 1.0 - chromaH * 0.3);
    float halo2D = dist - haloRadius * (secondaryHaloRadius * 0.01);
    float halo2 = exp(-halo2D * halo2D / max(haloWidth * haloWidth * 3.2, 1.0));
    flare += ghostColor.rgb * halo2 * (secondaryHalo * 0.01);
    vec2 axis = centrePx - lightPx;
    int ghosts = int(floor(ghostCount + 0.5));
    for (int i = 0; i < 16; ++i) {
        if (i >= ghosts) break;
        float fi = float(i) + 1.0;
        float h = fx_hash1(seed + fi * 17.31);
        vec2 gp = lightPx + axis * ((ghostSpacing * 0.01) * fi * 0.55
                  + ghostAxisOffset * 0.01);
        float gr = ghostSize * (0.45 + h * 1.1)
                 * (1.0 + fi * ghostFalloff * 0.01);
        float gd = length(px - gp);
        float softPow = mix(2.4, 0.5, ghostSoftness * 0.01);
        float disc = pow(exp(-gd * gd / max(gr * gr, 1.0)), softPow);
        float ringD = gd - gr * 0.8;
        float ringW = gr * gr * (0.015 + ghostSoftness * 0.0016);
        float ring = exp(-ringD * ringD / max(ringW, 1.0));
        float shape = mix(disc, ring, ghostRing * 0.01);
        vec3 gc = mix(ghostColor.rgb, haloColor.rgb, step(0.5, fract(fi * 0.5)));
        vec3 ghsv = fx_rgb2hsv(max(gc, vec3(0.0)));
        ghsv.x = fract(ghsv.x + (fi - 1.0) * ghostHueSpread / 360.0);
        gc = fx_hsv2rgb(ghsv);
        gc *= vec3(1.0 + chromaH * (h - 0.5), 1.0, 1.0 - chromaH * (h - 0.5));
        flare += gc * shape * (ghostIntensity * 0.01) / (1.0 + fi * 0.35);
    }
    int streaks = int(floor(streakCount + 0.5));
    for (int i = 0; i < 6; ++i) {
        if (i >= streaks) break;
        float sa = streakAngle + float(i) * 3.14159265 / max(float(streaks), 1.0);
        vec2 sd = vec2(sin(sa), -cos(sa));
        float along = dot(d, sd);
        float across = dot(d, vec2(-sd.y, sd.x));
        float s = exp(-abs(across) / max(streakThickness, 0.1))
                * exp(-abs(along) / max(streakLength, 1.0));
        float sGlow = exp(-abs(across) / max(streakThickness * 7.0, 1.0))
                * exp(-abs(along) / max(streakLength * 0.8, 1.0));
        flare += mix(coreColor.rgb, ghostColor.rgb, 0.35)
               * (s * (streakIntensity * 0.01)
                  + sGlow * (streakGlow * 0.01) * 0.4);
    }
    if (dirtAmount > 0.5) {
        float dirt = fx_fbm(px * 0.006 + seed, 4);
        float specks = smoothstep(0.6, 0.92, fx_noise(px * 0.045 + seed * 1.3));
        flare *= max(0.1, 1.0 + (dirt - 0.5) * (dirtAmount * 0.01) * 1.8
                     - specks * (dirtAmount * 0.01) * 0.5)
               + specks * (dirtAmount * 0.01) * 0.12;
    }
    flare *= (intensity * 0.01) * atten;
    if (flareOnly > 0.5) {
        float a = clamp(fx_luma(flare) * (opacity * 0.01), 0.0, 1.0);
        return fx_out(vec4(flare, a));
    }
    vec3 blended = fx_blend(base.rgb, base.rgb + flare, own_blend_mode(blendMode));
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, blended, k);
    float a = clamp(max(src.a, fx_luma(flare) * k), 0.0, 1.0);
    return fx_out(vec4(col, a));
}
"""),
    ],
    margin=640,
))

# ==========================================================================
# 3. Lenscare
# ==========================================================================
_DEPTH_GLSL = r"""
float own_depth(vec2 q_uv) {
    float q_v;
    int q_src = int(floor(depthSource + 0.5));
    if (q_src == 1 && depthMap_connected) {
        vec4 q_m = textureLod(depthMap, q_uv, 0.0);
        int q_ch = int(floor(depthChannel + 0.5));
        if (q_ch == 0) q_v = q_m.r;
        else if (q_ch == 1) q_v = q_m.g;
        else if (q_ch == 2) q_v = q_m.b;
        else if (q_ch == 3) q_v = q_m.a;
        else q_v = fx_luma(q_m.rgb);
    } else if (q_src == 2) {
        vec2 q_d = fx_px(q_uv) - fx_px(radialCentre);
        float q_maxd = max(length(aurea.region.zw) * 0.5, 1.0);
        q_v = 1.0 - clamp(length(q_d) / (q_maxd * max(radialFalloff, 0.05)), 0.0, 1.0);
    } else {
        vec4 q_s = fx_straight(fx_src(q_uv));
        q_v = fx_luma(q_s.rgb) * q_s.a;
    }
    q_v = pow(clamp(q_v, 0.0, 1.0), max(depthGamma, 0.05));
    if (invertDepth > 0.5) q_v = 1.0 - q_v;
    q_v = clamp((q_v - 0.5) * (depthContrast * 0.01) + 0.5
                + depthOffset * 0.01, 0.0, 1.0);
    return q_v;
}
float own_depth_soft(vec2 q_uv) {
    if (depthSoftness < 0.5) return own_depth(q_uv);
    float q_s = own_depth(q_uv);
    q_s += own_depth(q_uv + fx_uv(vec2(depthSoftness, 0.0)));
    q_s += own_depth(q_uv - fx_uv(vec2(depthSoftness, 0.0)));
    q_s += own_depth(q_uv + fx_uv(vec2(0.0, depthSoftness)));
    q_s += own_depth(q_uv - fx_uv(vec2(0.0, depthSoftness)));
    return q_s / 5.0;
}
"""

PLUGINS.append(plug(
    "lenscare", "Lenscare", "Frischluft Blur",
    "Depth-of-field blur with shaped bokeh: focus distance and range, "
    "depth from luminance, a depth layer or a radial falloff, highlight "
    "boost for bright bokeh discs and foreground/background balance.",
    [
        E("depthSource", "Depth Source", ["Luminance", "Depth Layer", "Radial"], 0),
        L("depthMap", "Depth Layer"),
        E("depthChannel", "Depth Channel", ["Red", "Green", "Blue", "Alpha", "Luminance"], 4),
        B("invertDepth", "Invert Depth"),
        F("focusDistance", "Focus Distance (%)", 55, 0, 100),
        F("focusRange", "Focus Range (%)", 18, 0.5, 100),
        F("blurRadius", "Blur Radius (px)", 42, 0, 300),
        E("bokehShape", "Bokeh Shape", BOKEH_OPTS, 0),
        A("bokehRotation", "Bokeh Rotation"),
        F("highlightBoost", "Highlight Boost (%)", 90, 0, 400),
        F("highlightThreshold", "Highlight Threshold (%)", 60, 0, 100),
        F("foregroundBalance", "Foreground Balance (%)", 100, 0, 300),
        F("backgroundBalance", "Background Balance (%)", 100, 0, 300),
        F("maxBlurMix", "Max Blur Mix (%)", 100, 0, 100),
        F("transitionSoftness", "Transition Softness (%)", 45, 0, 100),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 4),
        F("depthSoftness", "Depth Softness (px)", 6, 0, 100),
        P("radialCentre", "Radial Centre", [0.5, 0.5]),
        F("radialFalloff", "Radial Falloff", 1.0, 0.1, 4),
        F("gammaExpand", "Bokeh Gamma", 1.7, 0.5, 3.5),
        F("chromaticFringe", "Chromatic Fringe (px)", 1.5, 0, 30),
        F("saturation", "Saturation (%)", 105, 0, 300),
        E("quality", "Quality", QUALITY_OPTS, 2),
        B("viewDepth", "View Depth Map"),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("protectAlpha", "Protect Alpha Edges", True),
        F("apertureAspect", "Aperture Aspect (%)", 100, 20, 300),
        F("bokehEdgeBright", "Bokeh Edge Brightness (%)", 25, 0, 200),
        F("onionRing", "Onion Ring Bokeh (%)", 0, 0, 100),
        F("focusBreathing", "Focus Breathing (%)", 0, 0, 100),
        F("breathingSpeed", "Breathing Speed (Hz)", 0.3, 0, 5),
        F("depthContrast", "Depth Contrast (%)", 100, 20, 300),
        F("depthOffset", "Depth Offset (%)", 0, -50, 50),
        F("cocGamma", "Blur Curve Gamma", 1.0, 0.3, 3),
        C("bokehTint", "Bokeh Tint", "#FFFFFF"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Portrait Bokeh", depthSource=2, focusDistance=80,
               focusRange=35, blurRadius=65, bokehShape=1,
               highlightBoost=160),
        preset("Macro Shallow Focus", focusDistance=50, focusRange=7,
               blurRadius=85, transitionSoftness=25),
        preset("Hexagonal Night Bokeh", bokehShape=1, blurRadius=55,
               highlightBoost=260, highlightThreshold=45, gammaExpand=2.2),
        preset("Depth Layer Focus Pull", depthSource=1, focusDistance=40,
               focusRange=12, blurRadius=70),
        preset("Background Melt Only", foregroundBalance=15,
               backgroundBalance=160, blurRadius=75),
        preset("Foreground Blur Frame", foregroundBalance=190,
               backgroundBalance=25, blurRadius=60),
        preset("Check Depth Map", viewDepth=True),
        preset("Anamorphic Oval Bokeh", apertureAspect=55, blurRadius=70,
               bokehShape=2, highlightBoost=190, chromaticFringe=5),
        preset("Soap Bubble Bokeh", bokehEdgeBright=165, onionRing=35,
               blurRadius=58, highlightBoost=150, gammaExpand=2.1),
        preset("Vintage Onion Ring Lens", onionRing=85, bokehEdgeBright=70,
               blurRadius=48, grainAmount=16, gradeTemperature=18,
               vignetteAmount=42),
        preset("Breathing Focus Pull", focusBreathing=70, breathingSpeed=0.22,
               focusRange=14, blurRadius=75),
        preset("Warm Sunset Bokeh", bokehTint="#FFB35C", bokehTintAmount=65,
               highlightBoost=220, saturation=125, bloomAmount=55),
        preset("Hard Depth Cutout", depthContrast=210, depthOffset=-8,
               cocGamma=1.8, transitionSoftness=12, blurRadius=62),
    ],
    [
        (0.5, OWN_COMMON + OWN_BOKEH + r"""
vec4 aurea_main(vec2 uv) {
    int taps = own_taps(quality);
    float rot = bokehRotation + fx_hash1(seed) * 0.01;
    return own_bokeh(uv, blurRadius, taps, bokehShape, rot,
                     highlightBoost * 0.01, highlightThreshold * 0.01,
                     gammaExpand, chromaticFringe * 0.02,
                     apertureAspect * 0.01, bokehEdgeBright * 0.01,
                     onionRing * 0.01);
}
"""),
        (1.0, OWN_COMMON + _DEPTH_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float depth = own_depth_soft(uv);
    if (viewDepth > 0.5) {
        return fx_out(vec4(vec3(depth), max(src.a, 0.001)));
    }
    float focus = focusDistance * 0.01
        + sin(aurea.time.x * breathingSpeed * 6.2831853)
          * (focusBreathing * 0.01) * 0.14;
    float range = max(focusRange * 0.01, 0.005);
    float delta = depth - focus;
    float balance = delta < 0.0 ? foregroundBalance : backgroundBalance;
    float coc = clamp(abs(delta) / range * (balance * 0.01), 0.0, 1.0);
    float soft = transitionSoftness * 0.01;
    coc = smoothstep(soft * 0.5, 1.0, coc);
    coc = pow(coc, (1.0 + soft) * cocGamma);
    vec4 blurred = textureLod(fxa, uv, 0.0);
    if (chromaticFringe > 0.05) {
        vec2 dir = normalize(fx_px(uv) - fx_px(radialCentre) + vec2(0.001));
        vec4 fr = textureLod(fxa, uv + fx_uv(dir * chromaticFringe), 0.0);
        vec4 fb = textureLod(fxa, uv - fx_uv(dir * chromaticFringe), 0.0);
        blurred.r = mix(blurred.r, fr.r, coc);
        blurred.b = mix(blurred.b, fb.b, coc);
    }
    blurred.rgb = mix(blurred.rgb, blurred.rgb * bokehTint.rgb * 1.5,
                      (bokehTintAmount * 0.01) * coc);
    float k = coc * (maxBlurMix * 0.01) * (opacity * 0.01)
            * (1.0 - blendWithOriginal * 0.01);
    vec4 col = mix(src, blurred, k);
    vec4 straight = fx_straight(col);
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    if (protectAlpha > 0.5) straight.a = max(straight.a, src.a * (1.0 - k * 0.5));
    return fx_out(straight);
}
"""),
    ],
    margin=320,
))

# ==========================================================================
# 4. Depth of Field
# ==========================================================================
PLUGINS.append(plug(
    "depth-of-field", "Depth of Field", "Frischluft Blur",
    "Camera-style depth of field: a focus point or tilt-shift band stays "
    "sharp while the rest melts into a soft shaped blur, with a depth "
    "preview and highlight-aware bokeh.",
    [
        P("focusPoint", "Focus Point", [0.5, 0.5]),
        E("focusMode", "Focus Mode", ["Radial", "Tilt-Shift Band", "Luminance Depth"], 0),
        F("focusRange", "Focus Range (px)", 260, 1, 2000),
        F("focusDistance", "Focus Distance (%)", 55, 0, 100),
        F("maxBlur", "Max Blur Radius (px)", 38, 0, 300),
        F("transitionSoftness", "Transition Softness (%)", 55, 0, 100),
        A("bandAngle", "Band Angle"),
        F("bandWidth", "Band Width (px)", 220, 1, 2000),
        E("bokehShape", "Bokeh Shape", BOKEH_OPTS, 0),
        A("bokehRotation", "Bokeh Rotation"),
        F("highlightBoost", "Highlight Boost (%)", 70, 0, 400),
        F("highlightThreshold", "Highlight Threshold (%)", 65, 0, 100),
        F("gammaExpand", "Bokeh Gamma", 1.6, 0.5, 3.5),
        F("foregroundBlur", "Foreground Blur (%)", 100, 0, 300),
        F("backgroundBlur", "Background Blur (%)", 100, 0, 300),
        F("saturationBoost", "Blur Saturation (%)", 112, 0, 300),
        F("vignetteBlur", "Edge Blur Boost (%)", 25, 0, 200),
        E("quality", "Quality", QUALITY_OPTS, 2),
        B("viewDepth", "View Depth / Focus Map"),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("protectAlpha", "Protect Alpha Edges", True),
        F("apertureAspect", "Aperture Aspect (%)", 100, 20, 300),
        F("bokehEdgeBright", "Bokeh Edge Brightness (%)", 20, 0, 200),
        F("onionRing", "Onion Ring Bokeh (%)", 0, 0, 100),
        F("focusDrift", "Focus Drift (px)", 0, 0, 400),
        F("focusDriftSpeed", "Focus Drift Speed (Hz)", 0.15, 0, 5),
        F("bandAnimateSpeed", "Band Rotation Speed (deg/s)", 0, -90, 90),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 4),
        F("depthContrast", "Depth Contrast (%)", 100, 20, 300),
        F("cocGamma", "Blur Curve Gamma", 1.0, 0.3, 3),
        C("blurTint", "Blur Tint", "#FFFFFF"),
        F("blurTintAmount", "Blur Tint Amount (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Miniature Tilt-Shift", focusMode=1, bandWidth=150,
               maxBlur=55, saturationBoost=145, transitionSoftness=35),
        preset("Portrait Focus", focusRange=340, maxBlur=60,
               highlightBoost=130, bokehShape=1),
        preset("Macro Melt", focusRange=110, maxBlur=90,
               transitionSoftness=30),
        preset("Luminance Depth Focus", focusMode=2, focusDistance=45,
               maxBlur=65),
        preset("Gentle Background Softness", maxBlur=16, focusRange=420,
               opacity=85),
        preset("Dreamy Edge Blur", vignetteBlur=120, maxBlur=48,
               saturationBoost=125),
        preset("Check Focus Map", viewDepth=True),
        preset("Anamorphic Portrait Melt", apertureAspect=52, maxBlur=72,
               bokehShape=2, highlightBoost=170, focusRange=300),
        preset("Soap Bubble Background", bokehEdgeBright=175, onionRing=30,
               maxBlur=62, highlightThreshold=48),
        preset("Wandering Focus Point", focusDrift=130, focusDriftSpeed=0.12,
               focusRange=190, maxBlur=58),
        preset("Rotating Tilt Band", focusMode=1, bandWidth=170,
               bandAnimateSpeed=14, maxBlur=60, saturationBoost=135),
        preset("Golden Blur Wash", blurTint="#FFB35C", blurTintAmount=60,
               maxBlur=66, bloomAmount=50, gradeTemperature=20),
        preset("Hard Miniature Diorama", focusMode=1, bandWidth=120,
               cocGamma=1.9, transitionSoftness=18, maxBlur=78,
               saturationBoost=160, vignetteAmount=38),
    ],
    [
        (0.5, OWN_COMMON + OWN_BOKEH + r"""
vec4 aurea_main(vec2 uv) {
    int taps = own_taps(quality);
    float rot = bokehRotation + fx_hash1(seed) * 0.01;
    return own_bokeh(uv, maxBlur, taps, bokehShape, rot,
                     highlightBoost * 0.01, highlightThreshold * 0.01,
                     gammaExpand, 0.0, apertureAspect * 0.01,
                     bokehEdgeBright * 0.01, onionRing * 0.01);
}
"""),
        (1.0, OWN_COMMON + r"""
float own_coc(vec2 q_uv) {
    int q_mode = int(floor(focusMode + 0.5));
    float q_d;
    vec2 q_fp = fx_px(focusPoint) + vec2(
        cos(aurea.time.x * focusDriftSpeed * 6.2831853),
        sin(aurea.time.x * focusDriftSpeed * 5.213)) * focusDrift;
    if (q_mode == 1) {
        vec2 q_p = fx_px(q_uv) - q_fp;
        vec2 q_n = fx_dir(bandAngle
            + aurea.time.x * bandAnimateSpeed * 0.0174533);
        q_d = abs(dot(q_p, q_n));
        float q_half = bandWidth * 0.5;
        float q_t = clamp((q_d - q_half) / max(focusRange, 1.0), 0.0, 1.0);
        return q_t;
    }
    if (q_mode == 2) {
        vec4 q_s = fx_straight(fx_src(q_uv));
        float q_depth = pow(clamp(fx_luma(q_s.rgb) * q_s.a, 0.0, 1.0),
                            max(depthGamma, 0.05));
        q_depth = clamp((q_depth - 0.5) * (depthContrast * 0.01) + 0.5,
                        0.0, 1.0);
        float q_delta = q_depth - focusDistance * 0.01;
        float q_bal = q_delta < 0.0 ? foregroundBlur : backgroundBlur;
        return clamp(abs(q_delta) * 3.0 * (q_bal * 0.01), 0.0, 1.0);
    }
    q_d = length(fx_px(q_uv) - q_fp);
    return clamp((q_d - focusRange * 0.35) / max(focusRange, 1.0), 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float coc = own_coc(uv);
    vec2 centred = uv - vec2(0.5);
    float edge = clamp(length(centred) * 1.6, 0.0, 1.0);
    coc = clamp(coc + edge * edge * (vignetteBlur * 0.01) * 0.35, 0.0, 1.0);
    float soft = transitionSoftness * 0.01;
    coc = pow(smoothstep(soft * 0.4, 1.0, coc), cocGamma);
    if (viewDepth > 0.5) {
        return fx_out(vec4(vec3(coc), max(src.a, 0.001)));
    }
    vec4 blurred = textureLod(fxa, uv, 0.0);
    blurred.rgb = mix(blurred.rgb, blurred.rgb * blurTint.rgb * 1.5,
                      (blurTintAmount * 0.01) * coc);
    float k = coc * (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec4 col = mix(src, blurred, k);
    vec4 straight = fx_straight(col);
    straight.rgb = own_sat(straight.rgb,
        mix(1.0, saturationBoost * 0.01, k));
    if (protectAlpha > 0.5) straight.a = max(straight.a, src.a * (1.0 - k * 0.5));
    return fx_out(straight);
}
"""),
    ],
    margin=320,
))

# ==========================================================================
# 5. Amiga Rules
# ==========================================================================
PLUGINS.append(plug(
    "amiga-rules", "Amiga Rules", "Frischluft Stylize",
    "Retro Amiga display look: OCS/AGA/EHB/HAM-style palette reduction, "
    "chunky PAL pixels, ordered dithering, scanlines, aperture grille, "
    "copper gradient bars, interlace and overscan border.",
    [
        E("paletteMode", "Palette", ["OCS 32 Colours", "AGA 256 Colours",
           "EHB Half-Brite", "HAM6 Fringing", "HAM8 Fringing",
           "Workbench 4 Colours", "Monochrome Green", "Monochrome Amber"], 0),
        F("colorDepth", "Colour Depth (bits / channel)", 4, 1, 8),
        F("pixelSize", "Pixel Size (px)", 3, 1, 32),
        F("palStretch", "PAL Pixel Stretch (%)", 112, 50, 200),
        F("ditherAmount", "Ordered Dither (%)", 55, 0, 100),
        E("ditherPattern", "Dither Pattern", ["Bayer 4x4", "Checker", "Noise", "Floyd-ish"], 0),
        F("scanlineAmount", "Scanlines (%)", 38, 0, 100),
        F("scanlinePitch", "Scanline Pitch (px)", 3, 1, 16),
        F("grilleAmount", "Aperture Grille (%)", 18, 0, 100),
        F("copperAmount", "Copper Bars (%)", 0, 0, 100),
        F("copperSpeed", "Copper Scroll Speed", 0.4, -4, 4),
        F("interlace", "Interlace (%)", 25, 0, 100),
        B("interlaceFlicker", "Interlace Flicker", True),
        F("hamFringe", "HAM Colour Fringe (px)", 2, 0, 16),
        F("saturation", "Saturation (%)", 118, 0, 300),
        F("contrast", "Contrast (%)", 108, 0, 300),
        F("brightness", "Brightness (%)", 102, 0, 300),
        A("hueShift", "Hue Shift"),
        F("noiseAmount", "Signal Noise (%)", 6, 0, 100),
        F("vignette", "CRT Vignette (%)", 22, 0, 100),
        F("borderWidth", "Overscan Border (px)", 0, 0, 200),
        C("borderColor", "Border Colour", "#000088"),
        F("curvature", "Screen Curvature (%)", 0, 0, 100),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        F("rgbShift", "RGB Convergence Shift (px)", 0, 0, 24),
        F("syncWobble", "Horizontal Sync Wobble (px)", 0, 0, 40),
        F("syncSpeed", "Sync Wobble Speed (Hz)", 1.2, 0, 20),
        F("rollingBar", "Rolling Brightness Bar (%)", 0, 0, 100),
        F("rollingSpeed", "Rolling Bar Speed", 0.25, -3, 3),
        F("ghostAmount", "Composite Ghosting (%)", 0, 0, 100),
        F("ghostOffset", "Ghost Offset (px)", 14, -120, 120),
        F("colorBleed", "Composite Colour Bleed (%)", 18, 0, 100),
        F("dotCrawl", "Dot Crawl (%)", 0, 0, 100),
        F("paletteShift", "Palette Shift (deg)", 0, -180, 180),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Workbench Desktop", paletteMode=5, pixelSize=2,
               colorDepth=2, scanlineAmount=15, borderWidth=24,
               borderColor="#0055AA"),
        preset("HAM Photo Mode", paletteMode=3, colorDepth=4, pixelSize=2,
               hamFringe=4, ditherAmount=20),
        preset("AGA Demo Scene", paletteMode=1, colorDepth=8, pixelSize=2,
               copperAmount=65, saturation=140),
        preset("Copper Rainbow Intro", copperAmount=90, copperSpeed=1.2,
               paletteMode=0, pixelSize=4),
        preset("Green Screen Terminal", paletteMode=6, pixelSize=2,
               scanlineAmount=55, grilleAmount=0, vignette=40),
        preset("Chunky Pixel Art", pixelSize=8, ditherAmount=0,
               scanlineAmount=0, grilleAmount=0, colorDepth=3),
        preset("Worn CRT Broadcast", curvature=35, noiseAmount=22,
               interlace=60, vignette=55, scanlineAmount=60),
        preset("Bad RF Composite Signal", ghostAmount=55, ghostOffset=22,
               colorBleed=75, dotCrawl=60, rgbShift=3.5, noiseAmount=18,
               rollingBar=45),
        preset("Sync Loss Glitch", syncWobble=16, syncSpeed=3.5,
               rollingBar=70, rollingSpeed=0.8, interlace=70,
               paletteShift=60),
        preset("Palette Cycle Demo", paletteShift=120, copperAmount=55,
               paletteMode=0, pixelSize=4, saturation=150),
        preset("Amber Monitor Deluxe", paletteMode=7, rgbShift=1.5,
               scanlineAmount=62, vignetteAmount=48, grainAmount=12),
        preset("HAM8 Photo Deluxe", paletteMode=4, colorDepth=6,
               hamFringe=5, colorBleed=35, ditherAmount=30, pixelSize=2),
        preset("Broadcast Overscan Frame", borderWidth=42,
               borderColor="#001144", curvature=22, ghostAmount=30,
               dotCrawl=35, rollingBar=30),
    ],
    [
        (1.0, OWN_COMMON + r"""
float own_bayer(vec2 q_cell) {
    vec2 q_m = mod(q_cell, vec2(4.0));
    float q_idx = q_m.x + q_m.y * 4.0;
    float q_v = fract(q_idx * 0.618034 + floor(q_idx / 4.0) * 0.25);
    return q_v;
}
vec3 own_quantize(vec3 q_c, float q_bits, float q_dither) {
    float q_levels = pow(2.0, clamp(q_bits, 1.0, 8.0)) - 1.0;
    vec3 q_s = fx_srgb(q_c);
    q_s = clamp(q_s + (q_dither - 0.5) / max(q_levels, 1.0), 0.0, 1.0);
    q_s = floor(q_s * q_levels + 0.5) / max(q_levels, 1.0);
    return fx_lin(q_s);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 px = fx_px(uv);
    vec2 size = max(aurea.region.zw, vec2(1.0));
    vec2 centred = uv - vec2(0.5);
    float curve = curvature * 0.01;
    vec2 cuv = uv + centred * dot(centred, centred) * curve * 0.6;
    vec2 spx = fx_px(cuv);
    spx.x = size.x * 0.5 + (spx.x - size.x * 0.5) / max(palStretch * 0.01, 0.1);
    spx.x += sin(px.y * 0.075 + aurea.time.x * syncSpeed * 6.2831853)
           * syncWobble;
    float ps = max(pixelSize, 1.0);
    vec2 cell = floor(spx / ps);
    vec2 cellCentrePx = (cell + vec2(0.5)) * ps;
    cellCentrePx.x = size.x * 0.5 + (cellCentrePx.x - size.x * 0.5) * (palStretch * 0.01);
    vec2 sampleUv = fx_uv(cellCentrePx);
    float fringe = hamFringe;
    int pal = int(floor(paletteMode + 0.5));
    if (pal != 3 && pal != 4) fringe *= 0.25;
    vec4 c = fx_straight(fx_src(sampleUv));
    if (fringe > 0.05) {
        vec4 cl = fx_straight(fx_src(sampleUv - fx_uv(vec2(fringe, 0.0))));
        vec4 cr = fx_straight(fx_src(sampleUv + fx_uv(vec2(fringe, 0.0))));
        c.r = mix(c.r, cl.r, 0.65);
        c.b = mix(c.b, cr.b, 0.65);
    }
    float dith;
    int dmode = int(floor(ditherPattern + 0.5));
    if (dmode == 1) dith = mod(cell.x + cell.y, 2.0);
    else if (dmode == 2) dith = fx_hash(cell + seed);
    else if (dmode == 3) dith = fract(fx_hash(cell + seed) * 0.7 + own_bayer(cell) * 0.5);
    else dith = own_bayer(cell);
    float bits = colorDepth;
    if (pal == 1) bits = max(bits, 6.0);
    if (pal == 5) bits = min(bits, 2.0);
    if (rgbShift > 0.05) {
        vec4 cR = fx_straight(fx_src(sampleUv - fx_uv(vec2(rgbShift, 0.0))));
        vec4 cB = fx_straight(fx_src(sampleUv + fx_uv(vec2(rgbShift, 0.0))));
        c.r = mix(c.r, cR.r, 0.8);
        c.b = mix(c.b, cB.b, 0.8);
    }
    vec3 col = own_quantize(c.rgb, bits, dith * (ditherAmount * 0.01) * 2.0);
    if (abs(paletteShift) > 1.0) {
        vec3 phsv = fx_rgb2hsv(max(col, vec3(0.0)));
        phsv.x = fract(phsv.x + floor(paletteShift / 30.0) * 30.0 / 360.0);
        col = fx_hsv2rgb(phsv);
    }
    if (colorBleed > 0.5) {
        vec3 bleedL = fx_straight(fx_src(sampleUv
            - fx_uv(vec2(ps * 1.5, 0.0)))).rgb;
        vec3 bleedR = fx_straight(fx_src(sampleUv
            + fx_uv(vec2(ps * 1.5, 0.0)))).rgb;
        col = mix(col, (bleedL + bleedR) * 0.5, (colorBleed * 0.01) * 0.55);
    }
    if (ghostAmount > 0.5) {
        vec3 ghost = fx_straight(fx_src(sampleUv
            - fx_uv(vec2(ghostOffset, 0.0)))).rgb;
        col = mix(col, ghost, (ghostAmount * 0.01) * 0.5);
    }
    if (pal == 2) {
        float halfBrite = step(0.5, fract(cell.x * 0.5));
        col *= mix(1.0, 0.5, halfBrite * step(0.6, fx_luma(col)));
    } else if (pal == 5) {
        float l = fx_luma(col);
        vec3 wb = vec3(0.0, 0.10, 0.42);
        wb = mix(wb, vec3(0.62, 0.62, 0.62), step(0.25, l));
        wb = mix(wb, vec3(1.0), step(0.55, l));
        wb = mix(wb, vec3(1.0, 0.53, 0.0), step(0.8, l));
        col = mix(col, fx_lin(wb), 0.85);
    } else if (pal == 6 || pal == 7) {
        float l = fx_luma(col);
        vec3 mono = pal == 6 ? vec3(0.15, 1.0, 0.35) : vec3(1.0, 0.62, 0.12);
        col = mono * l * 1.4;
    }
    col = own_sat(col, saturation * 0.01);
    vec3 hsv = fx_rgb2hsv(max(col, vec3(0.0)));
    hsv.x = fract(hsv.x + hueShift / 6.2831853);
    col = mix(col, fx_hsv2rgb(hsv), step(0.001, abs(hueShift)));
    col = (col - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    col *= brightness * 0.01;
    if (copperAmount > 0.5) {
        float band = fract(uv.y * 3.0 - aurea.time.x * copperSpeed * 0.15);
        vec3 copper = fx_hsv2rgb(vec3(band, 0.85, 0.85));
        float barShape = smoothstep(0.0, 0.18, band) * smoothstep(0.55, 0.3, band);
        col = mix(col, copper, barShape * (copperAmount * 0.01) * 0.75);
    }
    float scan = 0.5 + 0.5 * sin(px.y * 3.14159265 / max(scanlinePitch, 0.5));
    col *= 1.0 - (scanlineAmount * 0.01) * (1.0 - scan) * 0.85;
    float grillePhase = mod(px.x, 3.0);
    vec3 grille = vec3(step(grillePhase, 1.0), step(1.0, grillePhase) * step(grillePhase, 2.0),
                       step(2.0, grillePhase));
    col *= mix(vec3(1.0), 0.55 + 0.45 * grille, grilleAmount * 0.01);
    float lineParity = mod(floor(px.y / max(scanlinePitch, 1.0)), 2.0);
    float flick = interlaceFlicker > 0.5 ? mod(aurea.time.y, 2.0) : 0.0;
    col *= 1.0 - (interlace * 0.01) * 0.35 * abs(lineParity - flick);
    if (rollingBar > 0.5) {
        float barPos = fract(uv.y - aurea.time.x * rollingSpeed * 0.12);
        float bar = exp(-pow((barPos - 0.5) * 4.5, 2.0));
        col *= 1.0 + bar * (rollingBar * 0.01) * 0.75;
    }
    if (dotCrawl > 0.5) {
        float crawl = mod(cell.x + cell.y + floor(aurea.time.x * 12.0), 2.0) - 0.5;
        col += vec3(crawl) * (dotCrawl * 0.01) * 0.16;
    }
    float noise = fx_hash(floor(px / ps) + vec2(seed, floor(aurea.time.x * 24.0)));
    col += (noise - 0.5) * (noiseAmount * 0.01) * 0.5;
    float vig = clamp(length(centred) * 1.7, 0.0, 1.0);
    col *= 1.0 - vig * vig * (vignette * 0.01);
    float border = step(px.x, borderWidth) + step(size.x - borderWidth, px.x)
                 + step(px.y, borderWidth) + step(size.y - borderWidth, px.y);
    col = mix(col, borderColor.rgb, clamp(border, 0.0, 1.0) * step(0.5, borderWidth));
    vec4 base = fx_straight(src);
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 outCol = mix(base.rgb, max(col, vec3(0.0)), k);
    float a = mix(src.a, max(c.a, clamp(border, 0.0, 1.0) * step(0.5, borderWidth)), k);
    return fx_out(vec4(outCol, a));
}
"""),
    ],
    margin=16,
))

# ==========================================================================
# 6. Box Blur
# ==========================================================================
_BOX_GLSL = r"""
vec4 own_box_sample(sampler2D q_s, vec2 q_uv, float q_gamma_on) {
    vec2 q_e = own_edge_uv(q_uv, edgeMode);
    vec4 q_c = textureLod(q_s, q_e, 0.0);
    if (int(floor(edgeMode + 0.5)) == 0) q_c *= own_inside(q_uv);
    if (q_gamma_on > 0.5) q_c.rgb = fx_srgb(q_c.rgb);
    return q_c;
}
vec4 own_box_dir(sampler2D q_s, vec2 q_uv, vec2 q_dir_px, float q_radius) {
    if (q_radius < 0.5) return own_box_sample(q_s, q_uv, gammaCorrect);
    int q_taps = min(own_taps(quality) + 1, 64);
    float q_iter = float(int(floor(iterations + 0.5)) + 1);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = float(q_i) / float(q_taps - 1) * 2.0 - 1.0;
        int q_shape = int(floor(falloffShape + 0.5));
        float q_w;
        if (q_shape == 0) q_w = 1.0;
        else if (q_shape == 1) q_w = max(1.0 - abs(q_t), 0.0);
        else if (q_shape == 3) q_w = 0.5 + 0.5 * cos(q_t * 3.14159265);
        else q_w = exp(-2.2 * q_t * q_t);
        q_w = pow(max(q_w, 0.001), 0.55 + q_iter * 0.45) + 0.02;
        vec2 q_off = q_dir_px * (q_t * q_radius);
        q_sum += own_box_sample(q_s, q_uv + fx_uv(q_off), gammaCorrect) * q_w;
        q_wsum += q_w;
    }
    vec4 q_avg = q_sum / max(q_wsum, 1e-5);
    if (gammaCorrect > 0.5) q_avg.rgb = fx_lin(q_avg.rgb);
    return q_avg;
}
"""

PLUGINS.append(plug(
    "box-blur", "Box Blur", "Frischluft Blur",
    "Fast separable box blur with separate horizontal and vertical radii, "
    "repeated-iteration smoothing, rotatable axes, edge handling and "
    "gamma-correct averaging.",
    [
        F("radiusX", "Horizontal Radius (px)", 24, 0, 400),
        F("radiusY", "Vertical Radius (px)", 24, 0, 400),
        B("linkRadii", "Link Radii", True),
        E("iterations", "Iterations", ["1 (Box)", "2 (Soft)", "3 (Gaussian-like)", "4 (Very Soft)"], 1),
        A("blurAngle", "Blur Angle"),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
        E("quality", "Quality", ["Fast (17 taps)", "Medium (33 taps)",
           "High (49 taps)", "Ultra (64 taps)"], 2),
        B("gammaCorrect", "Gamma-Correct Blur", True),
        B("premultiply", "Premultiply Colour", True),
        B("blurAlpha", "Blur Alpha Channel", True),
        F("sharpen", "Post Sharpen (%)", 0, 0, 200),
        F("saturation", "Saturation (%)", 100, 0, 300),
        F("brightness", "Brightness (%)", 100, 0, 300),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("horizontalOnly", "Horizontal Only"),
        B("verticalOnly", "Vertical Only"),
        F("centerBias", "Centre Bias (%)", 0, -100, 100),
        E("falloffShape", "Falloff Shape", ["Box (Flat)", "Triangle",
           "Gaussian", "Cosine"], 2),
        F("blurPulse", "Blur Radius Pulse (%)", 0, 0, 100),
        F("blurPulseSpeed", "Pulse Speed (Hz)", 0.4, 0, 8),
        F("wideMix", "Wide Blur Mix (%)", 0, 0, 100),
        F("wideRadius", "Wide Blur Radius (px)", 90, 0, 600),
        F("highlightPreserve", "Preserve Highlights (%)", 0, 0, 100),
        F("highlightThreshold", "Highlight Threshold (%)", 70, 0, 100),
        C("blurTint", "Blur Tint", "#FFFFFF"),
        F("blurTintAmount", "Blur Tint Amount (%)", 0, 0, 100),
        E("maskMode", "Blur Mask", ["None", "Radial", "Linear Gradient",
           "Luminance"], 0),
        F("maskSoftness", "Mask Softness (%)", 45, 1, 100),
        B("maskInvert", "Invert Blur Mask"),
        I("seed", "Random Seed", 0, 0, 100000),
        F("ditherAmount", "Dither (%)", 12, 0, 100),
    ],
    [
        preset("Default"),
        preset("Soft Gaussian-like", radiusX=45, radiusY=45, iterations=2),
        preset("Horizontal Speed Streak", radiusX=140, radiusY=2,
               linkRadii=False, horizontalOnly=True, iterations=0),
        preset("Vertical Rain Blur", radiusX=2, radiusY=110,
               linkRadii=False, verticalOnly=True, iterations=1),
        preset("Diagonal Motion Smear", radiusX=90, radiusY=6,
               linkRadii=False, blurAngle=35, iterations=1),
        preset("Heavy Frosted Glass", radiusX=120, radiusY=120,
               iterations=3, saturation=125, brightness=106),
        preset("Subtle Diffusion", radiusX=9, radiusY=9, iterations=2,
               blendWithOriginal=35, sharpen=20),
        preset("Wrap Edge Tile Blur", radiusX=60, radiusY=60, edgeMode=2),
        preset("True Flat Box Blur", falloffShape=0, iterations=0,
               radiusX=38, radiusY=38),
        preset("Breathing Focus Blur", blurPulse=55, blurPulseSpeed=0.3,
               radiusX=42, radiusY=42, iterations=2),
        preset("Dual Radius Diffusion", wideMix=55, wideRadius=150,
               radiusX=18, radiusY=18, bloomAmount=45),
        preset("Highlight Safe Softening", highlightPreserve=85,
               highlightThreshold=62, radiusX=55, radiusY=55,
               blendWithOriginal=20),
        preset("Radial Masked Blur", maskMode=1, maskSoftness=55,
               radiusX=70, radiusY=70, centerBias=-30),
        preset("Warm Frosted Panel", blurTint="#FFD9A8", blurTintAmount=55,
               radiusX=85, radiusY=85, iterations=3, saturation=118,
               grainAmount=10),
    ],
    [
        (0.5, OWN_COMMON + OWN_EDGE + _BOX_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 dir = fx_rot(vec2(1.0, 0.0), blurAngle);
    float r = radiusX * (1.0 + sin(aurea.time.x * blurPulseSpeed * 6.2831853)
                         * (blurPulse * 0.01) * 0.6);
    if (verticalOnly > 0.5) r = 0.0;
    vec4 c = own_box_dir(aurea_source, uv, dir, r);
    if (premultiply < 0.5) c = fx_straight(c);
    return c;
}
"""),
        (0.5, OWN_COMMON + OWN_EDGE + _BOX_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 dir = fx_rot(vec2(0.0, 1.0), blurAngle);
    float r = (linkRadii > 0.5 ? radiusX : radiusY)
        * (1.0 + sin(aurea.time.x * blurPulseSpeed * 6.2831853)
           * (blurPulse * 0.01) * 0.6);
    if (horizontalOnly > 0.5) r = 0.0;
    vec4 c = own_box_dir(fxa, uv, dir, r);
    if (premultiply < 0.5) c = fx_out(fx_straight(c));
    return c;
}
"""),
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 blurred = textureLod(fxb, uv, 0.0);
    vec4 straight = fx_straight(blurred);
    if (wideMix > 0.5) {
        vec4 wide = textureLod(fxb, uv + fx_uv(vec2(wideRadius, 0.0)), 0.0);
        wide += textureLod(fxb, uv - fx_uv(vec2(wideRadius, 0.0)), 0.0);
        wide += textureLod(fxb, uv + fx_uv(vec2(0.0, wideRadius)), 0.0);
        wide += textureLod(fxb, uv - fx_uv(vec2(0.0, wideRadius)), 0.0);
        straight = mix(straight, fx_straight(wide * 0.25), wideMix * 0.01);
    }
    straight.rgb = mix(straight.rgb, straight.rgb * blurTint.rgb * 1.5,
                       blurTintAmount * 0.01);
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    straight.rgb *= brightness * 0.01;
    vec4 base = fx_straight(src);
    if (sharpen > 0.5) {
        straight.rgb += (base.rgb - straight.rgb) * (sharpen * 0.01) * 0.6;
    }
    float bias = centerBias * 0.01;
    vec2 centred = uv - vec2(0.5);
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    k *= clamp(1.0 + bias * (0.5 - length(centred) * 1.4), 0.0, 2.0);
    int mmode = int(floor(maskMode + 0.5));
    if (mmode > 0) {
        float msoft = max(maskSoftness * 0.01, 0.02);
        float mval;
        if (mmode == 1) mval = smoothstep(0.25, 0.25 + msoft,
                                          length(centred) * 1.4142);
        else if (mmode == 2) mval = smoothstep(0.5 - msoft * 0.5,
                                               0.5 + msoft * 0.5, uv.x);
        else mval = smoothstep(highlightThreshold * 0.01 - msoft,
                               highlightThreshold * 0.01 + msoft,
                               fx_luma(base.rgb));
        if (maskInvert > 0.5) mval = 1.0 - mval;
        k *= mval;
    }
    k = clamp(k, 0.0, 1.0);
    if (highlightPreserve > 0.5) {
        float hi = smoothstep(highlightThreshold * 0.01,
                              highlightThreshold * 0.01 + 0.25,
                              fx_luma(base.rgb));
        k *= 1.0 - hi * (highlightPreserve * 0.01);
    }
    vec3 col = mix(base.rgb, max(straight.rgb, vec3(0.0)), k);
    float a = blurAlpha > 0.5 ? mix(src.a, straight.a, k) : src.a;
    float dith = (fx_hash(fx_px(uv) + seed) - 0.5) * (ditherAmount * 0.01) / 255.0;
    col += vec3(dith);
    return fx_out(vec4(col, a));
}
"""),
    ],
    margin=448,
))

# ==========================================================================
# 7. Glas Sphere
# ==========================================================================
PLUGINS.append(plug(
    "glas-sphere", "Glas Sphere", "Frischluft Distort",
    "A refracting glass sphere over the layer: index of refraction, "
    "fresnel rim, specular highlight, chromatic aberration, internal "
    "reflection, caustic glow and a soft drop shadow.",
    [
        P("sphereCentre", "Sphere Centre", [0.5, 0.5]),
        F("sphereRadius", "Sphere Radius (px)", 190, 4, 700),
        F("ellipseAspect", "Ellipse Aspect (%)", 100, 30, 300),
        F("refractionIndex", "Index of Refraction", 1.5, 1.0, 2.6),
        F("refractionStrength", "Refraction Strength (%)", 100, 0, 300),
        F("magnification", "Magnification (%)", 0, -80, 200),
        F("fresnelStrength", "Fresnel Rim (%)", 70, 0, 300),
        F("fresnelPower", "Fresnel Power", 3.0, 0.5, 10),
        C("rimColor", "Rim Colour", "#CFE8FF"),
        F("highlightIntensity", "Highlight Intensity (%)", 130, 0, 400),
        F("highlightSize", "Highlight Size (%)", 18, 1, 100),
        A("lightAngle", "Light Angle", -35),
        F("lightElevation", "Light Elevation (%)", 65, 0, 100),
        F("chromatic", "Chromatic Aberration (px)", 4, 0, 60),
        C("glassTint", "Glass Tint", "#EAF6FF"),
        F("tintAmount", "Tint Amount (%)", 22, 0, 100),
        F("reflectionAmount", "Internal Reflection (%)", 28, 0, 100),
        F("surfaceRoughness", "Surface Roughness (%)", 0, 0, 100),
        F("edgeSoftness", "Edge Softness (px)", 2.5, 0, 60),
        F("innerGlow", "Inner Glow (%)", 18, 0, 200),
        F("causticIntensity", "Caustic Intensity (%)", 35, 0, 300),
        F("shadowOpacity", "Drop Shadow Opacity (%)", 38, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 26, -400, 400),
        F("shadowOffsetY", "Shadow Offset Y (px)", 42, -400, 400),
        F("shadowSoftness", "Shadow Softness (px)", 55, 0, 300),
        F("backgroundDistort", "Background Distortion (%)", 12, 0, 100),
        F("sphereOpacity", "Sphere Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        F("bubbleAmount", "Surface Bubbles (%)", 0, 0, 100),
        F("bubbleSize", "Bubble Size (px)", 14, 2, 80),
        F("scratchAmount", "Surface Scratches (%)", 0, 0, 100),
        F("dispersion", "Dispersion (%)", 25, 0, 200),
        F("rimSharpness", "Rim Sharpness (%)", 100, 20, 400),
        C("highlightColor", "Highlight Colour", "#FFFFFF"),
        F("secondaryHighlight", "Secondary Highlight (%)", 25, 0, 300),
        F("envReflection", "Environment Reflection (%)", 12, 0, 100),
        F("bounceAmount", "Bounce Animation (px)", 0, 0, 200),
        F("bounceSpeed", "Bounce Speed (Hz)", 0.6, 0, 6),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Crystal Ball", sphereRadius=260, refractionIndex=1.85,
               reflectionAmount=45, highlightIntensity=170, causticIntensity=60),
        preset("Water Droplet", sphereRadius=110, refractionIndex=1.33,
               tintAmount=8, shadowOpacity=22, fresnelStrength=45),
        preset("Magnifying Lens Ball", magnification=65,
               refractionStrength=45, sphereRadius=220),
        preset("Frosted Glass Orb", surfaceRoughness=65,
               highlightSize=45, tintAmount=40, glassTint="#D8E4EA"),
        preset("Dark Obsidian Sphere", glassTint="#1A2028", tintAmount=72,
               rimColor="#8FB8FF", fresnelStrength=120,
               reflectionAmount=55),
        preset("Golden Hour Orb", rimColor="#FFC98A", glassTint="#FFE9C9",
               lightAngle=-70, causticIntensity=80, highlightIntensity=190),
        preset("Floating Bubble", sphereRadius=150, refractionIndex=1.12,
               tintAmount=6, fresnelStrength=150, fresnelPower=4.5,
               shadowOpacity=12),
        preset("Bubbly Soda Orb", bubbleAmount=80, bubbleSize=9,
               refractionIndex=1.35, tintAmount=30, glassTint="#C9F2D8",
               bounceAmount=18, bounceSpeed=0.9),
        preset("Scratched Antique Lens Ball", scratchAmount=75,
               surfaceRoughness=35, tintAmount=45, glassTint="#E8D9B8",
               grainAmount=20, vignetteAmount=45),
        preset("Prism Dispersion Sphere", dispersion=170, chromatic=14,
               fresnelStrength=110, rimSharpness=220, envReflection=35),
        preset("Studio Product Orb", envReflection=55,
               secondaryHighlight=90, highlightColor="#EAF2FF",
               shadowSoftness=90, bloomAmount=40),
        preset("Bouncing Glass Ball", bounceAmount=70, bounceSpeed=1.1,
               sphereRadius=150, shadowOpacity=50, causticIntensity=70),
        preset("Neon Rim Orb", rimColor="#FF4DD8", fresnelStrength=190,
               rimSharpness=300, glassTint="#2A1030", tintAmount=55,
               bloomAmount=80),
    ],
    [
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 px = fx_px(uv);
    vec2 centre = fx_px(sphereCentre);
    centre.y += sin(aurea.time.x * bounceSpeed * 6.2831853) * bounceAmount;
    vec2 p = px - centre;
    vec2 radii = vec2(sphereRadius * (ellipseAspect * 0.01), sphereRadius);
    vec2 q = p / max(radii, vec2(1.0));
    float r2 = dot(q, q);
    float r = sqrt(r2);
    vec3 col = fx_straight(src).rgb;
    float alpha = src.a;
    vec2 shadowP = (px - centre - vec2(shadowOffsetX, shadowOffsetY))
                 / max(radii + vec2(shadowSoftness), vec2(1.0));
    float shadow = smoothstep(1.0, 0.55, length(shadowP));
    col *= 1.0 - shadow * (shadowOpacity * 0.01) * src.a;
    float causticD = length((px - centre - vec2(shadowOffsetX * 0.6,
        sphereRadius * 0.85)) / max(radii * vec2(0.75, 0.32), vec2(1.0)));
    float caustic = exp(-causticD * causticD * 2.2)
        * (0.7 + 0.3 * fx_noise(px * 0.045 + seed));
    col += vec3(1.0, 0.96, 0.88) * caustic * (causticIntensity * 0.01) * 0.45 * src.a;
    float bgRing = exp(-pow((r - 1.12) * 5.0, 2.0)) * (backgroundDistort * 0.01);
    if (bgRing > 0.003 && r >= 1.0) {
        vec2 bgUv = uv + fx_uv(normalize(p + vec2(0.001)) * bgRing * sphereRadius * 0.25);
        col = mix(col, fx_straight(fx_src(bgUv)).rgb, clamp(bgRing, 0.0, 1.0));
    }
    float edge = 1.0 - smoothstep(1.0 - edgeSoftness / max(sphereRadius, 1.0),
                                  1.0 + edgeSoftness / max(sphereRadius, 1.0), r);
    if (edge > 0.001) {
        float z = sqrt(max(1.0 - r2, 0.0));
        vec3 n = normalize(vec3(q.x, q.y, max(z, 0.02)));
        if (surfaceRoughness > 0.5) {
            float rough = surfaceRoughness * 0.01;
            n.xy += (fx_hash2(floor(px * 0.35) + seed) - vec2(0.5)) * rough * 0.7;
            n = normalize(n);
        }
        if (bubbleAmount > 0.5) {
            vec2 bcell = floor(px / max(bubbleSize, 1.0));
            float bub = smoothstep(0.72, 0.97,
                fx_hash(bcell + seed * 1.9));
            vec2 bdir = fx_hash2(bcell + seed) - vec2(0.5);
            n.xy += bdir * bub * (bubbleAmount * 0.01) * 0.9;
            n = normalize(n);
        }
        float bend = (1.0 - 1.0 / max(refractionIndex, 1.001))
                   * (refractionStrength * 0.01);
        vec2 refractOff = n.xy * bend * sphereRadius * 1.35;
        vec2 magnifyOff = p * (magnification * 0.01) * z;
        vec2 baseUv = uv - fx_uv(refractOff + magnifyOff);
        vec2 chromaDir = normalize(p + vec2(0.001)) * chromatic * r
            * (1.0 + (dispersion * 0.01) * r * 2.0);
        vec4 cr = fx_src(baseUv + fx_uv(chromaDir));
        vec4 cg = fx_src(baseUv);
        vec4 cb = fx_src(baseUv - fx_uv(chromaDir));
        vec3 refr = vec3(cr.r, cg.g, cb.b);
        float refrA = max(max(cr.a, cg.a), cb.a);
        vec2 mirrorUv = fx_uv(centre - p * 0.82);
        vec3 refl = fx_straight(fx_src(mirrorUv)).rgb;
        vec3 sphere = mix(refr, refl, (reflectionAmount * 0.01) * (1.0 - z * 0.6));
        sphere = mix(sphere, sphere * glassTint.rgb * 1.35, tintAmount * 0.01);
        float fresnel = pow(1.0 - z, fresnelPower * (rimSharpness * 0.01))
                      * (fresnelStrength * 0.01);
        sphere += rimColor.rgb * fresnel;
        vec3 lightDir = normalize(vec3(fx_dir(lightAngle) * -1.0,
                                       max(lightElevation * 0.01, 0.05) * 1.6));
        vec3 halfVec = normalize(lightDir + vec3(0.0, 0.0, 1.0));
        float spec = pow(max(dot(n, halfVec), 0.0),
                         220.0 / max(highlightSize, 1.0));
        sphere += highlightColor.rgb * spec * (highlightIntensity * 0.01);
        vec3 lightDir2 = normalize(vec3(
            fx_dir(lightAngle + 2.44) * -1.0, 0.55));
        vec3 halfVec2 = normalize(lightDir2 + vec3(0.0, 0.0, 1.0));
        float spec2 = pow(max(dot(n, halfVec2), 0.0),
                          160.0 / max(highlightSize, 1.0));
        sphere += rimColor.rgb * spec2 * (secondaryHighlight * 0.01);
        if (envReflection > 0.5) {
            vec3 env = mix(vec3(0.05, 0.06, 0.08), vec3(0.75, 0.85, 1.0),
                           clamp(n.y * 0.5 + 0.5, 0.0, 1.0));
            env += vec3(0.9, 0.75, 0.55)
                 * pow(clamp(1.0 - abs(n.y), 0.0, 1.0), 6.0);
            sphere = mix(sphere, env, (envReflection * 0.01) * (1.0 - z * 0.55));
        }
        if (scratchAmount > 0.5) {
            float scr = smoothstep(0.93, 1.0,
                sin((px.x + px.y * 0.35) * 0.85
                    + fx_noise(px * 0.02 + seed) * 9.0));
            sphere += vec3(scr) * (scratchAmount * 0.01) * 0.35 * z;
        }
        sphere += glassTint.rgb * z * z * (innerGlow * 0.01) * 0.35;
        float k = edge * (sphereOpacity * 0.01)
                * (1.0 - blendWithOriginal * 0.01);
        col = mix(col, sphere, k);
        alpha = max(alpha, refrA * k);
        alpha = max(alpha, edge * k * 0.85);
    }
    return fx_out(vec4(max(col, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
"""),
    ],
    margin=760,
))

# ==========================================================================
# 8. Mosaic Plane
# ==========================================================================
PLUGINS.append(plug(
    "mosaic-plane", "Mosaic Plane", "Frischluft Stylize",
    "The layer rebuilt as a perspective mosaic plane: ceramic tiles with "
    "grout, bevel light, per-tile jitter and shading, plane tilt, "
    "rotation, extent and drop shadow.",
    [
        F("tileSize", "Tile Size (px)", 34, 3, 300),
        F("tileGap", "Grout Width (px)", 3, 0, 60),
        C("groutColor", "Grout Colour", "#20242A"),
        F("groutOpacity", "Grout Opacity (%)", 92, 0, 100),
        P("planeCentre", "Plane Centre", [0.5, 0.5]),
        F("planeWidth", "Plane Width (%)", 100, 5, 300),
        F("planeHeight", "Plane Height (%)", 100, 5, 300),
        A("planeRotation", "Plane Rotation"),
        F("perspectiveTilt", "Perspective Tilt (%)", 28, -95, 95),
        F("perspectiveSkew", "Perspective Skew (%)", 0, -95, 95),
        F("tileJitter", "Tile Position Jitter (px)", 1.5, 0, 40),
        F("tileShadeVariation", "Tile Shade Variation (%)", 16, 0, 100),
        F("tileHueVariation", "Tile Hue Variation (%)", 8, 0, 100),
        F("bevelAmount", "Tile Bevel Light (%)", 42, 0, 200),
        A("bevelAngle", "Bevel Light Angle", -45),
        F("tileRoundness", "Tile Roundness (%)", 18, 0, 100),
        F("saturation", "Saturation (%)", 112, 0, 300),
        F("contrast", "Contrast (%)", 106, 0, 300),
        C("backgroundColor", "Background Colour", "#101216"),
        F("backgroundOpacity", "Background Opacity (%)", 0, 0, 100),
        B("originalOutside", "Original Outside Plane", True),
        F("edgeFade", "Plane Edge Fade (px)", 6, 0, 200),
        F("shadowOpacity", "Drop Shadow Opacity (%)", 30, 0, 100),
        F("shadowOffsetX", "Shadow Offset X (px)", 18, -300, 300),
        F("shadowOffsetY", "Shadow Offset Y (px)", 30, -300, 300),
        F("shadowSoftness", "Shadow Softness (px)", 40, 0, 300),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        E("tileShape", "Tile Shape", ["Square", "Brick Offset",
           "Hex Offset", "Diamond"], 0),
        F("tileAspect", "Tile Aspect (%)", 100, 25, 400),
        F("groutGlow", "Grout Glow (%)", 0, 0, 200),
        F("tileTexture", "Tile Surface Texture (%)", 18, 0, 100),
        F("tileTextureScale", "Texture Scale", 1.0, 0.1, 6),
        F("missingTiles", "Missing Tiles (%)", 0, 0, 80),
        F("tileDepth", "Tile Depth Shading (%)", 35, 0, 100),
        F("glossAmount", "Gloss Sweep (%)", 0, 0, 200),
        F("planeFloat", "Plane Float Animation (px)", 0, 0, 200),
        F("planeFloatSpeed", "Float Speed (Hz)", 0.25, 0, 5),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Ceramic Wall", tileSize=52, tileGap=5, groutColor="#D8D2C4",
               perspectiveTilt=0, bevelAmount=55, tileRoundness=30),
        preset("Floor Perspective", perspectiveTilt=62, tileSize=44,
               planeHeight=82, shadowOpacity=45),
        preset("Tiny Glass Mosaic", tileSize=13, tileGap=1.5,
               tileHueVariation=28, saturation=145, bevelAmount=80),
        preset("Chunky Stone Tiles", tileSize=86, tileGap=9,
               groutColor="#3A342C", tileShadeVariation=34,
               tileJitter=4, saturation=88),
        preset("Tilted Art Panel", planeRotation=-8, planeWidth=78,
               planeHeight=78, backgroundOpacity=100, originalOutside=False,
               shadowOpacity=55),
        preset("Golden Byzantine", tileSize=26, tileHueVariation=18,
               groutColor="#6B4E12", saturation=130, bevelAmount=95),
        preset("Flat Pixel Mosaic", perspectiveTilt=0, tileGap=0,
               bevelAmount=0, tileShadeVariation=0, tileJitter=0),
        preset("Subway Brick Tiles", tileShape=1, tileAspect=220,
               tileSize=42, tileGap=4, groutColor="#E4DED2",
               perspectiveTilt=0, tileTexture=30),
        preset("Hex Bathroom Mosaic", tileShape=2, tileSize=36,
               tileGap=3, saturation=125, bevelAmount=70, glossAmount=45),
        preset("Diamond Harlequin Floor", tileShape=3, tileSize=48,
               perspectiveTilt=55, tileShadeVariation=28,
               groutColor="#14181E"),
        preset("Ruined Ancient Mosaic", missingTiles=22, tileTexture=75,
               tileJitter=5, saturation=82, groutColor="#4A4034",
               grainAmount=16),
        preset("Neon Grout Grid", groutColor="#22E6FF", groutGlow=130,
               tileSize=30, backgroundColor="#05070D",
               backgroundOpacity=100, originalOutside=False, bloomAmount=60),
        preset("Floating Gloss Panel", planeFloat=26, planeFloatSpeed=0.3,
               glossAmount=90, planeWidth=80, planeHeight=80,
               backgroundOpacity=100, originalOutside=False,
               shadowOpacity=60),
    ],
    [
        (1.0, OWN_COMMON + r"""
vec2 own_plane_inv(vec2 q_u, float q_kt, float q_ks, float q_h) {
    float q_denom = max(1.0 - (q_kt * q_u.y + q_ks * q_u.x) / q_h, 0.08);
    return q_u / q_denom;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec3 base = fx_straight(src).rgb;
    vec2 size = max(aurea.region.zw, vec2(1.0));
    vec2 px = fx_px(uv);
    vec2 centre = fx_px(planeCentre) + vec2(
        sin(aurea.time.x * planeFloatSpeed * 6.2831853),
        cos(aurea.time.x * planeFloatSpeed * 5.213)) * planeFloat;
    vec2 rel = fx_rot(px - centre, -planeRotation);
    float kt = perspectiveTilt * 0.01;
    float ks = perspectiveSkew * 0.01;
    float denom = 1.0 + (kt * rel.y + ks * rel.x) / size.y;
    vec2 plane = rel / max(denom, 0.08);
    vec2 halfExtent = size * vec2(planeWidth, planeHeight) * 0.005;
    vec2 extentD = abs(plane) - halfExtent;
    float outside = max(extentD.x, extentD.y);
    float planeMask = 1.0 - smoothstep(-edgeFade, edgeFade, outside);
    vec3 col = base;
    float alpha = src.a;
    vec2 shadowRel = fx_rot(px - centre - vec2(shadowOffsetX, shadowOffsetY),
                            -planeRotation);
    vec2 shadowPlane = shadowRel / max(1.0 + (kt * shadowRel.y) / size.y, 0.08);
    vec2 shadowD = abs(shadowPlane) - halfExtent;
    float shadow = 1.0 - smoothstep(0.0, max(shadowSoftness, 1.0),
                                    max(shadowD.x, shadowD.y));
    col *= 1.0 - shadow * (shadowOpacity * 0.01) * src.a * (1.0 - planeMask);
    if (backgroundOpacity > 0.5 && originalOutside < 0.5) {
        col = mix(backgroundColor.rgb, col, planeMask);
        alpha = max(alpha, (backgroundOpacity * 0.01) * (1.0 - planeMask));
    }
    float ts = max(tileSize, 2.0);
    int tshape = int(floor(tileShape + 0.5));
    vec2 tilePlane = plane;
    tilePlane.x /= max(tileAspect * 0.01, 0.05);
    if (tshape == 3) tilePlane = fx_rot(tilePlane, 0.78539816);
    float rowOffset = 0.0;
    if (tshape == 1 || tshape == 2) {
        rowOffset = mod(floor(tilePlane.y / ts), 2.0) * ts * 0.5;
        tilePlane.x += rowOffset;
        if (tshape == 2) tilePlane.y *= 0.866;
    }
    vec2 tileId = floor(tilePlane / ts);
    vec2 tileLocal = fract(tilePlane / ts);
    vec2 tileCentrePlane = (tileId + vec2(0.5)) * ts;
    if (tshape == 1 || tshape == 2) {
        if (tshape == 2) tileCentrePlane.y /= 0.866;
        tileCentrePlane.x -= mod(tileId.y, 2.0) * ts * 0.5;
    }
    if (tshape == 3) tileCentrePlane = fx_rot(tileCentrePlane, -0.78539816);
    tileCentrePlane.x *= max(tileAspect * 0.01, 0.05);
    vec2 jitter = (fx_hash2(tileId + vec2(seed)) - vec2(0.5)) * tileJitter * 2.0;
    vec2 samplePlane = tileCentrePlane + jitter;
    vec2 sampleRel = own_plane_inv(samplePlane, kt, ks, size.y);
    vec2 samplePx = centre + fx_rot(sampleRel, planeRotation);
    vec4 tileSample = fx_straight(fx_src(fx_uv(samplePx)));
    vec3 tile = own_sat(tileSample.rgb, saturation * 0.01);
    float shadeHash = fx_hash(tileId * 1.71 + seed);
    tile *= 1.0 + (shadeHash - 0.5) * (tileShadeVariation * 0.01) * 1.6;
    vec3 hsv = fx_rgb2hsv(max(tile, vec3(0.0)));
    hsv.x = fract(hsv.x + (fx_hash(tileId * 3.13 + seed) - 0.5)
                  * (tileHueVariation * 0.01) * 0.35);
    tile = fx_hsv2rgb(hsv);
    tile = (tile - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    if (tileTexture > 0.5) {
        float tex = fx_fbm(plane * 0.05 * tileTextureScale
                           + tileId * 3.7 + seed, 3);
        tile *= 1.0 + (tex - 0.5) * (tileTexture * 0.01) * 0.9;
    }
    float depthBand = smoothstep(0.72, 1.0, tileLocal.y) * 0.6
                    + smoothstep(0.72, 1.0, tileLocal.x) * 0.4;
    tile *= 1.0 - depthBand * (tileDepth * 0.01) * 0.55;
    tile *= 1.0 + (1.0 - depthBand) * (tileDepth * 0.01) * 0.12;
    vec2 edgeDist = min(tileLocal, vec2(1.0) - tileLocal) * ts;
    float groutD = min(edgeDist.x, edgeDist.y);
    float roundCut = (tileRoundness * 0.01) * ts * 0.22;
    vec2 cornerD = abs(tileLocal - vec2(0.5)) * ts - vec2(ts * 0.5 - roundCut);
    float rounded = length(max(cornerD, vec2(0.0))) - roundCut;
    float groutMask = 1.0 - smoothstep(tileGap * 0.5 - 0.75, tileGap * 0.5 + 0.75,
                                       groutD);
    groutMask = max(groutMask, smoothstep(-0.75, 0.75, rounded)
                    * step(0.5, tileRoundness));
    vec2 bevelDir = fx_dir(bevelAngle);
    float bevel = (dot(tileLocal - vec2(0.5), bevelDir) + 0.5);
    float bevelBand = smoothstep(0.0, 0.22, groutD / ts)
                    * (1.0 - smoothstep(0.22, 0.5, groutD / ts));
    tile *= 1.0 + (bevel - 0.5) * bevelBand * (bevelAmount * 0.01) * 1.4;
    vec3 mosaic = mix(tile, groutColor.rgb,
                      groutMask * (groutOpacity * 0.01));
    mosaic += groutColor.rgb * groutMask * (groutGlow * 0.01) * 0.8;
    if (glossAmount > 0.5) {
        float sweep = fract(aurea.time.x * 0.07 + 0.5) * 2.4 - 1.2;
        float gloss = exp(-pow((plane.x + plane.y) / max(size.x, 1.0)
                               - sweep, 2.0) * 14.0);
        mosaic += vec3(gloss) * (glossAmount * 0.01) * 0.4;
    }
    float missing = step(fx_hash(tileId * 7.71 + seed),
                         missingTiles * 0.01);
    mosaic = mix(mosaic, base, missing * 0.92);
    float k = planeMask * (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    col = mix(col, max(mosaic, vec3(0.0)), k);
    alpha = max(alpha, tileSample.a * k);
    return fx_out(vec4(max(col, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
}
"""),
    ],
    margin=192,
))

# ==========================================================================
# 9. Highlight
# ==========================================================================
PLUGINS.append(plug(
    "highlight", "Highlight", "Frischluft Glow",
    "Highlight bloom with star sparkles: threshold extraction, soft "
    "bloom radius and directional diffraction spikes with angle, length "
    "and falloff controls.",
    [
        F("threshold", "Threshold (%)", 68, 0, 100),
        F("thresholdSoftness", "Threshold Softness (%)", 28, 0, 100),
        F("radius", "Bloom Radius (px)", 55, 0, 400),
        F("intensity", "Bloom Intensity (%)", 130, 0, 400),
        F("spikeIntensity", "Spike Intensity (%)", 110, 0, 400),
        F("spikeLength", "Spike Length (px)", 190, 0, 900),
        F("spikeFalloff", "Spike Falloff", 2.4, 0.3, 8),
        A("spikeAngle", "Spike Angle"),
        E("spikeCount", "Spike Count", ["4-Point Star", "6-Point Star", "8-Point Star"], 0),
        F("spikeThickness", "Spike Thickness (%)", 42, 1, 100),
        C("tintColor", "Highlight Tint", "#FFF6E0"),
        F("colorize", "Colorize (%)", 18, 0, 100),
        F("saturation", "Saturation (%)", 112, 0, 300),
        F("highlightClamp", "Highlight Clamp", 3.0, 0.1, 8),
        F("gammaExpand", "Highlight Gamma", 1.6, 0.5, 3),
        E("blendMode", "Blend Mode", BLEND_OPTS, 0),
        E("quality", "Quality", QUALITY_OPTS, 2),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("highlightOnly", "Highlights Only (Show Bloom)"),
        F("twinkle", "Twinkle (%)", 0, 0, 100),
        F("twinkleSpeed", "Twinkle Speed (Hz)", 1.5, 0, 20),
        F("chromatic", "Chromatic Spikes (%)", 18, 0, 100),
        F("secondarySpikes", "Secondary Spikes (%)", 35, 0, 300),
        F("secondaryLength", "Secondary Length (%)", 55, 5, 200),
        A("secondaryAngle", "Secondary Spike Angle", 22),
        F("spikeSoftness", "Spike Softness (%)", 45, 0, 100),
        F("coreIntensity", "Sparkle Core (%)", 60, 0, 400),
        F("coreRadius", "Core Radius (px)", 14, 0, 200),
        F("haloIntensity", "Halo Ring (%)", 18, 0, 300),
        F("haloRadius", "Halo Radius (px)", 120, 0, 800),
        F("rainbowAmount", "Rainbow Spikes (%)", 0, 0, 100),
        F("dirtAmount", "Lens Dirt in Bloom (%)", 0, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Jewellery Sparkle", threshold=80, radius=26,
               spikeLength=280, spikeIntensity=190, twinkle=35),
        preset("Soft Skin Highlights", threshold=55, radius=110,
               intensity=75, spikeIntensity=18, saturation=100),
        preset("City Night Stars", threshold=62, radius=42,
               spikeCount=2, spikeLength=240, chromatic=45),
        preset("Golden Hour Bloom", tintColor="#FFB35C", colorize=55,
               radius=130, intensity=115, spikeAngle=18),
        preset("Six-Point Snow Sparkle", spikeCount=1, tintColor="#DDF2FF",
               colorize=40, spikeLength=210, twinkle=55, twinkleSpeed=3),
        preset("Bloom Only Element", highlightOnly=True, threshold=50,
               intensity=170),
        preset("Subtle Product Sheen", threshold=74, radius=70,
               intensity=70, spikeIntensity=45, spikeLength=120),
        preset("Rainbow Star Filter", rainbowAmount=85, spikeCount=2,
               spikeLength=300, secondarySpikes=70, chromatic=60),
        preset("Double Star Jewellery", secondarySpikes=120,
               secondaryAngle=30, secondaryLength=75, threshold=82,
               twinkle=45, coreIntensity=150),
        preset("Halo Ring Highlights", haloIntensity=95, haloRadius=170,
               radius=45, spikeIntensity=35, bloomAmount=50),
        preset("Dirty Lens Sparkle", dirtAmount=70, threshold=52,
               radius=95, spikeSoftness=80, grainAmount=14),
        preset("Soft Focus Star Glow", spikeSoftness=90, radius=140,
               intensity=95, spikeLength=150, saturation=105,
               gradeBrightness=106),
        preset("Concert Light Stars", threshold=48, spikeCount=1,
               spikeLength=340, rainbowAmount=45, pulseAmount=40,
               pulseSpeed=1.6, tintColor="#BFE0FF", colorize=45),
    ],
    [
        (0.25, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int taps = own_taps(quality);
    vec4 sum = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323 + fx_hash1(seed) * 6.2831853;
        float r = radius * sqrt(t);
        float w = exp(-2.4 * t);
        vec4 c = fx_src(uv + fx_uv(vec2(cos(a), sin(a)) * r));
        c.rgb = min(c.rgb, vec3(highlightClamp));
        c = fx_bright(c, threshold * 0.01,
                      max(thresholdSoftness * 0.01, 0.001));
        c.rgb = pow(max(c.rgb, vec3(0.0)), vec3(max(gammaExpand, 0.2)));
        sum += c * w;
        wsum += w;
    }
    vec4 g = sum / max(wsum, 1e-5);
    g.rgb = pow(max(g.rgb, vec3(0.0)), vec3(1.0 / max(gammaExpand, 0.2)));
    return g;
}
"""),
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 base = fx_straight(src);
    vec4 bloom = textureLod(fxa, uv, 0.0);
    int dirs = 4;
    if (spikeCount > 1.5) dirs = 8;
    else if (spikeCount > 0.5) dirs = 6;
    vec3 spikes = vec3(0.0);
    float wsum = 0.0;
    float softK = 1.0 - (spikeSoftness * 0.01) * 0.55;
    for (int d = 0; d < 8; ++d) {
        if (d >= dirs) break;
        float a = spikeAngle + float(d) * 6.2831853 / float(dirs);
        vec2 dir = vec2(cos(a), sin(a));
        vec3 rainbow = fx_hsv2rgb(vec3(fract(a / 6.2831853 + 0.5),
                                       rainbowAmount * 0.01, 1.0));
        for (int i = 1; i <= 4; ++i) {
            float t = float(i) / 4.0;
            float w = exp(-spikeFalloff * softK * t * 2.0)
                    * pow(1.0 - t, spikeThickness * 0.02 * softK);
            vec4 s = textureLod(fxa, uv + fx_uv(dir * spikeLength * t), 0.0);
            vec3 sc = s.rgb * rainbow;
            float chroma = chromatic * 0.01;
            sc *= vec3(1.0 + chroma * t * 0.5, 1.0, 1.0 - chroma * t * 0.5);
            spikes += sc * w;
            wsum += w;
        }
        float a2 = a + secondaryAngle;
        vec2 dir2 = vec2(cos(a2), sin(a2));
        for (int i = 1; i <= 2; ++i) {
            float t = float(i) / 2.0;
            float w = exp(-spikeFalloff * softK * t * 2.0)
                    * (secondarySpikes * 0.01);
            vec4 s = textureLod(fxa, uv + fx_uv(
                dir2 * spikeLength * (secondaryLength * 0.01) * t), 0.0);
            spikes += s.rgb * rainbow * w;
            wsum += w * (spikeIntensity * 0.01 + 0.001)
                  / max(spikeIntensity * 0.01, 0.001) * 0.35;
        }
    }
    spikes /= max(wsum, 1e-5);
    float tw = 1.0 + (twinkle * 0.01) * 0.6
        * sin(aurea.time.x * twinkleSpeed * 6.2831853
              + fx_hash(floor(fx_px(uv) / 24.0) + seed) * 6.2831853);
    vec4 coreSample = textureLod(fxa, uv, 0.0);
    coreSample += textureLod(fxa, uv + fx_uv(vec2(coreRadius, 0.0)), 0.0);
    coreSample += textureLod(fxa, uv - fx_uv(vec2(coreRadius, 0.0)), 0.0);
    coreSample += textureLod(fxa, uv + fx_uv(vec2(0.0, coreRadius)), 0.0);
    coreSample += textureLod(fxa, uv - fx_uv(vec2(0.0, coreRadius)), 0.0);
    vec4 haloSample = vec4(0.0);
    for (int i = 0; i < 8; ++i) {
        float a = float(i) * 0.78539816;
        haloSample += textureLod(fxa,
            uv + fx_uv(vec2(cos(a), sin(a)) * haloRadius), 0.0);
    }
    vec3 glow = bloom.rgb * (intensity * 0.01)
              + spikes * (spikeIntensity * 0.01) * 2.2 * tw
              + (coreSample.rgb * 0.2) * (coreIntensity * 0.01)
              + (haloSample.rgb * 0.125) * (haloIntensity * 0.01);
    if (dirtAmount > 0.5) {
        float dirt = fx_fbm(fx_px(uv) * 0.008 + seed, 4);
        glow *= max(0.15, 1.0 + (dirt - 0.5) * (dirtAmount * 0.01) * 1.7);
    }
    glow = own_sat(glow, saturation * 0.01);
    glow = mix(glow, glow * tintColor.rgb * 1.6, colorize * 0.01);
    if (highlightOnly > 0.5) {
        float a = clamp(fx_luma(glow) * (opacity * 0.01), 0.0, 1.0);
        return fx_out(vec4(glow, a));
    }
    vec3 blended = fx_blend(base.rgb, base.rgb + glow, own_blend_mode(blendMode));
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, blended, k);
    float a = clamp(max(src.a, fx_luma(glow) * k), 0.0, 1.0);
    return fx_out(vec4(col, a));
}
"""),
    ],
    margin=960,
))

# ==========================================================================
# 10. Radical Blur
# ==========================================================================
PLUGINS.append(plug(
    "radical-blur", "Radical Blur", "Frischluft Blur",
    "Radial zoom and spin blur around a centre point, with protected "
    "inner radius, outer falloff, sample dithering and chromatic "
    "streak weighting for speed and vortex looks.",
    [
        P("centrePoint", "Centre Point", [0.5, 0.5]),
        E("blurMode", "Blur Mode", ["Zoom", "Spin", "Zoom + Spin"], 0),
        F("zoomAmount", "Zoom Amount (%)", 22, 0, 200),
        A("spinAngle", "Spin Angle", 24),
        E("quality", "Quality", QUALITY_OPTS, 2),
        F("falloff", "Sample Falloff", 1.6, 0, 6),
        F("innerRadius", "Protected Inner Radius (px)", 60, 0, 1200),
        F("innerSoftness", "Inner Softness (px)", 140, 0, 1200),
        F("outerRadius", "Outer Radius (px)", 900, 10, 3000),
        F("outerSoftness", "Outer Softness (px)", 320, 0, 2000),
        B("reverseDirection", "Reverse Direction"),
        F("chromatic", "Chromatic Streaks (%)", 14, 0, 100),
        F("highlightBoost", "Highlight Boost (%)", 35, 0, 300),
        F("saturation", "Saturation (%)", 108, 0, 300),
        F("gammaExpand", "Streak Gamma", 1.25, 0.5, 3),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
        F("sampleJitter", "Sample Jitter (%)", 35, 0, 100),
        B("animateJitter", "Animate Jitter", True),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("protectAlpha", "Protect Alpha Edges", True),
        F("centreDrift", "Centre Drift (px)", 0, 0, 500),
        F("centreDriftSpeed", "Centre Drift Speed (Hz)", 0.2, 0, 5),
        E("sampleDistribution", "Sample Distribution", ["Linear",
           "Ease In (Outer)", "Ease Out (Centre)", "Centre Weighted"], 0),
        C("streakTint", "Streak Tint", "#FFFFFF"),
        F("streakTintAmount", "Streak Tint Amount (%)", 0, 0, 100),
        F("highlightThreshold", "Highlight Threshold (%)", 55, 0, 100),
        F("darkStreakAmount", "Dark Streak Boost (%)", 0, 0, 300),
        F("blurAsymmetry", "Blur Asymmetry (%)", 0, -100, 100),
        F("centreGlow", "Centre Glow (%)", 0, 0, 300),
        F("centreGlowSize", "Centre Glow Size (px)", 160, 1, 1000),
        F("trailDecay", "Trail Decay (%)", 20, 0, 100),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Speed Zoom Burst", zoomAmount=55, innerRadius=90,
               innerSoftness=220, chromatic=35, quality=3),
        preset("Vortex Spin", blurMode=1, spinAngle=65, innerRadius=40,
               saturation=125),
        preset("Zoom Spin Tunnel", blurMode=2, zoomAmount=38, spinAngle=38,
               innerRadius=120, highlightBoost=90),
        preset("Subtle Focus Pull", zoomAmount=7, innerRadius=180,
               innerSoftness=420, opacity=85),
        preset("Action Pan Streaks", zoomAmount=80, centrePoint=[0.2, 0.5],
               innerRadius=30, chromatic=55),
        preset("Dreamy Halo Spin", blurMode=1, spinAngle=18,
               innerRadius=260, innerSoftness=380, highlightBoost=140,
               gammaExpand=1.8),
        preset("Reverse Implosion", zoomAmount=45, reverseDirection=True,
               innerRadius=70),
        preset("Wandering Vortex Centre", blurMode=1, spinAngle=52,
               centreDrift=150, centreDriftSpeed=0.14, innerRadius=80),
        preset("Outer Weighted Speed Lines", sampleDistribution=1,
               zoomAmount=65, trailDecay=8, chromatic=48, quality=3),
        preset("One-Sided Motion Trail", blurAsymmetry=85, zoomAmount=48,
               trailDecay=55, sampleDistribution=2),
        preset("Dark Streak Noir Spin", blurMode=1, spinAngle=44,
               darkStreakAmount=180, highlightBoost=0, saturation=55,
               vignetteAmount=50),
        preset("Golden Centre Burst", centreGlow=140, centreGlowSize=240,
               streakTint="#FFB35C", streakTintAmount=60, zoomAmount=42,
               bloomAmount=55),
        preset("Centre Weighted Dream Zoom", sampleDistribution=3,
               zoomAmount=30, innerRadius=200, innerSoftness=420,
               highlightBoost=120, gradeBrightness=105),
    ],
    [
        (1.0, OWN_COMMON + OWN_EDGE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 px = fx_px(uv);
    vec2 centre = fx_px(centrePoint) + vec2(
        cos(aurea.time.x * centreDriftSpeed * 6.2831853),
        sin(aurea.time.x * centreDriftSpeed * 5.213)) * centreDrift;
    vec2 rel = px - centre;
    float dist = length(rel);
    float innerK = smoothstep(innerRadius, innerRadius + max(innerSoftness, 1.0), dist);
    float outerK = 1.0 - smoothstep(outerRadius, outerRadius + max(outerSoftness, 1.0), dist);
    float amountK = innerK * outerK;
    int taps = own_taps(quality);
    int mode = int(floor(blurMode + 0.5));
    float dirSign = reverseDirection > 0.5 ? -1.0 : 1.0;
    float frameSeed = animateJitter > 0.5 ? floor(aurea.time.y) : 0.0;
    float jitter = (fx_hash(floor(px) + vec2(seed, frameSeed)) - 0.5)
                 * (sampleJitter * 0.01);
    vec4 sum = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= taps) break;
        float t = float(i) / float(taps - 1) - 0.5 + jitter / float(taps);
        int distMode = int(floor(sampleDistribution + 0.5));
        if (distMode == 1) t = sign(t) * pow(abs(t) * 2.0, 1.7) * 0.5;
        else if (distMode == 2) t = sign(t) * sqrt(abs(t) * 2.0) * 0.5;
        else if (distMode == 3) t *= 0.55;
        t += (blurAsymmetry * 0.01) * 0.5;
        float w = pow(max(1.0 - abs(t) * 2.0, 0.0), falloff) + 0.03;
        w *= exp(-abs(t) * (trailDecay * 0.01) * 3.0);
        vec2 sampleRel = rel;
        if (mode == 0 || mode == 2) {
            sampleRel *= 1.0 + t * (zoomAmount * 0.01) * dirSign * amountK * 2.0;
        }
        if (mode == 1 || mode == 2) {
            sampleRel = fx_rot(sampleRel, t * spinAngle * dirSign * amountK * 2.0);
        }
        vec2 sampleUv = fx_uv(centre + sampleRel);
        vec2 euv = own_edge_uv(sampleUv, edgeMode);
        vec4 c = fx_src(euv);
        if (int(floor(edgeMode + 0.5)) == 0) c *= own_inside(sampleUv);
        float hi = smoothstep(highlightThreshold * 0.01, 1.0,
                              fx_luma(c.rgb));
        w *= 1.0 + (highlightBoost * 0.01) * hi;
        w *= 1.0 + (darkStreakAmount * 0.01)
             * (1.0 - clamp(fx_luma(c.rgb), 0.0, 1.0));
        vec3 rgb = pow(max(c.rgb, vec3(0.0)), vec3(max(gammaExpand, 0.2)));
        float chroma = chromatic * 0.01;
        rgb *= vec3(1.0 + chroma * t * 1.6, 1.0, 1.0 - chroma * t * 1.6);
        rgb = mix(rgb, rgb * streakTint.rgb * 1.5,
                  (streakTintAmount * 0.01) * clamp(abs(t) * 2.0, 0.0, 1.0));
        sum += vec4(rgb, c.a) * w;
        wsum += w;
    }
    vec4 blurred = sum / max(wsum, 1e-5);
    blurred.rgb = pow(max(blurred.rgb, vec3(0.0)),
                      vec3(1.0 / max(gammaExpand, 0.2)));
    if (centreGlow > 0.5) {
        vec3 centreBright = fx_bright(fx_src(centrePoint), 0.35, 0.45).rgb;
        float glowFall = exp(-dist / max(centreGlowSize, 1.0));
        blurred.rgb += centreBright * glowFall * (centreGlow * 0.01) * 0.8;
    }
    float k = amountK * (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec4 col = mix(src, blurred, clamp(k, 0.0, 1.0));
    vec4 straight = fx_straight(col);
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    if (protectAlpha > 0.5) straight.a = max(straight.a, src.a * (1.0 - k * 0.5));
    return fx_out(straight);
}
"""),
    ],
    margin=512,
))

# ==========================================================================
# 11. Volumetrics
# ==========================================================================
PLUGINS.append(plug(
    "volumetrics", "Volumetrics", "Frischluft Light",
    "Volumetric light rays marched from a light position through the "
    "bright parts of the layer, with density, decay, weight, exposure, "
    "dust modulation and occlusion.",
    [
        P("lightPos", "Light Position", [0.5, 0.32]),
        F("density", "Density (%)", 82, 0, 200),
        F("decay", "Decay (%)", 94, 50, 100),
        F("weight", "Weight (%)", 55, 0, 200),
        F("exposure", "Exposure (%)", 95, 0, 400),
        F("threshold", "Threshold (%)", 42, 0, 100),
        F("thresholdSoftness", "Threshold Softness (%)", 40, 0, 100),
        C("rayTint", "Ray Tint", "#FFE9C4"),
        F("colorize", "Colorize (%)", 35, 0, 100),
        E("quality", "Quality", ["Fast (16 samples)", "Medium (24 samples)",
           "High (32 samples)", "Ultra (48 samples)"], 2),
        F("occlusion", "Occlusion by Layer (%)", 45, 0, 100),
        F("radiusFalloff", "Radius Falloff (px)", 850, 50, 3000),
        F("centreGlow", "Centre Glow (%)", 55, 0, 300),
        F("centreGlowSize", "Centre Glow Size (px)", 130, 1, 900),
        F("saturation", "Saturation (%)", 108, 0, 300),
        F("dustAmount", "Dust Modulation (%)", 22, 0, 100),
        F("dustScale", "Dust Scale", 3.2, 0.2, 20),
        F("dustSpeed", "Dust Drift Speed", 0.12, -2, 2),
        F("flicker", "Flicker (%)", 0, 0, 100),
        F("chromatic", "Chromatic Rays (%)", 12, 0, 100),
        F("highlightClamp", "Highlight Clamp", 2.2, 0.1, 8),
        E("blendMode", "Blend Mode", BLEND_OPTS, 0),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("raysOnly", "Rays Only (Show Rays)"),
        F("raySoftness", "Ray Source Softness (px)", 18, 0, 200),
        F("shaftAmount", "Shaft Modulation (%)", 0, 0, 100),
        F("shaftFrequency", "Shaft Frequency", 9, 1, 40),
        F("shaftSpeed", "Shaft Drift Speed", 0.15, -3, 3),
        F("shadowSoftness", "Occlusion Softness (px)", 30, 0, 300),
        P("secondLightPos", "Second Light Position", [0.22, 0.2]),
        F("secondLightIntensity", "Second Light (%)", 0, 0, 300),
        C("secondLightColor", "Second Light Colour", "#9FD0FF"),
        F("fogAmount", "Atmospheric Fog (%)", 0, 0, 100),
        C("fogColor", "Fog Colour", "#B8C4CC"),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("God Rays Through Window", lightPos=[0.78, 0.18],
               density=95, decay=96, exposure=130, threshold=35),
        preset("Forest Canopy Shafts", lightPos=[0.35, 0.08],
               rayTint="#DFFFC9", colorize=45, dustAmount=55,
               density=88, threshold=48),
        preset("Stage Spotlight Haze", lightPos=[0.5, 0.05],
               centreGlow=110, exposure=115, threshold=55,
               rayTint="#CFE4FF"),
        preset("Underwater Light Shafts", rayTint="#9FE8FF", colorize=65,
               dustAmount=40, dustSpeed=0.3, decay=97, density=100),
        preset("Subtle Atmosphere", exposure=45, threshold=30,
               centreGlow=25, opacity=80),
        preset("Dramatic Cathedral Rays", exposure=175, density=105,
               decay=92, threshold=52, centreGlow=90),
        preset("Rays Only Element", raysOnly=True, exposure=140),
        preset("Shafted Forest Light", shaftAmount=65, shaftFrequency=13,
               shaftSpeed=0.2, lightPos=[0.4, 0.06], dustAmount=50,
               rayTint="#E2FFC4"),
        preset("Twin Stage Lights", secondLightIntensity=95,
               secondLightPos=[0.16, 0.12], lightPos=[0.84, 0.12],
               centreGlow=80, exposure=120),
        preset("Foggy Morning Rays", fogAmount=55, fogColor="#C8D2D8",
               exposure=80, threshold=30, raySoftness=55,
               gradeBrightness=104),
        preset("Soft Window Glow Rays", raySoftness=90, shadowSoftness=120,
               density=70, exposure=95, occlusion=65),
        preset("Underwater Shaft Dance", shaftAmount=80, shaftFrequency=7,
               shaftSpeed=0.45, rayTint="#8FE8FF", colorize=70,
               fogAmount=40, fogColor="#1E5A6E"),
        preset("Hard Cathedral Shafts", shaftAmount=45, shaftFrequency=5,
               raySoftness=4, shadowSoftness=8, exposure=185,
               threshold=55, vignetteAmount=45),
    ],
    [
        (0.25, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = fx_src(uv);
    if (raySoftness > 0.5) {
        c += fx_src(uv + fx_uv(vec2(raySoftness, 0.0)));
        c += fx_src(uv - fx_uv(vec2(raySoftness, 0.0)));
        c += fx_src(uv + fx_uv(vec2(0.0, raySoftness)));
        c += fx_src(uv - fx_uv(vec2(0.0, raySoftness)));
        c *= 0.2;
    }
    c.rgb = min(c.rgb, vec3(highlightClamp));
    c = fx_bright(c, threshold * 0.01,
                  max(thresholdSoftness * 0.01, 0.001));
    float occ = fx_src(lightPos).a;
    occ += fx_src(lightPos + fx_uv(vec2(shadowSoftness, 0.0))).a;
    occ += fx_src(lightPos - fx_uv(vec2(shadowSoftness, 0.0))).a;
    occ += fx_src(lightPos + fx_uv(vec2(0.0, shadowSoftness))).a;
    occ += fx_src(lightPos - fx_uv(vec2(0.0, shadowSoftness))).a;
    occ *= 0.2;
    c *= 1.0 - occ * (occlusion * 0.01) * 0.35;
    return c;
}
"""),
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 base = fx_straight(src);
    int samples = 32;
    if (quality < 0.5) samples = 16;
    else if (quality < 1.5) samples = 24;
    else if (quality > 2.5) samples = 48;
    vec2 delta = (uv - lightPos) * (density * 0.01) / float(samples);
    vec2 coord = uv;
    float illum = 1.0;
    vec3 rays = vec3(0.0);
    float chroma = chromatic * 0.01;
    for (int i = 0; i < 48; ++i) {
        if (i >= samples) break;
        coord -= delta;
        vec4 s = textureLod(fxa, coord, 0.0);
        vec3 sc = s.rgb * vec3(1.0 + chroma * 0.25, 1.0, 1.0 - chroma * 0.25);
        rays += sc * illum * (weight * 0.01);
        illum *= decay * 0.01;
    }
    rays *= (exposure * 0.01) * 0.28 * 32.0 / float(samples);
    float distPx = length(fx_px(uv) - fx_px(lightPos));
    rays *= exp(-distPx / max(radiusFalloff, 1.0));
    float dust = fx_fbm(uv * dustScale * 4.0
        + vec2(aurea.time.x * dustSpeed, seed * 0.01), 4);
    rays *= 1.0 + (dust - 0.5) * (dustAmount * 0.01) * 1.6;
    float flick = 1.0 + (flicker * 0.01) * 0.4
        * sin(aurea.time.x * 7.0 + fx_hash1(seed) * 6.2831853);
    rays *= flick;
    float glowD = distPx / max(centreGlowSize, 1.0);
    rays += rayTint.rgb * exp(-glowD * glowD * 1.8) * (centreGlow * 0.01) * 0.55;
    if (shaftAmount > 0.5) {
        float shaftAng = atan(uv.y - lightPos.y, uv.x - lightPos.x);
        float shaft = 0.5 + 0.5 * sin(shaftAng * shaftFrequency
            + aurea.time.x * shaftSpeed * 6.2831853 + seed);
        rays *= 1.0 - (shaftAmount * 0.01) * 0.75 * (1.0 - shaft);
    }
    if (secondLightIntensity > 0.5) {
        float d2 = length(fx_px(uv) - fx_px(secondLightPos));
        float g2 = exp(-d2 / max(centreGlowSize * 1.6, 1.0));
        rays += secondLightColor.rgb * g2
              * (secondLightIntensity * 0.01) * 0.6;
        vec2 delta2 = (uv - secondLightPos) * 0.5;
        vec4 s2 = textureLod(fxa, uv - delta2 * 0.35, 0.0);
        rays += secondLightColor.rgb * s2.rgb
              * (secondLightIntensity * 0.01) * 0.35 * g2;
    }
    rays = own_sat(max(rays, vec3(0.0)), saturation * 0.01);
    rays = mix(rays, rays * rayTint.rgb * 1.7, colorize * 0.01);
    if (raysOnly > 0.5) {
        float a = clamp(fx_luma(rays) * (opacity * 0.01), 0.0, 1.0);
        return fx_out(vec4(rays, a));
    }
    if (fogAmount > 0.5) {
        float fogK = (fogAmount * 0.01)
            * clamp(distPx / max(radiusFalloff, 1.0), 0.0, 1.0) * 0.75;
        base.rgb = mix(base.rgb, fogColor.rgb, fogK * base.a);
    }
    vec3 blended = fx_blend(base.rgb, base.rgb + rays, own_blend_mode(blendMode));
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, blended, k);
    float a = clamp(max(src.a, fx_luma(rays) * k), 0.0, 1.0);
    return fx_out(vec4(col, a));
}
"""),
    ],
    margin=768,
))

# ==========================================================================
# 12. Out of Focus
# ==========================================================================
PLUGINS.append(plug(
    "out-of-focus", "Out of Focus", "Frischluft Blur",
    "Camera defocus blur with shaped aperture bokeh, highlight gain, "
    "gamma-correct gathering, edge handling and optional radial focus "
    "falloff toward the frame edges.",
    [
        F("radius", "Defocus Radius (px)", 34, 0, 300),
        E("bokehShape", "Aperture Shape", BOKEH_OPTS, 1),
        A("bokehRotation", "Aperture Rotation"),
        F("highlightGain", "Highlight Gain (%)", 120, 0, 500),
        F("highlightThreshold", "Highlight Threshold (%)", 58, 0, 100),
        F("gammaCorrection", "Gamma Correction", 1.9, 0.5, 3.5),
        E("edgeMode", "Edge Handling", ["Bleed Colour", "Protect Alpha",
           "Darken Edges", "Extend Edge Pixels"], 0),
        F("edgeAmount", "Edge Amount (%)", 70, 0, 100),
        F("chromatic", "Chromatic Aberration (%)", 16, 0, 100),
        F("saturation", "Saturation (%)", 106, 0, 300),
        F("contrast", "Contrast (%)", 102, 0, 300),
        F("brightness", "Brightness (%)", 101, 0, 300),
        B("radialFocus", "Radial Focus Falloff"),
        P("focusCentre", "Focus Centre", [0.5, 0.5]),
        F("focusRadius", "Sharp Centre Radius (px)", 320, 0, 2000),
        F("focusSoftness", "Focus Softness (px)", 380, 0, 2000),
        F("edgeBlurBoost", "Frame Edge Blur (%)", 35, 0, 200),
        E("quality", "Quality", QUALITY_OPTS, 2),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("viewBlurMap", "View Blur Map"),
        F("apertureAspect", "Aperture Aspect (%)", 100, 20, 300),
        F("bokehEdgeBright", "Bokeh Edge Brightness (%)", 20, 0, 200),
        F("onionRing", "Onion Ring Bokeh (%)", 0, 0, 100),
        F("radiusPulse", "Defocus Pulse (%)", 0, 0, 100),
        F("radiusPulseSpeed", "Pulse Speed (Hz)", 0.35, 0, 6),
        C("bokehTint", "Bokeh Tint", "#FFFFFF"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 0, 0, 100),
        F("highlightClamp", "Highlight Clamp", 3.2, 0.1, 8),
        E("focusMode", "Focus Falloff Mode", ["Radial", "Tilt-Shift Band",
           "Vertical Band"], 0),
        A("bandAngle", "Band Angle"),
        F("catEyeAmount", "Cat-Eye Bokeh (%)", 0, 0, 100),
        F("blurMapGamma", "Blur Map Gamma", 1.0, 0.3, 3),
        I("seed", "Random Seed", 0, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Creamy Portrait Defocus", radius=52, bokehShape=0,
               highlightGain=150, gammaCorrection=2.2),
        preset("Hexagonal Night Defocus", radius=64, bokehShape=1,
               highlightGain=280, highlightThreshold=42),
        preset("Tilted Focus Plane", radialFocus=True, focusRadius=240,
               focusSoftness=300, radius=70),
        preset("Gentle Soft Focus", radius=13, opacity=72,
               highlightGain=60, brightness=104),
        preset("Anamorphic Oval Bokeh", radius=46, bokehShape=2,
               chromatic=42, saturation=118),
        preset("Background Plate Blur", radius=95, quality=3,
               edgeMode=1, edgeAmount=90),
        preset("Check Blur Map", viewBlurMap=True, radialFocus=True),
        preset("Soap Bubble Defocus", bokehEdgeBright=180, onionRing=40,
               radius=58, highlightGain=190),
        preset("Cat-Eye Vintage Lens", catEyeAmount=75, apertureAspect=80,
               radius=55, vignetteAmount=48, grainAmount=15),
        preset("Breathing Defocus Pull", radiusPulse=60,
               radiusPulseSpeed=0.22, radius=48, radialFocus=True,
               focusRadius=280),
        preset("Tilt Band Miniature Defocus", radialFocus=True,
               focusMode=1, bandAngle=12, focusRadius=150,
               focusSoftness=260, radius=72, saturation=135),
        preset("Warm Bokeh Wash", bokehTint="#FFB35C", bokehTintAmount=62,
               radius=66, bloomAmount=55, gradeTemperature=22),
        preset("Hard Edge Defocus Map", radialFocus=True, blurMapGamma=2.0,
               focusRadius=260, focusSoftness=140, radius=80),
    ],
    [
        (0.5, OWN_COMMON + OWN_BOKEH + r"""
vec4 aurea_main(vec2 uv) {
    int taps = own_taps(quality);
    float rot = bokehRotation + fx_hash1(seed) * 0.01;
    float pulseR = radius * (1.0
        + sin(aurea.time.x * radiusPulseSpeed * 6.2831853)
          * (radiusPulse * 0.01) * 0.6);
    float edgeDist = clamp(length(uv - vec2(0.5)) * 1.4142, 0.0, 1.0);
    float aspect = (apertureAspect * 0.01)
        * (1.0 - (catEyeAmount * 0.01) * edgeDist * 0.65);
    vec4 c = own_bokeh(uv, pulseR, taps, bokehShape, rot,
                       highlightGain * 0.01, highlightThreshold * 0.01,
                       gammaCorrection, chromatic * 0.01,
                       aspect, bokehEdgeBright * 0.01, onionRing * 0.01);
    c.rgb = min(c.rgb, vec3(highlightClamp));
    int em = int(floor(edgeMode + 0.5));
    if (em == 3) {
        vec4 ext = fx_src(clamp(uv, vec2(0.02), vec2(0.98)));
        c = mix(c, ext, (edgeAmount * 0.01) * (1.0 - fx_inlayer(uv)));
    }
    return c;
}
"""),
        (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 blurred = textureLod(fxa, uv, 0.0);
    float blurK = 1.0;
    if (radialFocus > 0.5) {
        vec2 relPx = fx_px(uv) - fx_px(focusCentre);
        int fmode = int(floor(focusMode + 0.5));
        float d;
        if (fmode == 1) d = abs(dot(relPx, fx_dir(bandAngle)));
        else if (fmode == 2) d = abs(relPx.x);
        else d = length(relPx);
        blurK = smoothstep(focusRadius, focusRadius + max(focusSoftness, 1.0), d);
    }
    vec2 centred = uv - vec2(0.5);
    float edge = clamp(length(centred) * 1.6, 0.0, 1.0);
    blurK = clamp(blurK + edge * edge * (edgeBlurBoost * 0.01) * 0.3, 0.0, 1.0);
    blurK = pow(blurK, blurMapGamma);
    if (viewBlurMap > 0.5) {
        return fx_out(vec4(vec3(blurK), max(src.a, 0.001)));
    }
    blurred.rgb = mix(blurred.rgb, blurred.rgb * bokehTint.rgb * 1.5,
                      (bokehTintAmount * 0.01) * blurK);
    float k = blurK * (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec4 col = mix(src, blurred, clamp(k, 0.0, 1.0));
    vec4 straight = fx_straight(col);
    int em = int(floor(edgeMode + 0.5));
    float ea = edgeAmount * 0.01;
    if (em == 1) {
        straight.a = max(straight.a, src.a * ea + straight.a * (1.0 - ea));
    } else if (em == 2) {
        float edgeDark = smoothstep(0.0, 0.55, src.a) ;
        straight.rgb *= mix(1.0, 0.55 + 0.45 * edgeDark, ea * k);
    } else if (em == 0) {
        straight.a = max(straight.a, blurred.a * k * ea);
    }
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    straight.rgb = (straight.rgb - vec3(0.18)) * (contrast * 0.01) + vec3(0.18);
    straight.rgb *= brightness * 0.01;
    return fx_out(straight);
}
"""),
    ],
    margin=384,
))


# ---- writer --------------------------------------------------------------
def descriptions(name, summary):
    en = (f"{summary} Independent counterpart of the Frischluft tool "
          f"\"{name}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by Frischluft.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" "
          f"da Frischluft para o AUREA, escrito do zero. Sem vinculo "
          f"com a Frischluft.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


def validate_local(p):
    assert 40 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) >= 12, p["slug"]
    assert len(p["category"]) <= 32, p["category"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32, q
    for pr in p["presets"]:
        for key, val in pr["set"].items():
            assert key in by_id, (p["slug"], pr["name"], key)
            q = by_id[key]
            if q["type"] in ("float", "int", "angle"):
                assert q["min"] <= val <= q["max"], (p["slug"], key, val)
            elif q["type"] == "enum":
                assert 0 <= val < len(q["options"]), (p["slug"], key, val)
            elif q["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (p["slug"], key, val)
            elif q["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (p["slug"], key)
            elif q["type"] == "bool":
                assert isinstance(val, bool), (p["slug"], key, val)


def main():
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        n = len(p["passes"])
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
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 own_effect_main(vec2 uv)")
                body = body.rstrip() + "\n" + OWN_FINISH
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/frischluft.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.frischluft.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(p["name"], p["summary"]),
            "category": p["category"],
            "kind": "shader",
            "params": p["params"],
            "presets": p["presets"],
            "passes": passes,
            "margin": p["margin"],
        }
        # App rejects empty preset sets: list all defaults explicitly.
        for _pr in manifest.get("presets", []):
            if not _pr.get("set"):
                _pr["set"] = {_p["id"]: _p["default"] for _p in manifest["params"]
                              if _p["type"] not in ("curve", "gradient", "layerImage", "layer")
                              and "default" in _p}
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        print(f"{p['slug']}: {len(p['params'])} params, "
              f"{len(p['presets'])} presets, {n} pass(es), margin {p['margin']}")


if __name__ == "__main__":
    main()
