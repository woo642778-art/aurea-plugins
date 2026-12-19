#!/usr/bin/env python3
"""V3 pass group 5: Boris FX Continuum (13 effects).

Original BCC control sets first, in documented order with exact labels
(Boris FX Continuum documentation, accessed 2026-12-19; see
docs/aep/continuum_g5.json for per-effect sources and matchName status).
Common host systems that cannot exist in a shader plugin (Mocha tracking,
PixelChooser spline/ML mattes, Beat Reactor audio, FX Editor) are NOT
recreated as fake originals; a simplified mask/compare extension is
provided instead and labelled as an extension.  Extensions follow the
originals, gated by visible_if section toggles, neutral by default.
Every plugin is core pass + final wrap pass (grade/detail/glow/grain/
vignette/mask/compare/output), version 3.0.0, 14 presets, 80-160 params.

Run: python3 tools/batches/cx_v3_g5.py [slug ...]
Writes only the 13 plugin folders under claude-src/cx_all|cx_missing and
docs/aep/continuum_g5.json.  Does not touch dist/git/Drive.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = (ROOT / "tools" / "shared.glsl").read_text(encoding="utf-8")
VERSION = "3.0.0"

APPLY = ["Normal", "Add", "Subtract", "Multiply", "Screen", "Overlay",
         "Soft Light", "Hard Light", "Vivid Light", "Linear Light",
         "Pin Light", "Hard Mix", "Darken", "Lighten", "Difference",
         "Exclusion", "Hue", "Saturation", "Color", "Luminosity",
         "Divide", "Color Dodge", "Color Burn", "Linear Dodge",
         "Linear Burn", "Darker Color", "Lighter Color"]
GPU = ["Default", "16 Bit Float", "32 Bit Float", "Disabled"]
EDGE = ["Transparent", "Repeat", "Reflect", "Warp"]
COMPARE = ["Off", "Side By Side", "Wipe"]


def _p(kind, i, label, orig, **kw):
    d = {"id": i, "type": kind, "label": label}
    d.update(kw)
    d["_orig"] = orig
    return d


def F(i, label, d, lo, hi, orig=True, vis=None):
    p = _p("float", i, label, orig, default=d, min=lo, max=hi)
    if vis:
        p["visible_if"] = vis
    return p


def I(i, label, d, lo, hi, orig=True, vis=None):
    p = _p("int", i, label, orig, default=d, min=lo, max=hi)
    if vis:
        p["visible_if"] = vis
    return p


def B(i, label, d=False, orig=True, vis=None):
    p = _p("bool", i, label, orig, default=d)
    if vis:
        p["visible_if"] = vis
    return p


def E(i, label, options, d=0, orig=True, vis=None):
    p = _p("enum", i, label, orig, options=options, default=d)
    if vis:
        p["visible_if"] = vis
    return p


def C(i, label, d, orig=True, vis=None):
    p = _p("color", i, label, orig, default=d)
    if vis:
        p["visible_if"] = vis
    return p


def P(i, label, d=(0.5, 0.5), orig=True, vis=None):
    p = _p("point", i, label, orig, default=list(d))
    if vis:
        p["visible_if"] = vis
    return p


def A(i, label, d=0, orig=True, vis=None):
    p = _p("angle", i, label, orig, default=d, min=-360, max=360)
    if vis:
        p["visible_if"] = vis
    return p


def LI(i, label, orig=True, vis=None):
    p = _p("layerImage", i, label, orig)
    if vis:
        p["visible_if"] = vis
    return p


def GR(i, label, orig=True):
    return _p("gradient", i, label, orig)


def vis(param, equals):
    return {"param": param, "equals": equals}


def X(p):
    """Mark a param as extension (label already carries Ext wording)."""
    p["_orig"] = False
    return p


# ---------------------------------------------------------------- final wrap
# Neutral extension suite applied in the last pass of every plugin.
def final_params():
    g = lambda i: vis("extGradeOn", True)      # noqa: E731
    d = lambda i: vis("extDetailOn", True)     # noqa: E731
    gl = lambda i: vis("extGlowOn", True)      # noqa: E731
    gr = lambda i: vis("extGrainOn", True)     # noqa: E731
    vg = lambda i: vis("extVigOn", True)       # noqa: E731
    mk = lambda i: vis("extMaskOn", True)      # noqa: E731
    cp = lambda i: vis("extCompareOn", True)   # noqa: E731
    return [
        X(B("extGradeOn", "Ext Grade Section", False)),
        X(F("extBrightness", "Ext Brightness (%)", 100, 0, 300, vis=g(0))),
        X(F("extContrast", "Ext Contrast (%)", 100, 0, 300, vis=g(0))),
        X(F("extSaturation", "Ext Saturation (%)", 100, 0, 300, vis=g(0))),
        X(A("extHue", "Ext Hue Shift", 0, vis=g(0))),
        X(F("extGamma", "Ext Gamma", 1, 0.2, 3, vis=g(0))),
        X(F("extTemperature", "Ext Temperature (%)", 0, -100, 100, vis=g(0))),
        X(F("extTint", "Ext Tint G-M (%)", 0, -100, 100, vis=g(0))),
        X(F("extLift", "Ext Lift (%)", 0, -50, 50, vis=g(0))),
        X(F("extGain", "Ext Gain (%)", 100, 0, 300, vis=g(0))),
        X(F("extBlackPoint", "Ext Black Point (%)", 0, 0, 90, vis=g(0))),
        X(F("extWhitePoint", "Ext White Point (%)", 100, 10, 100, vis=g(0))),
        X(B("extDetailOn", "Ext Detail Section", False)),
        X(F("extSharpen", "Ext Sharpen (%)", 0, 0, 300, vis=d(0))),
        X(F("extSharpenRadius", "Ext Sharpen Radius (px)", 2, 0.5, 24, vis=d(0))),
        X(F("extSmooth", "Ext Smooth (%)", 0, 0, 100, vis=d(0))),
        X(F("extEdgeProtect", "Ext Edge Protect (%)", 50, 0, 100, vis=d(0))),
        X(B("extGlowOn", "Ext Glow Section", False)),
        X(F("extGlowAmt", "Ext Glow Amount (%)", 0, 0, 300, vis=gl(0))),
        X(F("extGlowRadius", "Ext Glow Radius (px)", 36, 1, 300, vis=gl(0))),
        X(F("extGlowThreshold", "Ext Glow Threshold (%)", 60, 0, 100, vis=gl(0))),
        X(C("extGlowColor", "Ext Glow Color", "#FFFFFF", vis=gl(0))),
        X(E("extGlowBlend", "Ext Glow Blend", ["Add", "Screen", "Lighten"], 0, vis=gl(0))),
        X(B("extGrainOn", "Ext Grain Section", False)),
        X(F("extGrainAmt", "Ext Grain Amount (%)", 0, 0, 100, vis=gr(0))),
        X(F("extGrainSize", "Ext Grain Size (px)", 1.5, 0.5, 8, vis=gr(0))),
        X(F("extGrainColor", "Ext Grain Colour (%)", 30, 0, 100, vis=gr(0))),
        X(B("extGrainAnim", "Ext Animated Grain", True, vis=gr(0))),
        X(F("extSeed", "Ext Random Seed", 7, 0, 1000, vis=gr(0))),
        X(B("extVigOn", "Ext Vignette Section", False)),
        X(F("extVigAmt", "Ext Vignette (%)", 0, 0, 100, vis=vg(0))),
        X(F("extVigRadius", "Ext Vignette Radius (%)", 68, 5, 150, vis=vg(0))),
        X(F("extVigSoft", "Ext Vignette Softness (%)", 45, 0, 100, vis=vg(0))),
        X(C("extVigColor", "Ext Vignette Color", "#000000", vis=vg(0))),
        X(P("extVigCenter", "Ext Vignette Center", vis=vg(0))),
        X(B("extMaskOn", "Ext Mask Section", False)),
        X(E("extMaskMode", "Ext Mask Mode",
            ["Ellipse", "Rectangle", "Luma", "Alpha", "Gradient"], 0, vis=mk(0))),
        X(P("extMaskCenter", "Ext Mask Center", vis=mk(0))),
        X(F("extMaskSize", "Ext Mask Size (%)", 60, 1, 200, vis=mk(0))),
        X(F("extMaskFeather", "Ext Mask Feather (%)", 25, 0, 100, vis=mk(0))),
        X(B("extMaskInvert", "Ext Mask Invert", False, vis=mk(0))),
        X(F("extMaskLow", "Ext Mask Luma Low (%)", 20, 0, 100, vis=mk(0))),
        X(F("extMaskHigh", "Ext Mask Luma High (%)", 80, 0, 100, vis=mk(0))),
        X(B("extCompareOn", "Ext Compare Section", False)),
        X(E("extCompareMode", "Ext Compare Mode",
            ["Wipe Vertical", "Wipe Horizontal", "Side By Side", "Difference"],
            0, vis=cp(0))),
        X(F("extComparePos", "Ext Compare Position (%)", 50, 0, 100, vis=cp(0))),
        X(F("extCompareLine", "Ext Compare Line (px)", 2, 0, 12, vis=cp(0))),
        X(E("extBlendMode", "Ext Blend With Original", APPLY, 0)),
        X(F("extBlendMix", "Ext Blend Mix (%)", 100, 0, 100)),
        X(F("extMasterMix", "Ext Master Mix (%)", 100, 0, 100)),
        X(F("extOpacity", "Ext Opacity (%)", 100, 0, 100)),
        X(F("extAlphaScale", "Ext Alpha Scale (%)", 100, 0, 200)),
        X(F("extDither", "Ext Dither (%)", 0, 0, 100)),
        X(I("extPosterize", "Ext Posterize Levels", 0, 0, 64)),
        X(B("extInvert", "Ext Invert Colors", False)),
        X(F("extPulseAmt", "Ext Pulse Amount (%)", 0, 0, 100)),
        X(F("extPulseSpeed", "Ext Pulse Speed (Hz)", 0.5, 0, 10)),
        X(F("extTimePhase", "Ext Time Phase (s)", 0, -60, 60)),
    ]


# GLSL helpers shared by core passes (cx_ prefix; shared.glsl is fx_).
CX_COMMON = r"""
vec3 cx_sat(vec3 q_c, float q_a) {
    return max(mix(vec3(fx_luma(q_c)), q_c, q_a), vec3(0.0));
}
vec3 cx_hue(vec3 q_c, float q_ang) {
    vec3 q_h = fx_rgb2hsv(max(q_c, vec3(0.0)));
    q_h.x = fract(q_h.x + q_ang / 6.2831853);
    return fx_hsv2rgb(q_h);
}
// BCC-style apply modes (27 entries in the APPLY list), own formulae.
vec3 cx_apply(vec3 q_b, vec3 q_t, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return q_b + q_t;
    if (q_m == 2) return max(q_b - q_t, vec3(0.0));
    if (q_m == 3) return q_b * q_t;
    if (q_m == 4) return q_b + q_t - q_b * q_t;
    if (q_m == 5) return mix(2.0 * q_b * q_t,
        1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_t), step(0.5, q_b));
    if (q_m == 6) return mix(q_b - (1.0 - 2.0 * q_t) * q_b * (1.0 - q_b),
        q_b + (2.0 * q_t - 1.0) * (sqrt(max(q_b, 0.0)) - q_b), step(0.5, q_t));
    if (q_m == 7) return mix(2.0 * q_b * q_t,
        1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_t), step(0.5, q_t));
    if (q_m == 8) return mix(1.0 - (1.0 - q_b) / max(2.0 * q_t, 1e-4),
        q_b / max(2.0 * (1.0 - q_t), 1e-4), step(0.5, q_t));
    if (q_m == 9) return clamp(q_b + 2.0 * q_t - 1.0, 0.0, 4.0);
    if (q_m == 10) return mix(max(q_b, 2.0 * q_t - 1.0),
        min(q_b, 2.0 * q_t), step(0.5, q_t));
    if (q_m == 11) return step(vec3(1.0), q_b + q_t);
    if (q_m == 12) return min(q_b, q_t);
    if (q_m == 13) return max(q_b, q_t);
    if (q_m == 14) return abs(q_b - q_t);
    if (q_m == 15) return q_b + q_t - 2.0 * q_b * q_t;
    if (q_m >= 16 && q_m <= 19) {
        vec3 q_hb = fx_rgb2hsv(max(q_b, 0.0));
        vec3 q_ht = fx_rgb2hsv(max(q_t, 0.0));
        if (q_m == 16) return fx_hsv2rgb(vec3(q_ht.x, q_hb.y, q_hb.z));
        if (q_m == 17) return fx_hsv2rgb(vec3(q_hb.x, q_ht.y, q_hb.z));
        if (q_m == 18) return fx_hsv2rgb(vec3(q_ht.x, q_ht.y, q_hb.z));
        return fx_hsv2rgb(vec3(q_hb.x, q_hb.y, q_ht.z));
    }
    if (q_m == 20) return q_b / max(q_t, vec3(1e-4));
    if (q_m == 21) return q_b / max(1.0 - q_t, vec3(1e-4));
    if (q_m == 22) return 1.0 - (1.0 - q_b) / max(q_t, vec3(1e-4));
    if (q_m == 23) return q_b + q_t;
    if (q_m == 24) return max(q_b + q_t - 1.0, vec3(0.0));
    if (q_m == 25) return mix(q_t, q_b, step(fx_luma(q_b), fx_luma(q_t)));
    if (q_m == 26) return mix(q_b, q_t, step(fx_luma(q_b), fx_luma(q_t)));
    return q_t;
}
// Composite effect result over source with an apply mode + mix, then
// Mix With Original (0 = full effect, 100 = untouched source, BCC style).
vec4 cx_finish_orig(vec4 q_eff, vec2 q_uv, float q_mode, float q_apply_mix,
                    float q_mix_orig) {
    vec4 q_src = fx_src(q_uv);
    vec4 q_b = fx_straight(q_src);
    vec4 q_t = fx_straight(q_eff);
    vec3 q_applied = mix(q_t.rgb, cx_apply(q_b.rgb, q_t.rgb, q_mode),
                         clamp(q_apply_mix * 0.01, 0.0, 1.0) * q_b.a);
    float q_a = q_t.a + q_b.a * (1.0 - q_t.a);
    vec4 q_out = vec4(q_applied, q_a);
    float q_m = clamp(q_mix_orig * 0.01, 0.0, 1.0);
    return fx_out(vec4(mix(q_out.rgb, q_b.rgb, q_m),
                       mix(q_out.a, q_src.a, q_m)));
}
vec2 cx_edge_uv(vec2 q_uv, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return clamp(q_uv, vec2(0.001), vec2(0.999));
    if (q_m == 2 || q_m == 3) {
        vec2 q_w = mod(q_uv, vec2(2.0));
        return mix(q_w, vec2(2.0) - q_w, step(vec2(1.0), q_w));
    }
    return q_uv;
}
float cx_chan(vec4 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec3 q_s = fx_straight(q_c).rgb;
    if (q_m == 1) return q_s.r * q_c.a;
    if (q_m == 2) return q_s.g * q_c.a;
    if (q_m == 3) return q_s.b * q_c.a;
    if (q_m == 4) return 1.0 - fx_luma(q_s) * q_c.a;
    if (q_m == 5) return fx_luma(q_s);
    if (q_m == 6) return q_c.a;
    if (q_m == 7) return 1.0 - q_c.a;
    return fx_luma(q_s) * q_c.a;
}
float cx_edge_mag(vec2 q_uv, float q_px) {
    vec2 q_o = fx_uv(vec2(q_px));
    float q_c = fx_luma(fx_straight(fx_src(q_uv)).rgb);
    float q_x = fx_luma(fx_straight(fx_src(q_uv + vec2(q_o.x, 0.0))).rgb)
              - fx_luma(fx_straight(fx_src(q_uv - vec2(q_o.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_o.y))).rgb)
              - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_o.y))).rgb);
    return length(vec2(q_x, q_y)) + abs(q_c - q_c);
}
vec4 cx_compare(vec4 q_eff, vec2 q_uv, float q_mode, float q_pos,
                float q_offset) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 0) return q_eff;
    if (q_m == 1) {
        vec2 q_suv = vec2(q_uv.x < 0.5 ? q_uv.x * 2.0 : (q_uv.x - 0.5) * 2.0,
                          q_uv.y);
        q_suv.x = clamp(q_suv.x + (q_uv.x < 0.5 ? 0.0 : q_offset * 0.001),
                        0.0, 1.0);
        return q_uv.x < 0.5 ? fx_src(q_suv) : q_eff;
    }
    float q_w = q_pos * 0.01;
    return q_uv.x < q_w ? fx_src(q_uv) : q_eff;
}
"""

# Final wrap pass body (reads fxa).  All ext* params are used here.
FINAL_PASS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_eff = textureLod(fxa, uv, 0.0);
    vec4 q_c = fx_straight(q_eff);
    vec4 q_b = fx_straight(q_src);
    if (extDetailOn > 0.5) {
        vec2 q_o = fx_uv(vec2(extSharpenRadius));
        vec4 q_blur = (textureLod(fxa, uv + vec2(q_o.x, 0.0), 0.0)
                     + textureLod(fxa, uv - vec2(q_o.x, 0.0), 0.0)
                     + textureLod(fxa, uv + vec2(0.0, q_o.y), 0.0)
                     + textureLod(fxa, uv - vec2(0.0, q_o.y), 0.0)) * 0.25;
        vec3 q_bs = fx_straight(q_blur).rgb;
        float q_edge = clamp(length(q_c.rgb - q_bs) * 3.0, 0.0, 1.0);
        float q_prot = mix(1.0, q_edge, extEdgeProtect * 0.01);
        q_c.rgb += (q_c.rgb - q_bs) * (extSharpen * 0.01) * q_prot;
        q_c.rgb = mix(q_c.rgb, q_bs, clamp(extSmooth * 0.01, 0.0, 1.0));
        q_c.a = mix(q_c.a, q_blur.a, clamp(extSmooth * 0.01, 0.0, 1.0) * 0.5);
    }
    if (extGlowOn > 0.5 && extGlowAmt > 0.01) {
        float q_th = extGlowThreshold * 0.01;
        vec3 q_g = vec3(0.0);
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_a = float(q_i) * 0.5235988;
            vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * extGlowRadius);
            q_g += fx_bright(textureLod(fxa, uv + q_off, 0.0), q_th, 0.25).rgb;
            q_g += fx_bright(textureLod(fxa, uv + q_off * 0.5, 0.0), q_th, 0.25).rgb;
        }
        q_g = q_g / 24.0 * extGlowColor.rgb;
        vec3 q_add = q_c.rgb + q_g * (extGlowAmt * 0.01);
        vec3 q_scr = q_c.rgb + q_g * (extGlowAmt * 0.01)
                   - q_c.rgb * q_g * (extGlowAmt * 0.01);
        vec3 q_lit = max(q_c.rgb, q_g * (extGlowAmt * 0.01));
        int q_gm = int(floor(extGlowBlend + 0.5));
        q_c.rgb = q_gm == 1 ? q_scr : (q_gm == 2 ? q_lit : q_add);
        q_c.a = max(q_c.a, clamp(fx_luma(q_g) * extGlowAmt * 0.01, 0.0, 1.0));
    }
    if (extGradeOn > 0.5) {
        float q_bp = extBlackPoint * 0.01;
        float q_wp = max(extWhitePoint * 0.01, q_bp + 0.01);
        q_c.rgb = clamp((q_c.rgb - q_bp) / (q_wp - q_bp), 0.0, 4.0);
        q_c.rgb = q_c.rgb * (extGain * 0.01) + extLift * 0.01;
        q_c.rgb *= extBrightness * 0.01;
        q_c.rgb = (q_c.rgb - vec3(0.18)) * (extContrast * 0.01) + vec3(0.18);
        q_c.rgb = pow(max(q_c.rgb, vec3(0.0)), vec3(1.0 / max(extGamma, 0.05)));
        float q_t = extTemperature * 0.01;
        float q_ti = extTint * 0.01;
        q_c.rgb *= vec3(1.0 + q_t * 0.35, 1.0 - q_ti * 0.22, 1.0 - q_t * 0.35);
        q_c.rgb = cx_sat(q_c.rgb, extSaturation * 0.01);
        if (abs(extHue) > 0.001) q_c.rgb = cx_hue(q_c.rgb, extHue);
    }
    if (extPulseAmt > 0.01) {
        float q_p = sin((aurea.time.x + extTimePhase) * extPulseSpeed
                        * 6.2831853);
        q_c.rgb *= 1.0 + q_p * (extPulseAmt * 0.01) * 0.45;
    }
    if (extVigOn > 0.5 && extVigAmt > 0.01) {
        float q_d = length((uv - extVigCenter) * vec2(1.0, 1.0)) * 1.4142;
        float q_r = extVigRadius * 0.01;
        float q_soft = max(extVigSoft * 0.01, 0.01);
        float q_v = smoothstep(q_r, q_r + q_soft, q_d) * (extVigAmt * 0.01);
        q_c.rgb = mix(q_c.rgb, extVigColor.rgb, clamp(q_v, 0.0, 1.0));
    }
    if (extGrainOn > 0.5 && extGrainAmt > 0.01) {
        float q_frame = extGrainAnim > 0.5
            ? floor((aurea.time.x + extTimePhase) * 24.0) : 0.0;
        vec2 q_cell = floor(fx_px(uv) / max(extGrainSize, 0.25));
        float q_g1 = fx_hash(q_cell + vec2(extSeed, q_frame * 13.7));
        float q_g2 = fx_hash(q_cell * 1.31 + vec2(q_frame * 7.1, extSeed));
        vec3 q_mono = vec3((q_g1 + q_g2) * 0.5 - 0.5);
        vec3 q_col = vec3(q_g1, mix(q_g1, q_g2, 0.5), q_g2) - vec3(0.5);
        vec3 q_gr = mix(q_mono, q_col, extGrainColor * 0.01);
        q_c.rgb += q_gr * (extGrainAmt * 0.01) * 0.35
                 * (0.35 + 0.65 * (1.0 - clamp(fx_luma(q_c.rgb), 0.0, 1.0)));
    }
    if (extInvert > 0.5) q_c.rgb = vec3(1.0) - clamp(q_c.rgb, 0.0, 1.0);
    if (extPosterize > 0.5) {
        float q_lv = max(extPosterize, 2.0);
        q_c.rgb = floor(clamp(q_c.rgb, 0.0, 1.0) * q_lv) / q_lv;
    }
    if (extDither > 0.01) {
        float q_dth = fx_hash(floor(fx_px(uv)) + extSeed) - 0.5;
        q_c.rgb += q_dth * (extDither * 0.01) / 255.0 * 8.0;
    }
    float q_mask = 1.0;
    if (extMaskOn > 0.5) {
        int q_mm = int(floor(extMaskMode + 0.5));
        float q_sz = max(extMaskSize * 0.01, 0.01);
        float q_fe = max(extMaskFeather * 0.01, 0.001);
        if (q_mm == 0) {
            float q_d = length(uv - extMaskCenter) / q_sz;
            q_mask = 1.0 - smoothstep(1.0 - q_fe, 1.0, q_d);
        } else if (q_mm == 1) {
            vec2 q_d = abs(uv - extMaskCenter) / q_sz;
            q_mask = 1.0 - smoothstep(1.0 - q_fe, 1.0, max(q_d.x, q_d.y));
        } else if (q_mm == 2) {
            float q_l = fx_luma(q_b.rgb);
            q_mask = smoothstep(extMaskLow * 0.01, extMaskLow * 0.01 + q_fe, q_l)
                   * (1.0 - smoothstep(extMaskHigh * 0.01,
                                       extMaskHigh * 0.01 + q_fe, q_l));
        } else if (q_mm == 3) {
            q_mask = smoothstep(extMaskLow * 0.01, extMaskHigh * 0.01, q_src.a);
        } else {
            float q_gd = dot(uv - extMaskCenter, vec2(0.7071)) / q_sz + 0.5;
            q_mask = smoothstep(0.5 - q_fe, 0.5 + q_fe, q_gd);
        }
        if (extMaskInvert > 0.5) q_mask = 1.0 - q_mask;
    }
    vec3 q_blended = mix(q_c.rgb, cx_apply(q_b.rgb, q_c.rgb, extBlendMode),
                         clamp(extBlendMix * 0.01, 0.0, 1.0) * q_b.a);
    float q_mix = clamp(extMasterMix * 0.01, 0.0, 1.0) * q_mask;
    vec3 q_col = mix(q_b.rgb, q_blended, q_mix);
    float q_a = mix(q_src.a, q_c.a, q_mix);
    q_a *= clamp(extAlphaScale * 0.01, 0.0, 2.0);
    q_a *= clamp(extOpacity * 0.01, 0.0, 1.0);
    vec4 q_out = fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    if (extCompareOn > 0.5) {
        int q_cm = int(floor(extCompareMode + 0.5));
        float q_pos = extComparePos * 0.01;
        float q_line = extCompareLine / max(aurea.region.z, 1.0);
        if (q_cm == 0) {
            if (abs(uv.x - q_pos) < q_line) return vec4(vec3(1.0), 1.0);
            return uv.x < q_pos ? q_src : q_out;
        } else if (q_cm == 1) {
            if (abs(uv.y - q_pos) < q_line) return vec4(vec3(1.0), 1.0);
            return uv.y < q_pos ? q_src : q_out;
        } else if (q_cm == 2) {
            vec2 q_suv = vec2(uv.x < 0.5 ? uv.x * 2.0 : (uv.x - 0.5) * 2.0, uv.y);
            return uv.x < 0.5 ? fx_src(q_suv) : q_out;
        } else {
            vec3 q_diff = abs(fx_straight(q_out).rgb - q_b.rgb);
            return fx_out(vec4(q_diff, 1.0));
        }
    }
    return q_out;
}
"""


def sec(tid, label, params):
    out = [X(B(tid, label, False))]
    for p in params:
        p = dict(p)
        p["_orig"] = False
        p["visible_if"] = vis(tid, True)
        out.append(p)
    return out


EFFECTS = []

# ------------------------------------------------------------- Charcoal Sketch
EFFECTS.append(dict(
    group="cx_all", slug="charcoal-sketch", name="BCC Charcoal Sketch",
    category="BCC Art Looks", margin=96,
    summary="Charcoal drawing conversion: softened tonal shading and thresholded sketch lines in foreground/background colours.",
    match="BCC6Charcoal Sketch", match_verified=False,
    match_note="Legacy AE matchName from aenhancers CS5 list; current Continuum matchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-charcoal-sketch/",
    params=[
        B("temporalSmoothing", "Temporal Smoothing", False),
        F("soften", "Soften", 10, 0, 100),
        E("lineStyle", "Line Style", ["Light", "Medium", "Heavy"], 1),
        F("lineThreshold", "Line Threshold", 25, 0, 100),
        F("lineWidth", "Line Width", 50, 0, 100),
        F("boostContrast", "Boost Contrast", 30, 0, 100),
        F("softenMaxDeviation", "Soften Max Deviation", 40, 0, 100),
        I("softenIterations", "Soften Iterations", 2, 1, 10),
        F("sensitivity", "Sensitivity", 55, 0, 100),
        F("thicken", "Thicken", 10, 0, 100),
        F("linesBlur", "Blur", 5, 0, 100),
        F("linesMedian", "Median", 25, 0, 100),
        F("contractExpand", "Contract/Expand", 0, -100, 100),
        F("fgOpacity", "FG Opacity", 100, 0, 100),
        C("fgColor", "FG Color", "#17130F"),
        F("bgOpacity", "BG Opacity", 100, 0, 100),
        C("bgColor", "BG Color", "#EFE7D8"),
        B("reverseColors", "Reverse Colors", False),
        E("applyMode", "Apply Mode", APPLY, 0),
        F("applyMix", "Apply Mix", 100, 0, 100),
        F("mixWithOriginal", "Mix With Original", 0, 0, 100),
    ] + sec("extCharcoalOn", "Ext Charcoal Section", [
        F("extShading", "Ext Shading Amount (%)", 70, 0, 100),
        F("extHatchAmt", "Ext Hatching Amount (%)", 25, 0, 100),
        F("extHatchSpacing", "Ext Hatch Spacing (px)", 9, 2, 60),
        A("extHatchAngle", "Ext Hatch Angle", 35),
        F("extCharcoalGrain", "Ext Charcoal Grain (%)", 55, 0, 100),
        F("extGrainScale", "Ext Grain Scale (px)", 2.2, 0.5, 12),
        F("extPaperTexture", "Ext Paper Texture (%)", 35, 0, 100),
        F("extPaperScale", "Ext Paper Scale (px)", 4, 0.5, 30),
        F("extSmudge", "Ext Smudge Amount (%)", 30, 0, 100),
        A("extSmudgeAngle", "Ext Smudge Angle", -20),
        F("extEdgeDarken", "Ext Edge Darkening (%)", 20, 0, 100),
        B("extKeepColor", "Ext Keep Some Color", False),
        F("extColorAmt", "Ext Color Amount (%)", 25, 0, 100),
        F("extTemporalAmt", "Ext Temporal Amount (%)", 0, 0, 100),
        E("extView", "Ext View", ["Output", "Lines Only", "Shading Only", "Edges"], 0),
        I("extSeedChar", "Ext Sketch Seed", 7, 0, 1000),
        F("extBoilAmt", "Ext Line Boil (%)", 0, 0, 100),
        F("extBoilSpeed", "Ext Boil Speed (Hz)", 8, 0, 30),
    ]),
    core=r"""
vec4 aurea_main(vec2 uv) {
    float q_time = aurea.time.x;
    float q_boil = extCharcoalOn > 0.5 ? extBoilAmt * 0.01 : 0.0;
    vec2 q_jit = vec2(0.0);
    if (q_boil > 0.001) {
        float q_fr = floor(q_time * max(extBoilSpeed, 0.1));
        q_jit = (fx_hash2(vec2(q_fr, extSeedChar)) - 0.5) * q_boil * 4.0;
    }
    vec2 q_uv = uv + fx_uv(q_jit);
    float q_soft_r = soften * 0.12 * (0.4 + softenMaxDeviation * 0.012)
                   * (0.6 + 0.4 * float(softenIterations));
    vec4 q_soft = fx_blur_src(q_uv, max(q_soft_r, 0.0), 24);
    vec3 q_s = fx_straight(q_soft).rgb;
    float q_con = 1.0 + boostContrast * 0.02;
    q_s = clamp((q_s - 0.18) * q_con + 0.18, 0.0, 1.5);
    float q_lum = fx_luma(q_s);
    float q_style_w = lineStyle < 0.5 ? 0.7 : (lineStyle > 1.5 ? 1.8 : 1.15);
    float q_lw = (0.6 + lineWidth * 0.03 + thicken * 0.03) * q_style_w
               + contractExpand * 0.02;
    float q_edge = cx_edge_mag(q_uv, max(q_lw, 0.4));
    float q_edge2 = cx_edge_mag(q_uv, max(q_lw * 2.2 + linesBlur * 0.05, 0.6));
    float q_med = mix(q_edge, q_edge2, clamp(linesMedian * 0.01, 0.0, 1.0));
    float q_thr = 0.02 + lineThreshold * 0.004;
    float q_line = smoothstep(q_thr, q_thr + 0.10 + linesBlur * 0.002, q_med);
    float q_shade = 1.0 - pow(clamp(q_lum, 0.0, 1.0),
                              mix(2.2, 0.7, sensitivity * 0.01));
    float q_shading_amt = extCharcoalOn > 0.5 ? extShading * 0.01 : 0.65;
    float q_ink = clamp(q_line * 0.95 + q_shade * q_shading_amt
                        * (0.35 + sensitivity * 0.006), 0.0, 1.0);
    if (extCharcoalOn > 0.5) {
        vec2 q_px = fx_px(q_uv);
        float q_hatch = sin(dot(q_px, vec2(cos(extHatchAngle),
                        sin(extHatchAngle))) * 6.2831853
                        / max(extHatchSpacing, 1.0)) * 0.5 + 0.5;
        float q_h2 = sin(dot(q_px, vec2(cos(extHatchAngle + 1.5708),
                        sin(extHatchAngle + 1.5708))) * 6.2831853
                        / max(extHatchSpacing * 1.3, 1.0)) * 0.5 + 0.5;
        float q_hm = smoothstep(0.55, 0.9, q_shade)
                   * (smoothstep(0.75, 0.95, q_hatch)
                      + smoothstep(0.8, 0.97, q_h2) * 0.7);
        q_ink = clamp(q_ink + q_hm * extHatchAmt * 0.01 * 0.6, 0.0, 1.0);
        float q_gr = fx_noise(q_px / max(extGrainScale, 0.3)
                              + vec2(extSeedChar));
        float q_paper = fx_fbm(q_px / max(extPaperScale * 4.0, 1.0), 3);
        q_ink = clamp(q_ink + (q_gr - 0.5) * extCharcoalGrain * 0.01 * 0.45
                            * (0.3 + q_ink)
                            + (q_paper - 0.5) * extPaperTexture * 0.01 * 0.3,
                      0.0, 1.0);
        vec2 q_sm = fx_uv(vec2(cos(extSmudgeAngle), sin(extSmudgeAngle))
                          * extSmudge * 0.08);
        float q_smudge_lum = fx_luma(fx_straight(
            fx_blur_src(q_uv + q_sm, 6.0, 12)).rgb);
        q_ink = clamp(mix(q_ink, 1.0 - q_smudge_lum,
                          extSmudge * 0.01 * 0.35), 0.0, 1.0);
        q_ink = clamp(q_ink + q_edge * extEdgeDarken * 0.01 * 0.5, 0.0, 1.0);
        if (temporalSmoothing > 0.5) {
            float q_temp = fx_noise(q_px * 0.05 + floor(q_time * 12.0));
            q_ink = mix(q_ink, q_ink * (0.9 + 0.2 * q_temp),
                        extTemporalAmt * 0.01);
        }
    } else if (temporalSmoothing > 0.5) {
        q_ink *= 0.97;
    }
    vec3 q_fg = fgColor.rgb; vec3 q_bg = bgColor.rgb;
    float q_fga = fgOpacity * 0.01; float q_bga = bgOpacity * 0.01;
    if (reverseColors > 0.5) {
        vec3 q_tmp = q_fg; q_fg = q_bg; q_bg = q_tmp;
        float q_ta = q_fga; q_fga = q_bga; q_bga = q_ta;
    }
    vec3 q_col = mix(q_bg, q_fg, q_ink * q_fga);
    float q_a = mix(q_bga, max(q_bga, q_fga), q_ink) * fx_src(uv).a;
    q_a = max(q_a, q_bga * step(0.001, fx_src(uv).a));
    if (extCharcoalOn > 0.5 && extKeepColor > 0.5) {
        vec3 q_orig = fx_straight(fx_src(q_uv)).rgb;
        q_col = mix(q_col, q_orig * (0.35 + 0.65 * (1.0 - q_ink)),
                    extColorAmt * 0.01);
    }
    if (extCharcoalOn > 0.5 && extView > 0.5) {
        int q_v = int(floor(extView + 0.5));
        float q_show = q_v == 1 ? q_line : (q_v == 2 ? q_shade : q_edge);
        q_col = vec3(clamp(q_show, 0.0, 1.0));
        q_a = 1.0;
    }
    vec4 q_eff = fx_out(vec4(q_col, clamp(q_a, 0.0, 1.0)));
    return cx_finish_orig(q_eff, uv, applyMode, applyMix, mixWithOriginal);
}
""",
    presets=[
        ("Classic Charcoal", dict(extCharcoalOn=True, extShading=75, extCharcoalGrain=65)),
        ("Light Sketch", dict(lineStyle=0, lineThreshold=45, sensitivity=35, extCharcoalOn=True, extShading=40, extHatchAmt=10)),
        ("Heavy Ink", dict(lineStyle=2, thicken=45, boostContrast=60, fgColor="#050505")),
        ("Sepia Paper", dict(fgColor="#3A2410", bgColor="#E8D5B0", extCharcoalOn=True, extPaperTexture=60)),
        ("White On Black", dict(reverseColors=True, fgColor="#F5F5F5", bgColor="#101010")),
        ("Cross Hatch", dict(extCharcoalOn=True, extHatchAmt=80, extHatchSpacing=6, extShading=35)),
        ("Smudged", dict(extCharcoalOn=True, extSmudge=85, linesBlur=30, soften=25)),
        ("Clean Lines", dict(lineThreshold=70, linesMedian=70, sensitivity=25, extCharcoalOn=True, extCharcoalGrain=15, extPaperTexture=10)),
        ("Colour Wash", dict(extCharcoalOn=True, extKeepColor=True, extColorAmt=65)),
        ("Boiling Lines", dict(extCharcoalOn=True, extBoilAmt=60, extBoilSpeed=10, temporalSmoothing=True, extTemporalAmt=40)),
        ("Soft Portrait", dict(soften=35, softenIterations=4, sensitivity=80, lineStyle=0)),
        ("Poster Sketch", dict(boostContrast=85, sensitivity=15, lineStyle=2, extGradeOn=True, extContrast=130)),
        ("Blue Pencil", dict(fgColor="#24407A", bgColor="#F2F4F8", extCharcoalOn=True, extHatchAmt=40)),
    ]))

# ------------------------------------------------------------- Film Dissolve
# NOTE: no current Boris "BCC Film Dissolve" doc found; closest documented
# original is BCC+ Film Glow Dissolve, whose full control set is used here.
EFFECTS.append(dict(
    group="cx_all", slug="film-dissolve", name="BCC Film Dissolve",
    category="BCC Transitions", margin=256,
    summary="Film glow dissolve transition: glow peaks mid-transition while the reveal layer dissolves in.",
    match=None, match_verified=False,
    match_note="No documented BCC Film Dissolve found; controls follow BCC+ Film Glow Dissolve documentation. MatchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-plus-film-glow-dissolve/",
    params=[
        E("animation", "Animation", ["Auto", "Manual"], 1),
        LI("layerToReveal", "Layer to Reveal"),
        F("percentDone", "Percent Done", 50, 0, 100, vis=vis("animation", 1)),
        E("view", "View", ["Output", "Glow", "Threshold",
                           "Threshold w Boost + Desat"], 0),
        F("glowIntensity", "Glow Intensity", 60, 0, 300),
        C("glowColor", "Glow Color", "#FFFFFF"),
        F("glowRadius", "Glow Radius", 40, 0, 300),
        F("glowRadiusX", "Glow Radius X", 100, 0, 300),
        F("glowRadiusY", "Glow Radius Y", 100, 0, 300),
        F("glowDesaturation", "Glow Desaturation", 20, 0, 100),
        F("glowThreshold", "Glow Threshold", 35, 0, 100),
        F("glowFromAlpha", "Glow From Alpha", 0, 0, 100),
        F("glowBoostAlpha", "Glow Boost Alpha", 50, 0, 100),
        F("glowUnderSource", "Glow Under Source", 0, 0, 100),
        E("edgeHandling", "Edge Handling", EDGE, 1),
        B("rgbIndependentGlows", "RGB Independent Glows", False),
        F("redScale", "Red Scale", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("redScaleX", "Red Scale X", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("redScaleY", "Red Scale Y", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("greenScale", "Green Scale", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("greenScaleX", "Green Scale X", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("greenScaleY", "Green Scale Y", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("blueScale", "Blue Scale", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("blueScaleX", "Blue Scale X", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        F("blueScaleY", "Blue Scale Y", 100, 0, 300, vis=vis("rgbIndependentGlows", True)),
        E("glowMatteType", "Glow Matte Type",
          ["Color", "Color Inverted", "Luma", "Luma Inverted",
           "Alpha", "Alpha Inverted"], 0),
        C("thresholdColor", "Threshold Color", "#000000"),
        E("glowApplyMode", "Glow Apply Mode", APPLY, 4),
        A("ccHue", "Hue", 0),
        F("ccSaturation", "Saturation", 100, 0, 300),
        F("ccBrightness", "Brightness", 100, 0, 300),
        F("ccContrast", "Contrast", 100, 0, 300),
        F("ccGamma", "Gamma", 100, 10, 300),
        F("ccTemperature", "Temperature", 0, -100, 100),
        F("ccCyanMagenta", "Cyan/Magenta", 0, -100, 100),
        F("ccRed", "Red", 0, -100, 100),
        F("ccGreen", "Green", 0, -100, 100),
        F("ccBlue", "Blue", 0, -100, 100),
        F("easeIn", "Ease In", 50, 0, 100),
        F("easeMid", "Ease Mid", 50, 0, 100),
        F("easeOut", "Ease Out", 50, 0, 100),
        F("dissolveDuration", "Dissolve Duration", 100, 1, 200),
        B("oscEnable", "OSC Enable", False),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ] + sec("extFilmOn", "Ext Film Section", [
        F("extExposurePeak", "Ext Exposure Peak (stops)", 1.2, 0, 5),
        F("extFilmGrain", "Ext Grain Amount (%)", 35, 0, 100),
        F("extFilmGrainSize", "Ext Grain Size (px)", 1.6, 0.5, 8),
        F("extSoftness", "Ext Dissolve Softness (%)", 35, 0, 100),
        E("extDissolveMode", "Ext Dissolve Mode",
          ["Crossfade", "Luma Wipe", "Noise", "Radial"], 0),
        P("extCenter", "Ext Center"),
        F("extNoiseScale", "Ext Noise Scale (px)", 90, 4, 500),
        F("extHalation", "Ext Halation Amount (%)", 30, 0, 200),
        C("extHalationColor", "Ext Halation Color", "#FF7A33"),
        F("extGateWeave", "Ext Gate Weave (px)", 1.5, 0, 30),
        F("extFlicker", "Ext Flicker Amount (%)", 12, 0, 100),
        F("extFlickerSpeed", "Ext Flicker Speed (Hz)", 9, 0, 30),
        F("extScratches", "Ext Scratch Amount (%)", 8, 0, 100),
        F("extDust", "Ext Dust Amount (%)", 10, 0, 100),
        F("extVigPeak", "Ext Vignette at Peak (%)", 25, 0, 100),
        F("extSatPeak", "Ext Saturation Peak (%)", 130, 0, 300),
        F("extTempPeak", "Ext Temperature Peak (%)", 25, -100, 100),
        F("extAutoDuration", "Ext Auto Duration (s)", 2, 0.1, 30),
        B("extReverse", "Ext Reverse Direction", False),
        I("extSeedFilm", "Ext Film Seed", 11, 0, 1000),
    ]),
    core=r"""
float cx_ease(float q_t, float q_in, float q_mid, float q_out) {
    float q_a = mix(0.5, 2.5, q_in * 0.01);
    float q_b = mix(2.5, 0.5, q_out * 0.01);
    float q_e = pow(clamp(q_t, 0.0, 1.0), q_a);
    q_e = mix(q_e, pow(clamp(q_t, 0.0, 1.0), q_b), step(0.5, q_t));
    return mix(q_t, q_e, 0.35 + q_mid * 0.006);
}
vec4 aurea_main(vec2 uv) {
    float q_prog;
    if (animation > 0.5) q_prog = percentDone * 0.01;
    else {
        float q_dur = extFilmOn > 0.5 ? max(extAutoDuration, 0.1) : 2.0;
        q_prog = clamp(aurea.time.x / q_dur, 0.0, 1.0);
    }
    if (extFilmOn > 0.5 && extReverse > 0.5) q_prog = 1.0 - q_prog;
    float q_eased = cx_ease(q_prog, easeIn, easeMid, easeOut);
    float q_diss = clamp((q_eased - 0.5) * (200.0 / max(dissolveDuration, 1.0))
                         + 0.5, 0.0, 1.0);
    float q_peak = sin(clamp(q_eased, 0.0, 1.0) * 3.14159265);
    vec2 q_uv = uv;
    if (extFilmOn > 0.5) {
        float q_fr = floor(aurea.time.x * 24.0);
        vec2 q_weave = (fx_hash2(vec2(q_fr, extSeedFilm)) - 0.5)
                     * extGateWeave * q_peak;
        q_uv += fx_uv(q_weave);
    }
    vec4 q_src = fx_src(q_uv);
    vec4 q_rev = layerToReveal_connected
        ? textureLod(layerToReveal, q_uv, 0.0) : q_src;
    float q_mixv = q_diss;
    if (extFilmOn > 0.5) {
        int q_dm = int(floor(extDissolveMode + 0.5));
        float q_soft = max(extSoftness * 0.01, 0.01);
        if (q_dm == 1) {
            float q_l = fx_luma(fx_straight(q_src).rgb);
            q_mixv = smoothstep(q_l - q_soft, q_l + q_soft,
                                q_diss * (1.0 + 2.0 * q_soft) - q_soft);
        } else if (q_dm == 2) {
            float q_n = fx_fbm(fx_px(q_uv) / max(extNoiseScale, 1.0)
                               + extSeedFilm, 3);
            q_mixv = smoothstep(q_n - q_soft, q_n + q_soft,
                                q_diss * (1.0 + 2.0 * q_soft) - q_soft);
        } else if (q_dm == 3) {
            float q_d = length(q_uv - extCenter) * 1.4142;
            q_mixv = smoothstep(q_d - q_soft, q_d + q_soft,
                                q_diss * (1.0 + 2.0 * q_soft) - q_soft);
        }
    }
    vec4 q_base = mix(q_src, q_rev, clamp(q_mixv, 0.0, 1.0));
    // Glow: thresholded, channel-scaled disc samples around the mix.
    float q_thr = glowThreshold * 0.01;
    vec3 q_thr_c = vec3(q_thr) + thresholdColor.rgb * 0.5;
    float q_taps_f = gpuRendering > 2.5 ? 8.0 : 16.0;
    vec3 q_glow = vec3(0.0);
    vec2 q_rad = vec2(glowRadius * glowRadiusX * 0.01,
                      glowRadius * glowRadiusY * 0.01);
    for (int q_i = 0; q_i < 16; ++q_i) {
        if (float(q_i) >= q_taps_f) break;
        float q_a = float(q_i) * 2.39996323;
        float q_r = sqrt((float(q_i) + 0.5) / q_taps_f);
        vec2 q_off = fx_uv(vec2(cos(q_a) * q_rad.x, sin(q_a) * q_rad.y) * q_r);
        vec2 q_suv = cx_edge_uv(q_uv + q_off, edgeHandling);
        vec4 q_s = mix(fx_src(q_suv),
                       layerToReveal_connected
                           ? textureLod(layerToReveal, q_suv, 0.0) : fx_src(q_suv),
                       clamp(q_mixv, 0.0, 1.0));
        float q_matte = cx_chan(q_s, glowMatteType == 0.0 ? 0.0
            : glowMatteType == 1.0 ? 4.0 : glowMatteType == 2.0 ? 0.0
            : glowMatteType == 3.0 ? 4.0 : glowMatteType == 4.0 ? 6.0 : 7.0);
        vec3 q_sc = fx_straight(q_s).rgb;
        vec3 q_keep = smoothstep(q_thr_c, q_thr_c + 0.25, q_sc)
                    * clamp(q_matte * 1.6, 0.0, 1.5);
        q_keep += vec3(q_s.a) * (glowFromAlpha * 0.01) * 0.5;
        vec3 q_contrib = q_sc * q_keep;
        if (rgbIndependentGlows > 0.5) {
            q_contrib *= vec3(redScale * 0.01, greenScale * 0.01,
                              blueScale * 0.01);
            q_contrib.r *= mix(1.0, redScaleX / max(redScaleY, 1.0), 0.3);
            q_contrib.g *= mix(1.0, greenScaleX / max(greenScaleY, 1.0), 0.3);
            q_contrib.b *= mix(1.0, blueScaleX / max(blueScaleY, 1.0), 0.3);
        }
        q_glow += q_contrib;
    }
    q_glow /= q_taps_f;
    q_glow = cx_sat(q_glow, 1.0 - glowDesaturation * 0.01);
    q_glow *= glowColor.rgb * (glowIntensity * 0.01) * (0.25 + q_peak);
    vec4 q_bs = fx_straight(q_base);
    vec3 q_col = mix(cx_apply(q_bs.rgb, q_bs.rgb + q_glow, glowApplyMode),
                     q_bs.rgb + q_glow * (1.0 - q_bs.a),
                     glowUnderSource * 0.01);
    float q_a = clamp(q_base.a + fx_luma(q_glow) * glowBoostAlpha * 0.01
                      * (1.0 - q_base.a), 0.0, 1.0);
    if (extFilmOn > 0.5) {
        q_col *= exp2(extExposurePeak * q_peak * 0.7);
        q_col += extHalationColor.rgb * fx_luma(q_glow)
               * extHalation * 0.01 * q_peak;
        q_col = cx_sat(q_col, mix(1.0, extSatPeak * 0.01, q_peak));
        float q_tp = extTempPeak * 0.01 * q_peak;
        q_col *= vec3(1.0 + q_tp * 0.3, 1.0, 1.0 - q_tp * 0.3);
        float q_fl = fx_hash(vec2(floor(aurea.time.x * extFlickerSpeed),
                                  extSeedFilm)) - 0.5;
        q_col *= 1.0 + q_fl * extFlicker * 0.01 * q_peak;
        vec2 q_cell = floor(fx_px(q_uv) / max(extFilmGrainSize, 0.3));
        float q_gr = fx_hash(q_cell + vec2(extSeedFilm,
                             floor(aurea.time.x * 24.0) * 17.0)) - 0.5;
        q_col += q_gr * extFilmGrain * 0.01 * 0.3 * (0.3 + q_peak);
        float q_scr = step(0.997 - extScratches * 0.0004,
            fx_hash(vec2(floor(fx_px(q_uv).x), extSeedFilm)));
        q_col += q_scr * 0.25 * q_peak;
        float q_dust = step(0.995 - extDust * 0.0005,
            fx_hash(floor(fx_px(q_uv) / 3.0)
                    + floor(aurea.time.x * 12.0)));
        q_col -= q_dust * 0.3 * q_peak;
        float q_vig = smoothstep(0.45, 1.05, length(q_uv - 0.5) * 1.4142);
        q_col *= 1.0 - q_vig * extVigPeak * 0.01 * q_peak;
    }
    // Original Color Correct group (applied to the whole result).
    q_col *= ccBrightness * 0.01;
    q_col = (q_col - 0.18) * (ccContrast * 0.01) + 0.18;
    q_col = pow(max(q_col, vec3(0.0)), vec3(100.0 / max(ccGamma, 1.0)));
    float q_ct = ccTemperature * 0.01;
    q_col *= vec3(1.0 + q_ct * 0.3, 1.0 + ccCyanMagenta * 0.0015,
                  1.0 - q_ct * 0.3);
    q_col += vec3(ccRed, ccGreen, ccBlue) * 0.002;
    q_col = cx_sat(q_col, ccSaturation * 0.01);
    if (abs(ccHue) > 0.001) q_col = cx_hue(q_col, ccHue);
    if (view > 0.5) {
        int q_v = int(floor(view + 0.5));
        if (q_v == 1) { q_col = q_glow; q_a = 1.0; }
        else if (q_v == 2) {
            q_col = vec3(smoothstep(q_thr, q_thr + 0.25,
                                    fx_luma(q_bs.rgb))); q_a = 1.0;
        } else {
            q_col = cx_sat(vec3(smoothstep(q_thr, q_thr + 0.25,
                           fx_luma(q_bs.rgb)) * 1.4),
                           1.0 - glowDesaturation * 0.01); q_a = 1.0;
        }
    }
    if (oscEnable > 0.5) {
        float q_curve = cx_ease(uv.x, easeIn, easeMid, easeOut);
        if (abs(uv.y - (1.0 - q_curve)) < 0.004) q_col = vec3(1.0, 0.2, 0.2);
        if (abs(uv.x - q_prog) < 0.002) q_col = vec3(0.2, 1.0, 0.2);
        q_a = 1.0;
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""",
    presets=[
        ("Soft Glow", dict(glowIntensity=35, glowRadius=70, extFilmOn=True, extExposurePeak=0.6)),
        ("Blown Highlights", dict(glowIntensity=160, glowThreshold=15, extFilmOn=True, extExposurePeak=2.4, extHalation=70)),
        ("Warm Halation", dict(glowColor="#FFD9A8", extFilmOn=True, extHalation=90, extTempPeak=60)),
        ("Luma Burn", dict(extFilmOn=True, extDissolveMode=1, extSoftness=20)),
        ("Noise Melt", dict(extFilmOn=True, extDissolveMode=2, extNoiseScale=45, extSoftness=45)),
        ("Radial Flash", dict(extFilmOn=True, extDissolveMode=3, glowIntensity=110)),
        ("Old Print", dict(extFilmOn=True, extFilmGrain=80, extScratches=45, extDust=55, extGateWeave=4, extFlicker=35)),
        ("Cold Fade", dict(glowColor="#BFD4FF", ccTemperature=-55, extFilmOn=True, extTempPeak=-50)),
        ("RGB Split Glow", dict(rgbIndependentGlows=True, redScale=160, blueScale=55, glowRadius=60)),
        ("Quick Dissolve", dict(dissolveDuration=45, easeIn=80, easeOut=80)),
        ("Slow Dream", dict(dissolveDuration=170, glowRadius=120, glowDesaturation=65)),
        ("Alpha Glow", dict(glowFromAlpha=90, glowMatteType=4, glowIntensity=90)),
        ("Reverse Burn", dict(extFilmOn=True, extReverse=True, extExposurePeak=1.8)),
    ]))

# ------------------------------------------------------------- Gaussian Blur
EFFECTS.append(dict(
    group="cx_all", slug="gaussian-blur", name="BCC Gaussian Blur",
    category="BCC Blur & Sharpen", margin=384,
    summary="Gaussian blur with independent horizontal/vertical amounts, spread, threshold and channel selection.",
    match="BCC3Gaussian Blur", match_verified=False,
    match_note="Legacy AE matchName from aenhancers CS5 list; current Continuum matchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-gaussian-blur/",
    params=[
        E("compareMode", "Compare Mode", COMPARE, 0),
        F("wipeSlide", "Wipe/Slide", 50, 0, 100, vis=vis("compareMode", 2)),
        F("rightOffset", "Right Offset", 0, -100, 100, vis=vis("compareMode", 1)),
        B("opaqueSource", "Opaque Source", False),
        F("horizontalBlur", "Horizontal Blur", 18, 0, 300),
        F("verticalBlur", "Vertical Blur", 18, 0, 300),
        B("lockBlur", "Lock Blur", True),
        F("spread", "Spread", 0, 0, 100),
        F("blurThreshold", "Blur Threshold", 0, 0, 100),
        F("maximumDeviation", "Maximum Deviation", 255, 0, 255),
        B("avoidClipping", "Avoid Clipping", True),
        E("blurQuality", "Blur Quality",
          ["Pyramid", "Pyramid Smoother", "Gaussian Low", "Gaussian Medium",
           "Gaussian High", "Gaussian Higher", "Gaussian Highest"], 4),
        I("iterations", "Iterations", 1, 1, 10),
        E("applyMode", "Apply Mode", APPLY, 0),
        F("applyMix", "Apply Mix", 100, 0, 100),
        E("channels", "Channels",
          ["RGBA", "RGB", "Alpha", "Red", "Green", "Blue",
           "Red and Green", "Red and Blue", "Green and Blue"], 0),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("applyPixelChooser", "Apply PixelChooser",
          ["Post-Effect", "Pre-Effect", "Both"], 0),
    ] + sec("extBlurOn", "Ext Blur Section", [
        A("extBlurAngle", "Ext Blur Angle", 0),
        F("extRedAmt", "Ext Red Amount (%)", 100, 0, 200),
        F("extGreenAmt", "Ext Green Amount (%)", 100, 0, 200),
        F("extBlueAmt", "Ext Blue Amount (%)", 100, 0, 200),
        F("extAlphaAmt", "Ext Alpha Amount (%)", 100, 0, 200),
        F("extGammaCorrect", "Ext Gamma Correction", 1.8, 0.4, 3),
        F("extHighlightBoost", "Ext Highlight Boost (%)", 0, 0, 200),
        F("extHighlightThresh", "Ext Highlight Threshold (%)", 62, 0, 100),
        P("extCenter", "Ext Center"),
        F("extCenterProtect", "Ext Center Protection (%)", 0, 0, 100),
        F("extProtectRadius", "Ext Protection Radius (%)", 35, 1, 150),
        F("extProtectFeather", "Ext Protection Feather (%)", 30, 0, 100),
        F("extEdgeProtectB", "Ext Edge Protection (%)", 0, 0, 100),
        F("extSharpenAfter", "Ext Sharpen After (%)", 0, 0, 200),
        F("extChromaticShift", "Ext Chromatic Shift (px)", 0, -30, 30),
        F("extFalloff", "Ext Falloff (%)", 50, 0, 100),
        F("extDetailKeep", "Ext Detail Keep (%)", 0, 0, 100),
        F("extVigBlurBoost", "Ext Vignette Blur Boost (%)", 0, 0, 200),
        B("extRepeatEdge", "Ext Repeat Edge Pixels", False),
        F("extNoiseAmt", "Ext Noise Amount (%)", 0, 0, 100),
    ]),
    core=r"""
vec4 aurea_main(vec2 uv) {
    float q_h = horizontalBlur;
    float q_v = lockBlur > 0.5 ? horizontalBlur : verticalBlur;
    vec2 q_scale = vec2(1.0);
    float q_protect = 0.0;
    if (extBlurOn > 0.5) {
        float q_d = length(uv - extCenter) * 1.4142;
        float q_r = extProtectRadius * 0.01;
        float q_f = max(extProtectFeather * 0.01, 0.01);
        q_protect = (1.0 - smoothstep(q_r, q_r + q_f, q_d))
                  * extCenterProtect * 0.01;
        float q_vig = smoothstep(0.3, 1.1, length(uv - 0.5) * 1.4142);
        q_scale *= 1.0 + q_vig * extVigBlurBoost * 0.01;
        q_scale *= 1.0 - q_protect * 0.9;
    }
    vec2 q_rad = vec2(q_h, q_v) * q_scale
               * (0.7 + 0.3 * float(iterations));
    int q_taps = blurQuality < 0.5 ? 12 : blurQuality < 1.5 ? 16
               : blurQuality < 2.5 ? 20 : blurQuality < 3.5 ? 28
               : blurQuality < 4.5 ? 36 : blurQuality < 5.5 ? 48 : 64;
    float q_spread = spread * 0.01;
    float q_gamma = extBlurOn > 0.5 ? max(extGammaCorrect, 0.2) : 1.0;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    vec3 q_chan_scale = vec3(1.0);
    if (extBlurOn > 0.5)
        q_chan_scale = vec3(extRedAmt, extGreenAmt, extBlueAmt) * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        if (extBlurOn > 0.5) q_a += extBlurAngle;
        float q_rr = sqrt(q_t);
        q_rr = mix(q_rr, 0.55 + 0.45 * q_rr, q_spread);
        vec2 q_off_px = vec2(cos(q_a) * q_rad.x, sin(q_a) * q_rad.y) * q_rr;
        vec2 q_suv = uv + fx_uv(q_off_px);
        if (extBlurOn > 0.5 && extRepeatEdge > 0.5)
            q_suv = clamp(q_suv, vec2(0.001), vec2(0.999));
        vec4 q_s = fx_src(q_suv);
        float q_w = exp(-2.2 * q_t * mix(1.6, 0.5,
                        extBlurOn > 0.5 ? extFalloff * 0.01 : 0.5));
        q_w = mix(q_w, 1.0, q_spread * 0.7);
        vec4 q_lin = vec4(pow(max(fx_straight(q_s).rgb, vec3(0.0)),
                              vec3(q_gamma)) * q_s.a, q_s.a);
        q_sum += q_lin * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    vec3 q_bcol = pow(max(q_blur.rgb / max(q_blur.a, 1e-5), vec3(0.0)),
                      vec3(1.0 / q_gamma));
    vec4 q_src = fx_src(uv);
    vec4 q_ss = fx_straight(q_src);
    if (extBlurOn > 0.5) {
        q_bcol = mix(q_ss.rgb, q_bcol, clamp(q_chan_scale, 0.0, 1.5));
        float q_hl = smoothstep(extHighlightThresh * 0.01, 1.0,
                                fx_luma(q_bcol));
        q_bcol *= 1.0 + q_hl * extHighlightBoost * 0.01;
        if (abs(extChromaticShift) > 0.01) {
            vec2 q_co = fx_uv(vec2(extChromaticShift, 0.0));
            q_bcol.r = fx_straight(fx_blur_src(uv + q_co,
                        max(q_rad.x, 1.0), 12)).r;
            q_bcol.b = fx_straight(fx_blur_src(uv - q_co,
                        max(q_rad.x, 1.0), 12)).b;
        }
        q_bcol = mix(q_bcol, q_ss.rgb,
                     clamp(extDetailKeep * 0.01, 0.0, 1.0)
                     * clamp(cx_edge_mag(uv, 1.5) * 2.0, 0.0, 1.0));
        q_bcol += (q_ss.rgb - q_bcol) * extSharpenAfter * 0.01 * 0.6;
        if (extNoiseAmt > 0.01) {
            float q_n = fx_hash(floor(fx_px(uv))) - 0.5;
            q_bcol += q_n * extNoiseAmt * 0.01 * 0.2;
        }
        float q_ep = clamp(cx_edge_mag(uv, 2.0) * 1.5, 0.0, 1.0)
                   * extEdgeProtectB * 0.01;
        q_bcol = mix(q_bcol, q_ss.rgb, q_ep);
    }
    // Blur Threshold + Maximum Deviation limit how far colour may move.
    vec3 q_delta = q_bcol - q_ss.rgb;
    float q_thr = blurThreshold * 0.01 * 0.5;
    q_delta = sign(q_delta) * max(abs(q_delta) - q_thr, vec3(0.0));
    float q_maxdev = maximumDeviation / 255.0;
    q_delta = clamp(q_delta, -q_maxdev, q_maxdev);
    q_bcol = q_ss.rgb + q_delta;
    float q_ba = q_blur.a;
    if (extBlurOn > 0.5)
        q_ba = mix(q_src.a, q_ba, clamp(extAlphaAmt * 0.01, 0.0, 1.5));
    int q_ch = int(floor(channels + 0.5));
    vec3 q_col = q_bcol; float q_a = q_ba;
    if (q_ch == 1) q_a = q_src.a;
    else if (q_ch == 2) { q_col = q_ss.rgb; }
    else if (q_ch == 3) { q_col = vec3(q_bcol.r, q_ss.g, q_ss.b); q_a = q_src.a; }
    else if (q_ch == 4) { q_col = vec3(q_ss.r, q_bcol.g, q_ss.b); q_a = q_src.a; }
    else if (q_ch == 5) { q_col = vec3(q_ss.r, q_ss.g, q_bcol.b); q_a = q_src.a; }
    else if (q_ch == 6) { q_col = vec3(q_bcol.r, q_bcol.g, q_ss.b); q_a = q_src.a; }
    else if (q_ch == 7) { q_col = vec3(q_bcol.r, q_ss.g, q_bcol.b); q_a = q_src.a; }
    else if (q_ch == 8) { q_col = vec3(q_ss.r, q_bcol.g, q_bcol.b); q_a = q_src.a; }
    if (opaqueSource > 0.5) q_a = max(q_a, q_src.a);
    if (avoidClipping < 0.5) q_a = min(q_a, q_src.a);
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
    // PixelChooser timing: approximated with the ext mask in the wrap pass;
    // here it scales the effect by source alpha pre/post/both.
    if (applyPixelChooser > 0.5) {
        float q_m = applyPixelChooser > 1.5 ? q_src.a * q_src.a : q_src.a;
        q_eff = mix(q_src, q_eff, clamp(q_m, 0.0, 1.0));
    }
    vec4 q_out = cx_finish_orig(q_eff, uv, applyMode, applyMix,
                                mixWithOriginal);
    return cx_compare(q_out, uv, compareMode, wipeSlide, rightOffset);
}
""",
    presets=[
        ("Soft Focus", dict(horizontalBlur=10, extBlurOn=True, extHighlightBoost=35, extDetailKeep=30)),
        ("Heavy Blur", dict(horizontalBlur=90, blurQuality=6, iterations=3)),
        ("Horizontal Streak", dict(lockBlur=False, horizontalBlur=80, verticalBlur=2)),
        ("Vertical Streak", dict(lockBlur=False, horizontalBlur=2, verticalBlur=80)),
        ("Double Vision", dict(horizontalBlur=35, spread=85)),
        ("Tilt Shift Feel", dict(horizontalBlur=45, extBlurOn=True, extCenterProtect=90, extProtectRadius=30)),
        ("Dream Glow", dict(horizontalBlur=30, extBlurOn=True, extHighlightBoost=90, extHighlightThresh=40, applyMode=4, applyMix=70)),
        ("Alpha Only", dict(channels=2, horizontalBlur=25)),
        ("Red Channel Blur", dict(channels=3, horizontalBlur=60)),
        ("Noise Reduction", dict(horizontalBlur=14, maximumDeviation=18, blurThreshold=30, extBlurOn=True, extEdgeProtectB=60)),
        ("Chromatic Soft", dict(horizontalBlur=22, extBlurOn=True, extChromaticShift=7)),
        ("Vignette Blur", dict(horizontalBlur=12, extBlurOn=True, extVigBlurBoost=160)),
        ("Angled Blur", dict(lockBlur=False, horizontalBlur=55, verticalBlur=8, extBlurOn=True, extBlurAngle=35)),
    ]))

# ------------------------------------------------------------- Film Grunge
EFFECTS.append(dict(
    group="cx_all", slug="grunge", name="BCC Film Grunge",
    category="BCC Film Style", margin=96,
    summary="Damaged-film look: dirt, hair, scratches, stains, splotches, gate weave, flicker, vignette and grain.",
    match=None, match_verified=False,
    match_note="Controls follow BCC+ Film Grunge documentation (existing plugin name kept). MatchName unverified.",
    source="https://genarts.net/documentation/continuum/bcc-plus-film-grunge/",
    params=[
        E("view", "View", ["Output", "Dirt", "Grain", "Hair", "Scratches",
                           "Splotches", "Stains", "Vignette"], 0),
        F("randomize", "Randomize", 0, 0, 1000),
        F("dirtOpacity", "Dirt Opacity", 60, 0, 100),
        F("dirtAmount", "Dirt Amount", 50, 0, 100),
        F("dirtSize", "Dirt Size", 30, 0, 100),
        E("dirtType", "Dirt Type", ["Positive", "Negative"], 0),
        F("hairOpacity", "Hair Opacity", 50, 0, 100),
        F("hairAmount", "Hair Amount", 35, 0, 100),
        F("hairSize", "Hair Size", 40, 0, 100),
        E("hairType", "Hair Type", ["Positive", "Negative"], 0),
        F("scratchOpacity", "Scratches Opacity", 55, 0, 100),
        F("scratchAmount", "Scratches Amount", 40, 0, 100),
        F("scratchWidth", "Scratches Width", 25, 0, 100),
        F("scratchLength", "Scratches Length", 70, 0, 100),
        F("scratchVariance", "Scratches Variance", 40, 0, 100),
        E("scratchType", "Scratches Type", ["Positive", "Negative"], 0),
        F("stainOpacity", "Stains Opacity", 40, 0, 100),
        F("stainAmount", "Stains Amount", 35, 0, 100),
        F("stainSize", "Stains Size", 55, 0, 100),
        E("stainType", "Stains Type", ["Positive", "Negative"], 0),
        F("splotchOpacity", "Splotches Opacity", 35, 0, 100),
        F("splotchAmount", "Splotches Amount", 30, 0, 100),
        F("splotchSize", "Splotches Size", 45, 0, 100),
        E("splotchType", "Splotches Type", ["Positive", "Negative"], 0),
        F("gateAmount", "Gate Weave Amount", 30, 0, 100),
        F("gateSpeed", "Gate Weave Speed", 50, 0, 100),
        F("flickerAmount", "Flicker Amount", 25, 0, 100),
        F("flickerSpeed", "Flicker Speed", 50, 0, 100),
        F("vigOpacity", "Vignette Opacity", 45, 0, 100),
        C("vigColor", "Vignette Color", "#000000"),
        P("vigPosition", "Vignette Position"),
        F("vigRoundness", "Vignette Roundness", 60, 0, 100),
        F("vigSize", "Vignette Size", 60, 0, 200),
        F("vigAspect", "Vignette Aspect Ratio", 100, 10, 300),
        A("vigRotation", "Vignette Rotation", 0),
        F("vigDistortion", "Vignette Distortion", 0, 0, 100),
        F("vigDistortionSize", "Vignette Distortion Size", 40, 1, 200),
        F("vigSoftnessX", "Vignette Softness X", 50, 0, 100),
        F("vigSoftnessY", "Vignette Softness Y", 50, 0, 100),
        B("vigSoftnessGang", "Vignette Softness Gang", True),
        B("grainEnable", "Grain Enable", True),
        B("grainMonochrome", "Grain Monochrome", False),
        F("grainSize", "Grain Size", 30, 0, 100),
        F("grainRedAmount", "Grain Red Amount", 35, 0, 100),
        F("grainGreenAmount", "Grain Green Amount", 30, 0, 100),
        F("grainBlueAmount", "Grain Blue Amount", 45, 0, 100),
        F("grainSoftness", "Grain Softness", 30, 0, 100),
        F("grainResponsePosition", "Grain Response Position", 20, 0, 100),
        F("grainResponseRange", "Grain Response Range", 80, 0, 100),
        F("grainResponseMinimum", "Grain Response Minimum", 15, 0, 100),
        B("grainAnimate", "Grain Animate", True),
        F("grainRandomSeed", "Grain Random Seed", 7, 0, 1000),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ] + sec("extGrungeOn", "Ext Grunge Section", [
        F("extFade", "Ext Fade Amount (%)", 15, 0, 100),
        C("extTintColor", "Ext Tint Color", "#C8A165"),
        F("extTintAmt", "Ext Tint Amount (%)", 15, 0, 100),
        F("extEdgeBurn", "Ext Edge Burn (%)", 20, 0, 100),
        C("extEdgeBurnColor", "Ext Edge Burn Color", "#2A1408"),
        F("extWaterDamage", "Ext Water Damage (%)", 0, 0, 100),
        F("extCrease", "Ext Crease Amount (%)", 0, 0, 100),
        F("extTextureScale", "Ext Texture Scale (px)", 120, 8, 600),
        F("extDetailKeepG", "Ext Detail Keep (%)", 40, 0, 100),
        F("extSoftnessG", "Ext Softness (px)", 1.2, 0, 20),
        F("extSepia", "Ext Sepia (%)", 0, 0, 100),
        F("extContrastG", "Ext Contrast (%)", 105, 0, 300),
    ]),
    core=r"""
float cx_spots(vec2 q_px, float q_scale, float q_amount, float q_seed,
               float q_frame) {
    vec2 q_cell = floor(q_px / max(q_scale, 1.0));
    vec2 q_f = fract(q_px / max(q_scale, 1.0));
    float q_best = 1e5;
    for (int q_y = -1; q_y <= 1; ++q_y)
    for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_g = vec2(float(q_x), float(q_y));
        vec2 q_id = q_cell + q_g;
        float q_on = step(fx_hash(q_id + q_seed + q_frame * 31.0),
                          q_amount * 0.01);
        vec2 q_o = fx_hash2(q_id + q_seed * 1.7 + q_frame * 13.0);
        float q_d = length(q_g + q_o - q_f);
        q_best = min(q_best, mix(1e5, q_d, q_on));
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    float q_frame = floor(aurea.time.x * 24.0);
    float q_seed = randomize + grainRandomSeed;
    vec2 q_uv = uv;
    if (gateAmount > 0.01) {
        float q_sp = mix(2.0, 24.0, gateSpeed * 0.01);
        vec2 q_w = (fx_hash2(vec2(floor(aurea.time.x * q_sp), q_seed)) - 0.5)
                 * gateAmount * 0.06;
        q_uv += fx_uv(q_w);
    }
    vec4 q_src = fx_src(q_uv);
    vec3 q_col = fx_straight(q_src).rgb;
    if (extGrungeOn > 0.5 && extSoftnessG > 0.05) {
        vec3 q_soft = fx_straight(fx_blur_src(q_uv, extSoftnessG, 12)).rgb;
        q_col = mix(q_soft, q_col, clamp(extDetailKeepG * 0.01, 0.0, 1.0));
    }
    vec2 q_px = fx_px(q_uv);
    float q_dirt = 0.0; float q_hair = 0.0; float q_scr = 0.0;
    float q_stain = 0.0; float q_splotch = 0.0; float q_vig = 0.0;
    if (dirtOpacity > 0.01) {
        float q_d = cx_spots(q_px, 6.0 + dirtSize * 0.5, dirtAmount,
                             q_seed, q_frame);
        q_dirt = (1.0 - smoothstep(0.05, 0.35, q_d)) * dirtOpacity * 0.01;
        q_col = mix(q_col, vec3(dirtType > 0.5 ? 1.0 : 0.0), clamp(q_dirt, 0.0, 1.0));
    }
    if (hairOpacity > 0.01) {
        float q_h = fx_fbm(vec2(q_px.x * 0.008, q_px.y * 0.35)
                           + q_seed, 3);
        float q_line = smoothstep(0.72, 0.78, q_h)
                     * step(fx_hash(vec2(floor(q_px.x / 90.0), q_frame)),
                            hairAmount * 0.01);
        q_hair = q_line * hairOpacity * 0.01
               * (0.4 + hairSize * 0.01);
        q_col = mix(q_col, vec3(hairType > 0.5 ? 1.0 : 0.0), clamp(q_hair, 0.0, 1.0));
    }
    if (scratchOpacity > 0.01) {
        float q_wob = sin(q_px.y * 0.01 + q_seed) * scratchVariance * 0.05
                    + (fx_hash(vec2(q_frame, q_seed)) - 0.5)
                    * scratchVariance * 0.1;
        float q_col_id = floor((q_px.x + q_wob) / (3.0 + scratchWidth * 0.2));
        float q_on = step(fx_hash(vec2(q_col_id, q_seed * 2.0)),
                          scratchAmount * 0.01 * 0.25);
        float q_len = step(fx_hash(vec2(q_col_id, q_seed + 5.0)),
                           scratchLength * 0.01)
                    * smoothstep(0.0, 0.15, q_uv.y)
                    * smoothstep(1.0, 0.85, q_uv.y);
        float q_frac = fract((q_px.x + q_wob) / (3.0 + scratchWidth * 0.2));
        q_scr = q_on * q_len * smoothstep(0.35, 0.5, q_frac)
              * smoothstep(0.65, 0.5, q_frac) * scratchOpacity * 0.01;
        q_col = mix(q_col, vec3(scratchType > 0.5 ? 1.0 : 0.0), clamp(q_scr, 0.0, 1.0));
    }
    if (stainOpacity > 0.01) {
        float q_n = fx_fbm(q_px / (40.0 + stainSize * 2.0) + q_seed * 0.3, 4);
        q_stain = smoothstep(1.0 - stainAmount * 0.008, 1.0, q_n)
                * stainOpacity * 0.01;
        q_col = mix(q_col, vec3(stainType > 0.5 ? 1.0 : 0.0) * 0.85
                    + vec3(0.08, 0.05, 0.02), clamp(q_stain, 0.0, 1.0));
    }
    if (splotchOpacity > 0.01) {
        float q_d = cx_spots(q_px, 30.0 + splotchSize * 1.6, splotchAmount,
                             q_seed + 40.0, floor(q_frame / 6.0));
        q_splotch = (1.0 - smoothstep(0.15, 0.6, q_d))
                  * splotchOpacity * 0.01;
        q_col = mix(q_col, vec3(splotchType > 0.5 ? 1.0 : 0.0),
                    clamp(q_splotch, 0.0, 1.0));
    }
    if (flickerAmount > 0.01) {
        float q_fl = fx_hash(vec2(floor(aurea.time.x
                                  * mix(1.0, 24.0, flickerSpeed * 0.01)),
                                  q_seed)) - 0.5;
        q_col *= 1.0 + q_fl * flickerAmount * 0.01 * 0.6;
    }
    if (vigOpacity > 0.01) {
        vec2 q_p = fx_rot(uv - vigPosition, vigRotation);
        q_p.x *= 100.0 / max(vigAspect, 1.0);
        float q_circ = length(q_p) * 1.4142;
        float q_sq = max(abs(q_p.x), abs(q_p.y)) * 1.6;
        float q_d = mix(q_sq, q_circ, vigRoundness * 0.01);
        if (vigDistortion > 0.01) {
            q_d += (fx_noise(q_px / max(vigDistortionSize, 1.0) + q_seed)
                    - 0.5) * vigDistortion * 0.01 * 0.4;
        }
        float q_sx = vigSoftnessX * 0.01;
        float q_sy = (vigSoftnessGang > 0.5 ? vigSoftnessX : vigSoftnessY)
                   * 0.01;
        float q_soft = mix(q_sx, q_sy, clamp(abs(q_p.y) * 2.0, 0.0, 1.0));
        float q_r = vigSize * 0.01;
        q_vig = smoothstep(q_r, q_r + max(q_soft, 0.01), q_d)
              * vigOpacity * 0.01;
        q_col = mix(q_col, vigColor.rgb, clamp(q_vig, 0.0, 1.0));
    }
    float q_grain_vis = 0.0;
    if (grainEnable > 0.5) {
        float q_gs = 0.6 + grainSize * 0.04;
        vec2 q_cell = floor(q_px / q_gs);
        float q_fr = grainAnimate > 0.5 ? q_frame : 0.0;
        float q_soft_g = fx_noise(q_px / (q_gs * (1.0 + grainSoftness * 0.05))
                                  + q_fr * 7.0 + q_seed);
        vec3 q_g;
        if (grainMonochrome > 0.5) {
            float q_m = fx_hash(q_cell + vec2(q_seed, q_fr * 13.0));
            q_g = vec3(mix(q_m, q_soft_g, grainSoftness * 0.01) - 0.5)
                * grainRedAmount * 0.01;
        } else {
            q_g = vec3(fx_hash(q_cell + vec2(q_seed, q_fr * 13.0)),
                       fx_hash(q_cell * 1.31 + vec2(q_fr * 7.0, q_seed)),
                       fx_hash(q_cell * 1.73 + vec2(q_seed * 2.0, q_fr * 3.0)))
                - 0.5;
            q_g = mix(q_g, vec3(q_soft_g - 0.5), grainSoftness * 0.01 * 0.6);
            q_g *= vec3(grainRedAmount, grainGreenAmount, grainBlueAmount)
                 * 0.01;
        }
        float q_lum = clamp(fx_luma(q_col), 0.0, 1.0);
        float q_resp = grainResponseMinimum * 0.01
            + (1.0 - grainResponseMinimum * 0.01)
            * exp(-pow((q_lum - grainResponsePosition * 0.01)
                       / max(grainResponseRange * 0.01, 0.05), 2.0));
        q_col += q_g * q_resp * 0.55;
        q_grain_vis = clamp(fx_luma(abs(q_g)) * 3.0, 0.0, 1.0);
    }
    if (extGrungeOn > 0.5) {
        q_col = mix(q_col, vec3(fx_luma(q_col)), extFade * 0.01 * 0.6);
        q_col = mix(q_col, q_col * extTintColor.rgb * 1.6,
                    extTintAmt * 0.01);
        float q_sepia_l = fx_luma(q_col);
        q_col = mix(q_col, vec3(q_sepia_l * 1.07, q_sepia_l * 0.95,
                                q_sepia_l * 0.78), extSepia * 0.01);
        q_col = (q_col - 0.18) * (extContrastG * 0.01) + 0.18;
        float q_edge_d = min(min(q_uv.x, 1.0 - q_uv.x),
                             min(q_uv.y, 1.0 - q_uv.y));
        float q_burn = (1.0 - smoothstep(0.0, 0.16, q_edge_d))
                     * extEdgeBurn * 0.01;
        q_col = mix(q_col, extEdgeBurnColor.rgb, clamp(q_burn, 0.0, 1.0));
        if (extWaterDamage > 0.01) {
            float q_w = fx_fbm(q_px / max(extTextureScale, 1.0) + 90.0, 4);
            float q_wm = smoothstep(0.62, 0.72, q_w) * extWaterDamage * 0.01;
            q_col = mix(q_col, q_col * vec3(0.75, 0.8, 0.9)
                        + vec3(0.05), clamp(q_wm, 0.0, 1.0));
        }
        if (extCrease > 0.01) {
            float q_cr = smoothstep(0.48, 0.5, fx_noise(
                vec2(q_px.x * 0.004, q_px.y * 0.05) + q_seed))
                * smoothstep(0.52, 0.5, fx_noise(
                vec2(q_px.x * 0.004, q_px.y * 0.05) + q_seed));
            q_col += q_cr * extCrease * 0.01 * 0.5;
        }
    }
    if (gpuRendering > 2.5) q_col = floor(q_col * 255.0) / 255.0;
    if (view > 0.5) {
        int q_v = int(floor(view + 0.5));
        float q_show = q_v == 1 ? q_dirt : q_v == 2 ? q_grain_vis
            : q_v == 3 ? q_hair : q_v == 4 ? q_scr
            : q_v == 5 ? q_splotch : q_v == 6 ? q_stain : q_vig;
        return fx_out(vec4(vec3(clamp(q_show, 0.0, 1.0)), 1.0));
    }
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
    float q_m = clamp(mixWithOriginal * 0.01, 0.0, 1.0);
    return fx_out(vec4(mix(fx_straight(q_eff).rgb,
                           fx_straight(fx_src(uv)).rgb, q_m),
                       mix(q_eff.a, fx_src(uv).a, q_m)));
}
""",
    presets=[
        ("Light Damage", dict(dirtOpacity=30, scratchOpacity=25, hairOpacity=20, grainRedAmount=20, grainBlueAmount=28)),
        ("Heavy Damage", dict(dirtOpacity=90, dirtAmount=85, scratchOpacity=90, scratchAmount=80, stainOpacity=70, splotchOpacity=65, flickerAmount=60, gateAmount=65)),
        ("Negative Dirt", dict(dirtType=1, hairType=1, scratchType=1, stainType=1, splotchType=1)),
        ("Sepia Archive", dict(extGrungeOn=True, extSepia=75, extFade=35, extTintAmt=30)),
        ("Water Damaged", dict(extGrungeOn=True, extWaterDamage=85, stainOpacity=75, stainSize=85)),
        ("Creased Print", dict(extGrungeOn=True, extCrease=90, extEdgeBurn=55)),
        ("Scratch Reel", dict(scratchOpacity=95, scratchAmount=90, scratchWidth=12, dirtOpacity=15, hairOpacity=10)),
        ("Hair Gate", dict(hairOpacity=90, hairAmount=85, hairSize=80)),
        ("Flicker Show", dict(flickerAmount=85, flickerSpeed=85, gateAmount=55, gateSpeed=80)),
        ("Grain Only", dict(dirtOpacity=0, hairOpacity=0, scratchOpacity=0, stainOpacity=0, splotchOpacity=0, vigOpacity=0, flickerAmount=0, gateAmount=0, grainRedAmount=70, grainGreenAmount=60, grainBlueAmount=85)),
        ("Vignette Burn", dict(vigOpacity=85, vigSize=42, extGrungeOn=True, extEdgeBurn=70)),
        ("Mono Grain", dict(grainMonochrome=True, grainRedAmount=75, grainSize=55)),
        ("Clean-ish", dict(dirtOpacity=12, scratchOpacity=10, hairOpacity=8, stainOpacity=10, splotchOpacity=8, flickerAmount=6, gateAmount=8, vigOpacity=20)),
    ]))

# ------------------------------------------------------------- Light Wrap
EFFECTS.append(dict(
    group="cx_all", slug="light-wrap", name="BCC Light Wrap",
    category="BCC Key and Blend", margin=384,
    summary="Wraps background light around foreground edges for a convincing composite.",
    match=None, match_verified=False,
    match_note="Controls follow BCC+ Light Wrap documentation (existing plugin name kept). MatchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-light-wrap-1",
    params=[
        E("view", "View", ["Output", "Wrap Only", "Wrap on Black",
                           "Edge Map"], 0),
        E("wrapSource", "Wrap Source", ["Background Layer", "Solid Color"], 0),
        LI("background", "Background"),
        C("wrapColor", "Wrap Color", "#FFE9C4",
          vis=vis("wrapSource", 1)),
        F("softness", "Softness", 35, 0, 100),
        F("lightness", "Lightness", 25, -100, 100),
        F("width", "Width", 30, 0, 200),
        E("blendMode", "Blend Mode", APPLY, 13),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ] + sec("extWrapOn", "Ext Wrap Section", [
        F("extWrapAmount", "Ext Wrap Amount (%)", 80, 0, 200),
        F("extAlphaThreshold", "Ext Alpha Threshold (%)", 45, 0, 100),
        F("extColorize", "Ext Colorize Amount (%)", 0, 0, 100),
        F("extBgBlur", "Ext Background Blur (px)", 24, 0, 200),
        F("extBgBrightness", "Ext Background Brightness (%)", 110, 0, 300),
        F("extBgSaturation", "Ext Background Saturation (%)", 110, 0, 300),
        F("extInnerWrap", "Ext Inner Wrap (%)", 70, 0, 100),
        F("extOuterGlow", "Ext Outer Glow (%)", 25, 0, 200),
        F("extOuterWidth", "Ext Outer Width (px)", 40, 0, 300),
        A("extLightAngle", "Ext Light Angle", 45),
        F("extDirectional", "Ext Directional Amount (%)", 30, 0, 100),
        F("extEdgeContract", "Ext Edge Contract (px)", 0, -30, 30),
        F("extEdgeFeather", "Ext Edge Feather (px)", 4, 0, 60),
        F("extHighlightBoostW", "Ext Highlight Boost (%)", 20, 0, 200),
        F("extHighlightThreshW", "Ext Highlight Threshold (%)", 55, 0, 100),
        F("extShadowProtect", "Ext Shadow Protection (%)", 40, 0, 100),
        F("extDiffusion", "Ext Diffusion (%)", 35, 0, 100),
        F("extChromaticEdge", "Ext Chromatic Edge (px)", 0, -20, 20),
        F("extMatteChoke", "Ext Matte Choke (px)", 0, -30, 30),
        F("extSpill", "Ext Spill Amount (%)", 20, 0, 100),
        F("extWarmth", "Ext Warmth (%)", 15, -100, 100),
    ]),
    core=r"""
vec4 cx_bg_sample(vec2 q_uv) {
    if (wrapSource > 0.5 || !background_connected)
        return fx_out(vec4(wrapColor.rgb, 1.0));
    return textureLod(background, q_uv, 0.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    float q_w = max(width, 0.1);
    float q_soft_r = 2.0 + softness * 0.35;
    int q_taps = gpuRendering > 2.5 ? 16 : 32;
    // Edge band: blurred alpha vs sharp alpha.
    vec4 q_blur_a = fx_blur_src(uv, q_w * 0.6 + q_soft_r, q_taps);
    float q_band = clamp(q_blur_a.a * 1.6 - q_src.a * 0.9, 0.0, 1.0);
    float q_inner = clamp((1.0 - q_src.a) * q_blur_a.a * 3.0
                          + q_src.a * (1.0 - q_blur_a.a) * 2.0, 0.0, 1.0);
    float q_edge = max(q_band, q_inner * 0.8);
    // Background colour, blurred by sampling a ring.
    vec3 q_bg = vec3(0.0); float q_bw = 0.0;
    float q_bg_r = extWrapOn > 0.5 ? extBgBlur : q_soft_r * 2.0;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_a = float(q_i) * 2.39996323;
        float q_rr = sqrt((float(q_i) + 0.5) / 16.0);
        vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * q_bg_r * q_rr);
        q_bg += fx_straight(cx_bg_sample(uv + q_off)).rgb;
        q_bw += 1.0;
    }
    q_bg /= q_bw;
    if (extWrapOn > 0.5) {
        q_bg *= extBgBrightness * 0.01;
        q_bg = cx_sat(q_bg, extBgSaturation * 0.01);
        q_bg = mix(q_bg, wrapColor.rgb, extColorize * 0.01);
        float q_warm = extWarmth * 0.01;
        q_bg *= vec3(1.0 + q_warm * 0.3, 1.0, 1.0 - q_warm * 0.3);
        // Directional bias: sample more from the light direction.
        vec2 q_dir = fx_dir(extLightAngle);
        vec3 q_dir_bg = fx_straight(cx_bg_sample(
            uv + fx_uv(q_dir * q_w))).rgb;
        q_bg = mix(q_bg, q_dir_bg, extDirectional * 0.01 * 0.7);
        float q_thr = extAlphaThreshold * 0.01;
        q_edge *= smoothstep(q_thr - 0.25, q_thr + 0.25, q_blur_a.a);
        float q_choke = fx_blur_src(uv, max(abs(extMatteChoke)
                                    + abs(extEdgeContract), 0.1), 16).a;
        float q_contract = extEdgeContract + extMatteChoke;
        q_edge *= clamp(1.0 + (q_choke - q_src.a)
                        * sign(q_contract) * 2.0, 0.2, 1.6);
        q_edge *= 1.0 - clamp(extEdgeFeather * 0.005, 0.0, 0.5)
                * (1.0 - q_inner);
    }
    q_bg *= 1.0 + lightness * 0.01;
    vec3 q_fg = fx_straight(q_src).rgb;
    float q_amt = extWrapOn > 0.5 ? extWrapAmount * 0.01 : 0.8;
    float q_inner_amt = extWrapOn > 0.5 ? extInnerWrap * 0.01 : 0.7;
    float q_wrap_k = clamp(q_edge * q_amt, 0.0, 1.0)
                   * mix(1.0, q_inner_amt, q_src.a);
    if (extWrapOn > 0.5) {
        float q_hl = smoothstep(extHighlightThreshW * 0.01, 1.0,
                                fx_luma(q_bg));
        q_bg *= 1.0 + q_hl * extHighlightBoostW * 0.01;
        float q_shadow = 1.0 - smoothstep(0.0, 0.35, fx_luma(q_fg));
        q_wrap_k *= 1.0 - q_shadow * extShadowProtect * 0.01 * 0.7;
        q_wrap_k *= 0.6 + extDiffusion * 0.008;
        if (abs(extChromaticEdge) > 0.01) {
            vec2 q_co = fx_uv(vec2(extChromaticEdge, 0.0));
            q_bg.r = fx_straight(cx_bg_sample(uv + q_co)).r;
            q_bg.b = fx_straight(cx_bg_sample(uv - q_co)).b;
        }
    }
    vec3 q_wrapped = mix(q_fg, cx_apply(q_fg, q_bg, blendMode), q_wrap_k);
    float q_a = q_src.a;
    if (extWrapOn > 0.5 && extOuterGlow > 0.01) {
        float q_outer = clamp(fx_blur_src(uv, extOuterWidth, 24).a
                              - q_src.a, 0.0, 1.0);
        q_wrapped += q_bg * q_outer * extOuterGlow * 0.01 * 0.6;
        q_a = max(q_a, q_outer * extOuterGlow * 0.01 * 0.8);
        q_wrapped = mix(q_wrapped, q_bg,
                        clamp(q_edge * extSpill * 0.01, 0.0, 1.0) * 0.5);
    }
    vec4 q_eff;
    int q_v = int(floor(view + 0.5));
    if (q_v == 1) {
        vec3 q_bg_full = fx_straight(cx_bg_sample(uv)).rgb;
        q_eff = fx_out(vec4(mix(q_bg_full, q_bg, q_wrap_k), 1.0));
    } else if (q_v == 2) {
        q_eff = fx_out(vec4(q_bg * q_wrap_k, clamp(q_wrap_k, 0.0, 1.0)));
    } else if (q_v == 3) {
        q_eff = fx_out(vec4(vec3(q_edge), 1.0));
    } else {
        q_eff = fx_out(vec4(max(q_wrapped, vec3(0.0)),
                            clamp(q_a, 0.0, 1.0)));
    }
    float q_m = clamp(mixWithOriginal * 0.01, 0.0, 1.0);
    return fx_out(vec4(mix(fx_straight(q_eff).rgb,
                           fx_straight(q_src).rgb, q_m),
                       mix(q_eff.a, q_src.a, q_m)));
}
""",
    presets=[
        ("Subtle Wrap", dict(width=14, softness=55, lightness=10, extWrapOn=True, extWrapAmount=45)),
        ("Strong Sun Wrap", dict(width=55, lightness=65, extWrapOn=True, extWrapAmount=130, extWarmth=45, extHighlightBoostW=70)),
        ("Solid Warm", dict(wrapSource=1, wrapColor="#FFC98A", width=40)),
        ("Solid Cool", dict(wrapSource=1, wrapColor="#9FC4FF", width=40, extWrapOn=True, extWarmth=-50)),
        ("Outer Glow Only", dict(width=8, extWrapOn=True, extInnerWrap=15, extOuterGlow=90, extOuterWidth=70)),
        ("Directional Left", dict(extWrapOn=True, extLightAngle=-90, extDirectional=85)),
        ("Directional Top", dict(extWrapOn=True, extLightAngle=0, extDirectional=85)),
        ("Tight Edge", dict(width=10, softness=12, extWrapOn=True, extMatteChoke=6, extEdgeFeather=1)),
        ("Feathered Matte", dict(width=45, softness=80, extWrapOn=True, extEdgeFeather=22, extDiffusion=80)),
        ("Dark Wrap", dict(lightness=-55, blendMode=12)),
        ("Screen Wrap", dict(blendMode=4, lightness=40, width=42)),
        ("Chromatic Edge", dict(extWrapOn=True, extChromaticEdge=6, extWrapAmount=100)),
        ("Spill Heavy", dict(extWrapOn=True, extSpill=85, extColorize=35)),
    ]))

# ------------------------------------------------------------- Prism
EFFECTS.append(dict(
    group="cx_all", slug="prism", name="BCC Prism",
    category="BCC Stylize", margin=384,
    summary="Prismatic colour separation with scale/angle smear between start and end transforms.",
    match=None, match_verified=False,
    match_note="Controls follow BCC+ Prism documentation (existing plugin name kept). MatchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-plus-prism/",
    params=[
        B("allowResizing", "Allow Resizing", False),
        E("smoothMode", "Smooth Mode", ["Automatic", "Manual"], 0),
        F("smoothness", "Smoothness", 50, 0, 100, vis=vis("smoothMode", 1)),
        F("weight", "Weight", 60, 0, 100),
        C("shortColor", "Short Color", "#3355FF"),
        C("midColor", "Mid Color", "#33FF77"),
        C("longColor", "Long Color", "#FF3333"),
        F("globalTransform", "Global Transform", 100, 0, 300),
        B("lockCenterStartEnd", "Lock Center Start/End", True),
        P("centerStart", "Center Start"),
        P("centerEnd", "Center End"),
        F("scaleStart", "Scale Start", 100, 10, 400),
        F("scaleEnd", "Scale End", 112, 10, 400),
        A("angleStart", "Angle Start", 0),
        A("angleEnd", "Angle End", 4),
        P("offsetStart", "Offset Start"),
        P("offsetEnd", "Offset End"),
        F("falloff", "Falloff", 50, 0, 100),
        E("blendMode", "Blend Mode", APPLY, 0),
        F("applyMix", "Apply Mix", 100, 0, 100),
        E("edgeMode", "Edge Mode", EDGE[:3], 1),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("gpuRendering", "GPU Rendering", GPU, 0),
    ] + sec("extPrismOn", "Ext Prism Section", [
        F("extDispersion", "Ext Dispersion (px)", 18, 0, 200),
        A("extDispersionAngle", "Ext Dispersion Angle", 0),
        I("extSpectralSteps", "Ext Spectral Steps", 9, 3, 24),
        F("extFacetAmt", "Ext Facet Amount (%)", 0, 0, 100),
        F("extFacetSize", "Ext Facet Size (px)", 60, 4, 400),
        F("extRefraction", "Ext Refraction (%)", 20, 0, 100),
        F("extRadialDispersion", "Ext Radial Dispersion (%)", 50, 0, 100),
        F("extCausticAmt", "Ext Caustic Amount (%)", 0, 0, 100),
        F("extCausticScale", "Ext Caustic Scale (px)", 70, 4, 400),
        F("extCausticSpeed", "Ext Caustic Speed (x)", 1, 0, 5),
        F("extEdgeProtectP", "Ext Edge Protection (%)", 30, 0, 100),
        F("extDetailKeepP", "Ext Detail Keep (%)", 35, 0, 100),
        F("extRotationSpeed", "Ext Rotation Speed (deg/s)", 0, -90, 90),
        F("extPulseAmtP", "Ext Pulse Amount (%)", 0, 0, 100),
        F("extPulseSpeedP", "Ext Pulse Speed (Hz)", 0.6, 0, 8),
        A("extFacetRotation", "Ext Facet Rotation", 0),
        F("extSpectralBalance", "Ext Spectral Balance (%)", 50, 0, 100),
        F("extGlowAmtP", "Ext Glow Amount (%)", 15, 0, 200),
    ]),
    core=r"""
vec3 cx_prism_tint(float q_t) {
    vec3 q_a = mix(shortColor.rgb, midColor.rgb,
                   smoothstep(0.0, 0.5, q_t));
    return mix(q_a, longColor.rgb, smoothstep(0.5, 1.0, q_t));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_cs = centerStart;
    vec2 q_ce = lockCenterStartEnd > 0.5 ? centerStart : centerEnd;
    float q_global = globalTransform * 0.01;
    float q_pulse = 1.0;
    float q_rot_extra = 0.0;
    if (extPrismOn > 0.5) {
        q_pulse = 1.0 + sin(aurea.time.x * extPulseSpeedP * 6.2831853)
                * extPulseAmtP * 0.01 * 0.5;
        q_rot_extra = radians(extRotationSpeed) * aurea.time.x;
    }
    float q_s0 = mix(1.0, scaleStart * 0.01, q_global);
    float q_s1 = mix(1.0, scaleEnd * 0.01, q_global) * q_pulse;
    float q_a0 = angleStart * q_global + q_rot_extra;
    float q_a1 = angleEnd * q_global + q_rot_extra;
    vec2 q_o0 = (offsetStart - 0.5) * q_global;
    vec2 q_o1 = (offsetEnd - 0.5) * q_global;
    int q_steps = extPrismOn > 0.5 ? int(clamp(extSpectralSteps, 3.0, 24.0))
                                   : 12;
    if (smoothMode > 0.5)
        q_steps = int(clamp(3.0 + smoothness * 0.21, 3.0, 24.0));
    if (gpuRendering > 2.5) q_steps = min(q_steps, 8);
    vec2 q_facet_off = vec2(0.0);
    if (extPrismOn > 0.5 && extFacetAmt > 0.01) {
        vec2 q_cell = floor(fx_rot(fx_px(uv), extFacetRotation)
                            / max(extFacetSize, 1.0));
        q_facet_off = (fx_hash2(q_cell) - 0.5) * extFacetAmt * 0.01 * 0.08
                    * (0.5 + extRefraction * 0.01);
    }
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / max(float(q_steps - 1), 1.0);
        float q_tb = pow(q_t, mix(0.4, 2.2, falloff * 0.01));
        float q_w = mix(1.0, exp(-2.0 * abs(q_t - 0.5)), weight * 0.01);
        vec2 q_center = mix(q_cs, q_ce, q_tb);
        float q_scale = mix(q_s0, q_s1, q_tb);
        float q_ang = mix(q_a0, q_a1, q_tb);
        vec2 q_off = mix(q_o0, q_o1, q_tb);
        vec2 q_p = uv - q_center - q_off + q_facet_off;
        q_p = fx_rot(q_p, -q_ang) / max(q_scale, 0.05);
        vec2 q_suv = q_center + q_p;
        if (extPrismOn > 0.5 && extDispersion > 0.01) {
            vec2 q_radial = normalize(uv - q_center + vec2(1e-5));
            vec2 q_dir = mix(fx_dir(extDispersionAngle), q_radial,
                             extRadialDispersion * 0.01);
            float q_bal = extSpectralBalance * 0.01;
            q_suv += fx_uv(q_dir * extDispersion * (q_t - q_bal));
        }
        if (allowResizing < 0.5) q_suv = cx_edge_uv(q_suv, edgeMode);
        vec4 q_s = fx_src(q_suv);
        vec3 q_tint = cx_prism_tint(q_t);
        // Tint acts as channel weighting so white stays roughly white.
        vec3 q_weighted = fx_straight(q_s).rgb
                        * mix(vec3(1.0), q_tint * 2.2, 0.55);
        q_sum += vec4(q_weighted * q_s.a, q_s.a) * q_w;
        q_wsum += q_w;
    }
    vec4 q_eff_p = q_sum / max(q_wsum, 1e-5);
    vec3 q_col = q_eff_p.rgb / max(q_eff_p.a, 1e-5);
    float q_a = clamp(q_eff_p.a, 0.0, 1.0);
    if (extPrismOn > 0.5) {
        vec3 q_orig = fx_straight(fx_src(uv)).rgb;
        float q_ep = clamp(cx_edge_mag(uv, 2.0) * 1.5, 0.0, 1.0)
                   * extEdgeProtectP * 0.01;
        q_col = mix(q_col, q_orig, q_ep);
        q_col = mix(q_col, q_orig, extDetailKeepP * 0.01 * 0.35);
        if (extCausticAmt > 0.01) {
            float q_c1 = fx_fbm(fx_px(uv) / max(extCausticScale, 1.0)
                + aurea.time.x * extCausticSpeed, 3);
            float q_c2 = fx_fbm(fx_px(uv) / max(extCausticScale * 0.6, 1.0)
                - aurea.time.x * extCausticSpeed * 0.7, 3);
            float q_ca = pow(clamp(1.0 - abs(q_c1 - q_c2) * 3.0, 0.0, 1.0),
                             3.0);
            q_col += cx_prism_tint(q_c1) * q_ca * extCausticAmt * 0.01 * 0.6;
        }
        if (extGlowAmtP > 0.01) {
            vec4 q_g = fx_blur_src(uv, 30.0, 16);
            q_col += fx_bright(q_g, 0.45, 0.3).rgb * extGlowAmtP * 0.01;
        }
    }
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)), q_a));
    return cx_finish_orig(q_eff, uv, blendMode, applyMix, mixWithOriginal);
}
""",
    presets=[
        ("Classic Prism", dict(extPrismOn=True, extDispersion=26, scaleEnd=118, angleEnd=7)),
        ("Subtle CA", dict(scaleStart=99, scaleEnd=103, angleStart=0, angleEnd=1, extPrismOn=True, extDispersion=6, extDetailKeepP=70)),
        ("Spiral Smear", dict(scaleStart=80, scaleEnd=140, angleStart=-14, angleEnd=14)),
        ("Zoom Burst", dict(scaleStart=60, scaleEnd=180, angleStart=0, angleEnd=0)),
        ("Faceted Glass", dict(extPrismOn=True, extFacetAmt=80, extFacetSize=45, extRefraction=70)),
        ("Caustic Pool", dict(extPrismOn=True, extCausticAmt=80, extCausticScale=55, extDispersion=12)),
        ("Neon Split", dict(shortColor="#00E5FF", midColor="#7C4DFF", longColor="#FF4081", extPrismOn=True, extDispersion=40, extGlowAmtP=60)),
        ("Warm Spectrum", dict(shortColor="#FFB300", midColor="#FF7043", longColor="#D32F2F", scaleEnd=125)),
        ("Stepped Ghosts", dict(weight=5, smoothMode=1, smoothness=15, extPrismOn=True, extSpectralSteps=6, scaleEnd=135, angleEnd=10)),
        ("Smooth Trail", dict(weight=95, smoothMode=1, smoothness=95, scaleEnd=130)),
        ("Rotating Prism", dict(extPrismOn=True, extRotationSpeed=12, extDispersion=20)),
        ("Pulsing", dict(extPrismOn=True, extPulseAmtP=70, extPulseSpeedP=1.2, scaleEnd=120)),
        ("Offset Smear", dict(offsetStart=[0.42, 0.5], offsetEnd=[0.58, 0.5], lockCenterStartEnd=False, centerStart=[0.45, 0.5], centerEnd=[0.55, 0.5])),
    ]))

# ------------------------------------------------------------- Rays Streaky
EFFECTS.append(dict(
    group="cx_all", slug="rays-streaky", name="BCC Rays Streaky",
    category="BCC Lights", margin=640,
    summary="Streaky volumetric light rays spreading from a source point, with strings/shimmer texture.",
    match=None, match_verified=False,
    match_note="Controls follow BCC Rays Streaky documentation. MatchName unverified.",
    source="https://genarts.net/documentation/continuum/bcc-rays-streaky/",
    params=[
        P("lightSource", "Light Source", (0.5, 0.42)),
        F("intensity", "Intensity", 90, 0, 300),
        F("rayLength", "Ray Length", 120, 0, 500),
        E("rayStyle", "Ray Style", ["Detailed", "Fat"], 0),
        E("look", "Look", ["Default", "Custom", "Extended 1", "Extended 2",
                           "Extended Bloom", "Extend and Contract",
                           "Tight", "Tight and Extend", "Tight Bloom"], 0),
        F("extendRays", "Extend Rays", 50, 0, 100, vis=vis("look", 1)),
        F("contractRays", "Contract Rays", 20, 0, 100, vis=vis("look", 1)),
        F("holdoutRadius", "Holdout Radius", 10, -100, 300, vis=vis("look", 1)),
        E("colorMode", "Color", ["Colorize", "Image", "Light Matte",
                                 "Inverse Light Matte", "Alpha",
                                 "View Source"], 1),
        LI("colorSourceLayer", "Color Source Layer"),
        E("colorPreset", "Color Preset",
          ["Warm", "Cool", "Sunset", "Rainbow", "Mono", "Custom Gradient"], 0),
        GR("gradient", "Gradient"),
        E("applyMode", "Apply Mode", APPLY, 4),
        F("sourceThreshold", "Source Threshold", 25, 0, 100),
        F("lightThreshold", "Light Threshold", 10, 0, 100),
        F("sourceOpacity", "Source Opacity", 100, 0, 100),
        F("lightOpacity", "Light Opacity", 100, 0, 300),
        E("reduceFlicker", "Reduce Flicker",
          ["Off", "1-2-1", "2-3-2", "1-1-1"], 0),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
        E("lightFrom", "Light From",
          ["Luma", "Red", "Green", "Blue", "Luma Inverse",
           "Unmultiplied Luma", "Alpha", "Luma Cartoon Edges",
           "Alpha Cartoon Edges", "Luma Edges", "Alpha Edges",
           "PixelChooser"], 0),
        F("thicknessIntensity", "Thickness/Intensity", 50, 0, 100),
        F("smoothDetails", "Smooth Details", 30, 0, 100),
        F("edgeBloom", "Edge Bloom", 30, 0, 100),
        F("cartoonThreshold", "Cartoon Threshold", 50, 0, 100),
        F("edgeFloor", "Edge Floor", 20, 0, 100),
        E("textureMode", "Texture",
          ["Strings", "Contracted Strings", "Shimmer",
           "Shimmer and Strings", "Shimmer and Contracted Strings",
           "Off"], 3),
        F("textureIntensity", "Texture Intensity", 60, 0, 100),
        F("stringiness", "Stringiness", 60, 0, 100),
        F("stringSoftness", "String Softness", 40, 0, 100),
        F("stringSeed", "String Seed", 3, 0, 1000),
        F("stringMorphRate", "String Morph Rate", 30, 0, 100),
        F("shimmerIntensity", "Shimmer Intensity", 50, 0, 100),
        F("shimmerDetail", "Shimmer Detail", 50, 0, 100),
        A("shimmerRotate", "Shimmer Rotate", 0),
        F("shimmerSeed", "Shimmer Seed", 5, 0, 1000),
        F("shimmerMorphRate", "Shimmer Morph Rate", 30, 0, 100),
        F("expandSource", "Expand Source %", 100, 0, 300),
        E("pixelChooserTarget", "PixelChooser Target",
          ["Light", "Mix", "Source Light", "Attenuation",
           "Attenuation Boost", "Off"], 5),
    ] + sec("extRaysOn", "Ext Rays Section", [
        C("extRayColor", "Ext Ray Color", "#FFE6B8"),
        F("extColorizeAmt", "Ext Colorize Amount (%)", 40, 0, 100),
        F("extFlickerAmt", "Ext Flicker Amount (%)", 0, 0, 100),
        F("extFlickerSpeedR", "Ext Flicker Speed (Hz)", 7, 0, 30),
        F("extRotationSpeedR", "Ext Rotation Speed (deg/s)", 0, -60, 60),
        F("extWarmthR", "Ext Warmth (%)", 20, -100, 100),
        F("extDiffusionR", "Ext Diffusion (%)", 30, 0, 100),
        F("extGlowAmtR", "Ext Glow Amount (%)", 30, 0, 200),
        F("extGlowRadiusR", "Ext Glow Radius (px)", 60, 1, 300),
        F("extChromaticRays", "Ext Chromatic Rays (px)", 0, -40, 40),
        F("extDetailKeepR", "Ext Detail Keep (%)", 60, 0, 100),
        I("extRaySteps", "Ext Ray Steps", 28, 8, 48),
        F("extDecay", "Ext Decay (%)", 55, 0, 100),
        F("extSourceGlow", "Ext Source Glow (%)", 40, 0, 200),
        F("extSourceGlowSize", "Ext Source Glow Size (px)", 90, 1, 400),
    ]),
    core=r"""
float cx_light_value(vec2 q_uv) {
    int q_m = int(floor(lightFrom + 0.5));
    vec4 q_c = fx_src(q_uv);
    vec3 q_s = fx_straight(q_c).rgb;
    if (q_m == 1) return q_s.r * q_c.a;
    if (q_m == 2) return q_s.g * q_c.a;
    if (q_m == 3) return q_s.b * q_c.a;
    if (q_m == 4) return (1.0 - fx_luma(q_s)) * q_c.a;
    if (q_m == 5) return fx_luma(q_s);
    if (q_m == 6) return q_c.a;
    if (q_m >= 7 && q_m <= 10) {
        float q_e = cx_edge_mag(q_uv, 1.0 + smoothDetails * 0.05);
        float q_v = clamp((q_e - edgeFloor * 0.002)
                          * (0.5 + thicknessIntensity * 0.03), 0.0, 1.5);
        if (q_m == 7 || q_m == 8)
            q_v = smoothstep(cartoonThreshold * 0.01,
                             cartoonThreshold * 0.01 + 0.2, q_v)
                * (0.5 + thicknessIntensity * 0.01);
        if (q_m == 8 || q_m == 10) q_v *= q_c.a;
        q_v *= 0.6 + edgeBloom * 0.01;
        return q_v;
    }
    if (q_m == 11) return fx_luma(q_s) * q_c.a;
    return fx_luma(q_s) * q_c.a;
}
vec3 cx_preset_color(float q_t) {
    int q_p = int(floor(colorPreset + 0.5));
    if (q_p == 5) return gradient(q_t).rgb;
    if (q_p == 1) return mix(vec3(0.2, 0.4, 1.0), vec3(0.8, 0.95, 1.0), q_t);
    if (q_p == 2) return mix(vec3(0.45, 0.1, 0.55), vec3(1.0, 0.55, 0.2), q_t);
    if (q_p == 3) return fx_hsv2rgb(vec3(fract(q_t * 0.85), 0.85, 1.0));
    if (q_p == 4) return vec3(q_t);
    return mix(vec3(0.55, 0.22, 0.05), vec3(1.0, 0.9, 0.7), q_t);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_src_pt = lightSource;
    vec2 q_delta = uv - q_src_pt;
    float q_dist_px = length(fx_px(q_delta));
    float q_extend = 50.0; float q_contract = 20.0; float q_hold = 10.0;
    int q_look = int(floor(look + 0.5));
    if (q_look == 1) {
        q_extend = extendRays; q_contract = contractRays;
        q_hold = holdoutRadius;
    } else if (q_look == 2) { q_extend = 80.0; }
    else if (q_look == 3) { q_extend = 95.0; q_contract = 5.0; }
    else if (q_look == 4) { q_extend = 85.0; q_hold = -20.0; }
    else if (q_look == 5) { q_extend = 75.0; q_contract = 55.0; }
    else if (q_look == 6) { q_extend = 25.0; q_contract = 60.0; }
    else if (q_look == 7) { q_extend = 65.0; q_contract = 65.0; }
    else if (q_look == 8) { q_extend = 45.0; q_contract = 45.0; q_hold = -15.0; }
    float q_len = max(rayLength, 1.0) * (0.5 + q_extend * 0.01)
                * (expandSource * 0.01);
    int q_steps = extRaysOn > 0.5 ? int(clamp(extRaySteps, 8.0, 48.0)) : 28;
    if (rayStyle > 0.5) q_steps = min(q_steps, 16);
    float q_decay = extRaysOn > 0.5 ? mix(0.92, 0.72, extDecay * 0.01)
                                    : 0.84;
    float q_rot = extRaysOn > 0.5
        ? radians(extRotationSpeedR) * aurea.time.x : 0.0;
    vec2 q_delta_r = fx_rot(q_delta, q_rot);
    float q_angle = atan(q_delta_r.y, q_delta_r.x);
    // Texture: strings (angular noise) + shimmer (angular/detail noise).
    float q_tex = 1.0;
    int q_tm = int(floor(textureMode + 0.5));
    float q_tint_amt = textureIntensity * 0.01;
    if (q_tm != 5) {
        float q_strings = 0.0; float q_shimmer = 0.0;
        if (q_tm == 0 || q_tm == 1 || q_tm == 3 || q_tm == 4) {
            float q_freq = q_tm == 1 || q_tm == 4 ? 90.0 : 55.0;
            float q_morph = aurea.time.x * stringMorphRate * 0.05;
            q_strings = fx_noise(vec2(q_angle * q_freq
                                      / (1.0 + stringSoftness * 0.03)
                                      + stringSeed, q_morph));
            q_strings = pow(q_strings, mix(1.0, 3.0, stringiness * 0.01));
        }
        if (q_tm == 2 || q_tm == 3 || q_tm == 4) {
            float q_morph = aurea.time.x * shimmerMorphRate * 0.05;
            q_shimmer = fx_fbm(vec2((q_angle + shimmerRotate)
                                    * (8.0 + shimmerDetail * 0.35)
                                    + shimmerSeed, q_morph), 3);
            q_shimmer = pow(q_shimmer, mix(1.0, 2.5,
                                           shimmerIntensity * 0.01));
        }
        float q_comb = max(q_strings, q_shimmer);
        if ((q_tm == 3 || q_tm == 4) && q_strings > 0.0 && q_shimmer > 0.0)
            q_comb = sqrt(q_strings * q_shimmer) * 1.4;
        q_tex = mix(1.0, clamp(q_comb * 1.8, 0.0, 1.6), q_tint_amt);
    }
    // Radial accumulation toward the light source (own formulation).
    vec3 q_acc = vec3(0.0); float q_wsum = 0.0; float q_illum = 1.0;
    float q_reach = clamp(q_len / max(q_dist_px, 1.0), 0.0, 1.0);
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / float(q_steps);
        float q_scale = 1.0 - q_t * q_reach * 0.92;
        vec2 q_suv = q_src_pt + q_delta * q_scale;
        float q_v = cx_light_value(q_suv);
        q_v = max(q_v - sourceThreshold * 0.01, 0.0);
        vec3 q_c;
        if (colorMode < 0.5) q_c = cx_preset_color(clamp(q_v, 0.0, 1.0));
        else if (colorSourceLayer_connected)
            q_c = fx_straight(textureLod(colorSourceLayer, q_suv, 0.0)).rgb;
        else q_c = fx_straight(fx_src(q_suv)).rgb;
        if (extRaysOn > 0.5 && abs(extChromaticRays) > 0.01) {
            vec2 q_co = fx_uv(normalize(q_delta + vec2(1e-5))
                              * extChromaticRays * q_t);
            q_c.r = fx_straight(fx_src(q_suv + q_co)).r;
            q_c.b = fx_straight(fx_src(q_suv - q_co)).b;
        }
        float q_w = pow(q_decay, float(q_i) * 0.55);
        q_w *= mix(1.0, 0.55, q_contract * 0.01 * q_t);
        q_acc += q_c * q_v * q_w;
        q_wsum += q_w;
        q_illum *= q_decay;
    }
    q_acc /= max(q_wsum, 1e-5);
    float q_atten = exp(-max(q_dist_px - q_hold, 0.0) / max(q_len, 1.0));
    vec3 q_light = q_acc * q_atten * q_tex
                 * (intensity * 0.01) * (lightOpacity * 0.01) * 2.4;
    q_light = max(q_light - lightThreshold * 0.01 * 0.25, vec3(0.0));
    if (extRaysOn > 0.5) {
        q_light = mix(q_light, q_light * extRayColor.rgb * 1.5,
                      extColorizeAmt * 0.01);
        float q_warm = extWarmthR * 0.01;
        q_light *= vec3(1.0 + q_warm * 0.25, 1.0, 1.0 - q_warm * 0.25);
        float q_fl = fx_hash(vec2(floor(aurea.time.x * extFlickerSpeedR),
                                  stringSeed)) - 0.5;
        q_light *= 1.0 + q_fl * extFlickerAmt * 0.01;
        float q_sg = exp(-q_dist_px / max(extSourceGlowSize, 1.0));
        q_light += extRayColor.rgb * q_sg * extSourceGlow * 0.01 * 0.7;
        if (extGlowAmtR > 0.01) {
            vec4 q_g = fx_blur_src(uv, extGlowRadiusR, 16);
            q_light += fx_bright(q_g, 0.4, 0.3).rgb
                     * extGlowAmtR * 0.01 * (0.4 + extDiffusionR * 0.01);
        }
    }
    // PixelChooser target approximated by a luma/alpha mask.
    int q_pct = int(floor(pixelChooserTarget + 0.5));
    float q_pc_mask = clamp(cx_light_value(uv) * 1.5, 0.0, 1.0);
    if (q_pct == 0) q_light *= q_pc_mask;
    else if (q_pct == 3) q_light *= mix(0.25, 1.0, q_pc_mask);
    else if (q_pct == 4) q_light *= mix(1.4, 0.6, q_pc_mask);
    vec4 q_src = fx_src(uv);
    vec3 q_fg = fx_straight(q_src).rgb;
    if (q_pct == 2) q_fg *= q_pc_mask;
    if (reduceFlicker > 0.5) {
        vec2 q_o = fx_uv(vec2(0.0, 1.0));
        vec3 q_up = fx_straight(fx_src(uv - q_o)).rgb;
        vec3 q_dn = fx_straight(fx_src(uv + q_o)).rgb;
        float q_wc = reduceFlicker < 1.5 ? 0.5
                   : reduceFlicker < 2.5 ? 0.375 : 0.3333;
        q_fg = q_fg * q_wc * 2.0 * 0.5 + (q_up + q_dn) * (1.0 - q_wc) * 0.5
             + q_fg * (q_wc - 0.5);
        q_fg = clamp(q_fg, 0.0, 2.0);
    }
    int q_cm = int(floor(colorMode + 0.5));
    vec3 q_col; float q_a = q_src.a;
    if (q_cm == 2 || q_cm == 3) {
        float q_m = clamp(fx_luma(q_light), 0.0, 1.0);
        if (q_cm == 3) q_m = 1.0 - q_m;
        q_col = vec3(q_m); q_a = 1.0;
    } else if (q_cm == 4) {
        q_col = q_fg;
        q_a = clamp(q_src.a + fx_luma(q_light), 0.0, 1.0);
    } else if (q_cm == 5) {
        q_col = vec3(clamp(cx_light_value(uv), 0.0, 1.0)); q_a = 1.0;
    } else {
        vec3 q_base = q_fg * (sourceOpacity * 0.01);
        q_col = cx_apply(q_base, q_base + q_light, applyMode);
        if (extRaysOn > 0.5)
            q_col = mix(q_col, q_fg, extDetailKeepR * 0.01 * 0.25
                        * clamp(cx_edge_mag(uv, 1.5), 0.0, 1.0));
        q_a = clamp(q_src.a + fx_luma(q_light) * 0.5 * (1.0 - q_src.a),
                    0.0, 1.0);
    }
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)), q_a));
    float q_mixv = clamp(mixWithOriginal * 0.01, 0.0, 1.0);
    if (q_pct == 1) q_mixv = mix(q_mixv, 1.0, 1.0 - q_pc_mask);
    return fx_out(vec4(mix(fx_straight(q_eff).rgb,
                           fx_straight(q_src).rgb, q_mixv),
                       mix(q_eff.a, q_src.a, q_mixv)));
}
""",
    presets=[
        ("God Rays", dict(intensity=130, rayLength=220, extRaysOn=True, extSourceGlow=70)),
        ("Tight Beams", dict(look=6, rayLength=90, textureMode=0, stringiness=85)),
        ("Fat Glow Rays", dict(rayStyle=1, look=4, intensity=110, extRaysOn=True, extGlowAmtR=80, extDiffusionR=80)),
        ("Sunset Colorize", dict(colorMode=0, colorPreset=2, intensity=120)),
        ("Cool Colorize", dict(colorMode=0, colorPreset=1, extRaysOn=True, extWarmthR=-60)),
        ("Rainbow Rays", dict(colorMode=0, colorPreset=3, extRaysOn=True, extChromaticRays=14)),
        ("Edge Rays", dict(lightFrom=9, thicknessIntensity=80, edgeBloom=70, intensity=140)),
        ("Cartoon Edge Rays", dict(lightFrom=7, cartoonThreshold=35, thicknessIntensity=75)),
        ("Shimmer Only", dict(textureMode=2, shimmerIntensity=85, shimmerDetail=80, textureIntensity=90)),
        ("Strings Only", dict(textureMode=0, stringiness=90, textureIntensity=95)),
        ("No Texture", dict(textureMode=5, intensity=100, rayLength=160)),
        ("Custom Long", dict(look=1, extendRays=95, contractRays=5, holdoutRadius=-30, rayLength=260)),
        ("Light Matte View", dict(colorMode=2, intensity=120)),
    ]))

# ------------------------------------------------------------- Turbulence
EFFECTS.append(dict(
    group="cx_all", slug="turbulence", name="BCC Turbulence",
    category="BCC Warp", margin=384,
    summary="Auto-animated gel-like displacement from a layered noise map with modulation.",
    match=None, match_verified=False,
    match_note="Controls follow BCC Turbulence documentation. MatchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-turbulence/",
    params=[
        B("viewTexture", "View Texture", False),
        F("scale", "Scale", 120, 1, 1000),
        F("intensity", "Intensity", 90, 0, 300),
        F("referenceLevel", "Reference Level", 50, 0, 100),
        E("wrapMode", "Wrap Mode", ["On", "Positive", "Negative", "Off"], 0),
        B("processAlphaOnly", "Process Alpha Only", False),
        F("master", "Master", 60, 0, 300),
        F("xDisplacement", "X Displacement", 50, -200, 200),
        F("yDisplacement", "Y Displacement", 50, -200, 200),
        F("xReferenceLevel", "X Reference Level", 50, 0, 100),
        F("yReferenceLevel", "Y Reference Level", 50, 0, 100),
        F("aspect", "Aspect", 100, 10, 400),
        F("offsetX", "Offset X", 0, -500, 500),
        F("offsetY", "Offset Y", 0, -500, 500),
        P("anchor", "Anchor"),
        A("rotation", "Rotation", 0),
        E("noiseType", "Noise Type", ["Smooth", "Bubbly", "Stringy"], 0),
        F("seed", "Seed", 7, 0, 1000),
        E("interpolation", "Interpolation",
          ["Spline", "Quadric", "Cubic", "Quadratic", "Linear"], 0),
        F("turbulence", "Turbulence", 3, 1, 10),
        F("feedback", "Feedback", 30, 0, 100),
        F("subScaling", "Sub Scaling", 65, 5, 300),
        F("turbulenceAspect", "Turbulence Aspect", 100, 10, 400),
        A("turbRotation", "Turb. Rotation", 25),
        F("turbOffsetX", "Turb. Offset X", 0, -500, 500),
        F("turbOffsetY", "Turb. Offset Y", 0, -500, 500),
        F("turbulenceMix", "Turbulence Mix", 55, 0, 200),
        E("modulation1Shape", "Modulation 1 Shape",
          ["Off", "Layer", "Layered Noise", "Ripple", "Wave",
           "Radial Wipe", "Ring", "Linear Gradient", "Distance to Line"], 0),
        LI("modulationLayer", "Modulation 1 Layer"),
        B("invertModulation", "Invert Modulation", False),
        B("viewModulation", "View Modulation", False),
        E("modulationDest", "Modulation Dest",
          ["Off", "Displacement", "Z Displacement", "Turbulence Scale",
           "Zoom", "Rotation", "Turbulence Amount", "Feedback",
           "Turbulence Displacement", "Turbulence Z", "Turbulence Zoom",
           "Turbulence Rotation", "Fade to Black", "Fade to White"], 0),
        F("modulationAmount", "Modulation Amount", 50, 0, 200),
        F("modulationReference", "Modulation Reference", 50, 0, 100),
        P("zoomRotationCenter", "Zoom-Rotation Center"),
        A("dispAngle", "Disp. Angle", 45),
        F("flowRate", "Flow Rate", 20, -200, 200),
        A("flowDirection", "Flow Direction", 90),
        F("morphStart", "Morph Start", 0, -100, 100),
        F("morphRate", "Morph Rate", 25, -200, 200),
    ] + sec("extTurbOn", "Ext Turbulence Section", [
        F("extSwirlAmt", "Ext Swirl Amount (%)", 0, 0, 200),
        P("extSwirlCenter", "Ext Swirl Center"),
        F("extChromaticFringe", "Ext Chromatic Fringe (px)", 0, -30, 30),
        F("extEdgeProtectT", "Ext Edge Protection (%)", 30, 0, 100),
        F("extLumaInfluence", "Ext Luma Influence (%)", 0, 0, 100),
        F("extRefractionT", "Ext Refraction (%)", 20, 0, 100),
        F("extHighlightAmtT", "Ext Highlight Amount (%)", 0, 0, 200),
        C("extHighlightColorT", "Ext Highlight Color", "#FFFFFF"),
        F("extSharpenT", "Ext Sharpen Amount (%)", 0, 0, 200),
        F("extDetailKeepT", "Ext Detail Keep (%)", 30, 0, 100),
        E("extBlendModeT", "Ext Blend Mode", APPLY, 0),
        F("extBlendAmtT", "Ext Blend Amount (%)", 100, 0, 100),
        F("extPulseAmtT", "Ext Pulse Amount (%)", 0, 0, 100),
        F("extPulseSpeedT", "Ext Pulse Speed (Hz)", 0.5, 0, 8),
        B("extSeamlessLoop", "Ext Seamless Loop", False),
        F("extLoopDuration", "Ext Loop Duration (s)", 4, 0.5, 60),
        F("extNoiseContrast", "Ext Noise Contrast (%)", 100, 0, 300),
        B("extUseImprovedNoise", "Ext Use Improved Noise", True),
    ]),
    core=r"""
float cx_noise_layer(vec2 q_p, float q_z) {
    int q_t = int(floor(noiseType + 0.5));
    float q_n;
    if (q_t == 1) {
        vec2 q_id; float q_edge;
        float q_v = fx_voronoi(q_p, q_id, q_edge);
        q_n = clamp(1.0 - q_v, 0.0, 1.0);
    } else if (q_t == 2) {
        q_n = 1.0 - abs(fx_fbm(q_p + q_z, 3) * 2.0 - 1.0);
    } else {
        q_n = fx_fbm(q_p + vec2(q_z, q_z * 0.7), 4);
    }
    int q_interp = int(floor(interpolation + 0.5));
    if (q_interp == 4) q_n = floor(q_n * 8.0) / 8.0;
    else if (q_interp == 3) q_n = q_n * q_n * (3.0 - 2.0 * q_n);
    else if (q_interp == 2) q_n = pow(q_n, 1.4);
    else if (q_interp == 1) q_n = sqrt(clamp(q_n, 0.0, 1.0));
    return q_n;
}
float cx_mod_value(vec2 q_uv) {
    int q_s = int(floor(modulation1Shape + 0.5));
    float q_m = 0.5;
    if (q_s == 1) {
        q_m = modulationLayer_connected
            ? fx_luma(fx_straight(textureLod(modulationLayer, q_uv, 0.0)).rgb)
            : fx_luma(fx_straight(fx_src(q_uv)).rgb);
    } else if (q_s == 2) {
        q_m = fx_fbm(fx_px(q_uv) * 0.01 + seed, 3);
    } else if (q_s == 3) {
        q_m = sin(length(q_uv - zoomRotationCenter) * 40.0) * 0.5 + 0.5;
    } else if (q_s == 4) {
        q_m = sin(dot(q_uv, fx_dir(dispAngle)) * 30.0) * 0.5 + 0.5;
    } else if (q_s == 5) {
        q_m = clamp(atan(q_uv.y - 0.5, q_uv.x - 0.5) / 6.2831853 + 0.5,
                    0.0, 1.0);
    } else if (q_s == 6) {
        q_m = 1.0 - clamp(abs(length(q_uv - zoomRotationCenter) - 0.28)
                          * 6.0, 0.0, 1.0);
    } else if (q_s == 7) {
        q_m = clamp(dot(q_uv - 0.5, fx_dir(dispAngle)) + 0.5, 0.0, 1.0);
    } else if (q_s == 8) {
        q_m = clamp(1.0 - abs(dot(q_uv - zoomRotationCenter,
                                  fx_dir(dispAngle))) * 3.0, 0.0, 1.0);
    }
    if (invertModulation > 0.5) q_m = 1.0 - q_m;
    return q_m;
}
vec4 aurea_main(vec2 uv) {
    float q_time = aurea.time.x;
    if (extTurbOn > 0.5 && extSeamlessLoop > 0.5) {
        float q_ph = fract(q_time / max(extLoopDuration, 0.1));
        q_time = sin(q_ph * 6.2831853) * extLoopDuration * 0.25
               + extLoopDuration * 0.25;
    }
    float q_mod = cx_mod_value(uv);
    float q_mod_amt = (q_mod - modulationReference * 0.01)
                    * modulationAmount * 0.01;
    int q_dest = int(floor(modulationDest + 0.5));
    if (modulation1Shape < 0.5) q_dest = 0;
    vec2 q_p = uv - anchor;
    q_p.y *= 100.0 / max(aspect, 1.0);
    q_p = fx_rot(q_p, -rotation);
    q_p += anchor + vec2(offsetX, offsetY) * 0.001;
    vec2 q_flow = fx_dir(flowDirection) * flowRate * 0.001 * q_time;
    q_p += q_flow;
    if (q_dest == 4 || q_dest == 10)
        q_p = zoomRotationCenter
            + (q_p - zoomRotationCenter) / max(1.0 + q_mod_amt, 0.2);
    if (q_dest == 5 || q_dest == 11)
        q_p = zoomRotationCenter
            + fx_rot(q_p - zoomRotationCenter, q_mod_amt * 1.5);
    float q_z = morphStart * 0.1 + q_time * morphRate * 0.02;
    if (q_dest == 2 || q_dest == 9) q_z += q_mod_amt * 3.0;
    float q_base_scale = max(scale, 1.0) * 0.02;
    vec2 q_np = q_p * q_base_scale * 8.0 + seed;
    float q_layers = turbulence;
    if (q_dest == 6) q_layers = clamp(q_layers + q_mod_amt * 4.0, 1.0, 10.0);
    float q_feedback = feedback;
    if (q_dest == 7) q_feedback = clamp(q_feedback + q_mod_amt * 80.0,
                                        0.0, 100.0);
    float q_sub = subScaling;
    if (q_dest == 3) q_sub = clamp(q_sub * (1.0 + q_mod_amt), 5.0, 300.0);
    float q_noise = 0.0; float q_wsum = 0.0; float q_w = 1.0;
    vec2 q_lp = q_np;
    for (int q_i = 0; q_i < 10; ++q_i) {
        if (float(q_i) >= q_layers) break;
        float q_n = cx_noise_layer(q_lp, q_z + q_noise * q_feedback * 0.03);
        q_noise += q_n * q_w;
        q_wsum += q_w;
        q_w *= clamp(turbulenceMix * 0.01, 0.05, 1.6);
        q_lp = fx_rot(q_lp, turbRotation)
             * (100.0 / max(q_sub, 1.0)) * 1.6;
        q_lp.y *= 100.0 / max(turbulenceAspect, 1.0);
        q_lp += vec2(turbOffsetX, turbOffsetY) * 0.01;
    }
    q_noise /= max(q_wsum, 1e-5);
    if (extTurbOn > 0.5) {
        q_noise = (q_noise - 0.5) * extNoiseContrast * 0.01 + 0.5;
        if (extUseImprovedNoise > 0.5)
            q_noise = mix(q_noise, fx_fbm(q_np * 1.7 + q_z, 4), 0.35);
    }
    float q_val = (q_noise - referenceLevel * 0.01) * intensity * 0.01 + 0.5;
    int q_wrap = int(floor(wrapMode + 0.5));
    if (q_wrap == 0) q_val = abs(fract(q_val) * 2.0 - 1.0);
    else if (q_wrap == 1) q_val = fract(q_val);
    else if (q_wrap == 2) q_val = 1.0 - fract(q_val);
    else q_val = clamp(q_val, 0.0, 1.0);
    if (viewTexture > 0.5)
        return fx_out(vec4(vec3(clamp(q_val, 0.0, 1.0)), 1.0));
    if (viewModulation > 0.5)
        return fx_out(vec4(vec3(clamp(q_mod, 0.0, 1.0)), 1.0));
    // Second channel from a rotated/offset noise for Y displacement.
    float q_noise_y = cx_noise_layer(q_np * 1.31 + 47.0, q_z * 1.2);
    q_noise_y = (q_noise_y - referenceLevel * 0.01) * intensity * 0.01 + 0.5;
    if (q_wrap == 0) q_noise_y = abs(fract(q_noise_y) * 2.0 - 1.0);
    else q_noise_y = clamp(q_noise_y, 0.0, 1.0);
    float q_master = master * 0.01;
    if (extTurbOn > 0.5)
        q_master *= 1.0 + sin(q_time * extPulseSpeedT * 6.2831853)
                  * extPulseAmtT * 0.01 * 0.6;
    vec2 q_disp = vec2((q_val - xReferenceLevel * 0.01) * xDisplacement,
                       (q_noise_y - yReferenceLevel * 0.01) * yDisplacement)
                * q_master;
    if (q_dest == 1 || q_dest == 8)
        q_disp += fx_dir(dispAngle) * q_mod_amt * 60.0;
    if (extTurbOn > 0.5) {
        if (extSwirlAmt > 0.01) {
            vec2 q_rel = uv - extSwirlCenter;
            float q_sw = extSwirlAmt * 0.01
                       * exp(-length(q_rel) * 2.5) * (q_val - 0.5) * 2.0;
            q_disp += fx_px(fx_rot(q_rel, q_sw) - q_rel);
        }
        if (extLumaInfluence > 0.01) {
            float q_l = fx_luma(fx_straight(fx_src(uv)).rgb);
            q_disp *= mix(1.0, q_l * 1.6, extLumaInfluence * 0.01);
        }
        q_disp *= 0.7 + extRefractionT * 0.006;
        float q_ep = clamp(cx_edge_mag(uv, 2.0) * 1.5, 0.0, 1.0)
                   * extEdgeProtectT * 0.01;
        q_disp *= 1.0 - q_ep * 0.8;
    }
    vec2 q_suv = uv + fx_uv(q_disp);
    vec4 q_src = fx_src(uv);
    vec4 q_warped = fx_src(q_suv);
    vec3 q_col = fx_straight(q_warped).rgb;
    float q_a = q_warped.a;
    if (processAlphaOnly > 0.5) {
        q_col = fx_straight(q_src).rgb;
        q_a = q_warped.a;
    }
    if (extTurbOn > 0.5) {
        if (abs(extChromaticFringe) > 0.01) {
            vec2 q_co = fx_uv(normalize(q_disp + vec2(1e-5))
                              * extChromaticFringe);
            q_col.r = fx_straight(fx_src(q_suv + q_co)).r;
            q_col.b = fx_straight(fx_src(q_suv - q_co)).b;
        }
        vec3 q_orig = fx_straight(q_src).rgb;
        q_col = mix(q_col, q_orig, extDetailKeepT * 0.01 * 0.3);
        q_col += (q_col - fx_straight(fx_blur_src(q_suv, 3.0, 12)).rgb)
               * extSharpenT * 0.01;
        if (extHighlightAmtT > 0.01) {
            float q_hl = smoothstep(0.55, 0.95, q_val);
            q_col += extHighlightColorT.rgb * q_hl
                   * extHighlightAmtT * 0.01 * 0.4;
        }
        q_col = mix(q_col, cx_apply(q_orig, q_col, extBlendModeT),
                    extBlendAmtT * 0.01 * q_src.a);
    }
    if (q_dest == 12) q_col = mix(q_col, vec3(0.0), clamp(q_mod_amt, 0.0, 1.0));
    if (q_dest == 13) q_col = mix(q_col, vec3(1.0), clamp(q_mod_amt, 0.0, 1.0));
    return fx_out(vec4(max(q_col, vec3(0.0)), clamp(q_a, 0.0, 1.0)));
}
""",
    presets=[
        ("Gentle Gel", dict(master=28, scale=180, turbulence=2, morphRate=14)),
        ("Heavy Oil", dict(master=110, scale=90, intensity=140, turbulence=5, feedback=65)),
        ("Heat Haze", dict(master=22, scale=260, aspect=45, flowRate=65, flowDirection=0, morphRate=45)),
        ("Underwater", dict(master=55, scale=140, turbulence=4, extTurbOn=True, extHighlightAmtT=45, extHighlightColorT="#BFE8FF")),
        ("Bubbly", dict(noiseType=1, scale=110, master=70)),
        ("Stringy", dict(noiseType=2, scale=160, master=65, turbulence=4)),
        ("Swirl Pool", dict(extTurbOn=True, extSwirlAmt=130, master=45)),
        ("Alpha Only Warp", dict(processAlphaOnly=True, master=90)),
        ("Ripple Modulated", dict(modulation1Shape=3, modulationDest=1, modulationAmount=90, master=45)),
        ("Ring Zoom Mod", dict(modulation1Shape=6, modulationDest=4, modulationAmount=110)),
        ("Looping Gel", dict(extTurbOn=True, extSeamlessLoop=True, extLoopDuration=4, morphRate=35)),
        ("Chromatic Warp", dict(extTurbOn=True, extChromaticFringe=9, master=80)),
        ("View Texture", dict(viewTexture=True, intensity=130, turbulence=5)),
    ]))

# ------------------------------------------------------------- 2D Particles
EFFECTS.append(dict(
    group="cx_missing", slug="2d-particles", name="BCC 2D Particles",
    category="BCC Particles", margin=512,
    summary="Breaks the image into particles and disperses them with velocity, gravity and scatter wipes.",
    match=None, match_verified=False,
    match_note="Controls follow BCC 2D Particles documentation. MatchName unverified.",
    source="https://genarts.net/documentation/continuum/bcc-2d-particles/",
    params=[
        F("scatter", "Scatter (initial)", 0, -500, 1000),
        E("automateScatter", "Automate Scatter",
          ["Manual", "Fast Forward", "Medium Forward", "Slow Forward",
           "Fast Reverse", "Medium Reverse", "Slow Reverse"], 0),
        E("particleX", "Particle X", ["x1", "x2", "x4", "x8", "x16"], 1),
        E("explosionType", "Explosion Type",
          ["Burst", "Soft Burst", "Constant", "Soft Acceleration",
           "Acceleration"], 1),
        F("movementSpeed", "Movement Speed", 120, 0, 1000),
        F("light", "Light", 40, 0, 100),
        A("lightAngle", "Light Angle", 45),
        C("lightColor", "Light Color", "#FFFFFF"),
        LI("shapeImage", "Shape Image"),
        E("shapeUse", "Shape Use",
          ["Alpha", "Inverted Alpha", "Color", "Inverted Color",
           "Source"], 0),
        E("shapeSize", "Shape Size",
          ["Small", "Medium", "Large", "Full Frame"], 1),
        F("shapeTransformation", "Shape Transformation", 0, 0, 100),
        E("shapeType", "Shape Type", ["Static", "Animated"], 0),
        B("optimizeResample", "Optimize Resample", True),
        F("resampleQuality", "Resample Quality", 70, 0, 100),
        E("scatterWipe", "Scatter Wipe",
          ["Off", "On", "Pass Through", "Random Wipe"], 0),
        LI("wipeCustomGradient", "Wipe Custom Gradient"),
        B("invertGradient", "Invert Gradient", False),
        A("wipeAngle", "Wipe Angle", 0),
        F("wipeSpeed", "Wipe Speed", 100, 1, 500),
        E("velocityType", "Velocity Type",
          ["Random", "Straight", "Centripetal", "Centrifugal",
           "Spiral CW", "Spiral CCW"], 0),
        A("velocityAngle", "Velocity Angle", 0),
        F("velocityVariance", "Variance", 60, 0, 100),
        P("centerOfVelocity", "Center of Velocity"),
        F("velocityRadius", "Velocity Radius", 220, 0, 2000),
        B("stopAtCenter", "Stop at Center", False),
        F("gravity", "Gravity", 0, -1000, 1000),
        E("gravityType", "Gravity Type",
          ["Random", "Straight", "Centripetal", "Centrifugal",
           "Spiral CW", "Spiral CCW"], 1),
        A("gravityAngle", "Gravity Angle", 180),
        P("centerOfGravity", "Center of Gravity"),
        F("gridSpacing", "Grid Spacing", 40, 1, 200),
        F("density", "Density", 80, 1, 200),
        F("positionVariance", "Position Variance", 25, 0, 100),
        F("particleSize", "Size", 100, 1, 400),
        F("sizeVariance", "Size Variance", 30, 0, 200),
        F("xyRatio", "XY Ratio", 100, 10, 400),
        E("processChannels", "Process Channels",
          ["RGBA", "RGB", "Alpha", "Red", "Green", "Blue"], 0),
        F("opacity", "Opacity", 100, 0, 100),
    ] + sec("extPartOn", "Ext Particle Section", [
        I("extSeedPart", "Ext Particle Seed", 9, 0, 1000),
        F("extRotation", "Ext Particle Rotation (%)", 40, 0, 200),
        F("extFadeOut", "Ext Fade Out (%)", 35, 0, 100),
        F("extTrailAmt", "Ext Trail Amount (%)", 0, 0, 100),
        F("extTrailLength", "Ext Trail Length (px)", 40, 0, 300),
        F("extGlowAmtPart", "Ext Glow Amount (%)", 0, 0, 200),
        C("extTintPart", "Ext Tint Color", "#FFFFFF"),
        F("extTintAmtPart", "Ext Tint Amount (%)", 0, 0, 100),
        F("extDrag", "Ext Drag (%)", 20, 0, 100),
        F("extWindX", "Ext Wind X (px)", 0, -300, 300),
        F("extWindY", "Ext Wind Y (px)", 0, -300, 300),
        E("extShape", "Ext Particle Shape",
          ["Square", "Circle", "Diamond", "Soft Disc"], 0),
        F("extSoftnessPart", "Ext Edge Softness (%)", 20, 0, 100),
        F("extAutoDurationP", "Ext Auto Duration (s)", 2.5, 0.2, 30),
    ]),
    core=r"""
vec2 cx_vel_dir(vec2 q_home_px, vec2 q_rand, float q_type,
                vec2 q_center, float q_angle) {
    int q_t = int(floor(q_type + 0.5));
    vec2 q_rel = q_home_px - fx_px(q_center);
    vec2 q_radial = normalize(q_rel + vec2(1e-4));
    if (q_t == 1) return fx_dir(q_angle);
    if (q_t == 2) return -q_radial;
    if (q_t == 3) return q_radial;
    if (q_t == 4) return normalize(vec2(-q_radial.y, q_radial.x)
                                   + q_radial * 0.45);
    if (q_t == 5) return normalize(vec2(q_radial.y, -q_radial.x)
                                   + q_radial * 0.45);
    return normalize(q_rand * 2.0 - 1.0 + vec2(1e-4));
}
vec4 aurea_main(vec2 uv) {
    float q_scatter = scatter;
    if (automateScatter > 0.5) {
        float q_dur = extPartOn > 0.5 ? max(extAutoDurationP, 0.2) : 2.5;
        float q_t = clamp(aurea.time.x / q_dur, 0.0, 1.0);
        int q_am = int(floor(automateScatter + 0.5));
        float q_rate = q_am == 1 || q_am == 4 ? 1.6
                     : q_am == 2 || q_am == 5 ? 1.0 : 0.6;
        float q_prog = clamp(q_t * q_rate, 0.0, 1.0);
        if (q_am >= 4) q_prog = 1.0 - q_prog;
        q_scatter = q_prog * 420.0;
    }
    float q_px_mult = particleX < 0.5 ? 1.0 : particleX < 1.5 ? 2.0
                    : particleX < 2.5 ? 4.0 : particleX < 3.5 ? 8.0 : 16.0;
    float q_cell_px = clamp(900.0 / max(gridSpacing * q_px_mult, 1.0),
                            3.0, 90.0);
    q_cell_px *= 100.0 / max(density, 1.0);
    vec2 q_cell = vec2(q_cell_px, q_cell_px * 100.0 / max(xyRatio, 1.0));
    vec2 q_px = fx_px(uv);
    // Explosion easing on scatter amount.
    float q_s = max(q_scatter, 0.0) / 300.0;
    int q_ex = int(floor(explosionType + 0.5));
    float q_ease = q_ex == 0 ? 1.0 - exp(-q_s * 2.6)
                 : q_ex == 1 ? 1.0 - exp(-q_s * 1.5)
                 : q_ex == 2 ? min(q_s, 1.6)
                 : q_ex == 3 ? q_s * q_s * 0.8 : q_s * q_s * 1.4;
    float q_travel = q_ease * movementSpeed * 1.4;
    vec4 q_acc = vec4(0.0);
    // Gather particles from neighbouring cells (inverse mapping approx).
    for (int q_gy = -2; q_gy <= 2; ++q_gy)
    for (int q_gx = -2; q_gx <= 2; ++q_gx) {
        vec2 q_id = floor(q_px / q_cell) + vec2(float(q_gx), float(q_gy));
        vec2 q_home = (q_id + 0.5) * q_cell;
        float q_seed = extPartOn > 0.5 ? float(extSeedPart) : 9.0;
        vec2 q_rand = fx_hash2(q_id + q_seed);
        vec2 q_rand2 = fx_hash2(q_id * 1.37 + q_seed * 2.0);
        vec2 q_home_off = q_home + (q_rand2 - 0.5) * q_cell
                        * positionVariance * 0.02;
        float q_wipe_k = 1.0;
        int q_sw = int(floor(scatterWipe + 0.5));
        if (q_sw > 0) {
            float q_wv;
            if (wipeCustomGradient_connected)
                q_wv = fx_luma(fx_straight(textureLod(
                    wipeCustomGradient, fx_uv(q_home), 0.0)).rgb);
            else if (q_sw == 3) q_wv = q_rand.x;
            else q_wv = clamp(dot(fx_uv(q_home) - 0.5,
                                  fx_dir(wipeAngle)) + 0.5, 0.0, 1.0);
            if (invertGradient > 0.5) q_wv = 1.0 - q_wv;
            float q_start = q_sw == 2 ? -0.25 : 0.0;
            q_wipe_k = clamp((q_scatter / max(wipeSpeed, 1.0)
                              - q_wv - q_start) * 2.5, 0.0, 1.0);
        }
        float q_speed_var = mix(1.0, 0.35 + q_rand.y * 1.3,
                                velocityVariance * 0.01);
        vec2 q_dir = cx_vel_dir(q_home, q_rand, velocityType,
                                centerOfVelocity, velocityAngle);
        float q_radial_k = 1.0;
        if (velocityType > 1.5) {
            float q_d = length(q_home - fx_px(centerOfVelocity));
            q_radial_k = clamp(q_d / max(velocityRadius, 1.0), 0.25, 1.6);
        }
        vec2 q_pos = q_home_off + q_dir * q_travel * q_speed_var
                   * q_radial_k * q_wipe_k;
        // Gravity as acceleration along its own pattern.
        vec2 q_gdir = cx_vel_dir(q_home, q_rand2, gravityType,
                                 centerOfGravity, gravityAngle);
        float q_drag = extPartOn > 0.5 ? 1.0 - extDrag * 0.004 : 0.92;
        q_pos += q_gdir * gravity * q_ease * q_ease * 0.55 * q_drag
               * q_wipe_k;
        if (extPartOn > 0.5)
            q_pos += vec2(extWindX, extWindY) * q_ease * q_wipe_k;
        if (velocityType > 1.5 && velocityType < 2.5
            && stopAtCenter > 0.5) {
            vec2 q_c = fx_px(centerOfVelocity);
            if (length(q_pos - q_c) > length(q_home - q_c))
                q_pos = q_c;
        }
        float q_size_var = 1.0 + (q_rand.x - 0.5) * sizeVariance * 0.02;
        vec2 q_half = q_cell * 0.5 * particleSize * 0.01 * q_size_var;
        vec2 q_rel = q_px - q_pos;
        float q_rot_amt = extPartOn > 0.5 ? extRotation * 0.01 : 0.4;
        float q_ang = (q_rand.y - 0.5) * q_ease * 2.4 * q_rot_amt;
        vec2 q_local = fx_rot(q_rel, -q_ang);
        vec2 q_norm = q_local / max(q_half, vec2(0.5));
        float q_inside;
        int q_shape = extPartOn > 0.5 ? int(floor(extShape + 0.5)) : 0;
        float q_soft = extPartOn > 0.5 ? extSoftnessPart * 0.01 : 0.2;
        if (q_shape == 1 || q_shape == 3) {
            float q_d = length(q_norm);
            q_inside = 1.0 - smoothstep(1.0 - q_soft, 1.0, q_d);
        } else if (q_shape == 2) {
            float q_d = abs(q_norm.x) + abs(q_norm.y);
            q_inside = 1.0 - smoothstep(1.0 - q_soft, 1.0, q_d);
        } else {
            vec2 q_d = abs(q_norm);
            q_inside = (1.0 - smoothstep(1.0 - q_soft, 1.0, q_d.x))
                     * (1.0 - smoothstep(1.0 - q_soft, 1.0, q_d.y));
        }
        if (q_inside <= 0.001) continue;
        // Sample the particle's home texel (with shape-image masking).
        vec2 q_home_uv = fx_uv(q_home + q_local
                               * (optimizeResample > 0.5
                                  ? mix(1.0, 0.6, resampleQuality * 0.01)
                                  : 1.0));
        vec4 q_tex = fx_src(q_home_uv);
        if (shapeImage_connected) {
            vec2 q_shape_uv = q_norm * 0.5 + 0.5;
            float q_shape_scale = shapeSize < 0.5 ? 0.6
                                : shapeSize < 1.5 ? 1.0
                                : shapeSize < 2.5 ? 1.5 : 2.5;
            q_shape_uv = (q_shape_uv - 0.5) / q_shape_scale + 0.5;
            if (shapeType > 0.5)
                q_shape_uv += vec2(sin(aurea.time.x) * 0.05, 0.0);
            vec4 q_sh = textureLod(shapeImage, q_shape_uv, 0.0);
            int q_su = int(floor(shapeUse + 0.5));
            float q_mask = q_su == 0 ? q_sh.a
                         : q_su == 1 ? 1.0 - q_sh.a
                         : q_su == 2 ? fx_luma(fx_straight(q_sh).rgb)
                         : q_su == 3 ? 1.0 - fx_luma(fx_straight(q_sh).rgb)
                         : 1.0;
            if (q_su == 4) q_tex = q_sh;
            q_inside *= mix(q_mask, 1.0, shapeTransformation * 0.01);
        }
        vec3 q_col = fx_straight(q_tex).rgb;
        float q_light_k = 0.75 + light * 0.01
            * (0.5 + 0.5 * dot(normalize(q_dir + vec2(1e-4)),
                               fx_dir(lightAngle)));
        q_col *= lightColor.rgb * q_light_k;
        if (extPartOn > 0.5)
            q_col = mix(q_col, q_col * extTintPart.rgb * 1.5,
                        extTintAmtPart * 0.01);
        float q_fade = extPartOn > 0.5
            ? 1.0 - clamp(q_ease, 0.0, 1.2) * extFadeOut * 0.01 : 1.0;
        float q_pa = q_tex.a * q_inside * opacity * 0.01 * q_fade;
        int q_pc = int(floor(processChannels + 0.5));
        if (q_pc == 2) q_col = vec3(q_tex.a);
        else if (q_pc == 3) q_col = vec3(q_col.r, 0.0, 0.0);
        else if (q_pc == 4) q_col = vec3(0.0, q_col.g, 0.0);
        else if (q_pc == 5) q_col = vec3(0.0, 0.0, q_col.b);
        if (q_pc == 1) q_pa = max(q_pa, q_inside * opacity * 0.01);
        // Trails: faint copies along the velocity direction.
        float q_trail = 0.0;
        if (extPartOn > 0.5 && extTrailAmt > 0.01) {
            vec2 q_tp = q_rel + q_dir * extTrailLength * 0.5;
            q_trail = exp(-length(q_tp) / max(extTrailLength, 1.0))
                    * extTrailAmt * 0.01 * 0.4;
        }
        float q_total_a = clamp(q_pa + q_trail * q_tex.a, 0.0, 1.0);
        q_acc.rgb += q_col * q_total_a;
        q_acc.a += q_total_a;
    }
    float q_a = clamp(q_acc.a, 0.0, 1.0);
    vec3 q_col = q_acc.rgb / max(q_acc.a, 1e-5);
    if (extPartOn > 0.5 && extGlowAmtPart > 0.01)
        q_col += q_col * extGlowAmtPart * 0.01 * 0.5 * q_a;
    if (q_scatter <= 0.0 && scatterWipe < 0.5) {
        // Intact image at zero scatter (original default behaviour).
        vec4 q_src = fx_src(uv);
        return fx_out(vec4(fx_straight(q_src).rgb
                           * mix(1.0, opacity * 0.01, 1.0), q_src.a));
    }
    return fx_out(vec4(max(q_col, vec3(0.0)), q_a));
}
""",
    presets=[
        ("Explode", dict(scatter=260, explosionType=0, movementSpeed=220, gravity=60)),
        ("Coalesce", dict(automateScatter=5, movementSpeed=200, extPartOn=True, extAutoDurationP=3)),
        ("Auto Explode", dict(automateScatter=2, movementSpeed=240, gravity=90)),
        ("Spiral CW", dict(scatter=240, velocityType=4, movementSpeed=200)),
        ("Spiral CCW", dict(scatter=240, velocityType=5, movementSpeed=200)),
        ("Centrifugal", dict(scatter=220, velocityType=3, movementSpeed=210)),
        ("Straight Blast", dict(scatter=260, velocityType=1, velocityAngle=90, movementSpeed=260)),
        ("Gravity Fall", dict(scatter=200, gravity=420, gravityType=1, movementSpeed=90)),
        ("Scatter Wipe Right", dict(scatterWipe=1, scatter=260, wipeAngle=90, wipeSpeed=220, velocityType=1, velocityAngle=90)),
        ("Random Wipe", dict(scatterWipe=3, scatter=280, wipeSpeed=240)),
        ("Fine Particles", dict(scatter=240, particleX=3, gridSpacing=90, particleSize=80)),
        ("Chunky Shards", dict(scatter=220, particleX=0, gridSpacing=22, particleSize=130, extPartOn=True, extRotation=120)),
        ("Glowing Embers", dict(scatter=280, gravity=-160, extPartOn=True, extGlowAmtPart=90, extTintAmtPart=45, extTintPart="#FFB37A", extShape=3)),
    ]))

# ------------------------------------------------------------- Drop Shadow
EFFECTS.append(dict(
    group="cx_missing", slug="drop-shadow", name="BCC Drop Shadow",
    category="BCC Stylize", margin=512,
    summary="Animatable drop shadow for titles and clips with softness, colour and gamma.",
    match=None, match_verified=False,
    match_note="Controls follow BCC Drop Shadow documentation. MatchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-drop-shadow/",
    params=[
        F("sourceOpacity", "Source Opacity", 100, 0, 100),
        B("avoidClipping", "Avoid Clipping", True),
        F("shadowDistance", "Shadow Distance", 28, 0, 500),
        F("shadowIntensity", "Shadow Intensity", 65, 0, 100),
        A("shadowAngle", "Shadow Angle", 45),
        C("shadowColor", "Shadow Color", "#000000"),
        F("shadowSoftness", "Shadow Softness", 35, 0, 200),
        E("blurQuality", "Blur Quality",
          ["Box", "Low", "Medium", "High", "Higher", "Highest"], 3),
        F("gamma", "Gamma", 100, 10, 300),
    ] + sec("extShadowOn", "Ext Shadow Section", [
        F("extShadowSpread", "Ext Shadow Spread (%)", 0, -50, 100),
        F("extShadowScaleX", "Ext Shadow Scale X (%)", 100, 10, 300),
        F("extShadowScaleY", "Ext Shadow Scale Y (%)", 100, 10, 300),
        A("extShadowSkew", "Ext Shadow Skew", 0),
        F("extShadowBlurX", "Ext Shadow Blur X (%)", 100, 0, 300),
        F("extShadowBlurY", "Ext Shadow Blur Y (%)", 100, 0, 300),
        F("extContactAmt", "Ext Contact Shadow (%)", 0, 0, 100),
        F("extContactRadius", "Ext Contact Radius (px)", 8, 0, 80),
        F("extAmbientAmt", "Ext Ambient Occlusion (%)", 0, 0, 100),
        F("extAmbientRadius", "Ext Ambient Radius (px)", 60, 1, 300),
        F("extSecondAmt", "Ext Second Shadow (%)", 0, 0, 100),
        F("extSecondDistance", "Ext Second Distance (px)", 70, 0, 500),
        A("extSecondAngle", "Ext Second Angle", -45),
        C("extSecondColor", "Ext Second Color", "#1A2340"),
        F("extSecondSoftness", "Ext Second Softness (px)", 50, 0, 300),
        F("extInnerAmt", "Ext Inner Shadow (%)", 0, 0, 100),
        F("extInnerWidth", "Ext Inner Width (px)", 18, 0, 200),
        C("extInnerColor", "Ext Inner Color", "#000000"),
        F("extNoiseAmtS", "Ext Shadow Noise (%)", 0, 0, 100),
        F("extNoiseScaleS", "Ext Noise Scale (px)", 24, 1, 200),
        B("extShadowOnly", "Ext Shadow Only", False),
        F("extLightHeight", "Ext Light Height (%)", 50, 0, 200),
        F("extPerspective", "Ext Perspective (%)", 0, 0, 100),
        F("extFloorY", "Ext Floor Position (%)", 85, 0, 150),
    ]),
    core=r"""
float cx_shadow_alpha(vec2 q_uv, float q_dist, float q_angle,
                      float q_soft, int q_taps) {
    vec2 q_off = fx_uv(vec2(cos(q_angle), sin(q_angle)) * q_dist);
    vec2 q_suv = q_uv - q_off;
    if (extShadowOn > 0.5) {
        vec2 q_rel = q_suv - vec2(0.5);
        q_rel.x /= max(extShadowScaleX * 0.01, 0.05);
        q_rel.y /= max(extShadowScaleY * 0.01, 0.05);
        q_rel.x += q_rel.y * tan(extShadowSkew) * 0.4;
        if (extPerspective > 0.01) {
            float q_floor = extFloorY * 0.01;
            float q_k = clamp((q_uv.y - q_floor) * 2.0, -1.0, 1.0);
            q_rel.y *= 1.0 - q_k * extPerspective * 0.004;
            q_rel.x *= 1.0 + q_k * extPerspective * 0.002;
        }
        q_suv = q_rel + vec2(0.5);
    }
    vec2 q_rad = vec2(q_soft);
    if (extShadowOn > 0.5)
        q_rad = vec2(q_soft * extShadowBlurX * 0.01,
                     q_soft * extShadowBlurY * 0.01);
    if (q_soft < 0.6) return fx_src(q_suv).a;
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        vec2 q_o = fx_uv(vec2(cos(q_a) * q_rad.x, sin(q_a) * q_rad.y)
                         * sqrt(q_t));
        float q_wt = blurQuality < 0.5 ? 1.0 : exp(-2.2 * q_t);
        q_sum += fx_src(q_suv + q_o) * q_wt;
        q_w += q_wt;
    }
    return (q_sum / max(q_w, 1e-5)).a;
}
vec4 aurea_main(vec2 uv) {
    int q_taps = blurQuality < 0.5 ? 12 : blurQuality < 1.5 ? 16
               : blurQuality < 2.5 ? 24 : blurQuality < 3.5 ? 32
               : blurQuality < 4.5 ? 40 : 48;
    float q_soft = shadowSoftness * 0.55;
    float q_dist = shadowDistance;
    if (extShadowOn > 0.5)
        q_dist *= 0.6 + extLightHeight * 0.008;
    float q_sh = cx_shadow_alpha(uv, q_dist, shadowAngle, q_soft, q_taps);
    if (extShadowOn > 0.5 && extShadowSpread != 0.0) {
        float q_spread = cx_shadow_alpha(uv, q_dist,
            shadowAngle, max(q_soft + extShadowSpread * 0.4, 0.1), q_taps);
        q_sh = mix(q_sh, max(q_sh, q_spread),
                   clamp(abs(extShadowSpread) * 0.01, 0.0, 1.0));
        if (extNoiseAmtS > 0.01) {
            float q_n = fx_fbm(fx_px(uv) / max(extNoiseScaleS, 1.0), 3);
            q_sh *= 1.0 + (q_n - 0.5) * extNoiseAmtS * 0.01;
        }
    }
    q_sh = pow(clamp(q_sh, 0.0, 1.0), 100.0 / max(gamma, 1.0));
    q_sh *= shadowIntensity * 0.01;
    vec4 q_src = fx_src(uv);
    vec3 q_col = shadowColor.rgb;
    float q_a = clamp(q_sh, 0.0, 1.0);
    if (extShadowOn > 0.5) {
        if (extSecondAmt > 0.01) {
            float q_sh2 = cx_shadow_alpha(uv, extSecondDistance,
                extSecondAngle, extSecondSoftness * 0.55, 24)
                * extSecondAmt * 0.01;
            q_col = mix(q_col, extSecondColor.rgb,
                        clamp(q_sh2 / max(q_a + q_sh2, 1e-5), 0.0, 1.0));
            q_a = clamp(q_a + q_sh2 * (1.0 - q_a), 0.0, 1.0);
        }
        if (extContactAmt > 0.01) {
            float q_contact = cx_shadow_alpha(uv, q_dist * 0.25,
                shadowAngle, extContactRadius, 20) * extContactAmt * 0.01;
            q_a = clamp(q_a + q_contact * (1.0 - q_a), 0.0, 1.0);
        }
        if (extAmbientAmt > 0.01) {
            float q_amb = fx_blur_src(uv, extAmbientRadius, 24).a;
            float q_ao = clamp(q_amb - q_src.a, 0.0, 1.0)
                       * extAmbientAmt * 0.01;
            q_a = clamp(q_a + q_ao * (1.0 - q_a), 0.0, 1.0);
        }
    }
    if (avoidClipping < 0.5) {
        vec2 q_l = aurea_layer_uv(uv);
        float q_inside = step(0.0, q_l.x) * step(q_l.x, 1.0)
                       * step(0.0, q_l.y) * step(q_l.y, 1.0);
        q_a *= q_inside;
    }
    vec3 q_fg = fx_straight(q_src).rgb;
    float q_fg_a = q_src.a * sourceOpacity * 0.01;
    if (extShadowOn > 0.5 && extInnerAmt > 0.01 && q_src.a > 0.01) {
        float q_inner = clamp(fx_blur_src(uv, extInnerWidth, 20).a
                              - q_src.a + 0.35, 0.0, 1.0);
        vec2 q_dir = vec2(cos(shadowAngle), sin(shadowAngle));
        float q_side = 0.5 + 0.5 * dot(normalize(uv - 0.5 + vec2(1e-5)),
                                       q_dir);
        q_fg = mix(q_fg, extInnerColor.rgb,
                   clamp(q_inner * q_side * extInnerAmt * 0.01, 0.0, 1.0)
                   * q_src.a);
    }
    if (extShadowOn > 0.5 && extShadowOnly > 0.5)
        return fx_out(vec4(q_col, q_a));
    vec3 q_out_col = mix(q_col, q_fg, q_fg_a);
    float q_out_a = q_fg_a + q_a * (1.0 - q_fg_a);
    return fx_out(vec4(max(q_out_col, vec3(0.0)),
                       clamp(q_out_a, 0.0, 1.0)));
}
""",
    presets=[
        ("Soft Title Shadow", dict(shadowDistance=18, shadowSoftness=55, shadowIntensity=55)),
        ("Hard Graphic", dict(shadowDistance=14, shadowSoftness=2, shadowIntensity=90, blurQuality=0)),
        ("Long Shadow", dict(shadowDistance=140, shadowSoftness=30, shadowAngle=35, extShadowOn=True, extShadowScaleY=160, extPerspective=45)),
        ("Floating Card", dict(shadowDistance=45, shadowSoftness=90, shadowIntensity=40, extShadowOn=True, extAmbientAmt=45, extContactAmt=30)),
        ("Coloured Shadow", dict(shadowColor="#243B8F", shadowIntensity=75, shadowDistance=36)),
        ("Warm Shadow", dict(shadowColor="#4A2410", shadowIntensity=70, extShadowOn=True, extSecondAmt=35, extSecondColor="#8F4A24")),
        ("Dual Shadow", dict(extShadowOn=True, extSecondAmt=65, extSecondDistance=80, extSecondAngle=-60, extSecondSoftness=70)),
        ("Inner Shadow", dict(shadowIntensity=25, extShadowOn=True, extInnerAmt=80, extInnerWidth=26)),
        ("Shadow Only", dict(extShadowOn=True, extShadowOnly=True, shadowDistance=40, shadowSoftness=60)),
        ("Ghost Source", dict(sourceOpacity=35, shadowIntensity=85)),
        ("Noisy Shadow", dict(extShadowOn=True, extNoiseAmtS=70, extNoiseScaleS=16, shadowSoftness=70)),
        ("Stretched Shadow", dict(extShadowOn=True, extShadowScaleX=170, extShadowSkew=18, shadowDistance=55)),
        ("Contact Ground", dict(shadowDistance=10, shadowSoftness=25, extShadowOn=True, extContactAmt=85, extContactRadius=6, extAmbientAmt=55)),
    ]))

# ------------------------------------------------------------- Infrared
EFFECTS.append(dict(
    group="cx_missing", slug="infrared", name="BCC+ Infrared",
    category="BCC Art Looks", margin=256,
    summary="Infrared film simulation: filtered black-and-white with mist glow in the highlights.",
    match=None, match_verified=False,
    match_note="Controls follow BCC+ Infrared documentation. MatchName unverified.",
    source="https://borisfx.com/documentation/continuum/bcc-infrared/",
    params=[
        E("view", "View", ["Output", "Matte"], 0),
        E("blackAndWhite", "Black and White",
          ["Normal", "Red", "Green", "Blue", "Yellow", "Orange"], 0),
        E("mistBlend", "Mist Blend", ["Add", "Screen"], 1),
        F("mistBrightness", "Mist Brightness", 55, 0, 200),
        F("mistBlur", "Mist Blur", 45, 0, 200),
        F("ccBrightness", "Color Correct Brightness", 0, -100, 100),
        F("ccContrast", "Color Correct Contrast", 15, -100, 100),
        F("ccGamma", "Color Correct Gamma", 0, -100, 100),
        F("mattePosition", "Matte Position", 65, 0, 100),
        F("matteRange", "Matte Range", 55, 0, 100),
        F("matteBlur", "Matte Blur", 30, 0, 200),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
    ] + sec("extIrOn", "Ext Infrared Section", [
        F("extFoliageBoost", "Ext Foliage Boost (%)", 55, 0, 200),
        F("extSkyDarken", "Ext Sky Darken (%)", 45, 0, 100),
        F("extChannelSwap", "Ext Channel Swap (%)", 0, 0, 100),
        F("extFalseColor", "Ext False Colour (%)", 0, 0, 100),
        C("extFalseShadow", "Ext False Shadow Color", "#1B2A6B"),
        C("extFalseMid", "Ext False Mid Color", "#C33B2E"),
        C("extFalseHigh", "Ext False Highlight Color", "#FFF3D6"),
        F("extHalationIr", "Ext Halation (%)", 30, 0, 200),
        C("extHalationColorIr", "Ext Halation Color", "#FFD9C4"),
        F("extGrainIr", "Ext Grain Amount (%)", 25, 0, 100),
        F("extGrainSizeIr", "Ext Grain Size (px)", 1.6, 0.5, 8),
        F("extVigIr", "Ext Vignette (%)", 20, 0, 100),
        F("extTintIr", "Ext Tint Amount (%)", 0, 0, 100),
        C("extTintColorIr", "Ext Tint Color", "#E8DCC8"),
        F("extDetailIr", "Ext Detail Amount (%)", 20, 0, 100),
        F("extSoftFocus", "Ext Soft Focus (%)", 25, 0, 100),
        F("extExposureIr", "Ext Exposure (stops)", 0, -3, 3),
        F("extBlackCrush", "Ext Black Crush (%)", 15, 0, 100),
        I("extSeedIr", "Ext Grain Seed", 4, 0, 1000),
    ]),
    core=r"""
vec3 cx_bw_filter(vec3 q_c, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    vec3 q_w = q_m == 1 ? vec3(0.75, 0.2, 0.05)
             : q_m == 2 ? vec3(0.2, 0.7, 0.1)
             : q_m == 3 ? vec3(0.1, 0.25, 0.65)
             : q_m == 4 ? vec3(0.45, 0.5, 0.05)
             : q_m == 5 ? vec3(0.6, 0.35, 0.05)
             : vec3(0.2126, 0.7152, 0.0722);
    return vec3(dot(q_c, q_w));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec3 q_c = fx_straight(q_src).rgb;
    // Original Color Correct group runs before BW + mist.
    q_c *= 1.0 + ccBrightness * 0.01;
    q_c = (q_c - 0.18) * (1.0 + ccContrast * 0.01) + 0.18;
    q_c = pow(max(q_c, vec3(0.0)),
              vec3(1.0 / max(1.0 + ccGamma * 0.01, 0.2)));
    if (extIrOn > 0.5) {
        q_c *= exp2(extExposureIr);
        vec3 q_swap = vec3(q_c.b, q_c.r, q_c.g);
        q_c = mix(q_c, q_swap, extChannelSwap * 0.01);
        float q_green = clamp(q_c.g - max(q_c.r, q_c.b), 0.0, 1.0);
        q_c += vec3(q_green) * extFoliageBoost * 0.01 * 0.8;
        float q_blue = clamp(q_c.b - max(q_c.r, q_c.g), 0.0, 1.0);
        q_c *= 1.0 - q_blue * extSkyDarken * 0.01 * 0.75;
    }
    vec3 q_bw = cx_bw_filter(max(q_c, vec3(0.0)), blackAndWhite);
    float q_lum = fx_luma(max(q_c, vec3(0.0)));
    // Matte: position/range selection, blurred.
    float q_pos = mattePosition * 0.01;
    float q_rng = max(matteRange * 0.01, 0.02);
    float q_matte_raw = smoothstep(q_pos - q_rng, q_pos, q_lum)
                      * (1.0 - smoothstep(q_pos, q_pos + q_rng, q_lum)
                         * 0.35);
    q_matte_raw = clamp(q_matte_raw
        + smoothstep(q_pos, 1.0, q_lum) * 0.65, 0.0, 1.0);
    vec4 q_matte_blur_src = fx_blur_src(uv, max(matteBlur * 0.5, 0.1), 24);
    float q_matte_blur_lum = fx_luma(fx_straight(q_matte_blur_src).rgb);
    float q_matte = mix(q_matte_raw,
        clamp(smoothstep(q_pos - q_rng, q_pos + q_rng,
                         q_matte_blur_lum), 0.0, 1.0),
        clamp(matteBlur * 0.01, 0.0, 1.0));
    if (view > 0.5)
        return fx_out(vec4(vec3(q_matte), 1.0));
    // Mist: blurred highlights through the matte.
    vec4 q_mist_src = fx_blur_src(uv, max(mistBlur * 0.7, 0.1), 32);
    vec3 q_mist_bw = cx_bw_filter(fx_straight(q_mist_src).rgb,
                                  blackAndWhite);
    vec3 q_mist = q_mist_bw * q_matte * mistBrightness * 0.01;
    vec3 q_col;
    if (mistBlend < 0.5) q_col = q_bw + q_mist;
    else q_col = q_bw + q_mist - q_bw * q_mist;
    if (extIrOn > 0.5) {
        if (extSoftFocus > 0.01) {
            vec3 q_soft = cx_bw_filter(
                fx_straight(fx_blur_src(uv, 14.0, 20)).rgb, blackAndWhite);
            q_col = mix(q_col, q_soft + q_mist * 0.5,
                        extSoftFocus * 0.01 * 0.6);
        }
        q_col += (q_bw - cx_bw_filter(
            fx_straight(fx_blur_src(uv, 3.0, 12)).rgb, blackAndWhite))
            * extDetailIr * 0.01;
        if (extHalationIr > 0.01) {
            vec4 q_h = fx_blur_src(uv, 42.0, 24);
            float q_hl = smoothstep(0.55, 1.0,
                                    fx_luma(fx_straight(q_h).rgb));
            q_col += extHalationColorIr.rgb * q_hl
                   * extHalationIr * 0.01 * 0.45;
        }
        if (extFalseColor > 0.01) {
            float q_t = clamp(fx_luma(q_col), 0.0, 1.0);
            vec3 q_false = mix(extFalseShadow.rgb, extFalseMid.rgb,
                               smoothstep(0.0, 0.55, q_t));
            q_false = mix(q_false, extFalseHigh.rgb,
                          smoothstep(0.55, 1.0, q_t));
            q_col = mix(q_col, q_false, extFalseColor * 0.01);
        }
        q_col = mix(q_col, q_col * extTintColorIr.rgb * 1.5,
                    extTintIr * 0.01);
        float q_crush = extBlackCrush * 0.01 * 0.25;
        q_col = clamp((q_col - q_crush) / max(1.0 - q_crush, 0.1),
                      0.0, 2.0);
        float q_vig = smoothstep(0.45, 1.05, length(uv - 0.5) * 1.4142);
        q_col *= 1.0 - q_vig * extVigIr * 0.01;
        if (extGrainIr > 0.01) {
            vec2 q_cell = floor(fx_px(uv) / max(extGrainSizeIr, 0.3));
            float q_gr = fx_hash(q_cell + vec2(extSeedIr,
                                 floor(aurea.time.x * 24.0) * 11.0)) - 0.5;
            q_col += q_gr * extGrainIr * 0.01 * 0.3;
        }
    }
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)), q_src.a));
    float q_m = clamp(mixWithOriginal * 0.01, 0.0, 1.0);
    return fx_out(vec4(mix(fx_straight(q_eff).rgb,
                           fx_straight(q_src).rgb, q_m),
                       q_src.a));
}
""",
    presets=[
        ("Classic IR", dict(blackAndWhite=1, mistBrightness=70, extIrOn=True, extFoliageBoost=80, extSkyDarken=65)),
        ("Dreamy Mist", dict(mistBrightness=110, mistBlur=110, extIrOn=True, extSoftFocus=65, extHalationIr=60)),
        ("Hard IR", dict(ccContrast=55, mistBrightness=25, extIrOn=True, extBlackCrush=45, extDetailIr=60)),
        ("False Colour Aerochrome", dict(extIrOn=True, extFalseColor=90, extChannelSwap=70, extFoliageBoost=60)),
        ("Red Filter Sky", dict(blackAndWhite=1, ccContrast=35, extIrOn=True, extSkyDarken=85)),
        ("Green Filter", dict(blackAndWhite=2, mistBrightness=45)),
        ("Blue Filter", dict(blackAndWhite=3, mistBrightness=65, mattePosition=45)),
        ("Yellow Filter", dict(blackAndWhite=4, mistBrightness=50)),
        ("Orange Filter", dict(blackAndWhite=5, ccContrast=30, extIrOn=True, extTintIr=35)),
        ("Sepia IR", dict(extIrOn=True, extTintIr=70, extTintColorIr="#D9B98A", extGrainIr=45)),
        ("Night IR", dict(ccBrightness=-35, mistBrightness=90, mattePosition=35, extIrOn=True, extVigIr=55)),
        ("High Key Snow", dict(ccBrightness=35, mistBrightness=85, extIrOn=True, extExposureIr=0.8, extBlackCrush=0)),
        ("Matte View", dict(view=1, mattePosition=60, matteRange=40)),
    ]))

# ------------------------------------------------------------- Motion Blur
EFFECTS.append(dict(
    group="cx_missing", slug="motion-blur", name="BCC Motion Blur",
    category="BCC Blur", margin=384,
    summary="Optical-flow style motion blur/smear. Shader approximation: flow is estimated from local image structure, not true multi-frame optical flow.",
    match=None, match_verified=False,
    match_note="Controls follow BCC Motion Blur documentation. MatchName unverified. True optical flow needs neighbouring frames, unavailable to a shader pass.",
    source="https://borisfx.com/documentation/continuum/bcc-motion-blur/",
    params=[
        LI("sourceLayer", "Source Layer"),
        E("blurType", "Blur Type", ["Blur", "Smear"], 0),
        F("motionBlurAmt", "Motion Blur Amt", 6, -20, 40),
        F("smearFalloff", "Smear Falloff", 45, 0, 100,
          vis=vis("blurType", 1)),
        F("velocityLimit", "Velocity Limit", 300, 0, 1000),
        LI("fgMaskLayer", "FG Mask Layer"),
        E("fgMaskChannel", "FG Mask Channel",
          ["Red", "Green", "Blue", "Luma", "Alpha"], 3),
        E("fgBlurType", "FG Blur Type", ["Blur", "Smear"], 0),
        F("fgMotionBlurAmount", "FG Motion Blur Amount", 6, -20, 40),
        F("fgVelocityLimit", "FG Velocity Limit", 300, 0, 2000),
        F("blurThreshold", "Blur Threshold", 0, 0, 100),
        F("maximumDeviation", "Maximum Deviation", 255, 0, 255),
        E("applyMode", "Apply Mode", APPLY, 0),
        F("applyMix", "Apply Mix", 100, 0, 100),
        E("opticalFlowMethod", "Optical Flow Method",
          ["Simple", "Advanced"], 0),
        B("betterDownsampling", "Better Downsampling", False,
          vis=vis("opticalFlowMethod", 1)),
        E("opticalFlowResolution", "Optical Flow Resolution",
          ["Best", "Half", "Quarter", "Eighth"], 0,
          vis=vis("opticalFlowMethod", 1)),
        F("motionComplexity", "Motion Complexity", 50, 0, 100,
          vis=vis("opticalFlowMethod", 1)),
        F("imageDetail", "Image Detail", 50, 0, 100,
          vis=vis("opticalFlowMethod", 1)),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
    ] + sec("extMotionOn", "Ext Motion Section", [
        A("extDirection", "Ext Direction", 90),
        F("extDirectionAmt", "Ext Direction Amount (%)", 55, 0, 100),
        F("extShutterAngle", "Ext Shutter Angle (deg)", 180, 0, 720),
        F("extShutterPhase", "Ext Shutter Phase (deg)", 0, -360, 360),
        I("extSamples", "Ext Samples", 24, 4, 48),
        F("extEdgeProtectM", "Ext Edge Protection (%)", 35, 0, 100),
        F("extDetailKeepM", "Ext Detail Keep (%)", 30, 0, 100),
        F("extChromaticM", "Ext Chromatic Fringe (px)", 0, -30, 30),
        F("extHighlightStreak", "Ext Highlight Streak (%)", 25, 0, 200),
        F("extFlowScale", "Ext Flow Scale (%)", 100, 0, 300),
        F("extFlowSmooth", "Ext Flow Smooth (px)", 6, 0, 60),
        E("extViewM", "Ext View", ["Output", "Flow Map", "Speed Map"], 0),
        F("extSpeedBoost", "Ext Speed Boost (%)", 100, 0, 400),
        B("extReverseFlow", "Ext Reverse Flow", False),
    ]),
    core=r"""
vec2 cx_flow(vec2 q_uv, float q_smooth_px) {
    // Structure-tensor flow estimate: blur along the dominant local
    // gradient-perpendicular (edge) direction, scaled by edge strength.
    vec2 q_o = fx_uv(vec2(max(q_smooth_px, 0.5)));
    float q_c = fx_luma(fx_straight(fx_src(q_uv)).rgb);
    float q_x = fx_luma(fx_straight(fx_src(q_uv + vec2(q_o.x, 0.0))).rgb)
              - fx_luma(fx_straight(fx_src(q_uv - vec2(q_o.x, 0.0))).rgb);
    float q_y = fx_luma(fx_straight(fx_src(q_uv + vec2(0.0, q_o.y))).rgb)
              - fx_luma(fx_straight(fx_src(q_uv - vec2(0.0, q_o.y))).rgb);
    vec2 q_grad = vec2(q_x, q_y);
    float q_mag = length(q_grad);
    vec2 q_edge_dir = q_mag > 1e-5
        ? vec2(-q_grad.y, q_grad.x) / q_mag : vec2(1.0, 0.0);
    float q_strength = clamp(q_mag * 2.2, 0.0, 1.0);
    vec2 q_flow = q_edge_dir * q_strength;
    if (extMotionOn > 0.5) {
        vec2 q_manual = fx_dir(extDirection);
        q_flow = mix(q_flow, q_manual * max(q_strength, 0.35),
                     extDirectionAmt * 0.01);
        q_flow *= extFlowScale * 0.01 * extSpeedBoost * 0.01;
        if (extReverseFlow > 0.5) q_flow = -q_flow;
    }
    return q_flow;
}
vec4 cx_motion_sample(vec2 q_uv, vec2 q_flow, float q_amt, float q_type,
                      float q_falloff, int q_steps, float q_phase) {
    if (abs(q_amt) < 0.01) return fx_src(q_uv);
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / max(float(q_steps - 1), 1.0);
        float q_pos;
        if (q_type > 0.5) {
            q_pos = q_t * (1.0 - q_falloff * 0.01 * 0.7);
        } else {
            q_pos = q_t - 0.5;
        }
        q_pos += q_phase;
        vec2 q_off = fx_uv(q_flow * q_amt * 9.0 * q_pos);
        vec4 q_s = sourceLayer_connected
            ? textureLod(sourceLayer, q_uv + q_off, 0.0)
            : fx_src(q_uv + q_off);
        float q_wt = q_type > 0.5
            ? exp(-q_t * mix(0.4, 3.0, q_falloff * 0.01))
            : exp(-3.0 * q_pos * q_pos);
        q_sum += q_s * q_wt;
        q_w += q_wt;
    }
    return q_sum / max(q_w, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    float q_smooth = 3.0;
    if (opticalFlowMethod > 0.5) {
        q_smooth = mix(14.0, 2.0, imageDetail * 0.01)
                 * (betterDownsampling > 0.5 ? 0.7 : 1.0)
                 * (1.0 + opticalFlowResolution * 0.6)
                 * mix(1.3, 0.7, motionComplexity * 0.01);
    }
    if (extMotionOn > 0.5) q_smooth = max(q_smooth, extFlowSmooth);
    vec2 q_flow = cx_flow(uv, q_smooth);
    float q_speed = length(q_flow);
    float q_limit = clamp(velocityLimit / 300.0, 0.0, 3.0);
    float q_amt = motionBlurAmt * clamp(q_speed * 2.0, 0.15, 1.4)
                * clamp(q_limit, 0.0, 1.5);
    if (extMotionOn > 0.5)
        q_amt *= extShutterAngle / 180.0;
    int q_steps = extMotionOn > 0.5 ? int(clamp(extSamples, 4.0, 48.0)) : 24;
    float q_phase = extMotionOn > 0.5 ? extShutterPhase / 720.0 : 0.0;
    vec4 q_blurred;
    if (motionBlurAmt < 0.0) {
        vec4 q_b = cx_motion_sample(uv, q_flow, abs(q_amt), blurType,
                                    smearFalloff, q_steps, q_phase);
        vec4 q_src0 = fx_src(uv);
        q_blurred = fx_out(vec4(
            fx_straight(q_src0).rgb
            + (fx_straight(q_src0).rgb - fx_straight(q_b).rgb)
            * clamp(abs(motionBlurAmt) * 0.12, 0.0, 1.2), q_src0.a));
    } else {
        q_blurred = cx_motion_sample(uv, q_flow, q_amt, blurType,
                                     smearFalloff, q_steps, q_phase);
    }
    // Foreground mask region gets its own blur settings.
    if (fgMaskLayer_connected) {
        vec4 q_mask_c = textureLod(fgMaskLayer, uv, 0.0);
        int q_mc = int(floor(fgMaskChannel + 0.5));
        vec3 q_ms = fx_straight(q_mask_c).rgb;
        float q_mask = q_mc == 0 ? q_ms.r : q_mc == 1 ? q_ms.g
                     : q_mc == 2 ? q_ms.b : q_mc == 4 ? q_mask_c.a
                     : fx_luma(q_ms);
        float q_fg_amt = fgMotionBlurAmount
            * clamp(fgVelocityLimit / 300.0, 0.0, 1.5);
        vec4 q_fg = cx_motion_sample(uv, q_flow, q_fg_amt, fgBlurType,
                                     smearFalloff, q_steps, q_phase);
        q_blurred = mix(q_blurred, q_fg, clamp(q_mask, 0.0, 1.0));
    }
    vec4 q_src = fx_src(uv);
    vec3 q_col = fx_straight(q_blurred).rgb;
    vec3 q_orig = fx_straight(q_src).rgb;
    vec3 q_delta = q_col - q_orig;
    float q_thr = blurThreshold * 0.01 * 0.5;
    q_delta = sign(q_delta) * max(abs(q_delta) - q_thr, vec3(0.0));
    float q_maxdev = maximumDeviation / 255.0;
    q_col = q_orig + clamp(q_delta, -q_maxdev, q_maxdev);
    if (extMotionOn > 0.5) {
        float q_ep = clamp(cx_edge_mag(uv, 2.0) * 1.5, 0.0, 1.0)
                   * extEdgeProtectM * 0.01;
        q_col = mix(q_col, q_orig, q_ep);
        q_col = mix(q_col, q_orig, extDetailKeepM * 0.01 * 0.3);
        if (abs(extChromaticM) > 0.01) {
            vec2 q_co = fx_uv(normalize(q_flow + vec2(1e-5))
                              * extChromaticM);
            q_col.r = fx_straight(fx_src(uv + q_co)).r;
            q_col.b = fx_straight(fx_src(uv - q_co)).b;
        }
        if (extHighlightStreak > 0.01) {
            vec4 q_h = cx_motion_sample(uv, q_flow, q_amt * 1.6, 1.0,
                                        20.0, 16, q_phase);
            q_col += fx_bright(q_h, 0.55, 0.3).rgb
                   * extHighlightStreak * 0.01 * 0.6;
        }
        if (extViewM > 0.5) {
            if (extViewM < 1.5)
                return fx_out(vec4(vec3(q_flow * 0.5 + 0.5,
                                        q_speed), 1.0));
            return fx_out(vec4(vec3(clamp(q_speed, 0.0, 1.0)), 1.0));
        }
    }
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)),
                             clamp(q_blurred.a, 0.0, 1.0)));
    return cx_finish_orig(q_eff, uv, applyMode, applyMix, mixWithOriginal);
}
""",
    presets=[
        ("Subtle Film Blur", dict(motionBlurAmt=3, extMotionOn=True, extShutterAngle=180)),
        ("Strong Blur", dict(motionBlurAmt=14, velocityLimit=700, extMotionOn=True, extSamples=40)),
        ("Smear Trail", dict(blurType=1, motionBlurAmt=12, smearFalloff=25)),
        ("Long Smear", dict(blurType=1, motionBlurAmt=24, smearFalloff=8, extMotionOn=True, extHighlightStreak=70)),
        ("Sharpen Motion", dict(motionBlurAmt=-7)),
        ("Horizontal Pan", dict(motionBlurAmt=12, extMotionOn=True, extDirection=90, extDirectionAmt=95)),
        ("Vertical Drop", dict(motionBlurAmt=12, extMotionOn=True, extDirection=180, extDirectionAmt=95)),
        ("Diagonal Rush", dict(blurType=1, motionBlurAmt=16, extMotionOn=True, extDirection=135, extDirectionAmt=90, extChromaticM=5)),
        ("Advanced Flow", dict(opticalFlowMethod=1, motionComplexity=75, imageDetail=80, betterDownsampling=True, motionBlurAmt=9)),
        ("Fast Shutter", dict(motionBlurAmt=10, extMotionOn=True, extShutterAngle=45)),
        ("Slow Shutter", dict(motionBlurAmt=10, extMotionOn=True, extShutterAngle=540, extSamples=44)),
        ("Flow Map View", dict(extMotionOn=True, extViewM=1)),
        ("Speed Map View", dict(extMotionOn=True, extViewM=2)),
    ]))

# ------------------------------------------------------------- Spiral Blur
EFFECTS.append(dict(
    group="cx_missing", slug="spiral-blur", name="BCC Spiral Blur",
    category="BCC Blur", margin=384,
    summary="Blur/smear spiralling toward the centre with spin and zoom amounts.",
    match=None, match_verified=False,
    match_note="Controls follow BCC Spiral Blur documentation. MatchName unverified.",
    source="https://ls--borisfx.netlify.app/documentation/continuum/bcc-spiral-blur/",
    params=[
        E("compareMode", "Compare Mode", COMPARE, 0),
        F("wipeSlide", "Wipe/Slide", 50, 0, 100, vis=vis("compareMode", 2)),
        F("rightOffset", "Right Offset", 0, -100, 100, vis=vis("compareMode", 1)),
        E("blurType", "Blur Type", ["Blur", "Smear"], 0),
        P("center", "Center"),
        A("spinAngle", "Spin Angle", 12),
        F("zoomAmount", "Zoom Amount", 25, -200, 200),
        F("smearFalloff", "Smear Falloff", 45, 0, 100,
          vis=vis("blurType", 1)),
        F("blurThreshold", "Blur Threshold", 0, 0, 100),
        F("maximumDeviation", "Maximum Deviation", 255, 0, 255),
        E("applyMode", "Apply Mode", APPLY, 0),
        F("applyMix", "Apply Mix", 100, 0, 100),
        F("mixWithOriginal", "Mix with Original", 0, 0, 100),
    ] + sec("extSpiralOn", "Ext Spiral Section", [
        I("extSamplesS", "Ext Samples", 28, 6, 48),
        F("extInnerRadius", "Ext Inner Radius (%)", 0, 0, 100),
        F("extOuterRadius", "Ext Outer Radius (%)", 100, 5, 200),
        F("extRadiusFeather", "Ext Radius Feather (%)", 35, 0, 100),
        F("extRadialBias", "Ext Radial Bias (%)", 50, 0, 100),
        F("extChromaticS", "Ext Chromatic Fringe (px)", 0, -30, 30),
        F("extEdgeProtectS", "Ext Edge Protection (%)", 30, 0, 100),
        F("extDetailKeepS", "Ext Detail Keep (%)", 30, 0, 100),
        F("extHighlightStreakS", "Ext Highlight Streak (%)", 20, 0, 200),
        F("extRotationSpeedS", "Ext Rotation Speed (deg/s)", 0, -90, 90),
        F("extPulseAmtS", "Ext Pulse Amount (%)", 0, 0, 100),
        F("extPulseSpeedS", "Ext Pulse Speed (Hz)", 0.6, 0, 8),
        E("extEdgeModeS", "Ext Edge Mode", EDGE, 1),
        F("extTwistCurve", "Ext Twist Curve (%)", 50, 0, 100),
        F("extZoomCurve", "Ext Zoom Curve (%)", 50, 0, 100),
    ]),
    core=r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_rel = uv - center;
    float q_dist = length(q_rel) * 1.4142;
    float q_mask = 1.0;
    if (extSpiralOn > 0.5) {
        float q_in = extInnerRadius * 0.01;
        float q_out_r = extOuterRadius * 0.01;
        float q_fe = max(extRadiusFeather * 0.01, 0.01);
        q_mask = smoothstep(q_in - q_fe, q_in + q_fe, q_dist)
               * (1.0 - smoothstep(q_out_r - q_fe, q_out_r + q_fe,
                                   q_dist));
        q_mask *= mix(1.0, clamp(q_dist, 0.0, 1.2),
                      extRadialBias * 0.01);
    }
    float q_spin = spinAngle;
    float q_zoom = zoomAmount * 0.01;
    if (extSpiralOn > 0.5) {
        q_spin += radians(extRotationSpeedS) * aurea.time.x;
        float q_pulse = 1.0 + sin(aurea.time.x * extPulseSpeedS
                                  * 6.2831853)
                      * extPulseAmtS * 0.01 * 0.6;
        q_spin *= q_pulse;
        q_zoom *= q_pulse;
    }
    int q_steps = extSpiralOn > 0.5 ? int(clamp(extSamplesS, 6.0, 48.0))
                                    : 28;
    vec4 q_sum = vec4(0.0); float q_w = 0.0;
    for (int q_i = 0; q_i < 48; ++q_i) {
        if (q_i >= q_steps) break;
        float q_t = float(q_i) / max(float(q_steps - 1), 1.0);
        float q_pos = blurType > 0.5 ? q_t : q_t - 0.5;
        float q_twist_t = extSpiralOn > 0.5
            ? pow(abs(q_pos) * 2.0, mix(0.4, 2.4, extTwistCurve * 0.01))
              * sign(q_pos) * 0.5
            : q_pos;
        float q_zoom_t = extSpiralOn > 0.5
            ? pow(abs(q_pos) * 2.0, mix(0.4, 2.4, extZoomCurve * 0.01))
              * sign(q_pos) * 0.5
            : q_pos;
        float q_ang = q_spin * q_twist_t * q_mask;
        float q_scale = 1.0 + q_zoom * q_zoom_t * q_mask;
        vec2 q_suv = center + fx_rot(q_rel, -q_ang) / max(q_scale, 0.1);
        if (extSpiralOn > 0.5) q_suv = cx_edge_uv(q_suv, extEdgeModeS);
        float q_wt = blurType > 0.5
            ? exp(-q_t * mix(0.4, 3.0, smearFalloff * 0.01))
            : exp(-3.0 * q_pos * q_pos);
        q_sum += fx_src(q_suv) * q_wt;
        q_w += q_wt;
    }
    vec4 q_blurred = q_sum / max(q_w, 1e-5);
    vec4 q_src = fx_src(uv);
    vec3 q_col = fx_straight(q_blurred).rgb;
    vec3 q_orig = fx_straight(q_src).rgb;
    vec3 q_delta = q_col - q_orig;
    float q_thr = blurThreshold * 0.01 * 0.5;
    q_delta = sign(q_delta) * max(abs(q_delta) - q_thr, vec3(0.0));
    float q_maxdev = maximumDeviation / 255.0;
    q_col = q_orig + clamp(q_delta, -q_maxdev, q_maxdev);
    if (extSpiralOn > 0.5) {
        float q_ep = clamp(cx_edge_mag(uv, 2.0) * 1.5, 0.0, 1.0)
                   * extEdgeProtectS * 0.01;
        q_col = mix(q_col, q_orig, q_ep);
        q_col = mix(q_col, q_orig, extDetailKeepS * 0.01 * 0.3);
        if (abs(extChromaticS) > 0.01) {
            vec2 q_tangent = normalize(vec2(-q_rel.y, q_rel.x)
                                       + vec2(1e-5));
            vec2 q_co = fx_uv(q_tangent * extChromaticS);
            q_col.r = fx_straight(fx_src(uv + q_co)).r;
            q_col.b = fx_straight(fx_src(uv - q_co)).b;
        }
        if (extHighlightStreakS > 0.01)
            q_col += fx_bright(q_blurred, 0.55, 0.3).rgb
                   * extHighlightStreakS * 0.01 * 0.5;
    }
    vec4 q_eff = fx_out(vec4(max(q_col, vec3(0.0)),
                             clamp(q_blurred.a, 0.0, 1.0)));
    vec4 q_out = cx_finish_orig(q_eff, uv, applyMode, applyMix,
                                mixWithOriginal);
    return cx_compare(q_out, uv, compareMode, wipeSlide, rightOffset);
}
""",
    presets=[
        ("Gentle Spiral", dict(spinAngle=6, zoomAmount=12)),
        ("Strong Spiral", dict(spinAngle=28, zoomAmount=55, extSpiralOn=True, extSamplesS=44)),
        ("Smear Spiral", dict(blurType=1, spinAngle=20, zoomAmount=40, smearFalloff=25)),
        ("Zoom Only", dict(spinAngle=0, zoomAmount=70)),
        ("Spin Only", dict(spinAngle=32, zoomAmount=0)),
        ("Reverse Spiral", dict(spinAngle=-22, zoomAmount=-35)),
        ("Tunnel", dict(blurType=1, spinAngle=14, zoomAmount=95, smearFalloff=12, extSpiralOn=True, extHighlightStreakS=70)),
        ("Protected Centre", dict(spinAngle=24, zoomAmount=45, extSpiralOn=True, extInnerRadius=32, extRadiusFeather=45)),
        ("Edge Spiral", dict(spinAngle=26, zoomAmount=35, extSpiralOn=True, extInnerRadius=45, extOuterRadius=105)),
        ("Chromatic Spiral", dict(spinAngle=18, zoomAmount=35, extSpiralOn=True, extChromaticS=8)),
        ("Rotating Spiral", dict(spinAngle=16, zoomAmount=30, extSpiralOn=True, extRotationSpeedS=14)),
        ("Pulsing Spiral", dict(spinAngle=18, zoomAmount=40, extSpiralOn=True, extPulseAmtS=75, extPulseSpeedS=1.1)),
        ("Off Centre", dict(center=[0.32, 0.38], spinAngle=22, zoomAmount=45)),
    ]))


# ------------------------------------------------------------------- writer
RESERVED = set("""attribute const uniform varying buffer shared coherent volatile
restrict readonly writeonly atomic_uint layout centroid flat smooth
noperspective patch sample break continue do for while switch case default
if else subroutine in out inout float double int void bool true false
invariant precise discard return lowp mediump highp precision struct uint
vec2 vec3 vec4 ivec2 ivec3 ivec4 uvec2 uvec3 uvec4 bvec2 bvec3 bvec4 dvec2
dvec3 dvec4 mat2 mat3 mat4 sampler2D sampler3D samplerCube texture texture2D
textureLod textureSize texelFetch radians degrees sin cos tan asin acos atan
pow exp log exp2 log2 sqrt inversesqrt abs sign floor trunc round ceil fract
mod min max clamp mix step smoothstep isnan isinf length distance dot cross
normalize reflect refract transpose determinant inverse lessThan greaterThan
equal notEqual any all not dFdx dFdy fwidth main uv source time""".split())


def unit_of(p):
    m = re.search(r"\(([^)]+)\)\s*$", p["label"])
    if m:
        return m.group(1)
    if p["type"] == "angle":
        return "deg"
    return None


def build(eff):
    params = [dict(p) for p in eff["params"]] + final_params()
    # Presets: Default (all defaults) + 13 named, toggles auto-injected.
    by_id = {p["id"]: p for p in params}
    defaults = {p["id"]: p["default"] for p in params
                if p["type"] not in ("curve", "gradient", "layerImage")
                and "default" in p}
    presets = [{"id": "default", "name": "Default", "set": dict(defaults)}]
    for name, values in eff["presets"]:
        s = dict(values)
        for pid in list(s):
            p = by_id[pid]
            vis_if = p.get("visible_if")
            if vis_if and vis_if["param"] not in s:
                s[vis_if["param"]] = vis_if["equals"]
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        presets.append({"id": slug, "name": name, "set": s})
    assert len(presets) == 14, (eff["slug"], len(presets))
    # --- asserts -----------------------------------------------------------
    assert 80 <= len(params) <= 160, (eff["slug"], len(params))
    ids = [p["id"] for p in params]
    assert len(set(ids)) == len(ids), eff["slug"]
    # Originals complete first: no extension before the last original.
    orig_flags = [p["_orig"] for p in params]
    first_ext = orig_flags.index(False)
    assert all(orig_flags[:first_ext]) and not any(orig_flags[first_ext:]), \
        eff["slug"]
    core = eff["core"]
    bodies = core + FINAL_PASS
    for p in params:
        assert len(p["label"]) <= 48, p
        assert len(p["id"]) <= 32 and "__" not in p["id"], p
        assert p["id"] not in RESERVED, p
        assert not p["id"].startswith(("gl_", "aurea")), p
        assert re.search(rf"\b{re.escape(p['id'])}\b", bodies), \
            (eff["slug"], "unused param", p["id"])
        if p["type"] in ("float", "int", "angle"):
            assert p["min"] <= p["default"] <= p["max"], p
        if p["type"] == "enum":
            assert 0 <= p["default"] < len(p["options"]), p
        vis_if = p.get("visible_if")
        if vis_if:
            assert vis_if["param"] in by_id, (eff["slug"], p["id"])
    for pr in presets:
        assert pr["set"], (eff["slug"], pr["name"])
        for key, val in pr["set"].items():
            assert key in by_id, (eff["slug"], pr["name"], key)
            p = by_id[key]
            if p["type"] in ("float", "int", "angle"):
                assert p["min"] <= val <= p["max"], (eff["slug"], key, val)
            elif p["type"] == "enum":
                assert 0 <= val < len(p["options"]), (eff["slug"], key, val)
            elif p["type"] == "color":
                assert re.fullmatch(r"#[0-9A-Fa-f]{6}", val), (eff["slug"], key)
            elif p["type"] == "point":
                assert isinstance(val, list) and len(val) == 2, (eff["slug"], key)
            elif p["type"] == "bool":
                assert isinstance(val, bool), (eff["slug"], key, val)
    assert len(eff["category"]) <= 32, eff["slug"]
    en = (f"{eff['summary']} Independent counterpart of the Boris FX "
          f"Continuum filter \"{eff['name']}\" for AUREA, written from "
          f"scratch. Not affiliated with or endorsed by Boris FX.")
    pt = (f"{eff['summary']} Equivalente independente do filtro "
          f"\"{eff['name']}\" do Boris FX Continuum para o AUREA, escrito "
          f"do zero. Sem vinculo com a Boris FX.")
    assert len(en) <= 512 and len(pt) <= 512, (eff["slug"], len(en), len(pt))
    manifest_params = []
    for p in params:
        q = {k: v for k, v in p.items() if not k.startswith("_")}
        manifest_params.append(q)
    manifest = {
        "aureaPlugin": 3.1,
        "id": f"community.borisfx-continuum.{eff['slug']}",
        "version": VERSION,
        "author": "aurea-plugins (independent implementation)",
        "name": {"en": eff["name"], "pt-BR": eff["name"]},
        "description": {"en": en, "pt-BR": pt},
        "category": eff["category"],
        "kind": "shader",
        "params": manifest_params,
        "presets": presets,
        "passes": [
            {"shader": "pass1.frag", "target": "fxa"},
            {"shader": "pass2.frag", "inputs": {"fxa": "fxa"}},
        ],
        "margin": eff["margin"],
    }
    header = (f"// {eff['name']} - {{shader}}\n"
              "// Generated by tools/batches/cx_v3_g5.py; "
              "edit that generator, not this file.\n")
    pass1 = (header.format(shader="pass1.frag") + SHARED.rstrip() + "\n"
             + CX_COMMON.strip() + "\n" + core.strip() + "\n")
    pass2 = (header.format(shader="pass2.frag") + SHARED.rstrip() + "\n"
             + CX_COMMON.strip() + "\n" + FINAL_PASS.strip() + "\n")
    mapping = {
        "pluginId": manifest["id"],
        "slug": eff["slug"],
        "name": eff["name"],
        "aeMatchName": eff["match"],
        "aeMatchNameVerified": eff["match_verified"],
        "aeMatchNameNote": eff["match_note"],
        "originalControlsSource": eff["source"],
        "originalParamCount": sum(1 for p in params if p["_orig"]),
        "extensionParamCount": sum(1 for p in params if not p["_orig"]),
        "params": [
            {"id": p["id"],
             "aeMatchName": None,
             "aeLabel": p["label"] if p["_orig"] else None,
             "unit": unit_of(p),
             "scale": 1,
             "original": p["_orig"],
             "verified": False}
            for p in params
        ],
    }
    return manifest, pass1, pass2, mapping


def main():
    wanted = set(sys.argv[1:])
    mappings = []
    for eff in EFFECTS:
        if wanted and eff["slug"] not in wanted:
            continue
        manifest, pass1, pass2, mapping = build(eff)
        folder = ROOT / "claude-src" / eff["group"] / eff["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        # Remove stale extra passes from previous versions (e.g. pass3).
        for stale in folder.glob("pass*.frag"):
            if stale.name not in ("pass1.frag", "pass2.frag"):
                stale.unlink()
        (folder / "plugin.json").write_text(
            json.dumps(manifest, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
        (folder / "pass1.frag").write_text(pass1, encoding="utf-8")
        (folder / "pass2.frag").write_text(pass2, encoding="utf-8")
        mappings.append(mapping)
        print(f"{eff['group']}/{eff['slug']}: "
              f"{len(manifest['params'])} params "
              f"({mapping['originalParamCount']} original + "
              f"{mapping['extensionParamCount']} ext), "
              f"{len(manifest['presets'])} presets, 2 passes, "
              f"v{VERSION}")
    if not wanted:
        out = ROOT / "docs" / "aep" / "continuum_g5.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        doc = {
            "bundle": "Boris FX Continuum group 5 (V3 pass)",
            "generatedBy": "tools/batches/cx_v3_g5.py",
            "notes": [
                "Original controls first, exact documented labels/order; "
                "extensions follow and are labelled Ext.",
                "AE matchNames: only legacy candidates for Charcoal Sketch "
                "and Gaussian Blur were found (aenhancers CS5 list); all "
                "matchNames and param matchNames are UNVERIFIED and need a "
                "sample AEP / AE scripting dump to confirm.",
                "Common Continuum host systems (Mocha, PixelChooser "
                "spline/ML mattes, Beat Reactor, FX Editor) are not shader "
                "params and are not recreated; simplified mask/compare "
                "extensions are provided instead.",
                "Film Dissolve: no documented BCC Film Dissolve found; "
                "control set follows BCC+ Film Glow Dissolve. Grunge, "
                "Light Wrap and Prism follow their BCC+ documentation "
                "while keeping the existing plugin names.",
                "Motion Blur: true optical flow needs neighbouring "
                "frames; the shader estimates flow from local structure.",
            ],
            "plugins": mappings,
        }
        out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n",
                       encoding="utf-8")
        print(f"mapping: {out.relative_to(ROOT)} "
              f"({len(mappings)} plugins)")


if __name__ == "__main__":
    main()
