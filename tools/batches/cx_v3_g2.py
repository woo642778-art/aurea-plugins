#!/usr/bin/env python3
"""V3 PASS group 2: BorisFX Continuum (14 plugins).

Original BCC/BCC+ control sets FIRST (exact documented labels/order where
Boris docs give them; defaults/ranges are documented only rarely, so most
are sensible promo values -- mapping marks them unverified), then a shared
functional extension pipeline (matte / lift-gamma-gain per channel / hue
ranges / detail / glow / transform / animation / output), each section
gated by a visible_if toggle, neutral defaults. Total 80-160 params.
Final pass: aurea_main wraps cxv3_core with the extension pipeline.
14 presets, Default = all defaults explicitly. Version 3.0.0.
Idempotent: fully deterministic regeneration of the 14 target folders
plus docs/aep/continuum_g2.json. Touches nothing else.
Sources: Boris FX Continuum documentation pages per effect (see mapping).
"""
import json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "claude-src"
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")
VERSION = "3.0.0"

def F(i, l, d, lo, hi, vis=None, unit=None, ae=None):
    p = {"id": i, "type": "float", "label": l, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = unit; p["_ae"] = ae or l
    return p
def I(i, l, d, lo, hi, vis=None, unit=None, ae=None):
    p = {"id": i, "type": "int", "label": l, "default": d, "min": lo, "max": hi}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = unit; p["_ae"] = ae or l
    return p
def B(i, l, d=False, vis=None, ae=None):
    p = {"id": i, "type": "bool", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = None; p["_ae"] = ae or l
    return p
def E(i, l, opts, d=0, vis=None, ae=None):
    p = {"id": i, "type": "enum", "label": l, "options": opts, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = None; p["_ae"] = ae or l
    return p
def C(i, l, d, vis=None, ae=None):
    p = {"id": i, "type": "color", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = None; p["_ae"] = ae or l
    return p
def P(i, l, d, vis=None, ae=None):
    p = {"id": i, "type": "point", "label": l, "default": d}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = "uv"; p["_ae"] = ae or l
    return p
def A(i, l, d=0, vis=None, ae=None):
    p = {"id": i, "type": "angle", "label": l, "default": d, "min": -360, "max": 360}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = "deg"; p["_ae"] = ae or l
    return p
def L(i, l, vis=None, ae=None):
    p = {"id": i, "type": "layerImage", "label": l}
    if vis: p["visible_if"] = {"param": vis, "equals": True}
    p["_unit"] = None; p["_ae"] = ae or l
    return p

BLEND = ["Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light",
         "Hard Light", "Darken", "Lighten", "Difference", "Exclusion", "Subtract"]
APPLY = BLEND + ["None"]
EDGE = ["Transparent", "Extend Edge Pixels", "Wrap Around", "Mirror"]
GPU = ["Default", "16 Bit Float", "32 Bit Float", "Disabled"]

# ---------------- extension pipeline params (neutral defaults) ----------------
def ext_params():
    P_ = []
    P_ += [B("xMatteShow", "Matte: Show Section"),
           E("xMatteMode", "Matte: Mode", ["Off", "Shape", "Luma Range", "Chroma", "Layer"], 0, "xMatteShow"),
           L("xMatteLayer", "Matte: Layer", "xMatteShow"),
           P("xMatteCenter", "Matte: Center", [0.5, 0.5], "xMatteShow"),
           F("xMatteRadius", "Matte: Radius (%)", 60, 1, 200, "xMatteShow", "%"),
           F("xMatteFeather", "Matte: Feather (%)", 25, 0, 100, "xMatteShow", "%"),
           B("xMatteInvert", "Matte: Invert", False, "xMatteShow"),
           F("xMatteLumaLo", "Matte: Luma Low (%)", 0, 0, 100, "xMatteShow", "%"),
           F("xMatteLumaHi", "Matte: Luma High (%)", 100, 0, 100, "xMatteShow", "%"),
           C("xMatteChroma", "Matte: Chroma Color", "#00FF00", "xMatteShow"),
           F("xMatteChromaTol", "Matte: Chroma Tolerance (%)", 25, 0, 100, "xMatteShow", "%"),
           F("xMatteChromaSoft", "Matte: Chroma Softness (%)", 20, 0, 100, "xMatteShow", "%")]
    P_ += [B("xGradeShow", "Grade: Show Section")]
    for ch in "RGB":
        nm = {"R": "Red", "G": "Green", "B": "Blue"}[ch]
        P_.append(F("xLift" + ch, "Grade: Lift " + nm, 0, -0.5, 0.5, "xGradeShow"))
    for ch in "RGB":
        nm = {"R": "Red", "G": "Green", "B": "Blue"}[ch]
        P_.append(F("xGamma" + ch, "Grade: Gamma " + nm, 1, 0.1, 4, "xGradeShow"))
    for ch in "RGB":
        nm = {"R": "Red", "G": "Green", "B": "Blue"}[ch]
        P_.append(F("xGain" + ch, "Grade: Gain " + nm, 1, 0, 4, "xGradeShow"))
    P_ += [F("xTemp", "Grade: Temperature (%)", 0, -100, 100, "xGradeShow", "%"),
           F("xTint", "Grade: Tint (%)", 0, -100, 100, "xGradeShow", "%"),
           F("xContrast", "Grade: Contrast (%)", 0, -100, 200, "xGradeShow", "%"),
           F("xSaturation", "Grade: Saturation (%)", 0, -100, 200, "xGradeShow", "%"),
           F("xVibrance", "Grade: Vibrance (%)", 0, -100, 200, "xGradeShow", "%")]
    P_ += [B("xHueShow", "Hue Ranges: Show Section")]
    for nm in ["Reds", "Yellows", "Greens", "Cyans", "Blues", "Magentas"]:
        P_.append(F("xHue" + nm, "Hue: " + nm + " Shift (deg)", 0, -180, 180, "xHueShow", "deg"))
    for nm in ["Reds", "Yellows", "Greens", "Cyans", "Blues", "Magentas"]:
        P_.append(F("xSat" + nm, "Hue: " + nm + " Saturation (%)", 0, -100, 200, "xHueShow", "%"))
    P_ += [F("xHueWidth", "Hue: Range Width (deg)", 60, 10, 180, "xHueShow", "deg")]
    P_ += [B("xDetailShow", "Detail: Show Section"),
           F("xDetailAmt", "Detail: Amount (%)", 0, -200, 300, "xDetailShow", "%"),
           F("xDetailRadius", "Detail: Radius (px)", 2, 0.25, 32, "xDetailShow", "px"),
           F("xDetailThresh", "Detail: Threshold (%)", 0, 0, 50, "xDetailShow", "%"),
           F("xClarity", "Detail: Clarity (%)", 0, -100, 200, "xDetailShow", "%"),
           F("xEdgeProtect", "Detail: Edge Protection (%)", 0, 0, 100, "xDetailShow", "%")]
    P_ += [B("xGlowShow", "Glow: Show Section"),
           F("xGlowAmt", "Glow: Amount (%)", 0, 0, 300, "xGlowShow", "%"),
           F("xGlowRadius", "Glow: Radius (px)", 32, 1, 256, "xGlowShow", "px"),
           F("xGlowThresh", "Glow: Threshold (%)", 60, 0, 100, "xGlowShow", "%"),
           F("xGlowSoft", "Glow: Softness (%)", 40, 0, 100, "xGlowShow", "%"),
           C("xGlowColor", "Glow: Color", "#FFFFFF", "xGlowShow"),
           F("xGlowTintAmt", "Glow: Tint Amount (%)", 0, 0, 100, "xGlowShow", "%")]
    P_ += [B("xXformShow", "Transform: Show Section"),
           F("xOffsetX", "Transform: Offset X (px)", 0, -1000, 1000, "xXformShow", "px"),
           F("xOffsetY", "Transform: Offset Y (px)", 0, -1000, 1000, "xXformShow", "px"),
           F("xScale", "Transform: Scale (%)", 100, 10, 400, "xXformShow", "%"),
           A("xRotate", "Transform: Rotation (deg)", 0, "xXformShow"),
           P("xAnchor", "Transform: Anchor", [0.5, 0.5], "xXformShow"),
           B("xFlipX", "Transform: Flip Horizontal", False, "xXformShow"),
           B("xFlipY", "Transform: Flip Vertical", False, "xXformShow")]
    P_ += [B("xAnimShow", "Animation: Show Section"),
           F("xAnimSpeed", "Animation: Speed (x)", 1, 0, 4, "xAnimShow", "x"),
           F("xAnimPhase", "Animation: Phase (s)", 0, -10, 10, "xAnimShow", "s"),
           F("xPulseAmt", "Animation: Pulse Amount (%)", 0, 0, 100, "xAnimShow", "%"),
           F("xPulseSpeed", "Animation: Pulse Speed (Hz)", 1, 0.01, 10, "xAnimShow", "Hz"),
           I("xSeed", "Animation: Seed", 7, 0, 999, "xAnimShow")]
    P_ += [B("xOutShow", "Output: Show Section"),
           F("xOpacity", "Output: Opacity (%)", 100, 0, 100, "xOutShow", "%"),
           F("xMixOriginal", "Output: Mix with Original (%)", 0, 0, 100, "xOutShow", "%"),
           E("xBlendMode", "Output: Blend Mode", BLEND, 0, "xOutShow"),
           F("xBlendAmt", "Output: Blend Amount (%)", 100, 0, 100, "xOutShow", "%"),
           F("xAlphaScale", "Output: Alpha Scale (%)", 100, 0, 200, "xOutShow", "%"),
           E("xCompareMode", "Output: Compare Mode", ["Off", "Side By Side", "Wipe"], 0, "xOutShow"),
           F("xComparePos", "Output: Compare Position (%)", 50, 0, 100, "xOutShow", "%"),
           E("xEdgeMode", "Output: Edge Mode", EDGE, 1, "xOutShow"),
           E("xQuality", "Output: Quality", ["Fast", "Medium", "High", "Ultra"], 2, "xOutShow"),
           B("xViewMatte", "Output: View Matte", False, "xOutShow")]
    return P_

HELPERS = r"""
// ---- cx v3 common helpers (own maths) ----
vec2 cxv3_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2) return fract(q_uv);
    if (q_m == 3) { vec2 q_w = mod(q_uv, vec2(2.0)); return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w)); }
    return q_uv;
}
vec4 cxv3_src(vec2 q_uv) { return fx_src(q_uv); }
vec4 cxv3_straight(vec2 q_uv) { return fx_straight(fx_src(q_uv)); }
vec3 cxv3_sat(vec3 q_c, float q_a) { float q_l = fx_luma(q_c); return max(mix(vec3(q_l), q_c, q_a), vec3(0.0)); }
vec3 cxv3_hue(vec3 q_c, float q_rad) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_rad / 6.2831853);
    return fx_hsv2rgb(q_h);
}
int cxv3_taps() { int q = int(floor(xQuality + 0.5)); return q == 0 ? 12 : (q == 1 ? 20 : (q == 2 ? 32 : 48)); }
vec4 cxv3_blur(vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return fx_src(q_uv);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += fx_src(q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t))) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 cxv3_blur_tex(sampler2D q_s, vec2 q_uv, float q_radius) {
    if (q_radius < 0.5) return textureLod(q_s, q_uv, 0.0);
    int q_taps = cxv3_taps(); vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_wt = exp(-2.2 * q_t);
        q_sum += textureLod(q_s, q_uv + fx_uv(vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t)), 0.0) * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
float cxv3_edge(vec2 q_uv, float q_scale) {
    vec2 q_e = fx_uv(vec2(q_scale));
    float q_tl = fx_luma(fx_src(q_uv + vec2(-q_e.x, -q_e.y)).rgb);
    float q_tc = fx_luma(fx_src(q_uv + vec2(0.0, -q_e.y)).rgb);
    float q_tr = fx_luma(fx_src(q_uv + vec2(q_e.x, -q_e.y)).rgb);
    float q_ml = fx_luma(fx_src(q_uv + vec2(-q_e.x, 0.0)).rgb);
    float q_mr = fx_luma(fx_src(q_uv + vec2(q_e.x, 0.0)).rgb);
    float q_bl = fx_luma(fx_src(q_uv + vec2(-q_e.x, q_e.y)).rgb);
    float q_bc = fx_luma(fx_src(q_uv + vec2(0.0, q_e.y)).rgb);
    float q_br = fx_luma(fx_src(q_uv + vec2(q_e.x, q_e.y)).rgb);
    return length(vec2((q_tr + 2.0*q_mr + q_br) - (q_tl + 2.0*q_ml + q_bl),
                       (q_bl + 2.0*q_bc + q_br) - (q_tl + 2.0*q_tc + q_tr)));
}
float cxv3_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_c.r; if (q_m == 2) return q_c.g; if (q_m == 3) return q_c.b;
    if (q_m == 4) return q_c.a;
    return fx_luma(q_c.rgb);
}
vec3 cxv3_apply(vec3 q_base, vec3 q_top, float q_mode, float q_mix) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m >= 12) return mix(q_base, q_top, 1.0 - clamp(q_mix, 0.0, 1.0));
    return mix(q_top, fx_blend(q_base, q_top, q_mode), clamp(q_mix, 0.0, 1.0));
}
float cxv3_time() { return aurea.time.x * xAnimSpeed + xAnimPhase; }
"""

WRAP = r"""
// ---- cx v3 extension pipeline wrapping the core (neutral defaults) ----
float cxv3_matte(vec2 q_uv, vec4 q_orig) {
    int q_m = int(floor(xMatteMode + 0.5));
    float q_k = 1.0;
    if (q_m == 1) {
        vec2 q_d = q_uv - xMatteCenter;
        q_d.x *= aurea.region.z / max(aurea.region.w, 1.0);
        float q_r = length(q_d) * 2.0;
        float q_rad = xMatteRadius / 100.0;
        float q_fe = max(xMatteFeather / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_rad - q_fe, q_rad + q_fe, q_r);
    } else if (q_m == 2) {
        float q_l = fx_luma(q_orig.rgb);
        float q_lo = xMatteLumaLo / 100.0; float q_hi = xMatteLumaHi / 100.0;
        float q_fe = max(xMatteFeather / 200.0, 0.001);
        q_k = smoothstep(q_lo - q_fe, q_lo + q_fe, q_l) * (1.0 - smoothstep(q_hi - q_fe, q_hi + q_fe, q_l));
    } else if (q_m == 3) {
        float q_d = distance(q_orig.rgb, xMatteChroma.rgb);
        float q_tol = xMatteChromaTol / 100.0;
        float q_soft = max(xMatteChromaSoft / 100.0, 0.001);
        q_k = 1.0 - smoothstep(q_tol, q_tol + q_soft, q_d);
    } else if (q_m == 4) {
        if (xMatteLayer_connected) {
            vec4 q_ml = textureLod(xMatteLayer, q_uv, 0.0);
            q_k = clamp(fx_luma(fx_straight(q_ml).rgb) * q_ml.a + q_ml.a * 0.0, 0.0, 1.0);
            q_k = clamp(q_ml.a * (0.25 + 0.75 * fx_luma(fx_straight(q_ml).rgb)), 0.0, 1.0);
        }
    }
    if (xMatteInvert > 0.5 && q_m != 0) q_k = 1.0 - q_k;
    return clamp(q_k, 0.0, 1.0);
}
vec3 cxv3_hue_ranges(vec3 q_c) {
    vec3 q_hsv = fx_rgb2hsv(max(q_c, vec3(0.0)));
    float q_h = q_hsv.x * 360.0;
    float q_shifts[6];
    q_shifts[0] = xHueReds; q_shifts[1] = xHueYellows; q_shifts[2] = xHueGreens;
    q_shifts[3] = xHueCyans; q_shifts[4] = xHueBlues; q_shifts[5] = xHueMagentas;
    float q_sats[6];
    q_sats[0] = xSatReds; q_sats[1] = xSatYellows; q_sats[2] = xSatGreens;
    q_sats[3] = xSatCyans; q_sats[4] = xSatBlues; q_sats[5] = xSatMagentas;
    float q_shift = 0.0; float q_sat = 0.0; float q_wsum = 0.0;
    for (int q_i = 0; q_i < 6; ++q_i) {
        float q_center = float(q_i) * 60.0;
        float q_d = abs(mod(q_h - q_center + 180.0, 360.0) - 180.0);
        float q_w = clamp(1.0 - q_d / max(xHueWidth, 1.0), 0.0, 1.0);
        q_w = q_w * q_w * (3.0 - 2.0 * q_w) * clamp(q_hsv.y * 3.0, 0.0, 1.0);
        q_shift += q_shifts[q_i] * q_w; q_sat += q_sats[q_i] * q_w; q_wsum += q_w;
    }
    if (q_wsum > 0.001) { q_shift /= max(q_wsum, 1.0); q_sat /= max(q_wsum, 1.0); }
    q_hsv.x = fract(q_hsv.x + q_shift / 360.0);
    q_hsv.y = clamp(q_hsv.y * (1.0 + q_sat / 100.0), 0.0, 1.0);
    return fx_hsv2rgb(q_hsv);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_tuv = uv;
    vec2 q_d = fx_px(uv - xAnchor);
    if (xXformShow < 0.5) { q_d = fx_px(uv - xAnchor); }
    if (xXformShow > 0.5 && xFlipX > 0.5) q_d.x = -q_d.x;
    if (xXformShow > 0.5 && xFlipY > 0.5) q_d.y = -q_d.y;
    q_d = xXformShow > 0.5 ? fx_rot(q_d, -xRotate) / max(xScale / 100.0, 0.01) : q_d;
    q_tuv = xAnchor + fx_uv(q_d) - (xXformShow > 0.5 ? fx_uv(vec2(xOffsetX, xOffsetY)) : vec2(0.0));
    q_tuv = cxv3_edge_uv(q_tuv, xEdgeMode);
    vec4 q_col = cxv3_core(q_tuv);
    vec4 q_orig = cxv3_straight(uv);
    vec3 q_c = max(q_col.rgb, vec3(0.0));
    float q_a = clamp(q_col.a, 0.0, 1.0);
    float q_matte = xMatteShow > 0.5 ? cxv3_matte(uv, q_orig) : 1.0;
    if (xOutShow > 0.5 && xViewMatte > 0.5) return fx_out(vec4(vec3(q_matte), 1.0));
    // grade: lift / gamma / gain per channel + temp/tint/contrast/sat/vibrance
    vec3 q_preGrade = q_c;
    q_c = pow(max(q_c, vec3(0.0)), vec3(1.0 / max(xGammaR, 0.05), 1.0 / max(xGammaG, 0.05), 1.0 / max(xGammaB, 0.05)));
    q_c = q_c * vec3(xGainR, xGainG, xGainB) + vec3(xLiftR, xLiftG, xLiftB);
    q_c.r *= 1.0 + xTemp / 200.0; q_c.b *= 1.0 - xTemp / 200.0;
    q_c.g *= 1.0 + xTint / 200.0; q_c.r *= 1.0 - xTint / 400.0; q_c.b *= 1.0 - xTint / 400.0;
    q_c = (max(q_c, vec3(0.0)) - 0.18) * (1.0 + xContrast / 100.0) + 0.18;
    q_c = cxv3_sat(max(q_c, vec3(0.0)), 1.0 + xSaturation / 100.0);
    float q_l0 = fx_luma(q_c);
    float q_sat0 = max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b));
    q_c = mix(vec3(q_l0), q_c, 1.0 + (xVibrance / 100.0) * (1.0 - clamp(q_sat0, 0.0, 1.0)));
    if (xGradeShow < 0.5) q_c = q_preGrade;
    if (xHueShow > 0.5) q_c = cxv3_hue_ranges(max(q_c, vec3(0.0)));
    // detail / clarity from source high-pass
    if (xDetailShow > 0.5 && (abs(xDetailAmt) > 0.01 || abs(xClarity) > 0.01)) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, max(xDetailRadius, 0.25) * (1.0 + abs(xClarity) / 50.0))).rgb;
        vec3 q_hp = q_orig.rgb - q_blur;
        float q_mag = length(q_hp);
        float q_gate = smoothstep(xDetailThresh / 100.0, xDetailThresh / 100.0 + 0.05, q_mag);
        float q_edge = clamp(cxv3_edge(uv, max(xDetailRadius, 0.5)) * 2.0, 0.0, 1.0);
        float q_protect = 1.0 - q_edge * (xEdgeProtect / 100.0) * 0.9;
        q_c += q_hp * (xDetailAmt / 100.0) * q_gate * q_protect;
        q_c += sign(q_hp) * sqrt(abs(q_hp)) * (xClarity / 200.0) * 0.2 * q_protect;
    }
    // glow from thresholded blurred source
    if (xGlowShow > 0.5 && xGlowAmt > 0.01) {
        vec3 q_blur = fx_straight(cxv3_blur(uv, xGlowRadius)).rgb;
        float q_k = smoothstep(xGlowThresh / 100.0, xGlowThresh / 100.0 + max(xGlowSoft / 100.0, 0.01), fx_luma(q_blur));
        vec3 q_glow = q_blur * q_k;
        q_glow = mix(q_glow, q_glow * xGlowColor.rgb * 2.0, xGlowTintAmt / 100.0);
        q_c += q_glow * (xGlowAmt / 100.0);
        q_a = clamp(q_a + q_k * (xGlowAmt / 200.0), 0.0, 1.0);
    }
    // matte + animation pulse mix against original
    float q_pulse = 1.0 + (xAnimShow > 0.5 ? xPulseAmt / 100.0 : 0.0) * 0.5 * sin(cxv3_time() * xPulseSpeed * 6.2831853 + float(xSeed));
    float q_mixk = clamp(q_matte * q_pulse, 0.0, 1.0);
    q_c = mix(q_orig.rgb, max(q_c, vec3(0.0)), q_mixk);
    q_a = mix(q_orig.a, q_a, q_mixk);
    // output blend / mix / opacity / alpha / compare
    vec3 q_blended = fx_blend(q_orig.rgb, max(q_c, vec3(0.0)), xBlendMode);
    q_c = mix(q_c, q_blended, xOutShow > 0.5 ? xBlendAmt / 100.0 : 0.0);
    float q_mo = xOutShow > 0.5 ? clamp(xMixOriginal / 100.0, 0.0, 1.0) : 0.0;
    q_c = mix(max(q_c, vec3(0.0)), q_orig.rgb, q_mo);
    q_a = mix(q_a, q_orig.a, q_mo);
    if (xOutShow > 0.5) q_a = clamp(q_a * (xAlphaScale / 100.0) * (xOpacity / 100.0), 0.0, 1.0);
    int q_cm = xOutShow > 0.5 ? int(floor(xCompareMode + 0.5)) : 0;
    if (q_cm == 1) { float q_s = step(xComparePos / 100.0, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    if (q_cm == 2) { float q_s = smoothstep(xComparePos / 100.0 - 0.002, xComparePos / 100.0 + 0.002, uv.x); q_c = mix(q_orig.rgb, q_c, q_s); q_a = mix(q_orig.a, q_a, q_s); }
    return fx_out(vec4(max(q_c, vec3(0.0)), q_a));
}
"""

PLUGINS = []

# ================= BCC Bulge =================
PLUGINS.append(dict(
 folder="cx_all/bulge", name="BCC Bulge", category="BCC Warp", margin=256,
 match="BCC3Bulge", source="https://ls--borisfx.netlify.app/documentation/continuum/bcc-bulge/",
 desc="Image stretched over a bulge or depression around a center point, with height, perspective, radius, taper and stretch shaping.",
 params=[
  B("correctNonSquare","Correct Non-Square Pixels"),
  B("processAlphaOnly","Process Alpha Channel Only"),
  P("centerPoint","Center Point",[0.5,0.5]),
  F("height","Height",60,-200,200),
  F("perspective","Perspective",0,-100,100),
  F("radius","Radius (px)",260,1,1500,unit="px",ae="Radius"),
  F("taper","Taper",0,0,100),
  F("stretch","Stretch",0,-100,100),
  A("stretchAngle","Stretch Angle",0),
 ],
 core=r"""
vec4 cxv3_core(vec2 uv) {
    vec2 dPx = fx_px(uv - centerPoint);
    if (correctNonSquare > 0.5) dPx.x *= clamp(aurea.layer.z / max(aurea.layer.w, 0.001), 0.5, 2.0);
    vec2 rot = fx_rot(dPx, -stretchAngle);
    float sx = 1.0 + stretch / 100.0;
    vec2 ell = vec2(rot.x / max(sx, 0.05), rot.y * max(sx, 0.05));
    float r = length(ell) / max(radius, 1.0);
    float h = height / 100.0;
    float persp = 1.0 + perspective / 100.0;
    float prof = sqrt(max(1.0 - r * r, 0.0));
    prof = pow(prof, 1.0 + taper / 50.0);
    float scale = 1.0 - h * 0.65 * prof / max(persp, 0.15);
    if (r >= 1.0) scale = 1.0;
    vec2 local = fx_rot(ell * scale * vec2(max(sx,0.05), 1.0 / max(sx,0.05)), stretchAngle);
    vec2 suv = centerPoint + fx_uv(local);
    vec4 orig = cxv3_straight(uv);
    vec4 col = cxv3_straight(suv);
    if (processAlphaOnly > 0.5) col = vec4(orig.rgb, col.a);
    // spherical shading hint so the bulge reads in 3D
    float shade = 1.0 + h * 0.18 * prof * clamp(-ell.x / max(radius,1.0) - ell.y / max(radius,1.0), -1.0, 1.0);
    col.rgb *= shade;
    return col;
}
""",
 presets=[
  ("Gentle Dome", {"height":35,"radius":340}),
  ("Strong Sphere", {"height":120,"radius":300,"taper":20}),
  ("Deep Depression", {"height":-90,"radius":320}),
  ("Pinched Center", {"height":-160,"radius":200,"taper":40}),
  ("Tall Candle", {"height":90,"taper":85,"radius":280}),
  ("Wide Stretch", {"height":70,"stretch":65,"stretchAngle":0}),
  ("Vertical Stretch", {"height":70,"stretch":65,"stretchAngle":90}),
  ("Diagonal Squeeze", {"height":80,"stretch":-55,"stretchAngle":45}),
  ("Close Perspective", {"height":70,"perspective":-60,"radius":300}),
  ("Far Perspective", {"height":90,"perspective":80,"radius":380}),
  ("Small Lens", {"height":100,"radius":130,"taper":30,"xGlowShow":True,"xGlowAmt":20}),
  ("Huge Soft Bulge", {"height":45,"radius":700,"taper":10}),
  ("Alpha Only Warp", {"height":80,"processAlphaOnly":True,"radius":300}),
 ]))

# ================= BCC Directional Blur =================
PLUGINS.append(dict(
 folder="cx_all/directional-blur", name="BCC Directional Blur", category="BCC Blur & Sharpen", margin=320,
 match="BCC3Directional Blur", source="https://cdn.borisfx.com/borisfx/Documentation/BCCOFX/BCC%20Directional%20Blur.pdf + BCC+ Directional Blur page",
 desc="Directional motion blur along an angle with thin/spread shaping, thresholding, per-channel amounts and apply modes.",
 params=[
  B("opaqueSource","Opaque Source"),
  F("blurAmount","Blur Amount",40,0,200),
  A("angle","Angle",90),
  F("thin","Thin",0,0,100),
  F("spread","Spread",0,0,100),
  F("blurThreshold","Blur Threshold",0,0,100),
  F("maximumDeviation","Maximum Deviation",255,0,255),
  B("avoidClipping","Avoid Clipping"),
  B("displacePixels","Displace Pixels"),
  E("applyMode","Apply Mode",APPLY,0),
  F("applyMix","Apply Mix (%)",100,0,100,unit="%",ae="Apply Mix"),
  E("channels","Channels",["RGBA","RGB","Alpha","Red","Green","Blue","Red and Green","Red and Blue","Green and Blue"],0),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
  # BCC+ Directional Blur additions (documented, functional)
  B("allowResizing","Allow Resizing"),
  E("blurQuality","Blur Quality",["Box","Pyramid","Pyramid Smoother","Gaussian"],3),
  F("blurX","Blur X",0,-100,200),
  F("blurY","Blur Y",0,-100,200),
  F("blurRed","Blur Red (%)",100,0,200,unit="%",ae="Blur Red"),
  F("blurGreen","Blur Green (%)",100,0,200,unit="%",ae="Blur Green"),
  F("blurBlue","Blur Blue (%)",100,0,200,unit="%",ae="Blur Blue"),
  F("blurAlpha","Blur Alpha (%)",100,0,200,unit="%",ae="Blur Alpha"),
  E("edgeModeDir","Edge Mode",EDGE,1,ae="Edge Mode"),
  B("premultiply","Premultiply"),
  E("gpuRendering","GPU Rendering",GPU,0),
 ],
 core=r"""
vec4 cxv3_dir_blur(vec2 uv, float lenPx, vec2 dir) {
    int taps = gpuRendering > 2.5 ? 12 : cxv3_taps();
    if (blurQuality < 0.5) taps = min(taps, 12);
    vec4 sum = vec4(0.0); float wsum = 0.0;
    float thinK = 1.0 - thin / 100.0 * 0.85;
    for (int i = 0; i < 48; ++i) {
        if (i >= taps) break;
        float t = taps > 1 ? float(i) / float(taps - 1) : 0.5;
        float off = (t - 0.5) * lenPx;
        if (thin > 1.0) off = sign(off) * pow(abs(off) / max(lenPx * 0.5, 0.001), thinK) * lenPx * 0.5;
        float w = 1.0;
        int q = int(floor(blurQuality + 0.5));
        if (q == 1) w = 1.0 - abs(t - 0.5) * 2.0 * 0.8;
        else if (q == 2) w = pow(1.0 - abs(t - 0.5) * 2.0, 1.5) + 0.05;
        else if (q == 3) w = exp(-pow((t - 0.5) * 3.0, 2.0));
        w = mix(w, w * (0.3 + abs(t - 0.5) * 2.0), spread / 100.0);
        vec2 suv = uv + fx_uv(dir * off + vec2(blurX, blurY) * (t - 0.5));
        if (avoidClipping < 0.5) suv = cxv3_edge_uv(suv, edgeModeDir);
        else if (allowResizing > 0.5) suv = cxv3_edge_uv(suv, 1.0);
        sum += fx_src(suv) * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 cxv3_core(vec2 uv) {
    vec2 dir = fx_dir(angle);
    vec2 buv = uv;
    if (displacePixels > 0.5) buv = uv - fx_uv(dir * blurAmount * 0.5);
    vec4 orig = cxv3_straight(uv);
    vec4 blurred = fx_straight(cxv3_dir_blur(buv, blurAmount, dir));
    // per-channel amounts: extra blur pass blended per channel
    vec4 blurred2 = fx_straight(cxv3_dir_blur(buv, blurAmount * 2.0, dir));
    vec3 chanK = vec3(blurRed, blurGreen, blurBlue) / 100.0;
    blurred.rgb = mix(orig.rgb, blurred.rgb, clamp(chanK, vec3(0.0), vec3(1.0)));
    blurred.rgb = mix(blurred.rgb, blurred2.rgb, clamp(chanK - 1.0, vec3(0.0), vec3(1.0)));
    blurred.a = mix(orig.a, blurred.a, clamp(blurAlpha / 100.0, 0.0, 1.0));
    if (opaqueSource > 0.5) blurred.a = orig.a;
    // threshold / maximum deviation limiting
    vec3 dev = blurred.rgb - orig.rgb;
    float maxDev = maximumDeviation / 255.0;
    dev = clamp(dev, vec3(-maxDev), vec3(maxDev));
    float thr = blurThreshold / 100.0;
    dev *= smoothstep(0.0, thr + 0.001, length(dev)) * (1.0 - thr * 0.5) + thr * 0.0;
    blurred.rgb = max(orig.rgb + dev, vec3(0.0));
    // channels selection
    int ch = int(floor(channels + 0.5));
    vec3 sel = vec3(1.0); float selA = 1.0;
    if (ch == 1) selA = 0.0;
    else if (ch == 2) { sel = vec3(0.0); }
    else if (ch == 3) { sel = vec3(1.0,0.0,0.0); selA = 0.0; }
    else if (ch == 4) { sel = vec3(0.0,1.0,0.0); selA = 0.0; }
    else if (ch == 5) { sel = vec3(0.0,0.0,1.0); selA = 0.0; }
    else if (ch == 6) { sel = vec3(1.0,1.0,0.0); selA = 0.0; }
    else if (ch == 7) { sel = vec3(1.0,0.0,1.0); selA = 0.0; }
    else if (ch == 8) { sel = vec3(0.0,1.0,1.0); selA = 0.0; }
    blurred.rgb = mix(orig.rgb, blurred.rgb, sel);
    blurred.a = mix(orig.a, blurred.a, selA);
    if (premultiply > 0.5) blurred.rgb *= clamp(blurred.a, 0.0, 1.0);
    vec3 applied = cxv3_apply(orig.rgb, blurred.rgb, applyMode, applyMix / 100.0);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(applied, orig.rgb, mo), mix(blurred.a, orig.a, mo));
}
""",
 presets=[
  ("Horizontal Streak", {"blurAmount":90,"angle":90}),
  ("Vertical Streak", {"blurAmount":90,"angle":0}),
  ("Diagonal Speed", {"blurAmount":120,"angle":45,"spread":30}),
  ("Double Vision", {"blurAmount":80,"angle":90,"thin":75}),
  ("Spread Ghosts", {"blurAmount":100,"angle":90,"spread":80}),
  ("Soft Gaussian", {"blurAmount":55,"angle":90,"blurQuality":3}),
  ("Box Smear", {"blurAmount":70,"angle":90,"blurQuality":0}),
  ("Red Channel Only", {"blurAmount":90,"angle":90,"channels":3}),
  ("Chromatic Split", {"blurAmount":70,"angle":90,"blurRed":180,"blurBlue":30}),
  ("Alpha Smear", {"blurAmount":80,"angle":90,"channels":2}),
  ("Displaced Trail", {"blurAmount":110,"angle":90,"displacePixels":True}),
  ("Threshold Protect", {"blurAmount":80,"angle":90,"blurThreshold":45,"maximumDeviation":120}),
  ("Screen Streaks", {"blurAmount":100,"angle":90,"applyMode":3,"xGlowShow":True,"xGlowAmt":35}),
 ]))

# ================= BCC Film Process =================
PLUGINS.append(dict(
 folder="cx_all/film-process", name="BCC Film Process", category="BCC Film Style", margin=160,
 match="BCC3Film Process", source="https://borisfx.com/documentation/continuum/bcc-film-process/",
 desc="Photochemical film look: gamma compensation, lens misting, overall/highlight/shadow tinting and warm-cool post balance.",
 params=[
  E("quality","Quality",["Faster","Smoother"],0),
  E("operation","Operation",["Normal","PreProcess Only"],0),
  E("saturationMode","Saturation Mode",["HSV","HSL","HSI","HSP","HSLuma"],0),
  F("gammaCompensation","Gamma Compensation",1,0.1,4),
  F("preSaturation","Saturation",0,-100,100,ae="Saturation"),
  F("preBrightness","Brightness",0,-100,100,ae="Brightness"),
  F("preContrast","Contrast",0,-100,100,ae="Contrast"),
  F("shadowMist","Shadow Mist",0,0,100),
  F("shadowSpread","Shadow Spread",20,0,100),
  F("shadowMistThreshold","Shadow Threshold",30,0,100,ae="Shadow Threshold"),
  F("highlightMist","Highlight Mist",0,0,100),
  F("highlightSpread","Highlight Spread",20,0,100),
  F("highlightMistThreshold","Highlight Threshold",70,0,100,ae="Highlight Threshold"),
  F("overallTint","Overall Tint",0,0,100),
  C("overallTintColor","Color","#FFD9A0",ae="Color"),
  F("highlightTint","Highlight Tint",0,0,100),
  C("highlightTintColor","Color","#FFF2D9",ae="Color"),
  F("shadowTint","Shadow Tint",0,0,100),
  C("shadowTintColor","Color","#2A4A6A",ae="Color"),
  F("tintHighlightThreshold","Highlight Threshold",70,0,100,ae="Highlight Threshold"),
  F("tintShadowThreshold","Shadow Threshold",30,0,100,ae="Shadow Threshold"),
  F("warmCoolBalance","Warm/Cool Balance",0,-100,100),
  F("warmCoolHue","Warm/Cool Hue",0,-100,100),
  F("postSaturation","Post Saturation",0,-100,100),
  F("postBrightness","Post Brightness",0,-100,100),
  F("postContrast","Post Contrast",0,-100,100),
  F("outputGamma","Output Gamma",1,0.1,4),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
 ],
 core=r"""
vec3 cxv3_film_sat(vec3 c, float amt) {
    int m = int(floor(saturationMode + 0.5));
    float ref;
    if (m == 0) ref = max(c.r, max(c.g, c.b));
    else if (m == 1) ref = (max(c.r, max(c.g, c.b)) + min(c.r, min(c.g, c.b))) * 0.5;
    else if (m == 2) ref = (c.r + c.g + c.b) / 3.0;
    else if (m == 3) ref = sqrt(max(dot(c * c, vec3(0.299, 0.587, 0.114)), 0.0));
    else ref = fx_luma(c);
    return max(mix(vec3(ref), c, 1.0 + amt / 100.0), vec3(0.0));
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    vec3 c = pow(max(orig.rgb, vec3(0.0)), vec3(1.0 / max(gammaCompensation, 0.05)));
    c = cxv3_film_sat(c, preSaturation);
    c *= 1.0 + preBrightness / 100.0;
    c = (max(c, vec3(0.0)) - 0.18) * (1.0 + preContrast / 100.0) + 0.18;
    c = max(c, vec3(0.0));
    if (operation > 0.5) return vec4(c, orig.a);
    float luma = fx_luma(c);
    float tapsK = quality > 0.5 ? 1.5 : 1.0;
    if (shadowMist > 0.01) {
        vec3 blur = fx_straight(cxv3_blur(uv, shadowSpread * tapsK)).rgb;
        float k = (1.0 - smoothstep(0.0, shadowMistThreshold / 100.0 + 0.001, luma)) * shadowMist / 100.0;
        c = mix(c, blur, clamp(k, 0.0, 1.0));
    }
    if (highlightMist > 0.01) {
        vec3 blur = fx_straight(cxv3_blur(uv, highlightSpread * tapsK)).rgb;
        float k = smoothstep(highlightMistThreshold / 100.0, 1.0, luma) * highlightMist / 100.0;
        c = mix(c, max(c, blur), clamp(k, 0.0, 1.0));
        c += blur * k * 0.35;
    }
    luma = fx_luma(c);
    float hiK = smoothstep(tintHighlightThreshold / 100.0, 1.0, luma);
    float shK = 1.0 - smoothstep(0.0, tintShadowThreshold / 100.0 + 0.001, luma);
    c = mix(c, overallTintColor.rgb * max(luma, 0.02), overallTint / 100.0 * 0.7);
    c = mix(c, highlightTintColor.rgb * max(luma, 0.02), hiK * highlightTint / 100.0 * 0.8);
    c = mix(c, shadowTintColor.rgb * max(luma, 0.02) * 2.0, shK * shadowTint / 100.0 * 0.8);
    float wc = warmCoolBalance / 100.0;
    vec3 warmDir = cxv3_hue(vec3(1.0, 0.55, 0.25), radians(warmCoolHue));
    c *= mix(vec3(1.0), warmDir * 1.4, abs(wc) * 0.5) * (wc >= 0.0 ? 1.0 : 1.0);
    if (wc < 0.0) c *= vec3(1.0 + wc * 0.25, 1.0, 1.0 - wc * 0.35);
    else c *= vec3(1.0 + wc * 0.3, 1.0 + wc * 0.05, 1.0 - wc * 0.3);
    c = cxv3_film_sat(max(c, vec3(0.0)), postSaturation);
    c *= 1.0 + postBrightness / 100.0;
    c = (max(c, vec3(0.0)) - 0.18) * (1.0 + postContrast / 100.0) + 0.18;
    c = pow(max(c, vec3(0.0)), vec3(1.0 / max(outputGamma, 0.05)));
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), orig.a);
}
""",
 presets=[
  ("Color Reversal", {"preSaturation":35,"preContrast":30,"highlightMist":25,"postContrast":20}),
  ("Warm Print", {"warmCoolBalance":45,"overallTint":25,"postSaturation":15}),
  ("Cool Print", {"warmCoolBalance":-50,"shadowTint":30,"postContrast":10}),
  ("Faded Archive", {"preContrast":-25,"preSaturation":-30,"shadowMist":30,"outputGamma":1.2}),
  ("Bleach Bypass", {"preSaturation":-55,"preContrast":45,"postContrast":25,"saturationMode":3}),
  ("Highlight Bloom", {"highlightMist":70,"highlightSpread":45,"highlightMistThreshold":55}),
  ("Shadow Mist Night", {"shadowMist":65,"shadowSpread":40,"shadowMistThreshold":45,"warmCoolBalance":-25}),
  ("Teal Shadows", {"shadowTint":55,"shadowTintColor":"#0E4A5A","highlightTint":30}),
  ("Golden Highlights", {"highlightTint":60,"highlightTintColor":"#FFC266","warmCoolBalance":30}),
  ("Infrared Feel", {"preSaturation":60,"warmCoolHue":60,"warmCoolBalance":40,"saturationMode":0}),
  ("Mono HSP", {"preSaturation":-100,"saturationMode":3,"preContrast":25}),
  ("Pushed Stock", {"gammaCompensation":1.4,"preContrast":35,"preSaturation":25,"outputGamma":0.85}),
  ("Soft Diffusion", {"highlightMist":45,"shadowMist":35,"quality":1,"xGlowShow":True,"xGlowAmt":25}),
 ]))

# ================= BCC Cross Glitch =================
def _glitch_group(prefix, label):
    return [
     B(prefix+"Enable", label+": Enable "+label, True, ae="Enable "+label),
     F(prefix+"Intensity", label+": Intensity", 70, 0, 200, ae="Intensity"),
     F(prefix+"Peak", label+": Peak Position", 50, 0, 100, ae="Peak Position"),
     F(prefix+"Min", label+": Minimum Intensity", 0, 0, 100, ae="Minimum Intensity"),
     F(prefix+"Rand", label+": Intensity Randomness", 30, 0, 100, ae="Intensity Randomness"),
    ]
PLUGINS.append(dict(
 folder="cx_all/glitch-transition", name="BCC Cross Glitch", category="BCC Transitions", margin=320,
 match="BCC Cross Glitch (unverified)", source="https://genarts.org/documentation/continuum/bcc-cross-glitch/",
 desc="Auto-animating digital glitch transition: block damage, line shift, shake and flicker groups with interval/duration triggering into the reveal layer.",
 params=[
  L("layerToReveal","Layer to Reveal"),
  E("animation","Animation",["Auto","Percent Done"],0),
  F("percentDone","Percent Done (%)",50,0,100,unit="%",ae="Percent Done"),
  E("triggerMode","Trigger Mode",["Automatic","Intensity Threshold"],0),
  F("glitchIntensity","Glitch Intensity",80,0,200),
  F("intensityRandomness","Intensity Randomness",30,0,100),
  I("intensitySeed","Intensity Seed",3,0,999),
  F("intensityTriggerThreshold","Intensity Trigger Threshold",50,0,200),
  F("glitchInterval","Glitch Interval (frames)",24,1,240,unit="frames",ae="Glitch Interval"),
  F("intervalRandomness","Interval Randomness",30,0,100),
  I("intervalSeed","Interval Seed",5,0,999),
  B("startAt0","Start at 0"),
  F("glitchDuration","Glitch Duration (%)",60,1,200,unit="%",ae="Glitch Duration"),
  F("durationRandomness","Duration Randomness",25,0,100),
  E("durationMode","Duration Mode",["Actual","Average"],0),
  E("edgeHandling","Edge Handling",["Tile","Reflect","Transparent"],1),
 ] + _glitch_group("block","Block Damage") + [
  F("blockRunLength","Block Damage: Block Run Length",40,0,100,ae="Block Run Length"),
  E("blockSize","Block Damage: Block Size",["Tiny","Small","Medium","Large","Huge"],2,ae="Block Size"),
  F("blockSaturation","Block Damage: Block Saturation",130,0,300,ae="Block Saturation"),
  E("blockBlendMode","Block Damage: Block Blend Mode",BLEND,0,ae="Block Blend Mode"),
  F("patternAmount","Block Damage: Pattern Amount",50,0,100,ae="Pattern Amount"),
  F("patternComplexity","Block Damage: Pattern Complexity",50,0,100,ae="Pattern Complexity"),
  F("patternOpacity","Block Damage: Pattern Opacity (%)",80,0,100,unit="%",ae="Pattern Opacity"),
  F("varyPatternOpacity","Block Damage: Vary Pattern Opacity",40,0,100,ae="Vary Pattern Opacity"),
  F("varyPatternColor","Block Damage: Vary Pattern Color",30,0,100,ae="Vary Pattern Color"),
  B("freezeSource","Block Damage: Freeze Source",False,ae="Freeze Source"),
  I("blockSeed","Block Damage: Block Seed",11,0,999,ae="Block Seed"),
  I("blockIntervalSeed","Block Damage: Block Interval Seed",13,0,999,ae="Block Interval Seed"),
 ] + _glitch_group("shift","Shift") + [
  F("lineDuplication","Shift: Line Duplication",30,0,100,ae="Line Duplication"),
  F("shiftAmount","Shift: Shift Amount (px)",60,0,300,unit="px",ae="Shift Amount"),
  F("shiftDensity","Shift: Shift Density",50,0,100,ae="Shift Density"),
  F("shiftRunLength","Shift: Shift Run Length",40,0,100,ae="Shift Run Length"),
  F("shiftSkew","Shift: Skew",20,-100,100,ae="Skew"),
  F("jitter","Shift: Jitter (px)",12,0,100,unit="px",ae="Jitter"),
  F("lineDrop","Shift: Line Drop",25,0,100,ae="Line Drop"),
  F("lineDropDensity","Shift: Line Drop Density",50,-100,100,ae="Line Drop Density"),
  I("shiftIntensitySeed","Shift: Intensity Seed",17,0,999,ae="Intensity Seed"),
  I("shiftIntervalSeed","Shift: Shift Interval Seed",19,0,999,ae="Shift Interval Seed"),
 ] + _glitch_group("shake","Shake") + [
  F("shakeAmount","Shake: Shake Amount (px)",30,0,200,unit="px",ae="Shake Amount"),
  F("shakeX","Shake: Shake X (%)",70,-100,100,unit="%",ae="Shake X"),
  F("shakeY","Shake: Shake Y (%)",40,-100,100,unit="%",ae="Shake Y"),
  F("rgbSplit","Shake: RGB Split (px)",14,0,100,unit="px",ae="RGB Split"),
  F("shakeSkew","Shake: Skew",10,-100,100,ae="Skew"),
  F("shakeRotate","Shake: Rotate (deg)",2,-30,30,unit="deg",ae="Rotate"),
  I("shakeIntensitySeed","Shake: Shake Intensity Seed",23,0,999,ae="Shake Intensity Seed"),
  I("shakeIntervalSeed","Shake: Shake Interval Seed",29,0,999,ae="Shake Interval Seed"),
 ] + _glitch_group("flicker","Flicker") + [
  F("flickerBrightness","Flicker: Brightness",35,0,100,ae="Brightness"),
  F("brightnessRandomness","Flicker: Brightness Randomness",50,0,100,ae="Brightness Randomness"),
  F("brightnessOffset","Flicker: Brightness Offset",0,-100,100,ae="Brightness Offset"),
  F("flickerSaturation","Flicker: Flicker Saturation",40,0,100,ae="Flicker Saturation"),
  F("saturationRandomness","Flicker: Saturation Randomness",50,0,100,ae="Saturation Randomness"),
  F("saturationOffset","Flicker: Saturation Offset",0,-100,100,ae="Saturation Offset"),
  I("flickerIntensitySeed","Flicker: Flicker Intensity Seed",31,0,999,ae="Flicker Intensity Seed"),
  I("flickerIntervalSeed","Flicker: Flicker Interval Seed",37,0,999,ae="Flicker Interval Seed"),
  B("useBackgroundColor","Use Background Color"),
  C("backgroundColor","Background Color","#000000"),
  F("easeIn","Ease In",30,0,100),
  F("easeMid","Ease Mid",50,0,100),
  F("easeOut","Ease Out",30,0,100),
 ],
 core=r"""
float cxv3_glitch_env(float phase, float peak, float minI, float rand, float seed) {
    float p = clamp(phase, 0.0, 1.0);
    float pk = clamp(peak / 100.0, 0.02, 0.98);
    float env = p < pk ? p / pk : 1.0 - (p - pk) / (1.0 - pk);
    env = pow(clamp(env, 0.0, 1.0), 0.7);
    float flick = fx_hash(vec2(floor(aurea.time.y) + seed * 7.31, seed));
    env *= 1.0 - (rand / 100.0) * 0.7 * flick;
    return clamp(mix(env, 1.0, minI / 100.0 * 0.6) + minI / 100.0 * 0.25, 0.0, 1.5);
}
vec4 cxv3_core(vec2 uv) {
    float prog = animation > 0.5 ? percentDone / 100.0 : fract(aurea.time.x / 3.0 + 0.5);
    float ease = prog;
    ease = mix(ease, ease * ease * (3.0 - 2.0 * ease), (easeIn + easeOut) / 200.0);
    ease = pow(clamp(ease, 0.0, 1.0), mix(0.6, 1.6, easeMid / 100.0));
    float frame = aurea.time.y;
    float interval = max(glitchInterval * (1.0 + (intervalRandomness / 100.0) * (fx_hash(vec2(float(intervalSeed), floor(frame / max(glitchInterval,1.0)))) - 0.5)), 1.0);
    float cycle = startAt0 > 0.5 ? frame / interval : (frame + interval * 0.5) / interval;
    float durFrac = clamp(glitchDuration / 100.0 * (durationMode > 0.5 ? 1.0 : 0.8), 0.02, 2.0);
    durFrac *= 1.0 + (durationRandomness / 100.0) * (fx_hash(vec2(floor(cycle), float(intervalSeed) + 3.0)) - 0.5);
    float phase = fract(cycle) / max(durFrac, 0.02);
    float actK = phase <= 1.0 ? 1.0 : 0.0;
    float trig = 1.0;
    if (triggerMode > 0.5) trig = smoothstep(intensityTriggerThreshold, intensityTriggerThreshold + 20.0, glitchIntensity);
    float globalI = (glitchIntensity / 100.0) * trig * actK;
    globalI *= 1.0 - (intensityRandomness / 100.0) * 0.6 * fx_hash(vec2(floor(cycle), float(intensitySeed)));
    globalI *= sin(clamp(ease, 0.0, 1.0) * 3.14159265) * 0.85 + 0.15;
    float seedFrame = freezeSource > 0.5 ? floor(frame / max(interval, 1.0)) * interval : frame;
    vec2 suv = uv;
    // Shake group
    float shakeK = shakeEnable > 0.5 ? globalI * (shakeIntensity / 100.0) * cxv3_glitch_env(phase, shakePeak, shakeMin, shakeRand, float(shakeIntensitySeed) + float(shakeIntervalSeed)) : 0.0;
    vec2 shakeOff = vec2(fx_hash(vec2(frame, float(shakeIntensitySeed))) - 0.5,
                         fx_hash(vec2(frame + 9.0, float(shakeIntervalSeed))) - 0.5);
    suv += fx_uv(shakeOff * shakeAmount * shakeK * vec2(shakeX, shakeY) / 50.0);
    suv.x += (suv.y - 0.5) * shakeSkew / 100.0 * 0.15 * shakeK;
    vec2 rd = fx_px(suv - 0.5);
    suv = 0.5 + fx_uv(fx_rot(rd, radians(shakeRotate) * shakeK * (fx_hash(vec2(frame, 4.0)) - 0.5) * 2.0));
    // Shift group: horizontal bands
    float shiftK = shiftEnable > 0.5 ? globalI * (shiftIntensity / 100.0) * cxv3_glitch_env(phase, shiftPeak, shiftMin, shiftRand, float(shiftIntensitySeed) + float(shiftIntervalSeed)) : 0.0;
    float bandH = mix(2.0, 40.0, shiftRunLength / 100.0);
    float band = floor(fx_px(suv).y / bandH);
    float bandHash = fx_hash(vec2(band, seedFrame * 0.37 + float(shiftIntensitySeed)));
    float bandOn = step(1.0 - shiftDensity / 100.0, bandHash);
    suv.x += fx_uv(vec2((bandHash - 0.5) * 2.0 * shiftAmount * shiftK * bandOn, 0.0)).x;
    suv.x += (suv.y - 0.5) * shiftSkew / 100.0 * 0.2 * shiftK * bandOn;
    float line = floor(fx_px(suv).y);
    suv.x += fx_uv(vec2((fx_hash(vec2(line, seedFrame)) - 0.5) * jitter * shiftK, 0.0)).x;
    if (lineDuplication > 0.5) {
        float dup = step(1.0 - lineDuplication / 100.0, fx_hash(vec2(band, 8.0)));
        suv.y = mix(suv.y, floor(suv.y * aurea.region.w / 4.0) * 4.0 / aurea.region.w, dup * shiftK);
    }
    int eh = int(floor(edgeHandling + 0.5));
    vec2 euv = eh == 0 ? fract(suv) : (eh == 1 ? cxv3_edge_uv(suv, 3.0) : suv);
    vec4 col = cxv3_straight(euv);
    if (rgbSplit > 0.01 && shakeK > 0.001) {
        vec2 off = fx_uv(shakeOff * rgbSplit * shakeK + vec2(rgbSplit * shakeK * 0.5, 0.0));
        col.r = cxv3_straight(euv + off).r;
        col.b = cxv3_straight(euv - off).b;
    }
    // line drop
    float dropOn = step(1.0 - abs(lineDropDensity) / 100.0, fx_hash(vec2(line, 3.0)));
    if (lineDropDensity < 0.0) dropOn = 1.0 - dropOn;
    float drop = mod(line, 2.0) * (lineDrop / 100.0) * shiftK * dropOn;
    col.rgb *= 1.0 - drop * 0.8;
    if (useBackgroundColor > 0.5) col.rgb = mix(col.rgb, backgroundColor.rgb, drop * 0.7 + (1.0 - col.a) * 0.5);
    // Block damage
    float blockK = blockEnable > 0.5 ? globalI * (blockIntensity / 100.0) * cxv3_glitch_env(phase, blockPeak, blockMin, blockRand, float(blockSeed) + float(blockIntervalSeed)) : 0.0;
    if (blockK > 0.001) {
        float bs = exp2(blockSize + 3.0);
        vec2 cell = floor(fx_px(uv) / bs);
        float run = floor(cell.x / max(mix(1.0, 12.0, blockRunLength / 100.0), 1.0));
        float bh = fx_hash(vec2(run * 13.7 + cell.y * 7.1, seedFrame * 0.53 + float(blockSeed)));
        float on = step(1.0 - clamp(blockK, 0.0, 1.0) * 0.75, bh);
        vec2 blockUv = (cell * bs + bs * 0.5) / aurea.region.zw;
        vec4 blockCol = cxv3_straight(blockUv + fx_uv(vec2((bh - 0.5) * 120.0 * blockK, 0.0)));
        blockCol.rgb = cxv3_sat(blockCol.rgb, blockSaturation / 100.0);
        float pat = step(1.0 - patternAmount / 100.0, fx_hash(cell + float(blockSeed)));
        float patTex = fx_hash(floor(fx_px(uv) / max(9.0 - patternComplexity / 14.0, 1.0)) + cell);
        float patOp = patternOpacity / 100.0 * (1.0 - varyPatternOpacity / 100.0 * fx_hash(cell + 5.0));
        vec3 patCol = mix(vec3(patTex * 0.35), cxv3_hue(vec3(0.9, 0.2, 0.6), bh * 6.28), varyPatternColor / 100.0 * step(0.5, bh));
        blockCol.rgb = mix(blockCol.rgb, patCol, pat * patOp);
        vec3 blended = fx_blend(col.rgb, blockCol.rgb, blockBlendMode);
        col.rgb = mix(col.rgb, blended, on * clamp(blockK, 0.0, 1.0));
        col.a = max(col.a, on * blockCol.a);
    }
    // Flicker group
    float flickK = flickerEnable > 0.5 ? globalI * (flickerIntensity / 100.0) * cxv3_glitch_env(phase, flickerPeak, flickerMin, flickerRand, float(flickerIntensitySeed) + float(flickerIntervalSeed)) : 0.0;
    if (flickK > 0.001) {
        float br = (fx_hash(vec2(frame, float(flickerIntensitySeed))) - 0.5) * 2.0;
        br = mix(br, abs(br) * sign(brightnessOffset + 0.001), abs(brightnessOffset) / 100.0);
        col.rgb *= 1.0 + br * (flickerBrightness / 100.0) * flickK * (0.4 + brightnessRandomness / 100.0);
        float sa = (fx_hash(vec2(frame + 4.0, float(flickerIntervalSeed))) - 0.5) * 2.0;
        sa = mix(sa, abs(sa) * sign(saturationOffset + 0.001), abs(saturationOffset) / 100.0);
        col.rgb = cxv3_sat(col.rgb, 1.0 + sa * (flickerSaturation / 100.0) * flickK * (0.4 + saturationRandomness / 100.0));
    }
    // transition mix to reveal layer
    vec4 reveal = col;
    if (layerToReveal_connected) reveal = fx_straight(textureLod(layerToReveal, uv, 0.0));
    float mixK = clamp(ease, 0.0, 1.0);
    vec4 outCol = vec4(mix(col.rgb, reveal.rgb, mixK * (layerToReveal_connected ? 1.0 : 0.0)),
                       mix(col.a, reveal.a, mixK * (layerToReveal_connected ? 1.0 : 0.0)));
    if (!layerToReveal_connected) outCol = col;
    return outCol;
}
""",
 presets=[
  ("Midpoint Chaos", {"animation":1,"percentDone":50,"glitchIntensity":120}),
  ("Subtle Errors", {"animation":1,"percentDone":50,"glitchIntensity":35,"blockIntensity":35,"shakeIntensity":30}),
  ("Block Storm", {"animation":1,"percentDone":50,"blockIntensity":160,"blockSize":3,"patternAmount":80}),
  ("Tiny Blocks", {"animation":1,"percentDone":50,"blockSize":0,"blockIntensity":130,"patternComplexity":85}),
  ("Line Shift Only", {"animation":1,"percentDone":50,"blockEnable":False,"flickerEnable":False,"shiftIntensity":150,"shiftAmount":110}),
  ("Shake And Split", {"animation":1,"percentDone":50,"shakeIntensity":160,"rgbSplit":40,"shakeAmount":60}),
  ("Flicker Cut", {"animation":1,"percentDone":50,"flickerIntensity":170,"flickerBrightness":80,"brightnessOffset":60}),
  ("Dark Flicker", {"animation":1,"percentDone":50,"flickerIntensity":150,"brightnessOffset":-90,"saturationOffset":-80}),
  ("Frozen Blocks", {"animation":1,"percentDone":50,"freezeSource":True,"blockIntensity":140,"blockRunLength":80}),
  ("Frequent Glitches", {"glitchInterval":8,"glitchDuration":80,"startAt0":True}),
  ("Rare Long Glitch", {"glitchInterval":72,"glitchDuration":45,"durationMode":1}),
  ("Saturated Damage", {"animation":1,"percentDone":50,"blockSaturation":260,"varyPatternColor":85,"blockBlendMode":4}),
  ("Background Fill", {"animation":1,"percentDone":50,"useBackgroundColor":True,"backgroundColor":"#101828","lineDrop":70}),
 ]))

# ================= BCC Lens Blur (BCC+) =================
def _refine(prefix, label):
    return [F(prefix+"Position", label+": Position", 50, 0, 100, ae="Position"),
            F(prefix+"Range", label+": Range", 40, 0, 100, ae="Range"),
            F(prefix+"Brightness", label+": Brightness", 0, -100, 100, ae="Brightness"),
            F(prefix+"Contrast", label+": Contrast", 0, -100, 100, ae="Contrast"),
            F(prefix+"Gamma", label+": Gamma", 1, 0.1, 4, ae="Gamma")]
PLUGINS.append(dict(
 folder="cx_all/lens-blur", name="BCC Lens Blur", category="BCC Blur & Sharpen", margin=320,
 match="BCC6LensBlur", source="https://borisfx.com/documentation/continuum/bcc-lens-blur-1/",
 desc="Lens defocus with shaped iris bokeh, highlight boosting, depth-map focus field, noise in highlights and post blend.",
 params=[
  B("allowResizing","Allow Resizing"),
  E("viewMode","View",["Output","Iris","Map Layer Orig","Z Map","Focus Map","Mask Defocused Pixels","Noise","Noisy Iris"],0,ae="View"),
  F("irisScale","Iris Scale",30,0,200),
  F("irisScaleX","Iris Scale X (%)",100,0,300,unit="%",ae="Iris Scale X"),
  F("irisScaleY","Iris Scale Y (%)",100,0,300,unit="%",ae="Iris Scale Y"),
  B("blurAlpha","Blur Alpha",True),
  F("gamma","Gamma",1,0.1,4),
  E("irisShape","Iris Shape",["Circle"]+[str(n)+" Sides" for n in range(3,17)],6),
  A("irisRotation","Iris Rotation",0),
  F("bokeh","Bokeh",0,-100,100),
  F("bokehShading","Bokeh Shading",0,-100,100),
  E("mapType","Map Type",["None","Depth Map ML","Z Layer"],0),
  L("mapLayer","Map Layer"),
  E("depthModel","Depth Map ML: Model",["Faster","Better","Best"],1,ae="Model"),
  E("mappingMode","Depth Map ML: Mapping Mode",["Scaled","Min/Max","Guided"],0,ae="Mapping Mode"),
  F("depthScale","Depth Map ML: Scale",100,0,300,ae="Scale"),
  P("guideFar","Depth Map ML: Guide Far",[0.5,0.2],ae="Guide Far"),
  P("guideNear","Depth Map ML: Guide Near",[0.5,0.8],ae="Guide Near"),
  F("depthBrightness","Depth Map ML: Brightness",0,-100,100,ae="Brightness"),
  F("depthContrast","Depth Map ML: Contrast",0,-100,100,ae="Contrast"),
  F("depthGamma","Depth Map ML: Gamma",1,0.1,4,ae="Gamma"),
  F("levelFar","Depth Map ML: Level Far",0,-100,100,ae="Level Far"),
  F("levelNear","Depth Map ML: Level Near",0,-100,100,ae="Level Near"),
  B("depthInvert","Depth Map ML: Invert",False,ae="Invert"),
  B("refineEnable","Refine Depth: Enable",False,ae="Enable"),
 ] + _refine("refineFar","Refine Far") + _refine("refineMid","Refine Mid") + _refine("refineNear","Refine Near") + [
  B("matteEnable","Matte Tools: Enable",False,ae="Enable"),
  E("matteType","Matte Tools: Matte Type",["Levels","Threshold","Range","Slice"],0,ae="Matte Type"),
  F("matteThreshold","Matte Tools: Threshold",50,0,100,ae="Threshold"),
  F("matteRangeFrom","Matte Tools: Range From",80,0,100,ae="Range From"),
  F("matteRangeTo","Matte Tools: Range To",20,0,100,ae="Range To"),
  F("sliceCenter","Matte Tools: Slice Center",50,0,100,ae="Slice Center"),
  F("sliceWidth","Matte Tools: Slice Width",30,0,100,ae="Slice Width"),
  F("matteSoftness","Matte Tools: Softness",20,0,100,ae="Softness"),
  F("matteChoke","Matte Tools: Choke",0,-50,50,ae="Choke"),
  F("matteBlur","Matte Tools: Blur (px)",0,0,100,unit="px",ae="Blur"),
  B("invertMatte","Matte Tools: Invert Matte",False,ae="Invert Matte"),
  E("depthChannel","Channel",["Luminance","Alpha","Red","Green","Blue"],0),
  B("invertZ","Invert Z"),
  F("smoothness","Smoothness",50,0,100),
  F("focalPoint","Focal Point (%)",50,0,100,unit="%",ae="Focal Point"),
  F("depthOfField","Depth of Field (%)",30,0,100,unit="%",ae="Depth of Field"),
  F("zGamma","Z Gamma",1,0.1,4),
  F("nearScale","Near Scale (%)",100,0,300,unit="%",ae="Near Scale"),
  F("farScale","Far Scale (%)",100,0,300,unit="%",ae="Far Scale"),
  F("noiseIntensity","Noise Intensity",10,0,100),
  F("noiseScale","Noise Scale",30,1,200),
  F("noiseStretch","Noise Stretch",0,-100,100),
  F("noiseBlur","Noise Blur (px)",2,0,50,unit="px",ae="Noise Blur"),
  I("noiseSeed","Noise Seed",7,0,999),
  E("highlightMode","Highlight Mode",["Luma","Luma Boost to White","RGB Glow","RGB Max"],3),
  F("highlightBoost","Highlight Boost",40,0,300),
  F("highlightThreshold","Highlight Threshold (%)",60,0,100,unit="%",ae="Highlight Threshold"),
  F("suppressThreshold","Suppress Threshold (%)",20,0,100,unit="%",ae="Suppress Threshold"),
  F("boostSoften","Boost Soften",30,0,100),
  E("blendMode","Blend Mode",BLEND,0),
  F("blendModeMix","Blend Mode Mix (%)",100,0,100,unit="%",ae="Blend Mode Mix"),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
  E("gpuRendering","GPU Rendering",GPU,0),
 ],
 core=r"""
float cxv3_depth(vec2 uv) {
    float d;
    int mt = int(floor(mapType + 0.5));
    if (mt == 2 && mapLayer_connected) {
        vec4 m = fx_straight(textureLod(mapLayer, uv, 0.0));
        int ch = int(floor(depthChannel + 0.5));
        d = ch == 0 ? fx_luma(m.rgb) : (ch == 1 ? m.a : (ch == 2 ? m.r : (ch == 3 ? m.g : m.b)));
        if (matteBlur > 0.5) d = fx_luma(fx_straight(cxv3_blur_tex(mapLayer, uv, matteBlur)).rgb);
    } else if (mt == 1) {
        // ML depth approximation (no ML in shader): vertical gradient + luma + guide distances
        vec3 blurC = fx_straight(cxv3_blur(uv, 12.0 + depthModel * 10.0)).rgb;
        float est = clamp(uv.y * 0.65 + (1.0 - fx_luma(blurC)) * 0.35, 0.0, 1.0);
        int mm = int(floor(mappingMode + 0.5));
        if (mm == 0) est *= depthScale / 100.0;
        else if (mm == 1) est = clamp((est - 0.15) / 0.7, 0.0, 1.0);
        else {
            float dn = distance(uv, guideNear); float df = distance(uv, guideFar);
            est = clamp(dn / max(dn + df, 0.001), 0.0, 1.0);
        }
        est = pow(clamp(est, 0.0, 1.0), 1.0 / max(depthGamma, 0.05));
        est = (est - 0.5) * (1.0 + depthContrast / 100.0) + 0.5 + depthBrightness / 200.0;
        est += smoothstep(0.6, 1.0, est) * levelNear / 200.0 + (1.0 - smoothstep(0.0, 0.4, est)) * levelFar / 200.0;
        d = clamp(est, 0.0, 1.0);
        if (depthInvert > 0.5) d = 1.0 - d;
    } else {
        d = focalPoint / 100.0;
    }
    if (invertZ > 0.5 && mt == 2) d = 1.0 - d;
    d = pow(clamp(d, 0.0, 1.0), 1.0 / max(zGamma, 0.05));
    if (refineEnable > 0.5) {
        float pos[3]; float rng[3]; float bri[3]; float con[3]; float gam[3];
        pos[0]=refineFarPosition; pos[1]=refineMidPosition; pos[2]=refineNearPosition;
        rng[0]=refineFarRange; rng[1]=refineMidRange; rng[2]=refineNearRange;
        bri[0]=refineFarBrightness; bri[1]=refineMidBrightness; bri[2]=refineNearBrightness;
        con[0]=refineFarContrast; con[1]=refineMidContrast; con[2]=refineNearContrast;
        gam[0]=refineFarGamma; gam[1]=refineMidGamma; gam[2]=refineNearGamma;
        for (int i = 0; i < 3; ++i) {
            float w = clamp(1.0 - abs(d * 100.0 - pos[i]) / max(rng[i], 1.0), 0.0, 1.0);
            float adj = pow(clamp(d, 0.0, 1.0), 1.0 / max(gam[i], 0.05));
            adj = (adj - 0.5) * (1.0 + con[i] / 100.0) + 0.5 + bri[i] / 200.0;
            d = mix(d, clamp(adj, 0.0, 1.0), w);
        }
    }
    if (matteEnable > 0.5) {
        int tt = int(floor(matteType + 0.5));
        float soft = max(matteSoftness / 100.0, 0.001);
        float m;
        if (tt == 1) m = smoothstep(matteThreshold / 100.0 - soft, matteThreshold / 100.0 + soft, d);
        else if (tt == 2) m = smoothstep(matteRangeTo / 100.0 - soft, matteRangeTo / 100.0 + soft, d) * (1.0 - smoothstep(matteRangeFrom / 100.0 - soft, matteRangeFrom / 100.0 + soft, d));
        else if (tt == 3) m = 1.0 - smoothstep(sliceWidth / 200.0, sliceWidth / 200.0 + soft, abs(d - sliceCenter / 100.0));
        else m = d;
        m = clamp(m + matteChoke / 100.0, 0.0, 1.0);
        if (invertMatte > 0.5) m = 1.0 - m;
        d = mix(d, m, 0.85);
    }
    return clamp(d, 0.0, 1.0);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    float depth = cxv3_depth(uv);
    float focal = focalPoint / 100.0;
    float dof = depthOfField / 200.0;
    float coc = clamp(abs(depth - focal) - dof, 0.0, 1.0) / max(1.0 - dof, 0.05);
    coc *= depth < focal ? farScale / 100.0 : nearScale / 100.0;
    if (mapType < 0.5) coc = 1.0;
    float radius = irisScale * clamp(coc, 0.0, 1.5);
    vec2 radii = vec2(radius * irisScaleX / 100.0, radius * irisScaleY / 100.0);
    // highlight pre-boost in gamma space
    float hiK = smoothstep(highlightThreshold / 100.0, highlightThreshold / 100.0 + max(boostSoften / 100.0, 0.01), fx_luma(orig.rgb));
    float supK = 1.0 - smoothstep(0.0, suppressThreshold / 100.0 + 0.001, fx_luma(orig.rgb));
    vec3 boosted = pow(max(orig.rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05)));
    int hm = int(floor(highlightMode + 0.5));
    float boostAmt = highlightBoost / 100.0;
    if (hm == 0) boosted *= 1.0 + hiK * boostAmt;
    else if (hm == 1) boosted = mix(boosted, vec3(max(boosted.r, max(boosted.g, boosted.b))) * (1.0 + boostAmt), hiK);
    else if (hm == 2) boosted = cxv3_sat(boosted * (1.0 + hiK * boostAmt), 1.0 + hiK * 0.5);
    else boosted *= 1.0 + hiK * boostAmt * 1.3;
    boosted *= 1.0 - supK * 0.35;
    // iris-shaped gather
    int taps = gpuRendering > 2.5 ? 16 : cxv3_taps();
    float sides = irisShape < 0.5 ? 64.0 : irisShape + 2.0;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    vec2 noiseP = fx_px(uv) / max(noiseScale, 1.0);
    noiseP.x *= 1.0 + noiseStretch / 100.0;
    float noiseV = fx_fbm(noiseP + float(noiseSeed), 3);
    if (noiseBlur > 0.5) noiseV = mix(noiseV, 0.5, clamp(noiseBlur / 50.0, 0.0, 0.8));
    for (int i = 0; i < 48; ++i) {
        if (i >= taps) break;
        float t = (float(i) + 0.5) / float(taps);
        float ang = float(i) * 2.39996323 + irisRotation;
        vec2 off = vec2(cos(ang), sin(ang)) * sqrt(t);
        float poly = cos(3.14159265 / sides) / max(cos(mod(ang, 6.2831853 / sides) - 3.14159265 / sides), 0.2);
        float rr = length(off) / max(poly, 0.2);
        float w = 1.0 - smoothstep(0.85, 1.05, rr);
        w *= mix(1.0, smoothstep(0.0, 0.6, rr), clamp(bokeh / 100.0, 0.0, 1.0));
        w *= mix(1.0, 1.0 - smoothstep(0.4, 1.0, rr), clamp(-bokeh / 100.0, 0.0, 1.0));
        w = pow(max(w, 0.0), mix(1.6, 0.45, (bokehShading + 100.0) / 200.0));
        w *= 1.0 + (noiseV - 0.5) * noiseIntensity / 50.0;
        w *= mix(1.0, exp(-2.0 * t), smoothness / 200.0);
        vec2 suv = uv + fx_uv(off * radii);
        if (allowResizing > 0.5) suv = clamp(suv, vec2(0.001), vec2(0.999));
        vec4 s = cxv3_straight(suv);
        float sHi = smoothstep(highlightThreshold / 100.0, 1.0, fx_luma(s.rgb));
        s.rgb = pow(max(s.rgb, vec3(0.0)), vec3(1.0 / max(gamma, 0.05))) * (1.0 + sHi * boostAmt);
        sum += vec4(s.rgb, blurAlpha > 0.5 ? s.a : orig.a) * w;
        wsum += w;
    }
    vec4 blurred = sum / max(wsum, 1e-5);
    blurred.rgb = pow(max(blurred.rgb, vec3(0.0)), vec3(max(gamma, 0.05)));
    float focusK = mapType < 0.5 ? 1.0 : clamp(coc * 1.6, 0.0, 1.0);
    vec3 c = mix(orig.rgb, blurred.rgb, focusK);
    float a = mix(orig.a, blurred.a, focusK);
    vec3 blended = fx_blend(orig.rgb, c, blendMode);
    c = mix(c, blended, blendModeMix / 100.0);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    c = mix(c, orig.rgb, mo); a = mix(a, orig.a, mo);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1 || vm == 7) {
        vec2 d = fx_px(uv - 0.5) / max(vec2(irisScale), vec2(1.0));
        float ang = atan(d.y, d.x) - irisRotation;
        float poly = cos(3.14159265 / sides) / max(cos(mod(ang, 6.2831853 / sides) - 3.14159265 / sides), 0.2);
        float iris = 1.0 - smoothstep(0.95, 1.05, length(d) / max(poly, 0.2));
        if (vm == 7) iris *= 0.5 + noiseV;
        return vec4(vec3(iris), 1.0);
    }
    if (vm == 2) return mapLayer_connected ? fx_straight(textureLod(mapLayer, uv, 0.0)) : vec4(vec3(depth), 1.0);
    if (vm == 3) return vec4(vec3(depth), 1.0);
    if (vm == 4) return vec4(vec3(1.0 - clamp(coc, 0.0, 1.0)), 1.0);
    if (vm == 5) return vec4(mix(orig.rgb, vec3(1.0, 0.1, 0.1), clamp(coc, 0.0, 1.0) * 0.8), 1.0);
    if (vm == 6) return vec4(vec3(noiseV), 1.0);
    return vec4(max(c, vec3(0.0)), a);
}
""",
 presets=[
  ("Soft Defocus", {"irisScale":45,"highlightBoost":60}),
  ("Hex Bokeh", {"irisScale":70,"irisShape":4,"highlightBoost":120,"highlightThreshold":45}),
  ("Octagon Bokeh", {"irisScale":65,"irisShape":6,"irisRotation":22}),
  ("Cat Eye Stretch", {"irisScale":60,"irisScaleX":160,"irisScaleY":70}),
  ("Ring Bokeh", {"irisScale":70,"bokeh":75,"bokehShading":40}),
  ("Creamy Bokeh", {"irisScale":60,"bokeh":-60,"bokehShading":-70,"smoothness":85}),
  ("Depth Focus ML", {"mapType":1,"irisScale":80,"focalPoint":55,"depthOfField":18}),
  ("Rack Near", {"mapType":1,"irisScale":90,"focalPoint":85,"nearScale":160,"farScale":60}),
  ("Rack Far", {"mapType":1,"irisScale":90,"focalPoint":15,"farScale":170}),
  ("Noisy Highlights", {"irisScale":55,"noiseIntensity":70,"noiseScale":18,"highlightBoost":100}),
  ("Luma Glow Bokeh", {"irisScale":65,"highlightMode":0,"highlightBoost":160}),
  ("White Bokeh", {"irisScale":65,"highlightMode":1,"highlightBoost":140,"highlightThreshold":40}),
  ("View Focus Map", {"mapType":1,"viewMode":4,"irisScale":70}),
 ]))

# ================= BCC Pencil Sketch =================
PLUGINS.append(dict(
 folder="cx_all/pencil-sketch", name="BCC Pencil Sketch", category="BCC Art Looks", margin=96,
 match="BCC6Pencil Sketch", source="https://genarts.net/documentation/continuum/bcc-pencil-sketch/",
 desc="Hand-drawn pencil sketch: softened posterized background, thresholded contour lines, line matte cleanup and FG/BG colouring.",
 params=[
  E("viewMode","View",["Output","Background","Lines","UnMasked Lines","Cartoon Matte"],0,ae="View"),
  B("temporalSmoothing","Temporal Smoothing",True),
  F("soften","Soften",30,0,100),
  E("lineStyle","Line Style",["Light","Medium","Heavy"],1),
  F("lineThreshold","Line Threshold",35,0,100),
  F("lineWidth","Line Width",50,0,200),
  F("lineSoften","Line Soften",30,0,100),
  F("boostContrast","Boost Contrast",20,-100,100),
  F("softenMaxDeviation","Soften Max Deviation",40,0,100),
  I("softenIterations","Soften Iterations",2,1,8),
  F("lineIntensity","Lines: Intensity",80,0,200,ae="Intensity"),
  F("lineGamma","Lines: Gamma",1,0.1,4,ae="Gamma"),
  F("thicken","Lines: Thicken",20,0,100,ae="Thicken"),
  F("lineBlur","Lines: Blur (px)",1,0,30,unit="px",ae="Blur"),
  F("contractExpand","Lines: Contract/Expand",0,-100,100,ae="Contract/Expand"),
  B("boostDarkPixelsOn","Boost Dark Pixels On",False),
  F("boostCutoff","Boost Dark Pixels: Cutoff",30,0,100,ae="Cutoff"),
  F("boostSoften","Boost Dark Pixels: Soften",30,0,100,ae="Soften"),
  F("boostLines","Boost Dark Pixels: Boost Lines",50,0,100,ae="Boost Lines"),
  F("addToLines","Boost Dark Pixels: Add to Lines",40,0,100,ae="Add to Lines"),
  B("lineMatteOn","Line Matte On",True),
  B("localDiffsOn","Local Diffs. On",True),
  E("applyWhen","Apply When",["Prefer Darker","Prefer Lighter"],0),
  F("diffThreshold","Diff Threshold",20,0,100),
  F("diffScale","Diff Scale",100,0,400),
  B("lumaOn","Luma On",True),
  F("lumaThreshold","Luma Threshold",50,0,100),
  E("lumaMode","Luma Mode",["Prefer Darker","Prefer Lighter"],0),
  F("lumaDistance","Luma Distance",30,0,100),
  F("lumaScale","Luma Scale",100,0,400),
  F("smoothMatte","Smooth Matte (px)",2,0,50,unit="px",ae="Smooth Matte"),
  F("chokeMatte","Choke Matte",0,-50,50),
  F("fgOpacity","FG Opacity (%)",100,0,100,unit="%",ae="FG Opacity"),
  C("fgColor","FG Color","#2B2620"),
  F("bgOpacity","BG Opacity (%)",100,0,100,unit="%",ae="BG Opacity"),
  C("bgColor","BG Color","#F5EFE2"),
  B("reverseColors","Reverse Colors"),
  E("applyMode","Apply Mode",APPLY,0),
  F("applyMix","Apply Mix (%)",100,0,100,unit="%",ae="Apply Mix"),
  F("mixOriginal","Mix With Original (%)",0,0,100,unit="%",ae="Mix With Original"),
 ],
 core=r"""
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    float styleK = lineStyle < 0.5 ? 0.6 : (lineStyle > 1.5 ? 1.8 : 1.0);
    float softenR = soften / 100.0 * 14.0 * (temporalSmoothing > 0.5 ? 1.25 : 1.0);
    vec3 soft = orig.rgb;
    for (int i = 0; i < 8; ++i) {
        if (i >= softenIterations) break;
        vec3 b = fx_straight(cxv3_blur(uv, max(softenR / float(i + 1), 0.5))).rgb;
        float dev = length(b - orig.rgb);
        float gate = 1.0 - smoothstep(softenMaxDeviation / 100.0, softenMaxDeviation / 100.0 + 0.25, dev);
        soft = mix(soft, b, gate * 0.8);
    }
    soft = (soft - 0.18) * (1.0 + boostContrast / 100.0) + 0.18;
    float luma = fx_luma(max(soft, vec3(0.0)));
    float poster = floor(clamp(luma, 0.0, 1.0) * 6.0 + 0.5) / 6.0;
    vec3 bg = mix(bgColor.rgb, fgColor.rgb, (1.0 - poster) * 0.25);
    float widthPx = max(lineWidth / 50.0 * styleK + thicken / 25.0 + contractExpand / 40.0, 0.3);
    float edge = cxv3_edge(uv, widthPx);
    float edge2 = cxv3_edge(uv, widthPx * 2.2);
    float lines = smoothstep(lineThreshold / 200.0, lineThreshold / 100.0 + 0.12, max(edge, edge2 * 0.6));
    lines = pow(clamp(lines, 0.0, 1.0), 1.0 / max(lineGamma, 0.05));
    lines *= lineIntensity / 100.0;
    if (lineBlur > 0.1) {
        float eB = cxv3_edge(uv + fx_uv(vec2(lineBlur, 0.0)), widthPx);
        lines = mix(lines, eB, clamp(lineBlur / 30.0, 0.0, 0.7));
    }
    lines *= 1.0 - lineSoften / 100.0 * 0.35;
    float unmasked = lines;
    // line matte
    float matte = 1.0;
    if (lineMatteOn > 0.5) {
        if (localDiffsOn > 0.5) {
            vec3 blurC = fx_straight(cxv3_blur(uv, 6.0 + smoothMatte)).rgb;
            float diff = length(orig.rgb - blurC) * diffScale / 100.0;
            float dk = smoothstep(diffThreshold / 100.0 * 0.4, diffThreshold / 100.0 * 0.4 + 0.15, diff);
            matte *= applyWhen > 0.5 ? max(dk, 0.25) : dk;
        }
        if (lumaOn > 0.5) {
            float ld = abs(luma - lumaThreshold / 100.0) * lumaScale / 100.0;
            float lk = smoothstep(lumaDistance / 200.0, lumaDistance / 100.0 + 0.1, ld);
            matte *= lumaMode > 0.5 ? max(lk, 1.0 - luma) : max(lk, luma);
        }
        matte = clamp(matte + chokeMatte / 100.0, 0.0, 1.0);
        lines *= matte;
    }
    if (boostDarkPixelsOn > 0.5) {
        float dark = 1.0 - smoothstep(boostCutoff / 100.0 - boostSoften / 200.0, boostCutoff / 100.0 + boostSoften / 200.0, luma);
        lines = clamp(lines * (1.0 + dark * boostLines / 100.0) + dark * edge2 * addToLines / 100.0, 0.0, 1.5);
    }
    vec3 fg = fgColor.rgb; vec3 bgc = bg;
    if (reverseColors > 0.5) { fg = bgColor.rgb; bgc = mix(fgColor.rgb, bgColor.rgb, poster * 0.3); }
    float lineK = clamp(lines, 0.0, 1.0) * fgOpacity / 100.0;
    vec3 c = mix(bgc, fg, lineK);
    c = mix(orig.rgb, c, bgOpacity / 100.0);
    // graphite grain
    float grain = fx_hash(floor(fx_px(uv) / 1.5) + floor(aurea.time.y * (temporalSmoothing > 0.5 ? 0.25 : 1.0)) * 0.13);
    c *= 0.96 + grain * 0.08 * clamp(lines + 0.3, 0.0, 1.0);
    int vm = int(floor(viewMode + 0.5));
    if (vm == 1) return vec4(bgc, orig.a);
    if (vm == 2) return vec4(mix(bgColor.rgb, fgColor.rgb, clamp(lines, 0.0, 1.0)), 1.0);
    if (vm == 3) return vec4(mix(bgColor.rgb, fgColor.rgb, clamp(unmasked, 0.0, 1.0)), 1.0);
    if (vm == 4) return vec4(vec3(matte), 1.0);
    vec3 applied = cxv3_apply(orig.rgb, c, applyMode, applyMix / 100.0);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(applied, orig.rgb, mo), orig.a);
}
""",
 presets=[
  ("Light Sketch", {"lineStyle":0,"lineThreshold":55,"lineIntensity":55}),
  ("Heavy Ink Pencil", {"lineStyle":2,"lineWidth":110,"lineIntensity":140,"thicken":55}),
  ("Clean Contours", {"lineThreshold":65,"soften":55,"lineMatteOn":True,"diffThreshold":35}),
  ("Detailed Hatching Feel", {"lineThreshold":18,"lineWidth":35,"boostContrast":45,"softenIterations":4}),
  ("Dark Boost", {"boostDarkPixelsOn":True,"boostLines":85,"addToLines":70,"boostCutoff":45}),
  ("Reversed Chalk", {"reverseColors":True,"fgColor":"#FFFFFF","bgColor":"#222222"}),
  ("Sepia Sketch", {"fgColor":"#4A2E18","bgColor":"#EFE0C4","lineIntensity":95}),
  ("Blue Pencil", {"fgColor":"#24406E","bgColor":"#E8EEF5"}),
  ("Soft Graphite", {"lineSoften":80,"lineBlur":6,"lineThreshold":45,"soften":60}),
  ("Lines Only", {"viewMode":2,"lineIntensity":120}),
  ("Background Poster", {"viewMode":1,"soften":70,"boostContrast":35}),
  ("Multiply Over Photo", {"applyMode":2,"applyMix":80,"bgOpacity":35}),
  ("Matte Cleanup Max", {"smoothMatte":12,"chokeMatte":-18,"lumaDistance":55,"diffScale":180}),
 ]))

# ================= BCC Rays Corona (Rays family) =================
PLUGINS.append(dict(
 folder="cx_all/rays-corona", name="BCC Rays Corona", category="BCC Lights", margin=512,
 match="BCC Rays Corona (unverified)", source="https://borisfx.com/documentation/continuum/bcc-rays-textured/ (Rays family controls)",
 desc="Volumetric corona light rays spreading from a light source, generated from a chosen image channel with custom look, texture strings/shimmer and composite controls.",
 params=[
  P("lightSource","Light Source",[0.5,0.42]),
  F("intensity","Intensity",80,0,300),
  F("rayLength","Ray Length",55,0,200),
  E("rayStyle","Ray Style",["Detailed","Fat"],0),
  E("look","Look",["Default","Custom","Extended 1","Extended 2","Extended Bloom","Extend and Contract","Tight","Tight and Extend","Tight Bloom"],0),
  F("extendRays","Extend Rays",40,0,100),
  F("contractRays","Contract Rays",20,0,100),
  F("holdoutRadius","Holdout Radius",0,-50,100),
  E("colorMode","Color",["Colorize","Image","Light Matte","Inverse Light Matte","Alpha","View Source"],1,ae="Color"),
  L("colorSourceLayer","Color Source Layer"),
  E("applyMode","Apply Mode",APPLY,3),
  F("sourceThreshold","Source Threshold",10,0,100),
  F("lightThreshold","Light Threshold",5,0,100),
  F("sourceOpacity","Source Opacity (%)",100,0,200,unit="%",ae="Source Opacity"),
  F("lightOpacity","Light Opacity (%)",100,0,300,unit="%",ae="Light Opacity"),
  E("reduceFlicker","Reduce Flicker",["Off","1-2-1","2-3-2","1-1-1"],0),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
  E("lightFrom","Light From",["Luma","Red","Green","Blue","Luma Inverse","Unmultiplied Luma","Alpha","Luma Cartoon Edges","Alpha Cartoon Edges","Luma Edges","Alpha Edges","PixelChooser"],0),
  F("thicknessIntensity","Thickness/Intensity",50,0,200),
  F("smoothDetails","Smooth Details (px)",2,0,50,unit="px",ae="Smooth Details"),
  F("edgeBloom","Edge Bloom (px)",4,0,50,unit="px",ae="Edge Bloom"),
  F("cartoonThreshold","Cartoon Threshold (%)",50,0,100,unit="%",ae="Cartoon Threshold"),
  F("edgeFloor","Edge Floor (%)",10,0,100,unit="%",ae="Edge Floor"),
  E("textureMode","Texture",["Strings","Contracted Strings","Shimmer","Shimmer and Strings","Shimmer and Contracted Strings","Off"],3,ae="Texture"),
  F("textureIntensity","Texture Intensity",50,0,200),
  F("stringiness","Stringiness",50,0,100),
  F("stringSoftness","String Softness",50,0,100),
  I("stringSeed","String Seed",7,0,999),
  F("stringMorphRate","String Morph Rate",10,0,100),
  F("shimmerIntensity","Shimmer Intensity",40,0,100),
  F("shimmerDetail","Shimmer Detail",50,0,100),
  A("shimmerRotate","Shimmer Rotate",0),
  I("shimmerSeed","Shimmer Seed",11,0,999),
  F("shimmerMorphRate","Shimmer Morph Rate",10,0,100),
  F("expandSource","Expand Source %",0,0,100,unit="%",ae="Expand Source %"),
  C("colorizeColor","Colorize Color","#FFD9A0"),
 ],
 core=r"""
float cxv3_light_chan(vec2 uv) {
    int m = int(floor(lightFrom + 0.5));
    vec2 suv = smoothDetails > 0.5 ? uv : uv;
    vec4 c = cxv3_straight(suv);
    if (smoothDetails > 0.5 && m >= 7) c = fx_straight(cxv3_blur(uv, smoothDetails));
    float v;
    if (m == 1) v = c.r * c.a; else if (m == 2) v = c.g * c.a; else if (m == 3) v = c.b * c.a;
    else if (m == 4) v = (1.0 - fx_luma(c.rgb)) * c.a;
    else if (m == 5) v = fx_luma(c.rgb);
    else if (m == 6) v = c.a;
    else if (m >= 7 && m <= 10) {
        float e = cxv3_edge(uv, 1.5);
        if (m == 8 || m == 10) e = abs(cxv3_straight(uv + fx_uv(vec2(1.5,0.0))).a - cxv3_straight(uv - fx_uv(vec2(1.5,0.0))).a)
                                 + abs(cxv3_straight(uv + fx_uv(vec2(0.0,1.5))).a - cxv3_straight(uv - fx_uv(vec2(0.0,1.5))).a);
        e *= thicknessIntensity / 50.0;
        if (edgeBloom > 0.5) e = max(e, cxv3_edge(uv, edgeBloom) * 0.6);
        if (m == 7 || m == 8) v = smoothstep(cartoonThreshold / 100.0 * 0.4, cartoonThreshold / 100.0 * 0.4 + 0.1, e);
        else v = clamp((e - edgeFloor / 200.0) * 2.0, 0.0, 1.5);
    }
    else if (m == 11) v = fx_luma(c.rgb) * c.a;
    else v = fx_luma(c.rgb) * c.a;
    return max(v - sourceThreshold / 100.0, 0.0);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    if (colorMode > 4.5) return vec4(vec3(cxv3_light_chan(uv)), 1.0);
    float ext = extendRays; float con = contractRays; float lenK = 1.0;
    int lk = int(floor(look + 0.5));
    if (lk == 2) { ext = 70.0; } else if (lk == 3) { ext = 95.0; lenK = 1.3; }
    else if (lk == 4) { ext = 80.0; con = 10.0; }
    else if (lk == 5) { ext = 75.0; con = 60.0; }
    else if (lk == 6) { con = 75.0; lenK = 0.65; }
    else if (lk == 7) { con = 60.0; ext = 80.0; }
    else if (lk == 8) { con = 70.0; ext = 65.0; }
    vec2 toSrc = lightSource - uv;
    float dist = length(fx_px(toSrc));
    float ang = atan(toSrc.y, toSrc.x);
    // texture: strings (angular) + shimmer
    int tm = int(floor(textureMode + 0.5));
    float tex = 1.0;
    float tSec = aurea.time.x;
    if (tm != 5) {
        if (tm == 0 || tm == 1 || tm == 3 || tm == 4) {
            float freq = tm == 1 || tm == 4 ? 90.0 : 45.0;
            float str = fx_noise(vec2(ang * freq / 6.28 + float(stringSeed), tSec * stringMorphRate / 20.0));
            str = mix(str, 0.5, stringSoftness / 200.0);
            tex *= 1.0 + (str - 0.5) * (stringiness / 50.0) * (textureIntensity / 100.0);
        }
        if (tm >= 2 && tm <= 4) {
            vec2 sp = fx_rot(vec2(ang * (10.0 + shimmerDetail / 2.0), dist / 60.0), shimmerRotate);
            float shim = fx_fbm(sp + vec2(float(shimmerSeed), tSec * shimmerMorphRate / 15.0), 3);
            tex *= 1.0 + (shim - 0.5) * (shimmerIntensity / 50.0) * (textureIntensity / 100.0);
        }
    }
    // radial march toward source accumulating light (attenuation model)
    int steps = rayStyle > 0.5 ? 18 : 32;
    float reach = clamp(rayLength / 100.0 * lenK, 0.02, 2.5);
    vec3 accum = vec3(0.0); float wsum = 0.0;
    float hold = holdoutRadius / 100.0;
    for (int i = 0; i < 32; ++i) {
        if (i >= steps) break;
        float t = float(i) / float(steps - 1);
        vec2 suv = mix(uv, lightSource, t * reach);
        if (expandSource > 0.5) suv = clamp(suv, vec2(-expandSource / 200.0), vec2(1.0 + expandSource / 200.0));
        float v = cxv3_light_chan(suv);
        vec3 col = cxv3_straight(suv).rgb;
        if (colorSourceLayer_connected) col = fx_straight(textureLod(colorSourceLayer, suv, 0.0)).rgb;
        float atten = pow(1.0 - t, mix(0.4, 2.2, con / 100.0)) * exp(-t * mix(2.5, 0.3, ext / 100.0));
        float holdK = smoothstep(hold - 0.1, hold + 0.25, t);
        float w = atten * holdK;
        accum += col * v * w; wsum += w;
    }
    vec3 rays = accum / max(wsum, 1e-5) * (intensity / 40.0) * tex;
    rays = max(rays - lightThreshold / 100.0, vec3(0.0));
    // corona ring around source
    float ring = exp(-pow((dist - 60.0) / 45.0, 2.0)) * 0.35 + exp(-dist / 90.0) * 0.5;
    rays += colorizeColor.rgb * ring * (intensity / 100.0) * tex;
    if (reduceFlicker > 0.5) {
        vec3 up = cxv3_straight(uv - fx_uv(vec2(0.0, 1.0))).rgb;
        vec3 dn = cxv3_straight(uv + fx_uv(vec2(0.0, 1.0))).rgb;
        float k = reduceFlicker < 1.5 ? 0.25 : (reduceFlicker < 2.5 ? 0.375 : 0.333);
        rays = mix(rays, (up + dn) * 0.5 * fx_luma(rays) + rays * 0.5, k * 0.4);
    }
    int cm = int(floor(colorMode + 0.5));
    vec3 lightCol = rays;
    if (cm == 0) lightCol = colorizeColor.rgb * fx_luma(rays) * 1.6;
    if (cm == 2) return vec4(vec3(clamp(fx_luma(rays), 0.0, 1.0)), 1.0);
    if (cm == 3) return vec4(vec3(1.0 - clamp(fx_luma(rays), 0.0, 1.0)), 1.0);
    vec3 base = orig.rgb * sourceOpacity / 100.0;
    vec3 c = cxv3_apply(base, base + lightCol * lightOpacity / 100.0, applyMode, 1.0);
    if (applyMode < 0.5) c = base + lightCol * lightOpacity / 100.0;
    float a = orig.a;
    if (cm == 4) a = clamp(orig.a + fx_luma(rays), 0.0, 1.0);
    a = max(a, clamp(fx_luma(lightCol) * 0.7, 0.0, 1.0) * step(0.01, lightOpacity));
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), mix(a, orig.a, mo));
}
""",
 presets=[
  ("Golden Corona", {"intensity":110,"colorMode":0,"colorizeColor":"#FFC266","rayLength":75}),
  ("Long God Rays", {"intensity":95,"rayLength":140,"look":3,"extendRays":90}),
  ("Tight Bloom", {"look":8,"intensity":120,"rayLength":45}),
  ("Fat Rays", {"rayStyle":1,"intensity":100,"rayLength":80,"textureIntensity":25}),
  ("Detailed Strings", {"textureMode":0,"stringiness":90,"textureIntensity":110,"intensity":90}),
  ("Shimmering Light", {"textureMode":2,"shimmerIntensity":90,"shimmerMorphRate":35,"intensity":95}),
  ("Edge Rays", {"lightFrom":9,"intensity":130,"thicknessIntensity":90,"edgeBloom":10}),
  ("Cartoon Edge Rays", {"lightFrom":7,"intensity":120,"cartoonThreshold":35}),
  ("Alpha Rays", {"lightFrom":6,"colorMode":4,"intensity":110}),
  ("Light Matte View", {"colorMode":2,"intensity":100}),
  ("Cool Corona", {"colorMode":0,"colorizeColor":"#9AD4FF","intensity":100,"holdoutRadius":25}),
  ("Holdout Ring", {"holdoutRadius":55,"intensity":120,"rayLength":90}),
  ("Contracted Rays", {"look":5,"contractRays":70,"extendRays":80,"intensity":110}),
 ]))

# ================= BCC Swish Pan =================
PLUGINS.append(dict(
 folder="cx_all/swish-pan", name="BCC Swish Pan", category="BCC Transitions", margin=384,
 match="BCC Swish Pan (unverified)", source="https://ls--borisfx.netlify.app/documentation/continuum/bcc-swish-pan/ + BCC+ Swish Pan page",
 desc="Fast camera pan transition between clips with directional blur extras, separation, colored background and ease tuning.",
 params=[
  E("animation","Animation",["Percent Done","Auto"],1),
  L("layerToReveal","Layer to Reveal"),
  F("percentDone","Percent Done (%)",50,0,100,unit="%",ae="Percent Done"),
  E("panDirection","Pan Direction",["Left","Top","Right","Bottom"],0),
  B("invertWipe","Invert Wipe"),
  F("rollSpeed","Roll Speed",50,0,200),
  F("separation","Separation",20,-100,200),
  B("useColoredBackground","Use Colored Background"),
  C("backgroundColor","Background Color","#000000"),
  F("blur","Blur",60,0,200),
  F("blurDelay","Blur Delay",0,-100,100),
  E("blurType","Blur Type",["Faster","Smoother"],1),
  F("motionBlur","Motion Blur",60,0,200),
  F("clipMotionBlur","Clip Motion Blur (%)",50,0,100,unit="%",ae="Clip Motion Blur"),
  F("perpendicularBlur","Perpendicular Blur",0,0,200),
  E("blurApplyMode","Blur Apply Mode",APPLY,0),
  F("blurApplyMix","Blur Apply Mix (%)",100,0,100,unit="%",ae="Blur Apply Mix"),
  F("blurMixWithOriginal","Blur Mix With Original (%)",0,0,100,unit="%",ae="Blur Mix With Original"),
  F("easeIn","Ease In",35,0,100),
  F("easeOut","Ease Out",35,0,100),
  B("viewEaseCurve","View Ease Curve"),
  F("ccHue","Color Correct: Hue (deg)",0,-180,180,unit="deg",ae="Hue"),
  F("ccSaturation","Color Correct: Saturation",0,-100,100,ae="Saturation"),
  F("ccBrightness","Color Correct: Brightness",0,-100,100,ae="Brightness"),
  F("ccContrast","Color Correct: Contrast",0,-100,100,ae="Contrast"),
  F("ccGamma","Color Correct: Gamma",1,0.1,4,ae="Gamma"),
  F("ccTemperature","Color Correct: Temperature",0,-100,100,ae="Temperature"),
 ],
 core=r"""
vec4 cxv3_pan_sample(vec2 uv, vec2 shift, vec2 dir, float blurLen, bool reveal) {
    int taps = blurType < 0.5 ? 12 : 24;
    vec4 sum = vec4(0.0); float wsum = 0.0;
    vec2 perp = vec2(-dir.y, dir.x);
    for (int i = 0; i < 24; ++i) {
        if (i >= taps) break;
        float t = taps > 1 ? float(i) / float(taps - 1) - 0.5 : 0.0;
        float w = blurType < 0.5 ? 1.0 : exp(-pow(t * 2.6, 2.0));
        vec2 suv = uv + shift + fx_uv(dir * t * blurLen + perp * t * perpendicularBlur * 0.4);
        vec4 s = reveal && layerToReveal_connected ? fx_straight(textureLod(layerToReveal, suv, 0.0)) : cxv3_straight(suv);
        sum += s * w; wsum += w;
    }
    return sum / max(wsum, 1e-5);
}
vec4 cxv3_core(vec2 uv) {
    float prog = animation > 0.5 ? fract(aurea.time.x / 3.0 + 0.5) : percentDone / 100.0;
    float p = clamp(prog, 0.0, 1.0);
    float eased = p;
    eased = mix(eased, pow(p, mix(1.8, 0.6, easeIn / 100.0)), 0.5);
    eased = mix(eased, 1.0 - pow(1.0 - p, mix(1.8, 0.6, easeOut / 100.0)), 0.5);
    int pd = int(floor(panDirection + 0.5));
    vec2 dir = pd == 0 ? vec2(-1.0, 0.0) : (pd == 1 ? vec2(0.0, -1.0) : (pd == 2 ? vec2(1.0, 0.0) : vec2(0.0, 1.0)));
    if (invertWipe > 0.5) dir = -dir;
    float travel = mix(0.6, 1.6, rollSpeed / 100.0);
    float sep = separation / 100.0;
    vec2 outShift = fx_uv(dir * fx_px(vec2(1.0)).x * 0.0) + dir * eased * travel * (1.0 + sep * 0.4);
    outShift = vec2(dir.x * eased * travel * (1.0 + sep * 0.4), dir.y * eased * travel * (1.0 + sep * 0.4));
    vec2 inShift = vec2(dir.x * (eased - 1.0) * travel * (1.0 - sep * 0.4), dir.y * (eased - 1.0) * travel * (1.0 - sep * 0.4));
    float blurPhase = clamp(sin(p * 3.14159265) + blurDelay / 100.0 * (p - 0.5) * 2.0, 0.0, 1.2);
    float blurLen = min(blur * blurPhase + motionBlur * blurPhase, max(clipMotionBlur, 1.0) * 2.2);
    vec4 outCol = cxv3_pan_sample(uv, -outShift, dir, blurLen, false);
    vec4 inCol = cxv3_pan_sample(uv, -inShift, dir, blurLen, true);
    vec4 orig = cxv3_straight(uv);
    vec4 sharp = vec4(mix(orig.rgb, layerToReveal_connected ? fx_straight(textureLod(layerToReveal, uv, 0.0)).rgb : orig.rgb, eased), orig.a);
    vec4 comp;
    float inCover = layerToReveal_connected ? clamp(inCol.a + smoothstep(0.0, 0.15, eased), 0.0, 1.0) : 0.0;
    if (layerToReveal_connected) {
        comp = vec4(mix(outCol.rgb, inCol.rgb, clamp(eased * 1.15, 0.0, 1.0)), max(outCol.a, inCol.a));
    } else {
        comp = outCol;
    }
    if (useColoredBackground > 0.5) {
        float gap = clamp(abs(sep) * sin(p * 3.14159265), 0.0, 0.85);
        comp.rgb = mix(comp.rgb, backgroundColor.rgb, gap * (1.0 - comp.a * 0.5));
        comp.a = max(comp.a, gap);
    }
    vec3 applied = cxv3_apply(sharp.rgb, comp.rgb, blurApplyMode, blurApplyMix / 100.0);
    comp.rgb = mix(applied, sharp.rgb, clamp(blurMixWithOriginal / 100.0, 0.0, 1.0));
    comp.rgb = cxv3_hue(max(comp.rgb, vec3(0.0)), radians(ccHue));
    comp.rgb = cxv3_sat(comp.rgb, 1.0 + ccSaturation / 100.0);
    comp.rgb *= 1.0 + ccBrightness / 100.0;
    comp.rgb = (max(comp.rgb, vec3(0.0)) - 0.18) * (1.0 + ccContrast / 100.0) + 0.18;
    comp.rgb = pow(max(comp.rgb, vec3(0.0)), vec3(1.0 / max(ccGamma, 0.05)));
    comp.rgb.r *= 1.0 + ccTemperature / 200.0;
    comp.rgb.b *= 1.0 - ccTemperature / 200.0;
    if (viewEaseCurve > 0.5) {
        float curveY = 1.0 - eased;
        float line = 1.0 - smoothstep(0.0, 0.01, abs(uv.y - curveY));
        float marker = 1.0 - smoothstep(0.0, 0.02, distance(uv, vec2(p, curveY)));
        comp.rgb = mix(comp.rgb, vec3(0.2, 0.9, 0.4), max(line, marker) * 0.85);
    }
    return vec4(max(comp.rgb, vec3(0.0)), clamp(comp.a, 0.0, 1.0));
}
""",
 presets=[
  ("Classic Whip Left", {"animation":0,"percentDone":50,"blur":85,"motionBlur":90}),
  ("Whip Right", {"animation":0,"percentDone":50,"panDirection":2,"blur":85}),
  ("Vertical Pan Up", {"animation":0,"percentDone":50,"panDirection":1,"blur":80}),
  ("Vertical Pan Down", {"animation":0,"percentDone":50,"panDirection":3,"blur":80}),
  ("Fast Roll", {"animation":0,"percentDone":50,"rollSpeed":170,"blur":120,"clipMotionBlur":85}),
  ("Wide Separation", {"animation":0,"percentDone":50,"separation":110,"useColoredBackground":True}),
  ("Overlap Pan", {"animation":0,"percentDone":50,"separation":-60,"blur":70}),
  ("Delayed Blur", {"animation":0,"percentDone":50,"blurDelay":70,"blur":100}),
  ("Early Blur", {"animation":0,"percentDone":50,"blurDelay":-70,"blur":100}),
  ("Perpendicular Smear", {"animation":0,"percentDone":50,"perpendicularBlur":90,"blur":60}),
  ("Warm Whip", {"animation":0,"percentDone":50,"ccTemperature":55,"ccSaturation":30,"blur":90}),
  ("Ease Curve View", {"animation":0,"percentDone":50,"viewEaseCurve":True,"easeIn":70,"easeOut":15}),
  ("Screen Blur Pan", {"animation":0,"percentDone":50,"blurApplyMode":3,"blur":110,"xGlowShow":True,"xGlowAmt":30}),
 ]))

# ================= BCC Vignette =================
PLUGINS.append(dict(
 folder="cx_all/vignette", name="BCC Vignette", category="BCC Film Style", margin=160,
 match="BCC Vignette (unverified)", source="https://borisfx.com/documentation/continuum/bcc-vignette/ + BCC+ Vignette page",
 desc="Darken and/or blur the outer region with oval-to-square shape, softness, stretch, rotation and combine modes.",
 params=[
  P("center","Center",[0.5,0.5]),
  E("style","Style",["Color","Blur","Color and Blur"],2),
  F("radius","Radius (%)",65,5,200,unit="%",ae="Radius"),
  C("vignetteColor","Vignette Color","#000000"),
  F("vignetteColorOpacity","Vignette Color Opacity (%)",65,0,100,unit="%",ae="Vignette Color Opacity"),
  F("blurOffset","Blur Offset",0,-100,100),
  F("blurAmount","Blur Amount (px)",18,0,150,unit="px",ae="Blur Amount"),
  F("squareness","Squareness",25,0,100),
  F("softness","Softness (%)",55,0,100,unit="%",ae="Softness"),
  F("smoothSoftness","Smooth Softness",50,0,100),
  F("stretch","Stretch",0,-100,100),
  A("rotate","Rotate",0),
  F("sourceIntensity","Source Intensity (%)",100,0,200,unit="%",ae="Source Intensity"),
  E("combine","Combine",["Composite","Mult","Add","Screen","Subtract Inv."],0),
  # BCC+ Vignette additions
  E("viewMode","View",["Output","Shape"],0,ae="View"),
  F("blurX","Blur X (px)",0,0,150,unit="px",ae="Blur X"),
  F("blurY","Blur Y (px)",0,0,150,unit="px",ae="Blur Y"),
  B("blurGang","Blur-Gang",True),
  F("roundness","Roundness",50,0,100),
  F("distortion","Distortion",0,0,100),
  F("distortionSize","Distortion Size",40,1,200),
  F("randomize","Randomize",0,0,100),
  F("softnessX","Softness X (%)",55,0,100,unit="%",ae="Softness X"),
  F("softnessY","Softness Y (%)",55,0,100,unit="%",ae="Softness Y"),
  B("softnessGang","Softness-Gang",True),
  E("blendMode","Blend Mode",BLEND,0),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
 ],
 core=r"""
float cxv3_vig_mask(vec2 uv, float radiusScale) {
    vec2 d = fx_px(uv - center);
    d = fx_rot(d, -rotate);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    vec2 half_ = aurea.region.zw * 0.5 * (radius / 100.0) * radiusScale;
    half_.x *= 1.0 + stretch / 100.0;
    half_.y *= 1.0 - stretch / 200.0;
    vec2 q = d / max(half_, vec2(1.0));
    float expo = mix(2.0, 7.0, squareness / 100.0) * mix(0.7, 1.3, roundness / 100.0);
    float dist = pow(pow(abs(q.x), expo) + pow(abs(q.y), expo), 1.0 / expo);
    if (distortion > 0.01) {
        float n = fx_fbm(fx_px(uv) / max(distortionSize, 1.0) + randomize, 3);
        dist += (n - 0.5) * distortion / 100.0 * 0.45;
    }
    float softX = softnessGang > 0.5 ? softness : softnessX;
    float softY = softnessGang > 0.5 ? softness : softnessY;
    float soft = mix(softX, softY, clamp(abs(q.y) / max(length(q), 0.001), 0.0, 1.0)) / 100.0;
    float m = smoothstep(1.0 - soft, 1.0 + soft * 0.35, dist);
    m = pow(clamp(m, 0.0, 1.0), mix(0.55, 2.2, smoothSoftness / 100.0));
    return clamp(m, 0.0, 1.0);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    float mask = cxv3_vig_mask(uv, 1.0);
    if (viewMode > 0.5) return vec4(vec3(mask), 1.0);
    vec3 c = orig.rgb * sourceIntensity / 100.0;
    int st = int(floor(style + 0.5));
    if (st == 1 || st == 2) {
        float blurMask = cxv3_vig_mask(uv, 1.0 + blurOffset / 100.0);
        float bx = blurGang > 0.5 ? blurAmount : max(blurAmount, blurX);
        float by = blurGang > 0.5 ? blurAmount : max(blurAmount, blurY);
        vec3 blurC = fx_straight(cxv3_blur(uv, max(bx, by))).rgb;
        if (blurGang < 0.5 && abs(bx - by) > 1.0) {
            vec3 blurXc = fx_straight(cxv3_blur(uv + fx_uv(vec2(bx * 0.3, 0.0)), bx * 0.7)).rgb;
            vec3 blurYc = fx_straight(cxv3_blur(uv + fx_uv(vec2(0.0, by * 0.3)), by * 0.7)).rgb;
            blurC = mix(blurXc, blurYc, by / max(bx + by, 1.0));
        }
        c = mix(c, blurC * sourceIntensity / 100.0, blurMask);
    }
    if (st == 0 || st == 2) {
        float k = mask * vignetteColorOpacity / 100.0;
        int cb = int(floor(combine + 0.5));
        vec3 combined;
        if (cb == 1) combined = c * mix(vec3(1.0), vignetteColor.rgb, k);
        else if (cb == 2) combined = c + vignetteColor.rgb * k;
        else if (cb == 3) combined = 1.0 - (1.0 - clamp(c, 0.0, 1.0)) * (1.0 - vignetteColor.rgb * k);
        else if (cb == 4) combined = max(c - (1.0 - vignetteColor.rgb) * k, vec3(0.0));
        else combined = mix(c, vignetteColor.rgb, k);
        c = combined;
    }
    vec3 blended = fx_blend(orig.rgb, c, blendMode);
    c = mix(c, blended, step(0.5, blendMode));
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), orig.a);
}
""",
 presets=[
  ("Classic Dark Corners", {"radius":60,"vignetteColorOpacity":80,"softness":65}),
  ("Soft Oval", {"radius":75,"squareness":0,"softness":85,"vignetteColorOpacity":55}),
  ("Square Frame", {"radius":70,"squareness":95,"softness":35,"vignetteColorOpacity":70}),
  ("Blur Only", {"style":1,"blurAmount":45,"radius":60}),
  ("Color And Blur Strong", {"style":2,"blurAmount":40,"vignetteColorOpacity":75,"blurOffset":-25}),
  ("White Fade", {"vignetteColor":"#FFFFFF","vignetteColorOpacity":70,"softness":75}),
  ("Warm Glow Edges", {"vignetteColor":"#3A1E08","combine":2,"vignetteColorOpacity":60}),
  ("Screen Bright Edges", {"vignetteColor":"#FFE9C4","combine":3,"vignetteColorOpacity":55}),
  ("Rotated Rectangle", {"squareness":80,"rotate":18,"radius":72,"softness":45}),
  ("Wide Stretch", {"stretch":60,"radius":70,"vignetteColorOpacity":70}),
  ("Distorted Edge", {"distortion":65,"distortionSize":55,"randomize":42,"softness":50}),
  ("Hard Edge", {"softness":6,"smoothSoftness":15,"radius":68,"vignetteColorOpacity":85}),
  ("Shape View", {"viewMode":1,"squareness":60,"softness":60}),
 ]))

# ================= BCC Color Balance =================
PLUGINS.append(dict(
 folder="cx_missing/color-balance", name="BCC Color Balance", category="BCC Color and Tone", margin=64,
 match="BCC3Color Balance", source="https://borisfx.com/documentation/continuum/bcc-color-balance/",
 desc="True photographic RGB color correction with independent red, green and blue balance in Photo Positive, Photo Negative or Linear mode.",
 params=[
  E("balanceType","Type",["Photo Positive","Photo Negative","Linear"],0,ae="Type"),
  F("redBalance","Red Balance",0,-100,100),
  F("greenBalance","Green Balance",0,-100,100),
  F("blueBalance","Blue Balance",0,-100,100),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
 ],
 core=r"""
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    vec3 bal = vec3(redBalance, greenBalance, blueBalance) / 100.0;
    vec3 c = max(orig.rgb, vec3(0.0));
    int m = int(floor(balanceType + 0.5));
    if (m == 0) c = c * (1.0 + bal * clamp(c, 0.0, 1.0));
    else if (m == 1) c = c + bal * (1.0 - clamp(c, 0.0, 1.0)) * clamp(c * 4.0, 0.0, 1.0) * 0.6;
    else c = c + bal * 0.35;
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), orig.a);
}
""",
 presets=[
  ("Warm Correction", {"redBalance":35,"blueBalance":-30}),
  ("Cool Correction", {"redBalance":-35,"blueBalance":40}),
  ("Green Tint Fix", {"greenBalance":-45,"redBalance":15}),
  ("Magenta Push", {"redBalance":40,"blueBalance":35,"greenBalance":-25}),
  ("Teal Grade", {"greenBalance":30,"blueBalance":35,"redBalance":-30}),
  ("Negative Shadows Warm", {"balanceType":1,"redBalance":55,"blueBalance":-40}),
  ("Negative Shadows Cool", {"balanceType":1,"blueBalance":55,"redBalance":-40}),
  ("Linear Warm", {"balanceType":2,"redBalance":30,"greenBalance":8,"blueBalance":-28}),
  ("Linear Cool", {"balanceType":2,"blueBalance":32,"redBalance":-28}),
  ("Skin Warmth", {"redBalance":22,"greenBalance":6,"blueBalance":-18,"xGradeShow":True,"xSaturation":10}),
  ("Daylight Balance", {"redBalance":-18,"greenBalance":-6,"blueBalance":24}),
  ("Tungsten Balance", {"redBalance":28,"blueBalance":-42}),
  ("Extreme Cross", {"redBalance":80,"greenBalance":-60,"blueBalance":70}),
 ]))

# ================= BCC+ Fog =================
PLUGINS.append(dict(
 folder="cx_missing/fog", name="BCC+ Fog", category="BCC Optical Diffusion", margin=256,
 match="BCC+ Fog (unverified)", source="https://borisfx.com/documentation/continuum/bcc-fog/",
 desc="Soft misty atmosphere that glows highlights: fog blend, brightness, anisotropic blur and a luminance matte position/range.",
 params=[
  E("viewMode","View",["Output","Matte"],0,ae="View"),
  E("fogBlend","Blend",["Add","Screen"],1,ae="Blend"),
  F("fogBrightness","Brightness",60,0,200,ae="Brightness"),
  F("blurX","Blur X (px)",36,0,200,unit="px",ae="Blur X"),
  F("blurY","Blur Y (px)",36,0,200,unit="px",ae="Blur Y"),
  B("blurGang","Blur Gang",True),
  C("fogColor","Color","#FFFFFF",ae="Color"),
  F("mattePosition","Matte: Position",80,0,100,ae="Position"),
  F("matteRange","Matte: Range",45,0,100,ae="Range"),
  F("matteBlur","Matte: Blur (px)",12,0,100,unit="px",ae="Blur"),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
 ],
 core=r"""
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    float bx = blurX; float by = blurGang > 0.5 ? blurX : blurY;
    vec3 blurC = fx_straight(cxv3_blur(uv, max(bx, by))).rgb;
    if (blurGang < 0.5 && abs(bx - by) > 1.0) {
        vec3 blurXc = fx_straight(cxv3_blur(uv + fx_uv(vec2(bx * 0.25, 0.0)), bx * 0.75)).rgb;
        vec3 blurYc = fx_straight(cxv3_blur(uv + fx_uv(vec2(0.0, by * 0.25)), by * 0.75)).rgb;
        blurC = mix(blurXc, blurYc, by / max(bx + by, 1.0));
    }
    float matteSrc = fx_luma(fx_straight(cxv3_blur(uv, matteBlur)).rgb);
    float pos = mattePosition / 100.0;
    float rng = max(matteRange / 100.0, 0.01);
    float matte = clamp(1.0 - abs(matteSrc - pos) / rng, 0.0, 1.0);
    matte = matte * matte * (3.0 - 2.0 * matte);
    if (viewMode > 0.5) return vec4(vec3(matte), 1.0);
    vec3 fog = mix(blurC, fogColor.rgb * max(fx_luma(blurC), 0.05) * 1.6, 0.45);
    fog *= fogBrightness / 100.0 * matte;
    vec3 c;
    if (fogBlend < 0.5) c = orig.rgb + fog;
    else c = 1.0 - (1.0 - clamp(orig.rgb, 0.0, 1.0)) * (1.0 - clamp(fog, 0.0, 1.0));
    float a = clamp(orig.a + matte * fogBrightness / 300.0, 0.0, 1.0);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), mix(a, orig.a, mo));
}
""",
 presets=[
  ("Morning Mist", {"fogBrightness":75,"blurX":55,"mattePosition":70,"matteRange":60}),
  ("Highlight Glow Fog", {"fogBrightness":110,"mattePosition":92,"matteRange":32,"blurX":42}),
  ("Shadow Fog", {"mattePosition":12,"matteRange":40,"fogBrightness":70,"fogColor":"#B8C8D8"}),
  ("Warm Haze", {"fogColor":"#FFD9A8","fogBrightness":85,"mattePosition":65}),
  ("Cool Mist", {"fogColor":"#A8C8E8","fogBrightness":90,"mattePosition":60,"matteRange":70}),
  ("Additive Fog", {"fogBlend":0,"fogBrightness":55,"blurX":70}),
  ("Horizontal Streak Fog", {"blurGang":False,"blurX":130,"blurY":14,"fogBrightness":80}),
  ("Vertical Fog", {"blurGang":False,"blurX":14,"blurY":120,"fogBrightness":80}),
  ("Dense Fog", {"fogBrightness":160,"matteRange":95,"mattePosition":55,"blurX":80}),
  ("Subtle Diffusion", {"fogBrightness":32,"blurX":28,"mattePosition":80}),
  ("Matte View", {"viewMode":1,"mattePosition":75,"matteRange":45}),
  ("Pink Fog", {"fogColor":"#FFB8D0","fogBrightness":85,"mattePosition":72}),
  ("Night Fog", {"fogColor":"#5A6E8A","fogBrightness":65,"mattePosition":35,"matteRange":65}),
 ]))

# ================= BCC Levels Gamma =================
PLUGINS.append(dict(
 folder="cx_missing/levels-gamma", name="BCC Levels Gamma", category="BCC Color and Tone", margin=64,
 match="BCC3Levels Gamma", source="https://borisfx.com/documentation/continuum/bcc-levels-gamma/",
 desc="Input/output levels and gamma per channel selection for contrast control and shadow-noise cleanup.",
 params=[
  F("inputBlack","Input Black",0,0,255),
  F("inputWhite","Input White",255,0,255),
  F("gamma","Gamma",1,0.1,4),
  F("outputBlack","Output Black",0,0,255),
  F("outputWhite","Output White",255,0,255),
  E("channels","Channels",["RGB","Red","Green","Blue","Red and Green","Red and Blue","Green and Blue","Difference","Alpha"],0),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
 ],
 core=r"""
float cxv3_levels(float v) {
    float ib = inputBlack / 255.0; float iw = max(inputWhite / 255.0, ib + 0.004);
    float x = clamp((v - ib) / (iw - ib), 0.0, 1.0);
    x = pow(x, 1.0 / max(gamma, 0.05));
    return mix(outputBlack / 255.0, outputWhite / 255.0, x);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    vec3 lv = vec3(cxv3_levels(orig.r), cxv3_levels(orig.g), cxv3_levels(orig.b));
    float la = cxv3_levels(orig.a);
    int ch = int(floor(channels + 0.5));
    vec3 sel = vec3(1.0); float selA = 0.0;
    if (ch == 1) sel = vec3(1.0,0.0,0.0);
    else if (ch == 2) sel = vec3(0.0,1.0,0.0);
    else if (ch == 3) sel = vec3(0.0,0.0,1.0);
    else if (ch == 4) sel = vec3(1.0,1.0,0.0);
    else if (ch == 5) sel = vec3(1.0,0.0,1.0);
    else if (ch == 6) sel = vec3(0.0,1.0,1.0);
    else if (ch == 7) { lv = vec3(cxv3_levels(abs(orig.r - orig.g)), cxv3_levels(abs(orig.g - orig.b)), cxv3_levels(abs(orig.b - orig.r))); }
    else if (ch == 8) { sel = vec3(0.0); selA = 1.0; }
    vec3 c = mix(orig.rgb, lv, sel);
    float a = mix(orig.a, la, selA);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), mix(a, orig.a, mo));
}
""",
 presets=[
  ("Contrast Boost", {"inputBlack":28,"inputWhite":228}),
  ("Shadow Cleanup", {"inputBlack":55,"gamma":1.15}),
  ("Washed Out Fix", {"inputBlack":40,"inputWhite":205,"gamma":0.9}),
  ("Broadcast Safe", {"outputBlack":16,"outputWhite":235}),
  ("Lifted Blacks", {"outputBlack":42,"gamma":1.2}),
  ("Crushed Whites", {"outputWhite":205,"inputWhite":240}),
  ("Posterize Steep", {"inputBlack":105,"inputWhite":150}),
  ("Gamma Brighten", {"gamma":1.8}),
  ("Gamma Darken", {"gamma":0.55}),
  ("Red Channel Levels", {"channels":1,"inputBlack":35,"inputWhite":220}),
  ("Blue Channel Levels", {"channels":3,"inputBlack":20,"gamma":1.3}),
  ("Difference View", {"channels":7,"inputBlack":10,"inputWhite":180}),
  ("Alpha Levels", {"channels":8,"inputBlack":30,"inputWhite":225}),
 ]))

# ================= BCC Pyramid Blur =================
PLUGINS.append(dict(
 folder="cx_missing/pyramid-blur", name="BCC Pyramid Blur", category="BCC Blur & Sharpen", margin=256,
 match="BCC Pyramid Blur (unverified)", source="https://borisfx.com/documentation/continuum/bcc-pyramid-blur/",
 desc="Soft-focus pyramid blur with independent horizontal and vertical amounts, alpha blur and mirror edges.",
 params=[
  E("blurQuality","Blur Quality",["Fastest","Balanced","Smoothest"],1),
  B("lockBlur","Lock Blur",True),
  F("blur","Blur",35,0,200),
  F("verticalBlur","Vertical Blur",35,0,200),
  B("blurAlpha","Blur Alpha",True),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
  B("mirrorEdge","Mirror Edge"),
 ],
 core=r"""
vec4 cxv3_pyr_sample(vec2 uv) {
    return mirrorEdge > 0.5 ? fx_src(cxv3_edge_uv(uv, 3.0)) : fx_src(uv);
}
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    float bx = blur;
    float by = lockBlur > 0.5 ? blur : verticalBlur;
    int passes = blurQuality < 0.5 ? 1 : (blurQuality > 1.5 ? 3 : 2);
    vec4 sum = vec4(0.0); float wsum = 0.0;
    int taps = blurQuality < 0.5 ? 9 : 17;
    for (int i = 0; i < 17; ++i) {
        if (i >= taps) break;
        float t = taps > 1 ? float(i) / float(taps - 1) - 0.5 : 0.0;
        float w = pow(1.0 - abs(t) * 2.0, float(passes)) + 0.02;
        vec4 s = cxv3_pyr_sample(uv + fx_uv(vec2(t * bx * 2.0, 0.0)));
        sum += s * w; wsum += w;
    }
    vec4 hBlur = sum / max(wsum, 1e-5);
    sum = vec4(0.0); wsum = 0.0;
    for (int i = 0; i < 17; ++i) {
        if (i >= taps) break;
        float t = taps > 1 ? float(i) / float(taps - 1) - 0.5 : 0.0;
        float w = pow(1.0 - abs(t) * 2.0, float(passes)) + 0.02;
        vec2 suv = uv + fx_uv(vec2(0.0, t * by * 2.0));
        vec4 s = mirrorEdge > 0.5 ? fx_src(cxv3_edge_uv(suv, 3.0)) : fx_src(suv);
        // approximate separable pass by blending horizontal result at offset rows
        vec4 hs = cxv3_pyr_sample(suv + fx_uv(vec2(bx * 0.35, 0.0)));
        vec4 hs2 = cxv3_pyr_sample(suv - fx_uv(vec2(bx * 0.35, 0.0)));
        sum += mix(s, (hs + hs2) * 0.5 + hBlur * 0.0, clamp(bx / 60.0, 0.0, 0.75)) * w;
        wsum += w;
    }
    vec4 blurred = fx_straight(sum / max(wsum, 1e-5));
    if (blurAlpha < 0.5) blurred.a = orig.a;
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(blurred.rgb, vec3(0.0)), orig.rgb, mo), mix(blurred.a, orig.a, mo));
}
""",
 presets=[
  ("Soft Focus", {"blur":28,"blurQuality":2}),
  ("Dream Diffusion", {"blur":65,"blurQuality":2,"xGlowShow":True,"xGlowAmt":40}),
  ("Horizontal Smear", {"lockBlur":False,"blur":110,"verticalBlur":4}),
  ("Vertical Smear", {"lockBlur":False,"blur":4,"verticalBlur":110}),
  ("Fast Preview Blur", {"blur":45,"blurQuality":0}),
  ("Smoothest Heavy", {"blur":95,"blurQuality":2}),
  ("Mirror Edge Blur", {"blur":70,"mirrorEdge":True}),
  ("Alpha Preserved", {"blur":60,"blurAlpha":False}),
  ("Gentle Polish", {"blur":14,"blurQuality":2}),
  ("Anamorphic Soft", {"lockBlur":False,"blur":85,"verticalBlur":18,"blurQuality":2}),
  ("Half Mix Blur", {"blur":80,"mixOriginal":50}),
  ("Extreme Defocus", {"blur":170,"blurQuality":2,"mirrorEdge":True}),
  ("Balanced Portrait", {"blur":38,"blurQuality":1,"xDetailShow":True,"xDetailAmt":25}),
 ]))

# ================= BCC Witness Protection =================
PLUGINS.append(dict(
 folder="cx_missing/witness-protection", name="BCC Witness Protection", category="BCC Key and Blend", margin=256,
 match="Boris3WitnessProtection", source="https://borisfx.com/documentation/continuum/bcc-witnessprotection/",
 desc="Obscure a tracked oval region with blur, mosaic, brightness/contrast or tint. Manual center (no motion tracking in shader).",
 params=[
  E("effectMethod","Effect Method",["Blur","Mosaic","Bright-Contrast","Tint"],1),
  F("amountBrightness","Amount/Brightness",35,-100,200),
  F("contrastScramble","Contrast/Scramble",30,0,100),
  I("seed","Seed",7,0,999),
  C("tintColor","Color","#202020",ae="Color"),
  B("processAlpha","Process Alpha"),
  E("applyMode","Apply Mode",APPLY,0),
  F("applyMix","Apply Mix (%)",100,0,100,unit="%",ae="Apply Mix"),
  F("mixOriginal","Mix with Original (%)",0,0,100,unit="%",ae="Mix with Original"),
  F("offsetX","Offset X (px)",0,-1000,1000,unit="px",ae="Offset X"),
  F("offsetY","Offset Y (px)",0,-1000,1000,unit="px",ae="Offset Y"),
  F("regionRadius","Region Radius (%)",18,1,100,unit="%",ae="Region Radius"),
  F("stretchDirection","Stretch/Direction",0,-100,100),
  F("softness","Softness (%)",25,0,100,unit="%",ae="Softness"),
  B("invertMask","Invert",False,ae="Invert"),
  E("viewMask","View Mask",["Output","Chosen Pixels","Mask Unchosen Pixels","Source Image"],0),
  L("trackingSourceLayer","Tracking Source Layer"),
  B("trackOnTheFly","Track On-the-Fly"),
  P("trackerCenter","Tracker Center KF",[0.5,0.45]),
  F("targetSize","Target Size (%)",20,1,100,unit="%",ae="Target Size"),
 ],
 core=r"""
vec4 cxv3_core(vec2 uv) {
    vec4 orig = cxv3_straight(uv);
    vec2 ctr = trackerCenter + fx_uv(vec2(offsetX, offsetY));
    if (trackOnTheFly > 0.5) ctr += vec2(sin(aurea.time.x * 0.7), cos(aurea.time.x * 0.53)) * 0.012;
    vec2 d = fx_px(uv - ctr);
    float aspect = aurea.region.z / max(aurea.region.w, 1.0);
    float radPx = regionRadius / 100.0 * aurea.region.w * 0.5;
    if (trackOnTheFly > 0.5) radPx = mix(radPx, targetSize / 100.0 * aurea.region.w * 0.5, 0.35);
    vec2 ell = d / max(vec2(radPx * (1.0 + stretchDirection / 100.0), radPx * (1.0 - stretchDirection / 200.0)), vec2(1.0));
    float dist = length(ell);
    float soft = max(softness / 100.0, 0.01);
    float mask = 1.0 - smoothstep(1.0 - soft, 1.0 + soft * 0.3, dist);
    if (invertMask > 0.5) mask = 1.0 - mask;
    int vm = int(floor(viewMask + 0.5));
    if (vm == 1) return vec4(vec3(mask), 1.0);
    if (vm == 2) return vec4(mix(vec3(1.0, 0.15, 0.15), orig.rgb, mask), orig.a);
    if (vm == 3) return trackingSourceLayer_connected ? fx_straight(textureLod(trackingSourceLayer, uv, 0.0)) : orig;
    vec4 effected = orig;
    int m = int(floor(effectMethod + 0.5));
    float amt = amountBrightness;
    if (m == 0) {
        effected = fx_straight(cxv3_blur(uv, max(amt, 0.0) * 0.6));
    } else if (m == 1) {
        float cell = exp2(clamp(amt / 12.0, 1.0, 7.0));
        vec2 cellId = floor(fx_px(uv) / cell);
        vec2 scrambleOff = (fx_hash2(cellId + float(seed)) - 0.5) * cell * (contrastScramble / 25.0);
        vec2 cellUv = (cellId * cell + cell * 0.5 + scrambleOff) / aurea.region.zw;
        effected = cxv3_straight(cellUv);
        effected = fx_straight(cxv3_blur(cellUv, cell * 0.22));
    } else if (m == 2) {
        effected.rgb = (orig.rgb - 0.18) * (1.0 + contrastScramble / 100.0) + 0.18;
        effected.rgb *= 1.0 + amt / 100.0;
    } else {
        effected.rgb = mix(orig.rgb, tintColor.rgb, clamp(amt / 100.0, 0.0, 1.0));
    }
    if (processAlpha > 0.5) effected.a = mix(orig.a, effected.a, mask);
    else effected.a = orig.a;
    vec3 applied = cxv3_apply(orig.rgb, max(effected.rgb, vec3(0.0)), applyMode, applyMix / 100.0);
    vec3 c = mix(orig.rgb, applied, mask);
    float a = mix(orig.a, effected.a, mask);
    float mo = clamp(mixOriginal / 100.0, 0.0, 1.0);
    return vec4(mix(max(c, vec3(0.0)), orig.rgb, mo), mix(a, orig.a, mo));
}
""",
 presets=[
  ("Face Mosaic", {"effectMethod":1,"amountBrightness":42,"contrastScramble":35,"regionRadius":16}),
  ("Face Blur", {"effectMethod":0,"amountBrightness":70,"regionRadius":17,"softness":45}),
  ("Logo Blur Wide", {"effectMethod":0,"amountBrightness":55,"regionRadius":24,"stretchDirection":65}),
  ("Plate Mosaic", {"effectMethod":1,"amountBrightness":55,"regionRadius":13,"stretchDirection":80,"softness":12}),
  ("Scrambled Mosaic", {"effectMethod":1,"amountBrightness":38,"contrastScramble":95,"seed":42}),
  ("Dark Tint Box", {"effectMethod":3,"amountBrightness":92,"tintColor":"#0A0A0A","regionRadius":18,"softness":8}),
  ("Highlight Subject", {"effectMethod":2,"amountBrightness":-35,"contrastScramble":20,"invertMask":True,"regionRadius":22}),
  ("Brighten Region", {"effectMethod":2,"amountBrightness":45,"contrastScramble":25,"regionRadius":20}),
  ("Soft Oval Blur", {"effectMethod":0,"amountBrightness":45,"softness":85,"regionRadius":21}),
  ("Tall Region", {"effectMethod":1,"amountBrightness":40,"stretchDirection":-70,"regionRadius":20}),
  ("Offset Region", {"effectMethod":0,"amountBrightness":60,"offsetX":140,"offsetY":-60}),
  ("View Chosen Pixels", {"viewMask":1,"regionRadius":19,"stretchDirection":30}),
  ("Mask Unchosen View", {"viewMask":2,"regionRadius":19}),
 ]))

# ================= builder =================
def build():
    mapping = {"bundle": "continuum_g2", "version": VERSION,
               "note": "AE matchNames from aenhancers CS5 list / pattern guesses; ALL unverified on current AE. Param aeMatchName unknown (null). Defaults/ranges mostly undocumented by Boris; promo values, unverified. Extension params have no AE counterpart.",
               "plugins": []}
    for spec in PLUGINS:
        folder = SRC / spec["folder"]
        assert folder.is_dir(), folder
        orig_params = spec["params"]
        all_params = orig_params + ext_params()
        ids = [p["id"] for p in all_params]
        assert len(ids) == len(set(ids)), (spec["folder"], "dup ids")
        assert 80 <= len(all_params) <= 160, (spec["folder"], len(all_params))
        for p in all_params:
            assert len(p["id"]) <= 32 and len(p["label"]) <= 48, p
            if "visible_if" in p:
                assert p["visible_if"]["param"] in ids, p
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= p["default"] <= p["max"], p
        defaults = {p["id"]: p["default"] for p in all_params if "default" in p}
        by_id = {p["id"]: p for p in all_params}
        presets = [{"id": "default", "name": "Default", "set": dict(defaults)}]
        seen = {json.dumps(defaults, sort_keys=True)}
        for name, over in spec["presets"]:
            s = dict(defaults)
            for k, v in over.items():
                assert k in by_id, (spec["folder"], name, k)
                p = by_id[k]
                if p["type"] in ("float", "int", "angle"):
                    assert p["min"] <= v <= p["max"], (spec["folder"], name, k, v)
                if p["type"] == "enum":
                    assert 0 <= v < len(p["options"]), (spec["folder"], name, k, v)
                s[k] = v
            key = json.dumps(s, sort_keys=True)
            assert key not in seen, (spec["folder"], name, "dup preset")
            seen.add(key)
            presets.append({"id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                            "name": name, "set": s})
        assert len(presets) == 14, (spec["folder"], len(presets))
        frag = SHARED + HELPERS + spec["core"] + WRAP
        for p in all_params:
            assert re.search(r"\b" + re.escape(p["id"]) + r"\b", frag), (spec["folder"], "unused", p["id"])
        clean = []
        for p in all_params:
            q = {k: v for k, v in p.items() if not k.startswith("_")}
            clean.append(q)
        desc_en = (spec["desc"] + " Independent counterpart of the Boris FX Continuum filter \""
                   + spec["name"] + "\" for AUREA, written from scratch. Not affiliated with or endorsed by Boris FX.")
        assert len(desc_en) <= 512, (spec["folder"], len(desc_en))
        manifest = {
            "aureaPlugin": 3.1,
            "id": "community.borisfx-continuum." + spec["folder"].split("/")[1],
            "version": VERSION,
            "author": "aurea-plugins (independent implementation)",
            "name": {"en": spec["name"], "pt-BR": spec["name"]},
            "description": {"en": desc_en,
                            "pt-BR": spec["desc"] + " Equivalente independente do filtro \"" + spec["name"]
                                     + "\" do Boris FX Continuum para o AUREA, escrito do zero. Sem vinculo com a Boris FX."},
            "category": spec["category"],
            "kind": "shader",
            "params": clean,
            "presets": presets,
            "passes": [{"shader": "pass1.frag"}],
            "margin": spec["margin"],
        }
        assert len(manifest["category"]) <= 32
        (folder / "plugin.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "pass1.frag").write_text(frag, encoding="utf-8")
        for stale in ("pass2.frag", "pass3.frag", "pass4.frag"):
            f = folder / stale
            if f.exists():
                f.unlink()
        mapping["plugins"].append({
            "pluginId": manifest["id"], "folder": "claude-src/" + spec["folder"],
            "aeMatchName": spec["match"], "aeMatchNameVerified": False,
            "source": spec["source"],
            "originalParamCount": len(orig_params),
            "params": [{"id": p["id"], "aeMatchName": None, "aeMatchNameVerified": False,
                        "aeLabel": p["_ae"], "unit": p["_unit"],
                        "scale": 0.01 if p["_unit"] == "%" else 1,
                        "original": p in orig_params} for p in all_params],
        })
        print(spec["folder"], len(orig_params), "+", len(all_params) - len(orig_params), "=", len(all_params), "params, 14 presets")
    out = ROOT / "docs" / "aep" / "continuum_g2.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(mapping, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("mapping ->", out)

if __name__ == "__main__":
    build()
