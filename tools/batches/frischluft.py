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


# Flair manual Blend modes. Legacy indices 0-9 kept (presets), manual modes
# appended: max weight, subtraction, divide, maximum, minimum,
# hue/saturation/color/luminosity, alpha add/sub/mult/replace, none.
FLAIR_BLEND_OPTS = ["Add", "Screen", "Normal", "Overlay", "Soft Light",
                    "Lighten", "Multiply", "Difference", "Exclusion",
                    "Darken", "Max Weight", "Subtraction", "Divide",
                    "Maximum", "Minimum", "Hue", "Saturation", "Color",
                    "Luminosity", "Alpha Add", "Alpha Sub", "Alpha Mult",
                    "Alpha Replace", "None (Replace)"]
BLEND_OPTS = FLAIR_BLEND_OPTS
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
    if (q_i == 6) return 2.0;
    if (q_i == 7) return 9.0;
    if (q_i == 8) return 10.0;
    if (q_i == 9) return 7.0;
    if (q_i == 11) return 11.0;
    if (q_i == 13 || q_i == 10) return 8.0;
    if (q_i == 14) return 7.0;
    return 0.0;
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



# ---- research-rebuild helpers (2026-12-19) -------------------------------
# Soft-knee bright extraction, Karis anti-firefly weighting, tent filter,
# HSL aberrative shift and Flair-style lightness selection. Own maths,
# techniques learned from bloom/flare literature (see docs/research).
OWN_PYR = r"""
vec4 own_bright_extract(vec4 q_c, float q_thresh, float q_soft, float q_mode) {
    float q_key;
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) q_key = max(q_c.r, max(q_c.g, q_c.b));
    else if (q_m == 2) {
        vec3 q_hsv = fx_rgb2hsv(max(fx_straight(q_c).rgb, vec3(0.0)));
        q_key = fx_luma(q_c.rgb) * (0.25 + 0.75 * q_hsv.y);
    } else q_key = fx_luma(q_c.rgb);
    float q_knee = max(q_soft, 0.001);
    float q_t = clamp((q_key - q_thresh + q_knee) / (2.0 * q_knee), 0.0, 1.0);
    float q_curve = q_t * q_t * (3.0 - 2.0 * q_t);
    float q_contrib = max(q_key - q_thresh, q_curve * q_knee)
                    / max(q_key, 1e-4);
    return q_c * clamp(q_contrib, 0.0, 4.0);
}
float own_karis(vec4 q_c) {
    return 1.0 / (1.0 + fx_luma(max(q_c.rgb, vec3(0.0))));
}
vec4 own_tent(sampler2D q_s, vec2 q_uv, float q_radius_px) {
    vec2 q_o = fx_uv(vec2(q_radius_px));
    vec4 q_sum = textureLod(q_s, q_uv, 0.0) * 4.0;
    q_sum += (textureLod(q_s, q_uv + vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv - vec2(q_o.x, 0.0), 0.0)
            + textureLod(q_s, q_uv + vec2(0.0, q_o.y), 0.0)
            + textureLod(q_s, q_uv - vec2(0.0, q_o.y), 0.0)) * 2.0;
    q_sum += textureLod(q_s, q_uv + q_o, 0.0)
           + textureLod(q_s, q_uv - q_o, 0.0)
           + textureLod(q_s, q_uv + vec2(q_o.x, -q_o.y), 0.0)
           + textureLod(q_s, q_uv + vec2(-q_o.x, q_o.y), 0.0);
    return q_sum / 16.0;
}
vec4 own_down(sampler2D q_s, vec2 q_uv, float q_radius_px) {
    // 13-tap overlapping-box downsample (anti-flicker), own weights.
    vec2 q_o = fx_uv(vec2(q_radius_px));
    vec4 q_c = textureLod(q_s, q_uv, 0.0);
    vec4 q_sum = q_c * 0.125 * own_karis(q_c);
    float q_w = 0.125 * own_karis(q_c);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0,
                        q_i < 2 ? 1.0 : -1.0);
        vec4 q_a = textureLod(q_s, q_uv + q_d * q_o, 0.0);
        vec4 q_b = textureLod(q_s, q_uv + q_d * q_o * 2.0, 0.0);
        vec4 q_e = textureLod(q_s, q_uv + vec2(q_d.x * 2.0, 0.0) * q_o, 0.0);
        q_sum += q_a * 0.125 * own_karis(q_a)
               + q_b * 0.03125 * own_karis(q_b)
               + q_e * 0.0625 * own_karis(q_e);
        q_w += 0.125 * own_karis(q_a) + 0.03125 * own_karis(q_b)
             + 0.0625 * own_karis(q_e);
    }
    return q_sum / max(q_w, 1e-5);
}
float own_selection(vec4 q_c, float q_start, float q_end, float q_climax,
                    float q_soften, float q_offset) {
    vec3 q_s = fx_srgb(fx_straight(q_c).rgb);
    float q_l = 0.5 * (max(max(q_s.r, q_s.g), q_s.b)
                     + min(min(q_s.r, q_s.g), q_s.b));
    float q_lo = clamp(q_start + q_offset, 0.0, 1.0);
    float q_hi = clamp(q_end + q_offset, q_lo + 0.001, 1.0);
    float q_in = (q_lo <= 0.001 ? 1.0
                    : smoothstep(q_lo - 0.02, q_lo + 0.02, q_l))
               * (q_hi >= 0.999 ? 1.0
                    : 1.0 - smoothstep(q_hi - 0.02, q_hi + 0.02, q_l));
    float q_peak = mix(q_lo, q_hi, clamp(q_climax, 0.0, 1.0));
    float q_span = max(q_hi - q_lo, 0.001);
    float q_fall = 1.0 - clamp(abs(q_l - q_peak) / q_span, 0.0, 1.0);
    return q_in * mix(1.0, q_fall * q_fall, clamp(q_soften, 0.0, 1.0));
}
vec3 own_aberrate(vec3 q_c, float q_amt) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_hsv.x = fract(q_hsv.x + q_amt);
    q_hsv.y = clamp(q_hsv.y * (1.0 + abs(q_amt) * 2.0), 0.0, 1.0);
    return fx_hsv2rgb(q_hsv) * step(0.0001, fx_luma(q_c))
         + q_c * (1.0 - step(0.0001, fx_luma(q_c)));
}
vec3 own_low_high(vec3 q_c, vec3 q_low, vec3 q_high, float q_balance) {
    float q_l = clamp(fx_luma(q_c), 0.0, 1.5);
    float q_t = clamp(q_l * 0.8 + q_balance * 0.5, 0.0, 1.0);
    return q_c * mix(q_low, q_high, q_t) * 1.6;
}
float own_aperture_r(float q_angle, float q_shape, float q_rot) {
    int q_s = int(floor(q_shape + 0.5));
    if (q_s == 0) return 1.0;
    float q_sides = 6.0;
    if (q_s == 1) q_sides = 5.0;
    if (q_s == 2) q_sides = 6.0;
    if (q_s == 3) q_sides = 8.0;
    if (q_s == 4) q_sides = 4.0;
    if (q_s == 5) q_sides = 3.0;
    float q_sector = 6.2831853 / q_sides;
    float q_m = mod(q_angle + q_rot, q_sector) - q_sector * 0.5;
    return cos(q_sector * 0.5) / max(cos(q_m), 0.25);
}
"""

ownl_BLEND_OPTS = FLAIR_BLEND_OPTS
ownl_SHOW_OPTS = ["Normal", "Effect Only", "Selection Only"]
ownl_QUALITY_OPTS = ["Fast (16 samples)", "Medium (24 samples)",
                     "High (32 samples)", "Ultra (48 samples)"]
ownl_COMMON = r"""
vec3 ownl_rgb2hsl(vec3 q_c) {
    float q_mx = max(max(q_c.r, q_c.g), q_c.b);
    float q_mn = min(min(q_c.r, q_c.g), q_c.b);
    float q_l = 0.5 * (q_mx + q_mn);
    float q_d = q_mx - q_mn;
    if (q_d < 1e-6) return vec3(0.0, 0.0, q_l);
    float q_s = q_d / max(1.0 - abs(2.0 * q_l - 1.0), 1e-6);
    float q_h;
    if (q_mx == q_c.r) q_h = mod((q_c.g - q_c.b) / q_d, 6.0);
    else if (q_mx == q_c.g) q_h = (q_c.b - q_c.r) / q_d + 2.0;
    else q_h = (q_c.r - q_c.g) / q_d + 4.0;
    return vec3(q_h / 6.0, clamp(q_s, 0.0, 1.0), q_l);
}
vec3 ownl_hsl2rgb(vec3 q_c) {
    float q_ch = (1.0 - abs(2.0 * q_c.z - 1.0)) * q_c.y;
    float q_x = q_ch * (1.0 - abs(mod(q_c.x * 6.0, 2.0) - 1.0));
    float q_m = q_c.z - q_ch * 0.5;
    vec3 q_rgb;
    float q_h6 = fract(q_c.x) * 6.0;
    if (q_h6 < 1.0) q_rgb = vec3(q_ch, q_x, 0.0);
    else if (q_h6 < 2.0) q_rgb = vec3(q_x, q_ch, 0.0);
    else if (q_h6 < 3.0) q_rgb = vec3(0.0, q_ch, q_x);
    else if (q_h6 < 4.0) q_rgb = vec3(0.0, q_x, q_ch);
    else if (q_h6 < 5.0) q_rgb = vec3(q_x, 0.0, q_ch);
    else q_rgb = vec3(q_ch, 0.0, q_x);
    return q_rgb + vec3(q_m);
}
// Frischluft Color Bias: hue (deg), saturation (%), lightness (%).
vec3 ownl_bias(vec3 q_c, float q_hue_deg, float q_sat, float q_light) {
    if (biasEnable < 0.5) return q_c;
    if (abs(q_hue_deg) < 0.01 && abs(q_sat - 100.0) < 0.01
        && abs(q_light - 100.0) < 0.01) return q_c;
    float q_scale = max(max(q_c.r, q_c.g), q_c.b);
    if (q_scale < 1e-6) return q_c;
    vec3 q_hsl = ownl_rgb2hsl(q_c / q_scale);
    q_hsl.x = fract(q_hsl.x + q_hue_deg / 360.0);
    q_hsl.y = clamp(q_hsl.y * (q_sat * 0.01), 0.0, 1.0);
    q_hsl.z = clamp(q_hsl.z * (q_light * 0.01), 0.0, 1.0);
    return ownl_hsl2rgb(q_hsl) * q_scale;
}
// Frischluft Channel Control: R/G/B/A multipliers in percent.
vec4 ownl_chan(vec4 q_c, float q_r, float q_g, float q_b, float q_a) {
    if (chanEnable < 0.5) return q_c;
    return q_c * vec4(q_r, q_g, q_b, q_a) * 0.01;
}
// Scalar start/end/climax/soften selection window (transparency etc.).
float ownl_range_select(float q_v, float q_start, float q_end,
                        float q_climax, float q_soften) {
    float q_lo = clamp(q_start, 0.0, 1.0);
    float q_hi = clamp(q_end, q_lo + 0.001, 1.0);
    float q_in = (q_lo <= 0.001 ? 1.0
                    : smoothstep(q_lo - 0.02, q_lo + 0.02, q_v))
               * (q_hi >= 0.999 ? 1.0
                    : 1.0 - smoothstep(q_hi - 0.02, q_hi + 0.02, q_v));
    float q_peak = mix(q_lo, q_hi, clamp(q_climax, 0.0, 1.0));
    float q_span = max(q_hi - q_lo, 0.001);
    float q_fall = 1.0 - clamp(abs(q_v - q_peak) / q_span, 0.0, 1.0);
    return q_in * mix(1.0, q_fall * q_fall, clamp(q_soften, 0.0, 1.0));
}
// Soft-knee bright extract gated by the lightness Selection controls.
// Selection values arrive normalised (0..1); soft knee / clamp raw.
float ownl_hsl_select(vec4 q_c) {
    // Flair Selection hue + saturation windows (start/end/climax/soften/
    // offset each), evaluated on the alternative selection layer if set.
    vec3 q_s = fx_srgb(fx_straight(q_c).rgb);
    vec3 q_hsl = ownl_rgb2hsl(clamp(q_s, vec3(0.0), vec3(1.0)));
    float q_h = ownl_range_select(q_hsl.x,
        clamp(selHueStart * 0.01 + selHueOffset * 0.01, 0.0, 1.0),
        clamp(selHueEnd * 0.01 + selHueOffset * 0.01, 0.0, 1.0),
        selHueClimax * 0.01, selHueSoften * 0.01);
    float q_sat = ownl_range_select(q_hsl.y,
        clamp(selSatStart * 0.01 + selSatOffset * 0.01, 0.0, 1.0),
        clamp(selSatEnd * 0.01 + selSatOffset * 0.01, 0.0, 1.0),
        selSatClimax * 0.01, selSatSoften * 0.01);
    return q_h * q_sat;
}
vec4 ownl_extract(vec4 q_c, vec2 q_uv, float q_start, float q_end,
                  float q_climax, float q_soften, float q_offset,
                  float q_soft_knee, float q_clamp) {
    vec4 q_basis = altSelLayer_connected
        ? textureLod(altSelLayer, q_uv, 0.0) : q_c;
    float q_sel = selEnable > 0.5
        ? own_selection(q_basis, q_start, q_end, q_climax, q_soften,
                        q_offset) * ownl_hsl_select(q_basis)
        : 1.0;
    float q_thresh = selEnable > 0.5
        ? pow(clamp(q_start + q_offset, 0.0, 1.0), 2.2) * 0.85 : 0.0;
    float q_soft = 0.02 + q_soft_knee * 0.004;
    vec4 q_e = own_bright_extract(
        vec4(min(q_c.rgb, vec3(q_clamp)), q_c.a), q_thresh, q_soft, 0.0);
    return vec4(q_e.rgb * q_sel, q_c.a * q_sel);
}
// Plain soft-knee bright extract (threshold / soft knee in percent).
vec4 ownl_bright(vec4 q_c, float q_thresh_pct, float q_soft_knee,
                 float q_clamp) {
    float q_thresh = pow(clamp(q_thresh_pct * 0.01, 0.0, 1.0), 2.2) * 0.9;
    float q_soft = 0.02 + q_soft_knee * 0.004;
    return own_bright_extract(vec4(min(q_c.rgb, vec3(q_clamp)), q_c.a),
                              q_thresh, q_soft, 0.0);
}
vec2 ownl_aspect_off(vec2 q_off_px, float q_aspect, float q_angle) {
    return fx_rot(vec2(q_off_px.x * max(q_aspect, 0.05), q_off_px.y),
                  q_angle);
}
vec4 ownl_sample(sampler2D q_s, vec2 q_uv, vec2 q_off_px, float q_aspect,
                 float q_angle, float q_edge) {
    vec2 q_p = q_uv + fx_uv(ownl_aspect_off(q_off_px, q_aspect, q_angle));
    return textureLod(q_s, own_edge_uv(q_p, q_edge), 0.0);
}
// Pyramid blur kernel. Mode: 0 standard (13-tap Karis downsample),
// 1 angular (elongated axis gather), 2 box (uniform 5x5),
// 3 aberrative (standard kernel; HSL spread applied per level later).
vec4 ownl_kernel(sampler2D q_s, vec2 q_uv, float q_r, float q_mode,
                 float q_aspect, float q_angle, float q_edge) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 2) {
        vec4 q_sum = vec4(0.0);
        for (int q_j = -2; q_j <= 2; ++q_j) {
            for (int q_i = -2; q_i <= 2; ++q_i) {
                q_sum += ownl_sample(q_s, q_uv,
                    vec2(float(q_i), float(q_j)) * q_r * 0.9,
                    q_aspect, q_angle, q_edge);
            }
        }
        return q_sum / 25.0;
    }
    if (q_m == 1) {
        vec4 q_sum = vec4(0.0);
        float q_wsum = 0.0;
        for (int q_i = -4; q_i <= 4; ++q_i) {
            float q_t = float(q_i) * 0.25;
            float q_w = exp(-2.0 * q_t * q_t);
            vec4 q_c = ownl_sample(q_s, q_uv, vec2(q_t * q_r * 3.4, 0.0),
                                   q_aspect, q_angle, q_edge);
            q_sum += q_c * q_w * own_karis(q_c);
            q_wsum += q_w * own_karis(q_c);
        }
        for (int q_i = -1; q_i <= 1; q_i += 2) {
            vec4 q_c = ownl_sample(q_s, q_uv,
                vec2(0.0, float(q_i) * q_r * 0.7),
                q_aspect, q_angle, q_edge);
            q_sum += q_c * 0.35 * own_karis(q_c);
            q_wsum += 0.35 * own_karis(q_c);
        }
        return q_sum / max(q_wsum, 1e-5);
    }
    vec4 q_c0 = textureLod(q_s, own_edge_uv(q_uv, q_edge), 0.0);
    vec4 q_sum = q_c0 * 0.2 * own_karis(q_c0);
    float q_wsum = 0.2 * own_karis(q_c0);
    for (int q_i = 0; q_i < 4; ++q_i) {
        vec2 q_d = vec2(q_i == 0 || q_i == 3 ? 1.0 : -1.0,
                        q_i < 2 ? 1.0 : -1.0);
        vec4 q_a = ownl_sample(q_s, q_uv, q_d * q_r,
                               q_aspect, q_angle, q_edge);
        vec4 q_b = ownl_sample(q_s, q_uv, vec2(q_d.x * 1.6, 0.0) * q_r,
                               q_aspect, q_angle, q_edge);
        vec4 q_e = ownl_sample(q_s, q_uv, q_d * q_r * 2.2,
                               q_aspect, q_angle, q_edge);
        q_sum += q_a * 0.1 * own_karis(q_a)
               + q_b * 0.075 * own_karis(q_b)
               + q_e * 0.025 * own_karis(q_e);
        q_wsum += 0.1 * own_karis(q_a) + 0.075 * own_karis(q_b)
                + 0.025 * own_karis(q_e);
    }
    return q_sum / max(q_wsum, 1e-5);
}
// Tent upsample with aspect/angle/edge handling; box mode upsamples
// with a uniform 3x3 so the boxy kernel character survives compositing.
vec4 ownl_tent(sampler2D q_s, vec2 q_uv, float q_r, float q_mode,
               float q_aspect, float q_angle, float q_edge) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 2) {
        vec4 q_sum = vec4(0.0);
        for (int q_j = -1; q_j <= 1; ++q_j) {
            for (int q_i = -1; q_i <= 1; ++q_i) {
                q_sum += ownl_sample(q_s, q_uv,
                    vec2(float(q_i), float(q_j)) * q_r,
                    q_aspect, q_angle, q_edge);
            }
        }
        return q_sum / 9.0;
    }
    float q_asp = q_aspect;
    if (q_m == 1) q_asp *= 2.2;
    vec4 q_sum = textureLod(q_s, own_edge_uv(q_uv, q_edge), 0.0) * 4.0;
    q_sum += (ownl_sample(q_s, q_uv, vec2(q_r, 0.0), q_asp, q_angle, q_edge)
            + ownl_sample(q_s, q_uv, vec2(-q_r, 0.0), q_asp, q_angle, q_edge)
            + ownl_sample(q_s, q_uv, vec2(0.0, q_r), q_asp, q_angle, q_edge)
            + ownl_sample(q_s, q_uv, vec2(0.0, -q_r), q_asp, q_angle, q_edge)) * 2.0;
    q_sum += ownl_sample(q_s, q_uv, vec2(q_r, q_r), q_asp, q_angle, q_edge)
           + ownl_sample(q_s, q_uv, vec2(-q_r, -q_r), q_asp, q_angle, q_edge)
           + ownl_sample(q_s, q_uv, vec2(q_r, -q_r), q_asp, q_angle, q_edge)
           + ownl_sample(q_s, q_uv, vec2(-q_r, q_r), q_asp, q_angle, q_edge);
    return q_sum / 16.0;
}
// Blend an additive-light effect over the footage. ownl_BLEND_OPTS order.
vec3 ownl_blend_light(vec3 q_base, vec4 q_eff, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_base + q_eff.rgb;
    if (q_m == 1) {
        vec3 q_t = clamp(q_eff.rgb, vec3(0.0), vec3(1.0));
        return q_base + q_t - q_base * q_t;
    }
    if (q_m == 2) {
        vec3 q_straight = min(q_eff.rgb / max(q_eff.a, 0.02), vec3(2.0));
        return mix(q_base, q_straight, clamp(q_eff.a, 0.0, 1.0));
    }
    vec3 q_top = q_base + q_eff.rgb;
    if (q_m == 10) {  // max weight
        float q_w = clamp(max(q_eff.r, max(q_eff.g, q_eff.b)), 0.0, 1.0);
        return mix(q_base, q_top, q_w);
    }
    if (q_m == 11) return max(q_base - q_eff.rgb, vec3(0.0));
    if (q_m == 12) return q_base / max(vec3(1.0) - clamp(q_eff.rgb, vec3(0.0), vec3(0.95)), vec3(0.05));
    if (q_m == 13) return max(q_base, q_top);
    if (q_m == 14) return min(q_base, q_top);
    if (q_m >= 15 && q_m <= 18) {  // hue/saturation/color/luminosity
        vec3 q_b = ownl_rgb2hsl(clamp(q_base, vec3(0.0), vec3(1.0)));
        vec3 q_t = ownl_rgb2hsl(clamp(q_top, vec3(0.0), vec3(1.0)));
        vec3 q_r = q_b;
        if (q_m == 15) q_r.x = q_t.x;
        if (q_m == 16) q_r.y = q_t.y;
        if (q_m == 17) { q_r.x = q_t.x; q_r.y = q_t.y; }
        if (q_m == 18) q_r.z = q_t.z;
        return ownl_hsl2rgb(q_r);
    }
    if (q_m >= 19 && q_m <= 22) return q_base;  // alpha modes: colour kept
    if (q_m == 23) return q_eff.rgb / max(q_eff.a, 0.02);
    float q_fx = 4.0;
    if (q_m == 4) q_fx = 5.0;
    if (q_m == 5) q_fx = 8.0;
    if (q_m == 6) q_fx = 2.0;
    if (q_m == 7) q_fx = 9.0;
    if (q_m == 8) q_fx = 10.0;
    if (q_m == 9) q_fx = 7.0;
    return fx_blend(q_base, q_top, q_fx);
}
// Show / blend / opacity composite shared by the four light effects.
// q_show: 0 normal, 1 effect only, 2 selection only (q_vis preview).
vec4 ownl_composite(vec4 q_src, vec4 q_eff, float q_blend, float q_opacity,
                    float q_show, vec3 q_vis) {
    float q_op = clamp(q_opacity * 0.01, 0.0, 1.0);
    int q_s = int(floor(q_show + 0.5));
    if (q_s == 1) {
        float q_a = clamp(max(q_eff.a, fx_luma(q_eff.rgb)) * q_op,
                          0.0, 1.0);
        return fx_out(vec4(q_eff.rgb * q_op, q_a));
    }
    if (q_s == 2) {
        return fx_out(vec4(q_vis, max(q_src.a, 0.001)));
    }
    if (q_s == 3) {  // selected footage (manual Show mode)
        float q_sel = clamp(fx_luma(q_vis), 0.0, 1.0);
        return fx_out(vec4(fx_straight(q_src).rgb * q_sel,
                           q_src.a * q_sel));
    }
    vec3 q_base = fx_straight(q_src).rgb;
    vec3 q_col = mix(q_base, ownl_blend_light(q_base, q_eff, q_blend), q_op);
    float q_ea = clamp(max(q_eff.a, fx_luma(q_eff.rgb) * 0.7) * q_op,
                       0.0, 1.0);
    float q_a = clamp(q_src.a + (1.0 - q_src.a) * q_ea, 0.0, 1.0);
    int q_bm = int(floor(q_blend + 0.5));
    float q_eb = clamp(fx_luma(q_eff.rgb), 0.0, 1.0) * q_op;
    if (q_bm == 19) q_a = clamp(q_src.a + q_eb, 0.0, 1.0);
    if (q_bm == 20) q_a = clamp(q_src.a - q_eb, 0.0, 1.0);
    if (q_bm == 21) q_a = clamp(q_src.a * q_eb, 0.0, 1.0);
    if (q_bm == 22) q_a = q_eb;
    if (q_bm == 23) q_a = clamp(q_eff.a * q_op, 0.0, 1.0);
    return fx_out(vec4(q_col, q_a));
}
"""
OWNB_SHAPE_OPTS = ["Round", "5 Blades", "6 Blades", "8 Blades", "Square",
                   "Triangle"]
OWNB_CHANNEL_OPTS = ["Luminance", "Red", "Green", "Blue", "Alpha"]
OWNB_VIEW_OPTS = ["Result", "Depth", "Circle of Confusion",
                  "Foreground / Background"]
OWNB_OUTSIDE_OPTS = ["Border (Extend)", "Mirrored", "Repeated"]
OWNB_BASE = r"""
float ownb_channel(vec4 q_c, float q_ch) {
    int q_i = int(floor(q_ch + 0.5));
    if (q_i == 1) return q_c.r;
    if (q_i == 2) return q_c.g;
    if (q_i == 3) return q_c.b;
    if (q_i == 4) return q_c.a;
    return fx_luma(fx_straight(q_c).rgb);
}
float ownb_outside_axis(float q_v, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 2) return fract(q_v);
    if (q_m == 1) {
        float q_w = mod(q_v, 2.0);
        return mix(q_w, 2.0 - q_w, step(1.0, q_w));
    }
    return clamp(q_v, 0.0, 1.0);
}
vec2 ownb_outside_uv2(vec2 q_uv, float q_mx, float q_my,
                      vec2 q_l0, vec2 q_l1) {
    vec2 q_span = q_l1 - q_l0;
    vec2 q_luv = q_l0 + q_uv * q_span;
    q_luv = vec2(ownb_outside_axis(q_luv.x, q_mx),
                 ownb_outside_axis(q_luv.y, q_my));
    return (q_luv - q_l0) / q_span;
}
vec4 ownb_to_work(vec4 q_c) {
    if (gammaCorrection > 0.5) return q_c;
    vec4 q_s = fx_straight(q_c);
    return vec4(fx_srgb(q_s.rgb) * q_s.a, q_s.a);
}
vec4 ownb_from_work(vec4 q_c) {
    if (gammaCorrection > 0.5) return q_c;
    vec4 q_s = fx_straight(q_c);
    return vec4(fx_lin(q_s.rgb) * q_s.a, q_s.a);
}
"""
OWNB_TAP = r"""
vec4 ownb_tap_colour(vec4 q_c, float q_rn, out float q_e) {
    vec4 q_s = fx_straight(ownb_to_work(q_c));
    float q_l = fx_luma(q_s.rgb);
    float q_hi = smoothstep(highlightThreshold * 0.01, 1.0, q_l);
    q_e = 1.0 + (highlightBoost * 0.01) * q_hi * q_hi;
    vec3 q_rgb = q_s.rgb * q_e;
    q_rgb = own_sat(q_rgb, mix(1.0, highlightSaturation * 0.01,
                               clamp(q_e - 1.0, 0.0, 1.0)));
    float q_ch = chromaticFringe * 0.01;
    q_rgb *= vec3(1.0 + q_ch * (q_rn - 0.5), 1.0,
                  1.0 - q_ch * (q_rn - 0.5));
    return vec4(max(q_rgb, vec3(0.0)) * q_s.a, q_s.a);
}
"""
OWNB_DEPTH = r"""
float ownb_shape_depth(float q_v) {
    q_v = pow(clamp(q_v, 0.0, 1.0), max(depthGamma, 0.05));
    if (invertDepth > 0.5) q_v = 1.0 - q_v;
    return clamp((q_v - 0.5) * (depthContrast * 0.01) + 0.5
                 + depthOffset * 0.01, 0.0, 1.0);
}
float ownb_depth_layer(vec2 q_uv) {
    return ownb_shape_depth(ownb_channel(textureLod(depthLayer, q_uv, 0.0),
                                         depthChannel));
}
float ownb_depth_lum(vec2 q_uv) {
    vec4 q_s = fx_straight(fx_src(q_uv));
    return ownb_shape_depth(fx_luma(q_s.rgb) * q_s.a);
}
// Signed defocus in [-1, 1]: positive = foreground (nearer than focal
// plane), negative = background. Magnitude 1 = full iris size.
float ownb_defocus_from_depth(float q_depth, float q_focal) {
    float q_diff = q_depth - q_focal;
    float q_scale = max(depthScale * 0.01, 0.01);
    float q_dead = focusDepthRange * 0.005 * q_scale;
    float q_t = clamp((abs(q_diff) * q_scale - q_dead)
                      / max(1.0 - q_dead, 0.05), 0.0, 1.0);
    return sign(q_diff) * q_t;
}
float ownb_coc(float q_u) {
    float q_bal = q_u > 0.0 ? foregroundBlur : backgroundBlur;
    return irisRadius * pow(clamp(abs(q_u), 0.0, 1.0), max(cocCurve, 0.05))
         * (q_bal * 0.01);
}
"""
OWNB_GATHER = r"""
float ownb_defocus_soft(vec2 q_uv) {
    float q_u = ownb_defocus(q_uv);
    if (depthSoftness < 0.5) return q_u;
    q_u += ownb_defocus(q_uv + fx_uv(vec2(depthSoftness, 0.0)));
    q_u += ownb_defocus(q_uv - fx_uv(vec2(depthSoftness, 0.0)));
    q_u += ownb_defocus(q_uv + fx_uv(vec2(0.0, depthSoftness)));
    q_u += ownb_defocus(q_uv - fx_uv(vec2(0.0, depthSoftness)));
    return q_u / 5.0;
}
float ownb_shape_area(float q_shape) {
    int q_s = int(floor(q_shape + 0.5));
    if (q_s == 1) return 0.76;
    if (q_s == 2) return 0.83;
    if (q_s == 3) return 0.90;
    if (q_s == 4) return 0.64;
    if (q_s == 5) return 0.41;
    return 1.0;
}
vec4 ownb_gather(vec2 q_uv, int q_taps, float q_u0) {
    vec4 q_centre = fx_src(q_uv);
    if (irisRadius < 0.5) return q_centre;
    float q_coc0 = ownb_coc(q_u0);
    float q_bal_max = max(foregroundBlur, backgroundBlur) * 0.01;
    float q_rmax = max(irisRadius * q_bal_max, 0.001);
    float q_aspect = max(apertureAspect * 0.01, 0.05);
    float q_area = ownb_shape_area(irisShape);
    vec4 q_bg_acc = vec4(0.0);
    float q_bg_w = 0.0;
    vec4 q_fg_acc = vec4(0.0);
    float q_fg_w = 0.0;
    float q_fg_cov = 0.0;
    float q_rot_j = fx_hash1(seed) * 6.2831853;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_rot_j;
        float q_rr = sqrt(q_t);
        vec2 q_p = vec2(cos(q_ang), sin(q_ang)) * q_rr;
        float q_dist = q_rr * q_rmax;
        vec2 q_off = vec2(q_p.x * q_aspect, q_p.y) * q_rmax;
        vec2 q_tuv = q_uv + fx_uv(q_off);
        float q_ut = ownb_defocus(q_tuv);
        float q_ct = ownb_coc(q_ut);
        float q_shape_r = own_aperture_r(q_ang, irisShape, -irisRotation);
        float q_accept = q_ct * q_shape_r;
        float q_a = clamp((q_accept - q_dist) / max(edgeSoftness, 0.75)
                          + 0.5, 0.0, 1.0);
        if (q_a <= 0.001) continue;
        float q_e;
        vec4 q_tc = ownb_tap_colour(fx_src(q_tuv), q_rr, q_e);
        float q_q = clamp(q_dist / max(q_accept, 0.001), 0.0, 1.0);
        float q_rim = 1.0 + (bokehEdgeBright * 0.01)
                          * smoothstep(0.72, 1.0, q_q);
        float q_onion = 1.0 + (onionRing * 0.01) * 0.4 * sin(q_q * 30.0)
                            * smoothstep(0.15, 0.9, q_q);
        float q_w = q_a * q_rim * q_onion;
        float q_dw = q_w * (1.0 + (q_e - 1.0) * 0.45);
        if (q_ut > 0.02) {
            // Foreground layer: only taps blurred enough to spread count;
            // near-sharp foreground is handled by the centre gate below.
            float q_act = smoothstep(1.2, 3.5, q_ct);
            q_fg_acc += q_tc * (q_w * q_act);
            q_fg_w += q_dw * q_act;
            float q_frac = clamp((q_ct / q_rmax) * (q_ct / q_rmax) * q_area,
                                 0.006, 1.0);
            q_fg_cov += q_a * q_act / (float(q_taps) * q_frac);
        } else {
            q_bg_acc += q_tc * q_w;
            q_bg_w += q_dw;
        }
    }
    vec4 q_centre_work = ownb_to_work(q_centre);
    vec4 q_bg = q_bg_w > 0.0001 ? q_bg_acc / q_bg_w : q_centre_work;
    vec4 q_fg = q_fg_w > 0.0001 ? q_fg_acc / q_fg_w : q_centre_work;
    if (q_u0 > 0.02) {
        // Sparse foreground taps: trust the centre colour more.
        q_fg = mix(q_centre_work, q_fg, clamp(q_fg_w * 2.5, 0.0, 1.0));
    }
    float q_cov = clamp(q_fg_cov * (foregroundPriority * 0.01), 0.0, 1.0);
    if (q_u0 > 0.02) {
        float q_floor = smoothstep(1.5, 7.0, q_coc0) * 0.92
                      * clamp(foregroundPriority * 0.01, 0.0, 1.2);
        q_cov = clamp(max(q_cov, q_floor), 0.0, 1.0);
    }
    vec4 q_gathered = mix(q_bg, q_fg, q_cov);
    float q_gate = smoothstep(0.35, max(2.2, irisRadius * 0.14), q_coc0);
    if (q_u0 <= 0.02) {
        // A foreground disc may cover a sharp background pixel.
        q_gate = max(q_gate, q_cov);
    }
    return ownb_from_work(mix(q_centre_work, q_gathered, q_gate));
}
"""
OWNB_BOX = r"""
float ownb_radius_mult(vec2 q_uv) {
    float q_m = 1.0;
    if (offsetLayer_connected) {
        float q_v = ownb_channel(textureLod(offsetLayer, q_uv, 0.0),
                                 offsetChannel);
        float q_compound = clamp(abs(q_v - offsetFocus * 0.01) * 2.0,
                                 0.0, 1.0);
        q_m *= mix(1.0, q_compound, offsetAmount * 0.01);
    }
    if (maskLayer_connected) {
        float q_v = ownb_channel(textureLod(maskLayer, q_uv, 0.0),
                                 maskChannel);
        q_m *= mix(1.0, clamp(q_v, 0.0, 1.0), maskAmount * 0.01);
    }
    return q_m;
}
vec4 ownb_box_axis(sampler2D q_s, vec2 q_uv, vec2 q_dir, float q_radius,
                   int q_taps, float q_grad_sign) {
    float q_h = max(q_radius, 0.0) + 0.5;
    float q_stride = (2.0 * q_h) / float(q_taps);
    vec2 q_l0 = aurea_layer_uv(vec2(0.0));
    vec2 q_l1 = aurea_layer_uv(vec2(1.0));
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_x = (float(q_i) - (float(q_taps) - 1.0) * 0.5) * q_stride;
        // Exact overlap of this tap's cell with the box kernel support:
        // fractional radii get sub-pixel edge weights, no popping.
        float q_w = clamp(min(q_x + q_stride * 0.5, q_h)
                          - max(q_x - q_stride * 0.5, -q_h),
                          0.0, q_stride) / max(q_stride, 1e-5);
        float q_tent = max(1.0 - abs(q_x) / q_h, 0.0);
        q_tent = q_tent * q_tent * (3.0 - 2.0 * q_tent);
        q_w = mix(q_w, q_tent, kernelSoftness * 0.01);
        if (q_w <= 0.0001) continue;
        float q_jx = q_x + (fx_hash(vec2(float(q_i), seed)) - 0.5)
                         * q_stride * (tapJitter * 0.01);
        vec2 q_tuv = ownb_outside_uv2(q_uv + fx_uv(q_dir * q_jx),
                                      outsideX, outsideY, q_l0, q_l1);
        vec4 q_work = ownb_to_work(textureLod(q_s, q_tuv, 0.0));
        if (mode > 0.5) {
            vec4 q_st = fx_straight(q_work);
            vec3 q_hsv = fx_rgb2hsv(max(q_st.rgb, vec3(0.0)));
            float q_grad = q_grad_sign * clamp(q_x / q_h, -1.0, 1.0);
            q_hsv.x = fract(q_hsv.x + q_grad * (aberrativeSpread / 360.0)
                            * 0.5);
            q_hsv.y = clamp(q_hsv.y * (aberrativeSaturation * 0.01),
                            0.0, 1.0);
            q_work = vec4(fx_hsv2rgb(q_hsv) * q_st.a, q_st.a);
        }
        q_sum += q_work * q_w;
        q_wsum += q_w;
    }
    return ownb_from_work(q_sum / max(q_wsum, 1e-5));
}
"""
_OWNB_LENS_DEFOCUS = r"""
float ownb_depth_value(vec2 q_uv) {
    if (depthLayer_connected) return ownb_depth_layer(q_uv);
    int q_fb = int(floor(depthFallback + 0.5));
    if (q_fb == 1) {
        float q_d = length(fx_px(q_uv) - fx_px(focalPointPos));
        float q_maxd = max(length(aurea.region.zw) * 0.5, 1.0);
        return ownb_shape_depth(clamp(1.0 - q_d / q_maxd, 0.0, 1.0));
    }
    if (q_fb == 2) return ownb_shape_depth(fx_src(q_uv).a);
    if (q_fb == 3) return clamp(focalPoint * 0.01, 0.0, 1.0);
    return ownb_depth_lum(q_uv);
}
float ownb_focal() {
    float q_f = focalPoint * 0.01;
    if (focalFromPoint > 0.5) {
        q_f = depthLayer_connected ? ownb_depth_layer(focalPointPos)
                                   : ownb_depth_value(focalPointPos);
    }
    q_f += sin(aurea.time.x * breathingSpeed * 6.2831853)
         * (focusBreathing * 0.01) * 0.15;
    return clamp(q_f, 0.0, 1.0);
}
float ownb_defocus(vec2 q_uv) {
    return ownb_defocus_from_depth(ownb_depth_value(q_uv), ownb_focal());
}
"""
_OWNB_DOF_DEFOCUS = r"""
float ownb_defocus(vec2 q_uv) {
    int q_m = int(floor(depthSourceMode + 0.5));
    vec2 q_fp = fx_px(focusPoint) + vec2(
        cos(aurea.time.x * focusDriftSpeed * 6.2831853),
        sin(aurea.time.x * focusDriftSpeed * 5.213)) * focusDrift;
    if (q_m == 1 && depthLayer_connected) {
        return ownb_defocus_from_depth(ownb_depth_layer(q_uv),
                                       focalPoint * 0.01);
    }
    if (q_m == 2) {
        vec2 q_n = fx_dir(bandAngle
                          + aurea.time.x * bandAnimateSpeed * 0.0174533);
        float q_d = abs(dot(fx_px(q_uv) - q_fp, q_n));
        return -clamp((q_d - focusRangePx * 0.5)
                      / max(transitionWidth, 1.0), 0.0, 1.0);
    }
    if (q_m == 3) {
        return ownb_defocus_from_depth(ownb_depth_lum(q_uv),
                                       focalPoint * 0.01);
    }
    if (q_m == 4) {
        return ownb_defocus_from_depth(ownb_shape_depth(fx_src(q_uv).a),
                                       focalPoint * 0.01);
    }
    // Focus Point (radial), also the fallback when Depth Layer mode has
    // no layer connected yet.
    float q_d = length(fx_px(q_uv) - q_fp);
    return -clamp((q_d - focusRangePx) / max(transitionWidth, 1.0),
                  0.0, 1.0);
}
"""
_OWNB_OOF = r"""
vec4 ownb_oof(vec2 q_uv, int q_taps) {
    vec4 q_centre = fx_src(q_uv);
    float q_rad = radius * (1.0 + sin(aurea.time.x * focusPullSpeed
                                      * 6.2831853)
                            * (focusPullAmount * 0.01) * 0.45);
    if (q_rad < 0.5) return q_centre;
    // Background distortion: bend the whole gather along the alpha
    // gradient, strongest where the centre pixel is semi-transparent.
    float q_dr = max(distortionRadius, 1.0);
    vec2 q_grad = vec2(
        fx_src(q_uv + fx_uv(vec2(q_dr, 0.0))).a
            - fx_src(q_uv - fx_uv(vec2(q_dr, 0.0))).a,
        fx_src(q_uv + fx_uv(vec2(0.0, q_dr))).a
            - fx_src(q_uv - fx_uv(vec2(0.0, q_dr))).a);
    vec2 q_bend = fx_rot(q_grad, distortionAngle)
                * (backgroundDistortion * 0.01) * q_rad * 1.6
                * (1.0 - q_centre.a);
    float q_rot = irisRotation
                + aurea.time.x * apertureSpinSpeed * 0.0174533;
    vec2 q_l0 = aurea_layer_uv(vec2(0.0));
    vec2 q_l1 = aurea_layer_uv(vec2(1.0));
    vec2 q_span = q_l1 - q_l0;
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    float q_rot_j = fx_hash1(seed) * 6.2831853;
    float q_jitter = tapJitter * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_ang = float(q_i) * 2.39996323 + q_rot_j
                    + (fx_hash(vec2(float(q_i), seed + 3.0)) - 0.5)
                      * 0.35 * q_jitter;
        float q_rr = clamp(sqrt(q_t)
                           + (fx_hash(vec2(float(q_i), seed + 7.0)) - 0.5)
                             * 0.12 * q_jitter, 0.0, 1.0);
        float q_shape_r = own_aperture_r(q_ang, irisShape, -q_rot);
        vec2 q_p = vec2(cos(q_ang), sin(q_ang)) * (q_rr * q_shape_r);
        vec2 q_off = vec2(q_p.x * (apertureAspect * 0.01), q_p.y) * q_rad
                   + q_bend * (1.0 - q_rr * 0.35);
        vec2 q_tuv = q_uv + fx_uv(q_off);
        // Border growing: clamp the sample to the layer edge (extend edge
        // pixels) and fade its weight over the grow distance outside.
        vec2 q_luv = q_l0 + q_tuv * q_span;
        vec2 q_clamped = clamp(q_luv, vec2(0.0), vec2(1.0));
        vec2 q_out_px = (q_luv - q_clamped)
                      * (aurea.region.zw / max(abs(q_span), vec2(0.001)));
        float q_outside = length(q_out_px);
        float q_grow_w = borderGrow < 0.5
            ? (q_outside < 0.5 ? 1.0 : 0.0)
            : clamp(1.0 - q_outside / borderGrow, 0.0, 1.0);
        if (q_grow_w <= 0.001) continue;
        vec2 q_suv = (q_clamped - q_l0) / q_span;
        vec4 q_c = fx_src(q_suv);
        q_c.rgb = min(q_c.rgb, vec3(highlightClamp * max(q_c.a, 0.001)));
        float q_e;
        vec4 q_tc = ownb_tap_colour(q_c, q_rr, q_e);
        float q_bc = (borderColourAmount * 0.01)
                   * clamp(q_outside / max(borderGrow, 1.0), 0.0, 1.0);
        if (q_bc > 0.001) {
            vec4 q_border = ownb_to_work(vec4(borderColour.rgb
                                              * borderColour.a,
                                              borderColour.a));
            q_tc = mix(q_tc, q_border, q_bc);
        }
        float q_w = q_grow_w;
        q_w *= 1.0 + (bokehEdgeBright * 0.01) * smoothstep(0.72, 1.0, q_rr);
        q_w *= 1.0 + (onionRing * 0.01) * 0.4 * sin(q_rr * 30.0)
                   * smoothstep(0.15, 0.9, q_rr);
        q_w *= 1.0 - (apertureEdgeSoftness * 0.01)
                   * smoothstep(0.78, 1.0, q_rr);
        if (apertureLayer_connected) {
            vec2 q_auv = clamp(fx_rot(q_p, -q_rot) * 0.5 + 0.5,
                               vec2(0.0), vec2(1.0));
            float q_av = fx_luma(textureLod(apertureLayer, q_auv, 0.0).rgb);
            q_w *= mix(1.0, q_av * 1.6, apertureImageAmount * 0.01);
        }
        q_sum += q_tc * q_w;
        q_wsum += q_w * (1.0 + (q_e - 1.0) * 0.45);
    }
    if (q_wsum < 0.0001) return q_centre;
    return ownb_from_work(q_sum / q_wsum);
}
"""
OWNG_PLANE = r"""
mat3 owng_rot(float q_ox, float q_oy, float q_oz) {
    float q_cx = cos(q_ox); float q_sx = sin(q_ox);
    float q_cy = cos(q_oy); float q_sy = sin(q_oy);
    float q_cz = cos(q_oz); float q_sz = sin(q_oz);
    mat3 q_rx = mat3(1.0, 0.0, 0.0,  0.0, q_cx, q_sx,  0.0, -q_sx, q_cx);
    mat3 q_ry = mat3(q_cy, 0.0, -q_sy,  0.0, 1.0, 0.0,  q_sy, 0.0, q_cy);
    mat3 q_rz = mat3(q_cz, q_sz, 0.0,  -q_sz, q_cz, 0.0,  0.0, 0.0, 1.0);
    return q_rz * q_ry * q_rx;
}
bool owng_plane(vec2 q_uv, vec2 q_origin, mat3 q_r, float q_dist,
                float q_focal, out vec2 q_local, out float q_t) {
    float q_asp = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 q_s = vec2((q_uv.x - q_origin.x) * q_asp, -(q_uv.y - q_origin.y));
    vec3 q_d = normalize(vec3(q_s, max(q_focal, 0.05)));
    vec3 q_n = q_r * vec3(0.0, 0.0, -1.0);
    vec3 q_c = vec3(0.0, 0.0, q_dist);
    float q_den = dot(q_d, q_n);
    q_local = vec2(0.0); q_t = 1e5;
    if (q_den > -1e-4) return false;
    q_t = dot(q_c, q_n) / q_den;
    if (q_t <= 0.0 || q_t > 80.0) return false;
    vec3 q_hit = q_d * q_t;
    q_local = (transpose(q_r) * (q_hit - q_c)).xy;
    return true;
}
vec2 owng_shear(vec2 q_p, float q_axis, float q_k) {
    vec2 q_a = vec2(cos(q_axis), sin(q_axis));
    vec2 q_perp = vec2(-q_a.y, q_a.x);
    return q_p + q_a * dot(q_perp, q_p) * q_k;
}
// Outside assume per axis: 0 border (clamp, report overshoot),
// 1 mirrored, 2 repeated.
float owng_assume(float q_v, float q_mode, out float q_out) {
    int q_m = int(floor(q_mode + 0.5));
    q_out = 0.0;
    if (q_m == 2) return fract(q_v);
    if (q_m == 1) {
        float q_w = mod(q_v, 2.0);
        return mix(q_w, 2.0 - q_w, step(1.0, q_w));
    }
    q_out = max(max(-q_v, q_v - 1.0), 0.0);
    return clamp(q_v, 0.001, 0.999);
}
float owng_fog(float q_t, float q_dist, float q_amount, float q_curve) {
    float q_f = 1.0 - exp(-max(q_t - q_dist, 0.0) * q_amount * 0.014);
    return clamp(pow(clamp(q_f, 0.0, 1.0), max(q_curve, 0.05)), 0.0, 1.0);
}
vec4 owng_bias(vec4 q_c, vec4 q_chan, float q_hue, float q_sat,
               float q_light) {
    vec3 q_rgb = max(q_c.rgb, vec3(0.0));
    if (colorBiasEnable > 0.5
        && (abs(q_hue) > 0.0001 || abs(q_sat) > 0.5
            || abs(q_light) > 0.5)) {
        vec3 q_hsv = fx_rgb2hsv(q_rgb);
        q_hsv.x = fract(q_hsv.x + q_hue / 6.2831853);
        q_hsv.y = clamp(q_hsv.y * (1.0 + q_sat * 0.01), 0.0, 1.0);
        q_hsv.z = max(q_hsv.z * (1.0 + q_light * 0.01), 0.0);
        q_rgb = fx_hsv2rgb(q_hsv);
    }
    vec4 q_ch = channelEnable > 0.5 ? q_chan : vec4(1.0);
    return vec4(q_rgb * q_ch.rgb, clamp(q_c.a * q_ch.a, 0.0, 1.0));
}
vec4 owng_unpremult(vec4 q_c) {
    return vec4(q_c.rgb / max(q_c.a, 1e-4), clamp(q_c.a, 0.0, 1.0));
}
"""

# ---- common pro section (appended to every effect) -----------------------
# Colour grade, secondary bloom, grain, vignette, pulse animation and a
# master blend/mix against the original layer. Defaults are neutral, so
# each effect's own default look is unchanged; presets use the section.
COMMON_PARAMS = [
    F("gradeBrightness", "Grade: Brightness (%)", 100, 0, 200),
    F("gradeContrast", "Grade: Contrast (%)", 100, 0, 200),
    F("gradeSaturation", "Grade: Saturation (%)", 100, 0, 200),
    A("gradeHue", "Grade: Hue Shift"),
    F("gradeGamma", "Grade: Gamma", 1.0, 0.2, 3),
    F("gradeTemperature", "Grade: Temperature (%)", 0, -100, 100),
    F("gradeTint", "Grade: Tint G-M (%)", 0, -100, 100),
    F("bloomAmount", "Finish Bloom (%)", 0, 0, 200),
    F("bloomRadius", "Finish Bloom Radius (px)", 36, 0, 200),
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


# ---- v3 pass: complete original sets + functional extensions -------------
# Original controls first in manual order (Flair v1.1 manual / Lenscare
# pages, see docs/research/frischluft.md), then completion params (Selection
# hue/saturation + enable + alternative layer, Color Bias / Channel Control
# enables, full Blend list, Show selected-footage), then extension sections
# behind visible_if toggles. Extension GLSL is a post pipeline wrapped
# around the existing finish; neutral defaults keep the promo look.
def _vis(param, toggle):
    param = dict(param)
    param["visible_if"] = {"param": toggle, "equals": True}
    return param


# Existing ids that are original controls, in manual order per effect.
ORIGINAL_ORDER = {
    "fl-glow": ["showMode", "radius", "amount", "gamma", "aspect",
                "aspectAngle", "glowMode", "blendMode", "selStart", "selEnd",
                "selClimax", "selSoften", "selOffset", "biasHue", "biasSat",
                "biasLight", "chanR", "chanG", "chanB", "chanA"],
    "flair": ["showMode", "blendMode", "biasHue", "biasSat", "biasLight",
              "chanR", "chanG", "chanB", "chanA"],
    "lenscare": ["depthLayer", "focalPoint", "focalFromPoint",
                 "focalPointPos", "irisRadius", "irisShape", "irisRotation",
                 "highlightBoost", "highlightThreshold", "gammaCorrection"],
    "depth-of-field": ["depthLayer", "focalPoint", "irisRadius", "irisShape",
                       "irisRotation", "highlightBoost",
                       "highlightThreshold", "gammaCorrection"],
    "amiga-rules": ["sourceLayer", "origin", "orientation", "plane", "zAxis",
                    "size", "repeatX", "repeatY", "originOffsetX",
                    "originOffsetY", "rotationOffsetX", "rotationOffsetY",
                    "aspect", "shearAxis", "shearStrength", "distanceFalloff",
                    "falloffCurve", "outsideX", "outsideY", "outsideColor",
                    "outsideAlpha", "antialias"],
    "box-blur": ["radius", "aspect", "gammaCorrection", "outsideX",
                 "outsideY", "mode", "invertGradientX", "invertGradientY",
                 "offsetLayer", "offsetChannel", "offsetFocus"],
    "glas-sphere": ["origin", "direction", "radiusX", "radiusY",
                    "refraction", "antialias", "outsideAssume",
                    "outsideColor", "refractionLayer", "lightDirection",
                    "lightInclination", "lightColor", "diffuse", "specular",
                    "glossiness", "backLight", "fresnel", "fresnelCurve",
                    "materialColor", "colorFresnel", "colorFresnelCurve",
                    "transparency", "transparencyFresnel",
                    "transparencyCurve"],
    "mosaic-plane": ["origin", "orientation", "plane", "zAxis", "resolution",
                     "originOffsetX", "originOffsetY", "rotationOffsetX",
                     "rotationOffsetY", "aspect", "shearAxis",
                     "shearStrength", "antialias", "offsetLayer",
                     "offsetAlter", "offsetScale"],
    "highlight": ["showMode", "radius", "amount", "gamma", "streakCount",
                  "streakAngle", "blendMode", "selStart", "selEnd",
                  "selClimax", "selSoften", "selOffset", "biasHue",
                  "biasSat", "biasLight", "chanR", "chanG", "chanB",
                  "chanA"],
    "radical-blur": ["showMode", "origin", "intensity", "strength", "start",
                     "holdoutRadius", "contrast", "gamma", "gammaCorrection",
                     "mode", "invertGradient", "blendMode", "lowColor",
                     "highColor", "colorBalance", "transparencySelection"],
    "volumetrics": ["showMode", "origin", "intensity", "rayLength", "radius",
                    "contrast", "gamma", "mode", "blendMode", "lowColor",
                    "highColor", "balance", "transStart", "transEnd",
                    "transClimax", "transSoften", "biasHue", "biasSat",
                    "biasLight", "chanR", "chanG", "chanB", "chanA"],
    "out-of-focus": ["radius", "irisShape", "irisRotation", "apertureLayer",
                     "highlightBoost", "highlightThreshold",
                     "gammaCorrection", "backgroundDistortion", "borderGrow"],
}
# Manual labels for original ids (aeLabel in the AEP mapping).
AE_LABELS = {
    "showMode": "Show", "blendMode": "Blend", "radius": "radius",
    "amount": "amount", "gamma": "gamma", "aspect": "aspect",
    "aspectAngle": "aspect angle", "glowMode": "mode",
    "selStart": "lightness start", "selEnd": "lightness end",
    "selClimax": "lightness climax", "selSoften": "lightness soften",
    "selOffset": "lightness offset", "biasHue": "hue",
    "biasSat": "saturation", "biasLight": "lightness",
    "chanR": "red", "chanG": "green", "chanB": "blue", "chanA": "alpha",
    "depthLayer": "depth layer", "focalPoint": "focal point",
    "focalFromPoint": "select depth", "irisRadius": "radius",
    "irisShape": "iris shape", "irisRotation": "iris rotation",
    "highlightBoost": "highlight boost",
    "highlightThreshold": "highlight threshold",
    "gammaCorrection": "gamma correction", "sourceLayer": "source layer",
    "origin": "origin", "orientation": "orientation", "plane": "plane",
    "zAxis": "z-axis", "size": "size", "repeatX": "repeat x",
    "repeatY": "repeat y", "originOffsetX": "origin offset x",
    "originOffsetY": "origin offset y",
    "rotationOffsetX": "rotation offset x",
    "rotationOffsetY": "rotation offset y", "shearAxis": "shear axis",
    "shearStrength": "shear strength",
    "distanceFalloff": "distance falloff", "falloffCurve": "falloff curve",
    "outsideX": "outside X assume", "outsideY": "outside Y assume",
    "outsideColor": "outside color", "outsideAlpha": "outside color alpha",
    "antialias": "antialias", "mode": "mode",
    "invertGradientX": "invert gradient X",
    "invertGradientY": "invert gradient Y", "offsetLayer": "offset layer",
    "offsetChannel": "offset channel", "offsetFocus": "focus",
    "direction": "direction", "radiusX": "radius x", "radiusY": "radius y",
    "refraction": "refraction", "outsideAssume": "outside assume",
    "refractionLayer": "refraction layer",
    "lightDirection": "light direction",
    "lightInclination": "light inclination", "lightColor": "light color",
    "diffuse": "diffuse", "specular": "specular",
    "glossiness": "glossiness", "backLight": "back light",
    "fresnel": "fresnel", "fresnelCurve": "fresnel curve",
    "materialColor": "material color", "colorFresnel": "color fresnel",
    "colorFresnelCurve": "color fresnel curve",
    "transparency": "transparency",
    "transparencyFresnel": "transparency fresnel",
    "transparencyCurve": "transparency curve", "resolution": "resolution",
    "offsetAlter": "alter", "offsetScale": "offset scale",
    "streakCount": "streak count", "streakAngle": "angle",
    "intensity": "intensity", "strength": "strength", "start": "start",
    "holdoutRadius": "holdout radius", "contrast": "contrast",
    "invertGradient": "invert gradient", "lowColor": "low color",
    "highColor": "high color", "colorBalance": "color balance",
    "balance": "balance", "rayLength": "ray length",
    "transStart": "lightness start", "transEnd": "lightness end",
    "transClimax": "lightness climax", "transSoften": "lightness soften",
    "apertureLayer": "custom aperture",
    "backgroundDistortion": "background distortion",
    "borderGrow": "border growing",
    "selEnable": "enable", "altSelLayer": "alternative selection layer",
    "selHueStart": "hue start", "selHueEnd": "hue end",
    "selHueClimax": "hue climax", "selHueSoften": "hue soften",
    "selHueOffset": "hue offset", "selSatStart": "saturation start",
    "selSatEnd": "saturation end", "selSatClimax": "saturation climax",
    "selSatSoften": "saturation soften", "selSatOffset": "saturation offset",
    "biasEnable": "enable", "chanEnable": "enable",
    "colorBiasEnable": "enable", "channelEnable": "enable",
    "transOffset": "lightness offset",
    "selectionClimax": "lightness climax",
    "selectionOffset": "lightness offset",
}
RELABEL = {
    "blendMode": "Blend", "amount": None,  # per-slug below
    "selStart": "Selection: lightness start (%)",
    "selEnd": "Selection: lightness end (%)",
    "selClimax": "Selection: lightness climax (%)",
    "selSoften": "Selection: lightness soften (%)",
    "selOffset": "Selection: lightness offset (%)",
    "biasHue": "Color Bias: hue (deg)",
    "biasSat": "Color Bias: saturation (%)",
    "biasLight": "Color Bias: lightness (%)",
    "chanR": "Channel Control: red (%)",
    "chanG": "Channel Control: green (%)",
    "chanB": "Channel Control: blue (%)",
    "chanA": "Channel Control: alpha (%)",
    "transStart": "Transparency Selection: lightness start (%)",
    "transEnd": "Transparency Selection: lightness end (%)",
    "transClimax": "Transparency Selection: lightness climax (%)",
    "transSoften": "Transparency Selection: lightness soften (%)",
    "irisRadius": "Radius (Iris, px)",
    "focalPoint": "Focal Point (Depth Grey %)",
    "outsideX": "outside X assume", "outsideY": "outside Y assume",
    "outsideColor": "outside color", "outsideAlpha": "outside color alpha (%)",
    "antialias": "antialias (%)",
}
_OWNL = {"fl-glow", "flair", "highlight", "volumetrics"}
_OWNG = {"amiga-rules", "glas-sphere", "mosaic-plane", "radical-blur"}
_LENS = {"lenscare", "depth-of-field", "out-of-focus"}


def _selection_params(slug):
    """Flair Selection completion: enable, alternative layer, hue and
    saturation windows. Gated by the enable toggle in the UI; defaults are
    full-range so the promo look is unchanged."""
    t = "selEnable"
    ps = [B("selEnable", "Selection: enable", True),
          L("altSelLayer", "Selection: alternative selection layer")]
    for pre, name, climax in (("selHue", "hue", 50), ("selSat", "saturation", 50)):
        ps += [_vis(F(pre + "Start", f"Selection: {name} start (%)", 0, 0, 100), t),
               _vis(F(pre + "End", f"Selection: {name} end (%)", 100, 0, 100), t),
               _vis(F(pre + "Climax", f"Selection: {name} climax (%)", climax, 0, 100), t),
               _vis(F(pre + "Soften", f"Selection: {name} soften (%)", 0, 0, 100), t),
               _vis(F(pre + "Offset", f"Selection: {name} offset (%)", 0, -50, 50), t)]
    return ps


def _completion_params(slug):
    ps = _selection_params(slug)
    if slug in _OWNL:
        ps += [B("biasEnable", "Color Bias: enable", True),
               B("chanEnable", "Channel Control: enable", True)]
    elif slug in _OWNG:
        ps += [B("colorBiasEnable", "Color Bias: enable", True),
               B("channelEnable", "Channel Control: enable", True)]
    elif slug == "box-blur":
        ps += [B("channelEnable", "Channel Control: enable", True)]
    elif slug in _LENS:
        # No Color Bias / Channel Control in Lenscare; added as a
        # Flair-style finishing section, applied in the post pipeline.
        ps += [B("biasEnable", "Color Bias: enable", True),
               F("biasHue", "Color Bias: hue (deg)", 0, -180, 180),
               F("biasSat", "Color Bias: saturation (%)", 100, 0, 300),
               F("biasLight", "Color Bias: lightness (%)", 100, 0, 300),
               B("chanEnable", "Channel Control: enable", True),
               F("chanR", "Channel Control: red (%)", 100, 0, 300),
               F("chanG", "Channel Control: green (%)", 100, 0, 300),
               F("chanB", "Channel Control: blue (%)", 100, 0, 300),
               F("chanA", "Channel Control: alpha (%)", 100, 0, 300)]
    if slug == "volumetrics":
        ps += [_vis(F("transOffset",
                      "Transparency Selection: lightness offset (%)",
                      0, -50, 50), "selEnable")]
    if slug == "radical-blur":
        ps += [F("selectionClimax", "Selection: lightness climax (%)",
                 50, 0, 100),
               F("selectionOffset", "Selection: lightness offset (%)",
                 0, -50, 50)]
    return ps


def _extension_params():
    ps = []
    t = "v3ShowMatte"
    ps += [B(t, "Matte / Background: Show Section"),
           L("v3Matte", "Matte Layer"),
           _vis(E("v3MatteUse", "Matte: Use",
                  ["Luminance", "Alpha", "Red", "Green", "Blue"], 0), t),
           _vis(B("v3MatteInvert", "Matte: Invert"), t),
           _vis(F("v3MatteOpacity", "Matte: Opacity (%)", 100, 0, 100), t),
           _vis(F("v3MatteFeather", "Matte: Feather (px)", 0, 0, 100), t),
           _vis(F("v3MatteChoke", "Matte: Choke (px)", 0, -50, 50), t),
           L("v3Background", "Background Layer"),
           _vis(F("v3BgBrightness", "Background Brightness (%)", 100, 0, 400), t),
           _vis(F("v3BgOpacity", "Background Opacity (%)", 100, 0, 100), t),
           _vis(E("v3BgBlend", "Background Blend",
                  ["Under Result", "Over Result", "Screen", "Add"], 0), t)]
    t = "v3ShowColor"
    ps += [B(t, "Color: Show Section"),
           _vis(F("v3BlackPoint", "Color: Black Point", 0, -0.5, 0.5), t),
           _vis(F("v3WhitePoint", "Color: White Point", 1, 0.5, 2), t),
           _vis(F("v3LiftR", "Color: Lift Red", 0, -0.5, 0.5), t),
           _vis(F("v3LiftG", "Color: Lift Green", 0, -0.5, 0.5), t),
           _vis(F("v3LiftB", "Color: Lift Blue", 0, -0.5, 0.5), t),
           _vis(F("v3GainR", "Color: Gain Red (%)", 100, 0, 400), t),
           _vis(F("v3GainG", "Color: Gain Green (%)", 100, 0, 400), t),
           _vis(F("v3GainB", "Color: Gain Blue (%)", 100, 0, 400), t),
           _vis(F("v3GammaR", "Color: Gamma Red", 1, 0.1, 4), t),
           _vis(F("v3GammaG", "Color: Gamma Green", 1, 0.1, 4), t),
           _vis(F("v3GammaB", "Color: Gamma Blue", 1, 0.1, 4), t),
           _vis(F("v3Vibrance", "Color: Vibrance (%)", 0, -100, 200), t),
           _vis(C("v3ShadowTint", "Color: Shadow Tint", "#000000"), t),
           _vis(F("v3ShadowTintAmt", "Color: Shadow Tint Amount (%)", 0, 0, 100), t),
           _vis(C("v3HighTint", "Color: Highlight Tint", "#FFFFFF"), t),
           _vis(F("v3HighTintAmt", "Color: Highlight Tint Amount (%)", 0, 0, 100), t),
           _vis(F("v3MidContrast", "Color: Midtone Contrast (%)", 100, 0, 300), t),
           _vis(F("v3SoftClip", "Color: Soft Clip Knee (%)", 0, 0, 100), t)]
    t = "v3ShowOptics"
    ps += [B(t, "Optics / Detail: Show Section"),
           _vis(F("v3Sharpen", "Detail: Sharpen Amount (%)", 0, 0, 300), t),
           _vis(F("v3SharpenRadius", "Detail: Sharpen Radius (px)", 1, 0.25, 16), t),
           _vis(F("v3Clarity", "Detail: Clarity (%)", 0, -100, 200), t),
           _vis(F("v3Texture", "Detail: Texture Amount (%)", 0, -100, 200), t),
           _vis(F("v3EdgeDarken", "Detail: Edge Darken (%)", 0, 0, 100), t),
           _vis(F("v3EdgeLighten", "Detail: Edge Lighten (%)", 0, 0, 100), t),
           _vis(F("v3GlowAmt", "Extra Glow: Amount (%)", 0, 0, 300), t),
           _vis(F("v3GlowThr", "Extra Glow: Threshold (%)", 70, 0, 200), t),
           _vis(F("v3GlowRadius", "Extra Glow: Radius (px)", 24, 1, 256), t),
           _vis(C("v3GlowTint", "Extra Glow: Tint", "#FFFFFF"), t),
           _vis(F("v3Halation", "Optics: Halation (%)", 0, 0, 200), t),
           _vis(F("v3ChromaFringe", "Optics: Chromatic Fringe (px)", 0, 0, 32), t),
           _vis(A("v3ChromaAngle", "Optics: Fringe Angle"), t),
           _vis(F("v3ChromaFalloff", "Optics: Fringe Falloff", 1, 0, 3), t)]
    t = "v3ShowAnim"
    ps += [B(t, "Texture / Animation: Show Section"),
           _vis(F("v3GrainAmt", "Texture: Grain Amount (%)", 0, 0, 100), t),
           _vis(F("v3GrainSize", "Texture: Grain Size (px)", 1, 0.25, 8), t),
           _vis(F("v3GrainColor", "Texture: Grain Colour (%)", 0, 0, 100), t),
           _vis(I("v3Seed", "Texture: Seed", 1, 0, 999), t),
           _vis(F("v3Flicker", "Animation: Flicker (%)", 0, 0, 100), t),
           _vis(F("v3FlickerSpeed", "Animation: Flicker Speed (Hz)", 8, 0.1, 60), t),
           _vis(F("v3Pulse", "Animation: Pulse Amount (%)", 0, 0, 100), t),
           _vis(F("v3PulseSpeed", "Animation: Pulse Speed (Hz)", 1, 0.01, 10), t),
           _vis(F("v3PulsePhase", "Animation: Pulse Phase (deg)", 0, -360, 360), t),
           _vis(F("v3EvoPhase", "Animation: Evolution Phase", 0, 0, 100), t),
           _vis(F("v3EvoSpeed", "Animation: Evolution Speed (x)", 1, -4, 4), t)]
    t = "v3ShowAlpha"
    ps += [B(t, "Alpha / Output: Show Section"),
           _vis(F("v3AlphaGain", "Alpha: Gain (%)", 100, 0, 400), t),
           _vis(F("v3AlphaGamma", "Alpha: Gamma", 1, 0.1, 4), t),
           _vis(F("v3AlphaChoke", "Alpha: Choke (px)", 0, -32, 32), t),
           _vis(F("v3PremultFix", "Alpha: Premultiply Fix (%)", 0, 0, 100), t),
           _vis(E("v3BlendMode", "Blend: Mode", FLAIR_BLEND_OPTS, 2), t),
           _vis(F("v3Mix", "Blend: Mix With Source (%)", 100, 0, 100), t),
           _vis(F("v3Opacity", "Blend: Opacity (%)", 100, 0, 100), t),
           _vis(F("v3Exposure", "Output: Exposure (stops)", 0, -4, 4), t),
           _vis(I("v3Posterize", "Output: Posterize Levels", 0, 0, 64), t),
           _vis(F("v3Dither", "Output: Dither Amount (%)", 0, 0, 100), t),
           _vis(E("v3Compare", "Output: Compare",
                  ["Off", "Side By Side", "Wipe"], 0), t),
           _vis(F("v3ComparePos", "Output: Compare Position (%)", 50, 0, 100), t)]
    return ps


# Post pipeline. Selection hue/saturation mask restricts the effect delta
# for effects whose core does not already apply it in the extract
# (glow/highlight apply it in ownl_extract, so they skip the post mask).
_V3_POST = r"""
float v3_lum(vec3 q_c) { return dot(max(q_c, vec3(0.0)),
                                     vec3(0.2126, 0.7152, 0.0722)); }
float v3_range(float q_v, float q_lo, float q_hi, float q_climax,
               float q_soften) {
    float q_in = (q_lo <= 0.001 ? 1.0
                    : smoothstep(q_lo - 0.02, q_lo + 0.02, q_v))
               * (q_hi >= 0.999 ? 1.0
                    : 1.0 - smoothstep(q_hi - 0.02, q_hi + 0.02, q_v));
    float q_peak = mix(q_lo, q_hi, clamp(q_climax, 0.0, 1.0));
    float q_span = max(q_hi - q_lo, 0.001);
    float q_fall = 1.0 - clamp(abs(q_v - q_peak) / q_span, 0.0, 1.0);
    return q_in * mix(1.0, q_fall * q_fall, clamp(q_soften, 0.0, 1.0));
}
float v3_hsl_mask(vec2 q_uv) {
    if (selEnable < 0.5) return 1.0;
    vec4 q_basis = altSelLayer_connected
        ? textureLod(altSelLayer, q_uv, 0.0) : fx_src(q_uv);
    vec3 q_s = clamp(fx_srgb(fx_straight(q_basis).rgb), vec3(0.0), vec3(1.0));
    vec3 q_hsv = fx_rgb2hsv(q_s);
    float q_mx = max(q_s.r, max(q_s.g, q_s.b));
    float q_mn = min(q_s.r, min(q_s.g, q_s.b));
    float q_light = 0.5 * (q_mx + q_mn);
    float q_sat = (q_mx - q_mn)
                / max(1.0 - abs(2.0 * q_light - 1.0), 1e-4);
    float q_h = v3_range(q_hsv.x,
        clamp((selHueStart + selHueOffset) * 0.01, 0.0, 1.0),
        clamp((selHueEnd + selHueOffset) * 0.01, 0.0, 1.0),
        selHueClimax * 0.01, selHueSoften * 0.01);
    float q_sa = v3_range(q_sat,
        clamp((selSatStart + selSatOffset) * 0.01, 0.0, 1.0),
        clamp((selSatEnd + selSatOffset) * 0.01, 0.0, 1.0),
        selSatClimax * 0.01, selSatSoften * 0.01);
    return q_h * q_sa;
}
vec4 v3_post(vec4 q_premul, vec2 q_uv) {
    vec4 q_src_p = fx_src(q_uv);
    vec3 q_src = fx_straight(q_src_p).rgb;
    float q_a = clamp(q_premul.a, 0.0, 1.0);
    vec3 q_c = q_a > 0.001 ? q_premul.rgb / q_a : q_premul.rgb;
    // Selection hue/saturation restricts where the effect applies.
    float q_mask = V3_MASK_EXPR;
    q_c = mix(q_src, q_c, q_mask);
    q_a = mix(q_src_p.a, q_a, q_mask);
    V3_BIAS_CHAN
    if (v3ShowMatte > 0.5 && v3Background_connected) {
        vec4 q_bg_p = textureLod(v3Background, q_uv, 0.0);
        vec3 q_bg = fx_straight(q_bg_p).rgb * (v3BgBrightness * 0.01);
        float q_bk = clamp(q_bg_p.a, 0.0, 1.0) * v3BgOpacity * 0.01;
        int q_bm = int(floor(v3BgBlend + 0.5));
        if (q_bm == 0) { q_c = mix(q_bg, q_c, q_a); q_a = max(q_a, q_bk); }
        else if (q_bm == 1) { q_c = mix(q_c, q_bg, q_bk); q_a = max(q_a, q_bk); }
        else if (q_bm == 2) q_c = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0))
                                       * (1.0 - clamp(q_bg, 0.0, 1.0) * q_bk);
        else q_c += q_bg * q_bk;
    }
    if (v3ShowColor > 0.5) {
        q_c = max((q_c - v3BlackPoint)
                  / max(v3WhitePoint - v3BlackPoint, 0.01), vec3(0.0));
        q_c = pow(q_c, vec3(1.0 / max(v3GammaR, 0.05),
                            1.0 / max(v3GammaG, 0.05),
                            1.0 / max(v3GammaB, 0.05)));
        q_c = q_c * vec3(v3GainR, v3GainG, v3GainB) * 0.01
            + vec3(v3LiftR, v3LiftG, v3LiftB);
        float q_l0 = v3_lum(q_c);
        float q_sat0 = max(q_c.r, max(q_c.g, q_c.b))
                     - min(q_c.r, min(q_c.g, q_c.b));
        q_c = mix(vec3(q_l0), q_c,
                  1.0 + (v3Vibrance * 0.01) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
        float q_sh = pow(clamp(1.0 - q_l0, 0.0, 1.0), 2.0);
        float q_hi = pow(clamp(q_l0, 0.0, 1.0), 2.0);
        q_c = mix(q_c, v3ShadowTint.rgb * max(q_l0, 0.05),
                  q_sh * v3ShadowTintAmt * 0.01);
        q_c = mix(q_c, v3HighTint.rgb * max(q_l0, 0.05),
                  q_hi * v3HighTintAmt * 0.01);
        q_c = max((q_c - 0.18) * (v3MidContrast * 0.01) + 0.18, vec3(0.0));
        if (v3SoftClip > 0.01) {
            float q_k = 1.0 - v3SoftClip * 0.005;
            q_c = mix(q_c, vec3(q_k) + (q_c - q_k)
                           / (1.0 + max(q_c - q_k, vec3(0.0))),
                      step(vec3(q_k), q_c));
        }
    }
    if (v3ShowOptics > 0.5) {
        if (abs(v3Sharpen) > 0.01 || abs(v3Clarity) > 0.01
            || abs(v3Texture) > 0.01 || v3EdgeDarken > 0.01
            || v3EdgeLighten > 0.01) {
            vec2 q_e = fx_uv(vec2(max(v3SharpenRadius, 0.25)));
            float q_c0 = v3_lum(q_src);
            float q_bl = 0.25 * (
                v3_lum(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb)
              + v3_lum(fx_src(q_uv - vec2(q_e.x, 0.0)).rgb)
              + v3_lum(fx_src(q_uv + vec2(0.0, q_e.y)).rgb)
              + v3_lum(fx_src(q_uv - vec2(0.0, q_e.y)).rgb));
            float q_hp = q_c0 - q_bl;
            q_c += q_hp * (v3Sharpen * 0.01 + v3Texture * 0.005);
            q_c += sign(q_hp) * sqrt(abs(q_hp)) * (v3Clarity * 0.005) * 0.25;
            float q_edge = clamp(abs(q_hp) * 4.0, 0.0, 1.0);
            q_c *= 1.0 - q_edge * v3EdgeDarken * 0.006;
            q_c += q_edge * v3EdgeLighten * 0.0035;
        }
        if (v3GlowAmt > 0.01 || v3Halation > 0.01) {
            vec3 q_glow = vec3(0.0);
            for (int q_i = 0; q_i < 8; ++q_i) {
                float q_ang = float(q_i) * 0.78539816;
                vec2 q_off = fx_uv(vec2(cos(q_ang), sin(q_ang))
                                   * v3GlowRadius * 0.5);
                vec4 q_s = fx_src(q_uv + q_off);
                q_glow += max(fx_straight(q_s).rgb
                              - v3GlowThr * 0.01, vec3(0.0));
            }
            q_glow /= 8.0;
            q_c += q_glow * v3GlowTint.rgb * (v3GlowAmt * 0.01);
            q_c += q_glow * vec3(1.0, 0.25, 0.08) * (v3Halation * 0.01);
        }
        if (v3ChromaFringe > 0.01) {
            vec2 q_dir = fx_rot(q_uv - vec2(0.5), v3ChromaAngle);
            float q_r = pow(length(q_dir) * 1.4142,
                            max(v3ChromaFalloff, 0.05));
            vec2 q_off = fx_uv(vec2(v3ChromaFringe)) * q_dir * q_r * 2.0;
            float q_k = clamp(v3ChromaFringe / 32.0, 0.0, 1.0);
            q_c.r = mix(q_c.r, fx_straight(fx_src(q_uv + q_off)).r, q_k);
            q_c.b = mix(q_c.b, fx_straight(fx_src(q_uv - q_off)).b, q_k);
        }
    }
    float q_evo = v3EvoPhase + aurea.time.x * v3EvoSpeed;
    if (v3ShowAnim > 0.5) {
        if (v3GrainAmt > 0.01) {
            vec2 q_gp = floor(fx_px(q_uv) / max(v3GrainSize, 0.1));
            float q_t = floor(aurea.time.y) + floor(q_evo * 24.0);
            float q_g = fx_hash(q_gp + q_t * 0.37
                                + float(v3Seed) * 13.7) - 0.5;
            vec3 q_gc = vec3(fx_hash(q_gp + 91.7 + q_t * 0.37),
                             fx_hash(q_gp + 47.3 + q_t * 0.37),
                             fx_hash(q_gp + 23.9 + q_t * 0.37)) - 0.5;
            q_c += mix(vec3(q_g), q_gc, v3GrainColor * 0.01)
                 * (v3GrainAmt * 0.01) * 0.35;
        }
        if (v3Flicker > 0.01) {
            float q_f = fx_hash(vec2(
                floor(aurea.time.x * v3FlickerSpeed + q_evo),
                float(v3Seed)));
            q_c *= 1.0 + (q_f - 0.5) * 2.0 * v3Flicker * 0.01;
        }
        if (v3Pulse > 0.01) {
            float q_p = sin((aurea.time.x * v3PulseSpeed + q_evo)
                            * 6.2831853 + v3PulsePhase * 0.0174533);
            q_c *= 1.0 + q_p * v3Pulse * 0.005;
        }
    }
    if (v3ShowAlpha > 0.5) {
        q_c *= exp2(v3Exposure);
        q_a = pow(clamp(q_a * v3AlphaGain * 0.01, 0.0, 1.0),
                  1.0 / max(v3AlphaGamma, 0.05));
        if (abs(v3AlphaChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(abs(v3AlphaChoke)));
            float q_na = 0.25 * (fx_src(q_uv + vec2(q_e.x, 0.0)).a
                               + fx_src(q_uv - vec2(q_e.x, 0.0)).a
                               + fx_src(q_uv + vec2(0.0, q_e.y)).a
                               + fx_src(q_uv - vec2(0.0, q_e.y)).a);
            q_a = v3AlphaChoke > 0.0 ? min(q_a, q_na) : max(q_a, q_na);
        }
        if (v3PremultFix > 0.01)
            q_c = mix(q_c, q_c * max(q_a, 0.001), v3PremultFix * 0.01);
        if (v3Posterize > 0.5) {
            float q_lv = max(v3Posterize, 2.0);
            q_c = floor(clamp(q_c, vec3(0.0), vec3(1.0)) * q_lv) / q_lv;
        }
        if (v3Dither > 0.01) {
            float q_d = fx_hash(fx_px(q_uv) + float(v3Seed)) - 0.5;
            q_c += q_d * (v3Dither * 0.01) / 32.0;
        }
    }
    float q_mixk = v3ShowAlpha > 0.5 ? v3Mix * 0.01 : 1.0;
    if (v3ShowMatte > 0.5 && v3Matte_connected) {
        vec4 q_m = textureLod(v3Matte, q_uv, 0.0);
        int q_mu = int(floor(v3MatteUse + 0.5));
        float q_mv = q_mu == 0 ? v3_lum(fx_straight(q_m).rgb)
                   : q_mu == 1 ? q_m.a : q_mu == 2 ? q_m.r
                   : q_mu == 3 ? q_m.g : q_m.b;
        if (v3MatteInvert > 0.5) q_mv = 1.0 - q_mv;
        if (v3MatteFeather > 0.01 || abs(v3MatteChoke) > 0.01) {
            vec2 q_e = fx_uv(vec2(max(max(v3MatteFeather,
                                          abs(v3MatteChoke)), 0.5)));
            float q_avg = 0.25 * (
                textureLod(v3Matte, q_uv + vec2(q_e.x, 0.0), 0.0).a
              + textureLod(v3Matte, q_uv - vec2(q_e.x, 0.0), 0.0).a
              + textureLod(v3Matte, q_uv + vec2(0.0, q_e.y), 0.0).a
              + textureLod(v3Matte, q_uv - vec2(0.0, q_e.y), 0.0).a);
            q_mv = mix(q_mv, q_avg, clamp(v3MatteFeather * 0.01, 0.0, 1.0));
            q_mv = clamp(q_mv + v3MatteChoke * 0.01, 0.0, 1.0);
        }
        q_mixk *= clamp(q_mv, 0.0, 1.0) * clamp(v3MatteOpacity * 0.01, 0.0, 1.0);
    }
    vec3 q_blended = q_c;
    if (v3ShowAlpha > 0.5 && abs(v3BlendMode - 2.0) > 0.5) {
        int q_bm = int(floor(v3BlendMode + 0.5));
        float q_fx = q_bm == 0 ? 1.0 : q_bm == 1 ? 3.0 : q_bm == 3 ? 4.0
                   : q_bm == 4 ? 5.0 : q_bm == 5 || q_bm == 10
                   || q_bm == 13 ? 8.0 : q_bm == 6 ? 2.0 : q_bm == 7 ? 9.0
                   : q_bm == 8 ? 10.0 : q_bm == 9 || q_bm == 14 ? 7.0
                   : q_bm == 11 ? 11.0 : 0.0;
        q_blended = q_bm == 12
            ? q_src / max(vec3(1.0) - clamp(q_c, vec3(0.0), vec3(0.95)),
                          vec3(0.05))
            : q_bm >= 19 ? q_src
            : fx_blend(max(q_src, vec3(0.0)), max(q_c, vec3(0.0)), q_fx);
        if (q_bm >= 15 && q_bm <= 18) {
            vec3 q_bh = fx_rgb2hsv(clamp(q_src, vec3(0.0), vec3(1.0)));
            vec3 q_th = fx_rgb2hsv(clamp(q_c, vec3(0.0), vec3(1.0)));
            if (q_bm == 15) q_bh.x = q_th.x;
            if (q_bm == 16) q_bh.y = q_th.y;
            if (q_bm == 17) { q_bh.x = q_th.x; q_bh.y = q_th.y; }
            if (q_bm == 18) q_bh.z = q_th.z;
            q_blended = fx_hsv2rgb(q_bh);
        }
    }
    vec3 q_rgb = mix(max(q_src, vec3(0.0)), max(q_blended, vec3(0.0)), q_mixk);
    float q_out_a = mix(q_src_p.a, q_a, q_mixk);
    if (v3ShowAlpha > 0.5) {
        q_out_a *= v3Opacity * 0.01;
        int q_bm = int(floor(v3BlendMode + 0.5));
        float q_eb = clamp(v3_lum(q_c), 0.0, 1.0);
        if (q_bm == 19) q_out_a = clamp(q_src_p.a + q_eb, 0.0, 1.0);
        if (q_bm == 20) q_out_a = clamp(q_src_p.a - q_eb, 0.0, 1.0);
        if (q_bm == 21) q_out_a = clamp(q_src_p.a * q_eb, 0.0, 1.0);
        if (q_bm == 22) q_out_a = q_eb;
        if (q_bm == 23) q_out_a = q_a;
        int q_cmp = int(floor(v3Compare + 0.5));
        if (q_cmp == 1 && q_uv.x < v3ComparePos * 0.01) {
            q_rgb = q_src; q_out_a = q_src_p.a;
        }
        if (q_cmp == 2) {
            float q_w = smoothstep(v3ComparePos * 0.01 - 0.002,
                                   v3ComparePos * 0.01 + 0.002, q_uv.x);
            q_rgb = mix(q_src, q_rgb, q_w);
            q_out_a = mix(q_src_p.a, q_out_a, q_w);
        }
    }
    return vec4(max(q_rgb, vec3(0.0)) * clamp(q_out_a, 0.0, 1.0),
                clamp(q_out_a, 0.0, 1.0));
}
"""

_V3_BIAS_CHAN = r"""
    if (biasEnable > 0.5
        && (abs(biasHue) > 0.01 || abs(biasSat - 100.0) > 0.01
            || abs(biasLight - 100.0) > 0.01)) {
        vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
        q_hsv.x = fract(q_hsv.x + biasHue / 360.0);
        q_hsv.y = clamp(q_hsv.y * biasSat * 0.01, 0.0, 1.0);
        q_hsv.z = max(q_hsv.z * biasLight * 0.01, 0.0);
        q_c = fx_hsv2rgb(q_hsv);
    }
    if (chanEnable > 0.5) {
        q_c *= vec3(chanR, chanG, chanB) * 0.01;
        q_a = clamp(q_a * chanA * 0.01, 0.0, 1.0);
    }
"""


def v3_post_glsl(slug):
    mask = "1.0" if slug in ("fl-glow", "highlight") else "v3_hsl_mask(q_uv)"
    bias = _V3_BIAS_CHAN if slug in _LENS else ""
    return (_V3_POST.replace("V3_MASK_EXPR", mask)
            .replace("V3_BIAS_CHAN", bias))


# Rotating extension looks so presets exercise the v3 sections too.
_V3_PRESET_LOOKS = [
    dict(v3ShowColor=True, v3Vibrance=35, v3ShadowTint="#1B2A6B",
         v3ShadowTintAmt=22, v3HighTint="#FFE3B3", v3HighTintAmt=18),
    dict(v3ShowOptics=True, v3Sharpen=45, v3Clarity=30, v3Halation=35),
    dict(v3ShowAnim=True, v3GrainAmt=18, v3GrainColor=25, v3Pulse=12),
    dict(v3ShowColor=True, v3LiftB=0.04, v3GainR=112, v3MidContrast=112,
         v3SoftClip=30),
    dict(v3ShowOptics=True, v3GlowAmt=55, v3GlowRadius=42, v3ChromaFringe=6),
    dict(v3ShowAlpha=True, v3Exposure=0.35, v3Dither=40),
    dict(v3ShowColor=True, v3BlackPoint=0.03, v3WhitePoint=0.94,
         v3Vibrance=-25),
    dict(v3ShowAnim=True, v3Flicker=14, v3FlickerSpeed=12, v3GrainAmt=24),
    dict(v3ShowOptics=True, v3EdgeDarken=30, v3Texture=40, v3Sharpen=30),
    dict(v3ShowColor=True, v3GammaR=1.12, v3GammaB=0.9, v3GainB=108),
    dict(v3ShowAlpha=True, v3Posterize=24, v3Exposure=-0.2),
    dict(v3ShowAnim=True, v3Pulse=22, v3PulseSpeed=0.6, v3EvoSpeed=0.5),
    dict(v3ShowOptics=True, v3Halation=70, v3GlowAmt=35,
         v3GlowTint="#FFB37F"),
]


def v3_apply(slug, params, presets):
    """Insert completion + extension params, order originals first,
    relabel to manual names, augment presets. Returns (params, presets)."""
    ids = {q["id"] for q in params}
    completion = [q for q in _completion_params(slug) if q["id"] not in ids]
    ids |= {q["id"] for q in completion}
    extension = [q for q in _extension_params() if q["id"] not in ids]
    for q in params:
        if q["id"] in RELABEL and RELABEL[q["id"]]:
            q["label"] = RELABEL[q["id"]]
        if q["id"] == "amount":
            q["label"] = ("Intensity (%)" if slug == "highlight"
                          else "Amount (%)")
        if q["id"] == "showMode" and "Selected Footage" not in q["options"]:
            q["options"] = q["options"] + ["Selected Footage"]
        if q["id"] == "colorBiasEnable":
            q["label"] = "Color Bias: enable"
            q["default"] = True
        if q["id"] == "selectionEnable":
            q["label"] = "Selection: enable"
    # First-screen order: core controls before Show/layer pickers
    # (usability rule); ORIGINAL_ORDER still drives the AEP mapping.
    first = dict(ORIGINAL_ORDER)
    first["fl-glow"] = [i for i in ORIGINAL_ORDER["fl-glow"]
                        if i != "showMode"][:6] + ["showMode"] + \
        [i for i in ORIGINAL_ORDER["fl-glow"] if i != "showMode"][6:]
    first["highlight"] = [i for i in ORIGINAL_ORDER["highlight"]
                          if i != "showMode"][:6] + ["showMode"] + \
        [i for i in ORIGINAL_ORDER["highlight"] if i != "showMode"][6:]
    first["volumetrics"] = [i for i in ORIGINAL_ORDER["volumetrics"]
                            if i != "showMode"][:8] + ["showMode"] + \
        [i for i in ORIGINAL_ORDER["volumetrics"] if i != "showMode"][8:]
    first["flair"] = ["lightPos", "intensity", "coreSize", "coreIntensity",
                      "ghostCount", "haloRadius", "streakCount", "threshold",
                      "blendMode", "showMode", "biasHue", "biasSat",
                      "biasLight", "chanR", "chanG", "chanB", "chanA"]
    first["lenscare"] = ["irisRadius", "focalPoint", "focalFromPoint",
                         "focalPointPos", "irisShape", "irisRotation",
                         "highlightBoost", "highlightThreshold",
                         "gammaCorrection", "depthLayer"]
    first["depth-of-field"] = ["depthSourceMode", "focusPoint", "focalPoint",
                               "irisRadius", "irisShape", "irisRotation",
                               "highlightBoost", "highlightThreshold",
                               "gammaCorrection", "depthLayer"]
    orig = first.get(slug, [])
    comp_ids = {q["id"] for q in completion}
    ext_ids = {q["id"] for q in extension}

    def key(item):
        idx, q = item
        if q["id"] in orig:
            return (0, orig.index(q["id"]))
        if q["id"] in comp_ids:
            return (1, idx)
        if q["id"] in ext_ids:
            return (3, idx)
        return (2, idx)

    all_params = params + completion + extension
    all_params = [q for _, q in sorted(enumerate(all_params), key=key)]
    # Presets: add rotating v3 looks (explicit preset values win).
    n = 0
    for pr in presets:
        if pr["name"] == "Default":
            continue
        look = _V3_PRESET_LOOKS[n % len(_V3_PRESET_LOOKS)]
        n += 1
        for k, v in look.items():
            pr["set"].setdefault(k, v)
    return all_params, presets


def preset(name, **kw):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return {"id": slug, "name": name, "set": kw}


def plug(slug, name, category, summary, params, presets, passes, margin):
    """passes: list of (scale, glsl_body). Targets/inputs wired automatically."""
    params = params + [dict(q) for q in COMMON_PARAMS]
    # v3: originals first in manual order, completion, extensions last.
    params, presets = v3_apply(slug, params, presets)
    # Self-audit: presets must be distinct looks (>=8 changed params).
    # Fill missing finishing values from curated grades; explicit wins.
    _ids = {q["id"] for q in params}
    _grades = [
        dict(gradeSaturation=126, gradeContrast=112, gradeTemperature=24, grainAmount=12, vignetteAmount=20, bloomAmount=38, gradeBrightness=104),
        dict(gradeSaturation=84, gradeContrast=118, gradeTemperature=-28, grainAmount=20, vignetteAmount=32, bloomAmount=16, gradeBrightness=96),
        dict(gradeSaturation=142, gradeContrast=104, gradeTemperature=10, grainAmount=6, vignetteAmount=10, bloomAmount=58, gradeBrightness=108),
        dict(gradeSaturation=66, gradeContrast=124, gradeTemperature=-14, grainAmount=28, vignetteAmount=42, bloomAmount=8, gradeBrightness=92),
        dict(gradeSaturation=116, gradeContrast=96, gradeTemperature=36, grainAmount=16, vignetteAmount=24, bloomAmount=32, gradeBrightness=112),
        dict(gradeSaturation=94, gradeContrast=108, gradeTemperature=-36, grainAmount=10, vignetteAmount=16, bloomAmount=48, gradeBrightness=100),
        dict(gradeSaturation=152, gradeContrast=120, gradeTemperature=18, grainAmount=4, vignetteAmount=8, bloomAmount=70, gradeBrightness=106),
        dict(gradeSaturation=52, gradeContrast=130, gradeTemperature=0, grainAmount=34, vignetteAmount=50, bloomAmount=6, gradeBrightness=90),
        dict(gradeSaturation=112, gradeContrast=114, gradeTemperature=30, grainAmount=22, vignetteAmount=28, bloomAmount=26, gradeBrightness=98),
        dict(gradeSaturation=134, gradeContrast=100, gradeTemperature=-22, grainAmount=12, vignetteAmount=14, bloomAmount=52, gradeBrightness=110),
        dict(gradeSaturation=78, gradeContrast=122, gradeTemperature=14, grainAmount=26, vignetteAmount=38, bloomAmount=12, gradeBrightness=94),
        dict(gradeSaturation=122, gradeContrast=110, gradeTemperature=-10, grainAmount=8, vignetteAmount=18, bloomAmount=42, gradeBrightness=102),
        dict(gradeSaturation=100, gradeContrast=116, gradeTemperature=42, grainAmount=18, vignetteAmount=34, bloomAmount=22, gradeBrightness=114),
    ]
    _gi = 0
    for pr in presets:
        if pr["name"] == "Default":
            continue
        g = _grades[_gi % len(_grades)]; _gi += 1
        _view = any(k in pr["set"] for k in ("outputMode", "viewMode", "showMode"))
        for k, v in g.items():
            if _view and k in ("grainAmount", "vignetteAmount", "bloomAmount"):
                continue
            if k in _ids and k not in pr["set"]:
                pr["set"][k] = v
        if _view:
            for k, v in dict(gradeGamma=1.22, gradeTint=16, vignetteRadius=54).items():
                if k in _ids and k not in pr["set"]:
                    pr["set"][k] = v
    return dict(slug=slug, name=name, category=category, summary=summary,
                params=params, presets=presets, passes=passes, margin=margin)


PLUGINS = []

# ==========================================================================
# 1. FL Glow
# ==========================================================================
PLUGINS.append(plug(
    "fl-glow", "FL Glow", "Frischluft Glow",
    "Photographic glow from a soft-knee highlight extraction and a "
    "multi-scale blur pyramid, with Standard, Angular, Box and "
    "Aberrative glow modes, lightness selection, colour bias and "
    "per-channel control.",
    [
        F("radius", "Radius (px)", 90, 0, 600),
        F("amount", "Amount (%)", 115, 0, 400),
        F("gamma", "Gamma", 1.1, 0.3, 3),
        F("aspect", "Aspect (%)", 100, 10, 400),
        A("aspectAngle", "Aspect Angle"),
        E("glowMode", "Glow Mode",
          ["Standard", "Angular", "Box", "Aberrative"], 0),
        E("blendMode", "Blend Mode", ownl_BLEND_OPTS, 0),
        E("showMode", "Show", ["Normal", "Glow Only", "Selection Only"], 0),
        F("selStart", "Selection: Lightness Start (%)", 45, 0, 100),
        F("selEnd", "Selection: Lightness End (%)", 100, 0, 100),
        F("selClimax", "Selection: Climax (%)", 80, 0, 100),
        F("selSoften", "Selection: Soften (%)", 40, 0, 100),
        F("selOffset", "Selection: Offset (%)", 0, -50, 50),
        F("biasHue", "Color Bias: Hue (deg)", 0, -180, 180),
        F("biasSat", "Color Bias: Saturation (%)", 100, 0, 300),
        F("biasLight", "Color Bias: Lightness (%)", 100, 0, 300),
        F("chanR", "Channel Control: Red (%)", 100, 0, 300),
        F("chanG", "Channel Control: Green (%)", 100, 0, 300),
        F("chanB", "Channel Control: Blue (%)", 100, 0, 300),
        F("chanA", "Channel Control: Alpha (%)", 100, 0, 300),
        F("softKnee", "Soft Knee (%)", 35, 0, 100),
        F("highlightClamp", "Highlight Clamp", 3.0, 0.1, 8),
        F("aberrativeSpread", "Aberrative Spread (deg)", 35, -180, 180),
        C("tintColor", "Glow Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("coreWeight", "Core Level Weight (%)", 55, 0, 300),
        F("midWeight", "Mid Level Weight (%)", 85, 0, 300),
        F("outerWeight", "Outer Level Weight (%)", 100, 0, 300),
        F("falloff", "Level Falloff", 1.0, 0, 3),
        E("edgeMode", "Outside Image", EDGE_OPTS, 1),
        F("flickerAmount", "Glow Flicker (%)", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 2, 0, 30),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Soft Portrait Glow", selStart=58, radius=150, amount=75,
               gamma=1.2, biasSat=92, softKnee=55),
        preset("Neon Bloom", selStart=30, radius=70, amount=210,
               biasSat=165, tintColor="#7FD4FF", tintAmount=30),
        preset("Warm Sunset Halation", selStart=42, radius=190, amount=105,
               tintColor="#FF9A3C", tintAmount=55, blendMode=1),
        preset("Tight Sparkle Glow", selStart=72, radius=26, amount=175,
               coreWeight=130, outerWeight=45, falloff=1.7),
        preset("Dreamy Haze", selStart=18, radius=280, amount=65,
               outerWeight=165, blendMode=1, softKnee=70),
        preset("Angular Anamorphic Glow", glowMode=1, aspect=240,
               aspectAngle=90, radius=130, selStart=38, amount=140),
        preset("Boxy Retro Glow", glowMode=2, radius=80, selStart=35,
               amount=150, biasSat=140),
        preset("Aberrative Rainbow Glow", glowMode=3, aberrativeSpread=70,
               radius=120, selStart=40, amount=145, biasSat=150),
        preset("Glow Only Matte", showMode=1, selStart=35, amount=160),
        preset("Check Selection", showMode=2),
        preset("Saturated Colour Bloom", selStart=28, biasSat=195,
               radius=85, amount=165, gradeSaturation=118),
        preset("Channel Split Glow", chanR=165, chanG=70, chanB=190,
               selStart=40, radius=110, amount=140),
        preset("Film Halation Glow", selStart=52, radius=62,
               tintColor="#FF7A33", tintAmount=68, grainAmount=22,
               grainSize=1.8, vignetteAmount=35, gradeTemperature=28),
    ],
    [
        # 0.5x: anti-aliased bright extract (Karis downsample of source).
        (0.5, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = own_down(aurea_source, uv, 1.0);
    return ownl_extract(c, uv, selStart * 0.01, selEnd * 0.01,
                        selClimax * 0.01, selSoften * 0.01,
                        selOffset * 0.01, softKnee, highlightClamp);
}
"""),
        # 0.25x: pyramid level 2, kernel shape follows the glow mode.
        (0.25, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float r = 2.2 * clamp(radius / 90.0, 0.4, 2.6);
    return ownl_kernel(fxa, uv, r, glowMode, aspect * 0.01, aspectAngle,
                       edgeMode);
}
"""),
        # 0.125x: pyramid level 3 (widest, softest glow).
        (0.125, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float r = 4.5 * clamp(radius / 90.0, 0.4, 2.6);
    return ownl_kernel(fxb, uv, r, glowMode, aspect * 0.01, aspectAngle,
                       edgeMode);
}
"""),
        # 1x: tent-upsample sum of the three levels, gamma, bias, blend.
        (1.0, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float asp = aspect * 0.01;
    vec4 l1 = ownl_tent(fxa, uv, radius * 0.05 + 1.0, glowMode, asp,
                        aspectAngle, edgeMode);
    vec4 l2 = ownl_tent(fxb, uv, radius * 0.16 + 2.0, glowMode, asp,
                        aspectAngle, edgeMode);
    vec4 l3 = ownl_tent(fxc, uv, radius * 0.42 + 4.0, glowMode, asp,
                        aspectAngle, edgeMode);
    if (glowMode > 2.5) {
        float spread = aberrativeSpread / 360.0;
        l1.rgb = own_aberrate(l1.rgb, -spread * 0.6);
        l2.rgb = own_aberrate(l2.rgb, spread * 0.35);
        l3.rgb = own_aberrate(l3.rgb, spread);
    }
    float w1 = coreWeight * 0.01;
    float w2 = midWeight * 0.01 * pow(0.72, falloff);
    float w3 = outerWeight * 0.01 * pow(0.72, falloff * 2.0);
    vec4 glow = (l1 * w1 + l2 * w2 + l3 * w3)
              / max(w1 + w2 + w3, 1e-4);
    glow.rgb = pow(max(glow.rgb, vec3(0.0)),
                   vec3(1.0 / max(gamma, 0.05)));
    glow.rgb *= (amount * 0.01) * 1.15;
    glow.a = clamp(glow.a * (amount * 0.01), 0.0, 1.0);
    glow.rgb *= 1.0 + (flickerAmount * 0.01) * 0.5
        * sin(aurea.time.x * flickerSpeed * 6.2831853
              + fx_hash1(seed) * 6.2831853);
    glow.rgb = mix(glow.rgb, glow.rgb * tintColor.rgb * 1.6,
                   tintAmount * 0.01);
    glow.rgb = ownl_bias(glow.rgb, biasHue, biasSat, biasLight);
    glow = ownl_chan(glow, chanR, chanG, chanB, chanA);
    float sel = own_selection(src, selStart * 0.01, selEnd * 0.01,
                              selClimax * 0.01, selSoften * 0.01,
                              selOffset * 0.01);
    return ownl_composite(src, glow, blendMode, opacity, showMode,
                          vec3(sel));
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
    "Photographic lens flare built from the image itself: ghosts and a "
    "halo ring sampled from a bright pass through the optical centre "
    "with chromatic fringing, plus an iris-shaped core and streaks at "
    "the light position, occluded by the layer alpha.",
    [
        P("lightPos", "Light Position", [0.72, 0.28]),
        F("intensity", "Intensity (%)", 110, 0, 400),
        F("coreSize", "Core Size (px)", 60, 1, 600),
        F("coreIntensity", "Core Intensity (%)", 150, 0, 500),
        F("coreAspect", "Core Aspect (%)", 100, 15, 400),
        E("irisShape", "Iris Shape",
          ["Round", "Pentagon", "Hexagon", "Octagon", "Square",
           "Triangle"], 2),
        A("irisRotation", "Iris Rotation"),
        I("ghostCount", "Screen Ghosts", 5, 0, 8),
        F("ghostSpacing", "Ghost Spacing (%)", 38, 5, 120),
        F("ghostIntensity", "Ghost Intensity (%)", 85, 0, 300),
        F("haloRadius", "Halo Radius (px)", 260, 0, 1200),
        F("haloIntensity", "Halo Intensity (%)", 55, 0, 300),
        F("haloWidth", "Halo Width (px)", 40, 1, 300),
        I("streakCount", "Streak Count", 2, 0, 6),
        F("streakLength", "Streak Length (px)", 520, 0, 2000),
        F("streakThickness", "Streak Thickness (px)", 2.5, 0.2, 60),
        F("streakIntensity", "Streak Intensity (%)", 65, 0, 300),
        A("streakAngle", "Streak Angle", 90),
        F("chromatic", "Chromatic Aberration (%)", 35, 0, 200),
        F("threshold", "Bright Threshold (%)", 55, 0, 100),
        F("softKnee", "Soft Knee (%)", 35, 0, 100),
        F("highlightClamp", "Highlight Clamp", 3.0, 0.1, 8),
        C("coreColor", "Core Colour", "#FFF3D6"),
        C("ghostColor", "Ghost Colour", "#7FB2FF"),
        C("haloColor", "Halo Colour", "#FFB37F"),
        F("flareTintAmount", "Flare Tint Amount (%)", 45, 0, 100),
        F("occlusion", "Occlusion by Layer (%)", 55, 0, 100),
        E("blendMode", "Blend Mode", ownl_BLEND_OPTS, 0),
        E("showMode", "Show",
          ["Normal", "Flare Only", "Bright Pass Only"], 0),
        F("biasHue", "Color Bias: Hue (deg)", 0, -180, 180),
        F("biasSat", "Color Bias: Saturation (%)", 100, 0, 300),
        F("biasLight", "Color Bias: Lightness (%)", 100, 0, 300),
        F("chanR", "Channel Control: Red (%)", 100, 0, 300),
        F("chanG", "Channel Control: Green (%)", 100, 0, 300),
        F("chanB", "Channel Control: Blue (%)", 100, 0, 300),
        F("chanA", "Channel Control: Alpha (%)", 100, 0, 300),
        F("dirtAmount", "Lens Dirt (%)", 0, 0, 100),
        F("dirtScale", "Dirt Scale", 1.0, 0.1, 6),
        F("flicker", "Flicker (%)", 0, 0, 100),
        F("flickerSpeed", "Flicker Speed (Hz)", 2, 0, 30),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("edgeFade", "Ghost Edge Fade (%)", 70, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Anamorphic Cinema", streakCount=1, streakLength=950,
               streakThickness=2, coreColor="#D6ECFF",
               ghostColor="#5FA8FF", ghostCount=3, haloIntensity=22,
               coreAspect=230),
        preset("Sun Through Trees", lightPos=[0.25, 0.2], intensity=150,
               coreSize=95, ghostCount=7, occlusion=80),
        preset("Subtle Window Light", intensity=55, coreSize=150,
               ghostIntensity=30, streakIntensity=25, haloIntensity=32,
               threshold=62),
        preset("Sci-Fi Blue Flare", coreColor="#BFE6FF",
               ghostColor="#4D7DFF", haloColor="#7FF2FF", chromatic=75,
               irisShape=3, flareTintAmount=70),
        preset("Warm Vintage Flare", coreColor="#FFE3B0",
               ghostColor="#FF9A5C", haloColor="#FF6B4A", streakCount=4,
               flareTintAmount=65, dirtAmount=30),
        preset("Star Burst", streakCount=6, streakLength=680,
               streakThickness=1.5, coreSize=32, coreIntensity=250),
        preset("Flare Only Element", flareTintAmount=45, showMode=1,
               intensity=140),
        preset("Rainbow Ghost Chain", ghostCount=8, ghostSpacing=30,
               chromatic=90, ghostIntensity=120, edgeFade=45,
               dirtAmount=25),
        preset("Double Halo Eclipse", haloRadius=300, haloWidth=16,
               haloIntensity=110, coreSize=38, ghostCount=4),
        preset("Dirty Vintage Lens", dirtAmount=75, haloIntensity=75,
               ghostIntensity=100, grainAmount=18, gradeTemperature=22),
        preset("Check Bright Pass", showMode=2),
        preset("Breathing Concert Flare", pulseAmount=48, pulseSpeed=0.8,
               flicker=22, flickerSpeed=5, intensity=155, streakCount=4,
               bloomAmount=70),
        preset("Minimal Ghost Optics", ghostCount=4, ghostSpacing=55,
               coreIntensity=95, opacity=85, chromatic=60,
               flareTintAmount=25),
    ],
    [
        # 0.5x: bright pass — the image highlights the flare is built
        # from, soft-knee thresholded so ghosts have clean shapes.
        (0.5, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = own_down(aurea_source, uv, 1.0);
    return ownl_bright(c, threshold, softKnee, highlightClamp);
}
"""),
        # 0.25x: blurred bright pass; ghosts/halo sample this so they
        # read as soft optical reflections, not sharp copies.
        (0.25, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return own_down(fxa, uv, 2.0);
}
"""),
        # 1x: screen-space ghosts + halo from the bright pass, point
        # core / iris / streaks at the light, alpha occlusion, blend.
        (1.0, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec2 centre = vec2(0.5);
    vec2 toCentre = centre - uv;
    float centreDist = length(toCentre);
    vec2 dirCentre = toCentre / max(centreDist, 1e-5);
    float chromaPx = chromatic * 0.06;
    vec2 chromaOff = fx_uv(dirCentre * chromaPx);
    float tintK = flareTintAmount * 0.01;

    // Ghosts: each ghost mirrors the bright pass through the centre
    // at its own scale, thresholded already, faded toward the frame
    // edges, with per-channel offsets for chromatic fringing.
    vec3 ghosts = vec3(0.0);
    int ghostN = int(floor(ghostCount + 0.5));
    for (int i = 0; i < 8; ++i) {
        if (i >= ghostN) break;
        float k = (ghostSpacing * 0.01) * float(i + 1);
        vec2 p = centre - (uv - centre) / max(k, 0.02);
        float fade = pow(clamp(1.0 - length(p - centre)
                               * (0.6 + edgeFade * 0.014), 0.0, 1.0),
                         2.0);
        fade *= smoothstep(-0.05, 0.08, p.x)
              * smoothstep(1.05, 0.92, p.x)
              * smoothstep(-0.05, 0.08, p.y)
              * smoothstep(1.05, 0.92, p.y);
        vec2 off = chromaOff * (0.5 + float(i) * 0.35);
        vec3 g;
        g.r = textureLod(fxb, p + off, 0.0).r;
        g.g = textureLod(fxb, p, 0.0).g;
        g.b = textureLod(fxb, p - off, 0.0).b;
        g = mix(g, g * ghostColor.rgb * 1.7, tintK);
        ghosts += g * fade / (1.0 + float(i) * 0.55);
    }
    ghosts *= (ghostIntensity * 0.01) * 0.9;

    // Halo: sample the bright pass a fixed length toward the centre;
    // a cubic window on centre distance plus a gaussian around the
    // halo radius shapes the ring.
    vec2 haloPos = uv + fx_uv(dirCentre * haloRadius);
    vec3 halo;
    halo.r = textureLod(fxb, haloPos + chromaOff, 0.0).r;
    halo.g = textureLod(fxb, haloPos, 0.0).g;
    halo.b = textureLod(fxb, haloPos - chromaOff, 0.0).b;
    float distPx = length(fx_px(uv) - fx_px(centre));
    float cubic = pow(clamp(1.0 - centreDist / 0.75, 0.0, 1.0), 3.0);
    float ringD = (distPx - haloRadius) / max(haloWidth * 3.0, 1.0);
    halo *= cubic * exp(-ringD * ringD);
    halo = mix(halo, halo * haloColor.rgb * 1.7, tintK);
    halo *= (haloIntensity * 0.01) * 1.2;

    // Point light: iris-shaped core and analytic streaks.
    vec2 d = fx_px(uv) - fx_px(lightPos);
    float ang = atan(d.y, d.x);
    float irisR = own_aperture_r(ang, irisShape, irisRotation);
    float coreDist = length(vec2(d.x / max(coreAspect * 0.01, 0.05), d.y))
                   / max(irisR, 0.3);
    float core = exp(-coreDist * coreDist / max(coreSize * coreSize, 1.0))
               + 0.4 * exp(-coreDist / max(coreSize * 2.4, 1.0));
    vec3 flare = coreColor.rgb * core * (coreIntensity * 0.01) * 0.8;
    int streakN = int(floor(streakCount + 0.5));
    for (int i = 0; i < 6; ++i) {
        if (i >= streakN) break;
        vec2 sd = fx_dir(streakAngle
                         + float(i) * 3.14159265 / float(max(streakN, 1)));
        float along = dot(d, sd);
        float across = dot(d, vec2(-sd.y, sd.x));
        float s = exp(-abs(across) / max(streakThickness, 0.1))
                * exp(-abs(along) / max(streakLength, 1.0));
        float sGlow = exp(-abs(across) / max(streakThickness * 6.0, 1.0))
                * exp(-abs(along) / max(streakLength * 0.7, 1.0));
        flare += mix(coreColor.rgb, ghostColor.rgb, 0.35)
               * (s + sGlow * 0.35) * (streakIntensity * 0.01);
    }
    flare += ghosts + halo;

    // Occlusion: opaque layer alpha at the light dims the whole flare.
    float occ = fx_src(lightPos).a;
    occ += fx_src(lightPos + fx_uv(vec2(coreSize * 0.4, 0.0))).a;
    occ += fx_src(lightPos - fx_uv(vec2(coreSize * 0.4, 0.0))).a;
    occ += fx_src(lightPos + fx_uv(vec2(0.0, coreSize * 0.4))).a;
    occ += fx_src(lightPos - fx_uv(vec2(0.0, coreSize * 0.4))).a;
    occ *= 0.2;
    float flick = 1.0 + (flicker * 0.01) * 0.5
        * sin(aurea.time.x * flickerSpeed * 6.2831853
              + fx_hash1(seed) * 6.2831853);
    flare *= flick * (1.0 - occ * (occlusion * 0.01) * 0.9);
    if (dirtAmount > 0.5) {
        float dirt = fx_fbm(fx_px(uv) * 0.006 * dirtScale + seed, 4);
        float specks = smoothstep(0.6, 0.92,
            fx_noise(fx_px(uv) * 0.045 * dirtScale + seed * 1.3));
        flare *= max(0.1, 1.0 + (dirt - 0.5) * (dirtAmount * 0.01) * 1.8
                     - specks * (dirtAmount * 0.01) * 0.5)
               + specks * (dirtAmount * 0.01) * 0.12;
    }
    flare *= intensity * 0.01;
    flare = ownl_bias(max(flare, vec3(0.0)), biasHue, biasSat, biasLight);
    vec4 eff = ownl_chan(vec4(flare, clamp(fx_luma(flare), 0.0, 1.0)),
                         chanR, chanG, chanB, chanA);
    vec3 brightVis = textureLod(fxb, uv, 0.0).rgb;
    return ownl_composite(src, eff, blendMode, opacity, showMode,
                          brightVis);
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
    "Z-pass depth of field: connect a depth layer, set the focal point as a "
    "depth grey level and the iris radius, and out-of-focus areas melt into "
    "shaped, highlight-boosted bokeh with no background bleed over sharp "
    "foreground. Without a depth layer it falls back to a radial, luminance "
    "or alpha depth so the default look works on plain footage.",
    [
        L("depthLayer", "Depth Layer (Z Pass)"),
        E("depthChannel", "Depth Channel", OWNB_CHANNEL_OPTS, 0),
        F("focalPoint", "Focal Point (Depth Grey %)", 62, 0, 100),
        F("irisRadius", "Iris Radius (px)", 38, 0, 200),
        E("irisShape", "Iris Shape", OWNB_SHAPE_OPTS, 2),
        A("irisRotation", "Iris Rotation"),
        F("highlightBoost", "Highlight Boost (%)", 150, 0, 500),
        F("highlightThreshold", "Highlight Threshold (%)", 55, 0, 100),
        B("gammaCorrection", "Gamma Correction (Linear Light)", True),
        E("viewMode", "View", OWNB_VIEW_OPTS, 0),
        B("invertDepth", "Invert Depth (White = Far)"),
        E("depthFallback", "Depth When No Layer",
          ["Luminance", "Radial", "Alpha", "Flat (All Sharp)"], 1),
        B("focalFromPoint", "Focal Point From Crosshair"),
        P("focalPointPos", "Focal Crosshair / Radial Centre", [0.5, 0.45]),
        F("focusDepthRange", "Focus Depth Range (%)", 8, 0, 60),
        F("depthScale", "Depth Scale (%)", 170, 20, 400),
        F("foregroundBlur", "Foreground Blur (%)", 100, 0, 300),
        F("backgroundBlur", "Background Blur (%)", 100, 0, 300),
        F("foregroundPriority", "Foreground Priority (%)", 120, 0, 300),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 4),
        F("depthContrast", "Depth Contrast (%)", 100, 20, 300),
        F("depthOffset", "Depth Offset (%)", 0, -50, 50),
        F("depthSoftness", "Depth Edge Softness (px)", 4, 0, 60),
        F("apertureAspect", "Aperture Aspect (%)", 100, 20, 300),
        F("bokehEdgeBright", "Bokeh Edge Brightness (%)", 30, 0, 250),
        F("onionRing", "Onion Ring Bokeh (%)", 0, 0, 100),
        F("highlightSaturation", "Highlight Saturation (%)", 115, 0, 300),
        F("chromaticFringe", "Chromatic Fringe (%)", 12, 0, 100),
        F("cocCurve", "Blur Curve (CoC Gamma)", 1.0, 0.3, 3),
        F("edgeSoftness", "Bokeh Edge Softness (px)", 2.5, 0.5, 30),
        C("bokehTint", "Bokeh Tint", "#FFFFFF"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 0, 0, 100),
        F("saturation", "Saturation (%)", 105, 0, 300),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("protectAlpha", "Protect Alpha Edges", True),
        F("focusBreathing", "Rack Focus Breathing (%)", 0, 0, 100),
        F("breathingSpeed", "Breathing Speed (Hz)", 0.25, 0, 5),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Z-Pass Portrait", focalPoint=72, irisRadius=52,
               focusDepthRange=12, highlightBoost=190, irisShape=2),
        preset("Macro Shallow Focus", focalPoint=50, focusDepthRange=3,
               irisRadius=85, depthScale=260, edgeSoftness=1.5),
        preset("Hexagonal Night Bokeh", irisShape=2, irisRadius=58,
               highlightBoost=320, highlightThreshold=42,
               bokehEdgeBright=80, saturation=118),
        preset("Round Iris Cinema", irisShape=0, irisRadius=44,
               highlightBoost=110, chromaticFringe=6, grainAmount=14,
               vignetteAmount=32),
        preset("Five Blade Vintage", irisShape=1, irisRotation=18,
               irisRadius=50, onionRing=45, bokehEdgeBright=60,
               gradeTemperature=20),
        preset("Background Melt Only", foregroundBlur=18,
               backgroundBlur=175, irisRadius=72, focalPoint=78),
        preset("Foreground Blur Frame", foregroundBlur=190,
               backgroundBlur=22, irisRadius=62, focalPoint=30,
               foregroundPriority=150),
        preset("Check Depth Map", viewMode=1),
        preset("Check Foreground Background", viewMode=3),
        preset("Anamorphic Oval Bokeh", apertureAspect=55, irisShape=3,
               irisRadius=68, highlightBoost=210, chromaticFringe=34),
        preset("Soap Bubble Bokeh", bokehEdgeBright=190, onionRing=30,
               irisRadius=56, highlightBoost=170, edgeSoftness=1.2),
        preset("Breathing Rack Focus", focusBreathing=75,
               breathingSpeed=0.18, focusDepthRange=6, irisRadius=66),
        preset("Warm Sunset Bokeh", bokehTint="#FFB35C",
               bokehTintAmount=60, highlightBoost=240, saturation=122,
               bloomAmount=45, gradeTemperature=24),
    ],
    [
        (1.0, OWN_COMMON + OWN_PYR + OWNB_BASE + OWNB_TAP + OWNB_DEPTH
         + _OWNB_LENS_DEFOCUS + OWNB_GATHER + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) {
        float d = ownb_depth_value(uv);
        float mark = 1.0 - smoothstep(0.0, 0.03, abs(d - ownb_focal()));
        vec3 col = mix(vec3(d), vec3(1.0, 0.25, 0.1), mark * 0.85);
        return fx_out(vec4(col, max(src.a, 0.001)));
    }
    float u0 = ownb_defocus_soft(uv);
    float coc0 = ownb_coc(u0);
    if (vm == 2) {
        float v = clamp(coc0 / max(irisRadius, 1.0), 0.0, 1.0);
        return fx_out(vec4(vec3(v), max(src.a, 0.001)));
    }
    if (vm == 3) {
        vec3 col = vec3(0.25, 0.9, 0.35);
        if (u0 > 0.02) col = vec3(1.0, 0.55, 0.2);
        if (u0 < -0.02) col = vec3(0.2, 0.45, 1.0);
        col *= 0.4 + 0.6 * clamp(abs(u0) * 3.0, 0.0, 1.0);
        return fx_out(vec4(col, max(src.a, 0.001)));
    }
    vec4 gathered = ownb_gather(uv, own_taps(quality), u0);
    vec4 straight = fx_straight(gathered);
    float coc01 = clamp(coc0 / max(irisRadius, 1.0), 0.0, 1.0);
    straight.rgb = mix(straight.rgb, straight.rgb * bokehTint.rgb * 1.6,
                       (bokehTintAmount * 0.01) * coc01);
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    vec4 base = fx_straight(src);
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, straight.rgb, k);
    float a = mix(src.a, straight.a, k);
    if (protectAlpha > 0.5) a = max(a, src.a * (1.0 - k * 0.5));
    return fx_out(vec4(col, clamp(a, 0.0, 1.0)));
}
"""),
    ],
    margin=640,
))

# ==========================================================================
# 4. Depth of Field
# ==========================================================================
PLUGINS.append(plug(
    "depth-of-field", "Depth of Field", "Frischluft Blur",
    "Camera depth of field for footage with or without a Z pass: a focus "
    "point, tilt-shift band, depth layer, luminance or alpha depth drives "
    "the same scatter-as-gather shaped bokeh as Lenscare, with highlight "
    "boost, foreground/background separation and a depth preview.",
    [
        E("depthSourceMode", "Depth Source",
          ["Focus Point (Radial)", "Depth Layer (Z Pass)", "Tilt-Shift Band",
           "Luminance Depth", "Alpha Depth"], 0),
        P("focusPoint", "Focus Point", [0.5, 0.45]),
        F("focalPoint", "Focal Point (Depth Grey %)", 62, 0, 100),
        F("irisRadius", "Iris Radius (px)", 36, 0, 200),
        E("irisShape", "Iris Shape", OWNB_SHAPE_OPTS, 2),
        A("irisRotation", "Iris Rotation"),
        F("highlightBoost", "Highlight Boost (%)", 140, 0, 500),
        F("highlightThreshold", "Highlight Threshold (%)", 55, 0, 100),
        B("gammaCorrection", "Gamma Correction (Linear Light)", True),
        E("viewMode", "View", OWNB_VIEW_OPTS, 0),
        L("depthLayer", "Depth Layer (Z Pass)"),
        E("depthChannel", "Depth Channel", OWNB_CHANNEL_OPTS, 0),
        B("invertDepth", "Invert Depth (White = Far)"),
        F("focusRangePx", "Focus Range / Band Width (px)", 320, 0, 2000),
        F("transitionWidth", "Transition Width (px)", 280, 1, 2000),
        A("bandAngle", "Tilt-Shift Band Angle"),
        F("bandAnimateSpeed", "Band Rotation Speed (deg/s)", 0, -90, 90),
        F("focusDepthRange", "Focus Depth Range (%)", 8, 0, 60),
        F("depthScale", "Depth Scale (%)", 170, 20, 400),
        F("foregroundBlur", "Foreground Blur (%)", 100, 0, 300),
        F("backgroundBlur", "Background Blur (%)", 100, 0, 300),
        F("foregroundPriority", "Foreground Priority (%)", 120, 0, 300),
        F("depthGamma", "Depth Gamma", 1.0, 0.2, 4),
        F("depthContrast", "Depth Contrast (%)", 100, 20, 300),
        F("depthOffset", "Depth Offset (%)", 0, -50, 50),
        F("depthSoftness", "Depth Edge Softness (px)", 4, 0, 60),
        F("apertureAspect", "Aperture Aspect (%)", 100, 20, 300),
        F("bokehEdgeBright", "Bokeh Edge Brightness (%)", 30, 0, 250),
        F("onionRing", "Onion Ring Bokeh (%)", 0, 0, 100),
        F("highlightSaturation", "Highlight Saturation (%)", 115, 0, 300),
        F("chromaticFringe", "Chromatic Fringe (%)", 12, 0, 100),
        F("cocCurve", "Blur Curve (CoC Gamma)", 1.0, 0.3, 3),
        F("edgeSoftness", "Bokeh Edge Softness (px)", 2.5, 0.5, 30),
        C("bokehTint", "Bokeh Tint", "#FFFFFF"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 0, 0, 100),
        F("saturation", "Saturation (%)", 108, 0, 300),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("protectAlpha", "Protect Alpha Edges", True),
        F("focusDrift", "Focus Drift (px)", 0, 0, 400),
        F("focusDriftSpeed", "Focus Drift Speed (Hz)", 0.12, 0, 5),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Miniature Tilt-Shift", depthSourceMode=2, focusRangePx=300,
               transitionWidth=170, irisRadius=54, saturation=148,
               cocCurve=1.25),
        preset("Portrait Focus", focusPoint=[0.5, 0.38], focusRangePx=360,
               transitionWidth=300, irisRadius=58, highlightBoost=185),
        preset("Macro Melt", focusRangePx=120, transitionWidth=150,
               irisRadius=88, edgeSoftness=1.5),
        preset("Depth Layer Focus Pull", depthSourceMode=1, focalPoint=45,
               focusDepthRange=6, irisRadius=66, depthScale=220),
        preset("Luminance Depth Focus", depthSourceMode=3, focalPoint=48,
               irisRadius=60, depthContrast=135),
        preset("Alpha Depth Cutout", depthSourceMode=4, focalPoint=85,
               focusDepthRange=14, irisRadius=52, foregroundPriority=145),
        preset("Gentle Background Softness", irisRadius=15,
               focusRangePx=460, transitionWidth=420, opacity=88),
        preset("Check Depth Map", viewMode=1),
        preset("Anamorphic Portrait Melt", apertureAspect=52, irisShape=3,
               irisRadius=70, highlightBoost=200, chromaticFringe=32),
        preset("Soap Bubble Background", bokehEdgeBright=185, onionRing=28,
               irisRadius=60, highlightThreshold=46, edgeSoftness=1.2),
        preset("Wandering Focus Point", focusDrift=140, focusDriftSpeed=0.1,
               focusRangePx=210, transitionWidth=220, irisRadius=56),
        preset("Rotating Tilt Band", depthSourceMode=2, focusRangePx=320,
               transitionWidth=180, bandAnimateSpeed=12, irisRadius=58,
               saturation=138),
        preset("Golden Blur Wash", bokehTint="#FFB35C", bokehTintAmount=58,
               irisRadius=64, bloomAmount=48, gradeTemperature=22,
               vignetteAmount=30),
    ],
    [
        (1.0, OWN_COMMON + OWN_PYR + OWNB_BASE + OWNB_TAP + OWNB_DEPTH
         + _OWNB_DOF_DEFOCUS + OWNB_GATHER + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float u0 = ownb_defocus_soft(uv);
    float coc0 = ownb_coc(u0);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) {
        float d = clamp(0.5 + u0 * 0.5, 0.0, 1.0);
        float mark = 1.0 - smoothstep(0.0, 0.05, abs(u0));
        vec3 col = mix(vec3(d), vec3(0.25, 0.9, 0.35), mark * 0.8);
        return fx_out(vec4(col, max(src.a, 0.001)));
    }
    if (vm == 2) {
        float v = clamp(coc0 / max(irisRadius, 1.0), 0.0, 1.0);
        return fx_out(vec4(vec3(v), max(src.a, 0.001)));
    }
    if (vm == 3) {
        vec3 col = vec3(0.25, 0.9, 0.35);
        if (u0 > 0.02) col = vec3(1.0, 0.55, 0.2);
        if (u0 < -0.02) col = vec3(0.2, 0.45, 1.0);
        col *= 0.4 + 0.6 * clamp(abs(u0) * 3.0, 0.0, 1.0);
        return fx_out(vec4(col, max(src.a, 0.001)));
    }
    vec4 gathered = ownb_gather(uv, own_taps(quality), u0);
    vec4 straight = fx_straight(gathered);
    float coc01 = clamp(coc0 / max(irisRadius, 1.0), 0.0, 1.0);
    straight.rgb = mix(straight.rgb, straight.rgb * bokehTint.rgb * 1.6,
                       (bokehTintAmount * 0.01) * coc01);
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    vec4 base = fx_straight(src);
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, straight.rgb, k);
    float a = mix(src.a, straight.a, k);
    if (protectAlpha > 0.5) a = max(a, src.a * (1.0 - k * 0.5));
    return fx_out(vec4(col, clamp(a, 0.0, 1.0)));
}
"""),
    ],
    margin=640,
))

# ==========================================================================
# 5. Amiga Rules
# ==========================================================================
PLUGINS.append(plug(
    "amiga-rules", "Amiga Rules", "Frischluft Stylize",
    "Demoscene zoom rotator: the image tiled and freely rotated on a "
    "virtual plane in 3D, with repeat, shear, distance fog to the "
    "outside colour and supersampled antialiasing.",
    [
        L("sourceLayer", "Source Layer"),
        P("origin", "Origin", [0.5, 0.46]),
        A("orientation", "Orientation (X Tilt)", 58),
        A("plane", "Plane (Y Swing)", -14),
        A("zAxis", "Z-Axis Rotation", -6),
        F("size", "Size (plane units)", 1.35, 0.1, 6),
        F("repeatX", "Repeat X (tiles)", 3, 0, 24),
        F("repeatY", "Repeat Y (tiles)", 3, 0, 24),
        F("originOffsetX", "Origin Offset X (tiles)", 0, -8, 8),
        F("originOffsetY", "Origin Offset Y (tiles)", 0, -8, 8),
        A("rotationOffsetX", "Rotation Offset X"),
        A("rotationOffsetY", "Rotation Offset Y"),
        F("aspect", "Aspect (%)", 100, 10, 400),
        A("shearAxis", "Shear Axis"),
        F("shearStrength", "Shear Strength (%)", 0, -200, 200),
        F("distanceFalloff", "Distance Falloff (%)", 55, 0, 200),
        F("falloffCurve", "Falloff Curve", 1.6, 0.2, 6),
        E("outsideX", "Outside X Assume",
          ["Border", "Mirrored", "Repeated"], 2),
        E("outsideY", "Outside Y Assume",
          ["Border", "Mirrored", "Repeated"], 2),
        C("outsideColor", "Outside Colour", "#0B1026"),
        F("outsideAlpha", "Outside Alpha (%)", 100, 0, 100),
        F("antialias", "Antialias (%)", 70, 0, 100),
        F("planeDistance", "Plane Distance", 2.4, 0.5, 8),
        F("focalLength", "Focal Length", 1.15, 0.4, 3),
        F("scrollSpeedX", "Scroll Speed X (tiles/s)", 0, -2, 2),
        F("scrollSpeedY", "Scroll Speed Y (tiles/s)", 0, -2, 2),
        F("spinSpeed", "Spin Speed (deg/s)", 0, -90, 90),
        F("planeBrightness", "Plane Brightness (%)", 104, 0, 300),
        F("planeContrast", "Plane Contrast (%)", 106, 0, 300),
        F("planeSaturation", "Plane Saturation (%)", 112, 0, 300),
        F("channelR", "Channel R (%)", 100, 0, 300),
        F("channelG", "Channel G (%)", 100, 0, 300),
        F("channelB", "Channel B (%)", 100, 0, 300),
        F("channelA", "Channel A (%)", 100, 0, 300),
        A("colorBiasHue", "Color Bias Hue"),
        F("colorBiasSaturation", "Color Bias Saturation (%)", 0, -100, 200),
        F("colorBiasLightness", "Color Bias Lightness (%)", 0, -100, 200),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Classic Floor Rotator", orientation=68, plane=0, zAxis=0,
               repeatX=4, repeatY=4, scrollSpeedY=0.35,
               distanceFalloff=70),
        preset("Checker Horizon", orientation=74, repeatX=6, repeatY=6,
               size=1.1, outsideColor="#05070F", planeSaturation=130),
        preset("Spinning Demo Intro", spinSpeed=24, orientation=48,
               repeatX=2, repeatY=2, scrollSpeedX=0.2),
        preset("Wall of Tiles", orientation=8, plane=-32, zAxis=4,
               repeatX=3, repeatY=2, distanceFalloff=35),
        preset("Ceiling Plane", orientation=-62, plane=10,
               outsideColor="#160B26", repeatX=4, repeatY=4),
        preset("Infinite Mirror Tunnel", outsideX=1, outsideY=1,
               orientation=52, plane=22, repeatX=2, repeatY=2,
               distanceFalloff=85, falloffCurve=2.4),
        preset("Single Poster Plane", repeatX=1, repeatY=1, size=2.2,
               outsideX=0, outsideY=0, orientation=24, plane=-18,
               distanceFalloff=20),
        preset("Sheared Starfield Floor", shearStrength=65, shearAxis=35,
               orientation=64, repeatX=5, repeatY=5, scrollSpeedY=0.5),
        preset("Wide Aspect Stretch", aspect=190, orientation=55,
               repeatX=2, repeatY=4, focalLength=0.8),
        preset("Foggy Horizon Glow", distanceFalloff=120,
               falloffCurve=0.8, outsideColor="#2A1B4D",
               bloomAmount=70, bloomThreshold=45),
        preset("Retro Demo Finish", grainAmount=18, vignetteAmount=42,
               gradeSaturation=118, orientation=60, spinSpeed=8,
               scrollSpeedY=0.25),
        preset("Transparent Outside Composite", outsideAlpha=0,
               distanceFalloff=90, repeatX=3, repeatY=3),
        preset("Slow Hypnotic Zoom", scrollSpeedX=0.12,
               scrollSpeedY=0.18, spinSpeed=-6, orientation=44,
               plane=16, repeatX=3, repeatY=3, pulseAmount=25),
    ],
    [
        (1.0, OWN_COMMON + OWNG_PLANE + r"""
vec4 owng_amiga_eval(vec2 q_uv) {
    vec4 q_outside = vec4(outsideColor.rgb, outsideAlpha * 0.01);
    mat3 q_r = owng_rot(orientation + rotationOffsetX,
                        plane + rotationOffsetY,
                        zAxis + aurea.time.x * spinSpeed * 0.0174533);
    vec2 q_local; float q_t;
    if (!owng_plane(q_uv, origin, q_r, planeDistance, focalLength,
                    q_local, q_t)) {
        return q_outside;
    }
    vec2 q_tile = q_local / max(size, 0.01);
    q_tile.x /= max(aspect * 0.01, 0.05);
    q_tile = owng_shear(q_tile, shearAxis, shearStrength * 0.01);
    vec2 q_q = q_tile * vec2(repeatX, repeatY) + vec2(0.5)
             + vec2(originOffsetX, originOffsetY)
             + vec2(scrollSpeedX, scrollSpeedY) * aurea.time.x;
    float q_out_x; float q_out_y;
    vec2 q_suv = vec2(owng_assume(q_q.x, outsideX, q_out_x),
                      owng_assume(q_q.y, outsideY, q_out_y));
    vec4 q_c = sourceLayer_connected
        ? fx_straight(textureLod(sourceLayer, q_suv, 0.0))
        : fx_straight(fx_src(q_suv));
    float q_border = smoothstep(0.0, 0.3, max(q_out_x, q_out_y));
    q_c = mix(q_c, q_outside, q_border);
    float q_fog = owng_fog(q_t, planeDistance, distanceFalloff,
                           falloffCurve);
    q_c = mix(q_c, q_outside, q_fog);
    q_c.rgb *= planeBrightness * 0.01;
    q_c.rgb = (q_c.rgb - vec3(0.18)) * (planeContrast * 0.01) + vec3(0.18);
    q_c.rgb = own_sat(max(q_c.rgb, vec3(0.0)), planeSaturation * 0.01);
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    float q_aa = antialias * 0.01;
    vec4 q_sum = vec4(0.0);
    for (int i = 0; i < 4; ++i) {
        vec2 q_off = vec2(i == 0 || i == 3 ? 0.35 : -0.35,
                          i < 2 ? 0.35 : -0.35);
        q_off = fx_rot(q_off, 0.45) * q_aa;
        vec4 q_c = owng_amiga_eval(uv + fx_uv(q_off));
        q_sum += vec4(q_c.rgb * q_c.a, q_c.a);
    }
    vec4 q_eff = owng_unpremult(q_sum / 4.0);
    q_eff = owng_bias(q_eff,
        vec4(channelR, channelG, channelB, channelA) * 0.01,
        colorBiasHue, colorBiasSaturation, colorBiasLightness);
    vec4 q_base = fx_straight(fx_src(uv));
    float q_k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    return fx_out(mix(q_base, q_eff, q_k));
}
"""),
    ],
    margin=512,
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
    "True separable box blur: a horizontal then a vertical 1D box kernel "
    "with fractional-radius sub-pixel edge weights, gamma-correct "
    "averaging, outside X/Y assume modes, a compound per-pixel radius from "
    "an offset layer (zero at the focus grey level) plus mask, and an "
    "aberrative mode that spreads hue along the blur gradient.",
    [
        F("radius", "Radius (px)", 28, 0, 400),
        F("aspect", "Aspect (%)", 100, 10, 400),
        B("gammaCorrection", "Gamma Correction (Linear Light)", True),
        E("outsideX", "Outside X Assume", OWNB_OUTSIDE_OPTS, 0),
        E("outsideY", "Outside Y Assume", OWNB_OUTSIDE_OPTS, 0),
        E("mode", "Mode", ["Normal", "Aberrative"], 0),
        L("offsetLayer", "Offset Layer (Compound Radius)"),
        E("offsetChannel", "Offset Channel", OWNB_CHANNEL_OPTS, 0),
        F("offsetFocus", "Offset Focus (Grey %)", 50, 0, 100),
        F("offsetAmount", "Offset Amount (%)", 100, 0, 100),
        L("maskLayer", "Mask Layer"),
        E("maskChannel", "Mask Channel", OWNB_CHANNEL_OPTS, 0),
        F("maskAmount", "Mask Amount (%)", 100, 0, 100),
        B("invertGradientX", "Invert Gradient X"),
        B("invertGradientY", "Invert Gradient Y"),
        F("aberrativeSpread", "Aberrative Hue Spread (deg)", 70, 0, 360),
        F("aberrativeSaturation", "Aberrative Saturation (%)", 140, 0, 300),
        F("kernelSoftness", "Kernel Softness (Box to Tent %)", 0, 0, 100),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("saturation", "Saturation (%)", 102, 0, 300),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        B("protectAlpha", "Protect Alpha Edges", True),
        B("selectionEnable", "Selection Enable"),
        F("selectionStart", "Selection Lightness Start (%)", 0, 0, 100),
        F("selectionEnd", "Selection Lightness End (%)", 100, 0, 100),
        F("selectionClimax", "Selection Climax (%)", 50, 0, 100),
        F("selectionSoften", "Selection Soften (%)", 35, 0, 100),
        F("selectionOffset", "Selection Offset (%)", 0, -50, 50),
        F("channelR", "Channel Control R (%)", 100, 0, 300),
        F("channelG", "Channel Control G (%)", 100, 0, 300),
        F("channelB", "Channel Control B (%)", 100, 0, 300),
        F("channelA", "Channel Control A (%)", 100, 0, 200),
        F("colorBiasHue", "Color Bias Hue (deg)", 0, -180, 180),
        B("colorBiasEnable", "Color Bias Enable"),
        F("colorBiasSaturation", "Color Bias Saturation (%)", 100, 0, 300),
        F("colorBiasLightness", "Color Bias Lightness (%)", 100, 0, 300),
        F("tapJitter", "Tap Jitter (%)", 0, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Soft Gaussian-like Box", radius=42, kernelSoftness=85,
               quality=3),
        preset("Horizontal Motion Streak", radius=90, aspect=380,
               kernelSoftness=35),
        preset("Vertical Rain Streak", radius=90, aspect=18,
               kernelSoftness=35),
        preset("Aberrative Rainbow Smear", mode=1, radius=64,
               aberrativeSpread=190, aberrativeSaturation=185,
               saturation=125),
        preset("Aberrative Inverted Gradient", mode=1, radius=56,
               aberrativeSpread=140, invertGradientX=True,
               invertGradientY=True),
        preset("Compound Depth Blur", radius=80, offsetFocus=62,
               offsetAmount=100, kernelSoftness=45),
        preset("Masked Subject Blur", radius=72, maskAmount=100,
               kernelSoftness=55, saturation=112),
        preset("Mirrored Kaleidoscope Edges", radius=120, outsideX=1,
               outsideY=1, kernelSoftness=25),
        preset("Repeated Tile Blur", radius=100, outsideX=2, outsideY=2,
               tapJitter=30),
        preset("Highlight Selection Blur", selectionEnable=True,
               selectionStart=55, selectionEnd=100, selectionClimax=80,
               radius=58, bloomAmount=55),
        preset("Shadow Selection Blur", selectionEnable=True,
               selectionStart=0, selectionEnd=38, selectionClimax=15,
               radius=48, gradeBrightness=106),
        preset("Gamma Space Retro Blur", gammaCorrection=False, radius=52,
               kernelSoftness=60, grainAmount=16, gradeSaturation=90),
        preset("Colour Bias Wash", colorBiasEnable=True, colorBiasHue=42,
               colorBiasSaturation=150, colorBiasLightness=112, radius=66,
               channelB=135, channelR=82),
    ],
    [
        (1.0, OWN_COMMON + OWN_PYR + OWNB_BASE + OWNB_BOX + r"""
vec4 aurea_main(vec2 uv) {
    float r = radius * sqrt(max(aspect * 0.01, 0.01))
            * ownb_radius_mult(uv);
    float grad_sign = invertGradientX > 0.5 ? -1.0 : 1.0;
    return ownb_box_axis(aurea_source, uv, vec2(1.0, 0.0), r,
                         own_taps(quality), grad_sign);
}
"""),
        (1.0, OWN_COMMON + OWN_PYR + OWNB_BASE + OWNB_BOX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    float r = radius / sqrt(max(aspect * 0.01, 0.01))
            * ownb_radius_mult(uv);
    float grad_sign = invertGradientY > 0.5 ? -1.0 : 1.0;
    vec4 blurred = ownb_box_axis(fxa, uv, vec2(0.0, 1.0), r,
                                 own_taps(quality), grad_sign);
    vec4 straight = fx_straight(blurred);
    if (channelEnable > 0.5) {
        straight.rgb *= vec3(channelR, channelG, channelB) * 0.01;
        straight.a = clamp(straight.a * (channelA * 0.01), 0.0, 1.0);
    }
    if (colorBiasEnable > 0.5) {
        vec3 hsv = fx_rgb2hsv(max(straight.rgb, vec3(0.0)));
        hsv.x = fract(hsv.x + colorBiasHue / 360.0);
        hsv.y = clamp(hsv.y * (colorBiasSaturation * 0.01), 0.0, 1.0);
        hsv.z *= colorBiasLightness * 0.01;
        straight.rgb = fx_hsv2rgb(hsv);
    }
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    float sel = 1.0;
    if (selectionEnable > 0.5) {
        sel = own_selection(src, selectionStart * 0.01,
                            selectionEnd * 0.01, selectionClimax * 0.01,
                            selectionSoften * 0.01, selectionOffset * 0.01);
    }
    vec4 base = fx_straight(src);
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01) * sel;
    vec3 col = mix(base.rgb, straight.rgb, k);
    float a = mix(src.a, straight.a, k);
    if (protectAlpha > 0.5) a = max(a, src.a * (1.0 - k * 0.5));
    return fx_out(vec4(col, clamp(a, 0.0, 1.0)));
}
"""),
    ],
    margin=832,
))

# ==========================================================================
# 7. Glas Sphere
# ==========================================================================
PLUGINS.append(plug(
    "glas-sphere", "Glas Sphere", "Frischluft Distort",
    "A real glass sphere over the layer: analytic double refraction "
    "through front and back surfaces, fresnel-shaped material colour "
    "and transparency, diffuse, specular, back light and dispersion.",
    [
        P("origin", "Origin", [0.5, 0.5]),
        A("direction", "Direction", -35),
        F("radiusX", "Radius X (px)", 210, 4, 1200),
        F("radiusY", "Radius Y (px)", 210, 4, 1200),
        F("refraction", "Refraction (IOR)", 1.52, 1.0, 2.6),
        F("antialias", "Antialias (%)", 80, 0, 100),
        E("outsideAssume", "Outside Assume",
          ["Border", "Mirrored", "Repeated"], 0),
        C("outsideColor", "Outside Colour", "#0B1026"),
        L("refractionLayer", "Refraction Layer"),
        A("lightDirection", "Light Direction", -35),
        F("lightInclination", "Light Inclination (deg)", 38, -90, 90),
        C("lightColor", "Light Colour", "#FFF1D6"),
        F("diffuse", "Diffuse (%)", 35, 0, 300),
        F("specular", "Specular (%)", 120, 0, 500),
        F("glossiness", "Glossiness (%)", 65, 0, 100),
        F("backLight", "Back Light (%)", 45, 0, 300),
        F("fresnel", "Fresnel (%)", 85, 0, 300),
        F("fresnelCurve", "Fresnel Curve", 1.4, 0.2, 6),
        C("materialColor", "Material Colour", "#9FD8FF"),
        F("colorFresnel", "Color Fresnel (%)", 45, 0, 300),
        F("colorFresnelCurve", "Color Fresnel Curve", 1.6, 0.2, 6),
        F("transparency", "Transparency (%)", 72, 0, 100),
        F("transparencyFresnel", "Transparency Fresnel (%)", 80, 0, 300),
        F("transparencyCurve", "Transparency Curve", 1.5, 0.2, 6),
        F("dispersion", "Dispersion (%)", 18, 0, 100),
        F("refractionStrength", "Refraction Strength (%)", 100, 0, 300),
        F("backgroundDistance", "Background Distance", 1.6, 0.2, 6),
        F("shadowAmount", "Drop Shadow (%)", 35, 0, 100),
        F("shadowSoftness", "Shadow Softness (px)", 42, 1, 300),
        F("causticAmount", "Caustic Glow (%)", 25, 0, 300),
        F("innerGlow", "Inner Glow (%)", 12, 0, 200),
        F("channelR", "Channel R (%)", 100, 0, 300),
        F("channelG", "Channel G (%)", 100, 0, 300),
        F("channelB", "Channel B (%)", 100, 0, 300),
        F("channelA", "Channel A (%)", 100, 0, 300),
        A("colorBiasHue", "Color Bias Hue"),
        F("colorBiasSaturation", "Color Bias Saturation (%)", 0, -100, 200),
        F("colorBiasLightness", "Color Bias Lightness (%)", 0, -100, 200),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Crystal Ball", refraction=1.9, transparency=88,
               specular=190, glossiness=88, materialColor="#DFF4FF",
               colorFresnel=25),
        preset("Blue Glass Marble", materialColor="#2E7DFF",
               colorFresnel=110, transparency=45, diffuse=55,
               backLight=80),
        preset("Warm Amber Sphere", materialColor="#FF9A2E",
               colorFresnel=95, lightColor="#FFE3B0", transparency=55,
               causticAmount=70),
        preset("Frosted Glass", glossiness=18, specular=60, diffuse=95,
               transparency=35, materialColor="#EAF6FF"),
        preset("Mirror Chrome Ball", transparency=0, fresnel=220,
               fresnelCurve=0.7, materialColor="#C9D6E8",
               colorFresnel=160, specular=260),
        preset("Oval Lens Drop", radiusX=300, radiusY=170,
               refraction=1.42, direction=18),
        preset("Tall Glass Egg", radiusX=155, radiusY=300,
               refraction=1.6, backLight=90),
        preset("Prism Dispersion", dispersion=85, refraction=1.7,
               specular=170, materialColor="#BFE9FF"),
        preset("Backlit Eclipse Rim", backLight=220, lightInclination=-55,
               fresnel=170, transparency=60, diffuse=8),
        preset("Soft Studio Sphere", lightInclination=65, specular=70,
               glossiness=35, shadowAmount=55, shadowSoftness=90,
               diffuse=70),
        preset("Dark Smoked Glass", materialColor="#1A2433",
               colorFresnel=130, transparency=30, fresnel=140,
               specular=200),
        preset("Giant Refraction Dome", radiusX=520, radiusY=520,
               refraction=1.35, backgroundDistance=2.6,
               shadowAmount=18),
        preset("Promo Glass Finish", bloomAmount=65, bloomThreshold=50,
               grainAmount=10, vignetteAmount=32, specular=165,
               causticAmount=55),
    ],
    [
        (1.0, OWN_COMMON + OWNG_PLANE + r"""
vec4 owng_glas_sample(vec2 q_suv) {
    float q_out_x; float q_out_y;
    vec2 q_uv = vec2(owng_assume(q_suv.x, outsideAssume, q_out_x),
                     owng_assume(q_suv.y, outsideAssume, q_out_y));
    vec4 q_c = refractionLayer_connected
        ? fx_straight(textureLod(refractionLayer, q_uv, 0.0))
        : fx_straight(fx_src(q_uv));
    float q_border = smoothstep(0.0, 0.25, max(q_out_x, q_out_y));
    return mix(q_c, vec4(outsideColor.rgb, 1.0), q_border);
}
// Trace one ray through the unit sphere; returns the layer sample.
vec4 owng_glas_trace(vec2 q_q, float q_z, vec3 q_inc, float q_ior) {
    vec3 q_s = vec3(q_q, -q_z);
    vec3 q_n = normalize(q_s);
    vec3 q_t1 = refract(q_inc, q_n, 1.0 / max(q_ior, 1.001));
    if (dot(q_t1, q_t1) < 1e-6) q_t1 = reflect(q_inc, q_n);
    float q_chord = -2.0 * dot(q_s, q_t1);
    vec3 q_s2 = q_s + q_t1 * max(q_chord, 0.0);
    vec3 q_n2 = normalize(q_s2);
    vec3 q_t2 = refract(q_t1, q_n2, max(q_ior, 1.001));
    if (dot(q_t2, q_t2) < 1e-6) q_t2 = reflect(q_t1, q_n2);
    float q_bg = backgroundDistance;
    float q_step = (q_bg - q_s2.z) / max(q_t2.z, 0.08);
    vec3 q_hit = q_s2 + q_t2 * clamp(q_step, 0.0, 12.0);
    vec2 q_off = q_hit.xy * (refractionStrength * 0.01);
    vec2 q_suv = origin + fx_uv(q_off * vec2(radiusX, radiusY));
    return owng_glas_sample(q_suv);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_bg = fx_straight(fx_src(uv));
    vec2 q_px = fx_px(uv);
    vec2 q_ctr = fx_px(origin);
    vec2 q_radii = vec2(max(radiusX, 1.0), max(radiusY, 1.0));
    vec2 q_q = (q_px - q_ctr) / q_radii;
    float q_r2 = dot(q_q, q_q);
    float q_r = sqrt(q_r2);
    // Soft drop shadow cast away from the light.
    vec2 q_sh_ctr = q_ctr - fx_dir(lightDirection)
                  * length(q_radii) * 0.22 + vec2(0.0, radiusY * 0.22);
    float q_sh_d = length((q_px - q_sh_ctr) / (q_radii * 1.04));
    float q_shadow = (1.0 - smoothstep(1.0 - shadowSoftness
                        / max(min(radiusX, radiusY), 1.0), 1.0, q_sh_d))
                   * (shadowAmount * 0.01);
    q_bg.rgb *= 1.0 - q_shadow * 0.75;
    if (q_r > 1.02) {
        float q_k0 = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
        vec4 q_base0 = fx_straight(fx_src(uv));
        return fx_out(mix(q_base0, q_bg, q_k0));
    }
    float q_z = sqrt(max(1.0 - q_r2, 0.0));
    vec3 q_n = normalize(vec3(q_q, -q_z));
    vec3 q_inc = normalize(vec3(fx_dir(direction) * 0.22, 1.0));
    float q_cos = clamp(dot(-q_inc, q_n), 0.0, 1.0);
    float q_f0 = pow((refraction - 1.0) / max(refraction + 1.0, 0.01), 2.0);
    float q_fres = q_f0 + (1.0 - q_f0) * pow(1.0 - q_cos, 5.0);
    float q_fres_k = clamp(pow(q_fres, fresnelCurve)
                           * (fresnel * 0.01) * 2.2, 0.0, 1.0);
    // Double refraction, traced per channel for dispersion.
    float q_disp = (dispersion * 0.01) * 0.09;
    vec4 q_refr = owng_glas_trace(q_q, q_z, q_inc, refraction);
    if (q_disp > 0.0005) {
        vec4 q_rr = owng_glas_trace(q_q, q_z, q_inc, refraction + q_disp);
        vec4 q_rb = owng_glas_trace(q_q, q_z, q_inc, refraction - q_disp);
        q_refr = vec4(q_rr.r, q_refr.g, q_rb.b, q_refr.a);
    }
    vec3 q_col = q_refr.rgb;
    // Material colour enters through its own fresnel curve.
    float q_col_k = clamp(pow(q_fres, colorFresnelCurve)
                          * (colorFresnel * 0.01) * 2.4, 0.0, 1.0);
    q_col = mix(q_col, materialColor.rgb
                * (0.35 + 0.65 * q_z), q_col_k);
    // Lighting: diffuse, Blinn specular, back-light rim, caustic crescent.
    float q_incl = lightInclination * 0.0174533;
    vec3 q_l = normalize(vec3(fx_dir(lightDirection) * cos(q_incl),
                              -sin(q_incl)));
    float q_diff = max(dot(q_n, q_l), 0.0);
    q_col += lightColor.rgb * q_diff * (diffuse * 0.01) * 0.55
           * materialColor.rgb;
    vec3 q_h = normalize(q_l - q_inc);
    float q_gloss = mix(6.0, 640.0, pow(glossiness * 0.01, 1.6));
    float q_spec = pow(max(dot(q_n, q_h), 0.0), q_gloss);
    q_col += lightColor.rgb * q_spec * (specular * 0.01) * 1.6;
    float q_rim = pow(1.0 - q_z, 3.0);
    q_col += lightColor.rgb * q_rim * (backLight * 0.01) * 0.8
           * (0.4 + 0.6 * materialColor.rgb);
    vec2 q_ld = fx_dir(lightDirection);
    float q_caus = pow(clamp(dot(normalize(q_q + vec2(1e-4)), -q_ld)
                             * 0.5 + 0.5, 0.0, 1.0), 6.0)
                 * (1.0 - q_r2);
    q_col += lightColor.rgb * q_caus * (causticAmount * 0.01) * 0.7;
    q_col += materialColor.rgb * q_z * (innerGlow * 0.01) * 0.35;
    q_col = mix(q_col, lightColor.rgb, q_fres_k * 0.35);
    // Transparency with its own fresnel curve: rim turns opaque.
    float q_alpha = 1.0 - transparency * 0.01;
    q_alpha += clamp(pow(q_fres, transparencyCurve)
                     * (transparencyFresnel * 0.01) * 2.2, 0.0, 1.0)
             * (transparency * 0.01);
    q_alpha = clamp(q_alpha + q_fres_k * 0.25, 0.0, 1.0);
    float q_aa = max(antialias * 0.01, 0.001);
    float q_cover = 1.0 - smoothstep(1.0 - q_aa * 2.5
                        / max(min(radiusX, radiusY), 1.0), 1.0, q_r);
    vec4 q_eff = vec4(mix(q_bg.rgb, q_col, q_alpha * q_cover),
                      mix(q_bg.a, max(q_bg.a, q_alpha), q_cover));
    q_eff = owng_bias(q_eff,
        vec4(channelR, channelG, channelB, channelA) * 0.01,
        colorBiasHue, colorBiasSaturation, colorBiasLightness);
    vec4 q_base = fx_straight(fx_src(uv));
    float q_k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    return fx_out(mix(q_base, q_eff, q_k));
}
"""),
    ],
    margin=320,
))

# ==========================================================================
# 8. Mosaic Plane
# ==========================================================================
PLUGINS.append(plug(
    "mosaic-plane", "Mosaic Plane", "Frischluft Stylize",
    "The layer rebuilt as mosaic cells on a freely rotated virtual "
    "plane: sub-pixel cell resolution, shear, an offset layer that "
    "alters cell rotation and size, grout, bevel light and fog.",
    [
        P("origin", "Origin", [0.5, 0.48]),
        A("orientation", "Orientation (X Tilt)", 42),
        A("plane", "Plane (Y Swing)", -20),
        A("zAxis", "Z-Axis Rotation", 6),
        F("resolution", "Resolution (px)", 16, 0.25, 160),
        F("aspect", "Aspect (%)", 100, 10, 400),
        A("shearAxis", "Shear Axis"),
        F("shearStrength", "Shear Strength (%)", 0, -200, 200),
        F("originOffsetX", "Origin Offset X (tiles)", 0, -8, 8),
        F("originOffsetY", "Origin Offset Y (tiles)", 0, -8, 8),
        A("rotationOffsetX", "Rotation Offset X"),
        A("rotationOffsetY", "Rotation Offset Y"),
        F("antialias", "Antialias (%)", 75, 0, 100),
        L("offsetLayer", "Offset Layer"),
        E("offsetAlter", "Offset Alter",
          ["None", "Rotation", "Size", "Rotation + Size"], 3),
        F("offsetScale", "Offset Scale (%)", 100, 0, 400),
        E("offsetChannel", "Offset Channel",
          ["Red", "Green", "Blue", "Alpha", "Luminance"], 4),
        F("size", "Size (plane units)", 1.9, 0.1, 6),
        F("planeDistance", "Plane Distance", 2.3, 0.5, 8),
        F("focalLength", "Focal Length", 1.15, 0.4, 3),
        F("cellGap", "Cell Gap / Grout (%)", 8, 0, 60),
        C("groutColor", "Grout Colour", "#14161C"),
        F("cellBevel", "Cell Bevel Light (%)", 35, 0, 200),
        F("cellJitter", "Cell Brightness Jitter (%)", 12, 0, 100),
        C("outsideColor", "Outside Colour", "#0B1026"),
        F("outsideAlpha", "Outside Alpha (%)", 100, 0, 100),
        F("distanceFalloff", "Distance Falloff (%)", 45, 0, 200),
        F("falloffCurve", "Falloff Curve", 1.5, 0.2, 6),
        F("spinSpeed", "Spin Speed (deg/s)", 0, -90, 90),
        F("mosaicBrightness", "Brightness (%)", 104, 0, 300),
        F("mosaicSaturation", "Saturation (%)", 114, 0, 300),
        A("colorBiasHue", "Color Bias Hue"),
        F("colorBiasSaturation", "Color Bias Saturation (%)", 0, -100, 200),
        F("colorBiasLightness", "Color Bias Lightness (%)", 0, -100, 200),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Fine Gallery Mosaic", resolution=7, orientation=18,
               plane=-10, cellGap=4, cellBevel=22),
        preset("Chunky Floor Tiles", resolution=42, orientation=64,
               plane=0, zAxis=0, cellGap=12, cellBevel=55),
        preset("Ceramic Wall Swing", orientation=6, plane=-38,
               resolution=20, groutColor="#E8E2D4", cellGap=10),
        preset("Offset Layer Shatter", offsetAlter=3, offsetScale=220,
               resolution=18, cellJitter=30),
        preset("Offset Rotation Swirl", offsetAlter=1, offsetScale=300,
               resolution=14, orientation=30),
        preset("Offset Size Pulse", offsetAlter=2, offsetScale=260,
               resolution=22, pulseAmount=30),
        preset("Sheared Perspective Grid", shearStrength=55, shearAxis=20,
               resolution=18, orientation=50, plane=14),
        preset("Tiny Sub-Pixel Cells", resolution=2.5, cellGap=0,
               cellBevel=10, antialias=90),
        preset("Bold Poster Mosaic", resolution=64, cellGap=16,
               mosaicSaturation=150, orientation=26, plane=-16,
               groutColor="#0A0A0A"),
        preset("Foggy Mosaic Horizon", orientation=70, resolution=15,
               distanceFalloff=110, falloffCurve=0.9,
               outsideColor="#241243", bloomAmount=55),
        preset("Spinning Mosaic Plane", spinSpeed=14, resolution=17,
               orientation=46, plane=18),
        preset("Transparent Outside Mosaic", outsideAlpha=0,
               resolution=19, distanceFalloff=80),
        preset("Vintage Tile Finish", resolution=24, cellGap=14,
               groutColor="#3A2E22", grainAmount=16, vignetteAmount=40,
               gradeTemperature=24, mosaicSaturation=92),
    ],
    [
        (1.0, OWN_COMMON + OWNG_PLANE + r"""
float owng_offset_value(vec2 q_uv) {
    if (!offsetLayer_connected) return 0.5;
    vec4 q_m = textureLod(offsetLayer, q_uv, 0.0);
    int q_ch = int(floor(offsetChannel + 0.5));
    if (q_ch == 0) return q_m.r;
    if (q_ch == 1) return q_m.g;
    if (q_ch == 2) return q_m.b;
    if (q_ch == 3) return q_m.a;
    return fx_luma(fx_straight(q_m).rgb);
}
vec4 owng_mosaic_eval(vec2 q_uv) {
    vec4 q_outside = vec4(outsideColor.rgb, outsideAlpha * 0.01);
    mat3 q_r = owng_rot(orientation + rotationOffsetX,
                        plane + rotationOffsetY,
                        zAxis + aurea.time.x * spinSpeed * 0.0174533);
    vec2 q_local; float q_t;
    if (!owng_plane(q_uv, origin, q_r, planeDistance, focalLength,
                    q_local, q_t)) {
        return q_outside;
    }
    vec2 q_tile = q_local / max(size, 0.01);
    q_tile.x /= max(aspect * 0.01, 0.05);
    q_tile = owng_shear(q_tile, shearAxis, shearStrength * 0.01);
    q_tile += vec2(originOffsetX, originOffsetY);
    float q_off = owng_offset_value(q_uv) - 0.5;
    int q_alter = int(floor(offsetAlter + 0.5));
    float q_res = resolution;
    if (q_alter == 1 || q_alter == 3) {
        q_tile = fx_rot(q_tile, q_off * (offsetScale * 0.01) * 1.2);
    }
    if (q_alter == 2 || q_alter == 3) {
        q_res *= clamp(1.0 + q_off * (offsetScale * 0.01) * 1.6, 0.1, 6.0);
    }
    // Cell size in plane units: resolution px at the plane centre.
    float q_cell = max(q_res, 0.05) * planeDistance
                 / (max(focalLength, 0.05) * max(aurea.region.w, 1.0)
                    * max(size, 0.01));
    vec2 q_grid = q_tile / q_cell;
    vec2 q_id = floor(q_grid);
    vec2 q_frac = fract(q_grid);
    vec2 q_centre = (q_id + vec2(0.5)) * q_cell;
    vec2 q_img = q_centre + vec2(0.5);
    float q_edge = smoothstep(0.5, 0.5 + q_cell,
                              max(abs(q_img.x - 0.5), abs(q_img.y - 0.5)));
    vec4 q_c = fx_straight(fx_src(clamp(q_img, vec2(0.001), vec2(0.999))));
    float q_jit = fx_hash(q_id + vec2(seed, seed * 0.37));
    q_c.rgb *= 1.0 + (q_jit - 0.5) * (cellJitter * 0.01) * 0.9;
    float q_bevel = ((q_frac.x + q_frac.y) - 1.0) * (cellBevel * 0.01);
    q_c.rgb *= 1.0 + q_bevel * 0.35;
    float q_gap = cellGap * 0.01;
    if (q_gap > 0.001) {
        float q_ed = min(min(q_frac.x, 1.0 - q_frac.x),
                         min(q_frac.y, 1.0 - q_frac.y));
        float q_grout = 1.0 - smoothstep(q_gap * 0.5, q_gap * 0.5 + 0.035,
                                         q_ed);
        q_c = mix(q_c, vec4(groutColor.rgb, q_c.a), q_grout);
    }
    q_c = mix(q_c, q_outside, q_edge);
    float q_fog = owng_fog(q_t, planeDistance, distanceFalloff,
                           falloffCurve);
    q_c = mix(q_c, q_outside, q_fog);
    q_c.rgb = own_sat(max(q_c.rgb * (mosaicBrightness * 0.01), vec3(0.0)),
                      mosaicSaturation * 0.01);
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    float q_aa = antialias * 0.01;
    vec4 q_sum = vec4(0.0);
    for (int i = 0; i < 4; ++i) {
        vec2 q_off = vec2(i == 0 || i == 3 ? 0.35 : -0.35,
                          i < 2 ? 0.35 : -0.35);
        q_off = fx_rot(q_off, 0.45) * q_aa;
        vec4 q_c = owng_mosaic_eval(uv + fx_uv(q_off));
        q_sum += vec4(q_c.rgb * q_c.a, q_c.a);
    }
    vec4 q_eff = owng_unpremult(q_sum / 4.0);
    q_eff = owng_bias(q_eff, vec4(1.0), colorBiasHue,
                      colorBiasSaturation, colorBiasLightness);
    vec4 q_base = fx_straight(fx_src(uv));
    float q_k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    return fx_out(mix(q_base, q_eff, q_k));
}
"""),
    ],
    margin=512,
))

# ==========================================================================
# 9. Highlight
# ==========================================================================
PLUGINS.append(plug(
    "highlight", "Highlight", "Frischluft Glow",
    "Sparkling diffraction streaks gathered from real highlights: a "
    "soft-knee bright pyramid feeds an exponential-decay streak gather "
    "along each streak axis, with lightness selection, colour bias and "
    "per-channel control.",
    [
        F("radius", "Radius (px)", 170, 0, 900),
        F("amount", "Amount (%)", 120, 0, 400),
        F("gamma", "Gamma", 1.1, 0.3, 3),
        I("streakCount", "Streak Count", 2, 1, 6),
        A("streakAngle", "Angle"),
        E("blendMode", "Blend Mode", ownl_BLEND_OPTS, 0),
        E("showMode", "Show",
          ["Normal", "Highlight Only", "Selection Only"], 0),
        F("selStart", "Selection: Lightness Start (%)", 45, 0, 100),
        F("selEnd", "Selection: Lightness End (%)", 100, 0, 100),
        F("selClimax", "Selection: Climax (%)", 85, 0, 100),
        F("selSoften", "Selection: Soften (%)", 35, 0, 100),
        F("selOffset", "Selection: Offset (%)", 0, -50, 50),
        F("biasHue", "Color Bias: Hue (deg)", 0, -180, 180),
        F("biasSat", "Color Bias: Saturation (%)", 100, 0, 300),
        F("biasLight", "Color Bias: Lightness (%)", 100, 0, 300),
        F("chanR", "Channel Control: Red (%)", 100, 0, 300),
        F("chanG", "Channel Control: Green (%)", 100, 0, 300),
        F("chanB", "Channel Control: Blue (%)", 100, 0, 300),
        F("chanA", "Channel Control: Alpha (%)", 100, 0, 300),
        F("softKnee", "Soft Knee (%)", 30, 0, 100),
        F("highlightClamp", "Highlight Clamp", 3.0, 0.1, 8),
        F("streakIntensity", "Streak Intensity (%)", 130, 0, 400),
        F("bloomIntensity", "Bloom Intensity (%)", 70, 0, 400),
        F("coreIntensity", "Sparkle Core (%)", 60, 0, 400),
        F("streakFalloff", "Streak Falloff", 2.6, 0.3, 8),
        F("streakSoftness", "Streak Softness (%)", 45, 0, 100),
        F("streakChroma", "Streak Chroma (deg)", 25, -180, 180),
        C("tintColor", "Highlight Tint", "#FFF6E0"),
        F("tintAmount", "Tint Amount (%)", 18, 0, 100),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("twinkle", "Twinkle (%)", 0, 0, 100),
        F("twinkleSpeed", "Twinkle Speed (Hz)", 1.5, 0, 20),
        E("edgeMode", "Outside Image", EDGE_OPTS, 1),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Jewellery Sparkle", selStart=80, radius=300,
               streakIntensity=200, coreIntensity=140, twinkle=35,
               streakFalloff=2.0),
        preset("Soft Skin Highlights", selStart=55, radius=110,
               amount=75, streakIntensity=25, bloomIntensity=110,
               biasSat=95),
        preset("City Night Stars", selStart=60, radius=260, streakCount=4,
               streakChroma=55, tintColor="#BFE0FF", tintAmount=40),
        preset("Golden Hour Bloom", tintColor="#FFB35C", tintAmount=55,
               radius=220, amount=115, streakAngle=18, selStart=50),
        preset("Six-Point Snow Sparkle", streakCount=3,
               tintColor="#DDF2FF", tintAmount=40, radius=240,
               twinkle=55, twinkleSpeed=3),
        preset("Highlight Only Element", showMode=1, selStart=50,
               amount=170),
        preset("Subtle Product Sheen", selStart=74, radius=130,
               amount=70, streakIntensity=55, bloomIntensity=60),
        preset("Rainbow Star Filter", streakChroma=130, streakCount=4,
               radius=340, biasSat=150),
        preset("Anamorphic Single Streak", streakCount=1, streakAngle=90,
               radius=620, streakIntensity=170, bloomIntensity=45,
               tintColor="#9FD0FF", tintAmount=50),
        preset("Check Selection", showMode=2),
        preset("Dirty Lens Sparkle", selStart=52, radius=200,
               streakSoftness=85, bloomIntensity=120, grainAmount=14),
        preset("Soft Focus Star Glow", streakSoftness=92, radius=260,
               amount=95, bloomIntensity=140, gradeBrightness=106),
        preset("Concert Light Stars", selStart=48, streakCount=3,
               radius=420, streakChroma=70, pulseAmount=40,
               pulseSpeed=1.6, tintColor="#BFE0FF", tintAmount=45),
    ],
    [
        # 0.5x: soft-knee bright extract gated by the Selection.
        (0.5, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = own_down(aurea_source, uv, 1.0);
    return ownl_extract(c, uv, selStart * 0.01, selEnd * 0.01,
                        selClimax * 0.01, selSoften * 0.01,
                        selOffset * 0.01, softKnee, highlightClamp);
}
"""),
        # 0.25x: soft bright level the streaks are gathered from, so
        # streaks emanate only from real, already-blurred highlights.
        (0.25, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    return ownl_kernel(fxa, uv, 2.4, 0.0, 1.0, 0.0, edgeMode);
}
"""),
        # 1x: exponential-decay streak gather along each axis (both
        # directions), plus tent bloom and a tight sparkle core.
        (1.0, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    int axes = int(floor(streakCount + 0.5));
    int steps = int(clamp(40.0 / float(axes * 2), 4.0, 10.0));
    float decayK = streakFalloff * (1.15 - streakSoftness * 0.005);
    vec3 streaks = vec3(0.0);
    float streakA = 0.0;
    for (int k = 0; k < 6; ++k) {
        if (k >= axes) break;
        vec2 dir = fx_dir(streakAngle
                          + float(k) * 3.14159265 / float(axes));
        float tw = 1.0 + (twinkle * 0.01) * 0.55
            * sin(aurea.time.x * twinkleSpeed * 6.2831853
                  + fx_hash1(seed + float(k) * 7.13) * 6.2831853);
        vec3 axisSum = vec3(0.0);
        float axisA = 0.0;
        float wsum = 0.0;
        for (int i = 1; i <= 10; ++i) {
            if (i > steps) break;
            float t = float(i) / float(steps);
            float dist = radius * pow(t, 1.25);
            float w = exp(-decayK * t) * (1.0 - t * 0.35);
            vec2 off = fx_uv(dir * dist);
            vec4 sp = textureLod(fxb,
                own_edge_uv(uv + off, edgeMode), 0.0);
            vec4 sm = textureLod(fxb,
                own_edge_uv(uv - off, edgeMode), 0.0);
            vec3 sc = (sp.rgb + sm.rgb) * 0.5;
            sc = own_aberrate(sc, (streakChroma / 360.0) * (t - 0.3));
            axisSum += sc * w;
            axisA += (sp.a + sm.a) * 0.5 * w;
            wsum += w;
        }
        streaks += (axisSum / max(wsum, 1e-5)) * tw;
        streakA += (axisA / max(wsum, 1e-5)) * tw;
    }
    streaks /= float(axes);
    streakA /= float(axes);
    vec4 bloom = ownl_tent(fxb, uv, radius * 0.2 + 2.0, 0.0, 1.0, 0.0,
                           edgeMode);
    vec4 core = textureLod(fxa, uv, 0.0);
    vec4 eff;
    eff.rgb = streaks * (streakIntensity * 0.01) * 1.5
            + bloom.rgb * (bloomIntensity * 0.01)
            + core.rgb * (coreIntensity * 0.01) * 0.6;
    eff.a = clamp(streakA * (streakIntensity * 0.01)
                + bloom.a * (bloomIntensity * 0.01)
                + core.a * (coreIntensity * 0.01), 0.0, 1.0);
    eff.rgb = pow(max(eff.rgb, vec3(0.0)),
                  vec3(1.0 / max(gamma, 0.05)));
    eff.rgb *= amount * 0.01;
    eff.a = clamp(eff.a * (amount * 0.01), 0.0, 1.0);
    eff.rgb = mix(eff.rgb, eff.rgb * tintColor.rgb * 1.6,
                  tintAmount * 0.01);
    eff.rgb = ownl_bias(eff.rgb, biasHue, biasSat, biasLight);
    eff = ownl_chan(eff, chanR, chanG, chanB, chanA);
    float sel = own_selection(src, selStart * 0.01, selEnd * 0.01,
                              selClimax * 0.01, selSoften * 0.01,
                              selOffset * 0.01);
    return ownl_composite(src, eff, blendMode, opacity, showMode,
                          vec3(sel));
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
    "Radial zoom and spin blur gathered along an exponential "
    "distribution: holdout radius, contrast and gamma shaping, an "
    "aberrative mode spreading HSL hue along the streaks, and "
    "low/high colour balance.",
    [
        P("origin", "Origin", [0.5, 0.5]),
        F("intensity", "Intensity (%)", 48, 0, 300),
        F("strength", "Strength", 1.8, 0.1, 6),
        F("start", "Start (%)", 0, -100, 95),
        F("holdoutRadius", "Holdout Radius (px)", 70, 0, 1500),
        F("contrast", "Contrast (%)", 35, -100, 200),
        F("gamma", "Gamma", 1.6, 0.3, 3.5),
        E("mode", "Mode", ["Normal", "Aberrative"], 0),
        B("invertGradient", "Invert Gradient"),
        C("lowColor", "Low Colour", "#1B2A6B"),
        C("highColor", "High Colour", "#FFD9A0"),
        F("colorBalance", "Color Balance (%)", 0, -100, 100),
        F("colorAmount", "Low/High Amount (%)", 25, 0, 100),
        B("transparencySelection", "Transparency Selection"),
        B("gammaCorrection", "Gamma Correction", True),
        A("spinAngle", "Spin Angle", 12),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("holdoutFeather", "Holdout Feather (px)", 120, 0, 800),
        F("gradientAmount", "Aberrative Gradient (%)", 65, 0, 200),
        F("blurSaturation", "Saturation (%)", 108, 0, 300),
        F("blurBrightness", "Brightness (%)", 102, 0, 300),
        E("blendMode", "Blend Mode", BLEND_OPTS, 2),
        F("selectionStart", "Selection Lightness Start (%)", 0, 0, 100),
        F("selectionEnd", "Selection Lightness End (%)", 100, 0, 100),
        F("selectionSoftness", "Selection Softness (%)", 0, 0, 100),
        F("channelR", "Channel R (%)", 100, 0, 300),
        F("channelG", "Channel G (%)", 100, 0, 300),
        F("channelB", "Channel B (%)", 100, 0, 300),
        F("channelA", "Channel A (%)", 100, 0, 300),
        A("colorBiasHue", "Color Bias Hue"),
        F("colorBiasSaturation", "Color Bias Saturation (%)", 0, -100, 200),
        F("colorBiasLightness", "Color Bias Lightness (%)", 0, -100, 200),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Warp Speed Zoom", intensity=130, spinAngle=0,
               holdoutRadius=40, strength=2.6, quality=3),
        preset("Vortex Spin", intensity=18, spinAngle=85,
               holdoutRadius=30, strength=1.2),
        preset("Zoom Spin Combo", intensity=80, spinAngle=45,
               holdoutRadius=90, contrast=55),
        preset("Aberrative Rainbow Streaks", mode=1, gradientAmount=110,
               intensity=85, spinAngle=20, colorAmount=10),
        preset("Aberrative Inverted Gradient", mode=1,
               invertGradient=True, gradientAmount=90, intensity=70),
        preset("Protected Subject Zoom", holdoutRadius=260,
               holdoutFeather=220, intensity=95, spinAngle=6),
        preset("Subtle Motion Energy", intensity=16, spinAngle=4,
               holdoutRadius=120, opacity=85),
        preset("Highlight Streaks Only", selectionStart=55,
               selectionEnd=100, selectionSoftness=35, intensity=110,
               blendMode=0),
        preset("Shadow Colour Zoom", lowColor="#0E2A6E",
               highColor="#FFFFFF", colorAmount=55, colorBalance=-30,
               intensity=65),
        preset("Golden Hour Radial", highColor="#FFB35C",
               lowColor="#2A1B4D", colorAmount=60, colorBalance=35,
               bloomAmount=55),
        preset("Transparency Selected Blur", transparencySelection=True,
               intensity=90, spinAngle=16),
        preset("Hard Contrast Speed Lines", contrast=130, gamma=2.4,
               strength=3.4, intensity=105, quality=3),
        preset("Dreamy Soft Zoom", contrast=-35, gamma=0.8,
               strength=0.7, intensity=55, spinAngle=10,
               grainAmount=12, vignetteAmount=35),
    ],
    [
        (1.0, OWN_COMMON + OWN_PYR + OWNG_PLANE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_base = fx_straight(q_src);
    vec2 q_px = fx_px(uv);
    vec2 q_ctr = fx_px(origin);
    vec2 q_rel = q_px - q_ctr;
    float q_dist = length(q_rel);
    float q_hold = smoothstep(holdoutRadius,
                              holdoutRadius + max(holdoutFeather, 1.0),
                              q_dist);
    int q_taps = own_taps(quality);
    float q_log_r = log(1.0 + (intensity * 0.01) * 1.6);
    float q_start_k = clamp(start * 0.01, -0.6, 0.92);
    float q_norm = 1.0 - exp(-max(strength, 0.01));
    int q_mode = int(floor(mode + 0.5));
    float q_grad = (gradientAmount * 0.01) * 0.45
                 * (invertGradient > 0.5 ? -1.0 : 1.0);
    vec4 q_sum = vec4(0.0);
    float q_wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= q_taps) break;
        float q_t = (float(i) + 0.5) / float(q_taps);
        // Exponential sample distribution: dense near the original.
        float q_u = (1.0 - exp(-max(strength, 0.01) * q_t)) / q_norm;
        float q_uu = q_start_k + (1.0 - q_start_k) * q_u;
        float q_k = exp(-q_log_r * q_uu);
        vec2 q_pos = q_ctr + fx_rot(q_rel * q_k, spinAngle * q_u);
        vec4 q_c = fx_straight(fx_src(fx_uv(q_pos)));
        if (gammaCorrection > 0.5) {
            q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(2.2));
        }
        if (q_mode == 1) {
            q_c.rgb = own_aberrate(q_c.rgb, (q_u - 0.5) * q_grad);
        }
        float q_w = exp(-(contrast * 0.01) * 2.2 * q_u)
                  * pow(max(1.0 - q_u, 0.02), (gamma - 1.0) * 0.8);
        q_sum += vec4(q_c.rgb * q_c.a, q_c.a) * q_w;
        q_wsum += q_w;
    }
    vec4 q_eff = owng_unpremult(q_sum / max(q_wsum, 1e-5));
    if (gammaCorrection > 0.5) {
        q_eff.rgb = pow(max(q_eff.rgb, vec3(0.0)), vec3(1.0 / 2.2));
    }
    vec3 q_tinted = own_low_high(q_eff.rgb, lowColor.rgb, highColor.rgb,
                                 colorBalance * 0.01);
    q_eff.rgb = mix(q_eff.rgb, q_tinted, colorAmount * 0.01);
    q_eff.rgb = own_sat(max(q_eff.rgb * (blurBrightness * 0.01), vec3(0.0)),
                        blurSaturation * 0.01);
    q_eff = owng_bias(q_eff,
        vec4(channelR, channelG, channelB, channelA) * 0.01,
        colorBiasHue, colorBiasSaturation, colorBiasLightness);
    float q_sel = own_selection(q_src, selectionStart * 0.01,
                                selectionEnd * 0.01,
                                selectionClimax * 0.01,
                                selectionSoftness * 0.01,
                                selectionOffset * 0.01);
    if (transparencySelection > 0.5) q_sel *= q_src.a;
    float q_k = q_hold * q_sel * (opacity * 0.01)
              * (1.0 - blendWithOriginal * 0.01);
    vec3 q_blended = fx_blend(q_base.rgb, max(q_eff.rgb, vec3(0.0)),
                              own_blend_mode(blendMode));
    vec4 q_out = vec4(mix(q_base.rgb, q_blended, q_k),
                      mix(q_base.a, q_eff.a, q_k));
    return fx_out(q_out);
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
    "Volumetric light rays marched from an origin through the bright, "
    "transparent parts of the layer: occlusion-aware jittered sampling "
    "at quarter resolution, ray length and radius falloff, low/high "
    "colour balance and transparency selection.",
    [
        P("origin", "Origin", [0.5, 0.3]),
        F("intensity", "Intensity (%)", 120, 0, 400),
        F("rayLength", "Ray Length (%)", 90, 0, 200),
        F("radius", "Radius (px)", 1400, 100, 4000),
        F("contrast", "Contrast (%)", 105, 20, 300),
        F("gamma", "Gamma", 1.05, 0.3, 3),
        E("mode", "Mode", ["Smooth", "Fast"], 0),
        C("lowColor", "Low Color", "#B99B78"),
        C("highColor", "High Color", "#FFF3DC"),
        F("balance", "Color Balance (%)", 0, -100, 100),
        E("blendMode", "Blend Mode", ownl_BLEND_OPTS, 0),
        E("showMode", "Show",
          ["Normal", "Rays Only", "Transparency Selection"], 0),
        F("transStart", "Transparency: Start (%)", 0, 0, 100),
        F("transEnd", "Transparency: End (%)", 100, 0, 100),
        F("transClimax", "Transparency: Climax (%)", 50, 0, 100),
        F("transSoften", "Transparency: Soften (%)", 0, 0, 100),
        F("threshold", "Source Threshold (%)", 38, 0, 100),
        F("softKnee", "Soft Knee (%)", 40, 0, 100),
        F("biasHue", "Color Bias: Hue (deg)", 0, -180, 180),
        F("biasSat", "Color Bias: Saturation (%)", 100, 0, 300),
        F("biasLight", "Color Bias: Lightness (%)", 100, 0, 300),
        F("chanR", "Channel Control: Red (%)", 100, 0, 300),
        F("chanG", "Channel Control: Green (%)", 100, 0, 300),
        F("chanB", "Channel Control: Blue (%)", 100, 0, 300),
        F("chanA", "Channel Control: Alpha (%)", 100, 0, 300),
        F("occlusion", "Occlusion by Layer (%)", 45, 0, 100),
        E("quality", "Quality", ownl_QUALITY_OPTS, 1),
        F("jitter", "Sample Jitter (%)", 60, 0, 100),
        F("rayDecay", "Ray Decay", 1.1, 0, 4),
        F("sourceSoftness", "Source Softness (px)", 6, 0, 60),
        F("smoothRadius", "Smooth Radius (px)", 4, 0, 24),
        F("centreGlow", "Centre Glow (%)", 55, 0, 300),
        F("centreGlowSize", "Centre Glow Size (px)", 150, 1, 900),
        F("dustAmount", "Dust Modulation (%)", 22, 0, 100),
        F("dustScale", "Dust Scale", 3.2, 0.2, 20),
        F("dustSpeed", "Dust Drift Speed", 0.12, -2, 2),
        F("shaftAmount", "Shaft Modulation (%)", 0, 0, 100),
        F("shaftFrequency", "Shaft Frequency", 9, 1, 40),
        F("opacity", "Opacity (%)", 100, 0, 100),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("God Rays Through Window", origin=[0.78, 0.18],
               rayLength=105, intensity=145, threshold=32),
        preset("Forest Canopy Shafts", origin=[0.35, 0.08],
               lowColor="#6E8A4E", highColor="#E8FFC9", shaftAmount=55,
               shaftFrequency=13, dustAmount=50, threshold=46),
        preset("Stage Spotlight Haze", origin=[0.5, 0.05],
               centreGlow=120, intensity=130, threshold=52,
               lowColor="#5A6E8A", highColor="#E2F0FF"),
        preset("Underwater Light Shafts", lowColor="#2E6E7E",
               highColor="#C9F4FF", dustAmount=45, dustSpeed=0.3,
               rayDecay=0.7, rayLength=110),
        preset("Subtle Atmosphere", intensity=50, threshold=28,
               centreGlow=25, opacity=80),
        preset("Dramatic Cathedral Rays", intensity=185, contrast=130,
               threshold=50, centreGlow=95, rayDecay=1.5),
        preset("Rays Only Element", showMode=1, intensity=150),
        preset("Check Transparency Selection", showMode=2,
               transStart=25, transSoften=60),
        preset("Transparent Cutout Rays", transStart=35, transEnd=100,
               transClimax=80, transSoften=55, occlusion=80,
               intensity=150),
        preset("Fast Preview Rays", mode=1, quality=1, jitter=85),
        preset("Foggy Morning Rays", lowColor="#9AA8AE",
               highColor="#F2F6F4", intensity=85, threshold=28,
               sourceSoftness=26, smoothRadius=10,
               gradeBrightness=104),
        preset("Warm Sunset Shafts", origin=[0.82, 0.3],
               lowColor="#A85A30", highColor="#FFE3B0", balance=25,
               shaftAmount=40, shaftFrequency=7, dustAmount=35),
        preset("Hard Cathedral Shafts", shaftAmount=55, shaftFrequency=5,
               sourceSoftness=1, smoothRadius=1, intensity=195,
               contrast=140, threshold=54, vignetteAmount=45),
    ],
    [
        # 0.25x: light-source buffer. Bright extract gated by the
        # transparency selection; alpha carries per-pixel occlusion.
        (0.25, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float softR = clamp(sourceSoftness * 0.35, 0.5, 24.0);
    vec4 c = own_down(aurea_source, uv, softR);
    vec4 bright = ownl_bright(c, threshold, softKnee, 3.0);
    float trans = ownl_range_select(1.0 - c.a,
                                    (transStart + transOffset) * 0.01,
                                    (transEnd + transOffset) * 0.01,
                                    transClimax * 0.01,
                                    transSoften * 0.01);
    return vec4(bright.rgb * trans, c.a);
}
"""),
        # 0.25x: radial march from each pixel toward the origin.
        # Illumination decays with distance and is eaten by opaque
        # samples along the way (occlusion); start is jittered per
        # pixel so sample banding breaks up into fine grain.
        (0.25, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    int samples = 32;
    if (quality < 0.5) samples = 16;
    else if (quality < 1.5) samples = 24;
    else if (quality > 2.5) samples = 48;
    vec2 delta = (uv - origin) * (rayLength * 0.01) / float(samples);
    float jit = fx_hash(fx_px(uv) + vec2(seed, seed * 0.37));
    vec2 coord = uv - delta * jit * (jitter * 0.01);
    float occStep = pow(max(1.0 - occlusion * 0.01 * 0.85, 0.01),
                        1.0 / float(samples));
    float decayStep = exp(-rayDecay / float(samples));
    float illum = 1.0;
    vec3 sum = vec3(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 48; ++i) {
        if (i >= samples) break;
        coord -= delta;
        vec4 s = textureLod(fxa, coord, 0.0);
        illum *= mix(1.0, occStep, clamp(s.a, 0.0, 1.0));
        sum += s.rgb * illum;
        wsum += illum;
        illum *= decayStep;
    }
    vec3 rays = (sum / max(wsum, 1e-5)) * 1.5;
    float distPx = length(fx_px(uv) - fx_px(origin));
    float radK = pow(clamp(1.0 - distPx / max(radius, 1.0), 0.0, 1.0),
                     1.35);
    rays *= radK * (0.75 + 0.45 * exp(-distPx / max(radius * 0.35, 1.0)));
    return vec4(rays, clamp(fx_luma(rays), 0.0, 1.0));
}
"""),
        # 0.25x: Smooth mode tent-blurs the march result; Fast mode
        # passes it through untouched.
        (0.25, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    if (mode > 0.5) return textureLod(fxb, uv, 0.0);
    return own_tent(fxb, uv, max(smoothRadius, 0.01));
}
"""),
        # 1x: upscale tent, contrast/gamma shaping, low/high colour
        # balance, centre glow, dust and shaft modulation, blend.
        (1.0, OWN_COMMON + OWN_EDGE + OWN_PYR + ownl_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    vec4 rays4 = own_tent(fxc, uv, 3.0);
    vec3 rays = pow(max(rays4.rgb, vec3(0.0)),
                    vec3((contrast * 0.01) / max(gamma, 0.05)));
    rays = own_low_high(rays, lowColor.rgb, highColor.rgb,
                        balance * 0.01);
    rays *= intensity * 0.01;
    float distPx = length(fx_px(uv) - fx_px(origin));
    float glowD = distPx / max(centreGlowSize, 1.0);
    rays += highColor.rgb * exp(-glowD * glowD * 1.8)
          * (centreGlow * 0.01) * 0.5 * (intensity * 0.01);
    float dust = fx_fbm(uv * dustScale * 4.0
        + vec2(aurea.time.x * dustSpeed, seed * 0.01), 4);
    rays *= 1.0 + (dust - 0.5) * (dustAmount * 0.01) * 1.6;
    if (shaftAmount > 0.5) {
        float shaftAng = atan(uv.y - origin.y, uv.x - origin.x);
        float shaft = 0.5 + 0.5 * sin(shaftAng * shaftFrequency
                                      + seed * 0.61);
        rays *= 1.0 - (shaftAmount * 0.01) * 0.75 * (1.0 - shaft);
    }
    rays = ownl_bias(max(rays, vec3(0.0)), biasHue, biasSat, biasLight);
    vec4 eff = ownl_chan(vec4(rays, rays4.a), chanR, chanG, chanB, chanA);
    float trans = ownl_range_select(1.0 - src.a,
                                    (transStart + transOffset) * 0.01,
                                    (transEnd + transOffset) * 0.01,
                                    transClimax * 0.01,
                                    transSoften * 0.01);
    return ownl_composite(src, eff, blendMode, opacity, showMode,
                          vec3(trans));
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
    "Constant-radius camera defocus: a shaped aperture (round, bladed, "
    "square, triangle or a custom aperture image) gathers the whole frame "
    "with highlight-boosted bokeh, background distortion through "
    "semi-transparent areas and border growing so edges do not darken.",
    [
        F("radius", "Blur Radius (px)", 34, 0, 250),
        E("irisShape", "Aperture Shape", OWNB_SHAPE_OPTS, 2),
        A("irisRotation", "Aperture Rotation"),
        L("apertureLayer", "Custom Aperture Image"),
        F("highlightBoost", "Highlight Boost (%)", 160, 0, 500),
        F("highlightThreshold", "Highlight Threshold (%)", 55, 0, 100),
        B("gammaCorrection", "Gamma Correction (Linear Light)", True),
        F("backgroundDistortion", "Background Distortion (%)", 45, -100, 200),
        F("borderGrow", "Border Growing (px)", 48, 0, 400),
        E("viewMode", "View", ["Result", "Alpha", "Aperture Shape"], 0),
        F("apertureImageAmount", "Aperture Image Amount (%)", 100, 0, 100),
        F("apertureAspect", "Aperture Aspect (%)", 100, 20, 300),
        F("bokehEdgeBright", "Bokeh Edge Brightness (%)", 35, 0, 250),
        F("onionRing", "Onion Ring Bokeh (%)", 0, 0, 100),
        F("highlightSaturation", "Highlight Saturation (%)", 120, 0, 300),
        F("chromaticFringe", "Chromatic Fringe (%)", 12, 0, 100),
        F("apertureEdgeSoftness", "Aperture Edge Softness (%)", 18, 0, 100),
        F("distortionRadius", "Distortion Sample Radius (px)", 18, 1, 120),
        A("distortionAngle", "Distortion Direction"),
        E("alphaMode", "Alpha Mode",
          ["Blur Alpha", "Keep Original Alpha", "Grow Alpha"], 0),
        F("alphaGrow", "Alpha Growing (%)", 40, 0, 200),
        C("borderColour", "Border Colour", "#000000"),
        F("borderColourAmount", "Border Colour Amount (%)", 0, 0, 100),
        C("bokehTint", "Bokeh Tint", "#FFFFFF"),
        F("bokehTintAmount", "Bokeh Tint Amount (%)", 0, 0, 100),
        F("saturation", "Saturation (%)", 106, 0, 300),
        E("quality", "Quality", QUALITY_OPTS, 1),
        F("opacity", "Opacity (%)", 100, 0, 100),
        F("blendWithOriginal", "Blend With Original (%)", 0, 0, 100),
        F("highlightClamp", "Highlight Clamp", 3.0, 0.2, 8),
        F("tapJitter", "Tap Jitter (%)", 35, 0, 100),
        F("apertureSpinSpeed", "Aperture Spin Speed (deg/s)", 0, -180, 180),
        F("focusPullAmount", "Focus Pull Animation (%)", 0, 0, 100),
        F("focusPullSpeed", "Focus Pull Speed (Hz)", 0.2, 0, 5),
        I("seed", "Random Seed", 7, 0, 999),
    ],
    [
        preset("Default"),
        preset("Soft Portrait Defocus", radius=46, irisShape=0,
               highlightBoost=110, apertureEdgeSoftness=42, saturation=102),
        preset("Hexagonal Night Bokeh", radius=52, irisShape=2,
               highlightBoost=320, highlightThreshold=42,
               bokehEdgeBright=85),
        preset("Square Aperture Graphic", radius=40, irisShape=4,
               irisRotation=12, highlightBoost=200, saturation=125),
        preset("Triangle Bokeh Party", radius=48, irisShape=5,
               highlightBoost=280, highlightSaturation=160,
               apertureSpinSpeed=6),
        preset("Anamorphic Oval Defocus", apertureAspect=52, radius=62,
               irisShape=3, chromaticFringe=36, highlightBoost=210),
        preset("Soap Bubble Discs", bokehEdgeBright=200, onionRing=32,
               radius=50, apertureEdgeSoftness=4, highlightBoost=180),
        preset("Heavy Background Distortion", backgroundDistortion=150,
               distortionRadius=34, radius=44, alphaMode=2, alphaGrow=90),
        preset("No Border Grow Dark Edges", borderGrow=0, radius=42,
               borderColourAmount=55, borderColour="#101018"),
        preset("Grown Border Plate", borderGrow=220, radius=70,
               alphaMode=2, alphaGrow=120),
        preset("Dreamy Focus Pull", focusPullAmount=65, focusPullSpeed=0.14,
               radius=54, bloomAmount=40, gradeTemperature=16),
        preset("Gamma Space Vintage Blur", gammaCorrection=False, radius=44,
               onionRing=55, grainAmount=18, vignetteAmount=38,
               gradeSaturation=88),
        preset("Warm Highlight Wash", bokehTint="#FFB35C",
               bokehTintAmount=62, highlightBoost=250, saturation=120,
               bloomAmount=52),
        preset("Check Aperture Shape", viewMode=2),
    ],
    [
        (1.0, OWN_COMMON + OWN_PYR + OWNB_BASE + OWNB_TAP + _OWNB_OOF + r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = fx_src(uv);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) {
        return fx_out(vec4(vec3(src.a), max(src.a, 0.001)));
    }
    if (vm == 2) {
        vec2 p = (uv - vec2(0.5)) * 2.0;
        p.x /= max(apertureAspect * 0.01, 0.05);
        float rr = length(p);
        float shape_r = own_aperture_r(atan(p.y, p.x), irisShape,
                                       -irisRotation);
        float mask = smoothstep(1.0, 0.96, rr / max(shape_r, 0.01));
        vec3 col = vec3(mask);
        if (apertureLayer_connected) {
            vec2 auv = clamp(fx_rot(p, -irisRotation) * 0.5 + 0.5,
                             vec2(0.0), vec2(1.0));
            col = mix(col, textureLod(apertureLayer, auv, 0.0).rgb,
                      apertureImageAmount * 0.01);
        }
        return fx_out(vec4(col, 1.0));
    }
    vec4 gathered = ownb_oof(uv, own_taps(quality));
    vec4 straight = fx_straight(gathered);
    straight.rgb = mix(straight.rgb, straight.rgb * bokehTint.rgb * 1.6,
                       bokehTintAmount * 0.01);
    straight.rgb = own_sat(straight.rgb, saturation * 0.01);
    vec4 base = fx_straight(src);
    float k = (opacity * 0.01) * (1.0 - blendWithOriginal * 0.01);
    vec3 col = mix(base.rgb, straight.rgb, k);
    float a = mix(src.a, straight.a, k);
    int am = int(floor(alphaMode + 0.5));
    if (am == 1) a = src.a;
    if (am == 2) a = clamp(max(a, src.a)
                           * (1.0 + (alphaGrow * 0.01) * 0.6
                              * (1.0 - src.a)), 0.0, 1.0);
    a = clamp(a + (alphaGrow * 0.01) * 0.25 * straight.a * (1.0 - src.a)
              * k, 0.0, 1.0);
    return fx_out(vec4(col, a));
}
"""),
    ],
    margin=768,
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
    assert 90 <= len(p["params"]) <= 160, (p["slug"], len(p["params"]))
    assert len(p["presets"]) == 14, p["slug"]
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



def write_aep_mapping():
    """docs/aep/mine_frischluft.json. No public AE matchNames were found
    for Frischluft effects (searched 2026-12-19), so aeMatchName is null
    rather than invented; aeLabel records the manual label for originals.
    scale: AE value = AUREA value * scale (selection/focal grey levels
    are 0-255 in AE, percent here)."""
    out = []
    for p in PLUGINS:
        orig = set(ORIGINAL_ORDER.get(p["slug"], []))
        comp = {q["id"] for q in _completion_params(p["slug"])}
        entries = []
        for q in p["params"]:
            label = q["label"]
            unit = None
            if label.endswith(")") and "(" in label:
                unit = label[label.rfind("(") + 1:-1]
            scale = 2.55 if q["id"].startswith(
                ("sel", "selection", "trans", "focalPoint")) \
                and q["type"] == "float" else 1
            entries.append({
                "id": q["id"], "aeMatchName": None,
                "aeLabel": AE_LABELS.get(q["id"]),
                "unit": unit, "scale": scale,
                "extension": q["id"] not in orig and q["id"] not in comp,
            })
        out.append({
            "pluginId": f"community.frischluft.{p['slug']}",
            "slug": p["slug"], "aeMatchName": None, "aeName": p["name"],
            "matchNameVerified": False,
            "matchNameConfidence": "no public matchName found; "
                "needs sample AEP verification",
            "params": entries,
        })
    path = ROOT / "docs" / "aep" / "mine_frischluft.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"aep mapping: {path.relative_to(ROOT)} ({len(out)} effects)")


def main():
    targets = ["fxa", "fxb", "fxc", "fxd", "fxe"]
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
                entry["inputs"] = {t: t for t in targets[:i]}
            if i < n - 1:
                entry["target"] = targets[i]
            passes.append(entry)
            if i == n - 1:
                assert body.count("vec4 aurea_main(vec2 uv)") == 1, p["slug"]
                body = body.replace("vec4 aurea_main(vec2 uv)",
                                    "vec4 own_effect_main(vec2 uv)")
                finish = OWN_FINISH.replace("vec4 aurea_main(vec2 uv)",
                                            "vec4 v3_finish_main(vec2 uv)")
                body = (body.rstrip() + "\n" + finish + v3_post_glsl(p["slug"])
                        + "\nvec4 aurea_main(vec2 uv) {\n"
                        + "    return v3_post(v3_finish_main(uv), uv);\n}\n")
            text = (f"// {p['name']} - {shader}\n"
                    f"// Generated by tools/batches/frischluft.py; "
                    f"edit that generator, not this file.\n"
                    + SHARED.rstrip() + "\n" + body.strip() + "\n")
            (folder / shader).write_text(text, encoding="utf-8")
        manifest = {
            "aureaPlugin": 3.1,
            "id": f"community.frischluft.{p['slug']}",
            "version": "3.0.0",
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
    write_aep_mapping()


if __name__ == "__main__":
    main()
