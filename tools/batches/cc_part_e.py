#!/usr/bin/env python3
"""CC rebuild part E: Color Neutralizer, Color Offset, Composite, Cross
Blur, Kernel, Overbrights, Radial Blur, Radial Fast Blur, Simple Wire
Removal, Threshold, Threshold RGB, Toner. Original controls first (names,
order, ranges from the Cycore FX HD manual / Adobe docs; promo defaults
where the original default is identity, noted per effect), then extensions;
common finish appended by plug(). Research: docs/research/cc_part_e.md.
Own maths throughout; no original code."""
from claude_cycore_common import plug, preset, F, I, B, E, C, P, A  # noqa: F401


def SEED():
    return I("seed", "Random Seed", 1, 0, 9999)


def QUAL(d=1):
    return E("quality", "Quality",
             ["Fast (16 taps)", "Medium (32 taps)", "High (48 taps)",
              "Ultra (64 taps)"], d)


def EDGE(d=1):
    return E("edgeMode", "Edge Mode",
             ["Transparent", "Extend Edge Pixels", "Wrap Around",
              "Mirror"], d)


def LAYER(i, label):
    return {"id": i, "type": "layerImage", "label": label}


# ---- shared GLSL (own code) -------------------------------------------------
H = r"""
float ob_e_dith(vec2 q_uv) {
    return fx_hash(floor(fx_px(q_uv)) + vec2(seed * 0.37, seed * 0.73)) - 0.5;
}
vec3 ob_e_srgb(vec3 q_c) { return fx_srgb(clamp(q_c, vec3(0.0), vec3(8.0))); }
vec3 ob_e_lin(vec3 q_c) { return fx_lin(clamp(q_c, vec3(0.0), vec3(8.0))); }
float ob_e_light(vec3 q_c) {
    return (max(max(q_c.r, q_c.g), q_c.b)
          + min(min(q_c.r, q_c.g), q_c.b)) * 0.5;
}
vec3 ob_e_softclip(vec3 q_c, float q_amt) {
    vec3 q_s = q_c / (1.0 + max(q_c - vec3(0.75), vec3(0.0)) * 1.6);
    return mix(q_c, q_s, clamp(q_amt, 0.0, 1.0));
}
float ob_e_curve_w(float q_t, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    if (q_m == 1) return exp(-2.6 * q_t * q_t);
    if (q_m == 2) return max(1.0 - abs(q_t), 0.0);
    if (q_m == 3) return pow(max(1.0 - q_t * q_t, 0.0), 1.5);
    return 1.0;
}
vec4 ob_e_sample(vec2 q_uv, float q_edge) {
    return fx_src(ob_edge_uv(q_uv, q_edge));
}
"""

# Half-res disc pre-blur pass; needs preBlurRadius, quality, edgeMode, seed.
DISC_PASS = (0.5, H + r"""
vec4 aurea_main(vec2 uv) {
    float q_r = max(preBlurRadius, 0.0);
    if (q_r < 0.5) return fx_src(uv);
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_rot = fx_hash1(seed) * 6.2831853;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + q_rot;
        float q_w = exp(-2.2 * q_t);
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r * sqrt(q_t));
        q_sum += ob_e_sample(uv + q_o, edgeMode) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
""")


# ---- 1. CC Color Neutralizer -------------------------------------------------
# Original: 3 Unbalance pickers, Shadows/Midtones/Highlights RGB sliders,
# Pinning, Blend w. Original, Special: View, Black/White Point. Identity at
# default (black/grey/white pickers) -> promo warm-cast correction pickers.
NEUTRALIZER = plug(
    "color-neutralizer", "CC Color Neutralizer", "CC Color Correction",
    "Neutralizes a colour cast at shadow, midtone and highlight references "
    "while preserving lightness.",
    [
        C("shadowsUnbalance", "Shadows Unbalance", "#241A12"),
        C("midtonesUnbalance", "Midtones Unbalance", "#9A8066"),
        C("highlightsUnbalance", "Highlights Unbalance", "#FFF0D8"),
        F("shadowsRed", "Shadows Red", 0, -100, 100),
        F("shadowsGreen", "Shadows Green", 0, -100, 100),
        F("shadowsBlue", "Shadows Blue", 0, -100, 100),
        F("midtonesRed", "Midtones Red", 0, -100, 100),
        F("midtonesGreen", "Midtones Green", 0, -100, 100),
        F("midtonesBlue", "Midtones Blue", 0, -100, 100),
        F("highlightsRed", "Highlights Red", 0, -100, 100),
        F("highlightsGreen", "Highlights Green", 0, -100, 100),
        F("highlightsBlue", "Highlights Blue", 0, -100, 100),
        F("pinning", "Pinning", 0, 0, 100),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        E("view", "View",
          ["Final Result", "View Correction B to W",
           "View Correction Stair"], 0),
        F("blackPoint", "Black Point", 0, 0, 100),
        F("whitePoint", "White Point", 100, 0, 100),
        # extensions
        F("correctionAmount", "Correction Amount (%)", 100, 0, 200),
        F("shadowsStrength", "Shadows Strength (%)", 100, 0, 200),
        F("midtonesStrength", "Midtones Strength (%)", 100, 0, 200),
        F("highlightsStrength", "Highlights Strength (%)", 100, 0, 200),
        F("preserveLightness", "Preserve Lightness (%)", 70, 0, 100),
        F("saturationLimit", "Saturation Limit (%)", 140, 0, 300),
        F("tonalWidth", "Tonal Width (%)", 50, 5, 100),
        F("midPoint", "Midtone Center (%)", 50, 10, 90),
        B("linkChannels", "Link Channel Correction", False),
        F("softClip", "Soft Clip Highlights (%)", 40, 0, 100),
        F("ditherAmount", "Dither (%)", 25, 0, 100),
        B("viewGrid", "Correction View Grid", True),
        F("curveOverlay", "Curve Overlay (%)", 70, 0, 100),
        F("castBoost", "Extra Cast Removal (%)", 0, -100, 200),
        SEED(),
    ],
    [preset("Default"),
     preset("Remove Warm Cast", midtonesUnbalance="#A8875F",
            highlightsUnbalance="#FFE8C4", shadowsUnbalance="#2A1D10",
            correctionAmount=115, pinning=25),
     preset("Remove Cool Cast", midtonesUnbalance="#6E8296",
            highlightsUnbalance="#E2F0FF", shadowsUnbalance="#101A24",
            correctionAmount=110, preserveLightness=85),
     preset("Tungsten Rescue", midtonesUnbalance="#B07A3E",
            highlightsUnbalance="#FFD9A0", shadowsUnbalance="#33200E",
            correctionAmount=140, castBoost=40, pinning=35),
     preset("Fluorescent Fix", midtonesUnbalance="#7FA06A",
            highlightsUnbalance="#E4FFD8", shadowsUnbalance="#16240F",
            midtonesGreen=-18, correctionAmount=120),
     preset("Magenta Stage Light", midtonesUnbalance="#A05A8C",
            highlightsUnbalance="#FFD8F2", shadowsUnbalance="#2A1024",
            correctionAmount=130, saturationLimit=110),
     preset("Add Warmth Back", midtonesRed=28, midtonesGreen=8,
            midtonesBlue=-24, highlightsRed=18, shadowsBlue=-12,
            correctionAmount=90),
     preset("Teal Shadows Orange Highs", shadowsRed=-30, shadowsGreen=14,
            shadowsBlue=34, highlightsRed=34, highlightsBlue=-30,
            midtonesUnbalance="#808080", highlightsUnbalance="#FFFFFF",
            shadowsUnbalance="#000000"),
     preset("Split Tone Faded", shadowsRed=16, shadowsBlue=30,
            highlightsRed=26, highlightsGreen=14, pinning=45,
            saturationLimit=80),
     preset("Skin Tone Neutral", midtonesUnbalance="#A88A72",
            highlightsUnbalance="#F4E4D4", preserveLightness=90,
            correctionAmount=85, tonalWidth=38),
     preset("Deep Shadow Clean", shadowsUnbalance="#1E2A38",
            shadowsStrength=170, midtonesStrength=60,
            highlightsStrength=40, blackPoint=12),
     preset("Highlight Only", highlightsUnbalance="#FFE2B8",
            highlightsStrength=180, shadowsStrength=0, midtonesStrength=30,
            whitePoint=82, pinning=30),
     preset("View Correction Stair", view=2, curveOverlay=90),
     preset("View Correction Ramp", view=1, midtonesUnbalance="#8C6E4E",
            curveOverlay=100, viewGrid=True)],
    [(1.0, H + r"""
vec3 ob_e_delta(vec3 q_unb, vec3 q_slider, float q_strength) {
    vec3 q_u = ob_e_srgb(q_unb);
    float q_grey = ob_e_light(q_u);
    vec3 q_d = (vec3(q_grey) - q_u) * q_strength;
    q_d += q_slider * 0.0022;
    if (linkChannels > 0.5) q_d = vec3(dot(q_d, vec3(0.3333)));
    return q_d;
}
vec3 ob_e_correct(vec3 q_s) {
    float q_l = ob_e_light(clamp(q_s, vec3(0.0), vec3(1.0)));
    float q_bp = blackPoint * 0.01;
    float q_wp = max(whitePoint * 0.01, q_bp + 0.05);
    float q_t = clamp((q_l - q_bp) / (q_wp - q_bp), 0.0, 1.0);
    float q_mid = midPoint * 0.01;
    float q_wid = mix(0.25, 1.4, tonalWidth * 0.01);
    float q_ws = pow(clamp(1.0 - q_t / max(q_mid, 0.05), 0.0, 1.0), q_wid);
    float q_wh = pow(clamp((q_t - q_mid) / max(1.0 - q_mid, 0.05),
                           0.0, 1.0), q_wid);
    float q_wm = max(1.0 - q_ws - q_wh, 0.0);
    float q_wsum = max(q_ws + q_wm + q_wh, 1e-4);
    vec3 q_d = ob_e_delta(shadowsUnbalance.rgb,
                          vec3(shadowsRed, shadowsGreen, shadowsBlue),
                          shadowsStrength * 0.01) * (q_ws / q_wsum)
             + ob_e_delta(midtonesUnbalance.rgb,
                          vec3(midtonesRed, midtonesGreen, midtonesBlue),
                          midtonesStrength * 0.01) * (q_wm / q_wsum)
             + ob_e_delta(highlightsUnbalance.rgb,
                          vec3(highlightsRed, highlightsGreen,
                               highlightsBlue),
                          highlightsStrength * 0.01) * (q_wh / q_wsum);
    float q_pin = pinning * 0.01;
    float q_fade = mix(1.0, smoothstep(0.0, 0.45, q_t)
                          * smoothstep(1.0, 0.55, q_t), q_pin);
    float q_amt = correctionAmount * 0.01 * (1.0 + castBoost * 0.005);
    vec3 q_out = q_s + q_d * q_amt * q_fade;
    float q_l2 = ob_e_light(clamp(q_out, vec3(0.0), vec3(1.0)));
    q_out += vec3((q_l - q_l2) * preserveLightness * 0.01);
    float q_lum = dot(q_out, vec3(0.299, 0.587, 0.114));
    vec3 q_chroma = q_out - vec3(q_lum);
    float q_sat = length(q_chroma);
    float q_lim = saturationLimit * 0.01 * 0.45;
    if (q_sat > q_lim) q_out = vec3(q_lum) + q_chroma * (q_lim / q_sat);
    return ob_e_softclip(q_out, softClip * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_s = ob_e_srgb(q_st.rgb);
    vec3 q_out;
    float q_alpha = q_st.a;
    if (view > 0.5) {
        float q_x = uv.x;
        if (view > 1.5) q_x = floor(q_x * 11.0) / 10.0;
        q_x = clamp(q_x, 0.0, 1.0);
        vec3 q_ramp = vec3(q_x);
        vec3 q_corr = ob_e_correct(q_ramp);
        if (uv.y < 0.16) q_out = q_ramp;
        else if (uv.y < 0.42) q_out = q_corr;
        else if (uv.y < 0.58) q_out = vec3(0.5) + (q_corr - q_ramp);
        else {
            q_out = vec3(0.08);
            if (viewGrid > 0.5) {
                vec2 q_g = abs(fract(vec2(uv.x * 10.0,
                    (uv.y - 0.58) / 0.42 * 10.0)) - 0.5);
                q_out += vec3(smoothstep(0.48, 0.5, max(q_g.x, q_g.y))
                              * 0.18);
            }
            float q_gy = 1.0 - (uv.y - 0.58) / 0.42;
            vec3 q_curve = ob_e_correct(vec3(uv.x));
            vec3 q_dist = abs(vec3(q_gy) - q_curve);
            vec3 q_line = smoothstep(vec3(0.012), vec3(0.002), q_dist);
            q_out = mix(q_out, vec3(1.0, 0.25, 0.25),
                        q_line.r * curveOverlay * 0.01);
            q_out = mix(q_out, vec3(0.3, 1.0, 0.3),
                        q_line.g * curveOverlay * 0.01);
            q_out = mix(q_out, vec3(0.35, 0.55, 1.0),
                        q_line.b * curveOverlay * 0.01);
        }
        q_alpha = 1.0;
    } else {
        q_out = ob_e_correct(q_s);
        q_out = mix(q_out, q_s, blendWithOriginal * 0.01);
    }
    q_out += vec3(ob_e_dith(uv) * ditherAmount * 0.01 / 255.0 * 8.0);
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))), q_alpha));
}
""")],
    0)

# ---- 2. CC Color Offset ------------------------------------------------------
# Original: Red/Green/Blue Phase (degrees, two revolutions = identity),
# Overflow Wrap/Solarize/Polarize. Identity at 0 -> promo phases.
COLOR_OFFSET = plug(
    "color-offset", "CC Color Offset", "CC Color Correction",
    "Rotates each colour channel value by a phase, wrapping, solarizing or "
    "polarizing the overflow.",
    [
        A("redPhase", "Red Phase", 60),
        A("greenPhase", "Green Phase", 180),
        A("bluePhase", "Blue Phase", 300),
        E("overflow", "Overflow", ["Wrap", "Solarize", "Polarize"], 0),
        # extensions
        A("masterPhase", "Master Phase", 0),
        F("redAmount", "Red Phase Amount (%)", 100, 0, 200),
        F("greenAmount", "Green Phase Amount (%)", 100, 0, 200),
        F("blueAmount", "Blue Phase Amount (%)", 100, 0, 200),
        F("phaseSpeed", "Phase Animation (deg/s)", 0, -360, 360),
        E("channelSwap", "Channel Order",
          ["RGB", "GBR", "BRG", "RBG", "BGR", "GRB"], 0),
        A("hueRotate", "Extra Hue Rotate", 0),
        F("saturationMix", "Saturation After (%)", 100, 0, 300),
        F("preserveLightness", "Preserve Lightness (%)", 0, 0, 100),
        F("softWrap", "Soft Overflow Blend (%)", 35, 0, 100),
        F("posterize", "Posterize Steps", 0, 0, 32),
        F("gammaCurve", "Input Gamma", 1.0, 0.2, 3),
        F("redContrast", "Red Contrast (%)", 100, 0, 300),
        F("greenContrast", "Green Contrast (%)", 100, 0, 300),
        F("blueContrast", "Blue Contrast (%)", 100, 0, 300),
        F("redBrightness", "Red Brightness (%)", 0, -100, 100),
        F("greenBrightness", "Green Brightness (%)", 0, -100, 100),
        F("blueBrightness", "Blue Brightness (%)", 0, -100, 100),
        F("alphaOffset", "Alpha Phase (%)", 0, 0, 100),
        F("invertMix", "Invert Mix (%)", 0, 0, 100),
        F("ditherAmount", "Dither (%)", 30, 0, 100),
        E("viewMode", "View",
          ["Final Result", "Phase Ramp", "Channel Split"], 0),
        F("overflowBlend", "Overflow Mode Blend (%)", 0, 0, 100),
        B("linkPhases", "Link Phases To Red", False),
        C("phaseTint", "Phase Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        SEED(),
    ],
    [preset("Default"),
     preset("Psychedelic Polarize", redPhase=120, greenPhase=240,
            bluePhase=360, overflow=2, saturationMix=140),
     preset("Solarize Portrait", redPhase=200, greenPhase=200,
            bluePhase=200, overflow=1, softWrap=60),
     preset("Wrap Poster", redPhase=90, greenPhase=90, bluePhase=90,
            overflow=0, posterize=6, ditherAmount=60),
     preset("Channel Cycle", channelSwap=1, redPhase=0, greenPhase=0,
            bluePhase=0, hueRotate=40),
     preset("Infrared False Colour", redPhase=300, greenPhase=60,
            bluePhase=140, channelSwap=4, saturationMix=160),
     preset("Acid Trip Animated", phaseSpeed=45, overflow=2,
            redPhase=0, greenPhase=120, bluePhase=240),
     preset("Subtle Film Shift", redPhase=18, greenPhase=-12,
            bluePhase=24, softWrap=80, saturationMix=105),
     preset("Negative Ghost", invertMix=100, redPhase=40,
            greenPhase=40, bluePhase=40, overflow=1),
     preset("Duotone Wrap", redPhase=180, greenPhase=180, bluePhase=0,
            posterize=4, saturationMix=60),
     preset("Alpha Phase Cutout", alphaOffset=45, redPhase=120,
            greenPhase=200, bluePhase=280),
     preset("High Contrast Solar", overflow=1, redContrast=180,
            greenContrast=180, blueContrast=180, gammaCurve=1.4),
     preset("Phase Ramp View", viewMode=1, overflow=2),
     preset("Channel Split View", viewMode=2, redPhase=90,
            greenPhase=210, bluePhase=330)],
    [(1.0, H + r"""
float ob_e_overflow(float q_v, float q_mode) {
    int q_m = int(floor(q_mode + 0.5));
    float q_wrap = fract(q_v);
    float q_sol = 1.0 - abs(1.0 - 2.0 * fract(q_v * 0.5 + 0.5));
    q_sol = abs(mod(q_v, 2.0) - 1.0);
    q_sol = 1.0 - q_sol;
    float q_pol = 0.5 - 0.5 * cos(q_v * 6.2831853);
    float q_r = q_wrap;
    if (q_m == 1) q_r = q_sol;
    if (q_m == 2) q_r = q_pol;
    float q_next = q_m == 0 ? q_sol : (q_m == 1 ? q_pol : q_wrap);
    return mix(q_r, q_next, overflowBlend * 0.01);
}
vec3 ob_e_offset(vec3 q_s, vec2 q_uv) {
    vec3 q_c = pow(clamp(q_s, vec3(0.0), vec3(1.0)),
                   vec3(1.0 / max(gammaCurve, 0.05)));
    q_c = (q_c - vec3(0.5)) * vec3(redContrast, greenContrast,
                                   blueContrast) * 0.01 + vec3(0.5);
    q_c += vec3(redBrightness, greenBrightness, blueBrightness) * 0.005;
    float q_anim = phaseSpeed * aurea.time.x;
    vec3 q_phase = vec3(redPhase, greenPhase, bluePhase)
                 * 57.2957795;
    if (linkPhases > 0.5) q_phase = vec3(q_phase.r);
    q_phase *= vec3(redAmount, greenAmount, blueAmount) * 0.01;
    q_phase += vec3(masterPhase * 57.2957795 + q_anim);
    vec3 q_shift = q_phase / 720.0;
    q_shift += vec3(ob_e_dith(q_uv) * ditherAmount * 0.01 / 255.0 * 4.0);
    vec3 q_v = q_c + q_shift;
    vec3 q_out = vec3(ob_e_overflow(q_v.r, overflow),
                      ob_e_overflow(q_v.g, overflow),
                      ob_e_overflow(q_v.b, overflow));
    float q_soft = softWrap * 0.01;
    if (q_soft > 0.001) {
        // soften the overflow seam by blending toward the clamped value
        // near the wrap boundary
        vec3 q_clamped = clamp(q_v, vec3(0.0), vec3(1.0));
        vec3 q_near = smoothstep(vec3(0.35), vec3(0.5),
                                 abs(fract(q_v) - vec3(0.5)));
        q_out = mix(q_out, q_clamped, q_soft * 0.4 * q_near);
    }
    int q_sw = int(floor(channelSwap + 0.5));
    if (q_sw == 1) q_out = q_out.gbr;
    if (q_sw == 2) q_out = q_out.brg;
    if (q_sw == 3) q_out = q_out.rbg;
    if (q_sw == 4) q_out = q_out.bgr;
    if (q_sw == 5) q_out = q_out.grb;
    if (abs(hueRotate) > 0.001) q_out = ob_hue(ob_e_lin(q_out), hueRotate);
    else q_out = ob_e_lin(q_out);
    q_out = ob_sat(q_out, saturationMix * 0.01);
    vec3 q_srgb = ob_e_srgb(q_out);
    float q_l0 = ob_e_light(clamp(q_s, vec3(0.0), vec3(1.0)));
    float q_l1 = ob_e_light(clamp(q_srgb, vec3(0.0), vec3(1.0)));
    q_srgb += vec3((q_l0 - q_l1) * preserveLightness * 0.01);
    q_srgb = mix(q_srgb, vec3(1.0) - q_srgb, invertMix * 0.01);
    q_srgb = mix(q_srgb, q_srgb * ob_e_srgb(phaseTint.rgb),
                 tintAmount * 0.01);
    if (posterize > 1.5) {
        float q_steps = floor(posterize + 0.5);
        q_srgb = floor(clamp(q_srgb, vec3(0.0), vec3(0.999)) * q_steps)
               / max(q_steps - 1.0, 1.0);
    }
    return q_srgb;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_s = ob_e_srgb(q_st.rgb);
    vec3 q_out;
    float q_alpha = q_st.a;
    if (viewMode > 1.5) {
        vec3 q_full = ob_e_offset(q_s, uv);
        float q_band = floor(uv.y * 3.0);
        q_out = vec3(q_band < 0.5 ? q_full.r
                     : (q_band < 1.5 ? q_full.g : q_full.b));
        q_alpha = 1.0;
    } else if (viewMode > 0.5) {
        q_out = ob_e_offset(vec3(uv.x), uv);
        q_alpha = 1.0;
    } else {
        q_out = ob_e_offset(q_s, uv);
    }
    if (alphaOffset > 0.5) {
        q_alpha = ob_e_overflow(q_alpha + alphaOffset * 0.01, overflow);
    }
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))), q_alpha));
}
""")],
    0)

# ---- 3. CC Composite ---------------------------------------------------------
# Original: Opacity, Composite Original (In Front/Behind/Copy + all AE
# transfer modes except Dissolve), RGB Only. AUREA has no upstream effect
# stack, so the "effect result" is an honest built-in processed copy
# (blur/sharpen/glow/... extensions); an optional Original Layer input can
# supply the original explicitly. Promo: Behind + glow process so the
# composite is visible immediately (In Front at 100% would hide it).
COMPOSITE_MODES = [
    "In Front", "Behind", "Copy", "Darken", "Multiply", "Color Burn",
    "Classic Color Burn", "Linear Burn", "Darker Color", "Add", "Lighten",
    "Screen", "Color Dodge", "Classic Color Dodge", "Linear Dodge",
    "Lighter Color", "Overlay", "Soft Light", "Hard Light", "Linear Light",
    "Vivid Light", "Pin Light", "Hard Mix", "Difference",
    "Classic Difference", "Exclusion", "Subtract", "Divide", "Hue",
    "Saturation", "Color", "Luminosity", "Stencil Alpha", "Stencil Luma",
    "Silhouette Alpha", "Silhouette Luma", "Alpha Add",
    "Luminescent Premul"]
COMPOSITE = plug(
    "composite", "CC Composite", "CC Channel",
    "Composites the original layer over or under a processed copy of itself "
    "with any transfer mode and opacity.",
    [
        F("opacity", "Opacity", 100, 0, 100),
        E("compositeOriginal", "Composite Original", COMPOSITE_MODES, 1),
        B("rgbOnly", "RGB Only", True),
        # extensions: the built-in "effect result" + placement
        LAYER("originalLayer", "Original Layer (optional)"),
        E("processStyle", "Processed Copy Style",
          ["Blur", "Sharpen", "Glow", "Invert", "Posterize", "Threshold",
           "Hue Shift", "Edge Detect", "Solarize", "Channel Swap"], 2),
        F("processAmount", "Process Amount (%)", 100, 0, 300),
        F("processRadius", "Process Radius (px)", 28, 0, 300),
        F("processThreshold", "Process Threshold (%)", 55, 0, 100),
        A("processHue", "Process Hue Shift", 120),
        F("processSaturation", "Process Saturation (%)", 130, 0, 300),
        F("processContrast", "Process Contrast (%)", 110, 0, 300),
        F("processBrightness", "Process Brightness (%)", 100, 0, 300),
        F("processGamma", "Process Gamma", 1.0, 0.2, 3),
        F("processedOpacity", "Processed Opacity (%)", 100, 0, 100),
        F("offsetX", "Processed Offset X (px)", 0, -300, 300),
        F("offsetY", "Processed Offset Y (px)", 0, -300, 300),
        F("scaleProcessed", "Processed Scale (%)", 100, 25, 300),
        A("rotateProcessed", "Processed Rotation", 0),
        C("tintProcessed", "Processed Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        QUAL(1),
        EDGE(1),
        F("matteSoftness", "Matte Softness (%)", 20, 0, 100),
        F("ditherAmount", "Dither (%)", 20, 0, 100),
        E("viewMode", "View",
          ["Final Result", "Processed Only", "Original Only",
           "Difference"], 0),
        F("edgeGlow", "Edge Glow (%)", 0, 0, 200),
        F("compositeGamma", "Composite Gamma", 1.0, 0.2, 3),
        F("matteExpand", "Matte Expand (%)", 0, -50, 50),
        F("originalSaturation", "Original Saturation (%)", 100, 0, 300),
        SEED(),
    ],
    [preset("Default"),
     preset("Glow Behind Original", compositeOriginal=1, processStyle=2,
            processRadius=42, processAmount=160, opacity=100),
     preset("Blur In Front Screen", compositeOriginal=11, processStyle=0,
            processRadius=36, opacity=75),
     preset("Sharpen Overlay", compositeOriginal=16, processStyle=1,
            processRadius=3, processAmount=140, opacity=85),
     preset("Invert Difference", compositeOriginal=23, processStyle=3,
            opacity=90),
     preset("Posterize Hard Light", compositeOriginal=18, processStyle=4,
            processThreshold=40, opacity=80),
     preset("Threshold Stencil", compositeOriginal=31, processStyle=5,
            processThreshold=50, rgbOnly=False, matteSoftness=35),
     preset("Hue Shift Color Mode", compositeOriginal=30, processStyle=6,
            processHue=160, opacity=95),
     preset("Edge Detect Add", compositeOriginal=9, processStyle=7,
            processRadius=2, processAmount=180, edgeGlow=60),
     preset("Solarize Vivid Light", compositeOriginal=20, processStyle=8,
            opacity=85, processContrast=130),
     preset("Channel Swap Exclusion", compositeOriginal=25,
            processStyle=9, opacity=90),
     preset("Offset Echo Multiply", compositeOriginal=4, processStyle=0,
            offsetX=26, offsetY=18, processRadius=8, opacity=70),
     preset("Scaled Halo Lighten", compositeOriginal=10, processStyle=2,
            scaleProcessed=118, processRadius=30, opacity=100),
     preset("Silhouette Luma Matte", compositeOriginal=34,
            processStyle=0, processRadius=18, rgbOnly=False,
            matteSoftness=50)],
    [(0.5, H + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_r = max(processRadius, 0.0);
    float q_rot = fx_hash1(seed) * 6.2831853;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps);
        float q_a = float(q_i) * 2.39996323 + q_rot;
        float q_w = exp(-2.2 * q_t);
        vec2 q_o = fx_uv(vec2(cos(q_a), sin(q_a)) * q_r * sqrt(q_t));
        q_sum += ob_e_sample(uv + q_o, edgeMode) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    vec4 q_blur_st = fx_straight(q_blur);
    vec3 q_s = ob_e_srgb(q_st.rgb);
    vec3 q_b = ob_e_srgb(q_blur_st.rgb);
    float q_amt = processAmount * 0.01;
    int q_style = int(floor(processStyle + 0.5));
    vec3 q_out = q_b;
    if (q_style == 1) q_out = q_s + (q_s - q_b) * q_amt * 1.5;
    else if (q_style == 2) {
        float q_l = dot(q_b, vec3(0.299, 0.587, 0.114));
        float q_k = smoothstep(processThreshold * 0.01,
                               processThreshold * 0.01 + 0.35, q_l);
        q_out = q_s + q_b * q_k * q_amt;
    } else if (q_style == 3) q_out = mix(q_s, vec3(1.0) - q_s,
                                          clamp(q_amt, 0.0, 1.0));
    else if (q_style == 4) {
        float q_steps = mix(16.0, 3.0, processThreshold * 0.01);
        q_out = floor(clamp(q_s, vec3(0.0), vec3(0.999)) * q_steps)
              / max(q_steps - 1.0, 1.0);
        q_out = mix(q_s, q_out, clamp(q_amt, 0.0, 1.0));
    } else if (q_style == 5) {
        float q_l = dot(q_s, vec3(0.299, 0.587, 0.114));
        q_out = vec3(smoothstep(processThreshold * 0.01 - 0.08,
                                processThreshold * 0.01 + 0.08, q_l));
        q_out = mix(q_s, q_out, clamp(q_amt, 0.0, 1.0));
    } else if (q_style == 6) {
        q_out = ob_e_srgb(ob_hue(q_st.rgb, processHue * q_amt));
    } else if (q_style == 7) {
        q_out = abs(q_s - q_b) * 3.0 * q_amt;
    } else if (q_style == 8) {
        q_out = mix(q_s, 1.0 - abs(1.0 - 2.0 * q_s),
                    clamp(q_amt, 0.0, 1.0));
    } else if (q_style == 9) {
        q_out = mix(q_s, q_s.gbr, clamp(q_amt, 0.0, 1.0));
    } else {
        q_out = mix(q_s, q_b, clamp(q_amt, 0.0, 1.0));
    }
    q_out = (q_out - vec3(0.5)) * processContrast * 0.01 + vec3(0.5);
    q_out *= processBrightness * 0.01;
    q_out = pow(max(q_out, vec3(0.0)), vec3(1.0 / max(processGamma, 0.05)));
    vec3 q_lin = ob_sat(ob_e_lin(q_out), processSaturation * 0.01);
    float q_a = mix(q_st.a, q_blur_st.a,
                    q_style == 0 || q_style == 2 ? 0.7 : 0.0);
    return fx_out(vec4(q_lin, q_a));
}
"""),
     (1.0, H + r"""
vec3 ob_e_hsl(vec3 q_c) {
    vec3 q_hsv = fx_rgb2hsv(clamp(q_c, vec3(0.0), vec3(1.0)));
    float q_l = ob_e_light(q_c);
    float q_s = q_hsv.y;
    return vec3(q_hsv.x, q_s, q_l);
}
vec3 ob_e_from_hsl(vec3 q_h) {
    float q_c = (1.0 - abs(2.0 * q_h.z - 1.0)) * q_h.y;
    vec3 q_rgb = fx_hsv2rgb(vec3(q_h.x, 1.0, 1.0));
    float q_m = q_h.z - q_c * 0.5;
    return clamp(q_rgb * q_c + vec3(q_m), vec3(0.0), vec3(1.0));
}
vec3 ob_e_mode(vec3 q_base, vec3 q_top, int q_m) {
    vec3 q_b = clamp(q_base, vec3(0.0), vec3(1.0));
    vec3 q_t = clamp(q_top, vec3(0.0), vec3(1.0));
    if (q_m == 3) return min(q_b, q_t);
    if (q_m == 4) return q_b * q_t;
    if (q_m == 5 || q_m == 6)
        return 1.0 - (1.0 - q_b) / max(q_t, vec3(0.001));
    if (q_m == 7) return q_b + q_t - vec3(1.0);
    if (q_m == 8) {
        float q_lb = dot(q_b, vec3(0.299, 0.587, 0.114));
        float q_lt = dot(q_t, vec3(0.299, 0.587, 0.114));
        return q_lt < q_lb ? q_t : q_b;
    }
    if (q_m == 9) return q_b + q_t;
    if (q_m == 10) return max(q_b, q_t);
    if (q_m == 11) return q_b + q_t - q_b * q_t;
    if (q_m == 12 || q_m == 13) return q_b / max(vec3(1.0) - q_t,
                                                  vec3(0.001));
    if (q_m == 14) return q_b + q_t;
    if (q_m == 15) {
        float q_lb = dot(q_b, vec3(0.299, 0.587, 0.114));
        float q_lt = dot(q_t, vec3(0.299, 0.587, 0.114));
        return q_lt > q_lb ? q_t : q_b;
    }
    if (q_m == 16)
        return mix(2.0 * q_b * q_t,
                   1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_t), step(0.5, q_b));
    if (q_m == 17)
        return mix(q_b - (1.0 - 2.0 * q_t) * q_b * (1.0 - q_b),
                   q_b + (2.0 * q_t - 1.0)
                       * (sqrt(max(q_b, vec3(0.0))) - q_b),
                   step(0.5, q_t));
    if (q_m == 18)
        return mix(2.0 * q_b * q_t,
                   1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_t), step(0.5, q_t));
    if (q_m == 19) return q_b + 2.0 * q_t - vec3(1.0);
    if (q_m == 20) {
        vec3 q_burn = 1.0 - (1.0 - q_b) / max(2.0 * q_t, vec3(0.001));
        vec3 q_dodge = q_b / max(2.0 * (vec3(1.0) - q_t), vec3(0.001));
        return mix(q_burn, q_dodge, step(0.5, q_t));
    }
    if (q_m == 21) {
        vec3 q_dark = min(q_b, 2.0 * q_t);
        vec3 q_light = max(q_b, 2.0 * q_t - vec3(1.0));
        return mix(q_dark, q_light, step(0.5, q_t));
    }
    if (q_m == 22) return step(vec3(1.0), q_b + q_t);
    if (q_m == 23 || q_m == 24) return abs(q_b - q_t);
    if (q_m == 25) return q_b + q_t - 2.0 * q_b * q_t;
    if (q_m == 26) return q_b - q_t;
    if (q_m == 27) return q_b / max(q_t, vec3(0.001));
    if (q_m >= 28 && q_m <= 31) {
        vec3 q_hb = ob_e_hsl(q_b);
        vec3 q_ht = ob_e_hsl(q_t);
        if (q_m == 28) return ob_e_from_hsl(vec3(q_ht.x, q_hb.y, q_hb.z));
        if (q_m == 29) return ob_e_from_hsl(vec3(q_hb.x, q_ht.y, q_hb.z));
        if (q_m == 30) return ob_e_from_hsl(vec3(q_ht.x, q_ht.y, q_hb.z));
        return ob_e_from_hsl(vec3(q_hb.x, q_hb.y, q_ht.z));
    }
    return q_t;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_puv = uv - vec2(0.5);
    q_puv = fx_rot(q_puv, -rotateProcessed)
          / max(scaleProcessed * 0.01, 0.05) + vec2(0.5);
    q_puv -= fx_uv(vec2(offsetX, offsetY));
    vec4 q_proc = textureLod(fxa, ob_edge_uv(q_puv, edgeMode), 0.0);
    vec4 q_orig = fx_src(uv);
    if (originalLayer_connected)
        q_orig = textureLod(originalLayer, uv, 0.0);
    vec4 q_p = fx_straight(q_proc);
    vec4 q_o = fx_straight(q_orig);
    vec3 q_ps = ob_e_srgb(q_p.rgb);
    vec3 q_os = ob_e_srgb(q_o.rgb);
    q_ps = mix(q_ps, q_ps * ob_e_srgb(tintProcessed.rgb),
               tintAmount * 0.01);
    q_os = ob_e_srgb(ob_sat(ob_e_lin(q_os), originalSaturation * 0.01));
    float q_op = opacity * 0.01;
    float q_pop = processedOpacity * 0.01;
    int q_m = int(floor(compositeOriginal + 0.5));
    vec3 q_out;
    float q_alpha;
    if (viewMode > 2.5) {
        q_out = abs(q_ps - q_os);
        q_alpha = 1.0;
    } else if (viewMode > 1.5) {
        q_out = q_os; q_alpha = q_o.a;
    } else if (viewMode > 0.5) {
        q_out = q_ps; q_alpha = q_p.a * q_pop;
    } else if (q_m == 2) {
        q_out = q_os; q_alpha = q_o.a * q_op;
    } else if (q_m == 0) {
        float q_a = q_o.a * q_op;
        q_out = mix(q_ps, q_os, q_a);
        q_alpha = q_a + q_p.a * q_pop * (1.0 - q_a);
    } else if (q_m == 1) {
        float q_a = q_p.a * q_pop;
        q_out = mix(q_os, q_ps, q_a);
        q_alpha = q_a + q_o.a * q_op * (1.0 - q_a);
    } else if (q_m >= 32 && q_m <= 35) {
        float q_matte;
        if (q_m == 32 || q_m == 34) q_matte = q_o.a;
        else q_matte = dot(q_os, vec3(0.299, 0.587, 0.114)) * q_o.a;
        float q_soft = max(matteSoftness * 0.01, 0.01);
        q_matte = smoothstep(0.5 - q_soft - matteExpand * 0.01,
                             0.5 + q_soft - matteExpand * 0.01, q_matte);
        if (q_m >= 34) q_matte = 1.0 - q_matte;
        q_out = q_ps;
        q_alpha = q_p.a * q_pop * q_matte * q_op;
    } else if (q_m == 36) {
        q_out = mix(q_ps, q_os, q_op * 0.5);
        q_alpha = clamp(q_p.a * q_pop + q_o.a * q_op, 0.0, 1.0);
    } else if (q_m == 37) {
        q_out = q_ps * q_p.a + q_os * q_o.a * q_op;
        q_alpha = clamp(q_p.a * q_pop + q_o.a * q_op, 0.0, 1.0);
    } else {
        vec3 q_blended = ob_e_mode(q_ps, q_os, q_m);
        float q_a = rgbOnly > 0.5 ? q_op : q_op * q_o.a;
        q_out = mix(q_ps, q_blended, clamp(q_a, 0.0, 1.0));
        q_alpha = rgbOnly > 0.5 ? max(q_p.a * q_pop, q_o.a)
                                : q_p.a * q_pop + q_o.a * (1.0 - q_p.a);
    }
    if (edgeGlow > 0.5) {
        vec2 q_e = fx_uv(vec2(2.0, 0.0));
        float q_d = abs(dot(q_os, vec3(0.3333))
                      - dot(ob_e_srgb(fx_straight(fx_src(uv + q_e)).rgb),
                            vec3(0.3333)));
        q_out += vec3(q_d * edgeGlow * 0.01);
    }
    q_out = pow(max(q_out, vec3(0.0)),
                vec3(1.0 / max(compositeGamma, 0.05)));
    q_out += vec3(ob_e_dith(uv) * ditherAmount * 0.01 / 255.0 * 8.0);
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))),
                       clamp(q_alpha, 0.0, 1.0)));
}
""")],
    160)

# ---- 4. CC Cross Blur --------------------------------------------------------
# Original: Radius X, Radius Y, Transfer Mode (Blend/Add/Screen/Multiply/
# Lighten/Darken), Repeat Edge Pixels. Separate H and V blurs composited
# together. Promo radii/transfer show the cross (original ~10/10 Blend).
CROSS_BLUR = plug(
    "cross-blur", "CC Cross Blur", "CC Blur & Sharpen",
    "Blurs horizontally and vertically with independent radii and "
    "composites the two streaks into a cross.",
    [
        F("radiusX", "Radius X", 48, 0, 500),
        F("radiusY", "Radius Y", 18, 0, 500),
        E("transferMode", "Transfer Mode",
          ["Blend", "Add", "Screen", "Multiply", "Lighten", "Darken"], 2),
        B("repeatEdgePixels", "Repeat Edge Pixels", True),
        # extensions
        F("amount", "Amount (%)", 100, 0, 100),
        F("xAmount", "Horizontal Amount (%)", 100, 0, 200),
        F("yAmount", "Vertical Amount (%)", 100, 0, 200),
        F("balance", "X/Y Balance (%)", 50, 0, 100),
        E("blurCurve", "Blur Curve",
          ["Box", "Gaussian", "Triangle", "Soft"], 1),
        QUAL(2),
        F("diagonalAmount", "Diagonal Cross (%)", 0, 0, 100),
        A("diagonalAngle", "Diagonal Angle", 45),
        F("highlightBoost", "Highlight Boost (%)", 0, 0, 300),
        F("highlightThreshold", "Highlight Threshold (%)", 60, 0, 100),
        C("streakTint", "Streak Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("protectRadius", "Protect Center Radius (px)", 0, 0, 600),
        P("protectCenter", "Protect Center", [0.5, 0.5]),
        F("protectSoftness", "Protect Softness (%)", 50, 0, 100),
        F("jitterAmount", "Tap Jitter (%)", 60, 0, 100),
        F("animateSpeed", "Radius Animation (Hz)", 0, 0, 5),
        F("animateAmount", "Radius Pulse (%)", 0, 0, 100),
        F("sharpenAmount", "Sharpen Original (%)", 0, 0, 200),
        E("viewMode", "View",
          ["Final Result", "Horizontal Only", "Vertical Only",
           "Cross Matte"], 0),
        F("falloff", "Streak Falloff (%)", 50, 0, 100),
        F("saturationStreak", "Streak Saturation (%)", 100, 0, 300),
        F("alphaAmount", "Alpha Amount (%)", 100, 0, 200),
        F("crossOffsetX", "Cross Offset X (px)", 0, -120, 120),
        F("crossOffsetY", "Cross Offset Y (px)", 0, -120, 120),
        SEED(),
    ],
    [preset("Default"),
     preset("Anamorphic Streak", radiusX=140, radiusY=4, transferMode=2,
            highlightBoost=120, streakTint="#BFD8FF", tintAmount=45),
     preset("Vertical Light Shafts", radiusX=3, radiusY=160,
            transferMode=1, highlightBoost=80),
     preset("Soft Cross Glow", radiusX=70, radiusY=70, transferMode=2,
            blurCurve=3, amount=85),
     preset("Multiply Smear", radiusX=90, radiusY=30, transferMode=3,
            amount=90),
     preset("Lighten Dream", radiusX=55, radiusY=55, transferMode=4,
            protectRadius=120, protectSoftness=70),
     preset("Darken Vignette Cross", radiusX=80, radiusY=80,
            transferMode=5, amount=80),
     preset("Diagonal Star Cross", diagonalAmount=85, diagonalAngle=45,
            radiusX=60, radiusY=60, transferMode=1, highlightBoost=100),
     preset("Box Blur Graphic", blurCurve=0, radiusX=36, radiusY=36,
            transferMode=0, balance=50),
     preset("Protected Portrait", radiusX=64, radiusY=24,
            protectRadius=180, protectSoftness=80, transferMode=2),
     preset("Pulsing Cross", animateSpeed=0.8, animateAmount=55,
            radiusX=70, radiusY=70, transferMode=1),
     preset("Tinted Neon Cross", streakTint="#FF4FD8", tintAmount=70,
            highlightBoost=160, radiusX=100, radiusY=100, transferMode=1),
     preset("Horizontal Only View", viewMode=1, radiusX=90),
     preset("Cross Matte View", viewMode=3, radiusX=70, radiusY=45)],
    [(0.5, H + r"""
vec4 aurea_main(vec2 uv) {
    float q_pulse = 1.0 + sin(aurea.time.x * animateSpeed * 6.2831853)
                  * animateAmount * 0.01 * 0.5;
    float q_r = max(radiusX * q_pulse, 0.0);
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_jit = (fx_hash(uv * 913.7 + vec2(seed)) - 0.5)
                * jitterAmount * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps) * 2.0 - 1.0;
        q_t += q_jit / float(q_taps);
        float q_w = ob_e_curve_w(abs(q_t) * mix(0.4, 1.6, falloff * 0.01),
                                 blurCurve);
        vec2 q_suv = uv + fx_uv(vec2(q_t * q_r, 0.0));
        if (repeatEdgePixels > 0.5) q_suv = clamp(q_suv, vec2(0.001),
                                                  vec2(0.999));
        q_sum += fx_src(q_suv) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
"""),
     (1.0, H + r"""
vec4 ob_e_axis_blur(vec2 q_uv, vec2 q_dir, float q_radius) {
    int q_taps = ob_taps(quality);
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_jit = (fx_hash(q_uv * 731.3 + vec2(seed * 1.7)) - 0.5)
                * jitterAmount * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5) / float(q_taps) * 2.0 - 1.0;
        q_t += q_jit / float(q_taps);
        float q_w = ob_e_curve_w(abs(q_t) * mix(0.4, 1.6, falloff * 0.01),
                                 blurCurve);
        vec2 q_suv = q_uv + fx_uv(q_dir * q_t * q_radius);
        if (repeatEdgePixels > 0.5) q_suv = clamp(q_suv, vec2(0.001),
                                                  vec2(0.999));
        q_sum += fx_src(q_suv) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    float q_pulse = 1.0 + sin(aurea.time.x * animateSpeed * 6.2831853)
                  * animateAmount * 0.01 * 0.5;
    vec4 q_src = fx_src(uv);
    vec4 q_h = textureLod(fxa, uv + fx_uv(vec2(crossOffsetX, 0.0)), 0.0);
    vec4 q_v = ob_e_axis_blur(uv + fx_uv(vec2(0.0, crossOffsetY)),
                              vec2(0.0, 1.0),
                              max(radiusY * q_pulse, 0.0));
    if (diagonalAmount > 0.5) {
        vec2 q_dir = fx_dir(diagonalAngle);
        vec4 q_d1 = ob_e_axis_blur(uv, q_dir,
                                   max(radiusX, radiusY) * q_pulse);
        vec4 q_d2 = ob_e_axis_blur(uv, vec2(-q_dir.y, q_dir.x),
                                   max(radiusX, radiusY) * q_pulse);
        vec4 q_diag = (q_d1 + q_d2) * 0.5;
        q_h = mix(q_h, q_diag, diagonalAmount * 0.01 * 0.5);
        q_v = mix(q_v, q_diag, diagonalAmount * 0.01 * 0.5);
    }
    vec4 q_hs = fx_straight(q_h);
    vec4 q_vs = fx_straight(q_v);
    vec3 q_hc = ob_e_srgb(q_hs.rgb) * xAmount * 0.01;
    vec3 q_vc = ob_e_srgb(q_vs.rgb) * yAmount * 0.01;
    int q_m = int(floor(transferMode + 0.5));
    vec3 q_cross;
    if (q_m == 1) q_cross = q_hc + q_vc;
    else if (q_m == 2) q_cross = q_hc + q_vc - q_hc * q_vc;
    else if (q_m == 3) q_cross = q_hc * q_vc;
    else if (q_m == 4) q_cross = max(q_hc, q_vc);
    else if (q_m == 5) q_cross = min(q_hc, q_vc);
    else q_cross = mix(q_vc, q_hc, balance * 0.01);
    if (highlightBoost > 0.5) {
        float q_l = dot(q_cross, vec3(0.299, 0.587, 0.114));
        float q_k = smoothstep(highlightThreshold * 0.01, 1.0, q_l);
        q_cross += q_cross * q_k * highlightBoost * 0.01;
    }
    q_cross = mix(q_cross, q_cross * ob_e_srgb(streakTint.rgb),
                  tintAmount * 0.01);
    q_cross = ob_e_srgb(ob_sat(ob_e_lin(q_cross),
                               saturationStreak * 0.01));
    vec4 q_ss = fx_straight(q_src);
    vec3 q_orig = ob_e_srgb(q_ss.rgb);
    if (sharpenAmount > 0.5) {
        vec3 q_blurc = (q_hc + q_vc) * 0.5;
        q_orig += (q_orig - q_blurc) * sharpenAmount * 0.01;
    }
    float q_amt = amount * 0.01;
    if (protectRadius > 0.5) {
        float q_d = length(fx_px(uv - protectCenter));
        float q_soft = max(protectRadius * protectSoftness * 0.01, 1.0);
        q_amt *= smoothstep(protectRadius - q_soft,
                            protectRadius + q_soft, q_d);
    }
    vec3 q_out = mix(q_orig, q_cross, q_amt);
    float q_alpha = mix(q_ss.a, max(q_hs.a, q_vs.a) * alphaAmount * 0.01,
                        q_amt);
    if (viewMode > 2.5) {
        float q_matte = clamp(dot(abs(q_cross - q_orig),
                                  vec3(0.3333)) * 2.0, 0.0, 1.0);
        q_out = vec3(q_matte); q_alpha = 1.0;
    } else if (viewMode > 1.5) {
        q_out = q_vc; q_alpha = q_vs.a;
    } else if (viewMode > 0.5) {
        q_out = q_hc; q_alpha = q_hs.a;
    }
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))),
                       clamp(q_alpha, 0.0, 1.0)));
}
""")],
    320)

# ---- 5. CC Kernel ------------------------------------------------------------
# Original: 3x3 matrix (1-L1..3-L3, centre 2-L2), Divider, Absolute
# Values, Blend w. Original. Identity at default -> promo sharpen kernel.
KERNEL = plug(
    "kernel", "CC Kernel", "CC Color Correction",
    "Applies a custom 3x3 convolution kernel for blur, sharpen, emboss and "
    "edge effects.",
    [
        F("l1p1", "1 - L1", 0, -100, 100),
        F("l1p2", "2 - L1", -1, -100, 100),
        F("l1p3", "3 - L1", 0, -100, 100),
        F("l2p1", "1 - L2", -1, -100, 100),
        F("l2p2", "2 - L2", 5, -100, 100),
        F("l2p3", "3 - L2", -1, -100, 100),
        F("l3p1", "1 - L3", 0, -100, 100),
        F("l3p2", "2 - L3", -1, -100, 100),
        F("l3p3", "3 - L3", 0, -100, 100),
        F("divider", "Divider", 1, -100, 100),
        B("absoluteValues", "Absolute Values", False),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        # extensions
        F("offset", "Offset (Bias)", 0, -100, 100),
        B("normalizeKernel", "Normalize by Kernel Sum", False),
        F("kernelAmount", "Kernel Amount (%)", 100, 0, 200),
        F("spacingX", "Sample Spacing X (px)", 1, 0, 16),
        F("spacingY", "Sample Spacing Y (px)", 1, 0, 16),
        A("kernelRotation", "Kernel Rotation", 0),
        E("channelMode", "Apply To",
          ["RGB", "Red Only", "Green Only", "Blue Only", "Luminance",
           "Alpha"], 0),
        EDGE(1),
        F("secondKernelMix", "Second Kernel Mix (%)", 0, 0, 100),
        E("secondStyle", "Second Kernel",
          ["Gaussian Blur", "Find Edges", "Emboss", "Sharpen",
           "Sobel X", "Sobel Y"], 1),
        F("softClip", "Soft Clip (%)", 30, 0, 100),
        F("ditherAmount", "Dither (%)", 25, 0, 100),
        B("alphaKernel", "Apply Kernel to Alpha", False),
        F("invertMix", "Invert Result Mix (%)", 0, 0, 100),
        F("posterize", "Posterize Steps", 0, 0, 32),
        E("viewMode", "View",
          ["Final Result", "Kernel Response", "Edge Matte"], 0),
        F("responseGain", "Response Gain (%)", 100, 0, 400),
        SEED(),
    ],
    [preset("Default"),
     preset("Gaussian Blur", l1p1=1, l1p2=2, l1p3=1, l2p1=2, l2p2=4,
            l2p3=2, l3p1=1, l3p2=2, l3p3=1, divider=16),
     preset("Strong Sharpen", l1p1=0, l1p2=-2, l1p3=0, l2p1=-2, l2p2=9,
            l2p3=-2, l3p1=0, l3p2=-2, l3p3=0, kernelAmount=120),
     preset("Emboss", l1p1=-2, l1p2=-1, l1p3=0, l2p1=-1, l2p2=1, l2p3=1,
            l3p1=0, l3p2=1, l3p3=2, offset=32),
     preset("Find Edges", l1p1=-1, l1p2=-1, l1p3=-1, l2p1=-1, l2p2=8,
            l2p3=-1, l3p1=-1, l3p2=-1, l3p3=-1, absoluteValues=True,
            responseGain=160),
     preset("Sobel Outline", secondKernelMix=100, secondStyle=4,
            absoluteValues=True, channelMode=4, viewMode=2),
     preset("Wide Blur Spacing", l1p1=1, l1p2=2, l1p3=1, l2p1=2, l2p2=4,
            l2p3=2, l3p1=1, l3p2=2, l3p3=1, divider=16, spacingX=6,
            spacingY=6),
     preset("Rotated Emboss", l1p1=-2, l1p2=-1, l1p3=0, l2p1=-1, l2p2=1,
            l2p3=1, l3p1=0, l3p2=1, l3p3=2, kernelRotation=45,
            offset=28),
     preset("Red Channel Edges", channelMode=1, l1p1=-1, l1p2=-1,
            l1p3=-1, l2p1=-1, l2p2=8, l2p3=-1, l3p1=-1, l3p2=-1,
            l3p3=-1, absoluteValues=True),
     preset("Alpha Erode", channelMode=5, alphaKernel=True, l1p1=1,
            l1p2=1, l1p3=1, l2p1=1, l2p2=-8, l2p3=1, l3p1=1, l3p2=1,
            l3p3=1, absoluteValues=True),
     preset("Poster Edge Graphic", secondKernelMix=70, secondStyle=1,
            posterize=5, absoluteValues=True, invertMix=30),
     preset("Motion Smear Kernel", l1p1=0, l1p2=0, l1p3=0, l2p1=1,
            l2p2=1, l2p3=1, l3p1=0, l3p2=0, l3p3=0, divider=3,
            spacingX=10, spacingY=1),
     preset("Kernel Response View", viewMode=1, responseGain=220,
            absoluteValues=True),
     preset("Normalized Custom", l1p1=2, l1p2=3, l1p3=2, l2p1=3, l2p2=6,
            l2p3=3, l3p1=2, l3p2=3, l3p3=2, normalizeKernel=True,
            divider=1)],
    [(1.0, H + r"""
vec4 ob_e_tap(vec2 q_uv, vec2 q_off) {
    vec2 q_r = fx_rot(q_off, kernelRotation);
    vec2 q_suv = q_uv + fx_uv(q_r * vec2(spacingX, spacingY));
    return fx_straight(ob_e_sample(q_suv, edgeMode));
}
vec4 ob_e_convolve(vec2 q_uv, float q_k0, float q_k1, float q_k2,
                   float q_k3, float q_k4, float q_k5,
                   float q_k6, float q_k7, float q_k8) {
    vec4 q_sum = vec4(0.0);
    q_sum += ob_e_tap(q_uv, vec2(-1.0, -1.0)) * q_k0;
    q_sum += ob_e_tap(q_uv, vec2( 0.0, -1.0)) * q_k1;
    q_sum += ob_e_tap(q_uv, vec2( 1.0, -1.0)) * q_k2;
    q_sum += ob_e_tap(q_uv, vec2(-1.0,  0.0)) * q_k3;
    q_sum += ob_e_tap(q_uv, vec2( 0.0,  0.0)) * q_k4;
    q_sum += ob_e_tap(q_uv, vec2( 1.0,  0.0)) * q_k5;
    q_sum += ob_e_tap(q_uv, vec2(-1.0,  1.0)) * q_k6;
    q_sum += ob_e_tap(q_uv, vec2( 0.0,  1.0)) * q_k7;
    q_sum += ob_e_tap(q_uv, vec2( 1.0,  1.0)) * q_k8;
    return q_sum;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_orig = ob_e_srgb(q_st.rgb);
    float q_div = abs(divider) < 0.001 ? 1.0 : divider;
    float q_ksum = l1p1 + l1p2 + l1p3 + l2p1 + l2p2 + l2p3
                 + l3p1 + l3p2 + l3p3;
    if (normalizeKernel > 0.5 && abs(q_ksum) > 0.001) q_div = q_ksum;
    vec4 q_conv = ob_e_convolve(uv, l1p1, l1p2, l1p3, l2p1, l2p2, l2p3,
                                l3p1, l3p2, l3p3) / q_div;
    vec3 q_out = ob_e_srgb(max(q_conv.rgb, vec3(0.0)));
    if (absoluteValues > 0.5) {
        vec4 q_abs = ob_e_convolve(uv, l1p1, l1p2, l1p3, l2p1, l2p2,
                                   l2p3, l3p1, l3p2, l3p3);
        q_out = ob_e_srgb(abs(q_abs.rgb) / abs(q_div));
    }
    if (secondKernelMix > 0.5) {
        int q_s2 = int(floor(secondStyle + 0.5));
        vec4 q_c2;
        if (q_s2 == 0) q_c2 = ob_e_convolve(uv, 1.0, 2.0, 1.0, 2.0, 4.0,
                                            2.0, 1.0, 2.0, 1.0) / 16.0;
        else if (q_s2 == 1) q_c2 = ob_e_convolve(uv, -1.0, -1.0, -1.0,
                                                 -1.0, 8.0, -1.0,
                                                 -1.0, -1.0, -1.0);
        else if (q_s2 == 2) q_c2 = ob_e_convolve(uv, -2.0, -1.0, 0.0,
                                                 -1.0, 1.0, 1.0,
                                                 0.0, 1.0, 2.0);
        else if (q_s2 == 3) q_c2 = ob_e_convolve(uv, 0.0, -1.0, 0.0,
                                                 -1.0, 5.0, -1.0,
                                                 0.0, -1.0, 0.0);
        else if (q_s2 == 4) q_c2 = ob_e_convolve(uv, -1.0, 0.0, 1.0,
                                                 -2.0, 0.0, 2.0,
                                                 -1.0, 0.0, 1.0);
        else q_c2 = ob_e_convolve(uv, -1.0, -2.0, -1.0, 0.0, 0.0, 0.0,
                                  1.0, 2.0, 1.0);
        vec3 q_out2 = absoluteValues > 0.5
            ? ob_e_srgb(abs(q_c2.rgb)) : ob_e_srgb(max(q_c2.rgb, vec3(0.0)));
        q_out = mix(q_out, q_out2, secondKernelMix * 0.01);
    }
    q_out = q_orig + (q_out - q_orig) * kernelAmount * 0.01;
    q_out += vec3(offset * 0.01);
    int q_ch = int(floor(channelMode + 0.5));
    if (q_ch == 1) q_out = vec3(q_out.r, q_orig.g, q_orig.b);
    else if (q_ch == 2) q_out = vec3(q_orig.r, q_out.g, q_orig.b);
    else if (q_ch == 3) q_out = vec3(q_orig.r, q_orig.g, q_out.b);
    else if (q_ch == 4) {
        float q_l = dot(q_out, vec3(0.299, 0.587, 0.114));
        q_out = vec3(q_l);
    } else if (q_ch == 5) q_out = q_orig;
    q_out = ob_e_softclip(q_out, softClip * 0.01);
    q_out = mix(q_out, vec3(1.0) - q_out, invertMix * 0.01);
    if (posterize > 1.5) {
        float q_steps = floor(posterize + 0.5);
        q_out = floor(clamp(q_out, vec3(0.0), vec3(0.999)) * q_steps)
              / max(q_steps - 1.0, 1.0);
    }
    float q_alpha = q_st.a;
    if (alphaKernel > 0.5 || q_ch == 5) {
        q_alpha = clamp(abs(q_conv.a) * responseGain * 0.01, 0.0, 1.0);
        if (absoluteValues < 0.5)
            q_alpha = clamp(q_conv.a, 0.0, 1.0);
    }
    if (viewMode > 1.5) {
        float q_resp = clamp(dot(abs(q_out - q_orig), vec3(0.3333))
                             * responseGain * 0.01, 0.0, 1.0);
        q_out = vec3(q_resp); q_alpha = 1.0;
    } else if (viewMode > 0.5) {
        q_out = clamp(abs(q_out - vec3(0.5)) * 2.0
                      * responseGain * 0.01, vec3(0.0), vec3(1.0));
        q_alpha = 1.0;
    } else {
        q_out = mix(q_out, q_orig, blendWithOriginal * 0.01);
    }
    q_out += vec3(ob_e_dith(uv) * ditherAmount * 0.01 / 255.0 * 8.0);
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))),
                       clamp(q_alpha, 0.0, 1.0)));
}
""")],
    24)

# ---- 6. CC Overbrights -------------------------------------------------------
# Original (32 bpc utility): Channels (RGB/Lightness/Luminance x Solid/Clip),
# Clip Color. AUREA source is linear HDR-capable; promo Pre-Exposure
# extension default reveals near-clipping highlights (original finds none
# below 1.0, and none at all in 8/16 bpc).
OVERBRIGHTS = plug(
    "overbrights", "CC Overbrights", "CC Utility",
    "Identifies overbright HDR values by RGB channel, lightness or "
    "luminance, as a solid extraction or clip-colour overlay.",
    [
        E("channels", "Channels",
          ["RGB Solid", "Lightness Solid", "Luminance Solid", "RGB Clip",
           "Lightness Clip", "Luminance Clip"], 3),
        C("clipColor", "Clip Color", "#FF00FF"),
        # extensions
        F("threshold", "Overbright Threshold (%)", 100, 10, 400),
        F("preExposure", "Pre-Exposure (stops)", 1.2, -4, 6),
        F("softKnee", "Soft Knee (%)", 8, 0, 100),
        F("clipOpacity", "Clip Opacity (%)", 100, 0, 100),
        C("solidBackground", "Solid Background", "#000000"),
        F("backgroundOpacity", "Background Opacity (%)", 100, 0, 100),
        B("showUnderbrights", "Show Underbrights", False),
        F("underThreshold", "Underbright Threshold (%)", 2, 0, 50),
        C("underColor", "Underbright Color", "#2244FF"),
        F("zebraAmount", "Zebra Stripes (%)", 0, 0, 100),
        F("zebraScale", "Zebra Scale (px)", 14, 2, 80),
        F("zebraSpeed", "Zebra Speed (Hz)", 0.5, 0, 5),
        F("outlineWidth", "Outline Width (px)", 0, 0, 12),
        C("outlineColor", "Outline Color", "#FFFFFF"),
        C("redMark", "Red Channel Mark", "#FF2020"),
        C("greenMark", "Green Channel Mark", "#20FF40"),
        C("blueMark", "Blue Channel Mark", "#3060FF"),
        F("dimBase", "Dim Base Image (%)", 0, 0, 100),
        F("desaturateBase", "Desaturate Base (%)", 0, 0, 100),
        F("blinkSpeed", "Blink Speed (Hz)", 0, 0, 6),
        B("maskOnly", "Output Mask Only", False),
        F("viewGamma", "View Gamma", 1.0, 0.2, 3),
        F("ditherAmount", "Dither (%)", 20, 0, 100),
        F("highlightRecovery", "Highlight Recovery (%)", 0, 0, 100),
        F("solidGain", "Solid Gain (%)", 100, 0, 300),
        B("invertMask", "Invert Overbright Mask", False),
        F("channelIsolation", "Channel Isolation (%)", 100, 0, 100),
        SEED(),
    ],
    [preset("Default"),
     preset("RGB Solid Extraction", channels=0, preExposure=1.6),
     preset("Luminance Clip Cyan", channels=5, clipColor="#00FFFF",
            dimBase=35, desaturateBase=60),
     preset("Lightness Solid", channels=1, preExposure=2.0,
            solidBackground="#101010"),
     preset("Strict HDR Check", threshold=100, preExposure=0,
            softKnee=0, zebraAmount=70),
     preset("Near Clip Warning", threshold=82, preExposure=0,
            clipColor="#FF8000", zebraAmount=50, zebraScale=10),
     preset("Zebra Broadcast", channels=5, zebraAmount=100,
            zebraSpeed=1.2, threshold=95, preExposure=0.4),
     preset("Under And Over", showUnderbrights=True, underThreshold=4,
            channels=3, dimBase=25),
     preset("Outlined Highlights", outlineWidth=3, clipOpacity=55,
            channels=3, preExposure=1.0),
     preset("Mask For Keying", maskOnly=True, channels=0,
            preExposure=1.4, softKnee=20),
     preset("Highlight Recovery Preview", highlightRecovery=80,
            channels=5, clipOpacity=35, preExposure=1.8),
     preset("Blinking Clip Alert", blinkSpeed=1.5, channels=3,
            clipColor="#FF0040"),
     preset("Custom Channel Marks", channels=0, redMark="#FF00FF",
            greenMark="#FFFF00", blueMark="#00FFFF", preExposure=1.8),
     preset("Dim Desat Monitor", dimBase=55, desaturateBase=85,
            channels=4, clipColor="#FF2020", preExposure=1.0)],
    [(1.0, H + r"""
float ob_e_metric(vec3 q_lin, int q_kind) {
    if (q_kind == 0) return max(max(q_lin.r, q_lin.g), q_lin.b);
    if (q_kind == 1) return ob_e_light(q_lin);
    return fx_luma(q_lin);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_lin = q_st.rgb * exp2(preExposure);
    int q_ch = int(floor(channels + 0.5));
    int q_kind = q_ch == 0 || q_ch == 3 ? 0
               : (q_ch == 1 || q_ch == 4 ? 1 : 2);
    bool q_solid = q_ch < 3;
    float q_th = threshold * 0.01;
    float q_knee = max(softKnee * 0.01, 0.001);
    float q_metric = ob_e_metric(q_lin, q_kind);
    float q_over = smoothstep(q_th - q_knee, q_th + q_knee, q_metric);
    if (invertMask > 0.5) q_over = 1.0 - q_over;
    vec3 q_chan_over = smoothstep(vec3(q_th - q_knee),
                                  vec3(q_th + q_knee), q_lin);
    float q_under = 0.0;
    if (showUnderbrights > 0.5) {
        q_under = 1.0 - smoothstep(underThreshold * 0.01,
                                   underThreshold * 0.01 + q_knee,
                                   q_metric);
    }
    vec3 q_base = ob_e_srgb(q_st.rgb);
    q_base = pow(max(q_base, vec3(0.0)), vec3(1.0 / max(viewGamma, 0.05)));
    float q_lum = dot(q_base, vec3(0.299, 0.587, 0.114));
    q_base = mix(q_base, vec3(q_lum), desaturateBase * 0.01);
    q_base *= 1.0 - dimBase * 0.01 * 0.8;
    if (highlightRecovery > 0.5) {
        vec3 q_rec = q_lin / (1.0 + max(q_lin - vec3(q_th), vec3(0.0))
                              * highlightRecovery * 0.01 * 2.0);
        q_base = mix(q_base, ob_e_srgb(q_rec),
                     highlightRecovery * 0.01);
    }
    float q_blink = 1.0;
    if (blinkSpeed > 0.01)
        q_blink = step(0.0, sin(aurea.time.x * blinkSpeed * 6.2831853));
    float q_zebra = 1.0;
    if (zebraAmount > 0.5) {
        vec2 q_px = fx_px(uv);
        float q_stripe = step(0.5, fract((q_px.x + q_px.y)
            / max(zebraScale, 1.0)
            + aurea.time.x * zebraSpeed + seed * 0.01));
        q_zebra = mix(1.0, q_stripe, zebraAmount * 0.01);
    }
    vec3 q_mark;
    if (q_kind == 0) {
        q_mark = ob_e_srgb(redMark.rgb) * q_chan_over.r
               + ob_e_srgb(greenMark.rgb) * q_chan_over.g
               + ob_e_srgb(blueMark.rgb) * q_chan_over.b;
        q_mark = mix(vec3(dot(q_mark, vec3(0.3333))), q_mark,
                     channelIsolation * 0.01);
        q_mark = clamp(q_mark * solidGain * 0.01, vec3(0.0), vec3(1.0));
    } else {
        q_mark = ob_e_srgb(clipColor.rgb);
    }
    vec3 q_out;
    float q_alpha = q_st.a;
    if (maskOnly > 0.5) {
        q_out = vec3(q_over);
        q_alpha = 1.0;
    } else if (q_solid) {
        vec3 q_bg = ob_e_srgb(solidBackground.rgb);
        q_out = mix(q_bg, q_mark, q_over * q_blink * q_zebra);
        q_out = mix(q_out, ob_e_srgb(underColor.rgb), q_under);
        q_alpha = max(backgroundOpacity * 0.01, q_over);
    } else {
        vec3 q_clip = ob_e_srgb(clipColor.rgb);
        if (q_kind == 0) q_clip = q_mark;
        q_out = mix(q_base, q_clip,
                    q_over * clipOpacity * 0.01 * q_blink * q_zebra);
        q_out = mix(q_out, ob_e_srgb(underColor.rgb),
                    q_under * clipOpacity * 0.01);
    }
    if (outlineWidth > 0.5 && maskOnly < 0.5) {
        float q_w = outlineWidth;
        float q_n = 0.0;
        vec2 q_offs[4];
        q_offs[0] = vec2(q_w, 0.0); q_offs[1] = vec2(-q_w, 0.0);
        q_offs[2] = vec2(0.0, q_w); q_offs[3] = vec2(0.0, -q_w);
        for (int q_i = 0; q_i < 4; ++q_i) {
            vec4 q_s2 = fx_straight(fx_src(uv + fx_uv(q_offs[q_i])));
            float q_m2 = ob_e_metric(q_s2.rgb * exp2(preExposure), q_kind);
            q_n = max(q_n, smoothstep(q_th - q_knee, q_th + q_knee, q_m2));
        }
        float q_edge = clamp(q_n - q_over, 0.0, 1.0);
        q_out = mix(q_out, ob_e_srgb(outlineColor.rgb), q_edge);
        q_alpha = max(q_alpha, q_edge);
    }
    q_out += vec3(ob_e_dith(uv) * ditherAmount * 0.01 / 255.0 * 8.0);
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))),
                       clamp(q_alpha, 0.0, 1.0)));
}
""")],
    16)

# ---- 7. CC Radial Blur -------------------------------------------------------
# Original: Type (Straight/Fading/Centered Zoom, Rotate, Scratch, Rotate
# Fading), Amount, Quality, Center. Promo amount/quality above the modest
# original defaults so the streaks read immediately.
RADIAL_BLUR = plug(
    "radial-blur", "CC Radial Blur", "CC Blur & Sharpen",
    "Zoom and rotation blur around a centre point, with fading and "
    "back-and-forth scratch variants.",
    [
        E("blurType", "Type",
          ["Straight Zoom", "Fading Zoom", "Centered Zoom", "Rotate",
           "Scratch", "Rotate Fading"], 1),
        F("amount", "Amount", 42, -100, 100),
        F("quality", "Quality", 65, 0, 100),
        P("center", "Center", [0.5, 0.5]),
        # extensions
        F("preBlurRadius", "Pre-Blur Radius (px)", 2, 0, 40),
        EDGE(1),
        F("protectRadius", "Protect Center Radius (px)", 0, 0, 600),
        F("protectSoftness", "Protect Softness (%)", 55, 0, 100),
        F("falloff", "Streak Falloff (%)", 50, 0, 100),
        C("streakTint", "Streak Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("highlightBoost", "Highlight Boost (%)", 0, 0, 300),
        F("highlightThreshold", "Highlight Threshold (%)", 62, 0, 100),
        F("jitterAmount", "Tap Jitter (%)", 55, 0, 100),
        F("animateSpeed", "Amount Animation (Hz)", 0, 0, 5),
        F("animateAmount", "Amount Pulse (%)", 0, 0, 100),
        A("rotationOffset", "Rotation Offset", 0),
        F("innerRadius", "Inner Radius (%)", 0, 0, 100),
        F("outerRadius", "Outer Radius (%)", 100, 5, 200),
        F("ringSoftness", "Ring Softness (%)", 40, 0, 100),
        F("saturationStreak", "Streak Saturation (%)", 100, 0, 300),
        F("sharpenCenter", "Sharpen Center (%)", 0, 0, 200),
        E("viewMode", "View",
          ["Final Result", "Streaks Only", "Protect Matte"], 0),
        F("zoomCurve", "Zoom Curve (%)", 50, 0, 100),
        F("streakLength", "Streak Length Scale (%)", 100, 10, 300),
        C("fadeColor", "Fade Colour", "#000000"),
        F("fadeAmount", "Fade To Colour (%)", 0, 0, 100),
        B("clampStreaks", "Clamp Streak Highlights", False),
        F("alphaStreak", "Alpha Streak (%)", 100, 0, 200),
        SEED(),
    ],
    [preset("Default"),
     preset("Camera Zoom Burst", blurType=2, amount=62, quality=85,
            protectRadius=90),
     preset("Wheel Spin", blurType=3, amount=38, quality=90),
     preset("Scratch Record", blurType=4, amount=30, quality=80,
            jitterAmount=25),
     preset("Fading Spin Dream", blurType=5, amount=55, quality=85,
            falloff=75, protectRadius=70),
     preset("Straight Speed Lines", blurType=0, amount=70, quality=75,
            highlightBoost=90),
     preset("Reverse Zoom", blurType=1, amount=-55, quality=80),
     preset("Off-Center Vortex", blurType=3, amount=48,
            center=[0.32, 0.4], quality=85),
     preset("Protected Subject Zoom", blurType=1, amount=58,
            protectRadius=190, protectSoftness=75, sharpenCenter=60),
     preset("Neon Streaks", blurType=1, amount=66, streakTint="#7FD0FF",
            tintAmount=55, highlightBoost=150),
     preset("Ring Blur Frame", blurType=5, amount=44, innerRadius=42,
            outerRadius=95, ringSoftness=60),
     preset("Pulsing Zoom", blurType=2, amount=45, animateSpeed=0.7,
            animateAmount=60),
     preset("Subtle Motion", blurType=1, amount=14, quality=60,
            preBlurRadius=1),
     preset("Streaks Only View", viewMode=1, blurType=0, amount=60)],
    [DISC_PASS,
     (1.0, H + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    float q_pulse = 1.0 + sin(aurea.time.x * animateSpeed * 6.2831853)
                  * animateAmount * 0.01 * 0.6;
    float q_amt = amount * q_pulse * streakLength * 0.01;
    int q_type = int(floor(blurType + 0.5));
    int q_taps = int(mix(16.0, 64.0, quality * 0.01));
    vec2 q_rel = uv - center;
    float q_dist_px = length(fx_px(q_rel));
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_jit = (fx_hash(uv * 517.7 + vec2(seed)) - 0.5)
                * jitterAmount * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5 + q_jit) / float(q_taps);
        float q_w = 1.0;
        vec2 q_suv;
        if (q_type <= 2) {
            float q_span = q_amt * 0.01;
            float q_s;
            if (q_type == 0) {
                q_s = 1.0 - q_t * q_span;
            } else if (q_type == 1) {
                q_s = 1.0 - pow(q_t, mix(0.5, 2.2, zoomCurve * 0.01))
                    * q_span;
                q_w = exp(-q_t * mix(0.2, 3.2, falloff * 0.01));
            } else {
                q_s = 1.0 + (q_t - 0.5) * q_span;
            }
            q_suv = center + q_rel * max(q_s, 0.02);
        } else {
            float q_ang = q_amt * 0.0174533;
            float q_a;
            if (q_type == 3) {
                q_a = q_t * q_ang;
            } else if (q_type == 4) {
                q_a = (q_t - 0.5) * q_ang;
            } else {
                q_a = q_t * q_ang;
                q_w = exp(-q_t * mix(0.2, 3.2, falloff * 0.01));
            }
            vec2 q_rel_px = fx_px(q_rel);
            vec2 q_rot = fx_rot(q_rel_px, q_a + rotationOffset
                                           * (q_t - 0.5));
            q_suv = center + fx_uv(q_rot);
        }
        q_sum += textureLod(fxa, ob_edge_uv(q_suv, edgeMode), 0.0) * q_w;
        q_wsum += q_w;
    }
    vec4 q_blur = q_sum / max(q_wsum, 1e-5);
    vec4 q_bs = fx_straight(q_blur);
    vec4 q_ss = fx_straight(q_src);
    vec3 q_out = ob_sat(q_bs.rgb, saturationStreak * 0.01);
    q_out = mix(q_out, q_out * streakTint.rgb, tintAmount * 0.01);
    if (highlightBoost > 0.5) {
        float q_l = fx_luma(q_out);
        float q_k = smoothstep(highlightThreshold * 0.01, 1.0, q_l);
        q_out += q_out * q_k * highlightBoost * 0.01;
    }
    float q_mixv = 1.0;
    if (protectRadius > 0.5) {
        float q_soft = max(protectRadius * protectSoftness * 0.01, 1.0);
        q_mixv *= smoothstep(protectRadius - q_soft,
                             protectRadius + q_soft, q_dist_px);
    }
    float q_diag = length(aurea.region.zw) * 0.5;
    float q_rn = q_dist_px / max(q_diag, 1.0) * 100.0;
    float q_rsoft = max(ringSoftness * 0.4, 1.0);
    q_mixv *= smoothstep(innerRadius - q_rsoft, innerRadius + q_rsoft,
                         q_rn);
    q_mixv *= 1.0 - smoothstep(outerRadius - q_rsoft,
                               outerRadius + q_rsoft, q_rn);
    vec3 q_orig = q_ss.rgb;
    if (sharpenCenter > 0.5)
        q_orig += (q_orig - q_bs.rgb) * sharpenCenter * 0.01
                * (1.0 - q_mixv);
    if (clampStreaks > 0.5) q_out = min(q_out, vec3(1.0));
    q_out = mix(q_out, fadeColor.rgb, fadeAmount * 0.01 * q_mixv);
    vec3 q_final = mix(q_orig, q_out, q_mixv);
    float q_alpha = mix(q_ss.a, q_bs.a * alphaStreak * 0.01, q_mixv);
    if (viewMode > 1.5) {
        q_final = vec3(q_mixv); q_alpha = 1.0;
    } else if (viewMode > 0.5) {
        q_final = abs(q_out - q_orig) * 2.0; q_alpha = 1.0;
    }
    return fx_out(vec4(max(q_final, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    260)

# ---- 8. CC Radial Fast Blur --------------------------------------------------
# Original: Center, Amount, Zoom (Standard/Brightest/Darkest). Fast zoom
# blur toward the centre; Brightest/Darkest keep the extreme along the ray.
RADIAL_FAST_BLUR = plug(
    "radial-fast-blur", "CC Radial Fast Blur", "CC Blur & Sharpen",
    "Fast zoom blur radiating from a centre, optionally keeping the "
    "brightest or darkest values along each ray.",
    [
        P("center", "Center", [0.5, 0.5]),
        F("amount", "Amount", 62, 0, 100),
        E("zoom", "Zoom", ["Standard", "Brightest", "Darkest"], 0),
        # extensions
        QUAL(2),
        F("preBlurRadius", "Pre-Blur Radius (px)", 3, 0, 40),
        EDGE(1),
        F("zoomCurve", "Zoom Curve (%)", 50, 0, 100),
        F("falloff", "Ray Falloff (%)", 45, 0, 100),
        F("brightestBoost", "Brightest Boost (%)", 100, 0, 300),
        F("darkestBoost", "Darkest Boost (%)", 100, 0, 300),
        F("protectRadius", "Protect Center Radius (px)", 0, 0, 600),
        F("protectSoftness", "Protect Softness (%)", 55, 0, 100),
        C("streakTint", "Streak Tint", "#FFFFFF"),
        F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("jitterAmount", "Tap Jitter (%)", 50, 0, 100),
        F("animateSpeed", "Amount Animation (Hz)", 0, 0, 5),
        F("animateAmount", "Amount Pulse (%)", 0, 0, 100),
        F("innerRadius", "Inner Radius (%)", 0, 0, 100),
        F("outerRadius", "Outer Radius (%)", 100, 5, 200),
        F("ringSoftness", "Ring Softness (%)", 40, 0, 100),
        F("saturationStreak", "Streak Saturation (%)", 100, 0, 300),
        F("mixOriginal", "Mix Original (%)", 15, 0, 100),
        E("viewMode", "View",
          ["Final Result", "Streaks Only", "Protect Matte"], 0),
        F("highlightThreshold", "Extreme Threshold (%)", 0, 0, 100),
        F("rayLength", "Ray Length Scale (%)", 100, 10, 200),
        C("fadeColor", "Fade Colour", "#000000"),
        F("fadeAmount", "Fade To Colour (%)", 0, 0, 100),
        B("clampRays", "Clamp Ray Highlights", False),
        F("alphaStreak", "Alpha Streak (%)", 100, 0, 200),
        SEED(),
    ],
    [preset("Default"),
     preset("Brightest Light Rays", zoom=1, amount=78,
            brightestBoost=150, falloff=35),
     preset("Darkest Shadow Smear", zoom=2, amount=72,
            darkestBoost=140, falloff=40),
     preset("Warp Speed", amount=92, quality=3, zoomCurve=70,
            protectRadius=60),
     preset("Subtle Zoom", amount=22, quality=1, mixOriginal=45),
     preset("Off-Center Explosion", center=[0.3, 0.62], amount=80,
            zoom=1, brightestBoost=130),
     preset("Protected Face Zoom", amount=68, protectRadius=200,
            protectSoftness=80, mixOriginal=25),
     preset("Golden Hour Rays", zoom=1, amount=70,
            streakTint="#FFC978", tintAmount=50, brightestBoost=160),
     preset("Cold Dark Vortex", zoom=2, amount=85,
            streakTint="#7FA8FF", tintAmount=40, saturationStreak=130),
     preset("Ring Zoom Frame", amount=64, innerRadius=45,
            outerRadius=98, ringSoftness=65),
     preset("Pulsing Warp", amount=58, animateSpeed=0.9,
            animateAmount=65, zoom=1),
     preset("Extreme Threshold Rays", zoom=1, amount=82,
            highlightThreshold=55, brightestBoost=180),
     preset("Fast Preview Quality", amount=60, quality=0,
            preBlurRadius=6),
     preset("Streaks Only View", viewMode=1, amount=75, zoom=1)],
    [DISC_PASS,
     (1.0, H + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    float q_pulse = 1.0 + sin(aurea.time.x * animateSpeed * 6.2831853)
                  * animateAmount * 0.01 * 0.6;
    float q_amt = clamp(amount * q_pulse * rayLength * 0.0001, 0.0, 0.98);
    int q_mode = int(floor(zoom + 0.5));
    int q_taps = ob_taps(quality);
    vec2 q_rel = uv - center;
    float q_dist_px = length(fx_px(q_rel));
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    vec4 q_best = textureLod(fxa, uv, 0.0);
    float q_best_l = fx_luma(q_best.rgb);
    float q_jit = (fx_hash(uv * 389.1 + vec2(seed)) - 0.5)
                * jitterAmount * 0.01;
    for (int q_i = 0; q_i < 64; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5 + q_jit) / float(q_taps);
        float q_s = 1.0 - pow(q_t, mix(0.45, 2.4, zoomCurve * 0.01))
                  * q_amt;
        vec2 q_suv = center + q_rel * max(q_s, 0.02);
        vec4 q_samp = textureLod(fxa, ob_edge_uv(q_suv, edgeMode), 0.0);
        float q_w = exp(-q_t * mix(0.1, 3.0, falloff * 0.01));
        q_sum += q_samp * q_w;
        q_wsum += q_w;
        float q_l = fx_luma(q_samp.rgb);
        float q_decay = exp(-q_t * mix(0.1, 2.0, falloff * 0.01));
        if (q_mode == 1) {
            float q_score = q_l * q_decay
                * smoothstep(highlightThreshold * 0.01, 1.0, q_l + 0.001);
            if (q_score > q_best_l) { q_best_l = q_score; q_best = q_samp; }
        } else if (q_mode == 2) {
            float q_score = (1.0 - q_l) * q_decay;
            if (q_score > q_best_l) { q_best_l = q_score; q_best = q_samp; }
        }
    }
    vec4 q_avg = q_sum / max(q_wsum, 1e-5);
    vec4 q_blur = q_avg;
    if (q_mode == 1) {
        q_blur = mix(q_avg, q_best * brightestBoost * 0.01, 0.85);
    } else if (q_mode == 2) {
        q_blur = mix(q_avg, q_best * (2.0 - darkestBoost * 0.01), 0.85);
    }
    vec4 q_bs = fx_straight(q_blur);
    vec4 q_ss = fx_straight(q_src);
    vec3 q_out = ob_sat(q_bs.rgb, saturationStreak * 0.01);
    q_out = mix(q_out, q_out * streakTint.rgb, tintAmount * 0.01);
    float q_mixv = 1.0 - mixOriginal * 0.01;
    if (protectRadius > 0.5) {
        float q_soft = max(protectRadius * protectSoftness * 0.01, 1.0);
        q_mixv *= smoothstep(protectRadius - q_soft,
                             protectRadius + q_soft, q_dist_px);
    }
    float q_diag = length(aurea.region.zw) * 0.5;
    float q_rn = q_dist_px / max(q_diag, 1.0) * 100.0;
    float q_rsoft = max(ringSoftness * 0.4, 1.0);
    q_mixv *= smoothstep(innerRadius - q_rsoft, innerRadius + q_rsoft,
                         q_rn);
    q_mixv *= 1.0 - smoothstep(outerRadius - q_rsoft,
                               outerRadius + q_rsoft, q_rn);
    if (clampRays > 0.5) q_out = min(q_out, vec3(1.0));
    q_out = mix(q_out, fadeColor.rgb, fadeAmount * 0.01 * q_mixv);
    vec3 q_final = mix(q_ss.rgb, q_out, q_mixv);
    float q_alpha = mix(q_ss.a, q_bs.a * alphaStreak * 0.01, q_mixv);
    if (viewMode > 1.5) {
        q_final = vec3(q_mixv); q_alpha = 1.0;
    } else if (viewMode > 0.5) {
        q_final = abs(q_out - q_ss.rgb) * 2.0; q_alpha = 1.0;
    }
    return fx_out(vec4(max(q_final, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    260)

# ---- 9. CC Simple Wire Removal ----------------------------------------------
# Original: Point A, Point B, Removal Style (Fade/Frame Offset/Displace/
# Displace Horizontal), Thickness, Slope, Mirror Blend, Frame Offset.
# AUREA cannot read other frames: Frame Offset samples a spatially shifted
# copy (or the optional Clean Plate layer), noted in research doc.
WIRE_REMOVAL = plug(
    "simple-wire-removal", "CC Simple Wire Removal", "CC Utility",
    "Removes a straight or gently curved wire between two points by "
    "interpolating the background from both sides.",
    [
        P("pointA", "Point A", [0.45, 0.08]),
        P("pointB", "Point B", [0.55, 0.92]),
        E("removalStyle", "Removal Style",
          ["Fade", "Frame Offset", "Displace", "Displace Horizontal"], 2),
        F("thickness", "Thickness", 14, 0, 200),
        F("slope", "Slope", 50, 0, 100),
        F("mirrorBlend", "Mirror Blend", 25, 0, 100),
        I("frameOffset", "Frame Offset", -1, -10, 10),
        # extensions
        F("removalAmount", "Removal Amount (%)", 100, 0, 100),
        F("feather", "Extra Feather (px)", 2, 0, 60),
        F("sampleDistance", "Sample Distance (px)", 6, 0, 120),
        F("alongWire", "Along-Wire Averaging (px)", 18, 0, 160),
        QUAL(1),
        F("textureRestore", "Texture Restore (%)", 35, 0, 100),
        F("grainRestore", "Grain Restore (%)", 20, 0, 100),
        F("colorMatch", "Colour Match (%)", 60, 0, 100),
        F("curveAmount", "Wire Curve (%)", 0, -100, 100),
        P("curvePoint", "Curve Control Point", [0.5, 0.5]),
        B("secondWire", "Second Wire", False),
        P("pointC", "Point C (2nd Wire)", [0.62, 0.08]),
        P("pointD", "Point D (2nd Wire)", [0.7, 0.92]),
        F("thickness2", "Thickness 2nd Wire", 10, 0, 200),
        LAYER("cleanPlate", "Clean Plate (optional)"),
        F("cleanPlateMix", "Clean Plate Mix (%)", 100, 0, 100),
        F("frameShiftX", "Frame Shift X (px/frame)", 6, -60, 60),
        F("frameShiftY", "Frame Shift Y (px/frame)", 0, -60, 60),
        E("viewMode", "View",
          ["Final Result", "Wire Matte", "Sample Preview"], 0),
        F("endFade", "End Fade (%)", 8, 0, 60),
        F("repairBrightness", "Repair Brightness (%)", 100, 0, 200),
        F("repairSaturation", "Repair Saturation (%)", 100, 0, 300),
        SEED(),
    ],
    [preset("Default"),
     preset("Thin Wire", thickness=5, slope=72, sampleDistance=3,
            alongWire=10),
     preset("Thick Rig Removal", thickness=34, slope=32, mirrorBlend=42,
            sampleDistance=16, alongWire=42, textureRestore=55),
     preset("Fade To Background", removalStyle=0, thickness=22,
            slope=40, feather=8),
     preset("Frame Offset Style", removalStyle=1, frameOffset=-2,
            frameShiftX=10, thickness=16),
     preset("Horizontal Displace", removalStyle=3, thickness=18,
            mirrorBlend=35),
     preset("Curved Cable", curveAmount=70, curvePoint=[0.34, 0.5],
            thickness=12, slope=55),
     preset("Two Wires", secondWire=True, thickness=12, thickness2=9,
            pointC=[0.63, 0.06], pointD=[0.72, 0.94]),
     preset("Diagonal Power Line", pointA=[0.05, 0.3],
            pointB=[0.95, 0.42], thickness=8, slope=65),
     preset("Soft Wide Repair", thickness=48, slope=18, feather=22,
            alongWire=70, colorMatch=85),
     preset("Textured Background", textureRestore=85, grainRestore=55,
            thickness=20, sampleDistance=10),
     preset("Mirror Heavy", mirrorBlend=85, thickness=24, slope=45),
     preset("Wire Matte View", viewMode=1, thickness=18),
     preset("Sample Preview View", viewMode=2, thickness=20,
            sampleDistance=14)],
    [(1.0, H + r"""
float ob_e_seg_dist(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t,
                    out vec2 q_closest) {
    vec2 q_ab = q_b - q_a;
    float q_len2 = max(dot(q_ab, q_ab), 1e-6);
    q_t = clamp(dot(q_p - q_a, q_ab) / q_len2, 0.0, 1.0);
    q_closest = q_a + q_ab * q_t;
    return length(q_p - q_closest);
}
vec2 ob_e_bezier(float q_t, vec2 q_a, vec2 q_c, vec2 q_b) {
    float q_u = 1.0 - q_t;
    return q_u * q_u * q_a + 2.0 * q_u * q_t * q_c + q_t * q_t * q_b;
}
float ob_e_wire_dist(vec2 q_p, vec2 q_a, vec2 q_b, out float q_t,
                     out vec2 q_closest, out vec2 q_dir) {
    if (abs(curveAmount) < 0.5) {
        float q_d = ob_e_seg_dist(q_p, q_a, q_b, q_t, q_closest);
        q_dir = normalize(q_b - q_a + vec2(1e-5));
        return q_d;
    }
    vec2 q_ctrl = mix((q_a + q_b) * 0.5, curvePoint,
                      abs(curveAmount) * 0.01);
    float q_best = 1e9;
    q_t = 0.0; q_closest = q_a;
    vec2 q_prev = ob_e_bezier(0.0, q_a, q_ctrl, q_b);
    for (int q_i = 1; q_i <= 16; ++q_i) {
        float q_tt = float(q_i) / 16.0;
        vec2 q_cur = ob_e_bezier(q_tt, q_a, q_ctrl, q_b);
        float q_st; vec2 q_sc;
        float q_d = ob_e_seg_dist(q_p, q_prev, q_cur, q_st, q_sc);
        if (q_d < q_best) {
            q_best = q_d;
            q_t = mix(float(q_i - 1) / 16.0, q_tt, q_st);
            q_closest = q_sc;
            q_dir = normalize(q_cur - q_prev + vec2(1e-5));
        }
        q_prev = q_cur;
    }
    return q_best;
}
vec4 ob_e_side_sample(vec2 q_base_uv, vec2 q_dir_px, float q_dist_px) {
    vec2 q_perp = vec2(-q_dir_px.y, q_dir_px.x);
    int q_taps = ob_taps(quality) / 2;
    vec4 q_sum = vec4(0.0); float q_wsum = 0.0;
    float q_jit = (fx_hash(q_base_uv * 641.3 + vec2(seed)) - 0.5) * 0.6;
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_taps) break;
        float q_t = (float(q_i) + 0.5 + q_jit) / float(q_taps) * 2.0 - 1.0;
        float q_w = exp(-1.8 * q_t * q_t);
        vec2 q_off = q_perp * q_dist_px + q_dir_px * q_t * alongWire;
        q_sum += fx_src(q_base_uv + fx_uv(q_off)) * q_w;
        q_wsum += q_w;
    }
    return q_sum / max(q_wsum, 1e-5);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec2 q_p = fx_px(uv);
    vec2 q_a = fx_px(pointA);
    vec2 q_b = fx_px(pointB);
    float q_t; vec2 q_closest; vec2 q_dir;
    float q_dist = ob_e_wire_dist(q_p, q_a, q_b, q_t, q_closest, q_dir);
    float q_half = thickness * 0.5;
    float q_edge = mix(24.0, 0.6, slope * 0.01) + feather;
    float q_mask = 1.0 - smoothstep(q_half, q_half + q_edge, q_dist);
    float q_end = endFade * 0.01;
    q_mask *= smoothstep(0.0, max(q_end, 0.001), q_t)
            * smoothstep(1.0, 1.0 - max(q_end, 0.001), q_t);
    if (secondWire > 0.5) {
        float q_t2; vec2 q_c2; vec2 q_d2;
        float q_dist2 = ob_e_wire_dist(q_p, fx_px(pointC), fx_px(pointD),
                                       q_t2, q_c2, q_d2);
        float q_mask2 = 1.0 - smoothstep(thickness2 * 0.5,
                                         thickness2 * 0.5 + q_edge,
                                         q_dist2);
        if (q_mask2 > q_mask) {
            q_mask = q_mask2; q_closest = q_c2; q_dir = q_d2;
            q_half = thickness2 * 0.5;
        }
    }
    q_mask *= removalAmount * 0.01;
    vec2 q_base_uv = fx_uv(q_closest);
    float q_sample_d = q_half + q_edge * 0.5 + sampleDistance;
    int q_style = int(floor(removalStyle + 0.5));
    vec4 q_fill;
    if (cleanPlate_connected) {
        q_fill = textureLod(cleanPlate, uv, 0.0);
        vec4 q_alt = ob_e_side_sample(q_base_uv, q_dir, q_sample_d);
        q_fill = mix(q_alt, q_fill, cleanPlateMix * 0.01);
    } else if (q_style == 1) {
        vec2 q_shift = vec2(frameShiftX, frameShiftY) * frameOffset;
        q_fill = fx_src(uv + fx_uv(q_shift));
    } else if (q_style == 3) {
        vec4 q_left = ob_e_side_sample(q_base_uv, vec2(0.0, 1.0),
                                       q_sample_d);
        vec4 q_right = ob_e_side_sample(q_base_uv, vec2(0.0, 1.0),
                                        -q_sample_d);
        float q_side = clamp((q_p.x - q_closest.x)
                             / max(q_sample_d, 1.0) * 0.5 + 0.5, 0.0, 1.0);
        q_fill = mix(q_left, q_right, q_side);
        vec4 q_mirror = fx_src(fx_uv(vec2(2.0 * q_closest.x - q_p.x,
                                          q_p.y)));
        q_fill = mix(q_fill, q_mirror, mirrorBlend * 0.01 * 0.6);
    } else {
        vec4 q_s1 = ob_e_side_sample(q_base_uv, q_dir, q_sample_d);
        vec4 q_s2 = ob_e_side_sample(q_base_uv, q_dir, -q_sample_d);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        float q_side = clamp(dot(q_p - q_closest, q_perp)
                             / max(q_sample_d, 1.0) * 0.5 + 0.5, 0.0, 1.0);
        q_fill = mix(q_s2, q_s1, q_side);
        vec2 q_mirror_p = 2.0 * q_closest - q_p
                        + q_perp * sign(dot(q_p - q_closest, q_perp)
                                        + 0.001) * q_sample_d * 0.35;
        vec4 q_mirror = fx_src(fx_uv(q_mirror_p));
        q_fill = mix(q_fill, q_mirror, mirrorBlend * 0.01 * 0.6);
    }
    vec4 q_fill_st = fx_straight(q_fill);
    vec4 q_src_st = fx_straight(q_src);
    if (colorMatch > 0.5) {
        vec3 q_local = fx_straight(
            ob_e_side_sample(q_base_uv, q_dir, q_sample_d * 1.8)).rgb;
        q_fill_st.rgb = mix(q_fill_st.rgb,
                            q_fill_st.rgb * 0.6 + q_local * 0.4,
                            colorMatch * 0.01 * 0.5);
    }
    if (textureRestore > 0.5) {
        vec4 q_blur = fx_blur_src(uv, 3.0, 16);
        vec3 q_detail = q_src_st.rgb - fx_straight(q_blur).rgb;
        q_fill_st.rgb += q_detail * textureRestore * 0.01 * 0.7;
    }
    if (grainRestore > 0.5) {
        float q_g = fx_hash(floor(q_p) + vec2(seed * 3.1)) - 0.5;
        q_fill_st.rgb += vec3(q_g * grainRestore * 0.01 * 0.12);
    }
    q_fill_st.rgb = ob_sat(q_fill_st.rgb * repairBrightness * 0.01,
                           repairSaturation * 0.01);
    vec4 q_out;
    if (q_style == 0 && !cleanPlate_connected) {
        q_out = q_src;
        q_out.a *= 1.0 - q_mask;
        q_out.rgb *= 1.0 - q_mask;
    } else {
        vec4 q_fill_pm = fx_out(q_fill_st);
        q_out = mix(q_src, q_fill_pm, q_mask);
    }
    if (viewMode > 1.5) {
        vec4 q_prev = fx_out(q_fill_st);
        q_out = mix(q_src, q_prev, max(q_mask, 0.35));
    } else if (viewMode > 0.5) {
        q_out = fx_out(vec4(vec3(q_mask), 1.0));
    }
    return q_out;
}
""")],
    40)

# ---- 10. CC Threshold --------------------------------------------------------
# Original: Threshold (0-255), Channel (Luminance/RGB/Saturation/Alpha),
# Invert, Blend w. Original. Alpha channel leaves RGB untouched and vice
# versa, per the manual.
THRESHOLD = plug(
    "threshold", "CC Threshold", "CC Stylize",
    "Converts pixels above a threshold to white and below to black, by "
    "luminance, RGB, saturation or alpha.",
    [
        F("threshold", "Threshold", 127, 0, 255),
        E("channel", "Channel",
          ["Luminance", "RGB", "Saturation", "Alpha"], 0),
        B("invert", "Invert", False),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        # extensions
        F("softness", "Softness", 6, 0, 128),
        C("lowColor", "Low Color", "#000000"),
        C("highColor", "High Color", "#FFFFFF"),
        F("colorAmount", "Colour Amount (%)", 100, 0, 100),
        F("preBlurRadius", "Pre-Blur Radius (px)", 2, 0, 60),
        F("preBlurMix", "Pre-Blur Mix (%)", 70, 0, 100),
        QUAL(1),
        EDGE(1),
        F("ditherAmount", "Dither (%)", 35, 0, 100),
        F("ditherScale", "Dither Scale (px)", 1.5, 0.5, 8),
        B("multiLevel", "Multi-Level Steps", False),
        F("levelCount", "Level Count", 4, 2, 16),
        F("edgeGlow", "Edge Glow (%)", 0, 0, 200),
        C("edgeColor", "Edge Colour", "#FF4040"),
        F("edgeWidth", "Edge Width (px)", 2, 0, 12),
        E("alphaMode", "Alpha Output",
          ["Keep Original", "From Threshold", "Inverted Threshold"], 0),
        F("redWeight", "Luminance Red Weight (%)", 30, 0, 100),
        F("greenWeight", "Luminance Green Weight (%)", 59, 0, 100),
        F("blueWeight", "Luminance Blue Weight (%)", 11, 0, 100),
        F("inputGamma", "Input Gamma", 1.0, 0.2, 3),
        F("inputContrast", "Input Contrast (%)", 100, 0, 300),
        F("animateSpeed", "Threshold Animation (Hz)", 0, 0, 5),
        F("animateAmount", "Threshold Pulse", 0, 0, 120),
        E("viewMode", "View",
          ["Final Result", "Channel Value", "Edge Matte"], 0),
        B("clampOutput", "Clamp Output Range", True),
        SEED(),
    ],
    [preset("Default"),
     preset("RGB Poster", channel=1, threshold=120, softness=10),
     preset("Alpha Cutout", channel=3, threshold=128, softness=24,
            alphaMode=1),
     preset("Saturation Key", channel=2, threshold=90, softness=30,
            highColor="#FFE040"),
     preset("Inverted Silhouette", invert=True, threshold=140,
            softness=4),
     preset("Soft Duotone", softness=70, lowColor="#18243C",
            highColor="#F2E4C4", preBlurRadius=5),
     preset("Hard Graphic", softness=0, ditherAmount=0,
            inputContrast=150, threshold=115),
     preset("Dithered Print", ditherAmount=95, ditherScale=2.5,
            softness=18, preBlurRadius=1),
     preset("Multi-Level Poster", multiLevel=True, levelCount=5,
            softness=8),
     preset("Edge Glow Outline", edgeGlow=130, edgeColor="#40E0FF",
            edgeWidth=3, threshold=125),
     preset("Red Weighted Key", redWeight=85, greenWeight=10,
            blueWeight=5, threshold=110),
     preset("Pulsing Threshold", animateSpeed=0.8, animateAmount=55,
            softness=20),
     preset("Blurred Soft Matte", preBlurRadius=14, preBlurMix=100,
            softness=45, alphaMode=1),
     preset("Channel Value View", viewMode=1, channel=2)],
    [DISC_PASS,
     (1.0, H + r"""
float ob_e_value(vec3 q_s, float q_alpha, int q_ch) {
    vec3 q_c = pow(clamp(q_s, vec3(0.0), vec3(1.0)),
                   vec3(1.0 / max(inputGamma, 0.05)));
    q_c = (q_c - vec3(0.5)) * inputContrast * 0.01 + vec3(0.5);
    if (q_ch == 2) {
        vec3 q_hsv = fx_rgb2hsv(clamp(q_c, vec3(0.0), vec3(1.0)));
        return q_hsv.y;
    }
    if (q_ch == 3) return q_alpha;
    vec3 q_w = vec3(redWeight, greenWeight, blueWeight);
    q_w /= max(q_w.r + q_w.g + q_w.b, 1.0);
    return dot(q_c, q_w);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_blur = textureLod(fxa, uv, 0.0);
    vec4 q_mixed = mix(q_src, q_blur, preBlurMix * 0.01);
    vec4 q_st = fx_straight(q_mixed);
    vec4 q_src_st = fx_straight(q_src);
    vec3 q_s = ob_e_srgb(q_st.rgb);
    int q_ch = int(floor(channel + 0.5));
    float q_th = (threshold + sin(aurea.time.x * animateSpeed * 6.2831853)
                 * animateAmount) / 255.0;
    float q_soft = max(softness, 0.001) / 255.0;
    float q_dith = (fx_hash(floor(fx_px(uv) / max(ditherScale, 0.25))
                            + vec2(seed * 1.3)) - 0.5)
                 * ditherAmount * 0.01 * 0.35;
    vec3 q_out;
    float q_mask;
    if (q_ch == 1) {
        vec3 q_c = pow(clamp(q_s, vec3(0.0), vec3(1.0)),
                       vec3(1.0 / max(inputGamma, 0.05)));
        q_c = (q_c - vec3(0.5)) * inputContrast * 0.01 + vec3(0.5);
        vec3 q_m = smoothstep(vec3(q_th - q_soft + q_dith),
                              vec3(q_th + q_soft + q_dith), q_c);
        if (invert > 0.5) q_m = vec3(1.0) - q_m;
        if (multiLevel > 0.5) {
            float q_lv = floor(levelCount + 0.5);
            q_m = floor(clamp(q_c, vec3(0.0), vec3(0.999)) * q_lv)
                / max(q_lv - 1.0, 1.0);
            if (invert > 0.5) q_m = vec3(1.0) - q_m;
        }
        q_out = q_m;
        q_mask = dot(q_m, vec3(0.3333));
        vec3 q_col = mix(ob_e_srgb(lowColor.rgb),
                         ob_e_srgb(highColor.rgb), q_mask);
        q_out = mix(q_m, q_m * q_col * 2.0, colorAmount * 0.01 * 0.25);
    } else {
        float q_v = ob_e_value(q_s, q_st.a, q_ch);
        q_mask = smoothstep(q_th - q_soft + q_dith,
                            q_th + q_soft + q_dith, q_v);
        if (invert > 0.5) q_mask = 1.0 - q_mask;
        if (multiLevel > 0.5) {
            float q_lv = floor(levelCount + 0.5);
            float q_step = floor(clamp(q_v, 0.0, 0.999) * q_lv)
                         / max(q_lv - 1.0, 1.0);
            if (invert > 0.5) q_step = 1.0 - q_step;
            q_mask = mix(q_mask, q_step, 0.9);
        }
        if (q_ch == 3) {
            q_out = ob_e_srgb(q_src_st.rgb);
        } else {
            vec3 q_bw = vec3(q_mask);
            vec3 q_col = mix(ob_e_srgb(lowColor.rgb),
                             ob_e_srgb(highColor.rgb), q_mask);
            q_out = mix(q_bw, q_col, colorAmount * 0.01);
        }
    }
    float q_alpha = q_src_st.a;
    int q_am = int(floor(alphaMode + 0.5));
    if (q_ch == 3) q_alpha = q_mask * q_src_st.a;
    if (q_am == 1) q_alpha = q_mask;
    if (q_am == 2) q_alpha = 1.0 - q_mask;
    if (edgeGlow > 0.5 || viewMode > 1.5) {
        vec2 q_e = fx_uv(vec2(max(edgeWidth, 0.5), 0.0));
        vec4 q_n = fx_straight(textureLod(fxa, uv + q_e, 0.0));
        float q_v2 = ob_e_value(ob_e_srgb(q_n.rgb), q_n.a, q_ch);
        float q_v1 = ob_e_value(q_s, q_st.a, q_ch);
        float q_edge = clamp(abs(q_v2 - q_v1) * 6.0, 0.0, 1.0);
        if (viewMode > 1.5) {
            q_out = vec3(q_edge); q_alpha = 1.0;
        } else {
            q_out = mix(q_out, ob_e_srgb(edgeColor.rgb),
                        q_edge * edgeGlow * 0.01);
        }
    }
    if (viewMode > 0.5 && viewMode < 1.5) {
        q_out = vec3(ob_e_value(q_s, q_st.a, q_ch));
        q_alpha = 1.0;
    } else if (viewMode < 0.5) {
        q_out = mix(q_out, ob_e_srgb(q_src_st.rgb),
                    blendWithOriginal * 0.01);
    }
    if (clampOutput > 0.5) q_out = clamp(q_out, vec3(0.0), vec3(1.0));
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))),
                       clamp(q_alpha, 0.0, 1.0)));
}
""")],
    32)

# ---- 11. CC Threshold RGB ----------------------------------------------------
# Original: Red/Green/Blue Threshold, Invert Red/Green/Blue Channels,
# Blend w. Original.
THRESHOLD_RGB = plug(
    "threshold-rgb", "CC Threshold RGB", "CC Stylize",
    "Thresholds the red, green and blue channels separately, each with its "
    "own level and invert switch.",
    [
        F("redThreshold", "Red Threshold", 110, 0, 255),
        F("greenThreshold", "Green Threshold", 150, 0, 255),
        F("blueThreshold", "Blue Threshold", 90, 0, 255),
        B("invertRed", "Invert Red Channel", False),
        B("invertGreen", "Invert Green Channel", False),
        B("invertBlue", "Invert Blue Channel", False),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        # extensions
        F("softnessRed", "Red Softness", 8, 0, 128),
        F("softnessGreen", "Green Softness", 8, 0, 128),
        F("softnessBlue", "Blue Softness", 8, 0, 128),
        F("redLow", "Red Low Value", 0, 0, 255),
        F("redHigh", "Red High Value", 255, 0, 255),
        F("greenLow", "Green Low Value", 0, 0, 255),
        F("greenHigh", "Green High Value", 255, 0, 255),
        F("blueLow", "Blue Low Value", 0, 0, 255),
        F("blueHigh", "Blue High Value", 255, 0, 255),
        F("preBlurRadius", "Pre-Blur Radius (px)", 2, 0, 60),
        F("preBlurMix", "Pre-Blur Mix (%)", 70, 0, 100),
        QUAL(1),
        EDGE(1),
        F("ditherAmount", "Dither (%)", 35, 0, 100),
        F("ditherScale", "Dither Scale (px)", 1.5, 0.5, 8),
        B("invertAll", "Invert All Channels", False),
        B("linkThresholds", "Link Thresholds To Red", False),
        F("inputGamma", "Input Gamma", 1.0, 0.2, 3),
        F("inputContrast", "Input Contrast (%)", 100, 0, 300),
        F("edgeGlow", "Edge Glow (%)", 0, 0, 200),
        C("edgeColor", "Edge Colour", "#FFFFFF"),
        F("edgeWidth", "Edge Width (px)", 2, 0, 12),
        E("alphaMode", "Alpha Output",
          ["Keep Original", "From Luminance Mask", "Inverted Mask"], 0),
        E("viewMode", "View",
          ["Final Result", "Channel Masks", "Edge Matte"], 0),
        F("animateSpeed", "Threshold Animation (Hz)", 0, 0, 5),
        F("animateAmount", "Threshold Pulse", 0, 0, 120),
        SEED(),
    ],
    [preset("Default"),
     preset("Pop Art", redThreshold=100, greenThreshold=140,
            blueThreshold=80, softnessRed=2, softnessGreen=2,
            softnessBlue=2),
     preset("CMY Invert", invertRed=True, invertGreen=True,
            invertBlue=True, redThreshold=120, greenThreshold=120,
            blueThreshold=120),
     preset("Warm Poster", redLow=40, redHigh=255, greenLow=18,
            greenHigh=210, blueLow=8, blueHigh=150),
     preset("Cold Graphic", redHigh=150, greenHigh=210, blueHigh=255,
            blueThreshold=70),
     preset("Soft Channel Blend", softnessRed=60, softnessGreen=60,
            softnessBlue=60, preBlurRadius=6),
     preset("Dithered RGB Print", ditherAmount=95, ditherScale=2.5,
            softnessRed=16, softnessGreen=16, softnessBlue=16),
     preset("Linked Mono Threshold", linkThresholds=True,
            redThreshold=128, softnessRed=4),
     preset("Edge Glow RGB", edgeGlow=120, edgeColor="#FFE040",
            edgeWidth=3),
     preset("Alpha From Mask", alphaMode=1, redThreshold=105,
            greenThreshold=135, blueThreshold=95, softnessRed=30,
            softnessGreen=30, softnessBlue=30),
     preset("High Contrast Channels", inputContrast=165,
            inputGamma=1.3, redThreshold=115, greenThreshold=145,
            blueThreshold=100),
     preset("Pulsing Channels", animateSpeed=0.7, animateAmount=45),
     preset("Channel Masks View", viewMode=1),
     preset("Blurred Colour Fields", preBlurRadius=16, preBlurMix=100,
            softnessRed=40, softnessGreen=40, softnessBlue=40)],
    [DISC_PASS,
     (1.0, H + r"""
vec3 ob_e_masks(vec3 q_s, vec2 q_uv) {
    vec3 q_c = pow(clamp(q_s, vec3(0.0), vec3(1.0)),
                   vec3(1.0 / max(inputGamma, 0.05)));
    q_c = (q_c - vec3(0.5)) * inputContrast * 0.01 + vec3(0.5);
    float q_pulse = sin(aurea.time.x * animateSpeed * 6.2831853)
                  * animateAmount;
    vec3 q_th = vec3(redThreshold, greenThreshold, blueThreshold);
    if (linkThresholds > 0.5) q_th = vec3(redThreshold);
    q_th = (q_th + q_pulse) / 255.0;
    vec3 q_soft = max(vec3(softnessRed, softnessGreen, softnessBlue),
                      vec3(0.001)) / 255.0;
    float q_dith = (fx_hash(floor(fx_px(q_uv) / max(ditherScale, 0.25))
                            + vec2(seed * 1.3)) - 0.5)
                 * ditherAmount * 0.01 * 0.35;
    vec3 q_m = smoothstep(q_th - q_soft + q_dith,
                          q_th + q_soft + q_dith, q_c);
    vec3 q_inv = vec3(invertRed, invertGreen, invertBlue);
    if (invertAll > 0.5) q_inv = vec3(1.0) - q_inv;
    q_m = mix(q_m, vec3(1.0) - q_m, q_inv);
    return q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_blur = textureLod(fxa, uv, 0.0);
    vec4 q_mixed = mix(q_src, q_blur, preBlurMix * 0.01);
    vec4 q_st = fx_straight(q_mixed);
    vec4 q_src_st = fx_straight(q_src);
    vec3 q_s = ob_e_srgb(q_st.rgb);
    vec3 q_m = ob_e_masks(q_s, uv);
    vec3 q_lo = vec3(redLow, greenLow, blueLow) / 255.0;
    vec3 q_hi = vec3(redHigh, greenHigh, blueHigh) / 255.0;
    vec3 q_out = mix(q_lo, q_hi, q_m);
    float q_alpha = q_src_st.a;
    float q_mask = dot(q_m, vec3(0.299, 0.587, 0.114));
    int q_am = int(floor(alphaMode + 0.5));
    if (q_am == 1) q_alpha = q_mask;
    if (q_am == 2) q_alpha = 1.0 - q_mask;
    if (edgeGlow > 0.5 || viewMode > 1.5) {
        vec2 q_e = fx_uv(vec2(max(edgeWidth, 0.5), 0.0));
        vec4 q_n = fx_straight(textureLod(fxa, uv + q_e, 0.0));
        vec3 q_m2 = ob_e_masks(ob_e_srgb(q_n.rgb), uv + q_e);
        float q_edge = clamp(dot(abs(q_m2 - q_m), vec3(0.3333)) * 3.0,
                             0.0, 1.0);
        if (viewMode > 1.5) {
            q_out = vec3(q_edge); q_alpha = 1.0;
        } else {
            q_out = mix(q_out, ob_e_srgb(edgeColor.rgb),
                        q_edge * edgeGlow * 0.01);
        }
    }
    if (viewMode > 0.5 && viewMode < 1.5) {
        q_out = q_m; q_alpha = 1.0;
    } else if (viewMode < 0.5) {
        q_out = mix(q_out, ob_e_srgb(q_src_st.rgb),
                    blendWithOriginal * 0.01);
    }
    return fx_out(vec4(ob_e_lin(max(q_out, vec3(0.0))),
                       clamp(q_alpha, 0.0, 1.0)));
}
""")],
    32)

# ---- 12. CC Toner ------------------------------------------------------------
# Original: Tones (Duotone/Tritone/Pentone), Highlights, Brights, Midtones,
# Darktones, Shadows, Blend w. Original. Promo Pentone warm palette
# (original default Tritone with neutral-ish tones).
TONER = plug(
    "toner", "CC Toner", "CC Color Correction",
    "Maps luminance to two, three or five chosen colours for duotone, "
    "tritone and pentone looks.",
    [
        E("tones", "Tones", ["Duotone", "Tritone", "Pentone"], 2),
        C("highlights", "Highlights", "#FFF6E6"),
        C("brights", "Brights", "#E6CFA8"),
        C("midtones", "Midtones", "#9C7A4C"),
        C("darktones", "Darktones", "#4A3420"),
        C("shadows", "Shadows", "#140D08"),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        # extensions
        F("highlightPos", "Highlights Position (%)", 92, 50, 100),
        F("brightPos", "Brights Position (%)", 72, 30, 95),
        F("midPos", "Midtones Position (%)", 50, 15, 85),
        F("darkPos", "Darktones Position (%)", 28, 5, 70),
        F("shadowPos", "Shadows Position (%)", 8, 0, 50),
        E("interpolation", "Interpolation",
          ["Smooth", "Linear", "Stepped"], 0),
        F("stepCount", "Step Count", 7, 2, 24),
        E("luminanceMode", "Luminance Source",
          ["Luminance", "Lightness", "Maximum", "Average"], 0),
        F("inputGamma", "Input Gamma", 1.0, 0.2, 3),
        F("inputContrast", "Input Contrast (%)", 100, 0, 300),
        F("inputBrightness", "Input Brightness (%)", 0, -100, 100),
        F("preserveSaturation", "Preserve Saturation (%)", 0, 0, 100),
        F("preserveDetail", "Preserve Detail (%)", 45, 0, 100),
        F("colorAmount", "Colour Amount (%)", 100, 0, 100),
        F("ditherAmount", "Dither (%)", 40, 0, 100),
        A("hueShift", "Hue Shift", 0),
        F("saturationScale", "Saturation Scale (%)", 100, 0, 300),
        E("viewMode", "View",
          ["Final Result", "Luminance", "Tone Ramp"], 0),
        F("rampOverlay", "Ramp Overlay (%)", 0, 0, 100),
        F("shadowLift", "Shadow Lift (%)", 0, 0, 100),
        F("highlightRoll", "Highlight Rolloff (%)", 0, 0, 100),
        B("invertRamp", "Invert Tone Ramp", False),
        SEED(),
    ],
    [preset("Default"),
     preset("Classic Sepia", tones=1, highlights="#FFF6E6",
            midtones="#A0784B", shadows="#1E1208"),
     preset("Cyanotype", tones=1, highlights="#E8F4FF",
            midtones="#3C6E9E", shadows="#081428"),
     preset("Duotone Poster", tones=0, highlights="#FFE8B0",
            shadows="#20286E", interpolation=2, stepCount=5),
     preset("Noir Silver", tones=1, highlights="#FFFFFF",
            midtones="#8A8A8A", shadows="#050505", inputContrast=125),
     preset("Teal And Orange", tones=2, highlights="#FFF2DC",
            brights="#F2B880", midtones="#B07A5A", darktones="#1E4A56",
            shadows="#06222E"),
     preset("Infrared Pentone", tones=2, highlights="#FFF0F6",
            brights="#FF9EC4", midtones="#D84A7A", darktones="#5A1E4E",
            shadows="#14061E"),
     preset("Forest Tritone", tones=1, highlights="#F4FFDC",
            midtones="#5A8C4A", shadows="#0C2410"),
     preset("Sunset Gradient", tones=2, highlights="#FFF6C8",
            brights="#FFB35C", midtones="#E85A6E", darktones="#6E2A6E",
            shadows="#1A0E33"),
     preset("Stepped Graphic", interpolation=2, stepCount=6,
            ditherAmount=70),
     preset("Detail Preserving Grade", preserveDetail=90,
            preserveSaturation=45, colorAmount=80),
     preset("Hue Rotated Pentone", hueShift=90, saturationScale=130),
     preset("High Contrast Toner", inputContrast=155, inputGamma=1.25,
            midPos=44),
     preset("Tone Ramp View", viewMode=2, rampOverlay=80)],
    [(1.0, H + r"""
vec3 ob_e_ramp(float q_t) {
    int q_tones = int(floor(tones + 0.5));
    vec3 q_c0 = shadows.rgb;
    vec3 q_c1 = darktones.rgb;
    vec3 q_c2 = midtones.rgb;
    vec3 q_c3 = brights.rgb;
    vec3 q_c4 = highlights.rgb;
    float q_p0 = shadowPos * 0.01;
    float q_p1 = darkPos * 0.01;
    float q_p2 = midPos * 0.01;
    float q_p3 = brightPos * 0.01;
    float q_p4 = highlightPos * 0.01;
    if (q_tones == 0) {
        q_c1 = q_c0; q_c2 = mix(q_c0, q_c4, 0.5); q_c3 = q_c4;
        q_p1 = q_p0; q_p2 = 0.5; q_p3 = q_p4;
    } else if (q_tones == 1) {
        q_c1 = mix(q_c0, q_c2, 0.5);
        q_c3 = mix(q_c2, q_c4, 0.5);
        q_p1 = mix(q_p0, q_p2, 0.5);
        q_p3 = mix(q_p2, q_p4, 0.5);
    }
    int q_interp = int(floor(interpolation + 0.5));
    if (q_interp == 2) {
        float q_steps = floor(stepCount + 0.5);
        q_t = floor(clamp(q_t, 0.0, 0.999) * q_steps)
            / max(q_steps - 1.0, 1.0);
    }
    vec3 q_out;
    if (q_t < q_p1) {
        float q_f = clamp((q_t - q_p0) / max(q_p1 - q_p0, 0.001),
                          0.0, 1.0);
        if (q_interp == 0) q_f = q_f * q_f * (3.0 - 2.0 * q_f);
        q_out = mix(q_c0, q_c1, q_f);
    } else if (q_t < q_p2) {
        float q_f = clamp((q_t - q_p1) / max(q_p2 - q_p1, 0.001),
                          0.0, 1.0);
        if (q_interp == 0) q_f = q_f * q_f * (3.0 - 2.0 * q_f);
        q_out = mix(q_c1, q_c2, q_f);
    } else if (q_t < q_p3) {
        float q_f = clamp((q_t - q_p2) / max(q_p3 - q_p2, 0.001),
                          0.0, 1.0);
        if (q_interp == 0) q_f = q_f * q_f * (3.0 - 2.0 * q_f);
        q_out = mix(q_c2, q_c3, q_f);
    } else {
        float q_f = clamp((q_t - q_p3) / max(q_p4 - q_p3, 0.001),
                          0.0, 1.0);
        if (q_interp == 0) q_f = q_f * q_f * (3.0 - 2.0 * q_f);
        q_out = mix(q_c3, q_c4, q_f);
    }
    return q_out;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = fx_src(uv);
    vec4 q_st = fx_straight(q_src);
    vec3 q_s = ob_e_srgb(q_st.rgb);
    int q_lm = int(floor(luminanceMode + 0.5));
    float q_t;
    if (q_lm == 1) q_t = ob_e_light(clamp(q_s, vec3(0.0), vec3(1.0)));
    else if (q_lm == 2) q_t = max(max(q_s.r, q_s.g), q_s.b);
    else if (q_lm == 3) q_t = dot(q_s, vec3(0.3333));
    else q_t = dot(q_s, vec3(0.299, 0.587, 0.114));
    q_t = pow(clamp(q_t, 0.0, 1.0), 1.0 / max(inputGamma, 0.05));
    q_t = (q_t - 0.5) * inputContrast * 0.01 + 0.5
        + inputBrightness * 0.005;
    q_t += ob_e_dith(uv) * ditherAmount * 0.01 * 0.06;
    q_t = clamp(q_t, 0.0, 1.0);
    q_t = mix(q_t, sqrt(q_t), shadowLift * 0.01 * 0.6);
    q_t = mix(q_t, q_t * q_t * (3.0 - 2.0 * q_t),
              highlightRoll * 0.01 * 0.7);
    if (invertRamp > 0.5) q_t = 1.0 - q_t;
    vec3 q_mapped = ob_e_ramp(q_t);
    if (abs(hueShift) > 0.001) q_mapped = ob_hue(q_mapped, hueShift);
    q_mapped = ob_sat(q_mapped, saturationScale * 0.01);
    if (preserveDetail > 0.5) {
        float q_ml = max(fx_luma(q_mapped), 0.001);
        float q_ratio = clamp(fx_luma(q_st.rgb) / q_ml, 0.35, 2.8);
        q_mapped *= mix(1.0, q_ratio, preserveDetail * 0.01 * 0.6);
    }
    if (preserveSaturation > 0.5) {
        vec3 q_hsv_o = fx_rgb2hsv(clamp(q_st.rgb, vec3(0.0), vec3(1.0)));
        vec3 q_hsv_m = fx_rgb2hsv(clamp(q_mapped, vec3(0.0), vec3(1.0)));
        q_hsv_m.y = mix(q_hsv_m.y, q_hsv_o.y,
                        preserveSaturation * 0.01);
        q_mapped = fx_hsv2rgb(q_hsv_m);
    }
    vec3 q_out = mix(q_st.rgb, q_mapped, colorAmount * 0.01);
    float q_alpha = q_st.a;
    if (viewMode > 1.5) {
        q_out = ob_e_ramp(uv.x);
        q_alpha = 1.0;
    } else if (viewMode > 0.5) {
        q_out = vec3(q_t); q_alpha = 1.0;
    } else {
        q_out = mix(q_out, q_st.rgb, blendWithOriginal * 0.01);
        if (rampOverlay > 0.5 && uv.y > 0.92) {
            q_out = mix(q_out, ob_e_ramp(uv.x), rampOverlay * 0.01);
            q_alpha = 1.0;
        }
    }
    return fx_out(vec4(max(q_out, vec3(0.0)), clamp(q_alpha, 0.0, 1.0)));
}
""")],
    0)

PLUGINS = [NEUTRALIZER, COLOR_OFFSET, COMPOSITE, CROSS_BLUR, KERNEL,
           OVERBRIGHTS, RADIAL_BLUR, RADIAL_FAST_BLUR, WIRE_REMOVAL,
           THRESHOLD, THRESHOLD_RGB, TONER]
