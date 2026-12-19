#!/usr/bin/env python3
"""Rebuild Sapphire part 3: Blur, BlurDirectional, RackDefocus, Sharpen,
ZBlur, BleachBypass, Tint, Emboss, Mosaic, Vignette. See
docs/research/claude_sx_part3.md. Own maths throughout."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_sx_common import (  # noqa: E402
    F, I, B, E, C, P, A, L, BLEND_OPTS, QUALITY_OPTS, EDGE_OPTS,
    finishing, write_plugin,
)

FIN_NOTE = ("\n// finishing section applied by sx_finish: finBrightness finContrast "
            "finSaturation finHue finGamma finTemp finTint finFade finGrain "
            "finGrainSize finVignette finVigSoft finBlend finOpacity\n")
MASK_USE = ["Luma", "Alpha", "Red", "Green", "Blue"]
OPACITY_OPTS = ["Normal", "Alpha Only", "Color Only"]


def mask_params(label="Mask"):
    return [
        L("maskLayer", f"{label} Layer"),
        E("maskUse", f"{label} Use", MASK_USE, 0),
        F("maskBlur", f"Blur {label} (px)", 0.0, 0.0, 60.0),
        B("maskInvert", f"Invert {label}", False),
        F("maskOpacity", f"{label} Opacity", 1.0, 0.0, 1.0),
    ]


# GLSL snippets (final pass). Assumes mask_params() + opacityMode param.
MASK_GLSL = r"""
float p3_mask_chan(vec4 q_c) {
    int q_m = int(floor(maskUse + 0.5));
    if (q_m == 1) return q_c.a;
    if (q_m == 2) return q_c.r;
    if (q_m == 3) return q_c.g;
    if (q_m == 4) return q_c.b;
    return sx_lum(fx_straight(q_c).rgb);
}
float p3_mask(vec2 q_uv) {
    if (!maskLayer_connected) return 1.0;
    float q_v = p3_mask_chan(textureLod(maskLayer, q_uv, 0.0));
    if (maskBlur > 0.5) {
        vec2 q_o = fx_uv(vec2(maskBlur));
        q_v = (q_v
            + p3_mask_chan(textureLod(maskLayer, q_uv + vec2(q_o.x, 0.0), 0.0))
            + p3_mask_chan(textureLod(maskLayer, q_uv - vec2(q_o.x, 0.0), 0.0))
            + p3_mask_chan(textureLod(maskLayer, q_uv + vec2(0.0, q_o.y), 0.0))
            + p3_mask_chan(textureLod(maskLayer, q_uv - vec2(0.0, q_o.y), 0.0))) / 5.0;
    }
    if (maskInvert > 0.5) q_v = 1.0 - q_v;
    return clamp(q_v, 0.0, 1.0) * maskOpacity;
}
vec4 p3_opacity(vec4 q_res, vec4 q_orig) {
    int q_m = int(floor(opacityMode + 0.5));
    if (q_m == 1) q_res.rgb = q_orig.rgb;
    if (q_m == 2) q_res.a = q_orig.a;
    return q_res;
}
float p3_border(vec2 q_uv, float q_soft_px) {
    vec2 q_p = fx_px(q_uv);
    vec2 q_d = min(q_p, aurea.region.zw - q_p);
    return smoothstep(0.0, max(q_soft_px, 1.0), min(q_d.x, q_d.y));
}
"""

# Prep pass: highlight boost + gamma expansion + pre grade, stored premult.
# Uses ids: hiBoost, hiThreshold, gammaBlur, preSat, preContrast.
PREP_GLSL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = fx_straight(fx_src(uv));
    vec3 q_c = max(q_s.rgb, vec3(0.0));
    q_c = max((q_c - 0.18) * preContrast + 0.18, vec3(0.0));
    q_c = sx_sat(q_c, preSat);
    float q_l = sx_lum(q_c);
    float q_hi = smoothstep(hiThreshold, hiThreshold + 0.35, q_l);
    q_c *= 1.0 + hiBoost * q_hi * q_hi;
    q_c = pow(q_c, vec3(max(gammaBlur, 0.05)));
    return fx_out(vec4(q_c, q_s.a));
}
"""


def prep_params(hi_boost=0.0, gamma=1.0):
    return [
        F("hiBoost", "Highlight Boost", hi_boost, 0.0, 6.0),
        F("hiThreshold", "Highlight Threshold", 0.75, 0.0, 2.0),
        F("gammaBlur", "Blur Gamma", gamma, 0.1, 4.0),
        F("preSat", "Pre Saturation", 1.0, 0.0, 3.0),
        F("preContrast", "Pre Contrast", 1.0, 0.0, 3.0),
    ]


# ---------------------------------------------------------------- S_Blur
def blur():
    params = [
        E("blurMode", "Mode", ["Blur Color", "Blur Mono", "Blur Alpha Only"], 0),
        F("blurAmt", "Blur Amount", 0.4, 0.0, 5.0),
        F("blurRelX", "Blur Rel X", 1.0, 0.0, 4.0),
        F("blurRelY", "Blur Rel Y", 1.0, 0.0, 4.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("scaleOpacity", "Scale Opacity", 1.0, 0.0, 4.0),
        F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("filterType", "Filter", ["Box", "Triangle", "Gauss"], 2),
        B("subpixel", "Subpixel", True),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        B("softBorders", "Soft Borders", False),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        F("blurRed", "Blur Red (rel)", 1.0, 0.0, 4.0),
        F("blurGreen", "Blur Green (rel)", 1.0, 0.0, 4.0),
        F("blurBlue", "Blur Blue (rel)", 1.0, 0.0, 4.0),
        F("blurAlpha", "Blur Alpha (rel)", 1.0, 0.0, 4.0),
        A("blurAngle", "Ellipse Angle (deg)", 0),
        F("falloff", "Kernel Falloff", 1.0, 0.2, 4.0),
        I("iterations", "Iterations", 1, 1, 4),
        F("shiftX", "Shift X (px)", 0.0, -100.0, 100.0),
        F("shiftY", "Shift Y (px)", 0.0, -100.0, 100.0),
        F("radiusJitter", "Radius Jitter (%)", 0.0, 0.0, 100.0),
        F("jitterScale", "Jitter Scale (px)", 24.0, 2.0, 200.0),
        I("seed", "Seed", 7, 0, 999),
        E("quality", "Quality", QUALITY_OPTS, 2),
        E("viewMode", "View", ["Result", "Blur Only", "Matte", "Alpha"], 0),
    ] + prep_params() + mask_params("Matte") + finishing()
    gather = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = blurAmt * 36.0 * sqrt(max(iterations, 1.0));
    if (subpixel < 0.5) q_r = floor(q_r + 0.5);
    vec2 q_rad = vec2(q_r * blurRelX, q_r * blurRelY);
    vec2 q_ctr = uv + fx_uv(vec2(shiftX, shiftY));
    if (radiusJitter > 0.01) {
        float q_j = fx_noise(fx_px(uv) / max(jitterScale, 1.0) + seed * 0.37);
        q_rad *= 1.0 + (q_j - 0.5) * radiusJitter / 50.0;
    }
    int q_taps = sx_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    int q_f = int(floor(filterType + 0.5));
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = fx_rot(vec2(cos(q_a), sin(q_a)) * sqrt(q_t), blurAngle) * q_rad;
        float q_w = 1.0;
        if (q_f == 1) q_w = max(1.0 - sqrt(q_t), 0.02);
        if (q_f == 2) q_w = exp(-2.4 * q_t * falloff);
        if (q_f == 0) q_w = mix(1.0, exp(-0.6 * q_t), clamp(falloff - 0.2, 0.0, 1.0));
        vec4 q_c;
        q_c.r = textureLod(fxa, sx_edge_uv(q_ctr + fx_uv(q_off * blurRed), edgeMode), 0.0).r;
        q_c.g = textureLod(fxa, sx_edge_uv(q_ctr + fx_uv(q_off * blurGreen), edgeMode), 0.0).g;
        q_c.b = textureLod(fxa, sx_edge_uv(q_ctr + fx_uv(q_off * blurBlue), edgeMode), 0.0).b;
        q_c.a = textureLod(fxa, sx_edge_uv(q_ctr + fx_uv(q_off * blurAlpha), edgeMode), 0.0).a;
        q_sum += q_c * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
"""
    final = MASK_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_blur = fx_straight(textureLod(fxb, uv, 0.0));
    q_blur.rgb = pow(max(q_blur.rgb, vec3(0.0)), vec3(1.0 / max(gammaBlur, 0.05)));
    float q_r = blurAmt * 36.0;
    vec4 q_res = mix(q_orig, q_blur, clamp(q_r / 3.0, 0.0, 1.0));
    int q_m = int(floor(blurMode + 0.5));
    if (q_m == 1) q_res.rgb = vec3(sx_lum(q_res.rgb));
    if (q_m == 2) q_res.rgb = q_orig.rgb;
    q_res.rgb = q_res.rgb * brightness + offsetDarks;
    q_res.a = clamp(q_res.a * scaleOpacity, 0.0, 1.0);
    if (softBorders > 0.5) q_res.a *= p3_border(uv, max(q_r, 2.0));
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = q_blur;
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    if (q_v == 3) q_res = vec4(vec3(q_res.a), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Soft Dream", {"blurAmt": 0.85, "hiBoost": 1.6, "hiThreshold": 0.55,
                        "mixSrc": 0.35, "gammaBlur": 1.6, "brightness": 1.08}),
        ("Heavy Defocus", {"blurAmt": 1.8, "quality": 3, "falloff": 0.7}),
        ("Horizontal Streak", {"blurAmt": 0.7, "blurRelX": 2.6, "blurRelY": 0.12,
                               "filterType": 1}),
        ("Vertical Smear", {"blurAmt": 0.7, "blurRelX": 0.1, "blurRelY": 2.8,
                            "filterType": 0}),
        ("Tilted Ellipse", {"blurAmt": 0.9, "blurRelX": 2.2, "blurRelY": 0.45,
                            "blurAngle": 35}),
        ("Chromatic Fringe", {"blurAmt": 0.55, "blurRed": 1.7, "blurGreen": 1.0,
                              "blurBlue": 0.45, "preSat": 1.25}),
        ("Mono Haze", {"blurMode": 1, "blurAmt": 1.1, "brightness": 1.12,
                       "offsetDarks": 0.03}),
        ("Alpha Feather", {"blurMode": 2, "blurAmt": 0.6, "blurAlpha": 2.2,
                           "softBorders": True}),
        ("Box Pixel Melt", {"filterType": 0, "blurAmt": 0.5, "iterations": 3,
                            "falloff": 0.3}),
        ("Ghost Offset", {"blurAmt": 0.65, "shiftX": 26, "shiftY": -14,
                          "mixSrc": 0.45, "hiBoost": 1.2}),
        ("Organic Jitter", {"blurAmt": 0.8, "radiusJitter": 65, "jitterScale": 42,
                            "seed": 31, "filterType": 1}),
        ("Glow Bloom", {"blurAmt": 1.3, "hiBoost": 3.2, "hiThreshold": 0.4,
                        "gammaBlur": 2.2, "mixSrc": 0.55, "brightness": 1.15}),
        ("Subtle Polish", {"blurAmt": 0.14, "mixSrc": 0.25, "preSat": 1.08,
                           "quality": 1}),
    ]
    write_plugin("blur", "S_Blur", "Blur+Sharpen",
                 "Gaussian, triangle or box blur with relative X/Y widths, per-channel widths and matte control.",
                 params, presets,
                 [{"glsl": PREP_GLSL},
                  {"glsl": gather, "scale": 0.5, "inputs": {"fxa": "fxa"}},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxb": "fxb"}}],
                 margin=320)


# ------------------------------------------------------- S_BlurDirectional
def blur_directional():
    params = [
        F("blurAmt", "Blur Amount", 0.4, 0.0, 5.0),
        A("dirAngle", "Angle (deg)", 45),
        F("shift", "Shift", 0.0, -2.0, 2.0),
        F("bias", "Bias", 0.5, 0.0, 1.0),
        F("blurRed", "Blur Red", 1.0, 0.0, 4.0),
        F("blurGreen", "Blur Green", 1.0, 0.0, 4.0),
        F("blurBlue", "Blur Blue", 1.0, 0.0, 4.0),
        F("shiftRed", "Shift Red", 0.0, -2.0, 2.0),
        F("shiftGreen", "Shift Green", 0.0, -2.0, 2.0),
        F("shiftBlue", "Shift Blue", 0.0, -2.0, 2.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        E("filterType", "Filter", ["Box", "Triangle", "Gauss"], 0),
        B("softBorders", "Soft Borders", False),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        F("blurAlpha", "Blur Alpha", 1.0, 0.0, 4.0),
        F("perpBlur", "Perpendicular Blur", 0.0, 0.0, 1.0),
        F("falloff", "Kernel Falloff", 1.0, 0.2, 4.0),
        E("quality", "Quality", QUALITY_OPTS, 2),
        F("endFade", "End Fade", 0.0, 0.0, 1.0),
        F("centerBoost", "Center Boost", 0.0, 0.0, 3.0),
        F("streakThr", "Streak Threshold", 0.0, 0.0, 1.5),
        F("streakSoft", "Streak Softness", 0.25, 0.01, 1.0),
        F("shiftPerp", "Shift Perpendicular (px)", 0.0, -100.0, 100.0),
        F("jitterAmt", "Jitter (px)", 0.0, 0.0, 20.0),
        I("seed", "Seed", 3, 0, 999),
        E("viewMode", "View", ["Result", "Blur Only", "Matte"], 0),
    ] + prep_params() + mask_params("Matte") + finishing()
    gather = r"""
vec4 aurea_main(vec2 uv) {
    float q_len = blurAmt * 72.0;
    vec2 q_dir = vec2(cos(dirAngle), sin(dirAngle));
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    vec2 q_ctr = uv + fx_uv(q_perp * shiftPerp);
    int q_taps = sx_taps(quality);
    int q_f = int(floor(filterType + 0.5));
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    vec3 q_rel = vec3(blurRed, blurGreen, blurBlue);
    vec3 q_sh = vec3(shiftRed, shiftGreen, shiftBlue);
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_u = float(q_i) / float(max(q_taps - 1, 1));
        float q_t = q_u - bias + shift * 0.5;
        float q_w = 1.0;
        if (q_f == 1) q_w = max(1.0 - abs(q_t) * 2.0, 0.02);
        if (q_f == 2) q_w = exp(-6.0 * q_t * q_t * falloff);
        q_w *= mix(1.0, smoothstep(0.0, 0.25, q_u) * smoothstep(1.0, 0.75, q_u), endFade);
        q_w += centerBoost * exp(-40.0 * q_t * q_t);
        float q_jit = (fx_hash(vec2(float(q_i), seed * 1.7)) - 0.5) * jitterAmt;
        vec2 q_base = q_ctr + fx_uv(q_perp * q_jit);
        vec4 q_c;
        q_c.r = textureLod(fxa, sx_edge_uv(q_base + fx_uv(q_dir * (q_t + q_sh.r * 0.25) * q_len * q_rel.r), edgeMode), 0.0).r;
        q_c.g = textureLod(fxa, sx_edge_uv(q_base + fx_uv(q_dir * (q_t + q_sh.g * 0.25) * q_len * q_rel.g), edgeMode), 0.0).g;
        q_c.b = textureLod(fxa, sx_edge_uv(q_base + fx_uv(q_dir * (q_t + q_sh.b * 0.25) * q_len * q_rel.b), edgeMode), 0.0).b;
        q_c.a = textureLod(fxa, sx_edge_uv(q_base + fx_uv(q_dir * q_t * q_len * blurAlpha), edgeMode), 0.0).a;
        if (perpBlur > 0.01) {
            vec2 q_po = fx_uv(q_perp * q_len * 0.18 * perpBlur);
            q_c = (q_c + textureLod(fxa, sx_edge_uv(q_base + q_po, edgeMode), 0.0)
                       + textureLod(fxa, sx_edge_uv(q_base - q_po, edgeMode), 0.0)) / 3.0;
        }
        q_sum += q_c * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
"""
    final = MASK_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_blur = fx_straight(textureLod(fxb, uv, 0.0));
    q_blur.rgb = pow(max(q_blur.rgb, vec3(0.0)), vec3(1.0 / max(gammaBlur, 0.05)));
    vec4 q_res = mix(q_orig, q_blur, clamp(blurAmt * 72.0 / 3.0, 0.0, 1.0));
    if (streakThr > 0.001) {
        float q_k = smoothstep(streakThr, streakThr + streakSoft, sx_lum(q_blur.rgb));
        q_res.rgb = mix(q_orig.rgb, q_res.rgb, q_k);
    }
    q_res.rgb = q_res.rgb * brightness + offsetDarks;
    if (softBorders > 0.5) q_res.a *= p3_border(uv, max(blurAmt * 36.0, 2.0));
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = q_blur;
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Speed Lines", {"blurAmt": 1.1, "dirAngle": 0, "filterType": 2,
                         "quality": 3, "endFade": 0.6}),
        ("Vertical Rain", {"blurAmt": 0.9, "dirAngle": 90, "filterType": 1,
                           "jitterAmt": 3, "seed": 12}),
        ("Anamorphic Streak", {"blurAmt": 1.4, "dirAngle": 0, "streakThr": 0.45,
                               "hiBoost": 2.4, "hiThreshold": 0.5,
                               "blurBlue": 1.35, "mixSrc": 0.3}),
        ("RGB Split Smear", {"blurAmt": 0.6, "dirAngle": 20, "blurRed": 1.8,
                             "blurGreen": 1.0, "blurBlue": 0.4,
                             "shiftRed": 0.5, "shiftBlue": -0.5}),
        ("Forward Rush", {"blurAmt": 1.0, "dirAngle": -30, "bias": 0.08,
                          "shift": 0.6, "filterType": 2, "endFade": 0.8}),
        ("Trailing Ghost", {"blurAmt": 0.85, "dirAngle": 160, "bias": 0.92,
                            "mixSrc": 0.4, "centerBoost": 1.2}),
        ("Soft Silk", {"blurAmt": 0.5, "dirAngle": 65, "filterType": 2,
                       "perpBlur": 0.45, "falloff": 1.6, "preSat": 1.1}),
        ("Box Motion", {"blurAmt": 0.75, "dirAngle": 45, "filterType": 0,
                        "jitterAmt": 1.5}),
        ("Neon Drag", {"blurAmt": 1.2, "dirAngle": 0, "hiBoost": 3.0,
                       "gammaBlur": 1.8, "preSat": 1.5, "streakThr": 0.25}),
        ("Subtle Direction", {"blurAmt": 0.16, "dirAngle": 45, "filterType": 2,
                              "mixSrc": 0.2, "quality": 1}),
        ("Cross Smear", {"blurAmt": 0.8, "dirAngle": 45, "perpBlur": 0.9,
                         "filterType": 1}),
        ("Offset Echo", {"blurAmt": 0.55, "dirAngle": 10, "shiftPerp": 22,
                         "mixSrc": 0.5, "centerBoost": 0.8}),
        ("Alpha Streak", {"blurAmt": 0.7, "dirAngle": -45, "blurAlpha": 2.4,
                          "softBorders": True, "opacityMode": 1}),
    ]
    write_plugin("blur-directional", "S_BlurDirectional", "Blur+Sharpen",
                 "Directional blur at any angle with per-channel amounts and shifts, bias and streak control.",
                 params, presets,
                 [{"glsl": PREP_GLSL},
                  {"glsl": gather, "scale": 0.5, "inputs": {"fxa": "fxa"}},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxb": "fxb"}}],
                 margin=384)


# ---------------------------------------------------------- S_RackDefocus
def rack_defocus():
    params = [
        E("defocusMode", "Mode", ["Defocus Color", "Defocus Mono"], 0),
        F("defocusWidth", "Defocus Width", 0.088, 0.0, 0.6),
        F("relHeight", "Rel Height", 1.0, 0.05, 4.0),
        E("irisShape", "Shape", ["Circle", "Polygon", "Star", "Square"], 0),
        B("showShape", "Show Shape", False),
        I("irisPoints", "Iris Points", 6, 3, 16),
        F("roundness", "Roundness", 0.0, -1.0, 1.0),
        A("irisRotate", "Rotate (deg)", 0),
        F("bokeh", "Bokeh (rim)", 0.35, -1.0, 2.0),
        F("lensNoise", "Lens Noise", 0.0, 0.0, 2.0),
        F("noiseFreq", "Noise Freq", 40.0, 0.5, 200.0),
        F("noiseRelX", "Noise Rel X", 1.0, 0.05, 4.0),
        F("noiseSeed", "Noise Seed", 0.123, 0.0, 10.0),
        F("gaussBlur", "Gauss Blur", 0.0, 0.0, 0.3),
        F("useGamma", "Use Gamma", 1.6, 0.1, 4.0),
        F("boostHi", "Boost Highlights", 0.6, 0.0, 6.0),
        F("hiThr", "Hilight Threshold", 0.9, 0.0, 2.0),
        F("chromaDist", "Chroma Distort", 0.0, -2.0, 2.0),
        F("colorFringe", "Color Fringe", 0.0, -2.0, 2.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        B("softBorders", "Soft Borders", False),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        P("focusPoint", "Focus Point", [0.5, 0.5]),
        F("focusRadius", "Focus Radius (0=off)", 0.0, 0.0, 1.0),
        F("focusSoft", "Focus Softness", 0.25, 0.01, 1.0),
        F("anamorphic", "Anamorphic Stretch", 1.0, 0.25, 4.0),
        E("quality", "Quality", QUALITY_OPTS, 3),
        E("viewMode", "View", ["Result", "Defocus Only", "Mask"], 0),
    ] + mask_params() + finishing()
    prep = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = fx_straight(fx_src(uv));
    vec3 q_c = max(q_s.rgb, vec3(0.0));
    float q_l = sx_lum(q_c);
    float q_hi = smoothstep(hiThr, hiThr + 0.3, q_l);
    q_c *= 1.0 + boostHi * q_hi * q_hi;
    q_c = pow(q_c, vec3(max(useGamma, 0.05)));
    return fx_out(vec4(q_c, q_s.a));
}
"""
    final = MASK_GLSL + r"""
float p3_iris_rmax(float q_ang) {
    float q_poly = cos(3.14159265 / max(float(irisPoints), 3.0))
        / max(cos(mod(q_ang, 6.2831853 / max(float(irisPoints), 3.0))
              - 3.14159265 / max(float(irisPoints), 3.0)), 0.2);
    int q_s = int(floor(irisShape + 0.5));
    float q_r = 1.0;
    if (q_s == 1) q_r = q_poly;
    if (q_s == 2) q_r = 0.72 + 0.38 * abs(cos(q_ang * float(irisPoints) * 0.5));
    if (q_s == 3) q_r = 1.0 / max(max(abs(cos(q_ang)), abs(sin(q_ang))), 0.2) * 0.82;
    return mix(q_r, 1.0, clamp(0.5 + roundness * 0.5, 0.0, 1.0) * step(0.5, float(q_s)));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_rad = defocusWidth * aurea.region.z * 0.5;
    if (focusRadius > 0.001) {
        vec2 q_d = (uv - focusPoint) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0);
        q_rad *= smoothstep(focusRadius, focusRadius + focusSoft, length(q_d) * 1.6);
    }
    int q_taps = sx_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    vec4 q_gsum = vec4(0.0); float q_gw = 0.0;
    float q_gr = gaussBlur * aurea.region.z * 0.5;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_unit = vec2(cos(q_a), sin(q_a));
        float q_rr = sqrt(q_t);
        float q_rmax = p3_iris_rmax(q_a - irisRotate);
        float q_w = smoothstep(1.0, 0.92, q_rr / max(q_rmax, 0.05));
        q_w *= 1.0 + bokeh * smoothstep(0.55, 1.0, q_rr);
        if (lensNoise > 0.001) {
            vec2 q_np = (uv + fx_uv(q_unit * q_rr * q_rad)) * vec2(noiseFreq * noiseRelX, noiseFreq);
            q_w *= 1.0 + lensNoise * (fx_noise(q_np + noiseSeed * 17.0) - 0.5);
        }
        vec2 q_off = fx_rot(q_unit, irisRotate) * q_rr * q_rad
                   * vec2(anamorphic, relHeight);
        vec4 q_c;
        q_c.r = textureLod(fxa, sx_edge_uv(uv + fx_uv(q_off * (1.0 + chromaDist * 0.06 + colorFringe * 0.05)), edgeMode), 0.0).r;
        q_c.g = textureLod(fxa, sx_edge_uv(uv + fx_uv(q_off), edgeMode), 0.0).g;
        q_c.b = textureLod(fxa, sx_edge_uv(uv + fx_uv(q_off * (1.0 - chromaDist * 0.06 - colorFringe * 0.05)), edgeMode), 0.0).b;
        q_c.a = textureLod(fxa, sx_edge_uv(uv + fx_uv(q_off), edgeMode), 0.0).a;
        q_sum += q_c * q_w;
        q_wsum += q_w;
        if (q_gr > 0.5) {
            float q_gwt = exp(-2.4 * q_t);
            q_gsum += textureLod(fxa, sx_edge_uv(uv + fx_uv(q_unit * q_rr * q_gr), edgeMode), 0.0) * q_gwt;
            q_gw += q_gwt;
        }
    }
    vec4 q_def = fx_straight(q_sum / max(q_wsum, 1e-5));
    if (q_gr > 0.5) {
        vec4 q_g = fx_straight(q_gsum / max(q_gw, 1e-5));
        q_def = mix(q_def, q_g, clamp(gaussBlur * 6.0, 0.0, 0.85));
    }
    q_def.rgb = pow(max(q_def.rgb, vec3(0.0)), vec3(1.0 / max(useGamma, 0.05)));
    vec4 q_res = mix(q_orig, q_def, clamp(q_rad / 2.5, 0.0, 1.0));
    if (int(floor(defocusMode + 0.5)) == 1) q_res.rgb = vec3(sx_lum(q_res.rgb));
    q_res.rgb = q_res.rgb * brightness + offsetDarks;
    if (softBorders > 0.5) q_res.a *= p3_border(uv, max(q_rad, 2.0));
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    if (showShape > 0.5) {
        vec2 q_p = (uv - 0.5) * vec2(aurea.region.z / max(aurea.region.w, 1.0), 1.0) * 2.6;
        float q_rr = length(q_p);
        float q_in = smoothstep(1.0, 0.97, q_rr / max(p3_iris_rmax(atan(q_p.y, q_p.x) - irisRotate), 0.05));
        q_res = vec4(vec3(q_in * (1.0 + bokeh * smoothstep(0.55, 1.0, q_rr))), 1.0);
    }
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = q_def;
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Hex Bokeh", {"irisShape": 1, "irisPoints": 6, "defocusWidth": 0.13,
                       "boostHi": 1.4, "bokeh": 0.7, "irisRotate": 15}),
        ("Creamy Portrait", {"defocusWidth": 0.06, "useGamma": 1.25,
                             "boostHi": 0.25, "bokeh": -0.25,
                             "gaussBlur": 0.02, "focusRadius": 0.22,
                             "focusSoft": 0.35}),
        ("Anamorphic Oval", {"anamorphic": 0.55, "relHeight": 1.7,
                             "defocusWidth": 0.11, "colorFringe": 0.7,
                             "boostHi": 1.8}),
        ("Star Highlights", {"irisShape": 2, "irisPoints": 8,
                             "defocusWidth": 0.15, "boostHi": 2.2,
                             "hiThr": 0.65, "bokeh": 0.9}),
        ("Vintage Swirl Edge", {"defocusWidth": 0.1, "lensNoise": 0.7,
                                "noiseFreq": 22, "chromaDist": 1.1,
                                "roundness": -0.4}),
        ("Mono Dream", {"defocusMode": 1, "defocusWidth": 0.12,
                        "brightness": 1.1, "useGamma": 1.9}),
        ("Square Iris", {"irisShape": 3, "defocusWidth": 0.12,
                         "irisRotate": 20, "bokeh": 0.5}),
        ("Focus Pull Center", {"focusRadius": 0.16, "focusSoft": 0.22,
                               "defocusWidth": 0.16, "boostHi": 1.0}),
        ("Focus Off-Center", {"focusPoint": [0.32, 0.4], "focusRadius": 0.14,
                              "focusSoft": 0.3, "defocusWidth": 0.14}),
        ("Soap Bubble", {"bokeh": 1.6, "defocusWidth": 0.13, "boostHi": 1.6,
                         "hiThr": 0.55, "useGamma": 2.1}),
        ("Soft Gauss Blend", {"gaussBlur": 0.09, "defocusWidth": 0.09,
                              "bokeh": -0.4, "useGamma": 1.2}),
        ("Heavy Melt", {"defocusWidth": 0.3, "quality": 3, "mixSrc": 0.12,
                        "lensNoise": 0.35}),
        ("Subtle Defocus", {"defocusWidth": 0.035, "boostHi": 0.2,
                            "useGamma": 1.3, "quality": 2}),
    ]
    write_plugin("rack-defocus", "S_RackDefocus", "Blur+Sharpen",
                 "Circle-of-confusion defocus with iris shape, bokeh rim, highlight boost and lens noise.",
                 params, presets,
                 [{"glsl": prep, "scale": 0.5},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxa": "fxa"}}],
                 margin=384)


# --------------------------------------------------------------- S_Sharpen
def sharpen():
    params = [
        E("qualityMode", "Quality", ["Best Quality", "Fast"], 0),
        F("sharpAmp", "Sharpen Amp", 1.0, -2.0, 4.0),
        F("edgeThr", "Edge Threshold", 0.15, 0.0, 1.0),
        F("smallSize", "Small Detail Size", 0.01, 0.0, 0.2),
        F("scaleTiny", "Scale Tiny Details", 1.6, -2.0, 6.0),
        F("scaleSmall", "Scale Small Details", 1.2, -2.0, 6.0),
        F("scaleMedium", "Scale Medium Details", 0.7, -2.0, 6.0),
        F("scaleLarge", "Scale Large Details", 0.45, -2.0, 6.0),
        F("sharpWidth", "Sharpen Width", 0.112, 0.0, 1.0),
        F("sharpLuma", "Sharpen Luma", 1.0, -2.0, 4.0),
        F("sharpChroma", "Sharpen Chroma", 1.0, -2.0, 4.0),
        F("sharpRed", "Sharpen Red", 1.0, -2.0, 4.0),
        F("sharpGreen", "Sharpen Green", 1.0, -2.0, 4.0),
        F("sharpBlue", "Sharpen Blue", 1.0, -2.0, 4.0),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        F("haloLimit", "Halo Limit", 0.35, 0.0, 1.0),
        F("noiseThr", "Noise Threshold", 0.012, 0.0, 0.3),
        F("edgeProtect", "Edge Protection", 1.0, 0.0, 3.0),
        F("clarity", "Clarity", 0.0, -2.0, 3.0),
        F("microContrast", "Micro Contrast", 0.0, -1.0, 2.0),
        F("textureAmt", "Texture", 0.0, -2.0, 3.0),
        F("skinProtect", "Skin Protect", 0.0, 0.0, 1.0),
        F("satGuard", "Saturation Guard", 0.0, 0.0, 1.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
        B("softBorders", "Soft Borders", False),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        F("gammaSharp", "Sharpen Gamma", 1.0, 0.2, 3.0),
        F("radiusRelX", "Radius Rel X", 1.0, 0.0, 3.0),
        F("radiusRelY", "Radius Rel Y", 1.0, 0.0, 3.0),
        F("chromaSmooth", "Chroma Smooth", 0.0, 0.0, 1.0),
        B("lumaOnly", "Luma Only", False),
        F("ditherAmt", "Dither (%)", 0.0, 0.0, 50.0),
        I("seed", "Seed", 5, 0, 999),
        E("quality", "Tap Quality", QUALITY_OPTS, 2),
        E("viewMode", "View", ["Result", "Detail", "Edges", "Mask"], 0),
    ] + mask_params("Matte") + finishing()
    blur_pass = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(smallSize * aurea.region.z * 2.2, 3.0);
    vec2 q_uv = sx_edge_uv(uv, edgeMode);
    return sx_blur_aniso(aurea_source, q_uv,
        vec2(q_r * radiusRelX, q_r * radiusRelY), sx_taps(quality));
}
"""
    final = MASK_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec3 q_src = pow(max(q_orig.rgb, vec3(0.0)), vec3(gammaSharp));
    float q_small_r = clamp(smallSize * aurea.region.z * 0.55, 1.0, 24.0);
    float q_fast_r = clamp(sharpWidth * 36.0, 0.6, 40.0);
    int q_fast = int(floor(qualityMode + 0.5));
    float q_r1 = (q_fast == 1) ? q_fast_r : max(q_small_r * 0.5, 0.8);
    float q_r2 = (q_fast == 1) ? q_fast_r * 2.4 : max(q_small_r * 1.6, 1.6);
    int q_taps = sx_taps(quality);
    vec3 q_b1 = vec3(0.0); vec3 q_b2 = vec3(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_u = vec2(cos(q_a), sin(q_a)) * sqrt(q_t)
                 * vec2(radiusRelX, radiusRelY);
        float q_w = exp(-2.4 * q_t);
        vec3 q_c1 = fx_straight(textureLod(aurea_source,
            sx_edge_uv(uv + fx_uv(q_u * q_r1), edgeMode), 0.0)).rgb;
        vec3 q_c2 = fx_straight(textureLod(aurea_source,
            sx_edge_uv(uv + fx_uv(q_u * q_r2), edgeMode), 0.0)).rgb;
        q_b1 += pow(max(q_c1, vec3(0.0)), vec3(gammaSharp)) * q_w;
        q_b2 += pow(max(q_c2, vec3(0.0)), vec3(gammaSharp)) * q_w;
        q_wsum += q_w;
    }
    q_b1 /= max(q_wsum, 1e-5);
    q_b2 /= max(q_wsum, 1e-5);
    vec3 q_big = pow(max(fx_straight(textureLod(fxa, uv, 0.0)).rgb, vec3(0.0)),
                     vec3(gammaSharp));
    vec3 q_tiny = q_src - q_b1;
    vec3 q_small = q_b1 - q_b2;
    vec3 q_medium = q_b2 - q_big;
    vec3 q_large = q_src - q_big;
    vec3 q_detail;
    if (q_fast == 1) {
        q_detail = q_tiny * 1.4 + q_small * 0.5;
    } else {
        q_detail = q_tiny * scaleTiny + q_small * scaleSmall
                 + q_medium * scaleMedium + q_large * (scaleLarge * 0.35 + clarity)
                 + q_medium * microContrast + q_tiny * textureAmt;
    }
    float q_edge = sx_edge(uv, max(q_r1, 1.0)).x;
    float q_protect = 1.0 - edgeProtect * smoothstep(edgeThr, edgeThr * 2.2 + 0.02, q_edge);
    float q_noise_gate = smoothstep(noiseThr * 0.4, noiseThr + 0.01,
                                    sx_lum(abs(q_tiny)) + q_edge * 0.25);
    float q_gain = sharpAmp * clamp(q_protect, 0.0, 1.0) * q_noise_gate;
    if (skinProtect > 0.01) {
        vec3 q_hsv = fx_rgb2hsv(max(q_orig.rgb, vec3(0.0)));
        float q_skin = smoothstep(0.16, 0.05, abs(q_hsv.x - 0.07))
                     * smoothstep(0.08, 0.25, q_hsv.y) * smoothstep(0.95, 0.55, q_hsv.y);
        q_gain *= 1.0 - skinProtect * q_skin * 0.85;
    }
    float q_dl = sx_lum(q_detail);
    vec3 q_dchroma = q_detail - vec3(q_dl);
    vec3 q_add = (vec3(q_dl) * sharpLuma + q_dchroma * sharpChroma)
               * vec3(sharpRed, sharpGreen, sharpBlue) * q_gain;
    if (lumaOnly > 0.5) q_add = vec3(q_dl) * sharpLuma * q_gain;
    float q_lim = mix(10.0, 0.16, haloLimit);
    q_add = clamp(q_add, vec3(-q_lim), vec3(q_lim));
    vec3 q_res_rgb = pow(max(q_src + q_add, vec3(0.0)),
                         vec3(1.0 / max(gammaSharp, 0.05)));
    if (chromaSmooth > 0.01) {
        vec3 q_blur_rgb = pow(max(q_b2, vec3(0.0)), vec3(1.0 / max(gammaSharp, 0.05)));
        float q_l = sx_lum(q_res_rgb);
        q_res_rgb = mix(q_res_rgb, vec3(q_l) + (q_blur_rgb - vec3(sx_lum(q_blur_rgb))),
                        chromaSmooth);
    }
    if (satGuard > 0.01) q_res_rgb = sx_sat(q_res_rgb, 1.0 - satGuard * 0.35);
    q_res_rgb = q_res_rgb * brightness + offsetDarks;
    if (ditherAmt > 0.01) {
        q_res_rgb += (fx_hash(fx_px(uv) + seed * 3.1) - 0.5) * ditherAmt / 100.0 * 0.06;
    }
    vec4 q_res = vec4(q_res_rgb, q_orig.a);
    if (softBorders > 0.5) q_res = mix(q_orig, q_res, p3_border(uv, 6.0));
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(0.18) + q_detail * 2.0, 1.0);
    if (q_v == 2) q_res = vec4(vec3(clamp(q_edge * 2.0, 0.0, 1.0)), 1.0);
    if (q_v == 3) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Polyester Crisp", {"sharpAmp": 0.85, "edgeThr": 0.13,
                             "smallSize": 0.02, "scaleTiny": 2.2,
                             "scaleLarge": 1.1, "sharpChroma": 1.25,
                             "textureAmt": 0.7, "haloLimit": 0.5}),
        ("Gentle Polish", {"sharpAmp": 0.45, "edgeThr": 0.22, "haloLimit": 0.65,
                           "noiseThr": 0.03, "skinProtect": 0.6}),
        ("Fast Unsharp", {"qualityMode": 1, "sharpAmp": 1.3, "sharpWidth": 0.16,
                          "edgeThr": 0.3}),
        ("Clarity Punch", {"clarity": 1.1, "scaleLarge": 1.2, "sharpAmp": 0.8,
                           "microContrast": 0.5, "smallSize": 0.03}),
        ("Texture Grunge", {"textureAmt": 1.8, "scaleTiny": 2.6,
                            "noiseThr": 0.004, "edgeProtect": 0.4,
                            "haloLimit": 0.15, "ditherAmt": 12}),
        ("Portrait Skin Safe", {"skinProtect": 0.9, "sharpAmp": 0.9,
                                "chromaSmooth": 0.35, "edgeThr": 0.18,
                                "satGuard": 0.3}),
        ("Landscape Detail", {"scaleSmall": 1.9, "scaleMedium": 1.4,
                              "clarity": 0.6, "sharpChroma": 1.3,
                              "smallSize": 0.016}),
        ("Luma Only Clean", {"lumaOnly": True, "sharpAmp": 1.25,
                             "chromaSmooth": 0.5, "noiseThr": 0.025}),
        ("Red Channel Bite", {"sharpRed": 1.9, "sharpGreen": 0.8,
                              "sharpBlue": 0.55, "sharpAmp": 1.1}),
        ("Soft Source Rescue", {"sharpAmp": 1.7, "smallSize": 0.045,
                                "scaleMedium": 1.6, "scaleLarge": 1.0,
                                "clarity": 0.8, "edgeThr": 0.35}),
        ("Halo Free Edges", {"edgeProtect": 2.2, "edgeThr": 0.08,
                             "haloLimit": 0.85, "sharpAmp": 1.4}),
        ("Aniso Horizontal", {"radiusRelX": 2.2, "radiusRelY": 0.5,
                              "sharpAmp": 1.2, "quality": 3}),
        ("Gamma Detail", {"gammaSharp": 1.7, "sharpAmp": 1.15,
                          "scaleTiny": 2.0, "brightness": 1.03}),
    ]
    write_plugin("sharpen", "S_Sharpen", "Blur+Sharpen",
                 "Multi-band edge-aware sharpening with tiny-to-large detail scales, luma/chroma and per-channel gains.",
                 params, presets,
                 [{"glsl": blur_pass, "scale": 0.5},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxa": "fxa"}}],
                 margin=96)


# ----------------------------------------------------------------- S_ZBlur
def z_blur():
    params = [
        L("zLayer", "ZBuffer Layer"),
        F("focalDepth", "Focal Depth", 0.4, -0.5, 1.5),
        F("dof", "Depth Of Field", 0.1, 0.005, 1.0),
        F("blurWidth", "Blur Width", 0.168, 0.0, 0.6),
        F("blurRelX", "Blur Rel X", 1.0, 0.0, 4.0),
        F("blurRelY", "Blur Rel Y", 1.0, 0.0, 4.0),
        E("zType", "Z Buffer Type", ["Black Is Near", "White Is Near"], 1),
        E("showMode", "Show", ["Result", "In Focus Zone", "Depth", "Blur Amount"], 0),
        I("layers", "Layers", 5, 2, 50),
        E("layerMode", "Layer Mode", ["Interp", "Sharp Layers"], 0),
        F("widthNear", "Width Rel Near", 1.0, 0.0, 4.0),
        F("widthFar", "Width Rel Far", 1.0, 0.0, 4.0),
        F("fogNear", "Fog Near", 0.0, 0.0, 1.0),
        F("fogFar", "Fog Far", 0.0, 0.0, 1.0),
        C("fogColor", "Fog Color", "#808080"),
        E("zUse", "Zbuffer Use", MASK_USE, 0),
        B("softBorders", "Soft Borders", False),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        E("pseudoMode", "Pseudo Depth (no Z)",
          ["Gradient + Luma", "Luma", "Vertical", "Radial", "Horizontal"], 0),
        F("pseudoContrast", "Pseudo Contrast", 1.0, 0.0, 3.0),
        B("pseudoInvert", "Pseudo Invert", False),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 3.0),
        F("depthOffset", "Depth Offset", 0.0, -1.0, 1.0),
        F("depthScale", "Depth Scale", 1.0, 0.0, 3.0),
        F("nearClip", "Near Clip", 0.0, 0.0, 1.0),
        F("farClip", "Far Clip", 1.0, 0.0, 1.0),
        I("irisPoints", "Iris Points", 6, 3, 16),
        F("roundness", "Roundness", 1.0, -1.0, 1.0),
        A("irisRotate", "Iris Rotate (deg)", 0),
        F("bokeh", "Bokeh (rim)", 0.3, -1.0, 2.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 3),
        E("quality", "Quality", QUALITY_OPTS, 3),
    ] + prep_params(hi_boost=0.5) + mask_params() + finishing()
    depth_glsl = r"""
float p3_zchan(vec4 q_c) {
    int q_m = int(floor(zUse + 0.5));
    if (q_m == 1) return q_c.a;
    if (q_m == 2) return q_c.r;
    if (q_m == 3) return q_c.g;
    if (q_m == 4) return q_c.b;
    return sx_lum(fx_straight(q_c).rgb);
}
float p3_depth(vec2 q_uv) {
    float q_d;
    if (zLayer_connected) {
        q_d = p3_zchan(textureLod(zLayer, q_uv, 0.0));
        if (int(floor(zType + 0.5)) == 1) q_d = 1.0 - q_d;
    } else {
        float q_l = sx_lum(fx_straight(fx_src(q_uv)).rgb);
        int q_m = int(floor(pseudoMode + 0.5));
        float q_grad = q_uv.y;
        if (q_m == 1) q_grad = 1.0 - clamp(q_l * 1.6, 0.0, 1.0);
        if (q_m == 2) q_grad = q_uv.y;
        if (q_m == 3) q_grad = clamp(length(q_uv - 0.5) * 1.7, 0.0, 1.0);
        if (q_m == 4) q_grad = q_uv.x;
        if (q_m == 0) q_grad = clamp(q_uv.y * 0.72
            + (1.0 - clamp(q_l * 1.7, 0.0, 1.0)) * 0.38, 0.0, 1.0);
        q_d = 0.5 + (q_grad - 0.5) * pseudoContrast;
        if (pseudoInvert > 0.5) q_d = 1.0 - q_d;
    }
    q_d = pow(clamp(q_d, 0.0, 1.0), depthGamma) * depthScale + depthOffset;
    q_d = clamp(q_d, min(nearClip, farClip), max(nearClip, farClip));
    if (int(floor(layerMode + 0.5)) == 1) {
        float q_n = max(float(layers) - 1.0, 1.0);
        q_d = floor(q_d * q_n + 0.5) / q_n;
    } else {
        float q_n = max(float(layers), 2.0);
        float q_q = floor(q_d * q_n + 0.5) / q_n;
        q_d = mix(q_d, q_q, 0.35);
    }
    return q_d;
}
float p3_coc(float q_depth) {
    float q_dist = abs(q_depth - focalDepth);
    float q_k = clamp((q_dist - dof * 0.5) / max(dof * 2.2, 0.01), 0.0, 1.0);
    float q_rel = (q_depth < focalDepth) ? widthNear : widthFar;
    return q_k * blurWidth * aurea.region.z * 0.5 * q_rel;
}
"""
    final = MASK_GLSL + depth_glsl + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_depth = p3_depth(uv);
    float q_coc = p3_coc(q_depth);
    float q_maxr = blurWidth * aurea.region.z * 0.5
                 * max(widthNear, widthFar) * max(blurRelX, blurRelY);
    int q_taps = sx_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = fx_rot(vec2(cos(q_a), sin(q_a)), irisRotate)
                   * sqrt(q_t) * q_maxr * vec2(blurRelX, blurRelY);
        float q_dist = length(q_off);
        vec2 q_tuv = sx_edge_uv(uv + fx_uv(q_off), edgeMode);
        float q_tcoc = p3_coc(p3_depth(q_tuv));
        float q_poly = cos(3.14159265 / max(float(irisPoints), 3.0))
            / max(cos(mod(q_a, 6.2831853 / max(float(irisPoints), 3.0))
                  - 3.14159265 / max(float(irisPoints), 3.0)), 0.2);
        float q_shape = mix(q_poly, 1.0, clamp(0.5 + roundness * 0.5, 0.0, 1.0));
        float q_w = smoothstep(1.0, 0.75, q_dist / max(q_tcoc * q_shape, 0.6));
        q_w *= 1.0 + bokeh * smoothstep(0.55, 1.0, q_dist / max(q_tcoc, 0.6));
        q_w += 0.35 * exp(-q_dist * q_dist / max(q_coc * q_coc * 0.25, 1.0));
        q_sum += textureLod(fxa, q_tuv, 0.0) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = fx_straight(q_sum / max(q_wsum, 1e-5));
    q_blur.rgb = pow(max(q_blur.rgb, vec3(0.0)), vec3(1.0 / max(gammaBlur, 0.05)));
    vec4 q_res = mix(q_orig, q_blur, clamp(q_coc / 2.5, 0.0, 1.0));
    float q_fog = clamp(mix(fogNear, fogFar, clamp(q_depth, 0.0, 1.0)), 0.0, 1.0);
    q_res.rgb = mix(q_res.rgb, fogColor.rgb, q_fog);
    q_res.rgb *= brightness;
    if (softBorders > 0.5) q_res.a *= p3_border(uv, max(q_coc, 2.0));
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(showMode + 0.5));
    if (q_v == 1) q_res = vec4(mix(vec3(0.05), vec3(0.2, 1.0, 0.35),
        1.0 - clamp(q_coc / 6.0, 0.0, 1.0)), 1.0);
    if (q_v == 2) q_res = vec4(vec3(clamp(q_depth, 0.0, 1.0)), 1.0);
    if (q_v == 3) q_res = vec4(vec3(clamp(q_coc / max(q_maxr, 1.0), 0.0, 1.0)), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Portrait Depth", {"focalDepth": 0.35, "dof": 0.06, "blurWidth": 0.22,
                            "pseudoMode": 1, "hiBoost": 1.2, "bokeh": 0.6}),
        ("Landscape Tilt", {"pseudoMode": 2, "focalDepth": 0.55, "dof": 0.05,
                            "blurWidth": 0.2, "widthFar": 1.4}),
        ("Miniature Radial", {"pseudoMode": 3, "focalDepth": 0.25, "dof": 0.08,
                              "blurWidth": 0.26, "preSat": 1.3}),
        ("Foggy Far", {"fogFar": 0.65, "fogColor": "#A8B8C8",
                       "focalDepth": 0.3, "blurWidth": 0.2, "dof": 0.12}),
        ("Hex Depth Bokeh", {"irisPoints": 6, "roundness": -0.6,
                             "bokeh": 0.9, "blurWidth": 0.24, "hiBoost": 1.8}),
        ("Sharp Layers", {"layerMode": 1, "layers": 6, "blurWidth": 0.2,
                          "dof": 0.07}),
        ("Foreground Blur", {"focalDepth": 0.75, "widthNear": 1.8,
                             "widthFar": 0.4, "dof": 0.08, "blurWidth": 0.2}),
        ("Background Melt", {"focalDepth": 0.15, "widthFar": 1.9,
                             "widthNear": 0.5, "blurWidth": 0.24}),
        ("Anamorphic Depth", {"blurRelX": 0.55, "blurRelY": 1.8,
                              "blurWidth": 0.2, "hiBoost": 1.4}),
        ("Deep Focus", {"dof": 0.45, "blurWidth": 0.12, "focalDepth": 0.45}),
        ("Luma Depth Drama", {"pseudoMode": 1, "pseudoContrast": 1.8,
                              "focalDepth": 0.5, "blurWidth": 0.22,
                              "gammaBlur": 1.5}),
        ("Night Fog Bokeh", {"fogNear": 0.15, "fogFar": 0.5,
                             "fogColor": "#2A3648", "hiBoost": 2.4,
                             "hiThreshold": 0.5, "blurWidth": 0.22}),
        ("Subtle DOF", {"blurWidth": 0.07, "dof": 0.16, "quality": 2,
                        "hiBoost": 0.2}),
    ]
    write_plugin("z-blur", "S_ZBlur", "Blur+Sharpen",
                 "Depth-of-field blur from a ZBuffer layer (pseudo-depth fallback), with focal depth, fog and iris bokeh.",
                 params, presets,
                 [{"glsl": PREP_GLSL, "scale": 0.5},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxa": "fxa"}}],
                 margin=384)


# ---------------------------------------------------------- S_BleachBypass
def bleach_bypass():
    params = [
        F("amount", "Amount", 1.0, 0.0, 3.0),
        F("softFocus", "Soft Focus", 0.0, 0.0, 0.3),
        F("sharpenAmt", "Sharpen", 0.0, -2.0, 3.0),
        F("saturation", "Saturation", 1.0, 0.0, 4.0),
        F("scaleLights", "Scale Lights", 1.0, 0.0, 4.0),
        F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
        F("grainAmp", "Grain Amp", 0.12, 0.0, 2.0),
        F("grainAmpR", "Grain Amp Red", 0.9, 0.0, 3.0),
        F("grainAmpG", "Grain Amp Green", 1.0, 0.0, 3.0),
        F("grainAmpB", "Grain Amp Blue", 1.6, 0.0, 3.0),
        F("grainDarks", "Grain Darks", 0.2, 0.0, 2.0),
        F("grainBrights", "Grain Brights", 0.0, 0.0, 2.0),
        F("grainBlur", "Grain Blur", 0.0, 0.0, 1.0),
        F("grainBlurR", "Grain Blur Red", 1.0, 0.0, 3.0),
        F("grainBlurG", "Grain Blur Green", 0.9, 0.0, 3.0),
        F("grainBlurB", "Grain Blur Blue", 1.2, 0.0, 3.0),
        B("grainMono", "Grain Mono", False),
        F("grainSeed", "Grain Seed", 0.0, 0.0, 100.0),
        C("scaleColors", "Scale Colors", "#FFFFFF"),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        F("contrastAmt", "Silver Contrast", 1.0, 0.0, 3.0),
        F("highlightRoll", "Highlight Roll-off", 0.35, 0.0, 1.0),
        F("shadowCrush", "Shadow Crush", 0.25, 0.0, 1.0),
        F("midtoneContrast", "Midtone Contrast", 0.3, -1.0, 2.0),
        F("warmCool", "Warm / Cool", 0.0, -1.0, 1.0),
        F("fadeBlacks", "Fade Blacks", 0.0, 0.0, 0.5),
        F("localContrast", "Local Contrast", 0.0, -2.0, 3.0),
        F("halationAmt", "Halation", 0.0, 0.0, 2.0),
        C("halationColor", "Halation Color", "#FF5A2A"),
        F("grainSize", "Grain Size (px)", 1.4, 0.4, 6.0),
        F("grainSpeed", "Grain Speed", 1.0, 0.0, 4.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("gammaAmt", "Gamma", 1.0, 0.2, 3.0),
        E("quality", "Quality", QUALITY_OPTS, 2),
        E("viewMode", "View", ["Result", "Silver Layer", "Mask"], 0),
    ] + mask_params() + finishing()
    blur_pass = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(softFocus * aurea.region.z * 0.5, 4.0)
              + grainBlur * 10.0;
    return sx_blur_aniso(aurea_source, uv, vec2(q_r), sx_taps(quality));
}
"""
    final = MASK_GLSL + r"""
vec3 p3_overlay(vec3 q_base, vec3 q_top) {
    return mix(2.0 * q_base * q_top,
               1.0 - 2.0 * (1.0 - q_base) * (1.0 - q_top), step(0.5, q_base));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_blur = fx_straight(textureLod(fxa, uv, 0.0));
    vec3 q_src = max(q_orig.rgb, vec3(0.0));
    vec3 q_work = q_src + (q_src - q_blur.rgb) * (sharpenAmt * 0.8 + localContrast * 0.45);
    float q_soft_k = clamp(softFocus * 8.0, 0.0, 0.85);
    q_work = mix(q_work, q_blur.rgb, q_soft_k);
    q_work = max(q_work, vec3(0.0));
    float q_l = sx_lum(q_work);
    float q_silver_l = q_l;
    q_silver_l = clamp((q_silver_l - 0.18) * (1.0 + contrastAmt * 0.55) + 0.18, 0.0, 1.5);
    q_silver_l = mix(q_silver_l, q_silver_l * q_silver_l * (3.0 - 2.0 * q_silver_l),
                     clamp(midtoneContrast, 0.0, 1.0) * 0.7);
    if (midtoneContrast < 0.0) q_silver_l = mix(q_silver_l, sqrt(max(q_silver_l, 0.0)),
                                                -midtoneContrast * 0.5);
    q_silver_l *= 1.0 - shadowCrush * smoothstep(0.35, 0.0, q_l) * 0.55;
    q_silver_l = q_silver_l / (1.0 + highlightRoll * max(q_silver_l - 0.75, 0.0) * 1.6);
    float q_sat = saturation * (1.0 - 0.58 * clamp(amount, 0.0, 1.4));
    vec3 q_desat = sx_sat(q_work, max(q_sat, 0.0));
    vec3 q_silver = p3_overlay(clamp(q_desat, 0.0, 1.0), vec3(clamp(q_silver_l, 0.0, 1.0)));
    q_silver = mix(q_desat, q_silver, clamp(amount, 0.0, 1.0));
    if (amount > 1.0) q_silver = mix(q_silver,
        p3_overlay(clamp(q_silver, 0.0, 1.0), vec3(clamp(q_silver_l, 0.0, 1.0))),
        clamp(amount - 1.0, 0.0, 1.0) * 0.8);
    vec3 q_res_rgb = q_silver * scaleLights * scaleColors.rgb + offsetDarks;
    q_res_rgb *= vec3(1.0 + warmCool * 0.14, 1.0, 1.0 - warmCool * 0.14);
    q_res_rgb = q_res_rgb * (1.0 - fadeBlacks) + fadeBlacks * 0.55;
    if (halationAmt > 0.01) {
        float q_halo = smoothstep(0.55, 1.1, sx_lum(q_blur.rgb))
                     * (1.0 - smoothstep(0.8, 1.3, q_l));
        q_res_rgb += halationColor.rgb * q_halo * halationAmt * 0.35;
    }
    q_res_rgb = pow(max(q_res_rgb, vec3(0.0)), vec3(1.0 / max(gammaAmt, 0.05)))
              * brightness;
    if (grainAmp > 0.001) {
        float q_frame = floor(aurea.time.y * grainSpeed) + grainSeed * 13.7;
        vec2 q_gp = floor(fx_px(uv) / max(grainSize, 0.2));
        vec3 q_g;
        q_g.r = fx_hash(q_gp + q_frame * 0.913 + grainBlurR);
        q_g.g = fx_hash(q_gp + q_frame * 1.317 + grainBlurG * 7.0);
        q_g.b = fx_hash(q_gp + q_frame * 1.731 + grainBlurB * 13.0);
        vec3 q_gc;
        q_gc.r = fx_hash(floor(q_gp * 0.5) + q_frame * 0.913);
        q_gc.g = fx_hash(floor(q_gp * 0.5) + q_frame * 1.317 + 7.0);
        q_gc.b = fx_hash(floor(q_gp * 0.5) + q_frame * 1.731 + 13.0);
        q_g = mix(q_g, q_gc, clamp(grainBlur * vec3(grainBlurR, grainBlurG, grainBlurB),
                                    vec3(0.0), vec3(1.0)));
        if (grainMono > 0.5) q_g = vec3(q_g.g);
        float q_zone = mix(grainDarks + 0.55, grainBrights + 0.55,
                           clamp(q_l * 1.6, 0.0, 1.0));
        vec3 q_amp = vec3(grainAmpR, grainAmpG, grainAmpB);
        q_res_rgb += (q_g - 0.5) * grainAmp * q_amp * q_zone * 0.16;
    }
    vec4 q_res = vec4(max(q_res_rgb, vec3(0.0)), q_orig.a);
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(clamp(q_silver_l, 0.0, 1.0)), 1.0);
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("War Film", {"amount": 1.35, "saturation": 0.75, "contrastAmt": 1.5,
                      "shadowCrush": 0.55, "grainAmp": 0.3, "warmCool": -0.25}),
        ("Soft Silver", {"amount": 0.65, "softFocus": 0.045, "saturation": 1.15,
                         "highlightRoll": 0.7, "grainAmp": 0.06}),
        ("Crushed Mono", {"amount": 1.6, "saturation": 0.25,
                          "contrastAmt": 1.8, "shadowCrush": 0.8,
                          "grainMono": True, "grainAmp": 0.35}),
        ("Faded Print", {"amount": 0.8, "fadeBlacks": 0.16, "saturation": 0.85,
                         "contrastAmt": 0.6, "warmCool": 0.45, "grainAmp": 0.2}),
        ("Halation Nights", {"amount": 1.1, "halationAmt": 1.4,
                             "softFocus": 0.03, "saturation": 1.2,
                             "grainAmp": 0.25, "warmCool": 0.3}),
        ("Gritty Detail", {"sharpenAmt": 1.4, "localContrast": 1.1,
                           "amount": 1.2, "grainAmp": 0.4, "grainSize": 1.0}),
        ("Cool Steel", {"warmCool": -0.8, "scaleColors": "#DCE8F5",
                        "amount": 1.25, "saturation": 0.8}),
        ("Warm Sepia Silver", {"warmCool": 0.85, "scaleColors": "#F5E2C4",
                               "amount": 1.05, "fadeBlacks": 0.07}),
        ("High Key Bleach", {"scaleLights": 1.35, "offsetDarks": 0.05,
                             "amount": 0.9, "highlightRoll": 0.85,
                             "shadowCrush": 0.05}),
        ("Low Key Bleach", {"scaleLights": 0.75, "amount": 1.45,
                            "shadowCrush": 0.7, "brightness": 0.92}),
        ("Colour Pop Silver", {"saturation": 1.9, "amount": 0.85,
                               "contrastAmt": 1.3, "localContrast": 0.6}),
        ("Coarse Grain 16mm", {"grainAmp": 0.65, "grainSize": 2.6,
                               "grainAmpB": 2.2, "amount": 1.15,
                               "grainSpeed": 1.4}),
        ("Subtle Bypass", {"amount": 0.4, "saturation": 1.1, "grainAmp": 0.04,
                           "contrastAmt": 0.7, "mixSrc": 0.15}),
    ]
    write_plugin("bleach-bypass", "S_BleachBypass", "Adjust",
                 "Silver-retention bleach bypass: raised contrast, drained colour, soft focus, sharpen and per-channel film grain.",
                 params, presets,
                 [{"glsl": blur_pass, "scale": 0.5},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxa": "fxa"}}],
                 margin=128)


# ------------------------------------------------------------------ S_Tint
def tint():
    params = [
        C("tintLights", "Tint Lights", "#FFD9A8"),
        C("tintDarks", "Tint Darks", "#0A1428"),
        F("srcSat", "Source Saturation", 0.35, -2.0, 4.0),
        F("scaleLights", "Scale Lights", 1.0, 0.0, 4.0),
        F("offsetDarks", "Offset Darks", 0.0, -1.0, 1.0),
        F("amount", "Amount", 1.0, 0.0, 1.0),
        C("tintMids", "Tint Mids", "#7A6A58"),
        F("midAmt", "Mid Tint Amount", 0.0, 0.0, 2.0),
        F("midPoint", "Mid Point", 0.45, 0.0, 1.0),
        F("midWidth", "Mid Width", 0.35, 0.05, 1.0),
        F("shadowAmt", "Shadow Tint Amount", 1.0, 0.0, 3.0),
        F("highlightAmt", "Highlight Tint Amount", 1.0, 0.0, 3.0),
        F("balance", "Balance", 0.0, -1.0, 1.0),
        F("contrastAmt", "Contrast", 1.0, 0.0, 3.0),
        F("gammaAmt", "Gamma", 1.0, 0.2, 3.0),
        B("preserveLuma", "Preserve Luma", False),
        A("hueShift", "Hue Shift (deg)", 0),
        F("satPost", "Post Saturation", 1.0, 0.0, 3.0),
        F("vibrance", "Vibrance", 0.0, -1.0, 2.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("fadeAmt", "Fade", 0.0, 0.0, 1.0),
        F("blackPoint", "Black Point", 0.0, -0.3, 0.5),
        F("whitePoint", "White Point", 1.0, 0.4, 2.0),
        F("softClip", "Soft Clip", 0.25, 0.0, 1.0),
        F("gainR", "Gain Red", 1.0, 0.0, 3.0),
        F("gainG", "Gain Green", 1.0, 0.0, 3.0),
        F("gainB", "Gain Blue", 1.0, 0.0, 3.0),
        F("temperature", "Temperature", 0.0, -1.0, 1.0),
        F("softenAmt", "Soften (px)", 0.0, 0.0, 40.0),
        F("glowAmt", "Glow", 0.0, 0.0, 2.0),
        F("grainAmt", "Grain (%)", 0.0, 0.0, 60.0),
        F("grainSize", "Grain Size (px)", 1.4, 0.4, 6.0),
        I("seed", "Seed", 9, 0, 999),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("viewMode", "View", ["Result", "Luma Zones", "Mask"], 0),
    ] + mask_params() + finishing()
    final = MASK_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec3 q_src = max(q_orig.rgb, vec3(0.0));
    if (softenAmt > 0.5 || glowAmt > 0.01) {
        vec4 q_blur = fx_straight(sx_blur_aniso(aurea_source, uv,
            vec2(max(softenAmt, glowAmt * 18.0)), 24));
        q_src = mix(q_src, q_blur.rgb, clamp(softenAmt / 40.0, 0.0, 0.8));
        q_src += q_blur.rgb * glowAmt * 0.35
               * smoothstep(0.4, 1.0, sx_lum(q_blur.rgb));
    }
    vec3 q_c = clamp((q_src - blackPoint) / max(whitePoint - blackPoint, 0.05),
                     0.0, 4.0);
    q_c = max((q_c - 0.18) * contrastAmt + 0.18, vec3(0.0));
    q_c = pow(q_c, vec3(1.0 / max(gammaAmt, 0.05)));
    float q_l = sx_lum(q_c);
    vec3 q_base = mix(vec3(q_l), q_c, srcSat);
    float q_bal = clamp(q_l + balance * 0.25, 0.0, 1.5);
    vec3 q_tinted = q_base * mix(vec3(1.0), tintLights.rgb * 1.35, highlightAmt * 0.72)
                  * scaleLights;
    q_tinted += tintDarks.rgb * pow(clamp(1.0 - q_bal, 0.0, 1.0), 1.6) * shadowAmt;
    float q_mid = exp(-pow((q_l - midPoint) / max(midWidth, 0.02), 2.0));
    q_tinted = mix(q_tinted, q_tinted * tintMids.rgb * 1.9 + tintMids.rgb * 0.08,
                   clamp(midAmt * q_mid, 0.0, 1.0));
    q_tinted += offsetDarks * pow(clamp(1.0 - q_bal, 0.0, 1.0), 1.3);
    vec3 q_res_rgb = mix(q_c, q_tinted, amount);
    if (preserveLuma > 0.5) {
        float q_nl = max(sx_lum(q_res_rgb), 1e-4);
        q_res_rgb *= clamp(q_l / q_nl, 0.25, 3.0);
    }
    if (abs(hueShift) > 0.0001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_res_rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + hueShift / 6.2831853);
        q_res_rgb = fx_hsv2rgb(q_hsv);
    }
    float q_vib = 1.0 + vibrance * (1.0 - clamp(sx_lum(q_res_rgb), 0.0, 1.0));
    q_res_rgb = sx_sat(q_res_rgb, satPost * q_vib);
    q_res_rgb *= vec3(gainR, gainG, gainB)
               * vec3(1.0 + temperature * 0.18, 1.0, 1.0 - temperature * 0.18);
    q_res_rgb = q_res_rgb / (1.0 + softClip * max(q_res_rgb - 0.85, vec3(0.0)));
    q_res_rgb = mix(q_res_rgb, vec3(sx_lum(q_res_rgb) * 0.8 + 0.1), fadeAmt * 0.7);
    q_res_rgb *= brightness;
    if (grainAmt > 0.01) {
        vec2 q_gp = floor(fx_px(uv) / max(grainSize, 0.2));
        q_res_rgb += (fx_hash(q_gp + floor(aurea.time.y) * 0.71 + seed) - 0.5)
                   * grainAmt / 100.0 * 0.22;
    }
    vec4 q_res = vec4(max(q_res_rgb, vec3(0.0)), q_orig.a);
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(tintDarks.rgb * (1.0 - q_l)
        + tintMids.rgb * q_mid + tintLights.rgb * q_l, 1.0);
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Teal Orange", {"tintLights": "#FFB066", "tintDarks": "#062A33",
                         "srcSat": 0.55, "contrastAmt": 1.15,
                         "highlightAmt": 1.2, "shadowAmt": 1.3}),
        ("Sepia Archive", {"tintLights": "#F2D8A7", "tintDarks": "#2A1A0C",
                           "srcSat": 0.08, "fadeAmt": 0.35, "grainAmt": 18,
                           "blackPoint": 0.04}),
        ("Cyanotype", {"tintLights": "#D8ECFF", "tintDarks": "#0A2A5E",
                       "srcSat": 0.05, "contrastAmt": 1.2, "gammaAmt": 1.1}),
        ("Noir Silver", {"tintLights": "#F4F6F8", "tintDarks": "#05070A",
                         "srcSat": 0.0, "contrastAmt": 1.45,
                         "shadowAmt": 0.6, "grainAmt": 14}),
        ("Cross Process", {"tintLights": "#C8FF9A", "tintDarks": "#1A0A33",
                           "tintMids": "#FF7A4D", "midAmt": 0.55,
                           "srcSat": 0.8, "contrastAmt": 1.25}),
        ("Sunset Split", {"tintLights": "#FF9A5C", "tintDarks": "#2A1038",
                          "tintMids": "#C44D7A", "midAmt": 0.6,
                          "srcSat": 0.45, "temperature": 0.4}),
        ("Moonlight", {"tintLights": "#B9D2F2", "tintDarks": "#060D1F",
                       "srcSat": 0.3, "brightness": 0.9, "temperature": -0.5,
                       "glowAmt": 0.5}),
        ("Infrared False Colour", {"tintLights": "#FFD2E0",
                                   "tintDarks": "#12330F", "srcSat": 0.7,
                                   "hueShift": 120, "satPost": 1.4}),
        ("Duotone Poster", {"tintLights": "#FFE94D", "tintDarks": "#40106E",
                            "srcSat": 0.0, "contrastAmt": 1.6,
                            "midAmt": 0.35, "tintMids": "#E04D8A"}),
        ("Faded Polaroid", {"tintLights": "#FFF1D6", "tintDarks": "#3A2E33",
                            "srcSat": 0.6, "fadeAmt": 0.55,
                            "blackPoint": 0.07, "softenAmt": 6}),
        ("Matrix Green", {"tintLights": "#B6FFC4", "tintDarks": "#02140A",
                          "srcSat": 0.35, "contrastAmt": 1.2,
                          "temperature": -0.2}),
        ("Warm Skin Glow", {"tintLights": "#FFD9BE", "tintDarks": "#241016",
                            "srcSat": 0.75, "glowAmt": 0.7, "softenAmt": 10,
                            "preserveLuma": True}),
        ("Subtle Split", {"amount": 0.45, "srcSat": 0.85,
                          "tintLights": "#FFE4C2", "tintDarks": "#101A2A"}),
    ]
    write_plugin("tint", "S_Tint", "Adjust",
                 "Split-tone tint: light and dark regions coloured toward chosen tints, with mid-tone tint and source saturation.",
                 params, presets, [{"glsl": final + FIN_NOTE}], margin=64)


# ---------------------------------------------------------------- S_Emboss
def emboss():
    params = [
        L("bumpLayer", "Bumps Layer"),
        P("lightDir", "Light Dir", [0.28, 0.3]),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        C("lightColor", "Light Color", "#FFFFFF"),
        F("bumpsScale", "Bumps Scale", 1.5, -4.0, 6.0),
        F("bumpsThr", "Bumps Threshold", 0.0, 0.0, 1.0),
        F("bumpsSmooth", "Bumps Smooth (px)", 1.5, 0.0, 24.0),
        B("subpixelSmooth", "Subpixel Smooth", True),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        F("heightAmt", "Height Amount", 1.0, 0.0, 4.0),
        F("reliefContrast", "Relief Contrast", 1.0, 0.0, 3.0),
        F("ambient", "Ambient", 0.32, 0.0, 2.0),
        F("diffuseAmt", "Diffuse", 1.0, 0.0, 3.0),
        F("specularAmt", "Specular", 0.25, 0.0, 3.0),
        F("specularPower", "Specular Power", 24.0, 1.0, 128.0),
        F("lightHeight", "Light Height", 0.65, 0.05, 3.0),
        A("lightAngle", "Light Angle Offset (deg)", 0),
        C("shadowColor", "Shadow Color", "#1A2030"),
        C("highlightColor", "Highlight Color", "#FFFFFF"),
        F("colorizeAmt", "Colourise", 0.35, 0.0, 1.0),
        F("sourceMix", "Source Colour Mix", 0.75, 0.0, 1.0),
        B("invertHeight", "Invert Height", False),
        F("edgeWidth", "Edge Width (px)", 1.0, 0.25, 8.0),
        F("bumpContrast", "Bump Contrast", 1.0, 0.0, 3.0),
        F("bumpGamma", "Bump Gamma", 1.0, 0.2, 3.0),
        I("posterizeSteps", "Posterize Steps", 0, 0, 32),
        F("bevelSoft", "Bevel Softness", 0.4, 0.0, 1.0),
        F("saturation", "Saturation", 1.0, 0.0, 3.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        F("grainAmt", "Grain (%)", 0.0, 0.0, 60.0),
        I("seed", "Seed", 4, 0, 999),
        E("viewMode", "View", ["Result", "Height", "Normal", "Matte"], 0),
    ] + mask_params("Matte") + finishing()
    final = MASK_GLSL + r"""
float p3_height(vec2 q_uv) {
    vec4 q_c = bumpLayer_connected ? textureLod(bumpLayer, q_uv, 0.0)
                                   : fx_src(q_uv);
    float q_h = sx_lum(fx_straight(q_c).rgb);
    q_h = pow(clamp(q_h, 0.0, 1.5), bumpGamma);
    q_h = clamp((q_h - 0.18) * bumpContrast + 0.18, 0.0, 1.5);
    q_h = max(q_h - bumpsThr, 0.0) / max(1.0 - bumpsThr, 0.05);
    if (posterizeSteps > 0.5) {
        float q_n = float(int(floor(posterizeSteps + 0.5)));
        q_h = floor(q_h * q_n + 0.5) / q_n;
    }
    if (invertHeight > 0.5) q_h = 1.0 - q_h;
    return q_h * heightAmt;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    float q_step = (subpixelSmooth > 0.5)
        ? (0.7 + bumpsSmooth + edgeWidth * 0.5)
        : max(floor(bumpsSmooth + edgeWidth + 0.5), 1.0);
    vec2 q_e = fx_uv(vec2(q_step));
    float q_tl = p3_height(uv + vec2(-q_e.x, -q_e.y));
    float q_tc = p3_height(uv + vec2(0.0, -q_e.y));
    float q_tr = p3_height(uv + vec2(q_e.x, -q_e.y));
    float q_ml = p3_height(uv + vec2(-q_e.x, 0.0));
    float q_mr = p3_height(uv + vec2(q_e.x, 0.0));
    float q_bl = p3_height(uv + vec2(-q_e.x, q_e.y));
    float q_bc = p3_height(uv + vec2(0.0, q_e.y));
    float q_br = p3_height(uv + vec2(q_e.x, q_e.y));
    float q_hc = p3_height(uv);
    vec2 q_grad = vec2(q_tr + 2.0 * q_mr + q_br - q_tl - 2.0 * q_ml - q_bl,
                       q_bl + 2.0 * q_bc + q_br - q_tl - 2.0 * q_tc - q_tr)
                / max(q_step, 0.5);
    q_grad *= bumpsScale * reliefContrast;
    q_grad = sign(q_grad) * pow(abs(q_grad), vec2(1.0 - bevelSoft * 0.45));
    vec3 q_n = normalize(vec3(-q_grad * 2.2, 1.0));
    vec2 q_ld = fx_rot((lightDir - 0.5) * 2.0, lightAngle);
    vec3 q_light = normalize(vec3(q_ld, lightHeight));
    float q_diff = max(dot(q_n, q_light), 0.0);
    vec3 q_half = normalize(q_light + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(max(dot(q_n, q_half), 0.0), specularPower) * specularAmt;
    float q_shade = ambient + diffuseAmt * q_diff;
    vec3 q_relief = mix(shadowColor.rgb, highlightColor.rgb,
                        clamp(q_shade * 0.72, 0.0, 1.0)) * lightColor.rgb;
    vec3 q_shaded_src = max(q_orig.rgb, vec3(0.0)) * q_shade * lightColor.rgb
                      + lightColor.rgb * q_spec;
    vec3 q_res_rgb = mix(q_relief + lightColor.rgb * q_spec, q_shaded_src, sourceMix);
    q_res_rgb = mix(q_res_rgb, q_relief * (0.35 + q_hc), colorizeAmt * (1.0 - sourceMix * 0.5));
    q_res_rgb = sx_sat(q_res_rgb, saturation) * brightness;
    if (grainAmt > 0.01) {
        q_res_rgb += (fx_hash(fx_px(uv) + seed * 2.3) - 0.5) * grainAmt / 100.0 * 0.2;
    }
    vec4 q_res = vec4(max(q_res_rgb, vec3(0.0)), q_orig.a);
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(clamp(q_hc, 0.0, 1.0)), 1.0);
    if (q_v == 2) q_res = vec4(q_n * 0.5 + 0.5, 1.0);
    if (q_v == 3) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Stone Carving", {"colorizeAmt": 0.9, "sourceMix": 0.1,
                           "shadowColor": "#2A2E33", "highlightColor": "#C9CDD2",
                           "bumpsScale": 2.4, "ambient": 0.22, "grainAmt": 16}),
        ("Gold Foil", {"lightColor": "#FFD98A", "shadowColor": "#4A2E08",
                       "highlightColor": "#FFF3C4", "specularAmt": 1.4,
                       "specularPower": 64, "colorizeAmt": 0.8,
                       "sourceMix": 0.25, "bumpsScale": 1.1}),
        ("Chrome Relief", {"specularAmt": 2.0, "specularPower": 96,
                           "ambient": 0.18, "diffuseAmt": 0.7,
                           "shadowColor": "#0E1622", "highlightColor": "#EAF2FF",
                           "colorizeAmt": 0.65, "sourceMix": 0.35}),
        ("Paper Press", {"bumpsScale": 0.8, "bumpsSmooth": 3.5,
                         "ambient": 0.62, "diffuseAmt": 0.55,
                         "colorizeAmt": 0.25, "sourceMix": 0.85,
                         "lightHeight": 1.4}),
        ("Deep Engraving", {"invertHeight": True, "bumpsScale": 2.8,
                            "reliefContrast": 1.5, "ambient": 0.2,
                            "shadowColor": "#101014", "sourceMix": 0.45}),
        ("Neon Edge Light", {"lightColor": "#66E0FF", "shadowColor": "#0A0A2E",
                             "highlightColor": "#BFF4FF", "specularAmt": 1.1,
                             "colorizeAmt": 0.85, "sourceMix": 0.2,
                             "bumpsThr": 0.12}),
        ("Sunset Relief", {"lightDir": [0.12, 0.42],
                           "lightColor": "#FFB37A", "shadowColor": "#2E1638",
                           "highlightColor": "#FFE3C2", "colorizeAmt": 0.7,
                           "sourceMix": 0.4, "lightHeight": 0.35}),
        ("Posterized Print", {"posterizeSteps": 6, "bumpsScale": 2.0,
                              "saturation": 1.3, "colorizeAmt": 0.5,
                              "sourceMix": 0.6, "grainAmt": 10}),
        ("Soft Clay", {"bumpsSmooth": 7, "bevelSoft": 0.9, "ambient": 0.55,
                       "specularAmt": 0.08, "sourceMix": 0.9,
                       "saturation": 0.85}),
        ("Hard Chisel", {"bumpsSmooth": 0.4, "edgeWidth": 0.5,
                         "bumpsScale": 3.2, "bevelSoft": 0.05,
                         "reliefContrast": 1.6}),
        ("Threshold Relief", {"bumpsThr": 0.42, "bumpsScale": 2.6,
                              "colorizeAmt": 0.75, "sourceMix": 0.3,
                              "bumpContrast": 1.6}),
        ("Overhead Studio", {"lightDir": [0.5, 0.42], "lightHeight": 2.2,
                             "ambient": 0.45, "specularAmt": 0.5,
                             "sourceMix": 0.8}),
        ("Subtle Texture", {"bumpsScale": 0.55, "mixSrc": 0.35,
                            "ambient": 0.5, "colorizeAmt": 0.1,
                            "sourceMix": 0.95}),
    ]
    write_plugin("emboss", "S_Emboss", "Stylize",
                 "Directional relief embossing from a bumps layer or the source, with light colour, specular and colourise controls.",
                 params, presets, [{"glsl": final + FIN_NOTE}], margin=64)


# ---------------------------------------------------------------- S_Mosaic
def mosaic():
    params = [
        F("pixFreq", "Pixel Frequency", 36.0, 2.0, 400.0),
        F("pixRelH", "Pixel Rel Height", 1.0, 0.05, 6.0),
        P("pixShift", "Pixel Shift", [0.5, 0.5]),
        F("smoothColors", "Smooth Colors", 0.35, 0.0, 2.0),
        E("wrapMode", "Wrap", EDGE_OPTS, 3),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("opacityMode", "Opacity", OPACITY_OPTS, 0),
        E("blockShape", "Block Shape",
          ["Square", "Round", "Diamond", "Hexagon"], 0),
        F("gapAmt", "Gap (%)", 0.0, 0.0, 60.0),
        C("gapColor", "Gap Color", "#101014"),
        F("edgeSoft", "Edge Softness", 0.12, 0.0, 1.0),
        F("jitterAmt", "Jitter (%)", 0.0, 0.0, 60.0),
        I("seed", "Seed", 11, 0, 999),
        F("sizeVariation", "Size Variation (%)", 0.0, 0.0, 60.0),
        I("colorQuantize", "Colour Quantize", 0, 0, 32),
        F("saturation", "Saturation", 1.0, 0.0, 3.0),
        F("contrastAmt", "Contrast", 1.0, 0.0, 3.0),
        F("brightness", "Brightness", 1.0, 0.0, 4.0),
        F("outlineAmt", "Block Outline", 0.0, 0.0, 1.0),
        C("outlineColor", "Outline Color", "#000000"),
        F("outlineWidth", "Outline Width (%)", 8.0, 0.0, 40.0),
        A("gridRotate", "Grid Rotate (deg)", 0),
        F("pixRelW", "Pixel Rel Width", 1.0, 0.05, 6.0),
        E("sampleMode", "Sample Mode", ["Center", "Average", "Smooth Average"], 2),
        B("preserveAlpha", "Preserve Alpha", True),
        F("hueVariation", "Hue Variation (deg)", 0.0, 0.0, 180.0),
        F("valueVariation", "Value Variation (%)", 0.0, 0.0, 80.0),
        F("shiftSpeedX", "Shift Speed X", 0.0, -2.0, 2.0),
        F("shiftSpeedY", "Shift Speed Y", 0.0, -2.0, 2.0),
        B("chromaOnly", "Chroma Only", False),
        B("lumaOnly", "Luma Only", False),
        E("viewMode", "View", ["Result", "Blocks Only", "Mask"], 0),
    ] + mask_params() + finishing()
    blur_pass = r"""
vec4 aurea_main(vec2 uv) {
    float q_block = aurea.region.z / max(pixFreq, 1.0);
    float q_r = q_block * (0.35 + smoothColors * 0.9);
    return sx_blur_aniso(aurea_source, sx_edge_uv(uv, wrapMode), vec2(q_r), 32);
}
"""
    final = MASK_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_ctr = aurea.region.zw * 0.5;
    vec2 q_rp = fx_rot(q_px - q_ctr, gridRotate) + q_ctr;
    float q_bw = max(aurea.region.z / max(pixFreq, 1.0) * pixRelW, 1.0);
    float q_bh = max(q_bw * pixRelH, 1.0);
    vec2 q_shift = (pixShift - 0.5) * vec2(q_bw, q_bh) * 2.0
                 + vec2(shiftSpeedX, shiftSpeedY) * aurea.time.x * q_bw;
    vec2 q_cell = floor((q_rp + q_shift) / vec2(q_bw, q_bh));
    vec2 q_hash = fx_hash2(q_cell + seed * 1.37);
    vec2 q_jit = (q_hash - 0.5) * jitterAmt / 100.0 * vec2(q_bw, q_bh);
    vec2 q_center = (q_cell + 0.5) * vec2(q_bw, q_bh) - q_shift + q_jit;
    vec2 q_cuv = fx_uv(fx_rot(q_center - q_ctr, -gridRotate) + q_ctr);
    q_cuv = sx_edge_uv(q_cuv, wrapMode);
    int q_sm = int(floor(sampleMode + 0.5));
    vec4 q_block;
    if (q_sm == 0) q_block = fx_straight(fx_src(q_cuv));
    else if (q_sm == 1) q_block = fx_straight(mix(fx_src(q_cuv),
        textureLod(fxa, q_cuv, 0.0), 0.55));
    else q_block = fx_straight(textureLod(fxa, q_cuv, 0.0));
    vec2 q_local = ((q_rp + q_shift) / vec2(q_bw, q_bh)) - q_cell - 0.5;
    float q_size = 1.0 + (q_hash.x - 0.5) * sizeVariation / 50.0;
    q_local /= max(q_size, 0.2);
    int q_sh = int(floor(blockShape + 0.5));
    float q_d = max(abs(q_local.x), abs(q_local.y)) * 2.0;
    if (q_sh == 1) q_d = length(q_local * vec2(1.0, q_bh / q_bw)) * 2.0;
    if (q_sh == 2) q_d = (abs(q_local.x) + abs(q_local.y)) * 1.42;
    if (q_sh == 3) q_d = max(abs(q_local.x) * 1.15,
        abs(q_local.x) * 0.58 + abs(q_local.y)) * 1.72;
    float q_gap = gapAmt / 100.0;
    float q_in = smoothstep(1.0 - q_gap, 1.0 - q_gap - max(edgeSoft, 0.01) * 0.5, q_d);
    vec3 q_rgb = max(q_block.rgb, vec3(0.0));
    if (colorQuantize > 0.5) {
        float q_n = float(int(floor(colorQuantize + 0.5)));
        q_rgb = floor(pow(q_rgb, vec3(0.4545)) * q_n + 0.5) / q_n;
        q_rgb = pow(q_rgb, vec3(2.2));
    }
    if (hueVariation > 0.5 || valueVariation > 0.5) {
        vec3 q_hsv = fx_rgb2hsv(q_rgb);
        q_hsv.x = fract(q_hsv.x + (q_hash.y - 0.5) * hueVariation / 360.0);
        q_hsv.z *= 1.0 + (q_hash.x - 0.5) * valueVariation / 50.0;
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    q_rgb = sx_sat(q_rgb, saturation);
    q_rgb = max((q_rgb - 0.18) * contrastAmt + 0.18, vec3(0.0)) * brightness;
    if (chromaOnly > 0.5) q_rgb = vec3(sx_lum(q_orig.rgb))
        + (q_rgb - vec3(sx_lum(q_rgb)));
    if (lumaOnly > 0.5) q_rgb = vec3(sx_lum(q_rgb));
    float q_outline = outlineAmt
        * smoothstep(1.0 - outlineWidth / 100.0, 1.0, q_d) * q_in;
    q_rgb = mix(q_rgb, outlineColor.rgb, clamp(q_outline, 0.0, 1.0));
    q_rgb = mix(gapColor.rgb, q_rgb, q_in);
    float q_alpha = (preserveAlpha > 0.5) ? q_orig.a
        : mix(q_orig.a, q_block.a, q_in);
    vec4 q_res = vec4(max(q_rgb, vec3(0.0)), q_alpha);
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(q_rgb, 1.0);
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Censor Blocks", {"pixFreq": 14, "smoothColors": 0.8,
                           "sampleMode": 2, "saturation": 0.9}),
        ("Fine Pixel Art", {"pixFreq": 90, "colorQuantize": 8,
                            "saturation": 1.35, "contrastAmt": 1.15,
                            "sampleMode": 0, "smoothColors": 0.05}),
        ("LED Wall", {"pixFreq": 48, "blockShape": 1, "gapAmt": 26,
                      "gapColor": "#050508", "saturation": 1.5,
                      "brightness": 1.15, "edgeSoft": 0.3}),
        ("Stained Glass", {"pixFreq": 30, "gapAmt": 14, "gapColor": "#14100C",
                           "hueVariation": 26, "valueVariation": 30,
                           "saturation": 1.45, "jitterAmt": 18}),
        ("Hex Tiles", {"blockShape": 3, "pixFreq": 34, "gapAmt": 10,
                       "outlineAmt": 0.5, "saturation": 1.2}),
        ("Diamond Dither", {"blockShape": 2, "pixFreq": 44, "gapAmt": 8,
                            "colorQuantize": 6, "contrastAmt": 1.2}),
        ("Retro 8-Bit", {"pixFreq": 64, "colorQuantize": 5,
                         "saturation": 1.5, "sampleMode": 0,
                         "smoothColors": 0.0, "valueVariation": 12}),
        ("Tall Strips", {"pixRelW": 0.35, "pixRelH": 3.2, "pixFreq": 30,
                         "smoothColors": 0.5}),
        ("Wide Bricks", {"pixRelW": 2.4, "pixRelH": 0.55, "pixFreq": 26,
                         "gapAmt": 6, "outlineAmt": 0.35}),
        ("Tilted Grid", {"gridRotate": 18, "pixFreq": 38, "gapAmt": 9,
                         "jitterAmt": 12, "seed": 27}),
        ("Drifting Blocks", {"shiftSpeedX": 0.35, "shiftSpeedY": 0.12,
                             "pixFreq": 40, "hueVariation": 14}),
        ("Mono Newsprint", {"lumaOnly": True, "pixFreq": 52,
                            "colorQuantize": 7, "contrastAmt": 1.3,
                            "gapAmt": 5, "gapColor": "#E8E2D4"}),
        ("Subtle Texture", {"pixFreq": 120, "mixSrc": 0.45,
                            "smoothColors": 0.6}),
    ]
    write_plugin("mosaic", "S_Mosaic", "Stylize",
                 "Pixel-block mosaic with frequency, relative height, smooth colours, block shapes, gaps and outlines.",
                 params, presets,
                 [{"glsl": blur_pass, "scale": 0.25},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxa": "fxa"}}],
                 margin=96)


# --------------------------------------------------------------- S_Vignette
def vignette():
    params = [
        P("vigCenter", "Center", [0.5, 0.5]),
        F("squareness", "Squareness", 0.0, 0.0, 1.0),
        F("radius", "Radius", 0.9, 0.05, 3.0),
        F("relHeight", "Rel Height", 0.75, 0.05, 4.0),
        F("relWidth", "Rel Width", 1.0, 0.05, 4.0),
        A("vigRotate", "Rotate (deg)", 0),
        F("edgeSoft", "Edge Softness", 1.0, 0.0, 4.0),
        F("smoothCurve", "Smooth Curve", 0.4, 0.0, 1.0),
        C("vigColor", "Color", "#000000"),
        F("vigOpacity", "Opacity", 1.0, 0.0, 2.0),
        F("blurAmount", "Blur Amount", 0.0, 0.0, 0.4),
        B("blurInside", "Blur Inside", False),
        F("srcBright", "Source Brightness", 1.0, 0.0, 4.0),
        E("combine", "Combine",
          ["Composite", "Multiply", "Screen", "Add", "Vignette Only"], 0),
        E("opacityMode", "Opacity Mode", OPACITY_OPTS, 0),
        F("innerRadius", "Inner Radius", 0.0, 0.0, 2.0),
        F("falloffPower", "Falloff Power", 1.0, 0.2, 4.0),
        E("shapeMode", "Shape", ["Ellipse", "Rectangle", "Diamond"], 0),
        C("vigColor2", "Outer Color", "#1A0E08"),
        F("gradientAmt", "Colour Gradient", 0.0, 0.0, 1.0),
        F("centerGlow", "Center Glow", 0.0, 0.0, 2.0),
        F("centerBright", "Center Brightness", 1.0, 0.0, 3.0),
        F("centerSat", "Center Saturation", 1.0, 0.0, 3.0),
        F("edgeSat", "Edge Saturation", 1.0, 0.0, 3.0),
        F("edgeContrast", "Edge Contrast", 1.0, 0.0, 3.0),
        F("noiseAmt", "Dither (%)", 6.0, 0.0, 60.0),
        I("seed", "Seed", 6, 0, 999),
        F("pulseAmt", "Pulse Amount", 0.0, 0.0, 0.5),
        F("pulseSpeed", "Pulse Speed", 1.0, 0.0, 8.0),
        E("alphaMode", "Alpha Mode", ["Keep", "Darken Alpha", "Mask Alpha"], 0),
        F("chromaEdge", "Chroma Edge", 0.0, -1.0, 1.0),
        F("textureAmt", "Edge Texture", 0.0, 0.0, 1.0),
        F("textureScale", "Texture Scale", 18.0, 1.0, 120.0),
        F("mixSrc", "Mix With Source", 0.0, 0.0, 1.0),
        E("quality", "Quality", QUALITY_OPTS, 2),
        E("viewMode", "View", ["Result", "Vignette Shape", "Mask"], 0),
    ] + mask_params() + finishing()
    blur_pass = r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(blurAmount * aurea.region.z * 0.5, 3.0);
    return sx_blur_aniso(aurea_source, uv, vec2(q_r), sx_taps(quality));
}
"""
    final = MASK_GLSL + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_orig = fx_straight(fx_src(uv));
    vec4 q_blur = fx_straight(textureLod(fxa, uv, 0.0));
    float q_aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_d = (uv - vigCenter) * vec2(q_aspect, 1.0);
    q_d = fx_rot(q_d, vigRotate);
    q_d /= vec2(max(relWidth, 0.02), max(relHeight, 0.02));
    float q_pulse = 1.0 + pulseAmt * sin(aurea.time.x * pulseSpeed * 6.2831853);
    float q_rad = max(radius * q_pulse, 0.02);
    float q_ell = length(q_d) / q_rad;
    float q_rect = max(abs(q_d.x), abs(q_d.y)) * 1.35 / q_rad;
    float q_dia = (abs(q_d.x) + abs(q_d.y)) * 0.95 / q_rad;
    int q_sh = int(floor(shapeMode + 0.5));
    float q_shape_d = mix(q_ell, q_rect, squareness);
    if (q_sh == 1) q_shape_d = q_rect;
    if (q_sh == 2) q_shape_d = q_dia;
    float q_soft = max(edgeSoft, 0.01);
    float q_t = clamp((q_shape_d - innerRadius * 0.55) / q_soft, 0.0, 1.5);
    float q_curve = pow(q_t, falloffPower);
    float q_smooth = q_curve * q_curve * (3.0 - 2.0 * clamp(q_curve, 0.0, 1.0));
    float q_vig = clamp(mix(q_curve, q_smooth, smoothCurve), 0.0, 1.0);
    if (textureAmt > 0.01) {
        q_vig = clamp(q_vig + (fx_noise(uv * textureScale + seed * 3.7) - 0.5)
                    * textureAmt * q_vig, 0.0, 1.0);
    }
    float q_blur_k = clamp(blurAmount * 7.0, 0.0, 0.92);
    float q_zone = (blurInside > 0.5) ? (1.0 - q_vig) : q_vig;
    vec3 q_src = mix(max(q_orig.rgb, vec3(0.0)), max(q_blur.rgb, vec3(0.0)),
                     q_blur_k * q_zone);
    if (abs(chromaEdge) > 0.01) {
        vec2 q_off = fx_uv(normalize(q_d + vec2(1e-4)) * chromaEdge * 14.0 * q_vig);
        q_src.r = fx_straight(fx_src(uv + q_off)).r;
        q_src.b = fx_straight(fx_src(uv - q_off)).b;
    }
    q_src = sx_sat(q_src, mix(centerSat, edgeSat, q_vig));
    q_src = max((q_src - 0.18) * mix(1.0, edgeContrast, q_vig) + 0.18, vec3(0.0));
    q_src *= mix(centerBright, 1.0, q_vig) * srcBright;
    q_src += q_src * centerGlow * (1.0 - q_vig) * 0.6;
    vec3 q_vcol = mix(vigColor.rgb, vigColor2.rgb, gradientAmt * q_vig);
    float q_amt = clamp(q_vig * vigOpacity, 0.0, 1.0);
    vec3 q_res_rgb;
    int q_cm = int(floor(combine + 0.5));
    if (q_cm == 1) q_res_rgb = q_src * mix(vec3(1.0), q_vcol * 2.2, q_amt);
    else if (q_cm == 2) q_res_rgb = mix(q_src,
        q_src + q_vcol - q_src * q_vcol, q_amt);
    else if (q_cm == 3) q_res_rgb = q_src + q_vcol * q_amt;
    else if (q_cm == 4) q_res_rgb = mix(vec3(1.0), q_vcol, q_amt);
    else q_res_rgb = mix(q_src, q_vcol, q_amt);
    if (noiseAmt > 0.01) {
        q_res_rgb += (fx_hash(fx_px(uv) + seed * 5.1) - 0.5)
                   * noiseAmt / 100.0 * 0.05 * (0.3 + q_vig);
    }
    float q_alpha = q_orig.a;
    int q_am = int(floor(alphaMode + 0.5));
    if (q_am == 1) q_alpha *= 1.0 - q_amt * 0.85;
    if (q_am == 2) q_alpha *= 1.0 - q_amt;
    vec4 q_res = vec4(max(q_res_rgb, vec3(0.0)), q_alpha);
    q_res = mix(q_res, q_orig, mixSrc);
    float q_mask = p3_mask(uv);
    q_res = mix(q_orig, q_res, q_mask);
    int q_v = int(floor(viewMode + 0.5));
    if (q_v == 1) q_res = vec4(vec3(q_vig), 1.0);
    if (q_v == 2) q_res = vec4(vec3(q_mask), 1.0);
    return sx_finish(p3_opacity(q_res, q_orig), q_orig, uv);
}
"""
    presets = [
        ("Default", {}),
        ("Classic Cinema", {"radius": 0.82, "edgeSoft": 0.85,
                            "smoothCurve": 0.65, "vigOpacity": 1.05,
                            "centerBright": 1.05}),
        ("Soft Portrait Glow", {"vigColor": "#2A1A12", "radius": 1.0,
                                "edgeSoft": 1.5, "centerGlow": 0.55,
                                "centerSat": 1.12, "blurAmount": 0.06}),
        ("Hard Tunnel", {"radius": 0.52, "edgeSoft": 0.32, "vigOpacity": 1.25,
                         "innerRadius": 0.25, "falloffPower": 1.5}),
        ("Rectangular Matte", {"squareness": 0.92, "radius": 0.95,
                               "edgeSoft": 0.55, "relHeight": 0.62}),
        ("White Glow Frame", {"vigColor": "#FFFFFF", "combine": 2,
                              "radius": 0.88, "edgeSoft": 1.2,
                              "vigOpacity": 0.75}),
        ("Warm Sunset Edge", {"vigColor": "#3A1408", "vigColor2": "#12060E",
                              "gradientAmt": 0.85, "edgeSat": 1.35,
                              "centerGlow": 0.35, "radius": 0.9}),
        ("Cool Night Edge", {"vigColor": "#060D1F", "edgeSat": 0.65,
                             "edgeContrast": 1.25, "radius": 0.85,
                             "srcBright": 0.94}),
        ("Blurred Borders", {"blurAmount": 0.14, "radius": 0.86,
                             "edgeSoft": 1.1, "vigOpacity": 0.55,
                             "quality": 3}),
        ("Blurred Center", {"blurInside": True, "blurAmount": 0.1,
                            "radius": 0.8, "vigOpacity": 0.85}),
        ("Diamond Frame", {"shapeMode": 2, "radius": 0.95, "edgeSoft": 0.7,
                           "vigRotate": 8, "vigOpacity": 1.1}),
        ("Off-Center Spotlight", {"vigCenter": [0.36, 0.42], "radius": 0.72,
                                  "centerGlow": 0.8, "centerBright": 1.18,
                                  "edgeSoft": 0.9}),
        ("Pulsing Horror", {"pulseAmt": 0.09, "pulseSpeed": 0.7,
                            "radius": 0.68, "edgeSoft": 0.6,
                            "textureAmt": 0.35, "vigColor": "#0A0204"}),
        ("Subtle Finish", {"radius": 1.12, "edgeSoft": 1.6, "vigOpacity": 0.55,
                           "smoothCurve": 0.8}),
    ]
    write_plugin("vignette", "S_Vignette", "Stylize",
                 "Shaped vignette with squareness, radius, edge softness, smooth curve, colour, blur and combine modes.",
                 params, presets,
                 [{"glsl": blur_pass, "scale": 0.5},
                  {"glsl": final + FIN_NOTE, "inputs": {"fxa": "fxa"}}],
                 margin=192)


if __name__ == "__main__":
    blur()
    blur_directional()
    rack_defocus()
    sharpen()
    z_blur()
    bleach_bypass()
    tint()
    emboss()
    mosaic()
    vignette()
