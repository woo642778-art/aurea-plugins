"""GX colour finishing (independent counterparts of the Magic Bullet tools).

  GX Color Pro     primary + secondary grading: exposure, white balance, zone tone recovery, log contrast, three
                   wheel models (lift/gamma/gain, offset/power/slope, log zones) plus a global offset wheel,
                   zone saturation and vibrance, luma/RGB curves, 8-vector HSL, HSL key with its own correction,
                   power window with inside/outside grading, split view, matte and clipping views.
  GX Looks Lab     a fixed five-stage look chain (subject, matte filters, lens, camera, post): diffusion from a
                   9-level glow pyramid, gradient and colour filters, fog, vignette, lens distortion, chromatic
                   aberration, edge softness, negative stock, process looks, grain, post wheels, curve, tint
                   split, sharpening, levels, letterbox; 40 looks as presets.
  GX Mojo          blockbuster teal/orange split with a skin key that protects and warms faces, punch, bleach,
                   fade and cool.
  GX Cosmo         skin retouching: edge-aware two-band smoothing restricted by a soft skin key, detail recovery,
                   skin colour correction, overlay view.
  GX Film Stock    negative + print emulation (per-channel characteristic curves, dye crosstalk, toe and
                   shoulder), halation, grain, exposure / warmth / tint and lens vignette.
  GX Grain Lab     film or sensor grain with a response curve per tonal zone, size, softness, chroma, channel
                   bias, clumping, temporal rate and seed.
  GX Denoise       non-local means on luma, separate chroma reduction, recursive temporal reduction from the
                   frame history with motion rejection, detail recovery and sharpening.
"""
from lib import F, I, A, PT, C, B, E, LI, CV, vis, visall
from qlib import gauss_hv, bloom_stack
from cx_film import bilateral
from gx_common import (G, fx, T_GRAIN, T_BN, mask_params, mask_glsl, wheel_params, vectors_params, vectors_call)

CAT = "Color"


# ======================================================================== Color Pro
CP_FN = mask_glsl() + r"""
vec3 cp_w(vec4 q_col, float q_str, float q_lvl, float q_ks, float q_kl) { return gx_chroma(q_col) * q_str * q_ks + vec3(q_lvl * q_kl); }
// Primary grade on a straight scene-linear colour.
vec3 cp_primary(vec3 q_c) {
    q_c = max(q_c, 0.0) * exp2(exposure);
    q_c = gx_wb(q_c, temperature * 0.01, tint * 0.01);
    vec3 q_lg = gx_log(q_c);
    q_lg = gx_tone(q_lg, highlights * 0.01, shadows * 0.01, whites * 0.01, blacks * 0.01);
    q_lg = gx_con(q_lg, exp(contrast * 0.009), pivot);
    q_lg += cp_w(offCol, offStr, offLvl, 0.08, 0.1);
    int q_wm = int(wheelMode + 0.5);
    if (q_wm == 0) {
        vec3 q_v = gx_enc(gx_lin(q_lg));
        q_v = gx_lgg(q_v, cp_w(shCol, shStr, shLvl, 0.18, 0.25), exp2(cp_w(miCol, miStr, miLvl, 0.6, 0.8)),
                     exp2(cp_w(hiCol, hiStr, hiLvl, 0.7, 1.0)));
        q_lg = gx_log(max(gx_dec(q_v), 0.0));
    } else if (q_wm == 1) {
        q_lg = gx_cdl(q_lg, exp2(cp_w(hiCol, hiStr, hiLvl, 0.5, 0.6)), cp_w(shCol, shStr, shLvl, 0.06, 0.1),
                      exp2(-cp_w(miCol, miStr, miLvl, 0.5, 0.6)));
    } else {
        q_lg = gx_logwheel(q_lg, cp_w(shCol, shStr, shLvl, 0.08, 0.12), cp_w(miCol, miStr, miLvl, 0.08, 0.12),
                           cp_w(hiCol, hiStr, hiLvl, 0.08, 0.12), logLo, logHi);
    }
    float q_v = dot(q_lg, GX_Y);
    vec3 q_z = gx_zones(q_v);
    q_c = gx_lin(q_lg);
    float q_s = saturation * 0.01 * mix(1.0, hiSat * 0.01, q_z.z) * mix(1.0, shSat * 0.01, q_z.x);
    q_c = gx_sat(q_c, q_s);
    q_c = gx_vib(q_c, vibrance * 0.01);
    if (curvesOn > 0.5) {
        vec3 q_e = gx_enc(max(q_c, 0.0));
        vec3 q_lo = clamp(q_e, 0.0, 1.0); vec3 q_tail = q_e - q_lo;
        q_lo = vec3(lumaCurve(q_lo.r), lumaCurve(q_lo.g), lumaCurve(q_lo.b));
        q_lo = vec3(redCurve(q_lo.r), greenCurve(q_lo.g), blueCurve(q_lo.b));
        q_c = gx_dec(q_lo + q_tail);
    }
    if (hslOn > 0.5) {
        q_c = gx_hrot(q_c, hueShift / 360.0);
        q_c = """ + vectors_call("q_c") + r""";
    }
    return q_c;
}
vec3 cp_secondary(vec3 q_c) {
    q_c *= exp2(kExposure);
    q_c = gx_wb(q_c, kTemp * 0.01, 0.0);
    q_c = gx_hrot(q_c, kHue / 360.0);
    q_c = gx_sat(q_c, kSat * 0.01);
    float q_y = gx_l(q_c);
    vec3 q_t = max(kTintColor.rgb, 0.0); q_t /= max(gx_l(q_t), 1e-3);
    return mix(q_c, q_y * q_t, kTintAmt * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_src);
    vec3 q_c = cp_primary(q_u.rgb);
    float q_key = 0.0;
    int q_ms = int(maskShape + 0.5);
    float q_win = q_ms == 0 ? 1.0 : gx_window(uv, q_ms - 1, maskCenter, vec2(maskW, maskH), maskRot, maskFeather, maskRound);
    if (maskInvert > 0.5 && q_ms > 0) q_win = 1.0 - q_win;
    int q_mu = int(maskUse + 0.5);
    if (keyOn > 0.5) {
        q_key = gx_qual(keyFromGrade > 0.5 ? q_c : q_u.rgb, keyColor.rgb, vec3(hueRange, satRange, lumRange),
                        vec3(hueSoft, satSoft, lumSoft), bvec3(useHue > 0.5, useSat > 0.5, useLum > 0.5));
        q_key = smoothstep(clamp(keyClip.x, 0.0, 1.0), max(clamp(keyClip.y, 0.0, 1.0), keyClip.x + 1e-3), q_key);
        if (invertKey > 0.5) q_key = 1.0 - q_key;
        if (q_mu == 2 && q_ms > 0) q_key *= q_win;
        q_c = mix(q_c, cp_secondary(q_c), q_key);
    }
    float q_m = gx_mask(uv);
    if (q_ms > 0 && q_mu == 0) q_m *= q_win;
    vec3 q_out = mix(q_u.rgb, q_c, q_m);
    if (q_ms > 0 && q_mu < 2) {
        // outside correction applies where the window is not
        vec3 q_o = gx_sat(q_out * exp2(outExposure), outSat * 0.01);
        q_out = mix(q_o, q_out, q_win);
    }
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(vec3(q_key), 1.0);
    if (q_v == 2) return vec4(vec3(q_win * q_m), 1.0);
    if (q_v == 3) {
        float q_x = aurea_layer_uv(uv).x;
        float q_line = 1.0 - smoothstep(0.0, 1.5 / aurea.layer.x, abs(q_x - splitPos));
        vec3 q_s = q_x < splitPos ? q_u.rgb : q_out;
        return vec4(mix(q_s, vec3(1.0), q_line * 0.8) * q_src.a, q_src.a);
    }
    if (q_v == 4) {
        vec3 q_d = q_out;
        if (gx_mx(q_out) > 1.0) q_d = vec3(1.0, 0.0, 0.0);
        else if (min(q_out.r, min(q_out.g, q_out.b)) < 0.0005) q_d = vec3(0.0, 0.2, 1.0);
        else q_d = vec3(gx_l(q_tosrgb(q_out)) * 0.6);
        return vec4(q_d * q_src.a, q_src.a);
    }
    return gx_finish(q_src, q_out, strength, 1.0);
}
"""


def color_pro():
    p = [F("exposure", "Exposure", 0, -5, 5), F("temperature", "Temperature", 0, -100, 100),
         F("tint", "Tint", 0, -100, 100), F("contrast", "Contrast", 0, -100, 100),
         F("pivot", "Contrast Pivot", 0.18, 0.01, 1), F("highlights", "Highlights", 0, -100, 100),
         F("shadows", "Shadows", 0, -100, 100), F("whites", "Whites", 0, -100, 100), F("blacks", "Blacks", 0, -100, 100),
         F("saturation", "Saturation", 100, 0, 300), F("vibrance", "Vibrance", 0, -100, 100),
         F("hiSat", "Highlight Saturation", 100, 0, 200), F("shSat", "Shadow Saturation", 100, 0, 200),
         E("wheelMode", "Wheel Mode", ["Lift / Gamma / Gain", "Offset / Power / Slope", "Log Zones"], 0)]
    p += wheel_params("sh", "Shadow") + wheel_params("mi", "Midtone") + wheel_params("hi", "Highlight")
    p += wheel_params("off", "Global Offset")
    p += [vis(F("logLo", "Shadow Range", 0.33, 0.1, 0.5), "wheelMode", 2),
          vis(F("logHi", "Highlight Range", 0.55, 0.4, 0.9), "wheelMode", 2),
          B("curvesOn", "Curves", False)]
    p += visall([CV("lumaCurve", "Luma Curve"), CV("redCurve", "Red Curve"), CV("greenCurve", "Green Curve"),
                 CV("blueCurve", "Blue Curve")], "curvesOn", True)
    p += [B("hslOn", "HSL", False), vis(F("hueShift", "Global Hue", 0, -180, 180), "hslOn", True)]
    p += vectors_params(gate=("hslOn", True))
    p += [B("keyOn", "Key", False)]
    p += visall([C("keyColor", "Key Color", "#D9906A"), B("keyFromGrade", "Key After Primary", False),
                 B("useHue", "Use Hue", True), F("hueRange", "Hue Range", 0.08, 0, 1), F("hueSoft", "Hue Softness", 0.08, 0, 1),
                 B("useSat", "Use Saturation", True), F("satRange", "Saturation Range", 0.5, 0, 1),
                 F("satSoft", "Saturation Softness", 0.3, 0, 1), B("useLum", "Use Luminance", True),
                 F("lumRange", "Luminance Range", 0.7, 0, 1), F("lumSoft", "Luminance Softness", 0.3, 0, 1),
                 {"id": "keyClip", "type": "point", "label": "Key Clip Black / White", "default": [0.0, 1.0]},
                 B("invertKey", "Invert Key", False),
                 F("kExposure", "Key Exposure", 0, -4, 4), F("kTemp", "Key Temperature", 0, -100, 100),
                 F("kHue", "Key Hue", 0, -180, 180), F("kSat", "Key Saturation", 100, 0, 300),
                 C("kTintColor", "Key Tint Color", "#FFFFFF"), F("kTintAmt", "Key Tint Amount", 0, 0, 100)],
                "keyOn", True)
    p += [E("maskShape", "Power Window", ["None", "Ellipse", "Rectangle"], 0)]
    win = [PT("maskCenter", "Window Center"), F("maskW", "Window Width", 0.6, 0.01, 3),
           F("maskH", "Window Height", 0.4, 0.01, 3), A("maskRot", "Window Rotation", 0),
           F("maskFeather", "Window Feather", 0.15, 0, 1), F("maskRound", "Window Roundness", 0.2, 0, 1),
           B("maskInvert", "Invert Window", False),
           E("maskUse", "Window Use", ["Grade Inside", "Grade Everywhere, Outside Correction", "Limit Key"], 0),
           F("outExposure", "Outside Exposure", 0, -4, 4), F("outSat", "Outside Saturation", 100, 0, 200)]
    p += win
    p += [E("view", "View", ["Result", "Key Matte", "Window / Mask", "Split Screen", "Clipping"], 0),
          vis(F("splitPos", "Split Position", 0.5, 0, 1), "view", 3),
          F("strength", "Strength", 1, 0, 1)] + mask_params()
    presets = [
        {"id": "warm-day", "name": "Warm Daylight", "set": {"temperature": 25, "contrast": 12, "vibrance": 15}},
        {"id": "cool-night", "name": "Cool Night", "set": {"temperature": -45, "exposure": -0.6, "contrast": 18,
                                                           "saturation": 80, "shCol": "#3A6BD9", "shStr": 0.4}},
        {"id": "teal-orange", "name": "Teal Shadows, Warm Highlights",
         "set": {"shCol": "#2FA6B8", "shStr": 0.55, "hiCol": "#F2A65A", "hiStr": 0.45, "contrast": 15}},
        {"id": "soft-matte", "name": "Soft Matte", "set": {"blacks": 35, "contrast": -15, "saturation": 85}},
        {"id": "punchy", "name": "Punchy Commercial", "set": {"contrast": 30, "vibrance": 35, "shadows": 15,
                                                              "highlights": -20}},
        {"id": "bleached", "name": "Bleached", "set": {"saturation": 45, "contrast": 40, "whites": 15}},
        {"id": "green-matrix", "name": "Green Tint", "set": {"tint": -35, "shCol": "#3FBF6A", "shStr": 0.5,
                                                             "saturation": 75, "contrast": 20}},
        {"id": "log-lift", "name": "Log Rescue", "set": {"contrast": 45, "saturation": 135, "blacks": -20}},
        {"id": "skin-key", "name": "Warm Skin Key", "set": {"keyOn": True, "kSat": 115, "kTemp": 10}},
        {"id": "vignette-window", "name": "Window Vignette", "set": {"maskShape": 1, "maskUse": 1,
                                                                    "outExposure": -1.2, "maskW": 1.1, "maskH": 0.7,
                                                                    "maskFeather": 0.5}},
    ]
    return fx("color-pro", "GX Color Pro", "Magic Bullet Colorista", CAT,
              "Primary and secondary colour grading in a scene-linear / log pipeline: exposure, white balance, zone tone "
              "recovery, pivoted contrast, three wheel models with a global offset, zone saturation, vibrance, curves, "
              "8-vector HSL, an HSL key with its own correction, a power window with outside correction and "
              "split / matte / clipping views.",
              p, G().final(CP_FN), presets=presets)


# ======================================================================== Looks Lab
NEG_STOCKS = ["None", "Neutral Negative", "Warm Daylight Neg", "Tungsten Night Neg", "Pushed High-Speed Neg",
              "Fine Grain Daylight Neg", "Vivid Reversal", "Faded Consumer Neg", "Cool Green Neg", "Portrait Neg",
              "Black & White Neg"]
# per stock: contrast, saturation, toe, shoulder, shadow tint (rgb log offset), highlight tint (rgb log offset)
NEG_DATA = [
    (1.00, 1.00, 0.0, 0.0, (0, 0, 0), (0, 0, 0)),
    (1.05, 0.92, 0.35, 0.5, (0.000, 0.004, 0.008), (0.006, 0.002, -0.006)),
    (1.08, 1.02, 0.30, 0.55, (0.004, 0.0, -0.006), (0.020, 0.008, -0.018)),
    (1.10, 0.95, 0.40, 0.45, (-0.012, 0.004, 0.022), (0.012, 0.004, -0.010)),
    (1.25, 0.85, 0.55, 0.35, (-0.004, 0.010, 0.010), (0.010, 0.006, -0.004)),
    (1.02, 1.05, 0.25, 0.6, (0.002, 0.002, 0.004), (0.006, 0.004, -0.004)),
    (1.30, 1.35, 0.20, 0.3, (0.004, -0.006, 0.020), (0.010, 0.010, -0.016)),
    (0.85, 0.80, 0.10, 0.7, (0.020, 0.018, 0.030), (0.020, 0.012, -0.020)),
    (1.08, 0.90, 0.35, 0.5, (-0.010, 0.020, 0.006), (-0.004, 0.012, -0.004)),
    (0.95, 0.88, 0.35, 0.6, (0.006, 0.002, 0.000), (0.012, 0.004, -0.008)),
    (1.15, 0.00, 0.40, 0.5, (0, 0, 0), (0, 0, 0)),
]


def _arr(name, vals, typ="float"):
    return f"const {typ} {name}[{len(vals)}] = {typ}[{len(vals)}]({', '.join(vals)});\n"


def _v3(t):
    return f"vec3({t[0]:.3f}, {t[1]:.3f}, {t[2]:.3f})"


LK_DATA = (_arr("LK_NC", [f"{d[0]:.3f}" for d in NEG_DATA]) + _arr("LK_NS", [f"{d[1]:.3f}" for d in NEG_DATA])
           + _arr("LK_NT", [f"{d[2]:.3f}" for d in NEG_DATA]) + _arr("LK_NH", [f"{d[3]:.3f}" for d in NEG_DATA])
           + _arr("LK_NSH", [_v3(d[4]) for d in NEG_DATA], "vec3") + _arr("LK_NHI", [_v3(d[5]) for d in NEG_DATA], "vec3"))

LK_FN = mask_glsl() + LK_DATA + r"""
vec3 lk_w(vec4 q_col, float q_str, float q_lvl, float q_ks, float q_kl) { return gx_chroma(q_col) * q_str * q_ks + vec3(q_lvl * q_kl); }
// Stage 1: subject.
vec3 lk_subject(vec3 q_c) {
    if (subjOn < 0.5) return q_c;
    q_c = max(q_c, 0.0) * exp2(subjExp);
    q_c = gx_wb(q_c, subjTemp * 0.01, subjTint * 0.01);
    vec3 q_lg = gx_con(gx_log(q_c), exp(subjCon * 0.009), 0.18);
    vec3 q_v = gx_enc(gx_lin(q_lg));
    q_v = gx_lgg(q_v, lk_w(sShCol, sShStr, 0.0, 0.18, 0.0), exp2(lk_w(sMiCol, sMiStr, 0.0, 0.6, 0.0)),
                 exp2(lk_w(sHiCol, sHiStr, 0.0, 0.7, 0.0)));
    q_c = max(gx_dec(q_v), 0.0);
    return gx_sat(q_c, subjSat * 0.01);
}
// Stage 2: colour, gradient and fog filters in front of the lens.
vec3 lk_filters(vec3 q_c, vec2 uv) {
    int q_cf = int(colFilter + 0.5);
    if (q_cf > 0) {
        vec3 q_fc = q_cf == 1 ? vec3(1.0, 0.86, 0.68) : q_cf == 2 ? vec3(1.0, 0.76, 0.5) : q_cf == 3 ? vec3(1.0, 0.66, 0.36)
                  : q_cf == 4 ? vec3(0.78, 0.88, 1.0) : q_cf == 5 ? vec3(0.62, 0.78, 1.0) : q_cf == 6 ? vec3(0.48, 0.68, 1.0)
                  : max(colFilterColor.rgb, 0.0);
        q_fc /= max(gx_l(q_fc), 1e-3);
        q_c *= mix(vec3(1.0), q_fc, clamp(colFilterDensity, 0.0, 1.0));
    }
    if (gradOn > 0.5) {
        vec2 q_p = gx_cf(uv) - gx_pcf(gradPos);
        float q_d = dot(q_p, vec2(sin(gradAngle), -cos(gradAngle)));
        float q_w = smoothstep(-max(gradSoft, 0.001), max(gradSoft, 0.001), q_d) * gradAmount;
        vec3 q_g = max(gradColor.rgb, 0.0); q_g /= max(gx_mx(q_g), 1e-3);
        q_c *= mix(vec3(1.0), q_g, q_w);
    }
    if (fogAmt > 0.0) {
        vec3 q_f = max(fogColor.rgb, 0.0);
        q_c = mix(q_c, q_f + q_c * 0.6, clamp(fogAmt, 0.0, 1.0) * 0.5);
    }
    return q_c;
}
// Lens distortion of the sampling position (layer uv), amount -1..1 (barrel +).
vec2 lk_distort(vec2 q_l, float q_k) {
    vec2 q_a = vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0);
    vec2 q_p = (q_l - 0.5) * q_a; float q_r2 = dot(q_p, q_p);
    float q_n = 1.0 + q_k * 0.25 * q_r2 * 4.0 / max(dot(q_a * 0.5, q_a * 0.5), 1e-3) * 0.25;
    float q_sc = 1.0 / (1.0 + max(q_k, 0.0) * 0.25);
    return q_p * q_n * q_sc / q_a + 0.5;
}
float lk_luma(vec3 q_c) { return gx_l(q_c); }
// Stage 4: negative stock and process looks (on graded linear colour).
vec3 lk_negative(vec3 q_c, float q_y) {
    int q_s = clamp(int(negStock + 0.5), 0, 10);
    if (q_s > 0) {
        vec3 q_lg = gx_log(max(q_c, 0.0));
        float q_v = dot(q_lg, GX_Y);
        q_lg = gx_con(q_lg, LK_NC[q_s], 0.18);
        float q_ws = 1.0 - smoothstep(0.2, 0.45, q_v); float q_wh = smoothstep(0.42, 0.7, q_v);
        q_lg += LK_NSH[q_s] * q_ws * 4.0 + LK_NHI[q_s] * q_wh * 4.0;
        // toe lift and shoulder roll on the log signal
        q_lg = mix(q_lg, max(q_lg, 0.09 + q_lg * 0.7), LK_NT[q_s] * (1.0 - smoothstep(0.0, 0.35, q_lg)));
        vec3 q_h = 0.62 + (q_lg - 0.62) / (1.0 + max(q_lg - 0.62, 0.0) * LK_NH[q_s] * 4.0);
        q_lg = mix(q_lg, q_h, step(vec3(0.62), q_lg));
        vec3 q_n = gx_sat(gx_lin(q_lg), LK_NS[q_s]);
        q_c = mix(q_c, q_n, negStrength * 0.01);
    }
    int q_p = int(process + 0.5);
    if (q_p > 0) {
        vec3 q_e = clamp(q_tosrgb(max(q_c, 0.0)), 0.0, 1.0); vec3 q_r;
        float q_l = dot(q_e, GX_Y);
        if (q_p == 1) { // two-strip: red-orange / cyan-green records
            float q_rr = q_e.r; float q_gg = 0.5 * (q_e.g + q_e.b);
            q_r = vec3(q_rr, q_gg * 0.92 + q_rr * 0.08, q_gg * 0.85);
        } else if (q_p == 2) { // three-strip dye transfer: subtract cross-talk, deep primaries
            q_r = clamp(q_e * 1.45 - (q_e.gbr + q_e.brg) * 0.225, 0.0, 1.0);
        } else if (q_p == 3) { // bleach bypass: silver retained
            vec3 q_ov = mix(2.0 * q_e * q_l, 1.0 - 2.0 * (1.0 - q_e) * (1.0 - q_l), step(0.5, q_l));
            q_r = mix(q_ov, vec3(q_l), 0.35);
        } else { // cross process
            q_r = vec3(smoothstep(0.05, 0.95, q_e.r), q_e.g * 1.08 - 0.02, q_e.b * 0.75 + 0.12);
        }
        q_c = mix(q_c, q_tolin(clamp(q_r, 0.0, 1.0)), processAmt * 0.01);
    }
    return q_c;
}
float lk_grain(vec2 uv, int q_ch) {
    float q_fr = floor(aurea.time.y + 1e-3);
    vec3 q_h = q_hash3(vec3(q_fr, 17.0, 3.0 + float(q_ch)));
    vec2 q_p = gx_px(uv) / max(grainSize, 0.2);
    float q_g = textureLod(grainTex, (q_p + q_h.xy * 1024.0) / 1024.0, 0.0)[q_ch];
    return (q_g - 0.5) / 0.16;
}
// Stage 5: post.
vec3 lk_post(vec3 q_c, vec2 uv) {
    if (postOn < 0.5) return q_c;
    q_c = max(q_c, 0.0) * exp2(postExp);
    vec3 q_lg = gx_con(gx_log(q_c), exp(postCon * 0.009), 0.18);
    vec3 q_v = gx_enc(gx_lin(q_lg));
    q_v = gx_lgg(q_v, lk_w(pShCol, pShStr, pShLvl, 0.18, 0.25), exp2(lk_w(pMiCol, pMiStr, pMiLvl, 0.6, 0.8)),
                 exp2(lk_w(pHiCol, pHiStr, pHiLvl, 0.7, 1.0)));
    vec3 q_lo = clamp(q_v, 0.0, 1.0);
    q_v = vec3(postCurve(q_lo.r), postCurve(q_lo.g), postCurve(q_lo.b)) + (q_v - q_lo);
    q_c = max(gx_dec(q_v), 0.0);
    // tint split: shadows / highlights
    float q_l = clamp(dot(q_tosrgb(min(q_c, vec3(1.0))), GX_Y), 0.0, 1.0);
    vec3 q_ts = max(splitShColor.rgb, 0.0); q_ts /= max(gx_l(q_ts), 1e-3);
    vec3 q_th = max(splitHiColor.rgb, 0.0); q_th /= max(gx_l(q_th), 1e-3);
    q_c *= mix(vec3(1.0), q_ts, splitAmt * (1.0 - q_l)) * mix(vec3(1.0), q_th, splitAmt * q_l);
    q_c = gx_hrot(q_c, postHue / 360.0);
    q_c = gx_sat(q_c, postSat * 0.01);
    // levels
    q_v = q_tosrgb(max(q_c, 0.0));
    q_v = (q_v - blackPoint) / max(whitePoint - blackPoint, 1e-3);
    q_c = q_tolin(max(q_v, 0.0)) + max(q_c - 1.0, 0.0);
    if (broadcastSafe > 0.5) q_c = gx_shoulder(q_c, 0.85, 1.0);
    return q_c;
}
"""

LK_EXTRACT = LK_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_c = lk_filters(lk_subject(q_u.rgb), uv);
    float q_l = gx_l(q_c);
    int q_t = int(diffType + 0.5);
    float q_th = q_t == 1 ? diffThreshold * 0.5 : diffThreshold;
    float q_k = smoothstep(q_th, q_th + 0.25 + q_th, q_l);
    vec3 q_e = q_t == 1 ? q_c : q_c * q_k;
    return vec4(q_e * q_s.a, q_s.a);
}
"""

LK_FINAL = LK_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    // Lens: distortion and chromatic aberration change where we sample
    vec2 q_l = aurea_layer_uv(uv);
    vec2 q_ld = lensOn > 0.5 ? lk_distort(q_l, distortion) : q_l;
    vec4 q_s;
    if (lensOn > 0.5 && abs(chromAb) > 0.0) {
        vec2 q_d = (q_ld - 0.5) * chromAb * 0.0015;
        vec4 q_r = texture(aurea_source, aurea_uv_from_layer(q_ld + q_d));
        vec4 q_g = texture(aurea_source, aurea_uv_from_layer(q_ld));
        vec4 q_b = texture(aurea_source, aurea_uv_from_layer(q_ld - q_d));
        q_s = vec4(q_r.r, q_g.g, q_b.b, q_g.a);
    } else q_s = texture(aurea_source, aurea_uv_from_layer(q_ld));
    // edge softness: blend toward the soft copy away from the centre
    if (lensOn > 0.5 && edgeSoft > 0.0) {
        float q_r = length((q_ld - 0.5) * vec2(aurea.layer.x / max(aurea.layer.y, 1.0), 1.0));
        float q_w = smoothstep(0.25, 0.85, q_r) * clamp(edgeSoft, 0.0, 1.0);
        q_s = mix(q_s, texture(esv, aurea_uv_from_layer(q_ld)), q_w);
    }
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_c = lk_filters(lk_subject(q_u.rgb), uv);
    // Matte: diffusion
    if (diffOn > 0.5 && diffAmount > 0.0) {
        vec4 q_g = q_up(dfc, aurea_uv_from_layer(q_ld));
        vec3 q_gc = q_g.rgb / max(q_s.a, 1e-3);
        int q_t = int(diffType + 0.5);
        float q_a = clamp(diffAmount * 0.01, 0.0, 1.0);
        if (q_t == 0) q_c = mix(q_c, q_gc, q_a * 0.6) + q_gc * q_a * 0.15;          // classic soft
        else if (q_t == 1) q_c = mix(q_c, max(q_c, q_gc), q_a * 0.85) * (1.0 - 0.1 * q_a); // black mist: lifts only bright
        else if (q_t == 2) q_c = q_c + q_gc * q_a * 0.8;                             // glow
        else q_c = mix(q_c, q_gc + 0.03, q_a * 0.4) + q_gc * q_a * 0.3;              // pro mist: haze + halo
    }
    // Lens: vignette
    if (lensOn > 0.5 && vigAmount != 0.0) {
        float q_v = gx_vign(uv, vigCenter, vigSize, vigRound, vigFeather);
        q_c *= vigAmount > 0.0 ? mix(1.0, 1.0 - vigAmount, q_v) : 1.0 - vigAmount * q_v * 0.5;
    }
    // Camera: negative, process, sharpen, grain
    float q_y = gx_l(q_c);
    if (cameraOn > 0.5) {
        q_c = lk_negative(q_c, q_y);
        if (sharpen > 0.0) {
            vec4 q_b = texture(shv, uv); vec3 q_bc = aurea_unpremultiply(q_b).rgb;
            vec3 q_d = q_u.rgb - q_bc; q_d = q_d / (1.0 + abs(q_d) * 4.0);
            q_c += q_d * sharpen * 0.02 * max(q_c, 0.02) / max(q_u.rgb, 0.02);
        }
        if (grainAmt > 0.0) {
            vec3 q_g = vec3(lk_grain(uv, 0), lk_grain(uv, 1), lk_grain(uv, 2));
            q_g = mix(vec3(dot(q_g, vec3(0.3333)) * 1.3), q_g, clamp(grainColor, 0.0, 1.0));
            vec3 q_e = q_tosrgb(clamp(q_c, 0.0, 1.0));
            vec3 q_rs = 0.3 + 2.8 * q_e * (1.0 - q_e);
            q_e += q_g * grainAmt * 0.0005 * q_rs;
            q_c = q_tolin(clamp(q_e, 0.0, 1.0)) + max(q_c - 1.0, 0.0);
        }
    }
    q_c = lk_post(q_c, uv);
    // letterbox
    int q_lb = int(letterbox + 0.5);
    if (q_lb > 0) {
        float q_ar = q_lb == 1 ? 2.39 : q_lb == 2 ? 2.0 : q_lb == 3 ? 1.85 : q_lb == 4 ? 1.66 : max(customAspect, 0.5);
        float q_h = clamp(aurea.layer.x / q_ar / max(aurea.layer.y, 1.0), 0.0, 1.0);
        float q_y0 = 0.5 - q_h * 0.5;
        float q_py = q_l.y * aurea.layer.y; float q_b0 = q_y0 * aurea.layer.y;
        float q_in = smoothstep(q_b0 - 0.5, q_b0 + 0.5, q_py) * (1.0 - smoothstep(aurea.layer.y - q_b0 - 0.5, aurea.layer.y - q_b0 + 0.5, q_py));
        q_c = mix(max(letterboxColor.rgb, 0.0), q_c, q_in);
    }
    float q_m = gx_mask(uv);
    vec4 q_r = gx_finish(q_src, q_c, strength, q_m);
    if (q_lb > 0) q_r.a = max(q_r.a, 0.0);
    return q_r;
}
"""


def looks_lab():
    g = G()
    df, df_in = bloom_stack(g, "df", LK_EXTRACT)
    es = gauss_hv(g, "es", "aurea_source", "edgeSoft * 14.0 * aurea.layer.x / 1920.0 + 0.5", 0.5,
                  active="lensOn > 0.5 && edgeSoft > 0.0")
    sh = gauss_hv(g, "sh", "aurea_source", "1.2 + sharpenRadius * aurea.layer.x / 1920.0", 1.0,
                  active="cameraOn > 0.5 && sharpen > 0.0")
    g.add(df + """
vec4 aurea_main(vec2 uv) {
    if (diffOn < 0.5 || diffAmount <= 0.0) return vec4(0.0);
    return df_bloom(uv, max(diffSize, 0.1) * aurea.layer.x / 1920.0 * 40.0, 0.5);
}""", "dfc", 0.5, df_in)
    passes = g.final(LK_FINAL, ["dfc", es, sh])
    p = [B("subjOn", "Subject", True)]
    p += visall([F("subjExp", "Exposure", 0, -4, 4), F("subjTemp", "Color Temperature", 0, -100, 100),
                 F("subjTint", "Tint", 0, -100, 100), F("subjCon", "Contrast", 0, -100, 100),
                 F("subjSat", "Saturation", 100, 0, 250),
                 C("sShCol", "Shadow Color", "#FFFFFF"), F("sShStr", "Shadow Color Strength", 0, 0, 1),
                 C("sMiCol", "Midtone Color", "#FFFFFF"), F("sMiStr", "Midtone Color Strength", 0, 0, 1),
                 C("sHiCol", "Highlight Color", "#FFFFFF"), F("sHiStr", "Highlight Color Strength", 0, 0, 1)],
                "subjOn", True)
    p += [B("diffOn", "Diffusion", False)]
    p += visall([E("diffType", "Diffusion Type", ["Classic Soft", "Black Mist", "Glow", "Pro Mist"], 0),
                 F("diffAmount", "Diffusion Amount", 35, 0, 100), F("diffSize", "Diffusion Size", 1, 0.1, 10),
                 F("diffThreshold", "Highlight Threshold", 0.25, 0, 2)], "diffOn", True)
    p += [E("colFilter", "Color Filter", ["None", "Warming 1", "Warming 2", "Warming 3", "Cooling 1", "Cooling 2",
                                          "Cooling 3", "Custom"], 0),
          vis(C("colFilterColor", "Filter Color", "#FFB070"), "colFilter", 7),
          F("colFilterDensity", "Filter Density", 0.5, 0, 1),
          B("gradOn", "Gradient Filter", False)]
    p += visall([C("gradColor", "Gradient Color", "#FF9A4A"), A("gradAngle", "Gradient Angle", 0),
                 PT("gradPos", "Gradient Position", (0.5, 0.4)), F("gradSoft", "Gradient Softness", 0.15, 0, 1),
                 F("gradAmount", "Gradient Amount", 0.6, 0, 1)], "gradOn", True)
    p += [F("fogAmt", "Fog", 0, 0, 1), C("fogColor", "Fog Color", "#30343A"), B("lensOn", "Lens", True)]
    p += visall([F("vigAmount", "Vignette Amount", 0, -1, 1), F("vigSize", "Vignette Size", 0.6, 0, 2),
                 F("vigRound", "Vignette Roundness", 0.6, 0, 1), F("vigFeather", "Vignette Feather", 0.6, 0, 2),
                 PT("vigCenter", "Vignette Center"), F("distortion", "Lens Distortion", 0, -1, 1),
                 F("chromAb", "Chromatic Aberration", 0, -10, 10), F("edgeSoft", "Edge Softness", 0, 0, 1)],
                "lensOn", True)
    p += [B("cameraOn", "Camera", True)]
    p += visall([E("negStock", "Negative Stock", NEG_STOCKS, 0), F("negStrength", "Stock Strength", 100, 0, 100),
                 E("process", "Process", ["None", "Two-Strip", "Three-Strip", "Bleach Bypass", "Cross Process"], 0),
                 F("processAmt", "Process Amount", 100, 0, 100), F("sharpen", "Sharpen", 0, 0, 100),
                 F("sharpenRadius", "Sharpen Radius", 1, 0, 10),
                 F("grainAmt", "Grain Amount", 0, 0, 100), F("grainSize", "Grain Size", 1, 0.3, 6),
                 F("grainColor", "Grain Color", 0.5, 0, 1)], "cameraOn", True)
    p += [B("postOn", "Post", True)]
    p += visall([F("postExp", "Post Exposure", 0, -4, 4), F("postCon", "Post Contrast", 0, -100, 100),
                 C("pShCol", "Post Shadow Color", "#FFFFFF"), F("pShStr", "Post Shadow Strength", 0, 0, 1),
                 F("pShLvl", "Post Lift", 0, -1, 1),
                 C("pMiCol", "Post Midtone Color", "#FFFFFF"), F("pMiStr", "Post Midtone Strength", 0, 0, 1),
                 F("pMiLvl", "Post Gamma", 0, -1, 1),
                 C("pHiCol", "Post Highlight Color", "#FFFFFF"), F("pHiStr", "Post Highlight Strength", 0, 0, 1),
                 F("pHiLvl", "Post Gain", 0, -1, 1), CV("postCurve", "Post Curve"),
                 C("splitShColor", "Tint Shadows", "#3C7BD6"), C("splitHiColor", "Tint Highlights", "#F2A65A"),
                 F("splitAmt", "Tint Split Amount", 0, 0, 1), F("postHue", "Hue", 0, -180, 180),
                 F("postSat", "Post Saturation", 100, 0, 250), F("blackPoint", "Black Point", 0, -0.2, 0.5),
                 F("whitePoint", "White Point", 1, 0.5, 1.5), B("broadcastSafe", "Broadcast Safe", False)],
                "postOn", True)
    p += [E("letterbox", "Letterbox", ["None", "2.39:1", "2.00:1", "1.85:1", "1.66:1", "Custom"], 0),
          vis(F("customAspect", "Custom Aspect", 2.2, 0.5, 4), "letterbox", 5),
          C("letterboxColor", "Letterbox Color", "#000000"), F("strength", "Strength", 1, 0, 1)] + mask_params()

    def L(i, n, **s):
        return {"id": i, "name": n, "set": s}
    presets = [
        L("summer-blockbuster", "Summer Blockbuster", sShCol="#2FA6B8", sShStr=0.5, sHiCol="#F2A65A", sHiStr=0.4,
          subjCon=20, diffOn=True, diffType=3, diffAmount=20, vigAmount=0.3),
        L("night-street", "Night Street", subjTemp=-40, subjExp=-0.5, negStock=3, grainAmt=35, vigAmount=0.4,
          diffOn=True, diffType=2, diffAmount=30),
        L("faded-memory", "Faded Memory", negStock=7, blackPoint=-0.08, postSat=75, grainAmt=40, vigAmount=0.35),
        L("bleach-war", "Bleached War", process=3, processAmt=80, postSat=70, postCon=25, grainAmt=45),
        L("technicolor-two", "Two-Strip Classic", process=1, grainAmt=30, vigAmount=0.25),
        L("dye-transfer", "Three-Strip Saturation", process=2, processAmt=70, diffOn=True, diffAmount=15),
        L("cross-proc", "Cross Processed", process=4, postCon=10, vigAmount=0.3),
        L("black-mist", "Black Mist Portrait", diffOn=True, diffType=1, diffAmount=55, diffSize=1.5),
        L("pro-mist", "Pro Mist Soft", diffOn=True, diffType=3, diffAmount=45, diffThreshold=0.15),
        L("dreamy-glow", "Dreamy Glow", diffOn=True, diffType=2, diffAmount=60, diffSize=2.5, subjSat=85),
        L("golden-hour", "Golden Hour", colFilter=2, colFilterDensity=0.6, gradOn=True, gradColor="#FFB050",
          diffOn=True, diffType=3, diffAmount=20),
        L("blue-hour", "Blue Hour", colFilter=5, colFilterDensity=0.6, subjExp=-0.3, splitAmt=0.3),
        L("sunset-grad", "Sunset Gradient", gradOn=True, gradColor="#FF7A3A", gradAmount=0.8),
        L("tobacco-sky", "Tobacco Sky", gradOn=True, gradColor="#B07A40", gradAmount=0.7, postSat=85),
        L("green-thriller", "Green Thriller", negStock=8, subjTint=-25, postCon=20, vigAmount=0.4),
        L("cold-steel", "Cold Steel", subjTemp=-35, postSat=55, postCon=30, splitAmt=0.25),
        L("warm-film", "Warm Film Negative", negStock=2, grainAmt=25, vigAmount=0.2),
        L("pushed-neg", "Pushed Negative", negStock=4, grainAmt=60, grainSize=1.6, postCon=10),
        L("fine-daylight", "Fine Daylight", negStock=5, grainAmt=15),
        L("vivid-slide", "Vivid Slide", negStock=6, vigAmount=0.25),
        L("portrait-neg", "Portrait Negative", negStock=9, diffOn=True, diffType=1, diffAmount=25),
        L("silver-bw", "Silver B&W", negStock=10, grainAmt=40, vigAmount=0.3, postCon=15),
        L("noir", "Noir", negStock=10, postCon=45, vigAmount=0.6, grainAmt=50),
        L("soft-bw", "Soft B&W", negStock=10, diffOn=True, diffAmount=40, postCon=-10),
        L("music-video", "Music Video Pop", subjSat=140, subjCon=25, chromAb=3, vigAmount=0.3),
        L("lo-fi", "Lo-Fi Lens", distortion=0.4, chromAb=6, edgeSoft=0.6, vigAmount=0.55, grainAmt=45),
        L("vintage-lens", "Vintage Lens", distortion=0.25, edgeSoft=0.5, vigAmount=0.45, diffOn=True, diffAmount=25),
        L("anamorphic", "Anamorphic Scope", letterbox=1, sShCol="#2FA6B8", sShStr=0.35, vigAmount=0.2),
        L("wide-flat", "Flat Wide 1.85", letterbox=3, postCon=10),
        L("matte-flat", "Flat Matte", blackPoint=-0.1, whitePoint=1.08, postSat=85),
        L("high-key", "High Key", subjExp=0.7, subjCon=-15, diffOn=True, diffAmount=25),
        L("low-key", "Low Key", subjExp=-0.8, subjCon=30, vigAmount=0.5),
        L("desert", "Desert Heat", colFilter=3, colFilterDensity=0.5, postSat=80, postCon=15),
        L("arctic", "Arctic", colFilter=6, colFilterDensity=0.45, postSat=60),
        L("tropical", "Tropical", subjSat=135, subjTemp=10, vigAmount=0.15),
        L("horror-fog", "Horror Fog", fogAmt=0.35, subjTemp=-25, postSat=50, vigAmount=0.6),
        L("forest-fog", "Forest Fog", fogAmt=0.3, fogColor="#3A4A3A", subjTint=-15),
        L("commercial-clean", "Clean Commercial", subjCon=12, subjSat=110, sharpen=35),
        L("broadcast-safe", "Broadcast Safe Finish", broadcastSafe=True, sharpen=20),
        L("dream-sequence", "Dream Sequence", diffOn=True, diffType=2, diffAmount=75, diffSize=4, edgeSoft=0.7,
          vigAmount=0.4, postSat=70),
    ]
    return fx("looks-lab", "GX Looks Lab", "Magic Bullet Looks", CAT,
              "A five-stage look chain modelled on how a picture is made: subject grade, filters in front of the lens "
              "(diffusion, colour, gradient, fog), lens (vignette, distortion, chromatic aberration, edge softness), "
              "camera (negative stock, process, sharpening, grain) and post (wheels, curve, tint split, levels, "
              "broadcast safe, letterbox). 40 looks are included as presets.",
              p, passes, textures=T_GRAIN, presets=presets)


# ======================================================================== Mojo
MOJO = mask_glsl() + r"""
float mj_skin(vec3 q_c) {
    vec3 q_h = cc_rgb2hsv(q_tosrgb(clamp(q_c, 0.0, 1.0)));
    vec3 q_k = cc_rgb2hsv(q_tosrgb(clamp(skinTone.rgb, 0.0, 1.0)));
    float q_d = gx_hdist(q_h.x, q_k.x);
    float q_m = 1.0 - smoothstep(0.035, 0.035 + 0.06 * skinWidth, q_d);
    q_m *= smoothstep(0.08, 0.2, q_h.y) * (1.0 - smoothstep(0.75, 0.95, q_h.y));
    q_m *= smoothstep(0.08, 0.25, q_h.z);
    return q_m;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_c = max(aurea_unpremultiply(q_src).rgb, 0.0);
    float q_sk = mj_skin(q_c) * protectSkin * 0.01;
    float q_y = gx_l(q_c);
    float q_e = clamp(dot(q_tosrgb(min(q_c, vec3(1.0))), GX_Y), 0.0, 1.0);
    // Mojo: push the frame toward the tint, weighted to shadows / mids, and warm the skin with the complement
    vec3 q_t = max(mojoTint.rgb, 0.0); q_t /= max(gx_l(q_t), 1e-3);
    vec3 q_comp = vec3(1.0) * 2.0 - q_t; q_comp = max(q_comp, 0.05); q_comp /= max(gx_l(q_comp), 1e-3);
    float q_m = mojo * 0.01;
    float q_zone = mix(1.0, 0.45, smoothstep(0.35, 0.9, q_e));
    vec3 q_teal = q_y * mix(vec3(1.0), q_t, 0.75) + (q_c - q_y) * 0.55;
    q_c = mix(q_c, q_teal, q_m * q_zone * (1.0 - q_sk));
    vec3 q_warm = q_c * mix(vec3(1.0), q_comp, 0.18 * q_m);
    q_c = mix(q_c, gx_sat(q_warm, 1.0 + skinPop * 0.01), q_sk);
    // Punch: S curve in log
    vec3 q_lg = gx_log(q_c);
    float q_p = punch * 0.01;
    vec3 q_x = (q_lg - GX_PIV) * (1.0 + q_p * 0.6);
    q_lg = GX_PIV + q_x / (1.0 + abs(q_x) * q_p * 0.9);
    q_c = gx_lin(q_lg);
    // Bleach: retained silver
    if (bleach > 0.0) {
        vec3 q_s = clamp(q_tosrgb(min(q_c, vec3(1.0))), 0.0, 1.0); float q_l = dot(q_s, GX_Y);
        vec3 q_ov = mix(2.0 * q_s * q_l, 1.0 - 2.0 * (1.0 - q_s) * (1.0 - q_l), step(0.5, q_l));
        q_c = mix(q_c, q_tolin(mix(q_ov, vec3(q_l), 0.3)), bleach * 0.01 * (1.0 - 0.5 * q_sk));
    }
    // Fade: milky blacks, softened whites
    if (fade > 0.0) {
        vec3 q_s = q_tosrgb(max(q_c, 0.0)); float q_f = fade * 0.01;
        q_s = mix(q_s, 0.08 + q_s * 0.86, q_f);
        q_c = q_tolin(max(q_s, 0.0));
    }
    q_c = gx_wb(q_c, -coolIt * 0.01, 0.0);
    q_c = gx_sat(q_c, saturation * 0.01);
    if (int(view + 0.5) == 1) return vec4(vec3(mj_skin(max(aurea_unpremultiply(q_src).rgb, 0.0))), 1.0);
    return gx_finish(q_src, q_c, strength, gx_mask(uv));
}
"""


def mojo():
    p = [F("mojo", "Mojo", 50, 0, 100), C("mojoTint", "Mojo Tint", "#3FA8B5"), C("skinTone", "Skin Tone", "#D9926A"),
         F("skinWidth", "Skin Range", 1, 0, 3), F("protectSkin", "Protect Skin", 100, 0, 100),
         F("skinPop", "Skin Pop", 10, -50, 100), F("punch", "Punch It", 20, -100, 100), F("bleach", "Bleach It", 0, 0, 100),
         F("fade", "Fade It", 0, 0, 100), F("coolIt", "Cool It", 0, -100, 100), F("saturation", "Saturation", 100, 0, 200),
         E("view", "View", ["Result", "Skin Key"], 0), F("strength", "Strength", 1, 0, 1)] + mask_params()
    presets = [{"id": "subtle", "name": "Subtle", "set": {"mojo": 25, "punch": 10}},
               {"id": "blockbuster", "name": "Blockbuster", "set": {"mojo": 75, "punch": 35, "coolIt": 10}},
               {"id": "bleached", "name": "Bleached Action", "set": {"mojo": 55, "bleach": 45, "punch": 25}},
               {"id": "faded", "name": "Faded Indie", "set": {"mojo": 35, "fade": 40, "saturation": 85}},
               {"id": "warm", "name": "Warm Mojo", "set": {"mojo": 40, "coolIt": -30, "mojoTint": "#4F9A9A"}},
               {"id": "purple", "name": "Purple Night", "set": {"mojo": 60, "mojoTint": "#6A5AD9", "punch": 30}}]
    return fx("mojo", "GX Mojo", "Magic Bullet Mojo", CAT,
              "Fast blockbuster look: pushes the frame toward a tint (teal by default) mostly in shadows and mids while "
              "a skin key protects faces and warms them with the complementary colour; Punch, Bleach, Fade and Cool "
              "finish the look.",
              p, G().final(MOJO), presets=presets)


# ======================================================================== Cosmo
CS_FN = mask_glsl() + r"""
float cs_skin(vec3 q_c) {
    vec3 q_h = cc_rgb2hsv(q_tosrgb(clamp(q_c, 0.0, 1.0)));
    vec3 q_k = cc_rgb2hsv(q_tosrgb(clamp(skinColor.rgb, 0.0, 1.0)));
    float q_m = 1.0 - smoothstep(hueRange * 0.5, hueRange * 0.5 + keySoft * 0.15 + 1e-4, gx_hdist(q_h.x, q_k.x));
    q_m *= 1.0 - smoothstep(satRange * 0.5, satRange * 0.5 + keySoft * 0.3 + 1e-4, abs(q_h.y - q_k.y));
    q_m *= 1.0 - smoothstep(lumRange * 0.5, lumRange * 0.5 + keySoft * 0.3 + 1e-4, abs(q_h.z - q_k.z));
    return q_m;
}
"""
CS_FINAL = CS_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_c = max(aurea_unpremultiply(q_src).rgb, 0.0);
    vec3 q_f = max(aurea_unpremultiply(texture(fine, uv)).rgb, 0.0);
    vec3 q_k = max(aurea_unpremultiply(texture(coarse, uv)).rgb, 0.0);
    float q_m = cs_skin(mix(q_c, q_k, 0.7)) * gx_mask(uv);
    // two bands in log so smoothing is proportional, coarse band only where the soft image has no edge
    vec3 q_lc = gx_log(q_c); vec3 q_lf = gx_log(q_f); vec3 q_lk = gx_log(q_k);
    vec3 q_dFine = q_lc - q_lf; vec3 q_dMid = q_lf - q_lk;
    float q_edge = 1.0 - smoothstep(0.02, 0.09, length(q_dMid));
    vec3 q_lo = q_lc - q_dFine * smoothing * 0.01 * q_m - q_dMid * smoothing * 0.01 * q_m * q_edge * blemish * 0.01;
    // detail recovery: put back a share of the finest texture
    q_lo += q_dFine * detail * 0.01 * q_m * smoothing * 0.01;
    vec3 q_o = gx_lin(q_lo);
    // skin colour correction
    vec3 q_sc = gx_wb(q_o * exp2(skinExposure), skinWarmth * 0.01, skinTint * 0.01);
    q_sc = gx_sat(q_sc, skinSat * 0.01);
    q_o = mix(q_o, q_sc, q_m);
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(vec3(q_m), 1.0);
    if (q_v == 2) return vec4(mix(q_c, vec3(1.0, 0.2, 0.6), q_m * 0.5) * q_src.a, q_src.a);
    return gx_finish(q_src, q_o, strength, 1.0);
}
"""


def cosmo():
    g = G()
    g.add(bilateral("aurea_source", "detailSize * 3.0 * aurea.layer.x / 1920.0 + 1.0", "0.06 + keyTol * 0.2"),
          "fine", 1.0)
    g.add(bilateral("fine", "detailSize * 9.0 * aurea.layer.x / 1920.0 + 2.0", "0.05 + keyTol * 0.15"),
          "coarse", 0.5, ["fine"])
    passes = g.final(CS_FINAL, ["fine", "coarse"])
    p = [F("smoothing", "Skin Smoothing", 50, 0, 100), F("blemish", "Blemish Removal", 50, 0, 100),
         F("detail", "Detail Recovery", 15, 0, 100), F("detailSize", "Detail Size", 1, 0.2, 5),
         F("keyTol", "Edge Tolerance", 0.3, 0, 1),
         C("skinColor", "Skin Color", "#D69A78"), F("hueRange", "Skin Hue Range", 0.1, 0, 0.5),
         F("satRange", "Skin Saturation Range", 0.45, 0, 1), F("lumRange", "Skin Lightness Range", 0.7, 0, 1),
         F("keySoft", "Key Softness", 0.5, 0, 1),
         F("skinExposure", "Skin Exposure", 0, -2, 2), F("skinWarmth", "Skin Warmth", 0, -100, 100),
         F("skinTint", "Skin Tint", 0, -100, 100), F("skinSat", "Skin Saturation", 100, 0, 200),
         E("view", "View", ["Result", "Skin Key", "Skin Overlay"], 0), F("strength", "Strength", 1, 0, 1)] + mask_params()
    presets = [{"id": "light", "name": "Light Touch", "set": {"smoothing": 30, "blemish": 30, "detail": 25}},
               {"id": "beauty", "name": "Beauty", "set": {"smoothing": 70, "blemish": 70, "detail": 10, "skinWarmth": 8}},
               {"id": "glam", "name": "Glamour", "set": {"smoothing": 90, "blemish": 90, "detail": 5, "skinExposure": 0.2}},
               {"id": "healthy", "name": "Healthy Glow", "set": {"smoothing": 40, "skinWarmth": 15, "skinSat": 110}}]
    return fx("cosmo", "GX Cosmo", "Magic Bullet Cosmo", CAT,
              "Skin retouching: two edge-aware bilateral bands (pores and blemishes) are reduced only inside a soft "
              "skin key, with detail recovery and skin exposure / warmth / tint / saturation correction.",
              p, passes, presets=presets)


# ======================================================================== Film Stock
FILM_NEG = ["Neutral 250D", "Fine 50D", "Tungsten 200T", "Night 500T", "High Speed 800T", "Vivid Reversal 100",
            "Neutral Reversal 100", "Portrait 160", "Consumer 400", "Expired Consumer", "Cool Green Daylight",
            "Warm Vintage", "Bleached Positive", "Instant Pastel", "Black & White 100", "Black & White 400"]
# gamma per channel, crosstalk (saturation), toe, shoulder, base tint rgb
FILM_NEG_DATA = [
    ((0.62, 0.62, 0.62), 0.95, 0.35, 0.55, (0.000, 0.000, 0.000)),
    ((0.65, 0.64, 0.63), 1.02, 0.30, 0.60, (0.002, 0.002, -0.002)),
    ((0.60, 0.62, 0.66), 0.92, 0.38, 0.55, (-0.010, 0.000, 0.016)),
    ((0.63, 0.64, 0.67), 0.90, 0.45, 0.5, (-0.008, 0.004, 0.012)),
    ((0.70, 0.70, 0.72), 0.84, 0.55, 0.45, (0.000, 0.006, 0.006)),
    ((0.80, 0.78, 0.80), 1.35, 0.15, 0.30, (0.004, -0.004, 0.012)),
    ((0.75, 0.75, 0.75), 1.10, 0.20, 0.35, (0.000, 0.000, 0.004)),
    ((0.58, 0.58, 0.58), 0.88, 0.40, 0.65, (0.006, 0.002, -0.004)),
    ((0.64, 0.66, 0.62), 1.05, 0.30, 0.55, (0.004, 0.008, -0.006)),
    ((0.52, 0.55, 0.50), 0.78, 0.15, 0.70, (0.020, 0.016, 0.030)),
    ((0.62, 0.66, 0.62), 0.90, 0.35, 0.55, (-0.010, 0.016, 0.000)),
    ((0.60, 0.60, 0.56), 0.85, 0.30, 0.65, (0.018, 0.008, -0.016)),
    ((0.78, 0.78, 0.78), 0.55, 0.35, 0.40, (0.000, 0.000, 0.000)),
    ((0.50, 0.52, 0.52), 0.70, 0.10, 0.80, (0.020, 0.012, 0.018)),
    ((0.68, 0.68, 0.68), 0.00, 0.35, 0.50, (0.000, 0.000, 0.000)),
    ((0.74, 0.74, 0.74), 0.00, 0.50, 0.45, (0.000, 0.000, 0.000)),
]
FILM_PRINT = ["Standard Print", "High Contrast Print", "Low Contrast Print", "Neutral Intermediate"]
FILM_PRINT_DATA = [(1.0, (0.000, 0.000, 0.000)), (1.25, (0.004, 0.000, -0.004)), (0.82, (0.006, 0.004, 0.000)),
                   (0.95, (0.0, 0.0, 0.0))]

FS_DATA = (_arr("FS_G", [_v3(d[0]) for d in FILM_NEG_DATA], "vec3") + _arr("FS_X", [f"{d[1]:.3f}" for d in FILM_NEG_DATA])
           + _arr("FS_T", [f"{d[2]:.3f}" for d in FILM_NEG_DATA]) + _arr("FS_S", [f"{d[3]:.3f}" for d in FILM_NEG_DATA])
           + _arr("FS_B", [_v3(d[4]) for d in FILM_NEG_DATA], "vec3")
           + _arr("FS_PC", [f"{d[0]:.3f}" for d in FILM_PRINT_DATA]) + _arr("FS_PB", [_v3(d[1]) for d in FILM_PRINT_DATA], "vec3"))

FS_FN = mask_glsl() + FS_DATA + r"""
float fs_logit(float q_v) { q_v = clamp(q_v, 1e-5, 1.0 - 1e-5); return log(q_v / (1.0 - q_v)); }
// Negative: log exposure -> density per channel with toe / shoulder; print: density -> display with a sigmoid.
vec3 fs_process(vec3 q_c) {
    int q_n = clamp(int(negStock + 0.5), 0, 15);
    int q_p = clamp(int(printStock + 0.5), 0, 3);
    q_c = max(q_c, 0.0) * exp2(exposure);
    q_c = gx_wb(q_c, warmth * 0.01, tint * 0.01);
    // dye crosstalk on the record (saturation of the negative)
    q_c = max(gx_sat(q_c, FS_X[q_n]), 0.0);
    vec3 q_le = log2(max(q_c, 1e-6) / 0.18);           // stops around grey
    vec3 q_d = q_le * FS_G[q_n] * (1.0 + contrast * 0.006);
    // toe (shadows compress) and shoulder (highlights compress) on density
    float q_t = FS_T[q_n]; float q_s = FS_S[q_n];
    q_d = mix(q_d, -4.0 * q_t + (q_d + 4.0 * q_t) * 0.5, step(q_d, vec3(-4.0 * q_t)) * q_t);
    q_d = mix(q_d, 2.5 + (q_d - 2.5) / (1.0 + max(q_d - 2.5, 0.0) * q_s), step(vec3(2.5), q_d));
    q_d += FS_B[q_n] * 6.0 + FS_PB[q_p] * 6.0;
    // print: sigmoid to display, mid grey at 0.46 display
    float q_k = 1.55 * FS_PC[q_p];
    vec3 q_v = 1.0 / (1.0 + exp(-q_d * q_k * 0.69 - fs_logit(0.46)));
    q_v = mix(q_v, vec3(dot(q_v, GX_Y)), step(FS_X[q_n], 0.001));
    return q_tolin(clamp(q_v, 0.0, 1.0));
}
float fs_grain(vec2 uv, int q_ch) {
    float q_fr = animateGrain > 0.5 ? floor(aurea.time.y + 1e-3) : 0.0;
    vec3 q_h = q_hash3(vec3(q_fr, 29.0, 5.0 + float(q_ch)));
    vec2 q_p = gx_px(uv) / max(grainSize, 0.2);
    return (textureLod(grainTex, (q_p + q_h.xy * 1024.0) / 1024.0, 0.0)[q_ch] - 0.5) / 0.16;
}
"""
FS_EXTRACT = FS_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_c = aurea_unpremultiply(q_s).rgb * exp2(exposure);
    float q_l = gx_l(q_c);
    vec3 q_e = q_c * smoothstep(halThreshold, halThreshold * 2.0 + 0.3, q_l);
    return vec4(q_e * q_s.a, q_s.a);
}
"""
FS_FINAL = FS_FN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_c = max(aurea_unpremultiply(q_src).rgb, 0.0);
    if (halation > 0.0) {
        vec3 q_h = hb_bloom(uv, halSize * aurea.layer.x / 1920.0 * 18.0 + 2.0, 0.35).rgb / max(q_src.a, 1e-3);
        // halation: light scattered back through the red layer
        q_c += q_h * vec3(1.0, 0.28, 0.08) * halation * 0.012;
    }
    vec3 q_o = fs_process(q_c);
    if (grainAmt > 0.0) {
        vec3 q_g = vec3(fs_grain(uv, 0), fs_grain(uv, 1), fs_grain(uv, 2));
        if (negStock > 13.5) q_g = vec3(dot(q_g, vec3(0.3333)) * 1.3);
        vec3 q_e = q_tosrgb(clamp(q_o, 0.0, 1.0));
        q_e += q_g * grainAmt * 0.0005 * (0.3 + 2.8 * q_e * (1.0 - q_e));
        q_o = q_tolin(clamp(q_e, 0.0, 1.0));
    }
    if (vignette > 0.0) q_o *= mix(1.0, 1.0 - vignette, gx_vign(uv, vec2(0.5), 0.55, 0.7, 0.8));
    return gx_finish(q_src, q_o, strength * 0.01, gx_mask(uv));
}
"""


def film_stock():
    g = G()
    hb, hb_in = bloom_stack(g, "hb", FS_EXTRACT)
    passes = g.final(FS_FINAL.replace("vec4 aurea_main", hb + "\nvec4 aurea_main", 1), hb_in)
    p = [E("negStock", "Negative Stock", FILM_NEG, 0), E("printStock", "Print Stock", FILM_PRINT, 0),
         F("exposure", "Exposure", 0, -4, 4), F("warmth", "Warmth", 0, -100, 100), F("tint", "Tint", 0, -100, 100),
         F("contrast", "Contrast", 0, -100, 100),
         F("halation", "Halation", 20, 0, 100), F("halSize", "Halation Size", 1, 0.1, 5),
         F("halThreshold", "Halation Threshold", 0.6, 0, 4),
         F("grainAmt", "Grain Amount", 25, 0, 100), F("grainSize", "Grain Size", 1, 0.3, 6),
         B("animateGrain", "Animate Grain", True), F("vignette", "Lens Vignette", 0, 0, 1),
         F("strength", "Strength", 100, 0, 100)] + mask_params()
    presets = [{"id": "night-neg", "name": "Night Exterior", "set": {"negStock": 3, "halation": 45, "grainAmt": 40}},
               {"id": "slide", "name": "Slide Film", "set": {"negStock": 5, "printStock": 1, "grainAmt": 15}},
               {"id": "expired", "name": "Expired Film", "set": {"negStock": 9, "printStock": 2, "grainAmt": 55,
                                                                  "vignette": 0.35}},
               {"id": "bw-classic", "name": "Classic B&W", "set": {"negStock": 15, "grainAmt": 45}},
               {"id": "pastel", "name": "Instant Pastel", "set": {"negStock": 13, "vignette": 0.3}},
               {"id": "pushed", "name": "Pushed Two Stops", "set": {"negStock": 4, "exposure": 0.6, "printStock": 1,
                                                                     "grainAmt": 65}}]
    return fx("film-stock", "GX Film Stock", "Magic Bullet Film", CAT,
              "Negative and print emulation: per-channel characteristic curves with toe and shoulder, dye crosstalk "
              "and base tint for 16 negative styles, 4 print styles, red-layer halation from a glow pyramid, grain "
              "from real plates, exposure, warmth, tint and a lens vignette.",
              p, passes, textures=T_GRAIN, presets=presets)


# ======================================================================== Grain Lab
GRAIN = mask_glsl() + r"""
float gn_plate(vec2 q_p, vec3 q_h, int q_ch, float q_soft) {
    vec2 q_tu = (q_p + q_h.xy * 1024.0) / 1024.0;
    float q_g = textureLod(grainTex, q_tu, 0.0)[q_ch];
    if (q_soft > 0.001) {
        float q_o = 0.9 / 1024.0;
        float q_b = 0.25 * (textureLod(grainTex, q_tu + vec2(q_o, 0.0), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(q_o, 0.0), 0.0)[q_ch]
                          + textureLod(grainTex, q_tu + vec2(0.0, q_o), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(0.0, q_o), 0.0)[q_ch]);
        q_g = mix(q_g, 0.5 + (q_b - 0.5) * 1.6, q_soft);
    }
    return (q_g - 0.5) / 0.16;
}
// Gaussian-ish sensor noise from blue noise + hash (no structure).
float gn_sensor(vec2 q_px, float q_fr, float q_k) {
    vec2 q_c = floor(q_px / max(size, 0.5));
    vec3 q_h = q_hash3(vec3(q_c, q_fr * 7.0 + q_k));
    return (q_h.x + q_h.y + q_h.z - 1.5) * 2.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_src);
    vec3 q_s = q_tosrgb(clamp(q_u.rgb, 0.0, 1.0)); vec3 q_x = max(q_u.rgb - 1.0, 0.0);
    float q_fr = animated > 0.5 ? floor(aurea.time.x * max(grainRate, 0.01) + 1e-3) : 0.0;
    vec3 q_h = q_hash3(vec3(q_fr, seed, 41.0));
    vec2 q_px = gx_px(uv);
    vec2 q_p = q_px / max(size, 0.2);
    q_p.x /= max(aspectRatio, 0.2);
    // clumping: warp the plate lookup with low frequency noise
    q_p += clumping * 6.0 * vec2(q_noise(vec3(q_p * 0.05, q_h.z * 9.0)), q_noise(vec3(q_p * 0.05 + 7.3, q_h.z * 9.0)));
    float q_soft = clamp(softness, 0.0, 1.0);
    int q_t = int(grainType + 0.5);
    vec3 q_n;
    if (q_t == 1) {
        q_n = vec3(gn_sensor(q_px, q_fr, 1.0), gn_sensor(q_px, q_fr, 2.0), gn_sensor(q_px, q_fr, 3.0));
        q_n = mix(q_n, vec3(q_n.g), 0.35);
    } else {
        q_n = vec3(gn_plate(q_p, q_h, 0, q_soft), gn_plate(q_p, q_h.yzx, 1, q_soft), gn_plate(q_p, q_h.zxy, 2, q_soft));
        if (q_t == 2) q_n = mix(q_n, vec3(gn_sensor(q_px, q_fr, 4.0)), 0.35);
    }
    q_n *= vec3(redAmt, greenAmt, blueAmt) * 0.01;
    float q_mono = dot(q_n, vec3(0.3333)) * 1.25;
    q_n = mix(vec3(q_mono), q_n, clamp(chroma * 0.01, 0.0, 1.0));
    // response by zone (on display luma)
    float q_l = clamp(dot(q_s, GX_Y), 0.0, 1.0);
    float q_ws = 1.0 - smoothstep(0.0, 0.45, q_l); float q_wh = smoothstep(0.55, 1.0, q_l);
    float q_wm = max(1.0 - q_ws - q_wh, 0.0);
    float q_resp = (q_ws * shadowsAmt + q_wm * midsAmt + q_wh * highsAmt) * 0.01;
    float q_vis = min(1.0, aurea.layer.z * size);
    q_s += q_n * amount * 0.0006 * q_resp * q_vis * (q_t == 1 ? 0.7 : 1.0);
    vec3 q_o = q_tolin(clamp(q_s, 0.0, 1.0)) + q_x;
    if (int(view + 0.5) == 1) return vec4(vec3(0.5) + q_n * amount * 0.004 * q_resp, 1.0);
    return gx_finish(q_src, q_o, strength * 0.01, gx_mask(uv));
}
"""


def grain_lab():
    p = [E("grainType", "Grain Type", ["Film", "Digital Sensor", "Hybrid"], 0), F("amount", "Amount", 35, 0, 200),
         F("size", "Size", 1, 0.2, 8), F("softness", "Softness", 0.3, 0, 1), F("aspectRatio", "Aspect Ratio", 1, 0.2, 5),
         F("clumping", "Clumping", 0, 0, 1), F("chroma", "Color", 40, 0, 100),
         F("redAmt", "Red Amount", 100, 0, 200), F("greenAmt", "Green Amount", 100, 0, 200),
         F("blueAmt", "Blue Amount", 130, 0, 200),
         F("shadowsAmt", "Shadows Response", 70, 0, 200), F("midsAmt", "Midtones Response", 100, 0, 200),
         F("highsAmt", "Highlights Response", 40, 0, 200),
         B("animated", "Animated", True), vis(F("grainRate", "Grain Rate (fps)", 24, 0.1, 120), "animated", True),
         I("seed", "Random Seed", 0, 0, 9999), E("view", "View", ["Result", "Grain Only"], 0),
         F("strength", "Strength", 100, 0, 100)] + mask_params()
    presets = [{"id": "fine35", "name": "Fine 35mm", "set": {"amount": 22, "size": 0.9, "softness": 0.4}},
               {"id": "std35", "name": "Standard 35mm", "set": {"amount": 35, "size": 1.1}},
               {"id": "coarse35", "name": "Coarse 35mm", "set": {"amount": 55, "size": 1.5, "clumping": 0.3}},
               {"id": "s16", "name": "Super 16", "set": {"amount": 70, "size": 1.9, "clumping": 0.35, "chroma": 55}},
               {"id": "s8", "name": "Super 8", "set": {"amount": 110, "size": 2.8, "clumping": 0.5, "chroma": 70,
                                                        "softness": 0.6}},
               {"id": "sensor-iso", "name": "High ISO Sensor", "set": {"grainType": 1, "amount": 45, "size": 1,
                                                                       "chroma": 80, "shadowsAmt": 160}},
               {"id": "bw-grain", "name": "B&W Grain", "set": {"chroma": 0, "amount": 50, "size": 1.3}},
               {"id": "hybrid", "name": "Hybrid Organic", "set": {"grainType": 2, "amount": 40}}]
    return fx("grain-lab", "GX Grain Lab", "Magic Bullet Renoiser", CAT,
              "Film or sensor grain: real grain plates per channel with size, softness, aspect, clumping and colour, "
              "or structure-free sensor noise; separate response for shadows, midtones and highlights, channel "
              "amounts, temporal rate and seed.",
              p, G().final(GRAIN), textures=T_GRAIN, presets=presets)


# ======================================================================== Denoise
DN_SPATIAL = r"""
// Non-local means: 3x3 patches in a (2R+1)^2 search window on luma, chroma averaged with its own tolerance.
vec3 dn_ycc(vec4 q_p) { vec3 q_c = sqrt(clamp(aurea_unpremultiply(q_p).rgb, 0.0, 4.0));
    float q_y = dot(q_c, GX_Y); return vec3(q_y, q_c.b - q_y, q_c.r - q_y); }
vec3 dn_rgb(vec3 q_y) { float q_r = q_y.z + q_y.x; float q_b = q_y.y + q_y.x;
    float q_g = (q_y.x - 0.2126 * q_r - 0.0722 * q_b) / 0.7152; vec3 q_c = max(vec3(q_r, q_g, q_b), 0.0); return q_c * q_c; }
vec4 aurea_main(vec2 uv) {
    vec4 q_c0 = texture(aurea_source, uv);
    vec2 q_t = aurea_px_to_uv(vec2(1.0));
    int q_R = int(quality + 0.5) + 1;
    float q_h = max(lumaAmt * 0.01 * noiseLevel * 0.06, 1e-4);
    float q_hc = max(chromaAmt * 0.01 * noiseLevel * 0.12, 1e-4);
    vec3 q_acc = vec3(0.0); float q_wl = 0.0; vec2 q_cc = vec2(0.0); float q_wc = 0.0;
    vec3 q_y0 = dn_ycc(q_c0);
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        if (abs(q_i) > q_R || abs(q_j) > q_R) continue;
        vec2 q_o = vec2(float(q_i), float(q_j)) * q_t;
        float q_d = 0.0;
        for (int q_b = -1; q_b <= 1; ++q_b) for (int q_a = -1; q_a <= 1; ++q_a) {
            vec2 q_e = vec2(float(q_a), float(q_b)) * q_t;
            float q_p0 = dn_ycc(texture(aurea_source, uv + q_e)).x;
            float q_p1 = dn_ycc(texture(aurea_source, uv + q_o + q_e)).x;
            q_d += (q_p0 - q_p1) * (q_p0 - q_p1);
        }
        q_d /= 9.0;
        vec3 q_yy = dn_ycc(texture(aurea_source, uv + q_o));
        float q_w = exp(-max(q_d - 2.0 * q_h * q_h * 0.25, 0.0) / (q_h * q_h));
        q_acc.x += q_yy.x * q_w; q_wl += q_w;
        vec2 q_dc = q_yy.yz - q_y0.yz;
        float q_w2 = exp(-dot(q_dc, q_dc) / (q_hc * q_hc) - float(q_i * q_i + q_j * q_j) / 18.0) * (0.3 + 0.7 * q_w);
        q_cc += q_yy.yz * q_w2; q_wc += q_w2;
    }
    vec3 q_out = vec3(q_acc.x / max(q_wl, 1e-5), q_cc / max(q_wc, 1e-5));
    return vec4(dn_rgb(q_out) * q_c0.a, q_c0.a);
}
"""
DN_FINAL = mask_glsl() + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_d = texture(dn, uv);
    // detail recovery: add back a share of what was removed
    vec4 q_r = mix(q_d, q_src, detail * 0.01);
    // temporal recursion with motion rejection (history = previous result)
#ifdef AUREA_HISTORY
    if (temporal > 0.0) {
        vec4 q_hst = texture(aurea_history, uv);
        vec3 q_a = sqrt(clamp(aurea_unpremultiply(q_r).rgb, 0.0, 4.0));
        vec3 q_b = sqrt(clamp(aurea_unpremultiply(q_hst).rgb, 0.0, 4.0));
        float q_diff = length(q_a - q_b);
        float q_k = clamp(temporal * 0.01, 0.0, 0.95) * (1.0 - smoothstep(motionThr * 0.02, motionThr * 0.06 + 1e-3, q_diff));
        if (aurea.time.y < 0.5 || q_hst.a <= 0.0) q_k = 0.0;
        q_r = mix(q_r, q_hst, q_k);
    }
#endif
    // sharpen: unsharp mask from the 3x3 neighbourhood of the denoised image
    if (sharpenAmt > 0.0) {
        vec2 q_t = aurea_px_to_uv(vec2(max(sharpenRadius, 0.5)));
        vec4 q_b = (texture(dn, uv + vec2(q_t.x, 0.0)) + texture(dn, uv - vec2(q_t.x, 0.0)) + texture(dn, uv + vec2(0.0, q_t.y))
                  + texture(dn, uv - vec2(0.0, q_t.y))) * 0.25;
        vec4 q_dd = q_d - q_b;
        q_r += q_dd / (1.0 + abs(q_dd) * 6.0) * sharpenAmt * 0.02;
    }
    int q_v = int(view + 0.5);
    if (q_v == 1) return vec4(vec3(0.5) + (q_src.rgb - q_d.rgb) * 4.0, 1.0);
    if (q_v == 2) return q_src;
    float q_m = gx_mask(uv) * strength * 0.01;
    return mix(q_src, max(q_r, 0.0), q_m);
}
"""


def denoise():
    g = G()
    g.add(DN_SPATIAL, "dn", 1.0)
    passes = g.final(DN_FINAL, ["dn"])
    p = [F("noiseLevel", "Noise Level", 1, 0.1, 5), F("lumaAmt", "Luma Reduction", 60, 0, 100),
         F("chromaAmt", "Chroma Reduction", 80, 0, 100), F("detail", "Detail Recovery", 10, 0, 100),
         E("quality", "Quality", ["Fast", "Balanced", "Best"], 1),
         F("temporal", "Temporal Reduction", 50, 0, 95), F("motionThr", "Motion Sensitivity", 1, 0.1, 5),
         F("sharpenAmt", "Sharpen", 0, 0, 100), F("sharpenRadius", "Sharpen Radius", 1, 0.5, 4),
         E("view", "View", ["Result", "Removed Noise", "Source"], 0), F("strength", "Strength", 100, 0, 100)] + mask_params()
    presets = [{"id": "light", "name": "Light", "set": {"lumaAmt": 35, "chromaAmt": 60, "temporal": 30}},
               {"id": "heavy", "name": "Low Light Heavy", "set": {"noiseLevel": 2.2, "lumaAmt": 85, "chromaAmt": 95,
                                                                  "temporal": 70, "quality": 2}},
               {"id": "chroma-only", "name": "Chroma Only", "set": {"lumaAmt": 0, "chromaAmt": 100}},
               {"id": "static-shot", "name": "Locked-Off Shot", "set": {"temporal": 90, "motionThr": 0.6}}]
    return fx("denoise", "GX Denoise", "Magic Bullet Denoiser", CAT,
              "Noise reduction: non-local means on luma with a quality-dependent search window, separate chroma "
              "reduction, recursive temporal reduction from the frame history with motion rejection, detail "
              "recovery and edge-safe sharpening.",
              p, passes, uses=["history"], presets=presets)


EFFECTS = [color_pro(), looks_lab(), mojo(), cosmo(), film_stock(), grain_lab(), denoise()]
