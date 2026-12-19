#!/usr/bin/env python3
"""Generator: Batch "Other A" (10 effects) for AUREA — quality rebuild + v3 pass.

V3: complete documented original control sets first (Bendio 8 attach
points + unlimited bend, Color Llama per-pair Target Alpha + Brush
Radius, Composite Brush Key Softness / Precision max 100 / integer
Matte Blur, Dehancer Defringe/Gamma Correction/Color Separation/
Tonal Range/Expand Color Mode/Print Color Density/Color Head Gang+
Impact/Halation Smoothness/Bloom Details/Vignette size+roundness/
Breath contrast+colour/Gate Weave angle/Acutance+Skin Mask/Monitor,
Diopter sharpness+contrast, Dust image layer/Roughness/Gradient
blend/DOF, Furikake box/grid/ring emitters, bounce, child particles,
over-life size/opacity, focus depth, texture layer), then 50
functional extension params/effect (Detail / Colour Ext / Matte /
Output) behind visible_if section toggles, neutral defaults so promo
looks are unchanged. Totals ~100-127 params. Writes plugins/<slug>/
plus docs/aep/mine_other_a.json (no public AE matchNames found for
these effects 2026-12-19; recorded as null, never guessed).

Bendio, Color Llama, Colour Scheme Generator, Composite Brush, DehancerPro,
Despill Maestro, Diopter, Dust Transition, FluidMap, Furikake.
Research: docs/research/vimager_other_a.md. Independent, from-scratch cores
matching the originals' main controls first, promo-look defaults, generic
finish last (trimmed). Run: python3 tools/batches/other_a.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")


def _vis(d, sec):
    if sec:
        d["visible_if"] = {"param": sec, "equals": True}
    return d


def F(i, label, d, lo, hi, sec=None):
    return _vis({"id": i, "type": "float", "label": label, "default": d,
                 "min": lo, "max": hi}, sec)


def I(i, label, d, lo, hi, sec=None):
    return _vis({"id": i, "type": "int", "label": label, "default": d,
                 "min": lo, "max": hi}, sec)


def B(i, label, d=False, sec=None):
    return _vis({"id": i, "type": "bool", "label": label, "default": d}, sec)


def E(i, label, options, d=0, sec=None):
    return _vis({"id": i, "type": "enum", "label": label,
                 "options": options, "default": d}, sec)


def C(i, label, d, sec=None):
    return _vis({"id": i, "type": "color", "label": label, "default": d}, sec)


def P(i, label, d, sec=None):
    return _vis({"id": i, "type": "point", "label": label, "default": d}, sec)


def A(i, label, d=0, sec=None):
    return _vis({"id": i, "type": "angle", "label": label, "default": d,
                 "min": -360, "max": 360}, sec)


def L(i, label):
    return {"id": i, "type": "layerImage", "label": label}


EDGE_OPTS = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
QUALITY_OPTS = ["Fast", "Medium", "High", "Ultra"]

# ---- trimmed generic finish (10 params, always LAST, neutral defaults) ----
COMMON_PARAMS = [
    F("gradeBrightness", "Finish: Brightness (%)", 100, 0, 200),
    F("gradeContrast", "Finish: Contrast (%)", 100, 0, 200),
    F("gradeSaturation", "Finish: Saturation (%)", 100, 0, 250),
    A("gradeHue", "Finish: Hue Shift"),
    F("gradeGamma", "Finish: Gamma", 1.0, 0.4, 2.2),
    F("gradeTemperature", "Finish: Temperature (%)", 0, -100, 100),
    F("gradeTint", "Finish: Tint G-M (%)", 0, -100, 100),
    F("bloomAmount", "Finish: Bloom (%)", 0, 0, 200),
    F("bloomRadius", "Finish: Bloom Radius (px)", 32, 2, 200),
    F("bloomThreshold", "Finish: Bloom Threshold (%)", 45, 0, 95),
    F("grainAmount", "Finish: Grain (%)", 0, 0, 80),
    F("grainSize", "Finish: Grain Size (px)", 1.5, 0.6, 6),
    F("vignetteAmount", "Finish: Vignette (%)", 0, 0, 90),
    F("vignetteRadius", "Finish: Vignette Radius (%)", 62, 10, 120),
    E("masterBlendMode", "Finish: Blend With Original",
      ["Normal", "Add", "Screen", "Overlay", "Soft Light", "Lighten", "Multiply"], 0),
    F("masterMix", "Finish: Mix With Original (%)", 100, 0, 100),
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
// Perceptual Lab-like space (own approximation) for colour distances.
vec3 own_lab(vec3 q_lin) {
    vec3 q_s = fx_srgb(clamp(q_lin, vec3(0.0), vec3(1.5)));
    vec3 q_xyz = vec3(dot(q_s, vec3(0.4124, 0.3576, 0.1805)),
                      dot(q_s, vec3(0.2126, 0.7152, 0.0722)),
                      dot(q_s, vec3(0.0193, 0.1192, 0.9505)));
    q_xyz /= vec3(0.9505, 1.0, 1.089);
    vec3 q_f = mix(7.787 * q_xyz + vec3(0.1379),
                   pow(max(q_xyz, vec3(0.0)), vec3(0.3333)),
                   step(vec3(0.008856), q_xyz));
    return vec3(1.16 * q_f.y - 0.16, 5.0 * (q_f.x - q_f.y), 2.0 * (q_f.y - q_f.z));
}
float own_lab_dist2(vec3 q_a, vec3 q_b) {
    vec3 q_d = own_lab(q_a) - own_lab(q_b);
    q_d.x *= 0.65;
    return dot(q_d, q_d);
}
float own_skin(vec3 q_rgb) {
    vec3 q_hsv = fx_rgb2hsv(clamp(q_rgb, vec3(0.0), vec3(1.0)));
    float q_h = smoothstep(0.015, 0.05, q_hsv.x) * (1.0 - smoothstep(0.09, 0.15, q_hsv.x));
    float q_s = smoothstep(0.10, 0.28, q_hsv.y) * (1.0 - smoothstep(0.65, 0.9, q_hsv.y));
    float q_v = smoothstep(0.12, 0.3, q_hsv.z);
    return q_h * q_s * q_v;
}
float own_soft_knee(float q_x, float q_soft) {
    // 0 below 0, ~q_x above, smooth in between (softplus-like, own form).
    float q_s = max(q_soft, 0.0001);
    return q_s * log(1.0 + exp(clamp(q_x / q_s, -30.0, 30.0)));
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
    if (bloomAmount > 0.5) {
        vec4 q_acc = vec4(0.0);
        float q_wsum = 0.0;
        for (int q_i = 0; q_i < 16; ++q_i) {
            float q_t = (float(q_i) + 0.5) / 16.0;
            float q_a = float(q_i) * 2.39996323;
            vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * bloomRadius * sqrt(q_t));
            float q_w = exp(-2.4 * q_t);
            q_acc += fx_bright(fx_src(q_uv + q_off), bloomThreshold * 0.01, 0.35) * q_w;
            q_wsum += q_w;
        }
        q_c.rgb += (q_acc.rgb / max(q_wsum, 1e-5)) * (bloomAmount * 0.01);
    }
    q_c.rgb *= vec3(1.0 + gradeTemperature * 0.003,
                    1.0 - gradeTint * 0.0022,
                    1.0 - gradeTemperature * 0.003);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(gradeGamma, 0.05)));
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = own_sat(max(q_c.rgb, vec3(0.0)), gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c.rgb = fx_hsv2rgb(q_hsv);
    }
    if (vignetteAmount > 0.5) {
        float q_d = length((q_uv - vec2(0.5)) * vec2(1.0, 0.82)) * 1.55;
        q_c.rgb *= 1.0 - smoothstep(vignetteRadius * 0.01, vignetteRadius * 0.01 + 0.65, q_d) * (vignetteAmount * 0.01);
    }
    if (grainAmount > 0.5) {
        float q_frame = floor(aurea.time.x * 24.0);
        vec2 q_cell = floor(fx_px(q_uv) / max(grainSize, 0.3));
        float q_g = fx_hash(q_cell + vec2(seed, q_frame * 13.7)) - 0.5;
        float q_lum = clamp(fx_luma(q_c.rgb), 0.0, 1.0);
        q_c.rgb += q_g * (grainAmount * 0.01) * 0.30 * (0.35 + 0.65 * (1.0 - q_lum));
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
    return own_finish(own_ext_main(uv), uv);
}
"""

OWN_FINISH_LEAN = r"""
vec4 own_finish(vec4 q_eff, vec2 q_uv) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_base = fx_straight(q_src);
    vec4 q_c = fx_straight(q_eff);
    q_c.rgb *= gradeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (gradeContrast * 0.01) + vec3(0.18);
    q_c.rgb = own_sat(max(q_c.rgb, vec3(0.0)), gradeSaturation * 0.01);
    if (abs(gradeHue) > 0.001) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c.rgb, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + gradeHue / 6.2831853);
        q_c.rgb = fx_hsv2rgb(q_hsv);
    }
    float q_mix = clamp(masterMix * 0.01, 0.0, 1.0);
    float q_mode = masterBlendMode < 0.5 ? 0.0
        : (masterBlendMode < 1.5 ? 1.0
        : (masterBlendMode < 2.5 ? 3.0
        : (masterBlendMode < 3.5 ? 4.0
        : (masterBlendMode < 4.5 ? 5.0
        : (masterBlendMode < 5.5 ? 8.0 : 2.0)))));
    vec3 q_blended = fx_blend(q_base.rgb, max(q_c.rgb, vec3(0.0)), q_mode);
    vec3 q_col = mix(q_base.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    if (masterBlendMode > 0.5) q_a = max(q_src.a, q_c.a * q_mix);
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
vec4 aurea_main(vec2 uv) {
    return own_finish(own_ext_main(uv), uv);
}
"""


def preset(name, **kw):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return {"id": slug, "name": name, "set": kw}


LEAN_IDS = ["gradeBrightness", "gradeContrast", "gradeSaturation", "gradeHue",
            "masterBlendMode", "masterMix"]


# ---- v3 extension sections (neutral defaults, visible_if toggles) -------
def ext_params():
    D, Cc, M, O = ("showExtDetail", "showExtColor", "showExtMatte",
                   "showExtOutput")
    return [
        B(D, "Show Detail Section"),
        F("extSharpen", "Detail: Sharpen (%)", 0, 0, 300, D),
        F("extSharpenRadius", "Detail: Sharpen Radius (px)", 2, 0.5, 20, D),
        F("extSharpenThresh", "Detail: Sharpen Threshold (%)", 4, 0, 100, D),
        F("extClarity", "Detail: Clarity (%)", 0, -100, 100, D),
        F("extClarityRadius", "Detail: Clarity Radius (px)", 24, 2, 200, D),
        F("extEdgeGlow", "Detail: Edge Glow (%)", 0, 0, 300, D),
        C("extEdgeColor", "Detail: Edge Glow Colour", "#FFFFFF", D),
        F("extEdgeThresh", "Detail: Edge Threshold (%)", 12, 0, 100, D),
        F("extTexture", "Detail: Texture Enhance (%)", 0, 0, 200, D),
        F("extTextureScale", "Detail: Texture Scale (px)", 3, 0.5, 24, D),
        F("extDetailProtect", "Detail: Skin Protect (%)", 0, 0, 100, D),
        B(Cc, "Show Colour Ext Section"),
        F("extVibrance", "Colour Ext: Vibrance (%)", 0, -100, 150, Cc),
        F("extBlackPoint", "Colour Ext: Black Point (%)", 0, -50, 50, Cc),
        F("extWhitePoint", "Colour Ext: White Point (%)", 100, 50, 150, Cc),
        C("extShadowTint", "Colour Ext: Shadow Tint", "#1A2A4A", Cc),
        F("extShadowTintAmt", "Colour Ext: Shadow Tint (%)", 0, 0, 100, Cc),
        C("extHighlightTint", "Colour Ext: Highlight Tint", "#FFE8C8", Cc),
        F("extHighlightTintAmt", "Colour Ext: Highlight Tint (%)", 0, 0, 100, Cc),
        F("extSplitBalance", "Colour Ext: Split Balance (%)", 0, -100, 100, Cc),
        E("extChannelMix", "Colour Ext: Channel Mix",
          ["Normal", "Swap R-B", "Swap R-G", "Swap G-B", "Mono Red",
           "Mono Green", "Mono Blue"], 0, Cc),
        F("extFade", "Colour Ext: Fade (%)", 0, 0, 100, Cc),
        F("extDensity", "Colour Ext: Density (%)", 0, -100, 100, Cc),
        F("extFilmToe", "Colour Ext: Film Toe (%)", 0, 0, 100, Cc),
        F("extFilmShoulder", "Colour Ext: Film Shoulder (%)", 0, 0, 100, Cc),
        B(M, "Show Matte Section"),
        F("extAlphaGain", "Matte: Alpha Gain (%)", 100, 0, 400, M),
        F("extAlphaGamma", "Matte: Alpha Gamma", 1.0, 0.2, 3.0, M),
        F("extAlphaChoke", "Matte: Choke (px)", 0, -20, 20, M),
        F("extAlphaFeather", "Matte: Feather (px)", 0, 0, 40, M),
        E("extMaskSource", "Matte: Mask Source",
          ["None", "Source Alpha", "Source Luma", "Inverse Luma",
           "Effect Alpha"], 0, M),
        F("extMaskAmount", "Matte: Mask Amount (%)", 100, 0, 100, M),
        F("extMaskSoftness", "Matte: Mask Softness (%)", 10, 0, 100, M),
        B("extMaskInvert", "Matte: Invert Mask", False, M),
        C("extBgColor", "Matte: Background Colour", "#000000", M),
        F("extBgAmount", "Matte: Background Amount (%)", 0, 0, 100, M),
        B(O, "Show Output Section"),
        F("extScale", "Output: Scale (%)", 100, 10, 400, O),
        P("extOffset", "Output: Offset", [0.5, 0.5], O),
        A("extRotation", "Output: Rotation", 0, O),
        E("extFlip", "Output: Flip",
          ["None", "Flip Horizontal", "Flip Vertical", "Flip Both"], 0, O),
        F("extCaAmount", "Output: Chromatic Aberration (px)", 0, 0, 40, O),
        A("extCaAngle", "Output: CA Angle", 0, O),
        F("extPosterizeLevels", "Output: Posterize Levels", 256, 2, 256, O),
        F("extPosterizeMix", "Output: Posterize Mix (%)", 0, 0, 100, O),
        F("extDither", "Output: Dither (%)", 0, 0, 100, O),
        F("extScanlines", "Output: Scanlines (%)", 0, 0, 100, O),
        F("extScanScale", "Output: Scanline Scale (px)", 3, 1, 24, O),
        F("extPixelate", "Output: Pixelate (px)", 1, 1, 64, O),
    ]


EXT_GLSL = r"""
// ---- v3 extension layer (Detail / Colour Ext / Matte / Output) ----
vec4 own_ext_main(vec2 uv) {
    vec2 q_p = uv - vec2(0.5);
    if (showExtOutput > 0.5) {
        q_p = fx_rot(q_p, -extRotation) / max(extScale * 0.01, 0.01);
        int q_flip = int(floor(extFlip + 0.5));
        if (q_flip == 1) q_p.x = -q_p.x;
        else if (q_flip == 2) q_p.y = -q_p.y;
        else if (q_flip == 3) q_p = -q_p;
        q_p += extOffset - vec2(0.5);
    }
    vec2 q_suv = q_p + vec2(0.5);
    if (showExtOutput > 0.5 && extPixelate > 1.01) {
        vec2 q_px = fx_px(q_suv);
        q_suv = fx_uv((floor(q_px / extPixelate) + 0.5) * extPixelate);
    }
    vec4 q_c = fx_straight(own_effect_main(q_suv));
    if (showExtOutput > 0.5 && extCaAmount > 0.01) {
        vec2 q_ca = fx_dir(extCaAngle) * extCaAmount;
        vec4 q_r = fx_straight(own_effect_main(q_suv + fx_uv(q_ca)));
        vec4 q_b = fx_straight(own_effect_main(q_suv - fx_uv(q_ca)));
        q_c = vec4(q_r.r, q_c.g, q_b.b, q_c.a);
    }
    vec4 q_src = fx_straight(fx_src(q_suv));
    if (showExtDetail > 0.5) {
        float q_protect = 1.0 - own_skin(q_src.rgb) * extDetailProtect * 0.01;
        float q_r = max(extSharpenRadius, 0.5);
        vec3 q_blur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_r, 0.0)))).rgb +
                       fx_straight(fx_src(q_suv - fx_uv(vec2(q_r, 0.0)))).rgb +
                       fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_r)))).rgb +
                       fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_r)))).rgb) * 0.25;
        vec3 q_hp = q_src.rgb - q_blur;
        float q_gate = smoothstep(extSharpenThresh * 0.002,
                                  extSharpenThresh * 0.002 + 0.05,
                                  length(q_hp));
        q_c.rgb += q_hp * extSharpen * 0.01 * q_gate * q_c.a * q_protect;
        float q_cr = max(extClarityRadius, 1.0);
        vec3 q_cblur = (fx_straight(fx_src(q_suv + fx_uv(vec2(q_cr, 0.0)))).rgb +
                        fx_straight(fx_src(q_suv - fx_uv(vec2(q_cr, 0.0)))).rgb +
                        fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, q_cr)))).rgb +
                        fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, q_cr)))).rgb) * 0.25;
        float q_mid = clamp(1.0 - abs(clamp(fx_luma(q_c.rgb), 0.0, 1.0) - 0.5) * 1.6,
                            0.0, 1.0);
        q_c.rgb += (q_src.rgb - q_cblur) * extClarity * 0.01 * q_mid
                   * q_c.a * q_protect;
        float q_gx = fx_luma(fx_straight(fx_src(q_suv + fx_uv(vec2(2.0, 0.0)))).rgb)
                   - fx_luma(fx_straight(fx_src(q_suv - fx_uv(vec2(2.0, 0.0)))).rgb);
        float q_gy = fx_luma(fx_straight(fx_src(q_suv + fx_uv(vec2(0.0, 2.0)))).rgb)
                   - fx_luma(fx_straight(fx_src(q_suv - fx_uv(vec2(0.0, 2.0)))).rgb);
        float q_edge = clamp(length(vec2(q_gx, q_gy)) * 2.2, 0.0, 1.0);
        float q_eg = smoothstep(extEdgeThresh * 0.01,
                                extEdgeThresh * 0.01 + 0.35, q_edge);
        q_c.rgb += extEdgeColor.rgb * q_eg * extEdgeGlow * 0.01 * q_protect;
        float q_tex = fx_fbm(fx_px(q_suv) / max(extTextureScale, 0.5)
                             + float(seed) * 0.61, 3) - 0.5;
        q_c.rgb += q_hp * q_tex * extTexture * 0.02 * q_c.a * q_protect;
    }
    if (showExtColor > 0.5) {
        float q_lum = fx_luma(q_c.rgb);
        float q_sat = clamp(length(q_c.rgb - vec3(q_lum)) * 2.4, 0.0, 1.0);
        q_c.rgb = vec3(q_lum) + (q_c.rgb - vec3(q_lum))
                  * (1.0 + extVibrance * 0.01 * (1.0 - q_sat));
        float q_lo = extBlackPoint * 0.01;
        float q_hi = max(extWhitePoint * 0.01, q_lo + 0.05);
        q_c.rgb = clamp((q_c.rgb - vec3(q_lo)) / (q_hi - q_lo), 0.0, 4.0);
        float q_bal = extSplitBalance * 0.005;
        float q_sh = clamp(1.0 - q_lum * 2.0 + q_bal, 0.0, 1.0);
        float q_hl = clamp(q_lum * 2.0 - 1.0 + q_bal, 0.0, 1.0);
        q_c.rgb = mix(q_c.rgb, extShadowTint.rgb * (0.25 + q_lum * 1.4),
                      q_sh * extShadowTintAmt * 0.01);
        q_c.rgb = mix(q_c.rgb, extHighlightTint.rgb * (0.25 + q_lum * 1.1),
                      q_hl * extHighlightTintAmt * 0.01);
        int q_mix = int(floor(extChannelMix + 0.5));
        if (q_mix == 1) q_c.rgb = q_c.bgr;
        else if (q_mix == 2) q_c.rgb = q_c.grb;
        else if (q_mix == 3) q_c.rgb = q_c.rbg;
        else if (q_mix == 4) q_c.rgb = vec3(q_c.r);
        else if (q_mix == 5) q_c.rgb = vec3(q_c.g);
        else if (q_mix == 6) q_c.rgb = vec3(q_c.b);
        q_c.rgb = mix(q_c.rgb, vec3(0.18) + q_c.rgb * 0.72, extFade * 0.01);
        q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(exp(extDensity * 0.008)));
        q_c.rgb = mix(q_c.rgb,
                      q_c.rgb * q_c.rgb * (3.0 - 2.0 * clamp(q_c.rgb, 0.0, 1.0)),
                      extFilmToe * 0.01 * (1.0 - smoothstep(0.0, 0.5, q_lum)));
        q_c.rgb = mix(q_c.rgb, q_c.rgb / (q_c.rgb + vec3(0.45)) * 1.45,
                      extFilmShoulder * 0.01 * smoothstep(0.5, 1.0, q_lum));
    }
    if (showExtMatte > 0.5) {
        float q_a = pow(clamp(q_c.a, 0.0, 1.0),
                        1.0 / max(extAlphaGamma, 0.05)) * extAlphaGain * 0.01;
        float q_rad = abs(extAlphaChoke) + extAlphaFeather;
        if (q_rad > 0.01) {
            vec2 q_o = fx_uv(vec2(q_rad, q_rad));
            float q_nb = (fx_src(q_suv + q_o).a + fx_src(q_suv - q_o).a +
                          fx_src(q_suv + vec2(q_o.x, -q_o.y)).a +
                          fx_src(q_suv + vec2(-q_o.x, q_o.y)).a) * 0.25;
            float q_target = extAlphaChoke > 0.0
                ? min(q_a, q_nb * extAlphaGain * 0.01)
                : max(q_a, q_nb * extAlphaGain * 0.01);
            q_a = mix(q_a, q_target,
                      clamp(0.35 + extAlphaFeather * 0.02, 0.0, 1.0));
        }
        int q_ms = int(floor(extMaskSource + 0.5));
        if (q_ms != 0) {
            float q_m = q_ms == 1 ? q_src.a
                : q_ms == 2 ? clamp(fx_luma(q_src.rgb), 0.0, 1.0)
                : q_ms == 3 ? 1.0 - clamp(fx_luma(q_src.rgb), 0.0, 1.0)
                : q_c.a;
            float q_soft = max(extMaskSoftness * 0.01, 0.001);
            q_m = smoothstep(0.5 - q_soft, 0.5 + q_soft, q_m);
            if (extMaskInvert > 0.5) q_m = 1.0 - q_m;
            q_a *= mix(1.0, q_m, extMaskAmount * 0.01);
        }
        q_c.a = clamp(q_a, 0.0, 1.0);
        q_c.rgb = mix(q_c.rgb, extBgColor.rgb,
                      extBgAmount * 0.01 * (1.0 - q_c.a));
        q_c.a = mix(q_c.a, 1.0, extBgAmount * 0.01);
    }
    if (showExtOutput > 0.5) {
        if (extPosterizeMix > 0.01) {
            float q_lv = max(extPosterizeLevels - 1.0, 1.0);
            vec3 q_post = floor(fx_srgb(max(q_c.rgb, vec3(0.0))) * q_lv + 0.5)
                          / q_lv;
            q_c.rgb = mix(q_c.rgb, fx_lin(q_post), extPosterizeMix * 0.01);
        }
        float q_ign = fract(52.9829189 * fract(dot(fx_px(uv)
                          + float(seed) * 7.3, vec2(0.06711056, 0.00583715))));
        q_c.rgb += vec3((q_ign - 0.5) * extDither * 0.002);
        float q_scan = 0.5 + 0.5 * sin(fx_px(uv).y * 6.2831853
                                       / max(extScanScale, 1.0));
        q_c.rgb *= 1.0 - q_scan * extScanlines * 0.008;
    }
    return fx_out(q_c);
}
"""


def plug(slug, vendor, name, category, summary, params, presets, passes, margin,
         finish="full"):
    common = [dict(q) for q in COMMON_PARAMS
              if finish == "full" or q["id"] in LEAN_IDS]
    # Showcase the extension sections in a few existing presets.
    enrich = {2: {"showExtDetail": True, "extSharpen": 55,
                  "extClarity": 35},
              6: {"showExtColor": True, "extVibrance": 30,
                  "extFilmShoulder": 35},
              10: {"showExtOutput": True, "extDither": 18,
                   "extPosterizeLevels": 64, "extPosterizeMix": 25}}
    presets = [dict(pr, set={**pr["set"], **enrich.get(i, {})})
               for i, pr in enumerate(presets)]
    return dict(slug=slug, vendor=vendor, name=name, category=category,
                summary=summary, params=params + common + ext_params(),
                presets=presets, passes=passes, margin=margin, finish=finish)


PLUGINS = []

# ------------------------------------------------------------------ Bendio
# Original order: Bend, Start, End, Width Ratio, Render Pre/Post-Bend,
# Composite Operator/Opacity, Attach Points. Extensions after.
PLUGINS.append(plug(
    "bendio", "bendio", "Bendio", "Bendio Distort",
    "Bend a layer between Start and End points with rigid sections before "
    "and after the bend, attach-point markers and no cropping.",
    [
        F("bend", "Bend (deg)", 65, -720, 720),
        P("startPoint", "Start", [0.5, 0.78]),
        P("endPoint", "End", [0.5, 0.30]),
        F("widthRatio", "Width Ratio", 1.0, 0.25, 4),
        E("renderPreBend", "Render Pre-Bend",
          ["Static (Rigid)", "Follow Bend", "Hidden"], 0),
        E("renderPostBend", "Render Post-Bend",
          ["Static (Rigid)", "Follow Bend", "Hidden"], 0),
        E("compositeOperator", "Composite Operator",
          ["Over (End Over Start)", "Under (End Under Start)",
           "Add Overlap"], 0),
        F("compositeOpacity", "Composite Opacity (%)", 100, 0, 100),
        B("showAttachPoints", "Show Attach Points", False),
        P("attachPoint1", "Attach Point 1", [0.5, 0.55]),
        P("attachPoint2", "Attach Point 2", [0.5, 0.30]),
        P("attachPoint3", "Attach Point 3", [0.38, 0.62]),
        P("attachPoint4", "Attach Point 4", [0.62, 0.62]),
        P("attachPoint5", "Attach Point 5", [0.5, 0.66]),
        P("attachPoint6", "Attach Point 6", [0.42, 0.42]),
        P("attachPoint7", "Attach Point 7", [0.58, 0.42]),
        P("attachPoint8", "Attach Point 8", [0.5, 0.18]),
        C("attachColor", "Attach Marker Colour", "#FFD23F"),
        F("attachSize", "Attach Marker Size (px)", 14, 4, 60),
        # --- extensions (serve the bend, after the original controls) ---
        E("bendProfile", "Bend Profile",
          ["Circular Arc", "Smooth Ends", "Ease In", "Ease Out"], 0),
        F("bendOffset", "Bend Centre Offset (px)", 0, -400, 400),
        F("thicknessScale", "Thickness Scale (%)", 100, 25, 300),
        B("preserveThickness", "Preserve Thickness", True),
        F("stretchComp", "Stretch Compensation (%)", 0, -80, 80),
        F("overshoot", "Spring Overshoot (%)", 0, 0, 100),
        F("springSpeed", "Spring Speed (Hz)", 0.8, 0.05, 4),
        B("animateBend", "Animate Bend (Spring)", False),
        F("animAmount", "Animation Amount (deg)", 25, 0, 180),
        F("motionBlur", "Motion Blur (deg)", 0, 0, 90),
        I("motionSamples", "Motion Samples", 5, 1, 9),
        F("antialias", "Edge Antialias (px)", 1.2, 0, 6),
        F("shadowAmount", "Bend Shadow (%)", 18, 0, 90),
        A("shadowAngle", "Shadow Direction", 35),
        F("shadowSoftness", "Shadow Softness (px)", 24, 0, 160),
        F("chromaSplit", "Chromatic Split (px)", 0, 0, 24),
        F("edgeFeather", "Alpha Feather (px)", 0, 0, 60),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 0),
        F("offsetX", "Offset X (px)", 0, -600, 600),
        F("offsetY", "Offset Y (px)", 0, -600, 600),
        A("rotationAmount", "Rotation"),
        F("scaleAmount", "Scale (%)", 100, 25, 300),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Gentle Lean", bend=28, shadowAmount=32, thicknessScale=112),
        preset("Right Angle", bend=90, chromaSplit=6, shadowAmount=40),
        preset("U-Turn", bend=180, endPoint=[0.5, 0.42], thicknessScale=78, shadowAmount=48),
        preset("Full Curl", bend=320, endPoint=[0.5, 0.45], compositeOpacity=92),
        preset("Bend Left", bend=-75, overshoot=35, chromaSplit=4),
        preset("Horizontal Bend", bend=70, startPoint=[0.22, 0.5], endPoint=[0.68, 0.5]),
        preset("Leaf Spring", bend=55, animateBend=True, overshoot=55, springSpeed=1.4,
               motionBlur=18),
        preset("Waving Stem", bend=40, animateBend=True, animAmount=38, springSpeed=0.6),
        preset("Attach Rig View", bend=80, showAttachPoints=True, attachSize=26, shadowAmount=0),
        preset("Thick Ribbon", bend=110, thicknessScale=150, widthRatio=1.5),
        preset("Thin Ribbon", bend=130, thicknessScale=55, widthRatio=0.7),
        preset("Soft Shadow Bend", bend=85, shadowAmount=45, shadowSoftness=60),
        preset("Poster Bend", bend=95, gradeSaturation=130, gradeContrast=112,
               chromaSplit=4),
    ],
    [(1.0, OWN_COMMON + r"""
// Bendio geometry: source coords (x along Start->End, y across).
// Forward arc: radius R = L/theta, centre at (0, R) in bend space.
float bendio_profile(float q_t) {
    int q_m = int(floor(bendProfile + 0.5));
    if (q_m == 1) return q_t * q_t * (3.0 - 2.0 * q_t);
    if (q_m == 2) return q_t * q_t;
    if (q_m == 3) return 1.0 - (1.0 - q_t) * (1.0 - q_t);
    return q_t;
}
vec2 bendio_forward(vec2 q_src_px, vec2 q_s, vec2 q_u, vec2 q_n,
                    float q_len, float q_theta) {
    vec2 q_rel = q_src_px - q_s;
    float q_x = dot(q_rel, q_u);
    float q_y = dot(q_rel, q_n);
    vec2 q_local;
    if (abs(q_theta) < 0.0005) {
        q_local = vec2(q_x, q_y);
    } else if (q_x < 0.0 && renderPreBend < 0.5) {
        q_local = vec2(q_x, q_y);
    } else if (q_x > q_len && renderPostBend < 0.5) {
        float q_r = q_len / q_theta;
        vec2 q_b = vec2(q_r * sin(q_theta), q_r * (1.0 - cos(q_theta)));
        vec2 q_tan = vec2(cos(q_theta), sin(q_theta));
        vec2 q_nor = vec2(-sin(q_theta), cos(q_theta));
        q_local = q_b + (q_x - q_len) * q_tan + q_y * q_nor;
    } else {
        float q_r = q_len / q_theta;
        float q_phi = q_theta * bendio_profile(clamp(q_x / q_len, -1.0, 2.0));
        float q_rho = q_r - q_y;
        q_local = vec2(q_rho * sin(q_phi), q_r - q_rho * cos(q_phi));
    }
    return q_s + q_u * q_local.x + q_n * q_local.y;
}
// Sample one candidate region; returns premultiplied colour, a=0 if invalid.
vec4 bendio_sample(vec2 q_src_px, float q_x, float q_y, float q_len) {
    vec2 q_uv = fx_uv(q_src_px);
    vec4 q_c = fx_src(own_edge_uv(q_uv, edgeMode));
    if (edgeFeather > 0.5) {
        float q_d = min(min(q_uv.x, 1.0 - q_uv.x), min(q_uv.y, 1.0 - q_uv.y));
        q_c *= smoothstep(0.0, edgeFeather / max(aurea.region.z, 1.0), q_d);
    }
    return q_c;
}
vec4 bendio_render(vec2 q_px, float q_theta) {
    vec2 q_s = fx_px(startPoint);
    vec2 q_e = fx_px(endPoint);
    vec2 q_axis = q_e - q_s;
    float q_len = max(length(q_axis), 8.0);
    vec2 q_u = q_axis / q_len;
    vec2 q_n = vec2(-q_u.y, q_u.x);
    vec2 q_rel = q_px - q_s;
    float q_sx = dot(q_rel, q_u);
    float q_sy = dot(q_rel, q_n) / max(widthRatio, 0.05);
    q_sy += bendOffset;
    vec4 q_pre = vec4(0.0);
    vec4 q_arc = vec4(0.0);
    vec4 q_post = vec4(0.0);
    float q_thick = thicknessScale * 0.01;
    if (abs(q_theta) < 0.0005) {
        vec2 q_src = q_s + q_u * q_sx + q_n * (q_sy / q_thick);
        return bendio_sample(q_src, q_sx, q_sy, q_len);
    }
    float q_r = q_len / q_theta;
    // Pre-bend rigid region.
    if (renderPreBend < 1.5 && q_sx < 0.0) {
        vec2 q_src = q_s + q_u * q_sx + q_n * (q_sy / q_thick);
        q_pre = bendio_sample(q_src, q_sx, q_sy, q_len);
        if (renderPreBend > 0.5) q_pre = vec4(0.0);
    }
    // Arc region (try wrap candidates for bends past 180 deg).
    {
        float q_rho = length(vec2(q_sx, q_r - q_sy));
        float q_y = (q_r - q_rho);
        if (preserveThickness < 0.5) q_y *= 1.0 + stretchComp * 0.01;
        q_y = q_y / q_thick * (1.0 + stretchComp * 0.004);
        float q_phi0 = atan(q_sx, q_r - q_sy);
        for (int q_k = -1; q_k <= 1; ++q_k) {
            float q_phi = q_phi0 + float(q_k) * 6.2831853;
            float q_t = q_phi / q_theta;
            float q_x = q_t * q_len;
            bool q_in = q_t >= -0.001 && q_t <= 1.001;
            if (renderPreBend > 0.5 && renderPreBend < 1.5 && q_t < 0.0) q_in = q_t >= -1.0;
            if (renderPostBend > 0.5 && renderPostBend < 1.5 && q_t > 1.0) q_in = q_t <= 2.0;
            if (q_in && q_arc.a < 0.999) {
                vec2 q_src = q_s + q_u * q_x + q_n * q_y;
                vec4 q_c = bendio_sample(q_src, q_x, q_y, q_len);
                q_arc = q_c + q_arc * (1.0 - q_c.a);
            }
        }
    }
    // Post-bend rigid region, rotated by the full bend angle.
    if (renderPostBend < 1.5) {
        vec2 q_b = vec2(q_r * sin(q_theta), q_r * (1.0 - cos(q_theta)));
        vec2 q_tan = vec2(cos(q_theta), sin(q_theta));
        vec2 q_nor = vec2(-sin(q_theta), cos(q_theta));
        vec2 q_d = vec2(q_sx, q_sy) - q_b;
        float q_x = q_len + dot(q_d, q_tan);
        float q_y = dot(q_d, q_nor) / q_thick;
        if (q_x >= q_len - 0.5) {
            vec2 q_src = q_s + q_u * q_x + q_n * q_y;
            q_post = bendio_sample(q_src, q_x, q_y, q_len);
            if (renderPostBend > 0.5) q_post = vec4(0.0);
        }
    }
    float q_op = compositeOpacity * 0.01;
    int q_op_mode = int(floor(compositeOperator + 0.5));
    vec4 q_out;
    if (q_op_mode == 1) {
        q_out = q_pre + q_arc * (1.0 - q_pre.a);
        q_out = q_out + q_post * (1.0 - q_out.a);
    } else if (q_op_mode == 2) {
        q_out = clamp(q_pre + q_arc + q_post, vec4(0.0), vec4(1.5));
    } else {
        q_out = q_post + q_arc * (1.0 - q_post.a);
        q_out = q_out + q_pre * (1.0 - q_out.a);
    }
    return q_out * q_op;
}
vec4 aurea_main(vec2 uv) {
    float theta = radians(bend);
    if (animateBend > 0.5) {
        float t = aurea.time.x * springSpeed;
        float spring = sin(t * 6.2831853) * exp(-fract(t) * (2.2 - overshoot * 0.018));
        theta += radians(animAmount) * spring;
    }
    vec2 px = fx_px(uv);
    px = fx_px(vec2(0.5)) + fx_rot(px - fx_px(vec2(0.5)), -rotationAmount)
         / max(scaleAmount * 0.01, 0.05) - vec2(offsetX, offsetY);
    vec4 col = vec4(0.0);
    int samples = motionBlur > 0.5 ? int(clamp(motionSamples, 1.0, 9.0)) : 1;
    for (int i = 0; i < 9; ++i) {
        if (i >= samples) break;
        float f = samples > 1 ? (float(i) / float(samples - 1) - 0.5) : 0.0;
        vec2 jitter = vec2(0.0);
        if (antialias > 0.05 && samples == 1) {
            jitter = (fx_hash2(floor(px) + float(seed)) - vec2(0.5)) * antialias;
        }
        col += bendio_render(px + jitter, theta + radians(motionBlur) * f);
    }
    col /= float(samples);
    if (chromaSplit > 0.05) {
        vec2 coff = vec2(chromaSplit, 0.0);
        float rr = bendio_render(px + coff, theta).r;
        float bb = bendio_render(px - coff, theta).b;
        col = vec4(rr, col.g, bb, col.a);
    }
    // Soft shadow cast by the bent part onto the rigid part.
    if (shadowAmount > 0.5) {
        vec2 soff = fx_dir(shadowAngle) * shadowSoftness;
        float occ = bendio_render(px - soff, theta).a;
        float sh = occ * (1.0 - col.a * 0.55) * shadowAmount * 0.01;
        col.rgb *= 1.0 - clamp(sh, 0.0, 0.85);
        col.a = max(col.a, sh * 0.35);
    }
    if (showAttachPoints > 0.5) {
        vec2 s = fx_px(startPoint);
        vec2 e = fx_px(endPoint);
        vec2 axis = e - s;
        float len = max(length(axis), 8.0);
        vec2 u = axis / len;
        vec2 n = vec2(-u.y, u.x);
        vec2 pts[8];
        pts[0] = attachPoint1; pts[1] = attachPoint2;
        pts[2] = attachPoint3; pts[3] = attachPoint4;
        pts[4] = attachPoint5; pts[5] = attachPoint6;
        pts[6] = attachPoint7; pts[7] = attachPoint8;
        for (int i = 0; i < 8; ++i) {
            vec2 fwd = bendio_forward(fx_px(pts[i]), s, u, n, len, theta);
            float d = length(px - fwd);
            float ring = smoothstep(attachSize * 0.5, attachSize * 0.5 - 2.0, d)
                       - smoothstep(attachSize * 0.28, attachSize * 0.28 - 2.0, d);
            float dotm = smoothstep(3.0, 1.5, d);
            float m = clamp(ring + dotm, 0.0, 1.0);
            col = mix(col, vec4(attachColor.rgb, 1.0), m);
        }
    }
    vec4 src = fx_src(uv);
    return mix(src, col, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=640,
))

# -------------------------------------------------------------- Color Llama
# Original order: Style, Color Blend, LUT Softness, Swatch/Target pairs.
PLUGINS.append(plug(
    "color-llama", "color-llama", "Color Llama", "Color Llama Color",
    "Fuzzy colour pairs that turn one colour into another: grade, match "
    "brand colours or stylise with smooth, sharp or posterized blending.",
    [
        E("style", "Style", ["Change Color", "Replace Color"], 0),
        E("colorBlend", "Color Blend",
          ["Smooth (Color)", "Sharp (Keying)", "Posterized (Stylized)"], 0),
        F("lutSoftness", "LUT Softness (%)", 18, 0, 100),
        C("swatch1", "Pair 1 Swatch Color", "#E8762D"),
        C("target1", "Pair 1 Target Color", "#D6336C"),
        F("pair1Weight", "Pair 1 Weight (%)", 100, 0, 200),
        F("targetAlpha1", "Pair 1 Target Alpha (%)", 100, 0, 100),
        C("swatch2", "Pair 2 Swatch Color", "#3E9B4F"),
        C("target2", "Pair 2 Target Color", "#14919B"),
        F("pair2Weight", "Pair 2 Weight (%)", 85, 0, 200),
        F("targetAlpha2", "Pair 2 Target Alpha (%)", 100, 0, 100),
        C("swatch3", "Pair 3 Swatch Color", "#2D5DA8"),
        C("target3", "Pair 3 Target Color", "#6C3FA0"),
        F("pair3Weight", "Pair 3 Weight (%)", 70, 0, 200),
        F("targetAlpha3", "Pair 3 Target Alpha (%)", 100, 0, 100),
        C("swatch4", "Pair 4 Swatch Color (Anchor)", "#C68863"),
        C("target4", "Pair 4 Target Color (Anchor)", "#C68863"),
        F("pair4Weight", "Pair 4 Weight (%)", 90, 0, 200),
        F("targetAlpha4", "Pair 4 Target Alpha (%)", 100, 0, 100),
        C("swatch5", "Pair 5 Swatch Color", "#E8D44D"),
        C("target5", "Pair 5 Target Color", "#F2A03D"),
        F("pair5Weight", "Pair 5 Weight (%)", 0, 0, 200),
        F("targetAlpha5", "Pair 5 Target Alpha (%)", 100, 0, 100),
        C("swatch6", "Pair 6 Swatch Color", "#22262B"),
        C("target6", "Pair 6 Target Color", "#1B2A4A"),
        F("pair6Weight", "Pair 6 Weight (%)", 0, 0, 200),
        A("targetHue", "Target Hue Shift"),
        F("targetSaturation", "Target Saturation (%)", 100, 0, 250),
        F("targetLightness", "Target Lightness (%)", 100, 0, 250),
        F("reach", "Swatch Reach (%)", 55, 5, 200),
        F("falloffCurve", "Falloff Curve", 1.6, 0.4, 4),
        F("preserveLuma", "Preserve Luminance (%)", 25, 0, 100),
        F("skinProtect", "Skin Tone Protect (%)", 35, 0, 100),
        E("alphaMode", "Alpha",
          ["Keep Alpha", "Key Out Pair 1", "Alpha From Match"], 0),
        B("showOriginal", "Show Original Colors", False),
        F("brushRadius", "Brush Radius (Expansion) (%)", 50, 0, 100),
        E("viewMode", "View", ["Result", "Split Before/After", "Match Map"], 0),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        F("posterizeSteps", "Posterize Steps", 6, 2, 24),
        F("ditherAmount", "Posterize Dither (%)", 12, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 11, 0, 999),
    ],
    [
        preset("Default"),
        preset("Replace Poster", style=1, colorBlend=2, reach=90),
        preset("Brand Match", style=1, colorBlend=0, lutSoftness=8, reach=38,
               target1="#DF3826", target2="#00A15C", target3="#841150"),
        preset("Camera Match", style=0, reach=70, lutSoftness=35, skinProtect=70),
        preset("Orange To Magenta", pair2Weight=0, pair3Weight=0, reach=75),
        preset("Teal And Orange", target1="#E8762D", target2="#0E7C86",
               target3="#0B3C49", style=1, reach=80),
        preset("Hope Poster", style=1, colorBlend=2, posterizeSteps=4,
               target1="#D92323", target2="#2A4D8F", target3="#F2C14E",
               target4="#8FB8D8", pair4Weight=100, pair5Weight=80, pair6Weight=80),
        preset("Keying Sharp", colorBlend=1, alphaMode=1, reach=45),
        preset("Pastel Wash", targetSaturation=55, targetLightness=125, lutSoftness=55),
        preset("Neon Swap", targetSaturation=165, reach=95, style=1),
        preset("Hue Rotate Targets", targetHue=70, reach=80, targetSaturation=135, lutSoftness=34),
        preset("Skin Safe Grade", skinProtect=90, reach=65, preserveLuma=55),
        preset("Split Compare", viewMode=1, splitPosition=42, targetHue=45, reach=90),
        preset("Match Map View", viewMode=2, reach=95, lutSoftness=8),
    ],
    [(1.0, OWN_COMMON + r"""
vec3 llama_target(vec3 q_t) {
    vec3 q_hsv = fx_rgb2hsv(max(q_t, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + targetHue / 6.2831853);
    q_hsv.y = clamp(q_hsv.y * targetSaturation * 0.01, 0.0, 1.0);
    q_hsv.z = clamp(q_hsv.z * targetLightness * 0.01, 0.0, 1.5);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    if (showOriginal > 0.5) return fx_src(uv);
    vec3 sw[6]; vec3 tg[6]; float wt[6];
    sw[0] = swatch1.rgb; sw[1] = swatch2.rgb; sw[2] = swatch3.rgb;
    sw[3] = swatch4.rgb; sw[4] = swatch5.rgb; sw[5] = swatch6.rgb;
    tg[0] = llama_target(target1.rgb); tg[1] = llama_target(target2.rgb);
    tg[2] = llama_target(target3.rgb); tg[3] = llama_target(target4.rgb);
    tg[4] = llama_target(target5.rgb); tg[5] = llama_target(target6.rgb);
    wt[0] = pair1Weight; wt[1] = pair2Weight; wt[2] = pair3Weight;
    wt[3] = pair4Weight; wt[4] = pair5Weight; wt[5] = pair6Weight;
    // LUT Softness: targets blur together in colour space before use.
    vec3 mean = vec3(0.0); float mw = 0.0;
    for (int i = 0; i < 6; ++i) { mean += tg[i] * wt[i]; mw += wt[i]; }
    mean /= max(mw, 1e-4);
    for (int i = 0; i < 6; ++i) tg[i] = mix(tg[i], mean, lutSoftness * 0.006);
    int blendMode = int(floor(colorBlend + 0.5));
    float sigma = reach * 0.01 * (blendMode == 1 ? 0.55 : 1.0)
                * (0.65 + brushRadius * 0.007);
    float w[6]; float wsum = 0.0; float bestW = -1.0; int bestI = 0;
    for (int i = 0; i < 6; ++i) {
        float d2 = own_lab_dist2(src.rgb, sw[i]);
        float wi = wt[i] * 0.01 * exp(-d2 / max(sigma * sigma, 1e-4));
        wi = pow(wi, falloffCurve * 0.625);
        if (blendMode == 1) wi = wi * wi * (3.0 - 2.0 * clamp(wi, 0.0, 1.0));
        w[i] = wi; wsum += wi;
        if (wi > bestW) { bestW = wi; bestI = i; }
    }
    float coverage = 1.0 - exp(-wsum * 1.6);
    vec3 offset = vec3(0.0);
    vec3 replaced = vec3(0.0);
    for (int i = 0; i < 6; ++i) {
        float wn = w[i] / max(wsum, 1e-5);
        offset += wn * (tg[i] - sw[i]);
        replaced += wn * tg[i];
    }
    vec3 result;
    if (blendMode == 2) {
        vec3 winner = style > 0.5 ? tg[bestI] : src.rgb + (tg[bestI] - sw[bestI]);
        float dith = (fx_hash(floor(fx_px(uv) / 3.0) + float(seed)) - 0.5)
                   * ditherAmount * 0.01;
        float steps = max(posterizeSteps, 2.0);
        winner = floor(clamp(winner + dith, 0.0, 1.5) * (steps - 1.0) + 0.5)
               / (steps - 1.0);
        result = mix(src.rgb, winner, clamp(coverage * 1.8, 0.0, 1.0));
    } else if (style > 0.5) {
        result = mix(src.rgb, replaced, coverage);
    } else {
        result = src.rgb + offset * coverage;
    }
    float lum0 = fx_luma(src.rgb);
    result *= mix(1.0, (lum0 + 0.02) / (fx_luma(max(result, vec3(0.0))) + 0.02),
                  preserveLuma * 0.01);
    result = mix(result, src.rgb, own_skin(src.rgb) * skinProtect * 0.01);
    float alpha = src.a;
    {
        float ta[6];
        ta[0] = targetAlpha1; ta[1] = targetAlpha2; ta[2] = targetAlpha3;
        ta[3] = targetAlpha4; ta[4] = targetAlpha5; ta[5] = 100.0;
        float tAlpha = 0.0;
        for (int i = 0; i < 6; ++i) tAlpha += (w[i] / max(wsum, 1e-5)) * ta[i];
        alpha = mix(alpha, clamp(tAlpha * 0.01, 0.0, 1.0), coverage);
    }
    int am = int(floor(alphaMode + 0.5));
    if (am == 1) alpha *= 1.0 - clamp(w[0] * 1.6, 0.0, 1.0);
    if (am == 2) alpha = coverage;
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        if (uv.x < splitPosition * 0.01) result = src.rgb;
        if (abs(uv.x - splitPosition * 0.01) < 0.002) result = vec3(1.0);
        alpha = src.a;
    } else if (view == 2) {
        result = vec3(coverage) * mix(vec3(0.1, 0.2, 0.6), vec3(1.0, 0.45, 0.1),
                                      clamp(bestW, 0.0, 1.0));
        alpha = 1.0;
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=0,
))

# ------------------------------------------------- Colour Scheme Generator
# Original: 5-colour palette from the image, enable/disable, Gamma, seed.
PLUGINS.append(plug(
    "colour-scheme-generator", "colour-scheme-generator",
    "Colour Scheme Generator", "Colour Scheme Color",
    "Extract an adjustable five-colour palette that matches your image, "
    "with per-colour toggles, gamma and a random seed to regenerate it.",
    [
        B("enablePalette", "Enable Palette", True),
        B("color1Enabled", "Colour 1 Enabled", True),
        B("color2Enabled", "Colour 2 Enabled", True),
        B("color3Enabled", "Colour 3 Enabled", True),
        B("color4Enabled", "Colour 4 Enabled", True),
        B("color5Enabled", "Colour 5 Enabled", True),
        F("paletteGamma", "Gamma", 1.0, 0.3, 2.5),
        I("schemeSeed", "Random Seed (Regenerate)", 5, 0, 999),
        E("applyMode", "Apply As",
          ["Palette Strip", "Strip + Grade", "Remap Image", "Gradient Map",
           "Full Sheet"], 1),
        E("stripPosition", "Palette Position",
          ["Bottom", "Top", "Left", "Right"], 0),
        F("stripSize", "Palette Size (%)", 14, 4, 45),
        F("swatchGap", "Swatch Gap (px)", 5, 0, 40),
        F("swatchCorner", "Swatch Corners (px)", 6, 0, 30),
        B("valueStripes", "Shade Stripes In Swatches", True),
        C("backgroundColor", "Sheet Background", "#14161A"),
        F("backgroundOpacity", "Background Opacity (%)", 94, 0, 100),
        F("sampleArea", "Sample Area (%)", 92, 20, 100),
        F("saturationBias", "Vivid Colour Bias (%)", 55, 0, 100),
        F("diversity", "Colour Diversity (%)", 70, 0, 100),
        F("lumaBias", "Brightness Bias (%)", 0, -100, 100),
        F("sampleSmoothing", "Sample Smoothing (px)", 18, 0, 120),
        E("sortMode", "Palette Order",
          ["As Extracted", "Hue", "Brightness", "Saturation"], 2),
        F("remapStrength", "Grade / Remap Strength (%)", 55, 0, 100),
        F("matchSoftness", "Remap Softness (%)", 45, 0, 100),
        F("preserveLuma", "Preserve Luminance (%)", 50, 0, 100),
        E("harmonyMode", "Harmonise Palette",
          ["Off", "Analogous", "Complementary", "Triadic", "Monochrome"], 0),
        F("harmonyStrength", "Harmony Strength (%)", 60, 0, 100),
        A("hueRotate", "Rotate Palette Hues"),
        F("paletteSaturation", "Palette Saturation (%)", 108, 0, 220),
        F("paletteBrightness", "Palette Brightness (%)", 102, 0, 200),
        F("ditherAmount", "Gradient Dither (%)", 14, 0, 100),
        B("showSplit", "Show Before Split", False),
        F("splitPosition", "Split Position (%)", 50, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 3, 0, 999),
    ],
    [
        preset("Default"),
        preset("Palette Only", applyMode=0, stripSize=22, swatchGap=10, backgroundOpacity=100),
        preset("Top Strip", stripPosition=1, stripSize=10, swatchGap=2, valueStripes=False),
        preset("Side Palette", stripPosition=3, stripSize=18, swatchGap=8, paletteSaturation=125),
        preset("Full Sheet", applyMode=4, stripSize=26, diversity=88, backgroundOpacity=100),
        preset("Remap To Palette", applyMode=2, remapStrength=92, matchSoftness=25),
        preset("Soft Remap", applyMode=2, remapStrength=65, matchSoftness=80),
        preset("Gradient Map", applyMode=3, remapStrength=100, paletteSaturation=140, harmonyStrength=85),
        preset("Vivid Picks", saturationBias=95, paletteSaturation=135, diversity=85),
        preset("Muted Picks", saturationBias=10, paletteSaturation=72, paletteGamma=1.15),
        preset("Dark Scheme", lumaBias=-65, paletteBrightness=82, paletteSaturation=88, backgroundOpacity=100),
        preset("Bright Scheme", lumaBias=65, paletteBrightness=118, paletteSaturation=132, diversity=82),
        preset("Triadic Harmony", harmonyMode=3, harmonyStrength=85, applyMode=2),
        preset("New Random Palette", schemeSeed=42, applyMode=0, stripSize=20, diversity=92),
    ],
    # Pass 1 (quarter res): extract the 5 palette colours into 5 bands;
    # pass 2 reads them back, so extraction runs once per band, not per pixel.
    [(0.25, OWN_COMMON + r"""
vec3 scheme_extract(float q_slot, vec3 q_prev0, vec3 q_prev1, vec3 q_prev2,
                    vec3 q_prev3) {
    vec3 q_best = vec3(0.5);
    float q_bestScore = -1e9;
    float q_area = sampleArea * 0.01;
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_fi = float(q_i);
        vec2 q_grid = vec2(mod(q_fi, 6.0), floor(q_fi / 6.0));
        vec2 q_jit = fx_hash2(q_grid * 7.31 + float(schemeSeed) * 0.173
                              + float(seed) * 0.011);
        vec2 q_pos = (q_grid + 0.15 + 0.7 * q_jit) / vec2(6.0, 4.0);
        q_pos = vec2(0.5) + (q_pos - vec2(0.5)) * q_area;
        vec4 q_s = fx_straight(fx_src(q_pos));
        if (sampleSmoothing > 1.0) {
            vec2 q_o = fx_uv(vec2(sampleSmoothing, sampleSmoothing * 0.7));
            q_s += fx_straight(fx_src(q_pos + q_o));
            q_s += fx_straight(fx_src(q_pos - q_o));
            q_s /= 3.0;
        }
        vec3 q_c = max(q_s.rgb, vec3(0.0));
        vec3 q_hsv = fx_rgb2hsv(clamp(q_c, vec3(0.0), vec3(1.0)));
        float q_score = q_hsv.y * saturationBias * 0.02
                      + fx_luma(q_c) * lumaBias * 0.01
                      + q_s.a * 0.25
                      + fx_hash1(q_fi + float(schemeSeed)) * 0.08;
        if (q_slot > 0.5) {
            float q_d = own_lab_dist2(q_c, q_prev0);
            if (q_slot > 1.5) q_d = min(q_d, own_lab_dist2(q_c, q_prev1));
            if (q_slot > 2.5) q_d = min(q_d, own_lab_dist2(q_c, q_prev2));
            if (q_slot > 3.5) q_d = min(q_d, own_lab_dist2(q_c, q_prev3));
            q_score += sqrt(max(q_d, 0.0)) * diversity * 0.045;
        }
        if (q_score > q_bestScore) { q_bestScore = q_score; q_best = q_c; }
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    float slot = clamp(floor(uv.x * 5.0), 0.0, 4.0);
    vec3 pal0 = scheme_extract(0.0, vec3(0.0), vec3(0.0), vec3(0.0), vec3(0.0));
    if (slot < 0.5) return vec4(pal0, 1.0);
    vec3 pal1 = scheme_extract(1.0, pal0, vec3(0.0), vec3(0.0), vec3(0.0));
    if (slot < 1.5) return vec4(pal1, 1.0);
    vec3 pal2 = scheme_extract(2.0, pal0, pal1, vec3(0.0), vec3(0.0));
    if (slot < 2.5) return vec4(pal2, 1.0);
    vec3 pal3 = scheme_extract(3.0, pal0, pal1, pal2, vec3(0.0));
    if (slot < 3.5) return vec4(pal3, 1.0);
    vec3 pal4 = scheme_extract(4.0, pal0, pal1, pal2, pal3);
    return vec4(pal4, 1.0);
}
"""),
     (1.0, OWN_COMMON + r"""
vec3 scheme_finish_color(vec3 q_c, float q_i) {
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(paletteGamma, 0.05)));
    vec3 q_hsv = fx_rgb2hsv(clamp(q_c, vec3(0.0), vec3(1.5)));
    q_hsv.x = fract(q_hsv.x + hueRotate / 6.2831853);
    int q_hm = int(floor(harmonyMode + 0.5));
    if (q_hm > 0 && q_i > 0.5) {
        float q_target = q_hsv.x;
        if (q_hm == 1) q_target = q_hsv.x + (q_i - 2.0) * 0.055;
        if (q_hm == 2) q_target = q_hsv.x + mod(q_i, 2.0) * 0.5;
        if (q_hm == 3) q_target = q_hsv.x + mod(q_i, 3.0) / 3.0;
        float q_dh = q_target - q_hsv.x;
        q_dh -= floor(q_dh + 0.5);
        q_hsv.x = fract(q_hsv.x + q_dh * harmonyStrength * 0.01);
    }
    q_hsv.y = clamp(q_hsv.y * paletteSaturation * 0.01, 0.0, 1.0);
    q_hsv.z = clamp(q_hsv.z * paletteBrightness * 0.01, 0.0, 1.5);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    if (enablePalette < 0.5) return fx_src(uv);
    vec3 pal[5];
    for (int i = 0; i < 5; ++i) {
        vec3 raw = textureLod(fxa, vec2((float(i) + 0.5) / 5.0, 0.5), 0.0).rgb;
        pal[i] = scheme_finish_color(raw, float(i));
    }
    float en[5];
    en[0] = color1Enabled; en[1] = color2Enabled; en[2] = color3Enabled;
    en[3] = color4Enabled; en[4] = color5Enabled;
    int sortM = int(floor(sortMode + 0.5));
    if (sortM > 0) {
        for (int a = 0; a < 5; ++a) {
            for (int b = a + 1; b < 5; ++b) {
                vec3 ha = fx_rgb2hsv(clamp(pal[a], vec3(0.0), vec3(1.0)));
                vec3 hb = fx_rgb2hsv(clamp(pal[b], vec3(0.0), vec3(1.0)));
                float ka = sortM == 1 ? ha.x : (sortM == 2 ? fx_luma(pal[a]) : ha.y);
                float kb = sortM == 1 ? hb.x : (sortM == 2 ? fx_luma(pal[b]) : hb.y);
                if (kb < ka) {
                    vec3 tc = pal[a]; pal[a] = pal[b]; pal[b] = tc;
                    float te = en[a]; en[a] = en[b]; en[b] = te;
                }
            }
        }
    }
    int mode = int(floor(applyMode + 0.5));
    vec3 result = src.rgb;
    float alpha = src.a;
    float lum = fx_luma(src.rgb);
    if (mode == 1 || mode == 2) {
        vec3 soft = vec3(0.0); float wsum = 0.0;
        vec3 nearest = pal[0]; float best = 1e9;
        for (int i = 0; i < 5; ++i) {
            if (en[i] < 0.5) continue;
            float d2 = own_lab_dist2(src.rgb, pal[i]);
            if (d2 < best) { best = d2; nearest = pal[i]; }
            float w = exp(-d2 * mix(26.0, 2.5, matchSoftness * 0.01));
            soft += pal[i] * w; wsum += w;
        }
        vec3 mapped = mode == 1 ? soft / max(wsum, 1e-5)
                                : mix(nearest, soft / max(wsum, 1e-5),
                                      matchSoftness * 0.01);
        mapped *= mix(1.0, (lum + 0.02) / (fx_luma(max(mapped, vec3(0.0))) + 0.02),
                      preserveLuma * 0.01);
        float k = remapStrength * 0.01 * (mode == 1 ? 0.55 : 1.0);
        result = mix(src.rgb, mapped, clamp(k, 0.0, 1.0));
    } else if (mode == 3) {
        float dith = (fx_hash(floor(fx_px(uv) / 3.0) + float(seed)) - 0.5)
                   * ditherAmount * 0.01;
        float fi = clamp(lum + dith, 0.0, 1.0) * 4.0;
        int i0 = int(clamp(floor(fi), 0.0, 4.0));
        int i1 = int(clamp(floor(fi) + 1.0, 0.0, 4.0));
        vec3 mapped = mix(pal[i0], pal[i1], fract(fi));
        result = mix(src.rgb, mapped, remapStrength * 0.01);
    }
    bool drawStrip = mode == 0 || mode == 1 || mode == 4;
    if (drawStrip) {
        vec2 px = fx_px(uv);
        vec2 res = aurea.region.zw;
        float size = stripSize * 0.01;
        int pos = int(floor(stripPosition + 0.5));
        bool inStrip = false;
        float idxF = 0.0;
        vec2 local = vec2(0.0);
        vec2 cellPx = vec2(1.0);
        if (mode == 4) {
            inStrip = true;
            idxF = clamp(floor(uv.x * 5.0), 0.0, 4.0);
            local = vec2(fract(uv.x * 5.0), uv.y);
            cellPx = vec2(res.x / 5.0, res.y);
        } else if (pos == 0 || pos == 1) {
            float bandH = res.y * size;
            float y0 = pos == 0 ? res.y - bandH : 0.0;
            if (px.y >= y0 && px.y <= y0 + bandH) {
                inStrip = true;
                idxF = clamp(floor(px.x / res.x * 5.0), 0.0, 4.0);
                local = vec2(fract(px.x / res.x * 5.0), (px.y - y0) / max(bandH, 1.0));
                cellPx = vec2(res.x / 5.0, bandH);
            }
        } else {
            float bandW = res.x * size;
            float x0 = pos == 2 ? 0.0 : res.x - bandW;
            if (px.x >= x0 && px.x <= x0 + bandW) {
                inStrip = true;
                idxF = clamp(floor(px.y / res.y * 5.0), 0.0, 4.0);
                local = vec2((px.x - x0) / max(bandW, 1.0), fract(px.y / res.y * 5.0));
                cellPx = vec2(bandW, res.y / 5.0);
            }
        }
        if (inStrip) {
            int idx = int(idxF);
            vec2 lp = local * cellPx;
            float edge = min(min(lp.x, cellPx.x - lp.x), min(lp.y, cellPx.y - lp.y));
            float inSw = smoothstep(swatchGap * 0.5,
                                    swatchGap * 0.5 + max(swatchCorner, 0.5), edge);
            vec3 sw = pal[idx];
            if (valueStripes > 0.5) {
                float band = floor(local.y * 4.0) / 3.0;
                sw *= 0.55 + 0.65 * band;
            }
            if (en[idx] < 0.5) {
                float diag = smoothstep(2.5, 0.5, abs((local.x - local.y) * cellPx.y));
                sw = mix(sw * 0.25, vec3(0.9, 0.15, 0.15), diag);
            }
            vec3 sheet = mix(backgroundColor.rgb, sw, inSw);
            float sheetA = backgroundOpacity * 0.01;
            result = mix(result, sheet, sheetA);
            alpha = max(alpha, sheetA);
        }
    }
    if (showSplit > 0.5) {
        if (uv.x < splitPosition * 0.01) { result = src.rgb; alpha = src.a; }
        if (abs(uv.x - splitPosition * 0.01) < 0.002) result = vec3(1.0);
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=0,
))

# ---------------------------------------------------------- Composite Brush
# Original order: positive/negative colours, Transfer Mode Color, Transfer
# Mode, Matte Type, Matte Invert, Precision, levels, blur, choke, gamma.
PLUGINS.append(plug(
    "composite-brush", "composite-brush", "Composite Brush",
    "Composite Brush Transition",
    "Paint positive and negative colours to build a precise matte, then "
    "recolour, key or restore the selection with soft hair-ready edges.",
    [
        C("positive1", "Selected Colour 1 (Brush)", "#35A852"),
        C("positive2", "Selected Colour 2", "#2E7D46"),
        F("positive2Weight", "Selected Colour 2 Weight (%)", 60, 0, 150),
        C("positive3", "Selected Colour 3", "#7FB069"),
        F("positive3Weight", "Selected Colour 3 Weight (%)", 0, 0, 150),
        C("positive4", "Selected Colour 4", "#1D5C38"),
        F("positive4Weight", "Selected Colour 4 Weight (%)", 0, 0, 150),
        C("negative1", "Unselected Colour 1 (Alt-Brush)", "#C68863"),
        C("negative2", "Unselected Colour 2", "#8A8F98"),
        F("negative2Weight", "Unselected Colour 2 Weight (%)", 70, 0, 150),
        C("negative3", "Unselected Colour 3", "#2B3A55"),
        F("negative3Weight", "Unselected Colour 3 Weight (%)", 0, 0, 150),
        C("negative4", "Unselected Colour 4", "#E8E3D8"),
        F("negative4Weight", "Unselected Colour 4 Weight (%)", 0, 0, 150),
        C("transferColor", "Transfer Mode Color", "#0E7C86"),
        E("transferMode", "Transfer Mode",
          ["HSV Color", "Hue", "Saturation", "Luminance", "Normal",
           "Increase Alpha", "Stencil Alpha", "Silhouette Alpha",
           "Restore Original RGB", "Restore Original RGBA"], 1),
        E("matteType", "Matte Type",
          ["Hard", "Medium", "Soft", "Hair v1.3", "Soft 1.6"], 4),
        B("matteInvert", "Matte Invert", False),
        F("precisionAmt", "Precision (%)", 55, 0, 100),
        F("matteHighLevel", "Matte High Level (%)", 100, 10, 100),
        F("matteLowLevel", "Matte Low Level (%)", 0, 0, 90),
        I("matteBlur", "Matte Blur (px)", 2, 0, 40),
        F("matteChoke", "Matte Choke (px)", 0, -30, 30),
        F("hardMatteGamma", "Hard Matte Gamma", 1.0, 0.2, 3),
        B("optimizeSoften", "Optimize And Soften", True),
        F("keySoftness", "Key Softness (%)", 20, 0, 100),
        F("brushRadius", "Brush Area Radius (%)", 100, 10, 150),
        P("brushCenter", "Brush Area Centre", [0.5, 0.5]),
        F("brushFeather", "Brush Area Feather (%)", 35, 0, 100),
        F("despillAmount", "Edge Despill (%)", 45, 0, 100),
        F("edgeColorAmount", "Edge Colour Cleanup (%)", 30, 0, 100),
        E("viewMode", "View", ["Result", "Matte", "Selection Overlay"], 0),
        C("overlayColor", "Overlay Colour", "#FF2E88"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 9, 0, 999),
    ],
    [
        preset("Default"),
        preset("Green To Teal", transferMode=0, transferColor="#0E7C86", precisionAmt=85, despillAmount=70),
        preset("Key Out Green", transferMode=7, matteType=3, precisionAmt=70),
        preset("Stencil Selection", transferMode=6, matteChoke=4, matteBlur=0),
        preset("Solid Recolour", transferMode=4, transferColor="#7B2CBF", precisionAmt=90, matteBlur=4),
        preset("Hair Matte View", matteType=3, viewMode=1, matteBlur=4),
        preset("Hard Matte", matteType=0, hardMatteGamma=1.4, precisionAmt=90),
        preset("Soft General Key", matteType=4, transferMode=7, matteChoke=3, matteBlur=10, despillAmount=65),
        preset("Blue Screen Key", positive1="#2456C8", positive2="#1B3A8A",
               transferMode=7, despillAmount=70),
        preset("Skin Protect Recolour", negative2Weight=120, precisionAmt=85,
               transferColor="#D6336C", transferMode=1),
        preset("Luminance Transfer", transferMode=3, transferColor="#B8B8B8", precisionAmt=40, brushRadius=70),
        preset("Selection Overlay", viewMode=2, overlayColor="#00E5FF", precisionAmt=80),
        preset("Choked Edge", matteChoke=8, matteBlur=3, transferMode=7),
        preset("Restore Selection", transferMode=8, gradeSaturation=40, precisionAmt=70, matteBlur=6),
    ],
    [(1.0, OWN_COMMON + r"""
float brush_matte(vec3 q_rgb, vec2 q_uv) {
    vec3 q_pos[4]; vec3 q_neg[4]; float q_pw[4]; float q_nw[4];
    q_pos[0] = positive1.rgb; q_pos[1] = positive2.rgb;
    q_pos[2] = positive3.rgb; q_pos[3] = positive4.rgb;
    q_neg[0] = negative1.rgb; q_neg[1] = negative2.rgb;
    q_neg[2] = negative3.rgb; q_neg[3] = negative4.rgb;
    q_pw[0] = 1.0; q_pw[1] = positive2Weight * 0.01;
    q_pw[2] = positive3Weight * 0.01; q_pw[3] = positive4Weight * 0.01;
    q_nw[0] = 1.0; q_nw[1] = negative2Weight * 0.01;
    q_nw[2] = negative3Weight * 0.01; q_nw[3] = negative4Weight * 0.01;
    float q_dPos = 1e9; float q_dNeg = 1e9;
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (q_pw[q_i] > 0.01)
            q_dPos = min(q_dPos, sqrt(own_lab_dist2(q_rgb, q_pos[q_i]))
                         / max(q_pw[q_i], 0.05));
        if (q_nw[q_i] > 0.01)
            q_dNeg = min(q_dNeg, sqrt(own_lab_dist2(q_rgb, q_neg[q_i]))
                         / max(q_nw[q_i], 0.05));
    }
    int q_mt = int(floor(matteType + 0.5));
    float q_soft = 0.16;
    if (q_mt == 0) q_soft = 0.035;
    if (q_mt == 1) q_soft = 0.09;
    if (q_mt == 2) q_soft = 0.20;
    if (q_mt == 3) q_soft = 0.34;
    if (q_mt == 4) q_soft = 0.13;
    float q_signed = (q_dNeg - q_dPos) * precisionAmt * 0.018;
    float q_m = 1.0 / (1.0 + exp(-clamp(q_signed / q_soft, -24.0, 24.0)));
    if (q_mt == 0) q_m = pow(clamp(q_m, 0.0, 1.0), hardMatteGamma);
    if (q_mt == 3) q_m = q_m * q_m * (3.0 - 2.0 * q_m);
    // Brush area: selection only counts where the user painted.
    float q_bd = length((q_uv - brushCenter) * vec2(1.0, 0.85)) * 1.6;
    float q_br = brushRadius * 0.01;
    float q_area = 1.0 - smoothstep(q_br, q_br + brushFeather * 0.01 + 0.01, q_bd);
    q_m *= q_area;
    float q_lo = matteLowLevel * 0.01;
    float q_hi = max(matteHighLevel * 0.01, q_lo + 0.01);
    q_m = clamp((q_m - q_lo) / (q_hi - q_lo), 0.0, 1.0);
    if (matteInvert > 0.5) q_m = 1.0 - q_m;
    return q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    float matte = brush_matte(src.rgb, uv);
    // Matte blur / choke by ring sampling the matte itself.
    float ringR = max(matteBlur, abs(matteChoke));
    if (ringR > 0.5) {
        float acc = matte; float mn = matte; float mx = matte;
        for (int i = 0; i < 8; ++i) {
            float a = float(i) * 0.78539816 + fx_hash1(float(seed)) * 0.4;
            vec2 ouv = uv + fx_uv(vec2(cos(a), sin(a)) * ringR);
            float om = brush_matte(fx_straight(fx_src(ouv)).rgb, ouv);
            acc += om; mn = min(mn, om); mx = max(mx, om);
        }
        float blurred = acc / 9.0;
        matte = matteBlur > 0.5 ? mix(matte, blurred,
                                      clamp(matteBlur / 12.0, 0.25, 1.0)) : matte;
        if (matteChoke > 0.5) matte = mix(matte, mn, clamp(matteChoke / 14.0, 0.0, 1.0));
        if (matteChoke < -0.5) matte = mix(matte, mx, clamp(-matteChoke / 14.0, 0.0, 1.0));
    }
    if (optimizeSoften > 0.5) matte = matte * matte * (3.0 - 2.0 * matte);
    if (keySoftness > 0.5) {
        float ks = keySoftness * 0.01;
        matte = mix(matte, smoothstep(0.5 - ks * 0.5, 0.5 + ks * 0.5, matte),
                    ks * 0.8);
    }
    vec3 hsv = fx_rgb2hsv(clamp(src.rgb, vec3(0.0), vec3(1.0)));
    vec3 thsv = fx_rgb2hsv(clamp(transferColor.rgb, vec3(0.0), vec3(1.0)));
    int tm = int(floor(transferMode + 0.5));
    vec3 transferred = src.rgb;
    float alpha = src.a;
    if (tm == 0) {
        transferred = fx_hsv2rgb(vec3(thsv.x,
            clamp(hsv.y * thsv.y * 2.0, 0.0, 1.0),
            clamp(hsv.z * thsv.z * 2.0, 0.0, 1.5)));
    } else if (tm == 1) {
        transferred = fx_hsv2rgb(vec3(thsv.x, hsv.y, hsv.z));
    } else if (tm == 2) {
        transferred = fx_hsv2rgb(vec3(hsv.x, thsv.y, hsv.z));
    } else if (tm == 3) {
        transferred = src.rgb * (fx_luma(transferColor.rgb) * 2.0);
    } else if (tm == 4) {
        transferred = transferColor.rgb;
    } else if (tm == 5) {
        alpha = clamp(src.a + matte * (1.0 - src.a), 0.0, 1.0);
    } else if (tm == 6) {
        alpha = src.a * (1.0 - matte);
    } else if (tm == 7) {
        alpha = src.a * matte;
    } else if (tm == 8 || tm == 9) {
        transferred = src.rgb;
        if (tm == 9) alpha = src.a;
    }
    vec3 result = mix(src.rgb, transferred, matte);
    if (tm >= 5 && tm <= 7) result = src.rgb;
    // Edge cleanup: pull selection-edge colour toward its despilled self.
    float edgeBand = matte * (1.0 - matte) * 4.0;
    if (despillAmount > 0.5) {
        vec3 desp = result;
        float lim = (result.r + result.b) * 0.5;
        desp.g = min(desp.g, mix(desp.g, lim, despillAmount * 0.01));
        result = mix(result, desp, edgeBand);
    }
    if (edgeColorAmount > 0.5) {
        vec3 clean = own_sat(result, 1.0 - edgeColorAmount * 0.004);
        result = mix(result, clean, edgeBand * 0.7);
    }
    int view = int(floor(viewMode + 0.5));
    if (view == 1) { result = vec3(matte); alpha = 1.0; }
    if (view == 2) {
        result = mix(src.rgb, overlayColor.rgb, matte * 0.65);
        alpha = max(src.a, matte * 0.65);
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=80,
))

# -------------------------------------------------------------- DehancerPro
# Original order: Input, Film + Push/Pull, Developer, Compression, Expand,
# Print, Color Head, Grain, Halation, Bloom, Vignette, Breath, Weave, Damage.
PLUGINS.append(plug(
    "dehancerpro", "dehancerpro", "DehancerPro", "Dehancer Color",
    "Film emulation chain: negative stock, developer, print film, CMY "
    "colour head, rebuilt grain, halation, bloom, breath and gate weave.",
    [
        E("inputSpace", "Input",
          ["Rec.709", "Log (Flat)", "Linear"], 0),
        F("exposure", "Exposure (stops)", 0, -3, 3),
        F("temperature", "Temperature (%)", 0, -100, 100),
        F("tintAmount", "Tint (%)", 0, -100, 100),
        F("defringeAmount", "Input: Defringe (%)", 25, 0, 100),
        E("filmProfile", "Film",
          ["Daylight Negative 250", "Tungsten Negative 500",
           "Warm Portrait 400", "Vivid Slide 100", "Night Tungsten 800",
           "B&W Negative 400", "B&W High Contrast", "Faded Archive",
           "Instant Colour"], 0),
        F("pushPull", "Push / Pull (stops)", 0, -2, 2),
        F("contrastBoost", "Film Developer: Contrast Boost (%)", 12, -60, 100),
        F("gammaCorrection", "Film Developer: Gamma Correction (%)", 0, -100, 100),
        F("colorSeparation", "Film Developer: Color Separation (%)", 0, -100, 100),
        F("colourBoost", "Film Developer: Colour Boost (%)", 10, -60, 100),
        F("compressionImpact", "Film Compression: Impact (%)", 35, 0, 100),
        F("compressionWhite", "Film Compression: White Point (%)", 88, 40, 120),
        F("compressionTonalRange", "Film Compression: Tonal Range (%)", 50, 0, 100),
        F("colorDensity", "Color Density (%)", 55, 0, 100),
        F("expandBlack", "Expand: Black Point (%)", 2, -20, 40),
        F("expandWhite", "Expand: White Point (%)", 98, 60, 130),
        E("expandColorMode", "Expand: Color Mode", ["RGB", "Luminance"], 0),
        E("printProfile", "Print",
          ["Linear (No Print)", "Theatrical Print Film", "Soft Print Film",
           "Glossy Paper", "Warm B&W Paper"], 1),
        F("printExposure", "Print: Exposure (stops)", 0, -2, 2),
        F("printContrast", "Print: Tonal Contrast (%)", 18, -60, 100),
        F("printColorDensity", "Print: Color Density (%)", 50, 0, 100),
        F("printSaturation", "Print: Saturation (%)", 96, 0, 200),
        B("analogRangeLimiter", "Print: Analog Range Limiter", True),
        F("headCyan", "Color Head: Cyan", 0, -60, 60),
        F("headMagenta", "Color Head: Magenta", 0, -60, 60),
        F("headYellow", "Color Head: Yellow", 0, -60, 60),
        F("headGang", "Color Head: Gang", 0, -60, 60),
        F("headImpact", "Color Head: Impact (%)", 100, 0, 150),
        C("shadowTone", "Print Toning: Shadows", "#2A3A55"),
        C("highlightTone", "Print Toning: Highlights", "#F5E3C0"),
        F("toningAmount", "Print Toning Amount (%)", 16, 0, 100),
        F("acutanceAmount", "Acutance (%)", 12, 0, 100),
        F("acutanceSkinMask", "Acutance: Skin Mask (%)", 60, 0, 100),
        E("grainProfile", "Film Grain: Format",
          ["65mm", "35mm", "16mm", "8mm", "Custom"], 1),
        F("filmGrain", "Film Grain: Amount (%)", 38, 0, 100),
        F("grainSize", "Film Grain: Size (px)", 1.6, 0.6, 6),
        F("grainRoughness", "Film Grain: Roughness (%)", 45, 0, 100),
        F("grainShadows", "Grain In Shadows (%)", 55, 0, 100),
        F("grainMidtones", "Grain In Midtones (%)", 100, 0, 100),
        F("grainHighlights", "Grain In Highlights (%)", 35, 0, 100),
        F("grainColor", "Grain Colour (%)", 35, 0, 100),
        F("halationImpact", "Halation: Impact (%)", 55, 0, 150),
        F("halationSourceLimiter", "Halation: Source Limiter (%)", 55, 0, 100),
        F("halationBackgroundGain", "Halation: Background Gain (%)", 40, 0, 100),
        F("halationSmoothness", "Halation: Smoothness (%)", 46, 0, 100),
        F("halationLocalDiffusion", "Halation: Local Diffusion (px)", 26, 2, 140),
        F("halationGlobalDiffusion", "Halation: Global Diffusion (px)", 110, 10, 420),
        F("halationAmplify", "Halation: Amplify (%)", 45, 0, 150),
        F("halationHue", "Halation: Hue (Red-Orange)", 35, 0, 100),
        F("halationBlueComp", "Halation: Blue Compensation (%)", 40, 0, 100),
        F("bloomImpact", "Bloom: Impact (%)", 30, 0, 120),
        F("bloomHighlights", "Bloom: Highlights (%)", 62, 0, 100),
        F("bloomDetails", "Bloom: Details (%)", 55, 0, 100),
        F("bloomDiffusion", "Bloom: Diffusion (px)", 46, 4, 220),
        F("filmVignette", "Vignette (%)", 22, 0, 90),
        F("vignetteSize", "Vignette: Size (%)", 45, 5, 120),
        F("vignetteRoundness", "Vignette: Roundness (%)", 50, 0, 100),
        F("breathAmount", "Film Breath (%)", 22, 0, 100),
        F("breathPeriod", "Film Breath Period (frames)", 9, 2, 48),
        F("breathContrast", "Film Breath: Contrast (%)", 50, 0, 100),
        F("breathColor", "Film Breath: Colour (%)", 50, 0, 100),
        F("gateWeave", "Gate Weave (px)", 1.1, 0, 8),
        F("gateWeavePeriod", "Gate Weave Period (frames)", 7, 2, 48),
        A("gateWeaveAngle", "Gate Weave: Angle"),
        F("damageAmount", "Film Damage: Dust/Hair (%)", 8, 0, 100),
        F("scratchAmount", "Film Damage: Scratches (%)", 5, 0, 100),
        F("totalImpact", "Total Impact (%)", 100, 0, 100),
        E("monitorMode", "Monitor", ["Off", "False Color", "Highlight Map"], 0),
        I("seed", "Random Seed", 4, 0, 999),
    ],
    [
        preset("Default"),
        preset("Clean 65mm", grainProfile=0, filmGrain=18, halationImpact=30,
               gateWeave=0.4, breathAmount=10, damageAmount=0, scratchAmount=0),
        preset("16mm Indie", grainProfile=2, filmGrain=62, halationImpact=70,
               gateWeave=2.2, filmVignette=38),
        preset("Super 8 Home Movie", grainProfile=3, filmGrain=85, gateWeave=3.6,
               breathAmount=55, damageAmount=35, scratchAmount=22,
               filmProfile=7),
        preset("Night Halation", filmProfile=4, halationImpact=120,
               halationAmplify=95, bloomImpact=55, temperature=-18),
        preset("Warm Portrait", filmProfile=2, temperature=14, printSaturation=104,
               halationImpact=42),
        preset("Vivid Slide", filmProfile=3, printProfile=0, colourBoost=32,
               contrastBoost=28, filmGrain=22),
        preset("B&W Negative", filmProfile=5, printProfile=4, filmGrain=52),
        preset("B&W Noir", filmProfile=6, printContrast=48, filmVignette=52,
               exposure=-0.3),
        preset("Faded Archive", filmProfile=7, expandBlack=14, damageAmount=28,
               scratchAmount=18, breathAmount=40),
        preset("Pushed Two Stops", pushPull=2, contrastBoost=42, filmGrain=68),
        preset("Pulled Soft", pushPull=-1.5, contrastBoost=-18, bloomImpact=48),
        preset("Instant Print", filmProfile=8, printProfile=3, filmVignette=34,
               halationImpact=65),
        preset("No Print Linear", printProfile=0, halationImpact=35, filmGrain=30),
    ],
    # Pass 1 (quarter res): highlight energy field for halation + bloom.
    [(0.25, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = fx_straight(fx_src(uv));
    float lum = fx_luma(max(c.rgb, vec3(0.0)));
    float srcLim = mix(0.95, 0.35, halationSourceLimiter * 0.01);
    float knee = smoothstep(srcLim * 0.55, srcLim + 0.35, lum);
    float energy = knee * knee * max(lum - srcLim * 0.4, 0.0);
    float bloomE = smoothstep(bloomHighlights * 0.01,
                              bloomHighlights * 0.01 + 0.3, lum) * lum;
    return vec4(energy, bloomE, lum, c.a);
}
"""),
     (1.0, OWN_COMMON + r"""
// Stock character: crosstalk, toe, shoulder, saturation, halation, grain.
void deh_stock(out vec3 q_cross, out vec3 q_curve, out float q_sat,
               out float q_hal, out float q_mono) {
    int q_m = int(floor(filmProfile + 0.5));
    q_cross = vec3(0.06, 0.05, 0.07); q_curve = vec3(0.32, 1.06, 0.42);
    q_sat = 1.02; q_hal = 1.0; q_mono = 0.0;
    if (q_m == 1) { q_cross = vec3(0.08, 0.06, 0.05); q_curve = vec3(0.36, 1.02, 0.46); q_sat = 0.98; }
    if (q_m == 2) { q_cross = vec3(0.10, 0.05, 0.04); q_curve = vec3(0.40, 0.98, 0.52); q_sat = 1.05; q_hal = 0.8; }
    if (q_m == 3) { q_cross = vec3(0.12, 0.10, 0.12); q_curve = vec3(0.22, 1.22, 0.30); q_sat = 1.28; q_hal = 0.55; }
    if (q_m == 4) { q_cross = vec3(0.07, 0.05, 0.10); q_curve = vec3(0.34, 1.04, 0.44); q_sat = 1.0; q_hal = 2.1; }
    if (q_m == 5) { q_curve = vec3(0.34, 1.08, 0.40); q_sat = 0.0; q_hal = 0.35; q_mono = 1.0; }
    if (q_m == 6) { q_curve = vec3(0.20, 1.34, 0.26); q_sat = 0.0; q_hal = 0.25; q_mono = 1.0; }
    if (q_m == 7) { q_cross = vec3(0.14, 0.10, 0.06); q_curve = vec3(0.52, 0.86, 0.62); q_sat = 0.72; q_hal = 1.2; }
    if (q_m == 8) { q_cross = vec3(0.12, 0.08, 0.10); q_curve = vec3(0.44, 0.96, 0.55); q_sat = 1.12; q_hal = 1.35; }
}
vec3 deh_hd_curve(vec3 q_logE, vec3 q_curve, float q_gammaBoost) {
    // H&D style: toe + straight line + shoulder in log2 exposure.
    float q_toe = q_curve.x;
    float q_gamma = q_curve.y * q_gammaBoost;
    float q_shoulder = q_curve.z;
    vec3 q_t = q_logE * q_gamma;
    vec3 q_out = q_t / pow(vec3(1.0) + pow(abs(q_t) * q_shoulder, vec3(2.2)), vec3(0.4545));
    q_out -= q_toe * 0.22 * exp(-max(q_logE + 2.2, 0.0) * 1.4);
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    // Gate weave: irregular mechanical sway, period in frames.
    float frame = floor(aurea.time.x * 24.0);
    float weavePhase = frame / max(gateWeavePeriod, 1.0);
    vec2 weave = vec2(fx_noise(vec2(weavePhase * 3.1, float(seed))),
                      fx_noise(vec2(float(seed) * 1.7, weavePhase * 2.7))) - vec2(0.5);
    weave = fx_rot(weave, gateWeaveAngle);
    vec2 wuv = uv + fx_uv(weave * gateWeave * 2.0);
    vec4 src = fx_straight(fx_src(wuv));
    vec3 col = max(src.rgb, vec3(0.0));
    int inMode = int(floor(inputSpace + 0.5));
    if (inMode == 1) col = pow(col, vec3(2.4)) * 1.6;
    if (inMode == 2) col = col * 1.0;
    // Film breath: slow irregular exposure/contrast/colour blips.
    float breathPhase = frame / max(breathPeriod, 1.0);
    float breath = (fx_noise(vec2(breathPhase * 2.3, float(seed) * 3.1)) - 0.5)
                 * breathAmount * 0.01;
    col *= exp2(exposure + pushPull * 0.55 + breath * 0.16);
    col *= vec3(1.0 + temperature * 0.0035 + breath * 0.10 * breathColor * 0.01,
                1.0 - tintAmount * 0.0022,
                1.0 - temperature * 0.0035 - breath * 0.08 * breathColor * 0.01);
    if (defringeAmount > 0.5) {
        vec3 nb = fx_straight(fx_src(wuv + fx_uv(vec2(2.0, 0.0)))).rgb
                + fx_straight(fx_src(wuv - fx_uv(vec2(2.0, 0.0)))).rgb
                + fx_straight(fx_src(wuv + fx_uv(vec2(0.0, 2.0)))).rgb
                + fx_straight(fx_src(wuv - fx_uv(vec2(0.0, 2.0)))).rgb;
        float edge = clamp(length(col - nb * 0.25) * 2.4, 0.0, 1.0);
        col = own_sat(col, 1.0 - edge * defringeAmount * 0.008);
    }
    vec3 cross; vec3 curve; float stockSat; float stockHal; float mono;
    deh_stock(cross, curve, stockSat, stockHal, mono);
    // Subtractive dye density with crosstalk + DIR-style separation.
    vec3 dens = -log(max(col, vec3(0.0008)) + vec3(0.012)) * 0.4342945;
    vec3 densAvg = vec3((dens.g + dens.b) * 0.5, (dens.r + dens.b) * 0.5,
                        (dens.r + dens.g) * 0.5);
    float dirK = 0.10 + colourBoost * 0.0016;
    dens += (dens - densAvg) * dirK;
    dens = vec3(dens.r + cross.r * (dens.g - dens.b) * 0.35,
                dens.g + cross.g * (dens.b - dens.r) * 0.35,
                dens.b + cross.b * (dens.r - dens.g) * 0.35);
    col = exp(-dens * 2.3025851) - vec3(0.012);
    col = max(col, vec3(0.0));
    // H&D curve in log exposure around 18% grey.
    vec3 logE = log2(max(col, vec3(0.0008)) / 0.18);
    float devGate = clamp(abs(contrastBoost) / 12.0, 0.0, 1.0);
    float gammaBoost = 1.0 + contrastBoost * 0.0035 + pushPull * 0.045
                     + breath * 0.20 * breathContrast * 0.01
                     + gammaCorrection * 0.0022 * devGate;
    vec3 curved = deh_hd_curve(logE, curve, gammaBoost);
    col = 0.18 * exp2(curved);
    // Film compression: highlights roll toward midtones.
    float comp = compressionImpact * 0.01;
    float white = compressionWhite * 0.01;
    vec3 over = max(col - vec3(white * (0.85 - compressionTonalRange * 0.006)),
                    vec3(0.0));
    col -= over * comp * 0.55;
    col = own_sat(col, stockSat * (0.55 + colorDensity * 0.009)
                        * (1.0 + colourBoost * 0.0022));
    if (abs(colorSeparation) > 0.5) {
        float satAmt = clamp(length(col - vec3(fx_luma(col))) * 2.2, 0.0, 1.0);
        col = own_sat(col, 1.0 + colorSeparation * 0.004 * satAmt * devGate);
    }
    if (mono > 0.5) col = vec3(fx_luma(col));
    // Expand black/white points.
    float blk = expandBlack * 0.01;
    float wht = max(expandWhite * 0.01, blk + 0.05);
    if (expandColorMode > 0.5) {
        float lumE = fx_luma(col);
        float lumX = clamp((lumE - blk * 0.18) / (wht - blk * 0.4), 0.0, 2.5);
        col = clamp(col * (lumX / max(lumE, 0.001)), vec3(0.0), vec3(2.5));
    } else {
        col = clamp((col - vec3(blk * 0.18)) / (wht - blk * 0.4),
                    vec3(0.0), vec3(2.5));
    }
    // Print stage.
    int pm = int(floor(printProfile + 0.5));
    if (pm > 0) {
        vec3 pCurve = vec3(0.30, 1.14, 0.38);
        float pSat = 1.04;
        if (pm == 2) { pCurve = vec3(0.40, 1.04, 0.50); pSat = 0.96; }
        if (pm == 3) { pCurve = vec3(0.36, 1.08, 0.48); pSat = 1.08; }
        if (pm == 4) { pCurve = vec3(0.34, 1.10, 0.42); pSat = 0.0; }
        col *= exp2(printExposure);
        vec3 plog = log2(max(col, vec3(0.0008)) / 0.18);
        col = 0.18 * exp2(deh_hd_curve(plog, pCurve,
                                       1.0 + printContrast * 0.004));
        col = own_sat(col, pSat * printSaturation * 0.01
                           * (0.45 + printColorDensity * 0.011));
        if (pm == 4) col = vec3(fx_luma(col)) * vec3(1.05, 1.0, 0.92);
        if (analogRangeLimiter > 0.5) {
            col = col / (vec3(1.0) + max(col - vec3(0.85), vec3(0.0)) * 0.55);
            col += vec3(0.012) * exp(-col * 6.0);
        }
    }
    // Subtractive CMY colour head (density filters).
    col *= exp(-(vec3(headCyan, headMagenta, headYellow) + vec3(headGang))
               * 0.011 * headImpact * 0.01);
    if (acutanceAmount > 0.5) {
        vec3 nbA = fx_straight(fx_src(wuv + fx_uv(vec2(1.6, 0.0)))).rgb
                 + fx_straight(fx_src(wuv - fx_uv(vec2(1.6, 0.0)))).rgb
                 + fx_straight(fx_src(wuv + fx_uv(vec2(0.0, 1.6)))).rgb
                 + fx_straight(fx_src(wuv - fx_uv(vec2(0.0, 1.6)))).rgb;
        float skinK = 1.0 - own_skin(col) * acutanceSkinMask * 0.01;
        col = max(col + (col - nbA * 0.25) * acutanceAmount * 0.012 * skinK,
                  vec3(0.0));
    }
    // Print toning.
    float lum = fx_luma(col);
    vec3 toned = mix(shadowTone.rgb * (0.25 + lum), highlightTone.rgb * (0.35 + lum),
                     smoothstep(0.08, 0.75, lum));
    col = mix(col, toned, toningAmount * 0.01 * (1.0 - mono * 0.4));
    // Halation + bloom from the highlight pass (two diffusion lobes).
    vec4 haloLocal = vec4(0.0); vec4 haloGlobal = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 20; ++i) {
        float t = (float(i) + 0.5) / 20.0;
        float a = float(i) * 2.39996323;
        vec2 dir = vec2(cos(a), sin(a));
        float w = exp(-2.0 * t);
        haloLocal += textureLod(fxa, wuv + fx_uv(dir * halationLocalDiffusion
                                * sqrt(t)), 0.0) * w;
        haloGlobal += textureLod(fxa, wuv + fx_uv(dir * halationGlobalDiffusion
                                 * sqrt(t)), 0.0) * w;
        wsum += w;
    }
    haloLocal /= wsum; haloGlobal /= wsum;
    vec4 haloCentre = textureLod(fxa, wuv, 0.0);
    float bgGain = mix(0.25, 1.6, halationBackgroundGain * 0.01);
    float receive = clamp(1.15 - lum * bgGain, 0.05, 1.0);
    float blueComp = 1.0 - clamp(col.b - col.r, 0.0, 0.6)
                   * halationBlueComp * 0.012;
    float smoothK = halationSmoothness * 0.01;
    float haloE = max(haloLocal.r * mix(0.95, 0.45, smoothK)
                      + haloGlobal.r * mix(0.25, 0.85, smoothK)
                      - haloCentre.r * mix(0.55, 0.20, smoothK), 0.0);
    vec3 haloTint = mix(vec3(1.0, 0.16, 0.05), vec3(1.0, 0.42, 0.10),
                        halationHue * 0.01);
    col += haloTint * haloE * receive * blueComp * stockHal
         * (halationImpact * 0.01) * (0.55 + halationAmplify * 0.012);
    float detailK = bloomDetails * 0.01;
    float bloomE = max(haloLocal.g * mix(0.45, 1.05, detailK)
                       + haloGlobal.g * mix(0.70, 0.15, detailK)
                       - haloCentre.g * 0.30, 0.0);
    col += vec3(bloomE) * bloomImpact * 0.011
         * clamp(bloomDiffusion / 60.0, 0.3, 2.2);
    // Exposure-based vignette.
    float vAspect = mix(0.55, 1.0, vignetteRoundness * 0.01);
    float vd = length((uv - vec2(0.5)) * vec2(1.0, vAspect)) * 1.5;
    float vStart = vignetteSize * 0.01;
    col *= 1.0 - smoothstep(vStart, vStart + 0.85, vd) * filmVignette * 0.01
               * (0.55 + 0.45 * clamp(lum * 2.0, 0.0, 1.0));
    // Rebuilt grain: multi-scale clumps, bell density response.
    int gp = int(floor(grainProfile + 0.5));
    float fmtSize = grainSize;
    float fmtAmt = 1.0;
    if (gp == 0) { fmtSize *= 0.7; fmtAmt = 0.55; }
    if (gp == 1) { fmtSize *= 1.0; fmtAmt = 1.0; }
    if (gp == 2) { fmtSize *= 1.7; fmtAmt = 1.55; }
    if (gp == 3) { fmtSize *= 2.6; fmtAmt = 2.3; }
    if (filmGrain > 0.5) {
        vec2 gpix = fx_px(uv);
        float gFrame = frame * 17.31 + float(seed) * 3.7;
        float fine = fx_noise(gpix / max(fmtSize, 0.4) + gFrame) - 0.5;
        float clump = fx_noise(gpix / max(fmtSize * 3.1, 0.4)
                               + gFrame * 0.37) - 0.5;
        float grit = fx_hash(floor(gpix / max(fmtSize * 0.7, 0.4))
                             + vec2(gFrame)) - 0.5;
        float rough = grainRoughness * 0.01;
        float g = fine * (1.0 - rough * 0.5) + clump * (0.35 + rough * 0.8)
                + grit * rough * 0.55;
        float lumN = clamp(fx_luma(col), 0.0, 1.0);
        float zone = lumN < 0.33 ? grainShadows * 0.01
                   : (lumN > 0.7 ? grainHighlights * 0.01
                                 : grainMidtones * 0.01);
        float bell = 4.0 * lumN * (1.0 - lumN);
        float gAmt = g * filmGrain * 0.01 * fmtAmt * zone
                   * (0.30 + 0.70 * bell) * 0.34;
        float gc = grainColor * 0.01;
        vec3 gCol = vec3(gAmt,
                         gAmt * mix(1.0, 0.72, gc),
                         gAmt * mix(1.0, 0.55, gc));
        col = max(col + gCol, vec3(0.0));
    }
    // Damage: dust specks, hair curves, vertical scratches.
    if (damageAmount > 0.5) {
        vec2 cell = floor(fx_px(uv) / 9.0);
        float speck = step(1.0 - damageAmount * 0.0016,
                           fx_hash(cell + floor(frame / 3.0) * 7.7
                                   + float(seed)));
        float hair = smoothstep(0.012, 0.0,
                     abs(fx_noise(vec2(uv.x * 3.0 + float(seed), uv.y * 0.6))
                         - 0.5) - 0.002)
                   * step(0.72, fx_hash(vec2(floor(frame / 5.0), float(seed))));
        col *= 1.0 - clamp(speck * 0.75 + hair * damageAmount * 0.01, 0.0, 0.9);
    }
    if (scratchAmount > 0.5) {
        float sx = floor(fx_px(uv).x / 3.0);
        float line = step(1.0 - scratchAmount * 0.0012,
                          fx_hash(vec2(sx, float(seed) * 9.1)));
        col += line * scratchAmount * 0.004;
    }
    vec3 original = fx_straight(fx_src(uv)).rgb;
    col = mix(original, col, totalImpact * 0.01);
    int mon = int(floor(monitorMode + 0.5));
    if (mon == 1) {
        float ml = clamp(fx_luma(col), 0.0, 1.0);
        col = ml < 0.25 ? mix(vec3(0.05, 0.05, 0.45), vec3(0.0, 0.75, 0.9), ml * 4.0)
            : ml < 0.55 ? mix(vec3(0.0, 0.75, 0.9), vec3(0.1, 0.85, 0.25), (ml - 0.25) / 0.3)
            : ml < 0.85 ? mix(vec3(0.1, 0.85, 0.25), vec3(1.0, 0.85, 0.1), (ml - 0.55) / 0.3)
            : mix(vec3(1.0, 0.85, 0.1), vec3(1.0, 0.1, 0.1), (ml - 0.85) / 0.15);
    } else if (mon == 2) {
        col = vec3(clamp(haloCentre.r * 2.2, 0.0, 1.0),
                   clamp(haloCentre.g * 1.6, 0.0, 1.0),
                   clamp(haloCentre.b, 0.0, 1.0));
    }
    return fx_out(vec4(max(col, vec3(0.0)), src.a));
}
""")],
    margin=320, finish="lean",
))

# ---------------------------------------------------------- Despill Maestro
PLUGINS.append(plug(
    "despill-maestro", "despill-maestro", "Despill Maestro",
    "Despill Maestro Keying",
    "Professional spill suppression: ten algorithms, colour protection by "
    "luma/hue/saturation, replacement colour and alpha generation.",
    [
        E("screenMode", "Screen Colour",
          ["Green Screen", "Blue Screen", "Custom Colour"], 0),
        C("screenColor", "Custom Screen Colour", "#2FA84F"),
        E("algorithm", "Algorithm",
          ["Average Limit", "Max Limit", "Min Limit", "Double Bias Average",
           "Other Channel Limit", "Desaturate Spill", "Complement Fill",
           "Skin Tone Preserve", "Limit Spill Colour", "Screen Subtract"], 0),
        F("suppression", "Suppression (%)", 88, 0, 150),
        F("softness", "Softness (%)", 35, 0, 100),
        F("expansion", "Expansion (%)", 30, 0, 100),
        F("desaturation", "Desaturation (%)", 22, 0, 100),
        F("luminanceRestore", "Luminance Restore (%)", 45, 0, 100),
        F("spillBias", "Spill Bias (Channel Balance) (%)", 50, 0, 100),
        C("replaceColor", "Replacement Colour", "#D8C7B2"),
        F("replaceStrength", "Replacement Strength (%)", 0, 0, 100),
        F("replaceIntensity", "Replacement Intensity (%)", 70, 0, 150),
        F("protectLumaLow", "Protect Luma Low (%)", 0, 0, 90),
        F("protectLumaHigh", "Protect Luma High (%)", 100, 10, 100),
        A("protectHue", "Protect Hue Centre", 25),
        F("protectHueRange", "Protect Hue Range (deg)", 42, 0, 180),
        F("protectSatLow", "Protect Saturation Low (%)", 0, 0, 90),
        F("protectSatHigh", "Protect Saturation High (%)", 100, 10, 100),
        F("protectionStrength", "Protection Strength (%)", 55, 0, 100),
        F("skinProtect", "Skin Tone Protect (%)", 60, 0, 100),
        E("alphaMode", "Alpha Generation",
          ["Off", "Multiply Alpha", "Replace Alpha", "Add To Alpha"], 0),
        F("alphaSoftness", "Alpha Softness (%)", 40, 0, 100),
        F("alphaLow", "Alpha Low Threshold (%)", 8, 0, 90),
        F("alphaHigh", "Alpha High Threshold (%)", 75, 10, 100),
        B("alphaInvert", "Alpha Invert", False),
        E("viewMode", "View",
          ["Result", "Spill Map", "Alpha", "Protection Mask"], 0),
        F("edgeOnly", "Edge Only (%)", 0, 0, 100),
        F("edgeWidth", "Edge Width (px)", 6, 1, 40),
        F("coreProtection", "Core Protection (%)", 35, 0, 100),
        C("backgroundColor", "Preview Background", "#3A3F47"),
        B("previewOnBackground", "Preview On Background", False),
        F("fgBrightness", "Foreground Brightness (%)", 100, 40, 180),
        F("fgSaturation", "Foreground Saturation (%)", 100, 0, 200),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 6, 0, 999),
    ],
    [
        preset("Default"),
        preset("Gentle Average", suppression=55, softness=60, skinProtect=85, luminanceRestore=70),
        preset("Aggressive Min", algorithm=2, suppression=120, expansion=65),
        preset("Yellow Safe Max", algorithm=1, suppression=95, protectHue=55, coreProtection=70),
        preset("Double Bias Clean", algorithm=3, suppression=105, expansion=55, desaturation=40),
        preset("Blue Screen", screenMode=1, algorithm=3, screenColor="#2456C8", suppression=95),
        preset("Skin Preserve", algorithm=7, skinProtect=90, suppression=95),
        preset("Warm Replacement", replaceStrength=65, replaceColor="#E8B98A", suppression=100, luminanceRestore=65),
        preset("Cool Replacement", screenMode=1, replaceStrength=60,
               replaceColor="#B9C9DE"),
        preset("Alpha From Spill", alphaMode=2, viewMode=2, suppression=100, expansion=50),
        preset("Spill Map View", viewMode=1),
        preset("Protection Mask View", viewMode=3, protectionStrength=85),
        preset("Edge Only Clean", edgeOnly=85, edgeWidth=10, expansion=55),
        preset("Custom Screen", screenMode=2, algorithm=8, suppression=100),
    ],
    [(1.0, OWN_COMMON + r"""
// Channel indices for the screen colour: returns spill excess + limit.
vec2 despill_measure(vec3 q_c, int q_screen, int q_algo) {
    float q_s = q_screen == 0 ? q_c.g : (q_screen == 1 ? q_c.b : q_c.g);
    float q_a = q_screen == 0 ? q_c.r : q_c.r;
    float q_b = q_screen == 0 ? q_c.b : q_c.g;
    float q_bias = spillBias * 0.01;
    float q_lim = mix(q_a, q_b, q_bias);
    if (q_algo == 1) q_lim = max(q_a, q_b);
    if (q_algo == 2) q_lim = min(q_a, q_b);
    if (q_algo == 3) q_lim = mix(q_a, q_b, 0.5 + q_bias * 0.5);
    if (q_algo == 4) q_lim = q_b;
    if (q_algo == 7) q_lim = (2.0 * q_a + q_b) / 3.0;
    return vec2(q_s, q_lim);
}
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_straight(fx_src(uv));
    vec3 col = max(src.rgb, vec3(0.0));
    int screen = int(floor(screenMode + 0.5));
    int algo = int(floor(algorithm + 0.5));
    // Custom screen: despill along the custom colour direction.
    vec3 screenDir = screenColor.rgb;
    if (screen == 0) screenDir = vec3(0.08, 0.85, 0.18);
    if (screen == 1) screenDir = vec3(0.10, 0.25, 0.90);
    int chan = screen == 1 ? 1 : 0;
    vec2 meas = despill_measure(col, chan, algo);
    float excess = meas.x - meas.y;
    // Expansion: neighbours' spill widens the affected area.
    if (expansion > 0.5) {
        float nb = 0.0;
        for (int i = 0; i < 4; ++i) {
            float a = float(i) * 1.5707963 + 0.7853982;
            vec2 ouv = uv + fx_uv(vec2(cos(a), sin(a)) * (2.0 + expansion * 0.12));
            vec3 oc = max(fx_straight(fx_src(ouv)).rgb, vec3(0.0));
            vec2 om = despill_measure(oc, chan, algo);
            nb = max(nb, om.x - om.y);
        }
        excess = mix(excess, max(excess, nb * 0.85), expansion * 0.008);
    }
    float soft = mix(0.004, 0.14, softness * 0.01);
    float spill = own_soft_knee(excess, soft);
    float spillMask = clamp(spill * 4.5, 0.0, 1.0);
    // Protection ranges (luma / hue / saturation) + skin.
    vec3 hsv = fx_rgb2hsv(clamp(col, vec3(0.0), vec3(1.0)));
    float lum = fx_luma(col);
    float pLuma = smoothstep(protectLumaLow * 0.01 - 0.08, protectLumaLow * 0.01 + 0.08, lum)
                * (1.0 - smoothstep(protectLumaHigh * 0.01 - 0.08,
                                    protectLumaHigh * 0.01 + 0.08, lum));
    float hueC = fract(protectHue / 6.2831853);
    float hueD = abs(hsv.x - hueC);
    hueD = min(hueD, 1.0 - hueD) * 360.0;
    float pHue = 1.0 - smoothstep(protectHueRange * 0.6, protectHueRange + 1.0, hueD);
    float pSat = smoothstep(protectSatLow * 0.01 - 0.08, protectSatLow * 0.01 + 0.08, hsv.y)
               * (1.0 - smoothstep(protectSatHigh * 0.01 - 0.08,
                                   protectSatHigh * 0.01 + 0.08, hsv.y));
    float protect = clamp(pLuma * pHue * pSat, 0.0, 1.0)
                  * protectionStrength * 0.01;
    protect = max(protect, own_skin(col) * skinProtect * 0.01
                  * (algo == 7 ? 1.0 : 0.75));
    // Edge-only / core protection from alpha neighbourhood.
    float edgeFactor = 1.0;
    if (edgeOnly > 0.5 || coreProtection > 0.5) {
        float aMin = src.a; float aMax = src.a;
        for (int i = 0; i < 4; ++i) {
            float a = float(i) * 1.5707963;
            float oa = fx_src(uv + fx_uv(vec2(cos(a), sin(a)) * edgeWidth)).a;
            aMin = min(aMin, oa); aMax = max(aMax, oa);
        }
        float edge = clamp((aMax - aMin) * 2.2 + (1.0 - src.a), 0.0, 1.0);
        edgeFactor = mix(1.0, edge, edgeOnly * 0.01);
        protect = max(protect, (1.0 - edge) * coreProtection * 0.006);
    }
    float k = clamp(suppression * 0.01, 0.0, 1.5) * (1.0 - protect) * edgeFactor;
    float removed = spill * k;
    vec3 result = col;
    if (algo == 5) {
        float grey = fx_luma(col);
        result = mix(col, vec3(grey), clamp(spillMask * k, 0.0, 1.0));
    } else if (algo == 8) {
        vec3 dirN = screenDir / max(length(screenDir), 1e-4);
        float proj = dot(col, dirN);
        float limProj = dot(vec3(meas.y), dirN);
        result = col - dirN * max(proj - limProj, 0.0) * k;
    } else if (algo == 9) {
        float sEst = clamp(spill / max(screenDir.g, 0.05), 0.0, 1.5);
        result = col - screenDir * sEst * k * 0.85;
    } else {
        if (chan == 0) result.g = col.g - removed;
        else result.b = col.b - removed;
        if (algo == 6) {
            // Complement fill: return removed energy to the other channels.
            float fill = removed * 0.5;
            if (chan == 0) result.rb += fill;
            else result.rg += fill * vec2(0.6, 0.4);
        }
    }
    result = max(result, vec3(0.0));
    // Luminance restore + desaturation of the despilled area.
    float lumAfter = fx_luma(result);
    result *= mix(1.0, (lum + 0.015) / (lumAfter + 0.015),
                  luminanceRestore * 0.01 * spillMask);
    result = mix(result, own_sat(result, 1.0 - desaturation * 0.01),
                 spillMask * clamp(k, 0.0, 1.0));
    // Colour replacement preserving luminance.
    if (replaceStrength > 0.5) {
        vec3 rep = replaceColor.rgb * replaceIntensity * 0.01;
        rep *= (fx_luma(result) + 0.02) / (fx_luma(rep) + 0.02);
        result = mix(result, rep,
                     spillMask * replaceStrength * 0.01 * clamp(k + 0.25, 0.0, 1.0));
    }
    result *= fgBrightness * 0.01;
    result = own_sat(result, fgSaturation * 0.01);
    // Alpha generation from spill intensity.
    float alpha = src.a;
    float aLo = alphaLow * 0.01;
    float aHi = max(alphaHigh * 0.01, aLo + 0.02);
    float gen = smoothstep(aLo, aHi, spillMask);
    gen = mix(gen, gen * gen * (3.0 - 2.0 * gen), alphaSoftness * 0.01);
    if (alphaInvert > 0.5) gen = 1.0 - gen;
    int am = int(floor(alphaMode + 0.5));
    if (am == 1) alpha *= gen;
    if (am == 2) alpha = gen;
    if (am == 3) alpha = clamp(alpha + gen * (1.0 - alpha), 0.0, 1.0);
    int view = int(floor(viewMode + 0.5));
    if (view == 1) {
        result = mix(vec3(0.05), vec3(0.2, 1.0, 0.35), spillMask);
        alpha = 1.0;
    } else if (view == 2) {
        result = vec3(alpha); alpha = 1.0;
    } else if (view == 3) {
        result = mix(src.rgb * 0.35, vec3(1.0, 0.75, 0.2), protect);
        alpha = 1.0;
    } else if (previewOnBackground > 0.5) {
        result = result * alpha + backgroundColor.rgb * (1.0 - alpha);
        alpha = 1.0;
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(fx_src(uv), outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=80,
))

# ------------------------------------------------------------------ Diopter
# Original: choose lens shape, place/transform/feather it, apply fast blur,
# realistic blur, directional blur, trail, distortion, brightness, colour,
# chromatic aberration inside the lens; intensity + blend mode.
PLUGINS.append(plug(
    "diopter", "diopter", "Diopter", "Diopter Blur",
    "Optical lens effects inside a shaped, feathered lens: realistic "
    "bokeh blur, directional blur, trail, distortion and colouration.",
    [
        E("lensShape", "Lens Shape",
          ["Circle", "Ellipse", "Rectangle", "Ring", "Diamond",
           "Half Plane (Split)", "Luma Layer"], 1),
        P("lensPosition", "Lens Position", [0.62, 0.5]),
        F("lensSize", "Lens Size (%)", 46, 5, 160),
        F("lensAspect", "Lens Aspect (%)", 78, 15, 300),
        A("lensRotation", "Lens Rotation"),
        F("lensFeather", "Lens Feather (%)", 38, 0, 100),
        B("invertLens", "Invert Lens", False),
        L("lensLayer", "Luma Matte Layer"),
        F("intensity", "Intensity (%)", 100, 0, 150),
        E("blendMode", "Blend Mode",
          ["Normal", "Screen", "Add", "Multiply"], 0),
        F("fastBlur", "Fast Blur (px)", 6, 0, 80),
        F("realisticBlur", "Realistic Blur (px)", 34, 0, 160),
        F("directionalBlur", "Directional Blur (px)", 0, 0, 160),
        A("directionalAngle", "Directional Angle", 90),
        F("trailAmount", "Trail (px)", 0, 0, 220),
        A("trailAngle", "Trail Direction", 90),
        F("trailDecay", "Trail Decay (%)", 55, 0, 95),
        F("distortion", "Optical Distortion (%)", 12, -100, 100),
        F("brightness", "Brightness (%)", 104, 0, 220),
        C("lensColor", "Lens Colour", "#FFD9A0"),
        F("colorAmount", "Colour Amount (%)", 14, 0, 100),
        F("saturation", "Saturation (%)", 102, 0, 220),
        F("lensContrast", "Contrast (%)", 100, 0, 220),
        F("lensSharpness", "Sharpness (%)", 0, 0, 200),
        F("chromaAberration", "Chromatic Aberration (px)", 3, 0, 40),
        F("highlightBoost", "Bokeh Highlight Boost (%)", 65, 0, 250),
        F("highlightThreshold", "Highlight Threshold (%)", 58, 0, 100),
        E("apertureShape", "Aperture Shape",
          ["Disc", "Hexagon", "Ring", "Cat Eye"], 0),
        F("apertureSoftness", "Aperture Softness (%)", 45, 0, 100),
        F("edgeGlow", "Lens Edge Glow (%)", 18, 0, 100),
        C("edgeGlowColor", "Edge Glow Colour", "#FFF1D6"),
        F("focusFalloff", "Focus Falloff Curve", 1.5, 0.4, 4),
        F("maskErode", "Blur Bleed Control (px)", 8, -40, 60),
        B("showLens", "Show Lens Mask", False),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 8, 0, 999),
    ],
    [
        preset("Default"),
        preset("Split Diopter", lensShape=5, lensPosition=[0.52, 0.5],
               lensRotation=0, lensFeather=10, realisticBlur=46, fastBlur=0),
        preset("Split Horizontal", lensShape=5, lensRotation=90,
               lensPosition=[0.5, 0.55], realisticBlur=40),
        preset("Dreamy Circle", lensShape=0, lensPosition=[0.5, 0.5],
               realisticBlur=52, brightness=112, colorAmount=26),
        preset("Tilt Shift Band", lensShape=2, lensAspect=260, lensSize=34,
               lensPosition=[0.5, 0.82], realisticBlur=44, saturation=118),
        preset("Hex Bokeh", apertureShape=1, realisticBlur=58,
               highlightBoost=130, highlightThreshold=45),
        preset("Ring Bokeh", apertureShape=2, realisticBlur=54,
               highlightBoost=110),
        preset("Directional Streak", directionalBlur=90, realisticBlur=8,
               lensShape=2, lensSize=90),
        preset("Light Trail", trailAmount=150, trailDecay=72, realisticBlur=16,
               blendMode=2, intensity=80),
        preset("Fisheye Lens", distortion=68, lensShape=0, realisticBlur=10,
               chromaAberration=9),
        preset("Pincushion", distortion=-55, lensShape=0, realisticBlur=12),
        preset("Warm Glow Lens", blendMode=1, colorAmount=42, brightness=118,
               edgeGlow=45),
        preset("Inverted Lens", invertLens=True, lensPosition=[0.5, 0.5],
               lensSize=38),
        preset("Lens Mask View", showLens=True),
    ],
    # Pass 1 (half res): highlight-weighted bokeh gather (realistic blur).
    [(0.5, OWN_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float radius = max(realisticBlur, fastBlur * 0.6);
    if (radius < 0.75) return fx_src(uv);
    int taps = 40;
    vec4 acc = vec4(0.0);
    float wsum = 0.0;
    int shape = int(floor(apertureShape + 0.5));
    for (int i = 0; i < 40; ++i) {
        float t = (float(i) + 0.5) / float(taps);
        float a = float(i) * 2.39996323 + fx_hash1(float(seed)) * 6.2831853;
        float rr = sqrt(t);
        vec2 disc = vec2(cos(a), sin(a)) * rr;
        if (shape == 1) {
            float sector = 1.0471976;
            float aa = mod(a, sector) - sector * 0.5;
            disc *= cos(sector * 0.5) / max(cos(aa), 0.2);
        }
        if (shape == 2) disc *= 0.55 + 0.45 * t;
        if (shape == 3) disc.x *= 1.0 - abs(uv.x - 0.5) * 0.9;
        vec2 ouv = uv + fx_uv(disc * radius);
        vec4 s = fx_src(ouv);
        float lum = fx_luma(s.rgb);
        float hl = smoothstep(highlightThreshold * 0.01,
                              highlightThreshold * 0.01 + 0.25, lum);
        float w = mix(1.0, 0.25, apertureSoftness * 0.01 * t)
                * (1.0 + hl * highlightBoost * 0.03);
        if (shape == 2) w *= 0.35 + 1.5 * t;
        acc += s * w;
        wsum += w;
    }
    vec4 bokeh = acc / max(wsum, 1e-5);
    vec4 fast = fx_blur_src(uv, fastBlur, 16);
    float mixK = clamp(realisticBlur / max(realisticBlur + fastBlur, 1.0), 0.0, 1.0);
    return mix(fast, bokeh, mixK);
}
"""),
     (1.0, OWN_COMMON + r"""
float diopter_mask(vec2 q_uv) {
    vec2 q_px = fx_px(q_uv);
    vec2 q_ctr = fx_px(lensPosition);
    vec2 q_d = fx_rot(q_px - q_ctr, -lensRotation);
    float q_size = lensSize * 0.01 * aurea.region.z * 0.5;
    float q_aspect = lensAspect * 0.01;
    int q_shape = int(floor(lensShape + 0.5));
    float q_sdf;
    if (q_shape == 5) {
        q_sdf = q_d.x;
    } else if (q_shape == 2) {
        vec2 q_b = abs(q_d) - vec2(q_size, q_size * q_aspect);
        q_sdf = length(max(q_b, vec2(0.0))) + min(max(q_b.x, q_b.y), 0.0);
    } else if (q_shape == 3) {
        float q_r = length(vec2(q_d.x, q_d.y / max(q_aspect, 0.05)));
        q_sdf = abs(q_r - q_size * 0.72) - q_size * 0.30;
    } else if (q_shape == 4) {
        q_sdf = (abs(q_d.x) + abs(q_d.y) / max(q_aspect, 0.05)) - q_size;
    } else {
        float q_a = q_shape == 0 ? 1.0 : q_aspect;
        q_sdf = length(vec2(q_d.x, q_d.y / max(q_a, 0.05))) - q_size;
    }
    float q_feather = max(lensFeather * 0.01 * q_size * 1.6, 1.0);
    float q_m = 1.0 - smoothstep(-q_feather * 0.5, q_feather * 0.5,
                                 q_sdf - maskErode);
    if (q_shape == 6 && lensLayer_connected) {
        vec4 q_l = textureLod(lensLayer, q_uv, 0.0);
        q_m = clamp(fx_luma(q_l.rgb) * q_l.a, 0.0, 1.0);
        q_m = smoothstep(0.5 - lensFeather * 0.005,
                         0.5 + lensFeather * 0.005, q_m);
    }
    q_m = pow(clamp(q_m, 0.0, 1.0), focusFalloff * 0.667);
    if (invertLens > 0.5) q_m = 1.0 - q_m;
    return q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 sharp = fx_src(uv);
    float mask = diopter_mask(uv);
    // Optical distortion inside the lens.
    vec2 duv = uv;
    if (abs(distortion) > 0.5) {
        vec2 d = uv - lensPosition;
        float r2 = dot(d, d);
        duv = lensPosition + d * (1.0 + distortion * 0.01 * r2 * mask * 2.2);
    }
    vec4 blurred = textureLod(fxa, duv, 0.0);
    // Directional blur + trail: line samples of the blurred pass.
    if (directionalBlur > 0.5 || trailAmount > 0.5) {
        vec4 acc = blurred;
        float wsum = 1.0;
        vec2 ddir = fx_dir(directionalAngle);
        vec2 tdir = fx_dir(trailAngle);
        for (int i = 1; i <= 10; ++i) {
            float f = float(i) / 10.0;
            if (directionalBlur > 0.5) {
                float w = 1.0 - f * 0.6;
                acc += textureLod(fxa, duv + fx_uv(ddir * directionalBlur * (f - 0.5)), 0.0) * w;
                acc += textureLod(fxa, duv - fx_uv(ddir * directionalBlur * (f - 0.5)), 0.0) * w;
                wsum += 2.0 * w;
            }
            if (trailAmount > 0.5) {
                float w = pow(trailDecay * 0.01, f * 3.0);
                acc += textureLod(fxa, duv - fx_uv(tdir * trailAmount * f), 0.0) * w;
                wsum += w;
            }
        }
        blurred = acc / wsum;
    }
    vec4 lens = fx_straight(blurred);
    if (chromaAberration > 0.05) {
        vec2 coff = fx_uv((uv - lensPosition) * chromaAberration * 2.0);
        float rr = fx_straight(textureLod(fxa, duv + coff, 0.0)).r;
        float bb = fx_straight(textureLod(fxa, duv - coff, 0.0)).b;
        lens = vec4(rr, lens.g, bb, lens.a);
    }
    lens.rgb *= brightness * 0.01;
    lens.rgb = (lens.rgb - vec3(0.18)) * (lensContrast * 0.01) + vec3(0.18);
    if (lensSharpness > 0.5) {
        vec3 sharpRgb = fx_straight(sharp).rgb;
        lens.rgb += (sharpRgb - lens.rgb) * lensSharpness * 0.006;
    }
    lens.rgb = own_sat(max(lens.rgb, vec3(0.0)), saturation * 0.01);
    lens.rgb = mix(lens.rgb, lens.rgb * lensColor.rgb * 1.6, colorAmount * 0.01);
    vec4 lensPrem = fx_out(lens);
    float k = clamp(mask * intensity * 0.01, 0.0, 1.0);
    vec4 result;
    int bm = int(floor(blendMode + 0.5));
    if (bm == 0) {
        result = mix(sharp, lensPrem, k);
    } else {
        float mode = bm == 1 ? 3.0 : (bm == 2 ? 1.0 : 2.0);
        vec4 comp = fx_composite(vec4(lensPrem.rgb, lensPrem.a * k), sharp, mode);
        result = comp;
    }
    if (edgeGlow > 0.5) {
        float edge = mask * (1.0 - mask) * 4.0;
        result.rgb += edgeGlowColor.rgb * edge * edgeGlow * 0.006
                    * (0.4 + fx_luma(sharp.rgb));
    }
    if (showLens > 0.5) {
        result = mix(sharp * 0.4, vec4(vec3(1.0, 0.3, 0.5), 1.0), mask * 0.75);
    }
    return mix(sharp, result, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=340,
))

# ----------------------------------------------------------- Dust Transition
# Original order: Transition Completion, Type, distortion, forces, details.
PLUGINS.append(plug(
    "dust-transition-fx", "dust-transition", "Dust Transition",
    "Dust Transition FX",
    "Dissolve the image into pixel-sized dust particles with linear, "
    "noise or image-driven transitions, wind, gravity and shine.",
    [
        F("completion", "Transition Completion (%)", 45, 0, 100),
        E("transitionType", "Transition Type",
          ["Linear", "Noise", "Image"], 0),
        A("linearAngle", "Linear: Angle", 35),
        F("linearFeather", "Linear: Feather (%)", 42, 0, 100),
        F("noiseScale", "Noise: Scale (px)", 180, 20, 900),
        F("noiseContrast", "Noise: Contrast (%)", 65, 0, 100),
        E("noiseAlgorithm", "Noise: Algorithm",
          ["Fractal", "Fluid", "Cubic", "Spiral"], 1),
        L("imageLayer", "Image: Layer"),
        B("imageInvert", "Image: Invert Brightness", False),
        E("distortionType", "Distortion Type",
          ["Fractal", "Fluid", "Cubic", "Spiral", "Gabor"], 1),
        F("distortionAmplitude", "Distortion Amplitude (px)", 55, 0, 320),
        F("distortionScale", "Distortion Scale (px)", 160, 20, 900),
        F("distortionSpeed", "Distortion Speed", 0.35, 0, 3),
        A("windDirection", "Forces: Wind XY Direction", 80),
        F("windStrength", "Forces: Wind XY Strength", 1.0, 0, 5),
        F("gravity", "Forces: Gravity", 0.35, -3, 3),
        F("windZ", "Forces: Wind Z (To Camera)", 0, -3, 3),
        F("particleLife", "Particle Lifetime (%)", 55, 10, 100),
        F("dustSize", "Details: Dust Size (px)", 3.2, 1, 14),
        I("particleLayers", "Details: Particle Layers", 3, 1, 10),
        F("particleOpacity", "Details: Particle Opacity (%)", 88, 5, 100),
        F("visibility", "Details: Visibility Probability (%)", 92, 5, 100),
        E("drawMode", "Draw Mode",
          ["Image + Particles", "Particles Only", "Image Only"], 0),
        C("gradientStart", "Gradient Ramp: Start", "#F2C14E"),
        C("gradientEnd", "Gradient Ramp: End", "#B3541E"),
        F("gradientAmount", "Gradient Ramp Amount (%)", 35, 0, 100),
        F("gradientNoise", "Gradient Noise (%)", 30, 0, 100),
        E("gradientBlendMode", "Gradient Ramp: Blend Mode",
          ["Normal", "Add", "Screen", "Multiply"], 0),
        F("roughness", "Details: Roughness (%)", 35, 0, 100),
        F("shineDensity", "Shine: Density (%)", 14, 0, 100),
        F("shineAmount", "Shine: Amount (%)", 55, 0, 150),
        F("edgeGlow", "Dissolve Edge Glow (%)", 22, 0, 100),
        C("edgeGlowColor", "Edge Glow Colour", "#FFD9A0"),
        B("animateCompletion", "Animate Completion", False),
        F("animSpeed", "Animation Speed", 0.14, 0.01, 2),
        B("loopAnim", "Loop Animation", True),
        E("qualityMode", "Quality (MSAA)", QUALITY_OPTS, 1),
        B("dofEnable", "Depth Of Field", False),
        F("dofAmount", "Depth Of Field Amount (%)", 50, 0, 100),
        F("focusDistance", "Focus Distance (%)", 50, 0, 100),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 13, 0, 999),
    ],
    [
        preset("Default"),
        preset("Noise Dissolve", transitionType=1, noiseContrast=80, noiseScale=320, windStrength=1.8),
        preset("Image Dissolve", transitionType=2, dustSize=5.5, edgeGlow=45),
        preset("Image Dissolve Inverted", transitionType=2, imageInvert=True),
        preset("Sand Blow Away", windStrength=2.6, windDirection=95,
               gravity=0.15, gradientAmount=55),
        preset("Rising Embers", gravity=-1.1, windStrength=0.4,
               gradientStart="#FFD23F", gradientEnd="#D64524",
               gradientAmount=70, shineAmount=110),
        preset("Falling Ash", gravity=1.6, windStrength=0.3,
               gradientStart="#C9CDD3", gradientEnd="#4A4F57",
               gradientAmount=65),
        preset("Spiral Vortex", distortionType=3, distortionAmplitude=130,
               transitionType=1),
        preset("Gabor Grain", distortionType=4, dustSize=2.2,
               particleLayers=5, particleOpacity=55, qualityMode=3),
        preset("Cubic Shatter Dust", distortionType=2, dustSize=5.5,
               distortionAmplitude=80),
        preset("Dense Sand", particleLayers=6, particleOpacity=34, dustSize=2.4,
               qualityMode=3),
        preset("Particles Only", drawMode=1, completion=62, particleOpacity=100, gradientAmount=70),
        preset("Toward Camera", windZ=-1.8, completion=55, dustSize=4.5),
        preset("Animated Loop", animateCompletion=True, animSpeed=0.18, loopAnim=True, windStrength=1.6),
    ],
    [(1.0, OWN_COMMON + r"""
float dust_threshold_raw(vec2 q_uv) {
    int q_t = int(floor(transitionType + 0.5));
    if (q_t == 0) {
        vec2 q_dir = fx_dir(linearAngle);
        float q_p = dot(q_uv - vec2(0.5), q_dir) + 0.5;
        float q_f = linearFeather * 0.01;
        float q_n = fx_fbm(fx_px(q_uv) / max(noiseScale, 1.0)
                           + float(seed) * 0.37, 4);
        return clamp(q_p * (1.0 - q_f * 0.7) + (q_n - 0.5) * q_f * 0.9,
                     0.0, 1.0);
    }
    if (q_t == 2) {
        vec4 q_s = imageLayer_connected
            ? fx_straight(textureLod(imageLayer, q_uv, 0.0))
            : fx_straight(fx_src(q_uv));
        float q_lum = clamp(fx_luma(q_s.rgb), 0.0, 1.0);
        float q_v = imageInvert > 0.5 ? q_lum : 1.0 - q_lum;
        float q_n = fx_fbm(fx_px(q_uv) / max(noiseScale, 1.0)
                           + float(seed) * 0.61, 3);
        return clamp(q_v * 0.82 + (q_n - 0.5) * 0.30, 0.0, 1.0);
    }
    vec2 q_p = fx_px(q_uv) / max(noiseScale, 1.0) + float(seed) * 0.37;
    int q_algo = int(floor(noiseAlgorithm + 0.5));
    float q_n;
    if (q_algo == 1) {
        vec2 q_w = vec2(fx_fbm(q_p, 4), fx_fbm(q_p + vec2(5.2, 1.3), 4));
        q_n = fx_fbm(q_p + (q_w - vec2(0.5)) * 2.4, 4);
    } else if (q_algo == 2) {
        vec2 q_id; float q_edge;
        q_n = clamp(fx_voronoi(q_p * 2.2, q_id, q_edge), 0.0, 1.0);
    } else if (q_algo == 3) {
        vec2 q_c = q_uv - vec2(0.5);
        q_n = fract(atan(q_c.y, q_c.x) / 6.2831853 + length(q_c) * 2.4
                    + fx_fbm(q_p, 3) * 0.35);
    } else {
        q_n = fx_fbm(q_p, 5);
    }
    float q_con = noiseContrast * 0.01;
    return clamp((q_n - 0.5) * (0.6 + q_con * 1.8) + 0.5, 0.0, 1.0);
}
float dust_threshold(vec2 q_uv) {
    float q_v = dust_threshold_raw(q_uv);
    if (roughness > 0.5) {
        float q_r = fx_fbm(fx_px(q_uv) / 26.0 + float(seed) * 0.91, 3) - 0.5;
        q_v += q_r * roughness * 0.0035;
    }
    return clamp(q_v, 0.0, 1.0);
}
vec2 dust_distort(vec2 q_px, float q_age) {
    vec2 q_p = q_px / max(distortionScale, 1.0) + float(seed) * 0.23;
    float q_t = aurea.time.x * distortionSpeed;
    int q_m = int(floor(distortionType + 0.5));
    vec2 q_v;
    if (q_m == 1) {
        float q_e = 0.35;
        float q_c = fx_fbm(q_p + vec2(q_t * 0.3, 0.0), 4);
        float q_x = fx_fbm(q_p + vec2(q_e, q_t * 0.3), 4);
        float q_y = fx_fbm(q_p + vec2(0.0, q_e) + vec2(q_t * 0.3, 0.0), 4);
        q_v = vec2(q_c - q_y, q_x - q_c) / q_e;
    } else if (q_m == 2) {
        vec2 q_id; float q_edge;
        fx_voronoi(q_p * 2.0, q_id, q_edge);
        q_v = (fx_hash2(q_id + float(seed)) - vec2(0.5)) * 2.0;
    } else if (q_m == 3) {
        vec2 q_c = q_px - aurea.region.zw * 0.5;
        float q_r = max(length(q_c), 1.0);
        q_v = vec2(-q_c.y, q_c.x) / q_r * (0.6 + 0.4 * sin(q_r * 0.02));
    } else if (q_m == 4) {
        float q_a = fx_fbm(q_p, 3) * 6.2831853;
        q_v = vec2(cos(q_a), sin(q_a))
            * sin(dot(q_px, vec2(cos(q_a), sin(q_a))) * 0.11 + q_t * 2.0);
    } else {
        q_v = vec2(fx_fbm(q_p + vec2(q_t * 0.2, 0.0), 4),
                   fx_fbm(q_p + vec2(31.7, q_t * 0.2), 4)) - vec2(0.5);
        q_v *= 2.0;
    }
    return q_v * distortionAmplitude * q_age;
}
vec4 aurea_main(vec2 uv) {
    float progress = completion * 0.01;
    if (animateCompletion > 0.5) {
        float ph = aurea.time.x * animSpeed;
        progress = loopAnim > 0.5 ? fract(ph) : clamp(ph, 0.0, 1.0);
    }
    vec2 px = fx_px(uv);
    float thresh = dust_threshold(uv);
    vec4 src = fx_src(uv);
    vec4 result = vec4(0.0);
    int draw = int(floor(drawMode + 0.5));
    // Remaining image where the transition has not reached.
    if (draw != 1) {
        float remain = 1.0 - smoothstep(progress - 0.012, progress + 0.012, thresh);
        result = src * remain;
        float edgeBand = remain * (1.0 - remain) * 4.0;
        result.rgb += edgeGlowColor.rgb * edgeBand * edgeGlow * 0.008 * src.a;
        result.a = max(result.a, src.a * remain);
    }
    // Particles: inverse gather over neighbouring cells, per layer.
    if (draw != 2 && progress > 0.001) {
        float cell = max(dustSize * 2.6, 4.0);
        int layers = int(clamp(particleLayers, 1.0, 10.0));
        int layerCap = qualityMode < 0.5 ? 2
                     : (qualityMode < 1.5 ? 3 : (qualityMode < 2.5 ? 4 : 6));
        layers = min(layers, layerCap);
        float life = particleLife * 0.01;
        for (int layer = 0; layer < 6; ++layer) {
            if (layer >= layers) break;
            vec2 layerOff = fx_hash2(vec2(float(layer) * 17.3, float(seed)))
                          * cell;
            vec2 baseCell = floor((px + layerOff) / cell);
            for (int cy = -1; cy <= 1; ++cy) {
                for (int cx = -1; cx <= 1; ++cx) {
                    vec2 cellId = baseCell + vec2(float(cx), float(cy));
                    vec2 h = fx_hash2(cellId * 1.37
                                      + vec2(float(layer) * 31.7, float(seed)));
                    if (h.x * 100.0 > visibility) continue;
                    vec2 origin = (cellId + vec2(0.15) + 0.7 * h) * cell
                                - layerOff;
                    vec2 ouv = fx_uv(origin);
                    float oth = dust_threshold(ouv);
                    float age = (progress - oth) / max(life, 0.05);
                    if (age < 0.0 || age > 1.0) continue;
                    float ageE = age * age * (3.0 - 2.0 * age);
                    vec2 wind = fx_dir(windDirection) * windStrength * 130.0;
                    vec2 disp = wind * ageE
                              + vec2(0.0, gravity * 190.0) * age * age
                              + dust_distort(origin, ageE);
                    float zScale = 1.0 - windZ * ageE * 0.45;
                    vec2 centre = origin + disp;
                    float radius = dustSize * (0.55 + 0.7 * h.y)
                                 * clamp(zScale, 0.3, 2.4)
                                 * (1.0 - age * 0.35);
                    float d = length(px - centre);
                    float dofK = 0.0;
                    if (dofEnable > 0.5) {
                        float depthP = clamp(0.5 + windZ * ageE * 0.4, 0.0, 1.0);
                        dofK = abs(depthP - focusDistance * 0.01)
                             * dofAmount * 0.02;
                    }
                    float splat = smoothstep(radius * (1.0 + dofK),
                                             radius * 0.25, d)
                                / (1.0 + dofK * 0.7);
                    if (splat < 0.003) continue;
                    vec4 osrc = fx_src(ouv);
                    if (osrc.a < 0.01) continue;
                    vec3 pcol = fx_straight(osrc).rgb;
                    float gNoise = fx_hash(cellId + float(seed)) * gradientNoise * 0.01;
                    vec3 grad = mix(gradientStart.rgb, gradientEnd.rgb,
                                    clamp(age + gNoise, 0.0, 1.0));
                    vec3 gradCol = grad * (0.35 + fx_luma(pcol));
                    int gbm = int(floor(gradientBlendMode + 0.5));
                    if (gbm == 1) gradCol = pcol + gradCol * 0.8;
                    if (gbm == 2) gradCol = 1.0 - (1.0 - pcol) * (1.0 - gradCol);
                    if (gbm == 3) gradCol = pcol * gradCol * 1.8;
                    pcol = mix(pcol, gradCol, gradientAmount * 0.01);
                    float shine = step(1.0 - shineDensity * 0.01,
                                       fx_hash(cellId * 3.1 + float(seed)
                                               + floor(aurea.time.x * 12.0)));
                    pcol += shine * shineAmount * 0.01
                          * smoothstep(radius * 0.6, 0.0, d);
                    float fade = (1.0 - age) * smoothstep(0.0, 0.08, age + 0.08);
                    float pa = splat * fade * particleOpacity * 0.01
                             * osrc.a / sqrt(float(layers));
                    result = vec4(pcol * pa, pa) + result * (1.0 - pa);
                }
            }
        }
    }
    return mix(src, result, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=560,
))

# ----------------------------------------------------------------- FluidMap
# Original: generate fluid map; Directional/Swirl/Turbulence, XY offset,
# scale, angle, looping, sharp flow, contrast, seed. Colour via toner.
PLUGINS.append(plug(
    "fluidmap", "fluidmap", "FluidMap", "FluidMap Distort",
    "Generate fluid noise maps (directional, swirl or turbulence) for "
    "displacement and colour work, or displace the image directly.",
    [
        E("noiseType", "Fluid Noise Type",
          ["Directional", "Swirl", "Turbulence"], 2),
        E("outputMode", "Output",
          ["Fluid Map", "Colourised Map", "Displace Image",
           "Map + Image Blend"], 0),
        F("offsetX", "Offset X (px)", 0, -1200, 1200),
        F("offsetY", "Offset Y (px)", 0, -1200, 1200),
        F("scaleX", "Scale X (%)", 100, 15, 400),
        F("scaleY", "Scale Y (%)", 100, 15, 400),
        F("flowScale", "Flow Scale (px)", 260, 40, 1200),
        A("flowAngle", "Angle", 25),
        F("flowStrength", "Flow Strength (%)", 72, 0, 200),
        F("contrast", "Contrast (%)", 58, 0, 100),
        F("sharpFlow", "Sharp Flow (%)", 34, 0, 100),
        B("looping", "Looping", True),
        F("loopDuration", "Loop Duration (s)", 6, 1, 30),
        F("flowSpeed", "Flow Speed", 0.55, 0, 3),
        I("detailOctaves", "Detail Octaves", 4, 1, 6),
        I("advectionSteps", "Advection Steps", 5, 1, 8),
        F("viscosity", "Viscosity (%)", 42, 0, 100),
        F("swirlCount", "Swirl Vortices", 3, 1, 6),
        F("swirlStrength", "Swirl Strength (%)", 80, 0, 200),
        F("displaceAmount", "Displacement Amount (px)", 46, 0, 240),
        F("chromaSplit", "Displacement Chroma (px)", 3, 0, 30),
        C("colorLow", "Colourise: Low", "#12355B"),
        C("colorMid", "Colourise: Mid", "#2A9D8F"),
        C("colorHigh", "Colourise: High", "#F4F1DE"),
        F("colorizeAmount", "Colourise Amount (%)", 88, 0, 100),
        F("mapBrightness", "Map Brightness (%)", 100, 20, 200),
        F("mapGamma", "Map Gamma", 1.0, 0.3, 2.5),
        B("invertMap", "Invert Map", False),
        E("edgeMode", "Edge Mode (Displace)", EDGE_OPTS, 1),
        F("imageBlend", "Image Blend (%)", 45, 0, 100),
        F("causticAmount", "Caustic Light (%)", 0, 0, 100),
        C("causticColor", "Caustic Colour", "#BFEFFF"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 17, 0, 999),
    ],
    [
        preset("Default"),
        preset("Directional Flow", noiseType=0, flowAngle=80, scaleX=45),
        preset("Swirl Vortices", noiseType=1, swirlStrength=130, flowScale=180, contrast=75),
        preset("Sharp Marble", sharpFlow=85, contrast=78, flowStrength=110),
        preset("Soft Smoke Map", sharpFlow=8, contrast=38, viscosity=78,
               flowSpeed=0.3),
        preset("Colourised Fluid", outputMode=1, colorizeAmount=100, causticAmount=35),
        preset("Neon Colourise", outputMode=1, colorLow="#1A0533",
               colorMid="#D6336C", colorHigh="#FFD23F", sharpFlow=60),
        preset("Displace Image", outputMode=2, displaceAmount=64, flowScale=340, detailOctaves=5),
        preset("Melt Displacement", outputMode=2, displaceAmount=130,
               noiseType=0, flowAngle=180, chromaSplit=7),
        preset("Underwater", outputMode=2, displaceAmount=34, causticAmount=55,
               flowSpeed=0.8),
        preset("Map Over Image", outputMode=3, imageBlend=55, colorizeAmount=100, contrast=72),
        preset("Fine Detail", flowScale=110, detailOctaves=6, advectionSteps=7),
        preset("Bold Slow Flow", flowScale=520, flowSpeed=0.22, contrast=70),
        preset("Fast Loop", loopDuration=2.5, flowSpeed=1.4, looping=True, flowScale=200),
    ],
    [(1.0, OWN_COMMON + r"""
float fluid_potential(vec2 q_p, vec2 q_timeOff) {
    return fx_fbm(q_p + q_timeOff + float(seed) * 0.37,
                  int(clamp(detailOctaves, 1.0, 6.0)));
}
vec2 fluid_velocity(vec2 q_p, vec2 q_timeOff) {
    int q_m = int(floor(noiseType + 0.5));
    if (q_m == 1) {
        // Seeded vortices: rotational field, falls off with distance.
        vec2 q_v = vec2(0.0);
        int q_n = int(clamp(swirlCount, 1.0, 6.0));
        for (int q_i = 0; q_i < 6; ++q_i) {
            if (q_i >= q_n) break;
            vec2 q_c = fx_hash2(vec2(float(q_i) * 13.7, float(seed))) * 3.0 - 0.5;
            vec2 q_d = q_p - q_c;
            float q_r2 = dot(q_d, q_d);
            float q_dir = mod(float(q_i), 2.0) < 0.5 ? 1.0 : -1.0;
            q_v += vec2(-q_d.y, q_d.x) * q_dir
                 * exp(-q_r2 * 1.4) * swirlStrength * 0.014;
        }
        return q_v;
    }
    // Curl of the noise potential: divergence-free flow.
    float q_e = mix(0.10, 0.42, viscosity * 0.01);
    float q_c = fluid_potential(q_p, q_timeOff);
    float q_x = fluid_potential(q_p + vec2(q_e, 0.0), q_timeOff);
    float q_y = fluid_potential(q_p + vec2(0.0, q_e), q_timeOff);
    vec2 q_curl = vec2(q_c - q_y, q_x - q_c) / q_e;
    if (q_m == 0) {
        vec2 q_dir = fx_dir(flowAngle);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_streak = fx_fbm(vec2(dot(q_p, q_perp) * 2.6,
                                     dot(q_p, q_dir) * 0.35)
                                + q_timeOff, 4);
        return q_dir * (0.55 + q_streak * 0.9)
             + q_perp * (q_streak - 0.5) * 0.55
             + q_curl * 0.18;
    }
    return q_curl;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv) + vec2(offsetX, offsetY);
    vec2 p = px / max(flowScale, 1.0);
    p *= vec2(100.0 / max(scaleX, 1.0), 100.0 / max(scaleY, 1.0));
    p = fx_rot(p, -flowAngle * (noiseType < 0.5 ? 0.0 : 1.0));
    float t = aurea.time.x * flowSpeed;
    vec2 timeOff;
    if (looping > 0.5) {
        float ph = fract(aurea.time.x / max(loopDuration, 0.1)) * 6.2831853;
        timeOff = vec2(cos(ph), sin(ph)) * (0.35 + flowSpeed * 0.55);
    } else {
        timeOff = vec2(t * 0.22, t * 0.13);
    }
    // Semi-Lagrangian backtrace along the velocity field + domain warp.
    vec2 q = p;
    int steps = int(clamp(advectionSteps, 1.0, 8.0));
    float stepLen = flowStrength * 0.01 * 0.34 / float(steps);
    vec2 vel = vec2(0.0);
    for (int i = 0; i < 8; ++i) {
        if (i >= steps) break;
        vel = fluid_velocity(q, timeOff);
        q -= vel * stepLen * 2.2;
    }
    vec2 warp = vec2(fx_fbm(q + timeOff, 4),
                     fx_fbm(q + vec2(5.2, 1.3) + timeOff, 4)) - vec2(0.5);
    vec2 r = q + warp * flowStrength * 0.011;
    float field = fx_fbm(r + timeOff * 0.6,
                         int(clamp(detailOctaves, 1.0, 6.0)));
    float field2 = fx_fbm(r * 2.3 + vec2(9.1, 2.8) - timeOff * 0.4, 4);
    float map = field * 0.72 + field2 * 0.28;
    // Partially sharp flow: ridged creases where the field crosses mid.
    float ridge = 1.0 - abs(map * 2.0 - 1.0);
    map = mix(map, pow(clamp(ridge, 0.0, 1.0), 1.6), sharpFlow * 0.0075);
    float con = contrast * 0.01;
    map = clamp((map - 0.5) * (0.55 + con * 1.9) + 0.5, 0.0, 1.0);
    map = pow(map, 1.0 / max(mapGamma, 0.05)) * mapBrightness * 0.01;
    if (invertMap > 0.5) map = 1.0 - clamp(map, 0.0, 1.0);
    int outMode = int(floor(outputMode + 0.5));
    vec4 src = fx_src(uv);
    vec3 result;
    float alpha = 1.0;
    vec3 colourised = map < 0.5
        ? mix(colorLow.rgb, colorMid.rgb, map * 2.0)
        : mix(colorMid.rgb, colorHigh.rgb, map * 2.0 - 1.0);
    if (outMode == 0) {
        result = vec3(clamp(map, 0.0, 1.0));
    } else if (outMode == 1) {
        result = mix(vec3(clamp(map, 0.0, 1.0)), colourised,
                     colorizeAmount * 0.01);
    } else {
        vec2 disp = vel * displaceAmount + warp * displaceAmount * 0.7;
        vec2 duv = uv + fx_uv(disp);
        vec4 displaced = fx_src(own_edge_uv(duv, edgeMode));
        if (chromaSplit > 0.05) {
            vec2 coff = fx_uv(normalize(vel + vec2(0.001)) * chromaSplit);
            float rr = fx_src(own_edge_uv(duv + coff, edgeMode)).r;
            float bb = fx_src(own_edge_uv(duv - coff, edgeMode)).b;
            displaced = vec4(rr, displaced.g, bb, displaced.a);
        }
        vec3 dcol = fx_straight(displaced).rgb;
        if (causticAmount > 0.5) {
            float ca = pow(clamp(ridge, 0.0, 1.0), 5.0);
            dcol += causticColor.rgb * ca * causticAmount * 0.01;
        }
        if (outMode == 2) {
            result = dcol;
            alpha = displaced.a;
        } else {
            result = mix(colourised, dcol, imageBlend * 0.01);
            alpha = max(displaced.a, imageBlend * 0.01);
        }
    }
    vec4 outCol = fx_out(vec4(max(result, vec3(0.0)), clamp(alpha, 0.0, 1.0)));
    return mix(src, outCol, clamp(amount * 0.01, 0.0, 1.0));
}
""")],
    margin=420,
))

# ----------------------------------------------------------------- Furikake
PLUGINS.append(plug(
    "furikake", "furikake", "Furikake", "Furikake Particles",
    "High-density sprinkle particles: confetti shapes with fall, sway, "
    "spin, depth of field and palette, gradient or image colours.",
    [
        F("density", "Particle Density (%)", 62, 2, 100),
        E("shapeMode", "Particle Shape",
          ["Sprinkles", "Circles", "Confetti", "Stars", "Rings",
           "Triangles", "Mixed Shapes"], 6),
        F("particleSize", "Particle Size (px)", 13, 3, 60),
        F("sizeVariation", "Size Variation (%)", 55, 0, 100),
        F("aspectRatio", "Shape Aspect (%)", 34, 8, 100),
        E("emitterMode", "Emitter Shape",
          ["Full Frame", "Point Burst", "Top Rain", "Image Alpha",
           "Box", "Grid", "Ring", "Sphere"], 0),
        P("emitterPoint", "Emitter Point", [0.5, 0.32]),
        F("emitterSpread", "Emitter Spread (%)", 55, 5, 150),
        F("fallSpeed", "Fall Speed", 0.55, 0, 3),
        A("fallAngle", "Fall Direction", 178),
        F("initialVelocity", "Initial Velocity (%)", 35, 0, 150),
        F("gravity", "Gravity (%)", 45, -100, 150),
        F("windAmount", "Wind (px/s)", 12, -160, 160),
        F("swayAmount", "Sway Amount (px)", 14, 0, 90),
        F("swaySpeed", "Sway Speed", 1.1, 0, 5),
        F("spinSpeed", "Spin Speed", 1.6, 0, 8),
        F("turbulence", "Turbulence (%)", 30, 0, 100),
        F("lifeTime", "Particle Lifetime (s)", 4.5, 0.8, 14),
        E("colorMode", "Colour Mode",
          ["Palette", "Gradient Over Life", "Image Colours", "Rainbow"], 0),
        C("color1", "Colour 1", "#FF5964"),
        C("color2", "Colour 2", "#FFD23F"),
        C("color3", "Colour 3", "#2EC4B6"),
        C("color4", "Colour 4", "#4361EE"),
        F("particleOpacity", "Particle Opacity (%)", 96, 5, 100),
        F("fadeInOut", "Fade In/Out (%)", 22, 0, 60),
        I("depthLayers", "Depth Layers (DOF)", 3, 1, 4),
        F("dofBlur", "Depth Of Field Blur (%)", 55, 0, 100),
        F("depthRange", "Depth Range (%)", 60, 0, 100),
        F("stretchAmount", "Motion Stretch (%)", 18, 0, 100),
        F("outlineAmount", "Outline (%)", 0, 0, 100),
        C("outlineColor", "Outline Colour", "#1B1E24"),
        F("glowAmount", "Glow (%)", 12, 0, 100),
        C("glowColor", "Glow Colour", "#FFE9B8"),
        F("shadowAmount", "Shadow (%)", 26, 0, 90),
        F("shadowOffset", "Shadow Offset (px)", 7, 0, 50),
        F("backgroundDim", "Background Dim (%)", 0, 0, 80),
        F("bounceAmount", "Physics: Bounce (%)", 0, 0, 100),
        F("childAmount", "Child Particles (%)", 0, 0, 100),
        F("childSize", "Child Particle Size (%)", 45, 5, 100),
        F("sizeOverLife", "Size Over Life (%)", 100, 0, 300),
        F("opacityOverLife", "Opacity Over Life (%)", 100, 0, 200),
        F("focusDepth", "DOF Focus Depth (%)", 50, 0, 100),
        L("textureLayer", "Particle Texture Layer"),
        F("amount", "Amount (%)", 100, 0, 100),
        I("seed", "Random Seed", 21, 0, 999),
    ],
    [
        preset("Default"),
        preset("Classic Sprinkles", shapeMode=0, density=78, particleSize=11),
        preset("Confetti Party", shapeMode=2, density=85, particleSize=16,
               spinSpeed=2.6),
        preset("Star Shower", shapeMode=3, color1="#FFD23F", color2="#FFF3D6",
               glowAmount=45, fallSpeed=0.35),
        preset("Bubble Rings", shapeMode=4, particleSize=22, fallSpeed=0.22,
               gravity=-25, swayAmount=26),
        preset("Rainbow Rain", colorMode=3, shapeMode=0, fallSpeed=1.1),
        preset("Image Colour Dust", colorMode=2, shapeMode=1, density=90,
               particleSize=9),
        preset("Point Burst", emitterMode=1, initialVelocity=130, gravity=85,
               lifeTime=2.6),
        preset("Top Rain", emitterMode=2, fallSpeed=0.9, density=85, gravity=65),
        preset("Slow Snow", shapeMode=1, color1="#FFFFFF", color2="#DCE9F5",
               color3="#FFFFFF", color4="#BFD4E8", fallSpeed=0.24,
               swayAmount=30, particleSize=10, dofBlur=80),
        preset("Golden Hour", color1="#F2A03D", color2="#FFD23F",
               color3="#D64524", color4="#8A3324", glowAmount=38,
               backgroundDim=18),
        preset("Deep DOF", depthLayers=4, dofBlur=95, depthRange=95,
               particleSize=18),
        preset("Wind Storm", windAmount=95, fallAngle=125, turbulence=75,
               stretchAmount=55),
        preset("Minimal Sprinkle", density=22, particleSize=9, shadowAmount=12),
    ],
    [(1.0, OWN_COMMON + r"""
float furi_sdf(vec2 q_p, int q_shape, float q_aspect) {
    if (q_shape == 0) {
        vec2 q_d = vec2(max(abs(q_p.x) - 0.62, 0.0), q_p.y);
        return length(q_d) - q_aspect;
    }
    if (q_shape == 1) return length(q_p) - 0.72;
    if (q_shape == 2) {
        vec2 q_b = abs(q_p) - vec2(0.78, q_aspect * 1.5);
        return length(max(q_b, vec2(0.0))) + min(max(q_b.x, q_b.y), 0.0);
    }
    if (q_shape == 3) {
        float q_a = atan(q_p.y, q_p.x);
        float q_r = length(q_p);
        float q_star = 0.52 + 0.34 * cos(q_a * 5.0);
        return q_r - q_star;
    }
    if (q_shape == 4) return abs(length(q_p) - 0.62) - q_aspect * 0.75;
    vec2 q_t = vec2(abs(q_p.x), q_p.y);
    return max(q_t.x * 0.866 + q_t.y * 0.5, -q_t.y) - 0.55;
}
vec4 aurea_main(vec2 uv) {
    vec2 px = fx_px(uv);
    vec4 src = fx_src(uv);
    vec3 bg = fx_straight(src).rgb * (1.0 - backgroundDim * 0.01);
    vec4 result = vec4(bg * src.a, src.a);
    int layers = int(clamp(depthLayers, 1.0, 4.0));
    vec3 pal[4];
    pal[0] = color1.rgb; pal[1] = color2.rgb;
    pal[2] = color3.rgb; pal[3] = color4.rgb;
    vec2 fallDir = fx_dir(fallAngle);
    for (int layer = 0; layer < 4; ++layer) {
        if (layer >= layers) break;
        float depth = layers > 1
            ? float(layer) / float(layers - 1) : 0.5;
        float depthScale = mix(1.0 - depthRange * 0.005,
                               1.0 + depthRange * 0.009, depth);
        float cell = particleSize * 2.35 * depthScale
                   * mix(1.25, 0.72, density * 0.01);
        cell = max(cell, 7.0);
        vec2 layerOff = fx_hash2(vec2(float(layer) * 23.7, float(seed))) * cell;
        vec2 baseCell = floor((px + layerOff) / cell);
        float soft = mix(0.06, 0.55,
                         abs(depth - focusDepth * 0.01) * 2.0 * dofBlur * 0.01);
        for (int cy = -1; cy <= 1; ++cy) {
            for (int cx = -1; cx <= 1; ++cx) {
                vec2 cellId = baseCell + vec2(float(cx), float(cy));
                vec2 h1 = fx_hash2(cellId * 1.71
                                   + vec2(float(layer) * 41.3, float(seed)));
                vec2 h2 = fx_hash2(cellId * 2.93
                                   + vec2(float(seed) * 1.3, float(layer) * 7.9));
                if (h1.x * 100.0 > density * 1.45) continue;
                float age = fract(aurea.time.x / max(lifeTime, 0.1)
                                  * (0.55 + fallSpeed)
                                  + h1.y);
                vec2 spawn = (cellId + vec2(0.5)) * cell - layerOff;
                // Emitter shaping.
                int em = int(floor(emitterMode + 0.5));
                float emitMask = 1.0;
                if (em == 1) {
                    vec2 ep = fx_px(emitterPoint);
                    float ed = length(spawn - ep)
                             / max(emitterSpread * 0.01
                                   * aurea.region.z, 1.0);
                    emitMask = 1.0 - smoothstep(0.55, 1.15, ed);
                    spawn = mix(ep, spawn, 0.25 + 0.75 * h2.x);
                } else if (em == 2) {
                    spawn.y = mod(spawn.y, aurea.region.w * 0.22);
                } else if (em == 3) {
                    emitMask = fx_src(fx_uv(spawn)).a;
                } else if (em == 4 || em == 7) {
                    vec2 ep = fx_px(emitterPoint);
                    vec2 half_ = vec2(emitterSpread * 0.01 * aurea.region.z * 0.5,
                                      emitterSpread * 0.01 * aurea.region.w * 0.5);
                    vec2 rel = abs(spawn - ep) / max(half_, vec2(1.0));
                    emitMask = em == 4
                        ? 1.0 - smoothstep(0.85, 1.0, max(rel.x, rel.y))
                        : 1.0 - smoothstep(0.8, 1.05, length(rel));
                } else if (em == 5) {
                    vec2 gridP = fract(spawn / max(cell * 2.0, 1.0));
                    emitMask = smoothstep(0.42, 0.5, max(abs(gridP.x - 0.5),
                                                         abs(gridP.y - 0.5)));
                } else if (em == 6) {
                    vec2 ep = fx_px(emitterPoint);
                    float rd = length(spawn - ep)
                             / max(emitterSpread * 0.01 * aurea.region.z * 0.5, 1.0);
                    emitMask = 1.0 - smoothstep(0.18, 0.42, abs(rd - 0.85));
                }
                if (emitMask < 0.02) continue;
                float travel = cell * (1.15 + initialVelocity * 0.012);
                vec2 vel = fallDir * travel * (0.35 + fallSpeed * 0.75)
                         + vec2(windAmount, gravity * 0.9) * age * 0.55;
                vec2 centre = spawn + vel * (age - 0.5);
                if (bounceAmount > 0.5) {
                    centre.y -= abs(sin(age * 3.14159265 * (1.0 + h2.y)))
                              * bounceAmount * 0.9 * depthScale;
                }
                centre.x += sin(aurea.time.x * swaySpeed * 6.2831853
                                * (0.6 + h2.y) + h1.x * 40.0)
                          * swayAmount * depthScale;
                if (turbulence > 0.5) {
                    centre += (vec2(fx_noise(spawn * 0.012
                                             + aurea.time.x * 0.35),
                                    fx_noise(spawn * 0.012 + 31.7
                                             - aurea.time.x * 0.3))
                               - vec2(0.5)) * turbulence * 0.55;
                }
                float size = particleSize * depthScale
                           * mix(1.0, 0.35 + h2.x * 1.3, sizeVariation * 0.01)
                           * mix(1.0, sizeOverLife * 0.01, age);
                float rot = h1.x * 6.2831853
                          + aurea.time.x * spinSpeed * (h2.y - 0.5) * 2.4;
                vec2 lp = fx_rot(px - centre, -rot) / max(size, 1.0);
                lp.y /= 1.0 + stretchAmount * 0.01 * fallSpeed;
                int shape = int(floor(shapeMode + 0.5));
                if (shape == 6) shape = int(mod(h2.x * 6.0, 6.0));
                float sdf = furi_sdf(lp, shape, aspectRatio * 0.01);
                float cover = 1.0 - smoothstep(-soft, soft + 0.04, sdf);
                float shadowCover = 0.0;
                if (shadowAmount > 0.5) {
                    vec2 sp = fx_rot(px - centre
                                     - vec2(shadowOffset, shadowOffset * 1.3),
                                     -rot) / max(size, 1.0);
                    shadowCover = 1.0 - smoothstep(-soft - 0.18, soft + 0.22,
                                        furi_sdf(sp, shape, aspectRatio * 0.01));
                }
                if (cover < 0.003 && shadowCover < 0.003) continue;
                float fade = smoothstep(0.0, max(fadeInOut * 0.01, 0.01), age)
                           * (1.0 - smoothstep(1.0 - fadeInOut * 0.01, 1.0, age));
                int cm = int(floor(colorMode + 0.5));
                vec3 pcol;
                if (cm == 1) {
                    pcol = age < 0.5 ? mix(pal[0], pal[1], age * 2.0)
                                     : mix(pal[2], pal[3], age * 2.0 - 1.0);
                } else if (cm == 2) {
                    pcol = fx_straight(fx_src(fx_uv(spawn))).rgb * 1.25;
                } else if (cm == 3) {
                    pcol = fx_hsv2rgb(vec3(fract(h1.x + age * 0.35),
                                           0.82, 1.0));
                } else {
                    pcol = pal[int(mod(h1.y * 4.0, 4.0))];
                }
                float shade = 0.82 + 0.36 * clamp(lp.y + 0.5, 0.0, 1.0);
                pcol *= shade;
                if (outlineAmount > 0.5) {
                    float rim = smoothstep(-0.16, -0.02, sdf)
                              * (1.0 - smoothstep(-0.02, 0.05, sdf));
                    pcol = mix(pcol, outlineColor.rgb,
                               rim * outlineAmount * 0.01);
                }
                if (textureLayer_connected) {
                    vec4 tex = textureLod(textureLayer,
                                          clamp(lp * 0.5 + 0.5, 0.0, 1.0), 0.0);
                    pcol = fx_straight(tex).rgb;
                    cover *= tex.a;
                }
                float pa = cover * fade * emitMask * particleOpacity * 0.01
                         * mix(0.72, 1.0, depth)
                         * mix(1.0, opacityOverLife * 0.01, age);
                if (childAmount > 0.5) {
                    vec2 clp = fx_rot(px - centre
                                      - vec2(size * 0.9, -size * 0.7), -rot)
                             / max(size * childSize * 0.01, 1.0);
                    float ccover = 1.0 - smoothstep(-soft, soft + 0.04,
                                     furi_sdf(clp, shape, aspectRatio * 0.01));
                    float cpa = ccover * fade * emitMask
                              * childAmount * 0.01 * particleOpacity * 0.01;
                    result = vec4(pcol * 1.15 * cpa, cpa)
                           + result * (1.0 - cpa);
                }
                if (shadowCover > 0.003) {
                    float sa = shadowCover * fade * emitMask
                             * shadowAmount * 0.01 * (1.0 - cover);
                    result = vec4(vec3(0.0), sa) + result * (1.0 - sa);
                }
                if (glowAmount > 0.5) {
                    float glow = exp(-max(sdf, 0.0) * 3.2) * glowAmount * 0.01;
                    result.rgb += glowColor.rgb * glow * fade * 0.35;
                }
                result = vec4(pcol * pa, pa) + result * (1.0 - pa);
            }
        }
    }
    return mix(src, result, clamp(amount * 0.01, 0.0, 1.0));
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
    assert 90 <= len(p["params"]) <= 160, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, (p["slug"], len(p["presets"]))
    assert len(p["category"]) <= 32, p["category"]
    ids = [q["id"] for q in p["params"]]
    assert len(set(ids)) == len(ids), p["slug"]
    by_id = {q["id"]: q for q in p["params"]}
    for q in p["params"]:
        assert len(q["label"]) <= 48, q
        assert len(q["id"]) <= 32, q
        if "visible_if" in q:
            assert q["visible_if"]["param"] in by_id, (p["slug"], q["id"])
            assert q["visible_if"]["equals"] is True
        if q["type"] in ("float", "int", "angle"):
            assert q["min"] <= q["default"] <= q["max"], (p["slug"], q["id"])
        if q["type"] == "enum":
            assert 0 <= q["default"] < len(q["options"]), (p["slug"], q["id"])
    finish = OWN_FINISH_LEAN if p.get("finish") == "lean" else OWN_FINISH
    bodies = "\n".join(body for _, body in p["passes"]) + finish + EXT_GLSL
    for pid in ids:
        if by_id[pid]["type"] == "layerImage":
            continue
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


# ---- AEP compatibility mapping (docs/aep/mine_other_a.json) --------------
# Original (documented) control ids per effect; everything else is an
# extension. AE matchNames are not publicly documented for these effects
# (searched 2026-12-19), so they are recorded as null, never guessed.
ORIGINAL_IDS = {
    "bendio": {"bend", "startPoint", "endPoint", "widthRatio",
               "renderPreBend", "renderPostBend", "compositeOperator",
               "compositeOpacity", "attachPoint1", "attachPoint2",
               "attachPoint3", "attachPoint4", "attachPoint5",
               "attachPoint6", "attachPoint7", "attachPoint8"},
    "color-llama": {"style", "colorBlend", "lutSoftness", "showOriginal",
                    "brushRadius",
                    "swatch1", "target1", "targetAlpha1",
                    "swatch2", "target2", "targetAlpha2",
                    "swatch3", "target3", "targetAlpha3",
                    "swatch4", "target4", "targetAlpha4",
                    "swatch5", "target5", "targetAlpha5",
                    "targetHue", "targetSaturation", "targetLightness"},
    "colour-scheme-generator": {"enablePalette", "color1Enabled", "color2Enabled",
                                "color3Enabled", "color4Enabled",
                                "color5Enabled", "paletteGamma",
                                "schemeSeed"},
    "composite-brush": {"positive1", "positive2", "positive3", "positive4",
                        "negative1", "negative2", "negative3", "negative4",
                        "transferColor", "transferMode", "matteType",
                        "matteInvert", "precisionAmt", "matteHighLevel",
                        "matteLowLevel", "matteBlur", "matteChoke",
                        "hardMatteGamma", "optimizeSoften", "keySoftness"},
    "dehancerpro": {"inputSpace", "exposure", "temperature", "tintAmount",
                    "defringeAmount", "filmProfile", "pushPull",
                    "contrastBoost", "gammaCorrection", "colorSeparation",
                    "colourBoost", "compressionImpact", "compressionWhite",
                    "compressionTonalRange", "colorDensity", "expandBlack",
                    "expandWhite", "expandColorMode", "printProfile",
                    "printExposure", "printContrast", "printColorDensity",
                    "printSaturation", "analogRangeLimiter", "headCyan",
                    "headMagenta", "headYellow", "headGang", "headImpact",
                    "shadowTone", "highlightTone", "toningAmount",
                    "acutanceAmount", "acutanceSkinMask", "grainProfile",
                    "filmGrain", "grainSize", "grainRoughness",
                    "grainShadows", "grainMidtones", "grainHighlights",
                    "grainColor", "halationImpact", "halationSourceLimiter",
                    "halationBackgroundGain", "halationSmoothness",
                    "halationLocalDiffusion", "halationGlobalDiffusion",
                    "halationAmplify", "halationHue", "halationBlueComp",
                    "bloomImpact", "bloomHighlights", "bloomDetails",
                    "bloomDiffusion", "filmVignette", "vignetteSize",
                    "vignetteRoundness", "breathAmount", "breathPeriod",
                    "breathContrast", "breathColor", "gateWeave",
                    "gateWeavePeriod", "gateWeaveAngle", "damageAmount",
                    "scratchAmount", "totalImpact", "monitorMode"},
    "despill-maestro": {"screenMode", "screenColor", "algorithm",
                        "suppression", "softness", "expansion",
                        "desaturation", "replaceColor", "replaceStrength",
                        "replaceIntensity", "protectLumaLow",
                        "protectLumaHigh", "protectHue", "protectHueRange",
                        "protectSatLow", "protectSatHigh", "alphaMode",
                        "alphaSoftness", "alphaLow", "alphaHigh",
                        "alphaInvert", "viewMode", "skinProtect"},
    "diopter": {"lensShape", "lensPosition", "lensSize", "lensAspect",
                "lensRotation", "lensFeather", "invertLens", "lensLayer",
                "intensity", "blendMode", "fastBlur", "realisticBlur",
                "directionalBlur", "directionalAngle", "trailAmount",
                "trailAngle", "distortion", "brightness", "lensColor",
                "colorAmount", "saturation", "lensContrast",
                "lensSharpness", "chromaAberration"},
    "dust-transition-fx": {"completion", "transitionType", "linearAngle",
                           "linearFeather", "noiseScale", "noiseContrast",
                           "noiseAlgorithm", "imageLayer", "imageInvert",
                           "distortionType", "distortionAmplitude",
                           "distortionScale", "distortionSpeed",
                           "windDirection", "windStrength", "gravity",
                           "windZ", "dustSize", "particleLayers",
                           "particleOpacity", "visibility", "drawMode",
                           "gradientStart", "gradientEnd", "gradientAmount",
                           "gradientNoise", "gradientBlendMode", "roughness",
                           "shineDensity", "shineAmount", "qualityMode",
                           "dofEnable", "dofAmount", "focusDistance"},
    "fluidmap": {"noiseType", "offsetX", "offsetY", "scaleX", "scaleY",
                 "flowAngle", "flowStrength", "contrast", "sharpFlow", "looping",
                 "flowSpeed", "seed"},
    "furikake": {"density", "shapeMode", "particleSize", "emitterMode",
                 "emitterPoint", "fallSpeed", "gravity", "windAmount",
                 "turbulence", "lifeTime", "particleOpacity",
                 "depthLayers", "dofBlur", "bounceAmount", "childAmount",
                 "sizeOverLife", "opacityOverLife", "textureLayer"},
}


def write_aep():
    out = []
    for p in PLUGINS:
        originals = ORIGINAL_IDS[p["slug"]]
        params = []
        for q in p["params"]:
            is_orig = q["id"] in originals
            label = q["label"]
            unit = None
            m = re.search(r"\(([^)]*)\)\s*$", label)
            if m and m.group(1) in ("%", "px", "deg", "s", "Hz", "stops",
                                    "frames"):
                unit = m.group(1)
            ae_label = None
            if is_orig:
                ae_label = re.sub(r"\s*\([^)]*\)\s*$", "", label)
                ae_label = ae_label.split(": ")[-1]
            params.append({"id": q["id"], "aeMatchName": None,
                           "aeLabel": ae_label, "unit": unit, "scale": 1,
                           "extension": not is_orig})
        out.append({
            "pluginId": f"community.{p['vendor']}.{p['slug']}",
            "slug": p["slug"],
            "aeMatchName": None,
            "aeName": p["name"],
            "matchNameConfidence": (
                "not publicly documented; searched 2026-12-19 and no "
                "public AE matchName found for this effect, so none is "
                "guessed - needs sample AEP verification"),
            "params": params,
        })
    path = ROOT / "docs" / "aep" / "mine_other_a.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"aep mapping: {path} ({len(out)} effects)")


def main():
    targets = ["fxa", "fxb"]
    for p in PLUGINS:
        validate_local(p)
        folder = ROOT / "plugins" / p["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        passes = []
        n = len(p["passes"])
        finish = OWN_FINISH_LEAN if p.get("finish") == "lean" else OWN_FINISH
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
                body = body.rstrip() + "\n" + EXT_GLSL + "\n" + finish
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/other_a.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.{p['vendor']}.{p['slug']}",
            "version": "2.0.0",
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
    write_aep()


if __name__ == "__main__":
    main()
