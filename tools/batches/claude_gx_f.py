#!/usr/bin/env python3
"""Generator: Red Giant Universe transitions rebuild (group F, 16 effects).

Independent from-scratch AUREA counterparts. Research:
docs/research/claude_gx_f.md. Run from repo root:
    python3 tools/batches/claude_gx_f.py
Writes claude-src/gx_all/<slug>/ in place via claude_gx_common.emit().
Transition design: Mix (%) + Transition B first (original Universe order),
original direction/mode/feather controls next, effect-specific core, shared
peak-grade tail, FINISH last. Unconnected B clip reveals Background choice.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from claude_gx_common import (  # noqa: E402
    F, I, B, E, C, P, A, L, FINISH, BLEND_OPTS, EDGE_OPTS, QUALITY_OPTS, emit)

CAT = "Universe Transitions"
VENDOR = "Red Giant Universe"
EASE_OPTS = ["Linear Tween", "Ease In Quad", "Ease Out Quad",
             "Ease In Out Quad", "Ease In Out Cubic", "Overshoot"]
MB_OPTS = ["Off", "Low", "Medium", "High"]
ES_OPTS = ["None", "Low", "Medium", "High"]
BG_OPTS = ["Transparent", "Black", "White", "Background Color"]
VIEW_OPTS = ["Result", "Progress Mask", "Incoming Only", "Outgoing Only"]
NEED_B = ("Connect Transition B for clip-to-clip; unconnected reveals "
          "the chosen background.")


def _apply(params, overrides):
    for p in params:
        if p["id"] in overrides:
            p["default"] = overrides[p["id"]]
    return params


def head(over=None):
    """Shared transition head: progress, B layer, background, easing."""
    return _apply([
        F("progress", "Mix (%)", 50, 0, 100),
        L("toLayer", "Transition B"),
        E("background", "Background (No B Clip)", BG_OPTS, 1),
        C("bgColor", "Background Color", "#101018"),
        F("bgAlpha", "Background Opacity (%)", 100, 0, 100),
        E("animCurve", "Animation", EASE_OPTS, 3),
        F("easeAmount", "Easing Amount (%)", 100, 0, 100),
        B("reverseTrans", "Reverse Transition", False),
        F("dissolveStart", "Dissolve Start (%)", 0, 0, 100),
        F("dissolveEnd", "Dissolve End (%)", 100, 0, 100),
        B("holdAB", "Hold A/B Frames", True),
        E("motionBlurMode", "Motion Blur", MB_OPTS, 0),
        F("motionBlurShutter", "Motion Blur Shutter (deg)", 180, 0, 720),
        E("edgeSmoothing", "Edge Smoothing", ES_OPTS, 0),
        B("unmult", "Unmult", False),
    ], over or {})


def tail(over=None):
    """Shared peak-grade tail (before FINISH): grade at transition peak."""
    return _apply([
        F("peakCurve", "Peak Curve (Envelope)", 1.0, 0.3, 4),
        F("peakExposure", "Peak Exposure (stops)", 0, -2, 4),
        F("peakContrast", "Peak Contrast (%)", 0, -100, 100),
        F("peakSaturation", "Peak Saturation (%)", 100, 0, 300),
        F("peakWarmth", "Peak Warmth", 0, -100, 100),
        C("peakTintColor", "Peak Tint Color", "#FFD9A0"),
        F("peakTintAmount", "Peak Tint Amount (%)", 0, 0, 100),
        F("peakVignette", "Peak Vignette (%)", 0, 0, 100),
        F("peakGrain", "Peak Grain (%)", 0, 0, 100),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 0),
        E("quality", "Quality", QUALITY_OPTS, 2),
        I("seed", "Random Seed", 7, 0, 999),
        E("viewMode", "View", VIEW_OPTS, 0),
    ], over or {})



# V3: missing original controls (Warp channel distortions / VHS Color
# Controls / Exposure-Blur exposure / Blinds lights etc.) plus clearly
# labelled finishing extensions where the original set was already complete
# (Clock/Shape/Glitch/Mosaic). Shared slot ids, per-effect AE labels,
# wired once in tr_done() below. Defaults neutral: promo look unchanged.
def _v3(slug):
    table = {
      "blur-dissolve": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Contrast","Contrast (%)",100,0,300),
        ("v3Chroma","Chromatic Aberration (px)",0,-80,80),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100)],
      "clock-wipe": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Contrast","Contrast (%)",100,0,300),
        ("v3Hue","Hue Shift (deg)",0,-180,180),("v3Vig","Vignette (%)",0,0,100),
        ("v3Grain","Grain (%)",0,0,100)],
      "flash-dissolve": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Contrast","Contrast (%)",100,0,300),
        ("v3Chroma","Chromatic Aberration (px)",0,-80,80),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100)],
      "glitch-transition": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Contrast","Contrast (%)",100,0,300),("v3Hue","Hue Shift (deg)",0,-180,180),
        ("v3Soft","Compression Softness (%)",0,0,100),("v3Vig","Vignette (%)",0,0,100),
        ("v3Grain","Grain (%)",0,0,100)],
      "glow-dissolve": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Contrast","Contrast (%)",100,0,300),("v3Hue","Hue Shift (deg)",0,-180,180),
        ("v3Chroma","Chromatic Aberration (px)",0,-80,80),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100)],
      "lens-transition": [("v3Chroma","Red Distortion (px)",0,-120,120),
        ("v3ChromaB","Blue Distortion (px)",0,-120,120),
        ("v3Soft","Slide Blur (%)",0,0,100),("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Vig","Vignette (%)",0,0,100)],
      "light-leaks-transition": [("v3Exposure","Brightness (stops)",0,-3,3),
        ("v3Contrast","Contrast (%)",100,0,300),
        ("v3Chroma","Chromatic Aberration (px)",0,-80,80),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100),
        ("v3Soft","Leak Softness (%)",0,0,100)],
      "mosaic-transition": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Contrast","Contrast (%)",100,0,300),("v3Hue","Hue Shift (deg)",0,-180,180),
        ("v3Chroma","Chromatic Aberration (px)",0,-80,80),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100)],
      "prism-transition": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Contrast","Contrast (%)",100,0,300),("v3Soft","Prism Softness (%)",0,0,100),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100),
        ("v3Hue","Hue Shift (deg)",0,-180,180)],
      "ripple-transition": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Contrast","Contrast (%)",100,0,300),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100),
        ("v3Hue","Hue Shift (deg)",0,-180,180)],
      "shape-wipe": [("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Contrast","Contrast (%)",100,0,300),
        ("v3Hue","Hue Shift (deg)",0,-180,180),("v3Vig","Vignette (%)",0,0,100),
        ("v3Grain","Grain (%)",0,0,100)],
      "spin-transition": [("v3Chroma","Red Distortion (px)",0,-120,120),
        ("v3ChromaB","Blue Distortion (px)",0,-120,120),
        ("v3Soft","Slide Blur (%)",0,0,100),("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Vig","Vignette (%)",0,0,100)],
      "stripe-wipe": [("v3Exposure","Light Exposure (stops)",0,-3,3),
        ("v3Sat","Saturation (%)",100,0,300),("v3Contrast","Contrast (%)",100,0,300),
        ("v3Chroma","Chromatic Aberration (px)",0,-80,80),
        ("v3Grain","Grain (%)",0,0,100),("v3Hue","Hue Shift (deg)",0,-180,180)],
      "swish-pan": [("v3Contrast","Contrast (%)",100,0,300),
        ("v3Sat","Saturation (%)",100,0,300),("v3Hue","Hue Shift (deg)",0,-180,180),
        ("v3Vig","Vignette (%)",0,0,100),("v3Grain","Grain (%)",0,0,100),
        ("v3Soft","Pan Softness (%)",0,0,100)],
      "vhs-transition": [("v3Sat","Color Controls: Saturation (%)",100,0,300),
        ("v3Exposure","Color Controls: Brightness (stops)",0,-3,3),
        ("v3Contrast","Color Controls: Contrast (%)",100,0,300),
        ("v3Hue","Color Controls: Hue (deg)",0,-180,180),
        ("v3Vig","Vignette (%)",0,0,100),("v3Soft","Tape Softness (%)",0,0,100)],
      "zoom-transition": [("v3Chroma","Red Distortion (px)",0,-120,120),
        ("v3ChromaB","Blue Distortion (px)",0,-120,120),
        ("v3Soft","Slide Blur (%)",0,0,100),("v3Exposure","Exposure (stops)",0,-3,3),
        ("v3Contrast","Contrast (%)",100,0,300),("v3Grain","Grain (%)",0,0,100)],
    }
    listed = {i: (lab, d, lo, hi) for (i, lab, d, lo, hi) in table[slug]}
    rest = [("v3Soft","Extension: Softness (%)",0,0,100),
            ("v3Chroma","Extension: Chroma (px)",0,-80,80),
            ("v3ChromaB","Extension: Chroma B (px)",0,-80,80),
            ("v3Exposure","Extension: Exposure (stops)",0,-3,3),
            ("v3Sat","Extension: Saturation (%)",100,0,300),
            ("v3Contrast","Extension: Contrast (%)",100,0,300),
            ("v3Hue","Extension: Hue (deg)",0,-180,180),
            ("v3Vig","Extension: Vignette (%)",0,0,100),
            ("v3Grain","Extension: Grain (%)",0,0,100)]
    out = [F(i, lab, d, lo, hi) for (i, lab, d, lo, hi) in table[slug]]
    out += [F(i, lab, d, lo, hi) for (i, lab, d, lo, hi) in rest
            if i not in listed]
    return out


def params(specific, head_over=None, tail_over=None, v3=None):
    return (head(head_over) + specific + (_v3(v3) if v3 else [])
            + tail(tail_over) + FINISH)


# Shared transition GLSL (own maths). Straight-alpha clip sampling, eased
# progress, peak envelope, background fallback, peak grade + gx_finish.
TR = r"""
float tr_ease(float q_t) {
    int q_m = int(floor(animCurve + 0.5));
    float q_e = q_t;
    if (q_m == 1) q_e = q_t * q_t;
    else if (q_m == 2) q_e = 1.0 - (1.0 - q_t) * (1.0 - q_t);
    else if (q_m == 3) q_e = q_t * q_t * (3.0 - 2.0 * q_t);
    else if (q_m == 4) q_e = q_t * q_t * q_t * (q_t * (q_t * 6.0 - 15.0) + 10.0);
    else if (q_m == 5) {
        float q_u = q_t - 1.0;
        q_e = 1.0 + 2.7 * q_u * q_u * q_u + 1.7 * q_u * q_u;
    }
    return mix(q_t, q_e, clamp(easeAmount * 0.01, 0.0, 1.0));
}
float tr_t() {
    float q_t = clamp(progress * 0.01, 0.0, 1.0);
    if (reverseTrans > 0.5) q_t = 1.0 - q_t;
    float q_e = clamp(tr_ease(q_t), 0.0, 1.0);
    if (holdAB > 0.5) {
        if (q_t <= 0.001) q_e = 0.0;
        else if (q_t >= 0.999) q_e = 1.0;
    }
    return q_e;
}
float tr_peak(float q_t) {
    return pow(max(sin(3.14159265 * clamp(q_t, 0.0, 1.0)), 0.0),
               max(peakCurve, 0.05));
}
float tr_diss(float q_t) {
    float q_a = dissolveStart * 0.01;
    float q_b = max(dissolveEnd * 0.01, q_a + 0.001);
    return smoothstep(q_a, q_b, q_t);
}
float tr_aspect() { return aurea.region.z / max(aurea.region.w, 1.0); }
vec4 tr_bg() {
    int q_m = int(floor(background + 0.5));
    float q_a = clamp(bgAlpha * 0.01, 0.0, 1.0);
    if (q_m == 0) return vec4(0.0);
    if (q_m == 1) return vec4(vec3(0.0), q_a);
    if (q_m == 2) return vec4(vec3(1.0), q_a);
    return vec4(max(bgColor.rgb, vec3(0.0)), q_a);
}
vec4 tr_from(vec2 q_uv) {
    return fx_straight(fx_src(gx_edge_uv(q_uv, edgeMode)));
}
vec4 tr_to(vec2 q_uv) {
    if (!toLayer_connected) return tr_bg();
    return fx_straight(textureLod(toLayer, gx_edge_uv(q_uv, edgeMode), 0.0));
}
vec4 tr_mix(vec4 q_a, vec4 q_b, float q_m) {
    vec4 q_pa = vec4(q_a.rgb * q_a.a, q_a.a);
    vec4 q_pb = vec4(q_b.rgb * q_b.a, q_b.a);
    return fx_straight(mix(q_pa, q_pb, clamp(q_m, 0.0, 1.0)));
}
vec4 tr_clip(vec2 q_uv, float q_m) {
    return tr_mix(tr_from(q_uv), tr_to(q_uv), q_m);
}
int tr_taps() { return gx_taps(quality); }
vec4 tr_done(vec4 q_res, vec2 q_uv, float q_peak, float q_mask) {
    vec3 q_c = max(q_res.rgb, vec3(0.0));
    float q_a = clamp(q_res.a, 0.0, 1.0);
    q_c *= exp2(peakExposure * q_peak);
    q_c = gx_contrast(q_c, peakContrast * 0.01 * q_peak);
    q_c = gx_sat(q_c, mix(1.0, peakSaturation * 0.01, q_peak));
    q_c *= vec3(1.0 + peakWarmth * 0.002 * q_peak, 1.0,
                1.0 - peakWarmth * 0.002 * q_peak);
    float q_tint = peakTintAmount * 0.01 * q_peak;
    if (q_tint > 0.001) {
        vec3 q_tc = max(peakTintColor.rgb, vec3(0.0));
        float q_tl = max(fx_luma(q_tc), 0.001);
        q_c = mix(q_c, q_c * (q_tc / q_tl) * 0.55, clamp(q_tint, 0.0, 1.0));
    }
    if (peakVignette > 0.1) {
        vec2 q_d = (q_uv - 0.5) * vec2(tr_aspect(), 1.0);
        float q_v = smoothstep(1.0, 0.3, length(q_d) * 1.3);
        q_c *= mix(1.0, q_v, peakVignette * 0.01 * q_peak);
    }
    if (peakGrain > 0.1) {
        float q_g = fx_hash(floor(fx_px(q_uv)) + float(seed) * 19.7
                            + floor(aurea.time.y) * 0.61) - 0.5;
        q_c = max(q_c + q_g * peakGrain * 0.005 * q_peak, vec3(0.0));
    }
    // V3 originals/extensions (neutral defaults) + Motion Blur /
    // Edge Smoothing / Unmult. Blur taps only when enabled (perf).
    q_c *= exp2(v3Exposure * q_peak);
    q_c = gx_contrast(q_c, (v3Contrast - 100.0) * 0.01 * q_peak);
    q_c = gx_sat(q_c, mix(1.0, v3Sat * 0.01, q_peak));
    q_c = gx_hue(q_c, v3Hue * q_peak);
    float q_mb = motionBlurMode * 0.34
                 * clamp(motionBlurShutter / 360.0, 0.0, 2.0) * q_peak;
    float q_soft_amt = clamp(v3Soft * 0.01, 0.0, 1.0) * q_peak
                       + edgeSmoothing * 0.08;
    if (q_mb > 0.01 || q_soft_amt > 0.01) {
        vec4 q_bl = fx_straight(fx_blur_src(q_uv,
                              6.0 + 30.0 * max(q_mb, q_soft_amt), 16));
        float q_mixb = clamp(max(q_mb, q_soft_amt), 0.0, 1.0);
        q_c = mix(q_c, q_bl.rgb, q_mixb * 0.65);
        q_a = clamp(mix(q_a, q_bl.a, q_mixb * 0.5), 0.0, 1.0);
    }
    if ((abs(v3Chroma) > 0.05 || abs(v3ChromaB) > 0.05) && q_peak > 0.01) {
        vec4 q_r = tr_from(q_uv + fx_uv(vec2(v3Chroma * q_peak, 0.0)));
        vec4 q_b = tr_from(q_uv + fx_uv(vec2(v3ChromaB * q_peak, 0.0)));
        q_c.r = mix(q_c.r, q_r.r, clamp(abs(v3Chroma) * 0.02, 0.0, 0.85)
                    * q_peak);
        q_c.b = mix(q_c.b, q_b.b, clamp(abs(v3ChromaB) * 0.02, 0.0, 0.85)
                    * q_peak);
    }
    if (v3Vig > 0.1) {
        vec2 q_d2 = (q_uv - 0.5) * vec2(tr_aspect(), 1.0);
        float q_v2 = smoothstep(1.0, 0.3, length(q_d2) * 1.3);
        q_c *= mix(1.0, q_v2, v3Vig * 0.01 * q_peak);
    }
    if (v3Grain > 0.1) {
        float q_g2 = fx_hash(floor(fx_px(q_uv)) + float(seed) * 31.7
                             + floor(aurea.time.y) * 0.83) - 0.5;
        q_c = max(q_c + q_g2 * v3Grain * 0.005 * q_peak, vec3(0.0));
    }
    if (unmult > 0.5) {
        float q_l2 = clamp(fx_luma(q_c), 0.0, 1.0);
        q_a = clamp(max(q_a, q_l2), 0.0, 1.0);
        q_c = q_c / max(q_a, 0.001) * clamp(q_a, 0.0, 1.0);
    }
    vec4 q_out = vec4(max(q_c, vec3(0.0)), clamp(q_a, 0.0, 1.0));
    int q_vm = int(floor(viewMode + 0.5));
    if (q_vm == 1) q_out = vec4(vec3(clamp(q_mask, 0.0, 1.0)), 1.0);
    else if (q_vm == 2) q_out = tr_to(q_uv);
    else if (q_vm == 3) q_out = tr_from(q_uv);
    return fx_out(gx_finish(q_out, tr_from(q_uv), q_uv));
}
"""


def one(body):
    return [{"body": TR + body}]


def two(pass1, final):
    return [{"body": TR + pass1, "scale": 0.5},
            {"body": TR + final, "inputs": ["fxa"]}]


def pr(*items):
    assert len(items) == 13, len(items)
    return [(n, d) for n, d in items]


# ---------------------------------------------------------------- blur dissolve
def blur_dissolve():
    spec = [
        F("blurAmount", "Blur Amount (px)", 90, 0, 300),
        E("bokehShape", "Bokeh Shape", ["Round", "Hexagon", "Square",
                                        "Anamorphic", "Triangle"], 0),
        F("bokehRatio", "Bokeh Ratio", 1.0, 0.25, 4),
        A("blurAngle", "Blur Angle", 0),
        F("highlightBoost", "Highlight Boost (%)", 160, 0, 600),
        F("highlightThresh", "Highlight Threshold (%)", 55, 0, 100),
        F("highlightSoft", "Highlight Softness (%)", 35, 0, 100),
        F("blurGamma", "Blur Gamma", 1.4, 0.3, 4),
        B("focusPull", "Focus Pull (A Out, B In)", True),
        F("blurScaleA", "Outgoing Blur Scale (%)", 100, 0, 300),
        F("blurScaleB", "Incoming Blur Scale (%)", 100, 0, 300),
        F("chromaAmount", "Chromatic Fringe (px)", 6, 0, 60),
        P("focusCenter", "Focus Center", [0.5, 0.5]),
        F("centerSharp", "Center Sharpness (%)", 0, 0, 100),
        F("centerRadius", "Center Sharp Radius (%)", 45, 1, 100),
        F("dissolveSoft", "Dissolve Softness (%)", 30, 0, 100),
        F("bloomAmount", "Bloom Amount (%)", 60, 0, 300),
        F("bloomRadius", "Bloom Radius (px)", 60, 0, 300),
        C("bloomTint", "Bloom Tint", "#FFE6C4"),
        F("blurEnvelope", "Blur Envelope (%)", 100, 0, 200),
        F("sharpReturn", "Sharp Return (%)", 100, 0, 100),
    ]
    p1 = r"""
vec4 bd_blur(vec2 q_uv, float q_radius, float q_which) {
    int q_taps = 24;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_ca = cos(blurAngle); float q_sa = sin(blurAngle);
    int q_shape = int(floor(bokehShape + 0.5));
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323;
        float q_mod = 1.0;
        if (q_shape == 1) q_mod = 0.82 + 0.18 * cos(q_a * 6.0);
        else if (q_shape == 2) q_mod = 0.78 + 0.22 * abs(cos(q_a * 2.0));
        else if (q_shape == 4) q_mod = 0.8 + 0.2 * cos(q_a * 3.0);
        vec2 q_off = vec2(cos(q_a), sin(q_a)) * q_radius * sqrt(q_t) * q_mod;
        if (q_shape == 3) q_off.x *= 1.8;
        q_off = vec2(q_off.x * bokehRatio, q_off.y / max(bokehRatio, 0.05));
        q_off = vec2(q_ca * q_off.x - q_sa * q_off.y,
                     q_sa * q_off.x + q_ca * q_off.y);
        vec2 q_suv = q_uv + fx_uv(q_off);
        vec4 q_s = q_which < 0.5 ? tr_from(q_suv) : tr_to(q_suv);
        float q_l = fx_luma(q_s.rgb);
        float q_hl = gx_softknee(q_l, highlightThresh * 0.01,
                                 0.05 + highlightSoft * 0.008);
        float q_w = exp(-1.6 * q_t) * (1.0 + q_hl * highlightBoost * 0.01);
        q_sum += vec4(pow(max(q_s.rgb, vec3(0.0)), vec3(blurGamma)), q_s.a)
                 * q_w;
        q_wsum += q_w;
    }
    vec4 q_r = q_sum / max(q_wsum, 1e-5);
    q_r.rgb = pow(max(q_r.rgb, vec3(0.0)), vec3(1.0 / max(blurGamma, 0.05)));
    return q_r;
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_env = tr_peak(q_t) * blurEnvelope * 0.01;
    float q_ra = blurAmount * q_env * blurScaleA * 0.01;
    float q_rb = blurAmount * q_env * blurScaleB * 0.01;
    if (focusPull > 0.5) {
        q_ra *= smoothstep(0.0, 0.55, q_t);
        q_rb *= smoothstep(1.0, 0.45, q_t);
    }
    vec4 q_a = bd_blur(uv, q_ra, 0.0);
    vec4 q_b = bd_blur(uv, q_rb, 1.0);
    return fx_out(tr_mix(q_a, q_b, tr_diss(q_t)));
}
"""
    fin = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    float q_soft = dissolveSoft * 0.01;
    q_m = smoothstep(0.5 - 0.5 * q_soft, 0.5 + 0.5 * q_soft,
                     mix(q_m, q_t, 0.35));
    vec4 q_sharp = tr_clip(uv, q_m);
    vec4 q_blur = fx_straight(textureLod(fxa, uv, 0.0));
    float q_env = clamp(q_peak * blurEnvelope * 0.01, 0.0, 1.0);
    vec2 q_d = (uv - focusCenter) * vec2(tr_aspect(), 1.0);
    float q_center = smoothstep(centerRadius * 0.01,
                                centerRadius * 0.004, length(q_d));
    q_env *= 1.0 - centerSharp * 0.01 * q_center;
    q_env *= mix(1.0, sharpReturn * 0.01, step(0.5, q_t));
    vec4 q_res = tr_mix(q_sharp, q_blur, q_env);
    if (chromaAmount > 0.05 && q_env > 0.01) {
        vec2 q_off = fx_uv(vec2(chromaAmount * q_env, 0.0));
        vec4 q_r = fx_straight(textureLod(fxa, uv + q_off, 0.0));
        vec4 q_b = fx_straight(textureLod(fxa, uv - q_off, 0.0));
        q_res.r = mix(q_res.r, q_r.r, q_env);
        q_res.b = mix(q_res.b, q_b.b, q_env);
    }
    if (bloomAmount > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_tex(fxa, uv, bloomRadius, 16));
        float q_k = gx_softknee(fx_luma(q_glow.rgb),
                                highlightThresh * 0.01, 0.4);
        q_res.rgb += q_glow.rgb * max(bloomTint.rgb, vec3(0.0)) * 1.8
                     * q_k * bloomAmount * 0.01 * q_peak;
        q_res.a = max(q_res.a, clamp(q_glow.a * q_k * q_peak, 0.0, 1.0));
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("blur-dissolve", "Uni.Blur Dissolve", CAT,
         "Defocus blur dissolve with bokeh highlights and focus pull. "
         + NEED_B, "Blur Dissolve", VENDOR,
         params(spec, v3="blur-dissolve", tail_over={"peakExposure": 0.5}),
         pr(("Soft Defocus", dict(progress=45, blurAmount=60)),
            ("Heavy Bokeh", dict(progress=50, blurAmount=170, bokehShape=1,
                                 highlightBoost=320)),
            ("Anamorphic", dict(progress=48, blurAmount=120, bokehShape=3,
                                bokehRatio=1.8, chromaAmount=14)),
            ("Early Focus", dict(progress=25, blurAmount=110)),
            ("Late Resolve", dict(progress=75, blurAmount=110, sharpReturn=60)),
            ("No Focus Pull", dict(progress=50, focusPull=False,
                                   blurAmount=140)),
            ("Square Bokeh", dict(progress=52, bokehShape=2, blurAmount=130)),
            ("Triangle Bokeh", dict(progress=52, bokehShape=4, blurAmount=130)),
            ("Center Sharp", dict(progress=50, centerSharp=85, blurAmount=150)),
            ("Dream Bloom", dict(progress=50, bloomAmount=170, blurAmount=100,
                                 peakExposure=0.9)),
            ("Subtle", dict(progress=45, blurAmount=35, bloomAmount=20)),
            ("Reverse Pull", dict(progress=50, reverseTrans=True,
                                  blurAmount=130)),
            ("Black Reveal", dict(progress=55, background=1, blurAmount=120))),
         two(p1, fin), margin=256)


# ---------------------------------------------------------------- clock wipe
def clock_wipe():
    spec = [
        A("startAngle", "Start Angle", 90),
        B("counterClockwise", "Counter Clockwise", False),
        B("mirror", "Mirror (Dual Clock)", False),
        E("mirrorType", "Mirror Type", ["Vertical", "Flipped"], 0),
        I("wedges", "Wedges", 1, 1, 8),
        P("center", "Center", [0.5, 0.5]),
        F("edgeSoftness", "Edge Softness (deg)", 6, 0, 90),
        F("featherRadial", "Radial Feather (%)", 0, 0, 100),
        F("borderWidth", "Border Width (px)", 0, 0, 80),
        C("borderColor", "Border Color", "#FFFFFF"),
        F("borderOpacity", "Border Opacity (%)", 100, 0, 100),
        F("borderGlow", "Border Glow (%)", 0, 0, 300),
        F("glowRadius", "Glow Radius (px)", 24, 0, 200),
        C("glowColor", "Glow Color", "#FFD9A0"),
        F("spinAmount", "Spin During Wipe (deg)", 0, -360, 360),
        F("centerHole", "Center Hole (%)", 0, 0, 60),
        F("edgeHighlight", "Edge Highlight (%)", 0, 0, 200),
        B("aspectCorrect", "Aspect Correct Angle", True),
        F("softBlur", "Soft Edge Blur (px)", 0, 0, 60),
        F("sweepBias", "Sweep Bias (%)", 50, 0, 100),
        E("borderBlend", "Border Blend Mode", BLEND_OPTS, 0),
    ]
    body = r"""
float cw_mask(vec2 q_uv, float q_t, out float q_edge_px) {
    vec2 q_d = q_uv - center;
    if (aspectCorrect > 0.5) q_d.x *= tr_aspect();
    float q_r = length(q_d);
    float q_ang = atan(q_d.x, -q_d.y);  // 0 = up, clockwise
    float q_start = startAngle + spinAmount * 0.0174533 * (q_t - 0.5);
    float q_rel = fract((q_ang - q_start) / 6.2831853);
    if (counterClockwise > 0.5) q_rel = fract(1.0 - q_rel);
    if (mirror > 0.5) {
        if (int(floor(mirrorType + 0.5)) == 0) q_rel = abs(q_rel * 2.0 - 1.0);
        else q_rel = fract(q_rel * 2.0);
        q_rel = 1.0 - q_rel;
    }
    q_rel = fract(q_rel * float(wedges));
    float q_bias = sweepBias * 0.01;
    float q_sweep = mix(q_t, pow(q_t, mix(1.6, 0.6, q_bias)), 0.6);
    float q_feather = max(edgeSoftness / 360.0, 0.0005);
    float q_m = smoothstep(q_sweep + q_feather, q_sweep - q_feather, q_rel);
    q_m *= smoothstep(0.0, 0.02, q_t) ;
    if (q_t > 0.995) q_m = 1.0;
    if (centerHole > 0.1) {
        q_m *= smoothstep(centerHole * 0.01, centerHole * 0.01 + 0.05, q_r);
        if (q_t > 0.995) q_m = 1.0;
    }
    if (featherRadial > 0.1) {
        float q_rf = smoothstep(0.85, 0.2, q_r);
        q_m = mix(q_m, q_m * q_rf + q_t * (1.0 - q_rf) * 0.0,
                  featherRadial * 0.01 * 0.5);
    }
    float q_edge_ang = abs(q_rel - q_sweep);
    q_edge_px = q_edge_ang * 6.2831853 * max(q_r, 0.02)
                * aurea.region.w / max(float(wedges), 1.0);
    if (mirror > 0.5) q_edge_px *= 0.5;
    return clamp(q_m, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_edge = 0.0;
    float q_m = cw_mask(uv, q_t, q_edge);
    vec4 q_res;
    if (softBlur > 0.5) {
        vec4 q_sum = vec4(0.0);
        int q_taps = 12;
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_a = float(q_i) * 2.39996323;
            vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * softBlur * 0.6);
            float q_e2 = 0.0;
            float q_mm = cw_mask(uv + q_off, q_t, q_e2);
            q_sum += vec4(tr_clip(uv + q_off, q_mm).rgb, q_mm);
        }
        q_sum /= float(q_taps);
        q_res = vec4(q_sum.rgb, max(tr_clip(uv, q_m).a, q_sum.a));
        q_m = q_sum.a;
    } else {
        q_res = tr_clip(uv, q_m);
    }
    float q_on = smoothstep(0.001, 0.05, q_t) * smoothstep(0.999, 0.95, q_t);
    if (borderWidth > 0.05) {
        float q_band = smoothstep(borderWidth, borderWidth * 0.4, q_edge)
                       * q_on;
        vec3 q_bc = fx_blend(q_res.rgb, max(borderColor.rgb, vec3(0.0)),
                             gx_blend_mode(borderBlend));
        q_res.rgb = mix(q_res.rgb, q_bc,
                        q_band * borderOpacity * 0.01);
        q_res.a = max(q_res.a, q_band * borderOpacity * 0.01);
    }
    if (borderGlow > 0.1) {
        float q_g = exp(-q_edge / max(glowRadius, 1.0)) * q_on;
        q_res.rgb += max(glowColor.rgb, vec3(0.0)) * q_g
                     * borderGlow * 0.01;
        q_res.a = max(q_res.a, clamp(q_g * borderGlow * 0.004, 0.0, 1.0));
    }
    if (edgeHighlight > 0.1) {
        float q_h = exp(-q_edge / 6.0) * q_on;
        q_res.rgb += vec3(1.0) * q_h * edgeHighlight * 0.01;
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("clock-wipe", "Uni.Clock Wipe", CAT,
         "Classic radial clock wipe with feathering and dual-clock mirror. "
         + NEED_B, "Clock Wipe", VENDOR, params(spec, v3="clock-wipe"),
         pr(("Classic Sweep", dict(progress=45)),
            ("Dual Clock", dict(progress=50, mirror=True)),
            ("Dual Flipped", dict(progress=50, mirror=True, mirrorType=1)),
            ("Counter Clockwise", dict(progress=55, counterClockwise=True)),
            ("Soft Feather", dict(progress=50, edgeSoftness=35)),
            ("Hard Edge", dict(progress=40, edgeSoftness=0.5)),
            ("Glowing Border", dict(progress=50, borderWidth=6,
                                    borderGlow=140, glowRadius=36)),
            ("Gold Border", dict(progress=50, borderWidth=10,
                                 borderColor="#FFB84D")),
            ("Four Wedges", dict(progress=50, wedges=4, edgeSoftness=10)),
            ("Spinning Sweep", dict(progress=50, spinAmount=180)),
            ("Off-Center", dict(progress=55, center=[0.3, 0.65])),
            ("Early Sweep", dict(progress=20, borderGlow=80)),
            ("Late Sweep", dict(progress=80, mirror=True, edgeSoftness=14))),
         one(body), margin=128)


# ---------------------------------------------------------------- flash dissolve
def flash_dissolve():
    spec = [
        E("flashType", "Flash Type", ["White Flash", "Color Flash",
                                      "Exposure Flash", "Invert Flash",
                                      "Strobe Flash"], 0),
        F("flashBrightness", "Flash Brightness (stops)", 2.2, 0, 6),
        C("flashColor", "Flash Color", "#FFF2DC"),
        F("flashDuration", "Flash Duration (%)", 42, 2, 100),
        F("flashCenter", "Flash Center (%)", 50, 0, 100),
        F("flashCurve", "Flash Curve", 1.6, 0.3, 5),
        F("glowAmount", "Glow Amount (%)", 70, 0, 300),
        F("glowRadius", "Glow Radius (px)", 70, 0, 300),
        F("glowThresh", "Glow Threshold (%)", 45, 0, 100),
        C("glowTint", "Glow Tint", "#FFE9C9"),
        F("dissolveSoft", "Dissolve Softness (%)", 35, 0, 100),
        F("blurAmount", "Flash Blur (px)", 26, 0, 200),
        F("saturationDip", "Saturation Dip (%)", 25, 0, 100),
        F("invertAmount", "Invert Amount (%)", 70, 0, 100),
        I("strobeCount", "Strobe Count", 5, 1, 24),
        F("strobeSoft", "Strobe Softness (%)", 40, 0, 100),
        F("highlightKnee", "Highlight Soft Knee (%)", 55, 0, 100),
        F("afterglow", "Afterglow (%)", 30, 0, 100),
        P("flashPoint", "Flash Center Point", [0.5, 0.5]),
        F("radialFalloff", "Radial Falloff (%)", 25, 0, 100),
        F("whiteCore", "White Core (%)", 65, 0, 100),
    ]
    p1 = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    vec4 q_clip = tr_clip(uv, tr_diss(q_t));
    vec4 q_blur = fx_straight(fx_blur_src(uv, blurAmount, 16));
    vec4 q_blur_b = q_clip;
    if (toLayer_connected) {
        vec4 q_sum = vec4(0.0); float q_w = 0.0;
        for (int q_i = 0; q_i < 16; ++q_i) {
            float q_a = float(q_i) * 2.39996323;
            float q_r = blurAmount * sqrt((float(q_i) + 0.5) / 16.0);
            vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r);
            float q_wt = exp(-2.0 * float(q_i) / 16.0);
            q_sum += tr_to(uv + q_off) * q_wt; q_w += q_wt;
        }
        q_blur_b = q_sum / max(q_w, 1e-5);
    }
    vec4 q_mixed = tr_mix(q_blur, q_blur_b, tr_diss(q_t));
    return fx_out(tr_mix(q_clip, q_mixed, 0.85));
}
"""
    fin = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    vec4 q_res = tr_clip(uv, q_m);
    float q_c = flashCenter * 0.01;
    float q_w = max(flashDuration * 0.01, 0.01);
    float q_env = exp(-pow((q_t - q_c) / (q_w * 0.55), 2.0));
    q_env = pow(q_env, flashCurve * 0.6);
    q_env += afterglow * 0.01 * exp(-max(q_t - q_c, 0.0) * 6.0)
             * step(q_c, q_t);
    q_env = clamp(q_env, 0.0, 1.2);
    int q_type = int(floor(flashType + 0.5));
    if (q_type == 4) {
        float q_ph = fract(q_t * float(strobeCount));
        float q_sq = smoothstep(0.0, 0.5 * strobeSoft * 0.01 + 0.01, q_ph)
                     * smoothstep(1.0, 0.5 + 0.5 * strobeSoft * 0.01, q_ph);
        q_env *= mix(0.15, 1.0, q_sq);
    }
    vec2 q_d = (uv - flashPoint) * vec2(tr_aspect(), 1.0);
    float q_rad = mix(1.0, smoothstep(1.1, 0.1, length(q_d)),
                      radialFalloff * 0.01);
    float q_f = q_env * q_rad;
    vec3 q_col = q_res.rgb;
    q_col = gx_sat(q_col, 1.0 - saturationDip * 0.01 * q_f);
    q_col *= exp2(flashBrightness * q_f * (q_type == 2 ? 1.0 : 0.45));
    if (q_type == 3) {
        vec3 q_inv = max(vec3(0.9) - q_col, vec3(0.0));
        q_col = mix(q_col, q_inv, invertAmount * 0.01 * q_f);
    }
    vec3 q_flash_col = q_type == 0 ? vec3(1.0)
                       : max(flashColor.rgb, vec3(0.0));
    float q_core = whiteCore * 0.01 * q_f;
    q_col = mix(q_col, q_flash_col * (1.0 + flashBrightness * 0.5),
                clamp(q_core, 0.0, 1.0));
    float q_knee = highlightKnee * 0.01;
    q_col = q_col / (1.0 + q_knee * max(q_col - 1.0, vec3(0.0)));
    q_res.rgb = q_col;
    if (glowAmount > 0.1) {
        vec4 q_glow = fx_straight(fx_blur_tex(fxa, uv, glowRadius, 16));
        float q_k = gx_softknee(fx_luma(q_glow.rgb), glowThresh * 0.01, 0.45);
        q_res.rgb += q_glow.rgb * max(glowTint.rgb, vec3(0.0)) * 1.7 * q_k
                     * glowAmount * 0.01 * q_f;
        q_res.a = max(q_res.a, clamp(q_glow.a * q_k * q_f, 0.0, 1.0));
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("flash-dissolve", "Uni.Flash Dissolve", CAT,
         "Exposure flash dissolve peaking mid-transition with glow. "
         + NEED_B, "Flash Dissolve", VENDOR, params(spec, v3="flash-dissolve"),
         pr(("White Flash", dict(progress=50)),
            ("Soft Flash", dict(progress=50, flashBrightness=1.2,
                                flashDuration=70, whiteCore=35)),
            ("Hard Flash", dict(progress=50, flashBrightness=3.4,
                                flashDuration=22, whiteCore=90)),
            ("Warm Flash", dict(progress=50, flashType=1,
                                flashColor="#FFB066")),
            ("Cool Flash", dict(progress=50, flashType=1,
                                flashColor="#9FD0FF")),
            ("Exposure Only", dict(progress=50, flashType=2, whiteCore=0,
                                   flashBrightness=3.0)),
            ("Invert Flash", dict(progress=50, flashType=3, invertAmount=90)),
            ("Strobe", dict(progress=50, flashType=4, strobeCount=7)),
            ("Early Flash", dict(progress=35, flashCenter=35)),
            ("Late Flash", dict(progress=65, flashCenter=65)),
            ("Radial Burst", dict(progress=50, radialFalloff=85,
                                  flashBrightness=3.0)),
            ("Dream Glow", dict(progress=50, glowAmount=180, blurAmount=60)),
            ("Subtle Pop", dict(progress=48, flashBrightness=0.8,
                                whiteCore=25, glowAmount=30))),
         two(p1, fin), margin=256)


# ---------------------------------------------------------------- glitch transition
def glitch_transition():
    spec = [
        E("transStyle", "Transition Style",
          ["Mixed", "Compression", "Block Shift", "RGB Split", "Slice Tear",
           "Data Mosh", "Chroma Blocks", "Pixel Sort"], 0),
        F("compressionMax", "Compression Max (%)", 65, 0, 100),
        B("compressionLast", "Compression Last", False),
        F("rgbSplitMax", "RGB Split Max (px)", 26, 0, 160),
        F("smallGlitches", "Small Glitches Max (%)", 55, 0, 100),
        F("wideGlitches", "Wide Glitches Max (%)", 45, 0, 100),
        F("glitchSize", "Size (%)", 100, 10, 400),
        E("colorMode", "Color Mode", BLEND_OPTS, 1),
        F("colorSaturation", "Color Saturation (%)", 130, 0, 300),
        F("displacement", "Displacement (px)", 34, 0, 240),
        F("blockWidth", "Block Width (px)", 90, 4, 480),
        F("blockHeight", "Block Height (px)", 36, 2, 240),
        I("sliceCount", "Slice Count", 18, 1, 96),
        F("sliceAmount", "Slice Amount (px)", 70, 0, 320),
        F("tearAmount", "Tear Amount (%)", 40, 0, 100),
        F("noiseAmount", "Digital Noise (%)", 22, 0, 100),
        F("scanlineAmount", "Scanlines (%)", 18, 0, 100),
        F("pixelate", "Pixelate (px)", 7, 0, 64),
        F("hueShiftGlitch", "Glitch Hue Shift (deg)", 0, -180, 180),
        I("freezeSteps", "Freeze Steps", 0, 0, 48),
        F("blockSwitch", "Block Switch Spread (%)", 55, 0, 100),
    ]
    body = r"""
float gt_hash(vec2 q_c, float q_salt) {
    return fx_hash(q_c + float(seed) * 7.13 + q_salt * 31.7);
}
vec4 gt_clip(vec2 q_uv, float q_m) { return tr_clip(q_uv, q_m); }
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    if (freezeSteps > 0) {
        float q_n = float(freezeSteps);
        q_t = floor(q_t * q_n + 0.5) / q_n;
    }
    float q_peak = tr_peak(q_t);
    int q_style = int(floor(transStyle + 0.5));
    float q_w_comp = (q_style == 0 || q_style == 1 || q_style == 5) ? 1.0 : 0.35;
    float q_w_block = (q_style == 0 || q_style == 2 || q_style == 5) ? 1.0 : 0.4;
    float q_w_rgb = (q_style == 0 || q_style == 3) ? 1.0 : 0.45;
    float q_w_slice = (q_style == 0 || q_style == 4) ? 1.0 : 0.4;
    float q_w_chroma = (q_style == 0 || q_style == 6) ? 1.0 : 0.3;
    float q_w_sort = q_style == 7 ? 1.0 : 0.0;
    float q_frame = floor(aurea.time.y * 0.5) + floor(q_t * 24.0);
    vec2 q_px = fx_px(uv);
    float q_gs = glitchSize * 0.01;
    vec2 q_cell = floor(q_px / max(vec2(blockWidth, blockHeight) * q_gs,
                                   vec2(2.0)));
    float q_cell_h = gt_hash(q_cell, q_frame);
    float q_switch = smoothstep(q_t - blockSwitch * 0.005,
                                q_t + blockSwitch * 0.005,
                                1.0 - q_cell_h * 0.9);
    float q_m = tr_diss(q_t);
    q_m = mix(q_m, q_switch, q_w_block * 0.75 * q_peak + q_w_block * 0.25);
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    vec2 q_off = vec2(0.0);
    float q_small = step(1.0 - smallGlitches * 0.01 * q_peak,
                         gt_hash(q_cell, q_frame + 3.0));
    q_off += (vec2(gt_hash(q_cell, 5.0), gt_hash(q_cell, 6.0)) - 0.5)
             * displacement * q_w_block * q_peak * (0.3 + q_small);
    float q_row = floor(uv.y * float(sliceCount));
    float q_wide = step(1.0 - wideGlitches * 0.01 * q_peak,
                        gt_hash(vec2(q_row, 1.0), q_frame + 7.0));
    q_off.x += (gt_hash(vec2(q_row, 2.0), q_frame) - 0.5)
               * sliceAmount * q_w_slice * q_peak * (0.25 + q_wide);
    float q_tear = smoothstep(0.92, 1.0,
                     fx_noise(vec2(uv.y * 60.0, q_frame * 0.37)));
    q_off.x += q_tear * tearAmount * 1.6 * q_peak * q_w_slice;
    if (q_w_sort > 0.5) {
        float q_l = fx_luma(tr_clip(uv, q_m).rgb);
        q_off.y += (q_l - 0.5) * 120.0 * q_peak;
        q_off.x += sin(uv.y * 90.0 + q_frame) * 18.0 * q_peak;
    }
    vec2 q_uv = uv + fx_uv(q_off);
    float q_pix = pixelate * q_peak * q_w_comp
                  * (0.4 + compressionMax * 0.01);
    if (q_pix > 0.6) {
        vec2 q_grid = max(aurea.region.zw / q_pix, vec2(1.0));
        q_uv = (floor(q_uv * q_grid) + 0.5) / q_grid;
    }
    float q_split = rgbSplitMax * q_peak * q_w_rgb;
    vec2 q_soff = fx_uv(vec2(q_split, q_split * 0.18));
    vec4 q_res = gt_clip(q_uv, q_m);
    if (q_split > 0.1) {
        q_res.r = gt_clip(q_uv + q_soff, q_m).r;
        q_res.b = gt_clip(q_uv - q_soff, q_m).b;
    }
    float q_comp = compressionMax * 0.01 * q_peak * q_w_comp;
    vec3 q_col = q_res.rgb;
    if (compressionLast < 0.5) {
        float q_levels = mix(64.0, 5.0, q_comp);
        q_col = floor(q_col * q_levels + 0.5) / q_levels;
        q_col = gx_sat(q_col, 1.0 - q_comp * 0.55);
    }
    float q_chroma_on = step(1.0 - 0.45 * q_peak * q_w_chroma,
                             gt_hash(q_cell, q_frame + 11.0));
    if (q_chroma_on > 0.5 && q_peak > 0.02) {
        vec3 q_gc = fx_hsv2rgb(vec3(gt_hash(q_cell, 13.0), 0.85, 0.9));
        q_gc = gx_sat(q_gc, colorSaturation * 0.01);
        q_gc = gx_hue(q_gc, hueShiftGlitch);
        vec3 q_blended = fx_blend(q_col, q_gc, gx_blend_mode(colorMode));
        q_col = mix(q_col, q_blended,
                    clamp(0.55 * q_peak * q_w_chroma, 0.0, 1.0));
    }
    if (compressionLast > 0.5) {
        float q_levels = mix(64.0, 5.0, q_comp);
        q_col = floor(q_col * q_levels + 0.5) / q_levels;
        q_col = gx_sat(q_col, 1.0 - q_comp * 0.55);
    }
    if (noiseAmount > 0.1) {
        float q_n = fx_hash(floor(q_px * 0.5) + q_frame * 13.1) - 0.5;
        q_col = max(q_col + q_n * noiseAmount * 0.006 * q_peak, vec3(0.0));
    }
    if (scanlineAmount > 0.1) {
        float q_sl = 0.5 + 0.5 * sin(q_px.y * 3.14159265);
        q_col *= 1.0 - scanlineAmount * 0.01 * q_peak * q_sl * 0.6;
    }
    q_res.rgb = gx_sat(q_col, mix(1.0, colorSaturation * 0.01,
                                  q_peak * 0.4));
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("glitch-transition", "Uni.Glitch Transition", CAT,
         "Compressed-video glitch transition with blocks, RGB split and "
         "slices. " + NEED_B, "Glitch Transition", VENDOR, params(spec, v3="glitch-transition"),
         pr(("Broadcast Glitch", dict(progress=50)),
            ("Compression Melt", dict(progress=50, transStyle=1,
                                      compressionMax=92, pixelate=14)),
            ("Block Shift", dict(progress=50, transStyle=2,
                                 displacement=80, blockWidth=140)),
            ("RGB Split", dict(progress=50, transStyle=3, rgbSplitMax=70)),
            ("Slice Tear", dict(progress=50, transStyle=4, sliceAmount=160,
                                tearAmount=80)),
            ("Data Mosh", dict(progress=50, transStyle=5, compressionMax=80,
                               displacement=60)),
            ("Chroma Blocks", dict(progress=50, transStyle=6,
                                   colorSaturation=200)),
            ("Pixel Sort", dict(progress=50, transStyle=7)),
            ("Subtle Data", dict(progress=45, compressionMax=30,
                                 rgbSplitMax=10, smallGlitches=25)),
            ("Total Corruption", dict(progress=50, compressionMax=100,
                                      rgbSplitMax=90, displacement=130,
                                      noiseAmount=60)),
            ("Frozen Steps", dict(progress=50, freezeSteps=8)),
            ("Early Glitch", dict(progress=30, seed=21)),
            ("Late Glitch", dict(progress=70, seed=42, hueShiftGlitch=70))),
         one(body), margin=160)


# ---------------------------------------------------------------- glow dissolve
def glow_dissolve():
    spec = [
        F("glowIntensity", "Glow Intensity (%)", 150, 0, 500),
        F("glowRadius", "Glow Radius (px)", 80, 0, 320),
        F("glowFalloff", "Glow Falloff", 1.4, 0.3, 4),
        F("glowThresh", "Glow Threshold (%)", 42, 0, 100),
        F("glowSoft", "Glow Threshold Softness (%)", 45, 0, 100),
        C("glowTint", "Glow Tint", "#FFD9A0"),
        F("tintAmount", "Tint Amount (%)", 45, 0, 100),
        F("darkenBase", "Darken Base (%)", 18, 0, 100),
        F("dissolveSoft", "Dissolve Softness (%)", 40, 0, 100),
        F("highlightBoost", "Highlight Boost (%)", 140, 0, 600),
        F("glowSaturation", "Glow Saturation (%)", 115, 0, 300),
        E("glowBlend", "Glow Blend Mode", BLEND_OPTS, 1),
        P("glowCenter", "Glow Center", [0.5, 0.5]),
        F("radialGlow", "Radial Glow (%)", 30, 0, 100),
        F("baseBlur", "Base Blur (px)", 30, 0, 200),
        B("edgeGlowOnly", "Edge Glow Only", False),
        F("glowGamma", "Glow Gamma", 1.3, 0.3, 4),
        F("whiteCore", "White Core (%)", 40, 0, 100),
        F("glowWidth", "Glow Width (%)", 100, 10, 300),
        F("glowHeight", "Glow Height (%)", 100, 10, 300),
        F("afterglow", "Afterglow (%)", 25, 0, 100),
    ]
    p1 = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_m = tr_diss(q_t);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    for (int q_i = 0; q_i < 28; ++q_i) {
        float q_tt = (float(q_i) + 0.5) / 28.0;
        float q_a = float(q_i) * 2.39996323;
        vec2 q_off = vec2(cos(q_a) * glowWidth, sin(q_a) * glowHeight)
                     * 0.01 * glowRadius * sqrt(q_tt);
        vec4 q_s = tr_clip(uv + fx_uv(q_off), q_m);
        float q_l = fx_luma(q_s.rgb);
        float q_k = gx_softknee(q_l, glowThresh * 0.01,
                                0.04 + glowSoft * 0.008);
        float q_w = exp(-glowFalloff * 1.8 * q_tt);
        vec3 q_hl = pow(max(q_s.rgb, vec3(0.0)), vec3(glowGamma))
                    * q_k * (1.0 + highlightBoost * 0.01 * q_k);
        q_sum += vec4(q_hl, q_s.a * q_k) * q_w;
        q_wsum += q_w;
    }
    vec4 q_r = q_sum / max(q_wsum, 1e-5);
    q_r.rgb = pow(max(q_r.rgb, vec3(0.0)), vec3(1.0 / max(glowGamma, 0.05)));
    return fx_out(q_r);
}
"""
    fin = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    q_peak = clamp(q_peak + afterglow * 0.01
                   * exp(-max(q_t - 0.5, 0.0) * 5.0) * step(0.5, q_t),
                   0.0, 1.2);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    vec4 q_res = tr_clip(uv, q_m);
    if (baseBlur > 0.5) {
        vec4 q_b = fx_straight(fx_blur_src(uv, baseBlur * q_peak, 14));
        vec4 q_bb = tr_to(uv);
        if (toLayer_connected) {
            vec4 q_sum = vec4(0.0); float q_w = 0.0;
            for (int q_i = 0; q_i < 14; ++q_i) {
                float q_a = float(q_i) * 2.39996323;
                float q_r = baseBlur * q_peak
                            * sqrt((float(q_i) + 0.5) / 14.0);
                vec2 q_off = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r);
                float q_wt = exp(-2.0 * float(q_i) / 14.0);
                q_sum += tr_to(uv + q_off) * q_wt; q_w += q_wt;
            }
            q_bb = q_sum / max(q_w, 1e-5);
        }
        q_res = tr_mix(q_res, tr_mix(q_b, q_bb, q_m), clamp(q_peak, 0.0, 1.0));
    }
    q_res.rgb *= 1.0 - darkenBase * 0.01 * q_peak;
    vec4 q_glow = fx_straight(textureLod(fxa, uv, 0.0));
    vec3 q_g = gx_sat(q_glow.rgb, glowSaturation * 0.01);
    vec3 q_tint = max(glowTint.rgb, vec3(0.0));
    q_g = mix(q_g, q_g * q_tint * 2.0, tintAmount * 0.01);
    q_g = mix(q_g, vec3(fx_luma(q_g)) * 1.6, whiteCore * 0.01 * q_peak);
    vec2 q_d = (uv - glowCenter) * vec2(tr_aspect(), 1.0);
    float q_rad = mix(1.0, smoothstep(1.05, 0.05, length(q_d)),
                      radialGlow * 0.01);
    float q_amt = glowIntensity * 0.01 * q_peak * q_rad;
    if (edgeGlowOnly > 0.5) {
        float q_edge = 1.0 - abs(q_m - 0.5) * 2.0;
        q_amt *= clamp(q_edge, 0.0, 1.0);
    }
    vec3 q_blended = fx_blend(q_res.rgb, clamp(q_res.rgb + q_g * q_amt,
                                               vec3(0.0), vec3(3.0)),
                              gx_blend_mode(glowBlend));
    q_res.rgb = q_blended;
    q_res.a = max(q_res.a, clamp(q_glow.a * q_amt * 0.6, 0.0, 1.0));
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("glow-dissolve", "Uni.Glow Dissolve", CAT,
         "Bloom glow dissolve: highlights flare as clips crossfade. "
         + NEED_B, "Glow Dissolve", VENDOR, params(spec, v3="glow-dissolve"),
         pr(("Warm Bloom", dict(progress=50)),
            ("Soft Halo", dict(progress=50, glowIntensity=90, glowRadius=140,
                               glowThresh=30)),
            ("Neon Glow", dict(progress=50, glowTint="#66CCFF",
                               tintAmount=85, glowSaturation=180)),
            ("Golden Hour", dict(progress=50, glowTint="#FFAA33",
                                 tintAmount=70, darkenBase=35)),
            ("White Core", dict(progress=50, whiteCore=85, glowIntensity=220)),
            ("Edge Glow", dict(progress=50, edgeGlowOnly=True,
                               glowIntensity=260)),
            ("Anamorphic Glow", dict(progress=50, glowWidth=260,
                                     glowHeight=45)),
            ("Vertical Glow", dict(progress=50, glowWidth=45, glowHeight=260)),
            ("Dark Base Bloom", dict(progress=50, darkenBase=55,
                                     glowIntensity=240)),
            ("Subtle Sheen", dict(progress=45, glowIntensity=60,
                                  glowThresh=60)),
            ("Early Glow", dict(progress=30, glowIntensity=180)),
            ("Late Glow", dict(progress=70, glowIntensity=180, afterglow=60)),
            ("Radial Burst", dict(progress=50, radialGlow=90,
                                  glowIntensity=260))),
         two(p1, fin), margin=256)


# ---------------------------------------------------------------- lens transition
def lens_transition():
    spec = [
        E("distortType", "Distortion Type",
          ["Barrel", "Pincushion", "Fisheye", "Swirl", "Warp Zoom"], 0),
        F("lensDistortion", "Lens Distortion (%)", 65, 0, 200),
        P("center", "Center", [0.5, 0.5]),
        F("zoomPunch", "Zoom Punch (%)", 35, 0, 200),
        F("chromaAmount", "Chromatic Aberration (px)", 18, 0, 120),
        B("chromaRadial", "Radial Chroma", True),
        F("radialBlur", "Radial Blur (px)", 22, 0, 160),
        F("lensVignette", "Lens Vignette (%)", 35, 0, 100),
        F("flareAmount", "Flare Amount (%)", 35, 0, 300),
        C("flareColor", "Flare Color", "#BFE0FF"),
        F("flareSize", "Flare Size (%)", 55, 1, 200),
        F("dissolveSoft", "Dissolve Softness (%)", 30, 0, 100),
        F("rotationAmount", "Rotation (deg)", 0, -180, 180),
        F("anamorphic", "Anamorphic Ratio", 1.0, 0.4, 2.5),
        F("distortCurve", "Distortion Curve", 1.4, 0.3, 4),
        B("invertDistort", "Invert Distortion", False),
        F("highlightBloom", "Highlight Bloom (%)", 45, 0, 300),
        F("edgeStretch", "Edge Stretch (%)", 40, 0, 100),
        F("focusFalloff", "Focus Falloff (%)", 50, 0, 100),
        A("chromaAngle", "Chroma Angle", 0),
        F("swirlAmount", "Swirl Amount (deg)", 60, -360, 360),
    ]
    body = r"""
vec2 lt_warp(vec2 q_uv, float q_amt, float q_dir) {
    vec2 q_d = (q_uv - center) * vec2(tr_aspect(), 1.0);
    q_d.x *= anamorphic;
    float q_r2 = dot(q_d, q_d);
    int q_type = int(floor(distortType + 0.5));
    float q_k = lensDistortion * 0.01 * q_amt * q_dir;
    if (invertDistort > 0.5) q_k = -q_k;
    float q_scale = 1.0;
    if (q_type == 0) q_scale = 1.0 - q_k * 0.45 * pow(q_r2, distortCurve * 0.5);
    else if (q_type == 1) q_scale = 1.0 + q_k * 0.45 * pow(q_r2, distortCurve * 0.5);
    else if (q_type == 2) q_scale = 1.0 - q_k * 0.8 * q_r2 / (1.0 + q_r2);
    else if (q_type == 4) q_scale = 1.0 - q_k * 0.3;
    vec2 q_w = q_d * q_scale;
    float q_rot = rotationAmount * 0.0174533 * q_amt * q_dir;
    if (q_type == 3) q_rot += swirlAmount * 0.0174533 * q_amt * q_dir
                              * exp(-q_r2 * 2.2);
    q_w = fx_rot(q_w, q_rot);
    q_w.x /= anamorphic;
    float q_zoom = 1.0 + zoomPunch * 0.01 * q_amt * q_dir;
    q_w /= max(q_zoom, 0.05);
    vec2 q_out = center + q_w / vec2(tr_aspect(), 1.0);
    float q_edge = edgeStretch * 0.01;
    q_out = mix(q_out, clamp(q_out, vec2(0.001), vec2(0.999)),
                q_edge * step(1.0, max(abs(q_out.x - 0.5),
                                       abs(q_out.y - 0.5)) * 2.0));
    return q_out;
}
vec4 lt_sample(vec2 q_uv, float q_amt, float q_dir, float q_m) {
    vec2 q_w = lt_warp(q_uv, q_amt, q_dir);
    vec4 q_c = tr_mix(tr_from(q_w), tr_to(q_w), q_m);
    if (chromaAmount > 0.1) {
        vec2 q_cd;
        if (chromaRadial > 0.5) {
            vec2 q_d = (q_uv - center) * vec2(tr_aspect(), 1.0);
            q_cd = normalize(q_d + vec2(1e-5)) * chromaAmount * q_amt;
        } else {
            q_cd = fx_dir(chromaAngle) * chromaAmount * q_amt;
        }
        vec2 q_off = fx_uv(q_cd);
        q_c.r = tr_mix(tr_from(q_w + q_off), tr_to(q_w + q_off), q_m).r;
        q_c.b = tr_mix(tr_from(q_w - q_off), tr_to(q_w - q_off), q_m).b;
    }
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    float q_dir = q_t < 0.5 ? 1.0 : -1.0;
    vec4 q_res = lt_sample(uv, q_peak, q_dir, q_m);
    if (radialBlur > 0.5 && q_peak > 0.01) {
        vec4 q_sum = q_res; float q_w = 1.0;
        int q_taps = 10;
        for (int q_i = 1; q_i <= 10; ++q_i) {
            float q_f = float(q_i) / float(q_taps);
            float q_amt = q_peak * (1.0 - radialBlur * 0.004 * q_f
                                    * (0.4 + focusFalloff * 0.01));
            float q_wt = exp(-2.2 * q_f);
            q_sum += lt_sample(uv, max(q_amt, 0.0), q_dir, q_m) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / q_w;
    }
    vec2 q_d = (uv - center) * vec2(tr_aspect(), 1.0);
    float q_r = length(q_d);
    if (flareAmount > 0.1) {
        float q_flare = exp(-q_r * q_r / max(flareSize * 0.008, 0.01));
        float q_ring = exp(-abs(q_r - flareSize * 0.01) * 14.0) * 0.5;
        q_res.rgb += max(flareColor.rgb, vec3(0.0))
                     * (q_flare + q_ring) * flareAmount * 0.01 * q_peak;
        q_res.a = max(q_res.a, clamp((q_flare + q_ring) * q_peak * 0.7,
                                     0.0, 1.0));
    }
    if (highlightBloom > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(uv, 34.0, 14));
        float q_k = gx_softknee(fx_luma(q_b.rgb), 0.4, 0.5);
        q_res.rgb += q_b.rgb * q_k * highlightBloom * 0.01 * q_peak;
    }
    q_res.rgb *= 1.0 - lensVignette * 0.01 * q_peak
                 * smoothstep(0.35, 1.0, q_r);
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("lens-transition", "Uni.Lens Transition", CAT,
         "Lens distortion warp transition with chromatic aberration and "
         "flare. " + NEED_B, "Lens Transition", VENDOR,
         params(spec, v3="lens-transition", tail_over={"edgeMode": 1}),
         pr(("Barrel Warp", dict(progress=50)),
            ("Fisheye Punch", dict(progress=50, distortType=2,
                                   lensDistortion=110, zoomPunch=60)),
            ("Pincushion", dict(progress=50, distortType=1,
                                lensDistortion=90)),
            ("Swirl Lens", dict(progress=50, distortType=3, swirlAmount=160)),
            ("Warp Zoom", dict(progress=50, distortType=4, zoomPunch=110,
                               radialBlur=60)),
            ("Heavy Chroma", dict(progress=50, chromaAmount=55)),
            ("Anamorphic Lens", dict(progress=50, anamorphic=1.7,
                                     flareColor="#7FB8FF", flareAmount=90)),
            ("Subtle Lens", dict(progress=45, lensDistortion=30,
                                 chromaAmount=7, flareAmount=12)),
            ("Rotating Lens", dict(progress=50, rotationAmount=35)),
            ("Off-Center Lens", dict(progress=50, center=[0.35, 0.4])),
            ("Early Warp", dict(progress=28, lensDistortion=95)),
            ("Late Warp", dict(progress=72, lensDistortion=95)),
            ("Inverted Warp", dict(progress=50, invertDistort=True,
                                   lensDistortion=95))),
         one(body), margin=192)


# ---------------------------------------------------------------- light leaks
def light_leaks_transition():
    spec = [
        E("leakStyle", "Leak Style",
          ["Dissolve Crash", "Wipe Beam", "Edge Burn", "Circular Artifact",
           "Solarize", "Beam Sweep"], 0),
        A("direction", "Direction", 90),
        F("intensity", "Intensity (%)", 120, 0, 400),
        F("leakOpacity", "Opacity (%)", 85, 0, 100),
        F("hueShift", "Hue Shift (deg)", 0, -180, 180),
        F("leakSaturation", "Saturation (%)", 115, 0, 300),
        C("colorEdge", "Leak Color (Edge)", "#FF5A1F"),
        C("colorMid", "Leak Color (Mid)", "#FFB84D"),
        C("colorCore", "Leak Color (Core)", "#FFF3D6"),
        F("leakScale", "Leak Scale (%)", 100, 10, 400),
        F("turbulence", "Turbulence (%)", 55, 0, 200),
        F("softness", "Softness (%)", 55, 0, 100),
        F("revealSoft", "Reveal Softness (%)", 45, 0, 100),
        F("burnAmount", "Burn Amount (%)", 45, 0, 200),
        F("flicker", "Flicker (%)", 18, 0, 100),
        F("flickerSpeed", "Flicker Speed", 2.2, 0, 20),
        E("leakBlend", "Blend Mode", BLEND_OPTS, 1),
        P("leakPosition", "Leak Position", [0.15, 0.5]),
        F("beamWidth", "Beam Width (%)", 42, 2, 100),
        F("solarizeAmt", "Solarize Amount (%)", 55, 0, 100),
        F("leakGrain", "Leak Grain (%)", 20, 0, 100),
    ]
    body = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    int q_style = int(floor(leakStyle + 0.5));
    vec2 q_dir = fx_dir(direction);
    vec2 q_asp = vec2(tr_aspect(), 1.0);
    float q_along = dot((uv - 0.5) * q_asp, q_dir);
    float q_front = mix(-0.85, 0.85, q_t);
    float q_soft = 0.06 + softness * 0.006;
    float q_noise = fx_fbm(uv * vec2(tr_aspect(), 1.0) * 3.2
                           * (100.0 / max(leakScale, 5.0))
                           + float(seed) * 3.7
                           + vec2(q_t * 1.7, -q_t * 1.1), 4);
    float q_turb = (q_noise - 0.5) * turbulence * 0.01;
    float q_field;
    float q_m;
    if (q_style == 1 || q_style == 5) {
        float q_band = exp(-pow((q_along - q_front + q_turb)
                                / max(beamWidth * 0.01, 0.02), 2.0));
        q_field = q_band;
        q_m = smoothstep(q_front + revealSoft * 0.004,
                         q_front - revealSoft * 0.004,
                         q_along + q_turb * 0.6);
        if (q_style == 5) q_field *= 0.6 + 0.4 * sin(uv.y * 40.0 + q_t * 9.0);
    } else if (q_style == 2) {
        float q_edge_d = min(min(uv.x, 1.0 - uv.x),
                             min(uv.y, 1.0 - uv.y));
        q_field = exp(-q_edge_d * (5.0 - softness * 0.03)) * (0.55 + q_noise);
        q_m = tr_diss(q_t);
    } else if (q_style == 3) {
        vec2 q_c = mix(leakPosition, vec2(1.0) - leakPosition, q_t);
        float q_r = length((uv - q_c) * q_asp);
        q_field = exp(-q_r * q_r * 4.5 / max(leakScale * 0.01, 0.1))
                  + exp(-abs(q_r - 0.42 * leakScale * 0.01) * 9.0) * 0.6;
        q_field *= 0.6 + q_noise * 0.8;
        q_m = smoothstep(q_r + revealSoft * 0.004, q_r - revealSoft * 0.004,
                         mix(0.05, 1.15, q_t));
    } else {
        float q_crash = smoothstep(0.15, 0.95,
                                   q_noise * 0.75 + q_peak * 0.55
                                   + (0.5 - q_along) * 0.35);
        q_field = q_crash;
        q_m = tr_diss(q_t);
        q_m = mix(q_m, smoothstep(0.35, 0.75, q_crash + q_t * 0.45),
                  revealSoft * 0.01);
    }
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    float q_flick = 1.0 + flicker * 0.01
                    * (fx_noise(vec2(aurea.time.x * flickerSpeed,
                                     float(seed))) - 0.5) * 1.6;
    float q_amt = clamp(q_field, 0.0, 1.6) * q_peak * intensity * 0.01
                  * leakOpacity * 0.01 * q_flick;
    vec3 q_leak = mix(max(colorEdge.rgb, vec3(0.0)),
                      max(colorMid.rgb, vec3(0.0)),
                      clamp(q_field * 1.4, 0.0, 1.0));
    q_leak = mix(q_leak, max(colorCore.rgb, vec3(0.0)),
                 clamp(q_field * q_field * 1.5, 0.0, 1.0));
    q_leak = gx_sat(q_leak, leakSaturation * 0.01);
    q_leak = gx_hue(q_leak, hueShift);
    vec4 q_res = tr_clip(uv, q_m);
    if (q_style == 4) {
        vec3 q_sol = abs(q_res.rgb - vec3(0.55)) * 1.7;
        q_res.rgb = mix(q_res.rgb, q_sol,
                        solarizeAmt * 0.01 * q_peak * clamp(q_field, 0.0, 1.0));
    }
    vec3 q_burned = q_res.rgb * exp2(burnAmount * 0.02 * q_amt);
    q_res.rgb = mix(q_res.rgb, q_burned, clamp(q_amt, 0.0, 1.0));
    vec3 q_blended = fx_blend(q_res.rgb,
                              clamp(q_res.rgb + q_leak * q_amt * 1.6,
                                    vec3(0.0), vec3(3.5)),
                              gx_blend_mode(leakBlend));
    q_res.rgb = q_blended;
    if (leakGrain > 0.1) {
        float q_g = fx_hash(floor(fx_px(uv) * 0.7) + float(seed) * 5.1
                            + floor(aurea.time.y) * 0.43) - 0.5;
        q_res.rgb = max(q_res.rgb + q_g * leakGrain * 0.004 * q_peak,
                        vec3(0.0));
    }
    q_res.a = max(q_res.a, clamp(q_amt * 0.85, 0.0, 1.0));
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("light-leaks-transition", "Uni.Light Leaks Transition", CAT,
         "Filmic light-leak transition with crash, beam and edge-burn "
         "styles. " + NEED_B, "Light Leaks Transition", VENDOR, params(spec, v3="light-leaks-transition"),
         pr(("Warm Crash", dict(progress=50)),
            ("Beam Wipe", dict(progress=50, leakStyle=1)),
            ("Edge Burn", dict(progress=50, leakStyle=2, intensity=160)),
            ("Circular Artifact", dict(progress=50, leakStyle=3)),
            ("Solarize Leak", dict(progress=50, leakStyle=4)),
            ("Beam Sweep", dict(progress=50, leakStyle=5, beamWidth=26)),
            ("Red Leak", dict(progress=50, colorEdge="#C40000",
                              colorMid="#FF6A00", hueShift=-12)),
            ("Teal Leak", dict(progress=50, hueShift=150,
                               colorEdge="#007A8A", colorMid="#4DD8C8")),
            ("Soft Moody", dict(progress=48, intensity=75, softness=85,
                                leakOpacity=65)),
            ("Blown Out", dict(progress=50, intensity=240, burnAmount=90)),
            ("From Left", dict(progress=50, leakStyle=1, direction=90)),
            ("From Top", dict(progress=50, leakStyle=1, direction=180)),
            ("Flickering Film", dict(progress=50, flicker=65, leakGrain=55))),
         one(body), margin=128)


# ---------------------------------------------------------------- color mosaic
def mosaic_transition():
    spec = [
        E("dissolveMode", "Mode", ["Color Mosaic", "Pixel Blocks", "Both"], 2),
        E("colorMap", "Color Map",
          ["Custom", "Neon", "Pastel", "Primary", "Sunset", "Ocean",
           "Matrix", "Mono"], 0),
        C("colorHighlights", "Highlights", "#FFE9A8"),
        C("colorMidtones", "Midtones", "#E85D3D"),
        C("colorShadows", "Shadows", "#27356B"),
        F("colorMix", "Color Mix (%)", 75, 0, 100),
        F("evolutionSpeed", "Evolution Speed", 1.0, 0, 8),
        F("scrollX", "Horizontal Scroll", 0, -4, 4),
        F("scrollY", "Vertical Scroll", 0, -4, 4),
        F("mosaicScale", "Scale (cell px)", 54, 6, 260),
        F("cellAspect", "Aspect", 1.0, 0.2, 5),
        F("skew", "Skew (%)", 0, -100, 100),
        F("glowMix", "Glow Mix (%)", 45, 0, 200),
        F("glowRadius", "Glow Radius (px)", 30, 0, 200),
        F("edgeMix", "Edge Mix (%)", 55, 0, 100),
        E("mosaicBlend", "Blend Mode", BLEND_OPTS, 0),
        F("blockAmount", "Pixel Block Amount (%)", 80, 0, 100),
        F("switchSoft", "Switch Softness (%)", 30, 0, 100),
        F("randomSwitch", "Random Switch (%)", 65, 0, 100),
        F("cellEdges", "Cell Edge Darkening (%)", 35, 0, 100),
        F("cellRound", "Cell Roundness (%)", 18, 0, 100),
    ]
    body = r"""
vec3 cm_palette(float q_v) {
    int q_map = int(floor(colorMap + 0.5));
    vec3 q_sh = max(colorShadows.rgb, vec3(0.0));
    vec3 q_mid = max(colorMidtones.rgb, vec3(0.0));
    vec3 q_hi = max(colorHighlights.rgb, vec3(0.0));
    if (q_map == 1) { q_sh = vec3(0.05, 0.0, 0.25); q_mid = vec3(0.9, 0.1, 0.8);
                      q_hi = vec3(0.2, 1.0, 0.9); }
    else if (q_map == 2) { q_sh = vec3(0.45, 0.55, 0.8); q_mid = vec3(0.95, 0.7, 0.75);
                      q_hi = vec3(1.0, 0.95, 0.8); }
    else if (q_map == 3) { q_sh = vec3(0.0, 0.1, 0.8); q_mid = vec3(0.9, 0.05, 0.05);
                      q_hi = vec3(1.0, 0.85, 0.0); }
    else if (q_map == 4) { q_sh = vec3(0.12, 0.05, 0.3); q_mid = vec3(0.95, 0.35, 0.1);
                      q_hi = vec3(1.0, 0.8, 0.35); }
    else if (q_map == 5) { q_sh = vec3(0.0, 0.08, 0.25); q_mid = vec3(0.0, 0.5, 0.65);
                      q_hi = vec3(0.65, 0.95, 0.9); }
    else if (q_map == 6) { q_sh = vec3(0.0, 0.05, 0.0); q_mid = vec3(0.05, 0.55, 0.15);
                      q_hi = vec3(0.6, 1.0, 0.6); }
    else if (q_map == 7) { q_sh = vec3(0.02); q_mid = vec3(0.35); q_hi = vec3(0.95); }
    return q_v < 0.5 ? mix(q_sh, q_mid, q_v * 2.0)
                     : mix(q_mid, q_hi, q_v * 2.0 - 1.0);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    int q_mode = int(floor(dissolveMode + 0.5));
    float q_evo = q_t * evolutionSpeed + aurea.time.x * evolutionSpeed * 0.12;
    vec2 q_px = fx_px(uv);
    vec2 q_cell_size = vec2(mosaicScale * cellAspect,
                            mosaicScale / max(cellAspect, 0.05));
    vec2 q_p = q_px + vec2(scrollX, scrollY) * 60.0 * q_t
               + vec2(q_evo * 26.0, q_evo * 9.0);
    q_p.x += (q_p.y / max(aurea.region.w, 1.0) - 0.5) * skew * 2.4;
    vec2 q_cell = floor(q_p / max(q_cell_size, vec2(2.0)));
    vec2 q_f = fract(q_p / max(q_cell_size, vec2(2.0)));
    float q_hash = fx_hash(q_cell + float(seed) * 9.31);
    float q_hash2 = fx_hash(q_cell + float(seed) * 9.31 + 47.7);
    float q_thresh = mix(q_t, q_hash, randomSwitch * 0.01);
    float q_m = smoothstep(q_thresh - switchSoft * 0.004,
                           q_thresh + switchSoft * 0.004, q_t);
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    vec2 q_cell_uv = uv - fx_uv((q_f - 0.5) * q_cell_size);
    float q_block = blockAmount * 0.01 * q_peak;
    vec2 q_sample_uv = q_mode == 0 ? uv : mix(uv, q_cell_uv, q_block);
    vec4 q_res = tr_clip(q_sample_uv, q_mode == 0 ? tr_diss(q_t) : q_m);
    float q_edge_d = min(min(q_f.x, 1.0 - q_f.x),
                         min(q_f.y, 1.0 - q_f.y));
    float q_round = smoothstep(0.0, cellRound * 0.004 + 0.001, q_edge_d);
    q_res.rgb *= 1.0 - cellEdges * 0.01 * q_peak * (1.0 - q_round);
    if (q_mode != 1) {
        float q_l = fx_luma(tr_clip(q_cell_uv, tr_diss(q_t)).rgb);
        float q_v = clamp(q_l * 0.75 + q_hash2 * 0.45, 0.0, 1.0);
        vec3 q_mosaic = cm_palette(q_v);
        float q_amt = colorMix * 0.01 * q_peak
                      * mix(1.0, q_round, edgeMix * 0.01);
        vec3 q_blended = fx_blend(q_res.rgb, q_mosaic,
                                  gx_blend_mode(mosaicBlend));
        q_res.rgb = mix(q_res.rgb, q_blended, clamp(q_amt, 0.0, 1.0));
        float q_glow = exp(-q_edge_d * q_cell_size.x
                           / max(glowRadius, 1.0));
        q_res.rgb += q_mosaic * q_glow * glowMix * 0.01 * q_peak * 0.55;
        q_res.a = max(q_res.a, clamp(q_amt * 0.9, 0.0, 1.0));
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("mosaic-transition", "Uni.Color Mosaic Transition", CAT,
         "Colorful mosaic overlay and pixel-block switch between clips. "
         + NEED_B, "Color Mosaic Transition", VENDOR, params(spec, v3="mosaic-transition"),
         pr(("Sunset Mosaic", dict(progress=50, colorMap=4)),
            ("Neon Tiles", dict(progress=50, colorMap=1, mosaicScale=42)),
            ("Pastel Blocks", dict(progress=50, colorMap=2, mosaicScale=72)),
            ("Primary Pop", dict(progress=50, colorMap=3)),
            ("Ocean Mosaic", dict(progress=50, colorMap=5, scrollX=1.2)),
            ("Matrix Rain", dict(progress=50, colorMap=6, scrollY=2.0,
                                 cellAspect=0.45)),
            ("Mono Blocks", dict(progress=50, colorMap=7)),
            ("Pixel Blocks Only", dict(progress=50, dissolveMode=1,
                                       mosaicScale=64)),
            ("Color Only", dict(progress=50, dissolveMode=0)),
            ("Fine Mosaic", dict(progress=50, mosaicScale=22)),
            ("Chunky Mosaic", dict(progress=50, mosaicScale=130)),
            ("Skewed Tiles", dict(progress=50, skew=55, cellAspect=1.8)),
            ("Glowing Edges", dict(progress=50, glowMix=140, glowRadius=60,
                                   edgeMix=20))),
         one(body), margin=128)


# ---------------------------------------------------------------- prism transition
def prism_transition():
    spec = [
        F("dispersion", "Dispersion (%)", 80, 0, 200),
        F("dispersionAmt", "Dispersion Amount (px)", 46, 0, 240),
        A("direction", "Direction", 90),
        B("radialMode", "Radial Prism", False),
        P("radialCenter", "Radial Center", [0.5, 0.5]),
        I("wavelengths", "Wavelength Samples", 14, 3, 24),
        F("prismAngle", "Prism Angle (deg)", 24, -90, 90),
        F("spectrumSat", "Spectrum Saturation (%)", 135, 0, 300),
        F("spectrumSpread", "Spectrum Spread (%)", 100, 10, 300),
        F("dissolveSoft", "Dissolve Softness (%)", 30, 0, 100),
        F("blurAmount", "Prism Blur (px)", 10, 0, 120),
        F("ghostAmount", "Ghost Amount (%)", 30, 0, 100),
        F("ghostOffset", "Ghost Offset (px)", 60, 0, 300),
        F("flareAmount", "Flare Amount (%)", 35, 0, 300),
        C("flareColor", "Flare Color", "#D8ECFF"),
        F("edgeRainbow", "Edge Rainbow (%)", 45, 0, 200),
        F("rotationAmount", "Rotation (deg)", 0, -180, 180),
        F("scalePunch", "Scale Punch (%)", 18, 0, 150),
        F("highlightThresh", "Highlight Threshold (%)", 35, 0, 100),
        F("chromaCurve", "Dispersion Curve", 1.3, 0.3, 4),
        F("facetAmount", "Facet Amount (%)", 25, 0, 100),
    ]
    body = r"""
vec3 pt_spectrum(float q_v) {
    return clamp(vec3(1.5 - abs(q_v * 4.0 - 3.0),
                      1.5 - abs(q_v * 4.0 - 2.0),
                      1.5 - abs(q_v * 4.0 - 1.0)), 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    vec2 q_dir;
    if (radialMode > 0.5) {
        vec2 q_d = (uv - radialCenter) * vec2(tr_aspect(), 1.0);
        q_dir = normalize(q_d + vec2(1e-5));
    } else {
        q_dir = fx_dir(direction + prismAngle * 0.0174533);
    }
    float q_facet = 1.0 + facetAmount * 0.01
                    * (fx_noise(fx_px(uv) * 0.012 + float(seed)) - 0.5) * 1.6;
    vec2 q_cuv = radialCenter + fx_rot(uv - radialCenter,
                                       rotationAmount * 0.0174533 * q_peak)
                 / (1.0 + scalePunch * 0.01 * q_peak);
    float q_amt = dispersionAmt * dispersion * 0.01 * q_peak * q_facet;
    vec3 q_sum = vec3(0.0); float q_alpha = 0.0; vec3 q_wsum = vec3(0.0);
    int q_n = int(floor(wavelengths + 0.5));
    for (int q_i = 0; q_i < 24; ++q_i) {
        if (q_i >= q_n) break;
        float q_v = float(q_i) / max(float(q_n - 1), 1.0);
        float q_off = (pow(q_v, chromaCurve) - 0.5) * 2.0
                      * q_amt * spectrumSpread * 0.01;
        vec2 q_suv = q_cuv + fx_uv(q_dir * q_off);
        if (blurAmount > 0.5) {
            q_suv += fx_uv(vec2(sin(float(q_i) * 2.4),
                                cos(float(q_i) * 2.4))
                           * blurAmount * q_peak * 0.35);
        }
        vec4 q_s = tr_clip(q_suv, q_m);
        float q_hl = gx_softknee(fx_luma(q_s.rgb),
                                 highlightThresh * 0.01, 0.5);
        vec3 q_w = pt_spectrum(q_v) * mix(1.0, 0.25 + q_hl, q_peak);
        q_sum += q_s.rgb * q_w;
        q_wsum += q_w;
        q_alpha += q_s.a / float(q_n);
    }
    vec3 q_col = q_sum / max(q_wsum, vec3(1e-4));
    q_col = gx_sat(q_col, mix(1.0, spectrumSat * 0.01, q_peak));
    vec4 q_base = tr_clip(q_cuv, q_m);
    q_col = mix(q_base.rgb, q_col, clamp(q_peak * 1.15, 0.0, 1.0));
    if (ghostAmount > 0.1) {
        vec2 q_guv = q_cuv + fx_uv(q_dir * ghostOffset * q_peak);
        vec4 q_ghost = tr_clip(q_guv, q_m);
        q_col += q_ghost.rgb * ghostAmount * 0.01 * q_peak * 0.55;
    }
    if (edgeRainbow > 0.1) {
        float q_e = fx_luma(tr_clip(q_cuv + fx_uv(q_dir * 3.0), q_m).rgb)
                    - fx_luma(tr_clip(q_cuv - fx_uv(q_dir * 3.0), q_m).rgb);
        q_col += pt_spectrum(fract(uv.x * 0.7 + uv.y * 0.5 + q_t))
                 * abs(q_e) * edgeRainbow * 0.01 * q_peak * 1.4;
    }
    if (flareAmount > 0.1) {
        float q_r = length((uv - radialCenter) * vec2(tr_aspect(), 1.0));
        float q_flare = exp(-q_r * q_r * 5.0);
        q_col += max(flareColor.rgb, vec3(0.0)) * q_flare
                 * flareAmount * 0.01 * q_peak;
    }
    vec4 q_res = vec4(q_col, max(q_alpha, q_base.a));
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("prism-transition", "Uni.Prism Transition", CAT,
         "Prism dispersion transition splitting clips into a spectrum. "
         + NEED_B, "Prism Transition", VENDOR, params(spec, v3="prism-transition"),
         pr(("Spectrum Split", dict(progress=50)),
            ("Radial Prism", dict(progress=50, radialMode=True)),
            ("Vertical Prism", dict(progress=50, direction=0)),
            ("Diagonal Prism", dict(progress=50, direction=45)),
            ("Heavy Dispersion", dict(progress=50, dispersionAmt=110,
                                      spectrumSat=190)),
            ("Subtle Fringe", dict(progress=45, dispersionAmt=18,
                                   dispersion=45)),
            ("Ghost Prism", dict(progress=50, ghostAmount=75,
                                 ghostOffset=130)),
            ("Faceted Glass", dict(progress=50, facetAmount=85)),
            ("Highlight Prism", dict(progress=50, highlightThresh=70,
                                     flareAmount=90)),
            ("Rotating Prism", dict(progress=50, rotationAmount=28)),
            ("Wide Spectrum", dict(progress=50, spectrumSpread=220,
                                   wavelengths=24)),
            ("Early Split", dict(progress=30, dispersionAmt=80)),
            ("Late Split", dict(progress=70, dispersionAmt=80, seed=19))),
         one(body), margin=192)


# ---------------------------------------------------------------- ripple transition
def ripple_transition():
    spec = [
        E("rippleType", "Ripple Type",
          ["Concentric", "Linear Waves", "Drop", "Shockwave"], 0),
        P("center", "Center", [0.5, 0.5]),
        F("amplitude", "Amplitude (px)", 26, 0, 160),
        F("wavelength", "Wavelength (px)", 90, 8, 480),
        F("rippleWidth", "Ripple Width (%)", 65, 2, 100),
        F("waveSpeed", "Wave Speed", 1.4, 0, 6),
        F("shading", "Shading (%)", 55, 0, 200),
        F("revealSoft", "Reveal Softness (%)", 40, 0, 100),
        A("direction", "Wave Direction", 90),
        F("decay", "Decay (%)", 45, 0, 100),
        F("refraction", "Refraction (%)", 70, 0, 200),
        F("chromaAmount", "Chromatic Fringe (px)", 7, 0, 60),
        F("specular", "Specular Highlights (%)", 60, 0, 300),
        F("blurAmount", "Water Blur (px)", 8, 0, 80),
        F("secondaryAmt", "Secondary Wave (%)", 40, 0, 100),
        F("secondaryScale", "Secondary Scale", 2.3, 1, 6),
        F("foamAmount", "Foam Amount (%)", 25, 0, 100),
        C("foamColor", "Foam Color", "#EAF6FF"),
        F("dissolveSoft", "Dissolve Softness (%)", 30, 0, 100),
        I("ringCount", "Ring Count", 5, 1, 24),
        F("turbulence", "Turbulence (%)", 22, 0, 100),
    ]
    body = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    int q_type = int(floor(rippleType + 0.5));
    vec2 q_asp = vec2(tr_aspect(), 1.0);
    vec2 q_d = (uv - center) * q_asp;
    float q_r = length(q_d);
    vec2 q_radial = q_r > 0.001 ? q_d / q_r : vec2(1.0, 0.0);
    float q_phase = q_t * waveSpeed * 6.2831853;
    float q_dist_px;
    vec2 q_wave_dir;
    if (q_type == 1) {
        q_wave_dir = fx_dir(direction);
        q_dist_px = dot((uv - 0.5) * q_asp, q_wave_dir)
                    * aurea.region.w;
    } else {
        q_wave_dir = q_radial;
        q_dist_px = q_r * aurea.region.w;
    }
    float q_front = mix(-0.1, 1.25, q_t);
    float q_band = exp(-pow((q_r - q_front)
                            / max(rippleWidth * 0.008, 0.02), 2.0));
    float q_env = q_type == 3 ? q_band : q_peak;
    if (q_type == 2) q_env *= exp(-q_r * 1.8);
    float q_decay = exp(-q_r * decay * 0.03);
    float q_turb = (fx_fbm(uv * 5.0 + float(seed) * 2.9, 3) - 0.5)
                   * turbulence * 0.6;
    float q_wave = sin(q_dist_px / max(wavelength, 4.0) * 6.2831853
                       - q_phase + q_turb);
    float q_wave2 = sin(q_dist_px / max(wavelength, 4.0) * 6.2831853
                        * secondaryScale - q_phase * 1.35 + 1.7);
    float q_slope = cos(q_dist_px / max(wavelength, 4.0) * 6.2831853
                        - q_phase + q_turb);
    float q_disp = (q_wave + q_wave2 * secondaryAmt * 0.01)
                   * amplitude * q_env * q_decay;
    vec2 q_off = fx_uv(q_wave_dir * q_disp * refraction * 0.01);
    float q_m;
    if (q_type == 3 || q_type == 0) {
        q_m = smoothstep(q_front + revealSoft * 0.004,
                         q_front - revealSoft * 0.004,
                         q_r + q_wave * 0.02);
        q_m = mix(tr_diss(q_t), q_m, 0.8);
    } else {
        q_m = tr_diss(q_t);
        q_m = smoothstep(0.5 - dissolveSoft * 0.005,
                         0.5 + dissolveSoft * 0.005, mix(q_m, q_t, 0.3));
    }
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    float q_ring_fade = q_type == 0
        ? clamp(float(ringCount) * wavelength / max(q_dist_px, 1.0), 0.25, 1.0)
        : 1.0;
    q_off *= q_ring_fade;
    vec4 q_res = tr_clip(uv + q_off, q_m);
    if (blurAmount > 0.5 && q_peak > 0.01) {
        vec4 q_b = fx_straight(fx_blur_src(uv + q_off,
                                           blurAmount * q_peak, 12));
        q_res = tr_mix(q_res, tr_mix(q_b, tr_to(uv + q_off), q_m),
                       clamp(q_peak * 0.6, 0.0, 1.0));
    }
    if (chromaAmount > 0.1) {
        vec2 q_coff = fx_uv(q_wave_dir * chromaAmount * q_env);
        q_res.r = tr_clip(uv + q_off + q_coff, q_m).r;
        q_res.b = tr_clip(uv + q_off - q_coff, q_m).b;
    }
    q_res.rgb *= 1.0 + q_slope * shading * 0.01 * q_env * 0.35;
    float q_spec = pow(max(q_slope, 0.0), 6.0) * specular * 0.01 * q_env;
    q_res.rgb += vec3(0.9, 0.97, 1.0) * q_spec;
    if (foamAmount > 0.1) {
        float q_foam = smoothstep(0.82, 0.99, q_wave)
                       * foamAmount * 0.01 * q_env
                       * (0.5 + fx_noise(uv * 90.0 + float(seed)));
        q_res.rgb = mix(q_res.rgb, max(foamColor.rgb, vec3(0.0)),
                        clamp(q_foam, 0.0, 1.0));
        q_res.a = max(q_res.a, clamp(q_foam, 0.0, 1.0));
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("ripple-transition", "Uni.Ripple Transition", CAT,
         "Water ripple transition with expanding rings and refraction. "
         + NEED_B, "Ripple Transition", VENDOR,
         params(spec, v3="ripple-transition", tail_over={"edgeMode": 1}),
         pr(("Pond Ripple", dict(progress=50)),
            ("Shockwave Ring", dict(progress=50, rippleType=3,
                                    amplitude=55, rippleWidth=30)),
            ("Linear Waves", dict(progress=50, rippleType=1,
                                  wavelength=130)),
            ("Single Drop", dict(progress=50, rippleType=2, amplitude=45)),
            ("Heavy Refraction", dict(progress=50, amplitude=70,
                                      refraction=160, chromaAmount=16)),
            ("Gentle Water", dict(progress=45, amplitude=12, shading=30)),
            ("Foamy Crest", dict(progress=50, foamAmount=80, specular=120)),
            ("Many Rings", dict(progress=50, wavelength=48, ringCount=14)),
            ("Off-Center Drop", dict(progress=50, center=[0.3, 0.35],
                                     rippleType=2)),
            ("Turbulent Water", dict(progress=50, turbulence=80,
                                     secondaryAmt=85)),
            ("Glass Ripple", dict(progress=50, shading=110, specular=180,
                                  blurAmount=2)),
            ("Early Ripple", dict(progress=28, amplitude=50)),
            ("Late Ripple", dict(progress=72, amplitude=50))),
         one(body), margin=160)


# ---------------------------------------------------------------- shape wipe
def shape_wipe():
    spec = [
        E("shape", "Shape", ["Star", "Circle", "Square", "Rectangle",
                             "Ellipse", "Triangle", "Diamond", "Hexagon"], 0),
        I("starPoints", "Star Points", 5, 3, 16),
        F("innerRadius", "Star Inner Radius (%)", 48, 5, 95),
        P("position", "Position", [0.5, 0.5]),
        A("startAngle", "Start Angle", 0),
        F("rotationSpeed", "Rotation Speed (deg)", 45, -720, 720),
        B("reverseShape", "Reverse", False),
        F("edgeSoftness", "Edge Softness (px)", 8, 0, 120),
        B("enableStroke", "Enable Stroke", True),
        C("innerStrokeColor", "Inner Stroke Color", "#FFFFFF"),
        C("outerStrokeColor", "Outer Stroke Color", "#FF8A3D"),
        F("innerStrokeWidth", "Inner Stroke Width (px)", 5, 0, 80),
        F("outerStrokeWidth", "Outer Stroke Width (px)", 10, 0, 120),
        E("strokeBlend", "Stroke Blend Mode", BLEND_OPTS, 0),
        B("strokeGlow", "Stroke Glow", True),
        F("glowIntensity", "Glow Intensity (%)", 90, 0, 400),
        F("glowRadius", "Glow Radius (px)", 26, 0, 200),
        F("glowNoise", "Glow Noise (%)", 25, 0, 100),
        F("shapeAspect", "Shape Aspect", 1.0, 0.25, 4),
        F("cornerRadius", "Corner Radius (px)", 12, 0, 160),
        F("shapeScale", "Shape Scale (%)", 115, 20, 300),
    ]
    body = r"""
float sw_sdf(vec2 q_uv, float q_t) {
    vec2 q_d = (q_uv - position) * vec2(tr_aspect(), 1.0);
    q_d.x /= shapeAspect;
    float q_ang = startAngle + rotationSpeed * 0.0174533 * q_t;
    q_d = fx_rot(q_d, -q_ang);
    float q_grow = reverseShape > 0.5 ? 1.0 - q_t : q_t;
    float q_size = max(q_grow, 0.0) * shapeScale * 0.01 * 0.95;
    int q_shape = int(floor(shape + 0.5));
    float q_r = length(q_d);
    float q_sd;
    if (q_shape == 1) {
        q_sd = q_r - q_size;
    } else if (q_shape == 4) {
        vec2 q_e = q_d / max(vec2(q_size * 1.35, q_size * 0.75), vec2(1e-4));
        q_sd = (length(q_e) - 1.0) * q_size;
    } else if (q_shape == 2 || q_shape == 3) {
        vec2 q_b = q_shape == 2 ? vec2(q_size * 0.78)
                                : vec2(q_size * 1.15, q_size * 0.68);
        vec2 q_q = abs(q_d) - q_b;
        float q_cr = cornerRadius / max(aurea.region.w, 1.0);
        q_sd = length(max(q_q, vec2(0.0)))
               + min(max(q_q.x, q_q.y), 0.0) - q_cr;
    } else {
        float q_a = atan(q_d.y, q_d.x);
        float q_n = q_shape == 0 ? float(starPoints)
                    : (q_shape == 5 ? 3.0 : (q_shape == 6 ? 4.0 : 6.0));
        float q_sector = 6.2831853 / q_n;
        float q_local = abs(fract(q_a / q_sector + 0.5) - 0.5) * q_sector;
        float q_boundary;
        if (q_shape == 0) {
            float q_inner = innerRadius * 0.01;
            q_boundary = mix(1.0, q_inner,
                             smoothstep(0.0, q_sector * 0.5, q_local));
        } else {
            q_boundary = cos(q_sector * 0.5)
                         / max(cos(q_local - q_sector * 0.5), 0.2);
            if (q_shape == 6) q_boundary *= 1.15;
        }
        q_sd = q_r - q_size * q_boundary;
    }
    return q_sd * aurea.region.w;  // approx px
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_sd = sw_sdf(uv, q_t);
    float q_soft = max(edgeSoftness, 0.6);
    float q_m = smoothstep(q_soft, -q_soft, q_sd);
    if (reverseShape > 0.5) q_m = 1.0 - q_m;
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    vec4 q_res = tr_clip(uv, q_m);
    float q_on = smoothstep(0.005, 0.06, q_t) * smoothstep(0.995, 0.94, q_t);
    if (enableStroke > 0.5 && q_on > 0.01) {
        float q_outer = smoothstep(outerStrokeWidth + innerStrokeWidth,
                                   outerStrokeWidth + innerStrokeWidth - 2.0,
                                   abs(q_sd));
        float q_inner = smoothstep(innerStrokeWidth,
                                   max(innerStrokeWidth - 2.0, 0.0),
                                   abs(q_sd));
        vec3 q_sc = mix(max(outerStrokeColor.rgb, vec3(0.0)),
                        max(innerStrokeColor.rgb, vec3(0.0)), q_inner);
        float q_band = max(q_outer, q_inner) * q_on;
        vec3 q_blended = fx_blend(q_res.rgb, q_sc,
                                  gx_blend_mode(strokeBlend));
        q_res.rgb = mix(q_res.rgb, q_blended, clamp(q_band, 0.0, 1.0));
        q_res.a = max(q_res.a, q_band);
    }
    if (strokeGlow > 0.5 && glowIntensity > 0.1) {
        float q_noise = 1.0 + glowNoise * 0.01
                        * (fx_noise(fx_px(uv) * 0.05 + float(seed)
                                    + q_t * 4.0) - 0.5) * 1.6;
        float q_g = exp(-abs(q_sd) / max(glowRadius, 1.0)) * q_on * q_noise;
        vec3 q_gc = mix(max(outerStrokeColor.rgb, vec3(0.0)),
                        max(innerStrokeColor.rgb, vec3(0.0)), 0.5);
        q_res.rgb += q_gc * q_g * glowIntensity * 0.01;
        q_res.a = max(q_res.a, clamp(q_g * glowIntensity * 0.004, 0.0, 1.0));
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("shape-wipe", "Uni.Shape Wipe", CAT,
         "Shape wipe growing a star, circle or rectangle with glowing "
         "stroke. " + NEED_B, "Shape Wipe", VENDOR, params(spec, v3="shape-wipe"),
         pr(("Star Wipe", dict(progress=50)),
            ("Circle Iris", dict(progress=50, shape=1)),
            ("Square Wipe", dict(progress=50, shape=2, rotationSpeed=90)),
            ("Rectangle Wipe", dict(progress=50, shape=3, shapeAspect=1.4)),
            ("Ellipse Iris", dict(progress=50, shape=4)),
            ("Triangle Wipe", dict(progress=50, shape=5, rotationSpeed=120)),
            ("Diamond Wipe", dict(progress=50, shape=6)),
            ("Hexagon Wipe", dict(progress=50, shape=7)),
            ("Many-Point Star", dict(progress=50, starPoints=12,
                                     innerRadius=70)),
            ("Reverse Iris", dict(progress=50, shape=1, reverseShape=True)),
            ("Neon Stroke", dict(progress=50, innerStrokeColor="#BFF3FF",
                                 outerStrokeColor="#FF3DA6",
                                 glowIntensity=220, glowRadius=48)),
            ("Soft Shape", dict(progress=50, edgeSoftness=55,
                                enableStroke=False)),
            ("Off-Center Star", dict(progress=55, position=[0.32, 0.62],
                                     rotationSpeed=180))),
         one(body), margin=128)


# ---------------------------------------------------------------- spin transition
def spin_transition():
    spec = [
        F("spinAmount", "Spin Amount (deg)", 180, 0, 1080),
        E("spinDirection", "Direction", ["Clockwise", "Counter Clockwise"], 0),
        P("center", "Center", [0.5, 0.5]),
        F("zoomOut", "Zoom Out at Cut (%)", 45, 0, 200),
        F("zoomIn", "Incoming Zoom (%)", 45, 0, 200),
        F("scaleCurve", "Scale Curve", 1.3, 0.3, 4),
        F("spinBlur", "Spin Blur (deg)", 28, 0, 180),
        F("dissolveSoft", "Dissolve Softness (%)", 35, 0, 100),
        F("chromaAmount", "Chromatic Fringe (px)", 12, 0, 100),
        F("radialBlur", "Radial Blur (px)", 16, 0, 140),
        F("motionTrail", "Motion Trail (%)", 45, 0, 100),
        F("trailDecay", "Trail Decay", 1.8, 0.3, 5),
        F("minScale", "Minimum Scale (%)", 55, 5, 100),
        F("blurOffset", "Blur Angle Offset (deg)", 0, -90, 90),
        F("highlightStreak", "Highlight Streak (%)", 50, 0, 300),
        F("spinEase", "Spin Ease (%)", 60, 0, 100),
        B("counterRotateB", "Counter-Rotate Incoming", False),
        F("vignetteSpin", "Spin Vignette (%)", 30, 0, 100),
        A("startAngle", "Start Angle", 0),
        F("shakeAmount", "Shake Amount (px)", 0, 0, 60),
        F("focusFalloff", "Focus Falloff (%)", 45, 0, 100),
    ]
    body = r"""
vec2 st_xform(vec2 q_uv, float q_ang, float q_scale) {
    vec2 q_d = (q_uv - center) * vec2(tr_aspect(), 1.0);
    q_d = fx_rot(q_d, q_ang) / max(q_scale, 0.03);
    return center + q_d / vec2(tr_aspect(), 1.0);
}
vec4 st_sample(vec2 q_uv, float q_t, float q_m, float q_extra_ang) {
    float q_dir = int(floor(spinDirection + 0.5)) == 0 ? 1.0 : -1.0;
    float q_spin = spinAmount * 0.0174533 * q_dir;
    float q_eased = mix(q_t, q_t * q_t * (3.0 - 2.0 * q_t),
                        spinEase * 0.01);
    float q_peak = tr_peak(q_t);
    float q_ang_a = startAngle + q_spin * q_eased + q_extra_ang;
    float q_ang_b = startAngle
                    - q_spin * (1.0 - q_eased)
                      * (counterRotateB > 0.5 ? -1.0 : 1.0)
                    + q_extra_ang;
    float q_scale_a = mix(1.0, max(minScale * 0.01,
                                   1.0 - zoomOut * 0.01),
                          pow(q_peak, scaleCurve));
    float q_scale_b = mix(1.0, max(minScale * 0.01,
                                   1.0 - zoomIn * 0.01),
                          pow(q_peak, scaleCurve));
    if (zoomOut < 0.1) q_scale_a = 1.0 + q_peak * 0.2;
    if (zoomIn < 0.1) q_scale_b = 1.0 + q_peak * 0.2;
    vec2 q_shake = vec2(fx_hash(vec2(floor(aurea.time.y), float(seed))),
                        fx_hash(vec2(float(seed), floor(aurea.time.y))))
                   - 0.5;
    vec2 q_suv = q_uv + fx_uv(q_shake * shakeAmount * q_peak);
    vec4 q_a = tr_from(st_xform(q_suv, q_ang_a, q_scale_a));
    vec4 q_b = tr_to(st_xform(q_suv, q_ang_b, q_scale_b));
    return tr_mix(q_a, q_b, q_m);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    float q_blur_ang = spinBlur * 0.0174533 * q_peak;
    vec4 q_res = st_sample(uv, q_t, q_m, blurOffset * 0.0174533 * q_peak);
    if (q_blur_ang > 0.002 || motionTrail > 0.1) {
        vec4 q_sum = q_res; float q_w = 1.0;
        int q_taps = 14;
        for (int q_i = 1; q_i <= 14; ++q_i) {
            float q_f = float(q_i) / float(q_taps);
            float q_ang = (q_f - 0.5) * q_blur_ang
                          + blurOffset * 0.0174533 * q_peak;
            float q_trail_t = clamp(q_t - q_f * 0.16
                                    * motionTrail * 0.01, 0.0, 1.0);
            float q_wt = exp(-trailDecay * q_f)
                         * (0.35 + focusFalloff * 0.01);
            q_sum += st_sample(uv, q_trail_t, q_m, q_ang) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / q_w;
    }
    if (radialBlur > 0.5 && q_peak > 0.01) {
        vec2 q_d = uv - center;
        vec4 q_sum = q_res; float q_w = 1.0;
        for (int q_i = 1; q_i <= 6; ++q_i) {
            float q_f = float(q_i) / 6.0;
            vec2 q_suv = uv + q_d * radialBlur * 0.0016 * q_f * q_peak;
            float q_wt = exp(-2.0 * q_f);
            q_sum += st_sample(q_suv, q_t, q_m, 0.0) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / q_w;
    }
    if (chromaAmount > 0.1) {
        vec2 q_d = (uv - center) * vec2(tr_aspect(), 1.0);
        vec2 q_off = fx_uv(normalize(q_d + vec2(1e-5))
                           * chromaAmount * q_peak);
        q_res.r = st_sample(uv + q_off, q_t, q_m, 0.0).r;
        q_res.b = st_sample(uv - q_off, q_t, q_m, 0.0).b;
    }
    if (highlightStreak > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(uv, 40.0, 14));
        float q_k = gx_softknee(fx_luma(q_b.rgb), 0.42, 0.5);
        q_res.rgb += q_b.rgb * q_k * highlightStreak * 0.01 * q_peak;
    }
    float q_r = length((uv - center) * vec2(tr_aspect(), 1.0));
    q_res.rgb *= 1.0 - vignetteSpin * 0.01 * q_peak
                 * smoothstep(0.35, 1.05, q_r);
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("spin-transition", "Uni.Spin Transition", CAT,
         "Spinning zoom transition with angular motion blur and trails. "
         + NEED_B, "Spin Transition", VENDOR,
         params(spec, v3="spin-transition", tail_over={"edgeMode": 1}),
         pr(("Half Spin", dict(progress=50)),
            ("Full Spin", dict(progress=50, spinAmount=360, spinBlur=55)),
            ("Counter Spin", dict(progress=50, spinDirection=1)),
            ("Counter-Rotate B", dict(progress=50, counterRotateB=True,
                                      spinAmount=270)),
            ("Zoom Spin", dict(progress=50, zoomOut=85, zoomIn=85,
                               minScale=25)),
            ("Subtle Turn", dict(progress=45, spinAmount=55, spinBlur=10)),
            ("Trail Spin", dict(progress=50, motionTrail=95, trailDecay=0.8)),
            ("Chroma Spin", dict(progress=50, chromaAmount=38)),
            ("Off-Center Spin", dict(progress=50, center=[0.35, 0.6])),
            ("Shaky Spin", dict(progress=50, shakeAmount=22)),
            ("Early Spin", dict(progress=28, spinAmount=270)),
            ("Late Spin", dict(progress=72, spinAmount=270)),
            ("Streak Spin", dict(progress=50, highlightStreak=160,
                                 radialBlur=55))),
         one(body), margin=192)


# ---------------------------------------------------------------- color stripe
def stripe_wipe():
    spec = [
        E("stripeStyle", "Style", ["Color Stripes", "Blinds",
                                   "Stagger Wipe", "Alternate Bars"], 0),
        E("direction", "Direction",
          ["Right", "Left", "Down", "Up", "Diagonal"], 0),
        I("tiles", "Tiles / Stripes", 9, 1, 64),
        F("stagger", "Stagger (%)", 55, 0, 100),
        E("order", "Order", ["Sequential", "Center Out", "Edges In",
                             "Random", "Alternate"], 0),
        B("alternateDir", "Alternate Direction", False),
        F("feather", "Feather (%)", 18, 0, 100),
        F("borderWidth", "Border Width (px)", 3, 0, 60),
        C("borderColor", "Border Color", "#FFFFFF"),
        C("stripeColor1", "Stripe Color 1", "#FF8A3D"),
        C("stripeColor2", "Stripe Color 2", "#3DA6FF"),
        C("stripeColor3", "Stripe Color 3", "#FF3DA6"),
        F("colorAmount", "Color Amount (%)", 65, 0, 100),
        F("flipShading", "Blinds Flip Shading (%)", 65, 0, 200),
        F("dollyZoom", "Dolly Zoom (%)", 22, 0, 150),
        F("motionBlur", "Motion Blur (px)", 18, 0, 160),
        F("gapWidth", "Gap Width (%)", 8, 0, 60),
        F("skewAngle", "Skew Angle (deg)", 0, -60, 60),
        F("lightIntensity", "Light Intensity (%)", 55, 0, 200),
        F("shadowAmount", "Shadow Amount (%)", 40, 0, 100),
        F("revealSoft", "Reveal Softness (%)", 25, 0, 100),
    ]
    body = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    int q_style = int(floor(stripeStyle + 0.5));
    int q_dir = int(floor(direction + 0.5));
    vec2 q_axis = q_dir == 0 ? vec2(1.0, 0.0)
                  : q_dir == 1 ? vec2(-1.0, 0.0)
                  : q_dir == 2 ? vec2(0.0, 1.0)
                  : q_dir == 3 ? vec2(0.0, -1.0)
                  : normalize(vec2(1.0, 0.65));
    vec2 q_perp = vec2(-q_axis.y, q_axis.x);
    vec2 q_c = uv - 0.5;
    q_c += q_perp * dot(q_c, q_axis) * tan(skewAngle * 0.0174533) * 0.4;
    float q_across = dot(q_c, q_perp) + 0.5;
    float q_along = dot(q_c, q_axis) + 0.5;
    float q_tile_f = q_across * float(tiles);
    float q_tile = floor(q_tile_f);
    float q_tile_frac = fract(q_tile_f);
    float q_order_v;
    int q_order = int(floor(order + 0.5));
    float q_norm = float(tiles) > 1.0 ? q_tile / (float(tiles) - 1.0) : 0.5;
    if (q_order == 1) q_order_v = abs(q_norm - 0.5) * 2.0;
    else if (q_order == 2) q_order_v = 1.0 - abs(q_norm - 0.5) * 2.0;
    else if (q_order == 3) q_order_v = fx_hash(vec2(q_tile, float(seed)));
    else if (q_order == 4) q_order_v = mod(q_tile, 2.0) * 0.7
                                       + q_norm * 0.3;
    else q_order_v = q_norm;
    float q_stagger = stagger * 0.01;
    float q_local = clamp((q_t - q_order_v * q_stagger * 0.75)
                          / max(1.0 - q_stagger * 0.75, 0.05), 0.0, 1.0);
    float q_alt = (alternateDir > 0.5 || q_style == 3)
                  && mod(q_tile, 2.0) > 0.5 ? 1.0 : 0.0;
    float q_pos = q_alt > 0.5 ? 1.0 - q_along : q_along;
    float q_feather = 0.01 + feather * 0.004 + revealSoft * 0.002;
    float q_m;
    if (q_style == 1) {
        q_m = smoothstep(0.35, 0.65, q_local);
    } else {
        q_m = smoothstep(q_local + q_feather, q_local - q_feather, q_pos);
    }
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    float q_zoom = 1.0 + dollyZoom * 0.01 * q_peak;
    vec2 q_suv = 0.5 + (uv - 0.5) / q_zoom;
    vec4 q_res = tr_clip(q_suv, q_m);
    if (motionBlur > 0.5 && q_peak > 0.01) {
        vec4 q_sum = q_res; float q_w = 1.0;
        for (int q_i = 1; q_i <= 10; ++q_i) {
            float q_f = float(q_i) / 10.0 - 0.5;
            vec2 q_off = fx_uv(q_axis * motionBlur * q_f * q_peak);
            float q_wt = exp(-3.0 * abs(q_f));
            q_sum += tr_clip(q_suv + q_off, q_m) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / q_w;
    }
    float q_front_d = abs(q_pos - q_local);
    if (q_style == 0 || q_style == 3) {
        int q_ci = int(mod(q_tile, 3.0));
        vec3 q_sc = q_ci == 0 ? max(stripeColor1.rgb, vec3(0.0))
                    : q_ci == 1 ? max(stripeColor2.rgb, vec3(0.0))
                    : max(stripeColor3.rgb, vec3(0.0));
        float q_band = exp(-q_front_d * (9.0 - feather * 0.05))
                       * q_peak;
        q_res.rgb = mix(q_res.rgb, q_sc,
                        clamp(q_band * colorAmount * 0.01, 0.0, 1.0));
        q_res.a = max(q_res.a, clamp(q_band * colorAmount * 0.01,
                                     0.0, 1.0));
    }
    if (q_style == 1) {
        float q_flip = sin(q_local * 3.14159265);
        float q_shade = 1.0 - flipShading * 0.01 * q_flip
                        * (0.35 + 0.65 * abs(q_tile_frac - 0.5) * 2.0);
        q_res.rgb *= max(q_shade, 0.05);
        q_res.rgb *= 1.0 + lightIntensity * 0.01 * q_flip
                     * smoothstep(0.5, 0.0, q_tile_frac) * 0.5;
        q_res.rgb *= 1.0 - shadowAmount * 0.01 * q_flip
                     * smoothstep(0.5, 1.0, q_tile_frac) * 0.7;
    }
    float q_gap = smoothstep(0.0, gapWidth * 0.01 + 0.001,
                             min(q_tile_frac, 1.0 - q_tile_frac));
    q_res.rgb *= mix(1.0, q_gap, q_peak * 0.85);
    if (borderWidth > 0.05) {
        float q_b = smoothstep(borderWidth / max(aurea.region.w, 1.0) * 2.0,
                               0.0, q_front_d) * q_peak;
        q_res.rgb = mix(q_res.rgb, max(borderColor.rgb, vec3(0.0)),
                        clamp(q_b, 0.0, 1.0));
        q_res.a = max(q_res.a, q_b);
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("stripe-wipe", "Uni.Color Stripe", CAT,
         "Color stripe and blinds transition with staggered tiles. "
         + NEED_B, "Color Stripe", VENDOR, params(spec, v3="stripe-wipe"),
         pr(("Color Stripes", dict(progress=50)),
            ("Blinds Flip", dict(progress=50, stripeStyle=1, tiles=7)),
            ("Stagger Wipe", dict(progress=50, stripeStyle=2, tiles=14,
                                  colorAmount=0)),
            ("Alternate Bars", dict(progress=50, stripeStyle=3, tiles=10)),
            ("Vertical Stripes", dict(progress=50, direction=2)),
            ("Diagonal Stripes", dict(progress=50, direction=4,
                                      skewAngle=18)),
            ("Center Out", dict(progress=50, order=1)),
            ("Random Tiles", dict(progress=50, order=3, tiles=18)),
            ("Mono Stripes", dict(progress=50, stripeColor1="#FFFFFF",
                                  stripeColor2="#888888",
                                  stripeColor3="#222222")),
            ("Neon Stripes", dict(progress=50, stripeColor1="#00F5FF",
                                  stripeColor2="#FF00E5",
                                  stripeColor3="#B6FF00", colorAmount=90)),
            ("Fine Blinds", dict(progress=50, stripeStyle=1, tiles=24)),
            ("Early Stripes", dict(progress=28)),
            ("Late Stripes", dict(progress=72, order=2))),
         one(body), margin=128)


# ---------------------------------------------------------------- swish pan
def swish_pan():
    spec = [
        E("direction", "Direction", ["Right", "Left", "Down", "Up",
                                     "Diagonal"], 0),
        A("panAngle", "Pan Angle", 90),
        F("blurAmount", "Blur Amount (px)", 150, 0, 600),
        F("travel", "Travel Distance (%)", 115, 10, 300),
        F("exposureA", "Outgoing Exposure (stops)", 0.35, -2, 3),
        F("exposureB", "Incoming Exposure (stops)", 0.35, -2, 3),
        F("overlap", "Overlap (%)", 45, 0, 100),
        F("blurCurve", "Blur Curve", 1.4, 0.3, 4),
        F("chromaAmount", "Chromatic Fringe (px)", 10, 0, 80),
        F("streakAmount", "Highlight Streak (%)", 70, 0, 300),
        F("crossSmear", "Cross Smear (px)", 14, 0, 160),
        F("rollAmount", "Camera Roll (deg)", 3, -45, 45),
        F("zoomPunch", "Zoom Punch (%)", 14, 0, 120),
        F("dissolveSoft", "Dissolve Softness (%)", 35, 0, 100),
        F("shakeAmount", "Shake Amount (px)", 5, 0, 80),
        F("shakeFreq", "Shake Frequency", 3.0, 0, 20),
        F("colorFringe", "Color Fringe (%)", 35, 0, 100),
        F("blurQualityAmt", "Blur Samples (%)", 100, 10, 100),
        B("useAngle", "Use Pan Angle", False),
        F("edgeGlow", "Edge Glow (%)", 25, 0, 200),
        F("panBias", "Pan Bias (%)", 50, 0, 100),
    ]
    body = r"""
vec4 sp_sample(vec2 q_uv, float q_t, float q_m) {
    int q_dir_i = int(floor(direction + 0.5));
    vec2 q_dir = useAngle > 0.5 ? fx_dir(panAngle)
                 : q_dir_i == 0 ? vec2(1.0, 0.0)
                 : q_dir_i == 1 ? vec2(-1.0, 0.0)
                 : q_dir_i == 2 ? vec2(0.0, 1.0)
                 : q_dir_i == 3 ? vec2(0.0, -1.0)
                 : normalize(vec2(1.0, 0.6));
    float q_peak = tr_peak(q_t);
    float q_trav = travel * 0.01;
    float q_bias = panBias * 0.01;
    float q_off_a = -q_t * q_trav * mix(1.25, 0.75, q_bias);
    float q_off_b = (1.0 - q_t) * q_trav * mix(0.75, 1.25, q_bias);
    float q_roll = rollAmount * 0.0174533 * q_peak;
    vec2 q_c = fx_rot(q_uv - 0.5, q_roll) / (1.0 + zoomPunch * 0.01 * q_peak)
               + 0.5;
    vec2 q_shake = vec2(fx_noise(vec2(aurea.time.x * shakeFreq,
                                     float(seed))),
                        fx_noise(vec2(float(seed),
                                      aurea.time.x * shakeFreq))) - 0.5;
    q_c += fx_uv(q_shake * shakeAmount * 2.0 * q_peak);
    vec2 q_uv_a = q_c - q_dir * q_off_a * vec2(1.0, 1.0);
    vec2 q_uv_b = q_c - q_dir * q_off_b * vec2(1.0, 1.0);
    vec4 q_a = tr_from(q_uv_a);
    vec4 q_b = tr_to(q_uv_b);
    q_a.rgb *= exp2(exposureA * q_peak);
    q_b.rgb *= exp2(exposureB * q_peak);
    float q_mix_m = mix(q_m, smoothstep(0.5 - overlap * 0.005,
                                       0.5 + overlap * 0.005, q_t), 0.6);
    return tr_mix(q_a, q_b, q_mix_m);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    int q_dir_i = int(floor(direction + 0.5));
    vec2 q_dir = useAngle > 0.5 ? fx_dir(panAngle)
                 : q_dir_i == 0 ? vec2(1.0, 0.0)
                 : q_dir_i == 1 ? vec2(-1.0, 0.0)
                 : q_dir_i == 2 ? vec2(0.0, 1.0)
                 : q_dir_i == 3 ? vec2(0.0, -1.0)
                 : normalize(vec2(1.0, 0.6));
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_blur = blurAmount * pow(q_peak, blurCurve);
    vec4 q_res = sp_sample(uv, q_t, q_m);
    if (q_blur > 0.5) {
        vec4 q_sum = vec4(0.0); float q_w = 0.0;
        int q_taps = int(clamp(blurQualityAmt * 0.28, 4.0, 28.0));
        for (int q_i = 0; q_i < 28; ++q_i) {
            if (q_i >= q_taps) break;
            float q_f = float(q_i) / max(float(q_taps - 1), 1.0) - 0.5;
            vec2 q_off = fx_uv(q_dir * q_blur * q_f
                               + q_perp * crossSmear * q_peak
                                 * sin(q_f * 12.0));
            float q_wt = exp(-3.2 * q_f * q_f);
            q_sum += sp_sample(uv + q_off, q_t, q_m) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / max(q_w, 1e-5);
    }
    if (chromaAmount > 0.1) {
        vec2 q_off = fx_uv(q_dir * chromaAmount * q_peak);
        q_res.r = sp_sample(uv + q_off, q_t, q_m).r;
        q_res.b = sp_sample(uv - q_off, q_t, q_m).b;
        q_res.rgb = gx_sat(q_res.rgb,
                           1.0 + colorFringe * 0.01 * q_peak * 0.5);
    }
    if (streakAmount > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(uv, 46.0, 14));
        float q_k = gx_softknee(fx_luma(q_b.rgb), 0.4, 0.5);
        q_res.rgb += q_b.rgb * q_k * streakAmount * 0.01 * q_peak;
    }
    if (edgeGlow > 0.1) {
        float q_e = smoothstep(0.42, 0.5, abs(dot(uv - 0.5, q_dir)));
        q_res.rgb += vec3(1.0, 0.95, 0.88) * q_e * edgeGlow * 0.01
                     * q_peak * 0.5;
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("swish-pan", "Uni.Swish Pan", CAT,
         "Fast camera swish pan with directional motion blur and exposure "
         "lift. " + NEED_B, "Swish Pan", VENDOR,
         params(spec, v3="swish-pan", tail_over={"edgeMode": 1}),
         pr(("Pan Right", dict(progress=50)),
            ("Pan Left", dict(progress=50, direction=1)),
            ("Pan Down", dict(progress=50, direction=2)),
            ("Pan Up", dict(progress=50, direction=3)),
            ("Diagonal Whip", dict(progress=50, direction=4, rollAmount=7)),
            ("Custom Angle", dict(progress=50, useAngle=True, panAngle=35)),
            ("Extreme Whip", dict(progress=50, blurAmount=340, travel=170)),
            ("Subtle Pan", dict(progress=45, blurAmount=70, travel=70)),
            ("Bright Whip", dict(progress=50, exposureA=1.1, exposureB=1.1,
                                 streakAmount=150)),
            ("Dark Whip", dict(progress=50, exposureA=-0.7, exposureB=-0.7)),
            ("Shaky Pan", dict(progress=50, shakeAmount=26, shakeFreq=7)),
            ("Early Pan", dict(progress=28, blurAmount=220)),
            ("Late Pan", dict(progress=72, blurAmount=220))),
         one(body), margin=256)


# ---------------------------------------------------------------- VHS transition
def vhs_transition():
    spec = [
        E("transType", "Transition Type",
          ["Slide Down", "Slide Up", "Wipe", "Cut", "Dissolve"], 0),
        E("noiseType", "Tape Noise Type",
          ["None", "Color Noise", "Bad Tracking", "Very Bad Tracking",
           "Degauss"], 2),
        F("tapeNoise", "Tape Noise (%)", 65, 0, 200),
        F("tapeDistortion", "Tape Distortion", 140, -500, 500),
        F("randomNoise", "Random Noise (%)", 35, 0, 100),
        B("enableStroke", "Enable Stroke", True),
        F("strokeWidth", "Stroke Width (px)", 14, 0, 90),
        C("strokeColor", "Stroke Color", "#1B2A6B"),
        B("wrinkle", "Wrinkle Distortion", True),
        F("wrinkleSize", "Wrinkle Size (%)", 12, 0, 20),
        F("frameJitter", "Frame Jitter (px)", 7, 0, 40),
        F("skew", "Skew (%)", 35, -100, 100),
        B("monochrome", "Monochrome", False),
        E("frameStyle", "Frame Style", ["Original", "4:3"], 0),
        F("chromaBleed", "Chroma Bleed (px)", 9, 0, 60),
        F("colorLoss", "Color Loss (%)", 45, 0, 100),
        F("trackingBand", "Tracking Band (%)", 55, 0, 100),
        F("headSwitch", "Head Switch Noise (%)", 50, 0, 100),
        F("scanlines", "Scanlines (%)", 35, 0, 100),
        F("rollAmount", "Vertical Roll (%)", 40, 0, 100),
        F("flickerAmt", "Brightness Flicker (%)", 30, 0, 100),
    ]
    body = r"""
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    int q_type = int(floor(transType + 0.5));
    int q_noise_type = int(floor(noiseType + 0.5));
    float q_frame = floor(aurea.time.y);
    vec2 q_uv = uv;
    q_uv.x += (uv.y - 0.5) * skew * 0.0012 * q_peak;
    vec2 q_jitter = vec2(fx_hash(vec2(q_frame, float(seed))),
                         fx_hash(vec2(float(seed), q_frame))) - 0.5;
    q_uv += fx_uv(q_jitter * frameJitter * 2.0 * q_peak);
    float q_roll = rollAmount * 0.01 * q_peak
                   * sin(q_t * 6.2831853);
    q_uv.y = fract(q_uv.y + q_roll * 0.35);
    float q_band_y = fract(0.85 - q_t * 1.1);
    float q_band = exp(-pow((uv.y - q_band_y) * 7.0, 2.0));
    float q_dist = tapeDistortion * 0.00045 * q_peak;
    q_uv.x += sin(uv.y * 46.0 + q_frame * 0.7) * q_dist * (0.35 + q_band);
    if (q_noise_type >= 2 && q_noise_type <= 3) {
        float q_row = floor(uv.y * 90.0);
        float q_tear = step(0.93 - float(q_noise_type) * 0.03,
                            fx_hash(vec2(q_row, q_frame + float(seed))));
        q_uv.x += q_tear * (fx_hash(vec2(q_row, 3.0)) - 0.5)
                  * 0.16 * q_peak * tapeNoise * 0.01;
    }
    if (wrinkle > 0.5) {
        float q_wy = fract(q_t * 1.3 + 0.1);
        float q_w = exp(-pow((uv.y - q_wy)
                             / max(wrinkleSize * 0.01, 0.01), 2.0));
        q_uv.x += q_w * 0.035 * q_peak
                  * sin(uv.x * 26.0 + q_frame * 0.4);
        q_uv.y += q_w * 0.012 * q_peak;
    }
    float q_boundary;
    float q_m;
    if (q_type == 0) {
        q_boundary = q_t * 1.15 - 0.075;
        q_m = smoothstep(q_boundary + 0.012, q_boundary - 0.012, uv.y);
    } else if (q_type == 1) {
        q_boundary = 1.075 - q_t * 1.15;
        q_m = smoothstep(q_boundary - 0.012, q_boundary + 0.012, uv.y);
    } else if (q_type == 2) {
        q_boundary = q_t;
        q_m = smoothstep(q_boundary + 0.01, q_boundary - 0.01, uv.x);
    } else if (q_type == 3) {
        q_boundary = 0.5;
        q_m = step(0.5, q_t);
    } else {
        q_boundary = q_t;
        q_m = tr_diss(q_t);
    }
    if (q_t < 0.01) q_m = 0.0;
    if (q_t > 0.99) q_m = 1.0;
    vec4 q_res = tr_clip(q_uv, q_m);
    if (chromaBleed > 0.1) {
        vec2 q_off = fx_uv(vec2(chromaBleed * (0.4 + q_peak), 0.0));
        q_res.r = tr_clip(q_uv + q_off, q_m).r;
        q_res.b = tr_clip(q_uv - q_off, q_m).b;
        vec3 q_chroma = vec3(fx_luma(q_res.rgb));
        q_res.rgb = mix(q_res.rgb,
                        q_chroma + (q_res.rgb - q_chroma) * 0.55,
                        clamp(q_peak, 0.0, 1.0));
    }
    q_res.rgb = gx_sat(q_res.rgb, 1.0 - colorLoss * 0.01 * q_peak * 0.8);
    if (monochrome > 0.5) {
        q_res.rgb = mix(q_res.rgb, vec3(fx_luma(q_res.rgb)), q_peak);
    }
    if (q_noise_type == 4) {
        vec2 q_d = (uv - 0.5) * vec2(tr_aspect(), 1.0);
        float q_hue = (1.0 - length(q_d)) * 160.0 * q_peak;
        q_res.rgb = gx_hue(q_res.rgb, q_hue);
        q_res.rgb = gx_sat(q_res.rgb, 1.0 + q_peak * 0.7);
    }
    float q_noise_amt = tapeNoise * 0.01 * q_peak;
    if (q_noise_type == 1) {
        vec3 q_cn = vec3(fx_hash(floor(fx_px(uv) * 0.35) + q_frame),
                         fx_hash(floor(fx_px(uv) * 0.35) + q_frame + 9.0),
                         fx_hash(floor(fx_px(uv) * 0.35) + q_frame + 18.0));
        q_res.rgb = mix(q_res.rgb, q_cn, clamp(q_noise_amt * 0.5, 0.0, 1.0));
    }
    float q_track = q_band * trackingBand * 0.01 * q_peak;
    float q_snow = fx_hash(floor(fx_px(uv) * vec2(0.6, 1.4)) + q_frame * 7.0);
    q_res.rgb = mix(q_res.rgb, vec3(q_snow),
                    clamp(q_track * 0.75, 0.0, 1.0));
    float q_head = smoothstep(0.94, 1.0, uv.y) * headSwitch * 0.01 * q_peak;
    q_res.rgb = mix(q_res.rgb, vec3(q_snow * 0.8),
                    clamp(q_head, 0.0, 1.0));
    if (randomNoise > 0.1) {
        float q_rn = fx_hash(floor(fx_px(uv)) + q_frame * 3.1) - 0.5;
        q_res.rgb = max(q_res.rgb + q_rn * randomNoise * 0.005 * q_peak,
                        vec3(0.0));
    }
    if (scanlines > 0.1) {
        float q_sl = 0.5 + 0.5 * sin(fx_px(uv).y * 3.14159265);
        q_res.rgb *= 1.0 - scanlines * 0.01 * q_peak * q_sl * 0.55;
    }
    q_res.rgb *= 1.0 + flickerAmt * 0.01 * q_peak
                 * (fx_hash(vec2(q_frame, 8.0)) - 0.5) * 0.9;
    if (enableStroke > 0.5 && q_type <= 2) {
        float q_sd = q_type == 2 ? abs(uv.x - q_boundary)
                                 : abs(uv.y - q_boundary);
        float q_band_w = strokeWidth / max(aurea.region.w, 1.0);
        float q_stroke = smoothstep(q_band_w, q_band_w * 0.4, q_sd)
                         * smoothstep(0.01, 0.08, q_t)
                         * smoothstep(0.99, 0.92, q_t);
        q_res.rgb = mix(q_res.rgb, max(strokeColor.rgb, vec3(0.0)),
                        clamp(q_stroke, 0.0, 1.0));
        q_res.a = max(q_res.a, q_stroke);
    }
    if (int(floor(frameStyle + 0.5)) == 1) {
        float q_half = 0.5 * (4.0 / 3.0) / max(tr_aspect(), 0.01);
        float q_inside = smoothstep(q_half + 0.004, q_half - 0.004,
                                    abs(uv.x - 0.5));
        q_res.rgb *= mix(0.04, 1.0, q_inside);
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("vhs-transition", "Uni.VHS Transition", CAT,
         "Recorded-over VHS transition with tracking errors and tape "
         "noise. " + NEED_B, "VHS Transition", VENDOR, params(spec, v3="vhs-transition"),
         pr(("Bad Tracking", dict(progress=50)),
            ("Very Bad Tracking", dict(progress=50, noiseType=3,
                                       tapeNoise=130, tapeDistortion=320)),
            ("Color Noise", dict(progress=50, noiseType=1, tapeNoise=110)),
            ("Degauss", dict(progress=50, noiseType=4)),
            ("Slide Up", dict(progress=50, transType=1)),
            ("Wipe Cut", dict(progress=50, transType=2)),
            ("Hard Cut Glitch", dict(progress=50, transType=3,
                                     noiseType=3)),
            ("Mono Tape", dict(progress=50, monochrome=True)),
            ("4:3 Frame", dict(progress=50, frameStyle=1)),
            ("Red Stroke", dict(progress=50, strokeColor="#C40000",
                                strokeWidth=26)),
            ("Clean Tape", dict(progress=45, tapeNoise=25,
                                randomNoise=12, scanlines=15)),
            ("Destroyed Tape", dict(progress=50, tapeNoise=180,
                                    randomNoise=85, frameJitter=24,
                                    skew=80)),
            ("Early Roll", dict(progress=30, rollAmount=85))),
         one(body), margin=160)


# ---------------------------------------------------------------- zoom transition
def zoom_transition():
    spec = [
        E("zoomDirection", "Direction",
          ["Zoom In", "Zoom Out", "Zoom Through"], 0),
        F("zoomAmount", "Zoom Amount (%)", 160, 0, 500),
        P("center", "Center", [0.5, 0.5]),
        F("zoomBlur", "Zoom Blur (px)", 60, 0, 300),
        F("dissolveSoft", "Dissolve Softness (%)", 35, 0, 100),
        F("chromaAmount", "Chromatic Fringe (px)", 14, 0, 120),
        F("radialBlur", "Radial Blur (%)", 60, 0, 100),
        F("scaleCurve", "Scale Curve", 1.5, 0.3, 5),
        F("rotationAmount", "Rotation (deg)", 0, -180, 180),
        F("focusFalloff", "Focus Falloff (%)", 50, 0, 100),
        F("vignetteZoom", "Zoom Vignette (%)", 35, 0, 100),
        F("streakAmount", "Highlight Streak (%)", 65, 0, 300),
        F("highlightBloom", "Highlight Bloom (%)", 45, 0, 300),
        F("zoomScaleA", "Outgoing Scale (%)", 100, 10, 400),
        F("zoomScaleB", "Incoming Scale (%)", 100, 10, 400),
        F("shakeAmount", "Shake Amount (px)", 0, 0, 80),
        F("fovWarp", "FOV Warp (%)", 35, 0, 150),
        F("blurSamples", "Blur Samples (%)", 100, 10, 100),
        B("counterZoom", "Counter-Zoom Incoming", False),
        F("edgeGlow", "Edge Glow (%)", 20, 0, 200),
        A("chromaAngle", "Chroma Angle", 0),
    ]
    body = r"""
vec2 zt_xform(vec2 q_uv, float q_scale, float q_rot) {
    vec2 q_d = (q_uv - center) * vec2(tr_aspect(), 1.0);
    float q_r2 = dot(q_d, q_d);
    q_d *= 1.0 - fovWarp * 0.01 * 0.25 * q_r2;
    q_d = fx_rot(q_d, q_rot) / max(q_scale, 0.03);
    return center + q_d / vec2(tr_aspect(), 1.0);
}
vec4 zt_sample(vec2 q_uv, float q_t, float q_m, float q_blur_f) {
    int q_dir = int(floor(zoomDirection + 0.5));
    float q_peak = tr_peak(q_t);
    float q_z = zoomAmount * 0.01;
    float q_curve = pow(q_peak, scaleCurve);
    float q_scale_a;
    float q_scale_b;
    if (q_dir == 0) {
        q_scale_a = 1.0 + q_z * q_curve;
        q_scale_b = 1.0 / (1.0 + q_z * 0.55 * (1.0 - q_t));
    } else if (q_dir == 1) {
        q_scale_a = 1.0 / (1.0 + q_z * q_curve);
        q_scale_b = 1.0 + q_z * 0.55 * (1.0 - q_t);
    } else {
        q_scale_a = 1.0 + q_z * smoothstep(0.0, 0.55, q_t);
        q_scale_b = 1.0 / (1.0 + q_z * smoothstep(1.0, 0.45, q_t));
    }
    if (counterZoom > 0.5) q_scale_b = 1.0 / max(q_scale_b, 0.05)
                                       * (1.0 - q_peak * 0.4) + q_peak * 0.4;
    q_scale_a *= zoomScaleA * 0.01;
    q_scale_b *= zoomScaleB * 0.01;
    q_scale_a = mix(q_scale_a, 1.0, q_blur_f * radialBlur * 0.004);
    q_scale_b = mix(q_scale_b, 1.0, q_blur_f * radialBlur * 0.004);
    float q_rot = rotationAmount * 0.0174533 * q_peak;
    vec2 q_shake = vec2(fx_hash(vec2(floor(aurea.time.y), float(seed))),
                        fx_hash(vec2(float(seed), floor(aurea.time.y))))
                   - 0.5;
    vec2 q_suv = q_uv + fx_uv(q_shake * shakeAmount * q_peak);
    vec4 q_a = tr_from(zt_xform(q_suv, q_scale_a, q_rot));
    vec4 q_b = tr_to(zt_xform(q_suv, q_scale_b, -q_rot * 0.7));
    return tr_mix(q_a, q_b, q_m);
}
vec4 aurea_main(vec2 uv) {
    float q_t = tr_t();
    float q_peak = tr_peak(q_t);
    float q_m = tr_diss(q_t);
    q_m = smoothstep(0.5 - dissolveSoft * 0.005, 0.5 + dissolveSoft * 0.005,
                     mix(q_m, q_t, 0.3));
    vec4 q_res = zt_sample(uv, q_t, q_m, 0.0);
    if (zoomBlur > 0.5 && q_peak > 0.01) {
        vec4 q_sum = q_res; float q_w = 1.0;
        int q_taps = int(clamp(blurSamples * 0.2, 4.0, 20.0));
        vec2 q_d = uv - center;
        for (int q_i = 1; q_i <= 20; ++q_i) {
            if (q_i > q_taps) break;
            float q_f = float(q_i) / float(q_taps);
            vec2 q_suv = uv + q_d * zoomBlur * 0.0016 * q_f * q_peak
                         * (0.4 + focusFalloff * 0.01);
            float q_wt = exp(-2.4 * q_f);
            q_sum += zt_sample(q_suv, q_t, q_m, q_f) * q_wt;
            q_w += q_wt;
        }
        q_res = q_sum / q_w;
    }
    if (chromaAmount > 0.1) {
        vec2 q_d = (uv - center) * vec2(tr_aspect(), 1.0);
        vec2 q_off = fx_uv(normalize(q_d + vec2(1e-5))
                           * chromaAmount * q_peak
                           + fx_dir(chromaAngle) * chromaAmount
                             * q_peak * 0.3);
        q_res.r = zt_sample(uv + q_off, q_t, q_m, 0.0).r;
        q_res.b = zt_sample(uv - q_off, q_t, q_m, 0.0).b;
    }
    if (streakAmount > 0.1 || highlightBloom > 0.1) {
        vec4 q_b = fx_straight(fx_blur_src(uv, 44.0, 14));
        float q_k = gx_softknee(fx_luma(q_b.rgb), 0.4, 0.5);
        q_res.rgb += q_b.rgb * q_k
                     * (streakAmount + highlightBloom) * 0.01
                     * q_peak * 0.7;
    }
    float q_r = length((uv - center) * vec2(tr_aspect(), 1.0));
    q_res.rgb *= 1.0 - vignetteZoom * 0.01 * q_peak
                 * smoothstep(0.35, 1.05, q_r);
    if (edgeGlow > 0.1) {
        float q_e = smoothstep(0.55, 0.95, q_r);
        q_res.rgb += vec3(1.0, 0.96, 0.9) * q_e * edgeGlow * 0.01
                     * q_peak * 0.45;
    }
    return tr_done(q_res, uv, q_peak, q_m);
}
"""
    emit("zoom-transition", "Uni.Zoom Transition", CAT,
         "Zoom through transition with radial blur and chromatic fringe. "
         + NEED_B, "Zoom Transition", VENDOR,
         params(spec, v3="zoom-transition", tail_over={"edgeMode": 1, "peakExposure": 0.35}),
         pr(("Zoom In", dict(progress=50)),
            ("Zoom Out", dict(progress=50, zoomDirection=1)),
            ("Zoom Through", dict(progress=50, zoomDirection=2,
                                  zoomAmount=240)),
            ("Extreme Zoom", dict(progress=50, zoomAmount=380,
                                  zoomBlur=130, chromaAmount=34)),
            ("Subtle Push", dict(progress=45, zoomAmount=70, zoomBlur=28)),
            ("Counter Zoom", dict(progress=50, counterZoom=True)),
            ("Rotating Zoom", dict(progress=50, rotationAmount=32)),
            ("Off-Center Zoom", dict(progress=50, center=[0.35, 0.4])),
            ("Shaky Zoom", dict(progress=50, shakeAmount=24)),
            ("Warp Zoom", dict(progress=50, fovWarp=110, zoomAmount=220)),
            ("Bright Zoom", dict(progress=50, streakAmount=170,
                                 peakExposure=0.9)),
            ("Early Zoom", dict(progress=28, zoomAmount=240)),
            ("Late Zoom", dict(progress=72, zoomAmount=240))),
         one(body), margin=192)


if __name__ == "__main__":
    blur_dissolve()
    clock_wipe()
    flash_dissolve()
    glitch_transition()
    glow_dissolve()
    lens_transition()
    light_leaks_transition()
    mosaic_transition()
    prism_transition()
    ripple_transition()
    shape_wipe()
    spin_transition()
    stripe_wipe()
    swish_pan()
    vhs_transition()
    zoom_transition()
