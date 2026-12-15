"""CX Film Style / Art Looks (v3): Continuum film and art filters with the original control sets.

Control names, order and menus follow the Continuum documentation (interface facts only; every description and
all maths are written independently). Rendering:
  Film Damage     colour, flicker, shake (4 edge types), per-channel grain plates, dirt, hairs and analytic
                  scratches with lifetimes, all in layer px.
  Film Glow       9-level pyramid glow with matte layer, threshold colour, RGB independent glows, alpha modes.
  Film Grain      per-dye grain plates with softness, seed, auto animation and tint.
  Film Process    pre-process, lens misting from a gaussian pyramid, print curve, three-way tinting, post.
  Bleach / Strips retained silver density, two-strip additive / subtractive printing, three-strip dye transfer.
  Damaged TV      signal chain: wandering signal, distorted edges, gun offsets, ghosts, snow, lines, scanlines.
  Vignette        quintic falloff, colour / blur / both, squareness, stretch, five combine modes.
  Grunge          texture compositor with displacement, bump, erosion, shake, flicker, scratches, orbs, dust,
                  scan lines, spotlight, vignette, aberration, noise, grain, blur and glow groups.
  Art looks       generalised Kuwahara and bilateral abstraction, XDoG lines with morphology, LIC graphite
                  strokes, halftone screens, watercolour pigment density (Bousseau et al. 2006), temporal
                  smoothing from AUREA frame history.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, vis, visall
from qlib import Graph, bloom_stack, gauss_hv, blur_pyramid
from cx_common import LIBS, AM, CX_APPLY, apply_params, cc_group, cc_expr, mixo_param


def tex(asset, filt="linear", wrap="repeat"):
    return {"asset": asset, "colorSpace": "data", "filter": filt, "wrap": wrap}


T_BN = {"bnTex": tex("bluenoise_128.png", "nearest")}
T_GRAIN = {"grainTex": tex("grain_1024.png")}
T_DUST = {"dustTex": tex("dust_2048.png")}
T_PAPER = {"paperTex": tex("paper_2048.png")}

# Shared helpers for this module (prefix fl_).
FL = r"""
const vec3 FL_Y = vec3(0.2126, 0.7152, 0.0722);
vec2 fl_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float fl_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
float fl_frame(float q_sp) { return floor(aurea.time.y * max(q_sp, 0.0) + 1e-3); }
vec3 fl_h(float q_a, float q_b, float q_c) { return q_hash3(vec3(q_a, q_b, q_c)); }
vec2 fl_rot(vec2 q_p, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_p.x - q_s * q_p.y, q_s * q_p.x + q_c * q_p.y); }
// Box-filtered coverage of a band of half-width q_w at distance q_d for a pixel q_a wide (same units).
float fl_cov(float q_d, float q_w, float q_a) {
    q_w = max(q_w, 0.0);
    return clamp((min(q_d + 0.5 * q_a, q_w) - max(q_d - 0.5 * q_a, -q_w)) / max(q_a, 1e-4), 0.0, 1.0);
}
// uv of a tiling package texture at layer px q_px: one texel = q_sz px, offset in texels, dihedral variant.
vec2 fl_tuv(sampler2D q_t, vec2 q_px, float q_sz, vec2 q_off, float q_var) {
    vec2 q_p = q_px / max(q_sz, 1e-3);
    float q_v = mod(floor(q_var), 8.0);
    if (q_v >= 4.0) { q_p.x = -q_p.x; q_v -= 4.0; }
    if (q_v > 2.5) q_p = vec2(q_p.y, -q_p.x);
    else if (q_v > 1.5) q_p = -q_p;
    else if (q_v > 0.5) q_p = vec2(-q_p.y, q_p.x);
    return (q_p + q_off) / vec2(textureSize(q_t, 0));
}
// Blue-noise dither value in -0.5..0.5, pixel locked, re-shuffled per frame.
float fl_bn(sampler2D q_b, float q_fr) {
    vec2 q_o = floor(fl_h(q_fr, 7.0, 3.0).xy * 128.0);
    return textureLod(q_b, (gl_FragCoord.xy + q_o) / 128.0, 0.0).r - 0.5;
}
float fl_logit1(float q_v) { q_v = clamp(q_v, 1e-5, 1.0 - 1e-5); return log(q_v / (1.0 - q_v)); }
vec3 fl_logit(vec3 q_v) { q_v = clamp(q_v, vec3(1e-5), vec3(1.0 - 1e-5)); return log(q_v / (1.0 - q_v)); }
vec3 fl_sigm(vec3 q_x) { return 1.0 / (1.0 + exp(-clamp(q_x, -30.0, 30.0))); }
// Scene linear to an extended display value: sRGB up to 1.0, then log2 (HDR keeps its detail).
vec3 fl_ext(vec3 q_e) { return q_tosrgb(min(q_e, vec3(1.0))) + log2(max(q_e, vec3(1.0))) * 0.3; }
// Film print curve: shoulder roll-off of highlights (HDR included), then a logit contrast around the
// pivot with a softer toe. q_con = slope at the pivot (1 = neutral). Returns display sRGB 0..1.
vec3 fl_curve(vec3 q_e, float q_con, float q_toe, float q_sh, float q_piv) {
    vec3 q_v = fl_ext(max(q_e, vec3(0.0)));
    float q_k = 1.0 - clamp(q_sh, 0.0, 1.0) * 0.45;
    vec3 q_o = clamp((q_v - q_k) / max(1.0 - q_k, 1e-3), 0.0, 12.0);
    vec3 q_r = q_k + (1.0 - q_k) * tanh(q_o);
    q_v = mix(min(q_v, vec3(1.0)), q_r, step(vec3(q_k), q_v));
    float q_lp = fl_logit1(q_piv);
    vec3 q_l = fl_logit(q_v);
    vec3 q_t = smoothstep(vec3(q_lp - 1.5), vec3(q_lp + 1.5), q_l);
    vec3 q_a = max(q_con, 0.05) * mix(vec3(1.0 - 0.6 * clamp(q_toe, 0.0, 1.0)), vec3(1.0), q_t);
    return fl_sigm(q_lp + q_a * (q_l - q_lp));
}
"""



def fx(slug, name, orig, cat, desc, params, passes, textures=None, margin=0, **kw):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params, passes=passes)
    if textures:
        d["textures"] = textures
    if margin:
        d["margin"] = margin
    d.update(kw)
    return d


def G():
    return Graph(libs=LIBS)


def single(body):
    return G().final(FL + body)


# ================================================================ Film Damage
FILM_DAMAGE = r"""
vec2 fd_edge(vec2 q_l, out float q_ok) {
    int q_e = int(edgeType + 0.5);
    q_ok = 1.0;
    if (q_e == 0) { q_l = 1.0 - abs(1.0 - mod(q_l, 2.0)); }
    else if (q_e == 3) { q_l = clamp(q_l, vec2(0.0), vec2(1.0)); }
    else { q_ok = step(0.0, q_l.x) * step(q_l.x, 1.0) * step(0.0, q_l.y) * step(q_l.y, 1.0); }
    return q_l;
}
vec4 aurea_main(vec2 uv) {
    float q_fr = fl_frame(1.0);
    float q_t = aurea.time.x;
    vec4 q_c0 = texture(aurea_source, uv);
    // shake: smooth gate weave plus per-frame jitter, in layer px
    vec2 q_sh = vec2(0.0);
    if (shakeOn > 0.5) {
        float q_ss = q_t * max(shakeSpeed, 0.0);
        q_sh = vec2(q_noise(vec3(q_ss * 2.1, 3.1, 1.0)) * 0.7 + (fl_h(floor(q_ss * 12.0), 11.0, 0.0).x - 0.5) * 0.6,
                    q_noise(vec3(q_ss * 1.7, 7.7, 2.0)) * 0.7 + (fl_h(floor(q_ss * 12.0), 13.0, 0.0).x - 0.5) * 0.6) * vec2(shakeX, shakeY);
        if (posClamp > 0.5) q_sh = floor(q_sh + 0.5);
    }
    float q_ok;
    vec2 q_l = fd_edge(aurea_layer_uv(uv) - q_sh / aurea.layer.xy, q_ok);
    vec4 q_c = q_bicubic(aurea_source, aurea_uv_from_layer(q_l));
    if (int(edgeType + 0.5) == 1) q_c = mix(vec4(0.0, 0.0, 0.0, 1.0), q_c, q_ok);
    else q_c *= q_ok;
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    vec3 q_x = max(q_u.rgb - 1.0, 0.0);
    vec2 q_p = fl_px(uv) - q_sh;
    float q_a = fl_fp();
    if (colorOn > 0.5) {
        q_s = (q_s - 0.5) * (1.0 + contrast * 0.01) + 0.5 + brightness * 0.005;
        float q_y = dot(q_s, FL_Y);
        q_s = vec3(q_y) + (q_s - q_y) * max(1.0 + saturation * 0.01, 0.0);
        vec3 q_tc = q_tosrgb(tintColor.rgb); q_tc /= max(dot(q_tc, FL_Y), 0.05);
        q_s = mix(q_s, vec3(dot(q_s, FL_Y)) * q_tc, tintAmount * 0.01);
    }
    if (flickerOn > 0.5) {
        float q_fs = q_t * max(flickerSpeed, 0.0);
        float q_fl = ((fl_h(floor(q_fs * 24.0), 5.0, 0.0).x - 0.5) * 0.5 + q_noise(vec3(q_fs * 2.3, 1.3, 0.0)) * 0.25) * flickerAmount * 0.01;
        q_s *= 1.0 + q_fl;
        if (brightClamp > 0.5) q_s = clamp(q_s, 0.0, 1.0);
    }
    // dirt specks from the plate: size from the radius range, complexity mixes a second scale, gradient softens
    if (dirtOn > 0.5) {
        float q_dsz = max((minDirtR + maxDirtR) * 0.16, 0.2);
        vec3 q_hd = fl_h(q_fr, 21.0, dirtSeed);
        float q_d1 = textureLod(dustTex, fl_tuv(dustTex, q_p, q_dsz, q_hd.xy * 2048.0, q_hd.z * 8.0), 0.0).r;
        float q_d2 = textureLod(dustTex, fl_tuv(dustTex, q_p, max(minDirtR * 0.3, 0.2), q_hd.yx * 2048.0 + 333.0, q_hd.z * 8.0 + 3.0), 0.0).r;
        float q_dv = max(q_d1, q_d2 * dirtComplexity * 0.01);
        float q_dm = q_noise01(vec3(q_p / 170.0, q_fr * 1.7 + dirtSeed));
        float q_den = dirtDensity * 0.01;
        float q_g = mix(0.04, 0.45, dirtGradient * 0.01);
        float q_dust = smoothstep(0.5 - q_g, 0.5 + q_g * 0.3, q_dv) * smoothstep(1.0 - q_den - 0.1, 1.0 - q_den + 0.1, q_dm);
        float q_wh = step(0.7, fl_h(floor(q_p.x / 37.0), floor(q_p.y / 37.0), q_fr + dirtSeed).x);
        vec3 q_dc = q_tosrgb(mix(dirtBlack.rgb, dirtWhite.rgb, q_wh));
        q_s = mix(q_s, q_dc, clamp(q_dust * dirtOpacity * 0.01, 0.0, 1.0));
    }
    // hairs stay in the gate for a few frames
    if (hairOn > 0.5) {
        float q_hf = floor(q_fr / 8.0);
        vec3 q_hh = fl_h(q_hf, 23.0, hairSeed);
        float q_hs = max(hairLength / 60.0, 0.2);
        vec2 q_hu = fl_tuv(dustTex, q_p, q_hs, q_hh.xy * 2048.0, q_hh.z * 8.0);
        float q_hv = textureLod(dustTex, q_hu, 0.0).g;
        vec2 q_ho = vec2(hairWidth * 0.002, 0.0) / q_hs;
        q_hv = max(q_hv, textureLod(dustTex, q_hu + q_ho / 2048.0, 0.0).g * 0.8);
        q_hv = pow(clamp(q_hv, 0.0, 1.0), 1.0 / max(hairThick, 0.1));
        float q_hm = smoothstep(1.0 - hairDensity * 0.01 - 0.08, 1.0 - hairDensity * 0.01 + 0.08, q_noise01(vec3(q_p / 260.0, q_hf * 2.1 + 9.0 + hairSeed)));
        q_s = mix(q_s, vec3(0.02), clamp(q_hv * q_hm * hairOpacity * 0.01, 0.0, 1.0));
    }
    // scratches: analytic vertical lines with a random lifetime between min and max, drift and break up
    if (scratchOn > 0.5) {
        float q_n = scratchDensity * 0.2;
        for (int q_k = 0; q_k < 20; ++q_k) {
            float q_fk = float(q_k);
            if (q_fk >= q_n) break;
            vec3 q_h0 = fl_h(q_fk, 41.0, scratchSeed);
            float q_life = max(mix(minLife, maxLife, q_h0.x), 1.0);
            float q_ph = q_fr / q_life + q_h0.y;
            float q_id = floor(q_ph); float q_tt = q_ph - q_id;
            vec3 q_h = fl_h(q_id, q_fk + 43.0, scratchSeed);
            float q_x0 = q_h.x * aurea.layer.x + (q_h.y - 0.5) * 60.0 * q_tt
                       + q_noise(vec3(q_p.y / 220.0, q_id * 3.7 + q_fk * 1.3, 2.0)) * 4.0;
            float q_w = scratchWidth * (0.4 + 0.9 * q_h.y) * 0.5;
            float q_dd = abs(q_p.x - q_x0);
            float q_cv = fl_cov(q_dd, q_w, q_a) + 0.2 * fl_cov(q_dd, q_w * 3.0, q_a);
            float q_br = smoothstep(-0.35, 0.1, q_noise(vec3(q_p.y / 120.0, q_id * 1.9 + q_fk * 5.1, 3.0)));
            float q_en = smoothstep(0.0, 0.06, q_tt) * smoothstep(1.0, 0.9, q_tt);
            float q_op = mix(minScratchOp, maxScratchOp, q_h.z) * 0.01;
            float q_v = clamp(q_cv, 0.0, 1.0) * q_br * q_en * q_op;
            vec3 q_sc = q_tosrgb(fract(q_h.z * 7.13) < 0.65 ? scratchWhite.rgb : scratchBlack.rgb);
            q_s = mix(q_s, q_sc, q_v);
        }
    }
    // grain: one plate per channel, sized independently
    if (grainOn > 0.5) {
        vec3 q_hg = fl_h(q_fr, 51.0, 0.0);
        float q_gr = (textureLod(grainTex, fl_tuv(grainTex, q_p, redSize, q_hg.xy * 1024.0, q_hg.z * 8.0), 0.0).r - 0.5) / 0.16;
        float q_gg = (textureLod(grainTex, fl_tuv(grainTex, q_p, greenSize, q_hg.yz * 1024.0, q_hg.x * 8.0), 0.0).g - 0.5) / 0.16;
        float q_gb = (textureLod(grainTex, fl_tuv(grainTex, q_p, blueSize, q_hg.zx * 1024.0, q_hg.y * 8.0), 0.0).b - 0.5) / 0.16;
        vec3 q_gn = mono > 0.5 ? vec3(q_gg) : vec3(q_gr, q_gg, q_gb);
        float q_gl = dot(q_s, FL_Y);
        q_s += q_gn * vec3(redAmt, greenAmt, blueAmt) * 0.0011 * (0.35 + 2.6 * q_gl * (1.0 - q_gl));
    }
    q_s += fl_bn(bnTex, q_fr) / 255.0;
    vec3 q_o = q_tolin(clamp(q_s, 0.0, 1.0)) + q_x;
    vec4 q_r = vec4(q_o * q_c.a, q_c.a);
    return cx_mixo(q_r, q_c0, mixOrig);
}
"""


def film_damage():
    params = [B("colorOn", "Color On", True)]
    params += visall([F("brightness", "Brightness", 0, -100, 100), F("contrast", "Contrast", 10, -100, 100),
                      F("saturation", "Saturation", -30, -100, 100), C("tintColor", "Tint Color", "#E9C89B"),
                      F("tintAmount", "Tint Amount", 30, 0, 100)], "colorOn", True)
    params += [B("flickerOn", "Flicker On", True)]
    params += visall([F("flickerAmount", "Flicker Amount", 25, 0, 100), F("flickerSpeed", "Flicker Speed", 1, 0, 10),
                      B("brightClamp", "Brightness Clamp", True)], "flickerOn", True)
    params += [B("shakeOn", "Shake On", True)]
    params += visall([F("shakeX", "Shake X", 1.0, 0, 100), F("shakeY", "Shake Y", 1.5, 0, 100),
                      F("shakeSpeed", "Shake Speed", 1, 0, 10),
                      E("edgeType", "Edge Type", ["Mirror", "Black", "Transparent", "Smear"], 0),
                      B("posClamp", "Position Clamp", False)], "shakeOn", True)
    params += [B("grainOn", "Grain On", True)]
    params += visall([B("mono", "Monochromatic", False), F("redAmt", "Red Amount", 30, 0, 100),
                      F("greenAmt", "Green Amount", 30, 0, 100), F("blueAmt", "Blue Amount", 40, 0, 100),
                      F("redSize", "Red Grain Size", 1.0, 0.3, 8), F("greenSize", "Green Grain Size", 1.0, 0.3, 8),
                      F("blueSize", "Blue Grain Size", 1.3, 0.3, 8)], "grainOn", True)
    params += [B("dirtOn", "Dirt On", True)]
    params += visall([F("dirtDensity", "Dirt Density", 40, 0, 100), I("dirtSeed", "Dirt Random Seed", 1, 0, 9999),
                      F("minDirtR", "Min Dirt Radius", 1.0, 0, 50), F("maxDirtR", "Max Dirt Radius", 6, 0, 100),
                      F("dirtComplexity", "Dirt Complexity", 50, 0, 100), F("dirtGradient", "Dirt Gradient", 30, 0, 100),
                      F("dirtOpacity", "Dirt Opacity", 85, 0, 100), C("dirtBlack", "Dirt Black Color", "#0B0A09"),
                      C("dirtWhite", "Dirt White Color", "#F4F1E8")], "dirtOn", True)
    params += [B("hairOn", "Hair On", True)]
    params += visall([F("hairDensity", "Hair Density", 30, 0, 100), I("hairSeed", "Hair Random Seed", 2, 0, 9999),
                      F("hairThick", "Hair Thickness", 1.0, 0.25, 5), F("hairLength", "Hair Length", 60, 5, 600),
                      F("hairWidth", "Hair Width", 15, 0, 100), F("hairOpacity", "Hair Opacity", 85, 0, 100)],
                     "hairOn", True)
    params += [B("scratchOn", "Scratches On", True)]
    params += visall([F("scratchDensity", "Scratch Density", 20, 0, 100), F("minLife", "Min Lifetime", 8, 1, 300),
                      F("maxLife", "Max Lifetime", 40, 1, 600), I("scratchSeed", "Scratch Random Seed", 3, 0, 9999),
                      F("scratchWidth", "Scratch Width", 1.5, 0.25, 20),
                      F("minScratchOp", "Min Scratch Opacity", 30, 0, 100),
                      F("maxScratchOp", "Max Scratch Opacity", 85, 0, 100),
                      C("scratchWhite", "Scratch White Color", "#F2EFE6"),
                      C("scratchBlack", "Scratch Black Color", "#121212")], "scratchOn", True)
    params += [mixo_param()]
    presets = [{"id": "old-reel", "name": "Old Reel", "set": {"tintAmount": 60, "dirtDensity": 60, "scratchDensity": 40,
                                                              "flickerAmount": 40}},
               {"id": "light-wear", "name": "Light Wear", "set": {"dirtDensity": 15, "hairOn": False, "scratchDensity": 8,
                                                                  "flickerAmount": 10, "tintAmount": 0}},
               {"id": "bw-newsreel", "name": "B&W Newsreel", "set": {"saturation": -100, "tintAmount": 0, "mono": True,
                                                                     "contrast": 30, "shakeY": 3}},
               {"id": "shaky-gate", "name": "Shaky Gate", "set": {"shakeX": 4, "shakeY": 6, "shakeSpeed": 2, "edgeType": 1}}]
    return fx("film-damage", "CX Film Damage", "BCC Film Damage", "Film Style",
              "Aged film print in groups like the original: colour (brightness, contrast, saturation, tint), flicker "
              "with brightness clamp, shake with four edge types, per-channel grain from real plates, dirt specks "
              "with radius range, complexity, gradient and black / white colours, hairs that stay in the gate, and "
              "analytic scratches with random lifetimes, widths and opacities. Every group can be switched off.",
              params, single(FILM_DAMAGE), {**T_DUST, **T_GRAIN, **T_BN}, margin=24, presets=presets)


# ================================================================ Film Glow
FG_FN = r"""
float fg_mt(vec2 uv, int q_c) {
    if (!matteLayer_connected) return 1.0;
    vec4 q_m = texture(matteLayer, aurea_layer_uv(uv));
    int q_t = int(matteType + 0.5);
    float q_v = q_t <= 1 ? q_m[q_c] : (q_t <= 3 ? aurea_luma(q_m.rgb) : q_m.a);
    return (q_t == 1 || q_t == 3 || q_t == 5) ? 1.0 - q_v : q_v;
}
vec3 fg_extract(vec4 q_c, vec2 uv, bool q_desat) {
    vec4 q_s = aurea_unpremultiply(q_c);
    vec3 q_e = q_tosrgb(min(q_s.rgb, vec3(64.0)));
    vec3 q_th = vec3(glowThr * 0.01) + thrColor.rgb;
    vec3 q_w = clamp((q_e - q_th) / max(1.0 - q_th, vec3(0.02)), 0.0, 8.0);
    vec3 q_col = q_c.rgb * clamp(q_w, 0.0, 1.0) + max(q_c.rgb - 1.0, 0.0) * 0.5;
    q_col *= vec3(fg_mt(uv, 0), fg_mt(uv, 1), fg_mt(uv, 2));
    float q_ga = glowFromAlpha * 0.01;
    if (q_ga > 0.0) q_col = int(glowAlphaMode + 0.5) == 0 ? mix(q_col, vec3(q_c.a), q_ga) : q_col + vec3(q_c.a) * q_ga;
    if (q_desat) { float q_l = aurea_luma(q_col); q_col = mix(q_col, vec3(q_l), glowDesat * 0.01); }
    return q_col;
}
"""
FG_EXTRACT = FG_FN + r"""
vec4 aurea_main(vec2 uv) { return vec4(fg_extract(q_downk(aurea_source, uv), uv, true), 0.0); }
"""
FG_FINAL = r"""
vec3 fg_ch(vec2 uv, float q_R, float q_tail) { return fg_bloom(uv, q_R, q_tail).rgb; }
vec4 aurea_main(vec2 uv) {
    vec4 q_base = texture(aurea_source, uv);
    int q_v = int(view + 0.5);
    if (q_v == 2) return vec4(fg_extract(q_base, uv, false), 1.0);
    if (q_v == 3) return vec4(fg_extract(q_base, uv, true), 1.0);
    float q_R = max(glowRadius, 0.5);
    float q_tail = int(blurType + 0.5) == 0 ? 0.08 : 0.08 + 0.05 * clamp(triIter, 1.0, 8.0);
    vec3 q_g;
    if (rgbIndep > 0.5) {
        vec3 q_sc = vec3(redScale * sqrt(max(redSX * redSY, 0.0)) * 0.01, greenScale * sqrt(max(greenSX * greenSY, 0.0)) * 0.01,
                         blueScale * sqrt(max(blueSX * blueSY, 0.0)) * 0.01) * 0.01;
        q_g = vec3(fg_ch(uv, q_R * max(q_sc.r, 0.01), q_tail).r, fg_ch(uv, q_R * max(q_sc.g, 0.01), q_tail).g,
                   fg_ch(uv, q_R * max(q_sc.b, 0.01), q_tail).b);
    } else q_g = fg_ch(uv, q_R, q_tail);
    q_g *= glowColor.rgb * glowInt * 0.012;
    if (avoidClip < 0.5) {
        vec2 q_l = aurea_layer_uv(uv);
        vec2 q_e = min(q_l, 1.0 - q_l) * aurea.layer.xy / max(q_R, 1.0);
        q_g *= smoothstep(0.0, 1.0, min(q_e.x, q_e.y));
    }
    vec4 q_gl = cx_light(q_g);
    if (q_v == 1) return q_gl;
    vec4 q_b = q_base * sourceOpacity * 0.01;
    vec4 q_over = cx_applym(q_b, q_gl, applyMode, applyMix * 0.01);
    vec4 q_under = q_b + q_gl * (1.0 - q_b.a);
    vec4 q_r = mix(q_under, q_over, clamp(glowUnder * 0.01, 0.0, 1.0));
    q_r.a = max(q_r.a, clamp(aurea_luma(q_g) * glowBoostAlpha * 0.01, 0.0, 1.0));
    return cx_mixo(q_r, q_base, mixOrig);
}
"""


def film_glow():
    g = G()
    cons, ins = bloom_stack(g, "fg", FG_EXTRACT, aspect="0.5 * log(max(xWidth, 1.0) / max(yWidth, 1.0))")
    rgb = []
    for c, n in (("red", "Red"), ("green", "Green"), ("blue", "Blue")):
        rgb += [F(f"{c}Scale", f"{n} Scale", 100, 0, 400), F(f"{c}SX", f"{n} X", 100, 0, 400),
                F(f"{c}SY", f"{n} Y", 100, 0, 400)]
    params = [B("avoidClip", "Avoid Clipping", True),
              E("view", "View", ["Output", "Glow", "Threshold", "Threshold w Boost + Desat"], 0),
              F("glowInt", "Glow Intensity", 100, 0, 1000), C("glowColor", "Glow Color", "#FFFFFF"),
              F("glowRadius", "Glow Radius", 40, 0, 1000), F("xWidth", "X Width", 100, 1, 400),
              F("yWidth", "Y Width", 100, 1, 400), F("glowDesat", "Glow Desaturation", 0, 0, 100),
              F("glowThr", "Glow Threshold", 55, 0, 100), C("thrColor", "Threshold Color", "#000000"),
              LI("matteLayer", "Matte Layer"),
              E("matteType", "Matte Type", ["Color", "Color Inverted", "Luma", "Luma Inverted", "Alpha",
                                            "Alpha Inverted"], 2),
              E("blurType", "Blur Type", ["Box", "Triangle"], 1),
              vis(F("triIter", "Triangle Blur Iterations", 2, 1, 8), "blurType", 1),
              B("rgbIndep", "RGB Independent Glows", False)]
    params += visall(rgb, "rgbIndep", True)
    params += [F("glowFromAlpha", "Glow From Alpha", 0, 0, 100),
               E("glowAlphaMode", "Glow Alpha Mode", ["Blend", "Add"], 0),
               F("glowBoostAlpha", "Glow Boost Alpha", 0, 0, 100), F("glowUnder", "Glow Under Source", 100, 0, 100),
               F("sourceOpacity", "Source Opacity", 100, 0, 100)]
    params += apply_params(default="Screen") + [mixo_param()]
    presets = [{"id": "promist", "name": "Soft Diffusion", "set": {"glowRadius": 60, "glowThr": 35, "glowInt": 70}},
               {"id": "halation", "name": "Warm Halation", "set": {"glowColor": "#FFB07A", "glowRadius": 90, "glowThr": 65,
                                                                   "glowInt": 140}},
               {"id": "cold", "name": "Cold Glow", "set": {"glowDesat": 70, "glowColor": "#BFD9FF"}},
               {"id": "chromatic", "name": "Chromatic Spread", "set": {"rgbIndep": True, "redScale": 160, "blueScale": 70}}]
    return fx("film-glow", "CX Film Glow", "BCC Film Glow", "Film Style",
              "Film diffusion glow on a 9-level pyramid (1.5 px to 512 px): per-channel threshold colour, matte layer "
              "with six matte types, X/Y width, glow desaturation, box or triangle falloff, independent red / green / "
              "blue glow scales, glow from alpha (blend or add) with alpha boost, glow under / over the source, "
              "source opacity, 32 apply modes and threshold views. Avoid Clipping lets the glow pass the layer edge.",
              params, g.final(FL + FG_FN + cons + FG_FINAL, ins), T_BN, margin=256, presets=presets)


# ================================================================ Film Grain
FILM_GRAIN = r"""
float gr_plate(vec2 q_p, float q_sz, vec3 q_h, int q_ch, float q_soft) {
    vec2 q_tu = fl_tuv(grainTex, q_p, q_sz, q_h.xy * 1024.0, q_h.z * 8.0);
    float q_g = textureLod(grainTex, q_tu, 0.0)[q_ch];
    if (q_soft > 0.001) {
        float q_o = 0.75 / 1024.0;
        float q_b = 0.25 * (textureLod(grainTex, q_tu + vec2(q_o, 0.0), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(q_o, 0.0), 0.0)[q_ch]
                          + textureLod(grainTex, q_tu + vec2(0.0, q_o), 0.0)[q_ch] + textureLod(grainTex, q_tu - vec2(0.0, q_o), 0.0)[q_ch]);
        q_g = mix(q_g, 0.5 + (q_b - 0.5) * 1.5, q_soft);
    }
    return (q_g - 0.5) / 0.16;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    vec3 q_x = max(q_u.rgb - 1.0, 0.0);
    float q_fr = autoAnimate > 0.5 ? fl_frame(1.0) : 0.0;
    vec2 q_p = fl_px(uv);
    vec3 q_h = fl_h(q_fr, 61.0, grainSeed);
    float q_soft = int(blurQuality + 0.5) == 0 ? 0.0 : (int(blurQuality + 0.5) == 1 ? 0.35 : 0.7);
    vec3 q_n = vec3(gr_plate(q_p, redSize, q_h, 0, q_soft), gr_plate(q_p, greenSize, q_h.yzx, 1, q_soft),
                    gr_plate(q_p, blueSize, q_h.zxy, 2, q_soft));
    if (mono > 0.5) q_n = vec3(dot(q_n, vec3(0.3333)) * 1.3);
    vec3 q_rs = 0.35 + 2.6 * q_s * (1.0 - q_s);
    vec3 q_vis = min(vec3(1.0), aurea.layer.z * vec3(redSize, greenSize, blueSize));
    q_s += q_n * vec3(redAmt, greenAmt, blueAmt) * 0.0012 * q_rs * q_vis;
    if (tintOn > 0.5) {
        vec3 q_tc = q_tosrgb(tintColor.rgb); q_tc /= max(dot(q_tc, FL_Y), 0.05);
        q_s = mix(q_s, vec3(dot(q_s, FL_Y)) * q_tc, tintAmount * 0.01);
    }
    vec4 q_r = vec4((q_tolin(clamp(q_s, 0.0, 1.0)) + q_x) * q_c.a, q_c.a);
    return cx_mixo(q_r, q_c, mixOrig);
}
"""


def film_grain():
    params = [B("mono", "Monochromatic", False), F("redAmt", "Red Amount", 40, 0, 100),
              F("greenAmt", "Green Amount", 40, 0, 100), F("blueAmt", "Blue Amount", 55, 0, 100),
              F("redSize", "Red Grain Size", 1.0, 0.3, 8), F("greenSize", "Green Grain Size", 1.0, 0.3, 8),
              F("blueSize", "Blue Grain Size", 1.3, 0.3, 8), E("blurQuality", "Blur Quality", ["Low", "Medium", "High"], 1),
              I("grainSeed", "Random Seed", 0, 0, 9999), B("autoAnimate", "Auto Animate", True),
              B("tintOn", "Film Tint On", False)]
    params += visall([C("tintColor", "Film Tint Color", "#E6C9A0"), F("tintAmount", "Tint Amount", 25, 0, 100)],
                     "tintOn", True)
    params += [mixo_param()]
    presets = [{"id": "fine-35", "name": "Fine 35mm", "set": {"redAmt": 25, "greenAmt": 25, "blueAmt": 35}},
               {"id": "super16", "name": "Super 16", "set": {"redAmt": 60, "greenAmt": 55, "blueAmt": 75, "redSize": 1.8,
                                                             "greenSize": 1.6, "blueSize": 2.2}},
               {"id": "bw-pushed", "name": "Pushed B&W", "set": {"mono": True, "greenAmt": 85, "greenSize": 2.0}},
               {"id": "sepia-grain", "name": "Sepia Grain", "set": {"tintOn": True, "tintAmount": 70}}]
    return fx("film-grain", "CX Film Grain", "BCC Film Grain", "Film Style",
              "Film grain from real 1024 px grain plates: one plate per dye layer with its own amount and size, "
              "monochromatic option, blur quality (grain softness), seed and auto animation, midtone-weighted "
              "response and an optional film tint.",
              params, single(FILM_GRAIN), T_GRAIN, presets=presets)


# ================================================================ Film Process
FILM_PROCESS = r"""
float fp_light(vec3 q_c) {
    int q_m = int(satMode + 0.5);
    float q_mx = max(q_c.r, max(q_c.g, q_c.b)); float q_mn = min(q_c.r, min(q_c.g, q_c.b));
    if (q_m == 0) return q_mx;
    if (q_m == 1) return 0.5 * (q_mx + q_mn);
    if (q_m == 2) return (q_c.r + q_c.g + q_c.b) / 3.0;
    if (q_m == 3) return sqrt(max(dot(q_c * q_c, vec3(0.299, 0.587, 0.114)), 0.0));
    return dot(q_c, FL_Y);
}
vec3 fp_sat(vec3 q_c, float q_s) { float q_l = fp_light(q_c); return max(vec3(q_l) + (q_c - q_l) * max(1.0 + q_s * 0.01, 0.0), 0.0); }
vec3 fp_pre(vec4 q_c) {
    vec3 q_s = q_tosrgb(min(aurea_unpremultiply(q_c).rgb, vec3(4.0)));
    q_s = pow(max(q_s, 0.0), vec3(1.0 / max(gammaComp, 0.05)));
    q_s = fp_sat(q_s, preSat);
    q_s = (q_s - 0.5) * max(1.0 + preCon * 0.01, 0.0) + 0.5 + preBright * 0.005;
    return q_s;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec3 q_s = fp_pre(q_c);
    if (int(operation + 0.5) == 1) return vec4(q_tolin(clamp(q_s, 0.0, 1.0)) * q_c.a, q_c.a);
    // lens misting: bloom of highlights, veil over the shadows (gaussian pyramid of the source)
    float q_q = int(fpQuality + 0.5) == 0 ? 0.6 : 1.0;
    if (highlightMist > 0.0) {
        vec3 q_b = fp_pre(fm_var(uv, max(highlightSpread, 0.0) * q_q));
        float q_w = smoothstep(highlightThr * 0.01 - 0.15, highlightThr * 0.01 + 0.15, dot(q_b, FL_Y));
        q_s += q_b * q_w * highlightMist * 0.012;
    }
    if (shadowMist > 0.0) {
        vec3 q_b = fp_pre(fm_var(uv, max(shadowSpread, 0.0) * q_q));
        float q_w = 1.0 - smoothstep(shadowThr * 0.01 - 0.15, shadowThr * 0.01 + 0.15, dot(q_s, FL_Y));
        q_s = mix(q_s, max(q_s, q_b * 0.85 + 0.03), q_w * shadowMist * 0.01);
    }
    // film print response
    q_s = fl_curve(q_tolin(max(q_s, 0.0)), 1.12, 0.3, 0.4, 0.46);
    // tinting: overall, highlights and shadows (luminance-normalised colours)
    float q_l = dot(q_s, FL_Y);
    vec3 q_oc = q_tosrgb(overallTintColor.rgb); q_oc /= max(dot(q_oc, FL_Y), 0.05);
    vec3 q_hc = q_tosrgb(highlightTintColor.rgb); q_hc /= max(dot(q_hc, FL_Y), 0.05);
    vec3 q_sc = q_tosrgb(shadowTintColor.rgb); q_sc /= max(dot(q_sc, FL_Y), 0.05);
    q_s *= mix(vec3(1.0), q_oc, overallTint * 0.01);
    q_s *= mix(vec3(1.0), q_hc, highlightTint * 0.01 * smoothstep(tintHiThr * 0.01 - 0.2, tintHiThr * 0.01 + 0.2, q_l));
    q_s *= mix(vec3(1.0), q_sc, shadowTint * 0.01 * (1.0 - smoothstep(tintShThr * 0.01 - 0.2, tintShThr * 0.01 + 0.2, q_l)));
    // post process
    vec3 q_wc = vec3(1.0 + warmCool * 0.0018, 1.0, 1.0 - warmCool * 0.0018);
    q_s = mix(q_s * q_wc, lt_hue2(q_s * q_wc, warmCoolHue), step(0.0001, abs(warmCoolHue)));
    q_s = fp_sat(q_s, postSat);
    q_s = (q_s - 0.5) * max(1.0 + postCon * 0.01, 0.0) + 0.5 + postBright * 0.005;
    q_s = pow(max(q_s, 0.0), vec3(1.0 / max(outGamma, 0.05)));
    q_s += fl_bn(bnTex, 0.0) / 255.0;
    vec4 q_r = vec4(q_tolin(clamp(q_s, 0.0, 1.0)) * q_c.a, q_c.a);
    return cx_mixo(q_r, q_c, mixOrig);
}
"""
HUE2 = r"""
vec3 lt_hue2(vec3 q_c, float q_a) {
    vec3 q_k = vec3(0.57735); float q_co = cos(q_a); float q_si = sin(q_a);
    return max(q_c * q_co + cross(q_k, q_c) * q_si + q_k * dot(q_k, q_c) * (1.0 - q_co), 0.0);
}
"""


def film_process():
    g = G()
    glsl, ins = blur_pyramid(g, "fm", "aurea_source", 1.0, levels=7)
    params = [E("fpQuality", "Quality", ["Draft", "Normal", "High"], 1),
              E("operation", "Operation", ["Normal", "PreProcess Only"], 0),
              E("satMode", "Saturation Mode", ["HSV", "HSL", "HSI", "HSP", "HSLuma"], 4),
              F("gammaComp", "Gamma Compensation", 1.0, 0.1, 4), F("preSat", "Saturation", 10, -100, 100),
              F("preBright", "Brightness", 0, -100, 100), F("preCon", "Contrast", 10, -100, 100),
              F("shadowMist", "Shadow Mist", 0, 0, 100), F("shadowSpread", "Shadow Spread", 20, 0, 128),
              F("shadowThr", "Shadow Threshold", 30, 0, 100),
              F("highlightMist", "Highlight Mist", 25, 0, 100), F("highlightSpread", "Highlight Spread", 30, 0, 128),
              F("highlightThr", "Highlight Threshold", 70, 0, 100),
              F("overallTint", "Overall Tint", 0, 0, 100), C("overallTintColor", "Overall Tint Color", "#F0D2A8"),
              F("highlightTint", "Highlight Tint", 15, 0, 100), C("highlightTintColor", "Highlight Tint Color", "#F2C38A"),
              F("shadowTint", "Shadow Tint", 20, 0, 100), C("shadowTintColor", "Shadow Tint Color", "#2E5A73"),
              F("tintHiThr", "Highlight Tint Threshold", 60, 0, 100), F("tintShThr", "Shadow Tint Threshold", 40, 0, 100),
              F("warmCool", "Warm/Cool Balance", 0, -100, 100), A("warmCoolHue", "Warm/Cool Hue", 0),
              F("postSat", "Post Saturation", 0, -100, 100), F("postBright", "Post Brightness", 0, -100, 100),
              F("postCon", "Post Contrast", 0, -100, 100), F("outGamma", "Output Gamma", 1.0, 0.1, 4), mixo_param()]
    presets = [{"id": "teal-orange", "name": "Teal and Orange", "set": {"highlightTint": 35, "shadowTint": 45, "preSat": 15}},
               {"id": "dreamy", "name": "Dreamy Mist", "set": {"highlightMist": 70, "shadowMist": 40, "highlightSpread": 60}},
               {"id": "faded-print", "name": "Faded Print", "set": {"postCon": -25, "postSat": -30, "overallTint": 25}},
               {"id": "cool-night", "name": "Cool Night", "set": {"warmCool": -60, "postBright": -10, "shadowTint": 50}}]
    return fx("film-process", "CX Film Process", "BCC Film Process", "Film Style",
              "Film process emulation in stages: pre-process (gamma compensation, saturation in five saturation "
              "models, brightness, contrast), lens misting (highlight bloom and shadow veil from a gaussian pyramid "
              "with spread and threshold), a film print curve with shoulder, overall / highlight / shadow tinting "
              "with thresholds, and post-process warm/cool balance and hue, saturation, brightness, contrast, gamma.",
              params, g.final(FL + HUE2 + glsl + FILM_PROCESS, ins), T_BN, presets=presets)


# ================================================================ Bleach Bypass
BLEACH = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    float q_am = bbAmount * 0.01;
    vec3 q_e = max(q_u.rgb, 0.0);
    q_e *= vec3(1.0 + temperature * 0.0025, 1.0, 1.0 - temperature * 0.0025);
    float q_y = max(dot(q_e, FL_Y), 1e-6);
    // retained silver: a neutral density image over the dyes (luminance contrast in stops) that desaturates
    vec3 q_r = q_e * pow(q_y / 0.18, q_am * 0.6);
    float q_y2 = dot(q_r, FL_Y);
    q_r = max(vec3(q_y2) + (q_r - q_y2) * max(1.0 - q_am * 0.5 + saturation * 0.01, 0.0), 0.0);
    vec3 q_v = fl_curve(q_r, 1.0 + contrast * 0.01 + q_am * 0.2, 0.15, 0.55, 0.46);
    vec3 q_o = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    q_v = mix(q_o, q_v, clamp(q_am * 1.5, 0.0, 1.0));
    q_v += fl_bn(bnTex, 0.0) / 255.0;
    vec4 q_res = vec4(q_tolin(clamp(q_v, 0.0, 1.0)) * q_c.a, q_c.a);
    return cx_mixo(q_res, q_c, mixOrig);
}
"""


def bleach_bypass():
    params = [F("bbAmount", "Amount", 60, 0, 100), F("saturation", "Saturation", 0, -100, 100),
              F("contrast", "Contrast", 20, -100, 100), F("temperature", "Temperature", 0, -100, 100), mixo_param()]
    presets = [{"id": "metallic", "name": "Metallic", "set": {"bbAmount": 90, "contrast": 40}},
               {"id": "war-film", "name": "War Film", "set": {"bbAmount": 75, "saturation": -40, "temperature": -20}},
               {"id": "warm-skip", "name": "Warm Skip", "set": {"bbAmount": 50, "temperature": 35}}]
    return fx("bleach-bypass", "CX Bleach Bypass", "BCC Bleach Bypass", "Film Style",
              "Skip-bleach print: retained silver modelled as a neutral density image over the dyes (luminance "
              "contrast in stops plus desaturation) through a print curve with shoulder, with saturation, contrast "
              "and temperature.",
              params, single(BLEACH), T_BN, presets=presets)


# ================================================================ Two Strip
TWO_STRIP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_e = max(q_u.rgb, 0.0) * exp2(exposure);
    vec3 q_rf = redFilter.rgb / max(dot(redFilter.rgb, vec3(1.0)), 1e-3);
    vec3 q_gf = bgFilter.rgb / max(dot(bgFilter.rgb, vec3(1.0)), 1e-3);
    float q_rr = pow(max(dot(q_e, q_rf) * 1.6, 0.0), 1.0 / max(redGamma, 0.05)) * redInt * 0.01;
    float q_gr = pow(max(dot(q_e, q_gf) * 1.6, 0.0), 1.0 / max(bgGamma, 0.05)) * bgInt * 0.01;
    int q_v = int(tsView + 0.5);
    if (q_v == 1) return vec4(vec3(q_rr) * q_c.a, q_c.a);
    if (q_v == 2) return vec4(vec3(q_gr) * q_c.a, q_c.a);
    vec3 q_o;
    if (int(method + 0.5) == 0) {
        q_o = q_rr * redDyeAdd.rgb + q_gr * bgDyeAdd.rgb;
    } else {
        // positive print densities (high where the record is dark), each dye transmits its own colour
        float q_dr = clamp(-log2(q_rr / 1.6 + 0.002) * 0.30103 * 0.6, 0.0, 2.0);
        float q_dg = clamp(-log2(q_gr / 1.6 + 0.002) * 0.30103 * 0.6, 0.0, 2.0);
        vec3 q_tr = max(redDyeSub.rgb, vec3(0.004)); vec3 q_tg = max(bgDyeSub.rgb, vec3(0.004));
        q_o = bulbColor.rgb * exp(log(q_tr) * q_dr) * exp(log(q_tg) * q_dg) * 1.15;
    }
    if (grainOn > 0.5) {
        vec3 q_h = fl_h(fl_frame(1.0), 61.0, 0.0);
        float q_g = (textureLod(grainTex, fl_tuv(grainTex, fl_px(uv), grainSize, q_h.xy * 1024.0, q_h.z * 8.0), 0.0).g - 0.5) / 0.16;
        q_o *= 1.0 + q_g * grainAmount * 0.003;
    }
    float q_y = dot(q_o, FL_Y);
    q_o = max(vec3(q_y) + (q_o - q_y) * max(1.0 + saturation * 0.01, 0.0), 0.0) * exp2(brightness * 0.02);
    vec4 q_r = vec4(q_o * q_c.a, q_c.a);
    return cx_mixo(q_r, q_c, mixOrig);
}
"""


def two_strip():
    params = [E("method", "Method", ["Additive", "Subtractive"], 1),
              E("tsView", "View", ["Output", "Red Record", "Blue-Green Record"], 0),
              vis(C("bulbColor", "Bulb Color (Sub)", "#FFF6E8"), "method", 1),
              C("redFilter", "Red Filter Color", "#FF2A1A"),
              vis(C("redDyeAdd", "Red Dye (Add)", "#FF5A36"), "method", 0),
              vis(C("redDyeSub", "Red Dye (Sub)", "#2ACFD6"), "method", 1),
              C("bgFilter", "Blue-Green Filter Color", "#20D9A6"),
              vis(C("bgDyeAdd", "Blue-Green Dye (Add)", "#22C6C2"), "method", 0),
              vis(C("bgDyeSub", "Blue-Green Dye (Sub)", "#FF5B3C"), "method", 1),
              B("grainOn", "Grain On", False)]
    params += visall([F("grainAmount", "Grain Amount", 30, 0, 100), F("grainSize", "Grain Size", 1.0, 0.3, 8)],
                     "grainOn", True)
    params += [F("saturation", "Saturation", 0, -100, 100), F("brightness", "Brightness", 0, -100, 100),
               F("exposure", "Exposure", 0, -4, 4), mixo_param(),
               F("redGamma", "Red Gamma", 1.0, 0.1, 4), F("redInt", "Red Intensity", 100, 0, 300),
               F("bgGamma", "Blue-Green Gamma", 1.0, 0.1, 4), F("bgInt", "Blue-Green Intensity", 100, 0, 300)]
    presets = [{"id": "process-1930", "name": "Early Process", "set": {"grainOn": True, "saturation": -10}},
               {"id": "additive", "name": "Additive Projection", "set": {"method": 0}},
               {"id": "punchy", "name": "Punchy", "set": {"redInt": 120, "bgInt": 115, "saturation": 20}}]
    return fx("two-strip-color", "CX Two Strip Color", "BCC Two Strip", "Film Style",
              "Two-colour process: red and blue-green camera records through adjustable filters, printed additively "
              "(two dye colours of light) or subtractively (dye densities over a bulb colour), with per-record gamma "
              "and intensity, record views, grain, saturation, brightness and exposure.",
              params, single(TWO_STRIP), T_GRAIN, presets=presets)


# ================================================================ Three Strip
THREE_STRIP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_e = max(q_u.rgb, 0.0);
    vec3 q_sm = vec3(redSmooth, greenSmooth, blueSmooth);
    vec3 q_rec = q_e;
    if (q_sm.r > 0.0) q_rec.r = aurea_unpremultiply(ts_var(uv, q_sm.r * 0.3)).r;
    if (q_sm.g > 0.0) q_rec.g = aurea_unpremultiply(ts_var(uv, q_sm.g * 0.3)).g;
    if (q_sm.b > 0.0) q_rec.b = aurea_unpremultiply(ts_var(uv, q_sm.b * 0.3)).b;
    // separation negatives in density, scaled per strip, printed with imbibition dyes and unwanted absorptions
    vec3 q_d = (-log2(q_rec + 0.0015) * 0.30103) * vec3(redInt, greenInt, blueInt) * 0.01;
    int q_v = int(tsView + 0.5);
    if (q_v > 0) { float q_r = exp2(-q_d[q_v - 1] * 3.3219281); return vec4(vec3(q_r) * q_c.a, q_c.a); }
    q_d = clamp(q_d, -0.5, 3.2);
    vec3 q_ab = vec3(dot(q_d, vec3(0.90, 0.08, 0.02)), dot(q_d, vec3(0.07, 0.86, 0.07)), dot(q_d, vec3(0.02, 0.14, 0.84)));
    vec3 q_t = exp2(-q_ab * 3.3219281);
    float q_y = dot(q_t, FL_Y);
    q_t = max(vec3(q_y) + (q_t - q_y) * 1.12, 0.0);
    q_t = CCX;
    vec3 q_o = mix(q_e, q_t, tsOpacity * 0.01);
    vec4 q_r = vec4(q_o * q_c.a, q_c.a);
    return cx_mixo(q_r, q_c, mixOrig);
}
"""


def three_strip():
    g = G()
    glsl, ins = blur_pyramid(g, "ts", "aurea_source", 1.0, levels=5)
    params = [E("tsView", "View", ["Output", "Red", "Green", "Blue"], 0), F("tsOpacity", "Opacity", 100, 0, 100),
              F("redInt", "Red Intensity", 100, 0, 300), F("redSmooth", "Red Smooth", 0, 0, 100),
              F("greenInt", "Green Intensity", 100, 0, 300), F("greenSmooth", "Green Smooth", 0, 0, 100),
              F("blueInt", "Blue Intensity", 100, 0, 300), F("blueSmooth", "Blue Smooth", 0, 0, 100)]
    params += cc_group("cc") + [mixo_param()]
    presets = [{"id": "classic", "name": "Classic Dye Transfer", "set": {}},
               {"id": "vivid", "name": "Vivid", "set": {"redInt": 120, "greenInt": 110, "blueInt": 115, "ccSat": 15}},
               {"id": "soft-print", "name": "Soft Print", "set": {"redSmooth": 20, "greenSmooth": 10, "blueSmooth": 30,
                                                                  "ccCon": -10}}]
    body = THREE_STRIP.replace("CCX", cc_expr("q_t"))
    return fx("three-strip-color", "CX Three Strip Color", "BCC Three Strip", "Film Style",
              "Three-strip dye transfer modelled in density: red, green and blue separation records with per-strip "
              "intensity and smoothing (gaussian pyramid), printed in cyan, magenta and yellow dyes with unwanted "
              "absorptions, strip views, opacity and the colour correction group.",
              params, g.final(FL + glsl + body, ins), presets=presets)


# ================================================================ Damaged TV
DAMAGED_TV = r"""
vec3 tv_yiq(vec3 q_c) { return vec3(dot(q_c, vec3(0.299, 0.587, 0.114)), dot(q_c, vec3(0.596, -0.274, -0.322)), dot(q_c, vec3(0.211, -0.523, 0.312))); }
vec3 tv_rgb(vec3 q_y) { return vec3(dot(q_y, vec3(1.0, 0.956, 0.621)), dot(q_y, vec3(1.0, -0.272, -0.647)), dot(q_y, vec3(1.0, -1.106, 1.703))); }
vec3 tv_get(vec2 q_uv) { vec4 q_c = texture(aurea_source, q_uv); return q_tosrgb(min(aurea_unpremultiply(q_c).rgb, vec3(1.0))); }
float tv_wave(float q_x, int q_s) {
    if (q_s == 1) return abs(fract(q_x) * 2.0 - 1.0) * 2.0 - 1.0;
    if (q_s == 2) return fract(q_x) * 2.0 - 1.0;
    return q_noise(vec3(q_x, 0.5, 2.0));
}
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x;
    float q_fr = fl_frame(1.0);
    float q_sd = tvSeed;
    vec2 q_lp = aurea_layer_uv(uv);
    // signal strength: in automatic mode it wanders between the thresholds and breaks at the breaking frequency
    float q_sig = signalStrength * 0.01;
    if (int(controlType + 0.5) == 0) {
        float q_w = q_noise01(vec3(q_t * 0.7, q_sd, 1.0));
        float q_bk = step(1.0 - breakFreq * 0.01, fl_h(floor(q_t * 6.0), 9.0, q_sd).x);
        q_sig = mix(minSigThr, maxSigThr, q_w) * 0.01 * mix(1.0, 0.25, q_bk) * q_sig / 0.7;
    }
    float q_dmg = clamp(1.0 - q_sig, 0.0, 1.0) * 2.0;
    // rolling
    q_lp.y = fract(q_lp.y + q_t * vRollSpeed * 0.1 + vRollOffset * 0.01);
    q_lp.x = fract(q_lp.x + q_t * hRollSpeed * 0.1 + hRollOffset * 0.01);
    float q_bar = 1.0;
    if (abs(vRollSpeed) + abs(vRollOffset) > 0.0) q_bar = smoothstep(0.0, 0.025, q_lp.y) * smoothstep(1.0, 0.975, q_lp.y);
    float q_yn = q_lp.y * aurea.layer.y;
    // distorted edge: horizontal displacement per line with a noise, triangle or sawtooth shape
    int q_es = int(edgeShape + 0.5);
    float q_off = tv_wave(q_yn * mix(0.05, 0.4, edgeJag * 0.01) + q_t * 3.0, q_es) * distAmount * 0.6 * (0.4 + q_dmg);
    q_off += q_noise(vec3(q_yn / 3.0, q_t * 30.0, q_sd)) * edgeJag * 0.04 * q_dmg;
    float q_band = smoothstep(0.6, 0.8, q_noise(vec3(q_yn / 260.0 - q_t * 1.7, q_t * 0.8, q_sd + 5.0)));
    q_off += q_band * (fl_h(floor(q_yn / 3.0), q_fr, q_sd).x - 0.3) * 60.0 * q_dmg * interference * 0.01;
    vec2 q_b = aurea_uv_from_layer(q_lp) + aurea_px_to_uv(vec2(q_off, 0.0));
    float q_a = texture(aurea_source, q_b).a;
    // colour gun offsets
    vec3 q_s = vec3(tv_get(q_b + aurea_px_to_uv(vec2(redOff, 0.0))).r, tv_get(q_b + aurea_px_to_uv(vec2(greenOff, 0.0))).g,
                    tv_get(q_b + aurea_px_to_uv(vec2(blueOff, 0.0))).b);
    // ghosting: multipath echoes
    float q_gc = clamp(ghostCount, 1.0, 6.0);
    for (int q_k = 1; q_k <= 6; ++q_k) {
        if (float(q_k) > q_gc) break;
        q_s += tv_get(q_b - aurea_px_to_uv(vec2(ghostDist * float(q_k), 0.0))) * ghostStrength * 0.006 / float(q_k);
    }
    q_s /= 1.0 + ghostStrength * 0.006 * 1.2;
    // degraded colour
    vec3 q_yq = tv_yiq(q_s);
    vec3 q_deg = int(degradedTo + 0.5) == 0 ? vec3(q_yq.x) : vec3(q_yq.x) * q_tosrgb(degColor.rgb) / max(dot(q_tosrgb(degColor.rgb), FL_Y), 0.05);
    q_s = mix(q_s, q_deg, clamp(degAmount * 0.01 * (0.5 + q_dmg * 0.5), 0.0, 1.0));
    // noise (snow)
    vec2 q_px = q_lp * aurea.layer.xy;
    vec2 q_nc = floor(q_px * aurea.layer.z / max(noiseSize, 0.5));
    float q_sn = fl_h(q_nc.x, q_nc.y, q_fr * 7.0 + q_sd).x;
    q_s = mix(q_s, vec3(q_sn), clamp(noiseAmt * 0.01 * (0.5 + q_dmg * 0.5), 0.0, 1.0) * 0.8);
    // interference lines
    if (lineStrength > 0.0) {
        float q_lc = int(lineDir + 0.5) == 0 ? q_px.y : q_px.x;
        float q_ln = 0.5 + 0.5 * sin(6.2831853 * (q_lc / max(lineSpacing, 1.0) - q_t * 2.0));
        q_s += (q_ln - 0.5) * lineStrength * 0.004;
    }
    // scanlines, faded out when they get too dense to resolve
    float q_sp = max(slSpacing, 1.0);
    float q_vis = smoothstep(1.2, 2.6, q_sp * aurea.layer.z);
    float q_ph = fract(q_px.y / q_sp);
    float q_th = clamp(slThick / q_sp, 0.05, 0.95);
    float q_sl = smoothstep(q_th - 0.5 * slSmooth * 0.01, q_th + 0.5 * slSmooth * 0.01 + 1e-3, abs(q_ph - 0.5) * 2.0);
    q_s *= 1.0 - slAlpha * 0.01 * q_vis * (1.0 - q_sl);
    q_s *= q_bar;
    q_s += fl_bn(bnTex, q_fr) / 255.0;
    vec4 q_r = vec4(q_tolin(clamp(q_s, 0.0, 1.0)) * q_a, q_a);
    return cx_mixo(q_r, texture(aurea_source, uv), mixOrig);
}
"""


def damaged_tv():
    params = [E("controlType", "Control Type", ["Automatic", "Manual"], 0), I("tvSeed", "Seed", 1, 0, 9999),
              F("signalStrength", "Signal Strength", 70, 0, 100),
              vis(F("breakFreq", "Breaking Frequency", 20, 0, 100), "controlType", 0),
              vis(F("maxSigThr", "Max Signal Threshold", 95, 0, 100), "controlType", 0),
              vis(F("minSigThr", "Min Signal Threshold", 55, 0, 100), "controlType", 0),
              F("distAmount", "Distorted Amount", 10, 0, 200),
              E("edgeShape", "Edge Shapes", ["Noise", "Triangle", "Sawtooth"], 0),
              F("edgeJag", "Edge Jaggedness", 30, 0, 100),
              F("degAmount", "Degraded Amount", 20, 0, 100), E("degradedTo", "Degraded To", ["Gray", "Color"], 0),
              vis(C("degColor", "Color", "#7FB0FF"), "degradedTo", 1),
              F("redOff", "Red Offset", 2, -100, 100), F("greenOff", "Green Offset", 0, -100, 100),
              F("blueOff", "Blue Offset", -2, -100, 100),
              F("ghostStrength", "Ghost Strength", 20, 0, 100), F("ghostCount", "Ghost Count", 2, 1, 6),
              F("ghostDist", "Ghost Distance", 14, -300, 300),
              F("noiseAmt", "Amount", 12, 0, 100), F("noiseSize", "Size", 1, 0.5, 20),
              F("lineStrength", "Strength", 8, 0, 100), E("lineDir", "Direction", ["Horizontal", "Vertical"], 0),
              F("lineSpacing", "Spacing", 60, 2, 1000),
              F("slThick", "Thickness", 1.4, 0.2, 20), F("slSpacing", "Spacing", 3, 1, 40),
              F("slSmooth", "Smoothness", 50, 0, 100), F("slAlpha", "Alpha", 45, 0, 100),
              F("vRollSpeed", "V-Rolling Speed", 0, -50, 50), F("vRollOffset", "V-Rolling Offset", 0, -100, 100),
              F("hRollSpeed", "H-Rolling Speed", 0, -50, 50), F("hRollOffset", "H-Rolling Offset", 0, -100, 100),
              F("interference", "Interference", 30, 0, 100), mixo_param()]
    for p, lab in zip([p for p in params if p["id"] in ("noiseAmt", "noiseSize")], ["Noise Amount", "Noise Size"]):
        p["label"] = lab
    for p, lab in zip([p for p in params if p["id"] in ("lineStrength", "lineDir", "lineSpacing")],
                      ["Lines Strength", "Lines Direction", "Lines Spacing"]):
        p["label"] = lab
    for p, lab in zip([p for p in params if p["id"] in ("slThick", "slSpacing", "slSmooth", "slAlpha")],
                      ["Scanline Thickness", "Scanline Spacing", "Scanline Smoothness", "Scanline Alpha"]):
        p["label"] = lab
    presets = [{"id": "weak-signal", "name": "Weak Signal", "set": {"signalStrength": 35, "breakFreq": 50}},
               {"id": "vhs-rolling", "name": "Rolling Picture", "set": {"vRollSpeed": 6, "controlType": 1}},
               {"id": "clean-crt", "name": "Clean CRT", "set": {"controlType": 1, "signalStrength": 100, "distAmount": 0,
                                                                "noiseAmt": 3, "ghostStrength": 0, "slAlpha": 55}},
               {"id": "broken", "name": "Broken Set", "set": {"signalStrength": 10, "breakFreq": 80, "edgeShape": 2,
                                                              "distAmount": 80}}]
    return fx("damaged-tv", "CX Damaged TV", "BCC Damaged TV", "Film Style",
              "Broken analogue TV as a signal chain: automatic signal strength that wanders and breaks or manual "
              "control, distorted edges (noise, triangle, sawtooth) with jaggedness, degraded colour, red / green / "
              "blue gun offsets, multipath ghosts, snow, interference lines, alias-free scanlines with thickness, "
              "spacing, smoothness and alpha, and vertical / horizontal rolling.",
              params, single(DAMAGED_TV), T_BN, presets=presets)


# ================================================================ Vignette
VIGNETTE_FINAL = r"""
float vg_mask(vec2 uv, float q_off) {
    vec2 q_d = fl_px(uv) - aurea_layer_uv(center) * aurea.layer.xy;
    q_d = fl_rot(q_d, -rotate);
    q_d.x *= exp(-stretch * 0.01);
    q_d /= aurea.layer.y * 0.5;
    float q_k = mix(2.0, 10.0, clamp(squareness * 0.01, 0.0, 1.0));
    float q_r = pow(pow(abs(q_d.x) / (aurea.layer.x / aurea.layer.y), q_k) + pow(abs(q_d.y), q_k), 1.0 / q_k);
    float q_rc = max(radius * 0.01 + q_off, 0.01);
    float q_sf = max(softness * 0.01, 0.01);
    return q_ease5((q_r - q_rc * (1.0 - q_sf * 0.5)) / (q_sf * q_rc + 0.01));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    int q_st = int(vgStyle + 0.5);
    float q_m = vg_mask(uv, 0.0);
    vec4 q_c = q_o * srcIntensity * 0.01;
    if (q_st != 0) {
        float q_mb = vg_mask(uv, blurOffset * 0.01);
        q_c = vb_var(uv, q_mb * blurAmount) * srcIntensity * 0.01;
    }
    if (q_st != 1) {
        float q_k = q_m * vigOpacity * 0.01;
        vec3 q_vc = vigColor.rgb * q_c.a;
        int q_cb = int(combine + 0.5);
        vec3 q_r;
        if (q_cb == 1) q_r = q_c.rgb * mix(vec3(1.0), vigColor.rgb, q_k);
        else if (q_cb == 2) q_r = q_c.rgb + q_vc * q_k;
        else if (q_cb == 3) q_r = q_c.rgb + (q_vc - q_c.rgb * clamp(vigColor.rgb, 0.0, 1.0)) * q_k;
        else if (q_cb == 4) q_r = max(q_c.rgb - (1.0 - vigColor.rgb) * q_c.a * q_k, 0.0);
        else q_r = mix(q_c.rgb, q_vc, q_k);
        q_c.rgb = q_r;
    }
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0))) + fl_bn(bnTex, 0.0) / 255.0 * step(0.001, q_m * (1.0 - q_m) * 4.0);
    vec4 q_r2 = vec4((q_tolin(clamp(q_s, 0.0, 1.0)) + max(q_u.rgb - 1.0, 0.0)) * q_c.a, q_c.a);
    return cx_mixo(q_r2, q_o, mixOrig);
}
"""


def vignette():
    g = G()
    glsl, ins = blur_pyramid(g, "vb", "aurea_source", 1.0, levels=6)
    params = [PT("center", "Center", (0.5, 0.5)), E("vgStyle", "Style", ["Color", "Blur", "Color and Blur"], 0),
              F("radius", "Radius", 80, 0, 300), C("vigColor", "Vignette Color", "#000000"),
              F("vigOpacity", "Vignette Color Opacity", 75, 0, 100),
              F("blurOffset", "Blur Offset", 0, -100, 100), F("blurAmount", "Blur Amount", 16, 0, 64),
              F("squareness", "Squareness", 0, 0, 100), F("softness", "Softness", 70, 0, 100),
              F("stretch", "Stretch", 0, -100, 100), A("rotate", "Rotate", 0),
              F("srcIntensity", "Source Intensity", 100, 0, 200),
              E("combine", "Combine", ["Composite", "Mult", "Add", "Screen", "Subtract Inv."], 0), mixo_param()]
    presets = [{"id": "classic", "name": "Classic Dark", "set": {}},
               {"id": "dream-blur", "name": "Dream Blur", "set": {"vgStyle": 2, "blurAmount": 32, "vigColor": "#FFFFFF",
                                                                  "vigOpacity": 35, "combine": 3}},
               {"id": "letterbox-soft", "name": "Wide Soft", "set": {"stretch": 60, "squareness": 50, "radius": 95}},
               {"id": "warm-burn", "name": "Warm Burn", "set": {"vigColor": "#6A2A08", "combine": 1, "vigOpacity": 90}}]
    return fx("vignette", "CX Vignette", "BCC Vignette", "Film Style",
              "Vignette with a quintic falloff: colour, blur (gaussian pyramid up to 64 px) or both, with blur offset, "
              "radius, squareness from ellipse to rounded rectangle, softness, stretch, rotation, source intensity, "
              "five combine modes and blue-noise dither against banding.",
              params, g.final(FL + glsl + VIGNETTE_FINAL, ins), T_BN, margin=64, presets=presets)


# ================================================================ Grunge
GRUNGE = r"""
float gu_lin(float q_v) { return clamp(q_v, 0.0, 1.0); }
vec2 gu_edge(vec2 q_l, int q_e) {
    if (q_e == 1) return fract(q_l);
    if (q_e == 2) return 1.0 - abs(1.0 - mod(q_l, 2.0));
    return q_l;
}
// grunge texture value 0..1 at layer px q_p (stains, dirt, scratches, mottling, worn edges)
float gu_tex(vec2 q_p, float q_ev, out vec4 q_pp) {
    float q_sd = grSeed;
    vec3 q_h = fl_h(q_ev, 71.0, q_sd);
    float q_sc = max(texScale * 0.01, 0.05);
    vec2 q_tp = fl_rot(q_p - aurea.layer.xy * 0.5 - texOffset * aurea.layer.xy, -texRotate) + aurea.layer.xy * 0.5;
    int q_ty = int(texType + 0.5);
    vec4 q_d1 = textureLod(dustTex, fl_tuv(dustTex, q_tp, q_sc * 1.6, q_h.xy * 2048.0, q_h.z * 8.0), 0.0);
    vec4 q_d2 = textureLod(dustTex, fl_tuv(dustTex, q_tp, q_sc, q_h.yx * 2048.0 + 517.0, q_h.z * 8.0 + 2.0), 0.0);
    q_pp = textureLod(paperTex, fl_tuv(paperTex, q_tp, q_sc * 1.3, q_h.zy * 2048.0, q_h.x * 8.0), 0.0);
    float q_lf = q_fbm01(vec3(q_tp / (420.0 * q_sc), q_ev * 0.37 + q_sd), 4);
    float q_mo = clamp((q_pp.g - 0.5) * 2.2 + 0.5, 0.0, 1.0);
    float q_st = smoothstep(0.05, 0.9, q_d1.a) * (0.25 + 0.75 * q_lf);
    float q_g;
    if (q_ty == 1) q_g = q_d2.r;                                 // Dirt
    else if (q_ty == 2) q_g = q_st;                              // Stains
    else if (q_ty == 3) q_g = q_mo * q_lf;                       // Paper
    else if (q_ty == 4) q_g = clamp(q_fbm01(vec3(q_tp / (90.0 * q_sc), q_ev + q_sd), 6) * 1.6 - 0.45, 0.0, 1.0); // Concrete
    else q_g = 1.0 - (1.0 - q_st * 0.8) * (1.0 - q_d2.r * 0.7) * (1.0 - q_mo * 0.5 * q_lf);
    q_g = clamp((q_g - 0.5) * (1.0 + texContrast * 0.01) + 0.5 + texBright * 0.005, 0.0, 1.0);
    return texInvert > 0.5 ? 1.0 - q_g : q_g;
}
vec3 gu_src(vec2 q_uv, float q_blur) {
    vec4 q_c = q_blur > 0.05 ? gb_var(q_uv, q_blur) : texture(aurea_source, q_uv);
    return q_tosrgb(min(aurea_unpremultiply(q_c).rgb, vec3(1.0)));
}
vec4 aurea_main(vec2 uv) {
    float q_t = aurea.time.x;
    float q_fr = fl_frame(1.0);
    float q_ev = evolveRate > 0.0 ? floor(q_t * evolveRate) : 0.0;
    vec2 q_p = fl_px(uv);
    vec4 q_c0 = texture(aurea_source, uv);
    vec4 q_pp;
    float q_g = gu_tex(q_p, q_ev, q_pp);
    // shake
    vec2 q_l = aurea_layer_uv(uv);
    if (shakeOn > 0.5) {
        float q_ss = q_t * shakeSpeed;
        vec2 q_sh = vec2(q_noise(vec3(q_ss, 1.0, grSeed)), q_noise(vec3(q_ss, 5.0, grSeed))) * shakeAmount;
        q_l -= q_sh / aurea.layer.xy;
        q_l = gu_edge(q_l, int(shakeEdge + 0.5) == 1 ? 2 : 0);
    }
    // displacement map
    if (dispOn > 0.5) {
        int q_ds = int(dispSource + 0.5);
        float q_dv;
        vec2 q_o = vec2(2.0) / aurea.layer.xy;
        if (q_ds == 1) q_dv = q_g;
        else if (q_ds == 2) q_dv = dot(q_tosrgb(min(aurea_unpremultiply(texture(aurea_source, uv)).rgb, vec3(1.0))), FL_Y);
        else if (q_ds == 3 && dispLayer_connected) q_dv = dot(texture(dispLayer, q_l).rgb, FL_Y);
        else q_dv = q_g * 0.5 + 0.5 * dot(q_tosrgb(min(aurea_unpremultiply(texture(aurea_source, uv)).rgb, vec3(1.0))), FL_Y);
        vec2 q_d = vec2(q_dv - 0.5) * vec2(cos(dispAngle), sin(dispAngle));
        q_l += q_d * dispAmount / aurea.layer.xy;
        q_l = gu_edge(q_l, int(dispEdge + 0.5));
    }
    vec2 q_uv = aurea_uv_from_layer(q_l);
    float q_inb = step(0.0, q_l.x) * step(q_l.x, 1.0) * step(0.0, q_l.y) * step(q_l.y, 1.0);
    float q_bl = blurOn > 0.5 ? blurAmount : 0.0;
    vec3 q_s;
    if (caOn > 0.5) {
        vec2 q_cd = aurea_px_to_uv(vec2(cos(caAngle), sin(caAngle)) * caAmount);
        q_s = vec3(gu_src(q_uv + q_cd, q_bl).r, gu_src(q_uv, q_bl).g, gu_src(q_uv - q_cd, q_bl).b);
    } else q_s = gu_src(q_uv, q_bl);
    float q_a = (q_bl > 0.05 ? gb_var(q_uv, q_bl).a : texture(aurea_source, q_uv).a) * q_inb;
    // glow from the blurred highlights
    if (glowOn > 0.5) {
        vec3 q_gb = gu_src(q_uv, max(glowRadius, 1.0));
        q_s += max(q_gb - glowThr * 0.01, 0.0) / max(1.0 - glowThr * 0.01, 0.05) * glowInt * 0.01;
    }
    // bump map lit from the grunge relief
    if (bumpOn > 0.5) {
        vec4 q_t1; vec4 q_t2;
        float q_gx = gu_tex(q_p + vec2(1.5, 0.0), q_ev, q_t1) - gu_tex(q_p - vec2(1.5, 0.0), q_ev, q_t2);
        float q_gy = gu_tex(q_p + vec2(0.0, 1.5), q_ev, q_t1) - gu_tex(q_p - vec2(0.0, 1.5), q_ev, q_t2);
        vec3 q_n = normalize(vec3(-q_gx, -q_gy, 0.5 / max(bumpHeight * 0.01, 0.01)));
        vec3 q_ld;
        int q_lt = int(lightType + 0.5);
        vec2 q_lp = aurea_layer_uv(lightPos) * aurea.layer.xy;
        if (q_lt == 1) q_ld = normalize(vec3(cos(lightAngle), sin(lightAngle), 0.7));
        else q_ld = normalize(vec3((q_lp - q_p) / max(aurea.layer.y, 1.0), 0.35));
        float q_df = max(dot(q_n, q_ld), 0.0);
        if (q_lt == 2) q_df *= 1.0 - smoothstep(0.15, 0.45, length(q_p - q_lp) / aurea.layer.y);
        q_s *= mix(1.0, q_df * 1.4 + 0.15, bumpInt * 0.01);
    }
    // flicker
    if (flickerOn > 0.5) {
        float q_fv = q_noise(vec3(q_t * flickerSpeed, 3.0, grSeed)) * 0.6 + (fl_h(floor(q_t * flickerSpeed * 8.0), 4.0, grSeed).x - 0.5) * 0.8;
        int q_fm = int(flickerMode + 0.5);
        q_fv = q_fm == 0 ? abs(q_fv) : (q_fm == 1 ? -abs(q_fv) : q_fv);
        q_s *= 1.0 + q_fv * flickerAmount * 0.01;
    }
    // apply the grunge texture
    float q_k = clamp(q_g * grungeAmount * 0.01, 0.0, 1.0);
    vec3 q_gc = q_tosrgb(grungeColor.rgb);
    int q_m = int(grApply + 0.5);
    vec3 q_o;
    if (q_m == 0) q_o = q_s * mix(vec3(1.0), q_gc, q_k);
    else if (q_m == 1) q_o = mix(q_s, 1.0 - min(vec3(1.0), (1.0 - q_s) / max(q_gc, vec3(0.02))), q_k);
    else if (q_m == 2) { vec3 q_gl = mix(vec3(0.5), q_gc, q_k); q_o = mix(2.0 * q_s * q_gl, 1.0 - 2.0 * (1.0 - q_s) * (1.0 - q_gl), step(0.5, q_s)); }
    else if (q_m == 3) q_o = 1.0 - (1.0 - q_s) * (1.0 - q_gc * q_k);
    else q_o = mix(q_s, q_gc, q_k);
    // erosion of alpha by the texture
    if (erosionOn > 0.5) {
        vec2 q_e = min(q_p, aurea.layer.xy - q_p);
        float q_ed = min(q_e.x, q_e.y);
        float q_rag = q_fbm(vec3(q_p / (erosionWidth * 0.6 + 1.0), 3.0 + grSeed), 5, 0.55, 2.0);
        float q_w = smoothstep(0.5 - erosionSoft * 0.004, 0.5 + erosionSoft * 0.004,
                               (1.0 - q_ed / max(erosionWidth, 1.0)) * 0.6 + 0.35 * q_rag + q_g * erosionAmount * 0.01);
        q_a *= 1.0 - q_w;
    }
    // scratches
    if (scratchOn > 0.5) {
        float q_sf = floor(q_fr / max(scratchHold, 1.0));
        for (int q_k2 = 0; q_k2 < 12; ++q_k2) {
            float q_fk = float(q_k2);
            if (q_fk >= scratchCount) break;
            vec3 q_h = fl_h(q_sf, q_fk + 91.0, grSeed);
            float q_an = (q_h.z - 0.5) * scratchAngleVar * 0.0174533;
            vec2 q_dp = fl_rot(q_p - vec2(q_h.x * aurea.layer.x, 0.0), q_an);
            float q_dd = abs(q_dp.x + q_noise(vec3(q_dp.y / 200.0, q_fk, q_sf)) * 3.0);
            float q_br = smoothstep(-0.3, 0.2, q_noise(vec3(q_dp.y / 90.0, q_fk * 3.1, q_sf)));
            float q_v = fl_cov(q_dd, scratchWidth * (0.4 + q_h.y), fl_fp()) * q_br * scratchOpacity * 0.01;
            q_o = mix(q_o, q_tosrgb(scratchColor.rgb), q_v);
        }
    }
    // orbs: soft bokeh-like blobs
    if (orbsOn > 0.5) {
        vec3 q_acc = vec3(0.0);
        for (int q_k3 = 0; q_k3 < 24; ++q_k3) {
            float q_fk = float(q_k3);
            if (q_fk >= orbCount) break;
            vec3 q_h = fl_h(q_fk, 101.0, grSeed);
            vec2 q_c = q_h.xy * aurea.layer.xy + vec2(q_noise(vec3(q_t * orbSpeed * 0.2, q_fk, 1.0)), q_noise(vec3(q_t * orbSpeed * 0.2, q_fk, 2.0))) * aurea.layer.y * 0.15;
            float q_r = orbSize * (0.5 + q_h.z);
            vec2 q_d = q_p - q_c;
            float q_dist;
            int q_os = int(orbShape + 0.5);
            if (q_os == 1) {
                float q_ns = max(orbSides, 3.0);
                float q_an = atan(q_d.y, q_d.x);
                float q_sec = 6.2831853 / q_ns;
                q_dist = length(q_d) * cos(q_sec * 0.5) / cos(mod(q_an + q_sec * 0.5, q_sec) - q_sec * 0.5) - q_r;
            } else q_dist = length(q_d) - q_r;
            float q_m2 = 1.0 - smoothstep(-q_r * orbSoft * 0.01 - 1.0, 1.0, q_dist);
            if (q_os == 2 && orbLayer_connected) q_m2 *= texture(orbLayer, clamp(q_d / (2.0 * q_r) + 0.5, 0.0, 1.0)).a;
            vec3 q_col;
            int q_cm = int(orbColorMode + 0.5);
            if (q_cm == 0) q_col = 0.55 + 0.45 * cos(6.2831853 * (q_h.x + vec3(0.0, 0.33, 0.67)));
            else if (q_cm == 1) q_col = q_tosrgb(orbColor.rgb);
            else if (q_cm == 2) q_col = q_tosrgb(mix(orbColor.rgb, orbColor2.rgb, q_h.y));
            else q_col = q_tosrgb(orbGradient(q_h.z).rgb);
            q_acc += q_col * q_m2;
        }
        q_o = 1.0 - (1.0 - q_o) * (1.0 - clamp(q_acc * orbOpacity * 0.01, 0.0, 1.0));
    }
    // dust specks
    if (dustOn > 0.5) {
        vec3 q_h = fl_h(q_fr, 111.0, grSeed);
        float q_dv = textureLod(dustTex, fl_tuv(dustTex, q_p, max(dustSize * 0.3, 0.2), q_h.xy * 2048.0, q_h.z * 8.0), 0.0).r;
        float q_dm = smoothstep(1.0 - dustDensity * 0.01 - 0.1, 1.0 - dustDensity * 0.01 + 0.1, q_noise01(vec3(q_p / 160.0, q_fr * 1.3)));
        q_o = mix(q_o, q_tosrgb(dustColor.rgb), smoothstep(0.45, 0.6, q_dv) * q_dm * dustOpacity * 0.01);
    }
    // scan lines
    if (slOn > 0.5) {
        float q_ph = fract((q_p.y + q_t * slSpeed * 20.0) / max(slSpacing, 1.0));
        float q_line = 1.0 - smoothstep(slThick / max(slSpacing, 1.0) * 0.5, slThick / max(slSpacing, 1.0) * 0.5 + 0.15, abs(q_ph - 0.5));
        q_line *= smoothstep(1.2, 2.6, slSpacing * aurea.layer.z);
        int q_sm = int(slMode + 0.5);
        if (q_sm == 0) q_o *= 1.0 - q_line * slOpacity * 0.01;
        else if (q_sm == 1) q_a *= 1.0 - q_line * slOpacity * 0.01;
        else q_o += q_line * slOpacity * 0.004;
    }
    // spotlight
    if (spotOn > 0.5) {
        float q_r = length((q_p - aurea_layer_uv(spotCenter) * aurea.layer.xy) / aurea.layer.y);
        float q_sp = 1.0 - smoothstep(spotRadius * 0.01, spotRadius * 0.01 + spotSoft * 0.01 + 0.01, q_r);
        q_o *= mix(1.0 - spotInt * 0.01, 1.0 + spotInt * 0.004, q_sp);
    }
    // vignette
    if (vigOn > 0.5) {
        vec2 q_d = (q_l - 0.5) * vec2(aurea.layer.x / aurea.layer.y, 1.0);
        float q_v = q_ease5((length(q_d) - vigSize * 0.01) / max(vigSoft * 0.01, 0.01));
        q_o *= 1.0 - q_v * vigAmount * 0.01;
    }
    // noise and grain
    if (noiseOn > 0.5) {
        vec2 q_nc = floor(q_p / max(noiseSize, 0.5));
        q_o += (fl_h(q_nc.x, q_nc.y, q_fr).x - 0.5) * noiseAmount * 0.006;
    }
    if (grainOn > 0.5) {
        vec3 q_h = fl_h(q_fr, 121.0, grSeed);
        float q_gg = (textureLod(grainTex, fl_tuv(grainTex, q_p, grainSize, q_h.xy * 1024.0, q_h.z * 8.0), 0.0).g - 0.5) / 0.16;
        float q_lu = dot(q_o, FL_Y);
        q_o += q_gg * grainAmount * 0.0012 * (0.35 + 2.6 * q_lu * (1.0 - q_lu));
    }
    // colour
    q_o = (q_o - 0.5) * (1.0 + grContrast * 0.01) + 0.5 + grBright * 0.005;
    float q_y = dot(q_o, FL_Y);
    q_o = vec3(q_y) + (q_o - q_y) * max(1.0 + grSat * 0.01, 0.0);
    vec3 q_tc = q_tosrgb(tintColor.rgb); q_tc /= max(dot(q_tc, FL_Y), 0.05);
    q_o = mix(q_o, vec3(dot(q_o, FL_Y)) * q_tc, tintAmount * 0.01);
    q_o += (q_hash1(vec3(gl_FragCoord.xy, q_fr)) - 0.5) / 255.0;
    vec4 q_r = vec4(q_tolin(clamp(q_o, 0.0, 1.0)) * q_a, q_a);
    return cx_mixo(q_r, q_c0, mixOrig);
}
"""


def grunge():
    g = G()
    glsl, ins = blur_pyramid(g, "gb", "aurea_source", 1.0, levels=5)
    P = []
    P += [F("grungeAmount", "Grunge Amount", 70, 0, 100),
          E("grApply", "Apply Mode", ["Multiply", "Color Burn", "Overlay", "Screen", "Normal"], 0),
          C("grungeColor", "Grunge Color", "#3F3022")]
    P += [F("grBright", "Brightness", 0, -100, 100), F("grContrast", "Contrast", 0, -100, 100),
          F("grSat", "Saturation", -15, -100, 100), C("tintColor", "Tint Color", "#D9BF94"),
          F("tintAmount", "Tint Amount", 15, 0, 100)]
    P += [F("texScale", "Scale", 100, 10, 600), PT("texOffset", "Offset", (0.0, 0.0)), A("texRotate", "Rotate", 0)]
    P += [E("texType", "Texture Type", ["Mixed", "Dirt", "Stains", "Paper", "Concrete"], 0),
          F("texBright", "Texture Brightness", 0, -100, 100), F("texContrast", "Texture Contrast", 0, -100, 200),
          B("texInvert", "Invert Texture", False), I("grSeed", "Random Seed", 1, 0, 9999),
          F("evolveRate", "Evolve Rate", 0, 0, 30)]
    P += [B("dispOn", "Displacement On", False)]
    P += visall([E("dispSource", "Displacement Source", ["Composited", "Texture", "Source", "Layer"], 1),
                 LI("dispLayer", "Displacement Layer"), F("dispAmount", "Displacement Amount", 12, -200, 200),
                 A("dispAngle", "Displacement Angle", 45),
                 E("dispEdge", "Displacement Edges", ["None", "Tile", "Mirror"], 2)], "dispOn", True)
    P += [B("bumpOn", "Bump Map On", False)]
    P += visall([E("lightType", "Light Type", ["Point", "Distance", "Spot"], 1), PT("lightPos", "Light Position", (0.3, 0.25)),
                 A("lightAngle", "Light Angle", -45), F("bumpHeight", "Bump Height", 40, 0, 100),
                 F("bumpInt", "Bump Intensity", 60, 0, 100)], "bumpOn", True)
    P += [B("erosionOn", "Erosion On", False)]
    P += visall([F("erosionAmount", "Erosion Amount", 40, 0, 100), F("erosionWidth", "Erosion Width", 60, 1, 600),
                 F("erosionSoft", "Erosion Softness", 30, 0, 100)], "erosionOn", True)
    P += [B("shakeOn", "Shake On", False)]
    P += visall([F("shakeAmount", "Shake Amount", 4, 0, 100), F("shakeSpeed", "Shake Speed", 6, 0, 40),
                 E("shakeEdge", "Shake Edges", ["None", "Mirror"], 1)], "shakeOn", True)
    P += [B("flickerOn", "Flicker On", False)]
    P += visall([E("flickerMode", "Flicker Mode", ["Brighter", "Darker", "Both"], 2),
                 F("flickerAmount", "Flicker Amount", 15, 0, 100), F("flickerSpeed", "Flicker Speed", 3, 0, 30)],
                "flickerOn", True)
    P += [B("scratchOn", "Scratches On", True)]
    P += visall([F("scratchCount", "Scratch Count", 4, 0, 12), F("scratchWidth", "Scratch Width", 1.2, 0.2, 10),
                 F("scratchOpacity", "Scratch Opacity", 60, 0, 100), F("scratchAngleVar", "Scratch Angle Variation", 6, 0, 90),
                 F("scratchHold", "Scratch Hold Frames", 3, 1, 60), C("scratchColor", "Scratch Color", "#EDE7DA")],
                "scratchOn", True)
    P += [B("orbsOn", "Orbs On", False)]
    P += visall([F("orbCount", "Orb Count", 8, 0, 24), F("orbSize", "Orb Size", 40, 2, 400),
                 F("orbSoft", "Orb Softness", 60, 0, 100), F("orbSpeed", "Orb Speed", 1, 0, 10),
                 E("orbShape", "Orb Shape", ["Circle", "Polygon", "Custom Layer"], 0)], "orbsOn", True)
    P += [vis(F("orbSides", "Orb Sides", 6, 3, 12), "orbShape", 1), vis(LI("orbLayer", "Orb Layer"), "orbShape", 2)]
    P += visall([E("orbColorMode", "Orb Color", ["Spectrum", "Global", "Custom", "Gradient"], 0),
                 C("orbColor", "Orb Color 1", "#FFD9A0"), C("orbColor2", "Orb Color 2", "#A0C8FF"),
                 GR("orbGradient", "Orb Gradient"),
                 F("orbOpacity", "Orb Opacity", 35, 0, 100)], "orbsOn", True)
    P += [B("dustOn", "Dust On", True)]
    P += visall([F("dustDensity", "Dust Density", 30, 0, 100), F("dustSize", "Dust Size", 3, 0.5, 30),
                 F("dustOpacity", "Dust Opacity", 70, 0, 100), C("dustColor", "Dust Color", "#1A1612")], "dustOn", True)
    P += [B("slOn", "Scan Lines On", False)]
    P += visall([E("slMode", "Scan Lines Mode", ["Normal", "Stencil", "Add"], 0), F("slSpacing", "Scan Line Spacing", 4, 1, 100),
                 F("slThick", "Scan Line Thickness", 1.5, 0.2, 50), F("slOpacity", "Scan Line Opacity", 35, 0, 100),
                 F("slSpeed", "Scan Line Speed", 0, -20, 20)], "slOn", True)
    P += [B("spotOn", "Spotlight On", False)]
    P += visall([PT("spotCenter", "Spotlight Center", (0.5, 0.45)), F("spotRadius", "Spotlight Radius", 30, 0, 200),
                 F("spotSoft", "Spotlight Softness", 40, 0, 200), F("spotInt", "Spotlight Intensity", 50, 0, 100)],
                "spotOn", True)
    P += [B("vigOn", "Vignette On", True)]
    P += visall([F("vigAmount", "Vignette Amount", 45, 0, 100), F("vigSize", "Vignette Size", 55, 0, 200),
                 F("vigSoft", "Vignette Softness", 60, 1, 200)], "vigOn", True)
    P += [B("caOn", "Chromatic Aberration On", False)]
    P += visall([F("caAmount", "Aberration Amount", 2, 0, 50), A("caAngle", "Aberration Angle", 0)], "caOn", True)
    P += [B("noiseOn", "Noise On", False)]
    P += visall([F("noiseAmount", "Noise Amount", 15, 0, 100), F("noiseSize", "Noise Size", 1, 0.5, 20)], "noiseOn", True)
    P += [B("grainOn", "Grain On", True)]
    P += visall([F("grainAmount", "Grain Amount", 30, 0, 100), F("grainSize", "Grain Size", 1.2, 0.3, 8)], "grainOn", True)
    P += [B("blurOn", "Blur On", False)]
    P += visall([F("blurAmount", "Blur Amount", 2, 0, 32)], "blurOn", True)
    P += [B("glowOn", "Glow On", False)]
    P += visall([F("glowThr", "Glow Threshold", 70, 0, 100), F("glowRadius", "Glow Radius", 16, 1, 32),
                 F("glowInt", "Glow Intensity", 50, 0, 200)], "glowOn", True)
    P += [mixo_param()]
    presets = [{"id": "dusty", "name": "Dusty Print", "set": {}},
               {"id": "concrete", "name": "Concrete Wall", "set": {"texType": 4, "bumpOn": True, "grungeAmount": 85}},
               {"id": "vhs-grime", "name": "Grimy Monitor", "set": {"slOn": True, "caOn": True, "noiseOn": True,
                                                                     "flickerOn": True, "scratchOn": False}},
               {"id": "dream-orbs", "name": "Dream Orbs", "set": {"orbsOn": True, "glowOn": True, "grungeAmount": 30,
                                                                   "tintAmount": 35}},
               {"id": "eroded", "name": "Eroded Edges", "set": {"erosionOn": True, "erosionAmount": 70}}]
    return fx("grunge", "CX Grunge", "BCC Grunge", "Film Style",
              "Grunge compositor in groups: grunge texture (mixed, dirt, stains, paper, concrete; scale, offset, "
              "rotation, contrast, invert, evolve) applied in five modes, displacement from the composite, texture, "
              "source or a layer with tile / mirror edges, bump map with point, distance or spot light, alpha "
              "erosion, shake, flicker, scratches, orbs (circle, polygon or a custom layer; spectrum, global, custom "
              "or gradient colour), dust, scan lines (normal, stencil, add), spotlight, vignette, chromatic "
              "aberration, noise, grain, blur, glow and colour.",
              P, g.final(FL + glsl + GRUNGE, ins), textures={**T_DUST, **T_PAPER, **T_GRAIN}, margin=32,
              presets=presets)


# ================================================================ shared art passes
def bilateral(src, radius_expr, tol_expr):
    """2D bilateral filter: 9x9 disc of taps spaced radius/4 px, colour distance in sqrt space."""
    return f"""
vec3 cb_v(vec4 q_c) {{ return sqrt(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 2.0)); }}
vec4 aurea_main(vec2 uv) {{
    vec4 q_c0 = texture({src}, uv);
    vec3 q_v0 = cb_v(q_c0);
    vec2 q_st = aurea_px_to_uv(vec2(max({radius_expr}, 0.25) * 0.25));
    float q_tl = max({tol_expr}, 0.005);
    float q_ir = 0.5 / (q_tl * q_tl);
    vec4 q_acc = q_c0; float q_ws = 1.0;
    for (int q_y = -4; q_y <= 4; ++q_y) for (int q_x = -4; q_x <= 4; ++q_x) {{
        float q_d2 = float(q_x * q_x + q_y * q_y) / 16.0;
        if (q_d2 > 1.05 || (q_x == 0 && q_y == 0)) continue;
        vec4 q_c = texture({src}, uv + vec2(float(q_x), float(q_y)) * q_st);
        vec3 q_dv = cb_v(q_c) - q_v0;
        float q_w = exp(-q_d2 * 2.0 - dot(q_dv, q_dv) * q_ir);
        q_acc += q_c * q_w; q_ws += q_w;
    }}
    return q_acc / q_ws;
}}"""


def kuwahara(src, radius_expr, dev_expr="40.0"):
    """Anisotropic-free generalised Kuwahara (8 sectors, gaussian weights): painterly flat regions with sharp edges."""
    return f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_st = aurea_px_to_uv(vec2(max({radius_expr}, 0.5) / 4.0));
    vec3 q_m[8]; vec3 q_s2[8]; float q_w[8]; float q_a[8];
    for (int q_k = 0; q_k < 8; ++q_k) {{ q_m[q_k] = vec3(0.0); q_s2[q_k] = vec3(0.0); q_w[q_k] = 0.0; q_a[q_k] = 0.0; }}
    for (int q_y = -4; q_y <= 4; ++q_y) for (int q_x = -4; q_x <= 4; ++q_x) {{
        vec2 q_v = vec2(float(q_x), float(q_y));
        float q_r2 = dot(q_v, q_v) / 16.0;
        if (q_r2 > 1.05) continue;
        vec4 q_c = texture({src}, uv + q_v * q_st);
        vec3 q_u = q_tosrgb(min(aurea_unpremultiply(q_c).rgb, vec3(1.0)));
        float q_g = exp(-q_r2 * 2.0);
        float q_an = atan(q_v.y, q_v.x);
        for (int q_k = 0; q_k < 8; ++q_k) {{
            float q_d = abs(mod(q_an - float(q_k) * 0.7853982 + 3.14159265, 6.2831853) - 3.14159265);
            float q_sw = (q_x == 0 && q_y == 0) ? 0.125 : smoothstep(0.95, 0.35, q_d);
            float q_ww = q_g * q_sw;
            q_m[q_k] += q_u * q_ww; q_s2[q_k] += q_u * q_u * q_ww; q_w[q_k] += q_ww; q_a[q_k] += q_c.a * q_ww;
        }}
    }}
    vec3 q_acc = vec3(0.0); float q_ws = 0.0; float q_al = 0.0;
    for (int q_k = 0; q_k < 8; ++q_k) {{
        vec3 q_mu = q_m[q_k] / max(q_w[q_k], 1e-5);
        vec3 q_var = abs(q_s2[q_k] / max(q_w[q_k], 1e-5) - q_mu * q_mu);
        float q_sg = q_var.r + q_var.g + q_var.b;
        float q_ww = 1.0 / (1.0 + pow(q_sg * 255.0 * 40.0 / max({dev_expr}, 1.0), 4.0) * 1e-3);
        q_acc += q_mu * q_ww; q_ws += q_ww; q_al += q_a[q_k] / max(q_w[q_k], 1e-5) * q_ww;
    }}
    float q_alpha = q_al / q_ws;
    return vec4(q_tolin(q_acc / q_ws) * q_alpha, q_alpha);
}}"""


# Shared line extraction for the art looks (prefix al_): XDoG on the lightness of the smoothed image.
ART_FN = r"""
float al_l(vec4 q_c) { vec3 q_s = mix(vec3(1.0), q_tosrgb(min(aurea_unpremultiply(q_c).rgb, vec3(1.0))), q_c.a); return dot(q_s, FL_Y); }
// XDoG line value 0..1 (1 = ink). q_thr 0..100, q_soft 0..100 (tanh slope), q_det 0..100 (DoG sharpening).
float al_lines(vec2 uv, float q_thr, float q_soft, float q_det, float q_boost) {
    float q_a = al_l(texture(eav, uv)); float q_b = al_l(texture(ebv, uv));
    q_a = (q_a - 0.5) * (1.0 + q_boost * 0.01) + 0.5; q_b = (q_b - 0.5) * (1.0 + q_boost * 0.01) + 0.5;
    // edge-only XDoG: the sharpened difference of gaussians, inked on the dark side of an edge
    float q_p = 20.0 + q_det * 0.8;
    float q_d = (q_a - q_b) * q_p;
    float q_t = mix(0.6, 0.02, clamp(q_thr * 0.01, 0.0, 1.0));
    float q_phi = mix(24.0, 2.5, clamp(q_soft * 0.01, 0.0, 1.0));
    return clamp(tanh(q_phi * (-q_d - q_t)), 0.0, 1.0);
}
// Morphological thicken/contract of the lines by sampling the line field around the pixel.
float al_morph(vec2 uv, float q_thr, float q_soft, float q_det, float q_boost, float q_px) {
    float q_v = al_lines(uv, q_thr, q_soft, q_det, q_boost);
    if (abs(q_px) < 0.25) return q_v;
    float q_mx = q_v; float q_mn = q_v;
    for (int q_k = 0; q_k < 8; ++q_k) {
        vec2 q_o = aurea_px_to_uv(vec2(cos(float(q_k) * 0.7853982), sin(float(q_k) * 0.7853982)) * abs(q_px));
        float q_s = al_lines(uv + q_o, q_thr, q_soft, q_det, q_boost);
        q_mx = max(q_mx, q_s); q_mn = min(q_mn, q_s);
    }
    return q_px > 0.0 ? mix(q_v, q_mx, clamp(q_px, 0.0, 1.0)) : mix(q_v, q_mn, clamp(-q_px, 0.0, 1.0));
}
"""


def art_edges(g, src, width_expr, scale=1.0):
    a = gauss_hv(g, "ea", src, f"max({width_expr}, 0.3) * 0.6", scale)
    b = gauss_hv(g, "eb", a, f"max({width_expr}, 0.3) * 0.6 * 1.6", scale)
    return [a, b]


TEMPORAL = r"""
vec4 al_tsmooth(vec4 q_cur, vec2 uv, int q_mode) {
    if (q_mode == 0) return q_cur;
    vec4 q_h = texture(aurea_history, uv);
    float q_d = length(aurea_unpremultiply(q_cur).rgb - aurea_unpremultiply(q_h).rgb) + abs(q_cur.a - q_h.a);
    float q_k = 0.6 * (1.0 - smoothstep(0.04, 0.2, q_d));
    return mix(q_cur, q_h, q_k);
}
"""


# ================================================================ Cartoon Look
CARTOON_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c0 = texture(aurea_source, uv);
    int q_so = int(softenOrder + 0.5);
    vec4 q_sm = texture(ck, uv);                                   // soft (Kuwahara) image
    vec4 q_base = (q_so == 0 || q_so == 2) ? mix(q_c0, q_sm, clamp(soften * 0.01 * 1.5, 0.0, 1.0)) : q_c0;
    vec4 q_u = aurea_unpremultiply(q_base);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    q_s = (q_s - 0.5) * (1.0 + boostContrast * 0.01) + 0.5;
    // posterised lightness with anti-aliased band edges, hue and chroma kept
    vec3 q_ct = q_s;
    if (cartoonOn > 0.5) {
        float q_n = max(cartoonLevels, 2.0);
        float q_l = dot(clamp(q_s, 0.0, 1.0), FL_Y);
        float q_q = q_l * (q_n - 1.0);
        float q_fi = floor(q_q); float q_ff = q_q - q_fi;
        float q_w = clamp(fwidth(q_q) * 0.75 + 0.5 * softerCartoon * 0.01, 0.02, 0.5);
        float q_lq = (q_fi + smoothstep(0.5 - q_w, 0.5 + q_w, q_ff)) / (q_n - 1.0);
        q_ct = q_s * (q_lq + 0.02) / (q_l + 0.02);
        if (q_so >= 1) q_ct = mix(q_ct, q_tosrgb(min(aurea_unpremultiply(q_sm).rgb, vec3(1.0))) * (q_lq + 0.02) / (q_l + 0.02), soften * 0.01);
        float q_cm = cartoonMix * 0.01;
        if (useMatte > 0.5) {
            float q_mt = smoothstep(matteThr * 0.01 - 0.1 * (1.0 - hardenMatte * 0.01) - 0.01, matteThr * 0.01 + 0.1 * (1.0 - hardenMatte * 0.01) + 0.01,
                                    length(fwidth(q_s)) * 8.0 - expandMatte * 0.01);
            q_cm = mix(q_cm, max(minMix * 0.01, 0.0), q_mt);
        }
        q_ct = mix(q_s, q_ct, q_cm);
    }
    // lines
    float q_ln = 0.0;
    if (linesOn > 0.5) {
        q_ln = al_morph(uv, lineThr, lineSoften, lineDetail, boostContrast, thicken * 0.25 + contractExpand * 0.05 + 0.0);
        if (lineMedian > 0.0) {
            float q_md = 0.0;
            for (int q_k = 0; q_k < 4; ++q_k) q_md += al_lines(uv + aurea_px_to_uv(vec2(cos(float(q_k) * 1.5708), sin(float(q_k) * 1.5708)) * lineMedian * 0.5), lineThr, lineSoften, lineDetail, boostContrast);
            q_ln = mix(q_ln, smoothstep(0.35, 0.65, (q_md + q_ln) / 5.0), clamp(lineMedian * 0.25, 0.0, 1.0));
        }
        q_ln = pow(clamp(q_ln * lineIntensity * 0.01, 0.0, 1.0), max(lineGamma, 0.05));
        if (invertLines > 0.5) q_ln = 1.0 - q_ln;
        q_ln *= lineOpacity * 0.01;
    }
    int q_v = int(ctView + 0.5);
    vec3 q_lc = q_tosrgb(lineColor.rgb);
    vec3 q_o;
    if (q_v == 1) q_o = q_ct;
    else if (q_v == 2) q_o = mix(vec3(1.0), q_lc, q_ln);
    else if (q_v == 3) q_o = vec3(clamp(length(fwidth(q_s)) * 8.0, 0.0, 1.0));
    else q_o = mix(q_ct, q_lc, q_ln);
    vec4 q_r = vec4(q_tolin(clamp(q_o, 0.0, 1.0)) * q_c0.a, q_c0.a);
    if (q_v == 0 && linesOn > 0.5) {
        vec4 q_fx = vec4(q_tolin(clamp(q_ct, 0.0, 1.0)) * q_c0.a, q_c0.a);
        vec4 q_li = vec4(lineColor.rgb * q_ln, q_ln);
        q_r = cx_applym(q_fx, q_li, lineApply, lineApplyMix * 0.01);
    }
    q_r = al_tsmooth(q_r, uv, int(temporal + 0.5));
    return cx_mixo(q_r, q_c0, mixOrig);
}
"""


def art_view_params(views, default_temporal=0):
    return [E("ctView", "View", views, 0),
            E("temporal", "Temporal Smoothing", ["Off", "On", "Lines Only"], default_temporal)]


def cartoon_look():
    g = G()
    g.add(kuwahara("aurea_source", "2.0 + soften * 0.12 * softenIter", "softenDev"), "ck", 1.0)
    ins = art_edges(g, "ck", "lineWidth + lineBlur * 0.5")
    params = art_view_params(["Output", "Background", "Lines", "Cartoon Matte"])
    params += [F("soften", "Soften", 30, 0, 100), B("cartoonOn", "Cartoon On", True)]
    params += visall([F("cartoonMix", "Cartoon Mix", 100, 0, 100), F("cartoonLevels", "Cartoon Levels", 5, 2, 16)],
                     "cartoonOn", True)
    params += [B("linesOn", "Lines On", True)]
    params += visall([F("lineThr", "Line Threshold", 50, 0, 100), F("lineWidth", "Line Width", 2, 0.3, 12),
                      F("lineSoften", "Line Soften", 40, 0, 100)], "linesOn", True)
    params += [F("boostContrast", "Boost Contrast", 0, -100, 100), F("softenDev", "Soften Max Deviation", 40, 0, 100),
               F("softenIter", "Soften Iterations", 2, 1, 4),
               E("softenOrder", "Soften Order", ["Before Cartoon", "After Cartoon", "Both"], 0),
               B("useMatte", "Use Matte", False)]
    params += visall([F("minMix", "Minimum Mix", 0, 0, 100), F("matteThr", "Matte Threshold", 50, 0, 100),
                      F("expandMatte", "Expand Matte", 0, -100, 100), F("hardenMatte", "Harden Matte", 50, 0, 100)],
                     "useMatte", True)
    params += [F("softerCartoon", "Softer Cartoon", 20, 0, 100)]
    params += visall([F("lineDetail", "Line Detail", 40, 0, 100), F("lineIntensity", "Line Intensity", 100, 0, 300),
                      F("lineGamma", "Line Gamma", 1.0, 0.1, 4), F("thicken", "Thicken", 0, 0, 4),
                      F("lineBlur", "Line Blur", 0, 0, 10), F("lineMedian", "Line Median", 0, 0, 4),
                      F("contractExpand", "Contract/Expand", 0, -20, 20), B("invertLines", "Invert Lines", False),
                      C("lineColor", "Line Color", "#141414"), F("lineOpacity", "Line Opacity", 100, 0, 100),
                      E("lineApply", "Line Apply Mode", CX_APPLY, AM["Normal"]),
                      F("lineApplyMix", "Line Apply Mix", 100, 0, 100)], "linesOn", True)
    params += [mixo_param()]
    presets = [{"id": "comic", "name": "Comic Ink", "set": {"cartoonLevels": 4, "lineWidth": 2.5, "lineThr": 60}},
               {"id": "flat-anime", "name": "Flat Cel", "set": {"cartoonLevels": 3, "soften": 60, "lineWidth": 1.5}},
               {"id": "ink-only", "name": "Ink Only", "set": {"ctView": 2}},
               {"id": "soft-paint", "name": "Soft Paint", "set": {"linesOn": False, "soften": 80, "cartoonLevels": 8}}]
    body = CARTOON_FINAL
    return fx("cartoon-look", "CX Cartoon Look", "BCC Cartoon Look", "Art Looks",
              "Cel look: generalised Kuwahara abstraction (8 gaussian sectors) as the soften stage before, after or "
              "both, posterised lightness with anti-aliased band edges, optional detail matte with minimum mix, "
              "XDoG ink lines with threshold, detail, softness, intensity, gamma, thicken, median, contract/expand, "
              "invert, colour, opacity and apply mode; background, lines and matte views; temporal smoothing "
              "against the previous frame.",
              params, g.final(FL + ART_FN + TEMPORAL + body, ["ck"] + ins), uses=["history"], margin=24,
              presets=presets)


# ================================================================ Halftone
HALFTONE_FINAL = r"""
vec3 ht_src(vec2 q_cpx) {
    vec4 q_c = texture(hbv, aurea_uv_from_layer(q_cpx / aurea.layer.xy));
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    q_s = (q_s - 0.5) * (1.0 + htContrast * 0.01) + 0.5 + htBright * 0.005;
    q_s = mix(vec3(1.0), clamp(q_s, 0.0, 1.0), q_c.a);
    return clamp((q_s - lowLimit * 0.01) / max((highLimit - lowLimit) * 0.01, 0.01), 0.0, 1.0);
}
vec4 ht_cmyk(vec3 q_s) {
    float q_k = 1.0 - max(q_s.r, max(q_s.g, q_s.b));
    vec3 q_cmy = (1.0 - q_s - q_k) / max(1.0 - q_k, 1e-3);
    return vec4(clamp(q_cmy, 0.0, 1.0), q_k);
}
// ink amount of channel q_ch for a cell centred at q_cpx (0..1 = dot area)
float ht_value(vec2 q_cpx, int q_ch) {
    vec3 q_s = ht_src(q_cpx);
    int q_sc = int(colorScheme + 0.5);
    if (q_sc == 0) {
        int q_bw = int(bwChannel + 0.5);
        float q_v = q_bw == 0 ? dot(q_s, FL_Y) : (q_bw == 1 ? q_s.r : (q_bw == 2 ? q_s.g : q_s.b));
        return 1.0 - q_v;
    }
    if (q_sc == 1) return q_s[q_ch];                     // RGB: light dots on black
    if (q_sc == 2) return 1.0 - q_s[q_ch];               // CMY
    vec4 q_k = ht_cmyk(q_s);
    return q_k[q_ch];
}
float ht_dist(vec2 q_l, float q_v, int q_sh) {
    if (q_v < 0.002) return 9.0;
    if (q_sh == 1) return abs(q_l.y) - 0.5 * q_v;
    float q_r = q_v < 0.785 ? sqrt(q_v / 3.14159265) : mix(0.5, 0.7072, (q_v - 0.785) / 0.215);
    return length(q_l * vec2(1.0, max(htAspect * 0.01, 0.1))) - q_r;
}
float ht_screen(vec2 q_px, float q_an, int q_ch, int q_sh) {
    float q_ds = max(htScale, 1.0);
    mat2 q_r = mat2(cos(q_an), sin(q_an), -sin(q_an), cos(q_an));
    vec2 q_o = aurea_layer_uv(screenOrigin) * aurea.layer.xy;
    vec2 q_g = (q_r * (q_px - q_o)) / q_ds;
    vec2 q_ci = floor(q_g);
    float q_best = 0.0;
    float q_aa = 0.5 + htSmooth * 0.02;
    for (int q_j = -1; q_j <= 1; ++q_j) for (int q_i = -1; q_i <= 1; ++q_i) {
        vec2 q_cc = q_ci + vec2(float(q_i), float(q_j)) + 0.5;
        float q_v = ht_value(transpose(q_r) * (q_cc * q_ds) + q_o, q_ch);
        float q_d = ht_dist(q_g - q_cc, q_v, q_sh);
        q_best = max(q_best, clamp(0.5 - q_d * q_ds * aurea.layer.z / q_aa * 0.5, 0.0, 1.0));
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fl_px(uv);
    vec4 q_c = texture(aurea_source, uv);
    int q_sh = int(htShape + 0.5);
    int q_sc = int(colorScheme + 0.5);
    int q_pm = int(paperMode + 0.5);
    vec3 q_pc = q_pm == 2 ? max(aurea_unpremultiply(q_c).rgb, 0.0) : paperColor.rgb;
    vec3 q_o; float q_cov;
    if (q_sc == 0) {
        q_cov = ht_screen(q_px, blackAngle, 0, q_sh);
        q_o = mix(q_pc, blackColor.rgb, q_cov);
    } else if (q_sc == 1) {
        vec3 q_cv = vec3(ht_screen(q_px, redAngle, 0, q_sh), ht_screen(q_px, greenAngle, 1, q_sh), ht_screen(q_px, blueAngle, 2, q_sh));
        q_o = q_cv.r * redColor.rgb + q_cv.g * greenColor.rgb + q_cv.b * blueColor.rgb;
        q_cov = max(q_cv.r, max(q_cv.g, q_cv.b));
    } else {
        float q_cc = ht_screen(q_px, cyanAngle, 0, q_sh);
        float q_cm = ht_screen(q_px, magentaAngle, 1, q_sh);
        float q_cy = ht_screen(q_px, yellowAngle, 2, q_sh);
        float q_ck = q_sc == 3 ? ht_screen(q_px, blackAngle, 3, q_sh) : 0.0;
        q_o = q_pc * mix(vec3(1.0), cyanColor.rgb, q_cc) * mix(vec3(1.0), magentaColor.rgb, q_cm)
                   * mix(vec3(1.0), yellowColor.rgb, q_cy) * mix(vec3(1.0), blackColor.rgb, q_ck);
        q_cov = 1.0 - (1.0 - q_cc) * (1.0 - q_cm) * (1.0 - q_cy) * (1.0 - q_ck);
    }
    if (postBlur > 0.0) q_o = mix(q_o, q_o * 0.5 + 0.5 * mix(q_pc, q_o, 0.5), clamp(postBlur * 0.1, 0.0, 0.5));
    float q_a = preserveAlpha > 0.5 ? q_c.a : 1.0;
    if (q_pm == 1) q_a *= clamp(q_cov, 0.0, 1.0);
    vec4 q_r = premultiply > 0.5 || q_pm == 1 ? vec4(q_o * q_a, q_a) : vec4(q_o, q_a);
    return cx_mixo(q_r, q_c, mixOrig);
}
"""


def halftone():
    g = G()
    hb = gauss_hv(g, "hb", "aurea_source", "max(htScale, 1.0) * 0.32 + preBlur", 0.5, src_scale=1.0)
    params = [E("htShape", "Shape", ["Round", "Line"], 0),
              E("paperMode", "Paper Color Mode", ["Color", "Transparent", "Original Image"], 0),
              E("colorScheme", "Color Scheme", ["Black and White", "RGB", "CMY", "CMYK"], 3),
              vis(E("bwChannel", "Channel for B&W", ["Luminance", "Red", "Green", "Blue"], 0), "colorScheme", 0),
              F("preBlur", "Pre Blur", 0, 0, 50), F("postBlur", "Post Blur", 0, 0, 10),
              F("htScale", "HT Scale", 8, 2, 120), F("htAspect", "HT Aspect", 100, 10, 400),
              F("htSmooth", "HT Smoothing", 20, 0, 100), F("lowLimit", "Low Limit", 0, 0, 100),
              F("highLimit", "High Limit", 100, 0, 100), F("htBright", "Brightness", 0, -100, 100),
              F("htContrast", "Contrast", 0, -100, 100), PT("screenOrigin", "Screen Origin", (0.5, 0.5)),
              C("paperColor", "Paper Color", "#F5F1E6"),
              C("redColor", "Red Color", "#FF2A1A"), A("redAngle", "Red Angle", 15),
              C("greenColor", "Green Color", "#22D04A"), A("greenAngle", "Green Angle", 75),
              C("blueColor", "Blue Color", "#2A5BFF"), A("blueAngle", "Blue Angle", 0),
              C("cyanColor", "Cyan Color", "#00A3E0"), A("cyanAngle", "Cyan Angle", 15),
              C("magentaColor", "Magenta Color", "#E0007A"), A("magentaAngle", "Magenta Angle", 75),
              C("yellowColor", "Yellow Color", "#FFE100"), A("yellowAngle", "Yellow Angle", 0),
              C("blackColor", "Black Color", "#111111"), A("blackAngle", "Black Angle", 45),
              B("preserveAlpha", "Preserve Alpha", True), B("premultiply", "Premultiply", True),
              E("deflicker", "Deflicker", ["Off", "1-2-1", "2-3-2", "1-1-1"], 0), mixo_param()]
    presets = [{"id": "newsprint", "name": "Newsprint", "set": {"colorScheme": 0, "htScale": 6}},
               {"id": "pop-cmyk", "name": "Pop CMYK", "set": {"htScale": 14}},
               {"id": "lines", "name": "Line Screen", "set": {"htShape": 1, "colorScheme": 0, "htScale": 7}},
               {"id": "rgb-led", "name": "RGB Dots", "set": {"colorScheme": 1, "htScale": 10}}]
    return fx("halftone", "CX Halftone", "BCC Halftone", "Art Looks",
              "Print halftone: each dot takes the prefiltered colour at its cell centre and neighbouring dots merge "
              "correctly with box-filtered edges; round or line screens with aspect and smoothing, black and white "
              "(any channel), RGB, CMY or CMYK schemes with per-ink colour and screen angle, pre / post blur, low and "
              "high limits, brightness, contrast, screen origin, paper colour, transparent or original-image paper.",
              params, g.final(FL + HALFTONE_FINAL, [hb]), presets=presets)


# ================================================================ Pencil / Charcoal
SKETCH_FN = r"""
// Pencil strokes after Mao et al. (2001): black specks whose density follows the darkness (the fine grain
// plate thresholded at the wanted coverage), smeared by a line integral along the stroke direction.
float sk_stroke(vec2 q_px, vec2 q_dir, float q_len, vec2 q_off, float q_p, float q_sz) {
    float q_th = mix(0.18, 0.82, clamp(q_p, 0.0, 1.0));
    float q_acc = 0.0;
    for (int q_k = -7; q_k <= 7; ++q_k) {
        vec2 q_q = (q_px + q_dir * (float(q_k) / 14.0) * q_len) / max(q_sz, 0.25);
        float q_v = textureLod(grainTex, (q_q + q_off) / 1024.0, 0.0).r;
        q_acc += 1.0 - smoothstep(q_th - 0.04, q_th + 0.04, q_v);
    }
    return q_p < 0.003 ? 0.0 : q_acc / 15.0;
}
float sk_tone(vec2 uv) { return 1.0 - al_l(q_up(ptv, uv)); }
"""
PENCIL_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fl_px(uv);
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    int q_ls = int(lineStyle + 0.5);
    float q_heavy = q_ls == 0 ? 0.6 : (q_ls == 1 ? 1.0 : 1.5);
    float q_ln = al_morph(uv, lineThr, lineSoften, 40.0, boostContrast, thicken * 0.25 + contractExpand * 0.05);
    q_ln = pow(clamp(q_ln * lineIntensity * 0.01 * q_heavy, 0.0, 1.0), max(lineGamma, 0.05)) * boostLines * 0.01;
    // line matte: restrict lines to places with local contrast and / or a luma range
    float q_mt = 1.0;
    if (matteOn > 0.5) {
        if (localDiffOn > 0.5) {
            float q_ld = abs(al_l(texture(eav, uv)) - al_l(texture(ebv, uv))) * diffScale;
            q_mt *= smoothstep(diffThr * 0.002, diffThr * 0.002 + 0.02 + smoothMatte * 0.002, q_ld);
        }
        if (lumaOn > 0.5) {
            float q_l = al_l(texture(eav, uv));
            float q_dl = int(lumaMode + 0.5) == 0 ? lumaThr * 0.01 - q_l : q_l - lumaThr * 0.01;
            q_mt *= smoothstep(-0.02 - smoothMatte * 0.002, 0.02 + smoothMatte * 0.002, q_dl * lumaScale * 0.01 - lumaDist * 0.002);
        }
        q_mt = clamp(q_mt - chokeMatte * 0.01, 0.0, 1.0);
        if (int(applyWhen + 0.5) == 1) q_mt = 1.0 - q_mt;
    }
    int q_v = int(ctView + 0.5);
    float q_lines = q_v == 3 ? q_ln : q_ln * q_mt;
    // boost dark pixels: hatch strokes by tone, added to the lines
    float q_dk = 0.0;
    if (boostDarkOn > 0.5) {
        float q_t = clamp((sk_tone(uv) - darkCutoff * 0.01) / max(1.0 - darkCutoff * 0.01, 0.05), 0.0, 1.0);
        q_t = pow(q_t, 1.0 + darkSoften * 0.02);
        vec2 q_d1 = vec2(cos(0.6), sin(0.6)); vec2 q_d2 = vec2(cos(1.8), sin(1.8));
        float q_g1 = sk_stroke(q_px, q_d1, 18.0, vec2(13.0, 71.0), q_t, 1.0);
        float q_g2 = sk_stroke(q_px, q_d2, 14.0, vec2(411.0, 37.0), clamp((q_t - 0.45) * 1.8, 0.0, 1.0), 1.0);
        q_dk = (1.0 - (1.0 - q_g1 * 0.8) * (1.0 - q_g2 * 0.8)) * addToLines * 0.01;
    }
    float q_g = clamp(1.0 - (1.0 - q_lines) * (1.0 - q_dk), 0.0, 1.0);
    vec4 q_pp = textureLod(paperTex, fl_tuv(paperTex, q_px, 1.0, vec2(0.0), 0.0), 0.0);
    q_g *= mix(1.0, smoothstep(0.1, 0.7, q_pp.b + q_g * 0.45), 0.5);
    vec3 q_fg = fgColor.rgb; vec3 q_bg = bgColor.rgb * (1.0 - 0.06 * (q_pp.g - 0.5));
    if (reverseColors > 0.5) { vec3 q_t2 = q_fg; q_fg = q_bg; q_bg = q_t2; }
    vec3 q_bgc = mix(max(q_u.rgb, 0.0), q_bg, bgOpacity * 0.01);
    vec3 q_o;
    if (q_v == 1) q_o = q_bgc;
    else if (q_v == 2 || q_v == 3) q_o = mix(vec3(1.0), q_fg, q_lines);
    else if (q_v == 4) q_o = vec3(q_mt);
    else q_o = mix(q_bgc, q_fg, q_g * fgOpacity * 0.01);
    vec4 q_r = vec4(q_o * q_c.a, q_c.a);
    if (q_v == 0 && int(applyMode + 0.5) != 0) {
        vec4 q_li = vec4(q_fg * q_g * fgOpacity * 0.01, q_g * fgOpacity * 0.01);
        q_r = cx_applym(vec4(q_bgc * q_c.a, q_c.a), q_li, applyMode, applyMix * 0.01);
    }
    q_r = al_tsmooth(q_r, uv, int(temporal + 0.5));
    return cx_mixo(q_r, q_c, mixOrig);
}
"""
CHARCOAL_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_px = fl_px(uv);
    vec4 q_c = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_c);
    int q_ls = int(lineStyle + 0.5);
    float q_heavy = q_ls == 0 ? 0.6 : (q_ls == 1 ? 1.0 : 1.5);
    float q_ln = al_morph(uv, lineThr, 50.0, sensitivity, 0.0, thicken * 0.3 + contractExpand * 0.05);
    if (median > 0.0) {
        float q_md = 0.0;
        for (int q_k = 0; q_k < 4; ++q_k) q_md += al_lines(uv + aurea_px_to_uv(vec2(cos(float(q_k) * 1.5708), sin(float(q_k) * 1.5708)) * median * 0.5), lineThr, 50.0, sensitivity, 0.0);
        q_ln = mix(q_ln, smoothstep(0.35, 0.65, (q_md + q_ln) / 5.0), clamp(median * 0.25, 0.0, 1.0));
    }
    float q_t = clamp(pow(sk_tone(uv), 2.0) * 1.1 * q_heavy, 0.0, 1.0);
    float q_an = 0.87;
    vec2 q_d1 = vec2(cos(q_an), sin(q_an)); vec2 q_d2 = vec2(cos(q_an + 0.35), sin(q_an + 0.35));
    float q_sw = max(lineWidth, 0.5);
    float q_g1 = sk_stroke(q_px, q_d1, 30.0 + q_sw * 6.0, vec2(19.0, 801.0), q_t, q_sw * 0.5);
    float q_g2 = sk_stroke(q_px, q_d2, 18.0 + q_sw * 4.0, vec2(613.0, 59.0), clamp((q_t - 0.35) * 1.6, 0.0, 1.0), q_sw * 0.8);
    float q_pr = q_g1 * 0.6 + q_g2 * 0.35 + q_t * 0.2 + q_ln * 0.9 * q_heavy;
    vec4 q_pp = textureLod(paperTex, fl_tuv(paperTex, q_px, 1.0, vec2(0.0), 0.0), 0.0);
    float q_tooth = mix(0.5, q_pp.b, 0.7);
    float q_dep = 0.94 * smoothstep(q_tooth * 0.8 + 0.1, q_tooth * 0.8 + 0.65, q_pr);
    if (blurAmt > 0.0) q_dep = mix(q_dep, q_dep * 0.7 + 0.3 * q_t, clamp(blurAmt * 0.1, 0.0, 1.0));
    vec3 q_fg = fgColor.rgb; vec3 q_bg = bgColor.rgb * (1.0 - 0.1 * (q_pp.g - 0.5));
    if (reverseColors > 0.5) { vec3 q_t2 = q_fg; q_fg = q_bg; q_bg = q_t2; }
    vec3 q_bgc = mix(max(q_u.rgb, 0.0), q_bg, bgOpacity * 0.01);
    vec3 q_o = mix(q_bgc, q_fg, q_dep * fgOpacity * 0.01);
    vec4 q_r = vec4(q_o * q_c.a, q_c.a);
    if (int(applyMode + 0.5) != 0) {
        float q_k = q_dep * fgOpacity * 0.01;
        q_r = cx_applym(vec4(q_bgc * q_c.a, q_c.a), vec4(q_fg * q_k, q_k), applyMode, applyMix * 0.01);
    }
    q_r = al_tsmooth(q_r, uv, int(temporal + 0.5));
    return cx_mixo(q_r, q_c, mixOrig);
}
"""


def _sketch_graph(width_expr, tone_sigma, soften_expr, tol_expr):
    g = G()
    g.add(bilateral("aurea_source", soften_expr, tol_expr), "sb", 1.0)
    ins = art_edges(g, "sb", width_expr)
    t = gauss_hv(g, "pt", ins[1], tone_sigma, 0.5, src_scale=1.0)
    return g, ins + [t]


def fg_bg_params(fg, bg):
    return [F("fgOpacity", "Foreground Opacity", 100, 0, 100), C("fgColor", "Foreground Color", fg),
            F("bgOpacity", "Background Opacity", 100, 0, 100), C("bgColor", "Background Color", bg),
            B("reverseColors", "Reverse Colors", False)]


def pencil_sketch():
    g, ins = _sketch_graph("lineWidth + lineBlur * 0.5", "3.0", "(1.0 + soften * 0.08) * softenIter", "0.05 + softenDev * 0.004")
    params = art_view_params(["Output", "Background", "Lines", "UnMasked Lines", "Cartoon Matte"])
    params += [F("soften", "Soften", 20, 0, 100), E("lineStyle", "Line Style", ["Light", "Medium", "Heavy"], 1),
               F("lineThr", "Line Threshold", 55, 0, 100), F("lineWidth", "Line Width", 1.5, 0.3, 12),
               F("lineSoften", "Line Soften", 40, 0, 100),
               F("boostContrast", "Boost Contrast", 0, -100, 100), F("softenDev", "Soften Max Deviation", 40, 0, 100),
               F("softenIter", "Soften Iterations", 1, 1, 4),
               F("lineIntensity", "Line Intensity", 100, 0, 300), F("lineGamma", "Line Gamma", 1.0, 0.1, 4),
               F("thicken", "Thicken", 0, 0, 4), F("lineBlur", "Line Blur", 0, 0, 10),
               F("contractExpand", "Contract/Expand", 0, -20, 20), B("boostDarkOn", "Boost Dark Pixels On", True)]
    params += visall([F("darkCutoff", "Dark Pixel Cutoff", 35, 0, 100), F("darkSoften", "Dark Pixel Soften", 30, 0, 100),
                      F("addToLines", "Add to Lines", 70, 0, 100)], "boostDarkOn", True)
    params += [F("boostLines", "Boost Lines", 100, 0, 300), B("matteOn", "Line Matte On", False)]
    params += visall([B("localDiffOn", "Local Diffs On", True), E("applyWhen", "Apply When", ["Inside Matte", "Outside Matte"], 0),
                      F("diffThr", "Diff Threshold", 10, 0, 100), F("diffScale", "Diff Scale", 10, 0, 100),
                      B("lumaOn", "Luma On", False), F("lumaThr", "Luma Threshold", 50, 0, 100),
                      E("lumaMode", "Luma Mode", ["Below Threshold", "Above Threshold"], 0),
                      F("lumaDist", "Luma Distance", 0, 0, 100), F("lumaScale", "Luma Scale", 100, 0, 400),
                      F("smoothMatte", "Smooth Matte", 10, 0, 100), F("chokeMatte", "Choke Matte", 0, 0, 100)],
                     "matteOn", True)
    params += fg_bg_params("#2B2B30", "#F6F3EC") + apply_params() + [mixo_param()]
    presets = [{"id": "graphite", "name": "Graphite", "set": {}},
               {"id": "light-sketch", "name": "Light Sketch", "set": {"lineStyle": 0, "boostDarkOn": False}},
               {"id": "heavy-ink", "name": "Heavy Ink", "set": {"lineStyle": 2, "thicken": 1, "fgColor": "#0A0A0A"}},
               {"id": "over-color", "name": "Pencil over Color", "set": {"bgOpacity": 25}},
               {"id": "chalkboard", "name": "Chalkboard", "set": {"reverseColors": True, "bgColor": "#1E2B22",
                                                                  "fgColor": "#EDEDE6"}}]
    return fx("pencil-sketch", "CX Pencil Sketch", "BCC Pencil Sketch", "Art Looks",
              "Pencil drawing: XDoG outlines on a bilateral-softened image with light / medium / heavy styles, "
              "thicken, contract/expand, intensity and gamma; dark pixels boosted with LIC graphite hatching that "
              "catches on a 2048 px paper plate; a line matte from local contrast and luma ranges; foreground and "
              "background colour and opacity, reverse colours, apply modes, five views and temporal smoothing.",
              params, g.final(FL + ART_FN + TEMPORAL + SKETCH_FN + PENCIL_FINAL, ins),
              textures={**T_GRAIN, **T_PAPER}, uses=["history"], margin=24, presets=presets)


def charcoal_sketch():
    g, ins = _sketch_graph("lineWidth * 1.4 + blurAmt * 0.5", "4.0", "(1.0 + soften * 0.1) * softenIter", "0.05 + softenDev * 0.004")
    params = [E("temporal", "Temporal Smoothing", ["Off", "On", "Lines Only"], 0),
              F("soften", "Soften", 30, 0, 100), E("lineStyle", "Line Style", ["Light", "Medium", "Heavy"], 1),
              F("lineThr", "Line Threshold", 50, 0, 100), F("lineWidth", "Line Width", 2.5, 0.3, 20),
              F("softenDev", "Soften Max Deviation", 40, 0, 100), F("softenIter", "Soften Iterations", 1, 1, 4),
              F("sensitivity", "Sensitivity", 50, 0, 100), F("thicken", "Thicken", 0.5, 0, 4),
              F("blurAmt", "Blur", 2, 0, 10), F("median", "Median", 1, 0, 4),
              F("contractExpand", "Contract/Expand", 0, -20, 20)]
    for p in params:
        if p["id"] == "blurAmt":
            p["label"] = "Blur"
    params += fg_bg_params("#1A1A1C", "#EFEBE2") + apply_params() + [mixo_param()]
    presets = [{"id": "soft-charcoal", "name": "Soft Charcoal", "set": {"lineStyle": 0, "blurAmt": 5}},
               {"id": "bold", "name": "Bold Strokes", "set": {"lineStyle": 2, "lineWidth": 4}},
               {"id": "white-chalk", "name": "White Chalk", "set": {"reverseColors": True, "bgColor": "#202022",
                                                                    "fgColor": "#F2F0EA"}}]
    return fx("charcoal-sketch", "CX Charcoal Sketch", "BCC Charcoal Sketch", "Art Looks",
              "Charcoal drawing: thick XDoG edges with sensitivity, thicken, median and contract/expand, broad LIC "
              "strokes along two close angles filling the darks, deposition thresholded against the paper tooth so "
              "the sheet shows through, foreground / background colour and opacity, reverse colours, apply modes "
              "and temporal smoothing.",
              params, g.final(FL + ART_FN + TEMPORAL + SKETCH_FN + CHARCOAL_FINAL, ins),
              textures={**T_GRAIN, **T_PAPER}, uses=["history"], margin=32, presets=presets)


# ================================================================ Watercolor
WATERCOLOR_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = fl_px(uv);
    vec4 q_c0 = texture(aurea_source, uv);
    vec2 q_tu = fl_tuv(paperTex, q_p, 1.0, vec2(0.0), 0.0);
    float q_ts = 2.0 / 2048.0;
    float q_hx = textureLod(paperTex, q_tu + vec2(q_ts, 0.0), 0.0).g - textureLod(paperTex, q_tu - vec2(q_ts, 0.0), 0.0).g;
    float q_hy = textureLod(paperTex, q_tu + vec2(0.0, q_ts), 0.0).g - textureLod(paperTex, q_tu - vec2(0.0, q_ts), 0.0).g;
    vec2 q_wb = vec2(q_hx, q_hy) * 6.0 + vec2(q_noise(vec3(q_p / 40.0, 1.0)), q_noise(vec3(q_p / 40.0, 7.0))) * 0.6;
    vec2 q_uv = uv + aurea_px_to_uv(q_wb * (0.5 + soften * 0.02));
    vec4 q_a = texture(ck, q_uv);
    vec4 q_b = q_up(wlv, q_uv);
    float q_bm = smoothstep(0.45, 0.75, q_fbm01(vec3(q_p / (soften * 2.0 + 40.0), 3.0), 4)) * 0.45;
    vec4 q_c = mix(q_a, q_b, q_bm);
    vec4 q_u = aurea_unpremultiply(q_c);
    vec3 q_s = q_tosrgb(min(q_u.rgb, vec3(1.0)));
    q_s = (q_s - 0.5) * (1.0 + boostContrast * 0.01) + 0.5;
    // cartoon banding of the washes
    if (cartoonOn > 0.5) {
        float q_n = max(cartoonLevels, 2.0);
        float q_l = dot(clamp(q_s, 0.0, 1.0), FL_Y);
        float q_q = q_l * (q_n - 1.0);
        float q_fi = floor(q_q); float q_ff = q_q - q_fi;
        float q_w = clamp(fwidth(q_q) * 0.75 + 0.5 * softerCartoon * 0.01, 0.02, 0.5);
        float q_lq = (q_fi + smoothstep(0.5 - q_w, 0.5 + q_w, q_ff)) / (q_n - 1.0);
        q_s = mix(q_s, q_s * (q_lq + 0.02) / (q_l + 0.02), cartoonMix * 0.01);
    }
    // edge darkening: pigment collects where a wash ends
    vec2 q_o = aurea_px_to_uv(vec2(1.5));
    float q_gx = q_lumas(texture(ck, q_uv + vec2(q_o.x, 0.0)).rgb) - q_lumas(texture(ck, q_uv - vec2(q_o.x, 0.0)).rgb);
    float q_gy = q_lumas(texture(ck, q_uv + vec2(0.0, q_o.y)).rgb) - q_lumas(texture(ck, q_uv - vec2(0.0, q_o.y)).rgb);
    float q_ed = clamp(length(vec2(q_gx, q_gy)) * 3.0, 0.0, 1.0);
    // pigment density (Bousseau et al. 2006): C' = C - (C - C^2)(d - 1)
    float q_tb = q_fbm(vec3(q_p / 180.0, 11.0), 5, 0.5, 2.0);
    vec4 q_pp = textureLod(paperTex, q_tu, 0.0);
    float q_d = 1.0 + 0.6 * q_ed * 0.9 + 0.5 * q_tb * 0.5 + 0.6 * ((q_pp.g - 0.5) * 0.6 + (q_pp.b - 0.5) * 0.9);
    vec3 q_pg = clamp(q_s - (q_s - q_s * q_s) * (q_d - 1.0), 0.0, 1.0);
    q_pg = mix(q_pg, 1.0 - (1.0 - q_pg) * (1.0 - whiteBoost * 0.006), step(0.6, dot(q_pg, FL_Y)));
    vec3 q_pw = vec3(0.98, 0.97, 0.94) * (1.0 - 0.04 * (0.5 - q_pp.b));
    vec3 q_wc = q_pw * mix(vec3(1.0), q_pg, paintMix * 0.01);
    // ink lines
    float q_ln = 0.0;
    if (linesOn > 0.5) {
        int q_ls = int(lineStyle + 0.5);
        float q_hv = q_ls == 0 ? 0.6 : (q_ls == 1 ? 1.0 : 1.5);
        q_ln = al_morph(q_uv, lineThr, lineSoften, lineDetail, boostContrast, thicken * 0.25 + contractExpand * 0.05);
        q_ln = pow(clamp(q_ln * lineIntensity * 0.01 * q_hv, 0.0, 1.0), max(lineGamma, 0.05));
        if (invertLines > 0.5) q_ln = 1.0 - q_ln;
        q_ln *= lineOpacity * 0.01;
    }
    vec3 q_lc = q_tosrgb(lineColor.rgb);
    int q_v = int(ctView + 0.5);
    vec3 q_f;
    if (q_v == 1) q_f = q_wc;
    else if (q_v == 2) q_f = mix(vec3(1.0), q_lc, q_ln);
    else if (q_v == 3) q_f = vec3(q_ed);
    else q_f = mix(q_wc, q_wc * q_lc, q_ln);
    float q_al = q_c.a;
    vec4 q_r = vec4(q_tolin(clamp(q_f, 0.0, 1.0)) * q_al, q_al);
    q_r = al_tsmooth(q_r, uv, int(temporal + 0.5));
    return cx_mixo(q_r, q_c0, mixOrig);
}
"""


def watercolor():
    g = G()
    g.add(kuwahara("aurea_source", "(3.0 + soften * 0.15) * softenIter", "softenDev"), "ck", 1.0)
    ins = art_edges(g, "ck", "lineWidth")
    wl = gauss_hv(g, "wl", "ck", "4.0 + soften * 0.3", 0.5, src_scale=1.0)
    params = art_view_params(["Output", "Background", "Lines", "Edge Map"])
    params += [F("boostContrast", "Boost Contrast", 0, -100, 100), F("soften", "Soften", 40, 0, 100),
               B("cartoonOn", "Cartoon On", False)]
    params += visall([F("cartoonMix", "Cartoon Mix", 60, 0, 100), F("cartoonLevels", "Cartoon Levels", 6, 2, 16),
                      F("softerCartoon", "Softer Cartoon", 40, 0, 100)], "cartoonOn", True)
    params += [B("linesOn", "Lines On", True)]
    params += visall([E("lineStyle", "Line Style", ["Light", "Medium", "Heavy"], 0),
                      F("lineThr", "Line Threshold", 50, 0, 100), F("lineWidth", "Line Width", 1.2, 0.3, 12),
                      F("lineSoften", "Line Soften", 50, 0, 100)], "linesOn", True)
    params += [F("paintMix", "Paint Mix", 90, 0, 100), F("whiteBoost", "White Boost", 30, 0, 100),
               F("softenDev", "Soften Max Deviation", 40, 0, 100), F("softenIter", "Soften Iterations", 1, 1, 4)]
    params += visall([F("lineDetail", "Line Detail", 30, 0, 100), F("lineIntensity", "Line Intensity", 80, 0, 300),
                      F("lineGamma", "Line Gamma", 1.0, 0.1, 4), F("thicken", "Thicken", 0, 0, 4),
                      F("contractExpand", "Contract/Expand", 0, -20, 20), B("invertLines", "Invert Lines", False),
                      C("lineColor", "Line Color", "#3A3229"), F("lineOpacity", "Line Opacity", 70, 0, 100)],
                     "linesOn", True)
    params += [mixo_param()]
    presets = [{"id": "wash", "name": "Loose Wash", "set": {"linesOn": False, "soften": 70}},
               {"id": "ink-wash", "name": "Ink and Wash", "set": {"lineStyle": 2, "lineOpacity": 100}},
               {"id": "banded", "name": "Banded Washes", "set": {"cartoonOn": True}}]
    return fx("watercolor", "CX Watercolor", "BCC Watercolor", "Art Looks",
              "Watercolour after Bousseau et al. (2006): Kuwahara abstraction with soften, hand-tremor wobble from "
              "the paper relief, wet-in-wet bleeding in patches, optional cartoon banding of the washes, edge "
              "darkening, pigment turbulence and paper granulation through C' = C - (C - C^2)(d - 1), white boost, "
              "paint mix, XDoG ink lines with style, threshold, detail, intensity, gamma, thicken, colour and "
              "opacity, views and temporal smoothing.",
              params, g.final(FL + ART_FN + TEMPORAL + WATERCOLOR_FINAL, ["ck"] + ins + [wl]),
              textures=T_PAPER, uses=["history"], margin=48, presets=presets)


EFFECTS = [film_damage(), film_glow(), film_grain(), film_process(), bleach_bypass(), two_strip(), three_strip(),
           damaged_tv(), vignette(), grunge(), cartoon_look(), halftone(), pencil_sketch(), charcoal_sketch(),
           watercolor()]
