"""SX Stylize / Adjust (v3): Sapphire stylize counterparts with the documented control sets.

Control names, defaults, ranges and menus follow the Sapphire AE documentation (interface facts only; maths and
descriptions are independent). Film stock menus use generic stock descriptions instead of manufacturer product
names, because the curves are approximations and not measured stock data.

  Film Effect     negative + print model (per-stock contrast, toe, shoulder, crosstalk, colour balance), printer
                  lights, exposure, halation glow with per-channel widths and soft focus, plate grain with dark /
                  bright / midtone response and per-channel blur, 3:2 grain hold, vignette, field handling.
  Grain           colour and black-and-white plate grain by frequency.
  Digital Damage  eight damage stages driven by blinking, clustered block masks: freeze (from the previous
                  output frame), shift, bright-band noise, pixelate, block noise, invert, flow (datamosh smear).
  Halftone(s)     rotated screens with 3x3 neighbour coverage, sharpness, lighten, per-ink shifts.
  Kaleido Polar   polar repeat with stretch, z distance, inside shift and amount.
  Mosaic, Emboss, Sketch (structure-tensor LIC strokes), Vignette, Tint, Cartoon (Kuwahara + XDoG),
  Bleach Bypass, Distort Chroma (lens-gradient spectral warp).
"""
from lib import F, I, A, PT, C, B, E, LI, vis, visall
from qlib import Graph, gauss_hv, blur_pyramid
from cx_film import T_BN, T_GRAIN, FL, kuwahara, ART_FN, art_edges
from sx_common import LIBS, sp, rgb, mask_params, MASK_FN, opacity_param, fx

T_GB = {**T_GRAIN, **T_BN}


def G():
    return Graph(libs=LIBS)


OUTM = r"""
vec4 st_out(vec4 q_src, vec4 q_fx) {
    vec4 q_r = mix(q_src, q_fx, sx_mask(uv_g));
    int q_o = int(opacityMode + 0.5);
    if (q_o == 0) q_r.a = 1.0;
    else if (q_o == 2) q_r.a = max(q_r.a, clamp(sx_mx(q_r.rgb), 0.0, 1.0));
    return q_r;
}
"""
# Effects without the Opacity menu.
OUTM_NO = r"""
vec4 st_out(vec4 q_src, vec4 q_fx) { return mix(q_src, q_fx, sx_mask(uv_g)); }
"""
UVG = "vec2 uv_g;\n"

# ---------------------------------------------------------------- shared plate grain (prefix sg_)
SG = r"""
float sg_plate(vec2 q_p, float q_sz, vec3 q_h, int q_ch) {
    vec2 q_tu = fl_tuv(grainTex, q_p, max(q_sz, 0.3), q_h.xy * 1024.0, q_h.z * 8.0);
    float q_g = textureLod(grainTex, q_tu, 0.0)[q_ch];
    if (q_sz > 1.4) {
        float q_o = 0.6 / 1024.0;
        q_g = 0.5 * q_g + 0.125 * (textureLod(grainTex, q_tu + vec2(q_o, 0.0), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(q_o, 0.0), 0.0)[q_ch]
                                 + textureLod(grainTex, q_tu + vec2(0.0, q_o), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(0.0, q_o), 0.0)[q_ch]);
    }
    return (q_g - 0.5) / 0.16;
}
float sg_frame(int q_hold) {
    float q_f = floor(aurea.time.y + 1e-3);
    if (q_hold >= 2) q_f = floor((q_f + float(q_hold - 2)) * 0.8);
    return q_f;
}
// Grain in display space: q_s display rgb 0..1, returns the noise to add.
vec3 sg_grain(vec2 q_px, vec3 q_s, float q_fr, float q_amp, vec3 q_ampc, float q_dk, float q_br, vec3 q_mid,
              float q_blur, vec3 q_blc, bool q_mono, float q_seed) {
    vec3 q_h = fl_h(q_fr, 61.0, q_seed * 17.0);
    vec3 q_sz = (1.0 + max(q_blur, 0.0) * 6.0) * max(q_blc, vec3(0.05));
    vec3 q_n = vec3(sg_plate(q_px, q_sz.r, q_h, 0), sg_plate(q_px, q_sz.g, q_h.yzx, 1), sg_plate(q_px, q_sz.b, q_h.zxy, 2));
    if (q_mono) q_n = vec3(dot(q_n, vec3(0.3333)) * 1.3);
    vec3 q_dd = q_s - q_mid;
    vec3 q_rs = exp(-q_dd * q_dd / 0.12) + q_dk * pow(1.0 - clamp(q_s, 0.0, 1.0), vec3(3.0)) + q_br * pow(clamp(q_s, 0.0, 1.0), vec3(3.0));
    vec3 q_vis = min(vec3(1.0), aurea.layer.z * q_sz);
    return q_n * q_amp * q_ampc * 0.045 * q_rs * q_vis;
}
"""


def grain_params(amp=1.0, seed=0.123, mid=True, hold=True):
    ps = [F("grainAmp", "Grain Amp", amp, 0, 10), F("grainAmpR", "Grain Amp Red", 0.9, 0, 10),
          F("grainAmpG", "Grain Amp Green", 1, 0, 10), F("grainAmpB", "Grain Amp Blue", 1.6, 0, 10),
          F("grainDarks", "Grain Amp Darks", 0.2, 0, 2), F("grainBrights", "Grain Amp Brights", 0, 0, 2)]
    if mid:
        ps += [F("midR", "Midtone Pos Red", 0.5, 0, 1), F("midG", "Midtone Pos Green", 0.5, 0, 1),
               F("midB", "Midtone Pos Blue", 0.5, 0, 1)]
    ps += [F("grainBlur", "Grain Blur", 0, 0, 4), F("grainBlurR", "Grain Blur Red", 1, 0, 10),
           F("grainBlurG", "Grain Blur Green", 0.9, 0, 10), F("grainBlurB", "Grain Blur Blue", 1.2, 0, 10),
           B("grainMono", "Grain Mono", False)]
    if hold:
        ps.append(E("grainHold", "Grain Hold", ["Field", "Frame", "3:2 Stutter at 0", "3:2 Stutter at 1",
                                                "3:2 Stutter at 2", "3:2 Stutter at 3", "3:2 Stutter at 4"], 1))
    ps.append(F("grainSeed", "Grain Seed", seed, 0, 100))
    return ps


def grain_call(s="q_s", mid=True, hold=True):
    m = "vec3(midR, midG, midB)" if mid else "vec3(0.5)"
    h = "int(grainHold + 0.5)" if hold else "1"
    return (f"sg_grain(sx_px(uv), {s}, sg_frame({h}), grainAmp, vec3(grainAmpR, grainAmpG, grainAmpB), grainDarks, "
            f"grainBrights, {m}, grainBlur, vec3(grainBlurR, grainBlurG, grainBlurB), grainMono > 0.5, grainSeed)")


# ================================================================ Film Effect
NEG = ["None", "Daylight 50D", "Daylight 250D", "Tungsten 200T", "Tungsten 500T", "Fine Grain 100T", "Vivid 50D",
       "Low Contrast 320T", "Night 800T", "Pan B&W 100", "Pan B&W 250", "Reversal 100D"]
PRINT = ["None", "Standard Print", "High Contrast Print", "Low Contrast Print", "Warm Print", "Reversal Print",
         "Cool Print"]
FILM = FL + MASK_FN + UVG + OUTM_NO + SG + r"""
// negative: x = contrast, y = saturation, z = toe, w = warm(+)/cool(-) balance; bw flag from the index
vec4 fe_neg(int q_i) {
    vec4 q_t[12] = vec4[12](vec4(1.0, 1.0, 0.0, 0.0), vec4(1.12, 1.15, 0.35, 0.02), vec4(1.0, 1.05, 0.4, 0.01),
                            vec4(1.05, 1.0, 0.45, -0.05), vec4(0.95, 0.95, 0.55, -0.06), vec4(1.1, 1.08, 0.3, -0.03),
                            vec4(1.2, 1.35, 0.25, 0.03), vec4(0.8, 0.85, 0.6, -0.02), vec4(0.9, 0.9, 0.7, -0.08),
                            vec4(1.15, 0.0, 0.35, 0.0), vec4(1.05, 0.0, 0.5, 0.0), vec4(1.35, 1.25, 0.15, 0.0));
    return q_t[clamp(q_i, 0, 11)];
}
// print: x = contrast, y = shoulder, z = toe, w = balance
vec4 fe_print(int q_i) {
    vec4 q_t[7] = vec4[7](vec4(1.0, 0.0, 0.0, 0.0), vec4(1.25, 0.6, 0.45, 0.0), vec4(1.5, 0.7, 0.55, 0.0),
                          vec4(1.05, 0.45, 0.3, 0.0), vec4(1.25, 0.6, 0.45, 0.05), vec4(1.6, 0.4, 0.35, 0.0),
                          vec4(1.25, 0.6, 0.45, -0.05));
    return q_t[clamp(q_i, 0, 6)];
}
vec4 fe_field(vec2 uv) {
    int q_f = int(fields + 0.5);
    if (q_f == 0) return fe_src(uv);
    vec2 q_px = sx_px(uv); float q_row = floor(q_px.y * aurea.layer.z);
    float q_dom = fieldDom > 0.5 ? 0.0 : 1.0;
    vec2 q_d = aurea_px_to_uv(vec2(0.0, 1.0 / max(aurea.layer.z, 1e-3)));
    if (q_f == 3) return 0.5 * (fe_src(uv) + fe_src(uv + q_d * (mod(q_row, 2.0) < 0.5 ? 1.0 : -1.0)));
    float q_keep = q_f == 1 ? 1.0 : 0.0;
    if (abs(mod(q_row + q_dom, 2.0) - q_keep) < 0.5) return fe_src(uv);
    return fe_src(uv + q_d * (q_keep > 0.5 ? -1.0 : 1.0) * (q_dom > 0.5 ? 1.0 : -1.0));
}
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_c = fe_field(uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    // input gamma: source code values -> scene linear
    vec3 q_e = pow(max(q_tosrgb(min(q_u.rgb, vec3(1.0))), 0.0), vec3(inGamma)) + max(q_u.rgb - 1.0, 0.0);
    q_e *= exp2(negExp) * scaleCC;
    vec4 q_n = fe_neg(int(negFilm + 0.5));
    bool q_bw = int(negFilm + 0.5) == 9 || int(negFilm + 0.5) == 10;
    float q_l = dot(q_e, FL_Y);
    q_e = max(mix(vec3(q_l), q_e, q_n.y), 0.0) * vec3(1.0 + q_n.w, 1.0, 1.0 - q_n.w);
    // printer lights: 25 = neutral, one point = 1/12 stop
    vec3 q_pl = (vec3(printR, printG, printB) - 25.0) / 12.0;
    q_e *= exp2(printExp - q_pl);
    vec4 q_p = fe_print(int(printFilm + 0.5));
    float q_con = q_n.x * q_p.x;
    vec3 q_d = int(printFilm + 0.5) == 0 && int(negFilm + 0.5) == 0 ? q_tosrgb(min(q_e, vec3(1.0)))
             : fl_curve(q_e, q_con, max(q_n.z, q_p.z), max(q_p.y, 0.35), 0.42);
    q_d *= vec3(1.0 + q_p.w, 1.0, 1.0 - q_p.w);
    // halation glow and soft focus (display space, from the blurred source)
    if (glowBright > 0.0 || glowSoft > 0.0) {
        float q_r = glowWidth * 0.1 * aurea.layer.x;
        vec3 q_wc = max(vec3(glowWR, glowWG, glowWB), vec3(0.05)) * q_r;
        vec3 q_b = vec3(fe_var(uv, q_wc.r).r, fe_var(uv, q_wc.g).g, fe_var(uv, q_wc.b).b);
        vec3 q_bd = q_tosrgb(min(aurea_unpremultiply(vec4(q_b, max(q_c.a, 1e-3))).rgb, vec3(1.0)));
        q_d = mix(q_d, q_bd, clamp(glowSoft, 0.0, 1.0) * 0.7);
        q_d += max(q_bd - 0.55, 0.0) * glowBright * 1.6;
    }
    q_d = q_d * scaleBrights + offsetDarks * 0.03 * (1.0 - clamp(q_d, 0.0, 1.0));
    if (q_bw) q_d = vec3(dot(q_d, FL_Y));
    q_d += """ + grain_call("q_d") + r""";
    // vignette
    if (vigDark > 0.0) {
        vec2 q_v = (aurea_layer_uv(uv) - 0.5) * vec2(1.0, aurea.layer.y / max(aurea.layer.x, 1.0) / max(vigRel, 0.1));
        float q_rr = length(q_v * 2.0);
        q_d *= 1.0 - vigDark * smoothstep(vigRadius * 0.7, vigRadius * 0.7 + max(vigSoft, 0.01), q_rr);
    }
    q_d = pow(max(q_d, 0.0), vec3(2.2 / max(outGamma, 0.1)));
    vec4 q_r = vec4(q_tolin(clamp(q_d, 0.0, 1.0)) * q_c.a, q_c.a);
    return st_out(q_src, q_r);
}
"""


def film_effect():
    g = G()
    glsl, ins = blur_pyramid(g, "fv", "aurea_source", 1.0, levels=6)
    src_fn = """
vec4 fe_src(vec2 uv) { return blurInput > 0.0 ? fv_var(uv, blurInput * 0.05 * aurea.layer.x) : texture(aurea_source, uv); }
vec4 fe_var(vec2 uv, float q_s) { return fv_var(uv, q_s); }
"""
    params = ([E("negFilm", "Neg Film", NEG, 1), E("printFilm", "Print Film", PRINT, 1),
               F("blurInput", "Blur Input", 0, 0, 2), F("scaleCC", "Scale CC", 1, 0, 5),
               F("inGamma", "Input Gamma", 2.2, 0.1, 10), F("outGamma", "Output Gamma", 2.2, 0.1, 10),
               F("negExp", "Neg Exposure", 0, -8, 8), F("printExp", "Print Exposure", 0, -8, 8),
               F("printR", "Print Lights Red", 25, 0, 50), F("printG", "Print Lights Green", 25, 0, 50),
               F("printB", "Print Lights Blue", 25, 0, 50), F("scaleBrights", "Scale Brights", 1, 0, 4),
               F("offsetDarks", "Offset Darks", 0, -8, 2), F("glowBright", "Glow Brightness", 0, 0, 10),
               F("glowSoft", "Glow Soft Focus", 0, 0, 1), F("glowWidth", "Glow Width", 0.224, 0, 4),
               F("glowWR", "Glow Width Red", 1, 0, 10), F("glowWG", "Glow Width Green", 1, 0, 10),
               F("glowWB", "Glow Width Blue", 1, 0, 10)]
              + grain_params()
              + [F("vigDark", "Vignette Darkness", 0, 0, 1), F("vigRadius", "Vignette Radius", 1, 0, 4),
                 F("vigSoft", "Vignette Edge Softness", 0.5, 0, 4), F("vigRel", "Vignette Rel Height", 0.75, 0.1, 4),
                 E("fields", "Fields", ["As Is", "Keep Lower Only", "Keep Upper Only", "Merge Fields"], 0),
                 E("fieldDom", "Field Dominance", ["Lower First", "Upper First"], 0)]
              + mask_params("Mask"))
    presets = [
        {"id": "night-push", "name": "Night Push", "set": {"negFilm": 8, "negExp": 0.7, "grainAmp": 2.2, "glowBright": 0.6}},
        {"id": "vivid-day", "name": "Vivid Daylight", "set": {"negFilm": 6, "printFilm": 2}},
        {"id": "faded", "name": "Faded Print", "set": {"printFilm": 3, "offsetDarks": 1.2, "printB": 28}},
        {"id": "bw", "name": "Pan B&W", "set": {"negFilm": 10, "grainAmp": 1.8, "grainMono": True, "vigDark": 0.35}},
        {"id": "warm-halation", "name": "Warm Halation", "set": {"glowBright": 1.2, "glowWR": 1.6, "glowWB": 0.6,
                                                                  "printR": 22}},
    ]
    return fx("film-effect", "SX Film Effect", "S_FilmEffect", "Stylize",
              "Film negative and print emulation: per-stock contrast, toe, shoulder, saturation and balance for the "
              "negative and the print, input and output gamma, negative and print exposure, printer lights in "
              "points, scale brights and offset darks, halation glow with per-channel width and soft focus, plate "
              "grain with dark / bright / midtone response and per-channel blur and 3:2 hold, vignette, field "
              "handling and a mask input.",
              params, passes=g.final(glsl + src_fn + FILM, ins), textures=T_GB, presets=presets,
              notes="Stock menus use generic names; the curves approximate film behaviour and are not measured data.")


# ================================================================ Grain
GRAIN = FL + MASK_FN + UVG + OUTM_NO + SG + r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    float q_fr = floor(aurea.time.y + 1e-3);
    vec3 q_h = fl_h(q_fr, 31.0, seed * 17.0);
    float q_base = aurea.layer.x / (max(colorFreq, 0.1) * 8.0);
    vec3 q_sz = q_base / max(vec3(redFreq, greenFreq, blueFreq), vec3(0.01));
    vec3 q_n = vec3(sg_plate(sx_px(uv), q_sz.r, q_h, 0), sg_plate(sx_px(uv), q_sz.g, q_h.yzx, 1), sg_plate(sx_px(uv), q_sz.b, q_h.zxy, 2));
    vec3 q_vis = min(vec3(1.0), aurea.layer.z * q_sz);
    q_s += q_n * colorAmp * colorScale.rgb * 0.35 * q_vis;
    float q_bs = aurea.layer.x / (max(bwFreq, 0.1) * 8.0);
    float q_bw = sg_plate(sx_px(uv), q_bs, fl_h(q_fr, 77.0, seed * 5.0), 1) * min(1.0, aurea.layer.z * q_bs);
    q_s += q_bw * bwAmp * 0.35;
    vec4 q_r = vec4((q_tolin(clamp(q_s, 0.0, 1.0)) + max(q_u.rgb - 1.0, 0.0)) * q_c.a, q_c.a);
    return st_out(q_c, q_r);
}
"""


def grain():
    params = ([C("colorScale", "Color Scale", "#FFFFFF"), F("colorAmp", "Color Amplitude", 0.1, 0, 2),
               F("colorFreq", "Color Frequency", 100, 0.1, 1000), F("redFreq", "Red Freq", 1, 0.01, 10),
               F("greenFreq", "Green Freq", 1, 0.01, 10), F("blueFreq", "Blue Freq", 1, 0.01, 10),
               F("bwAmp", "Bw Amplitude", 0, 0, 2), F("bwFreq", "Bw Frequency", 100, 0.1, 1000),
               F("seed", "Seed", 0.123, 0, 100)] + mask_params("Mask"))
    presets = [{"id": "fine", "name": "Fine Colour", "set": {"colorAmp": 0.06, "colorFreq": 180}},
               {"id": "coarse", "name": "Coarse 16mm", "set": {"colorAmp": 0.16, "colorFreq": 45, "blueFreq": 0.8}},
               {"id": "bw", "name": "B&W Grain", "set": {"colorAmp": 0, "bwAmp": 0.15}}]
    return fx("grain", "SX Grain", "S_Grain", "Stylize",
              "Grain from real 1024 px grain plates: colour grain with an overall frequency, per-channel frequency "
              "ratios and colour scale, plus a separate black-and-white grain layer, new pattern every frame, mask "
              "input.", params, passes=G().final(GRAIN), textures=T_GRAIN, presets=presets)


# ================================================================ Digital Damage
DD = FL + MASK_FN + UVG + OUTM + r"""
float dd_t() { return aurea.time.x * max(timeInt, 0.0); }
// Clustered, blinking component mask for block q_b of component q_k.
float dd_on(vec2 q_b, float q_k, float q_bf, float q_thr, float q_alw) {
    float q_st = floor(dd_t() * max(q_bf, 0.1));
    float q_gate = step(q_hash3(vec3(q_st, q_k, seed * 7.0)).x, mix(0.3, 1.0, clamp(q_alw, 0.0, 1.0)));
    float q_cl = q_noise01(vec3(q_b * 0.21 + q_k * 13.1, q_st * 0.73 + seed * 3.0));
    float q_r = q_hash3(vec3(q_b, q_st + q_k * 31.0 + seed)).x;
    float q_m = step(1.0 - clamp(q_thr, 0.0, 1.0) * 0.8 * min(intensity, 2.0), q_cl) * step(q_r, 0.85);
    q_m = max(q_m, step(q_r, clamp(q_alw, 0.0, 1.0) * 0.08 * intensity));
    return q_m * q_gate * step(0.001, intensity);
}
vec3 dd_lite(vec2 q_b, vec2 q_bs, float q_q) {
    // 8x8-style block compression: DC + first-order planes, quantised
    vec2 q_o = q_b * q_bs;
    vec3 q_a = vec3(0.0); vec3 q_gx = vec3(0.0); vec3 q_gy = vec3(0.0);
    for (int q_y = 0; q_y < 2; ++q_y) for (int q_x = 0; q_x < 2; ++q_x) {
        vec2 q_p = q_o + (vec2(float(q_x), float(q_y)) + 0.5) * q_bs * 0.5;
        vec3 q_c = q_tosrgb(clamp(aurea_unpremultiply(texture(aurea_source, q_clampl(aurea_uv_from_layer(q_p / aurea.layer.xy)))).rgb, 0.0, 1.0));
        q_a += q_c * 0.25; q_gx += q_c * (float(q_x) - 0.5); q_gy += q_c * (float(q_y) - 0.5);
    }
    float q_st = mix(1.0 / 64.0, 1.0 / 5.0, clamp(q_q, 0.0, 1.0));
    return floor(q_a / q_st + 0.5) * q_st;
}
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    float q_W = aurea.layer.x;
    vec2 q_px = sx_px(uv);
    vec2 q_bs = vec2(max(damageSize, 0.001) * max(sizeRelX, 0.001), max(damageSize, 0.001)) * q_W * 0.03;
    vec2 q_b = floor(q_px / q_bs);
    vec2 q_lp = q_px;
    // Shift: rows of blocks slide sideways
    if (shiftOn > 0.5) {
        float q_m = dd_on(vec2(0.0, q_b.y), 1.0, shiftBlink, shiftThr, shiftAlw);
        float q_h = q_hash3(vec3(q_b.y, floor(dd_t() * shiftBlink), 5.0 + seed)).x - 0.5;
        q_lp.x += q_m * q_h * 2.0 * shiftAmt * q_W * 0.5;
    }
    vec2 q_uv = aurea_uv_from_layer(q_lp / aurea.layer.xy);
    vec4 q_c = texture(aurea_source, q_clampl(q_uv));
    vec4 q_hist = texture(aurea_history, uv);
    bool q_hh = q_hist.a > 0.001;
    // Flow: blocks smear along a drifting vector, reading the previous output (datamosh)
    if (flowOn > 0.5) {
        vec2 q_fb = floor(q_px / (q_W / max(flowFreq, 0.1)));
        float q_m = dd_on(q_fb, 2.0, flowBlink, flowThr, flowAlw);
        if (q_m > 0.5 && q_hh) {
            vec3 q_h = q_hash3(vec3(q_fb, floor(dd_t() * flowBlink) + 9.0)) - 0.5;
            vec2 q_v = q_h.xy * flowAmt * flowSpeed * 12.0;
            q_c = mix(q_c, texture(aurea_history, uv - aurea_px_to_uv(q_v)), 0.92);
        }
    }
    // Freeze: blocks hold the previous output, oversaturated and badly quantised
    if (freezeOn > 0.5) {
        float q_m = dd_on(q_b, 3.0, freezeBlink, freezeThr, freezeAlw);
        if (q_m > 0.5) {
            vec3 q_f = q_hh ? q_tosrgb(clamp(aurea_unpremultiply(q_hist).rgb, 0.0, 1.0)) : dd_lite(q_b, q_bs, freezeQual);
            float q_l = dot(q_f, FL_Y);
            q_f = clamp(mix(vec3(q_l), q_f, freezeSat), 0.0, 1.0);
            float q_st = mix(1.0 / 96.0, 1.0 / 6.0, clamp(freezeQual, 0.0, 1.0));
            q_f = floor(q_f / q_st + 0.5) * q_st;
            vec3 q_e = q_hash3(vec3(floor(q_px / 4.0), floor(dd_t() * 30.0)));
            if (q_e.x < freezeErr) q_f = q_e.yzx;
            q_c = vec4(q_tolin(q_f) * max(q_c.a, q_hist.a), max(q_c.a, q_hist.a));
        }
    }
    // Pixelate
    if (pixOn > 0.5) {
        float q_m = dd_on(q_b, 4.0, pixBlink, pixThr, pixAlw);
        if (q_m > 0.5) {
            float q_ps = q_W / max(pixFreq, 1.0);
            vec2 q_cc = (floor(q_lp / q_ps) + 0.5) * q_ps;
            vec4 q_p = texture(aurea_source, q_clampl(aurea_uv_from_layer(q_cc / aurea.layer.xy)));
            vec4 q_pu = aurea_unpremultiply(q_p);
            vec3 q_e = q_tosrgb(clamp(q_pu.rgb, 0.0, 1.0));
            q_e = clamp((q_e - 0.5) * pixOver + 0.5, 0.0, 1.0);
            vec4 q_pn = vec4(q_tolin(q_e) * q_p.a, q_p.a);
            q_c = q_hh ? mix(q_pn, q_hist, clamp(pixHold, 0.0, 1.0) * 0.5) : q_pn;
        }
    }
    // Block noise
    if (blockOn > 0.5) {
        float q_m = dd_on(q_b, 5.0, blockBlink, blockThr, blockAlw);
        if (q_m > 0.5) {
            vec2 q_f = fract(q_px / q_bs);
            float q_ed = smoothstep(0.0, max(blockSoft, 1e-3) * 0.5, min(min(q_f.x, 1.0 - q_f.x), min(q_f.y, 1.0 - q_f.y)));
            vec3 q_h = q_hash3(vec3(q_b, floor(dd_t() * blockBlink) + 4.0));
            vec3 q_nz = q_hash3(vec3(floor(q_px / max(q_bs.y * 0.125, 1.0)), floor(dd_t() * 24.0)));
            vec3 q_col = mix(vec3(q_nz.x), q_h * q_nz.x * 1.6, blockChroma);
            float q_k = clamp(blockInt, 0.0, 1.0) * q_ed;
            vec3 q_cs = q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0));
            q_cs = mix(q_cs, clamp(q_col, 0.0, 1.0), q_k);
            float q_a = mix(q_c.a, 1.0, clamp(blockAlpha, 0.0, 1.0) * q_k);
            q_c = vec4(q_tolin(q_cs) * q_a, q_a);
        }
    }
    // Bright-band noise
    if (brightsOn > 0.5) {
        float q_g = dd_on(vec2(0.0, floor(q_px.y / (q_W / max(brightsFreq * 20.0, 1.0)))), 6.0, brightsBlink, brightsBand, brightsAlw);
        vec3 q_cs = q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0));
        float q_l = dot(q_cs, FL_Y);
        if (q_g > 0.5 && q_l > brightsThr) {
            float q_n = q_hash3(vec3(floor(q_px * vec2(0.5, 1.0)), floor(dd_t() * 30.0))).x;
            q_cs = mix(q_cs, vec3(q_n) * vec3(1.0, 0.9, 1.1), smoothstep(brightsThr, brightsThr + 0.1, q_l) * 0.8 * min(intensity, 1.0));
            q_c = vec4(q_tolin(q_cs) * q_c.a, q_c.a);
        }
    }
    // Invert
    if (invOn > 0.5) {
        float q_ib = q_W / max(invFreq * 4.0, 0.1);
        float q_m = dd_on(floor(q_px / q_ib), 7.0, invBlink, invThr, invAlw);
        if (q_m > 0.5) {
            vec3 q_cs = q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0));
            q_cs = (1.0 - q_cs) * (1.0 - clamp(invDark, 0.0, 1.0));
            q_c = vec4(q_tolin(q_cs) * q_c.a, q_c.a);
        }
    }
    return st_out(q_src, q_c);
}
"""


def comp(pre, word, on=True, extra=(), blink=10, thr=0.3, alw=0.2, thr_label=None):
    ps = [B(f"{pre}On", word, on)]
    body = list(extra) + [F(f"{pre}Thr", thr_label or f"{word} Threshold", thr, 0, 1),
                          F(f"{pre}Blink", f"{word} Blink Freq", blink, 0.1, 60),
                          F(f"{pre}Alw", f"{word} Always", alw, 0, 1)]
    return ps + visall(body, f"{pre}On", True)


def digital_damage():
    params = ([F("intensity", "Intensity", 1, 0, 4), F("timeInt", "Time Intensity", 1, 0, 10),
               F("damageSize", "Damage Size", 1, 0.001, 10), F("sizeRelX", "Damage Size Rel X", 1, 0.001, 10)]
              + comp("freeze", "Freeze", extra=[F("freezeSat", "Freeze Saturation", 2.5, 0, 8),
                                                F("freezeQual", "Freeze Quality", 0.1, 0, 1),
                                                F("freezeErr", "Freeze Errs", 0.05, 0, 1)],
                     blink=15, thr=0.09, alw=0.3)
              + comp("shift", "Shift", extra=[F("shiftAmt", "Shift Amount", 0.1, 0, 2)], thr=0.3, alw=0.3)
              + comp("brights", "Brights Noise", extra=[F("brightsBand", "Brights Band Threshold", 0.4, 0, 1),
                                                        F("brightsFreq", "Brights Band Freq", 6, 0.1, 100)],
                     thr=0.6, alw=0.23, thr_label="Brights Threshold")
              + comp("pix", "Pixelate", extra=[F("pixFreq", "Pixelate Frequency", 40, 1, 400),
                                               F("pixHold", "Pixelate Hold", 0.95, 0, 1)],
                     thr=0.1, alw=0.15)
              + [vis(F("pixOver", "Pixelate Overdrive", 1.6, 0, 8), "pixOn", True)]
              + comp("block", "Block Noise", extra=[F("blockInt", "Blocks Intensity", 1, 0, 4)],
                     thr=0.4, alw=0.15, thr_label="Blocks Threshold")
              + visall([F("blockSoft", "Blocks Softness", 0.2, 0, 2), F("blockChroma", "Blocks Chroma", 0.95, 0, 1),
                        F("blockAlpha", "Blocks Affect Alpha", 0, 0, 1)], "blockOn", True)
              + comp("inv", "Invert", extra=[F("invDark", "Invert Darken", 0.4, 0, 1)], thr=0.35, alw=0.21)
              + [vis(F("invFreq", "Invert Pattern Freq", 2, 0.1, 50), "invOn", True)]
              + comp("flow", "Flow", extra=[F("flowFreq", "Flow Block Freq", 4, 0.1, 100),
                                            F("flowAmt", "Flow Damage Amount", 1, 0, 10)], blink=8, thr=0.6, alw=0.2)
              + [vis(F("flowSpeed", "Flow Speed", 1, 0, 10), "flowOn", True),
                 F("seed", "Seed", 1.23, 0, 100), opacity_param()] + mask_params("Mask"))
    # fix the labels of the blink/always controls to the documented names for Block Noise
    for p in params:
        if p["id"] == "blockBlink":
            p["label"] = "Blocks Blink Freq"
        if p["id"] == "blockAlw":
            p["label"] = "Blocks Always"
        if p["id"] == "brightsBlink":
            p["label"] = "Brights Blink Freq"
        if p["id"] == "brightsAlw":
            p["label"] = "Brights Always"
    presets = [
        {"id": "codec-crash", "name": "Codec Crash", "set": {"intensity": 1.8, "freezeAlw": 0.6, "flowAlw": 0.5}},
        {"id": "light", "name": "Light Glitch", "set": {"intensity": 0.5}},
        {"id": "mosh", "name": "Datamosh", "set": {"flowAlw": 0.9, "flowAmt": 3, "freezeOn": False, "blockOn": False}},
        {"id": "pixel-storm", "name": "Pixel Storm", "set": {"pixAlw": 0.8, "pixFreq": 24, "shiftAlw": 0.6}},
    ]
    return fx("digital-damage", "SX Digital Damage", "S_DigitalDamage", "Stylize",
              "Broken digital video: eight independently switchable stages on clustered, blinking block masks - "
              "Freeze (blocks hold the previous output frame, oversaturated and badly quantised, with errors), "
              "Shift (rows slide), Brights Noise (noisy bands in highlights), Pixelate (with overdrive and hold), "
              "Block Noise (coloured noise blocks with soft edges and chroma), Invert and Flow (datamosh smear along "
              "drifting vectors). Each stage has threshold, blink frequency and an always-on share.",
              params, frag=DD, uses=["history"], margin=0, presets=presets)


# ================================================================ Halftone / Halftone Color
HT = MASK_FN + UVG + OUTM + r"""
// Coverage of the screen of channel value q_v around layer px q_px: 3x3 neighbour cells so big dots merge.
float ht_cov(vec2 q_px, float q_ang, vec2 q_sh, int q_ch, bool q_white) {
    float q_W = aurea.layer.x;
    float q_cell = q_W / max(dotsFreq, 1.0);
    vec2 q_r = fl_rot(q_px, -q_ang) / q_cell - q_sh;
    vec2 q_ci = floor(q_r);
    float q_aa = sx_fp() / q_cell * (1.0 + 6.0 / max(dotsSharp, 0.05));
    float q_best = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_c = q_ci + vec2(float(q_x), float(q_y)) + 0.5;
        vec2 q_cp = fl_rot((q_c + q_sh) * q_cell, q_ang);
        vec4 q_s = ht_src(aurea_uv_from_layer(q_cp / aurea.layer.xy));
        vec3 q_e = q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0));
        float q_v = q_ch < 0 ? dot(q_e, FL_Y) : ht_ink(q_e, q_ch);
        if (q_white) q_v = 1.0 - q_v;
        q_v = clamp(q_v - dotsLighten * 0.5, 0.0, 1.0);
        // area-true radius (dot area = value), elliptical by Dots Rel Width
        float q_rad = sqrt(q_v / 3.14159265) * 1.02;
        vec2 q_d = (q_r - q_c) / vec2(max(dotsRelW, 0.01), 1.0);
        float q_dd = length(q_d) - q_rad;
        q_best = max(q_best, clamp(0.5 - q_dd / max(q_aa, 1e-4), 0.0, 1.0));
    }
    return q_best;
}
"""


def halftone(color):
    g = G()
    sm = gauss_hv(g, "hs", "aurea_source", "smoothSrc * 0.05 * aurea.layer.x", 1.0)
    src = f"vec4 ht_src(vec2 q_uv) {{ return smoothSrc > 0.0 ? texture({sm}, q_uv) : texture(aurea_source, q_uv); }}\n"
    if color:
        ink = r"""
float ht_ink(vec3 q_e, int q_ch) {
    float q_l = dot(q_e, FL_Y); q_e = clamp(mix(vec3(q_l), q_e, saturation), 0.0, 1.0);
    return int(dotsColor + 0.5) == 0 ? 1.0 - q_e[q_ch] : q_e[q_ch];
}
"""
        main = r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_px = sx_px(uv);
    float q_a = radians(dotsAngle);
    bool q_cmy = int(dotsColor + 0.5) == 0;
    vec3 q_k = vec3(ht_cov(q_px, q_a + 0.2617994, dotsShift + shiftRed, 0, false),
                    ht_cov(q_px, q_a + 1.3089969, dotsShift + shiftGreen, 1, false),
                    ht_cov(q_px, q_a, dotsShift + shiftBlue, 2, false));
    vec3 q_rgb = q_cmy ? 1.0 - q_k : q_k;
    vec4 q_r = vec4(q_tolin(q_rgb) * q_src.a, q_src.a);
    return st_out(q_src, q_r);
}
"""
        params = ([E("dotsColor", "Dots Color", ["CMY", "RGB"], 0)] + common_ht()
                  + [F("saturation", "Saturation", 1, -2, 10),
                     {"id": "dotsShift", "type": "point", "label": "Dots Shift", "default": [0, 0]},
                     {"id": "shiftRed", "type": "point", "label": "Shift Red", "default": [0, 0.5]},
                     {"id": "shiftGreen", "type": "point", "label": "Shift Green", "default": [0, 0]},
                     {"id": "shiftBlue", "type": "point", "label": "Shift Blue", "default": [0, -0.5]},
                     opacity_param()] + mask_params("Mask"))
        presets = [{"id": "comic", "name": "Comic Print", "set": {"dotsFreq": 70, "saturation": 1.5}},
                   {"id": "coarse", "name": "Coarse Poster", "set": {"dotsFreq": 25}},
                   {"id": "rgb", "name": "RGB Screen", "set": {"dotsColor": 1}}]
        return fx("halftone-color", "SX Halftone Color", "S_HalftoneColor", "Stylize",
                  "Colour halftone: three rotated screens (CMY subtractive or RGB additive) with area-true dots, "
                  "3x3 neighbour coverage so dark areas merge smoothly, sharpness, lighten, elliptical dots, source "
                  "smoothing, saturation and per-ink screen shifts for misregistration.",
                  params, passes=g.final(FL + src + ink + HT + main, [sm]), presets=presets)
    ink = "float ht_ink(vec3 q_e, int q_ch) { return dot(q_e, FL_Y); }\n"
    main = r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    bool q_wd = int(dots + 0.5) == 1;
    float q_k = ht_cov(sx_px(uv), radians(dotsAngle), dotsShift, -1, !q_wd);
    // Black dots: ink is the darkness; White dots: dots are the brightness
    vec3 q_rgb = q_wd ? mix(color0.rgb, color1.rgb, q_k) : mix(color1.rgb, color0.rgb, q_k);
    vec4 q_r = vec4(q_rgb * q_src.a, q_src.a);
    return st_out(q_src, q_r);
}
"""
    params = ([E("dots", "Dots", ["Black", "White"], 0)] + common_ht()
              + [C("color1", "Color1", "#FFFFFF"), C("color0", "Color0", "#000000"),
                 {"id": "dotsShift", "type": "point", "label": "Dots Shift", "default": [0, 0]},
                 opacity_param()] + mask_params("Mask"))
    presets = [{"id": "newsprint", "name": "Newsprint", "set": {"color1": "#EFE8D8", "color0": "#1E1C1A", "dotsFreq": 80}},
               {"id": "pop", "name": "Pop Dots", "set": {"color1": "#FFE14A", "color0": "#D01A5A", "dotsFreq": 30}},
               {"id": "lines", "name": "Line Screen", "set": {"dotsRelW": 8, "dotsFreq": 60}}]
    return fx("halftone", "SX Halftone", "S_Halftone", "Stylize",
              "Single-ink halftone: a rotated screen of area-true dots with 3x3 neighbour coverage, black or white "
              "dots, two colours, sharpness, lighten, elliptical or line dots (Dots Rel Width), screen shift and "
              "source smoothing.", params, passes=g.final(FL + src + ink + HT + main, [sm]), presets=presets)


def common_ht():
    return [F("dotsFreq", "Dots Frequency", 50, 1, 500), F("dotsAngle", "Dots Angle", 30, -360, 360),
            F("dotsRelW", "Dots Rel Width", 1, 0.01, 20), F("dotsSharp", "Dots Sharpness", 4, 0, 40),
            F("dotsLighten", "Dots Lighten", 0, -2, 2), F("smoothSrc", "Smooth Source", 0, 0, 2)]


# ================================================================ Kaleido (Polar)
KALEIDO = FL + MASK_FN + UVG + OUTM + r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    float q_W = aurea.layer.x;
    vec2 q_c = sx_px(center);
    vec2 q_p = (sx_px(uv) - q_c) / q_W / max(zDist, 0.001);
    q_p = fl_rot(q_p, kRotate) / max(stretch, vec2(0.1));
    float q_r = length(q_p); float q_a = atan(q_p.y, q_p.x);
    float q_n = max(angleRepeats, 0.01);
    float q_seg = 6.2831853 / q_n;
    float q_f = mod(q_a + q_seg * 0.5, q_seg) - q_seg * 0.5;
    // mirror every other segment so edges meet without seams
    if (mod(floor((q_a + q_seg * 0.5) / q_seg), 2.0) > 0.5) q_f = -q_f;
    float q_af = mix(q_a, q_f, clamp(kAmount, 0.0, 1.0));
    vec2 q_k = vec2(cos(q_af), sin(q_af)) * q_r;
    q_k.y += insideShiftY * 0.2 * smoothstep(0.5, 0.0, q_r);
    q_k = fl_rot(q_k * max(stretch, vec2(0.1)), -kRotate) * max(zDist, 0.001) * q_W + q_c;
    vec2 q_l = q_k / aurea.layer.xy;
    q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    vec2 q_s = aurea_uv_from_layer(q_l);
    vec4 q_r4 = filterOn > 0.5 ? q_bicubic(aurea_source, q_s) : texture(aurea_source, q_s);
    if (int(applyMask + 0.5) == 1) { uv_g = q_s; }
    return st_out(q_src, q_r4);
}
"""


def kaleido():
    params = ([E("applyMask", "Apply Mask", ["Post-effect", "Pre-effect"], 0), PT("center", "Center", sp(0, 0)),
               F("zDist", "Z Dist", 1, 0.001, 20), A("kRotate", "Rotate", 0, -3600, 3600),
               {"id": "stretch", "type": "point", "label": "Stretch", "default": [1, 1]},
               F("insideShiftY", "Inside Shift Y", 0, -10, 10), F("angleRepeats", "Angle Repeats", 6, 0.01, 64),
               F("kAmount", "Kaleido Amount", 1, 0, 1), B("filterOn", "Filter", True), opacity_param()]
              + mask_params("Mask"))
    presets = [{"id": "eight", "name": "Eight Fold", "set": {"angleRepeats": 8}},
               {"id": "mandala", "name": "Mandala", "set": {"angleRepeats": 12, "zDist": 0.6}},
               {"id": "half", "name": "Half Mirror", "set": {"angleRepeats": 2}}]
    return fx("kaleido", "SX Kaleido Polar", "S_KaleidoPolar", "Stylize",
              "Polar kaleidoscope: the image is folded into mirrored angular segments around a centre, with angle "
              "repeats (fractional values allowed), z distance (zoom), rotation, X/Y stretch, inside shift, a blend "
              "amount, bicubic filtering and pre- or post-effect masking.", params, frag=KALEIDO, presets=presets)


# ================================================================ Mosaic
MOSAIC = FL + UVG + r"""
float mo_matte(vec2 uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_l = aurea_layer_uv(uv); float q_r = blurMatte * 0.02; float q_acc = 0.0;
    for (int q_k = 0; q_k < 9; ++q_k) {
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt(float(q_k) / 9.0);
        vec4 q_m = texture(matteLayer, q_l + vec2(cos(q_a), sin(q_a)) * q_rr);
        q_acc += int(matteUse + 0.5) == 1 ? q_m.a : dot(aurea_unpremultiply(q_m).rgb, FL_Y) * q_m.a;
    }
    float q_v = clamp(q_acc / 9.0, 0.0, 1.0);
    return invertMatte > 0.5 ? 1.0 - q_v : q_v;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_W = aurea.layer.x;
    vec2 q_cs = vec2(1.0, max(pixRelH, 0.01)) * q_W / max(pixFreq, 1.0);
    vec2 q_px = sx_px(uv) / q_cs - pixShift;
    vec2 q_ci = floor(q_px);
    // average the cell with a 4x4 box (over the smoothed source) so blocks do not flicker
    vec4 q_acc = vec4(0.0);
    for (int q_y = 0; q_y < 4; ++q_y) for (int q_x = 0; q_x < 4; ++q_x) {
        vec2 q_p = (q_ci + (vec2(float(q_x), float(q_y)) + 0.5) / 4.0 + pixShift) * q_cs;
        q_acc += mo_src(q_clampl(aurea_uv_from_layer(q_p / aurea.layer.xy)));
    }
    vec4 q_m = q_acc / 16.0;
    // matte: gray values fade whole blocks, judged at the block centre
    float q_mt = mo_matte(aurea_uv_from_layer((q_ci + 0.5 + pixShift) * q_cs / aurea.layer.xy));
    vec4 q_r = mix(q_src, q_m, q_mt * (1.0 - clamp(mixSrc, 0.0, 1.0)));
    int q_o = int(opacityMode + 0.5);
    if (q_o == 0) q_r.a = 1.0;
    return q_r;
}
"""


def mosaic():
    g = G()
    sm = gauss_hv(g, "ms", "aurea_source", "smoothColors * 0.05 * aurea.layer.x", 1.0)
    src = f"vec4 mo_src(vec2 q_uv) {{ return smoothColors > 0.0 ? texture({sm}, q_uv) : texture(aurea_source, q_uv); }}\n"
    params = [LI("matteLayer", "Matte"), F("pixFreq", "Pixel Frequency", 40, 1, 1000),
              F("pixRelH", "Pixel Rel Height", 1, 0.01, 20),
              {"id": "pixShift", "type": "point", "label": "Pixel Shift", "default": [0, 0]},
              F("smoothColors", "Smooth Colors", 0, 0, 2), F("mixSrc", "Mix With Source", 0, 0, 1),
              F("blurMatte", "Blur Matte", 0, 0, 2), B("invertMatte", "Invert Matte", False),
              E("matteUse", "Matte Use", ["Luma", "Alpha"], 0), opacity_param()]
    presets = [{"id": "censor", "name": "Censor Blocks", "set": {"pixFreq": 24}},
               {"id": "tall", "name": "Tall Pixels", "set": {"pixRelH": 3, "pixFreq": 60}},
               {"id": "fine", "name": "Fine Mosaic", "set": {"pixFreq": 120, "smoothColors": 0.05}}]
    return fx("mosaic", "SX Mosaic", "S_Mosaic", "Stylize",
              "Pixel-block mosaic: block frequency, relative height and shift, each block the 16-sample mean of its "
              "area (optionally pre-smoothed so blocks do not flicker), Matte input that fades whole blocks, mix "
              "with source.", params, passes=g.final(src + MOSAIC, [sm]), presets=presets)


# ================================================================ Emboss
EMBOSS = FL + UVG + r"""
float em_h(vec2 q_uv) {
    vec4 q_c = bumpLayer_connected ? texture(bumpLayer, aurea_layer_uv(q_uv)) : em_bsrc(q_uv);
    float q_l = dot(q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0)), FL_Y) * q_c.a;
    return max(q_l - bumpsThr, 0.0);
}
float em_matte(vec2 uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_l = aurea_layer_uv(uv); float q_r = blurMatte * 0.02; float q_acc = 0.0;
    for (int q_k = 0; q_k < 9; ++q_k) {
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt(float(q_k) / 9.0);
        vec4 q_m = texture(matteLayer, q_l + vec2(cos(q_a), sin(q_a)) * q_rr);
        q_acc += int(matteUse + 0.5) == 1 ? q_m.a : dot(aurea_unpremultiply(q_m).rgb, FL_Y) * q_m.a;
    }
    float q_v = clamp(q_acc / 9.0, 0.0, 1.0);
    return invertMatte > 0.5 ? 1.0 - q_v : q_v;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_st = subpixel > 0.5 ? 1.0 : 1.5;
    vec2 q_e = aurea_px_to_uv(vec2(q_st));
    // 3x3 Sobel on the height field
    float q_tl = em_h(uv + vec2(-q_e.x, -q_e.y)); float q_t = em_h(uv + vec2(0.0, -q_e.y)); float q_tr = em_h(uv + vec2(q_e.x, -q_e.y));
    float q_l = em_h(uv + vec2(-q_e.x, 0.0)); float q_rt = em_h(uv + vec2(q_e.x, 0.0));
    float q_bl = em_h(uv + vec2(-q_e.x, q_e.y)); float q_b = em_h(uv + vec2(0.0, q_e.y)); float q_br = em_h(uv + vec2(q_e.x, q_e.y));
    float q_gx = (q_tr + 2.0 * q_rt + q_br) - (q_tl + 2.0 * q_l + q_bl);
    float q_gy = (q_bl + 2.0 * q_b + q_br) - (q_tl + 2.0 * q_t + q_tr);
    vec3 q_n = normalize(vec3(-q_gx, q_gy, 8.0 / max(abs(bumpsScale) * 3.0, 1e-3) * sign(bumpsScale + 1e-6)));
    if (bumpsScale < 0.0) q_n.xy = -q_n.xy;
    vec2 q_ld = sx_fc(lightDir);
    vec3 q_L = normalize(vec3(q_ld.x, -q_ld.y, 0.6 * length(q_ld) + 0.05));
    float q_flat = q_L.z;
    float q_sh = max(dot(q_n, q_L), 0.0) / max(q_flat, 1e-3);
    vec4 q_s = aurea_unpremultiply(q_src);
    vec3 q_rgb = q_s.rgb * q_sh * brightness * lightColor.rgb;
    vec4 q_out = vec4(q_rgb * q_src.a, q_src.a);
    vec4 q_r = mix(q_src, q_out, em_matte(uv));
    if (int(opacityMode + 0.5) == 0) q_r.a = 1.0;
    return q_r;
}
"""


def emboss():
    g = G()
    sm = gauss_hv(g, "es", "aurea_source", "bumpsSmooth * 0.02 * aurea.layer.x", 1.0)
    src = f"vec4 em_bsrc(vec2 q_uv) {{ return bumpsSmooth > 0.0 ? texture({sm}, q_uv) : texture(aurea_source, q_uv); }}\n"
    params = [LI("bumpLayer", "Bumps"), LI("matteLayer", "Matte"),
              PT("lightDir", "Light Dir", sp(-0.5, 0.361)),
              F("brightness", "Brightness", 1, 0, 10), C("lightColor", "Light Color", "#FFFFFF"),
              F("bumpsScale", "Bumps Scale", 1, -20, 20), F("bumpsThr", "Bumps Threshold", 0, 0, 1),
              F("bumpsSmooth", "Bumps Smooth", 0, 0, 2), B("subpixel", "Subpixel Smooth", True),
              F("blurMatte", "Blur Matte", 0, 0, 2), B("invertMatte", "Invert Matte", False),
              E("matteUse", "Matte Use", ["Luma", "Alpha"], 0), opacity_param()]
    presets = [{"id": "deep", "name": "Deep Relief", "set": {"bumpsScale": 4}},
               {"id": "soft", "name": "Soft Relief", "set": {"bumpsSmooth": 0.15, "bumpsScale": 2}},
               {"id": "warm-light", "name": "Warm Side Light", "set": {"lightColor": "#FFD7A0", "lightDir": [0.05, 0.45]}}]
    return fx("emboss", "SX Emboss", "S_Emboss", "Stylize",
              "Lit relief: a Sobel normal map from the luminance of the source or of a separate Bumps input, lit by "
              "a directional light with colour and brightness (normalised so flat areas keep their level), bump "
              "scale and sign, threshold and smoothing, Matte input.",
              params, passes=g.final(src + EMBOSS, [sm]), presets=presets)


# ================================================================ Sketch (structure-tensor LIC)
def sketch():
    g = G()
    sm = gauss_hv(g, "sc", "aurea_source", "smoothColors * 0.05 * aurea.layer.x", 1.0)
    g.add(FL + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_e = aurea_px_to_uv(vec2(1.0));
    float q_l = dot(texture({sm}, uv - vec2(q_e.x, 0.0)).rgb, FL_Y); float q_r = dot(texture({sm}, uv + vec2(q_e.x, 0.0)).rgb, FL_Y);
    float q_u = dot(texture({sm}, uv - vec2(0.0, q_e.y)).rgb, FL_Y); float q_d = dot(texture({sm}, uv + vec2(0.0, q_e.y)).rgb, FL_Y);
    vec2 q_g = vec2(q_r - q_l, q_d - q_u) * 4.0;
    return vec4(q_g.x * q_g.x, q_g.x * q_g.y, q_g.y * q_g.y, 0.0);
}}""", "stt", 0.5, [sm])
    tt = gauss_hv(g, "sts", "stt", "max(strokeAlign, 0.0) * 0.05 * aurea.layer.x + 1.5", 0.5)
    final = FL + MASK_FN + UVG + OUTM + f"""
vec2 sk_dir(vec2 q_uv) {{
    vec3 q_t = texture({tt}, q_uv).xyz;
    float q_tr = q_t.x + q_t.z;
    float q_df = sqrt(max((q_t.x - q_t.z) * (q_t.x - q_t.z) + 4.0 * q_t.y * q_t.y, 0.0));
    float q_ev = 0.5 * (q_tr + q_df);
    vec2 q_v = vec2(q_t.y, q_ev - q_t.x);            // gradient direction
    if (dot(q_v, q_v) < 1e-10) q_v = vec2(1.0, 0.0);
    q_v = normalize(q_v);
    vec2 q_f = int(style + 0.5) == 0 ? vec2(-q_v.y, q_v.x) : q_v;   // Sketch: along edges, Bumpy: across
    // coherence (anisotropy) and strength decide how much the strokes follow the image;
    // flat or noisy areas fall back to a straight hand-hatch direction
    float q_coh = q_df / max(q_tr, 1e-6);
    float q_k = smoothstep(0.15, 0.6, q_coh) * smoothstep(0.0004, 0.004, q_tr) * clamp(strokeAlign * 5.0, 0.0, 1.0);
    vec2 q_h = normalize(vec2(1.0, -0.62));
    if (dot(q_f, q_h) < 0.0) q_f = -q_f;
    return normalize(mix(q_h, q_f, q_k) + vec2(1e-5));
}}
// fine paper-grain noise: bilinear value noise on a ~2 px lattice, two octaves
float sk_noise(vec2 q_p) {{
    vec2 q_i = floor(q_p); vec2 q_f = fract(q_p); q_f = q_f * q_f * (3.0 - 2.0 * q_f);
    float q_s = seed * 13.0 + 3.0;
    float q_a = q_hash3(vec3(q_i, q_s)).x, q_b = q_hash3(vec3(q_i + vec2(1.0, 0.0), q_s)).x;
    float q_c = q_hash3(vec3(q_i + vec2(0.0, 1.0), q_s)).x, q_d = q_hash3(vec3(q_i + vec2(1.0), q_s)).x;
    return mix(mix(q_a, q_b, q_f.x), mix(q_c, q_d, q_f.x), q_f.y);
}}
vec4 aurea_main(vec2 uv) {{
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    float q_W = aurea.layer.x;
    float q_px1 = sx_fp();
    // Frequency = strokes across the layer width; grain lattice is ~1/8 of the stroke spacing (>= 1.3 px)
    float q_spc = q_W / max(frequency, 1.0);
    float q_cell = max(q_spc * 0.125, 1.3 * q_px1);
    float q_len = abs(strokeLen) * q_spc * 0.5;
    vec2 q_p = sx_px(uv); vec2 q_q = q_p; vec2 q_q2 = q_p;
    vec2 q_d0 = sk_dir(uv);
    float q_acc = sk_noise(q_p / q_cell); float q_ws = 1.0;
    vec2 q_da = q_d0, q_db = q_d0;
    for (int q_i = 1; q_i <= 14; ++q_i) {{
        float q_w = 1.0 - float(q_i) / 15.0;
        vec2 q_na = sk_dir(aurea_uv_from_layer(q_q / aurea.layer.xy)); if (dot(q_na, q_da) < 0.0) q_na = -q_na; q_da = q_na;
        vec2 q_nb = sk_dir(aurea_uv_from_layer(q_q2 / aurea.layer.xy)); if (dot(q_nb, q_db) < 0.0) q_nb = -q_nb; q_db = q_nb;
        q_q += q_da * q_len / 14.0; q_q2 -= q_db * q_len / 14.0;
        q_acc += (sk_noise(q_q / q_cell) + sk_noise(q_q2 / q_cell)) * q_w; q_ws += 2.0 * q_w;
    }}
    // LIC output has low variance: re-normalise around 0.5 so strokes read as distinct lines
    float q_st = clamp((q_acc / q_ws - 0.5) * 5.0 + 0.5, 0.0, 1.0);
    vec4 q_c = texture({sm}, uv);
    vec3 q_col = q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0));
    vec3 q_bg = q_tosrgb(bgColor.rgb);
    float q_l = dot(q_col, FL_Y);
    // hatching density follows darkness: paper shows in highlights, strokes pile up in shadows
    float q_dark = clamp(1.0 - q_l, 0.0, 1.0);
    float q_ink = smoothstep(1.0 - q_dark * 1.15, 1.0 - q_dark * 1.15 + 0.22, q_st);
    // a second, cross-hatched layer in deep shadow
    float q_x = sk_noise((fl_rot(q_p, 1.1) * vec2(1.0, 0.15)) / q_cell);
    q_ink = max(q_ink, smoothstep(0.62, 0.8, q_dark) * smoothstep(0.45, 0.7, q_x));
    vec3 q_pen = q_col * mix(0.7, 1.05, q_st);
    if (int(style + 0.5) == 1) {{
        // Bumpy Sketch: the stroke field also embosses the paper
        float q_bx = sk_noise((q_p + vec2(1.0, 0.0)) / q_cell) - sk_noise((q_p - vec2(1.0, 0.0)) / q_cell);
        q_bg *= 0.92 + 0.35 * q_bx + 0.1 * q_st;
    }}
    vec3 q_out = mix(q_bg * (0.94 + 0.08 * sk_noise(q_p / (q_cell * 0.6))), q_pen, q_ink);
    // contour lines from the gradient magnitude of the structure tensor
    vec3 q_t = texture({tt}, uv).xyz;
    float q_gm = sqrt(max(q_t.x + q_t.z, 0.0));
    float q_line = smoothstep(lineThick * 2.0, lineThick * 2.0 + 0.12, q_gm) * lineStrength * 2.0 * (0.6 + 0.4 * q_st);
    q_out *= 1.0 - clamp(q_line, 0.0, 0.95);
    vec4 q_r = vec4(q_tolin(clamp(q_out, 0.0, 1.0)) * q_src.a, q_src.a);
    return st_out(q_src, q_r);
}}"""
    params = ([E("style", "Style", ["Sketch", "Bumpy Sketch"], 0), F("frequency", "Frequency", 50, 1, 500),
               F("strokeLen", "Stroke Length", 2, -20, 20), F("strokeAlign", "Stroke Align", 0.2, 0, 4),
               F("smoothColors", "Smooth Colors", 0, 0, 2), F("seed", "Seed", 0, 0, 100),
               C("bgColor", "Background Color", rgb(0.8, 0.8, 0.8)), F("lineThick", "Line Thickness", 0.04, 0, 1),
               F("lineStrength", "Line Strength", 0.3, 0, 4), opacity_param()] + mask_params("Mask"))
    presets = [{"id": "pencil", "name": "Coloured Pencil", "set": {"frequency": 80, "strokeLen": 3}},
               {"id": "bumpy", "name": "Bumpy Crayon", "set": {"style": 1, "frequency": 40}},
               {"id": "inked", "name": "Inked Sketch", "set": {"lineStrength": 1.2, "lineThick": 0.02}}]
    return fx("sketch", "SX Sketch", "S_Sketch", "Stylize",
              "Coloured pencil sketch: strokes are a line-integral convolution of stroke-sized noise along the "
              "smoothed structure-tensor flow of the image (along edges, or across them for Bumpy Sketch), with "
              "stroke frequency, length and alignment, colour smoothing, paper colour and dark edge lines.",
              params, passes=g.final(final, [sm, tt]), presets=presets)


# ================================================================ Vignette
VIG = FL + UVG + r"""
float vg_mask(vec2 uv) {
    vec2 q_c = sx_px(center); float q_W = aurea.layer.x;
    vec2 q_p = fl_rot((sx_px(uv) - q_c) / q_W, -vRotate);
    q_p /= vec2(max(relWidth, 0.05), max(relHeight, 0.05)) * max(radius, 1e-3) * 0.5;
    float q_n = mix(2.0, 12.0, clamp(squareness, 0.0, 1.0));
    float q_d = pow(pow(abs(q_p.x), q_n) + pow(abs(q_p.y), q_n), 1.0 / q_n);
    float q_s = max(edgeSoft, 0.001);
    float q_t = clamp((q_d - 1.0) / q_s + 0.5, 0.0, 1.0);
    float q_sm = q_t * q_t * (3.0 - 2.0 * q_t);
    return mix(q_t, q_sm, clamp(smoothCurve, 0.0, 1.0));      // 0 inside, 1 outside
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    float q_v = vg_mask(uv) * vOpacity;
    vec4 q_s = vec4(q_src.rgb * srcBright, q_src.a);
    if (blurAmount > 0.0) {
        vec4 q_b = vb_var(uv, blurAmount * 0.05 * aurea.layer.x * (blurInside > 0.5 ? 1.0 - clamp(q_v, 0.0, 1.0) : clamp(q_v, 0.0, 1.0)));
        q_s = vec4(q_b.rgb * srcBright, q_b.a);
    }
    vec3 q_vc = vColor.rgb;
    int q_cm = int(combine + 0.5);
    vec4 q_r;
    if (q_cm == 0) q_r = vec4(mix(q_s.rgb, q_vc * q_s.a, clamp(q_v, 0.0, 1.0)), q_s.a);
    else if (q_cm == 1) q_r = vec4(q_s.rgb * mix(vec3(1.0), q_vc, clamp(q_v, 0.0, 1.0)), q_s.a);
    else if (q_cm == 2) q_r = vec4(q_s.rgb + q_vc * q_v, q_s.a);
    else if (q_cm == 3) { vec3 q_g = q_vc * q_v; q_r = vec4(q_s.rgb + q_g - min(q_s.rgb, vec3(1.0)) * min(q_g, vec3(1.0)), q_s.a); }
    else if (q_cm == 4) q_r = vec4(max(q_s.rgb - (1.0 - q_vc) * q_v, 0.0), q_s.a);
    else if (q_cm == 5) q_r = vec4(q_vc * q_v, q_v);
    else q_r = vec4(q_vc * (1.0 - q_v), 1.0 - q_v);
    return q_r;
}
"""


def vignette():
    g = G()
    glsl, ins = blur_pyramid(g, "vb", "aurea_source", 1.0, levels=6)
    params = [PT("center", "Center", sp(0, 0)), F("squareness", "Squareness", 0, 0, 1),
              F("radius", "Radius", 0.9, 0, 10), F("relHeight", "Rel Height", 0.75, 0.05, 10),
              F("relWidth", "Rel Width", 1, 0.05, 10), A("vRotate", "Rotate", 0, -3600, 3600),
              F("edgeSoft", "Edge Softness", 1, 0, 10), F("smoothCurve", "Smooth Curve", 0.4, 0, 1),
              C("vColor", "Color", "#000000"), F("vOpacity", "Opacity", 1, 0, 4), F("blurAmount", "Blur Amount", 0, 0, 2),
              B("blurInside", "Blur Inside", False), F("srcBright", "Source Brightness", 1, 0, 4),
              E("combine", "Combine", ["Composite", "Mult", "Add", "Screen", "Subtract Inv", "Vignette Only",
                                       "Vignette Only Inv"], 0)]
    presets = [{"id": "classic", "name": "Classic Dark", "set": {"radius": 1.1, "edgeSoft": 1.2, "vOpacity": 0.8}},
               {"id": "lens-blur", "name": "Blurred Edges", "set": {"blurAmount": 0.3, "vOpacity": 0.4}},
               {"id": "white", "name": "White Vignette", "set": {"vColor": "#FFFFFF", "vOpacity": 0.7}},
               {"id": "letterbox", "name": "Soft Letterbox", "set": {"squareness": 1, "relHeight": 0.5, "radius": 1.6,
                                                                     "edgeSoft": 0.2}}]
    return fx("vignette", "SX Vignette", "S_Vignette", "Stylize",
              "Shaped vignette: ellipse to rounded rectangle (squareness), radius, relative width and height, "
              "rotation, edge softness with a smooth curve blend, colour and opacity, optional blur of the "
              "vignetted (or inside) area from a 6-level pyramid, source brightness and seven combine modes.",
              params, passes=g.final(glsl + VIG, ins), presets=presets)


# ================================================================ Tint
TINT = FL + MASK_FN + UVG + OUTM_NO + r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_src);
    vec3 q_e = q_tosrgb(clamp(q_u.rgb, 0.0, 1.0));
    float q_l = dot(q_e, FL_Y);
    q_e = mix(vec3(q_l), q_e, srcSat);
    vec3 q_tl = q_tosrgb(tintLights.rgb); vec3 q_td = q_tosrgb(tintDarks.rgb);
    vec3 q_o = q_e * q_tl * scaleLights + q_td * (1.0 - clamp(q_e, 0.0, 1.0)) + offsetDarks * 0.05 * (1.0 - clamp(q_e, 0.0, 1.0));
    vec4 q_r = vec4(q_tolin(clamp(q_o, 0.0, 1.0)) * q_src.a, q_src.a);
    return st_out(q_src, q_r);
}
"""


def tint():
    params = ([C("tintLights", "Tint Lights", "#FFFFFF"), C("tintDarks", "Tint Darks", "#000000"),
               F("srcSat", "Source Saturation", 1, -2, 8), F("scaleLights", "Scale Lights", 1, 0, 4),
               F("offsetDarks", "Offset Darks", 0, -8, 2)] + mask_params("Mask"))
    presets = [{"id": "sepia", "name": "Sepia", "set": {"srcSat": 0, "tintLights": "#FFE2B4", "tintDarks": "#2A1606"}},
               {"id": "teal-orange", "name": "Teal and Orange", "set": {"tintLights": "#FFD2A8", "tintDarks": "#003040"}},
               {"id": "cyanotype", "name": "Cyanotype", "set": {"srcSat": 0, "tintLights": "#D8F0FF", "tintDarks": "#002A66"}}]
    return fx("tint", "SX Tint", "S_Tint", "Adjust",
              "Duotone-style tint: the source (with adjustable saturation) is scaled by a lights colour and gets a "
              "darks colour added where it is dark, with scale lights, offset darks and a mask input.",
              params, frag=TINT, presets=presets)


# ================================================================ Cartoon
def cartoon():
    g = G()
    g.add(FL + kuwahara("aurea_source", "smoothAmt * 0.05 * aurea.layer.x * 1.5 + 0.5"), "kw", 1.0)
    edges = art_edges(g, "kw", "edgeWidth * 0.05 * aurea.layer.x + 1.2")
    final = FL + ART_FN + MASK_FN + UVG + OUTM + r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_k = texture(kw, uv);
    vec3 q_e = q_tosrgb(clamp(aurea_unpremultiply(q_k).rgb, 0.0, 1.0));
    float q_l = dot(q_e, FL_Y);
    // posterize with a smooth step and a phase offset
    if (postAmt > 0.0) {
        float q_n = mix(16.0, 3.0, clamp(postAmt, 0.0, 1.0));
        vec3 q_x = q_e * q_n + postPhase;
        vec3 q_f = fract(q_x); vec3 q_i = floor(q_x);
        vec3 q_s = smoothstep(0.5 - postSmooth * 0.5 - 0.01, 0.5 + postSmooth * 0.5 + 0.01, q_f);
        q_e = (q_i + q_s - postPhase) / q_n;
    }
    q_e = mix(vec3(dot(q_e, FL_Y)), q_e, saturation);
    q_e = q_e * scaleLights * q_tosrgb(tintLights.rgb) + q_tosrgb(tintDarks.rgb) * (1.0 - clamp(q_e, 0.0, 1.0)) + offsetDarks * 0.05;
    float q_ink = al_lines(uv, clamp(100.0 - edgeThr * 100.0, 0.0, 100.0), 30.0, edgeSharpen * 40.0, 0.0);
    // suppress small edges: drop isolated ink where the local mean ink is low
    if (suppress > 0.0) {
        float q_m = 0.0; vec2 q_o = aurea_px_to_uv(vec2(edgeWidth * 0.05 * aurea.layer.x * 2.0 + 1.0));
        q_m += al_lines(uv + vec2(q_o.x, 0.0), clamp(100.0 - edgeThr * 100.0, 0.0, 100.0), 30.0, edgeSharpen * 40.0, 0.0);
        q_m += al_lines(uv - vec2(q_o.x, 0.0), clamp(100.0 - edgeThr * 100.0, 0.0, 100.0), 30.0, edgeSharpen * 40.0, 0.0);
        q_m += al_lines(uv + vec2(0.0, q_o.y), clamp(100.0 - edgeThr * 100.0, 0.0, 100.0), 30.0, edgeSharpen * 40.0, 0.0);
        q_m += al_lines(uv - vec2(0.0, q_o.y), clamp(100.0 - edgeThr * 100.0, 0.0, 100.0), 30.0, edgeSharpen * 40.0, 0.0);
        q_ink *= smoothstep(0.0, 0.5, q_m * 0.25 + (1.0 - suppress));
    }
    q_ink = clamp(q_ink * edgeStrength * 0.5, 0.0, 1.0);
    q_e = mix(q_e, q_tosrgb(edgeColor.rgb), q_ink);
    vec4 q_r = vec4(q_tolin(clamp(q_e, 0.0, 1.0)) * q_k.a, q_k.a);
    q_r = mix(q_r, q_src, clamp(mixSrc, 0.0, 1.0));
    return st_out(q_src, q_r);
}
"""
    params = ([F("edgeWidth", "Edge Width", 0.02, 0, 0.5), F("edgeStrength", "Edge Strength", 2, 0, 10),
               F("edgeThr", "Edge Threshold", 0.1, 0, 1), C("edgeColor", "Edge Color", "#000000"),
               F("suppress", "Suppress Small Edges", 0.5, 0, 1), F("edgeSharpen", "Edge Sharpen", 0, 0, 2),
               F("smoothAmt", "Smooth", 0.1, 0, 1), F("postAmt", "Posterize Amount", 0, 0, 1),
               F("postSmooth", "Posterize Smooth", 0.1, 0, 1), F("postPhase", "Posterize Phase", 0, -4, 4),
               F("saturation", "Saturation", 1, -2, 8), F("scaleLights", "Scale Lights", 1, 0, 4),
               C("tintLights", "Tint Lights", "#FFFFFF"), C("tintDarks", "Tint Darks", "#000000"),
               F("offsetDarks", "Offset Darks", 0, -4, 4), F("mixSrc", "Mix With Source", 0, 0, 1), opacity_param()]
              + mask_params("Mask"))
    presets = [{"id": "comic", "name": "Comic", "set": {"postAmt": 0.6, "saturation": 1.4, "edgeStrength": 3}},
               {"id": "anime", "name": "Cel Shaded", "set": {"postAmt": 0.8, "postSmooth": 0.05, "smoothAmt": 0.2}},
               {"id": "ink", "name": "Ink Only", "set": {"saturation": 0, "postAmt": 1, "edgeStrength": 4}}]
    return fx("cartoon", "SX Cartoon", "S_Cartoon", "Stylize",
              "Cartoon: an 8-sector Kuwahara filter flattens regions while keeping edges sharp, an edge-only XDoG "
              "draws ink lines (width, strength, threshold, colour, small-edge suppression, sharpen), smooth "
              "posterisation with phase, saturation, lights / darks tint and mix with source.",
              params, passes=g.final(final, ["kw"] + edges), presets=presets)


# ================================================================ Bleach Bypass
BLEACH = FL + MASK_FN + UVG + OUTM + SG + r"""
vec4 aurea_main(vec2 uv) {
    uv_g = uv;
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_c = q_src;
    if (softFocus > 0.0 || sharpen != 0.0) {
        vec4 q_b = bb_var(uv, max(softFocus, abs(sharpen)) * 0.02 * aurea.layer.x + 1.0);
        q_c = softFocus > 0.0 ? mix(q_c, q_b, clamp(softFocus, 0.0, 1.0) * 0.6) : q_c;
        if (sharpen != 0.0) q_c = max(q_c + (q_c - q_b) * sharpen, 0.0);
    }
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_e = q_tosrgb(clamp(q_u.rgb, 0.0, 1.0));
    float q_l = dot(q_e, FL_Y);
    // silver retained: the image is overlaid with its own luma (contrast up, saturation down)
    vec3 q_ov = mix(2.0 * q_e * q_l, 1.0 - 2.0 * (1.0 - q_e) * (1.0 - q_l), step(0.5, q_l));
    vec3 q_o = mix(q_e, q_ov, clamp(amount, 0.0, 2.0));
    q_o = mix(vec3(dot(q_o, FL_Y)), q_o, mix(1.0, 0.45, clamp(amount, 0.0, 1.0)) * saturation);
    q_o = q_o * scaleLights * q_tosrgb(scaleColors.rgb) + offsetDarks * 0.03 * (1.0 - clamp(q_o, 0.0, 1.0));
    q_o += """ + grain_call("q_o", mid=False, hold=False) + r""";
    vec4 q_r = vec4(q_tolin(clamp(q_o, 0.0, 1.0)) * q_c.a, q_c.a);
    return st_out(q_src, q_r);
}
"""


def bleach_bypass():
    g = G()
    glsl, ins = blur_pyramid(g, "bb", "aurea_source", 1.0, levels=5)
    params = ([F("amount", "Amount", 1, 0, 2), F("softFocus", "Soft Focus", 0, 0, 2), F("sharpen", "Sharpen", 0, -4, 4),
               F("saturation", "Saturation", 1, 0, 10), F("scaleLights", "Scale Lights", 1, 0, 4),
               F("offsetDarks", "Offset Darks", 0, -8, 2)]
              + grain_params(amp=0, seed=0, mid=False, hold=False)
              + [C("scaleColors", "Scale Colors", "#FFFFFF"), opacity_param()] + mask_params("Mask"))
    presets = [{"id": "strong", "name": "Strong Silver", "set": {"amount": 1.5, "grainAmp": 0.8}},
               {"id": "half", "name": "Half Bypass", "set": {"amount": 0.5}},
               {"id": "cold-war", "name": "Cold Steel", "set": {"scaleColors": "#D8E6FF", "amount": 1.2, "sharpen": 0.6}}]
    return fx("bleach-bypass", "SX Bleach Bypass", "S_BleachBypass", "Adjust",
              "Bleach bypass: the image is overlaid with its own luminance as if the silver were left in the print "
              "(higher contrast, lower saturation), with soft focus or sharpen from a 5-level pyramid, saturation, "
              "scale lights, offset darks, colour scale and plate grain with per-channel amount and blur.",
              params, passes=g.final(glsl + BLEACH, ins), textures=T_GB, presets=presets)


# ================================================================ Distort Chroma
CHROMA = FL + UVG + r"""
float dc_lens(vec2 q_uv) {
    vec4 q_c = lensLayer_connected ? texture(lensLayer, aurea_layer_uv(q_uv)) : dc_ls(q_uv);
    return dot(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 4.0), FL_Y) * q_c.a;
}
float dc_matte(vec2 uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_l = aurea_layer_uv(uv); float q_r = blurMatte * 0.02; float q_acc = 0.0;
    for (int q_k = 0; q_k < 9; ++q_k) {
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt(float(q_k) / 9.0);
        vec4 q_m = texture(matteLayer, q_l + vec2(cos(q_a), sin(q_a)) * q_rr);
        q_acc += int(matteUse + 0.5) == 1 ? q_m.a : dot(aurea_unpremultiply(q_m).rgb, FL_Y) * q_m.a;
    }
    float q_v = clamp(q_acc / 9.0, 0.0, 1.0);
    return invertMatte > 0.5 ? 1.0 - q_v : q_v;
}
vec2 dc_wrap(vec2 q_l) {
    int q_wx = int(wrapX + 0.5); int q_wy = int(wrapY + 0.5);
    if (q_wx == 1) q_l.x = fract(q_l.x); else if (q_wx == 2) q_l.x = 1.0 - abs(1.0 - mod(q_l.x, 2.0)); else if (q_wx == 3) q_l.x = clamp(q_l.x, 0.0, 1.0);
    if (q_wy == 1) q_l.y = fract(q_l.y); else if (q_wy == 2) q_l.y = 1.0 - abs(1.0 - mod(q_l.y, 2.0)); else if (q_wy == 3) q_l.y = clamp(q_l.y, 0.0, 1.0);
    return q_l;
}
vec4 dc_read(vec2 q_l) {
    vec2 q_w = dc_wrap(q_l);
    vec4 q_c = filterOn > 0.5 ? q_bicubic(aurea_source, aurea_uv_from_layer(q_w)) : texture(aurea_source, aurea_uv_from_layer(q_w));
    if (q_w != clamp(q_w, 0.0, 1.0)) q_c = vec4(0.0);
    return q_c;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_e = aurea_px_to_uv(vec2(2.0));
    vec2 q_g = vec2(dc_lens(uv + vec2(q_e.x, 0.0)) - dc_lens(uv - vec2(q_e.x, 0.0)),
                    dc_lens(uv + vec2(0.0, q_e.y)) - dc_lens(uv - vec2(0.0, q_e.y))) * 0.25;
    q_g = fl_rot(q_g, rotWarp) * amountRel;
    float q_m = dc_matte(uv);
    vec2 q_d = q_g * amount * q_m * 0.06;                     // in layer uv per unit warp
    vec2 q_l = aurea_layer_uv(uv);
    // 9 spectral samples between Warp Red and Warp Blue; colours interpolate Color1 -> Color2 -> Color3
    vec3 q_acc = vec3(0.0); vec3 q_wsum = vec3(0.0); float q_a = 0.0;
    for (int q_i = 0; q_i < 9; ++q_i) {
        float q_t = float(q_i) / 8.0;
        float q_w = mix(warpRed, warpBlue, q_t);
        vec3 q_cw = q_t < 0.5 ? mix(color1.rgb, color2.rgb, q_t * 2.0) : mix(color2.rgb, color3.rgb, q_t * 2.0 - 2.0 * 0.5);
        vec4 q_s = dc_read(q_l + q_d * q_w);
        q_acc += q_s.rgb * q_cw; q_wsum += q_cw; q_a += q_s.a;
    }
    vec3 q_rgb = whiteBal > 0.5 ? q_acc / max(q_wsum, vec3(1e-3)) : q_acc / 3.0;
    vec4 q_r = vec4(q_rgb, q_a / 9.0);
    if (int(opacityMode + 0.5) == 0) q_r.a = 1.0;
    return q_r;
}
"""


def chromatic_aberration():
    g = G()
    sm = gauss_hv(g, "dl", "aurea_source", "blurLens * 0.05 * aurea.layer.x", 0.5)
    src = f"vec4 dc_ls(vec2 q_uv) {{ return texture({sm}, q_uv); }}\n"
    wraps = ["Transparent", "Repeat", "Reflect", "Clamp"]
    params = [LI("lensLayer", "Lens"), LI("matteLayer", "Matte"), F("amount", "Amount", 1, -20, 20),
              F("blurLens", "Blur Lens", 0.4, 0, 4), A("rotWarp", "Rotate Warp Dir", 0, -3600, 3600),
              F("warpRed", "Warp Red", 0.5, -10, 10), F("warpBlue", "Warp Blue", 1, -10, 10),
              C("color1", "Color1", "#FF0000"), C("color2", "Color2", "#00FF00"), C("color3", "Color3", "#0000FF"),
              B("whiteBal", "White Balance", False),
              {"id": "amountRel", "type": "point", "label": "Amount Rel", "default": [1, 1]},
              E("wrapX", "Wrap X", wraps, 2), E("wrapY", "Wrap Y", wraps, 2), B("filterOn", "Filter", True),
              F("blurMatte", "Blur Matte", 0, 0, 2), B("invertMatte", "Invert Matte", False),
              E("matteUse", "Matte Use", ["Luma", "Alpha"], 0), opacity_param()]
    presets = [{"id": "prism", "name": "Prism Edges", "set": {"amount": 3, "warpRed": -1, "warpBlue": 1}},
               {"id": "twist", "name": "Twisted Fringe", "set": {"rotWarp": 90, "amount": 2}},
               {"id": "balanced", "name": "Balanced Spectrum", "set": {"whiteBal": True, "amount": 2.5}}]
    return fx("chromatic-aberration", "SX Distort Chroma", "S_DistortChroma", "Stylize",
              "Spectral lens distortion: the image is displaced along the gradient of a smoothed lens image (a Lens "
              "input or the source itself), sampled at nine wavelengths between Warp Red and Warp Blue and "
              "recombined through a three-colour spectrum, with rotation of the warp direction, X/Y amount, "
              "white balance, wrap modes, bicubic filtering and Matte input.",
              params, passes=g.final(src + CHROMA, [sm]), presets=presets)


EFFECTS = [film_effect(), grain(), digital_damage(), halftone(False), halftone(True), kaleido(), mosaic(), emboss(),
           sketch(), vignette(), tint(), cartoon(), bleach_bypass(), chromatic_aberration()]
