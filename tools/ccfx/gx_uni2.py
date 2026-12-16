"""GX Universe-style effects, part 2: stylize, distort, blur and generator tools (independent counterparts).

The Universe catalogue changes between releases and no complete current list could be confirmed, so this module
adds well-known kinds of Universe tools by function, each written from scratch:

  Halftone          CMYK / RGB / mono / colour-dot screens with exact tone (area-true dot radius table, union of
                    the 3x3 neighbouring dots so dots merge like a real AM screen), six dot shapes, per-ink angles,
                    grey-component replacement, dot gain, misregistration, ragged dots and paper grain.
  Hex Tile          hexagon / square / triangle / brick / Voronoi tiles with cell-averaged colour, grout, bevel
                    lighting from the analytic edge distance and per-tile variation.
  Kaleidoscope      radial (N segments, mirrored or not), three-mirror triangle (closed-form p3m1 fold), four- and
                    eight-mirror square folds, anisotropic sampling.
  Mirror            single, quad and repeating mirror lines.
  Lens Distort      polynomial barrel / pincushion, four fisheye projections and defish with auto-fit,
                    spectral lateral chromatic aberration and optical vignette.
  Edge Glow         Sobel edges coloured by source, edge direction, luma gradient, solid or rainbow, nine-level glow.
  Retro Pixel       pixelation with ordered (Bayer 2/4/8), blue-noise or random dithering between the two nearest
                    palette colours in OKLab, bit-depth mode, built-in and custom palettes, LCD / grid / scanline.
  CRT               curved tube, overscan, beam-width scanlines (brighter lines widen), convergence error,
                    aperture-grille / shadow / slot masks, phosphor glow, vignette, flicker, roll bar and noise.
  Day for Night     exposure, scotopic (Purkinje) luminance, moonlight tint, practical lights kept, sky darkening,
                    shadow softness, lifted blacks, vignette and sensor noise.
  Star Field        fly-through / drift / static star layers (up to 32 depth layers), motion streaks, colour
                    temperature, twinkle, glow and nebula.
  Grid              flat or perspective floor / floor and ceiling grids with box-filtered (moire-free) major and
                    minor lines or points, horizon glow, fog and bloom.
  Bilateral Blur    a-trous edge-preserving blur, one to four iterations.
  Camera Blur       hexagonal or round bokeh (two rhombus-sum hexagons), highlight boost, anamorphic ratio, fringing.
  Directional Blur  four log passes of eight taps (4096 effective samples), box or gaussian, centred/trailing/leading.
  Radial Blur       zoom in, zoom out and spin chains (4096 effective samples each).
  Wave Warp         sine / triangle / square / sawtooth / noise waves, ripple, twirl and bulge with slope shading
                    and dispersion.
"""
from lib import F, I, A, PT, C, B, E, LI, vis, visall
from qlib import gauss_hv, bloom_stack, radial_chain, dir_chain, hex_bokeh
from gx_common import G, fx, T_BN

U2 = r"""
float u2_k() { return aurea.layer.x / 1920.0; }
vec2 u2_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
// Edge handling of a layer uv: 0 transparent, 1 clamp, 2 mirror, 3 repeat. Returns the layer uv to sample.
vec2 u2_edge(vec2 q_l, int q_m) {
    if (q_m == 1) return clamp(q_l, 0.0, 1.0);
    if (q_m == 2) return 1.0 - abs(mod(q_l, 2.0) - 1.0);
    if (q_m == 3) return fract(q_l);
    return q_l;
}
float u2_in(vec2 q_l, int q_m) {
    if (q_m != 0) return 1.0;
    return step(0.0, q_l.x) * step(0.0, q_l.y) * step(q_l.x, 1.0) * step(q_l.y, 1.0);
}
vec3 u2_hue(float q_h, float q_s) { return q_tolin(cc_hsv2rgb(vec3(fract(q_h), clamp(q_s, 0.0, 1.0), 1.0))); }
"""


# ======================================================================== Halftone
HT_R = [0.0, 0.14105, 0.19947, 0.2443, 0.28209, 0.31539, 0.34549, 0.37318, 0.39894, 0.42314, 0.44603, 0.4678,
        0.4886, 0.51031, 0.54162, 0.58696, 0.70711]
HT = U2 + "const float HT_R[17] = float[17](" + ", ".join(f"{v:.5f}" for v in HT_R) + ");\n" + r"""
float ht_r(float q_v) { float q_x = clamp(q_v, 0.0, 1.0) * 16.0; int q_i = int(min(floor(q_x), 15.0)); return mix(HT_R[q_i], HT_R[q_i + 1], q_x - float(q_i)); }
vec4 ht_val(vec2 q_px) {
    vec4 q_s = aurea_unpremultiply(texture(htbv, aurea_uv_from_layer(q_px / aurea.layer.xy)));
    return vec4(clamp(q_tosrgb(q_s.rgb), 0.0, 1.0), q_s.a);
}
float ht_ink(vec4 q_s, int q_ch) {
    int q_m = int(colorMode + 0.5);
    vec3 q_c = clamp((q_s.rgb - 0.5) * (1.0 + contrast * 0.01) + 0.5 + brightness * 0.01, 0.0, 1.0);
    float q_v;
    if (q_m == 0) {
        float q_k = (1.0 - max(q_c.r, max(q_c.g, q_c.b))) * blackGen * 0.01;
        if (q_ch == 3) q_v = q_k;
        else { float q_x = q_ch == 0 ? q_c.r : (q_ch == 1 ? q_c.g : q_c.b); q_v = (1.0 - q_x - q_k) / max(1.0 - q_k, 1e-3); }
    } else if (q_m == 1) {
        q_v = q_ch == 0 ? q_c.r : (q_ch == 1 ? q_c.g : q_c.b);
    } else {
        float q_l = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
        q_v = invertMono > 0.5 ? q_l : 1.0 - q_l;
    }
    q_v = clamp(q_v, 0.0, 1.0) * q_s.a;
    return pow(q_v, exp2(-dotGain * 0.02));
}
float ht_sd(vec2 q_p, float q_v, int q_sh) {
    vec2 q_a = abs(q_p);
    if (q_sh == 0) return length(q_p) - ht_r(q_v);
    if (q_sh == 1) return (length(q_p * vec2(0.8, 1.25)) - ht_r(q_v)) * 0.8;
    if (q_sh == 2) return q_a.y - 0.5 * q_v;
    if (q_sh == 3) return max(q_a.x, q_a.y) - 0.5 * sqrt(q_v);
    if (q_sh == 4) { float q_h = q_v <= 0.5 ? sqrt(q_v * 0.5) : 1.0 - sqrt((1.0 - q_v) * 0.5); return (q_a.x + q_a.y - q_h) * 0.7071068; }
    float q_w = 1.0 - sqrt(max(1.0 - q_v, 0.0)); return min(q_a.x, q_a.y) - 0.5 * q_w;
}
// x = ink coverage of screen q_ch, yzw = sRGB colour of the dot that covers the pixel
vec4 ht_screen(vec2 q_px, float q_ang, int q_ch) {
    float q_cs = max(dotSize * u2_k(), 1.0);
    float q_ca = float(q_ch) * 2.39996 + 0.7;
    vec2 q_org = aurea_layer_uv(screenCenter) * aurea.layer.xy + misregister * u2_k() * vec2(cos(q_ca), sin(q_ca));
    vec2 q_r = u2_rot(q_px - q_org, -q_ang) / q_cs;
    vec2 q_c0 = floor(q_r);
    int q_sh = int(dotShape + 0.5);
    float q_rough = roughness > 0.0 ? q_noise(vec3(q_px / max(u2_k(), 0.1) * 0.35, float(q_ch) * 7.0)) * roughness * 0.0025 : 0.0;
    float q_best = 1e9; vec3 q_col = vec3(1.0);
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_cen = q_c0 + vec2(float(q_x), float(q_y)) + 0.5;
        vec2 q_sp = q_sh == 2 ? vec2(q_r.x, q_cen.y) : q_cen;
        vec4 q_s = ht_val(u2_rot(q_sp * q_cs, q_ang) + q_org);
        float q_v = ht_ink(q_s, q_ch);
        float q_d = q_v < 0.002 ? 1e3 : ht_sd(q_r - q_cen, q_v, q_sh) + q_rough;
        if (q_d < q_best) { q_best = q_d; q_col = q_s.rgb; }
    }
    float q_aa = 0.7 / (q_cs * max(aurea.layer.z, 1e-3)) + softness * 0.004;
    return vec4(1.0 - smoothstep(-q_aa, q_aa, q_best), q_col);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = gx_px(uv);
    int q_m = int(colorMode + 0.5);
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_paper = paperColor.rgb;
    if (paperGrain > 0.0) q_paper *= 1.0 + (q_fbm(vec3(q_px / max(u2_k(), 0.1) * 0.08, 3.0), 4, 0.55, 2.1) * 0.6 + q_noise(vec3(q_px * 0.9, 9.0)) * 0.4) * paperGrain * 0.0025;
    float q_den = density * 0.01;
    vec3 q_out; vec3 q_white; float q_cov;
    if (q_m == 0) {
        float q_c = ht_screen(q_px, angleC, 0).x * q_den; float q_mm = ht_screen(q_px, angleM, 1).x * q_den;
        float q_y = ht_screen(q_px, angleY, 2).x * q_den; float q_k = ht_screen(q_px, angleK, 3).x * q_den;
        q_white = mix(vec3(1.0), inkC.rgb, clamp(q_c, 0.0, 1.0)) * mix(vec3(1.0), inkM.rgb, clamp(q_mm, 0.0, 1.0))
                * mix(vec3(1.0), inkY.rgb, clamp(q_y, 0.0, 1.0)) * mix(vec3(1.0), inkK.rgb, clamp(q_k, 0.0, 1.0));
        q_out = q_paper * q_white;
        q_cov = 1.0 - (1.0 - clamp(q_c, 0.0, 1.0)) * (1.0 - clamp(q_mm, 0.0, 1.0)) * (1.0 - clamp(q_y, 0.0, 1.0)) * (1.0 - clamp(q_k, 0.0, 1.0));
    } else if (q_m == 1) {
        vec3 q_rgb = vec3(ht_screen(q_px, angleC, 0).x, ht_screen(q_px, angleM, 1).x, ht_screen(q_px, angleY, 2).x) * q_den;
        q_out = q_rgb; q_white = q_rgb; q_cov = max(q_rgb.r, max(q_rgb.g, q_rgb.b));
    } else if (q_m == 2) {
        float q_k = clamp(ht_screen(q_px, angleK, 3).x * q_den, 0.0, 1.0);
        q_out = mix(q_paper, inkMono.rgb, q_k); q_white = mix(vec3(1.0), inkMono.rgb, q_k); q_cov = q_k;
    } else {
        vec4 q_d = ht_screen(q_px, angleK, 3);
        vec3 q_dc = q_tolin(q_d.yzw);
        q_dc = max(mix(vec3(dot(q_dc, vec3(0.2126, 0.7152, 0.0722))), q_dc, colorBoost * 0.01), 0.0);
        float q_k = clamp(q_d.x * q_den, 0.0, 1.0);
        q_out = mix(q_paper, q_dc, q_k); q_white = q_dc; q_cov = q_k;
    }
    int q_pm = int(paperMode + 0.5);
    vec4 q_res;
    if (q_pm == 0) q_res = vec4(q_out, 1.0);
    else if (q_pm == 1) q_res = vec4(q_out * q_src.a, q_src.a);
    else q_res = vec4((q_m == 1 ? q_white : q_white * q_cov), q_cov);
    return mix(q_res, q_src, mixOrig * 0.01);
}
"""


def halftone():
    g = G()
    sig = "max(dotSize * aurea.layer.x / 1920.0 * prefilter * 0.01, 0.0)"
    t = gauss_hv(g, "htb", "aurea_source", sig, 0.5)
    passes = g.final(HT.replace("htbv", t), [t])
    cm = "colorMode"
    p = [E(cm, "Color Mode", ["CMYK", "RGB", "Mono", "Color Dots"], 0),
         F("dotSize", "Dot Size", 10, 2, 200), E("dotShape", "Dot Shape", ["Round", "Ellipse", "Line", "Square", "Diamond", "Cross"], 0),
         PT("screenCenter", "Screen Center"),
         A("angleC", "Angle C / R", 15), A("angleM", "Angle M / G", 75), A("angleY", "Angle Y / B", 0),
         A("angleK", "Angle K / Mono", 45),
         F("softness", "Dot Softness", 0, 0, 100), F("dotGain", "Dot Gain", 0, -100, 100),
         F("contrast", "Contrast", 0, -100, 100), F("brightness", "Brightness", 0, -100, 100),
         vis(F("blackGen", "Black Generation", 100, 0, 100), cm, 0), F("density", "Ink Density", 100, 0, 150),
         vis(C("inkC", "Cyan Ink", "#00AEEF"), cm, 0), vis(C("inkM", "Magenta Ink", "#EC008C"), cm, 0),
         vis(C("inkY", "Yellow Ink", "#FFF200"), cm, 0), vis(C("inkK", "Black Ink", "#1A1A1A"), cm, 0),
         vis(C("inkMono", "Ink Color", "#141414"), cm, 2), vis(F("colorBoost", "Dot Saturation", 120, 0, 300), cm, 3),
         B("invertMono", "Invert (Dots on Dark)", False), C("paperColor", "Paper Color", "#F6F2E8"),
         F("misregister", "Misregistration", 0, 0, 50), F("roughness", "Dot Roughness", 0, 0, 100),
         F("paperGrain", "Paper Texture", 0, 0, 100), F("prefilter", "Cell Averaging", 35, 0, 100),
         E("paperMode", "Paper", ["Fill Layer", "Keep Source Alpha", "Transparent Paper"], 1),
         F("mixOrig", "Mix with Original", 0, 0, 100)]
    presets = [{"id": "comic", "name": "Comic Print", "set": {"dotSize": 12}},
               {"id": "news", "name": "Newsprint", "set": {"colorMode": 2, "dotSize": 6, "paperColor": "#E6E0D0",
                                                          "roughness": 35, "paperGrain": 40, "dotGain": 15}},
               {"id": "pop", "name": "Pop Art Dots", "set": {"colorMode": 3, "dotSize": 26, "paperColor": "#FFFFFF",
                                                            "invertMono": False}},
               {"id": "neon", "name": "Dots on Black", "set": {"colorMode": 3, "dotSize": 14, "invertMono": True,
                                                              "paperColor": "#000000", "colorBoost": 160}},
               {"id": "engrave", "name": "Line Engraving", "set": {"colorMode": 2, "dotShape": 2, "dotSize": 6, "angleK": 30}},
               {"id": "rgb", "name": "RGB Screen", "set": {"colorMode": 1, "dotSize": 7, "dotShape": 3, "angleC": 0,
                                                          "angleM": 0, "angleY": 0, "misregister": 2.3}},
               {"id": "misprint", "name": "Misprint", "set": {"misregister": 8, "roughness": 40, "paperGrain": 50}}]
    return fx("halftone", "GX Halftone", "Red Giant Universe Halftone", "Stylize",
              "Print screens: CMYK, RGB, mono or colour dots with an area-true tone response (the dot radius comes "
              "from an exact coverage table and neighbouring dots merge like a real screen), six dot shapes, per-ink "
              "angles, black generation, dot gain, misregistration, ragged dots, paper texture and transparent "
              "paper output.", p, passes, presets=presets)


# ======================================================================== Hex Tile
TILE = U2 + r"""
// xy = cell centre (tile units), z = distance to the cell border (tile units), w unused
vec4 tl_cell(vec2 q_p, int q_s) {
    if (q_s == 0) {
        vec2 q_k = vec2(1.0, 1.7320508);
        vec2 q_a = floor(q_p / q_k + 0.5) * q_k;
        vec2 q_b = (floor(q_p / q_k) + 0.5) * q_k;
        vec2 q_c = dot(q_p - q_a, q_p - q_a) < dot(q_p - q_b, q_p - q_b) ? q_a : q_b;
        vec2 q_l = abs(q_p - q_c);
        return vec4(q_c, 0.5 - max(q_l.x, q_l.x * 0.5 + q_l.y * 0.8660254), 0.0);
    }
    if (q_s == 1) { vec2 q_c = floor(q_p) + 0.5; vec2 q_l = abs(q_p - q_c); return vec4(q_c, 0.5 - max(q_l.x, q_l.y), 0.0); }
    if (q_s == 2) {
        float q_a = q_p.x - q_p.y * 0.57735027; float q_b = q_p.y * 1.15470054;
        float q_i = floor(q_a); float q_j = floor(q_b); float q_fa = q_a - q_i; float q_fb = q_b - q_j;
        bool q_upt = q_fa + q_fb > 1.0;
        float q_e = q_upt ? min(min(1.0 - q_fa, 1.0 - q_fb), q_fa + q_fb - 1.0) : min(min(q_fa, q_fb), 1.0 - q_fa - q_fb);
        vec2 q_cs = vec2(q_i, q_j) + (q_upt ? vec2(0.6666667) : vec2(0.3333333));
        return vec4(q_cs.x + q_cs.y * 0.5, q_cs.y * 0.8660254, q_e * 0.8660254, 0.0);
    }
    if (q_s == 3) {
        float q_row = floor(q_p.y); float q_sh = mod(q_row, 2.0);
        float q_cx = floor((q_p.x + q_sh) * 0.5) * 2.0 + 1.0 - q_sh;
        vec2 q_c = vec2(q_cx, q_row + 0.5); vec2 q_l = abs(q_p - q_c);
        return vec4(q_c, min(1.0 - q_l.x, 0.5 - q_l.y), 0.0);
    }
    vec4 q_v = q_cell(vec3(q_p, evolve), jitter * 0.01);
    return vec4(q_p + q_v.zw, 0.5 * (q_v.y - q_v.x), 0.0);
}
vec4 aurea_main(vec2 uv) {
    float q_ts = max(tileSize * u2_k(), 2.0);
    vec2 q_px = gx_px(uv);
    vec2 q_o = aurea_layer_uv(tileCenter) * aurea.layer.xy;
    vec2 q_p = u2_rot(q_px - q_o, -tileRot) / q_ts;
    int q_s = int(tileShape + 0.5);
    vec4 q_c = tl_cell(q_p, q_s);
    float q_e = q_c.z * q_ts;
    float q_eps = 0.5 / q_ts;
    vec2 q_g = vec2(tl_cell(q_p + vec2(q_eps, 0.0), q_s).z - q_c.z, tl_cell(q_p + vec2(0.0, q_eps), q_s).z - q_c.z) / q_eps;
    q_g = u2_rot(q_g, tileRot);
    vec2 q_cpx = u2_rot(q_c.xy * q_ts, tileRot) + q_o;
    vec2 q_cuv = aurea_uv_from_layer(q_cpx / aurea.layer.xy);
    int q_cm = int(colorMode + 0.5);
    vec4 q_col = q_cm == 0 ? texture(tlbv, q_cuv) : (q_cm == 1 ? texture(aurea_source, q_cuv) : texture(aurea_source, uv));
    vec3 q_h = q_hash3(vec3(floor(q_c.xy * 8.0 + 0.5), 11.0));
    q_col.rgb *= max(1.0 + (q_h.x - 0.5) * variation * 0.02, 0.0);
    if (satVar > 0.0) { float q_l = dot(q_col.rgb, vec3(0.2126, 0.7152, 0.0722)); q_col.rgb = max(mix(vec3(q_l), q_col.rgb, 1.0 + (q_h.y - 0.5) * satVar * 0.02), 0.0); }
    // bevel: height rises over bevelW px from the grout edge
    float q_bw = max(bevelW * u2_k(), 1e-3);
    float q_ein = q_e - groutW * u2_k() * 0.5;
    float q_t = clamp(q_ein / q_bw, 0.0, 1.0);
    float q_dh = bevelW > 0.0 ? 6.0 * q_t * (1.0 - q_t) / q_bw * bevelDepth * 0.01 * 4.0 : 0.0;
    vec3 q_n = normalize(vec3(-q_g * q_dh, 1.0));
    float q_el = radians(clamp(lightElev, 1.0, 90.0));
    vec3 q_L = normalize(vec3(cos(lightAngle) * cos(q_el), sin(lightAngle) * cos(q_el), sin(q_el)));
    float q_sh = max(dot(q_n, q_L), 0.0) / max(q_L.z, 1e-3);
    vec3 q_hv = normalize(q_L + vec3(0.0, 0.0, 1.0));
    float q_spec = pow(max(dot(q_n, q_hv), 0.0), 40.0) * highlight * 0.01 * step(1e-4, q_dh);
    vec4 q_tile = vec4(q_col.rgb * q_sh + q_spec * q_col.a, q_col.a);
    float q_aa = 0.7 / max(aurea.layer.z, 1e-3);
    float q_gm = groutW > 0.0 ? smoothstep(-q_aa, q_aa, q_ein) : 1.0;
    vec4 q_gr = vec4(groutColor.rgb, 1.0) * groutOpacity * 0.01;
    vec4 q_out = mix(q_gr, q_tile, q_gm);
    return mix(q_out, texture(aurea_source, uv), mixOrig * 0.01);
}
"""


def hex_tile():
    g = G()
    t = gauss_hv(g, "tlb", "aurea_source", "max(tileSize * aurea.layer.x / 1920.0 * 0.0035 * blurAmt, 0.0)", 0.5)
    passes = g.final(TILE.replace("tlbv", t), [t])
    p = [E("tileShape", "Tile Shape", ["Hexagon", "Square", "Triangle", "Brick", "Voronoi"], 0),
         F("tileSize", "Tile Size", 40, 2, 1000), A("tileRot", "Rotation", 0), PT("tileCenter", "Grid Origin"),
         E("colorMode", "Tile Color", ["Average", "Center Sample", "Original Image"], 0),
         vis(F("blurAmt", "Averaging", 100, 0, 200), "colorMode", 0),
         vis(F("jitter", "Cell Randomness", 100, 0, 100), "tileShape", 4),
         vis(F("evolve", "Evolution", 0, 0, 1000), "tileShape", 4),
         F("groutW", "Grout Width", 2, 0, 100), C("groutColor", "Grout Color", "#101010"),
         F("groutOpacity", "Grout Opacity", 100, 0, 100),
         F("bevelW", "Bevel Width", 8, 0, 200), F("bevelDepth", "Bevel Depth", 60, 0, 300),
         A("lightAngle", "Light Direction", -135), F("lightElev", "Light Elevation", 40, 1, 90),
         F("highlight", "Highlight", 40, 0, 200),
         F("variation", "Brightness Variation", 10, 0, 100), F("satVar", "Saturation Variation", 0, 0, 100),
         F("mixOrig", "Mix with Original", 0, 0, 100)]
    presets = [{"id": "hex", "name": "Hex Mosaic", "set": {}},
               {"id": "glass", "name": "Glass Tiles", "set": {"tileShape": 1, "tileSize": 60, "bevelW": 18, "bevelDepth": 120,
                                                             "highlight": 120, "colorMode": 2, "groutW": 1}},
               {"id": "tri", "name": "Triangle Facets", "set": {"tileShape": 2, "tileSize": 70, "groutW": 0, "bevelW": 0, "variation": 20}},
               {"id": "brick", "name": "Brick Wall", "set": {"tileShape": 3, "tileSize": 28, "groutW": 4, "groutColor": "#B8B0A0",
                                                            "variation": 25}},
               {"id": "cells", "name": "Stained Glass", "set": {"tileShape": 4, "tileSize": 60, "groutW": 5, "groutColor": "#050505",
                                                               "satVar": 40, "bevelW": 6}}]
    return fx("hex-tile", "GX Hex Tile", "Red Giant Universe Hex Tile", "Stylize",
              "Tile mosaic: hexagon, square, triangle, brick or Voronoi cells filled with the averaged (or centre or "
              "original) colour, grout lines, bevel lighting from the analytic distance to the cell border, specular "
              "highlight and per-tile brightness and saturation variation.", p, passes, presets=presets)


# ======================================================================== Kaleidoscope
KAL = U2 + r"""
vec2 kl_v(float q_lab) { return q_lab < 0.5 ? vec2(0.0) : (q_lab < 1.5 ? vec2(1.0, 0.0) : vec2(0.5, 0.8660254)); }
vec2 kl_fold(vec2 q_p, float q_rot) {
    int q_m = int(kMode + 0.5);
    if (q_m == 0) {
        float q_n = max(floor(segments + 0.5), 1.0);
        float q_seg = 6.2831853 / q_n;
        float q_a = mod(atan(q_p.y, q_p.x) - q_rot, q_seg);
        if (mirrorSeg > 0.5) q_a = abs(q_a - 0.5 * q_seg);
        return length(q_p) * vec2(cos(q_a), sin(q_a));
    }
    vec2 q_q = u2_rot(q_p, -q_rot);
    if (q_m == 1) {
        float q_a = q_q.x - q_q.y * 0.57735027; float q_b = q_q.y * 1.15470054;
        float q_i = floor(q_a); float q_j = floor(q_b); float q_fa = q_a - q_i; float q_fb = q_b - q_j;
        if (q_fa + q_fb < 1.0)
            return (1.0 - q_fa - q_fb) * kl_v(mod(q_i - q_j, 3.0)) + q_fa * kl_v(mod(q_i + 1.0 - q_j, 3.0)) + q_fb * kl_v(mod(q_i - q_j - 1.0, 3.0));
        return (1.0 - q_fb) * kl_v(mod(q_i + 1.0 - q_j, 3.0)) + (1.0 - q_fa) * kl_v(mod(q_i - q_j - 1.0, 3.0))
             + (q_fa + q_fb - 1.0) * kl_v(mod(q_i - q_j, 3.0));
    }
    vec2 q_t = 1.0 - abs(mod(q_q + 1.0, 2.0) - 1.0);
    if (q_m == 3 && q_t.y > q_t.x) q_t = q_t.yx;
    return q_t;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(kCenter) * aurea.layer.xy;
    float q_ts = max(tileSize * u2_k(), 1.0);
    float q_rot = kRot + radians(kSpin) * aurea.time.x;
    vec2 q_f = kl_fold((q_px - q_c) / q_ts, q_rot) * q_ts;
    if (int(kMode + 0.5) != 0) q_f -= vec2(0.5) * q_ts;
    vec2 q_sc = aurea_layer_uv(srcCenter) * aurea.layer.xy;
    vec2 q_sp = q_sc + u2_rot(q_f, srcRot + radians(srcSpin) * aurea.time.x) * (100.0 / max(zoom, 1.0));
    int q_em = int(edgeMode + 0.5);
    vec2 q_l = q_sp / aurea.layer.xy;
    vec4 q_s = q_warp(aurea_source, aurea_uv_from_layer(u2_edge(q_l, q_em))) * u2_in(q_l, q_em);
    return mix(q_s, texture(aurea_source, uv), mixOrig * 0.01);
}
"""


def kaleidoscope():
    passes = G().final(KAL)
    p = [E("kMode", "Mirror Type", ["Radial", "Triangle (3 Mirrors)", "Square (4 Mirrors)", "Square Diagonal (8 Mirrors)"], 0),
         vis(I("segments", "Segments", 8, 1, 64), "kMode", 0), vis(B("mirrorSeg", "Mirror Segments", True), "kMode", 0),
         PT("kCenter", "Center"), A("kRot", "Rotation", 0), F("kSpin", "Spin Speed (deg/s)", 0, -720, 720),
         F("tileSize", "Tile Size", 300, 10, 4000),
         PT("srcCenter", "Source Center"), A("srcRot", "Source Rotation", 0), F("srcSpin", "Source Spin (deg/s)", 0, -720, 720),
         F("zoom", "Zoom", 100, 1, 2000),
         E("edgeMode", "Source Edges", ["Transparent", "Clamp", "Mirror", "Repeat"], 2),
         F("mixOrig", "Mix with Original", 0, 0, 100)]
    presets = [{"id": "r6", "name": "Six Mirrors", "set": {"segments": 6}},
               {"id": "r12", "name": "Mandala 12", "set": {"segments": 12, "zoom": 140}},
               {"id": "tri", "name": "Triangle Kaleidoscope", "set": {"kMode": 1, "tileSize": 260}},
               {"id": "sq", "name": "Mirror Tiles", "set": {"kMode": 2, "tileSize": 360}},
               {"id": "spin", "name": "Spinning Mandala", "set": {"segments": 10, "srcSpin": 20}}]
    return fx("kaleidoscope", "GX Kaleidoscope", "Red Giant Universe Kaleidoscope", "Distort",
              "Kaleidoscope: radial segments (mirrored or repeated), an exact three-mirror triangle fold, four- and "
              "eight-mirror square folds, independent fold and source rotation with spin speeds, zoom, source edge "
              "modes and anisotropic sampling.", p, passes, presets=presets)


# ======================================================================== Mirror
MIR = U2 + r"""
vec2 mr_fold(vec2 q_p, vec2 q_n, float q_side) {
    float q_s = dot(q_p, q_n) * q_side;
    int q_m = int(mMode + 0.5);
    if (q_m == 2) {
        float q_w = max(repeatW * u2_k(), 1.0);
        float q_sn = q_w - abs(mod(q_s, 2.0 * q_w) - q_w);
        return q_p - (q_s - q_sn) * q_n * q_side;
    }
    return q_s > 0.0 ? q_p - 2.0 * q_s * q_n * q_side : q_p;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_c = aurea_layer_uv(mCenter) * aurea.layer.xy;
    vec2 q_n = vec2(cos(mAngle), sin(mAngle));
    float q_side = mSide > 0.5 ? -1.0 : 1.0;
    vec2 q_p = gx_px(uv) - q_c - q_n * mOffset * u2_k();
    q_p = mr_fold(q_p, q_n, q_side);
    if (int(mMode + 0.5) == 1) q_p = mr_fold(q_p, vec2(-q_n.y, q_n.x), q_side);
    vec2 q_l = (q_p + q_c + q_n * mOffset * u2_k()) / aurea.layer.xy;
    int q_em = int(edgeMode + 0.5);
    return q_warp(aurea_source, aurea_uv_from_layer(u2_edge(q_l, q_em))) * u2_in(q_l, q_em);
}
"""


def mirror():
    passes = G().final(MIR)
    p = [E("mMode", "Mode", ["Single Line", "Quad (Two Lines)", "Repeating Stripes"], 0),
         PT("mCenter", "Mirror Center"), A("mAngle", "Mirror Angle", 0), F("mOffset", "Line Offset", 0, -4000, 4000),
         E("mSide", "Keep Side", ["Left / Top", "Right / Bottom"], 0),
         vis(F("repeatW", "Stripe Width", 200, 2, 4000), "mMode", 2),
         E("edgeMode", "Source Edges", ["Transparent", "Clamp", "Mirror", "Repeat"], 1)]
    presets = [{"id": "lr", "name": "Left to Right", "set": {}},
               {"id": "tb", "name": "Top to Bottom", "set": {"mAngle": 90}},
               {"id": "quad", "name": "Quad Mirror", "set": {"mMode": 1}},
               {"id": "stripes", "name": "Mirror Stripes", "set": {"mMode": 2, "repeatW": 240}}]
    return fx("mirror", "GX Mirror", "Red Giant Universe Mirror", "Distort",
              "Mirror one side of a line at any angle and offset onto the other, a quad mirror over two perpendicular "
              "lines, or repeating mirrored stripes; anisotropic sampling and source edge modes.", p, passes,
              presets=presets)


# ======================================================================== Lens Distort
LD = U2 + r"""
float ld_P(float q_t, int q_m) {
    if (q_m == 2) return 2.0 * tan(0.5 * q_t);
    if (q_m == 3) return 2.0 * sin(0.5 * q_t);
    if (q_m == 4) return sin(q_t);
    return q_t;
}
float ld_Pinv(float q_v, int q_m) {
    if (q_m == 2) return 2.0 * atan(0.5 * q_v);
    if (q_m == 3) return 2.0 * asin(clamp(0.5 * q_v, -1.0, 1.0));
    if (q_m == 4) return asin(clamp(q_v, -1.0, 1.0));
    return q_v;
}
// output radius -> source radius (1 = half diagonal); > 900 means no source
float ld_map(float q_r) {
    int q_m = int(model + 0.5);
    if (q_m == 0) { float q_r2 = q_r * q_r; return q_r * (1.0 + amount * 0.01 * q_r2 + k2 * 0.01 * q_r2 * q_r2); }
    float q_h = 0.5 * radians(clamp(fov, 1.0, 175.0));
    float q_s;
    if (q_m == 5) {
        float q_t = atan(q_r * tan(q_h));
        q_s = q_t / q_h;
    } else {
        int q_pm = q_m;
        if (q_pm == 4 && q_r * ld_P(q_h, 4) > 1.0) return 1e3;
        float q_t = ld_Pinv(q_r * ld_P(q_h, q_pm), q_pm);
        if (q_t >= 1.5607) return 1e3;
        q_s = tan(q_t) / tan(q_h);
    }
    return mix(q_r, q_s, clamp(amount * 0.01, -1.0, 1.0));
}
float ld_fitf(vec2 q_e) {
    float q_f = 1e-3;
    vec2 q_t[3] = vec2[3](vec2(q_e.x, 0.0), vec2(0.0, q_e.y), q_e);
    for (int q_i = 0; q_i < 3; ++q_i) {
        float q_r = length(q_t[q_i]); float q_rs = ld_map(q_r);
        if (q_rs > 900.0) continue;
        vec2 q_ps = q_t[q_i] / max(q_r, 1e-6) * q_rs;
        q_f = max(q_f, max(abs(q_ps.x) / q_e.x, abs(q_ps.y) / q_e.y));
    }
    return 1.0 / q_f;
}
vec2 ld_src(vec2 q_dir, float q_rs, vec2 q_c, float q_hd, float q_ay) {
    vec2 q_d = q_dir * q_rs; q_d.y *= q_ay;
    return (q_c + q_d * q_hd) / aurea.layer.xy;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(ldCenter) * aurea.layer.xy;
    float q_hd = 0.5 * length(aurea.layer.xy);
    float q_ay = exp(ldAspect * 0.01);
    vec2 q_d = (q_px - q_c) / q_hd; q_d.y /= q_ay;
    float q_r = length(q_d);
    vec2 q_dir = q_r > 1e-7 ? q_d / q_r : vec2(0.0);
    vec2 q_e = 0.5 * aurea.layer.xy / q_hd; q_e.y /= q_ay;
    float q_sc = (autoFit > 0.5 ? ld_fitf(q_e) : 1.0) * 100.0 / max(zoom, 1.0);
    float q_rs = ld_map(q_r);
    float q_ok = q_rs > 900.0 ? 0.0 : 1.0;
    q_rs = min(q_rs, 900.0) * q_sc;
    int q_em = int(edgeMode + 0.5);
    vec4 q_out;
    if (abs(ca) < 0.01) {
        vec2 q_l = ld_src(q_dir, q_rs, q_c, q_hd, q_ay);
        q_out = q_warp(aurea_source, aurea_uv_from_layer(u2_edge(q_l, q_em))) * u2_in(q_l, q_em);
    } else {
        int q_n = int(clamp(caSamples, 3.0, 24.0));
        vec4 q_acc = vec4(0.0); vec3 q_ws = vec3(0.0); float q_wa = 0.0;
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_n) break;
            float q_t = (float(q_i) + 0.5) / float(q_n);
            vec3 q_w = q_spectrum(q_t);
            float q_k = 1.0 + ca * 0.0008 * (q_t - 0.5) * (0.25 + q_r);
            vec2 q_l = ld_src(q_dir, q_rs * q_k, q_c, q_hd, q_ay);
            vec4 q_s = q_bicubic(aurea_source, aurea_uv_from_layer(u2_edge(q_l, q_em))) * u2_in(q_l, q_em);
            q_acc += vec4(q_s.rgb * q_w, q_s.a); q_ws += q_w; q_wa += 1.0;
        }
        q_out = vec4(q_acc.rgb / max(q_ws, vec3(1e-4)), q_acc.a / q_wa);
    }
    float q_vs = max(vigSize * 0.01, 0.01); float q_vf = max(vigSoft * 0.01, 0.01);
    float q_vig = 1.0 - vignette * 0.01 * smoothstep(1.0 - q_vf, 1.0 + q_vf * 0.5, q_r / q_vs);
    return q_out * q_ok * q_vig;
}
"""


def lens_distort():
    passes = G().final(LD)
    p = [E("model", "Lens Model", ["Barrel / Pincushion", "Fisheye (Equidistant)", "Fisheye (Stereographic)",
                                   "Fisheye (Equisolid)", "Fisheye (Orthographic)", "Defish (Equidistant)"], 0),
         F("amount", "Distortion", 30, -100, 100), vis(F("k2", "Secondary Distortion", 0, -100, 100), "model", 0),
         F("fov", "Field of View", 120, 10, 175), PT("ldCenter", "Lens Center"), F("ldAspect", "Lens Aspect", 0, -100, 100),
         F("zoom", "Zoom", 100, 10, 1000), B("autoFit", "Auto Fit", True),
         F("ca", "Chromatic Aberration", 0, -100, 100), I("caSamples", "Aberration Samples", 8, 3, 24),
         F("vignette", "Vignette", 0, 0, 100), F("vigSize", "Vignette Size", 100, 10, 200), F("vigSoft", "Vignette Softness", 50, 1, 100),
         E("edgeMode", "Source Edges", ["Transparent", "Clamp", "Mirror", "Repeat"], 0)]
    presets = [{"id": "barrel", "name": "Barrel", "set": {"amount": 35}},
               {"id": "pin", "name": "Pincushion", "set": {"amount": -25}},
               {"id": "fish", "name": "Fisheye", "set": {"model": 1, "amount": 100, "fov": 150, "autoFit": False, "ca": 20}},
               {"id": "ball", "name": "Crystal Ball", "set": {"model": 2, "amount": 100, "fov": 170, "autoFit": False, "vignette": 80,
                                                             "vigSize": 70, "vigSoft": 8}},
               {"id": "defish", "name": "Defish", "set": {"model": 5, "amount": 100, "fov": 120}},
               {"id": "cheap", "name": "Cheap Lens", "set": {"amount": 20, "ca": 60, "vignette": 45}}]
    return fx("lens-distort", "GX Lens Distort", "Red Giant Universe Fisheye / Lens Distort", "Distort",
              "Lens distortion: polynomial barrel / pincushion with a secondary term, equidistant, stereographic, "
              "equisolid and orthographic fisheye projections and defish, with auto fit, lens aspect, spectral lateral "
              "chromatic aberration (3 to 24 wavelengths) and an optical vignette.", p, passes, presets=presets)


# ======================================================================== Edge Glow
EG_EDGE = U2 + r"""
vec2 eg_l(vec2 q_uv) {
    vec4 q_c = texture(EGB, q_uv);
    return vec2(dot(q_tosrgb(aurea_unpremultiply(q_c).rgb), vec3(0.2126, 0.7152, 0.0722)) * q_c.a, q_c.a);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(EGB);
    vec2 q_tl = eg_l(uv + q_t * vec2(-1.0, -1.0)); vec2 q_tc = eg_l(uv + q_t * vec2(0.0, -1.0)); vec2 q_tr = eg_l(uv + q_t * vec2(1.0, -1.0));
    vec2 q_ml = eg_l(uv + q_t * vec2(-1.0, 0.0)); vec2 q_mr = eg_l(uv + q_t * vec2(1.0, 0.0));
    vec2 q_bl = eg_l(uv + q_t * vec2(-1.0, 1.0)); vec2 q_bc = eg_l(uv + q_t * vec2(0.0, 1.0)); vec2 q_br = eg_l(uv + q_t * vec2(1.0, 1.0));
    vec2 q_gx = (q_tr + 2.0 * q_mr + q_br - q_tl - 2.0 * q_ml - q_bl) * 0.25;
    vec2 q_gy = (q_bl + 2.0 * q_bc + q_br - q_tl - 2.0 * q_tc - q_tr) * 0.25;
    vec2 q_g = vec2(q_gx.x, q_gy.x);
    float q_ga = alphaEdges > 0.5 ? length(vec2(q_gx.y, q_gy.y)) : 0.0;
    if (q_ga > length(q_g)) q_g = vec2(q_gx.y, q_gy.y);
    float q_m = max(length(vec2(q_gx.x, q_gy.x)), q_ga) * sensitivity * 0.01 * 4.0;
    float q_th = threshold * 0.01;
    float q_e = smoothstep(q_th, q_th + 0.08 + q_th * 0.5, q_m);
    int q_cm = int(colorMode + 0.5);
    vec3 q_col;
    vec4 q_src = aurea_unpremultiply(texture(EGB, uv));
    float q_hs = hueShift / 6.2831853 + hueSpeed / 360.0 * aurea.time.x;
    if (q_cm == 0) {
        vec3 q_s = max(q_src.rgb, vec3(1e-4)); q_s /= max(gx_mx(q_s), 1e-4);
        float q_l = dot(q_s, vec3(0.2126, 0.7152, 0.0722));
        q_col = max(mix(vec3(q_l), q_s, saturation * 0.01), 0.0);
    } else if (q_cm == 1) q_col = u2_hue(atan(q_g.y, q_g.x) / 6.2831853 + q_hs, saturation * 0.01);
    else if (q_cm == 2) q_col = mix(color1.rgb, color2.rgb, clamp(eg_l(uv).x, 0.0, 1.0));
    else if (q_cm == 3) q_col = color1.rgb;
    else { vec2 q_l = aurea_layer_uv(uv); q_col = u2_hue(q_l.x * 0.7 + q_l.y * 0.3 + q_hs, saturation * 0.01); }
    return vec4(q_col, 1.0) * q_e;
}
"""
EG_FINAL = U2 + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    int q_bm = int(bgMode + 0.5);
    vec4 q_base = q_bm == 0 ? q_src * (1.0 - bgDim * 0.01) : (q_bm == 1 ? vec4(0.0, 0.0, 0.0, q_src.a) : vec4(0.0));
    vec4 q_core = texture(ege, uv) * coreAmt * 0.01;
    vec4 q_glow = q_up(egc, uv) * glowAmt * 0.01;
    vec4 q_l = q_core + q_glow;
    if (int(blendMode + 0.5) == 1) {
        vec3 q_c = 1.0 - (1.0 - clamp(q_base.rgb, 0.0, 1.0)) * (1.0 - clamp(q_l.rgb, 0.0, 1.0)) + max(q_l.rgb - 1.0, 0.0);
        return vec4(q_c, max(q_base.a, clamp(q_l.a, 0.0, 1.0)));
    }
    return vec4(q_base.rgb + q_l.rgb, max(q_base.a, clamp(q_l.a, 0.0, 1.0)));
}
"""


def edge_glow():
    g = G()
    eb = gauss_hv(g, "egb", "aurea_source", "edgeSoft * aurea.layer.x / 1920.0", 1.0)
    g.add(EG_EDGE.replace("EGB", eb), "ege", 1.0, [eb])
    gl, gin = bloom_stack(g, "egg", "vec4 aurea_main(vec2 uv) { return texture(ege, uv); }", extract_inputs=["ege"])
    g.add(gl + "vec4 aurea_main(vec2 uv) { return egg_bloom(uv, max(glowSize, 1.0) * aurea.layer.x / 1920.0, glowTail * 0.01); }",
          "egc", 0.5, gin)
    passes = g.final(EG_FINAL, ["ege", "egc"])
    cm = "colorMode"
    p = [F("threshold", "Threshold", 12, 0, 100), F("sensitivity", "Sensitivity", 100, 0, 400),
         F("edgeSoft", "Edge Smoothing", 1.5, 0, 20), B("alphaEdges", "Include Alpha Edges", True),
         E(cm, "Edge Color", ["Source Color", "Edge Direction Hue", "Luma Gradient", "Solid Color", "Rainbow"], 0),
         C("color1", "Color 1", "#00E5FF"), vis(C("color2", "Color 2", "#FF2BD6"), cm, 2),
         A("hueShift", "Hue Shift", 0), F("hueSpeed", "Hue Cycle (deg/s)", 0, -720, 720),
         F("saturation", "Saturation", 100, 0, 200),
         F("coreAmt", "Edge Intensity", 120, 0, 1000), F("glowAmt", "Glow Intensity", 150, 0, 2000),
         F("glowSize", "Glow Size", 30, 1, 600), F("glowTail", "Glow Falloff", 50, 0, 100),
         E("bgMode", "Background", ["Dimmed Source", "Black", "Transparent"], 0), vis(F("bgDim", "Dim Source", 75, 0, 100), "bgMode", 0),
         E("blendMode", "Blend", ["Add", "Screen"], 0)]
    presets = [{"id": "fluo", "name": "Fluorescent", "set": {}},
               {"id": "neon", "name": "Neon Lines", "set": {"colorMode": 3, "color1": "#FF2BD6", "bgMode": 1, "glowAmt": 300}},
               {"id": "tron", "name": "Cyan Wireframe", "set": {"colorMode": 3, "color1": "#00E5FF", "bgMode": 1, "threshold": 6}},
               {"id": "rainbow", "name": "Rainbow Edges", "set": {"colorMode": 4, "hueSpeed": 60, "bgDim": 85}},
               {"id": "dir", "name": "Direction Hue", "set": {"colorMode": 1, "bgMode": 1}}]
    return fx("edge-glow", "GX Edge Glow", "Red Giant Universe Fluo / Edge Glow", "Stylize",
              "Glowing edges: smoothed Sobel edges with threshold and sensitivity (optionally from alpha), coloured by "
              "the source, edge direction hue, a luma gradient, a solid colour or a rainbow with hue cycling, plus a "
              "nine-level glow over a dimmed, black or transparent background.", p, passes, presets=presets)


# ======================================================================== Retro Pixel
def _hx(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _ls(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


PALS = [
    ["10291A", "335C33", "7FA640", "C4D98C"],
    ["000000", "555555", "AAAAAA", "FFFFFF"],
    ["000000", "0000FF", "FF0000", "FF00FF", "00FF00", "00FFFF", "FFFF00", "FFFFFF"],
    ["0D0B14", "2B2140", "553A6E", "8E4A7A", "C8607A", "F08F6A", "F7C873", "FCF2D4",
     "2E5E4E", "4A9B5E", "9CD66B", "1F4E8C", "3D8FD1", "8FD3F0", "6B4A33", "A3A3A3"],
    ["2B1D14", "6B4A2F", "B08A5E", "EAD9B5"],
]
_flat, _off = [], []
for _p in PALS:
    _off.append(len(_flat))
    _flat += sorted((_hx(h) for h in _p), key=_ls)
RP_PAL = ("const vec3 RP_P[%d] = vec3[%d](%s);\n" % (len(_flat), len(_flat), ", ".join(
    "vec3(%.4f, %.4f, %.4f)" % c for c in _flat))
    + "const int RP_OFF[%d] = int[%d](%s);\n" % (len(_off), len(_off), ", ".join(str(o) for o in _off))
    + "const int RP_N[%d] = int[%d](%s);\n" % (len(PALS), len(PALS), ", ".join(str(len(p)) for p in PALS)))

RP = U2 + RP_PAL + r"""
vec3 rp_lab(vec3 q_s) {   // sRGB 0..1 -> OKLab
    vec3 q_c = q_tolin(q_s);
    vec3 q_l = vec3(0.4122214708 * q_c.r + 0.5363325363 * q_c.g + 0.0514459929 * q_c.b,
                    0.2119034982 * q_c.r + 0.6806995451 * q_c.g + 0.1073969566 * q_c.b,
                    0.0883024619 * q_c.r + 0.2817188376 * q_c.g + 0.6299787005 * q_c.b);
    q_l = pow(max(q_l, vec3(0.0)), vec3(1.0 / 3.0));
    return vec3(0.2104542553 * q_l.x + 0.7936177850 * q_l.y - 0.0040720468 * q_l.z,
                1.9779984951 * q_l.x - 2.4285922050 * q_l.y + 0.4505937099 * q_l.z,
                0.0259040371 * q_l.x + 0.7827717662 * q_l.y - 0.8086757660 * q_l.z);
}
int rp_n() {
    int q_p = int(palette + 0.5);
    if (q_p == 0) return 0;
    if (q_p == 6) return 2;
    if (q_p == 7) return 4;
    return RP_N[q_p - 1];
}
vec3 rp_col(int q_i) {
    int q_p = int(palette + 0.5);
    if (q_p == 6) return q_tosrgb(q_i == 0 ? colorA.rgb : colorB.rgb);
    if (q_p == 7) return q_tosrgb(q_i == 0 ? colorA.rgb : (q_i == 1 ? colorB.rgb : (q_i == 2 ? colorC.rgb : colorD.rgb)));
    return RP_P[RP_OFF[q_p - 1] + q_i];
}
float rp_bayer(vec2 q_c, int q_n) {
    float q_v = 0.0;
    for (int q_k = 0; q_k < 3; ++q_k) {
        if (q_k >= q_n) break;
        vec2 q_b = mod(floor(q_c / exp2(float(q_k))), 2.0);
        float q_m = q_b.y < 0.5 ? (q_b.x < 0.5 ? 0.0 : 2.0) : (q_b.x < 0.5 ? 3.0 : 1.0);
        q_v += q_m * exp2(2.0 * float(q_n - 1 - q_k));
    }
    return (q_v + 0.5) / exp2(2.0 * float(q_n));
}
float rp_thr(vec2 q_cell) {
    int q_d = int(dither + 0.5);
    if (q_d == 0) return 0.5;
    float q_t;
    if (q_d <= 3) q_t = rp_bayer(q_cell, q_d);
    else if (q_d == 4) q_t = texture(bnTex, (q_cell + 0.5) / 128.0).r;
    else q_t = q_hash3(vec3(q_cell, floor(aurea.time.x * 24.0))).x;
    return mix(0.5, q_t, ditherAmt * 0.01);
}
vec4 aurea_main(vec2 uv) {
    float q_k = u2_k();
    vec2 q_cs = max(vec2(pixelSize * exp(pixelAspect * 0.01), pixelSize * exp(-pixelAspect * 0.01)) * q_k, vec2(1.0));
    vec2 q_px = gx_px(uv);
    vec2 q_org = aurea_layer_uv(gridOrigin) * aurea.layer.xy;
    vec2 q_cell = floor((q_px - q_org) / q_cs);
    vec2 q_f = (q_px - q_org) / q_cs - q_cell;
    vec2 q_cpx = (q_cell + 0.5) * q_cs + q_org;
    vec4 q_s = aurea_unpremultiply(texture(rpbv, aurea_uv_from_layer(q_cpx / aurea.layer.xy)));
    vec3 q_c = clamp(q_tosrgb(q_s.rgb), 0.0, 1.0);
    q_c = clamp((q_c - 0.5) * (1.0 + contrast * 0.01) + 0.5 + brightness * 0.01, 0.0, 1.0);
    float q_lu = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    q_c = clamp(mix(vec3(q_lu), q_c, saturation * 0.01), 0.0, 1.0);
    float q_t = rp_thr(q_cell);
    vec3 q_o;
    int q_n = rp_n();
    if (q_n == 0) {
        float q_lv = exp2(clamp(floor(bits + 0.5), 1.0, 8.0)) - 1.0;
        q_o = floor(q_c * q_lv + q_t) / q_lv;
    } else if (int(mapMode + 0.5) == 1) {
        float q_x = q_lu * float(q_n - 1);
        int q_i = int(clamp(floor(q_x + q_t), 0.0, float(q_n - 1)));
        q_o = rp_col(q_i);
    } else {
        vec3 q_lab = rp_lab(q_c);
        float q_d1 = 1e9; float q_d2 = 1e9; vec3 q_c1 = vec3(0.0); vec3 q_c2 = vec3(0.0); vec3 q_l1 = vec3(0.0); vec3 q_l2 = vec3(0.0);
        for (int q_i = 0; q_i < 16; ++q_i) {
            if (q_i >= q_n) break;
            vec3 q_pc = rp_col(q_i); vec3 q_pl = rp_lab(q_pc);
            float q_d = dot(q_pl - q_lab, q_pl - q_lab);
            if (q_d < q_d1) { q_d2 = q_d1; q_c2 = q_c1; q_l2 = q_l1; q_d1 = q_d; q_c1 = q_pc; q_l1 = q_pl; }
            else if (q_d < q_d2) { q_d2 = q_d; q_c2 = q_pc; q_l2 = q_pl; }
        }
        vec3 q_ax = q_l2 - q_l1;
        float q_fr = clamp(dot(q_lab - q_l1, q_ax) / max(dot(q_ax, q_ax), 1e-6), 0.0, 1.0);
        q_o = q_fr > q_t ? q_c2 : q_c1;
    }
    vec3 q_lin = q_tolin(q_o);
    // pixel look: LCD rounded cells, grid lines, scanlines
    vec2 q_e = abs(q_f - 0.5) * 2.0;
    if (lcdAmt > 0.0) {
        float q_r = 0.35; vec2 q_q = max(q_e - (1.0 - q_r), 0.0) / q_r;
        float q_aa = 1.5 / max(min(q_cs.x, q_cs.y) * aurea.layer.z, 1.0);
        float q_m = 1.0 - smoothstep(0.92 - q_aa, 0.92 + q_aa, max(length(q_q), max(q_e.x, q_e.y) * 0.92));
        q_lin *= mix(1.0, q_m, lcdAmt * 0.01);
    }
    if (gridAmt > 0.0) {
        vec2 q_w = 1.0 / max(q_cs * aurea.layer.z, vec2(1.0));
        float q_g = max(1.0 - smoothstep(0.0, q_w.x * 2.0, min(q_f.x, 1.0 - q_f.x)), 1.0 - smoothstep(0.0, q_w.y * 2.0, min(q_f.y, 1.0 - q_f.y)));
        q_lin *= 1.0 - q_g * gridAmt * 0.01;
    }
    if (scanAmt > 0.0) q_lin *= 1.0 - scanAmt * 0.01 * smoothstep(0.45, 0.75, q_f.y);
    float q_a = alphaCut > 0.0 ? step(alphaCut * 0.01, q_s.a) : q_s.a;
    return mix(vec4(q_lin * q_a, q_a), texture(aurea_source, uv), mixOrig * 0.01);
}
"""


def retro_pixel():
    g = G()
    t = gauss_hv(g, "rpb", "aurea_source", "max(pixelSize * aurea.layer.x / 1920.0 * 0.004 * smoothing, 0.0)", 0.5)
    passes = g.final(RP.replace("rpbv", t), [t])
    pl = "palette"
    p = [F("pixelSize", "Pixel Size", 8, 1, 200), F("pixelAspect", "Pixel Aspect", 0, -100, 100), PT("gridOrigin", "Grid Origin"),
         F("smoothing", "Cell Averaging", 100, 0, 200),
         E(pl, "Palette", ["Bit Depth", "4-Tone Green", "4-Tone Gray", "8 Primaries", "16-Color Retro", "Sepia 4",
                           "Custom 2 Colors", "Custom 4 Colors"], 4),
         vis(F("bits", "Bits per Channel", 3, 1, 8), pl, 0),
         E("mapMode", "Color Mapping", ["Nearest Color", "By Brightness"], 0),
         C("colorA", "Custom Color 1", "#101820"), C("colorB", "Custom Color 2", "#F2AA4C"),
         C("colorC", "Custom Color 3", "#C0504D"), C("colorD", "Custom Color 4", "#F5F0E1"),
         E("dither", "Dither", ["None", "Bayer 2x2", "Bayer 4x4", "Bayer 8x8", "Blue Noise", "Random (Animated)"], 2),
         F("ditherAmt", "Dither Amount", 100, 0, 100),
         F("contrast", "Contrast", 0, -100, 100), F("brightness", "Brightness", 0, -100, 100), F("saturation", "Saturation", 100, 0, 300),
         F("lcdAmt", "LCD Cells", 0, 0, 100), F("gridAmt", "Pixel Grid", 0, 0, 100), F("scanAmt", "Scanlines", 0, 0, 100),
         F("alphaCut", "Alpha Threshold", 50, 0, 100), F("mixOrig", "Mix with Original", 0, 0, 100)]
    presets = [{"id": "16", "name": "16-Color Retro", "set": {}},
               {"id": "hand", "name": "Handheld 4-Tone", "set": {"palette": 1, "pixelSize": 6, "mapMode": 1, "lcdAmt": 40}},
               {"id": "8bit", "name": "8 Primaries Dither", "set": {"palette": 3, "dither": 3, "pixelSize": 5}},
               {"id": "crt", "name": "Low-Res Monitor", "set": {"palette": 0, "bits": 2, "scanAmt": 50, "pixelSize": 4}},
               {"id": "mono", "name": "1-Bit Mono", "set": {"palette": 6, "colorA": "#000000", "colorB": "#FFFFFF", "dither": 3, "pixelSize": 3}},
               {"id": "sepia", "name": "Sepia Pixels", "set": {"palette": 5, "mapMode": 1, "dither": 4}}]
    return fx("retro-pixel", "GX Retro Pixel", "Red Giant Universe Retro / Pixel Art", "Stylize",
              "Pixel art: cell-averaged pixelation with aspect and origin, bit-depth or palette colours (built-in, "
              "custom two- or four-colour), mapping by nearest OKLab colour or by brightness, ordered Bayer 2/4/8, "
              "blue-noise or animated random dithering between the two nearest palette colours, LCD cells, grid, "
              "scanlines and crisp alpha.", p, passes, textures=dict(T_BN), presets=presets)


# ======================================================================== CRT
CRT_GEO = U2 + r"""
// output layer uv -> tube uv (outside 0..1 = bezel)
vec2 cr_geo(vec2 q_l) {
    vec2 q_q = q_l * 2.0 - 1.0;
    float q_c = curvature * 0.01 * 0.25;
    q_q *= 1.0 + q_c * (q_q.yx * q_q.yx) * vec2(1.0, aurea.layer.x / max(aurea.layer.y, 1.0) * 0.6);
    q_q *= 1.0 - overscan * 0.01 * 0.5;
    return q_q * 0.5 + 0.5;
}
float cr_bezel(vec2 q_t) {
    vec2 q_hs = 0.5 * aurea.layer.xy;
    vec2 q_p = (q_t - 0.5) * aurea.layer.xy;
    float q_r = min(cornerRadius * u2_k(), min(q_hs.x, q_hs.y));
    vec2 q_d = abs(q_p) - q_hs + q_r;
    float q_sd = length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0) - q_r;
    float q_aa = 1.0 / max(aurea.layer.z, 1e-3);
    return 1.0 - smoothstep(-q_aa, q_aa, q_sd);
}
"""
CRT_SIG = CRT_GEO + r"""
vec3 cr_row(vec2 q_t, float q_row, float q_lines) {
    float q_y = (q_row + 0.5) / q_lines;
    float q_hx = 1.0 / max(hRes, 16.0);
    vec3 q_acc = vec3(0.0); float q_ws = 0.0;
    for (int q_i = -2; q_i <= 2; ++q_i) {
        float q_o = float(q_i) * 0.5;
        float q_w = exp(-0.5 * q_o * q_o / 0.36);
        float q_x = q_t.x + q_o * q_hx;
        vec3 q_c;
        q_c.r = texture(aurea_source, aurea_uv_from_layer(vec2(q_x + convR * q_hx, q_y))).r;
        q_c.g = texture(aurea_source, aurea_uv_from_layer(vec2(q_x, q_y))).g;
        q_c.b = texture(aurea_source, aurea_uv_from_layer(vec2(q_x + convB * q_hx, q_y))).b;
        q_acc += q_c * q_w; q_ws += q_w;
    }
    return q_acc / q_ws;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_t = cr_geo(aurea_layer_uv(uv));
    float q_lines = max(lineCount, 8.0);
    float q_ys = q_t.y * q_lines - 0.5;
    float q_r0 = floor(q_ys);
    vec3 q_acc = vec3(0.0); vec3 q_flat = vec3(0.0);
    for (int q_i = -1; q_i <= 2; ++q_i) {
        float q_r = q_r0 + float(q_i);
        vec3 q_c = max(cr_row(q_t, q_r, q_lines), 0.0);
        float q_d = q_ys - q_r;
        vec3 q_br = sqrt(clamp(q_c, 0.0, 1.5));
        vec3 q_w = max(mix(vec3(beamMin), vec3(beamMax), q_br) * 0.01, vec3(0.02));
        q_acc += q_c * exp(-0.5 * (q_d * q_d) / (q_w * q_w)) / (q_w * 2.5066283);
        if (q_i == 0) q_flat += q_c * (1.0 - fract(q_ys));
        if (q_i == 1) q_flat += q_c * fract(q_ys);
    }
    vec3 q_c = mix(q_flat, q_acc, scanAmt * 0.01);
    float q_a = texture(aurea_source, aurea_uv_from_layer(clamp(q_t, 0.0, 1.0))).a;
    return vec4(q_c, 1.0) * cr_bezel(q_t) * max(q_a, 0.0);
}
"""
CRT_FINAL = CRT_GEO + r"""
vec3 cr_mask(vec2 q_px) {
    int q_m = int(maskType + 0.5);
    if (q_m == 0) return vec3(1.0);
    float q_p = max(maskPitch * u2_k(), 1.0);
    float q_x = q_px.x / q_p;
    if (q_m == 2) q_x += 0.5 * mod(floor(q_px.y / (q_p * 0.8660254)), 2.0);
    vec3 q_s = pow(0.5 + 0.5 * cos(6.2831853 * (q_x - vec3(0.0, 1.0, 2.0) / 3.0)), vec3(maskSharp * 0.01 * 3.0 + 0.5));
    if (q_m == 2) q_s *= 0.3 + 0.7 * smoothstep(0.0, 0.6, 0.5 + 0.5 * cos(6.2831853 * q_px.y / (q_p * 0.8660254)));
    if (q_m == 3) {
        float q_sh = max(slotH * u2_k(), 2.0);
        float q_col = floor(q_x);
        float q_y = mod(q_px.y + mod(q_col, 2.0) * q_sh * 0.5, q_sh) / q_sh;
        q_s *= smoothstep(0.0, 0.18, q_y) * smoothstep(1.0, 0.82, q_y) * 0.8 + 0.2;
    }
    return mix(vec3(1.0), q_s * maskBoost * 0.01, maskAmt * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv);
    vec2 q_t = cr_geo(q_l);
    vec4 q_s = texture(crs, uv);
    vec3 q_c = q_s.rgb * cr_mask(gx_px(uv));
    q_c += q_up(crgc, uv).rgb * glowAmt * 0.01;
    float q_lu = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    q_c = max(mix(vec3(q_lu), q_c, saturation * 0.01), 0.0);
    q_c *= vec3(1.0 + 0.1 * temperature * 0.01, 1.0, 1.0 - 0.15 * temperature * 0.01);
    float q_fr = floor(aurea.time.x * 30.0);
    q_c *= 1.0 + (q_hash3(vec3(q_fr, 3.0, 7.0)).x - 0.5) * flicker * 0.004;
    float q_roll = fract(q_t.y * 0.5 - aurea.time.x * rollSpeed * 0.1);
    q_c *= 1.0 + rollAmt * 0.01 * 0.12 * smoothstep(0.0, 0.15, q_roll) * smoothstep(0.35, 0.15, q_roll);
    vec2 q_v = q_t * (1.0 - q_t);
    q_c *= mix(1.0, clamp(pow(q_v.x * q_v.y * 16.0, 0.35), 0.0, 1.0), vignette * 0.01);
    q_c += q_noise(vec3(gx_px(uv) * 0.7, q_fr * 3.1)) * noise * 0.0012;
    q_c *= brightness * 0.01;
    float q_bz = cr_bezel(q_t);
    vec3 q_out = mix(bezelColor.rgb, max(q_c, 0.0), q_bz);
    float q_a = mix(1.0, q_s.a, q_bz);
    return vec4(q_out * q_a, q_a);
}
"""


def crt():
    g = G()
    g.add(CRT_SIG, "crs", 1.0)
    gl, gin = bloom_stack(g, "crg", "vec4 aurea_main(vec2 uv) { return texture(crs, uv); }", extract_inputs=["crs"])
    g.add(gl + "vec4 aurea_main(vec2 uv) { return crg_bloom(uv, max(glowSize, 1.0) * aurea.layer.x / 1920.0, 0.5); }",
          "crgc", 0.5, gin)
    passes = g.final(CRT_FINAL, ["crs", "crgc"])
    p = [F("curvature", "Curvature", 25, 0, 100), F("overscan", "Overscan", 0, -20, 50),
         F("cornerRadius", "Corner Radius", 40, 0, 400), C("bezelColor", "Bezel Color", "#050505"),
         F("lineCount", "Scanlines", 270, 60, 1440), F("hRes", "Horizontal Resolution", 720, 100, 3840),
         F("beamMin", "Beam Width (Dark)", 30, 5, 100), F("beamMax", "Beam Width (Bright)", 65, 5, 150),
         F("scanAmt", "Scanline Strength", 100, 0, 100),
         F("convR", "Red Convergence", 0.6, -6, 6), F("convB", "Blue Convergence", -0.6, -6, 6),
         E("maskType", "Phosphor Mask", ["None", "Aperture Grille", "Shadow Mask", "Slot Mask"], 1),
         F("maskPitch", "Mask Pitch", 3, 1, 30), F("maskAmt", "Mask Strength", 60, 0, 100),
         F("maskSharp", "Mask Sharpness", 50, 0, 100), F("maskBoost", "Mask Brightness", 160, 100, 300),
         vis(F("slotH", "Slot Height", 6, 2, 60), "maskType", 3),
         F("glowAmt", "Phosphor Glow", 35, 0, 500), F("glowSize", "Glow Size", 20, 1, 300),
         F("vignette", "Vignette", 35, 0, 100), F("flicker", "Flicker", 10, 0, 100), F("noise", "Noise", 8, 0, 100),
         F("rollAmt", "Roll Bar", 10, 0, 100), F("rollSpeed", "Roll Speed", 0.6, -10, 10),
         F("saturation", "Saturation", 105, 0, 200), F("temperature", "Phosphor Warmth", 0, -100, 100),
         F("brightness", "Brightness", 110, 0, 300)]
    presets = [{"id": "tv", "name": "Consumer TV", "set": {}},
               {"id": "pvm", "name": "Studio Monitor", "set": {"curvature": 10, "lineCount": 480, "hRes": 1280, "maskType": 1,
                                                              "maskPitch": 2, "glowAmt": 20, "flicker": 0, "rollAmt": 0}},
               {"id": "arcade", "name": "Arcade Cabinet", "set": {"lineCount": 240, "beamMin": 20, "beamMax": 80, "maskType": 3,
                                                                  "glowAmt": 60, "curvature": 35}},
               {"id": "flat", "name": "Flat Scanlines", "set": {"curvature": 0, "cornerRadius": 0, "maskType": 0, "vignette": 10}},
               {"id": "old", "name": "Worn Set", "set": {"convR": 2.5, "convB": -2.0, "noise": 40, "flicker": 40, "rollAmt": 40,
                                                        "maskType": 2, "saturation": 80}}]
    return fx("crt", "GX CRT", "Red Giant Universe CRT", "Stylize",
              "Cathode-ray tube: curved screen with overscan and rounded bezel, scanlines whose beam widens with "
              "brightness, limited horizontal resolution, red / blue convergence error, aperture-grille, shadow or "
              "slot phosphor mask, nine-level phosphor glow, vignette, flicker, rolling bar, noise and phosphor "
              "warmth.", p, passes, presets=presets)


# ======================================================================== Day for Night
DN = U2 + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_o = max(q_u.rgb, 0.0);
    vec3 q_c = q_o;
    vec3 q_bl = max(aurea_unpremultiply(q_up(DNB, uv)).rgb, 0.0);
    q_c = mix(q_c, q_bl, softAmt * 0.01 * (1.0 - smoothstep(0.0, 0.25, gx_l(q_c))));
    float q_keep = smoothstep(lightThresh, lightThresh * 1.6 + 0.05, gx_mx(q_o)) * keepLights * 0.01;
    float q_X = dot(q_c, vec3(0.4124, 0.3576, 0.1805)); float q_Y = dot(q_c, vec3(0.2126, 0.7152, 0.0722));
    float q_Z = dot(q_c, vec3(0.0193, 0.1192, 0.9505));
    float q_sc = max(0.36169 * q_Z + 1.18214 * q_Y - 0.27984 * q_X, 0.0) * 0.82;
    vec3 q_moon = moonColor.rgb / max(gx_l(moonColor.rgb), 1e-3);
    vec3 q_n = mix(vec3(q_Y), q_c, saturation * 0.01);
    q_n = mix(q_n, vec3(q_sc), purkinje * 0.01);
    q_n *= mix(vec3(1.0), q_moon, tintAmt * 0.01);
    q_n *= exp2(exposure);
    vec3 q_lg = gx_log(max(q_n, 0.0));
    q_n = gx_lin((q_lg - GX_PIV) * contrast * 0.01 + GX_PIV - 0.03 * (contrast * 0.01 - 1.0));
    vec2 q_l = aurea_layer_uv(uv);
    float q_sky = 1.0 - smoothstep(skyHeight * 0.01 - skySoft * 0.005, skyHeight * 0.01 + skySoft * 0.005, q_l.y);
    q_n *= 1.0 - skyDark * 0.01 * q_sky;
    vec2 q_v = q_l * (1.0 - q_l);
    q_n *= mix(1.0, clamp(pow(q_v.x * q_v.y * 16.0, 0.4), 0.0, 1.0), vignette * 0.01);
    q_n += q_moon * blackLift * 0.0004;
    q_n = mix(q_n, q_o * lightGain * 0.01 * exp2(exposure * 0.25), q_keep);
    float q_fr = floor(aurea.time.x * 24.0);
    q_n += q_noise(vec3(gx_px(uv) * 0.8, q_fr * 1.7)) * noise * 0.0006 * (1.0 - smoothstep(0.0, 0.2, gx_l(q_n))) * q_moon;
    return vec4(max(q_n, 0.0) * q_s.a, q_s.a);
}
"""


def day_for_night():
    g = G()
    t = gauss_hv(g, "dnb", "aurea_source", "nightSoft * aurea.layer.x / 1920.0", 0.5)
    passes = g.final(DN.replace("DNB", t), [t])
    p = [F("exposure", "Exposure (stops)", -1.8, -6, 2), F("saturation", "Saturation", 35, 0, 200),
         F("purkinje", "Night Vision (Purkinje)", 60, 0, 100), C("moonColor", "Moonlight Color", "#6E8FD8"),
         F("tintAmt", "Tint Amount", 75, 0, 100), F("contrast", "Contrast", 110, 30, 250),
         F("blackLift", "Black Lift", 5, 0, 100),
         F("keepLights", "Keep Practical Lights", 70, 0, 100), F("lightThresh", "Light Threshold", 0.9, 0, 10),
         F("lightGain", "Light Gain", 100, 0, 400),
         F("skyDark", "Sky Darkening", 40, 0, 100), F("skyHeight", "Sky Height", 35, 0, 100), F("skySoft", "Sky Softness", 25, 1, 100),
         F("softAmt", "Shadow Softness", 40, 0, 100), F("nightSoft", "Softness Radius", 3, 0, 40),
         F("vignette", "Vignette", 35, 0, 100), F("noise", "Sensor Noise", 10, 0, 100)]
    presets = [{"id": "moon", "name": "Moonlight", "set": {}},
               {"id": "deep", "name": "Deep Night", "set": {"exposure": -3, "saturation": 15, "vignette": 60}},
               {"id": "dusk", "name": "Blue Hour", "set": {"exposure": -1, "saturation": 70, "purkinje": 25, "moonColor": "#7A86C8"}},
               {"id": "green", "name": "Night Scope", "set": {"moonColor": "#5CFF7A", "saturation": 0, "purkinje": 100,
                                                             "noise": 50, "vignette": 70}}]
    return fx("day-for-night", "GX Day for Night", "Red Giant Universe Day for Night", "Color",
              "Day for night: exposure in stops, scotopic (rod vision) luminance with a Purkinje shift, moonlight "
              "tint, log contrast, practical lights preserved above a threshold, sky darkening gradient, softness "
              "in the shadows, lifted blacks, vignette and shadow sensor noise.", p, passes, presets=presets)


# ======================================================================== Star Field
SF = U2 + r"""
vec3 sf_temp(float q_t) {
    vec3 q_w = mix(vec3(1.0, 0.55, 0.28), vec3(1.0, 0.95, 0.88), smoothstep(0.0, 0.5, q_t));
    q_w = mix(q_w, vec3(0.62, 0.75, 1.0), smoothstep(0.5, 1.0, q_t));
    return q_w / max(dot(q_w, vec3(0.2126, 0.7152, 0.0722)), 1e-3);
}
float sf_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 q_ab = q_b - q_a; float q_h = clamp(dot(q_p - q_a, q_ab) / max(dot(q_ab, q_ab), 1e-8), 0.0, 1.0);
    return length(q_p - q_a - q_ab * q_h);
}
vec4 aurea_main(vec2 uv) {
    float q_k = u2_k();
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(sfCenter) * aurea.layer.xy;
    float q_hh = aurea.layer.y * 0.5;
    vec2 q_p = (q_px - q_c) / q_hh;
    int q_mode = int(sfMode + 0.5);
    int q_n = int(clamp(layerCount, 1.0, 32.0));
    float q_t = aurea.time.x * speed * 0.01;
    float q_cpu = max(cellScale, 1.0);
    float q_zn = clamp(zNear * 0.01, 0.01, 0.9);
    vec2 q_dd = vec2(cos(driftAngle), sin(driftAngle));
    vec3 q_acc = vec3(0.0);
    for (int q_i = 0; q_i < 32; ++q_i) {
        if (q_i >= q_n) break;
        float q_fi = float(q_i);
        float q_ph = q_fi / float(q_n) - (q_mode == 0 ? q_t : 0.0);
        float q_cyc = floor(q_ph);
        float q_z = q_ph - q_cyc;
        float q_zz = mix(q_zn, 1.0, q_z);
        float q_fade = q_mode == 0 ? smoothstep(0.0, 0.12, q_z) * (1.0 - smoothstep(0.85, 1.0, q_z)) : 1.0;
        vec2 q_off = q_mode == 1 ? q_dd * q_t * 4.0 / q_zz : vec2(0.0);
        vec2 q_w = (q_p * q_zz - q_off * q_zz) * q_cpu;
        vec2 q_cl = floor(q_w);
        float q_lseed = q_fi * 37.0 + q_cyc * 101.0 + seed * 7.0;
        for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
            vec2 q_cc = q_cl + vec2(float(q_x), float(q_y));
            vec3 q_h = q_hash3(vec3(q_cc, q_lseed));
            if (q_h.z > density * 0.01) continue;
            vec3 q_h2 = q_hash3(vec3(q_cc + 711.0, q_lseed + 3.0));
            vec2 q_sw = (q_cc + 0.15 + 0.7 * q_h.xy) / q_cpu;
            vec2 q_sp = (q_sw / q_zz + q_off) * q_hh + q_c;
            float q_sz = starSize * q_k * mix(1.0, 0.3 + 1.4 * q_h2.x, sizeRange * 0.01) * pow(q_zn / q_zz, 0.6) * 1.5;
            float q_d;
            if (q_mode == 0 && streak > 0.0) {
                float q_z2 = min(q_zz + streak * 0.004 * abs(speed) * 0.1, 1.5);
                vec2 q_pp = (q_sw / q_z2) * q_hh + q_c;
                q_d = sf_seg(q_px, q_sp, q_pp);
            } else q_d = length(q_px - q_sp);
            float q_sg = max(q_sz, 0.35 / max(aurea.layer.z, 1e-3));
            float q_core = exp(-0.5 * q_d * q_d / (q_sg * q_sg));
            float q_halo = 0.06 / (1.0 + q_d * q_d / (q_sg * q_sg * 9.0));
            float q_tw = 1.0 + twinkle * 0.01 * sin(aurea.time.x * twinkleRate * (2.0 + 3.0 * q_h2.y) + q_h2.z * 6.2831853);
            vec3 q_col = mix(vec3(1.0), sf_temp(q_h2.y), colorVar * 0.01) * starTint.rgb;
            q_acc += q_col * (q_core + q_halo) * q_tw * q_fade * brightness * 0.01 * (0.4 + q_h2.z);
        }
    }
    if (nebulaAmt > 0.0) {
        vec2 q_np = q_px / max(nebulaScale * q_k, 1.0);
        float q_nb = q_fbm01(vec3(q_np, aurea.time.x * 0.02), 6);
        float q_nm = q_fbm01(vec3(q_np * 1.7 + 13.0, 3.0), 5);
        q_acc += mix(nebulaColor1.rgb, nebulaColor2.rgb, q_nm) * pow(q_nb, 2.5) * nebulaAmt * 0.01;
    }
    float q_a = clamp(max(q_acc.r, max(q_acc.g, q_acc.b)), 0.0, 1.0);
    return vec4(q_acc, q_a);
}
"""
SF_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_st = texture(sfs, uv) + q_up(sfgc, uv) * glowAmt * 0.01;
    vec4 q_src = texture(aurea_source, uv);
    int q_m = int(composite + 0.5);
    if (q_m == 1) return vec4(q_src.rgb + q_st.rgb, max(q_src.a, clamp(q_st.a, 0.0, 1.0)));
    if (q_m == 2) return q_st;
    if (q_m == 3) return vec4(q_st.rgb, 1.0);
    return q_st + q_src * (1.0 - clamp(q_st.a, 0.0, 1.0));
}
"""


def star_field():
    g = G()
    g.add(SF, "sfs", 1.0)
    gl, gin = bloom_stack(g, "sfg", "vec4 aurea_main(vec2 uv) { return texture(sfs, uv); }", extract_inputs=["sfs"])
    g.add(gl + "vec4 aurea_main(vec2 uv) { return sfg_bloom(uv, max(glowSize, 1.0) * aurea.layer.x / 1920.0, 0.6); }",
          "sfgc", 0.5, gin)
    passes = g.final(SF_FINAL, ["sfs", "sfgc"])
    md = "sfMode"
    p = [E(md, "Motion", ["Fly Through", "Drift (Parallax)", "Static"], 0), PT("sfCenter", "Center"),
         F("speed", "Speed", 20, -300, 300), vis(A("driftAngle", "Drift Direction", 0), md, 1),
         I("layerCount", "Depth Layers", 16, 1, 32), F("density", "Density", 35, 0, 100), F("cellScale", "Star Spacing", 10, 1, 100),
         F("starSize", "Star Size", 1.4, 0.2, 30), F("sizeRange", "Size Variation", 60, 0, 100),
         F("brightness", "Brightness", 250, 0, 4000), vis(F("streak", "Motion Streaks", 0, 0, 100), md, 0),
         F("zNear", "Near Clip", 6, 1, 90), F("colorVar", "Color Temperature Variation", 50, 0, 100),
         C("starTint", "Tint", "#FFFFFF"), F("twinkle", "Twinkle", 25, 0, 100), F("twinkleRate", "Twinkle Rate", 3, 0, 30),
         F("glowAmt", "Glow", 60, 0, 1000), F("glowSize", "Glow Size", 8, 1, 200),
         F("nebulaAmt", "Nebula", 0, 0, 200), C("nebulaColor1", "Nebula Color 1", "#3A1C71"), C("nebulaColor2", "Nebula Color 2", "#1C6B8C"),
         F("nebulaScale", "Nebula Scale", 500, 10, 4000), F("seed", "Random Seed", 0, 0, 1000),
         E("composite", "Composite", ["Over Source", "Add to Source", "Stars Only", "Black Background"], 0)]
    presets = [{"id": "space", "name": "Deep Space", "set": {"composite": 3, "nebulaAmt": 40}},
               {"id": "warp", "name": "Warp Speed", "set": {"speed": 120, "streak": 80, "composite": 3, "brightness": 400}},
               {"id": "drift", "name": "Parallax Drift", "set": {"sfMode": 1, "speed": 10}},
               {"id": "sky", "name": "Night Sky", "set": {"sfMode": 2, "density": 60, "cellScale": 25, "starSize": 0.9, "twinkle": 50}}]
    return fx("star-field", "GX Star Field", "Red Giant Universe Star Field", "Generate",
              "Star field generator: fly-through, parallax drift or static star layers (up to 32 depth layers), "
              "motion streaks drawn as exact line segments, size and colour-temperature variation, twinkle, glow, "
              "nebula clouds and four composite modes.", p, passes, presets=presets)


# ======================================================================== Grid
GRID = U2 + r"""
float gr_F(float q_x, float q_w) { return floor(q_x) * q_w + min(fract(q_x), q_w); }
float gr_line(float q_u, float q_w, float q_du) {
    float q_d = max(q_du, 1e-4);
    float q_x = q_u + 0.5 * q_w;
    return clamp((gr_F(q_x + 0.5 * q_d, q_w) - gr_F(q_x - 0.5 * q_d, q_w)) / q_d, 0.0, 1.0);
}
vec2 gr_cov(vec2 q_g, vec2 q_w) {
    vec2 q_du = fwidth(q_g);
    return vec2(gr_line(q_g.x, q_w.x, q_du.x), gr_line(q_g.y, q_w.y, q_du.y));
}
vec4 aurea_main(vec2 uv) {
    float q_k = u2_k();
    vec2 q_px = gx_px(uv);
    vec2 q_c = aurea_layer_uv(gridCenter) * aurea.layer.xy;
    int q_m = int(gridMode + 0.5);
    vec2 q_cell = max(vec2(cellW, cellH) * q_k, vec2(1.0));
    vec2 q_g; vec2 q_w; float q_fade = 1.0; float q_hz = 0.0;
    vec2 q_mv = vec2(cos(moveAngle), sin(moveAngle)) * speed * aurea.time.x * q_k;
    if (q_m == 0) {
        vec2 q_p = u2_rot(q_px - q_c, -gridRot) + q_mv;
        q_g = q_p / q_cell;
        q_w = lineW * q_k / q_cell;
    } else {
        float q_hy = horizonY * 0.01 * aurea.layer.y;
        float q_dy = (q_px.y - q_hy) / aurea.layer.y;
        if (q_m == 2) q_dy = abs(q_dy);
        float q_f = max(fov * 0.01, 0.05);
        float q_valid = step(1e-4, q_dy);
        float q_z = camHeight * 0.01 / max(q_dy, 1e-4) * q_f;
        float q_x = (q_px.x - q_c.x) / aurea.layer.y * q_z / q_f;
        vec2 q_p = u2_rot(vec2(q_x, q_z), -gridRot) * aurea.layer.y + vec2(0.0, speed * aurea.time.x * q_k);
        q_g = q_p / q_cell;
        q_w = lineW * q_k / q_cell;
        q_fade = q_valid * exp(-q_z * fog * 0.01 * 0.5);
        q_hz = exp(-abs(q_dy) * 60.0 / max(horizonSize, 1.0)) * horizonGlow * 0.01;
    }
    vec2 q_cv = gr_cov(q_g, clamp(q_w, 0.0, 1.0));
    float q_maj = int(lineStyle + 0.5) == 0 ? 1.0 - (1.0 - q_cv.x) * (1.0 - q_cv.y) : q_cv.x * q_cv.y;
    float q_sub = max(floor(subdiv + 0.5), 1.0);
    float q_min = 0.0;
    if (q_sub > 1.0 && minorOp > 0.0) {
        vec2 q_cm = gr_cov(q_g * q_sub, clamp(minorW * q_k / q_cell * q_sub, 0.0, 1.0));
        q_min = int(lineStyle + 0.5) == 0 ? 1.0 - (1.0 - q_cm.x) * (1.0 - q_cm.y) : q_cm.x * q_cm.y;
    }
    vec3 q_col = lineColor.rgb * q_maj * intensity * 0.01 + minorColor.rgb * q_min * (1.0 - q_maj) * minorOp * 0.01 * intensity * 0.01;
    float q_a = clamp(q_maj + q_min * (1.0 - q_maj) * minorOp * 0.01, 0.0, 1.0);
    q_col *= q_fade; q_a *= q_fade;
    q_col += horizonColor.rgb * q_hz; q_a = clamp(q_a + q_hz, 0.0, 1.0);
    return vec4(q_col, q_a);
}
"""
GRID_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_g = texture(grs, uv) + q_up(grgc, uv) * glowAmt * 0.01;
    int q_b = int(bgMode + 0.5);
    vec4 q_bg = q_b == 0 ? vec4(0.0) : (q_b == 1 ? vec4(bgColor.rgb, 1.0) : texture(aurea_source, uv));
    return vec4(q_g.rgb + q_bg.rgb * (1.0 - clamp(q_g.a, 0.0, 1.0)), clamp(q_g.a, 0.0, 1.0) + q_bg.a * (1.0 - clamp(q_g.a, 0.0, 1.0)));
}
"""


def grid():
    g = G()
    g.add(GRID, "grs", 1.0)
    gl, gin = bloom_stack(g, "grg", "vec4 aurea_main(vec2 uv) { return texture(grs, uv); }", extract_inputs=["grs"])
    g.add(gl + "vec4 aurea_main(vec2 uv) { return grg_bloom(uv, max(glowSize, 1.0) * aurea.layer.x / 1920.0, 0.5); }",
          "grgc", 0.5, gin)
    passes = g.final(GRID_FINAL, ["grs", "grgc"])
    gm = "gridMode"
    persp = [F("horizonY", "Horizon Height (Perspective)", 45, -50, 150), F("camHeight", "Camera Height (Perspective)", 40, 1, 1000),
             F("fov", "Perspective Strength", 100, 5, 400), F("fog", "Distance Fade", 30, 0, 400),
             F("horizonGlow", "Horizon Glow", 60, 0, 1000), F("horizonSize", "Horizon Glow Size", 30, 1, 400),
             C("horizonColor", "Horizon Color", "#FF5AC8")]
    p = [E(gm, "Grid Type", ["Flat", "Perspective Floor", "Floor and Ceiling"], 0),
         E("lineStyle", "Style", ["Lines", "Points"], 0), PT("gridCenter", "Center"),
         F("cellW", "Cell Width", 80, 2, 4000), F("cellH", "Cell Height", 80, 2, 4000), A("gridRot", "Rotation", 0),
         F("lineW", "Line Width", 2, 0.1, 200), I("subdiv", "Subdivisions", 4, 1, 20), F("minorW", "Minor Line Width", 1, 0.1, 100),
         F("minorOp", "Minor Opacity", 35, 0, 100),
         C("lineColor", "Line Color", "#FF2BD6"), C("minorColor", "Minor Color", "#7A3CFF"), F("intensity", "Intensity", 150, 0, 2000),
         F("speed", "Scroll Speed", 0, -4000, 4000), A("moveAngle", "Scroll Direction", 90)] + persp + [
         F("glowAmt", "Glow", 80, 0, 1000), F("glowSize", "Glow Size", 20, 1, 400),
         E("bgMode", "Background", ["Transparent", "Color", "Source"], 2), vis(C("bgColor", "Background Color", "#0A0418"), "bgMode", 1)]
    presets = [{"id": "retro", "name": "Retro Floor", "set": {"gridMode": 1, "bgMode": 1, "speed": 300, "cellW": 120, "cellH": 120}},
               {"id": "tunnel", "name": "Floor and Ceiling", "set": {"gridMode": 2, "bgMode": 1, "speed": 400, "horizonY": 50}},
               {"id": "blue", "name": "Blueprint", "set": {"lineColor": "#9CD7FF", "minorColor": "#6FA8D8", "bgMode": 1,
                                                          "bgColor": "#0B2A55", "glowAmt": 0, "intensity": 100}},
               {"id": "dots", "name": "Dot Matrix", "set": {"lineStyle": 1, "lineW": 6, "subdiv": 1, "cellW": 30, "cellH": 30}}]
    return fx("grid", "GX Grid", "Red Giant Universe Grid", "Generate",
              "Grid generator: flat, perspective floor or floor-and-ceiling grids with analytically box-filtered "
              "major and minor lines or points (no moire at any distance), scrolling, distance fade, horizon glow and "
              "a nine-level bloom over a transparent, coloured or source background.", p, passes, presets=presets)


# ======================================================================== Bilateral Blur
def _bil_pass(it, src):
    return U2 + f"""
vec3 bl_v(vec4 q_c) {{
    vec3 q_u = sqrt(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 4.0));
    return int(blMode + 0.5) == 1 ? vec3(dot(q_u, vec3(0.2126, 0.7152, 0.0722))) : q_u;
}}
vec4 aurea_main(vec2 uv) {{
    vec4 q_c0 = texture({src}, uv);
    float q_n = clamp(floor(iterations + 0.5), 1.0, 4.0);
    if ({it}.0 >= q_n) return q_c0;
    float q_rad = blRadius * u2_k() / exp2(q_n - 1.0 - {it}.0);
    if (q_rad * aurea.layer.z < 0.3) return q_c0;
    vec3 q_v0 = bl_v(q_c0);
    vec2 q_st = aurea_px_to_uv(vec2(q_rad * 0.25));
    float q_tl = max(tolerance * 0.01, 0.005);
    float q_ir = 0.5 / (q_tl * q_tl);
    float q_ja = q_jit0() * 6.2831853 * {0.0 if it else 1.0};
    vec2 q_r = vec2(cos(q_ja), sin(q_ja));
    vec4 q_acc = q_c0; float q_ws = 1.0;
    for (int q_y = -4; q_y <= 4; ++q_y) for (int q_x = -4; q_x <= 4; ++q_x) {{
        float q_d2 = float(q_x * q_x + q_y * q_y) / 16.0;
        if (q_d2 > 1.05 || (q_x == 0 && q_y == 0)) continue;
        vec2 q_o = vec2(float(q_x), float(q_y));
        q_o = vec2(q_r.x * q_o.x - q_r.y * q_o.y, q_r.y * q_o.x + q_r.x * q_o.y);
        vec4 q_c = texture({src}, uv + q_o * q_st);
        vec3 q_dv = bl_v(q_c) - q_v0;
        float q_w = exp(-q_d2 * 2.0 - dot(q_dv, q_dv) * q_ir);
        q_acc += q_c * q_w; q_ws += q_w;
    }}
    return q_acc / q_ws;
}}"""


def bilateral_blur():
    g = G()
    src = "aurea_source"
    for it in range(4):
        g.add(_bil_pass(it, src), f"bl{it}", 1.0, [] if src == "aurea_source" else [src])
        src = f"bl{it}"
    passes = g.final("vec4 aurea_main(vec2 uv) { return mix(texture(bl3, uv), texture(aurea_source, uv), 1.0 - blMix * 0.01); }", ["bl3"])
    p = [F("blRadius", "Radius", 20, 0, 200), F("tolerance", "Threshold", 15, 0, 100), I("iterations", "Iterations", 2, 1, 4),
         E("blMode", "Compare", ["Color", "Luma"], 0), F("blMix", "Mix", 100, 0, 100)]
    presets = [{"id": "skin", "name": "Skin Smoothing", "set": {"blRadius": 10, "tolerance": 8, "iterations": 3, "blMix": 70}},
               {"id": "paint", "name": "Flat Paint", "set": {"blRadius": 40, "tolerance": 15, "iterations": 4}},
               {"id": "denoise", "name": "Edge-Aware Denoise", "set": {"blRadius": 4, "tolerance": 6, "iterations": 2}}]
    return fx("bilateral-blur", "GX Bilateral Blur", "Red Giant Universe Bilateral Blur", "Blur",
              "Edge-preserving blur: a-trous bilateral filtering in one to four iterations of increasing spacing "
              "(rotated jittered taps on the first), comparing colour or luma in a perceptual space, with mix.",
              p, passes, presets=presets)


# ======================================================================== Camera Blur
CB_X = U2 + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = 0.5 / (aurea.region.zw * aurea.layer.z);
    vec4 q_c = 0.25 * (texture(aurea_source, uv + q_t * vec2(-1.0, -1.0)) + texture(aurea_source, uv + q_t * vec2(1.0, -1.0))
                     + texture(aurea_source, uv + q_t * vec2(-1.0, 1.0)) + texture(aurea_source, uv + q_t * vec2(1.0, 1.0)));
    vec4 q_u = aurea_unpremultiply(q_c);
    float q_l = gx_mx(q_u.rgb);
    float q_th = hlThresh * 0.01;
    float q_w = smoothstep(q_th, q_th + 0.25, q_l);
    vec3 q_s = mix(vec3(gx_l(q_u.rgb)), q_u.rgb, hlSat * 0.01);
    vec3 q_b = q_u.rgb + q_s * q_w * hlGain * 0.01 * 4.0;
    return vec4(q_b * q_u.a, q_u.a);
}
"""


def camera_blur():
    g = G()
    g.add(CB_X, "cbx", 0.5)
    rad = "blurAmt * aurea.layer.x / 1920.0"
    hx, hin = hex_bokeh(g, "cbh", "cbx", rad, "irisRot", "irisShape > 0.5", "exp(irisAspect * 0.01)", 0.5)
    final = U2 + hx + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    if (blurAmt * u2_k() * aurea.layer.z < 0.75) return q_src;
    bool q_r = irisShape > 0.5;
    vec4 q_b = cbh_hex(uv, q_r);
    if (fringe > 0.0) {
        vec2 q_c = aurea_uv_from_layer(vec2(0.5));
        vec2 q_d = (uv - q_c) * fringe * 0.0004;
        q_b.r = cbh_hex(uv - q_d, q_r).r; q_b.b = cbh_hex(uv + q_d, q_r).b;
    }
    return mix(q_src, q_b, blurMix * 0.01);
}
"""
    passes = g.final(final, hin)
    p = [F("blurAmt", "Blur Radius", 25, 0, 500), E("irisShape", "Iris", ["Hexagon", "Round"], 1), A("irisRot", "Iris Rotation", 0),
         F("irisAspect", "Anamorphic Ratio", 0, -100, 100),
         F("hlThresh", "Highlight Threshold", 80, 0, 300), F("hlGain", "Highlight Boost", 60, 0, 1000), F("hlSat", "Highlight Saturation", 100, 0, 200),
         F("fringe", "Chromatic Fringe", 0, 0, 100), F("blurMix", "Mix", 100, 0, 100)]
    presets = [{"id": "soft", "name": "Soft Focus", "set": {"blurAmt": 8, "blurMix": 60}},
               {"id": "bokeh", "name": "Bright Bokeh", "set": {"blurAmt": 45, "hlGain": 250, "hlThresh": 60}},
               {"id": "hex", "name": "Hexagonal Iris", "set": {"irisShape": 0, "blurAmt": 40, "hlGain": 200}},
               {"id": "ana", "name": "Anamorphic", "set": {"irisAspect": -60, "blurAmt": 40, "hlGain": 200}}]
    return fx("camera-blur", "GX Camera Blur", "Red Giant Universe Camera Blur", "Blur",
              "Lens blur with true bokeh: uniform hexagonal or round iris built from rhombus sums of one-sided line "
              "blurs (256 effective taps per line), highlight boost with threshold and saturation, iris rotation, "
              "anamorphic ratio and chromatic fringing.", p, passes, presets=presets)


# ======================================================================== Directional Blur
def directional_blur():
    g = G()
    out = dir_chain(g, "db", "aurea_source", "vec2(cos(dbAngle), sin(dbAngle))", "dbLength * aurea.layer.x / 1920.0",
                    "dbShape > 0.5", 1.0, True)
    final = U2 + f"""
vec4 aurea_main(vec2 uv) {{
    float q_m = dbMode > 1.5 ? -0.5 : (dbMode > 0.5 ? 0.5 : 0.0);
    vec2 q_sh = aurea_px_to_uv(vec2(cos(dbAngle), sin(dbAngle)) * dbLength * u2_k() * q_m);
    return mix(texture(aurea_source, uv), texture({out}, uv - q_sh), dbMix * 0.01);
}}"""
    passes = g.final(final, [out])
    p = [F("dbLength", "Blur Length", 60, 0, 4000), A("dbAngle", "Direction", 0),
         E("dbShape", "Profile", ["Box", "Gaussian"], 0), E("dbMode", "Placement", ["Centered", "Trailing", "Leading"], 0),
         F("dbMix", "Mix", 100, 0, 100)]
    presets = [{"id": "h", "name": "Horizontal Motion", "set": {"dbLength": 120}},
               {"id": "v", "name": "Vertical Smear", "set": {"dbAngle": 90, "dbLength": 200, "dbShape": 1}},
               {"id": "trail", "name": "Speed Trail", "set": {"dbLength": 300, "dbMode": 1}}]
    return fx("directional-blur", "GX Directional Blur", "Red Giant Universe Directional Blur", "Blur",
              "Directional blur of any length in four log passes of eight taps (4096 effective samples, no gaps), "
              "box or gaussian profile, centred, trailing or leading placement and mix.", p, passes, presets=presets)


# ======================================================================== Radial Blur
def radial_blur():
    g = G()
    amt = "clamp(rbAmount * 0.01, 0.0, 0.985)"
    zi = radial_chain(g, "rbi", "aurea_source", "rbCenter", amt, "zoom", 1.0, active="rbType < 0.5", taps=16, centered=True)
    zo = radial_chain(g, "rbo", "aurea_source", "rbCenter", amt, "zoom", 1.0, active="rbType > 0.5 && rbType < 1.5", taps=16,
                      outward=True)
    sp = radial_chain(g, "rbs", "aurea_source", "rbCenter", "radians(rbAmount * 3.6)", "spin", 1.0, active="rbType > 1.5", taps=16)
    final = f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_b = rbType < 0.5 ? texture({zi}, uv) : (rbType < 1.5 ? texture({zo}, uv) : texture({sp}, uv));
    return mix(texture(aurea_source, uv), q_b, rbMix * 0.01);
}}"""
    passes = g.final(final, [zi, zo, sp])
    p = [E("rbType", "Type", ["Zoom (Centered)", "Zoom Out", "Spin"], 0), PT("rbCenter", "Center"),
         F("rbAmount", "Amount", 20, 0, 100), F("rbMix", "Mix", 100, 0, 100)]
    presets = [{"id": "zoom", "name": "Zoom Blur", "set": {"rbAmount": 25}},
               {"id": "spin", "name": "Spin Blur", "set": {"rbType": 2, "rbAmount": 8}},
               {"id": "burst", "name": "Zoom Burst", "set": {"rbType": 1, "rbAmount": 40}}]
    return fx("radial-blur", "GX Radial Blur", "Red Giant Universe Radial Blur", "Blur",
              "Radial blur: centred zoom, outward zoom or spin around a point, each as three chained passes of 16 "
              "taps (4096 effective samples, exact geometric zoom steps), with mix.", p, passes, presets=presets)


# ======================================================================== Wave Warp
WW = U2 + r"""
float ww_shape(float q_s, int q_t) {
    if (q_t == 1) return 1.0 - 4.0 * abs(fract(q_s + 0.25) - 0.5);
    if (q_t == 2) { float q_v = sin(6.2831853 * q_s); return q_v / sqrt(q_v * q_v + 0.02); }
    if (q_t == 3) return (fract(q_s) - 0.5) * 2.0;
    return sin(6.2831853 * q_s);
}
// displacement (layer px) of layer px q_p
vec2 ww_disp(vec2 q_p) {
    float q_k = u2_k();
    int q_t = int(wType + 0.5);
    float q_amp = amplitude * q_k;
    float q_wl = max(wavelength * q_k, 1.0);
    float q_tm = aurea.time.x * speed + phase / 6.2831853;
    vec2 q_dir = vec2(cos(wAngle), sin(wAngle));
    vec2 q_c = aurea_layer_uv(wCenter) * aurea.layer.xy;
    float q_rad = max(radius * q_k, 1.0);
    if (q_t <= 3) {
        float q_w = ww_shape(dot(q_p, q_dir) / q_wl - q_tm, q_t) * q_amp;
        int q_dm = int(dispDir + 0.5);
        vec2 q_perp = vec2(-q_dir.y, q_dir.x);
        if (q_dm == 0) return q_perp * q_w;
        if (q_dm == 1) return q_dir * q_w;
        return (q_perp + q_dir) * 0.7071 * q_w;
    }
    if (q_t == 4) {
        vec3 q_n = vec3(q_p / q_wl, q_tm * 0.5);
        return vec2(q_fbm(q_n, 3, 0.5, 2.0), q_fbm(q_n + vec3(19.1, 7.3, 3.7), 3, 0.5, 2.0)) * q_amp;
    }
    vec2 q_v = q_p - q_c; float q_r = length(q_v); vec2 q_u = q_r > 1e-4 ? q_v / q_r : vec2(0.0);
    float q_env = exp(-q_r / q_rad * falloff * 0.03);
    if (q_t == 5) return q_u * sin(6.2831853 * (q_r / q_wl - q_tm)) * q_amp * q_env;
    if (q_t == 6) {
        float q_f = clamp(1.0 - q_r / q_rad, 0.0, 1.0);
        float q_a = radians(amplitude) * q_f * q_f;
        return u2_rot(q_v, q_a) - q_v;
    }
    float q_f = clamp(1.0 - (q_r * q_r) / (q_rad * q_rad), 0.0, 1.0);
    return -q_v * amplitude * 0.01 * q_f * q_f;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_px = gx_px(uv);
    vec2 q_d = ww_disp(q_px);
    int q_em = int(edgeMode + 0.5);
    vec4 q_o;
    vec2 q_l = (q_px + q_d) / aurea.layer.xy;
    vec4 q_g = q_warp(aurea_source, aurea_uv_from_layer(u2_edge(q_l, q_em))) * u2_in(q_l, q_em);
    if (chroma > 0.0) {
        vec2 q_lr = (q_px + q_d * (1.0 + chroma * 0.01)) / aurea.layer.xy;
        vec2 q_lb = (q_px + q_d * (1.0 - chroma * 0.01)) / aurea.layer.xy;
        vec4 q_r = q_warp(aurea_source, aurea_uv_from_layer(u2_edge(q_lr, q_em))) * u2_in(q_lr, q_em);
        vec4 q_b = q_warp(aurea_source, aurea_uv_from_layer(u2_edge(q_lb, q_em))) * u2_in(q_lb, q_em);
        q_o = vec4(q_r.r, q_g.g, q_b.b, (q_r.a + q_g.a + q_b.a) / 3.0);
    } else q_o = q_g;
    if (shading > 0.0) {
        vec2 q_dx = ww_disp(q_px + vec2(1.0, 0.0)) - q_d; vec2 q_dy = ww_disp(q_px + vec2(0.0, 1.0)) - q_d;
        float q_div = q_dx.x + q_dy.y;
        vec2 q_sl = vec2(q_dx.x, q_dy.y);
        vec2 q_ld = vec2(cos(shadeAngle), sin(shadeAngle));
        float q_s = dot(q_sl, q_ld) * 2.0 - q_div * 0.5;
        q_o.rgb *= max(1.0 + q_s * shading * 0.01 * 3.0, 0.0);
        q_o.rgb += max(q_s, 0.0) * shading * 0.01 * 0.6 * q_o.a;
    }
    return q_o;
}
"""


def wave_warp():
    passes = G().final(WW)
    wt = "wType"
    p = [E(wt, "Wave Type", ["Sine", "Triangle", "Square", "Sawtooth", "Noise", "Ripple", "Twirl", "Bulge / Pinch"], 0),
         F("amplitude", "Amplitude", 20, -1000, 1000), F("wavelength", "Wavelength", 200, 2, 5000),
         A("wAngle", "Direction", 0), E("dispDir", "Displacement", ["Perpendicular", "Along Direction", "Both"], 0),
         F("speed", "Speed (cycles/s)", 1, -20, 20), A("phase", "Phase", 0),
         PT("wCenter", "Center"), F("radius", "Radius", 500, 1, 8000), F("falloff", "Falloff", 30, 0, 100),
         F("shading", "Slope Shading", 0, 0, 100), A("shadeAngle", "Light Direction", -135),
         F("chroma", "Dispersion", 0, 0, 100),
         E("edgeMode", "Source Edges", ["Transparent", "Clamp", "Mirror", "Repeat"], 2)]
    presets = [{"id": "wave", "name": "Gentle Wave", "set": {}},
               {"id": "water", "name": "Water Ripple", "set": {"wType": 5, "amplitude": 8, "wavelength": 60, "shading": 40, "speed": 2}},
               {"id": "twirl", "name": "Twirl", "set": {"wType": 6, "amplitude": 180, "radius": 500}},
               {"id": "bulge", "name": "Bulge", "set": {"wType": 7, "amplitude": 50, "radius": 400}},
               {"id": "heat", "name": "Heat Haze", "set": {"wType": 4, "amplitude": 6, "wavelength": 40, "speed": 3}},
               {"id": "chroma", "name": "Chromatic Wave", "set": {"amplitude": 25, "chroma": 40}}]
    return fx("wave-warp", "GX Wave Warp", "Red Giant Universe Wave Warp", "Distort",
              "Warps: sine, triangle, square and sawtooth waves with perpendicular / along / both displacement, "
              "fractal noise, circular ripple with falloff, twirl and bulge / pinch, animated by speed and phase, with "
              "slope shading, RGB dispersion and source edge modes.", p, passes, presets=presets)


EFFECTS = [halftone(), hex_tile(), kaleidoscope(), mirror(), lens_distort(), edge_glow(), retro_pixel(), crt(),
           day_for_night(), star_field(), grid(), bilateral_blur(), camera_blur(), directional_blur(), radial_blur(),
           wave_warp()]
