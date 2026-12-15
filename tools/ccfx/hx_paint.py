"""HX colour and filter nodes (independent counterparts of Boris FX Silhouette image nodes).

  HX Color Correct   master / shadows / midtones / highlights ranges, each with saturation, contrast, gamma, gain,
                     offset and a tint wheel; adjustable range boundaries; temperature and tint; range view.
  HX Levels          input black / white, gamma, output black / white for master and each channel; clip.
  HX Curves          master, red, green, blue and luma curves on display values with luma-preserving option.
  HX Hue Correct     eight hue vectors (hue shift, saturation, lightness) with global saturation / vibrance.
  HX Defocus         lens defocus with a true hexagon (or 12-sided round) bokeh kernel, rotation, aspect, highlight
                     boost (threshold, gain, saturation) and a gaussian mode.
  HX Z Defocus       depth-driven defocus from a depth layer: focal plane, depth of field range, near / far amounts,
                     maximum radius, depth inversion and focus view.
  HX Grain           film / sensor grain with per-channel size and amount, response by luminance, softness and
                     animation.
  HX Glow            multi-scale glow with threshold, size, long tail, tint and chromatic spread.
  HX Sharpen         unsharp mask with radius, amount, threshold and luminance-only option.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, CV, vis, visall
from qlib import gauss_hv, hex_bokeh, blur_pyramid, bloom_stack
from gx_common import G, GL, fx, T_GRAIN, vectors_params, vectors_call

K = "aurea.layer.x / 1920.0"
CAT = "Color"

# ======================================================================== Color Correct
RANGES = [("m", "Master"), ("s", "Shadows"), ("mi", "Midtones"), ("h", "Highlights")]


def cc_range_params():
    ps = []
    for k, n in RANGES:
        ps += [F(f"{k}Sat", f"{n} Saturation", 1, 0, 4), F(f"{k}Con", f"{n} Contrast", 1, 0, 4),
               F(f"{k}Gam", f"{n} Gamma", 1, 0.1, 4), F(f"{k}Gain", f"{n} Gain", 1, 0, 8),
               F(f"{k}Off", f"{n} Offset", 0, -1, 1), C(f"{k}Tint", f"{n} Tint", "#FFFFFF"),
               F(f"{k}TintAmt", f"{n} Tint Amount", 0, 0, 1)]
    return ps


def cc_range_glsl():
    out = []
    for k, _ in RANGES:
        out.append(f"vec3 hc_{k}(vec3 q_c) {{ return hc_op(q_c, {k}Sat, {k}Con, {k}Gam, {k}Gain, {k}Off, {k}Tint.rgb, {k}TintAmt); }}")
    return "\n".join(out)


CCOR = r"""
vec3 hc_op(vec3 q_c, float q_sat, float q_con, float q_gam, float q_gain, float q_off, vec3 q_tint, float q_ta) {
    vec3 q_tn = q_tint / max(dot(q_tint, vec3(0.2126, 0.7152, 0.0722)), 1e-3);
    q_c *= q_gain * mix(vec3(1.0), q_tn, q_ta);
    q_c += q_off * 0.5;
    if (abs(q_con - 1.0) > 1e-4) { vec3 q_lg = gx_log(max(q_c, vec3(0.0))); q_c = gx_lin((q_lg - GX_PIV) * q_con + GX_PIV) + min(q_c, 0.0); }
    q_c = sign(q_c) * pow(abs(q_c) / 1.0, vec3(1.0 / max(q_gam, 0.05)));
    return gx_sat(q_c, q_sat);
}
RANGEFN
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_c = gx_wb(q_u.rgb, temperature * 0.01, tintWB * 0.01);
    q_c *= exp2(exposure);
    q_c = hc_m(q_c);
    float q_y = dot(q_tosrgb(clamp(q_c, 0.0, 1.0)), vec3(0.2126, 0.7152, 0.0722));
    float q_ws = 1.0 - smoothstep(shadowEnd * 0.01 - rangeSoft * 0.01, shadowEnd * 0.01 + rangeSoft * 0.01, q_y);
    float q_wh = smoothstep(hiStart * 0.01 - rangeSoft * 0.01, hiStart * 0.01 + rangeSoft * 0.01, q_y);
    float q_wm = max(1.0 - q_ws - q_wh, 0.0);
    float q_sum = max(q_ws + q_wm + q_wh, 1e-4);
    if (int(view + 0.5) == 1) return vec4(vec3(q_ws, q_wm, q_wh) / q_sum * q_s.a, q_s.a);
    vec3 q_r = (hc_s(q_c) * q_ws + hc_mi(q_c) * q_wm + hc_h(q_c) * q_wh) / q_sum;
    q_r = mix(q_u.rgb, q_r, mixAmt * 0.01);
    if (clipOut > 0.5) q_r = clamp(q_r, 0.0, 1.0);
    return vec4(q_r * q_s.a, q_s.a);
}
"""


def color_correct():
    p = ([F("exposure", "Exposure (stops)", 0, -8, 8), F("temperature", "Temperature", 0, -100, 100),
          F("tintWB", "Tint", 0, -100, 100)] + cc_range_params() +
         [F("shadowEnd", "Shadows Range End", 33, 0, 100), F("hiStart", "Highlights Range Start", 66, 0, 100),
          F("rangeSoft", "Range Softness", 15, 0.5, 50), F("mixAmt", "Mix", 100, 0, 100),
          B("clipOut", "Clip Output", False), E("view", "View", ["Result", "Ranges (R=S, G=M, B=H)"], 0)])
    presets = [{"id": "warm", "name": "Warm Look", "set": {"temperature": 25, "sGain": 0.95, "hTint": "#FFD8A8", "hTintAmt": 0.4}},
               {"id": "teal", "name": "Teal / Orange", "set": {"sTint": "#4AA0B0", "sTintAmt": 0.5, "hTint": "#FFB070", "hTintAmt": 0.4, "mCon": 1.15}},
               {"id": "bleach", "name": "Bleach Bypass", "set": {"mSat": 0.45, "mCon": 1.4}},
               {"id": "night", "name": "Day for Night", "set": {"exposure": -2, "temperature": -60, "mSat": 0.5, "hTint": "#90B0FF", "hTintAmt": 0.6}},
               {"id": "lift", "name": "Lifted Blacks", "set": {"sOff": 0.06, "mCon": 0.85}}]
    return fx("color-correct", "HX Color Correct", "Color Correct", CAT,
              "Primary and range-based colour correction in linear light: exposure, temperature and tint, then master, "
              "shadows, midtones and highlights ranges, each with saturation, log contrast, gamma, gain, offset and "
              "tint, blended by soft adjustable range boundaries with a range view.",
              p, G().final(CCOR.replace("RANGEFN", cc_range_glsl())), presets=presets)


# ======================================================================== Levels
LEV = r"""
float hl_lev(float q_v, float q_ib, float q_iw, float q_g, float q_ob, float q_ow) {
    float q_t = (q_v - q_ib) / max(q_iw - q_ib, 1e-4);
    q_t = sign(q_t) * pow(abs(q_t), 1.0 / max(q_g, 0.01));
    return mix(q_ob, q_ow, q_t);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_e = encode > 0.5 ? q_tosrgb(max(q_u.rgb, 0.0)) : q_u.rgb;
    vec3 q_r;
    for (int q_i = 0; q_i < 3; ++q_i) {
        float q_v = hl_lev(q_e[q_i], inBlack * 0.01, inWhite * 0.01, gammaM, outBlack * 0.01, outWhite * 0.01);
        if (q_i == 0) q_v = hl_lev(q_v, rInBlack * 0.01, rInWhite * 0.01, rGamma, rOutBlack * 0.01, rOutWhite * 0.01);
        if (q_i == 1) q_v = hl_lev(q_v, gInBlack * 0.01, gInWhite * 0.01, gGamma, gOutBlack * 0.01, gOutWhite * 0.01);
        if (q_i == 2) q_v = hl_lev(q_v, bInBlack * 0.01, bInWhite * 0.01, bGamma, bOutBlack * 0.01, bOutWhite * 0.01);
        q_r[q_i] = q_v;
    }
    if (clipBlack > 0.5) q_r = max(q_r, 0.0);
    if (clipWhite > 0.5) q_r = min(q_r, 1.0);
    if (encode > 0.5) q_r = q_tolin(clamp(q_r, 0.0, 1.0)) + max(q_r - 1.0, 0.0);
    float q_a = q_u.a;
    if (alphaToo > 0.5) q_a = clamp(hl_lev(q_a, aInBlack * 0.01, aInWhite * 0.01, aGamma, aOutBlack * 0.01, aOutWhite * 0.01), 0.0, 1.0);
    return vec4(q_r * q_a, q_a);
}
"""


def lev_params(k, n):
    return [F(f"{k}InBlack", f"{n} Input Black", 0, -50, 100), F(f"{k}InWhite", f"{n} Input White", 100, 0, 400),
            F(f"{k}Gamma", f"{n} Gamma", 1, 0.1, 10), F(f"{k}OutBlack", f"{n} Output Black", 0, -50, 100),
            F(f"{k}OutWhite", f"{n} Output White", 100, 0, 400)]


def levels():
    p = ([F("inBlack", "Input Black", 0, -50, 100), F("inWhite", "Input White", 100, 0, 400), F("gammaM", "Gamma", 1, 0.1, 10),
          F("outBlack", "Output Black", 0, -50, 100), F("outWhite", "Output White", 100, 0, 400)]
         + lev_params("r", "Red") + lev_params("g", "Green") + lev_params("b", "Blue")
         + [B("alphaToo", "Adjust Alpha", False)] + visall(lev_params("a", "Alpha"), "alphaToo", True)
         + [B("encode", "Work on Display Values", True), B("clipBlack", "Clip Black", False), B("clipWhite", "Clip White", False)])
    return fx("levels", "HX Levels", "Levels", CAT,
              "Input / output levels and gamma for the master and each of red, green, blue and alpha, on display or "
              "linear values, with ranges beyond 0-100 for float images and optional clipping.", p, G().final(LEV))


# ======================================================================== Curves
CURV = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_e = q_tosrgb(clamp(q_u.rgb, 0.0, 1.0)); vec3 q_x = max(q_u.rgb - 1.0, 0.0);
    vec3 q_m = vec3(masterCurve(q_e.r), masterCurve(q_e.g), masterCurve(q_e.b));
    if (preserveLuma > 0.5) {
        float q_y0 = dot(q_e, vec3(0.2126, 0.7152, 0.0722));
        float q_y1 = masterCurve(q_y0);
        q_m = q_e * (q_y1 / max(q_y0, 1e-4));
    }
    vec3 q_c = vec3(redCurve(q_m.r), greenCurve(q_m.g), blueCurve(q_m.b));
    float q_y = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    float q_ly = lumaCurve(clamp(q_y, 0.0, 1.0));
    q_c = q_c + (q_ly - q_y);
    q_c = mix(q_e, q_c, mixAmt * 0.01);
    return vec4((q_tolin(clamp(q_c, 0.0, 1.0)) + q_x) * q_u.a, q_u.a);
}
"""


def curves():
    p = [CV("masterCurve", "Master (RGB)"), CV("redCurve", "Red"), CV("greenCurve", "Green"), CV("blueCurve", "Blue"),
         CV("lumaCurve", "Luminance"), B("preserveLuma", "Master Preserves Hue", False), F("mixAmt", "Mix", 100, 0, 100)]
    return fx("curves", "HX Curves", "Curves", CAT,
              "Master, red, green, blue and luminance curves on display values (HDR values above 1 are carried "
              "through), with a hue-preserving master option and mix.", p, G().final(CURV))


# ======================================================================== Hue Correct
HUEC = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_c = VCALL;
    q_c = gx_vib(q_c, vibrance * 0.01);
    q_c = gx_sat(q_c, satAll * 0.01);
    q_c = gx_hrot(q_c, hueAll / 6.2831853);  // angle arrives in radians
    return vec4(mix(q_u.rgb, q_c, mixAmt * 0.01) * q_u.a, q_u.a);
}
"""


def hue_correct():
    p = ([A("hueAll", "Global Hue Shift", 0, -180, 180), F("satAll", "Global Saturation", 100, 0, 400),
          F("vibrance", "Vibrance", 0, -100, 100)] + vectors_params() + [F("mixAmt", "Mix", 100, 0, 100)])
    presets = [{"id": "foliage", "name": "Lush Foliage", "set": {"vgrnS": 0.35, "vyelH": 8, "vgrnL": -0.1}},
               {"id": "sky", "name": "Deep Sky", "set": {"vbluS": 0.4, "vbluL": -0.2, "vaquH": 10}},
               {"id": "skin", "name": "Skin Smooth", "set": {"voraS": -0.15, "vredH": 6}},
               {"id": "mono", "name": "Selective Red", "set": {"satAll": 0, "vredS": 1, "voraS": 0.6}}]
    return fx("hue-correct", "HX Hue Correct", "Hue Correct", CAT,
              "Secondary colour correction across eight hue vectors (red, orange, yellow, green, aqua, blue, purple, "
              "magenta), each with hue shift, saturation and lightness, plus global hue, saturation and vibrance.",
              p, G().final(HUEC.replace("VCALL", vectors_call("q_u.rgb"))), presets=presets)


# ======================================================================== Defocus
DF_PRE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    float q_y = dot(q_u.rgb, vec3(0.2126, 0.7152, 0.0722));
    float q_k = smoothstep(boostThresh * 0.01, boostThresh * 0.01 + 0.15, q_y);
    vec3 q_b = q_u.rgb * (1.0 + q_k * boostGain);
    q_b = mix(vec3(dot(q_b, vec3(0.2126, 0.7152, 0.0722))), q_b, mix(1.0, boostSat * 0.01, q_k));
    return vec4(q_b * q_s.a, q_s.a);
}
"""
DF_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    if (amount < 0.3) return q_s;
    vec4 q_b;
    int q_sh = int(shape + 0.5);
    if (q_sh == 2) q_b = q_up(GSV, uv);
    else q_b = df_hex(uv, q_sh == 1);
    return mix(q_s, q_b, mixAmt * 0.01);
}
"""


def defocus():
    g = G()
    g.add(DF_PRE, "dfp", 0.5)
    rad = f"amount * {K}"
    hx_glsl, hx_in = hex_bokeh(g, "df", "dfp", rad, "rotation", active_b="shape > 0.5 && shape < 1.5",
                               aniso="aspectR", scale=0.5)
    gs = gauss_hv(g, "dfg", "dfp", f"amount * 0.5 * {K}", 0.5, active="shape > 1.5", src_scale=0.5)
    passes = g.final(hx_glsl + DF_FINAL.replace("GSV", gs), hx_in + [gs])
    p = [F("amount", "Defocus Radius", 20, 0, 250), E("shape", "Shape", ["Hexagon", "Round", "Gaussian"], 1),
         A("rotation", "Rotation", 0, -180, 180), F("aspectR", "Aspect Ratio", 1, 0.25, 4),
         F("boostThresh", "Highlight Threshold", 75, 0, 100), F("boostGain", "Highlight Boost", 3, 0, 50),
         F("boostSat", "Highlight Saturation", 100, 0, 300), F("mixAmt", "Mix", 100, 0, 100)]
    presets = [{"id": "soft", "name": "Soft Background", "set": {"amount": 10, "boostGain": 1}},
               {"id": "night", "name": "Night Bokeh", "set": {"amount": 60, "boostThresh": 60, "boostGain": 12}},
               {"id": "anam", "name": "Anamorphic Oval", "set": {"amount": 40, "aspectR": 0.5, "boostGain": 6}},
               {"id": "hexa", "name": "Hexagonal Iris", "set": {"shape": 0, "amount": 45, "rotation": 15, "boostGain": 8}}]
    return fx("defocus", "HX Defocus", "Defocus", "Filter",
              "Physically shaped lens defocus: a uniform hexagon kernel built from rhombus line convolutions (or two "
              "rotated hexagons for a round iris, or a gaussian), with rotation, aspect, and highlight boost so "
              "bright points bloom into crisp bokeh discs.", p, passes, presets=presets)


# ======================================================================== Z Defocus
ZD_FINAL = r"""
float zd_depth(vec2 uv) {
    if (!depthLayer_connected) return aurea_layer_uv(uv).y;
    vec4 q_d = texture(depthLayer, aurea_layer_uv(uv));
    float q_v = dot(aurea_unpremultiply(q_d).rgb, vec3(0.2126, 0.7152, 0.0722));
    q_v = q_tosrgb(vec3(q_v)).x;
    return invertDepth > 0.5 ? 1.0 - q_v : q_v;
}
float zd_rad(float q_z) {
    float q_d = q_z - focalPlane * 0.01;
    float q_r = max(abs(q_d) - dofRange * 0.005, 0.0) / max(transition * 0.01, 1e-3);
    q_r = clamp(q_r, 0.0, 1.0);
    return q_r * (q_d < 0.0 ? nearAmt : farAmt) * 0.01 * maxRadius * aurea.layer.x / 1920.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_z = zd_depth(uv);
    float q_r = zd_rad(q_z);
    // near objects bleed over sharp background: take the max radius of the neighbourhood when nearer
    float q_rn = q_r;
    if (nearBleed > 0.5) {
        for (int q_i = 0; q_i < 8; ++q_i) {
            float q_an = float(q_i) * 0.785398;
            vec2 q_o = aurea_px_to_uv(vec2(cos(q_an), sin(q_an)) * maxRadius * nearAmt * 0.005 * aurea.layer.x / 1920.0);
            float q_z2 = zd_depth(uv + q_o);
            if (q_z2 < q_z) q_rn = max(q_rn, zd_rad(q_z2) * 0.8);
        }
    }
    int q_v = int(view + 0.5);
    if (q_v == 1) {   // focus map: green = in focus, red = near blur, blue = far blur
        float q_f = clamp(q_rn / max(maxRadius * aurea.layer.x / 1920.0, 1e-3), 0.0, 1.0);
        vec3 q_far = q_z < focalPlane * 0.01 ? vec3(1.0, 0.15, 0.1) : vec3(0.15, 0.35, 1.0);
        return vec4(mix(vec3(0.15, 0.9, 0.25), q_far, smoothstep(0.0, 0.25, q_f)) * (0.35 + 0.65 * max(q_f, 0.5)), 1.0);
    }
    if (q_v == 2) return vec4(vec3(q_z), 1.0);
    vec4 q_b = zd_var(uv, q_rn * 0.5);
    float q_k = clamp(q_rn * 0.5, 0.0, 1.0);
    return mix(q_s, q_b, smoothstep(0.0, 1.0, q_k * 4.0));
}
"""


def z_defocus():
    g = G()
    gl, ins = blur_pyramid(g, "zd", "aurea_source", 1.0, 7)
    passes = g.final(gl + ZD_FINAL, ins)
    p = [LI("depthLayer", "Depth Layer"), B("invertDepth", "Invert Depth (white = near)", False),
         F("focalPlane", "Focal Plane", 50, 0, 100), F("dofRange", "Depth of Field", 10, 0, 100),
         F("transition", "Focus Transition", 30, 1, 100), F("maxRadius", "Maximum Radius", 40, 0, 250),
         F("nearAmt", "Near Amount", 100, 0, 200), F("farAmt", "Far Amount", 100, 0, 200),
         B("nearBleed", "Near Edge Bleed", True), E("view", "View", ["Result", "Focus Map", "Depth"], 0)]
    return fx("z-defocus", "HX Z Defocus", "Z Defocus", "Filter",
              "Depth-driven defocus: a depth layer (or a vertical ramp when none is connected) sets the blur per "
              "pixel from a focal plane, depth of field and transition, with separate near and far amounts, near "
              "edge bleed over the sharp background and focus-map / depth views.", p, passes)


# ======================================================================== Grain
GRN = r"""
float hg_plate(vec2 q_p, vec2 q_off, int q_ch, float q_sz, float q_soft) {
    vec2 q_tu = (q_p / max(q_sz, 0.25) + q_off * 1024.0) / 1024.0;
    float q_g = textureLod(grainTex, q_tu, 0.0)[q_ch];
    if (q_soft > 0.001) {
        float q_o = 0.9 / 1024.0;
        float q_b = 0.25 * (textureLod(grainTex, q_tu + vec2(q_o, 0.0), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(q_o, 0.0), 0.0)[q_ch]
                          + textureLod(grainTex, q_tu + vec2(0.0, q_o), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(0.0, q_o), 0.0)[q_ch]);
        q_g = mix(q_g, 0.5 + (q_b - 0.5) * 1.6, q_soft);
    }
    return (q_g - 0.5) / 0.16;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_e = q_tosrgb(clamp(q_u.rgb, 0.0, 1.0)); vec3 q_x = max(q_u.rgb - 1.0, 0.0);
    float q_fr = animated > 0.5 ? floor(aurea.time.x * max(grainRate, 0.01) + 1e-3) : 0.0;
    vec3 q_h = q_hash3(vec3(q_fr, seed, 17.0));
    vec2 q_px = gx_px(uv) * (1920.0 / max(aurea.layer.x, 1.0));
    float q_soft = softness * 0.01;
    vec3 q_n = vec3(hg_plate(q_px, q_h.xy, 0, sizeAll * redSize, q_soft) * redAmt,
                    hg_plate(q_px, q_h.yz, 1, sizeAll * greenSize, q_soft) * greenAmt,
                    hg_plate(q_px, q_h.zx, 2, sizeAll * blueSize, q_soft) * blueAmt) * 0.01;
    q_n = mix(vec3(dot(q_n, vec3(0.3333))), q_n, colorAmt * 0.01);
    float q_y = dot(q_e, vec3(0.2126, 0.7152, 0.0722));
    float q_resp = mix(shadowResp, highResp, q_y) * 0.01 * mix(1.0, 4.0 * q_y * (1.0 - q_y), midBias * 0.01);
    vec3 q_r = q_e + q_n * intensity * 0.01 * 0.12 * q_resp;
    if (int(outMode + 0.5) == 1) return vec4(vec3(0.5) + q_n * intensity * 0.01 * 0.12, 1.0);
    return vec4((q_tolin(clamp(q_r, 0.0, 1.0)) + q_x) * q_u.a, q_u.a);
}
"""


def grain():
    p = [F("intensity", "Intensity", 100, 0, 500), F("sizeAll", "Grain Size", 1, 0.25, 8),
         F("redSize", "Red Size", 1, 0.25, 4), F("greenSize", "Green Size", 0.9, 0.25, 4), F("blueSize", "Blue Size", 1.3, 0.25, 4),
         F("redAmt", "Red Amount", 90, 0, 300), F("greenAmt", "Green Amount", 75, 0, 300), F("blueAmt", "Blue Amount", 120, 0, 300),
         F("colorAmt", "Color Grain", 60, 0, 100), F("softness", "Softness", 20, 0, 100),
         F("shadowResp", "Shadow Response", 80, 0, 200), F("highResp", "Highlight Response", 40, 0, 200),
         F("midBias", "Midtone Emphasis", 50, 0, 100), B("animated", "Animated", True), F("grainRate", "Rate (per second)", 24, 0.1, 60),
         F("seed", "Seed", 0, 0, 1000), E("outMode", "Output", ["Result", "Grain Only"], 0)]
    presets = [{"id": "s16", "name": "16mm", "set": {"sizeAll": 1.8, "intensity": 160, "colorAmt": 80}},
               {"id": "s35", "name": "35mm Fine", "set": {"sizeAll": 1, "intensity": 70}},
               {"id": "s8", "name": "Super 8", "set": {"sizeAll": 2.6, "intensity": 240, "softness": 50}},
               {"id": "digi", "name": "Sensor Noise", "set": {"sizeAll": 0.6, "colorAmt": 100, "shadowResp": 160, "highResp": 20}}]
    return fx("grain", "HX Grain", "Grain", "Filter",
              "Grain from scanned plate statistics with per-channel size and amount, colour / mono mix, softness, "
              "luminance response for shadows, midtones and highlights, animation rate and seed.",
              p, G().final(GRN), textures=T_GRAIN, presets=presets)


# ======================================================================== Glow
GLW_EX = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    float q_y = dot(q_u.rgb, vec3(0.2126, 0.7152, 0.0722));
    float q_k = smoothstep(threshold * 0.01, threshold * 0.01 + max(softness * 0.01, 0.001), q_y);
    if (int(glowSource + 0.5) == 1) q_k = 1.0;
    vec3 q_c = q_u.rgb * q_k;
    q_c = mix(vec3(dot(q_c, vec3(0.2126, 0.7152, 0.0722))), q_c, glowSat * 0.01);
    q_c *= mix(vec3(1.0), tint.rgb * 2.0, tintAmt * 0.01);
    return vec4(q_c * q_s.a, q_s.a * q_k);
}
"""
GLW_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_g = q_up(glc, uv).rgb * intensity * 0.01;
    if (glowOnly > 0.5) return vec4(q_g, clamp(dot(q_g, vec3(0.3333)), 0.0, 1.0));
    vec3 q_r = int(compMode + 0.5) == 0 ? q_s.rgb + q_g - q_s.rgb * clamp(q_g, 0.0, 1.0) : q_s.rgb + q_g;
    float q_a = max(q_s.a, clamp(dot(q_g, vec3(0.3333)), 0.0, 1.0));
    return vec4(q_r, q_a);
}
"""


def glow():
    g = GL()
    gg, gin = bloom_stack(g, "gw", GLW_EX, aspect="log(max(glowAspect, 0.05)) * 0.5")
    g.add(gg + f"""
vec4 aurea_main(vec2 uv) {{
    float q_R = max(radius, 0.5) * {K}; float q_c = clamp(chroma * 0.01, 0.0, 0.9); float q_t = clamp(tail * 0.01, 0.0, 1.0);
    if (q_c < 0.005) return gw_bloom(uv, q_R, q_t);
    return vec4(gw_bloom(uv, q_R * (1.0 + q_c), q_t).r, gw_bloom(uv, q_R, q_t).g, gw_bloom(uv, q_R * (1.0 - q_c * 0.6), q_t).b, 1.0);
}}""", "glc", 0.5, gin)
    passes = g.final(GLW_FINAL, ["glc"])
    p = [E("glowSource", "Source", ["Threshold", "Whole Image"], 0), F("threshold", "Threshold", 60, 0, 200),
         F("softness", "Threshold Softness", 20, 0, 100), F("radius", "Size", 50, 1, 1000), F("intensity", "Intensity", 100, 0, 1000),
         F("tail", "Falloff Tail", 40, 0, 100), F("glowAspect", "Aspect", 1, 0.05, 20), F("chroma", "Chromatic Spread", 0, 0, 90),
         C("tint", "Tint", "#FFFFFF"), F("tintAmt", "Tint Amount", 0, 0, 100), F("glowSat", "Saturation", 100, 0, 300),
         E("compMode", "Composite", ["Screen", "Add"], 0), B("glowOnly", "Glow Only", False)]
    return fx("glow", "HX Glow", "Glow", "Filter",
              "Energy-conserving multi-scale glow (nine-level pyramid) with threshold and softness, size up to "
              "1000 px, falloff tail, aspect, chromatic spread, tint, saturation and screen / add composite.",
              p, passes)


# ======================================================================== Sharpen
SH_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_b = texture(SHV, uv);
    vec3 q_c = q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0));
    vec3 q_bc = q_tosrgb(clamp(aurea_unpremultiply(q_b).rgb, 0.0, 1.0));
    vec3 q_d = q_c - q_bc;
    if (lumaOnly > 0.5) q_d = vec3(dot(q_d, vec3(0.2126, 0.7152, 0.0722)));
    float q_m = max(abs(q_d.r), max(abs(q_d.g), abs(q_d.b)));
    float q_t = smoothstep(threshold * 0.01, threshold * 0.01 + 0.02, q_m);
    q_d = clamp(q_d * amount * 0.01 * q_t, -haloLimit * 0.01, haloLimit * 0.01);
    vec3 q_r = q_tolin(clamp(q_c + q_d, 0.0, 1.0)) + max(aurea_unpremultiply(q_s).rgb - 1.0, 0.0);
    return vec4(q_r * q_s.a, q_s.a);
}
"""


def sharpen():
    g = G()
    sb = gauss_hv(g, "shb", "aurea_source", f"radius * {K}", 1.0)
    passes = g.final(SH_FINAL.replace("SHV", sb), [sb])
    p = [F("amount", "Amount", 100, 0, 1000), F("radius", "Radius", 1.5, 0.3, 50), F("threshold", "Threshold", 0, 0, 50),
         F("haloLimit", "Halo Limit", 30, 1, 100), B("lumaOnly", "Luminance Only", True)]
    return fx("sharpen", "HX Sharpen", "Sharpen", "Filter",
              "Unsharp-mask sharpening on display values with radius, amount, noise threshold, halo limit and a "
              "luminance-only mode to avoid colour fringes.", p, passes)


EFFECTS = [color_correct(), levels(), curves(), hue_correct(), defocus(), z_defocus(), grain(), glow(), sharpen()]
