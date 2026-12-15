"""SX Lighting (v3): Sapphire lighting counterparts with the documented control sets and a new render core.

Control names, defaults, ranges and menus follow the Sapphire AE documentation (interface facts only; every
description and all maths are written independently). Shared composite pipeline from sx_common (Background and
Matte inputs, Combine, Glow Under Source, Light Background, Source Opacity, Bg Brightness, Affect Alpha, Opacity,
Expand Borders, Atmosphere).

  Glow family   9-level pyramid bloom (1.5 px .. 512 px) with per-channel widths and X/Y width; Aura uses the
                iso-distance of the bloom for per-channel interference bands; Rings use differences of blooms;
                Noise displaces and modulates the bloom with drifting fractal noise.
  Glint         four two-sided ray axes (X, Y, two diagonals), each an exact exponential kernel over 225
                positions; per-channel sizes give chromatic ray tips; Rainbow carries a complex exponential so
                the spectrum runs along each ray.
  Rays          3-pass geometric zoom kernel (4096 effective samples) with signed length, reverse rays, per-channel
                length, outer bias, angular shimmer and light or dark rays; Edge Rays cast from signed edges.
  Generators    analytic lens flare (8 lens designs, triggers, occlusion, diffraction glow), spline zap with
                branches and 3D swivel, spline aurora with swirl and lighting, 3-element light leak with its own
                glow, 4 physically lit spotlights.
"""
from lib import F, I, A, PT, C, B, E, LI, vis, visall
from qlib import Graph, bloom_stack, gauss_hv
from sx_common import (LIBS, comb_expr, sp, rgb, atmo_params, atmo_expr, light_tail, out_expr, inputs_params,
                       mask_params, MASK_FN, opacity_param, SHOW_RT, fx)

GLOW_COMB = ["Mult", "Add", "Screen", "Difference", "Overlay"]


def G():
    return Graph(libs=LIBS)


def tex(asset, filt="linear", wrap="repeat"):
    return {"asset": asset, "colorSpace": "data", "filter": filt, "wrap": wrap}


T_BN = {"bnTex": tex("bluenoise_128.png", "nearest")}

DITHER = r"""
vec3 sl_dither(vec3 q_c) {
    vec2 q_o = floor(q_hash3(vec3(aurea.time.y, 7.0, 3.0)).xy * 128.0);
    float q_n = textureLod(bnTex, (gl_FragCoord.xy + q_o) / 128.0, 0.0).r - 0.5;
    return q_tolin(q_tosrgb(max(q_c, 0.0)) + q_n / 255.0);
}
"""

SEG = r"""
float sl_seg(vec2 q_p, vec2 q_a, vec2 q_b, out float q_h) {
    vec2 q_pa = q_p - q_a; vec2 q_ba = q_b - q_a;
    q_h = clamp(dot(q_pa, q_ba) / max(dot(q_ba, q_ba), 1e-6), 0.0, 1.0);
    return length(q_pa - q_ba * q_h);
}
float sl_cov(float q_d, float q_w, float q_a) {
    q_w = max(q_w, 0.0);
    return clamp((min(q_d + 0.5 * q_a, q_w) - max(q_d - 0.5 * q_a, -q_w)) / max(q_a, 1e-4), 0.0, 1.0);
}
float sl_vn(vec2 q_p, float q_s) {
    vec2 q_i = floor(q_p); vec2 q_f = q_p - q_i;
    vec2 q_u = q_f * q_f * q_f * (q_f * (q_f * 6.0 - 15.0) + 10.0);
    float q_a = q_hash3(vec3(q_i, q_s)).x; float q_b = q_hash3(vec3(q_i + vec2(1.0, 0.0), q_s)).x;
    float q_c = q_hash3(vec3(q_i + vec2(0.0, 1.0), q_s)).x; float q_d = q_hash3(vec3(q_i + vec2(1.0, 1.0), q_s)).x;
    return mix(mix(q_a, q_b, q_u.x), mix(q_c, q_d, q_u.x), q_u.y) * 2.0 - 1.0;
}
"""


# ================================================================ glow family
def glow_extract(color="q_t * q_c.a", em="0", pre=""):
    """Half-resolution highlight extraction: anti-flicker 4x4 downsample, Edge Mode, matte, threshold."""
    return pre + f"""
vec4 aurea_main(vec2 uv) {{
    int q_em = {em};
    vec4 q_c = q_downk(aurea_source, sx_edge(uv, q_em));
    if (q_em == 0) q_c *= sx_inside(uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    vec3 q_t = sx_thr(q_s.rgb, threshold, thrAdd.rgb);
    vec3 q_col = {color};
    q_col = mix(q_col, vec3(q_c.a), clamp(fromAlpha, 0.0, 1.0));
    if (matteLayer_connected) q_col *= sx_matte(texture(matteLayer, aurea_layer_uv(uv)), 1, invertMatte > 0.5);
    return vec4(max(q_col, 0.0), 0.0);
}}"""


def glow_head(bright, thr, width, extra_w=True, wxy=True, color=True, rgbw=(1.0, 1.2, 1.4), word="Glow"):
    ps = [F("brightness", "Brightness", bright, 0, 20)]
    if color:
        ps.append(C("glowColor", "Color", "#FFFFFF"))
    ps += [F("threshold", "Threshold", thr, 0, 4), C("thrAdd", "Threshold Add Color", "#000000"),
           F("glowWidth", f"{word} Width", width, 0, 10)]
    if wxy:
        ps += [F("widthX", "Width X", 1, 0, 10), F("widthY", "Width Y", 1, 0, 10)]
    if extra_w:
        ps += [F("widthRed", "Width Red", rgbw[0], 0, 10), F("widthGreen", "Width Green", rgbw[1], 0, 10),
               F("widthBlue", "Width Blue", rgbw[2], 0, 10)]
    ps.append(B("subpixel", "Subpixel", True))
    return ps


WIDTH_FN = r"""
float gw_R() {
    float q_R = sx_w(glowWidth);
    if (subpixel < 0.5) q_R = floor(q_R + 0.5);
    return max(q_R, 0.5);
}
"""
ASPECT = "0.5 * log(max(widthX, 0.02) / max(widthY, 0.02))"
RXY = "sqrt(max(widthX, 0.02) * max(widthY, 0.02))"


def glow_fx(slug, name, orig, desc, params, extract_body, final_body, aspect="0.0", presets=None, margin=480,
            textures=None):
    g = G()
    cons, ins = bloom_stack(g, "bm", extract_body, aspect=aspect)
    d = fx(slug, name, orig, "Lighting", desc, params, passes=g.final(WIDTH_FN + cons + final_body, ins),
           margin=margin)
    if presets:
        d["presets"] = presets
    if textures:
        d["textures"] = textures
    return d


def glow():
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    if (int(show + 0.5) == 1) return vec4(q_up(bme, uv).rgb, 1.0);
    float q_R = gw_R() * {RXY};
    vec3 q_w = max(vec3(widthRed, widthGreen, widthBlue), vec3(0.01)) * q_R;
    vec3 q_g;
    if (abs(q_w.r - q_w.g) + abs(q_w.g - q_w.b) < 1e-3 * q_R) q_g = bm_bloom(uv, q_w.g, 0.45).rgb;
    else q_g = vec3(bm_bloom(uv, q_w.r, 0.45).r, bm_bloom(uv, q_w.g, 0.45).g, bm_bloom(uv, q_w.b, 0.45).b);
    q_g *= glowColor.rgb * brightness * 1.6 * {atmo_expr()};
    if (expandBorders < 0.5) q_g *= sx_inside(uv);
{out_expr("q_src", "q_g")}}}"""
    params = (inputs_params() + glow_head(2, 0.5, 0.4)
              + [E("show", "Show", SHOW_RT, 0), E("combine", "Combine", GLOW_COMB, 2),
                 E("edgeMode", "Edge Mode", ["Transparent", "Reflect"], 1)]
              + [p for p in light_tail() if p["id"] != "combine"] + atmo_params())
    presets = [
        {"id": "soft-bloom", "name": "Soft Bloom", "set": {"brightness": 1.2, "threshold": 0.3, "glowWidth": 0.8}},
        {"id": "hot-core", "name": "Hot Core", "set": {"brightness": 4, "threshold": 0.8, "glowWidth": 0.15}},
        {"id": "warm-halation", "name": "Warm Halation", "set": {"widthRed": 1.6, "widthGreen": 1.1, "widthBlue": 0.7,
                                                                  "glowColor": "#FFC08A", "threshold": 0.6}},
        {"id": "anamorphic", "name": "Anamorphic Streak", "set": {"widthX": 4, "widthY": 0.15, "glowColor": "#8CB8FF",
                                                                  "brightness": 3, "threshold": 0.7}},
        {"id": "smoke", "name": "Glow in Haze", "set": {"atmoAmp": 0.8, "atmoFreq": 2, "glowWidth": 0.9}},
        {"id": "alpha-neon", "name": "Neon From Alpha", "set": {"fromAlpha": 1, "glowColor": "#29D3FF",
                                                                 "brightness": 3, "underSource": 1}},
    ]
    return glow_fx("glow", "SX Glow", "S_Glow",
                   "Photographic glow: highlights above a soft-knee threshold (with per-channel threshold offset) "
                   "bloom through a 9-level pyramid with a long tail. Separate red, green and blue widths give "
                   "coloured fringes, Width X / Y stretch the glow, Atmosphere breaks it up like haze, and the "
                   "full composite set (Background and Matte inputs, Combine, Light Background, Glow Under Source, "
                   "Opacity) is available.",
                   params, glow_extract(em="int(edgeMode + 0.5)"), final, aspect=ASPECT, presets=presets)


AURA_FN = r"""
float ga_band(float q_x) { return 0.5 + 0.5 * cos(6.2831853 * q_x); }
"""


def glow_aura():
    final = AURA_FN + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    if (int(show + 0.5) == 1) return vec4(q_up(bme, uv).rgb, 1.0);
    float q_R = gw_R();
    vec3 q_g = bm_bloom(uv, q_R, 0.6).rgb;
    vec3 q_n = bm_bloom(uv, q_R * 0.35, 0.2).rgb;
    float q_l = max(sx_l(q_g), 1e-7);
    // iso-distance of the bloom: grows steadily with distance from the glowing shapes
    float q_d = sqrt(max(-log(q_l), 0.0));
    vec2 q_gr = vec2(dFdx(q_d), dFdy(q_d));
    float q_an = atan(q_gr.y, q_gr.x) / 6.2831853;
    float q_ph = phase / 6.2831853 + phaseSpeed * aurea.time.x * 0.25 + twist * q_an;
    vec3 q_fr = max(frequency, 0.0) * 0.18 * vec3(freqRed, freqGreen, freqBlue);
    vec3 q_bd = vec3(ga_band(q_d * q_fr.r - q_ph - phaseRed), ga_band(q_d * q_fr.g - q_ph - phaseGreen),
                     ga_band(q_d * q_fr.b - q_ph - phaseBlue));
    float q_outer = smoothstep(0.0, 1.0, q_d * 0.35);
    vec3 q_col = q_g * q_bd * 2.0 * mix(1.0, outerBright, q_outer) + q_n * 0.35;
    q_col = sx_sat(q_col, glowSat) * glowColor.rgb * brightness * 1.1;
    if (expandBorders < 0.5) q_col *= sx_inside(uv);
{out_expr("q_src", "q_col")}}}"""
    params = (inputs_params() + [F("brightness", "Brightness", 0.8, 0, 20), C("glowColor", "Color", "#FFFFFF"),
                                 F("outerBright", "Outer Brightness", 1, 0, 10),
                                 F("glowSat", "Glow Saturation", 1, -2, 8)]
              + glow_head(0.8, 0, 0.4, extra_w=False, wxy=False, color=False)[1:]
              + [F("frequency", "Frequency", 8, 0, 100), F("freqRed", "Frequency Red", 1, 0, 10),
                 F("freqGreen", "Frequency Green", 1, 0, 10), F("freqBlue", "Frequency Blue", 1, 0, 10),
                 A("phase", "Phase", 0, -3600, 3600), F("phaseSpeed", "Phase Speed", 1, -20, 20),
                 F("phaseRed", "Phase Red", 0.2, -4, 4), F("phaseGreen", "Phase Green", 0.1, -4, 4),
                 F("phaseBlue", "Phase Blue", 0, -4, 4), F("twist", "Twist", 1, -20, 20),
                 E("show", "Show", SHOW_RT, 0), E("combine", "Combine", GLOW_COMB, 2)]
              + [p for p in light_tail() if p["id"] != "combine"])
    presets = [
        {"id": "spectral", "name": "Spectral Aura", "set": {"frequency": 12, "glowSat": 2.5}},
        {"id": "slow-pulse", "name": "Slow Pulse", "set": {"frequency": 4, "phaseSpeed": 0.3, "outerBright": 2}},
        {"id": "electric", "name": "Electric Halo", "set": {"glowColor": "#7FC8FF", "frequency": 20, "twist": 4,
                                                            "brightness": 1.4}},
        {"id": "warm-fire", "name": "Fire Aura", "set": {"phaseRed": 0, "phaseGreen": 0.15, "phaseBlue": 0.4,
                                                         "glowColor": "#FFB060", "frequency": 10}},
    ]
    return glow_fx("glow-aura", "SX Glow Aura", "S_GlowAura",
                   "Glow whose colour oscillates outward in interference bands: the distance from the glowing shapes "
                   "is recovered from the bloom itself, and each channel gets its own frequency and phase, so the "
                   "aura shimmers through the spectrum as Phase Speed runs; Twist bends the bands around the shape.",
                   params, glow_extract(), final, presets=presets)


def glow_darks():
    ex = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_t = max(threshold, 1e-3);
    vec3 q_k = clamp((q_t - q_tosrgb(clamp(q_s.rgb, 0.0, 1.0))) / q_t, 0.0, 1.0);
    vec3 q_d = q_k * q_k * (3.0 - 2.0 * q_k);
    q_d = mix(q_d, vec3(1.0 - q_c.a), clamp(fromAlpha, 0.0, 1.0)) * mix(1.0, q_c.a, 1.0 - clamp(fromAlpha, 0.0, 1.0));
    if (matteLayer_connected) q_d *= sx_matte(texture(matteLayer, aurea_layer_uv(uv)), 0, invertMatte > 0.5);
    return vec4(q_d, 0.0);
}}"""
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    if (int(show + 0.5) == 1) return vec4(vec3(1.0) - q_up(bme, uv).rgb, 1.0);
    vec3 q_d = bm_bloom(uv, gw_R() * {RXY}, 0.4).rgb * darkness * 3.0 * {atmo_expr()};
    q_d *= 1.0 - clamp(underSource, 0.0, 1.0) * q_src.a;
    float q_m = sx_l(q_d);
    q_d = max(mix(vec3(q_m), q_d, glowSat), 0.0);
    vec3 q_k = exp(-q_d * 1.6);
    vec4 q_bgc = bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(0.0);
    vec4 q_b = sx_base(q_src, q_bgc, bgLayer_connected, srcOpacity, bgBright);
    vec4 q_r = vec4(q_b.rgb * q_k, q_b.a);
    int q_o = int(opacityMode + 0.5);
    if (q_o == 0) q_r.a = 1.0;
    return q_r;
}}"""
    params = (inputs_params() + [F("darkness", "Darkness", 0.5, 0, 10), F("threshold", "Threshold", 0.5, 0, 1),
                                 F("glowSat", "Glow Saturation", 1, -2, 8), F("glowWidth", "Glow Width", 1, 0, 10),
                                 F("widthX", "Width X", 1, 0, 10), F("widthY", "Width Y", 1, 0, 10),
                                 B("subpixel", "Subpixel", True), F("fromAlpha", "Glow From Alpha", 0, 0, 1),
                                 F("underSource", "Glow Under Source", 0, 0, 1),
                                 F("srcOpacity", "Source Opacity", 1, 0, 1), F("bgBright", "Bg Brightness", 1, 0, 4),
                                 E("show", "Show", SHOW_RT, 0), B("invertMatte", "Invert Matte", False)]
              + atmo_params() + [opacity_param()])
    presets = [
        {"id": "shadow-bleed", "name": "Shadow Bleed", "set": {"darkness": 1.2, "glowWidth": 1.5}},
        {"id": "ink", "name": "Ink Spread", "set": {"darkness": 2.5, "threshold": 0.35, "glowWidth": 0.4}},
        {"id": "smoky", "name": "Smoky Darks", "set": {"atmoAmp": 1, "atmoFreq": 2.5, "darkness": 1}},
    ]
    return glow_fx("glow-darks", "SX Glow Darks", "S_GlowDarks",
                   "Dark glow: areas below the threshold spread outward over brighter areas and darken them "
                   "multiplicatively through the same 9-level pyramid, with saturation control of the darkening "
                   "colour, X/Y width, atmosphere and Background input.",
                   params, ex, final, aspect=ASPECT, presets=presets)


def glow_rings():
    final = f"""
vec3 gr_ring(vec2 uv, float q_R, float q_th) {{
    float q_in = mix(0.25, 0.92, clamp(1.0 - q_th, 0.0, 1.0));
    vec3 q_o = bm_bloom(uv, q_R, 0.15).rgb; vec3 q_i = bm_bloom(uv, q_R * q_in, 0.05).rgb;
    return max(q_o - q_i * 0.85, 0.0) / max(1.0 - q_in, 0.08) * 0.6;
}}
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    if (int(show + 0.5) == 1) return vec4(q_up(bme, uv).rgb, 1.0);
    float q_R = gw_R() * {RXY};
    vec3 q_w = max(vec3(widthRed, widthGreen, widthBlue), vec3(0.02)) * q_R;
    vec3 q_g = vec3(gr_ring(uv, q_w.r, thickRed).r, gr_ring(uv, q_w.g, thickGreen).g, gr_ring(uv, q_w.b, thickBlue).b);
    q_g *= glowColor.rgb * brightness * 6.0;
    if (expandBorders < 0.5) q_g *= sx_inside(uv);
{out_expr("q_src", "q_g")}}}"""
    params = (inputs_params() + glow_head(1, 0, 0.4, rgbw=(0.5, 0.75, 1.0))
              + [F("thickRed", "Thickness Red", 0.5, 0, 1), F("thickGreen", "Thickness Green", 0.5, 0, 1),
                 F("thickBlue", "Thickness Blue", 0.5, 0, 1), E("show", "Show", SHOW_RT, 0),
                 E("combine", "Combine", GLOW_COMB, 2)]
              + [p for p in light_tail() if p["id"] != "combine"])
    presets = [
        {"id": "halo-rings", "name": "Halo Rings", "set": {"glowWidth": 0.8, "brightness": 1.5}},
        {"id": "thin-prism", "name": "Thin Prism Rings", "set": {"thickRed": 0.15, "thickGreen": 0.15, "thickBlue": 0.15,
                                                                  "brightness": 2.5}},
        {"id": "mono", "name": "Mono Ring", "set": {"widthRed": 1, "widthGreen": 1, "widthBlue": 1, "glowColor": "#FFE2B0"}},
    ]
    return glow_fx("glow-rings", "SX Glow Rings", "S_GlowRings",
                   "Glow made of rings around the bright shapes: each channel is a difference of two pyramid "
                   "blooms, so the ring radius follows the red, green and blue widths and Thickness sets how much "
                   "of the inside is filled. Smooth at any size.",
                   params, glow_extract(), final, aspect=ASPECT, presets=presets)


def glow_noise():
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    if (int(show + 0.5) == 1) return vec4(q_up(bme, uv).rgb, 1.0);
    vec2 q_f = sx_fc(uv) * max(noiseFreq, 0.1) * 0.25 * vec2(1.0, max(noiseRelY, 0.02));
    vec2 q_sh = noiseShift * 4.0 + spreadSpeed * aurea.time.x * max(noiseFreq, 0.1) * 0.25;
    vec3 q_p = vec3(q_f - q_sh, noiseSeed * 7.3);
    vec2 q_wv = vec2(q_fbm(q_p, 3, 0.5, 2.0), q_fbm(q_p + vec3(4.7, 1.3, 2.1), 3, 0.5, 2.0));
    float q_R = gw_R() * {RXY};
    vec2 q_o = aurea_px_to_uv(q_wv * q_R * 0.35 * min(noiseAmp, 2.0));
    vec3 q_w = max(vec3(widthRed, widthGreen, widthBlue), vec3(0.01)) * q_R;
    vec3 q_g = vec3(bm_bloom(uv + q_o, q_w.r, 0.45).r, bm_bloom(uv + q_o, q_w.g, 0.45).g, bm_bloom(uv + q_o, q_w.b, 0.45).b);
    float q_n = q_fbm01(q_p + vec3(q_wv * 0.7, 0.0), 5);
    q_g *= max(mix(1.0, q_n * q_n * 3.2, clamp(noiseAmp, 0.0, 1.0)) * (1.0 + max(noiseAmp - 1.0, 0.0) * (q_n - 0.5)), 0.0);
    q_g *= glowColor.rgb * brightness * 1.6;
    if (expandBorders < 0.5) q_g *= sx_inside(uv);
{out_expr("q_src", "q_g")}}}"""
    params = (inputs_params() + glow_head(2, 0.5, 0.4)
              + [F("noiseAmp", "Noise Amplitude", 1, 0, 4), F("noiseFreq", "Noise Frequency", 40, 0.1, 400),
                 F("noiseRelY", "Noise Freq Rel Y", 1, 0.02, 20), F("noiseSeed", "Noise Seed", 0.123, 0, 100),
                 {"id": "noiseShift", "type": "point", "label": "Noise Shift", "default": [0, 0]},
                 {"id": "spreadSpeed", "type": "point", "label": "Spread Speed", "default": [0.1, 0]},
                 E("show", "Show", SHOW_RT, 0), E("combine", "Combine", GLOW_COMB, 2),
                 E("edgeMode", "Edge Mode", ["Transparent", "Reflect"], 1)]
              + [p for p in light_tail() if p["id"] != "combine"])
    presets = [
        {"id": "smoke", "name": "Smoky Glow", "set": {"noiseFreq": 20, "noiseAmp": 1.2, "glowWidth": 0.7}},
        {"id": "fine-grit", "name": "Fine Grit", "set": {"noiseFreq": 120, "noiseAmp": 0.8}},
        {"id": "wind", "name": "Wind Streaks", "set": {"noiseRelY": 6, "spreadSpeed": [0.4, 0], "noiseAmp": 1.5}},
    ]
    return glow_fx("glow-noise", "SX Glow Noise", "S_GlowNoise",
                   "Glow broken up by drifting fractal noise: the bloom is displaced by a flow field and modulated "
                   "by a second noise with adjustable frequency, vertical ratio, shift and spread speed, keeping the "
                   "per-channel widths and composite controls of SX Glow.",
                   params, glow_extract(em="int(edgeMode + 0.5)"), final, aspect=ASPECT, presets=presets)


# ================================================================ glints
def ray15(g, p, src, dir_expr, len_expr, lam_expr, active, norm, prev=None, scale=0.5, fn=None, extra=(), prelude=""):
    """One-sided exponential ray in 2 passes: 225 positions with sub-steps, exact weights; per-channel decay
    lam_expr (vec3, per ray length). The second pass adds norm * ray to the previous ray's sum (prev)."""
    rd = f"{fn}(uv - aurea_px_to_uv(q_d * q_o))" if fn else f"texture({src}, uv - aurea_px_to_uv(q_d * q_o))"
    g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    vec3 q_lam = ({lam_expr}) / q_l;
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        for (int q_s = 0; q_s < 3; ++q_s) {{
            float q_o = (float(q_k) + (float(q_s) + q_j) / 3.0) * q_u;
            vec3 q_w = exp(-q_lam * q_o);
            vec4 q_c = {rd};
            q_acc += vec4(q_c.rgb * q_w, q_c.a * q_w.g);
        }}
    }}
    return q_acc / 3.0;
}}""", f"{p}a", scale, [src] + list(extra))
    prd = f"texture({prev}, uv)" if prev else "vec4(0.0)"
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_prev = {prd};
    if (!({active})) return q_prev;
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    vec3 q_lam = ({lam_expr}) / q_l;
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        float q_o = float(q_k) * 15.0 * q_u;
        vec3 q_w = exp(-q_lam * q_o);
        vec4 q_c = texture({p}a, uv - aurea_px_to_uv(q_d * q_o));
        q_acc += vec4(q_c.rgb * q_w, q_c.a * q_w.g);
    }}
    return q_prev + q_acc * ({norm});
}}""", f"{p}b", scale, [f"{p}a"] + ([prev] if prev else []))
    return f"{p}b"


def cray15(g, p, src, dir_expr, len_expr, lam, omega_expr, active, norm, prev=None, scale=0.5, fn=None, extra=(),
           prelude=""):
    """Luma ray carrying e^((-lam + i w) x): output (base, real, imag, base * e^(-mu x))."""
    rd = f"{fn}(uv - aurea_px_to_uv(q_d * q_o))" if fn else f"texture({src}, uv - aurea_px_to_uv(q_d * q_o))"
    g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    if (!({active})) return vec4(0.0);
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    float q_lam = ({lam}) / q_l; float q_om = ({omega_expr}) / q_l; float q_mu = 8.0 / q_l;
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        for (int q_s = 0; q_s < 3; ++q_s) {{
            float q_o = (float(q_k) + (float(q_s) + q_j) / 3.0) * q_u;
            float q_e = exp(-q_lam * q_o); float q_ph = q_om * q_o;
            float q_y = dot({rd}.rgb, vec3(0.2126, 0.7152, 0.0722));
            q_acc += q_y * q_e * vec4(1.0, cos(q_ph), sin(q_ph), exp(-q_mu * q_o));
        }}
    }}
    return q_acc / 3.0;
}}""", f"{p}a", scale, [src] + list(extra))
    prd = f"texture({prev}, uv)" if prev else "vec4(0.0)"
    g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_prev = {prd};
    if (!({active})) return q_prev;
    vec2 q_d = {dir_expr};
    float q_l = max({len_expr}, 0.5); float q_u = q_l / 225.0;
    float q_lam = ({lam}) / q_l; float q_om = ({omega_expr}) / q_l; float q_mu = 8.0 / q_l;
    vec4 q_acc = vec4(0.0);
    for (int q_k = 0; q_k < 15; ++q_k) {{
        float q_o = float(q_k) * 15.0 * q_u;
        float q_e = exp(-q_lam * q_o); float q_cs = cos(q_om * q_o); float q_sn = sin(q_om * q_o);
        vec4 q_v = texture({p}a, uv - aurea_px_to_uv(q_d * q_o));
        q_acc += q_e * vec4(q_v.x, q_v.y * q_cs - q_v.z * q_sn, q_v.y * q_sn + q_v.z * q_cs, q_v.w * exp(-q_mu * q_o));
    }}
    return q_prev + q_acc * ({norm});
}}""", f"{p}b", scale, [f"{p}a"] + ([prev] if prev else []))
    return f"{p}b"


AXES = [("X", "brightX", "sizeX", 0.0), ("Y", "brightY", "sizeY", 90.0),
        ("D1", "brightD1", "sizeD1", 45.0), ("D2", "brightD2", "sizeD2", 135.0)]


def glint(rainbow):
    g = G()
    ex = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = q_downk(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_mt = int(matteType + 0.5) == 2 ? 2.0 : (int(matteType + 0.5) == 1 ? 1.0 : 0.0);
    vec3 q_col = sx_thr(q_s.rgb, threshold, thrAdd.rgb) * q_c.a;
    q_col = mix(q_col, vec3(q_c.a), clamp(fromAlpha, 0.0, 1.0));
    if (matteLayer_connected) q_col *= sx_matte(texture(matteLayer, aurea_layer_uv(uv)), int(q_mt), invertMatte > 0.5);
    return vec4(max(q_col, 0.0), 0.0);
}}"""
    g.add(ex, "se", 0.5)
    tb = gauss_hv(g, "tb", "se", "thrBlur * 0.02 * aurea.layer.x", 0.5)
    cov = gauss_hv(g, "co", tb, "max(size * 0.05 * aurea.layer.x * 0.08, 1.0)", 0.25, src_scale=0.5)
    pre = f"""
vec4 gx_src(vec2 q_uv) {{
    vec4 q_c = texture({tb}, q_uv);
    float q_b = dot(texture({cov}, q_uv).rgb, vec3(0.2126, 0.7152, 0.0722));
    return q_c / (1.0 + 6.0 * q_b);
}}
"""
    unit = "(size * 0.05 * aurea.layer.x)"
    if rainbow:
        maxs = "1.0"
        lam = "4.0"
    else:
        maxs = "max(max(sizeRed, sizeGreen), max(sizeBlue, 0.02))"
        lam = f"(4.0 * {maxs} / max(vec3(sizeRed, sizeGreen, sizeBlue), vec3(0.02)))"
    prev = None
    for ax, bid, sid, deg in AXES:
        for sgn in (1, -1):
            if ax.startswith("D"):
                other = 135.0 if deg == 45.0 else 45.0
                angle = f"radians(swapDiag > 0.5 ? {other:.1f} : {deg:.1f})"
            else:
                angle = f"radians({deg:.1f})"
            dirx = f"({sgn:.1f} * vec2(cos({angle}), -sin({angle})))"
            ln = f"({unit} * {sid} * {maxs})"
            active = f"({bid} > 0.0 && {sid} > 0.0 && size > 0.0)"
            norm = f"({bid} * 4.0 / 225.0 / (1.0 - exp(-4.0)) * sqrt(max({ln}, 1.0) / 60.0))"
            p = f"g{ax}{'p' if sgn > 0 else 'n'}"
            if rainbow:
                prev = cray15(g, p, tb, dirx, ln, lam, "(6.2831853 * shiftOut * 1.5)", active, norm, prev,
                              fn="gx_src", extra=[cov], prelude=pre)
            else:
                prev = ray15(g, p, tb, dirx, ln, lam, active, norm, prev, fn="gx_src", extra=[cov], prelude=pre)
    bl = gauss_hv(g, "gb", prev, "blurGlint * 0.02 * aurea.layer.x", 0.5)
    if rainbow:
        col = f"""
    vec4 q_v = blurGlint > 0.0 ? q_up({bl}, uv) : q_up({prev}, uv);
    float q_wc = clamp(q_v.w / max(q_v.x, 1e-6), 0.0, 1.0);
    vec3 q_dd = 6.2831853 * (vec3(0.0 + shiftRed, 0.3333, 0.6667 + shiftBlue) + hueShift);
    vec3 q_g = max(q_v.x * vec3(0.55) + (1.0 - q_wc * 0.7) * 2.2 * (q_v.y * cos(q_dd) - q_v.z * sin(q_dd)), 0.0);
    q_g *= scaleColors.rgb;"""
    else:
        col = f"""
    vec4 q_v = blurGlint > 0.0 ? q_up({bl}, uv) : q_up({prev}, uv);
    vec3 q_g = sx_hue(q_v.rgb, hueShift) * scaleColors.rgb;"""
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
{col}
    q_g *= brightness * 1.5;
    if (expandBorders < 0.5) q_g *= sx_inside(uv);
{out_expr("q_src", "q_g", combine_opts=None, light_bg=False)}}}"""
    params = (inputs_params()
              + [F("brightness", "Brightness", 1, 0, 20),
                 F("hueShift", "Hue Shift", 0, -4 if rainbow else -1, 4 if rainbow else 1),
                 C("scaleColors", "Scale Colors", "#FFFFFF"),
                 F("brightX", "Brightness X", 1, 0, 10), F("brightY", "Brightness Y", 1, 0, 10),
                 F("brightD1", "Brightness Diag1", 1, 0, 10), F("brightD2", "Brightness Diag2", 1, 0, 10),
                 F("threshold", "Threshold", 0.7, 0, 4), C("thrAdd", "Threshold Add Color", "#000000"),
                 F("thrBlur", "Threshold Blur", 0.0896, 0, 2), F("size", "Size", 2, 0, 20),
                 F("sizeX", "Size X", 1, 0, 10), F("sizeY", "Size Y", 1, 0, 10),
                 F("sizeD1", "Size Diag1", 0.75, 0, 10), F("sizeD2", "Size Diag2", 0.75, 0, 10)]
              + ([F("shiftOut", "Shift Out", 1, -10, 10), F("shiftRed", "Shift Red", 0.3, -2, 2),
                  F("shiftBlue", "Shift Blue", -0.3, -2, 2)] if rainbow else
                 [F("sizeRed", "Size Red", 0.5, 0, 10), F("sizeGreen", "Size Green", 1, 0, 10),
                  F("sizeBlue", "Size Blue", 1.5, 0, 10)])
              + [F("blurGlint", "Blur Glint", 0, 0, 2)]
              + [p for p in light_tail(word="Glint", combine=None, light_bg=False, matte_type=True)]
              + [B("swapDiag", "Swap Diagonals", False)])
    presets = [
        {"id": "cross", "name": "Cross Star", "set": {"brightD1": 0, "brightD2": 0, "size": 3}},
        {"id": "sparkle", "name": "Fine Sparkle", "set": {"size": 1, "threshold": 0.85, "brightness": 2}},
        {"id": "long-x", "name": "Long Horizontal", "set": {"sizeX": 3, "brightY": 0.3, "brightD1": 0.2, "brightD2": 0.2}},
        {"id": "soft", "name": "Soft Glints", "set": {"blurGlint": 0.15, "brightness": 1.5}},
    ]
    if rainbow:
        presets.append({"id": "prism", "name": "Prism Spread", "set": {"shiftOut": 2.5, "shiftRed": 0.6, "shiftBlue": -0.6}})
    slug, name, orig = ("glint-rainbow", "SX Glint Rainbow", "S_GlintRainbow") if rainbow else ("glint", "SX Glint", "S_Glint")
    desc = ("Star glints on highlights with the spectrum running along every ray: a complex exponential is carried "
            "through the exact two-pass ray kernel, so colour bands stay smooth at any size. Four two-sided axes "
            "(X, Y, two diagonals) with their own brightness and size, Shift Out / Red / Blue spread the spectrum, "
            "threshold blur and glint blur.") if rainbow else \
           ("Star glints on highlights: four two-sided ray axes (X, Y, two diagonals) with their own brightness and "
            "size, exact exponential falloff over 225 positions (no ghost copies at any length), per-channel ray "
            "size for chromatic tips, hue shift, threshold blur, glint blur and large-highlight compression so "
            "bright areas do not turn into bars.")
    return fx(slug, name, orig, "Lighting", desc, params, passes=g.final(final, [prev, bl]), margin=480,
              presets=presets)


# ================================================================ rays
SHIM = r"""
float rs_shim(vec2 uv) {
    if (shimmerAmp <= 0.0) return 1.0;
    vec2 q_rel = sx_px(uv) - sx_px(center);
    float q_an = atan(q_rel.y, q_rel.x);
    vec2 q_o = shimmerShift * 3.0 + shimmerSpeed * aurea.time.x;
    float q_f = max(shimmerFreq, 0.1) * 0.12;
    float q_n = q_fbm(vec3(cos(q_an) * q_f + q_o.x, sin(q_an) * q_f + q_o.y, shimmerSeed * 13.0), 3, 0.55, 2.0);
    return max(1.0 + shimmerAmp * q_n * 2.2, 0.0);
}
vec4 rs_read(vec2 uv) {
    int q_r = int(raysRes + 0.5);
    if (q_r == 0) return q_downk(aurea_source, uv);
    vec2 q_t = aurea_px_to_uv(vec2(q_r == 1 ? 1.0 : 2.0));
    return 0.25 * (q_downk(aurea_source, uv + q_t * vec2(-1.0, -1.0)) + q_downk(aurea_source, uv + q_t * vec2(1.0, -1.0))
                 + q_downk(aurea_source, uv + q_t * vec2(-1.0, 1.0)) + q_downk(aurea_source, uv + q_t * vec2(1.0, 1.0)));
}
float rs_matte(vec2 uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_l = aurea_layer_uv(uv); float q_r = blurMatte * 0.02;
    vec3 q_acc = vec3(0.0);
    for (int q_k = 0; q_k < 9; ++q_k) {
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt(float(q_k) / 9.0);
        q_acc += sx_matte(texture(matteLayer, q_l + vec2(cos(q_a), sin(q_a)) * q_rr), int(matteType + 0.5), invertMatte > 0.5);
    }
    return sx_l(q_acc / 9.0) ;
}
"""


def zoom3(g, p, src, prelude, taps=16, scale=0.5):
    """Signed geometric zoom accumulation toward `center` in 3 passes, per-channel length, reverse rays and
    outer bias (reads rays params raysLength, lengthRed/Green/Blue, reverseRays, biasOuter)."""
    for n in range(3):
        inp = src if n == 0 else f"{p}{n - 1}"
        frac = 1.0 / (taps ** n)
        t0 = "(-q_rv / (1.0 + q_rv))" if n == 0 else "0.0"
        g.add(prelude + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_c = aurea_layer_uv(center);
    vec2 q_lp = aurea_layer_uv(uv);
    float q_rv = max(reverseRays, 0.0);
    vec3 q_lc = max(vec3(lengthRed, lengthGreen, lengthBlue), 0.0);
    vec3 q_a = clamp(raysLength, -5.0, 3.0) * 1.35 * (1.0 + q_rv) * {frac:.8f} * q_lc;
    bool q_same = abs(q_lc.r - q_lc.g) + abs(q_lc.g - q_lc.b) < 1e-4;
    float q_j = {"q_jit0()" if n == 0 else "0.5"};
    float q_t0 = {t0};
    vec4 q_acc = vec4(0.0); float q_ws = 0.0;
    for (int q_i = 0; q_i < {taps}; ++q_i) {{
        float q_t = q_t0 + (float(q_i) + q_j) / {float(taps):.1f};
        float q_w = {"max(mix(1.0, 2.0 * clamp(q_t, 0.0, 1.0), clamp(biasOuter, 0.0, 1.0)), 0.02) * exp(-2.2 * abs(q_t) * (1.0 - clamp(biasOuter, 0.0, 1.0)))" if n == 0 else "1.0"};
        vec4 q_s;
        if (q_same) q_s = texture({inp}, aurea_uv_from_layer(q_c + (q_lp - q_c) * exp(-q_a.g * q_t)));
        else {{
            vec4 q_g = texture({inp}, aurea_uv_from_layer(q_c + (q_lp - q_c) * exp(-q_a.g * q_t)));
            q_s = vec4(texture({inp}, aurea_uv_from_layer(q_c + (q_lp - q_c) * exp(-q_a.r * q_t))).r, q_g.g,
                       texture({inp}, aurea_uv_from_layer(q_c + (q_lp - q_c) * exp(-q_a.b * q_t))).b, q_g.a);
        }}
        q_acc += q_s * q_w; q_ws += {"mix(q_w, 0.62, 1.0 - clamp(biasOuter, 0.0, 1.0))" if n == 0 else "q_w"};
    }}
    return q_acc / q_ws;
}}""", f"{p}{n}", scale, [inp] if inp != "aurea_source" else None)
    return f"{p}2"


def ray_core(word_bright="raysBright", dark=False):
    ps = [PT("center", "Center", (0.5, 0.5)), F("raysLength", "Rays Length", 0.25, -5, 3),
          F("lengthRed", "Length Red", 1, 0, 4), F("lengthGreen", "Length Green", 1, 0, 4),
          F("lengthBlue", "Length Blue", 1, 0, 4), F("reverseRays", "Reverse Rays", 0, 0, 4)]
    return ps


def ray_tail_params():
    return ([F("shimmerAmp", "Shimmer Amp", 0.5, 0, 4), F("shimmerFreq", "Shimmer Freq", 40, 0.1, 400),
             F("shimmerSeed", "Shimmer Seed", 0.123, 0, 100),
             {"id": "shimmerShift", "type": "point", "label": "Shimmer Shift", "default": [0, 0]},
             {"id": "shimmerSpeed", "type": "point", "label": "Shimmer Speed", "default": [0, 0]}]
            + [p for p in atmo_params() if p["id"] != "atmoSeed"])


def rays_common_final(g, ex, extra_body, params, slug, name, orig, desc, presets, extra_in=()):
    g.add(ex, "rx", 0.5)
    out = zoom3(g, "rz", "rx", "")
    bl = gauss_hv(g, "rb", out, "blurRays * 0.02 * aurea.layer.x", 0.5,
                  aspect="0.5 * log(max(blurRel.x, 0.02) / max(blurRel.y, 0.02))")
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_r = blurRays > 0.0 ? q_up({bl}, uv) : q_up({out}, uv);
    float q_at = sx_atmo(uv, atmoAmp, atmoFreq, atmoDetail, 0.123, atmoSpeed);
{extra_body}}}"""
    return fx(slug, name, orig, "Lighting", desc, params, passes=g.final(final, [out, bl] + list(extra_in)), margin=320,
              presets=presets)


def rays():
    ex = SHIM + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = rs_read(uv);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_m = rs_matte(uv);
    vec3 q_col;
    if (int(raysMode + 0.5) == 1) {{
        float q_l = q_tosrgb(vec3(sx_l(clamp(q_s.rgb, 0.0, 1.0)))).r;
        float q_d = clamp((max(threshold, 1e-3) - q_l) / max(threshold, 1e-3), 0.0, 1.0) * q_c.a;
        q_col = vec3(q_d * q_d);
    }} else {{
        vec3 q_t = sx_thr(q_s.rgb, threshold, thrAdd.rgb);
        q_col = mix(vec3(sx_l(q_t)), q_t, useChroma) * q_c.a;
        q_col = mix(q_col, vec3(q_c.a), clamp(fromAlpha, 0.0, 1.0));
    }}
    q_col *= q_m * rs_shim(uv);
    return vec4(max(q_col, 0.0), 0.0);
}}"""
    body = f"""
    if (int(raysMode + 0.5) == 1) {{
        float q_k = clamp(sx_l(q_r.rgb) * raysDarkness * 1.2 * q_at, 0.0, 1.0);
        q_k *= 1.0 - clamp(underSource, 0.0, 1.0) * q_src.a;
        vec4 q_bgc = bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(0.0);
        vec4 q_b = sx_base(q_src, q_bgc, bgLayer_connected, srcOpacity, bgBright);
        vec4 q_o = vec4(mix(q_b.rgb, darkColor.rgb * q_b.a, q_k), q_b.a);
        if (int(opacityMode + 0.5) == 0) q_o.a = 1.0;
        return q_o;
    }}
    vec3 q_g = q_r.rgb * raysColor.rgb * raysBright * 1.5 * q_at;
{out_expr("q_src", "q_g", combine_opts=None, light_bg=False)}"""
    params = (inputs_params()
              + [E("raysMode", "Mode", ["Light Rays", "Dark Rays"], 0)] + ray_core()
              + [vis(F("raysBright", "Rays Brightness", 3, 0, 20), "raysMode", 0),
                 vis(F("raysDarkness", "Rays Darkness", 3, 0, 20), "raysMode", 1),
                 F("blurRays", "Blur Rays", 0, 0, 2),
                 {"id": "blurRel", "type": "point", "label": "Blur Rays Rel", "default": [1, 1]},
                 vis(C("raysColor", "Rays Color", "#FFFFFF"), "raysMode", 0),
                 vis(C("darkColor", "Rays Color", "#000000"), "raysMode", 1),
                 F("biasOuter", "Bias Outer Bright", 0, 0, 1), E("raysRes", "Rays Res", ["Full", "Half", "Quarter"], 0),
                 F("threshold", "Threshold", 0.5, 0, 4), C("thrAdd", "Threshold Add Color", "#000000")]
              + ray_tail_params()
              + [F("affectAlpha", "Affect Alpha", 1, 0, 4), F("fromAlpha", "Rays From Alpha", 0, 0, 1),
                 F("underSource", "Rays Under Source", 0, 0, 1), F("srcOpacity", "Source Opacity", 1, 0, 1),
                 F("bgBright", "Bg Brightness", 1, 0, 4), F("useChroma", "Use Source Chroma", 1, 0, 2),
                 E("matteType", "Matte Type", ["Luma", "Color", "Alpha"], 0), F("blurMatte", "Blur Matte", 0, 0, 2),
                 B("invertMatte", "Invert Matte", False), opacity_param()])
    presets = [
        {"id": "god-rays", "name": "God Rays", "set": {"center": [0.5, 0.15], "raysLength": 0.5, "threshold": 0.6,
                                                       "raysColor": "#FFE4B8"}},
        {"id": "burst", "name": "Burst", "set": {"raysLength": 0.9, "shimmerAmp": 1.2, "raysBright": 4}},
        {"id": "prism", "name": "Prism Rays", "set": {"lengthRed": 1.25, "lengthBlue": 0.8, "raysLength": 0.5}},
        {"id": "shadow", "name": "Shadow Rays", "set": {"raysMode": 1, "raysLength": 0.4, "threshold": 0.3}},
        {"id": "outward", "name": "Outward Spray", "set": {"raysLength": -0.6, "raysBright": 2}},
    ]
    return rays_common_final(
        G(), ex, body, params, "rays", "SX Rays", "S_Rays",
        "Volumetric light rays from the bright (or, in Dark Rays mode, the dark) parts of the image: a 3-pass "
        "geometric zoom kernel (4096 effective samples, no steps at any length) with signed length, reverse rays, "
        "per-channel length for prismatic rays, outer bias, angular shimmer with shift and speed, ray blur with X/Y "
        "ratio, atmosphere, Background and Matte inputs.", presets)


def edge_rays():
    ex = SHIM + f"""
float er_l(vec2 q_uv) {{ vec4 q_c = texture(aurea_source, q_uv); return sx_l(q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0))) * q_c.a + (1.0 - q_c.a) * 0.0; }}
vec4 aurea_main(vec2 uv) {{
    float q_t = max(edgeThick * 0.05 * aurea.layer.x, 0.5);
    if (edgeSubpixel < 0.5) q_t = max(floor(q_t + 0.5), 1.0);
    vec2 q_e = aurea_px_to_uv(vec2(q_t));
    float q_c0 = er_l(uv);
    float q_gx = er_l(uv + vec2(q_e.x, 0.0)) - er_l(uv - vec2(q_e.x, 0.0));
    float q_gy = er_l(uv + vec2(0.0, q_e.y)) - er_l(uv - vec2(0.0, q_e.y));
    vec4 q_a0 = texture(aurea_source, uv);
    float q_ax = texture(aurea_source, uv + vec2(q_e.x, 0.0)).a - texture(aurea_source, uv - vec2(q_e.x, 0.0)).a;
    float q_ay = texture(aurea_source, uv + vec2(0.0, q_e.y)).a - texture(aurea_source, uv - vec2(0.0, q_e.y)).a;
    float q_g = max(length(vec2(q_gx, q_gy)), length(vec2(q_ax, q_ay))) * 0.5;
    float q_mean = 0.25 * (er_l(uv + vec2(q_e.x, 0.0)) + er_l(uv - vec2(q_e.x, 0.0)) + er_l(uv + vec2(0.0, q_e.y)) + er_l(uv - vec2(0.0, q_e.y)));
    float q_bright = smoothstep(-0.02, 0.02, q_c0 - q_mean + 0.01);
    float q_edge = smoothstep(0.02, 0.25, q_g) * edgeBright;
    vec4 q_s = aurea_unpremultiply(q_down(aurea_source, uv));
    vec3 q_col = mix(vec3(1.0), clamp(q_s.rgb, 0.0, 4.0), 0.7) * q_edge * mix(1.0, q_bright, darkRays);
    q_col = mix(q_col, vec3(q_a0.a * q_edge), clamp(fromAlpha, 0.0, 1.0));
    float q_m = rs_matte(uv) * rs_shim(uv);
    return vec4(max(q_col * q_m, 0.0), q_edge * (1.0 - q_bright) * darkRays * q_m);
}}"""
    body = f"""
    int q_sh = int(show + 0.5);
    if (q_sh == 1) {{ vec4 q_e = texture(rx, uv); return vec4(q_e.rgb, 1.0); }}
    vec3 q_g = q_r.rgb * raysColor.rgb * raysBright * 1.5 * q_at;
    if (q_sh == 2) return vec4(q_g, 1.0);
    vec4 q_bgc = bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(0.0);
    vec4 q_bs = sx_base(q_src, q_bgc, bgLayer_connected, srcOpacity, bgBright);
    q_bs.rgb *= 1.0 - clamp(q_r.a * raysBright * 1.5 * q_at, 0.0, 0.95);
    return sx_out(q_src, q_bs, q_g, 2, underSource, 0.0, affectAlpha, opacityMode);
"""
    params = (inputs_params() + ray_core()
              + [F("raysBright", "Rays Brightness", 2, 0, 20), F("blurRays", "Blur Rays", 0, 0, 2),
                 {"id": "blurRel", "type": "point", "label": "Blur Rays Rel", "default": [1, 1]},
                 C("raysColor", "Rays Color", "#FFFFFF"), B("darkRays", "Enable Dark Rays", False),
                 F("biasOuter", "Bias Outer Bright", 0, 0, 1), E("raysRes", "Rays Res", ["Full", "Half", "Quarter"], 0),
                 E("show", "Show", ["Result", "Edges", "Rays"], 0), F("edgeThick", "Edge Thickness", 0.022, 0, 1),
                 F("edgeBright", "Edge Brightness", 1, 0, 10), B("edgeSubpixel", "Edge Subpixel", True)]
              + ray_tail_params()
              + [F("affectAlpha", "Affect Alpha", 1, 0, 4), F("fromAlpha", "Rays From Alpha", 0, 0, 1),
                 F("underSource", "Rays Under Source", 0, 0, 1), F("srcOpacity", "Source Opacity", 1, 0, 1),
                 F("bgBright", "Bg Brightness", 1, 0, 4),
                 E("matteType", "Matte Type", ["Luma", "Color", "Alpha"], 0), F("blurMatte", "Blur Matte", 0, 0, 2),
                 B("invertMatte", "Invert Matte", False), opacity_param()])
    presets = [
        {"id": "title-burst", "name": "Title Burst", "set": {"raysLength": 0.6, "raysBright": 3, "raysColor": "#FFD9A0"}},
        {"id": "neon-edge", "name": "Neon Edges", "set": {"raysColor": "#38D6FF", "edgeThick": 0.04, "raysLength": 0.3}},
        {"id": "shadowed", "name": "Light and Shadow", "set": {"darkRays": True, "raysLength": 0.45}},
    ]
    g = G()
    return rays_common_final(
        g, ex, body, params, "edge-rays", "SX Edge Rays", "S_EdgeRays",
        "Rays cast from the luma and alpha edges of the layer through the same 4096-sample signed zoom kernel as "
        "SX Rays: edge thickness and brightness, optional dark rays from the dark side of each edge, per-channel "
        "length, reverse rays, shimmer, atmosphere and Show Edges / Rays views.", presets, extra_in=["rx"])


# ================================================================ Lens Flare
LENS_NAMES = ["Classic 35mm", "Anamorphic Blue", "Star Burst", "Hex Ghosts", "Warm Sun", "Rainbow Halo",
              "Space Glint", "Soft Glow"]
FLARE = SEG + DITHER + r"""
// lens table: A(core, glow, glowSize, rays) B(rayLen, rayThick, streak, streakLen) C(halo, haloR, hoop, ghosts)
// D(ghostKind, ghostSize, dispersion, blades) T tint
void lf_lens(int q_i, out vec4 q_A, out vec4 q_B, out vec4 q_C, out vec4 q_D, out vec3 q_T) {
    vec4 q_a[8] = vec4[8](vec4(1.0, 0.6, 1.0, 6.0), vec4(0.8, 0.5, 1.0, 0.0), vec4(1.2, 0.7, 1.2, 8.0), vec4(0.8, 0.4, 0.8, 6.0),
                          vec4(1.5, 1.2, 1.6, 12.0), vec4(1.0, 0.6, 1.0, 4.0), vec4(1.3, 0.3, 0.5, 4.0), vec4(1.0, 1.4, 2.0, 0.0));
    vec4 q_b[8] = vec4[8](vec4(1.0, 1.0, 0.3, 1.0), vec4(0.0, 1.0, 2.2, 3.0), vec4(1.6, 0.8, 0.1, 1.0), vec4(0.6, 1.0, 0.15, 1.0),
                          vec4(1.2, 0.7, 0.25, 1.2), vec4(0.8, 1.0, 0.2, 1.0), vec4(2.5, 0.6, 0.6, 2.0), vec4(0.0, 1.0, 0.0, 1.0));
    vec4 q_c[8] = vec4[8](vec4(0.4, 1.0, 0.25, 9.0), vec4(0.2, 1.0, 0.0, 7.0), vec4(0.2, 1.2, 0.1, 5.0), vec4(0.3, 1.0, 0.15, 14.0),
                          vec4(0.6, 1.4, 0.2, 6.0), vec4(0.8, 1.0, 0.8, 6.0), vec4(0.0, 1.0, 0.0, 3.0), vec4(0.3, 0.8, 0.0, 0.0));
    vec4 q_d[8] = vec4[8](vec4(0.0, 1.0, 1.0, 6.0), vec4(1.0, 0.8, 0.6, 0.0), vec4(0.0, 1.0, 0.8, 6.0), vec4(0.5, 1.2, 1.2, 6.0),
                          vec4(0.0, 1.0, 0.6, 7.0), vec4(1.0, 1.0, 1.5, 0.0), vec4(0.0, 0.6, 0.5, 5.0), vec4(0.0, 1.0, 0.0, 6.0));
    vec3 q_t[8] = vec3[8](vec3(1.0, 0.85, 0.7), vec3(0.5, 0.7, 1.0), vec3(1.0, 0.95, 0.9), vec3(1.0, 0.8, 0.6),
                          vec3(1.0, 0.7, 0.4), vec3(1.0, 1.0, 1.0), vec3(0.85, 0.9, 1.0), vec3(1.0, 1.0, 1.0));
    int q_k = clamp(q_i, 0, 7);
    q_A = q_a[q_k]; q_B = q_b[q_k]; q_C = q_c[q_k]; q_D = q_d[q_k]; q_T = q_t[q_k];
}
float lf_ngon(vec2 q_p, float q_r, float q_n, float q_rot) {
    if (q_n < 2.5) return length(q_p) - q_r;
    float q_a = atan(q_p.x, -q_p.y) - q_rot; float q_s = 6.2831853 / q_n;
    return cos(floor(0.5 + q_a / q_s) * q_s - q_a) * length(q_p) - q_r * cos(3.14159265 / q_n);
}
float lf_ring(float q_d, float q_r, float q_w) { float q_x = (q_d - q_r) / max(q_w, 1e-4); return exp(-q_x * q_x); }
float lf_occ(vec2 q_c) {
    int q_of = int(occFrom + 0.5);
    if (!matteLayer_connected || q_of == 0) return 1.0;
    float q_r = occSoft * 0.5; float q_acc = 0.0;
    for (int q_k = 0; q_k < 16; ++q_k) {
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt((float(q_k) + 0.5) / 16.0);
        vec4 q_m = texture(matteLayer, q_c + vec2(cos(q_a), sin(q_a) * aurea.layer.x / max(aurea.layer.y, 1.0)) * q_rr);
        float q_v = q_of == 2 ? q_m.a : sx_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
        q_acc += q_v;
    }
    float q_v = clamp(q_acc / 16.0, 0.0, 1.0);
    if (invertOcc > 0.5) q_v = 1.0 - q_v;
    return 1.0 - q_v;
}
vec3 lf_occcol(vec2 q_c) {
    if (!matteLayer_connected || useColor < 0.5) return vec3(1.0);
    vec4 q_m = texture(matteLayer, q_c);
    float q_v = int(occFrom + 0.5) == 2 ? q_m.a : sx_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
    vec3 q_s = clamp(aurea_unpremultiply(q_m).rgb, 0.0, 1.0);
    return mix(vec3(1.0), q_s / max(sx_mx(q_s), 0.05), clamp(q_v, 0.0, 1.0) * 0.6);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_A; vec4 q_B; vec4 q_C; vec4 q_D; vec3 q_T;
    lf_lens(int(lens + 0.5), q_A, q_B, q_C, q_D, q_T);
    vec2 q_px = sx_px(uv);
    vec2 q_H = sx_px(hotspot); vec2 q_P = sx_px(pivot);
    vec2 q_hl = aurea_layer_uv(hotspot);
    float q_W = aurea.layer.x;
    // triggers
    float q_tb = 1.0; float q_tw = 1.0;
    if (edgeWidth > 0.0) {
        vec2 q_o = abs(q_hl - 0.5) - 0.5;
        float q_de = max(q_o.x, q_o.y * aurea.layer.y / q_W);
        float q_x = (q_de - shiftOut * edgeWidth * 0.5) / max(edgeWidth * 0.5, 1e-3);
        float q_t = pow(clamp(1.0 - abs(q_x), 0.0, 1.0), 1.0 / max(edgeFalloff * 0.5, 0.01));
        if (oneWay > 0.5 && q_x > 0.0) q_t = 1.0;
        q_tb *= mix(1.0, edgeScaleBright, q_t); q_tw *= mix(1.0, edgeScaleWidths, q_t);
    }
    if (centerRadius > 0.0) {
        float q_r = length(q_H - q_P) / q_W;
        float q_t = pow(clamp(1.0 - q_r / centerRadius, 0.0, 1.0), max(centerFalloff, 0.01));
        q_tb *= mix(1.0, centerScaleBright, q_t); q_tw *= mix(1.0, centerScaleWidths, q_t);
    }
    float q_vis = lf_occ(q_hl);
    q_tb *= q_vis; q_tw *= mix(occScaleWidths, 1.0, q_vis);
    q_tb *= mix(occScaleBright, 1.0, q_vis);
    float q_t = aurea.time.x;
    float q_fl = 1.0 + flickerAmp * mix(sin(q_t * flickerSpeed * 12.566), sl_vn(vec2(q_t * flickerSpeed * 6.0, 3.1), 7.0),
                                        clamp(flickerRand, 0.0, 1.0));
    q_tb *= max(q_fl, 0.0);
    float q_u = q_W * 0.01 * max(scaleWidths, 0.01) * q_tw;
    float q_aa = sx_fp() + blurFlare * q_W * 0.02;
    vec2 q_sq = vec2(1.0, 1.0 / max(relHeights, 0.02));
    vec2 q_d = (q_px - q_H) * q_sq; float q_dl = length(q_d);
    float q_ang = atan(q_d.y, q_d.x);
    vec3 q_hot = vec3(0.0); vec3 q_oth = vec3(0.0);
    // core and glow
    float q_cr = q_u * 0.6 * q_A.x;
    q_hot += vec3(1.0) * exp(-q_dl * q_dl / max(q_cr * q_cr + q_aa * q_aa, 1e-3)) * 2.5 * q_A.x;
    float q_gs = q_u * 8.0 * q_A.z;
    q_hot += q_T * q_A.y * (0.6 / (1.0 + q_dl * q_dl / (q_gs * q_gs)) + 0.4 * exp(-q_dl / (q_gs * 2.5)));
    // rays
    float q_nr = floor(q_A.w * raysNumScale + 0.5);
    if (q_nr > 0.5 && raysBright > 0.0) {
        float q_rl = q_u * 26.0 * q_B.x * raysLength;
        float q_sp = 0.0;
        for (int q_k = 0; q_k < 32; ++q_k) {
            if (float(q_k) >= q_nr) break;
            float q_a0 = radians(raysRotate) + float(q_k) * 6.2831853 / q_nr;
            float q_da = abs(mod(q_ang - q_a0 + 3.14159265, 6.2831853) - 3.14159265);
            float q_wd = (q_u * 0.25 * q_B.y * raysThickness + q_aa) / max(q_dl, 1.0);
            q_sp += exp(-q_da * q_da / (q_wd * q_wd)) * (mod(float(q_k), 2.0) < 0.5 ? 1.0 : 0.55);
        }
        float q_fine = pow(q_noise01(vec3(cos(q_ang) * 22.0, sin(q_ang) * 22.0, 4.2 + lens)), 6.0) * 1.2;
        q_hot += q_T * (q_sp + q_fine * 0.4) * exp(-q_dl / max(q_rl, 1.0)) * smoothstep(0.0, q_u * 0.5, q_dl) * raysBright;
    }
    // horizontal streak
    if (q_B.z > 0.0) {
        float q_ra = radians(raysRotate);
        vec2 q_sr = vec2(q_d.x * cos(q_ra) + q_d.y * sin(q_ra), -q_d.x * sin(q_ra) + q_d.y * cos(q_ra));
        float q_sw = q_u * 0.3 * raysThickness + q_aa * 0.5; float q_sl = q_u * 45.0 * q_B.w * raysLength;
        float q_st = exp(-abs(q_sr.y) / q_sw) * (exp(-abs(q_sr.x) / q_sl) + 0.35 * exp(-abs(q_sr.x) / (q_sl * 0.12)));
        vec3 q_scol = int(lens + 0.5) == 1 ? vec3(0.3, 0.55, 1.0) : q_T;
        q_hot += q_scol * q_st * q_B.z * raysBright;
    }
    // dispersive halo
    if (q_C.x > 0.0) {
        float q_hr = q_u * 20.0 * q_C.y;
        vec3 q_halo = vec3(lf_ring(q_dl, q_hr * 1.05, q_u * 1.6 + q_aa), lf_ring(q_dl, q_hr, q_u * 1.6 + q_aa),
                           lf_ring(q_dl, q_hr * 0.95, q_u * 1.6 + q_aa));
        q_hot += q_halo * 0.25 * q_C.x;
    }
    // ghosts along the hotspot -> pivot axis
    vec2 q_ax = q_P - q_H;
    if (int(performance + 0.5) == 0) {
        int q_ng = int(q_C.w + 0.5);
        for (int q_i = 0; q_i < 16; ++q_i) {
            if (q_i >= q_ng) break;
            vec3 q_h = q_hash3(vec3(float(q_i), lens * 5.0 + 1.0, 11.0));
            float q_tk = mix(-0.5, 2.3, q_h.x);
            float q_rk = q_u * mix(0.8, 7.5, q_h.y * q_h.y) * q_D.y * otherWidth;
            vec2 q_gd = (q_px - (q_H + q_ax * q_tk)) * q_sq;
            bool q_ring = q_D.x > 0.75 || (q_D.x > 0.25 && q_h.z > 0.5);
            vec3 q_gc = mix(0.55 + 0.45 * cos(6.2831853 * (vec3(0.0, 0.33, 0.67) + q_h.z * 1.7 + lens * 0.13)), q_T, 0.35);
            vec3 q_g = vec3(0.0);
            float q_ew = max(q_u * 0.12, q_aa);
            for (int q_c = 0; q_c < 3; ++q_c) {
                float q_sc = 1.0 + (float(q_c) - 1.0) * 0.05 * q_D.z;
                float q_sd = lf_ngon(q_gd, q_rk * q_sc, q_D.w, radians(raysRotate) + q_h.x * 0.5);
                float q_fill = 1.0 - smoothstep(-q_ew, q_ew, q_sd);
                float q_edge = exp(-q_sd * q_sd / (q_ew * q_ew * 2.0));
                q_g[q_c] = q_ring ? q_edge * 0.8 + q_fill * 0.06 : q_fill * (0.3 + 0.7 * smoothstep(-q_rk, 0.0, q_sd)) + q_edge * 0.25;
            }
            q_oth += q_gc * q_g * (0.07 + 0.12 * q_h.y);
        }
        if (q_C.z > 0.0) {
            vec2 q_rp = q_H + q_ax * 1.6; float q_rr = length((q_px - q_rp) * q_sq); float q_R = q_u * 30.0 * otherWidth;
            vec3 q_rb = q_spectrum(clamp((q_rr - q_R) / (q_u * 4.0) * 0.5 + 0.5, 0.0, 1.0)) * 2.0;
            q_oth += q_rb * lf_ring(q_rr, q_R, q_u * 2.0 + q_aa) * 0.1 * q_C.z;
        }
    }
    vec3 q_col = q_hot * hotspotBright * hotspotColor.rgb + q_oth * otherBright * otherColor.rgb;
    // diffraction glow on occluder edges near the hotspot
    if (diffGlow > 0.0 && matteLayer_connected) {
        vec2 q_l = aurea_layer_uv(uv); vec2 q_e = vec2(glowWidth * 0.01);
        float q_m0 = texture(matteLayer, q_l).a;
        float q_gx = texture(matteLayer, q_l + vec2(q_e.x, 0.0)).a - texture(matteLayer, q_l - vec2(q_e.x, 0.0)).a;
        float q_gy = texture(matteLayer, q_l + vec2(0.0, q_e.y)).a - texture(matteLayer, q_l - vec2(0.0, q_e.y)).a;
        float q_ed = clamp(length(vec2(q_gx, q_gy)), 0.0, 1.0);
        q_col += glowColor.rgb * q_ed * diffGlow * exp(-q_dl / max(glowRadius * q_W, 1.0)) * 2.0;
    }
    q_col *= flareColor.rgb * brightness * q_tb * sx_atmo(uv, atmoAmp, atmoFreq, atmoDetail, atmoSeed, atmoSpeed);
    q_col *= lf_occcol(q_hl);
    q_col = sx_hue(q_col, hueShift);
    q_col = sx_sat(q_col, saturation);
    q_col = pow(max(q_col, 0.0), vec3(1.0 / max(gamma, 0.1)));
    q_col = sl_dither(q_col);
    int q_cm = int[3](2, 1, 5)[clamp(int(combine + 0.5), 0, 2)];
    vec4 q_bs = vec4(q_src.rgb * bgBright, q_src.a);
    vec4 q_o = sx_out(q_src, q_bs, q_col, q_cm, 0.0, 0.0, affectAlpha, opacityMode);
    if (tintWhites > 0.5) {
        float q_l = max(sx_l(q_col), 1e-4);
        vec3 q_tn = clamp(q_col / q_l, 0.0, 2.0);
        q_o.rgb = min(q_o.rgb, vec3(1.0)) * mix(vec3(1.0), q_tn, clamp(q_l, 0.0, 1.0) * 0.5);
    }
    return q_o;
}
"""


def lens_flare():
    params = ([LI("matteLayer", "Matte"), E("lens", "Lens", LENS_NAMES, 0),
               F("scaleWidths", "Scale Widths", 1.15, 0, 10), F("relHeights", "Rel Heights", 1, 0, 10),
               A("raysRotate", "Rays Rotate", 0, -3600, 3600), PT("hotspot", "Hotspot", sp(-0.444, 0.176)),
               PT("pivot", "Pivot", sp(0, 0)), F("brightness", "Brightness", 1, 0, 20),
               C("flareColor", "Color", "#FFFFFF"), F("gamma", "Gamma", 1, 0.1, 5),
               F("saturation", "Saturation", 1, -2, 8), F("hueShift", "Hue Shift", 0, -4, 4),
               F("hotspotBright", "Hotspot Bright", 1, 0, 20), C("hotspotColor", "Hotspot Color", "#FFFFFF"),
               F("raysBright", "Rays Brightness", 1, 0, 20), F("raysNumScale", "Rays Num Scale", 1, 0, 4),
               F("raysLength", "Rays Length", 1, 0, 10), F("raysThickness", "Rays Thickness", 1, 0, 10),
               F("otherBright", "Other Brightness", 1, 0, 20), C("otherColor", "Other Color", "#FFFFFF"),
               F("otherWidth", "Other Width", 1, 0, 10)]
              + atmo_params()
              + [F("flickerAmp", "Flicker Amp", 0, 0, 4), F("flickerSpeed", "Flicker Speed", 1, 0, 20),
                 F("flickerRand", "Flicker Randomness", 0.6, 0, 1), F("blurFlare", "Blur Flare", 0, 0, 2),
                 F("bgBright", "Bg Brightness", 1, 0, 4),
                 E("combine", "Combine", ["Screen", "Add", "Flare Only"], 0), B("tintWhites", "Tint Bg Whites", False),
                 F("affectAlpha", "Affect Alpha", 1, 0, 4), F("edgeWidth", "Edge Width", 0.3, 0, 2),
                 F("edgeFalloff", "Edge Falloff", 2, 0.01, 10), F("shiftOut", "Shift Out", 0, -4, 4),
                 B("oneWay", "One Way", False), F("edgeScaleBright", "Edge Scale Brightness", 1.5, 0, 10),
                 F("edgeScaleWidths", "Edge Scale Widths", 1.2, 0, 10), F("centerRadius", "Center Radius", 0.3, 0, 2),
                 F("centerFalloff", "Center Falloff", 1, 0.01, 10),
                 F("centerScaleBright", "Center Scale Brightness", 1.5, 0, 10),
                 F("centerScaleWidths", "Center Scale Widths", 1.2, 0, 10),
                 F("occSoft", "Occlusion Softness", 0.0224, 0, 0.5),
                 E("occFrom", "Occlusion From", ["None", "Luma", "Alpha"], 2), B("invertOcc", "Invert Occlusion", False),
                 B("useColor", "Use Color", True), F("diffGlow", "Diffraction Glow", 0, 0, 10),
                 F("glowWidth", "Glow Width", 0.4, 0, 4),
                 C("glowColor", "Glow Color", "#FFFFFF"), F("glowRadius", "Glow Radius", 0.2, 0, 2),
                 F("occScaleBright", "Occlusion Scale Brightness", 1, 0, 10),
                 F("occScaleWidths", "Occlusion Scale Widths", 1, 0, 10),
                 E("performance", "Performance", ["full flare", "priority only"], 0), opacity_param()])
    presets = [{"id": f"lens-{i}", "name": n, "set": {"lens": i}} for i, n in enumerate(LENS_NAMES)]
    presets += [{"id": "edge-burst", "name": "Edge Burst", "set": {"hotspot": [0.97, 0.2], "edgeScaleBright": 3}},
                {"id": "flicker", "name": "Flickering Bulb", "set": {"flickerAmp": 0.4, "flickerSpeed": 3}}]
    return fx("lens-flare", "SX Lens Flare", "S_LensFlare", "Lighting",
              "Analytic lens flare with eight lens designs (core, glow, diffraction rays, streak, dispersive halo, "
              "aperture ghosts with chromatic fringes, rainbow hoop) on the hotspot to pivot axis. Hotspot and Other "
              "element groups, rays count / length / thickness, scale widths and relative heights, edge and center "
              "triggers, occlusion from a Matte input with diffraction glow, flicker, atmosphere, gamma, saturation, "
              "hue shift and Tint Bg Whites. Crisp at any resolution.",
              params, passes=G().final(FLARE), textures=T_BN,
              notes="The flare designer and AE 3D light / layer hotspots of the original are not reproduced; "
                    "Lens selects one of eight built-in designs.", presets=presets)


# ================================================================ spline helpers (zap, aurora)
SPLINE = r"""
int sp_n; vec2 sp_p[6];
void sp_build(vec2 q_s, vec2 q_e, vec4 q_en, vec2 q_c1, vec2 q_c2, vec2 q_c3, vec2 q_c4) {
    sp_n = 0; sp_p[sp_n++] = q_s;
    if (q_en.x > 0.5) sp_p[sp_n++] = q_c1;
    if (q_en.y > 0.5) sp_p[sp_n++] = q_c2;
    if (q_en.z > 0.5) sp_p[sp_n++] = q_c3;
    if (q_en.w > 0.5) sp_p[sp_n++] = q_c4;
    sp_p[sp_n++] = q_e;
}
vec2 sp_get(int q_i) { return sp_p[clamp(q_i, 0, sp_n - 1)]; }
// Centripetal-free uniform Catmull-Rom through the control points, q_t in [0, 1].
vec2 sp_at(float q_t) {
    float q_f = clamp(q_t, 0.0, 1.0) * float(sp_n - 1);
    int q_i = min(int(q_f), sp_n - 2); float q_u = q_f - float(q_i);
    vec2 q_p0 = q_i > 0 ? sp_get(q_i - 1) : 2.0 * sp_get(0) - sp_get(1);
    vec2 q_p1 = sp_get(q_i); vec2 q_p2 = sp_get(q_i + 1);
    vec2 q_p3 = q_i + 2 < sp_n ? sp_get(q_i + 2) : 2.0 * q_p2 - q_p1;
    float q_u2 = q_u * q_u; float q_u3 = q_u2 * q_u;
    return 0.5 * ((2.0 * q_p1) + (-q_p0 + q_p2) * q_u + (2.0 * q_p0 - 5.0 * q_p1 + 4.0 * q_p2 - q_p3) * q_u2
                  + (-q_p0 + 3.0 * q_p1 - 3.0 * q_p2 + q_p3) * q_u3);
}
"""


def path_params(start, end, cps, enabled):
    ps = [PT("startPt", "Start", sp(*start))]
    for k in range(4):
        ps.append(B(f"cp{k + 1}On", f"Point {k + 1} Enable", enabled[k]))
        ps.append(vis(PT(f"cp{k + 1}", f"Control Point {k + 1}", sp(*cps[k])), f"cp{k + 1}On", True))
    ps.append(PT("endPt", "End", sp(*end)))
    return ps


SP_BUILD = ("sp_build(sx_px(startPt), sx_px(q_end), vec4(cp1On, cp2On, cp3On, cp4On), sx_px(cp1), sx_px(cp2), "
            "sx_px(cp3), sx_px(cp4));")

# ================================================================ Zap
ZAP = SEG + SPLINE + MASK_FN + r"""
float zp_fbm(float q_x, float q_t, float q_s, int q_o) {
    float q_r = 0.0; float q_a = 0.5; float q_f = 1.0;
    for (int q_k = 0; q_k < 7; ++q_k) {
        if (q_k >= q_o) break;
        q_r += q_a * sl_vn(vec2(q_x * q_f, q_t * (1.0 + 0.7 * float(q_k))), q_s + float(q_k) * 13.0);
        q_a *= 0.55; q_f *= 2.05;
    }
    return q_r;
}
// 3D view: rotate around the bolt centre and project (Mode 3D).
vec3 zp_view(vec2 q_p, vec2 q_c) {
    if (int(zapMode + 0.5) == 0) return vec3(q_p, 0.0);
    float q_W = aurea.layer.x;
    vec3 q_v = vec3((q_p - q_c) / q_W, 0.0);
    float q_sw = radians(swivel); float q_ti = radians(tilt);
    q_v = vec3(q_v.x * cos(q_sw) + q_v.z * sin(q_sw), q_v.y, -q_v.x * sin(q_sw) + q_v.z * cos(q_sw));
    q_v = vec3(q_v.x, q_v.y * cos(q_ti) - q_v.z * sin(q_ti), q_v.y * sin(q_ti) + q_v.z * cos(q_ti));
    float q_f = 1.2 / max(1.0 - clamp(cameraZoom, -5.0, 0.95), 0.05);
    float q_s = q_f / max(q_f + q_v.z, 0.05);
    return vec3(q_c + q_v.xy * q_s * q_W, q_v.z);
}
vec3 zp_pt(float q_t, float q_tm, float q_s, float q_len, vec2 q_c) {
    vec2 q_p = sp_at(q_t);
    vec2 q_tg = sp_at(min(q_t + 0.01, 1.0)) - sp_at(max(q_t - 0.01, 0.0));
    vec2 q_n = vec2(-q_tg.y, q_tg.x) / max(length(q_tg), 1e-4);
    float q_env = pow(sin(3.14159265 * clamp(q_t, 0.0, 1.0)), 0.6);
    float q_off = zp_fbm(q_t * 7.0, q_tm, q_s, 6) * wrinkleAmp * 0.09 + zp_fbm(q_t * 1.3, q_tm * 0.4, q_s + 40.0, 2) * curveAmp * 0.25;
    return zp_view(q_p + q_n * q_off * q_len * q_env, q_c);
}
float zp_bolt(vec2 q_px, float q_t0, float q_t1, float q_tm, float q_s, float q_len, vec2 q_c, int q_n, out float q_al, out float q_z) {
    // coarse pass over 24 segments, then 16 fine segments around the nearest coarse ones
    float q_best = 1e9; int q_bi = 1;
    vec3 q_prev = zp_pt(q_t0, q_tm, q_s, q_len, q_c);
    for (int q_i = 1; q_i <= 24; ++q_i) {
        vec3 q_cur = zp_pt(mix(q_t0, q_t1, float(q_i) / 24.0), q_tm, q_s, q_len, q_c);
        float q_h; float q_d = sl_seg(q_px, q_prev.xy, q_cur.xy, q_h);
        if (q_d < q_best) { q_best = q_d; q_bi = q_i; }
        q_prev = q_cur;
    }
    float q_a = mix(q_t0, q_t1, float(max(q_bi - 2, 0)) / 24.0); float q_b = mix(q_t0, q_t1, float(min(q_bi + 1, 24)) / 24.0);
    q_best = 1e9; q_al = 0.0; q_z = 0.0;
    q_prev = zp_pt(q_a, q_tm, q_s, q_len, q_c);
    for (int q_i = 1; q_i <= 18; ++q_i) {
        float q_t = mix(q_a, q_b, float(q_i) / 18.0);
        vec3 q_cur = zp_pt(q_t, q_tm, q_s, q_len, q_c);
        float q_h; float q_d = sl_seg(q_px, q_prev.xy, q_cur.xy, q_h);
        if (q_d < q_best) { q_best = q_d; q_al = mix(q_a, q_b, (float(q_i - 1) + q_h) / 18.0); q_z = mix(q_prev.z, q_cur.z, q_h); }
        q_prev = q_cur;
    }
    return q_best;
}
float zp_glow(float q_d, float q_w) { return q_w * q_w / (q_d * q_d + q_w * q_w) * 0.6 + exp(-q_d / (q_w * 3.0)) * 0.4; }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_px = sx_px(uv);
    float q_tm = wiggleStart + aurea.time.x * wiggleSpeed * 2.0;
    float q_s = randSeed * 17.0;
    vec2 q_end = endPt;
    if (varyEndpoint > 0.0) {
        vec3 q_h = q_hash3(vec3(floor(q_tm * 2.0), q_s, 5.0)) - 0.5;
        q_end = endPt + q_h.xy * varyEndpoint * 0.2 * vec2(1.0, aurea.layer.x / max(aurea.layer.y, 1.0));
    }
    """ + SP_BUILD + r"""
    vec2 q_c = 0.5 * (sp_get(0) + sp_get(sp_n - 1));
    float q_len = length(sp_get(sp_n - 1) - sp_get(0)) + 1.0;
    float q_W = aurea.layer.x;
    float q_bw = boltWidth * 0.02 * q_W;
    float q_gw = max(glowWidth * 0.1 * q_W, 0.5);
    float q_fp = sx_fp();
    float q_t0 = clamp(startOffset, 0.0, 1.0); float q_t1 = clamp(startOffset + zLength, 0.0, 1.0);
    vec3 q_col = vec3(0.0); float q_zv = 0.0;
    if (q_t1 > q_t0) {
        float q_al; float q_z;
        float q_d = zp_bolt(q_px, q_t0, q_t1, q_tm, q_s, q_len, q_c, 96, q_al, q_z);
        float q_vw = 1.0 + varyWidth * zp_fbm(q_al * 9.0, q_tm * 1.7, q_s + 90.0, 3) * 1.5;
        float q_tp = smoothstep(0.0, max(endPointiness, 1e-3), q_al) * smoothstep(0.0, max(endPointiness, 1e-3), 1.0 - q_al);
        float q_cw = max(q_bw * 0.5 * q_vw * mix(1.0, q_tp, step(1e-3, endPointiness)), 0.0);
        float q_df = int(zapMode + 0.5) == 1 ? exp(-max(q_z, 0.0) * glowFade * 4.0) : 1.0;
        vec3 q_gwc = max(vec3(glowWidthR, glowWidthG, glowWidthB), vec3(0.02)) * q_gw;
        q_col += zapColor.rgb * sl_cov(q_d, q_cw, q_fp) * zapBright * 2.0 * q_df;
        q_col += glowColor.rgb * vec3(zp_glow(q_d, q_gwc.r), zp_glow(q_d, q_gwc.g), zp_glow(q_d, q_gwc.b)) * glowBright * 0.5 * q_df;
        q_zv = q_d < q_cw + 1.0 ? 0.5 + q_z : 0.0;
        int q_nb = int(min(floor(branchiness * 0.6 + 0.5), 12.0));
        for (int q_k = 0; q_k < 12; ++q_k) {
            if (q_k >= q_nb) break;
            vec3 q_h = q_hash3(vec3(q_s * 7.0 + 3.0, float(q_k), 9.0));
            float q_tb = mix(q_t0, q_t1, mix(0.1, 0.85, q_h.x));
            vec3 q_o3 = zp_pt(q_tb, q_tm, q_s, q_len, q_c);
            vec2 q_tg = normalize(zp_pt(min(q_tb + 0.02, 1.0), q_tm, q_s, q_len, q_c).xy - q_o3.xy + 1e-4);
            float q_an = radians(branchAngle) * (q_h.y > 0.5 ? 1.0 : -1.0) * mix(0.6, 1.0, q_h.z);
            vec2 q_dir = vec2(cos(q_an) * q_tg.x - sin(q_an) * q_tg.y, sin(q_an) * q_tg.x + cos(q_an) * q_tg.y);
            float q_bl = q_len * branchLength * mix(0.15, 0.45, q_h.z);
            vec2 q_be = q_o3.xy + q_dir * q_bl;
            float q_hh; float q_bb = sl_seg(q_px, q_o3.xy, q_be, q_hh);
            if (q_bb > q_bl * 0.35 + q_gw * 8.0) continue;
            // branch: straight segment with its own fractal wiggle
            float q_best = 1e9; float q_ba = 0.0; vec2 q_prev = q_o3.xy; vec2 q_nn = vec2(-q_dir.y, q_dir.x);
            for (int q_i = 1; q_i <= 20; ++q_i) {
                float q_u = float(q_i) / 20.0;
                vec2 q_cur = q_o3.xy + q_dir * q_bl * q_u + q_nn * zp_fbm(q_u * 5.0, q_tm * 1.3, q_s + float(q_k) * 3.0 + 50.0, 5) * wrinkleAmp * 0.12 * q_bl * sin(3.14159 * q_u * 0.5);
                float q_h2; float q_dd = sl_seg(q_px, q_prev, q_cur, q_h2);
                if (q_dd < q_best) { q_best = q_dd; q_ba = (float(q_i - 1) + q_h2) / 20.0; }
                q_prev = q_cur;
            }
            float q_fade = 1.0 - q_ba;
            q_col += zapColor.rgb * sl_cov(q_best, q_cw * 0.6 * q_fade, q_fp) * zapBright * 1.5 * q_fade;
            q_col += glowColor.rgb * vec3(zp_glow(q_best, q_gwc.r * 0.6), zp_glow(q_best, q_gwc.g * 0.6), zp_glow(q_best, q_gwc.b * 0.6)) * glowBright * 0.3 * q_fade;
        }
    }
    if (int(zapMode + 0.5) == 1 && int(show + 0.5) == 1) return vec4(vec3(clamp(q_zv, 0.0, 1.0)), 1.0);
    float q_fl = 0.85 + 0.15 * sl_vn(vec2(aurea.time.x * wiggleSpeed * 12.0, 1.0), q_s + 5.0);
    q_col *= q_fl * sx_mask(uv) * sx_atmo(uv, atmoAmp, atmoFreq, atmoDetail, atmoSeed, atmoSpeed);
    int q_cm = int[3](2, 1, 5)[clamp(int(combine + 0.5), 0, 2)];
    vec4 q_bs = vec4(q_src.rgb * bgBright, q_src.a);
    return sx_out(q_src, q_bs, q_col, q_cm, 0.0, 0.0, affectAlpha, opacityMode);
}
"""


def zap():
    params = ([E("zapMode", "Mode", ["2D", "3D"], 0)]
              + path_params((-0.5, 0.596), (0.5, -0.596),
                            [(-0.33, 0.4), (0.1, 0.25), (0.4, 0.0), (0.45, -0.33)], [False, False, True, False])
              + [F("varyEndpoint", "Vary Endpoint", 0, 0, 4), F("boltWidth", "Bolt Width", 0.07, 0, 2),
                 F("varyWidth", "Vary Width", 0, 0, 1), F("endPointiness", "End Pointiness", 0.1, 0, 1),
                 F("wiggleStart", "Wiggle Start", 0, 0, 1000), F("wiggleSpeed", "Wiggle Speed", 1, 0, 20),
                 F("randSeed", "Rand Seed", 0.123, 0, 100), F("wrinkleAmp", "Wrinkle Amp", 1, 0, 10),
                 F("curveAmp", "Curve Amp", 0.5, 0, 10), F("branchiness", "Branchiness", 1, 0, 20),
                 F("branchAngle", "Branch Angle", 65, 0, 180), F("branchLength", "Branch Length", 0.5, 0, 3),
                 F("glowBright", "Glow Bright", 2, 0, 20), C("glowColor", "Glow Color", rgb(0.5, 0.5, 1)),
                 F("glowWidth", "Glow Width", 0.224, 0, 4), F("glowWidthR", "Glow Width Red", 0.5, 0, 10),
                 F("glowWidthG", "Glow Width Grn", 1, 0, 10), F("glowWidthB", "Glow Width Blue", 1.5, 0, 10),
                 F("affectAlpha", "Affect Alpha", 1, 0, 4), F("zapBright", "Zap Bright", 1, 0, 20),
                 C("zapColor", "Zap Color", "#FFFFFF"), F("startOffset", "Start Offset", 0, 0, 1),
                 F("zLength", "Length", 1, 0, 1), F("bgBright", "Bg Brightness", 1, 0, 4),
                 E("combine", "Combine", ["Screen", "Add", "Zap Only"], 0)]
              + atmo_params(freq=2, detail=0.7)
              + [opacity_param(), vis(E("show", "Show", ["Result", "ZBuffer"], 0), "zapMode", 1),
                 vis(F("swivel", "Swivel Zap", -45, -360, 360), "zapMode", 1),
                 vis(F("tilt", "Tilt Zap", -15, -360, 360), "zapMode", 1),
                 vis(F("cameraZoom", "Camera Zoom", 0, -5, 1), "zapMode", 1),
                 vis(F("glowFade", "Glow Fade", 0.2, 0, 4), "zapMode", 1)]
              + mask_params("Matte"))
    presets = [
        {"id": "storm", "name": "Storm Bolt", "set": {"branchiness": 8, "wrinkleAmp": 1.4, "glowBright": 3}},
        {"id": "arc", "name": "Electric Arc", "set": {"startPt": [0.2, 0.5], "endPt": [0.8, 0.5], "cp3On": False,
                                                      "wiggleSpeed": 4, "branchiness": 0, "curveAmp": 0.2}},
        {"id": "magic", "name": "Magic Beam", "set": {"glowColor": "#FF5CF0", "zapColor": "#FFE6FF", "wrinkleAmp": 0.4}},
        {"id": "draw-on", "name": "Draw On", "set": {"zLength": 0.5}},
        {"id": "swivel", "name": "3D Swivel", "set": {"zapMode": 1}},
    ]
    return fx("zap", "SX Zap", "S_Zap", "Lighting",
              "Electric bolt along a Catmull-Rom spline through Start, up to four enabled control points and End: "
              "multi-octave wrinkle and curve displacement that evolves in time, up to 12 branches with their own "
              "wiggle, tapered ends, width variation, box-filtered core, per-channel glow width, start offset / "
              "length for draw-on, 3D swivel / tilt with depth glow fade and Z view, matte and atmosphere.",
              params, passes=G().final(ZAP), presets=presets, margin=0)


# ================================================================ Aurora
AURORA = SEG + SPLINE + MASK_FN + DITHER + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_px = sx_px(uv);
    vec2 q_end = endPt;
    """ + SP_BUILD + r"""
    float q_W = aurea.layer.x;
    // closest point on the spline (48 segments): arc parameter and signed normal distance
    float q_best = 1e9; float q_s = 0.0; float q_sg = 1.0;
    vec2 q_prev = sp_at(0.0);
    for (int q_i = 1; q_i <= 48; ++q_i) {
        float q_t = float(q_i) / 48.0;
        vec2 q_cur = sp_at(q_t);
        float q_h; float q_d = sl_seg(q_px, q_prev, q_cur, q_h);
        if (q_d < q_best) {
            q_best = q_d; q_s = (float(q_i - 1) + q_h) / 48.0;
            vec2 q_tg = q_cur - q_prev; vec2 q_rel = q_px - q_prev;
            q_sg = (q_tg.x * q_rel.y - q_tg.y * q_rel.x) < 0.0 ? 1.0 : -1.0;
        }
        q_prev = q_cur;
    }
    float q_n = q_best * q_sg / q_W;                      // + is above the path
    float q_t = aurea.time.x;
    float q_sd = seed * 13.0;
    float q_j = textureLod(bnTex, gl_FragCoord.xy / 128.0, 0.0).r;
    float q_sz = max(strokeSize, 1e-3);
    float q_sf = max(softness, 1e-3);
    vec3 q_acc = vec3(0.0);
    for (int q_i = 0; q_i < 12; ++q_i) {
        float q_f = (float(q_i) + q_j) / 12.0;
        vec2 q_q = vec2(q_s * 6.0 * swirlFreq * 0.25, q_n * swirlFreq * freqRelY * 0.25 + q_f * 0.6);
        vec2 q_sp = vec2(swirlSpeedX, swirlSpeedY) * q_t;
        vec2 q_w = vec2(q_fbm(vec3(q_q + q_sp, q_sd + q_f * 0.3), 4, 0.5, 2.0),
                        q_fbm(vec3(q_q * 1.3 + q_sp + 5.2, q_sd + 3.1 + q_f * 0.3), 4, 0.5, 2.0));
        float q_ss = q_s + q_w.x * swirlMag * 0.05;
        float q_nn = q_n - q_w.y * swirlMag * magRelY * 0.04 - q_f * q_sz * 0.25;
        float q_str = clamp((sl_vn(vec2(q_ss * 9.0 * max(softRelY, 0.1), q_t * 0.4 + q_f * 0.5), q_sd + 2.0) * 0.6
                      + sl_vn(vec2(q_ss * 31.0 * max(softRelY, 0.1), q_t * 0.7), q_sd + 9.0) * 0.4) * 0.5 + 0.5, 0.0, 1.0);
        float q_curt = q_nn >= 0.0 ? exp(-q_nn / (q_sz * mix(0.35, 1.0, q_str))) : exp(-q_nn * q_nn / (q_sf * q_sf * 0.02));
        float q_strip = mix(1.0, 0.15 + 1.9 * q_str * q_str, 0.75);
        float q_ph = fract(q_ss + colorPhase);
        vec3 q_cl = mix(startColor.rgb, endColor.rgb, smoothstep(0.0, 1.0, q_ph));
        q_cl = mix(q_cl, endColor.rgb * 0.7 + startColor.rgb * 0.3, clamp(q_nn / (q_sz * 2.0), 0.0, 1.0) * 0.6);
        q_acc += q_cl * q_curt * q_strip * (1.0 - q_f * 0.5);
    }
    q_acc *= brightness * 1.4 / 12.0 * 4.0;
    vec2 q_lp = sx_px(lightPos);
    float q_ld = length(q_px - q_lp) / max(lightRadius * q_W, 1.0);
    float q_li = pow(clamp(1.0 - q_ld, 0.0, 1.0), max(lightSoft, 0.01));
    q_acc *= ambientLight + lightBright * q_li * lightColor.rgb;
    q_acc *= sx_mask(uv);
    q_acc = sl_dither(q_acc);
    int q_cm = int[3](2, 1, 5)[clamp(int(combine + 0.5), 0, 2)];
    vec4 q_bs = vec4(q_src.rgb * bgBright, q_src.a);
    return sx_out(q_src, q_bs, q_acc, q_cm, 0.0, 0.0, affectAlpha, opacityMode);
}
"""


def aurora():
    params = (path_params((-0.7, 0.4), (0.8, -0.5), [(-0.33, 0.4), (0.04, 0.2), (-0.1, -0.4), (0.45, -0.33)],
                          [False, True, True, False])
              + [C("startColor", "Start Color", rgb(0, 0.8, 0.3)), C("endColor", "End Color", rgb(0.6, 0.2, 0.8)),
                 F("colorPhase", "Color Phase", 0, 0, 10), F("strokeSize", "Stroke Size", 0.25, 0, 2),
                 F("brightness", "Brightness", 0.3, 0, 10), F("softness", "Softness", 0.075, 0, 1),
                 F("softRelY", "Softness Rel Y", 10, 0, 50), F("swirlMag", "Swirl Magnitude", 0.7, 0, 10),
                 F("magRelY", "Magnitude Rel Y", 1.25, 0, 10), F("swirlFreq", "Swirl Frequency", 2, 0, 50),
                 F("freqRelY", "Frequency Rel Y", 10, 0, 50), F("swirlSpeedX", "Swirl Speed X", 0.1, -10, 10),
                 F("swirlSpeedY", "Swirl Speed Y", 0, -10, 10), F("lightBright", "Light Brightness", 1, 0, 10),
                 PT("lightPos", "Light Pos", sp(-0.3, -0.5)), C("lightColor", "Light Color", "#FFFFFF"),
                 F("ambientLight", "Ambient Light", 1, 0, 10), F("lightRadius", "Light Radius", 1, 0, 10),
                 F("lightSoft", "Light Softness", 2, 0, 10), F("seed", "Seed", 0.123, 0, 100),
                 F("bgBright", "Bg Brightness", 1, 0, 4), E("combine", "Combine", ["Screen", "Add", "Aurora Only"], 0),
                 F("affectAlpha", "Affect Alpha", 1, 0, 4), opacity_param()]
              + mask_params("Mask"))
    presets = [
        {"id": "northern", "name": "Northern Lights", "set": {"brightness": 0.45, "swirlMag": 1.2}},
        {"id": "violet", "name": "Violet Veil", "set": {"startColor": "#7A3CFF", "endColor": "#FF5CC8"}},
        {"id": "calm", "name": "Calm Ribbon", "set": {"swirlMag": 0.3, "swirlSpeedX": 0.03}},
        {"id": "storm", "name": "Storm Aurora", "set": {"swirlMag": 2.5, "swirlFreq": 4, "swirlSpeedX": 0.4}},
    ]
    return fx("aurora", "SX Aurora", "S_Aurora", "Lighting",
              "Aurora curtain hung on a spline through Start, up to four control points and End: 12 depth slices with "
              "blue-noise offsets, domain-warped swirl with X/Y magnitude and frequency ratios, fine vertical "
              "striations, sharp lower edge with upward fade, start-to-end colour gradient with phase, a positional "
              "light with radius and softness, ambient light, mask input.",
              params, passes=G().final(AURORA), textures=T_BN, presets=presets)


# ================================================================ Light Leak
LEAK_FN = MASK_FN + r"""
vec3 lk_el(vec2 q_px, float q_W, float q_t, float q_on, float q_size, float q_rel, float q_br, float q_spd, float q_ang,
           vec2 q_c, vec3 q_oc, vec3 q_mc, vec3 q_cc, float q_mid, float q_soft, float q_na, float q_nf, float q_nry,
           float q_nd, float q_nb, float q_k) {
    if (q_on < 0.5 || q_br <= 0.0) return vec3(0.0);
    float q_a = radians(q_ang);
    vec2 q_dir = vec2(cos(q_a), -sin(q_a));
    float q_T = q_t * speed * q_spd;
    vec2 q_rm = vec2(sin(q_T * randomFreq * 0.31 + q_k * 2.1), cos(q_T * randomFreq * 0.23 + q_k * 4.7)) * randomMotion * 0.15;
    vec2 q_cen = sx_px(q_c) + (q_dir * sin(q_T * 0.15) * 0.08 + q_rm + shift * vec2(1.0, -1.0)) * q_W;
    vec2 q_d = (q_px - q_cen) / (max(q_size * scaleLights, 0.01) * q_W * 0.25);
    vec2 q_r = vec2(dot(q_d, q_dir), dot(q_d, vec2(-q_dir.y, q_dir.x)));
    q_r.y /= max(q_rel, 0.05);
    int q_o = 1 + int(clamp(q_nd, 0.0, 1.0) * 5.0 + 0.5);
    vec3 q_np = vec3(q_r * q_nf * vec2(1.0, max(q_nry, 0.02)) - vec2(q_T * 0.15, 0.0), q_k * 9.1 + seed * 3.0 + q_T * q_nb * 0.2);
    vec2 q_w = vec2(q_fbm(q_np, q_o, 0.55, 2.0), q_fbm(q_np + vec3(3.7, 1.9, 0.0), q_o, 0.55, 2.0));
    float q_dist = length(q_r + q_w * q_na * 0.25);
    float q_e = clamp(1.0 - q_dist, 0.0, 1.0);
    float q_sf = max(q_soft, 0.02);
    float q_in = smoothstep(0.0, q_sf, q_e);
    float q_m = clamp(q_mid, 0.01, 0.99);
    vec3 q_col = q_e < q_m ? mix(q_oc, q_mc, smoothstep(0.0, q_m, q_e)) : mix(q_mc, q_cc, smoothstep(q_m, 1.0, q_e));
    return q_col * q_in * q_br * 2.5;
}
vec3 lk_all(vec2 uv) {
    vec2 q_px = sx_px(uv); float q_W = aurea.layer.x; float q_t = aurea.time.x;
    vec3 q_l = lk_el(q_px, q_W, q_t, en1, size1, rel1, bright1, speed1, angle1, center1, outer1.rgb, mid1.rgb, cen1.rgb,
                     midp1, soft1, namp1, nfreq1, nrel1, ndet1, nboil1, 1.0)
             + lk_el(q_px, q_W, q_t, en2, size2, rel2, bright2, speed2, angle2, center2, outer2.rgb, mid2.rgb, cen2.rgb,
                     midp2, soft2, namp2, nfreq2, nrel2, ndet2, nboil2, 2.0)
             + lk_el(q_px, q_W, q_t, en3, size3, rel3, bright3, speed3, angle3, center3, outer3.rgb, mid3.rgb, cen3.rgb,
                     midp3, soft3, namp3, nfreq3, nrel3, ndet3, nboil3, 3.0);
    float q_fl = 1.0 + flickerAmp * (sl_vn(vec2(q_t * flickerFreq, 1.7), seed * 5.0 + 3.0));
    q_l = max(q_l * q_fl + offsetDarks * 0.05, 0.0);
    q_l = sx_hue(q_l, hueShift);
    q_l = sx_sat(q_l, saturation);
    q_l = pow(q_l, vec3(1.0 / max(gamma, 0.1))) * leakColor.rgb;
    return q_l;
}
"""


def leak_element(k, d):
    s = str(k)
    return [B(f"en{s}", f"Element{s} Enable", d["on"])] + visall([
        F(f"size{s}", f"Size{s}", d["size"], 0, 20), F(f"rel{s}", f"Rel Height{s}", d["rel"], 0, 10),
        F(f"bright{s}", f"Brightness{s}", d["br"], 0, 10), F(f"speed{s}", f"Speed{s}", 1, 0, 20),
        F(f"angle{s}", f"Angle{s}", 175, -3600, 3600), PT(f"center{s}", f"Center{s}", sp(*d["c"])),
        C(f"outer{s}", f"Outer Color{s}", rgb(*d["oc"])), C(f"mid{s}", f"Mid Color{s}", rgb(*d["mc"])),
        C(f"cen{s}", f"Center Color{s}", rgb(*d["cc"])), F(f"midp{s}", f"Midpoint{s}", 0.5, 0, 1),
        F(f"soft{s}", f"Softness{s}", 0.4, 0, 4), F(f"namp{s}", f"Noise Amp{s}", d["na"], 0, 10),
        F(f"nfreq{s}", f"Noise Freq{s}", d["nf"], 0, 20), F(f"nrel{s}", f"Noise Freq Rel Y{s}", 1, 0, 10),
        F(f"ndet{s}", f"Noise Detail{s}", 0, 0, 1), F(f"nboil{s}", f"Noise Boil Speed{s}", d["nb"], 0, 20)],
        f"en{s}", True)


def light_leak():
    g = G()
    pre = SEG + LEAK_FN
    g.add(pre + r"""
vec4 aurea_main(vec2 uv) {
    vec3 q_l = lk_all(uv) * sx_mask(uv);
    return vec4(max(q_l - glowThr, 0.0), 0.0);
}""", "lke", 0.25)
    gl = gauss_hv(g, "lg", "lke", "glowWidth * 0.1 * aurea.layer.x", 0.25)
    gl2 = gauss_hv(g, "lw", gl, "glowWidth * 0.3 * aurea.layer.x", 0.125, src_scale=0.25)
    final = pre + DITHER + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_l = lk_all(uv) * sx_mask(uv);
    q_l += (q_up({gl}, uv).rgb * 0.6 + q_up({gl2}, uv).rgb * 0.6) * glowBright;
    q_l = sl_dither(q_l);
    int q_cm = int[3](2, 1, 5)[clamp(int(combine + 0.5), 0, 2)];
    vec4 q_bs = vec4(q_src.rgb * bgBright, q_src.a);
    return sx_out(q_src, q_bs, q_l, q_cm, 0.0, 0.0, affectAlpha, opacityMode);
}}"""
    E1 = dict(on=True, size=2, rel=2, br=0.2, c=(0, 0), oc=(1, 1, 0.15), mc=(1, 0.7, 0.3), cc=(1, 0.1, 0), na=2, nf=1.5, nb=1)
    E2 = dict(on=False, size=2, rel=2, br=1, c=(-0.5, -0.5), oc=(0.25, 0.15, 0.1), mc=(0.7, 0.12, 0.22), cc=(1, 1, 1),
              na=1, nf=3, nb=0)
    E3 = dict(on=False, size=0.25, rel=1, br=1, c=(0.5, 0.5), oc=(0.2, 0.2, 0), mc=(0.55, 0.4, 0), cc=(1, 0.7, 0),
              na=0.5, nf=1, nb=0)
    params = ([F("scaleLights", "Scale Lights", 1, 0, 10), F("offsetDarks", "Offset Darks", 0, -8, 2),
               C("leakColor", "Color", "#FFFFFF"), F("hueShift", "Hue Shift", 0, -4, 4),
               F("saturation", "Saturation", 1, -2, 8), F("gamma", "Gamma", 1, 0.1, 5), F("speed", "Speed", 1, 0, 20),
               {"id": "shift", "type": "point", "label": "Shift", "default": [0, 0]},
               F("flickerAmp", "Flicker Amp", 0.2, 0, 4), F("flickerFreq", "Flicker Freq", 4, 0, 40),
               F("randomMotion", "Random Motion", 0, 0, 10), F("randomFreq", "Random Frequency", 4, 0, 40),
               F("seed", "Seed", 0.123, 0, 100), F("bgBright", "Bg Brightness", 1, 0, 4),
               E("combine", "Combine", ["Screen", "Add", "Leaks Only"], 0), F("affectAlpha", "Affect Alpha", 1, 0, 4),
               F("glowBright", "Glow Brightness", 1, 0, 10), F("glowWidth", "Glow Width", 0.4, 0, 4),
               F("glowThr", "Glow Threshold", 0.8, 0, 4)]
              + leak_element(1, E1) + leak_element(2, E2) + leak_element(3, E3)
              + [opacity_param()] + mask_params("Mask"))
    presets = [
        {"id": "warm-burn", "name": "Warm Burn", "set": {"bright1": 0.5, "en2": True, "bright2": 0.6}},
        {"id": "three-leaks", "name": "Three Leaks", "set": {"en2": True, "en3": True, "bright1": 0.4, "bright3": 1.5}},
        {"id": "cool", "name": "Cool Leak", "set": {"hueShift": 0.5, "bright1": 0.5}},
        {"id": "flicker", "name": "Projector Flicker", "set": {"flickerAmp": 0.8, "flickerFreq": 10, "randomMotion": 1}},
    ]
    return fx("light-leak", "SX Light Leak", "S_LightLeak", "Lighting",
              "Film light leaks from three independent elements, each an elliptical outer / mid / center colour "
              "gradient distorted by boiling fractal noise with its own size, height, angle, speed and centre; "
              "global scale, darks offset, hue, saturation, gamma, flicker and random motion, plus a thresholded "
              "glow of the leak itself and a mask input. Blue-noise dithered.",
              params, passes=g.final(final, [gl, gl2]), textures=T_BN, presets=presets)


# ================================================================ Spotlight
LIGHT_DEF = [dict(on=True, br=0.8, col="#FFFFFF", p=(-0.5, 0.361), z=0.5, aim=(-0.167, 0)),
             dict(on=False, br=0.8, col="#FFE0B0", p=(0.5, 0.361), z=0.5, aim=(0.167, 0)),
             dict(on=False, br=0.8, col="#B0D0FF", p=(-0.5, -0.361), z=0.5, aim=(-0.167, 0)),
             dict(on=False, br=0.8, col="#FFB0E0", p=(0.5, -0.361), z=0.5, aim=(0.167, 0))]


def spot_params(k, d):
    s = str(k)
    return [B(f"l{s}On", f"Light{s} Enable", d["on"])] + visall([
        F(f"l{s}Br", f"Light{s} Bright", d["br"], -4, 10), C(f"l{s}Col", f"Light{s} Color", d["col"]),
        PT(f"l{s}Pos", f"Light{s}", sp(*d["p"])), F(f"l{s}Z", f"Light{s} Z", d["z"], 0.028, 10),
        PT(f"l{s}Aim", f"Aim{s}", sp(*d["aim"])), F(f"l{s}Spread", f"Spread Angle{s}", 45, 0, 360),
        F(f"l{s}Soft", f"Softness{s}", 0.3, 0.01, 1), F(f"l{s}Fall", f"Falloff Power{s}", 0, 0, 10)],
        f"l{s}On", True)


def spot_glsl(k):
    s = str(k)
    return (f"    if (l{s}On > 0.5) q_l += sp_light(q_p, l{s}Pos, l{s}Z, l{s}Aim, l{s}Spread, l{s}Soft, l{s}Fall) "
            f"* l{s}Br * l{s}Col.rgb;\n")


SPOT = MASK_FN + DITHER + r"""
vec2 sp_fc(vec2 q_pt) { vec2 q_l = aurea_layer_uv(q_pt); return vec2(q_l.x - 0.5, (0.5 - q_l.y) * aurea.layer.y / max(aurea.layer.x, 1.0)); }
float sp_light(vec2 q_p, vec2 q_pos, float q_z, vec2 q_aim, float q_spread, float q_soft, float q_fall) {
    vec3 q_L = vec3(sp_fc(q_pos) + allShift * vec2(1.0, 1.0), max(q_z, 0.028));
    vec3 q_A = vec3(sp_fc(q_aim) + allShift + allAimShift, 0.0);
    vec3 q_P = vec3(q_p, 0.0);
    vec3 q_axis = normalize(q_A - q_L); vec3 q_d = q_P - q_L; float q_dist = length(q_d); q_d /= max(q_dist, 1e-5);
    float q_ca = dot(q_d, q_axis);
    float q_half = radians(clamp(q_spread, 0.0, 359.0) * 0.5);
    float q_ang = acos(clamp(q_ca, -1.0, 1.0));
    float q_e = q_half * clamp(q_soft, 0.01, 1.0);
    float q_cone = 1.0 - smoothstep(q_half - q_e, q_half + q_e * 0.15, q_ang);
    float q_lam = max(-q_d.z, 0.0) / max(q_L.z / max(length(q_A - q_L), 1e-4), 1e-3);
    float q_fo = pow(max(length(q_A - q_L), 1e-3) / max(q_dist, 1e-3), q_fall);
    return q_cone * clamp(q_lam, 0.0, 4.0) * q_fo * 1.4;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = sx_fc(uv);
    vec3 q_l = vec3(0.0);
LIGHTS    q_l *= allBright * allColor.rgb;
    vec3 q_amb = ambientBright * ambientColor.rgb;
    float q_m = sx_mask(uv);
    vec3 q_tot = mix(vec3(1.0), q_amb + q_l, q_m);
    int q_cm = int(combine + 0.5);
    vec4 q_s = aurea_unpremultiply(q_src);
    vec3 q_r;
    if (q_cm == 0) return vec4(sl_dither(max(q_amb + q_l, 0.0)) * q_m, q_m);
    else if (q_cm == 1) q_r = q_s.rgb * q_tot;
    else if (q_cm == 2) q_r = q_s.rgb + (q_tot - 1.0);
    else if (q_cm == 3) q_r = q_s.rgb + max(q_tot - 1.0, 0.0) - min(q_s.rgb, vec3(1.0)) * clamp(q_tot - 1.0, 0.0, 1.0);
    else q_r = sx_ovl(q_s.rgb, clamp(q_tot * 0.5, 0.0, 1.0));
    q_r = sl_dither(max(q_r, 0.0));
    return vec4(q_r * q_src.a, q_src.a);
}
"""


def spotlight():
    params = ([p for k, d in enumerate(LIGHT_DEF) for p in spot_params(k + 1, d)]
              + [F("ambientBright", "Ambient Bright", 0.2, -4, 10), C("ambientColor", "Ambient Color", "#FFFFFF"),
                 F("allBright", "All Lights Bright", 1, -4, 10), C("allColor", "All Lights Color", "#FFFFFF"),
                 {"id": "allAimShift", "type": "point", "label": "All Aims Shift", "default": [0, 0]},
                 {"id": "allShift", "type": "point", "label": "All Shift", "default": [0, 0]},
                 E("combine", "Combine", ["Lights Only", "Mult", "Add", "Screen", "Overlay"], 1)]
              + mask_params("Mask"))
    frag = SPOT.replace("LIGHTS", "".join(spot_glsl(k + 1) for k in range(4)))
    presets = [
        {"id": "stage", "name": "Stage Spot", "set": {"l1Pos": [0.5, -0.2], "l1Aim": [0.5, 0.55], "l1Spread": 30,
                                                      "ambientBright": 0.08}},
        {"id": "two", "name": "Two Colour Spots", "set": {"l2On": True, "l1Col": "#FF8040", "l2Col": "#40A0FF"}},
        {"id": "four", "name": "Four Corners", "set": {"l2On": True, "l3On": True, "l4On": True, "ambientBright": 0.1}},
        {"id": "soft-pool", "name": "Soft Pool", "set": {"l1Soft": 1, "l1Spread": 70, "ambientBright": 0.35}},
    ]
    return fx("spotlight", "SX Spotlight", "S_Spotlight", "Lighting",
              "Up to four physically placed spot lights above the image: each has a position, height Z, aim point, "
              "cone spread angle, soft edge and distance falloff power, with Lambert shading on the image plane, "
              "plus ambient light, global brightness / colour / shifts, five combine modes and a mask input. "
              "Blue-noise dithered.",
              params, frag=frag, textures=T_BN, presets=presets)


EFFECTS = [glow(), glow_aura(), glow_darks(), glow_rings(), glow_noise(), glint(False), glint(True), rays(),
           edge_rays(), lens_flare(), zap(), aurora(), light_leak(), spotlight()]
