#!/usr/bin/env python3
"""Batch 2d part C (quality rebuild): PathBlurFX, Pixel Extender, xCloner.

Research: docs/research/other_b_c.md. Original/main controls first, in the
original's order; promo-look defaults; common pro finish appended by plug().
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from other_b_common import (  # noqa: E402
    A, B, BLEND_OPTS, C, E, EDGE_OPTS, F, I, P, QUALITY_OPTS, plug, preset,
)

# ---------------------------------------------------------------- PathBlurFX
PB_GLSL = r"""
vec2 pb_bez(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3, float q_t) {
    float q_u = 1.0 - q_t;
    return q_u * q_u * q_u * q_p0 + 3.0 * q_u * q_u * q_t * q_p1
         + 3.0 * q_u * q_t * q_t * q_p2 + q_t * q_t * q_t * q_p3;
}
vec2 pb_bez_d(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3, float q_t) {
    float q_u = 1.0 - q_t;
    return 3.0 * q_u * q_u * (q_p1 - q_p0) + 6.0 * q_u * q_t * (q_p2 - q_p1)
         + 3.0 * q_t * q_t * (q_p3 - q_p2);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_p0 = pathPoint1 * q_dim;
    vec2 q_p1 = pathPoint2 * q_dim;
    vec2 q_p2 = pathPoint3 * q_dim;
    vec2 q_p3 = pathPoint4 * q_dim;
    vec4 q_src = fx_src(uv);
    // Nearest point on the curve: coarse search + two refinement rounds.
    float q_best_t = 0.0;
    float q_best_d2 = 1e18;
    for (int q_i = 0; q_i <= 20; ++q_i) {
        float q_t = float(q_i) / 20.0;
        vec2 q_d = q_px - pb_bez(q_p0, q_p1, q_p2, q_p3, q_t);
        float q_d2 = dot(q_d, q_d);
        if (q_d2 < q_best_d2) { q_best_d2 = q_d2; q_best_t = q_t; }
    }
    float q_step = 0.05;
    for (int q_r = 0; q_r < 2; ++q_r) {
        for (int q_k = -2; q_k <= 2; ++q_k) {
            float q_t = clamp(q_best_t + float(q_k) * q_step * 0.5, 0.0, 1.0);
            vec2 q_d = q_px - pb_bez(q_p0, q_p1, q_p2, q_p3, q_t);
            float q_d2 = dot(q_d, q_d);
            if (q_d2 < q_best_d2) { q_best_d2 = q_d2; q_best_t = q_t; }
        }
        q_step *= 0.25;
    }
    float q_t = q_best_t;
    vec2 q_near = pb_bez(q_p0, q_p1, q_p2, q_p3, q_t);
    float q_dist = length(q_px - q_near);
    vec2 q_tan_raw = pb_bez_d(q_p0, q_p1, q_p2, q_p3, q_t);
    float q_speed = max(length(q_tan_raw), 1.0);
    vec2 q_tan = q_tan_raw / q_speed;
    // Smoothing: blend tangent with neighbours along the path so sharp
    // direction changes in the field soften.
    float q_sm = clamp(smoothing * 0.01, 0.0, 1.0);
    if (q_sm > 0.001) {
        float q_delta = 0.02 + 0.20 * q_sm;
        vec2 q_ta = pb_bez_d(q_p0, q_p1, q_p2, q_p3, clamp(q_t - q_delta, 0.0, 1.0));
        vec2 q_tb = pb_bez_d(q_p0, q_p1, q_p2, q_p3, clamp(q_t + q_delta, 0.0, 1.0));
        vec2 q_avg = q_ta / max(length(q_ta), 1.0) + q_tb / max(length(q_tb), 1.0);
        if (length(q_avg) > 0.001) {
            q_tan = normalize(mix(q_tan, normalize(q_avg), q_sm * 0.85));
        }
    }
    vec2 q_nrm = vec2(-q_tan.y, q_tan.x);
    float q_signed = dot(q_px - q_near, q_nrm);
    int q_dmode = int(floor(blurDirection + 0.5));
    vec2 q_dir = q_tan;
    float q_sign = 1.0;
    if (q_dmode == 1) { q_dir = -q_tan; q_sign = -1.0; }
    if (q_dmode >= 2) {
        vec2 q_rad = q_dist > 0.5 ? (q_px - q_near) / q_dist : q_nrm;
        q_dir = q_dmode == 2 ? -q_rad : q_rad;
    }
    // Blur amount along the path: Start -> End inside the Offset window.
    float q_t0 = offsetStart * 0.01;
    float q_t1 = max(offsetEnd * 0.01, q_t0 + 0.001);
    float q_u = clamp((q_t - q_t0) / (q_t1 - q_t0), 0.0, 1.0);
    float q_amt = mix(blurStart, blurEnd, pow(q_u, max(blurGamma, 0.05))) * 0.01;
    float q_ws = max(windowSoftness * 0.005, 0.001);
    float q_window = smoothstep(q_t0 - q_ws, q_t0, q_t)
                   * (1.0 - smoothstep(q_t1, q_t1 + q_ws, q_t));
    float q_r = max(falloffRadius, 1.0);
    float q_soft = clamp(falloffSoftness * 0.01, 0.0, 1.0);
    float q_fall = 1.0 - smoothstep(q_r * (1.0 - q_soft * 0.92), q_r, q_dist);
    float q_len = blurLength * q_amt * q_window * q_fall;
    vec4 q_result = q_src;
    if (q_len > 0.75) {
        int q_qtaps = ob_taps(quality);
        int q_taps = q_qtaps;
        if (dynamicSampling > 0.5) {
            // Dynamic Sampling: tap count follows blur length so sample
            // density (spacing in px) stays consistent.
            q_taps = int(clamp(floor(q_len / max(sampleSpacing, 1.0)) + 1.0,
                               8.0, float(q_qtaps)));
        }
        int q_mode = int(floor(blurMode + 0.5));
        int q_prof = int(floor(sampleProfile + 0.5));
        float q_thr = clamp(alphaThreshold * 0.01, 0.0, 0.95);
        vec2 q_melt_vec = fx_dir(meltAngle);
        float q_droop = meltAmount * 0.01
                      * (q_mode == 2 ? 1.0 : (q_mode == 1 ? 0.22 : 0.0));
        vec3 q_acc = vec3(0.0);
        vec3 q_wsum = vec3(0.0);
        float q_acc_a = 0.0;
        float q_wsum_a = 0.0;
        for (int q_i = 0; q_i < 64; ++q_i) {
            if (q_i >= q_taps) break;
            float q_f = q_taps > 1 ? float(q_i) / float(q_taps - 1) : 0.5;
            float q_s = q_f - 0.5 + shutterCenter * 0.005;
            if (abs(flowSpeed) > 0.01) {
                q_s = fract(q_f + aurea.time.x * flowSpeed * 0.01) - 0.5
                    + shutterCenter * 0.005;
            }
            float q_w = 1.0;
            if (q_prof == 1) q_w = exp(-5.0 * (q_f - 0.5) * (q_f - 0.5));
            else if (q_prof == 2) q_w = pow(1.0 - q_f, 1.6) + 0.04;
            else if (q_prof == 3) q_w = pow(q_f, 1.6) + 0.04;
            else if (q_prof == 4) q_w = 1.0 - abs(q_f - 0.5) * 1.7;
            vec2 q_pos;
            if (q_dmode <= 1) {
                // Sample along the curve itself, keeping the pixel's
                // normal offset, so streaks bend with the path.
                float q_tt = q_t + q_sign * q_s * q_len / q_speed;
                float q_tc = clamp(q_tt, 0.0, 1.0);
                vec2 q_ct = pb_bez_d(q_p0, q_p1, q_p2, q_p3, q_tc);
                vec2 q_ctn = q_ct / max(length(q_ct), 1.0);
                vec2 q_cn = vec2(-q_ctn.y, q_ctn.x);
                q_pos = pb_bez(q_p0, q_p1, q_p2, q_p3, q_tc)
                      + q_cn * q_signed
                      + q_ctn * (q_tt - q_tc) * q_speed;
            } else {
                q_pos = q_px + q_dir * q_s * q_len;
            }
            if (q_droop > 0.001) {
                q_pos -= q_melt_vec * q_droop * q_len
                       * (0.16 + q_s * q_s * 1.1);
            }
            if (turbulence > 0.5) {
                vec2 q_tp = q_pos / max(turbulenceScale, 4.0)
                          + vec2(seed * 0.013, seed * 0.007)
                          + vec2(aurea.time.x * flowSpeed * 0.002, 0.0);
                float q_n1 = fx_fbm(q_tp, 3) - 0.5;
                float q_n2 = fx_fbm(q_tp + vec2(17.3, 9.1), 3) - 0.5;
                float q_ta = turbulence * 0.01 * q_len * 0.55;
                q_pos += vec2(-q_dir.y, q_dir.x) * q_n1 * q_ta
                       + q_dir * q_n2 * q_ta * 0.6;
            }
            vec4 q_c = fx_src(ob_edge_uv(fx_uv(q_pos), edgeMode));
            float q_wa = q_w;
            vec3 q_rgb;
            if (q_mode == 0) {
                q_rgb = q_c.rgb;
                q_acc_a += q_c.a * q_w;
            } else if (q_mode == 3) {
                float q_l = fx_luma(fx_straight(q_c).rgb);
                q_wa = q_w * (0.12 + pow(q_l, 2.0) * 2.4) * q_c.a;
                q_rgb = fx_straight(q_c).rgb;
                q_acc_a += q_c.a * q_w;
            } else {
                // Smear / Melt: alpha-weighted, ignores opacity.
                float q_aw = pow(clamp((q_c.a - q_thr) / max(1.0 - q_thr, 0.05),
                                       0.0, 1.0), 1.4);
                q_wa = q_w * q_aw;
                q_rgb = fx_straight(q_c).rgb;
                q_acc_a += q_aw * q_w;
            }
            float q_ca = clamp(chromaticFringe / 24.0, 0.0, 1.6);
            vec3 q_w3 = q_wa * max(vec3(1.0) + q_ca * q_s * vec3(1.6, 0.0, -1.6),
                                   vec3(0.04));
            q_acc += q_rgb * q_w3;
            q_wsum += q_w3;
            q_wsum_a += q_w;
        }
        vec3 q_col = q_acc / max(q_wsum, vec3(1e-5));
        float q_alpha;
        if (q_mode == 1 || q_mode == 2) {
            q_alpha = smoothstep(0.015, 0.22, q_acc_a / max(q_wsum_a, 1e-5));
        } else {
            q_alpha = clamp(q_acc_a / max(q_wsum_a, 1e-5), 0.0, 1.0);
        }
        if (q_mode == 3) q_col *= 1.25;
        q_col = ob_sat(q_col, streakSaturation * 0.01);
        if (preserveAlpha > 0.5) q_alpha = q_src.a;
        vec4 q_blur = vec4(max(q_col, vec3(0.0)) * q_alpha, q_alpha);
        float q_k = smoothstep(0.0, 26.0, q_len);
        q_result = mix(q_src, q_blur, q_k);
    }
    if (showPath > 0.5) {
        float q_line = 1.0 - smoothstep(pathWidth * 0.5, pathWidth, q_dist);
        float q_m0 = 1.0 - smoothstep(pathWidth * 2.2, pathWidth * 3.0,
                                      length(q_px - q_p0));
        float q_m1 = 1.0 - smoothstep(pathWidth * 2.2, pathWidth * 3.0,
                                      length(q_px - q_p3));
        float q_show = max(q_line, max(q_m0, q_m1));
        vec4 q_guide = vec4(pathColor.rgb, 1.0);
        q_result = mix(q_result, q_guide, q_show * 0.92);
    }
    return q_result;
}
"""

PATHBLUR = plug(
    "pathblurfx", "PathBlurFX", "pathblurfx", "PathBlurFX", "PathBlurFX Blur",
    "Blur that follows a path: a vector field from a four-point curve "
    "smears, melts or motion-blurs the layer along the flow, with blur "
    "amount at the path start and end, offset window, smoothing and "
    "dynamic sampling. Curve stands in for the mask path.",
    [
        F("blurStart", "Blur at Path Start (%)", 25, 0, 200),
        F("blurEnd", "Blur at Path End (%)", 110, 0, 200),
        F("blurLength", "Blur Length (px)", 240, 0, 800),
        F("offsetStart", "Offset Start Position (%)", 0, -50, 100),
        F("offsetEnd", "Offset End Position (%)", 100, 0, 150),
        F("smoothing", "Direction Smoothing (%)", 55, 0, 100),
        B("dynamicSampling", "Dynamic Sampling", True),
        E("blurMode", "Blur Mode",
          ["Motion Blur", "Smear (Ignore Opacity)", "Melt", "Flow Streaks"], 1),
        P("pathPoint1", "Path Point 1 (Start)", [0.08, 0.82]),
        P("pathPoint2", "Path Point 2 (Control)", [0.38, 0.12]),
        P("pathPoint3", "Path Point 3 (Control)", [0.62, 0.9]),
        P("pathPoint4", "Path Point 4 (End)", [0.92, 0.2]),
        F("falloffRadius", "Field Falloff Radius (px)", 750, 0, 1600),
        F("falloffSoftness", "Field Falloff Softness (%)", 75, 0, 100),
        E("blurDirection", "Blur Direction",
          ["Along Path", "Reverse Path", "Toward Path", "Away From Path"], 0),
        F("windowSoftness", "Offset Window Softness (%)", 18, 0, 100),
        F("shutterCenter", "Shutter Centre (%)", 0, -100, 100),
        E("sampleProfile", "Sample Profile",
          ["Linear", "Gaussian", "Ease Out (Head Heavy)",
           "Ease In (Tail Heavy)", "Triangle"], 1),
        F("blurGamma", "Blur Ramp Gamma", 1.0, 0.2, 3),
        F("meltAmount", "Melt Droop (%)", 45, 0, 200),
        A("meltAngle", "Melt Direction", 180),
        F("turbulence", "Flow Turbulence (%)", 0, 0, 100),
        F("turbulenceScale", "Turbulence Scale (px)", 140, 10, 800),
        F("flowSpeed", "Flow Animation Speed (%/s)", 0, -200, 200),
        F("chromaticFringe", "Chromatic Fringe (px)", 6, 0, 60),
        F("streakSaturation", "Streak Saturation (%)", 115, 0, 300),
        F("alphaThreshold", "Smear Alpha Threshold (%)", 4, 0, 90),
        B("preserveAlpha", "Preserve Original Alpha", False),
        B("showPath", "Show Path (Setup)", False),
        C("pathColor", "Path Guide Colour", "#FFCC33"),
        F("pathWidth", "Path Guide Width (px)", 3, 1, 20),
        E("edgeMode", "Edge Mode", EDGE_OPTS, 0),
        F("sampleSpacing", "Dynamic Sample Spacing (px)", 7, 2, 40),
        E("quality", "Quality", QUALITY_OPTS, 2),
        I("seed", "Random Seed", 7, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Melting Text", blurMode=2, blurStart=55, blurEnd=130,
               blurLength=300, meltAmount=120, falloffRadius=900,
               sampleProfile=2, streakSaturation=125),
        preset("Gentle Motion Flow", blurMode=0, blurStart=40, blurEnd=40,
               blurLength=110, smoothing=80, chromaticFringe=2,
               streakSaturation=100),
        preset("Speed Smear", blurMode=1, blurStart=90, blurEnd=150,
               blurLength=460, shutterCenter=-45, sampleProfile=2,
               chromaticFringe=14),
        preset("Reverse Trail", blurMode=1, blurDirection=1, blurStart=120,
               blurEnd=30, blurLength=320, shutterCenter=35),
        preset("Half Path Only", blurMode=1, offsetStart=45, offsetEnd=100,
               blurStart=0, blurEnd=140, blurLength=300, windowSoftness=35),
        preset("Tight Ribbon", blurMode=1, falloffRadius=180,
               falloffSoftness=45, blurLength=280, blurStart=70, blurEnd=70),
        preset("Liquid Flow", blurMode=2, turbulence=45, turbulenceScale=110,
               meltAmount=70, blurLength=340, flowSpeed=22),
        preset("Animated Stream", blurMode=3, flowSpeed=55, blurLength=380,
               blurStart=80, blurEnd=120, streakSaturation=150,
               chromaticFringe=10),
        preset("Neon Streaks", blurMode=3, blurLength=420, blurStart=100,
               blurEnd=160, streakSaturation=190, chromaticFringe=22,
               sampleProfile=0),
        preset("Inward Pull", blurMode=0, blurDirection=2, blurLength=200,
               blurStart=70, blurEnd=70, falloffRadius=600),
        preset("Outward Burst", blurMode=1, blurDirection=3, blurLength=260,
               blurStart=60, blurEnd=130, falloffRadius=650),
        preset("Setup: Show Path", showPath=True, blurLength=90,
               blurStart=35, blurEnd=35),
        preset("Arc Sweep", pathPoint1=[0.1, 0.85], pathPoint2=[0.15, 0.1],
               pathPoint3=[0.85, 0.1], pathPoint4=[0.9, 0.85], blurMode=0,
               blurStart=85, blurEnd=85, blurLength=260),
    ],
    [(1.0, PB_GLSL)],
    margin=512,
)

# ------------------------------------------------------------- Pixel Extender
PE_GLSL = r"""
// Analytic coverage: pixel is covered iff the backward ray along -d hits
// the area-thick band around segment A-B within the extension length.
// Returns premultiplied streak colour; q_hfrac = extrusion distance / length.
vec4 pe_streak(vec2 q_px, vec2 q_a, vec2 q_b, float q_area, float q_len,
               float q_ang, out float q_hfrac) {
    q_hfrac = 0.0;
    vec2 q_ab = q_b - q_a;
    float q_seg = max(length(q_ab), 1.0);
    vec2 q_e = q_ab / q_seg;
    vec2 q_n = vec2(-q_e.y, q_e.x);
    int q_amode = int(floor(angleMode + 0.5));
    vec2 q_d;
    if (q_amode == 1) {
        vec2 q_perp = q_n.y > 0.0 ? -q_n : q_n;
        q_d = fx_rot(q_perp, q_ang);
    } else if (q_amode == 2) {
        q_d = fx_rot(q_e, q_ang);
    } else {
        q_d = fx_dir(q_ang);
    }
    if (reverseDirection > 0.5) q_d = -q_d;
    float q_r = max(q_area * 0.5, 0.5);
    float q_cap = q_r * clamp(capRoundness * 0.01, 0.0, 1.0);
    vec2 q_rel = q_px - q_a;
    float q_x = dot(q_rel, q_e);
    float q_y = dot(q_rel, q_n);
    float q_de = dot(q_d, q_e);
    float q_dn = dot(q_d, q_n);
    float q_lo = 0.0;
    float q_hi = q_len;
    // Band constraint |y - dn*h| <= r
    if (abs(q_dn) < 0.0001) {
        if (abs(q_y) > q_r) return vec4(0.0);
    } else {
        float q_h1 = (q_y - q_r) / q_dn;
        float q_h2 = (q_y + q_r) / q_dn;
        q_lo = max(q_lo, min(q_h1, q_h2));
        q_hi = min(q_hi, max(q_h1, q_h2));
    }
    // Segment-range constraint -cap <= x - de*h <= seg + cap
    if (abs(q_de) < 0.0001) {
        if (q_x < -q_cap || q_x > q_seg + q_cap) return vec4(0.0);
    } else {
        float q_h1 = (q_x + q_cap) / q_de;
        float q_h2 = (q_x - q_seg - q_cap) / q_de;
        q_lo = max(q_lo, min(q_h1, q_h2));
        q_hi = min(q_hi, max(q_h1, q_h2));
    }
    if (q_lo > q_hi) return vec4(0.0);
    int q_capmode = int(floor(endCap + 0.5));
    if (q_capmode >= 2 && q_len > 1.0) {
        // Taper: band narrows toward the end; one refinement iteration.
        float q_r2 = q_r * max(1.0 - taperAmount * 0.01 * (q_lo / q_len), 0.02);
        if (abs(q_dn) >= 0.0001) {
            float q_h1 = (q_y - q_r2) / q_dn;
            float q_h2 = (q_y + q_r2) / q_dn;
            q_lo = max(q_lo, min(q_h1, q_h2));
            q_hi = min(q_hi, max(q_h1, q_h2));
            if (q_lo > q_hi) return vec4(0.0);
        }
    }
    float q_h = q_lo;
    float q_xs = q_x - q_de * q_h;
    // Length variation along the segment (noise + source luma at the line).
    float q_len_eff = q_len;
    if (lengthVariation > 0.5) {
        vec2 q_q = q_a + q_e * clamp(q_xs, 0.0, q_seg);
        float q_noise = fx_noise(vec2(q_xs / max(variationScale, 4.0),
                                      seed * 0.017));
        float q_lum = fx_luma(fx_straight(fx_src(fx_uv(q_q))).rgb);
        float q_v = (q_noise - 0.5) * 1.4 + (q_lum - 0.5) * 0.8;
        q_len_eff = q_len * max(1.0 + q_v * lengthVariation * 0.01, 0.05);
    }
    if (q_h > q_len_eff) return vec4(0.0);
    q_hfrac = q_len_eff > 1.0 ? q_h / q_len_eff : 0.0;
    // Clean-edge coverage from constraint slack at the interval midpoint.
    float q_hm = (q_lo + q_hi) * 0.5;
    float q_slack_y = q_r - abs(q_y - q_dn * q_hm);
    float q_xm = q_x - q_de * q_hm;
    float q_slack_x = min(q_xm + q_cap, q_seg + q_cap - q_xm);
    float q_feather = max(sideFeather, 0.75);
    float q_cov = smoothstep(-q_feather, q_feather,
                             min(q_slack_y, q_slack_x));
    float q_alpha = q_cov * streakOpacity * 0.01;
    if (q_capmode == 0 || q_capmode == 3) {
        float q_fade = clamp(endFade * 0.01, 0.0, 1.0);
        q_alpha *= 1.0 - smoothstep(1.0 - q_fade, 1.0, q_hfrac);
    }
    if (startFade > 0.5) q_alpha *= smoothstep(0.0, startFade, q_h);
    // Source colour.
    int q_smode = int(floor(sampleMode + 0.5));
    vec4 q_col;
    if (q_smode == 0) {
        // Exact band: the source pixel where the ray enters the band.
        q_col = fx_straight(fx_src(fx_uv(q_px - q_d * q_h)));
    } else if (q_smode == 2) {
        vec2 q_q = q_a + q_e * clamp(q_xs, 0.0, q_seg);
        q_col = fx_straight(fx_src(fx_uv(q_q)));
    } else {
        // Strip average across the area band at this segment position.
        vec2 q_q = q_a + q_e * clamp(q_xs, 0.0, q_seg);
        int q_taps = ob_taps(quality) / 2;
        vec3 q_acc = vec3(0.0);
        float q_aw = 0.0;
        for (int q_i = 0; q_i < 32; ++q_i) {
            if (q_i >= q_taps) break;
            float q_f = q_taps > 1 ? float(q_i) / float(q_taps - 1) : 0.5;
            float q_off = (q_f - 0.5) * 2.0 * q_r;
            float q_w = exp(-2.4 * (q_f - 0.5) * (q_f - 0.5) * 4.0);
            vec4 q_c = fx_src(fx_uv(q_q + q_n * q_off));
            q_acc += q_c.rgb * q_w;
            q_aw += q_c.a * q_w;
        }
        float q_den = max(q_aw, 1e-5);
        q_col = vec4(q_acc / q_den, clamp(q_aw / float(q_taps) * 2.2, 0.0, 1.0));
    }
    float q_thr = clamp(alphaThreshold * 0.01, 0.0, 0.95);
    q_alpha *= smoothstep(q_thr, q_thr + 0.10, q_col.a);
    vec3 q_rgb = mix(q_col.rgb, fillColor.rgb, clamp(fillAmount * 0.01, 0.0, 1.0));
    q_rgb *= 1.0 + brightnessGradient * 0.01 * q_hfrac;
    q_rgb = ob_sat(q_rgb, 1.0 + saturationGradient * 0.01 * q_hfrac);
    q_alpha = clamp(q_alpha, 0.0, 1.0);
    return vec4(max(q_rgb, vec3(0.0)) * q_alpha, q_alpha);
}
float pe_seg_dist(vec2 q_px, vec2 q_a, vec2 q_b) {
    vec2 q_ab = q_b - q_a;
    float q_t = clamp(dot(q_px - q_a, q_ab) / max(dot(q_ab, q_ab), 1.0),
                      0.0, 1.0);
    return length(q_px - (q_a + q_ab * q_t));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_a = lineStart * q_dim;
    vec2 q_b = lineEnd * q_dim;
    float q_hf = 0.0;
    vec4 q_streak = pe_streak(q_px, q_a, q_b, areaSize, extendLength,
                              extendAngle, q_hf);
    if (bidirectional > 0.5) {
        float q_hf2 = 0.0;
        vec4 q_back = pe_streak(q_px, q_a, q_b, areaSize, extendLength,
                                extendAngle + 3.14159265, q_hf2);
        q_streak = fx_composite(q_back, q_streak, 0.0);
    }
    if (line2Enable > 0.5) {
        vec2 q_a2 = line2Start * q_dim;
        vec2 q_b2 = line2End * q_dim;
        float q_hf3 = 0.0;
        vec4 q_s2 = pe_streak(q_px, q_a2, q_b2, areaSize2,
                              extendLength * length2Scale * 0.01,
                              extendAngle + angle2Offset, q_hf3);
        q_streak = fx_composite(q_s2, q_streak, 0.0);
    }
    vec4 q_src = fx_src(uv);
    vec4 q_result = drawBehind > 0.5 ? fx_composite(q_src, q_streak, 0.0)
                                     : fx_composite(q_streak, q_src, 0.0);
    if (hideLine < 0.5) {
        float q_d = pe_seg_dist(q_px, q_a, q_b);
        if (line2Enable > 0.5) {
            q_d = min(q_d, pe_seg_dist(q_px, line2Start * q_dim,
                                       line2End * q_dim));
        }
        float q_line = 1.0 - smoothstep(lineWidth * 0.5, lineWidth, q_d);
        q_result = mix(q_result, vec4(lineColor.rgb, 1.0), q_line * 0.95);
    }
    return q_result;
}
"""

PIXEL_EXTENDER = plug(
    "pixel-extender", "Pixel Extender", "pixel-extender", "Pixel Extender",
    "Pixel Extender Utility",
    "Extend only part of the layer: draw a line across the object and the "
    "pixels in that band extrude cleanly along an angle for a set length, "
    "with a second line, fill and line colours and behind-layer drawing. "
    "Line points stand in for the mask path.",
    [
        P("lineStart", "Path Line Start", [0.16, 0.74]),
        P("lineEnd", "Path Line End", [0.84, 0.28]),
        F("areaSize", "Area Size (px)", 110, 0, 700),
        F("extendLength", "Length (px)", 560, 0, 2000),
        A("extendAngle", "Angle", 18),
        E("angleMode", "Angle Mode",
          ["Absolute Angle", "Perpendicular to Line", "Along Line"], 0),
        B("drawBehind", "Draw Behind Layer", True),
        B("hideLine", "Hide Extension Line", True),
        B("line2Enable", "Second Line", False),
        P("line2Start", "Line 2 Start", [0.2, 0.25]),
        P("line2End", "Line 2 End", [0.8, 0.8]),
        F("areaSize2", "Line 2 Area Size (px)", 80, 0, 700),
        F("length2Scale", "Line 2 Length (% of Length)", 70, 0, 200),
        A("angle2Offset", "Line 2 Angle Offset", -70),
        E("sampleMode", "Sample Mode",
          ["Exact Band Pixels", "Strip Average", "Centre Line"], 1),
        E("endCap", "End Cap",
          ["Fade Out", "Hard Cut", "Taper Width", "Fade + Taper"], 3),
        F("endFade", "End Fade (%)", 32, 0, 100),
        F("sideFeather", "Side Feather (px)", 5, 0, 80),
        F("taperAmount", "Taper Amount (%)", 35, 0, 95),
        C("fillColor", "Fill Colour", "#FF5A3C"),
        F("fillAmount", "Fill Colour Amount (%)", 0, 0, 100),
        C("lineColor", "Line Colour", "#33FF88"),
        F("lineWidth", "Line Width (px)", 3, 1, 24),
        B("bidirectional", "Extend Both Ways", False),
        B("reverseDirection", "Reverse Direction", False),
        F("lengthVariation", "Length Variation (%)", 0, 0, 100),
        F("variationScale", "Variation Scale (px)", 90, 10, 600),
        F("brightnessGradient", "Brightness Along Length (%)", -18, -100, 100),
        F("saturationGradient", "Saturation Along Length (%)", 10, -100, 200),
        F("alphaThreshold", "Source Alpha Threshold (%)", 3, 0, 90),
        F("streakOpacity", "Extension Opacity (%)", 100, 0, 100),
        F("startFade", "Start Fade (px)", 0, 0, 400),
        F("capRoundness", "End Cap Roundness (%)", 40, 0, 100),
        E("quality", "Quality", QUALITY_OPTS, 1),
        I("seed", "Random Seed", 3, 0, 100000),
    ],
    [
        preset("Default"),
        preset("Setup: Show Line", hideLine=False, extendLength=320),
        preset("Long Clean Streaks", extendLength=1100, areaSize=70,
               endCap=0, endFade=45, sampleMode=2),
        preset("Hard Graphic Cut", endCap=1, sideFeather=1, extendLength=420,
               areaSize=150, brightnessGradient=0, saturationGradient=0),
        preset("Tapered Wedge", endCap=2, taperAmount=80, extendLength=700,
               areaSize=220),
        preset("Two Lines Cross", line2Enable=True, extendLength=480,
               angle2Offset=-95, areaSize=90, areaSize2=90),
        preset("Both Ways Burst", bidirectional=True, extendLength=380,
               areaSize=130, endFade=55),
        preset("Perpendicular Push", angleMode=1, extendAngle=0,
               extendLength=620, areaSize=120),
        preset("Along-Line Slide", angleMode=2, extendAngle=0,
               extendLength=520, areaSize=160, sampleMode=0),
        preset("Exact Pixel Trails", sampleMode=0, areaSize=60,
               extendLength=800, lengthVariation=35, variationScale=60),
        preset("Ragged Lengths", lengthVariation=75, variationScale=45,
               extendLength=750, endCap=0, endFade=25),
        preset("Colour Fill Streaks", fillAmount=85, fillColor="#22CCFF",
               extendLength=600, areaSize=140, brightnessGradient=25),
        preset("In Front Overlay", drawBehind=False, streakOpacity=80,
               extendLength=460, areaSize=100),
        preset("Soft Glow Extrude", sideFeather=42, endFade=70, endCap=0,
               extendLength=680, areaSize=180, streakOpacity=85,
               brightnessGradient=30, saturationGradient=45),
    ],
    [(1.0, PE_GLSL)],
    margin=1024,
)

# ------------------------------------------------------------------- xCloner
XC_GLSL = r"""
vec2 xc_bez(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3, float q_t) {
    float q_u = 1.0 - q_t;
    return q_u * q_u * q_u * q_p0 + 3.0 * q_u * q_u * q_t * q_p1
         + 3.0 * q_u * q_t * q_t * q_p2 + q_t * q_t * q_t * q_p3;
}
vec2 xc_bez_d(vec2 q_p0, vec2 q_p1, vec2 q_p2, vec2 q_p3, float q_t) {
    float q_u = 1.0 - q_t;
    return 3.0 * q_u * q_u * (q_p1 - q_p0) + 6.0 * q_u * q_t * (q_p2 - q_p1)
         + 3.0 * q_t * q_t * (q_p3 - q_p2);
}
// One clone: offset (End/Step), seeded random, time-phase simulation and
// clone-order colour variation applied on top of the mode's base transform.
vec4 xc_clone(vec2 q_px, vec2 q_dim, float q_idx, float q_total,
              float q_frac, vec2 q_center, float q_rot, float q_scale,
              float q_opacity, float q_matte_phase, float q_apply_off_pos) {
    float q_k;
    if (offsetMode > 0.5) {
        q_k = reverseOffset > 0.5 ? max(q_total - 1.0 - q_idx, 0.0) : q_idx;
    } else {
        q_k = reverseOffset > 0.5 ? 1.0 - q_frac : q_frac;
    }
    if (q_apply_off_pos > 0.5) {
        q_center += vec2(offsetPositionX, offsetPositionY) * q_k;
    }
    q_rot += offsetRotation * q_k;
    q_scale *= clamp(1.0 + offsetScale * 0.01 * q_k, 0.05, 4.0);
    q_opacity *= clamp(1.0 + offsetOpacity * 0.01 * q_k, 0.0, 1.0);
    vec2 q_h1 = fx_hash2(vec2(q_idx * 1.37 + seed * 0.001, seed * 0.0031));
    vec2 q_h2 = fx_hash2(vec2(seed * 0.0017, q_idx * 2.11 + seed * 0.0009));
    q_center += (q_h1 - vec2(0.5)) * 2.0 * randomPosition;
    q_rot += (q_h2.x - 0.5) * 2.0 * randomRotation * 0.01745329;
    q_scale *= clamp(1.0 + (q_h2.y - 0.5) * 2.0 * randomScale * 0.01,
                     0.05, 3.0);
    q_opacity *= clamp(1.0 - q_h1.x * randomOpacity * 0.01, 0.0, 1.0);
    float q_frames = offsetTime * q_k
                   + (q_h2.x - 0.5) * randomTime + q_matte_phase;
    if (abs(q_frames) > 0.01) {
        // Time-offset simulation: each clone's transform phase is shifted
        // by its frame offset, as if sampling the source at another time.
        float q_t = aurea.time.x * 0.6 + q_frames / 24.0;
        float q_amp = min(abs(q_frames), 90.0) * 0.14;
        q_center += vec2(sin(q_t * 6.2831853), cos(q_t * 5.21)) * q_amp;
        q_rot += sin(q_t * 6.2831853) * 0.05
               * clamp(abs(q_frames) / 30.0, 0.0, 1.0);
        q_scale *= 1.0 + sin(q_t * 6.2831853 + 1.3) * 0.035
                 * clamp(abs(q_frames) / 30.0, 0.0, 1.0);
    }
    vec2 q_local = fx_rot(q_px - q_center, -q_rot);
    float q_reach = 0.72 * length(q_dim) * max(q_scale, 0.001);
    if (length(q_local) > q_reach) return vec4(0.0);
    vec2 q_suv = vec2(0.5) + q_local / max(q_dim * q_scale, vec2(1.0));
    if (q_suv.x < 0.0 || q_suv.x > 1.0 || q_suv.y < 0.0 || q_suv.y > 1.0) {
        return vec4(0.0);
    }
    vec4 q_c = fx_straight(fx_src(q_suv));
    if (sourceVariation > 0.5) {
        // Clone Order with one source layer: Iterative cycles a colour
        // palette, Blending interpolates it, Random hashes it.
        int q_order = int(floor(cloneOrder + 0.5));
        float q_hue;
        if (q_order == 1) q_hue = reverseOffset > 0.5 ? 1.0 - q_frac : q_frac;
        else if (q_order == 2) q_hue = fx_hash(vec2(q_idx * 3.7, seed * 0.01));
        else q_hue = mod(q_idx, 6.0) / 6.0;
        float q_v = sourceVariation * 0.01;
        q_c.rgb = ob_hue(q_c.rgb, q_hue * 6.2831853 * q_v * 0.6);
        q_c.rgb *= 1.0 + (q_hue - 0.5) * q_v * 0.35;
    }
    float q_a = clamp(q_c.a * q_opacity, 0.0, 1.0);
    return vec4(max(q_c.rgb, vec3(0.0)) * q_a, q_a);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fx_px(uv);
    vec2 q_dim = max(aurea.region.zw, vec2(1.0));
    vec2 q_centre = q_dim * 0.5;
    vec4 q_src = fx_src(uv);
    float q_bg_a = clamp(backgroundAmount * 0.01, 0.0, 1.0);
    vec4 q_bg = vec4(backgroundColor.rgb * q_bg_a, q_bg_a);
    vec4 q_acc = vec4(0.0);
    float q_blend = ob_blend_mode(cloneBlendMode);
    int q_mode = int(floor(cloneMode + 0.5));
    vec2 q_p0 = pathPoint1 * q_dim;
    vec2 q_p1 = pathPoint2 * q_dim;
    vec2 q_p2 = pathPoint3 * q_dim;
    vec2 q_p3 = pathPoint4 * q_dim;
    if (q_mode == 2) {
        // Grid: inverse cell mapping, check the 3x3 neighbour cells.
        vec2 q_counts = vec2(max(countX, 1.0), max(countY, 1.0));
        vec2 q_area = q_dim * (sizeX * 0.01) * (globalScale * 0.01);
        vec2 q_cell = q_area / q_counts;
        vec2 q_origin = q_centre - q_area * 0.5;
        float q_scale = min(q_cell.x / q_dim.x, q_cell.y / q_dim.y)
                      * localScale * 0.01;
        vec2 q_cc = floor((q_px - q_origin) / max(q_cell, vec2(1.0)));
        float q_total = q_counts.x * q_counts.y;
        for (int q_dy = -1; q_dy <= 1; ++q_dy) {
            for (int q_dx = -1; q_dx <= 1; ++q_dx) {
                vec2 q_cell_id = q_cc + vec2(float(q_dx), float(q_dy));
                if (q_cell_id.x < 0.0 || q_cell_id.y < 0.0
                    || q_cell_id.x >= q_counts.x
                    || q_cell_id.y >= q_counts.y) continue;
                float q_idx = q_cell_id.y * q_counts.x + q_cell_id.x;
                vec2 q_center = q_origin + (q_cell_id + vec2(0.5)) * q_cell;
                // Offset Position in Grid = row/column stagger.
                q_center.x += mod(q_cell_id.y, 2.0) * offsetPositionX;
                q_center.y += mod(q_cell_id.x, 2.0) * offsetPositionY;
                vec4 q_clone = xc_clone(q_px, q_dim, q_idx, q_total,
                    q_total > 1.0 ? q_idx / (q_total - 1.0) : 0.0,
                    q_center, localRotation, q_scale, 1.0, 0.0, 0.0);
                q_acc = fx_composite(q_clone, q_acc, q_blend);
            }
        }
    } else if (q_mode == 4) {
        // Object: tiles only where the layer's own alpha/luma matte is.
        float q_cells_x = max(objectResolution, 1.0);
        float q_cell_w = q_dim.x / q_cells_x;
        float q_cells_y = max(ceil(q_dim.y / max(q_cell_w, 1.0)), 1.0);
        vec2 q_cell = vec2(q_cell_w, q_dim.y / q_cells_y);
        float q_scale = min(q_cell.x / q_dim.x, q_cell.y / q_dim.y)
                      * localScale * 0.01 * globalScale * 0.01;
        vec2 q_cc = floor(q_px / max(q_cell, vec2(1.0)));
        float q_total = q_cells_x * q_cells_y;
        int q_based = int(floor(objectBasedOn + 0.5));
        for (int q_dy = -1; q_dy <= 1; ++q_dy) {
            for (int q_dx = -1; q_dx <= 1; ++q_dx) {
                vec2 q_cell_id = q_cc + vec2(float(q_dx), float(q_dy));
                if (q_cell_id.x < 0.0 || q_cell_id.y < 0.0
                    || q_cell_id.x >= q_cells_x
                    || q_cell_id.y >= q_cells_y) continue;
                vec2 q_center = (q_cell_id + vec2(0.5)) * q_cell;
                vec4 q_matte_src = fx_src(q_center / q_dim);
                float q_matte = (q_based == 0 || q_based == 2)
                    ? q_matte_src.a
                    : fx_luma(fx_straight(q_matte_src).rgb)
                      * step(0.01, q_matte_src.a);
                if (objectInvert > 0.5) q_matte = 1.0 - q_matte;
                float q_gate;
                float q_phase = 0.0;
                float q_op = 1.0;
                if (q_based >= 2) {
                    // Alpha/Luma-driven time: matte value sets clone phase.
                    q_gate = smoothstep(0.01, 0.08, q_matte);
                    q_phase = q_matte * (abs(offsetTime) > 1.0
                                         ? offsetTime : 90.0);
                } else {
                    float q_thr = objectThreshold * 0.01;
                    q_gate = smoothstep(q_thr - 0.06, q_thr + 0.06, q_matte);
                    if (q_based == 1) q_op = 0.35 + 0.65 * q_matte;
                }
                if (q_gate < 0.004) continue;
                float q_idx = q_cell_id.y * q_cells_x + q_cell_id.x;
                vec2 q_c2 = q_centre + (q_center - q_centre)
                          * (globalScale * 0.01);
                vec4 q_clone = xc_clone(q_px, q_dim, q_idx, q_total,
                    q_total > 1.0 ? q_idx / (q_total - 1.0) : 0.0,
                    q_c2, localRotation, q_scale, q_gate * q_op,
                    q_phase, 0.0);
                q_acc = fx_composite(q_clone, q_acc, q_blend);
            }
        }
    } else {
        int q_n = int(clamp(count, 1.0, 40.0));
        float q_base_scale = 0.32 * localScale * 0.01 * globalScale * 0.01;
        for (int q_i = 0; q_i < 40; ++q_i) {
            if (q_i >= q_n) break;
            float q_frac = q_n > 1 ? float(q_i) / float(q_n - 1) : 0.0;
            vec2 q_center = q_centre;
            float q_rot = localRotation;
            if (q_mode == 0) {
                // Linear: clones from point A to point B.
                q_center = mix(q_p0, q_p1, q_frac);
            } else if (q_mode == 1) {
                float q_span = endAngle - startAngle;
                float q_f = abs(q_span) > 6.0
                    ? float(q_i) / float(q_n) : q_frac;
                float q_ang = mix(startAngle, endAngle, q_f);
                float q_r = radius * (1.0 + radiusModulation * 0.01
                                      * sin(2.0 * q_ang) * 0.55);
                q_center = q_centre + vec2(sin(q_ang), -cos(q_ang)) * q_r
                         * (globalScale * 0.01);
                q_rot = (lookAtCenter > 0.5 ? q_ang + 3.14159265 : 0.0)
                      + localRotation;
            } else {
                float q_t = mix(pathStart, pathEnd, q_frac) * 0.01;
                q_center = xc_bez(q_p0, q_p1, q_p2, q_p3, clamp(q_t, 0.0, 1.0));
                if (alignToPath > 0.5) {
                    vec2 q_tan = xc_bez_d(q_p0, q_p1, q_p2, q_p3,
                                          clamp(q_t, 0.0, 1.0));
                    q_rot = atan(q_tan.y, q_tan.x) + localRotation;
                }
            }
            if (q_mode != 1) {
                q_center = q_centre + (q_center - q_centre)
                         * (globalScale * 0.01);
            }
            vec4 q_clone = xc_clone(q_px, q_dim, float(q_i), float(q_n),
                q_frac, q_center, q_rot, q_base_scale, 1.0, 0.0, 1.0);
            q_acc = fx_composite(q_clone, q_acc, q_blend);
        }
    }
    int q_layer = int(floor(layerPosition + 0.5));
    if (q_layer == 0) return fx_composite(q_src, fx_composite(q_acc, q_bg, 0.0), 0.0);
    if (q_layer == 1) return fx_composite(q_acc, fx_composite(q_src, q_bg, 0.0), 0.0);
    return fx_composite(q_acc, q_bg, 0.0);
}
"""

XCLONER = plug(
    "xcloner", "xCloner", "xcloner", "xCloner", "xCloner Clone",
    "Clone the layer in Linear, Radial, Grid, Path or Object mode with "
    "offset, random and time-offset controls, clone order and blending. "
    "One source layer: clone order varies colour per clone; the layer's "
    "own alpha/luma is the Object matte, a curve stands in for the path.",
    [
        E("cloneMode", "Clone Type",
          ["Linear", "Radial", "Grid", "Path", "Object"], 2),
        I("count", "Count (Linear/Radial/Path)", 18, 1, 40),
        I("countX", "Grid Count X", 6, 1, 16),
        I("countY", "Grid Count Y", 4, 1, 12),
        F("radius", "Radial Radius (px)", 320, 0, 1200),
        A("startAngle", "Radial Start Angle", 0),
        A("endAngle", "Radial End Angle", 360),
        B("lookAtCenter", "Radial Look at Center", True),
        F("sizeX", "Grid Size (% of Frame)", 96, 10, 200),
        E("cloneOrder", "Clone Order", ["Iterative", "Blending", "Random"], 0),
        E("offsetMode", "Clone Offset Mode", ["End", "Step"], 0),
        F("offsetPositionX", "Offset Position X (px)", 0, -800, 800),
        F("offsetPositionY", "Offset Position Y (px)", 0, -800, 800),
        A("offsetRotation", "Offset Rotation", 0),
        F("offsetScale", "Offset Scale (%)", 0, -90, 200),
        F("offsetOpacity", "Offset Opacity (%)", 0, -100, 100),
        F("offsetTime", "Offset Time (frames)", 0, -240, 240),
        B("reverseOffset", "Reverse Offset", False),
        F("localScale", "Local Scale (%)", 100, 1, 400),
        A("localRotation", "Local Rotation", 0),
        F("globalScale", "Global Scale (%)", 100, 10, 300),
        F("radiusModulation", "Radial Radius Modulation (%)", 0, 0, 100),
        F("randomPosition", "Random Position (px)", 10, 0, 400),
        F("randomRotation", "Random Rotation (deg)", 4, 0, 180),
        F("randomScale", "Random Scale (%)", 0, 0, 100),
        F("randomOpacity", "Random Opacity (%)", 0, 0, 100),
        F("randomTime", "Random Time (frames)", 0, 0, 240),
        I("seed", "Random Seed", 42, 0, 100000),
        P("pathPoint1", "Path / Linear Point A", [0.12, 0.78]),
        P("pathPoint2", "Path Control / Linear Point B", [0.38, 0.15]),
        P("pathPoint3", "Path Control 2", [0.64, 0.88]),
        P("pathPoint4", "Path End Point", [0.9, 0.25]),
        F("pathStart", "Path Start (%)", 0, 0, 100),
        F("pathEnd", "Path End (%)", 100, 0, 100),
        B("alignToPath", "Align Rotation to Path", True),
        E("objectBasedOn", "Object Based On",
          ["Alpha", "Luma", "Alpha - Time", "Luma - Time"], 0),
        I("objectResolution", "Object Resolution (cells)", 14, 3, 28),
        F("objectThreshold", "Object Alpha/Luma Threshold (%)", 35, 0, 100),
        B("objectInvert", "Invert Alpha/Luma", False),
        F("sourceVariation", "Clone Colour Variation (%)", 35, 0, 100),
        E("cloneBlendMode", "Clone Blending Mode", BLEND_OPTS, 0),
        E("layerPosition", "Original Layer",
          ["In Front", "Behind", "Hide Original"], 2),
        C("backgroundColor", "Background Colour", "#101014"),
        F("backgroundAmount", "Background Amount (%)", 100, 0, 100),
    ],
    [
        preset("Default"),
        preset("Photo Wall Tight", countX=8, countY=5, randomPosition=0,
               randomRotation=0, sourceVariation=55, sizeX=100),
        preset("Scattered Collage", countX=5, countY=4, randomPosition=55,
               randomRotation=16, randomScale=22, localScale=112,
               sourceVariation=45),
        preset("Radial Ring", cloneMode=1, count=14, radius=340,
               localScale=52, randomPosition=0, randomRotation=0,
               sourceVariation=40),
        preset("Figure Eight", cloneMode=1, count=22, radius=300,
               radiusModulation=85, localScale=40, lookAtCenter=False,
               randomPosition=0, randomRotation=0),
        preset("Radial Fan", cloneMode=1, count=9, startAngle=-75,
               endAngle=75, radius=360, localScale=58, randomPosition=0,
               randomRotation=0),
        preset("Linear Strip", cloneMode=0, count=7, localScale=62,
               pathPoint1=[0.1, 0.5], pathPoint2=[0.9, 0.5],
               randomPosition=0, randomRotation=0),
        preset("Linear Cascade (Step)", cloneMode=0, count=9, offsetMode=1,
               offsetPositionX=26, offsetPositionY=14, offsetRotation=5,
               offsetScale=-3, localScale=70,
               pathPoint1=[0.14, 0.3], pathPoint2=[0.62, 0.62],
               randomPosition=0, randomRotation=0),
        preset("Offset Spiral", cloneMode=1, count=20, radius=120,
               offsetPositionX=150, offsetRotation=140, offsetScale=55,
               localScale=34, lookAtCenter=False, randomPosition=0,
               randomRotation=0),
        preset("Path S-Curve", cloneMode=3, count=12, localScale=46,
               randomPosition=0, randomRotation=0, sourceVariation=50),
        preset("Path Scatter", cloneMode=3, count=18, localScale=38,
               randomPosition=34, randomRotation=24, randomScale=18),
        preset("Object Alpha Tiles", cloneMode=4, objectResolution=16,
               objectThreshold=30, localScale=94, randomPosition=0,
               randomRotation=0, sourceVariation=30),
        preset("Object Luma Tiles", cloneMode=4, objectBasedOn=1,
               objectResolution=15, objectThreshold=42, localScale=96,
               randomPosition=0, randomRotation=0),
        preset("Object Alpha-Time Wave", cloneMode=4, objectBasedOn=2,
               objectResolution=14, offsetTime=130, localScale=94,
               randomPosition=0, randomRotation=0),
    ],
    [(1.0, XC_GLSL)],
    margin=512,
)

PLUGINS = [PATHBLUR, PIXEL_EXTENDER, XCLONER]
