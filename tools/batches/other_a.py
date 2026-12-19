#!/usr/bin/env python3
"""Generator: Batch 2c "Other A" (10 effects) for AUREA.

Bendio, Color Llama, Colour Scheme Generator, Composite Brush, DehancerPro,
Despill Maestro, Diopter, Dust Transition, FluidMap, Furikake.
Independent, from-scratch shader counterparts. Quality bar: 50-65 functional
params and 14 presets per effect (docs/PLUGIN_SPEC.md).
Run: python3 tools/batches/other_a.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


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


EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY_OPTS = ["Fast", "Medium", "High", "Ultra"]

# ---- common pro finish section (20 params, neutral defaults) -------------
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
      ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"], 0),
    F("masterMix", "Master Mix With Original (%)", 100, 0, 100),
]

OWN_COMMON = r"""
vec3 own_sat(vec3 q_c, float q_amt) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_amt), vec3(0.0));
}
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
int own_taps(float q_q) {
    int q_i = int(floor(q_q + 0.5));
    if (q_i == 0) return 12;
    if (q_i == 1) return 24;
    if (q_i == 2) return 40;
    return 56;
}
float own_time(float q_speed, float q_phase) {
    return aurea.time.x * q_speed + q_phase;
}
"""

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
        vec4 q_b = fx_bright(q_eff, q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(bloomRadius, 0.0))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv + fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_b += fx_bright(fx_src(q_uv - fx_uv(vec2(0.0, bloomRadius))), q_th, 0.25);
        q_c.rgb += (q_b.rgb / 5.0) * (bloomAmount * 0.01);
    }
    float q_temp = gradeTemperature * 0.01;
    float q_tint = gradeTint * 0.01;
    q_c.rgb *= vec3(1.0 + q_temp * 0.35, 1.0 - q_tint * 0.22, 1.0 - q_temp * 0.35);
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
        float q_p = sin(aurea.time.x * pulseSpeed * 6.2831853 + fx_hash1(seed) * 6.2831853);
        q_c.rgb *= 1.0 + q_p * (pulseAmount * 0.01) * 0.45;
    }
    if (vignetteAmount > 0.5) {
        float q_d = length(q_uv - vec2(0.5)) * 1.4142;
        float q_r = vignetteRadius * 0.01;
        float q_v = smoothstep(q_r, q_r + max(vignetteSoftness * 0.01, 0.01), q_d);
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


def plug(slug, vendor, name, category, summary, params, presets, passes, margin):
    return dict(slug=slug, vendor=vendor, name=name, category=category,
                summary=summary, params=params + [dict(q) for q in COMMON_PARAMS],
                presets=presets, passes=passes, margin=margin)


PLUGINS = []

# ------------------------------------------------------------------ Bendio
PLUGINS.append(plug(
    "bendio", "bendio", "Bendio", "Bendio Distort",
    "Bend, twist, wave, squeeze and fisheye warping around a movable centre, "
    "with noise warp, chromatic split, motion softening and animated bend.",
    [
        F("bendAmount", "Bend Amount (%)", 35, -200, 200),
        A("bendAngle", "Bend Direction", 0),
        P("centerPoint", "Centre", [0.5, 0.5]),
        F("bendRadius", "Bend Radius (px)", 620, 40, 3000),
        F("bendFalloff", "Bend Falloff", 1.4, 0.2, 6),
        E("bendMode", "Warp Mode",
          ["Arc Bend", "Twist", "Wave", "Squeeze", "Fisheye", "Pinch", "Combined"], 6),
        F("twistAmount", "Twist (deg)", 28, -360, 360),
        F("twistFalloff", "Twist Falloff", 1.2, 0.2, 6),
        F("waveAmount", "Wave Amount (px)", 14, 0, 300),
        F("waveLength", "Wave Length (px)", 260, 20, 2000),
        F("waveSpeed", "Wave Speed (cycles/s)", 0.6, 0, 8),
        A("waveAngle", "Wave Direction", 90),
        F("squeezeX", "Squeeze X (%)", 0, -90, 200),
        F("squeezeY", "Squeeze Y (%)", 0, -90, 200),
        F("pinchAmount", "Pinch (%)", 0, -100, 100),
        F("bulgeAmount", "Bulge (%)", 12, -100, 200),
        F("offsetX", "Offset X (px)", 0, -1000, 1000),
        F("offsetY", "Offset Y (px)", 0, -1000, 1000),
        A("rotationAmount", "Rotation"),
        F("scaleAmount", "Scale (%)", 100, 10, 400),
        F("noiseWarp", "Noise Warp (px)", 6, 0, 200),
        F("noiseScale", "Noise Scale (px)", 220, 20, 1200),
        F("noiseSpeed", "Noise Speed", 0.35, 0, 5),
        F("chromaSplit", "Chromatic Split (px)", 2, 0, 80),
        A("chromaAngle", "Chromatic Direction", 0),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
        F("blurAmount", "Motion Softening (px)", 0, 0, 60),
        E("blurQuality", "Quality", QUALITY_OPTS, 1),
        F("alphaFeather", "Alpha Feather (%)", 0, 0, 100),
        B("invertWarp", "Invert Warp"),
        B("animateBend", "Animate Bend", True),
        F("animSpeed", "Animation Speed (Hz)", 0.4, 0, 8),
        F("animPhase", "Animation Phase", 0, 0, 1),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 7, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Gentle Arc", bendAmount=22, bendMode=0, twistAmount=0, waveAmount=0, bulgeAmount=0),
        preset("Hard Bend", bendAmount=120, bendMode=0, bendRadius=420, chromaSplit=6),
        preset("Spiral Twist", bendMode=1, twistAmount=160, twistFalloff=0.8, bendAmount=0),
        preset("Counter Twist", bendMode=1, twistAmount=-220, twistFalloff=2.2, rotationAmount=18),
        preset("Ocean Wave", bendMode=2, waveAmount=42, waveLength=340, waveSpeed=1.4, bendAmount=0),
        preset("Heat Shimmer", bendMode=2, waveAmount=7, waveLength=90, noiseWarp=16, noiseSpeed=1.8),
        preset("Squash Stretch", bendMode=3, squeezeX=38, squeezeY=-24, bendAmount=0),
        preset("Fisheye Lens", bendMode=4, bulgeAmount=85, bendRadius=520, chromaSplit=9),
        preset("Pinch Centre", bendMode=5, pinchAmount=72, bendRadius=380),
        preset("Jelly Wobble", bendMode=6, bendAmount=48, waveAmount=26, animSpeed=1.6, blurAmount=6),
        preset("Glitch Bend", bendMode=6, bendAmount=90, noiseWarp=42, chromaSplit=18, grainAmount=22),
        preset("Slow Breathing", bendMode=6, bulgeAmount=30, animSpeed=0.18, vignetteAmount=28),
        preset("Poster Warp", bendMode=6, bendAmount=65, twistAmount=70, gradeSaturation=135, gradeContrast=118),
    ],
    [(1.0, OWN_COMMON + r"""
vec2 bendio_warp(vec2 q_uv, float q_anim) {
    vec2 q_px = fx_px(q_uv);
    vec2 q_ctr = fx_px(centerPoint);
    vec2 q_d = q_px - q_ctr;
    float q_r = length(q_d);
    float q_fall = exp(-pow(q_r / max(bendRadius, 1.0), bendFalloff));
    float q_amt = bendAmount * 0.01 * q_anim;
    int q_mode = int(floor(bendMode + 0.5));
    vec2 q_out = q_d;
    if (q_mode == 0 || q_mode == 6) {
        vec2 q_dir = fx_dir(bendAngle);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_along = dot(q_d, q_dir);
        float q_side = dot(q_d, q_perp);
        q_side -= q_amt * 240.0 * q_fall * sin(q_along / max(bendRadius, 1.0) * 1.57);
        q_out = q_dir * q_along + q_perp * q_side;
    }
    if (q_mode == 1 || q_mode == 6) {
        float q_tw = radians(twistAmount) * q_anim
                   * exp(-pow(q_r / max(bendRadius, 1.0), twistFalloff));
        q_out = fx_rot(q_out, q_tw);
    }
    if (q_mode == 2 || q_mode == 6) {
        vec2 q_wdir = fx_dir(waveAngle);
        float q_ph = dot(q_d, q_wdir) / max(waveLength, 1.0) * 6.2831853
                   - aurea.time.x * waveSpeed * 6.2831853;
        q_out += vec2(-q_wdir.y, q_wdir.x) * sin(q_ph) * waveAmount * q_fall;
    }
    if (q_mode == 3 || q_mode == 6) {
        q_out.x *= 1.0 + squeezeX * 0.01 * q_fall;
        q_out.y *= 1.0 + squeezeY * 0.01 * q_fall;
    }
    if (q_mode == 4 || q_mode == 6) {
        float q_b = 1.0 + bulgeAmount * 0.01 * q_fall;
        q_out /= max(q_b, 0.05);
    }
    if (q_mode == 5 || q_mode == 6) {
        float q_p = 1.0 - pinchAmount * 0.01 * q_fall;
        q_out *= clamp(q_p, 0.05, 3.0);
    }
    q_out = fx_rot(q_out, rotationAmount);
    q_out /= max(scaleAmount * 0.01, 0.01);
    if (noiseWarp > 0.01) {
        vec2 q_np = q_px / max(noiseScale, 1.0) + float(seed) * 0.37;
        float q_t = aurea.time.x * noiseSpeed;
        vec2 q_n = vec2(fx_fbm(q_np + vec2(q_t, 0.0), 4),
                        fx_fbm(q_np + vec2(31.7, q_t), 4)) - vec2(0.5);
        q_out += q_n * noiseWarp * 2.0 * q_fall;
    }
    vec2 q_res = q_ctr + q_out + vec2(offsetX, offsetY);
    if (invertWarp > 0.5) q_res = q_px * 2.0 - q_res;
    return fx_uv(q_res);
}
vec4 aurea_main(vec2 uv) {
    float anim = 1.0;
    if (animateBend > 0.5) {
        anim = 0.72 + 0.28 * sin((aurea.time.x * animSpeed + animPhase) * 6.2831853);
    }
    vec2 wuv = bendio_warp(uv, anim);
    vec2 coff = fx_uv(fx_dir(chromaAngle) * chromaSplit);
    vec4 col;
    if (blurAmount > 0.25) {
        int taps = own_taps(blurQuality);
        vec4 acc = vec4(0.0);
        for (int i = 0; i < 56; ++i) {
            if (i >= taps) break;
            float t = (float(i) + 0.5) / float(taps);
            float ang = float(i) * 2.39996323;
            vec2 off = fx_uv(vec2(cos(ang), sin(ang)) * blurAmount * sqrt(t));
            acc += fx_src(own_edge_uv(wuv + off, edgeMode));
        }
        col = acc / float(taps);
    } else {
        col = fx_src(own_edge_uv(wuv, edgeMode));
    }
    if (chromaSplit > 0.05) {
        float rr = fx_src(own_edge_uv(wuv + coff, edgeMode)).r;
        float bb = fx_src(own_edge_uv(wuv - coff, edgeMode)).b;
        col = vec4(rr, col.g, bb, col.a);
    }
    if (alphaFeather > 0.5) {
        float d = length(uv - centerPoint) * 1.4142;
        col.a *= 1.0 - smoothstep(1.0 - alphaFeather * 0.01, 1.15, d);
    }
    vec4 src = fx_src(uv);
    return mix(src, col, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=420,
))

# -------------------------------------------------------------- Color Llama
PLUGINS.append(plug(
    "color-llama", "color-llama", "Color Llama", "Color Llama Color",
    "Extract a palette from the image itself or build one by colour harmony, "
    "then remap the picture onto it with posterise, dither and swatch views.",
    [
        I("paletteCount", "Palette Colours", 6, 2, 8),
        E("paletteMode", "Palette Source",
          ["Extracted From Image", "Harmony", "Custom Colours", "Duotone", "Tritone"], 0),
        E("harmonyMode", "Harmony",
          ["Analogous", "Complementary", "Triadic", "Split Complementary",
           "Tetradic", "Monochrome"], 2),
        C("baseColor", "Base Colour", "#E4572E"),
        C("customColor1", "Custom Colour 1", "#173F5F"),
        C("customColor2", "Custom Colour 2", "#20639B"),
        C("customColor3", "Custom Colour 3", "#F6D55C"),
        C("customColor4", "Custom Colour 4", "#ED553B"),
        F("remapAmount", "Remap Amount (%)", 82, 0, 100),
        A("hueRotate", "Hue Rotate"),
        F("saturationBoost", "Palette Saturation (%)", 112, 0, 300),
        F("valueBoost", "Palette Brightness (%)", 102, 0, 300),
        I("posterizeSteps", "Posterise Steps", 0, 0, 32),
        F("ditherAmount", "Dither (%)", 18, 0, 100),
        F("ditherScale", "Dither Scale (px)", 3, 1, 24),
        I("regionGrid", "Extraction Grid", 4, 2, 8),
        F("extractWeight", "Extraction Saturation Bias (%)", 55, 0, 100),
        E("sortMode", "Palette Order", ["Luminance", "Hue", "Saturation", "As Found"], 0),
        F("preserveLuma", "Preserve Luminance (%)", 42, 0, 100),
        B("preserveAlpha", "Preserve Alpha", True),
        F("skinProtect", "Skin Tone Protect (%)", 25, 0, 100),
        C("shadowColor", "Shadow Tint", "#1B2A4A"),
        C("highlightColor", "Highlight Tint", "#FFF3D6"),
        F("shadowAmount", "Shadow Tint Amount (%)", 18, 0, 100),
        F("highlightAmount", "Highlight Tint Amount (%)", 14, 0, 100),
        F("curveStrength", "Contrast Curve (%)", 20, -100, 100),
        F("gammaAdjust", "Gamma", 1.0, 0.2, 3),
        F("temperature", "Temperature (%)", 0, -100, 100),
        F("matchSoftness", "Palette Match Softness (%)", 30, 0, 100),
        E("viewMode", "View", ["Result", "Palette Swatches", "Split Before/After"], 0),
        F("swatchHeight", "Swatch Height (%)", 12, 2, 60),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        B("animateHue", "Animate Hue", False),
        F("animSpeed", "Hue Animation Speed", 0.05, 0, 2),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 11, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Poster Palette", paletteCount=5, remapAmount=100, posterizeSteps=6, preserveLuma=18),
        preset("Soft Extract", paletteCount=8, remapAmount=55, matchSoftness=70, preserveLuma=65),
        preset("Triadic Pop", paletteMode=1, harmonyMode=2, baseColor="#FF5964", remapAmount=92),
        preset("Complementary Clash", paletteMode=1, harmonyMode=1, baseColor="#2EC4B6", saturationBoost=140),
        preset("Analogous Calm", paletteMode=1, harmonyMode=0, baseColor="#4361EE", remapAmount=70),
        preset("Custom Brand", paletteMode=2, paletteCount=4, remapAmount=88),
        preset("Duotone Ink", paletteMode=3, shadowColor="#101820", highlightColor="#F2AA4C", remapAmount=100),
        preset("Tritone Film", paletteMode=4, shadowAmount=42, highlightAmount=36, grainAmount=18),
        preset("Mono Scheme", paletteMode=1, harmonyMode=5, baseColor="#7B2CBF", saturationBoost=85),
        preset("Dither Print", ditherAmount=72, ditherScale=5, posterizeSteps=4, paletteCount=4),
        preset("Swatch Sheet", viewMode=1, swatchHeight=20, paletteCount=8),
        preset("Split Compare", viewMode=2, splitPosition=42),
        preset("Hue Drift", animateHue=True, animSpeed=0.12, paletteMode=1, harmonyMode=4),
    ],
    [(1.0, OWN_COMMON + r"""
vec3 llama_harmony(float q_i, float q_n) {
    vec3 q_hsv = fx_rgb2hsv(max(baseColor.rgb, vec3(0.0)));
    float q_h = q_hsv.x;
    int q_m = int(floor(harmonyMode + 0.5));
    float q_t = q_n > 1.0 ? q_i / (q_n - 1.0) : 0.0;
    if (q_m == 0) q_h += (q_t - 0.5) * 0.22;
    else if (q_m == 1) q_h += mod(q_i, 2.0) * 0.5 + floor(q_i / 2.0) * 0.045;
    else if (q_m == 2) q_h += mod(q_i, 3.0) / 3.0 + floor(q_i / 3.0) * 0.04;
    else if (q_m == 3) {
        float q_off = mod(q_i, 3.0);
        q_h += q_off < 0.5 ? 0.0 : (q_off < 1.5 ? 0.42 : 0.58);
        q_h += floor(q_i / 3.0) * 0.035;
    } else if (q_m == 4) q_h += mod(q_i, 4.0) * 0.25 + floor(q_i / 4.0) * 0.03;
    float q_s = clamp(q_hsv.y * (0.55 + 0.65 * q_t), 0.0, 1.0);
    float q_v = clamp(q_hsv.z * (0.35 + 0.85 * q_t), 0.0, 1.0);
    if (q_m == 5) { q_s = clamp(q_hsv.y * (0.25 + q_t), 0.0, 1.0); }
    return fx_hsv2rgb(vec3(fract(q_h), q_s, q_v));
}
vec3 llama_palette(float q_i, float q_n) {
    int q_mode = int(floor(paletteMode + 0.5));
    vec3 q_c;
    if (q_mode == 1) {
        q_c = llama_harmony(q_i, q_n);
    } else if (q_mode == 2) {
        int q_k = int(mod(q_i, 4.0));
        q_c = customColor1.rgb;
        if (q_k == 1) q_c = customColor2.rgb;
        if (q_k == 2) q_c = customColor3.rgb;
        if (q_k == 3) q_c = customColor4.rgb;
        q_c *= 0.55 + 0.75 * (q_n > 1.0 ? q_i / (q_n - 1.0) : 0.0);
    } else if (q_mode == 3) {
        q_c = mix(shadowColor.rgb, highlightColor.rgb,
                  q_n > 1.0 ? q_i / (q_n - 1.0) : 0.0);
    } else if (q_mode == 4) {
        float q_t = q_n > 1.0 ? q_i / (q_n - 1.0) : 0.0;
        q_c = q_t < 0.5 ? mix(shadowColor.rgb, baseColor.rgb, q_t * 2.0)
                        : mix(baseColor.rgb, highlightColor.rgb, q_t * 2.0 - 1.0);
    } else {
        float q_g = max(regionGrid, 2.0);
        float q_cell = floor(q_i * q_g * q_g / max(q_n, 1.0)
                             + fx_hash1(seed + q_i * 3.1) * 2.0);
        vec2 q_pos = (vec2(mod(q_cell, q_g), floor(q_cell / q_g)) + vec2(0.5)) / q_g;
        vec4 q_s = fx_straight(fx_src(q_pos));
        vec3 q_sat = own_sat(q_s.rgb, 1.0 + extractWeight * 0.012);
        q_c = mix(q_s.rgb, q_sat, extractWeight * 0.01);
    }
    float q_hue = hueRotate;
    if (animateHue > 0.5) q_hue += aurea.time.x * animSpeed * 6.2831853;
    if (abs(q_hue) > 0.001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + q_hue / 6.2831853);
        q_c = fx_hsv2rgb(q_hsv);
    }
    q_c = own_sat(q_c, saturationBoost * 0.01) * (valueBoost * 0.01);
    return max(q_c, vec3(0.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float n = clamp(floor(paletteCount + 0.5), 2.0, 8.0);
    vec3 pal[8];
    for (int i = 0; i < 8; ++i) pal[i] = llama_palette(float(i), n);
    int sortM = int(floor(sortMode + 0.5));
    if (sortM < 3) {
        for (int a = 0; a < 8; ++a) {
            for (int b = a + 1; b < 8; ++b) {
                if (float(b) >= n) break;
                vec3 ha = fx_rgb2hsv(pal[a]);
                vec3 hb = fx_rgb2hsv(pal[b]);
                float ka = sortM == 0 ? fx_luma(pal[a]) : (sortM == 1 ? ha.x : ha.y);
                float kb = sortM == 0 ? fx_luma(pal[b]) : (sortM == 1 ? hb.x : hb.y);
                if (kb < ka) { vec3 tmp = pal[a]; pal[a] = pal[b]; pal[b] = tmp; }
            }
        }
    }
    vec3 work = src.rgb;
    work *= vec3(1.0 + temperature * 0.0035, 1.0, 1.0 - temperature * 0.0035);
    work = pow(max(work, vec3(0.0)), vec3(1.0 / max(gammaAdjust, 0.05)));
    float lum0 = fx_luma(work);
    work = mix(work, work * (0.5 + lum0), curveStrength * 0.01);
    vec3 nearest = pal[0];
    float best = 1e9;
    vec3 soft = vec3(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 8; ++i) {
        if (float(i) >= n) break;
        vec3 d = work - pal[i];
        float dist = dot(d, d);
        if (dist < best) { best = dist; nearest = pal[i]; }
        float w = exp(-dist * mix(60.0, 4.0, matchSoftness * 0.01));
        soft += pal[i] * w;
        wsum += w;
    }
    vec3 mapped = mix(nearest, soft / max(wsum, 1e-5), matchSoftness * 0.01);
    if (posterizeSteps > 0.5) {
        float st = max(floor(posterizeSteps + 0.5), 2.0);
        float dith = (fx_hash(floor(fx_px(uv) / max(ditherScale, 0.5))
                              + float(seed)) - 0.5) * ditherAmount * 0.01;
        mapped = floor(clamp(mapped + dith, 0.0, 1.5) * (st - 1.0) + 0.5) / (st - 1.0);
    } else if (ditherAmount > 0.5) {
        float dith = (fx_hash(floor(fx_px(uv) / max(ditherScale, 0.5))
                              + float(seed)) - 0.5) * ditherAmount * 0.004;
        mapped += dith;
    }
    float lumM = fx_luma(mapped);
    mapped *= mix(1.0, (lum0 + 0.02) / (lumM + 0.02), preserveLuma * 0.01);
    float shW = (1.0 - smoothstep(0.0, 0.45, lum0)) * shadowAmount * 0.01;
    float hiW = smoothstep(0.55, 1.0, lum0) * highlightAmount * 0.01;
    mapped = mix(mapped, shadowColor.rgb * (0.3 + lum0), shW);
    mapped = mix(mapped, highlightColor.rgb * (0.4 + lum0), hiW);
    vec3 hsv = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
    float skin = smoothstep(0.02, 0.07, hsv.x) * (1.0 - smoothstep(0.10, 0.16, hsv.x))
               * smoothstep(0.12, 0.35, hsv.y) * skinProtect * 0.01;
    vec3 result = mix(src.rgb, mapped, remapAmount * 0.01);
    result = mix(result, src.rgb, clamp(skin, 0.0, 1.0));
    float alpha = preserveAlpha > 0.5 ? src.a : max(src.a, remapAmount * 0.01);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        float band = swatchHeight * 0.01;
        if (uv.y > 1.0 - band) {
            int idx = int(clamp(floor(uv.x * n), 0.0, n - 1.0));
            result = pal[idx];
            alpha = 1.0;
        }
    } else if (view == 2) {
        if (uv.x < splitPosition * 0.01) result = src.rgb;
        if (abs(uv.x - splitPosition * 0.01) < 0.002) result = vec3(1.0);
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=0,
))

# ------------------------------------------------- Colour Scheme Generator
PLUGINS.append(plug(
    "colour-scheme-generator", "colour-scheme-generator",
    "Colour Scheme Generator", "Colour Scheme Color",
    "Generate a full colour scheme from one base colour and apply it as a "
    "grade, gradient map, duotone or on-screen swatch sheet.",
    [
        C("baseColor", "Base Colour", "#3A86FF"),
        E("harmonyMode", "Harmony",
          ["Analogous", "Complementary", "Triadic", "Split Complementary",
           "Tetradic", "Monochrome", "Shades And Tints"], 2),
        I("schemeCount", "Scheme Colours", 6, 2, 10),
        F("hueSpread", "Hue Spread (%)", 100, 10, 300),
        F("saturationBase", "Saturation (%)", 78, 0, 100),
        F("lightnessBase", "Lightness (%)", 55, 2, 98),
        F("saturationVar", "Saturation Variation (%)", 32, 0, 100),
        F("lightnessVar", "Lightness Variation (%)", 42, 0, 100),
        F("temperatureShift", "Temperature Shift (%)", 0, -100, 100),
        E("applyMode", "Apply As",
          ["Colour Grade", "Swatch Sheet", "Overlay Wash", "Gradient Map", "Duotone"], 0),
        A("gradientAngle", "Gradient Direction", 90),
        F("overlayOpacity", "Overlay Opacity (%)", 42, 0, 100),
        E("swatchLayout", "Swatch Layout",
          ["Bottom Bar", "Top Bar", "Left Column", "Right Column", "Grid"], 0),
        F("swatchSize", "Swatch Size (%)", 16, 2, 80),
        F("swatchGap", "Swatch Gap (px)", 6, 0, 80),
        F("swatchCorner", "Swatch Corner Softness (px)", 4, 0, 40),
        B("swatchStripes", "Swatch Value Stripes", True),
        C("backgroundColor", "Sheet Background", "#111318"),
        F("backgroundOpacity", "Background Opacity (%)", 92, 0, 100),
        F("remapStrength", "Grade Strength (%)", 72, 0, 100),
        F("preserveLuma", "Preserve Luminance (%)", 55, 0, 100),
        A("hueRotate", "Rotate Scheme"),
        F("satBoost", "Saturation Boost (%)", 108, 0, 300),
        F("contrastAmount", "Contrast (%)", 106, 0, 300),
        F("shadowAmount", "Shadow Scheme Amount (%)", 46, 0, 100),
        F("midtoneAmount", "Midtone Scheme Amount (%)", 58, 0, 100),
        F("highlightAmount", "Highlight Scheme Amount (%)", 40, 0, 100),
        F("ditherAmount", "Dither (%)", 12, 0, 100),
        F("ditherScale", "Dither Scale (px)", 3, 1, 24),
        B("animateScheme", "Animate Scheme"),
        F("animSpeed", "Animation Speed", 0.04, 0, 2),
        F("splitPosition", "Split Position (%)", 100, 0, 100),
        B("showSplit", "Show Before Split"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 3, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Triadic Grade", harmonyMode=2, remapStrength=85, saturationBase=88),
        preset("Analogous Wash", harmonyMode=0, applyMode=2, overlayOpacity=55, hueSpread=70),
        preset("Complement Duotone", harmonyMode=1, applyMode=4, remapStrength=100),
        preset("Mono Blues", harmonyMode=5, baseColor="#1D3557", lightnessVar=70),
        preset("Sunset Scheme", baseColor="#FF7B00", harmonyMode=3, temperatureShift=35),
        preset("Pastel Sheet", applyMode=1, saturationBase=42, lightnessBase=78, swatchSize=22),
        preset("Bold Sheet", applyMode=1, saturationBase=95, lightnessBase=50, swatchLayout=4),
        preset("Gradient Sky", applyMode=3, gradientAngle=0, remapStrength=80),
        preset("Gradient Diagonal", applyMode=3, gradientAngle=45, schemeCount=8, ditherAmount=30),
        preset("Neon Tetrad", harmonyMode=4, baseColor="#00F5D4", saturationBase=100, bloomAmount=45),
        preset("Earth Tones", baseColor="#9C6644", harmonyMode=0, saturationBase=48, grainAmount=16),
        preset("Split Compare", showSplit=True, splitPosition=48),
        preset("Rotating Scheme", animateScheme=True, animSpeed=0.1, applyMode=2),
    ],
    [(1.0, OWN_COMMON + r"""
vec3 scheme_color(float q_i, float q_n) {
    vec3 q_base = fx_rgb2hsv(max(baseColor.rgb, vec3(0.0)));
    float q_h = q_base.x + hueRotate / 6.2831853;
    if (animateScheme > 0.5) q_h += aurea.time.x * animSpeed;
    float q_t = q_n > 1.0 ? q_i / (q_n - 1.0) : 0.0;
    int q_m = int(floor(harmonyMode + 0.5));
    float q_spread = hueSpread * 0.01;
    if (q_m == 0) q_h += (q_t - 0.5) * 0.24 * q_spread;
    else if (q_m == 1) q_h += (mod(q_i, 2.0) * 0.5 + floor(q_i / 2.0) * 0.05) * q_spread;
    else if (q_m == 2) q_h += (mod(q_i, 3.0) / 3.0 + floor(q_i / 3.0) * 0.045) * q_spread;
    else if (q_m == 3) {
        float q_off = mod(q_i, 3.0);
        q_h += (q_off < 0.5 ? 0.0 : (q_off < 1.5 ? 0.42 : 0.58)) * q_spread;
        q_h += floor(q_i / 3.0) * 0.04;
    } else if (q_m == 4) q_h += (mod(q_i, 4.0) * 0.25 + floor(q_i / 4.0) * 0.035) * q_spread;
    float q_s = clamp(saturationBase * 0.01
                + (fx_hash1(seed + q_i * 7.3) - 0.5) * saturationVar * 0.01, 0.0, 1.0);
    float q_v = clamp(lightnessBase * 0.01
                + (q_t - 0.5) * lightnessVar * 0.014, 0.03, 1.0);
    if (q_m == 5) q_s = clamp(saturationBase * 0.01 * (0.3 + q_t), 0.0, 1.0);
    if (q_m == 6) { q_s *= 0.35 + 0.65 * q_t; q_v = clamp(0.12 + q_t * 0.9, 0.0, 1.0); }
    vec3 q_c = fx_hsv2rgb(vec3(fract(q_h), q_s, q_v));
    q_c *= vec3(1.0 + temperatureShift * 0.003, 1.0, 1.0 - temperatureShift * 0.003);
    return own_sat(q_c, satBoost * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float n = clamp(floor(schemeCount + 0.5), 2.0, 10.0);
    vec3 pal[10];
    for (int i = 0; i < 10; ++i) pal[i] = scheme_color(float(i), n);
    float lum = fx_luma(src.rgb);
    int mode = int(floor(applyMode + 0.5));
    vec3 result = src.rgb;
    float alpha = src.a;
    if (mode == 0 || mode == 4) {
        vec3 nearest = pal[0];
        float best = 1e9;
        for (int i = 0; i < 10; ++i) {
            if (float(i) >= n) break;
            vec3 d = src.rgb - pal[i];
            float dist = dot(d, d);
            if (dist < best) { best = dist; nearest = pal[i]; }
        }
        vec3 duo = mix(pal[0], pal[int(n) - 1], clamp(lum * 1.4, 0.0, 1.0));
        vec3 mapped = mode == 4 ? duo : nearest;
        float zone = lum < 0.33 ? shadowAmount * 0.01
                   : (lum > 0.66 ? highlightAmount * 0.01 : midtoneAmount * 0.01);
        mapped *= mix(1.0, (lum + 0.02) / (fx_luma(mapped) + 0.02), preserveLuma * 0.01);
        result = mix(src.rgb, mapped, remapStrength * 0.01 * clamp(zone + 0.35, 0.0, 1.0));
    } else if (mode == 2) {
        float t = clamp(dot(uv - vec2(0.5), fx_dir(gradientAngle)) + 0.5, 0.0, 1.0);
        float fi = t * (n - 1.0);
        int i0 = int(clamp(floor(fi), 0.0, n - 1.0));
        int i1 = int(clamp(floor(fi) + 1.0, 0.0, n - 1.0));
        vec3 wash = mix(pal[i0], pal[i1], fract(fi));
        result = mix(src.rgb, fx_blend(src.rgb, wash, 5.0), overlayOpacity * 0.01);
        result = mix(result, wash, overlayOpacity * 0.0035);
    } else if (mode == 3) {
        float dith = (fx_hash(floor(fx_px(uv) / max(ditherScale, 0.5))
                              + float(seed)) - 0.5) * ditherAmount * 0.01;
        float t = clamp(lum + dith, 0.0, 1.0);
        float fi = t * (n - 1.0);
        int i0 = int(clamp(floor(fi), 0.0, n - 1.0));
        int i1 = int(clamp(floor(fi) + 1.0, 0.0, n - 1.0));
        vec3 mapped = mix(pal[i0], pal[i1], fract(fi));
        mapped *= mix(1.0, (lum + 0.02) / (fx_luma(mapped) + 0.02), preserveLuma * 0.01);
        result = mix(src.rgb, mapped, remapStrength * 0.01);
    }
    if (mode == 1) {
        int layoutMode = int(floor(swatchLayout + 0.5));
        float size = swatchSize * 0.01;
        vec2 px = fx_px(uv);
        vec2 res = aurea.region.zw;
        float gap = swatchGap;
        bool inSheet = false;
        float idxF = 0.0;
        vec2 local = vec2(0.0);
        if (layoutMode == 0 || layoutMode == 1) {
            float bandH = res.y * size;
            float y0 = layoutMode == 0 ? res.y - bandH : 0.0;
            if (px.y >= y0 && px.y <= y0 + bandH) {
                inSheet = true;
                idxF = clamp(floor(px.x / res.x * n), 0.0, n - 1.0);
                local = vec2(fract(px.x / res.x * n), (px.y - y0) / max(bandH, 1.0));
            }
        } else if (layoutMode == 2 || layoutMode == 3) {
            float bandW = res.x * size;
            float x0 = layoutMode == 2 ? 0.0 : res.x - bandW;
            if (px.x >= x0 && px.x <= x0 + bandW) {
                inSheet = true;
                idxF = clamp(floor(px.y / res.y * n), 0.0, n - 1.0);
                local = vec2((px.x - x0) / max(bandW, 1.0), fract(px.y / res.y * n));
            }
        } else {
            float cols = ceil(sqrt(n));
            float rows = ceil(n / cols);
            vec2 cell = vec2(uv.x * cols, uv.y * rows);
            idxF = clamp(floor(cell.y) * cols + floor(cell.x), 0.0, n - 1.0);
            local = fract(cell);
            inSheet = true;
        }
        if (inSheet) {
            vec2 cellPx = local * vec2(res.x / n, res.y * size);
            float edge = min(min(cellPx.x, res.x / n - cellPx.x),
                             min(cellPx.y, res.y * size - cellPx.y));
            float inSwatch = smoothstep(gap * 0.5, gap * 0.5 + max(swatchCorner, 0.5), edge);
            vec3 sw = pal[int(idxF)];
            if (swatchStripes > 0.5) {
                float stripe = step(0.72, local.y);
                sw = mix(sw, sw * 0.55, stripe * 0.8);
                sw = mix(sw, vec3(1.0), step(0.9, local.y) * 0.25);
            }
            vec3 sheet = mix(backgroundColor.rgb, sw, inSwatch);
            result = mix(result, sheet, backgroundOpacity * 0.01);
            alpha = max(alpha, backgroundOpacity * 0.01);
        }
    }
    result = (result - vec3(0.18)) * (contrastAmount * 0.01) + vec3(0.18);
    if (mode != 3 && ditherAmount > 0.5) {
        float dith = (fx_hash(floor(fx_px(uv) / max(ditherScale, 0.5))
                              + float(seed)) - 0.5) * ditherAmount * 0.003;
        result += dith;
    }
    if (showSplit > 0.5) {
        if (uv.x < splitPosition * 0.01) result = src.rgb;
        if (abs(uv.x - splitPosition * 0.01) < 0.002) result = vec3(1.0);
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=0,
))

# ----------------------------------------------------------- Composite Brush
PLUGINS.append(plug(
    "composite-brush", "composite-brush", "Composite Brush",
    "Composite Brush Transition",
    "Paint-stroke compositing reveal: animated brush dabs with dry-brush "
    "texture, splatter, drips and a second paint layer uncover the image.",
    [
        F("progress", "Reveal Progress (%)", 62, 0, 100),
        F("brushDensity", "Stroke Density (%)", 70, 5, 200),
        F("brushSize", "Brush Size (px)", 90, 8, 600),
        F("brushLength", "Stroke Length (px)", 260, 20, 1600),
        A("brushAngle", "Stroke Direction", 18),
        F("angleJitter", "Angle Jitter (deg)", 24, 0, 180),
        F("strokeSoftness", "Stroke Softness (%)", 38, 0, 100),
        F("edgeRoughness", "Edge Roughness (%)", 46, 0, 100),
        F("edgeDetail", "Edge Detail Scale (px)", 60, 8, 500),
        E("revealDirection", "Reveal Direction",
          ["Left To Right", "Right To Left", "Top To Bottom", "Bottom To Top",
           "Radial Out", "Radial In", "Diagonal", "Noise Field"], 0),
        P("centerPoint", "Reveal Centre", [0.5, 0.5]),
        C("paintColor", "Paint Colour", "#E4572E"),
        F("paintOpacity", "Paint Opacity (%)", 0, 0, 100),
        E("paintBlend", "Paint Blend",
          ["Normal", "Multiply", "Screen", "Overlay", "Soft Light"], 3),
        F("textureAmount", "Canvas Texture (%)", 34, 0, 100),
        F("textureScale", "Texture Scale (px)", 26, 4, 300),
        F("dryBrush", "Dry Brush (%)", 30, 0, 100),
        F("splatterAmount", "Splatter (%)", 22, 0, 100),
        F("splatterSize", "Splatter Size (px)", 14, 2, 120),
        F("dripAmount", "Paint Drips (%)", 0, 0, 100),
        F("dripLength", "Drip Length (px)", 180, 10, 1200),
        C("secondColor", "Second Paint Colour", "#20639B"),
        F("secondAmount", "Second Layer (%)", 26, 0, 100),
        E("backgroundMode", "Background",
          ["Transparent", "Dimmed Original", "Solid Colour", "Paper White"], 0),
        C("backgroundColor", "Background Colour", "#14161C"),
        B("invertReveal", "Invert Reveal"),
        B("animateProgress", "Animate Progress"),
        F("animSpeed", "Animation Speed (cycles/s)", 0.22, 0, 3),
        B("loopAnim", "Loop Animation", True),
        F("featherAmount", "Mask Feather (px)", 6, 0, 80),
        F("edgeGlow", "Wet Edge Glow (%)", 18, 0, 200),
        C("glowColor", "Edge Glow Colour", "#FFD166"),
        E("qualityMode", "Quality", QUALITY_OPTS, 1),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 21, 0, 100000),
    ],
    [
        preset("Default"),
        preset("First Strokes", progress=24, brushSize=130, edgeRoughness=60),
        preset("Nearly Done", progress=88, splatterAmount=40, paintOpacity=18),
        preset("Radial Bloom", revealDirection=4, progress=55, brushAngle=45),
        preset("Rain Down", revealDirection=2, dripAmount=65, dripLength=420, brushAngle=90),
        preset("Dry Bristle", dryBrush=78, textureAmount=65, strokeSoftness=12),
        preset("Wet Paint", paintOpacity=55, edgeGlow=70, dripAmount=30, secondAmount=48),
        preset("Ink Wash", paintColor="#101820", paintOpacity=38, backgroundMode=3, dryBrush=50),
        preset("Two Tone Paint", paintOpacity=45, secondAmount=70, secondColor="#F6D55C"),
        preset("Splatter Reveal", splatterAmount=85, splatterSize=26, brushDensity=110),
        preset("Noise Dissolve", revealDirection=7, edgeRoughness=80, edgeDetail=110),
        preset("Animated Wipe", animateProgress=True, animSpeed=0.35, progress=0),
        preset("Poster Paint", paintOpacity=30, gradeSaturation=130, grainAmount=14),
        preset("Ghost Strokes", progress=70, backgroundMode=1, strokeSoftness=75, paintOpacity=12),
    ],
    [(1.0, OWN_COMMON + r"""
float brush_field(vec2 q_uv) {
    int q_dir = int(floor(revealDirection + 0.5));
    float q_f = q_uv.x;
    if (q_dir == 1) q_f = 1.0 - q_uv.x;
    else if (q_dir == 2) q_f = q_uv.y;
    else if (q_dir == 3) q_f = 1.0 - q_uv.y;
    else if (q_dir == 4) q_f = length(q_uv - centerPoint) * 1.35;
    else if (q_dir == 5) q_f = 1.0 - length(q_uv - centerPoint) * 1.35;
    else if (q_dir == 6) q_f = (q_uv.x + q_uv.y) * 0.5;
    else if (q_dir == 7) q_f = fx_fbm(fx_px(q_uv) / 340.0 + float(seed), 4);
    return q_f;
}
float brush_mask(vec2 q_uv, float q_prog) {
    vec2 q_px = fx_px(q_uv);
    vec2 q_rot = fx_rot(q_px, -brushAngle);
    vec2 q_cell = vec2(max(brushLength, 10.0), max(brushSize, 4.0))
                * (100.0 / max(brushDensity, 5.0));
    vec2 q_id = floor(q_rot / q_cell);
    float q_best = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) {
        for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_cid = q_id + vec2(float(q_x), float(q_y));
            vec2 q_h = fx_hash2(q_cid * 1.37 + float(seed));
            vec2 q_ctr = (q_cid + vec2(0.5) + (q_h - 0.5) * 0.8) * q_cell;
            vec2 q_local = q_rot - q_ctr;
            float q_jit = radians(angleJitter) * (fx_hash(q_cid + float(seed)) - 0.5);
            q_local = fx_rot(q_local, q_jit);
            vec2 q_shape = q_local / (q_cell * vec2(0.62, 0.55));
            float q_d = length(q_shape);
            float q_rough = (fx_fbm(q_px / max(edgeDetail, 4.0) + q_cid, 4) - 0.5)
                          * edgeRoughness * 0.02;
            float q_stroke = 1.0 - smoothstep(0.55 - strokeSoftness * 0.004,
                                              1.05, q_d + q_rough);
            float q_order = brush_field(fx_uv(fx_rot(q_ctr, brushAngle)));
            float q_on = smoothstep(q_prog + 0.08, q_prog - 0.08, q_order
                                    + (q_h.x - 0.5) * 0.22);
            q_best = max(q_best, q_stroke * q_on);
        }
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    float prog = progress * 0.01;
    if (animateProgress > 0.5) {
        float t = aurea.time.x * animSpeed;
        prog = loopAnim > 0.5 ? fract(t) : clamp(t, 0.0, 1.0);
        prog = prog * prog * (3.0 - 2.0 * prog);
    }
    prog = mix(-0.12, 1.12, prog);
    float mask = brush_mask(uv, prog);
    vec2 px = fx_px(uv);
    float dry = fx_fbm(px / max(textureScale, 2.0) + float(seed) * 0.61, 4);
    mask *= 1.0 - dryBrush * 0.01 * smoothstep(0.35, 0.75, dry) * 0.8;
    if (splatterAmount > 0.5) {
        vec2 cell = floor(px / max(splatterSize * 3.0, 6.0));
        float sp = 0.0;
        for (int y = -1; y <= 1; ++y) {
            for (int x = -1; x <= 1; ++x) {
                vec2 cid = cell + vec2(float(x), float(y));
                vec2 h = fx_hash2(cid * 2.11 + float(seed));
                vec2 ctr = (cid + h) * max(splatterSize * 3.0, 6.0);
                float r = splatterSize * (0.25 + h.x * 0.75);
                float d = length(px - ctr);
                float on = step(1.0 - splatterAmount * 0.008, h.y)
                         * smoothstep(prog + 0.05, prog - 0.05,
                                      brush_field(fx_uv(ctr)));
                sp = max(sp, (1.0 - smoothstep(r * 0.6, r, d)) * on);
            }
        }
        mask = max(mask, sp);
    }
    if (dripAmount > 0.5) {
        float colId = floor(px.x / 26.0);
        float h = fx_hash(vec2(colId, float(seed)));
        float dripTop = h * aurea.region.w * 0.5;
        float len = dripLength * (0.3 + h);
        float inCol = 1.0 - smoothstep(4.0, 11.0,
                        abs(fract(px.x / 26.0) - 0.5) * 26.0);
        float drip = inCol * smoothstep(dripTop, dripTop + 30.0, px.y)
                   * (1.0 - smoothstep(dripTop + len - 40.0, dripTop + len, px.y));
        mask = max(mask, drip * dripAmount * 0.01 * clamp(prog + 0.25, 0.0, 1.0));
    }
    if (featherAmount > 0.25) {
        float taps = float(own_taps(qualityMode));
        float acc = mask;
        for (int i = 0; i < 8; ++i) {
            float ang = float(i) * 0.7853981;
            acc += brush_mask(uv + fx_uv(vec2(cos(ang), sin(ang))
                                         * featherAmount), prog);
        }
        mask = mix(mask, acc / 9.0, clamp(taps / 56.0, 0.2, 1.0));
    }
    if (invertReveal > 0.5) mask = 1.0 - mask;
    vec4 src = fx_straight(fx_src(uv));
    float tex = fx_fbm(px / max(textureScale, 2.0) * 2.7 + float(seed), 4);
    vec3 painted = src.rgb * (1.0 + (tex - 0.5) * textureAmount * 0.01);
    int pb = int(floor(paintBlend + 0.5));
    float pbMode = pb == 0 ? 0.0 : (pb == 1 ? 2.0 : (pb == 2 ? 3.0 : (pb == 3 ? 4.0 : 5.0)));
    painted = mix(painted, fx_blend(painted, paintColor.rgb, pbMode),
                  paintOpacity * 0.01);
    float second = brush_mask(uv + fx_uv(vec2(brushSize * 0.4, -brushSize * 0.3)),
                              prog - 0.14);
    painted = mix(painted, secondColor.rgb,
                  clamp(second * secondAmount * 0.01 * paintOpacity * 0.02
                        + second * secondAmount * 0.002, 0.0, 0.85));
    float edgeBand = mask * (1.0 - mask) * 4.0;
    painted += glowColor.rgb * edgeBand * edgeGlow * 0.01;
    int bg = int(floor(backgroundMode + 0.5));
    vec4 under = vec4(0.0);
    if (bg == 1) under = vec4(src.rgb * 0.32, src.a);
    else if (bg == 2) under = vec4(backgroundColor.rgb, 1.0);
    else if (bg == 3) under = vec4(vec3(0.92, 0.90, 0.85), 1.0);
    vec3 rgb = mix(under.rgb, painted, mask);
    float alpha = mix(under.a, max(src.a, mask), mask);
    if (bg == 0) alpha = src.a * mask;
    vec4 outCol = fx_out(vec4(max(rgb, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=260,
))

# -------------------------------------------------------------- DehancerPro
PLUGINS.append(plug(
    "dehancerpro", "dehancerpro", "DehancerPro", "Dehancer Color",
    "Film emulation with own-look stocks, halation, bloom, print contrast, "
    "grain, gate weave, dust, scratches and split toning.",
    [
        E("stockMode", "Film Stock (Own Looks)",
          ["Neutral Print", "Warm Negative", "Cool Negative", "Faded Archive",
           "High Contrast B/W", "Cross Process", "Infrared Tint"], 1),
        F("exposure", "Exposure (stops)", 0.15, -3, 3),
        F("contrastAmount", "Print Contrast (%)", 112, 0, 300),
        F("saturationAmount", "Saturation (%)", 94, 0, 300),
        F("temperature", "Temperature (%)", 8, -100, 100),
        F("tintAmount", "Tint G-M (%)", 0, -100, 100),
        F("shadowLift", "Shadow Lift (%)", 6, -50, 100),
        F("highlightRolloff", "Highlight Rolloff (%)", 38, 0, 100),
        F("fadeAmount", "Fade (%)", 8, 0, 100),
        F("printGamma", "Print Gamma", 1.06, 0.2, 3),
        F("halationAmount", "Halation (%)", 42, 0, 300),
        F("halationRadius", "Halation Radius (px)", 46, 0, 400),
        C("halationColor", "Halation Colour", "#FF5A2A"),
        F("halationThreshold", "Halation Threshold (%)", 58, 0, 100),
        F("filmBloom", "Film Bloom (%)", 26, 0, 300),
        F("filmBloomRadius", "Bloom Radius (px)", 90, 0, 500),
        F("filmGrain", "Film Grain (%)", 30, 0, 100),
        F("filmGrainSize", "Grain Size (px)", 1.8, 0.5, 10),
        F("grainColorAmount", "Colour Grain (%)", 35, 0, 100),
        F("grainShadows", "Grain In Shadows (%)", 65, 0, 100),
        F("gateWeave", "Gate Weave (px)", 1.6, 0, 24),
        F("gateWeaveSpeed", "Gate Weave Speed", 1.0, 0, 6),
        F("filmVignette", "Film Vignette (%)", 24, 0, 100),
        F("dustAmount", "Dust (%)", 8, 0, 100),
        F("scratchAmount", "Scratches (%)", 5, 0, 100),
        F("flickerAmount", "Exposure Flicker (%)", 4, 0, 100),
        F("colorSeparation", "Colour Separation (px)", 1.2, 0, 40),
        C("splitShadow", "Split Tone Shadows", "#274156"),
        C("splitHighlight", "Split Tone Highlights", "#F4D8A0"),
        F("splitAmount", "Split Tone Amount (%)", 22, 0, 100),
        F("skinProtect", "Skin Tone Protect (%)", 40, 0, 100),
        F("colorDensity", "Colour Density (%)", 108, 0, 300),
        F("bleachBypass", "Bleach Bypass (%)", 0, 0, 100),
        F("proMist", "Pro-Mist Diffusion (%)", 18, 0, 200),
        F("proMistThreshold", "Diffusion Threshold (%)", 55, 0, 100),
        B("animateFilm", "Animate Film", True),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 5, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Clean Print", stockMode=0, filmGrain=12, halationAmount=18, fadeAmount=0),
        preset("Warm Negative", stockMode=1, temperature=22, halationAmount=65, filmBloom=40),
        preset("Cool Negative", stockMode=2, temperature=-26, splitAmount=38),
        preset("Faded Archive", stockMode=3, fadeAmount=46, dustAmount=38, scratchAmount=30),
        preset("Noir B/W", stockMode=4, contrastAmount=145, filmGrain=45, filmVignette=45),
        preset("Cross Processed", stockMode=5, saturationAmount=138, colorDensity=135),
        preset("Infrared Dream", stockMode=6, halationAmount=90, halationColor="#FF2E88", bloomAmount=35),
        preset("Heavy Halation", halationAmount=130, halationRadius=95, halationThreshold=42),
        preset("Grainy 16mm", filmGrain=68, filmGrainSize=2.8, gateWeave=3.4, flickerAmount=10),
        preset("Bleach Bypass", bleachBypass=72, saturationAmount=62, contrastAmount=132),
        preset("Soft Diffusion", proMist=85, filmBloom=60, filmBloomRadius=150, contrastAmount=96),
        preset("Split Tone Teal", splitShadow="#0E3A45", splitHighlight="#FFD9A0", splitAmount=55),
        preset("Old Projector", dustAmount=55, scratchAmount=48, flickerAmount=18, gateWeave=4.5, vignetteAmount=40),
    ],
    [(0.25, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float th = min(halationThreshold, proMistThreshold) * 0.01;
    vec4 bright = fx_bright(fx_src(uv), th, 0.3);
    float radius = max(halationRadius, filmBloomRadius) * 0.6;
    return fx_blur_src(uv, radius, 32) * step(0.0, bright.a)
         + bright * 0.35;
}
"""),
     (1.0, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float frame = animateFilm > 0.5 ? floor(aurea.time.x * 24.0) : 0.0;
    vec2 weave = vec2(0.0);
    if (gateWeave > 0.01) {
        float wt = aurea.time.x * gateWeaveSpeed;
        weave = vec2(fx_noise(vec2(wt * 3.1, float(seed))) - 0.5,
                     fx_noise(vec2(float(seed) + 9.0, wt * 2.7)) - 0.5)
              * gateWeave * 2.0;
    }
    vec2 suv = uv + fx_uv(weave);
    vec4 src = fx_straight(fx_src(suv));
    vec3 rgb = src.rgb;
    if (colorSeparation > 0.05) {
        vec2 off = fx_uv(vec2(colorSeparation, 0.0));
        rgb.r = fx_straight(fx_src(suv + off)).r;
        rgb.b = fx_straight(fx_src(suv - off)).b;
    }
    rgb *= exp2(exposure);
    if (flickerAmount > 0.1) {
        rgb *= 1.0 + (fx_hash(vec2(frame, float(seed))) - 0.5)
             * flickerAmount * 0.01;
    }
    int stock = int(floor(stockMode + 0.5));
    vec3 stockTint = vec3(1.0);
    float stockSat = 1.0;
    if (stock == 1) { stockTint = vec3(1.08, 1.0, 0.90); stockSat = 1.06; }
    else if (stock == 2) { stockTint = vec3(0.92, 1.0, 1.10); stockSat = 0.96; }
    else if (stock == 3) { stockTint = vec3(1.04, 0.98, 0.88); stockSat = 0.62; }
    else if (stock == 5) { stockTint = vec3(0.95, 1.08, 1.02); stockSat = 1.25; }
    else if (stock == 6) { stockTint = vec3(1.25, 0.75, 1.05); stockSat = 1.15; }
    rgb *= stockTint;
    rgb *= vec3(1.0 + temperature * 0.0035, 1.0 - tintAmount * 0.002,
                1.0 - temperature * 0.0035);
    float lum = fx_luma(rgb);
    vec3 hsv = fx_rgb2hsv(max(rgb, vec3(0.0)));
    float skin = smoothstep(0.02, 0.07, hsv.x) * (1.0 - smoothstep(0.10, 0.16, hsv.x))
               * smoothstep(0.12, 0.35, hsv.y);
    float satAmt = saturationAmount * 0.01 * stockSat
                 * mix(1.0, colorDensity * 0.01, clamp(hsv.y, 0.0, 1.0));
    satAmt = mix(satAmt, min(satAmt, 1.05), skin * skinProtect * 0.01);
    rgb = own_sat(rgb, satAmt);
    if (stock == 4) rgb = vec3(fx_luma(rgb)) * vec3(1.02, 1.0, 0.96);
    if (stock == 6) rgb = mix(rgb, vec3(rgb.r * 1.3, rgb.g * 0.55, rgb.b * 1.1), 0.55);
    rgb = pow(max(rgb, vec3(0.0)), vec3(1.0 / max(printGamma, 0.05)));
    rgb = (rgb - vec3(0.18)) * (contrastAmount * 0.01) + vec3(0.18);
    rgb += shadowLift * 0.01 * (1.0 - clamp(fx_luma(rgb), 0.0, 1.0)) * 0.35;
    float roll = highlightRolloff * 0.01;
    rgb = rgb / (1.0 + roll * max(rgb - vec3(0.65), vec3(0.0)) * 1.6);
    rgb = mix(rgb, rgb * 0.82 + vec3(0.10, 0.095, 0.085), fadeAmount * 0.01);
    if (bleachBypass > 0.5) {
        vec3 silver = vec3(fx_luma(rgb));
        rgb = mix(rgb, silver * 1.12, bleachBypass * 0.01 * 0.75);
        rgb = (rgb - vec3(0.18)) * (1.0 + bleachBypass * 0.0022) + vec3(0.18);
    }
    lum = clamp(fx_luma(rgb), 0.0, 1.0);
    vec3 split = mix(splitShadow.rgb, splitHighlight.rgb, lum);
    rgb = mix(rgb, split * (0.25 + lum * 1.05), splitAmount * 0.01
              * (0.35 + 0.65 * abs(lum - 0.5) * 2.0));
    vec4 glowTex = textureLod(fxa, uv, 0.0);
    float haloMask = smoothstep(halationThreshold * 0.01,
                                halationThreshold * 0.01 + 0.35,
                                fx_luma(glowTex.rgb));
    rgb += halationColor.rgb * glowTex.rgb * haloMask
         * halationAmount * 0.01 * 0.85;
    rgb += glowTex.rgb * filmBloom * 0.01 * 0.55;
    float mistMask = smoothstep(proMistThreshold * 0.01, 1.0, fx_luma(glowTex.rgb));
    rgb = mix(rgb, rgb + glowTex.rgb * 0.6, proMist * 0.01 * mistMask * 0.5);
    if (filmVignette > 0.5) {
        float d = length(uv - vec2(0.5)) * 1.4142;
        rgb *= 1.0 - smoothstep(0.55, 1.15, d) * filmVignette * 0.01;
    }
    vec2 px = fx_px(uv);
    if (filmGrain > 0.5) {
        vec2 cell = floor(px / max(filmGrainSize, 0.25));
        float g = fx_hash(cell + vec2(frame * 17.3, float(seed)));
        float g2 = fx_hash(cell * 1.47 + vec2(float(seed), frame * 9.1));
        vec3 grain = mix(vec3(g - 0.5),
                         vec3(g, mix(g, g2, 0.5), g2) - vec3(0.5),
                         grainColorAmount * 0.01);
        float gw = mix(1.0, 1.0 - lum, grainShadows * 0.01);
        rgb += grain * filmGrain * 0.01 * 0.42 * gw;
    }
    if (dustAmount > 0.5) {
        vec2 cell = floor(px / 46.0);
        vec2 h = fx_hash2(cell + vec2(frame * 3.7, float(seed)));
        vec2 ctr = (cell + h) * 46.0;
        float d = length(px - ctr);
        float speck = (1.0 - smoothstep(0.6, 2.6, d))
                    * step(1.0 - dustAmount * 0.006, h.x);
        rgb = mix(rgb, vec3(0.02), speck * 0.85);
        rgb += vec3(0.5) * speck * step(0.5, h.y) * 0.4;
    }
    if (scratchAmount > 0.5) {
        float colId = floor(px.x / 7.0);
        float h = fx_hash(vec2(colId, frame * 0.37 + float(seed)));
        float line = (1.0 - smoothstep(0.4, 1.6,
                        abs(fract(px.x / 7.0) - 0.5) * 7.0))
                   * step(1.0 - scratchAmount * 0.004, h);
        rgb = mix(rgb, vec3(0.85), line * 0.55);
    }
    vec4 outCol = fx_out(vec4(max(rgb, vec3(0.0)), src.a));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=320,
))

# ------------------------------------------------------------ Despill Maestro
PLUGINS.append(plug(
    "despill-maestro", "despill-maestro", "Despill Maestro",
    "Despill Maestro Keying",
    "Advanced spill removal for green/blue/red screen work: five despill "
    "methods, luminance and saturation restore, edge treatment and views.",
    [
        C("keyColor", "Key Colour", "#00B140"),
        E("keyMode", "Screen Colour",
          ["Green Screen", "Blue Screen", "Red Screen", "Custom Hue"], 0),
        F("spillAmount", "Spill Removal (%)", 82, 0, 200),
        F("spillRange", "Spill Range (%)", 58, 0, 100),
        F("spillSoftness", "Spill Softness (%)", 34, 0, 100),
        F("luminanceRestore", "Luminance Restore (%)", 46, 0, 100),
        F("saturationRestore", "Saturation Restore (%)", 30, 0, 100),
        F("hueRestore", "Hue Restore (%)", 22, 0, 100),
        F("edgeAmount", "Edge Treatment (%)", 44, 0, 100),
        F("edgeWidth", "Edge Width (px)", 5, 0, 60),
        C("edgeColor", "Edge Colour", "#2A2E35"),
        F("edgeDesaturate", "Edge Desaturate (%)", 52, 0, 100),
        F("coreProtection", "Core Protection (%)", 38, 0, 100),
        F("shadowProtection", "Shadow Protection (%)", 30, 0, 100),
        F("highlightProtection", "Highlight Protection (%)", 26, 0, 100),
        F("chromaThreshold", "Chroma Threshold (%)", 16, 0, 100),
        E("despillMode", "Despill Method",
          ["Channel Cap", "Desaturate", "Hue Rotate", "Channel Average",
           "Subtract Spill"], 0),
        A("hueRotateAmount", "Hue Rotate Amount", -32),
        B("useAlphaMatte", "Use Alpha As Matte", True),
        F("matteRefine", "Matte Refine (%)", 30, 0, 100),
        F("chokeAmount", "Matte Choke (px)", 0, -20, 20),
        F("matteBlur", "Matte Blur (px)", 1.2, 0, 30),
        E("viewMode", "View",
          ["Result", "Spill Map", "Matte", "Before / After Split"], 0),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        C("backgroundColor", "Preview Background", "#20242C"),
        B("previewOnBackground", "Preview On Background"),
        F("fgBrightness", "Foreground Brightness (%)", 100, 0, 300),
        F("fgSaturation", "Foreground Saturation (%)", 100, 0, 300),
        F("fgContrast", "Foreground Contrast (%)", 100, 0, 300),
        F("temperature", "Temperature (%)", 0, -100, 100),
        F("tintAmount", "Tint G-M (%)", 0, -100, 100),
        F("noiseCleanup", "Noise Cleanup (%)", 14, 0, 100),
        E("qualityMode", "Quality", QUALITY_OPTS, 1),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 9, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Green Screen Studio", keyMode=0, spillAmount=95, edgeAmount=55),
        preset("Blue Screen Studio", keyMode=1, keyColor="#0047BB", spillAmount=95),
        preset("Red Screen", keyMode=2, keyColor="#C1272D", despillMode=3),
        preset("Gentle Cleanup", spillAmount=42, spillRange=34, luminanceRestore=70),
        preset("Aggressive Kill", spillAmount=165, despillMode=4, edgeDesaturate=85),
        preset("Desaturate Method", despillMode=1, saturationRestore=55, hueRestore=40),
        preset("Hue Rotate Method", despillMode=2, hueRotateAmount=-68, spillAmount=110),
        preset("Hair Edge Care", edgeWidth=11, edgeAmount=78, matteBlur=2.6, chokeAmount=1),
        preset("Dark Scene Protect", shadowProtection=78, coreProtection=62, spillRange=42),
        preset("Bright Wardrobe", highlightProtection=72, luminanceRestore=75),
        preset("Spill Map Check", viewMode=1, spillAmount=120),
        preset("Split Compare", viewMode=3, splitPosition=46),
        preset("Comp Preview", previewOnBackground=True, backgroundColor="#3A4A5F", edgeAmount=60),
    ],
    [(1.0, OWN_COMMON + r"""
float despill_amount(vec3 q_rgb, out float q_spill) {
    int q_m = int(floor(keyMode + 0.5));
    float q_dom;
    float q_other;
    if (q_m == 1) { q_dom = q_rgb.b; q_other = max(q_rgb.r, q_rgb.g); }
    else if (q_m == 2) { q_dom = q_rgb.r; q_other = max(q_rgb.g, q_rgb.b); }
    else if (q_m == 3) {
        vec3 q_h = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        vec3 q_kh = fx_rgb2hsv(max(keyColor.rgb, vec3(0.0)));
        float q_dh = abs(q_h.x - q_kh.x);
        q_dh = min(q_dh, 1.0 - q_dh);
        q_spill = clamp(1.0 - q_dh * 6.0, 0.0, 1.0) * q_h.y;
        return q_spill;
    } else { q_dom = q_rgb.g; q_other = max(q_rgb.r, q_rgb.b); }
    q_spill = clamp((q_dom - q_other) * 2.2, 0.0, 1.0);
    return q_spill;
}
vec3 despill_apply(vec3 q_rgb, float q_w) {
    int q_m = int(floor(keyMode + 0.5));
    int q_method = int(floor(despillMode + 0.5));
    vec3 q_out = q_rgb;
    float q_lum = fx_luma(q_rgb);
    if (q_method == 1) {
        q_out = mix(q_rgb, vec3(q_lum), q_w);
    } else if (q_method == 2) {
        vec3 q_hsv = fx_rgb2hsv(max(q_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueRotateAmount / 6.2831853 * q_w);
        q_hsv.y *= 1.0 - q_w * 0.45;
        q_out = fx_hsv2rgb(q_hsv);
    } else if (q_method == 3) {
        float q_avg = (q_rgb.r + q_rgb.g + q_rgb.b) / 3.0;
        if (q_m == 1) q_out.b = mix(q_rgb.b, q_avg, q_w);
        else if (q_m == 2) q_out.r = mix(q_rgb.r, q_avg, q_w);
        else q_out.g = mix(q_rgb.g, q_avg, q_w);
    } else if (q_method == 4) {
        vec3 q_key = keyColor.rgb / max(fx_luma(keyColor.rgb), 0.05);
        q_out = max(q_rgb - q_key * q_w * q_lum * 0.55, vec3(0.0));
    } else {
        if (q_m == 1) q_out.b = mix(q_rgb.b, min(q_rgb.b, max(q_rgb.r, q_rgb.g) * 1.04), q_w);
        else if (q_m == 2) q_out.r = mix(q_rgb.r, min(q_rgb.r, max(q_rgb.g, q_rgb.b) * 1.04), q_w);
        else if (q_m == 3) q_out = mix(q_rgb, vec3(q_lum), q_w * 0.8);
        else q_out.g = mix(q_rgb.g, min(q_rgb.g, max(q_rgb.r, q_rgb.b) * 1.04), q_w);
    }
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    if (noiseCleanup > 0.5) {
        vec4 blurred = fx_straight(fx_blur_src(uv, 2.0, own_taps(qualityMode)));
        src.rgb = mix(src.rgb, blurred.rgb, noiseCleanup * 0.01 * 0.6);
    }
    float spillRaw;
    float spill = despill_amount(src.rgb, spillRaw);
    float range = spillRange * 0.01;
    float soft = max(spillSoftness * 0.01, 0.01);
    float w = smoothstep(chromaThreshold * 0.01, chromaThreshold * 0.01 + soft,
                         spill) * clamp(spillAmount * 0.01, 0.0, 2.0);
    w *= mix(0.35, 1.25, range);
    float lum = fx_luma(src.rgb);
    float protect = coreProtection * 0.01 * smoothstep(0.55, 0.95, src.a)
                  * (1.0 - spill);
    protect += shadowProtection * 0.01 * (1.0 - smoothstep(0.0, 0.3, lum));
    protect += highlightProtection * 0.01 * smoothstep(0.7, 1.0, lum);
    w *= 1.0 - clamp(protect, 0.0, 0.92);
    if (useAlphaMatte > 0.5) w *= mix(1.0, 1.0 - src.a * 0.55, 0.7);
    vec3 cleaned = despill_apply(src.rgb, clamp(w, 0.0, 1.0));
    float lumClean = fx_luma(cleaned);
    cleaned *= mix(1.0, (lum + 0.02) / (lumClean + 0.02), luminanceRestore * 0.01 * clamp(w, 0.0, 1.0));
    cleaned = own_sat(cleaned, 1.0 + saturationRestore * 0.01 * clamp(w, 0.0, 1.0) * 0.6);
    if (hueRestore > 0.5) {
        vec3 hsvA = fx_rgb2hsv(max(src.rgb, vec3(0.0)));
        vec3 hsvB = fx_rgb2hsv(max(cleaned, vec3(0.0)));
        hsvB.x = mix(hsvB.x, hsvA.x, hueRestore * 0.01 * 0.5);
        cleaned = fx_hsv2rgb(hsvB);
    }
    float matte = src.a;
    if (abs(chokeAmount) > 0.05 || matteBlur > 0.05 || edgeWidth > 0.05) {
        float acc = chokeAmount > 0.0 ? 1.0 : 0.0;
        float blurAcc = 0.0;
        for (int i = 0; i < 8; ++i) {
            float ang = float(i) * 0.7853981;
            vec2 off = fx_uv(vec2(cos(ang), sin(ang))
                             * max(abs(chokeAmount), edgeWidth));
            float a = fx_src(uv + off).a;
            acc = chokeAmount > 0.0 ? min(acc, a) : max(acc, a);
            blurAcc += fx_src(uv + fx_uv(vec2(cos(ang), sin(ang))
                                          * matteBlur)).a;
        }
        if (abs(chokeAmount) > 0.05)
            matte = mix(matte, acc, clamp(abs(chokeAmount) / 3.0, 0.0, 1.0));
        if (matteBlur > 0.05) matte = mix(matte, blurAcc / 8.0, 0.65);
        matte = mix(matte, smoothstep(0.25, 0.75, matte), matteRefine * 0.01);
    }
    float edgeBand = clamp(1.0 - abs(matte - 0.5) * 2.0, 0.0, 1.0);
    edgeBand *= edgeAmount * 0.01;
    cleaned = mix(cleaned, vec3(fx_luma(cleaned)), edgeBand * edgeDesaturate * 0.01);
    cleaned = mix(cleaned, edgeColor.rgb, edgeBand * 0.35);
    cleaned *= vec3(1.0 + temperature * 0.0035, 1.0 - tintAmount * 0.002,
                    1.0 - temperature * 0.0035);
    cleaned = own_sat(cleaned, fgSaturation * 0.01) * (fgBrightness * 0.01);
    cleaned = (cleaned - vec3(0.18)) * (fgContrast * 0.01) + vec3(0.18);
    float dith = (fx_hash(fx_px(uv) + float(seed)) - 0.5) * 0.003;
    cleaned += dith;
    int view = int(floor(viewMode + 0.5));
    vec3 result = cleaned;
    float alpha = matte;
    if (view == 1) {
        result = mix(vec3(0.05), vec3(1.0, 0.25, 0.1), clamp(spill * 1.4, 0.0, 1.0));
        alpha = 1.0;
    } else if (view == 2) {
        result = vec3(matte);
        alpha = 1.0;
    } else if (view == 3) {
        if (uv.x < splitPosition * 0.01) result = src.rgb;
        if (abs(uv.x - splitPosition * 0.01) < 0.002) result = vec3(1.0);
    }
    if (previewOnBackground > 0.5 && view == 0) {
        result = mix(backgroundColor.rgb, result, matte);
        alpha = 1.0;
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=80,
))

# ------------------------------------------------------------------- Diopter
PLUGINS.append(plug(
    "diopter", "diopter", "Diopter", "Diopter Blur",
    "Split-diopter focus: a sharp band at any angle with independent blur "
    "on both sides, bokeh highlights, chromatic fringing and focus maps.",
    [
        P("bandCenter", "Focus Band Centre", [0.5, 0.5]),
        A("bandAngle", "Band Angle", 0),
        F("bandWidth", "Band Width (px)", 300, 10, 2400),
        F("bandSoftness", "Transition Softness (px)", 220, 1, 1600),
        F("blurNear", "Blur Side A (px)", 26, 0, 240),
        F("blurFar", "Blur Side B (px)", 38, 0, 240),
        E("blurMode", "Blur Shape",
          ["Disc", "Hexagon", "Octagon", "Anamorphic", "Directional"], 0),
        F("highlightBoost", "Highlight Boost (%)", 65, 0, 400),
        F("highlightThreshold", "Highlight Threshold (%)", 62, 0, 100),
        F("transitionCurve", "Transition Curve", 1.35, 0.3, 5),
        F("focusGradient", "Focus Tilt (%)", 0, -100, 100),
        F("chromaBlur", "Chromatic Fringing (px)", 3, 0, 60),
        F("edgeGlow", "Focus Edge Glow (%)", 12, 0, 200),
        C("glowColor", "Edge Glow Colour", "#FFE9C4"),
        E("depthSource", "Depth Source",
          ["Band Only", "Luminance", "Radial", "Band + Luminance"], 0),
        F("lumaFocus", "Luminance Focus (%)", 50, 0, 100),
        F("lumaRange", "Luminance Range (%)", 34, 2, 100),
        F("foregroundBlur", "Foreground Extra Blur (px)", 0, 0, 160),
        F("backgroundBlur", "Background Extra Blur (px)", 0, 0, 160),
        E("blurQuality", "Quality", QUALITY_OPTS, 2),
        A("blurRotation", "Bokeh Rotation"),
        F("blurAspect", "Bokeh Aspect (%)", 100, 20, 400),
        F("noiseAmount", "Blur Noise (%)", 6, 0, 100),
        F("sharpenFocus", "Focus Sharpen (%)", 22, 0, 200),
        F("sharpenRadius", "Sharpen Radius (px)", 3, 0.5, 30),
        F("blurSaturation", "Blurred Saturation (%)", 92, 0, 200),
        F("blurBrightness", "Blurred Brightness (%)", 102, 0, 300),
        B("animateBand", "Animate Band"),
        F("animSpeed", "Animation Speed (Hz)", 0.3, 0, 6),
        F("animRange", "Animation Range (px)", 160, 0, 1200),
        E("viewMode", "View", ["Result", "Focus Map", "Blur Only"], 0),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 4, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Classic Split", bandWidth=210, blurNear=34, blurFar=34, bandSoftness=130),
        preset("Diagonal Split", bandAngle=38, bandWidth=260, blurFar=52),
        preset("Vertical Band", bandAngle=90, bandWidth=340, blurNear=44, blurFar=18),
        preset("Thin Focus Line", bandWidth=70, bandSoftness=90, blurNear=55, blurFar=55),
        preset("Soft Portrait", bandWidth=520, bandSoftness=420, blurNear=16, blurFar=24, sharpenFocus=35),
        preset("Anamorphic Bokeh", blurMode=3, blurAspect=210, highlightBoost=130, chromaBlur=7),
        preset("Hex Bokeh Night", blurMode=1, highlightBoost=180, highlightThreshold=48, blurFar=64),
        preset("Luma Depth", depthSource=1, lumaFocus=58, blurNear=40, blurFar=40),
        preset("Radial Focus", depthSource=2, bandWidth=380, blurFar=58),
        preset("Tilt Shift Mini", bandAngle=0, bandWidth=240, focusGradient=55, blurSaturation=125),
        preset("Dream Edge", edgeGlow=75, glowColor="#FFD1EC", blurNear=30, blurFar=46, bloomAmount=30),
        preset("Focus Map Check", viewMode=1),
        preset("Breathing Focus", animateBand=True, animSpeed=0.45, animRange=260),
    ],
    [(0.5, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float radius = max(max(blurNear, blurFar),
                       max(foregroundBlur, backgroundBlur));
    vec4 blurred = fx_blur_src(uv, max(radius, 1.0), 40);
    float hi = smoothstep(highlightThreshold * 0.01, 1.0, fx_luma(blurred.rgb));
    blurred.rgb *= 1.0 + hi * highlightBoost * 0.01 * 0.7;
    return blurred;
}
"""),
     (1.0, OWN_COMMON + r"""
vec4 diopter_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv);
    int q_taps = own_taps(blurQuality);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    int q_mode = int(floor(blurMode + 0.5));
    for (int q_i = 0; q_i < 56; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + blurRotation;
        float q_r = sqrt(q_t);
        if (q_mode == 1 || q_mode == 2) {
            float q_sides = q_mode == 1 ? 6.0 : 8.0;
            float q_sector = 6.2831853 / q_sides;
            float q_m = mod(q_a, q_sector) - q_sector * 0.5;
            q_r *= cos(q_sector * 0.5) / max(cos(q_m), 0.2);
        }
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_r * q_radius;
        q_off.x *= blurAspect * 0.01;
        if (q_mode == 3) q_off.y *= 0.32;
        if (q_mode == 4) {
            q_off = fx_dir(bandAngle) * (q_t - 0.5) * 2.0 * q_radius;
        }
        vec4 q_c = fx_src(q_uv + fx_uv(q_off));
        float q_hi = smoothstep(highlightThreshold * 0.01, 1.0, fx_luma(q_c.rgb));
        float q_w = 1.0 + q_hi * highlightBoost * 0.01;
        q_sum += q_c * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv);
    vec2 ctr = fx_px(bandCenter);
    if (animateBand > 0.5) {
        ctr += fx_dir(bandAngle + 1.5707963)
             * sin(aurea.time.x * animSpeed * 6.2831853) * animRange;
    }
    vec2 d = px - ctr;
    vec2 axis = fx_dir(bandAngle + 1.5707963);
    float along = dot(d, fx_dir(bandAngle));
    float side = dot(d, axis) + along * focusGradient * 0.01;
    float halfW = bandWidth * 0.5;
    float soft = max(bandSoftness, 1.0);
    float cocA = smoothstep(halfW, halfW + soft, -side);
    float cocB = smoothstep(halfW, halfW + soft, side);
    cocA = pow(cocA, transitionCurve);
    cocB = pow(cocB, transitionCurve);
    vec4 src = fx_src(uv);
    int ds = int(floor(depthSource + 0.5));
    if (ds > 0) {
        float depth = 0.0;
        if (ds == 1 || ds == 3) {
            float lum = fx_luma(fx_straight(src).rgb);
            depth = clamp(abs(lum - lumaFocus * 0.01)
                          / max(lumaRange * 0.01, 0.02), 0.0, 1.0);
        }
        if (ds == 2) depth = clamp(length(uv - bandCenter) * 1.6 - 0.25, 0.0, 1.0);
        if (ds == 3) {
            cocA = clamp(max(cocA, depth * step(side, 0.0)), 0.0, 1.0);
            cocB = clamp(max(cocB, depth * step(0.0, side)), 0.0, 1.0);
        } else {
            cocA = depth * step(side, 0.0);
            cocB = depth * step(0.0, side);
        }
    }
    float radiusA = blurNear + foregroundBlur;
    float radiusB = blurFar + backgroundBlur;
    vec4 blurA = diopter_blur(uv, radiusA);
    vec4 blurB = textureLod(fxa, uv, 0.0);
    if (abs(radiusB - max(max(blurNear, blurFar),
                           max(foregroundBlur, backgroundBlur))) > 4.0) {
        blurB = diopter_blur(uv, radiusB);
    }
    vec4 blurred = side < 0.0 ? blurA : blurB;
    float coc = side < 0.0 ? cocA : cocB;
    vec4 sharp = src;
    if (sharpenFocus > 0.5) {
        vec4 softSrc = fx_blur_src(uv, sharpenRadius, 16);
        sharp = vec4(src.rgb + (src.rgb - softSrc.rgb)
                     * sharpenFocus * 0.01, src.a);
    }
    vec4 result = mix(sharp, blurred, clamp(coc, 0.0, 1.0));
    vec4 straight = fx_straight(result);
    straight.rgb = own_sat(straight.rgb,
                           mix(1.0, blurSaturation * 0.01, coc));
    straight.rgb *= mix(1.0, blurBrightness * 0.01, coc);
    if (chromaBlur > 0.05 && coc > 0.01) {
        vec2 off = fx_uv(axis * chromaBlur * coc);
        straight.r = mix(straight.r, fx_straight(fx_src(uv + off)).r, coc * 0.7);
        straight.b = mix(straight.b, fx_straight(fx_src(uv - off)).b, coc * 0.7);
    }
    float edgeBand = coc * (1.0 - coc) * 4.0;
    straight.rgb += glowColor.rgb * edgeBand * edgeGlow * 0.01;
    if (noiseAmount > 0.5) {
        float nz = fx_hash(px + vec2(float(seed), floor(aurea.time.x * 24.0))) - 0.5;
        straight.rgb += nz * noiseAmount * 0.01 * coc * 0.35;
    }
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        straight = vec4(mix(vec3(0.1, 0.9, 0.3), vec3(0.9, 0.15, 0.1), coc), 1.0);
    } else if (view == 2) {
        straight = fx_straight(blurred);
    }
    vec4 outCol = fx_out(straight);
    return mix(src, outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=340,
))

# ------------------------------------------------------------- Dust Transition
PLUGINS.append(plug(
    "dust-transition-fx", "dust-transition", "Dust Transition",
    "Dust Transition FX",
    "Dust dissolve transition: the image breaks into drifting dust motes "
    "with wind, gravity, sparkle and a glowing dissolve edge.",
    [
        F("progress", "Transition Progress (%)", 48, 0, 100),
        E("directionMode", "Dissolve Direction",
          ["Left To Right", "Right To Left", "Bottom To Top", "Top To Bottom",
           "Radial Out", "Radial In", "Diagonal", "Noise Only"], 2),
        P("centerPoint", "Centre", [0.5, 0.55]),
        F("particleDensity", "Particle Density (%)", 75, 5, 300),
        F("particleSize", "Particle Size (px)", 7, 1, 80),
        F("particleSizeVar", "Size Variation (%)", 65, 0, 100),
        F("driftX", "Drift X (px)", 60, -800, 800),
        F("driftY", "Drift Y (px)", -140, -800, 800),
        F("turbulence", "Turbulence (px)", 46, 0, 400),
        F("turbulenceScale", "Turbulence Scale (px)", 180, 20, 1000),
        F("dissolveSoftness", "Dissolve Softness (%)", 34, 0, 100),
        F("edgeWidth", "Edge Width (%)", 16, 0, 100),
        C("edgeColor", "Edge Colour", "#FFC37A"),
        F("edgeGlow", "Edge Glow (%)", 55, 0, 300),
        C("particleColor", "Particle Colour", "#FFE3B3"),
        F("particleOpacity", "Particle Opacity (%)", 92, 0, 100),
        E("colorMode", "Particle Colour Mode",
          ["From Image", "Solid Colour", "Mix", "Glowing"], 2),
        F("gravity", "Gravity (px)", 30, -600, 600),
        A("windAngle", "Wind Direction", 35),
        F("windStrength", "Wind Strength (px)", 80, 0, 900),
        F("spinAmount", "Particle Spin (deg)", 40, -360, 360),
        F("stretchAmount", "Particle Stretch (%)", 28, 0, 300),
        F("fadeCurve", "Fade Curve", 1.3, 0.2, 5),
        E("backgroundMode", "Background",
          ["Transparent", "Dimmed Original", "Solid Colour"], 0),
        C("backgroundColor", "Background Colour", "#101216"),
        B("invertTransition", "Invert Transition"),
        B("animateProgress", "Animate Progress"),
        F("animSpeed", "Animation Speed (cycles/s)", 0.18, 0, 3),
        B("loopAnim", "Loop Animation", True),
        F("thresholdNoise", "Threshold Noise (%)", 48, 0, 100),
        F("noiseScale", "Noise Scale (px)", 260, 30, 1400),
        F("sparkleAmount", "Sparkle (%)", 30, 0, 100),
        F("shadowAmount", "Particle Shadow (%)", 0, 0, 100),
        E("qualityMode", "Quality", QUALITY_OPTS, 1),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 17, 0, 100000),
    ],
    [
        preset("Default"),
        preset("First Dust", progress=22, particleDensity=55, edgeGlow=35),
        preset("Half Gone", progress=52, driftY=-220, turbulence=70),
        preset("Almost Vanished", progress=84, particleSize=5, sparkleAmount=55),
        preset("Thanos Snap", directionMode=0, progress=55, driftX=260, driftY=-60, particleColor="#C9A227"),
        preset("Ash Rising", directionMode=2, gravity=-180, particleColor="#B8B2A7", colorMode=1),
        preset("Golden Motes", colorMode=3, particleColor="#FFD166", edgeGlow=110, bloomAmount=40),
        preset("Sandstorm", windStrength=520, windAngle=88, stretchAmount=160, particleDensity=160),
        preset("Snow Dissolve", particleColor="#FFFFFF", colorMode=1, gravity=140, driftY=120, turbulence=30),
        preset("Radial Burst", directionMode=4, progress=48, windStrength=240),
        preset("Noise Crumble", directionMode=7, thresholdNoise=85, noiseScale=150, particleSize=11),
        preset("Animated Out", animateProgress=True, animSpeed=0.25, progress=0),
        preset("Reverse In", invertTransition=True, progress=45, edgeColor="#9BE7FF"),
        preset("Ember Edge", edgeColor="#FF6B35", edgeGlow=140, particleColor="#FFB35C", grainAmount=12),
    ],
    [(1.0, OWN_COMMON + r"""
float dust_field(vec2 q_uv) {
    int q_dir = int(floor(directionMode + 0.5));
    float q_f = q_uv.x;
    if (q_dir == 1) q_f = 1.0 - q_uv.x;
    else if (q_dir == 2) q_f = 1.0 - q_uv.y;
    else if (q_dir == 3) q_f = q_uv.y;
    else if (q_dir == 4) q_f = length(q_uv - centerPoint) * 1.4;
    else if (q_dir == 5) q_f = 1.0 - length(q_uv - centerPoint) * 1.4;
    else if (q_dir == 6) q_f = (q_uv.x + (1.0 - q_uv.y)) * 0.5;
    else if (q_dir == 7) q_f = 0.5;
    float q_n = fx_fbm(fx_px(q_uv) / max(noiseScale, 10.0)
                       + float(seed) * 0.43, 4);
    return q_f + (q_n - 0.5) * thresholdNoise * 0.01 * 0.9;
}
vec4 aurea_main(vec2 uv) {
    float prog = progress * 0.01;
    if (animateProgress > 0.5) {
        float t = aurea.time.x * animSpeed;
        prog = loopAnim > 0.5 ? fract(t) : clamp(t, 0.0, 1.0);
    }
    if (invertTransition > 0.5) prog = 1.0 - prog;
    float field = dust_field(uv);
    float soft = max(dissolveSoftness * 0.01, 0.005);
    float remain = smoothstep(prog - soft, prog + soft, field);
    vec4 src = fx_straight(fx_src(uv));
    vec2 px = fx_px(uv);
    float cellSize = max(30.0 * 100.0 / max(particleDensity, 5.0), 7.0);
    vec2 cellId = floor(px / cellSize);
    vec4 particles = vec4(0.0);
    float tapsScale = qualityMode > 1.5 ? 1.0 : 0.8;
    for (int y = -2; y <= 2; ++y) {
        for (int x = -2; x <= 2; ++x) {
            vec2 cid = cellId + vec2(float(x), float(y));
            vec2 h = fx_hash2(cid * 1.71 + float(seed));
            vec2 home = (cid + vec2(0.5) + (h - 0.5) * 0.85) * cellSize;
            float homeField = dust_field(fx_uv(home));
            float life = clamp((prog - homeField + soft) / (2.0 * soft + 0.35),
                               0.0, 1.0);
            if (life <= 0.001 || life >= 0.999) continue;
            float ease = pow(life, fadeCurve);
            vec2 drift = vec2(driftX, driftY) * ease
                       + fx_dir(windAngle) * windStrength * ease * ease
                       + vec2(0.0, gravity) * ease * ease;
            vec2 turb = vec2(
                fx_fbm(home / max(turbulenceScale, 10.0)
                       + vec2(aurea.time.x * 0.22, float(seed)), 3),
                fx_fbm(home / max(turbulenceScale, 10.0)
                       + vec2(float(seed) + 4.0, aurea.time.x * 0.19), 3))
                - vec2(0.5);
            vec2 pos = home + drift + turb * turbulence * 2.0 * ease;
            vec2 local = px - pos;
            float spin = radians(spinAmount) * ease * (h.x - 0.5) * 2.0;
            local = fx_rot(local, spin);
            local.x /= 1.0 + stretchAmount * 0.01 * ease;
            float r = particleSize * (1.0 - particleSizeVar * 0.01
                      + particleSizeVar * 0.02 * h.y) * (1.0 - ease * 0.55);
            float d = length(local);
            float disc = (1.0 - smoothstep(r * 0.55, r, d)) * tapsScale;
            float fade = sin(clamp(life, 0.0, 1.0) * 3.14159265);
            vec3 imgCol = fx_straight(fx_src(fx_uv(home))).rgb;
            int cm = int(floor(colorMode + 0.5));
            vec3 pcol = imgCol;
            if (cm == 1) pcol = particleColor.rgb;
            else if (cm == 2) pcol = mix(imgCol, particleColor.rgb, 0.55);
            else if (cm == 3) pcol = particleColor.rgb * 2.2;
            float sparkle = 1.0 + sparkleAmount * 0.01
                          * step(0.86, fx_hash(cid + floor(aurea.time.x * 9.0)));
            float a = disc * fade * particleOpacity * 0.01;
            vec4 p = vec4(pcol * sparkle * a, a);
            particles = p + particles * (1.0 - p.a);
            if (shadowAmount > 0.5) {
                float sh = (1.0 - smoothstep(r * 0.6, r * 1.5,
                            length(local - vec2(3.0, 5.0)))) * fade;
                particles.rgb *= 1.0 - sh * shadowAmount * 0.004;
            }
        }
    }
    float edgeBand = remain * (1.0 - remain) * 4.0;
    edgeBand *= smoothstep(0.0, edgeWidth * 0.01 + 0.02, edgeBand + 0.02);
    vec3 rgb = src.rgb + edgeColor.rgb * edgeBand * edgeGlow * 0.01;
    float alpha = src.a * remain;
    int bg = int(floor(backgroundMode + 0.5));
    vec4 under = vec4(0.0);
    if (bg == 1) under = vec4(src.rgb * 0.3, src.a);
    else if (bg == 2) under = vec4(backgroundColor.rgb, 1.0);
    vec3 compRgb = mix(under.rgb, rgb, clamp(alpha + edgeBand * 0.4, 0.0, 1.0));
    float compA = max(under.a, alpha);
    vec4 base = fx_out(vec4(compRgb, compA));
    vec4 outCol = particles + base * (1.0 - particles.a);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=520,
))

# ------------------------------------------------------------------ FluidMap
PLUGINS.append(plug(
    "fluidmap", "fluidmap", "FluidMap", "FluidMap Distort",
    "Fluid flow-field distortion with curl turbulence, viscosity smoothing, "
    "vortex, ripples, caustic light and seamless loop animation.",
    [
        F("flowAmount", "Flow Amount (px)", 46, 0, 500),
        A("flowAngle", "Flow Direction", 24),
        F("flowScale", "Flow Scale (px)", 300, 30, 1600),
        F("flowSpeed", "Flow Speed", 0.55, 0, 6),
        F("viscosity", "Viscosity (%)", 46, 0, 100),
        F("turbulence", "Turbulence (px)", 34, 0, 400),
        F("turbulenceScale", "Turbulence Scale (px)", 170, 20, 1200),
        F("curlAmount", "Curl Amount (%)", 58, 0, 200),
        F("displacementX", "Displacement X (px)", 0, -600, 600),
        F("displacementY", "Displacement Y (px)", 0, -600, 600),
        E("mapSource", "Flow Map Source",
          ["Noise Field", "Luminance", "Edges", "Gradient"], 0),
        F("lumaInfluence", "Luminance Influence (%)", 42, 0, 200),
        F("edgeInfluence", "Edge Influence (%)", 38, 0, 200),
        F("causticsAmount", "Caustics (%)", 26, 0, 200),
        F("causticsScale", "Caustics Scale (px)", 130, 20, 900),
        C("causticsColor", "Caustics Colour", "#9BE7FF"),
        F("causticsSharpness", "Caustics Sharpness", 2.6, 0.5, 10),
        F("refraction", "Refraction (%)", 34, 0, 200),
        F("chromaSplit", "Chromatic Split (px)", 2.5, 0, 60),
        F("rippleAmount", "Ripple Amount (px)", 10, 0, 200),
        F("rippleScale", "Ripple Scale (px)", 190, 30, 1200),
        F("rippleSpeed", "Ripple Speed", 0.8, 0, 8),
        P("centerPoint", "Vortex Centre", [0.5, 0.5]),
        F("vortexAmount", "Vortex (deg)", 0, -360, 360),
        F("vortexRadius", "Vortex Radius (px)", 460, 40, 2400),
        B("animateFlow", "Animate Flow", True),
        F("animSpeed", "Animation Speed", 1.0, 0, 6),
        F("loopDuration", "Loop Duration (s)", 6, 0.5, 60),
        B("seamlessLoop", "Seamless Loop", True),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 1),
        F("blurAmount", "Fluid Blur (px)", 0, 0, 50),
        E("qualityMode", "Quality", QUALITY_OPTS, 1),
        F("tintAmount", "Water Tint (%)", 12, 0, 100),
        C("tintColor", "Tint Colour", "#1D6F8E"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 13, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Gentle Current", flowAmount=24, turbulence=14, causticsAmount=16),
        preset("River Rush", flowAmount=110, flowAngle=88, flowSpeed=1.7, turbulence=65),
        preset("Oil Slick", viscosity=88, flowScale=520, tintAmount=34, gradeSaturation=125),
        preset("Whirlpool", vortexAmount=165, vortexRadius=620, flowAmount=30),
        preset("Counter Vortex", vortexAmount=-210, vortexRadius=420, rippleAmount=26),
        preset("Caustic Pool", causticsAmount=95, causticsScale=95, causticsSharpness=4.2, tintAmount=30),
        preset("Heat Haze", flowAmount=16, turbulence=22, turbulenceScale=90, flowAngle=0, causticsAmount=0),
        preset("Luma Melt", mapSource=1, lumaInfluence=130, flowAmount=70),
        preset("Edge Currents", mapSource=2, edgeInfluence=140, flowAmount=58),
        preset("Gradient Flow", mapSource=3, flowAmount=85, flowAngle=45),
        preset("Psychedelic Fluid", turbulence=120, curlAmount=150, chromaSplit=11, gradeHue=40),
        preset("Slow Loop", loopDuration=12, animSpeed=0.6, flowAmount=38),
        preset("Storm Surge", flowAmount=150, turbulence=110, rippleAmount=42, blurAmount=5),
    ],
    [(1.0, OWN_COMMON + r"""
vec2 fluid_time_offset() {
    if (animateFlow < 0.5) return vec2(0.0);
    if (seamlessLoop > 0.5) {
        float ph = fract(aurea.time.x * animSpeed / max(loopDuration, 0.1))
                 * 6.2831853;
        return vec2(cos(ph), sin(ph)) * 1.35;
    }
    return vec2(aurea.time.x * flowSpeed * animSpeed * 0.14,
                aurea.time.x * flowSpeed * animSpeed * 0.09);
}
vec2 fluid_field(vec2 q_px) {
    vec2 q_to = fluid_time_offset();
    vec2 q_p = q_px / max(flowScale, 10.0) + float(seed) * 0.29;
    float q_e = 0.045;
    float q_n0 = fx_fbm(q_p + q_to, 4);
    float q_nx = fx_fbm(q_p + vec2(q_e, 0.0) + q_to, 4);
    float q_ny = fx_fbm(q_p + vec2(0.0, q_e) + q_to, 4);
    vec2 q_grad = vec2(q_nx - q_n0, q_ny - q_n0) / q_e;
    vec2 q_curl = vec2(q_grad.y, -q_grad.x);
    vec2 q_flow = fx_dir(flowAngle) * flowAmount
                + q_curl * turbulence * curlAmount * 0.01;
    vec2 q_tp = q_px / max(turbulenceScale, 10.0) - q_to * 0.7;
    q_flow += (vec2(fx_fbm(q_tp, 4), fx_fbm(q_tp + vec2(17.3, 9.1), 4))
               - vec2(0.5)) * turbulence * 1.6;
    return q_flow;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv);
    vec2 flow = fluid_field(px);
    if (viscosity > 0.5) {
        vec2 smoothFlow = fluid_field(px + vec2(flowScale * 0.18, 0.0))
                        + fluid_field(px - vec2(flowScale * 0.18, 0.0))
                        + fluid_field(px + vec2(0.0, flowScale * 0.18))
                        + fluid_field(px - vec2(0.0, flowScale * 0.18));
        flow = mix(flow, smoothFlow * 0.25, viscosity * 0.01 * 0.75);
    }
    int ms = int(floor(mapSource + 0.5));
    vec4 srcHere = fx_straight(fx_src(uv));
    if (ms == 1) {
        float lum = fx_luma(srcHere.rgb);
        flow *= 0.35 + lum * lumaInfluence * 0.01;
        flow += fx_dir(flowAngle + 1.5707963) * (lum - 0.5)
              * lumaInfluence * 0.9;
    } else if (ms == 2) {
        float e = 3.0;
        float gx = fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(e, 0.0)))).rgb)
                 - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(e, 0.0)))).rgb);
        float gy = fx_luma(fx_straight(fx_src(uv + fx_uv(vec2(0.0, e)))).rgb)
                 - fx_luma(fx_straight(fx_src(uv - fx_uv(vec2(0.0, e)))).rgb);
        flow += vec2(-gy, gx) * edgeInfluence * 2.4;
    } else if (ms == 3) {
        float g = clamp(dot(uv - vec2(0.5), fx_dir(flowAngle)) + 0.5, 0.0, 1.0);
        flow *= 0.25 + g * 1.5;
    }
    vec2 ctr = fx_px(centerPoint);
    vec2 d = px - ctr;
    float vortexFall = exp(-pow(length(d) / max(vortexRadius, 1.0), 1.6));
    vec2 samplePx = px - flow - vec2(displacementX, displacementY);
    samplePx = ctr + fx_rot(samplePx - ctr,
                            radians(vortexAmount) * vortexFall);
    if (rippleAmount > 0.05) {
        float ph = length(d) / max(rippleScale, 10.0) * 6.2831853
                 - aurea.time.x * rippleSpeed * 6.2831853;
        samplePx += normalize(d + vec2(0.001)) * sin(ph) * rippleAmount
                  * vortexFall;
    }
    samplePx -= flow * refraction * 0.006;
    vec2 suv = own_edge_uv(fx_uv(samplePx), edgeMode);
    vec4 col;
    if (blurAmount > 0.25) {
        int taps = own_taps(qualityMode);
        vec4 acc = vec4(0.0);
        for (int i = 0; i < 56; ++i) {
            if (i >= taps) break;
            float t = (float(i) + 0.5) / float(taps);
            float ang = float(i) * 2.39996323;
            acc += fx_src(own_edge_uv(suv + fx_uv(vec2(cos(ang), sin(ang))
                                      * blurAmount * sqrt(t)), edgeMode));
        }
        col = acc / float(taps);
    } else {
        col = fx_src(suv);
    }
    if (chromaSplit > 0.05) {
        vec2 off = fx_uv(normalize(flow + vec2(0.001)) * chromaSplit);
        col.r = fx_src(own_edge_uv(suv + off, edgeMode)).r;
        col.b = fx_src(own_edge_uv(suv - off, edgeMode)).b;
    }
    vec4 straight = fx_straight(col);
    if (causticsAmount > 0.5) {
        vec2 cp = px / max(causticsScale, 10.0)
                + fluid_time_offset() * 1.7 + float(seed) * 0.17;
        float c1 = fx_fbm(cp + vec2(fx_fbm(cp, 3), fx_fbm(cp + 5.2, 3)), 4);
        float caustic = pow(clamp(1.0 - abs(c1 - 0.52) * 2.4, 0.0, 1.0),
                            causticsSharpness);
        straight.rgb += causticsColor.rgb * caustic
                      * causticsAmount * 0.01 * 0.55
                      * (0.35 + 0.65 * clamp(fx_luma(straight.rgb), 0.0, 1.0));
    }
    straight.rgb = mix(straight.rgb,
                       straight.rgb * tintColor.rgb * 2.2,
                       tintAmount * 0.01 * 0.55);
    vec4 outCol = fx_out(straight);
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=460,
))

# ------------------------------------------------------------------ Furikake
PLUGINS.append(plug(
    "furikake", "furikake", "Furikake", "Furikake Particles",
    "Sprinkle and confetti particles over the image: five shapes, palette "
    "or image colours, falling, sway, spin, parallax layers and shadows.",
    [
        F("density", "Particle Density (%)", 70, 5, 300),
        F("particleSize", "Particle Size (px)", 13, 2, 120),
        F("sizeVariation", "Size Variation (%)", 55, 0, 100),
        E("shapeMode", "Particle Shape",
          ["Circles", "Confetti Rectangles", "Stars", "Sprinkles", "Polygons",
           "Mixed Shapes"], 5),
        C("color1", "Colour 1", "#FF5964"),
        C("color2", "Colour 2", "#FFD23F"),
        C("color3", "Colour 3", "#3EC1D3"),
        C("color4", "Colour 4", "#6A4C93"),
        E("colorMode", "Colour Mode",
          ["Palette", "From Image", "Gradient", "Rainbow"], 0),
        F("fallSpeed", "Fall Speed (px/s)", 90, -600, 900),
        A("fallAngle", "Fall Direction", 8),
        F("swayAmount", "Sway Amount (px)", 26, 0, 300),
        F("swaySpeed", "Sway Speed (Hz)", 0.7, 0, 8),
        F("spinSpeed", "Spin Speed (deg/s)", 140, -900, 900),
        F("gravityCurve", "Gravity Curve", 1.0, 0.2, 4),
        F("depthParallax", "Depth Parallax (%)", 45, 0, 200),
        F("depthBlur", "Depth Blur (%)", 22, 0, 100),
        F("particleOpacity", "Particle Opacity (%)", 96, 0, 100),
        F("outlineAmount", "Outline (%)", 0, 0, 100),
        C("outlineColor", "Outline Colour", "#FFFFFF"),
        F("glowAmount", "Particle Glow (%)", 12, 0, 200),
        C("glowColor", "Glow Colour", "#FFE9A8"),
        I("layerCount", "Parallax Layers", 3, 1, 4),
        P("spawnCenter", "Spawn Centre", [0.5, 0.42]),
        F("spreadAmount", "Spread (%)", 100, 5, 200),
        B("animateParticles", "Animate Particles", True),
        F("animSpeed", "Animation Speed", 1.0, 0, 5),
        B("loopAnim", "Loop Animation", True),
        F("loopDuration", "Loop Duration (s)", 8, 1, 60),
        F("windAmount", "Wind (px)", 24, -600, 600),
        F("turbulence", "Turbulence (px)", 14, 0, 300),
        F("shadowAmount", "Drop Shadow (%)", 18, 0, 100),
        F("shadowOffset", "Shadow Offset (px)", 6, 0, 80),
        F("backgroundDim", "Background Dim (%)", 0, 0, 90),
        E("qualityMode", "Quality", QUALITY_OPTS, 1),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 23, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Birthday Confetti", shapeMode=1, density=120, fallSpeed=150, spinSpeed=320),
        preset("Gentle Snow", shapeMode=0, colorMode=0, color1="#FFFFFF", color2="#EAF6FF",
               color3="#D6EAF8", color4="#FFFFFF", fallSpeed=55, swayAmount=42),
        preset("Golden Stars", shapeMode=2, color1="#FFD700", color2="#FFAA00",
               color3="#FFF3B0", color4="#F4A261", glowAmount=65),
        preset("Candy Sprinkles", shapeMode=3, density=150, particleSize=10, backgroundDim=18),
        preset("Rainbow Rain", colorMode=3, shapeMode=1, fallSpeed=230, density=105),
        preset("Image Dust", colorMode=1, shapeMode=0, particleSize=8, density=170, glowAmount=30),
        preset("Gradient Petals", colorMode=2, shapeMode=4, swayAmount=70, fallSpeed=64),
        preset("Storm Confetti", windAmount=340, turbulence=90, fallAngle=42, density=190),
        preset("Slow Float", fallSpeed=26, swaySpeed=0.35, depthParallax=90, depthBlur=45),
        preset("Neon Party", glowAmount=95, glowColor="#FF2E88", backgroundDim=42, bloomAmount=38),
        preset("Outline Pop", outlineAmount=80, outlineColor="#14161C", shapeMode=1, particleSize=18),
        preset("Frozen Moment", animateParticles=False, density=95, shadowAmount=42),
        preset("Dense Celebration", density=260, layerCount=4, particleSize=11, spinSpeed=260),
    ],
    [(1.0, OWN_COMMON + r"""
float furikake_shape(vec2 q_local, float q_r, float q_shape) {
    int q_m = int(floor(q_shape + 0.5));
    float q_d = length(q_local);
    if (q_m == 1) {
        vec2 q_b = abs(q_local) - vec2(q_r * 0.55, q_r * 1.15);
        float q_sd = length(max(q_b, vec2(0.0)))
                   + min(max(q_b.x, q_b.y), 0.0);
        return 1.0 - smoothstep(-1.5, 1.5, q_sd);
    }
    if (q_m == 2) {
        float q_ang = atan(q_local.y, q_local.x);
        float q_star = q_r * (0.62 + 0.38 * cos(q_ang * 5.0));
        return 1.0 - smoothstep(q_star * 0.82, q_star, q_d);
    }
    if (q_m == 3) {
        vec2 q_b = abs(q_local) - vec2(q_r * 0.22, q_r * 1.25);
        float q_sd = length(max(q_b, vec2(0.0)))
                   + min(max(q_b.x, q_b.y), 0.0) - q_r * 0.2;
        return 1.0 - smoothstep(-1.2, 1.2, q_sd);
    }
    if (q_m == 4) {
        float q_ang = atan(q_local.y, q_local.x);
        float q_sector = 6.2831853 / 6.0;
        float q_poly = q_r * cos(q_sector * 0.5)
                     / max(cos(mod(q_ang, q_sector) - q_sector * 0.5), 0.2);
        return 1.0 - smoothstep(q_poly * 0.85, q_poly, q_d);
    }
    return 1.0 - smoothstep(q_r * 0.78, q_r, q_d);
}
vec3 furikake_color(float q_pick, vec2 q_home, float q_layer) {
    int q_m = int(floor(colorMode + 0.5));
    if (q_m == 1) return fx_straight(fx_src(fx_uv(q_home))).rgb * 1.25;
    if (q_m == 2) {
        float q_t = clamp(q_home.y / max(aurea.region.w, 1.0), 0.0, 1.0);
        return q_t < 0.5 ? mix(color1.rgb, color2.rgb, q_t * 2.0)
                         : mix(color2.rgb, color3.rgb, q_t * 2.0 - 1.0);
    }
    if (q_m == 3) return fx_hsv2rgb(vec3(fract(q_pick + q_layer * 0.13), 0.82, 0.96));
    int q_k = int(mod(floor(q_pick * 4.0), 4.0));
    if (q_k == 1) return color2.rgb;
    if (q_k == 2) return color3.rgb;
    if (q_k == 3) return color4.rgb;
    return color1.rgb;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv);
    vec2 res = aurea.region.zw;
    float time = animateParticles > 0.5 ? aurea.time.x * animSpeed : 0.0;
    if (loopAnim > 0.5) time = mod(time, max(loopDuration, 0.1));
    vec4 particles = vec4(0.0);
    int layers = int(clamp(floor(layerCount + 0.5), 1.0, 4.0));
    float qualityScale = qualityMode > 1.5 ? 1.0 : 0.85;
    for (int layer = 0; layer < 4; ++layer) {
        if (layer >= layers) break;
        float depth = layers > 1 ? float(layer) / float(layers - 1) : 0.5;
        float layerScale = mix(0.55, 1.45, depth * depthParallax * 0.01 + 0.28);
        float cellSize = max(64.0 * 100.0 / max(density, 5.0), 16.0)
                       / layerScale;
        vec2 fallDir = fx_dir(fallAngle + 3.14159265);
        float fallDist = fallSpeed * time * layerScale;
        if (loopAnim > 0.5) {
            float cycle = max(res.y + cellSize * 4.0, 1.0);
            fallDist = mod(fallDist, cycle);
        }
        vec2 offset = fallDir * pow(abs(fallDist), gravityCurve)
                    * sign(fallDist + 0.001) * 0.12
                    + vec2(windAmount * time * 0.12 * layerScale, fallDist);
        vec2 gridPx = px - offset;
        vec2 cellId = floor(gridPx / cellSize);
        for (int y = -2; y <= 2; ++y) {
            for (int x = -2; x <= 2; ++x) {
                vec2 cid = cellId + vec2(float(x), float(y));
                vec2 h = fx_hash2(cid * 1.93 + float(seed)
                                  + float(layer) * 57.0);
                vec2 home = (cid + vec2(0.5) + (h - 0.5) * 0.9) * cellSize;
                vec2 spreadHome = mix(fx_px(spawnCenter), home + offset,
                                      spreadAmount * 0.01);
                vec2 pos = spreadHome;
                pos.x += sin(time * swaySpeed * 6.2831853
                             + h.x * 6.2831853) * swayAmount * layerScale;
                pos += (vec2(fx_fbm(home / 240.0 + time * 0.3, 3),
                             fx_fbm(home / 240.0 + 8.0 - time * 0.24, 3))
                        - vec2(0.5)) * turbulence * 2.0;
                vec2 local = px - pos;
                float spin = radians(spinSpeed) * time * (h.y - 0.5) * 2.0
                           + h.x * 6.2831853;
                local = fx_rot(local, spin);
                float r = particleSize * layerScale
                        * (1.0 - sizeVariation * 0.01
                           + sizeVariation * 0.02 * h.y);
                float shapePick = shapeMode;
                if (shapeMode > 4.5) shapePick = floor(h.x * 5.0);
                float soft = 1.0 + depthBlur * 0.01 * abs(depth - 0.5) * 6.0;
                float mask = furikake_shape(local, r * soft, shapePick)
                           * qualityScale;
                if (mask <= 0.002) continue;
                vec3 pcol = furikake_color(h.x, home + offset, float(layer));
                if (outlineAmount > 0.5) {
                    float inner = furikake_shape(local, r * 0.72, shapePick);
                    pcol = mix(outlineColor.rgb, pcol,
                               mix(1.0, inner, outlineAmount * 0.01));
                }
                pcol += glowColor.rgb * glowAmount * 0.01 * 0.35;
                float a = mask * particleOpacity * 0.01
                        * mix(0.55, 1.0, depth);
                if (shadowAmount > 0.5) {
                    float sh = furikake_shape(local - vec2(shadowOffset),
                                              r, shapePick);
                    particles.rgb *= 1.0 - sh * shadowAmount * 0.003;
                }
                vec4 p = vec4(pcol * a, a);
                particles = p + particles * (1.0 - p.a);
            }
        }
    }
    vec4 src = fx_src(uv);
    vec4 base = vec4(src.rgb * (1.0 - backgroundDim * 0.01), src.a);
    vec4 outCol = particles + base * (1.0 - particles.a);
    return mix(src, outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=300,
))


# ---- writer --------------------------------------------------------------
def descriptions(vendor_name, name, summary):
    en = (f"{summary} Independent counterpart of the {vendor_name} tool "
          f"\"{name}\" for AUREA, written from scratch. Not affiliated "
          f"with or endorsed by {vendor_name}.")
    pt = (f"{summary} Equivalente independente da ferramenta \"{name}\" "
          f"para o AUREA, escrito do zero. Sem vinculo com {vendor_name}.")
    assert len(en) <= 512, (name, len(en))
    assert len(pt) <= 512, (name, len(pt))
    return {"en": en, "pt-BR": pt}


VENDOR_NAMES = {
    "bendio": "Bendio", "color-llama": "Color Llama",
    "colour-scheme-generator": "Colour Scheme Generator",
    "composite-brush": "Composite Brush", "dehancerpro": "Dehancer",
    "despill-maestro": "Despill Maestro", "diopter": "Diopter",
    "dust-transition": "Dust Transition", "fluidmap": "FluidMap",
    "furikake": "Furikake",
}


def validate_local(p):
    assert 50 <= len(p["params"]) <= 65, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32, q
    bodies = "\n".join(body for _, body in p["passes"]) + OWN_FINISH
    for pid in ids:
        assert re.search(rf"\b{re.escape(pid)}\b", bodies), (p["slug"], pid)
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
                    f"// Generated by tools/batches/other_a.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor']}.{p['slug']}",
            "version": "1.0.0",
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": p["name"], "pt-BR": p["name"]},
            "description": descriptions(VENDOR_NAMES[p["vendor"]],
                                        p["name"], p["summary"]),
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
