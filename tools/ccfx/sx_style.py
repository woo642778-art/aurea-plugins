"""SX Stylize / Adjust (v2): counterparts of the Sapphire stylize and adjust effects.

Film Effect, Grain, Sketch, Cartoon, Vignette and Bleach Bypass share the plate-based film engine, the LIC
pencil engine, the bilateral/XDoG engine and the film print curve of the CX suite (cx_film.py), with the
parameters mapped to Sapphire-style percentages and extra controls (defocus, per-ink screen angles...).
Digital Damage is a real 8x8 DCT codec (JPEG quantisation tables, YCbCr) whose blocks get displaced, heavily
quantised, flattened, row-repeated or channel-swapped. Tint interpolates in OKLab. Kaleido and Chromatic
Aberration resample with bicubic / anisotropic filtering and spectral integration.
"""
import re

from lib import F, A, PT, C, B, E
from qlib import Graph, gauss_hv, blur_pyramid
from cx_film import (FL, T_BN, T_GRAIN, T_DUST, T_PAPER, FILM_DAMAGE, FILM_GRAIN, BLEACH, VIGNETTE_FINAL,
                     bilateral, CARTOON_FINAL, HALFTONE_FINAL, SKETCH_FN, PENCIL_FINAL, _sketch_graph)


def remap(src, m):
    """Replace whole-word identifiers (parameter macros) by expressions, in one pass."""
    pat = re.compile(r"\b(" + "|".join(map(re.escape, m)) + r")\b")
    return pat.sub(lambda mo: m[mo.group(1)], src)


def fx(slug, name, orig, cat, desc, params, passes, textures=None, margin=0):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params, passes=passes)
    if textures:
        d["textures"] = textures
    if margin:
        d["margin"] = margin
    return d


# ---------------------------------------------------------------- Film Effect
def film_effect():
    g = Graph()
    glsl, ins = blur_pyramid(g, "fv", "aurea_source", 1.0, levels=4)
    body = remap(FILM_DAMAGE, {
        "flicker": "(flicker * 0.01)", "fade": "(colorFade * 0.006)", "sepia": "(colorFade * 0.009)",
        "dustAmount": "(dirt * 0.01)", "hairAmount": "(hairs * 0.01)", "stains": "(stains * 0.01)",
        "fineScratches": "(scratches * 0.006)", "scratchAmount": "(scratches * 0.01)",
        "grainAmount": "(grain * 0.01)", "vignette": "(vignette * 0.01)"})
    old = "vec4 q_c = q_bicubic(aurea_source, uv - aurea_px_to_uv(q_wv + q_jt));"
    assert old in body
    body = body.replace(old, """vec2 q_suv = uv - aurea_px_to_uv(q_wv + q_jt);
    float q_df = max(defocus * (1.0 + (flicker * 0.01) * 0.6 * q_noise(vec3(q_t * 1.7, 9.0, q_sd))), 0.0);
    vec4 q_c = q_df > 0.05 ? fv_var(q_suv, q_df) : q_bicubic(aurea_source, q_suv);""")
    return fx("film-effect", "SX Film Effect", "S_FilmEffect", "Stylize",
              "Old film in one effect, on real dust/hair/scratch and grain plates: persistent analytic scratches, "
              "dust (dark, light or mixed), hairs held in the gate, stains, exposure flicker, gate weave and frame "
              "jitter, breathing defocus, colour fade to a sepia tint, grain and projector vignette.",
              [F("scratches", "Scratches", 40, 0, 100), F("scratchWidth", "Scratch Width (px)", 1.5, 0.25, 12),
               F("scratchLife", "Scratch Life (frames)", 18, 1, 200),
               F("dirt", "Dust", 50, 0, 100), F("dustSize", "Dust Size", 1.0, 0.25, 4),
               E("dustTone", "Dust Tone", ["Dark", "Light", "Mixed"], 2),
               F("hairs", "Hairs", 30, 0, 100), F("stains", "Stains", 10, 0, 100),
               F("flicker", "Flicker", 35, 0, 100), F("jitter", "Frame Jitter (px)", 0.8, 0, 20),
               F("weave", "Gate Weave (px)", 1.5, 0, 20), F("defocus", "Defocus (px)", 0.0, 0, 16),
               F("colorFade", "Color Fade", 40, 0, 100), C("sepiaColor", "Fade Color", "#E9C89B"),
               F("grain", "Grain", 40, 0, 150), F("grainSize", "Grain Size", 1.0, 0.3, 6),
               F("vignette", "Vignette", 40, 0, 100), F("speed", "Speed", 1, 0, 4),
               F("randomSeed", "Seed", 0, 0, 1000)],
              g.final(FL + glsl + body, ins), {**T_DUST, **T_GRAIN, **T_BN}, margin=24)


# ---------------------------------------------------------------- Grain
def grain():
    body = remap(FILM_GRAIN, {
        "grainAmount": "(grainAmount * 0.01)", "colorGrain": "(colorGrain * 0.01)",
        "redAmount": "(redAmount * 0.01)", "greenAmount": "(greenAmount * 0.01)", "blueAmount": "(blueAmount * 0.01)",
        "shadows": "(1.0 - 0.006 * midtoneBias)", "midtones": "1.0", "highlights": "(1.0 - 0.009 * midtoneBias)"})
    return fx("grain", "SX Grain", "S_Grain", "Stylize",
              "Film grain from real 1024 px grain plates (three partially correlated dye layers plus a coarse "
              "clumping plate), repositioned every frame, sized in layer px, with colour grain, per-channel strength, "
              "softness, clumping and a midtone response that keeps blacks and whites clean.",
              [F("grainAmount", "Grain Amount", 40, 0, 300), F("grainSize", "Grain Size", 1.0, 0.3, 8),
               F("softness", "Softness", 0.2, 0, 1), F("clumping", "Clumping", 0.25, 0, 1),
               F("colorGrain", "Color Grain", 35, 0, 100), F("redAmount", "Red Strength", 100, 0, 200),
               F("greenAmount", "Green Strength", 100, 0, 200), F("blueAmount", "Blue Strength", 125, 0, 200),
               F("midtoneBias", "Midtone Response", 60, 0, 100), F("animationSpeed", "Speed", 1, 0, 4),
               F("randomSeed", "Seed", 0, 0, 1000)],
              Graph().final(FL + body), T_GRAIN)


# ---------------------------------------------------------------- Digital Damage (real DCT codec)
DD = r"""
const float DD_QL[64] = float[64](16.0, 11.0, 10.0, 16.0, 24.0, 40.0, 51.0, 61.0, 12.0, 12.0, 14.0, 19.0, 26.0, 58.0, 60.0, 55.0,
    14.0, 13.0, 16.0, 24.0, 40.0, 57.0, 69.0, 56.0, 14.0, 17.0, 22.0, 29.0, 51.0, 87.0, 80.0, 62.0,
    18.0, 22.0, 37.0, 56.0, 68.0, 109.0, 103.0, 77.0, 24.0, 35.0, 55.0, 64.0, 81.0, 104.0, 113.0, 92.0,
    49.0, 64.0, 78.0, 87.0, 103.0, 121.0, 120.0, 101.0, 72.0, 92.0, 95.0, 98.0, 112.0, 100.0, 103.0, 99.0);
const float DD_QC[64] = float[64](17.0, 18.0, 24.0, 47.0, 99.0, 99.0, 99.0, 99.0, 18.0, 21.0, 26.0, 66.0, 99.0, 99.0, 99.0, 99.0,
    24.0, 26.0, 56.0, 99.0, 99.0, 99.0, 99.0, 99.0, 47.0, 66.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0,
    99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0,
    99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0);
// Block size in layer px: at least 8 texels so every DCT coefficient owns a texel of the coefficient pass.
float dd_bs() { return max(floor(blockSize / 8.0 + 0.5) * 8.0, 8.0 / max(aurea.layer.z, 1e-3)); }
float dd_st() { return rate > 0.0 ? floor(aurea.time.x * rate) : 0.0; }
float dd_sd() { return floor(randomSeed); }
// Damage state of a block: x = damaged, y = heavy quantisation, z = flat fill, w = row repeat start (or -1).
vec4 dd_state(vec2 q_b) {
    float q_st = dd_st();
    float q_cl = q_noise01(vec3(q_b * vec2(0.05, 0.11), q_st * 1.7 + dd_sd() * 3.0));
    vec3 q_h = q_hash3(vec3(q_b, q_st * 7.0 + dd_sd()));
    float q_dm = step(q_h.x, amount * (0.01 + 3.0 * q_cl * q_cl * q_cl * q_cl));
    vec3 q_h2 = q_hash3(vec3(q_b.yx + 91.0, q_st * 13.0 + dd_sd()));
    float q_fill = q_dm * step(q_h2.x, blockFill * 0.5);
    float q_line = q_dm * step(q_h2.y, lineRepeat * 0.6) > 0.5 ? floor(q_h2.z * 6.0) + 1.0 : -1.0;
    return vec4(q_dm, q_dm * step(q_h.y, 0.75), q_fill, q_line);
}
// Displacement of a block in px: whole rows tear together, damaged blocks jump on their own.
vec2 dd_off(vec2 q_b) {
    float q_st = dd_st();
    vec3 q_hr = q_hash3(vec3(0.0, q_b.y, q_st * 5.0 + dd_sd() + 400.0));
    vec2 q_o = vec2(0.0);
    if (q_hr.x < amount * 0.35) q_o.x += (q_hr.y - 0.5) * 2.0 * displace;
    vec4 q_s = dd_state(q_b);
    vec3 q_h = q_hash3(vec3(q_b, q_st * 11.0 + dd_sd() + 200.0));
    if (q_s.x > 0.5 && q_h.x < 0.6) q_o += vec2((q_h.y - 0.5) * 2.0, (q_h.z - 0.5) * 0.5) * displace;
    return q_o;
}
vec3 dd_ycc(vec4 q_c) {
    vec3 q_s = q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0)) * 255.0 * q_c.a;
    return vec3(dot(q_s, vec3(0.299, 0.587, 0.114)) - 128.0, dot(q_s, vec3(-0.168736, -0.331264, 0.5)),
                dot(q_s, vec3(0.5, -0.418688, -0.081312)));
}
"""
DD_DCT = DD + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fl_px(uv);
    float q_bs = dd_bs(); float q_cs = q_bs / 8.0;
    vec2 q_b = floor(q_p / q_bs);
    vec2 q_k = clamp(floor((q_p - q_b * q_bs) / q_cs), 0.0, 7.0);
    vec2 q_o = q_b * q_bs - dd_off(q_b);
    bool q_pre = q_cs * aurea.layer.z >= 1.5;
    vec2 q_q = vec2(q_cs * 0.25);
    vec3 q_acc = vec3(0.0);
    for (int q_y = 0; q_y < 8; ++q_y) {
        float q_wy = cos((2.0 * float(q_y) + 1.0) * q_k.y * 0.19634954);
        for (int q_x = 0; q_x < 8; ++q_x) {
            vec2 q_sp = q_o + (vec2(float(q_x), float(q_y)) + 0.5) * q_cs;
            vec4 q_c;
            if (q_pre) {
                q_c = 0.25 * (texture(aurea_source, q_clampl(aurea_uv_from_layer((q_sp + vec2(-q_q.x, -q_q.y)) / aurea.layer.xy)))
                            + texture(aurea_source, q_clampl(aurea_uv_from_layer((q_sp + vec2(q_q.x, -q_q.y)) / aurea.layer.xy)))
                            + texture(aurea_source, q_clampl(aurea_uv_from_layer((q_sp + vec2(-q_q.x, q_q.y)) / aurea.layer.xy)))
                            + texture(aurea_source, q_clampl(aurea_uv_from_layer((q_sp + vec2(q_q.x, q_q.y)) / aurea.layer.xy))));
            } else {
                q_c = texture(aurea_source, q_clampl(aurea_uv_from_layer(q_sp / aurea.layer.xy)));
            }
            q_acc += dd_ycc(q_c) * q_wy * cos((2.0 * float(q_x) + 1.0) * q_k.x * 0.19634954);
        }
    }
    float q_cu = q_k.x < 0.5 ? 0.70710678 : 1.0; float q_cv = q_k.y < 0.5 ? 0.70710678 : 1.0;
    return vec4(q_acc * 0.25 * q_cu * q_cv, 1.0);
}
"""
DD_IDCT = DD + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fl_px(uv);
    float q_bs = dd_bs(); float q_cs = q_bs / 8.0;
    vec2 q_b = floor(q_p / q_bs);
    vec4 q_s = dd_state(q_b);
    vec2 q_off = dd_off(q_b);
    float q_al = texture(aurea_source, q_clampl(uv - aurea_px_to_uv(q_off))).a;
    float q_base = quantize * quantize * 3.0;
    if (q_s.x < 0.5 && q_base < 0.02 && dot(q_off, q_off) < 1e-6) return texture(aurea_source, uv);
    vec2 q_sc = (q_p - q_b * q_bs) / q_cs - 0.5;
    if (q_s.w > 0.0) q_sc.y = min(q_sc.y, q_s.w);
    float q_qs = max(q_base, 0.02) * (q_s.y > 0.5 ? mix(4.0, 25.0, quantize) : 1.0);
    ivec2 q_ts = textureSize(ddc, 0);
    vec3 q_f = vec3(0.0);
    for (int q_v = 0; q_v < 8; ++q_v) {
        for (int q_u = 0; q_u < 8; ++q_u) {
            if (q_s.z > 0.5 && q_u + q_v > 0) continue;
            vec2 q_cp = q_b * q_bs + (vec2(float(q_u), float(q_v)) + 0.5) * q_cs;
            vec2 q_cuv = aurea_uv_from_layer(q_cp / aurea.layer.xy);
            vec3 q_F = texelFetch(ddc, clamp(ivec2(floor(q_cuv * vec2(q_ts))), ivec2(0), q_ts - 1), 0).rgb;
            float q_qe = q_u + q_v == 0 ? min(q_qs, 1.2) : q_qs;  // DC stays close: heavy quantisation smears, never recolours
            float q_ql = DD_QL[q_v * 8 + q_u] * q_qe; float q_qc = DD_QC[q_v * 8 + q_u] * q_qe * 1.5;
            q_F = vec3(floor(q_F.x / q_ql + 0.5) * q_ql, floor(q_F.yz / q_qc + 0.5) * q_qc);
            float q_cu = q_u == 0 ? 0.70710678 : 1.0; float q_cv = q_v == 0 ? 0.70710678 : 1.0;
            q_f += q_F * q_cu * q_cv * cos((2.0 * q_sc.x + 1.0) * float(q_u) * 0.19634954)
                                     * cos((2.0 * q_sc.y + 1.0) * float(q_v) * 0.19634954);
        }
    }
    q_f *= 0.25;
    float q_y = q_f.x + 128.0;
    vec3 q_rgb = vec3(q_y + 1.402 * q_f.z, q_y - 0.344136 * q_f.y - 0.714136 * q_f.z, q_y + 1.772 * q_f.y) / 255.0;
    q_rgb = clamp(q_rgb / max(q_al, 1e-3), 0.0, 1.0);
    vec3 q_h = q_hash3(vec3(floor(q_b.x / 6.0), q_b.y, dd_st() * 17.0 + dd_sd() + 300.0));
    if (q_s.x > 0.5 && q_h.x < 0.12) q_rgb = q_h.y < 0.5 ? q_rgb.brg : q_rgb.gbr;
    return vec4(q_tolin(q_rgb) * q_al, q_al);
}
"""
DD_FINAL = DD + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fl_px(uv);
    float q_row = floor(q_p.y / dd_bs());
    vec3 q_h = q_hash3(vec3(q_row, dd_st() * 3.0 + dd_sd(), 500.0));
    float q_sh = channelShift * (q_h.x < amount ? (0.5 + q_h.y) : 0.3) * (q_h.z < 0.5 ? -1.0 : 1.0);
    vec2 q_o = aurea_px_to_uv(vec2(q_sh, 0.0));
    vec4 q_r = texture(ddr, uv + q_o); vec4 q_g = texture(ddr, uv); vec4 q_bb = texture(ddr, uv - q_o);
    return vec4(q_r.r, q_g.g, q_bb.b, max(q_g.a, max(q_r.a, q_bb.a)));
}
"""


def digital_damage():
    g = Graph()
    g.add(FL + DD_DCT, "ddc", 1.0)
    g.add(FL + DD_IDCT, "ddr", 1.0, ["ddc"])
    return fx("digital-damage", "SX Digital Damage", "S_DigitalDamage", "Stylize",
              "Compression damage from a real 8x8 DCT codec in YCbCr with the standard JPEG quantisation tables: "
              "global quantisation (ringing and blocking), plus clustered damaged blocks that jump, tear by rows, "
              "lose their AC coefficients (flat fill), repeat a row, swap channels or quantise heavily, and an RGB "
              "row shift. Blocks re-randomise at the chosen rate.",
              [F("amount", "Amount", 0.4, 0, 1), F("blockSize", "Block Size (px)", 16, 8, 128),
               F("displace", "Displace (px)", 60, 0, 1000), F("quantize", "Quantize", 0.45, 0, 1),
               F("blockFill", "Block Fill", 0.5, 0, 1), F("lineRepeat", "Line Repeat", 0.4, 0, 1),
               F("channelShift", "Channel Shift (px)", 4, 0, 100), F("rate", "Rate (changes/s)", 8, 0, 60),
               F("randomSeed", "Seed", 0, 0, 1000)],
              g.final(FL + DD_FINAL, ["ddr"]), margin=64)


# ---------------------------------------------------------------- Halftone / Halftone Color
def _halftone_body(per_ink):
    body = remap(HALFTONE_FINAL, {"mixAmount": "(mixAmount * 0.01)"})
    old = "q_best = max(q_best, clamp(0.5 - q_d * q_ds * aurea.layer.z, 0.0, 1.0));"
    assert old in body
    body = body.replace(old, "q_best = max(q_best, clamp(0.5 - q_d * q_ds * aurea.layer.z / (1.0 + dotSoftness * aurea.layer.z), 0.0, 1.0));")
    if per_ink:
        for a, b in (("ht_screen(q_px, q_a0 + 0.2617994, 0, q_sh)", "ht_screen(q_px, q_a0 + angleC, 0, q_sh)"),
                     ("ht_screen(q_px, q_a0 + 1.3089969, 1, q_sh)", "ht_screen(q_px, q_a0 + angleM, 1, q_sh)"),
                     ("ht_screen(q_px, q_a0, 2, q_sh)", "ht_screen(q_px, q_a0 + angleY, 2, q_sh)"),
                     ("ht_screen(q_px, q_a0 + 0.7853982, 3, q_sh)", "ht_screen(q_px, q_a0 + angleK, 3, q_sh)")):
            assert a in body
            body = body.replace(a, b)
    return body


def halftone(color):
    g = Graph()
    hb = gauss_hv(g, "hb", "aurea_source", "max(dotSize, 1.0) * 0.32", 0.5, src_scale=1.0)
    common = [E("dotShape", "Dot Shape", ["Round", "Square", "Line", "Diamond", "Ellipse"], 0),
              F("dotGain", "Ink Spread", 0.0, -0.5, 0.5), F("dotSoftness", "Dot Softness (px)", 0.0, 0, 20),
              F("blackGeneration", "Black Generation", 0.7, 0, 1)]
    if color:
        params = [F("dotSize", "Dot Size (px)", 7, 2, 120), A("screenAngle", "Rotate All", 0)] + common + [
            A("angleC", "Cyan Angle", 15), A("angleM", "Magenta Angle", 75), A("angleY", "Yellow Angle", 0),
            A("angleK", "Black Angle", 45), E("colorMode", "Mode", ["Mono", "CMYK", "Color Dots"], 1),
            C("inkColor", "Ink Color (Mono)", "#141414"), C("paperColor", "Paper Color", "#FFFFFF"),
            F("mixAmount", "Mix With Source", 100, 0, 100)]
        return fx("halftone-color", "SX Halftone Color", "S_HalftoneColor", "Stylize",
                  "Four-ink CMYK halftone with an independent screen angle per ink (rosettes), black generation, "
                  "ink spread and dot softness: each dot takes the prefiltered colour of its cell, neighbouring dots "
                  "merge correctly and edges are box-filtered.",
                  params, g.final(FL + _halftone_body(True), [hb]))
    params = [F("dotSize", "Dot Size (px)", 8, 2, 120), A("screenAngle", "Angle", 45)] + common + [
        E("colorMode", "Mode", ["Mono", "CMYK", "Color Dots"], 0), C("inkColor", "Ink Color", "#111111"),
        C("paperColor", "Paper Color", "#F4F0E6"), F("mixAmount", "Mix With Source", 100, 0, 100)]
    return fx("halftone", "SX Halftone", "S_Halftone", "Stylize",
              "One-ink halftone screen (or colour dots / CMYK) with dot size, angle, round, square, line, diamond "
              "or ellipse dots, ink spread and softness; anti-aliased, merged dots from the prefiltered image.",
              params, g.final(FL + _halftone_body(False), [hb]))


# ---------------------------------------------------------------- Kaleido
KALEIDO = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fl_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_d = q_px - q_c;
    float q_r = length(q_d);
    float q_n = max(floor(segments + 0.5), 1.0);
    float q_seg = 6.2831853 / q_n;
    float q_a = atan(q_d.y, q_d.x) - rotate - aurea.time.x * radians(spin);
    float q_m = mod(q_a, q_seg);
    q_m = min(q_m, q_seg - q_m) + segRotate;
    vec2 q_s = vec2(cos(q_m), sin(q_m)) * q_r / max(zoom, 0.01);
    vec2 q_l = (aurea_layer_uv(offset) * aurea.layer.xy + q_s) / aurea.layer.xy;
    int q_e = int(edgeMode + 0.5);
    float q_in = step(0.0, q_l.x) * step(0.0, q_l.y) * step(q_l.x, 1.0) * step(q_l.y, 1.0);
    if (q_e == 1) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    else if (q_e == 2) q_l = fract(q_l);
    vec4 q_col = q_warps(aurea_uv_from_layer(q_l));
    if (q_e == 0) q_col *= q_in;
    return q_col;
}
"""


def kaleido():
    return fx("kaleido", "SX Kaleido", "S_Kaleido", "Stylize",
              "Kaleidoscope: mirrored wedge segments around a center (seamless mirror folds), rotation and spin, "
              "segment rotation, zoom and source offset, transparent, reflected or wrapped edges; resampled with "
              "sharp bicubic or anisotropic filtering.",
              [PT("center", "Center", (0.5, 0.5)), F("segments", "Segments", 6, 1, 64), A("rotate", "Rotate", 0),
               F("spin", "Spin (deg/s)", 0, -360, 360), A("segRotate", "Segment Rotate", 0),
               F("zoom", "Zoom", 1, 0.05, 20), PT("offset", "Source Offset", (0.5, 0.5)),
               E("edgeMode", "Edges", ["Transparent", "Reflect", "Wrap"], 1)],
              Graph().final(FL + KALEIDO))


# ---------------------------------------------------------------- Mosaic
MOSAIC = r"""
// Edge distance (px, positive inside) of the tile containing q (rotated px), and its centre.
float mo_tile(vec2 q_q, int q_sh, float q_s, out vec2 q_cc) {
    if (q_sh == 1) {
        vec2 q_p = q_q / q_s;
        vec2 q_r = vec2(1.0, 1.7320508); vec2 q_h = q_r * 0.5;
        vec2 q_a = mod(q_p, q_r) - q_h; vec2 q_b = mod(q_p - q_h, q_r) - q_h;
        vec2 q_g = dot(q_a, q_a) < dot(q_b, q_b) ? q_a : q_b;
        q_cc = (q_p - q_g) * q_s;
        vec2 q_ag = abs(q_g);
        return (0.5 - max(q_ag.x, q_ag.x * 0.5 + q_ag.y * 0.8660254)) * q_s;
    }
    if (q_sh == 2) {
        float q_v = 2.0 * q_q.y / (q_s * 1.7320508);
        float q_u = q_q.x / q_s - q_v * 0.5;
        vec2 q_i = floor(vec2(q_u, q_v)); vec2 q_f = vec2(q_u, q_v) - q_i;
        bool q_up = q_f.x + q_f.y > 1.0;
        vec3 q_bc = q_up ? vec3(1.0 - q_f.x, 1.0 - q_f.y, q_f.x + q_f.y - 1.0) : vec3(q_f.x, q_f.y, 1.0 - q_f.x - q_f.y);
        vec2 q_ct = q_i + (q_up ? vec2(2.0 / 3.0) : vec2(1.0 / 3.0));
        q_cc = vec2((q_ct.x + q_ct.y * 0.5) * q_s, q_ct.y * q_s * 0.8660254);
        return min(q_bc.x, min(q_bc.y, q_bc.z)) * q_s * 0.8660254;
    }
    vec2 q_ci = floor(q_q / q_s);
    q_cc = (q_ci + 0.5) * q_s;
    vec2 q_l = abs(q_q - q_cc);
    return q_s * 0.5 - max(q_l.x, q_l.y);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fl_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_cs = cos(rotate); float q_sn = sin(rotate);
    mat2 q_rm = mat2(q_cs, -q_sn, q_sn, q_cs);
    vec2 q_q = q_rm * (q_px - q_c);
    float q_s = max(tileSize, 1.0);
    int q_sh = int(tileShape + 0.5);
    vec2 q_cc;
    float q_ed = mo_tile(q_q, q_sh, q_s, q_cc);
    vec2 q_t; vec2 q_t2;
    float q_ex = mo_tile(q_q + vec2(1.0, 0.0), q_sh, q_s, q_t);
    float q_ey = mo_tile(q_q + vec2(0.0, 1.0), q_sh, q_s, q_t2);
    vec2 q_cpx = q_c + transpose(q_rm) * q_cc;
    vec4 q_col = mp_var(aurea_uv_from_layer(q_cpx / aurea.layer.xy), q_s * 0.3);
    vec4 q_u = aurea_unpremultiply(q_col);
    vec3 q_srgb = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    // bevel: lit from the top left, falls off over 18% of the tile
    vec2 q_gr = vec2(q_ex - q_ed, q_ey - q_ed);
    vec2 q_n = transpose(q_rm) * q_gr;
    float q_bw = q_s * 0.18;
    float q_bv = (1.0 - smoothstep(0.0, q_bw, q_ed - gap * q_s * 0.5)) * dot(normalize(q_n + 1e-6), normalize(vec2(1.0, 1.0)));
    q_srgb = clamp(q_srgb + q_bv * edgeShade * 0.35, 0.0, 1.0);
    // tile coverage, box-filtered across the gap edge
    float q_fp = fl_fp();
    float q_m = clamp((q_ed - gap * q_s * 0.5) / q_fp + 0.5, 0.0, 1.0);
    vec3 q_o = mix(q_tosrgb(gapColor.rgb), q_srgb, q_m);
    float q_a = mix(gapColor.a * q_col.a, q_col.a, q_m);
    return vec4(q_tolin(q_o) * q_a, q_a);
}
"""


def mosaic():
    g = Graph()
    glsl, ins = blur_pyramid(g, "mp", "aurea_source", 1.0, levels=7)
    return fx("mosaic", "SX Mosaic", "S_Mosaic", "Stylize",
              "Square, hexagon or triangle tiles: each tile takes the area-averaged colour (gaussian pyramid) at its "
              "centre, tile edges are box-filtered against the gap colour, with a bevel lit from the top left, "
              "rotation and centre.",
              [F("tileSize", "Tile Size (px)", 24, 2, 500), E("tileShape", "Shape", ["Square", "Hexagon", "Triangle"], 0),
               PT("center", "Center", (0.5, 0.5)), A("rotate", "Rotate", 0), F("gap", "Gap", 0.06, 0, 0.5),
               C("gapColor", "Gap Color", "#000000"), F("edgeShade", "Edge Shade", 0.3, 0, 1)],
              g.final(FL + glsl + MOSAIC, ins))


# ---------------------------------------------------------------- Emboss
EMBOSS_PREP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    float q_l = dot(q_tosrgb(min(aurea_unpremultiply(q_c).rgb, vec3(1.0))), FL_Y) * q_c.a;
    return vec4(vec3(mix(q_l, q_c.a, alphaWeight)), 1.0);
}
"""
EMBOSS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec2 q_e = aurea_px_to_uv(vec2(1.0));
    float q_dx = (texture(ebv, uv + vec2(q_e.x, 0.0)).r - texture(ebv, uv - vec2(q_e.x, 0.0)).r) * 0.5;
    float q_dy = (texture(ebv, uv + vec2(0.0, q_e.y)).r - texture(ebv, uv - vec2(0.0, q_e.y)).r) * 0.5;
    vec3 q_n = normalize(vec3(-q_dx * height, -q_dy * height, 1.0));
    vec3 q_L = normalize(vec3(cos(lightAngle), -sin(lightAngle), max(lightElevation, 0.05)));
    float q_sh = dot(q_n, q_L) - q_L.z;
    float q_g = clamp(0.5 + q_sh * contrast * 0.5 / max(1.0 - q_L.z, 0.1), 0.0, 1.0);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    vec3 q_col = clamp(q_s + (q_g - 0.5) * 1.2, 0.0, 1.0);
    vec3 q_o = mix(vec3(q_g), q_col, colorMix);
    return vec4(q_tolin(q_o) * q_c.a, q_c.a);
}
"""


def emboss():
    g = Graph()
    g.add(FL + EMBOSS_PREP, "eh", 1.0)
    eb = gauss_hv(g, "eb", "eh", "width * 0.6", 1.0)
    return fx("emboss", "SX Emboss", "S_Emboss", "Stylize",
              "Relief from luminance and alpha: the height field is smoothed by an exact gaussian of the chosen "
              "width, normals come from central differences, lit by a directional light with angle and elevation, "
              "grey or mixed with the source colour.",
              [F("height", "Height", 6, 0, 60), F("width", "Width (px)", 1.5, 0.3, 30), A("lightAngle", "Light Angle", 135),
               F("lightElevation", "Light Elevation", 0.8, 0.05, 4), F("contrast", "Contrast", 1, 0, 4),
               F("colorMix", "Color Mix", 0.3, 0, 1), F("alphaWeight", "Alpha Weight", 0.3, 0, 1)],
              g.final(FL + EMBOSS, [eb]), margin=16)


# ---------------------------------------------------------------- Sketch
def sketch():
    g, ins = _sketch_graph("lineWidth * 0.7", "2.5 + strokeLength * 0.08")
    body = remap(PENCIL_FINAL, {"edgeStrength": "(edgeStrength * 0.01)", "shading": "(shading * 0.01)",
                                "paperTexture": "(paperTexture * 0.01)", "colorize": "(colorize * 0.01)",
                                "mixAmount": "(mixAmount * 0.01)"})
    return fx("sketch", "SX Sketch", "S_Sketch", "Stylize",
              "Pencil sketch: DoG outlines plus three layers of LIC pencil streaks (line integrals of a grain plate "
              "along the stroke angle) that build up with darkness, graphite catching on a 2048 px paper plate, "
              "optional colourise.",
              [F("lineWidth", "Line Width (px)", 1.2, 0.3, 8), F("edgeStrength", "Edge Strength", 100, 0, 400),
               F("shading", "Shading", 55, 0, 100), A("strokeAngle", "Stroke Angle", 35),
               F("strokeLength", "Stroke Length (px)", 20, 2, 120), C("pencilColor", "Line Color", "#2A2A2E"),
               C("paperColor", "Paper Color", "#F6F3EC"), F("paperTexture", "Paper Texture", 50, 0, 100),
               F("colorize", "Colorize", 0, 0, 100), F("mixAmount", "Mix With Source", 100, 0, 100)],
              g.final(FL + SKETCH_FN + body, ins), {**T_GRAIN, **T_PAPER}, margin=24)


# ---------------------------------------------------------------- Vignette
def vignette():
    g = Graph()
    glsl, ins = blur_pyramid(g, "vb", "aurea_source", 1.0, levels=6)
    body = remap(VIGNETTE_FINAL, {"size": "(size * 0.0118)", "softness": "(softness * 0.01)",
                                  "amount": "(amount * 0.01)", "roundness": "(roundness * 0.01)"})
    return fx("vignette", "SX Vignette", "S_Vignette", "Adjust",
              "Elliptical vignette with a quintic falloff (no visible edge): darken/tint, solid colour, desaturate, "
              "lighten or blur only, size, softness, roundness, aspect and rotation, blur that grows into the "
              "vignette, invert, blue-noise dither.",
              [PT("center", "Center", (0.5, 0.5)), F("size", "Size", 85, 1, 300), F("softness", "Softness", 60, 0, 200),
               F("amount", "Amount", 70, 0, 100), F("roundness", "Roundness", 0, 0, 100),
               F("aspectRatio", "Aspect", 1, 0.1, 10), A("rotation", "Rotate", 0),
               E("vignetteMode", "Mode", ["Darken (Tint)", "Solid Color", "Desaturate", "Lighten", "Blur Only"], 0),
               C("vignetteColor", "Color", "#000000"), F("blurAmount", "Blur (px)", 0, 0, 64),
               B("invert", "Invert", False)],
              g.final(FL + glsl + body, ins), T_BN, margin=64)


# ---------------------------------------------------------------- Tint (OKLab)
TINT = r"""
float tn_cbrt(float q_x) { return sign(q_x) * pow(abs(q_x), 1.0 / 3.0); }
vec3 tn_lab(vec3 q_c) {
    float q_l = tn_cbrt(dot(q_c, vec3(0.4122214708, 0.5363325363, 0.0514459929)));
    float q_m = tn_cbrt(dot(q_c, vec3(0.2119034982, 0.6806995451, 0.1073969566)));
    float q_s = tn_cbrt(dot(q_c, vec3(0.0883024619, 0.2817188376, 0.6299787005)));
    return vec3(0.2104542553 * q_l + 0.7936177850 * q_m - 0.0040720468 * q_s,
                1.9779984951 * q_l - 2.4285922050 * q_m + 0.4505937099 * q_s,
                0.0259040371 * q_l + 0.7827717662 * q_m - 0.8086757660 * q_s);
}
vec3 tn_rgb(vec3 q_b) {
    float q_l = q_b.x + 0.3963377774 * q_b.y + 0.2158037573 * q_b.z;
    float q_m = q_b.x - 0.1055613458 * q_b.y - 0.0638541728 * q_b.z;
    float q_s = q_b.x - 0.0894841775 * q_b.y - 1.2914855480 * q_b.z;
    q_l = q_l * q_l * q_l; q_m = q_m * q_m * q_m; q_s = q_s * q_s * q_s;
    return vec3(4.0767416621 * q_l - 3.3077115913 * q_m + 0.2309699292 * q_s,
                -1.2684380046 * q_l + 2.6097574011 * q_m - 0.3413193965 * q_s,
                -0.0041960863 * q_l - 0.7034186147 * q_m + 1.7076147010 * q_s);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_lin = max(q_u.rgb, 0.0);
    vec3 q_lab = tn_lab(q_lin);
    float q_t = clamp((q_lab.x - blackPoint) / max(whitePoint - blackPoint, 0.01), 0.0, 1.0);
    float q_tp = pow(q_t, exp2(-balance));
    vec3 q_s = tn_lab(max(tintShadows.rgb, 0.0)); vec3 q_m = tn_lab(max(tintMidtones.rgb, 0.0)); vec3 q_h = tn_lab(max(tintHighlights.rgb, 0.0));
    // quadratic through the three colours (smooth, passes exactly through each)
    vec3 q_g = q_s * (2.0 * q_tp * q_tp - 3.0 * q_tp + 1.0) + q_m * (4.0 * q_tp - 4.0 * q_tp * q_tp) + q_h * (2.0 * q_tp * q_tp - q_tp);
    q_g.x = mix(q_g.x, q_lab.x, preserveLuma);
    vec3 q_o = max(tn_rgb(q_g), 0.0);
    vec3 q_r = mix(q_lin, q_o, amount);
    vec3 q_sr = q_tosrgb(min(q_r, vec3(1.0)));
    vec2 q_bo = floor(q_hash3(vec3(aurea.time.y, 7.0, 3.0)).xy * 128.0);
    q_sr += (textureLod(bnTex, (gl_FragCoord.xy + q_bo) / 128.0, 0.0).r - 0.5) / 255.0;
    vec3 q_out = q_tolin(clamp(q_sr, 0.0, 1.0)) + max(q_r - 1.0, 0.0);
    return vec4(q_out * q_c.a, q_c.a);
}
"""


def tint():
    return fx("tint", "SX Tint", "S_Tint", "Adjust",
              "Three-way tint: the image lightness (OKLab) is mapped through a smooth curve passing exactly through "
              "the shadow, midtone and highlight colours, interpolated in OKLab so the ramp has no muddy or banded "
              "steps; optional luma preservation, balance, black and white points, blue-noise dither.",
              [F("amount", "Amount", 1, 0, 1), C("tintShadows", "Shadows Color", "#1B2440"),
               C("tintMidtones", "Midtones Color", "#8A7A6A"), C("tintHighlights", "Highlights Color", "#FFF1D6"),
               F("preserveLuma", "Preserve Luma", 1, 0, 1), F("balance", "Balance", 0, -2, 2),
               F("blackPoint", "Black Point", 0.0, 0, 0.9), F("whitePoint", "White Point", 1.0, 0.1, 2)],
              Graph().final(FL + TINT), T_BN)


# ---------------------------------------------------------------- Cartoon
def cartoon():
    g = Graph()
    g.add(bilateral("aurea_source", "smoothRadius", "colorTolerance * 0.004"), "cs1", 1.0)
    g.add(bilateral("cs1", "smoothRadius * 0.6", "colorTolerance * 0.0035"), "cs2", 1.0, ["cs1"])
    e1 = gauss_hv(g, "ce1", "cs2", "edgeWidth * 0.7", 1.0)
    e2 = gauss_hv(g, "ce2", e1, "edgeWidth * 0.7 * 1.249", 1.0)
    body = remap(CARTOON_FINAL, {"saturationBoost": "(saturationBoost * 0.01)", "edgeThreshold": "(edgeThreshold * 0.01)",
                                 "edgeStrength": "(edgeStrength * 0.01)"})
    return fx("cartoon", "SX Cartoon", "S_Cartoon", "Stylize",
              "Cartoon: two 2D bilateral passes for flat, edge-preserving colour, posterised lightness with "
              "anti-aliased band edges (hue kept) and XDoG ink lines composited over the colour.",
              [F("smoothRadius", "Smoothing (px)", 5, 0.5, 30), F("colorTolerance", "Color Tolerance", 30, 1, 100),
               F("levels", "Levels", 5, 2, 16), F("bandHardness", "Band Hardness", 0.85, 0, 1),
               F("saturationBoost", "Saturation", 20, -100, 200), F("edgeWidth", "Line Width (px)", 1.4, 0.5, 10),
               F("edgeThreshold", "Line Threshold", 25, 0, 100), F("edgeStrength", "Line Strength", 100, 0, 100),
               C("edgeColor", "Line Color", "#121212")],
              g.final(FL + body, ["cs2", e1, e2]), margin=24)


# ---------------------------------------------------------------- Bleach Bypass
def bleach_bypass():
    body = remap(BLEACH, {"amount": "(amount * 0.01)", "desaturate": "(desaturate * 0.01)",
                          "contrast": "(contrast * 0.01)", "brightness": "(brightness * 0.02)"})
    return fx("bleach-bypass", "SX Bleach Bypass", "S_BleachBypass", "Adjust",
              "Skip-bleach print: retained silver modelled as a neutral density image over the dyes (luminance "
              "contrast in stops plus desaturation), then a print curve with a highlight shoulder.",
              [F("amount", "Amount", 80, 0, 100), F("silver", "Silver Density", 1.0, 0, 3),
               F("desaturate", "Desaturate", 40, 0, 100), F("contrast", "Contrast", 20, -80, 200),
               F("brightness", "Brightness", 0, -100, 100)],
              Graph().final(FL + body), T_BN)


# ---------------------------------------------------------------- Chromatic Aberration
CHROMA = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fl_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_d = q_px - q_c;
    float q_len = length(q_d);
    float q_rn = q_len / (0.5 * length(aurea.layer.xy));
    vec2 q_dir = q_d / max(q_len, 1e-4);
    vec2 q_rad = q_dir * amount * pow(max(q_rn, 1e-4), max(falloff, 0.1));
    vec2 q_lat = vec2(cos(lateralAngle), sin(lateralAngle)) * lateral;
    vec2 q_sp = q_rad + q_lat;
    bool q_spec = quality > 0.5;
    int q_n = q_spec ? int(clamp(ceil(length(q_sp) * aurea.layer.z * 2.0) + 4.0, 6.0, 32.0)) : 3;
    float q_j = q_jit0();
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_aa = 0.0; float q_wa = 0.0;
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = q_spec ? (float(q_i) + q_j) / float(q_n) : float(q_i) * 0.5;
        vec3 q_w = q_spec ? q_spectrum(q_t) : (q_i == 0 ? vec3(1.0, 0.0, 0.0) : (q_i == 1 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0)));
        vec2 q_o = q_sp * (0.5 - q_t) * 2.0;
        vec4 q_s = q_spec ? texture(aurea_source, uv - aurea_px_to_uv(q_o)) : q_bicubic(aurea_source, uv - aurea_px_to_uv(q_o));
        q_acc += q_s.rgb * q_w; q_ws += q_w;
        float q_wl = dot(q_w, vec3(0.3333)); q_aa += q_s.a * q_wl; q_wa += q_wl;
    }
    vec3 q_rgb = q_acc / max(q_ws, vec3(1e-4));
    float q_a = clamp(q_aa / max(q_wa, 1e-4), 0.0, 1.0);
    return vec4(min(q_rgb, vec3(q_a) * 64.0), q_a);
}
"""


def chromatic_aberration():
    return fx("chromatic-aberration", "SX Chromatic Aberration", "S_ChromaticAberration", "Stylize",
              "Lens colour fringing: radial channel scaling growing with radius (falloff exponent) plus a lateral "
              "shift; RGB mode uses three bicubic samples, Spectral mode integrates 6 to 32 jittered wavelengths "
              "(as many as the spread needs) with energy-balanced spectrum weights so white stays white.",
              [PT("center", "Center", (0.5, 0.5)), F("amount", "Amount (px at corner)", 6, -100, 100),
               F("falloff", "Falloff", 1.5, 0.1, 6), F("lateral", "Lateral Shift (px)", 0, 0, 100),
               A("lateralAngle", "Lateral Angle", 0), E("quality", "Quality", ["RGB", "Spectral"], 1)],
              Graph().final(FL + CHROMA), margin=120)


EFFECTS = [film_effect(), grain(), digital_damage(), halftone(False), halftone(True), kaleido(), mosaic(), emboss(),
           sketch(), vignette(), tint(), cartoon(), bleach_bypass(), chromatic_aberration()]
