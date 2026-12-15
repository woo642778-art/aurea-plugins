"""Shared controls and GLSL for the SX (Sapphire counterpart) suite, v3.

Control names, defaults, ranges and menus follow the public Sapphire AE documentation (interface facts only);
descriptions and maths are written independently.

Units (assumption, documented in the README): Sapphire widths, sizes and lengths are fractions of the frame; here
one unit is 0.1 x layer width for glow widths and 1.0 x layer width for sizes. Sapphire XY positions use a centred
frame with +Y up and both axes in [-0.5, 0.5]; sp(x, y) converts such a default into an AUREA point.

Shared light pipeline (glows, glints, rays, generators):
  Background and Matte layer inputs, Threshold + Threshold Add Color (soft knee, per channel), Matte Type,
  Invert Matte, Glow From Alpha, Glow Under Source, Light Background, Source Opacity, Bg Brightness,
  Affect Alpha, Combine, Opacity (All Opaque / Normal / As Premult), Expand Borders, Edge Mode, Atmosphere.
"""
import lib
import prolib  # noqa: F401  (registers "pro")
import cc_common  # noqa: F401  (registers "ccq")
from lib import F, I, A, PT, C, B, E, LI, vis

COMB_CODE = {"Mult": 0, "Add": 1, "Screen": 2, "Difference": 3, "Overlay": 4, "Lighten": 6, "Subtract": 7}


def comb_codes(options):
    return [COMB_CODE.get(o, 5) for o in options]


def comb_expr(options, pid="combine"):
    c = comb_codes(options)
    return f"int[{len(c)}]({', '.join(str(x) for x in c)})[clamp(int({pid} + 0.5), 0, {len(c) - 1})]"


def sp(x, y):
    """Sapphire centred frame coordinate (+Y up, [-0.5, 0.5]) to an AUREA point."""
    return (round(0.5 + x, 4), round(0.5 - y, 4))


def rgb(r, g, b):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v * 255)))) for v in (r, g, b))


GLSL_SX = r"""
// ---- SX shared ----
const vec3 SX_Y = vec3(0.2126, 0.7152, 0.0722);
float sx_l(vec3 q_c) { return dot(q_c, SX_Y); }
float sx_mx(vec3 q_c) { return max(q_c.r, max(q_c.g, q_c.b)); }
vec2 sx_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float sx_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
// Sapphire-style width unit: 0.1 of the layer width, in layer px.
float sx_w(float q_w) { return max(q_w, 0.0) * 0.1 * aurea.layer.x; }
// Centred frame coordinates, +Y up, x in [-0.5, 0.5], y scaled by the frame aspect.
vec2 sx_fc(vec2 uv) { vec2 q_l = aurea_layer_uv(uv); return vec2(q_l.x - 0.5, (0.5 - q_l.y) * aurea.layer.y / max(aurea.layer.x, 1.0)); }
float sx_inside(vec2 uv) {
    vec2 q_l = aurea_layer_uv(uv); vec2 q_e = 1.0 / max(aurea.layer.xy, vec2(1.0));
    vec2 q_m = smoothstep(-q_e, q_e, q_l) * smoothstep(-q_e, q_e, 1.0 - q_l);
    return q_m.x * q_m.y;
}
// Edge Mode for reads near/outside the layer: 0 Transparent, 1 Reflect, 2 Repeat, 3 Clamp.
vec2 sx_edge(vec2 uv, int q_m) {
    vec2 q_l = aurea_layer_uv(uv);
    if (q_m == 1) q_l = 1.0 - abs(1.0 - mod(q_l, 2.0));
    else if (q_m == 2) q_l = fract(q_l);
    else if (q_m == 3) q_l = clamp(q_l, 0.0, 1.0);
    return aurea_uv_from_layer(q_l);
}
vec4 sx_read(sampler2D q_s, vec2 uv, int q_m) {
    vec4 q_c = texture(q_s, sx_edge(uv, q_m));
    if (q_m == 0) q_c *= sx_inside(uv);
    return q_c;
}
// Soft-knee per-channel threshold (0 = everything non-black glows).
vec3 sx_thr(vec3 q_c, float q_t, vec3 q_add) {
    vec3 q_tt = max(vec3(q_t) + q_add, 0.0);
    vec3 q_q = q_c - q_tt; float q_k = 0.06;
    vec3 q_s = clamp(q_q + q_k, 0.0, 2.0 * q_k); q_s = q_s * q_s / (4.0 * q_k);
    vec3 q_r = max(q_s, q_q);
    return q_r / max(1.0 - 0.6 * min(q_tt, vec3(1.0)), 0.25);
}
// Matte as a colour scale: 0 Luma, 1 Color, 2 Alpha.
vec3 sx_matte(vec4 q_m, int q_type, bool q_inv) {
    vec4 q_s = aurea_unpremultiply(q_m);
    vec3 q_v = q_type == 2 ? vec3(q_m.a) : (q_type == 1 ? q_s.rgb * q_m.a : vec3(sx_l(q_s.rgb) * q_m.a));
    q_v = clamp(q_v, 0.0, 1.0);
    return q_inv ? 1.0 - q_v : q_v;
}
// Atmosphere: fractal haze modulation of a light (amp 0 = none).
float sx_atmo(vec2 uv, float q_amp, float q_freq, float q_det, float q_seed, float q_spd) {
    if (q_amp <= 0.0) return 1.0;
    vec2 q_p = sx_fc(uv) * max(q_freq, 0.1) * 5.0;
    int q_o = 1 + int(clamp(q_det, 0.0, 1.0) * 6.0 + 0.5);
    float q_n = q_fbm(vec3(q_p + q_seed * 37.0, aurea.time.x * q_spd * 0.35 + q_seed * 11.0), q_o, mix(0.3, 0.7, q_det), 2.03);
    return max(1.0 + q_amp * q_n * 1.6, 0.0);
}
vec3 sx_hue(vec3 q_c, float q_cyc) {
    float q_a = q_cyc * 6.2831853;
    vec3 q_k = vec3(0.57735); float q_co = cos(q_a); float q_si = sin(q_a);
    return max(q_c * q_co + cross(q_k, q_c) * q_si + q_k * dot(q_k, q_c) * (1.0 - q_co), 0.0);
}
vec3 sx_sat(vec3 q_c, float q_s) { float q_l = sx_l(q_c); return max(mix(vec3(q_l), q_c, q_s), 0.0); }
vec3 sx_ovl(vec3 q_b, vec3 q_s) {
    vec3 q_e = cc_enc(clamp(q_b, 0.0, 1.0)); vec3 q_f = cc_enc(clamp(q_s, 0.0, 1.0));
    vec3 q_o = mix(2.0 * q_e * q_f, 1.0 - 2.0 * (1.0 - q_e) * (1.0 - q_f), step(0.5, q_e));
    return cc_dec(q_o) + max(q_b - 1.0, 0.0);
}
// Combine light q_g (linear, additive) with premultiplied base q_b. Codes: 0 Mult 1 Add 2 Screen 3 Difference
// 4 Overlay 5 Effect Only 6 Lighten 7 Subtract.
vec3 sx_comb(vec3 q_b, vec3 q_g, int q_m) {
    if (q_m == 0) return q_b * q_g;
    if (q_m == 1) return q_b + q_g;
    if (q_m == 2) return q_b + q_g - min(q_b, vec3(1.0)) * min(q_g, vec3(1.0));
    if (q_m == 3) return abs(q_b - q_g);
    if (q_m == 4) return sx_ovl(q_b, q_g);
    if (q_m == 6) return max(q_b, q_g);
    if (q_m == 7) return max(q_b - q_g, 0.0);
    return q_g;
}
// Base image: source over the Background input (or the source alone), Source Opacity and Bg Brightness.
vec4 sx_base(vec4 q_src, vec4 q_bg, bool q_has, float q_sop, float q_bgb) {
    q_sop = clamp(q_sop, 0.0, 1.0);
    if (q_has) { vec4 q_s = q_src * q_sop; return q_s + vec4(q_bg.rgb * q_bgb, q_bg.a) * (1.0 - q_s.a); }
    return vec4(q_src.rgb * q_bgb * q_sop, q_src.a * q_sop);
}
// Full output: under-source, combine, light background, affect alpha, opacity mode
// (0 All Opaque, 1 Normal, 2 As Premult).
vec4 sx_out(vec4 q_src, vec4 q_base, vec3 q_g, int q_cm, float q_under, float q_lbg, float q_aa, float q_om) {
    q_g = max(q_g, 0.0) * (1.0 - clamp(q_under, 0.0, 1.0) * q_src.a);
    vec3 q_rgb = sx_comb(q_base.rgb, q_g, q_cm);
    q_rgb = mix(q_rgb, q_base.rgb * (1.0 + q_g), clamp(q_lbg, 0.0, 1.0));
    float q_ga = clamp(sx_mx(q_g) * max(q_aa, 0.0), 0.0, 1.0);
    float q_a = q_cm == 5 ? q_ga : q_base.a + q_ga * (1.0 - q_base.a);
    if (q_cm == 0) q_a = q_base.a;
    int q_o = int(q_om + 0.5);
    if (q_o == 0) q_a = 1.0;
    else if (q_o == 2) q_a = max(q_a, clamp(sx_mx(q_rgb), 0.0, 1.0));
    return vec4(q_rgb, clamp(q_a, 0.0, 1.0));
}
"""
lib.LIBS["sxq"] = GLSL_SX
LIBS = ("q", "ccq", "pro", "sxq")

OPACITY = ["All Opaque", "Normal", "As Premult"]
MATTE_TYPE = ["Luma", "Color", "Alpha"]
SHOW_RT = ["Result", "Threshold"]


def opacity_param():
    return E("opacityMode", "Opacity", OPACITY, 1)


def atmo_params(pre="atmo", freq=1.0, detail=0.6, gate=None):
    ps = [F(pre + "Amp", "Atmosphere Amp", 0, 0, 4), F(pre + "Freq", "Atmosphere Freq", freq, 0.1, 20),
          F(pre + "Detail", "Atmosphere Detail", detail, 0, 1), F(pre + "Seed", "Atmosphere Seed", 0.123, 0, 100),
          F(pre + "Speed", "Atmosphere Speed", 1, -20, 20)]
    if gate:
        ps = [vis(p, *gate) for p in ps]
    return ps


def atmo_expr(uv="uv", pre="atmo"):
    return f"sx_atmo({uv}, {pre}Amp, {pre}Freq, {pre}Detail, {pre}Seed, {pre}Speed)"


def inputs_params(matte=True, bg=True):
    ps = []
    if bg:
        ps.append(LI("bgLayer", "Background"))
    if matte:
        ps.append(LI("matteLayer", "Matte"))
    return ps


def light_tail(word="Glow", combine=("Mult", "Add", "Screen", "Difference", "Overlay"), comb_default="Screen",
               light_bg=True, matte_type=False, expand=True, alpha=True, under=True):
    """Composite controls shared by the glow/glint/ray family (ids fixed so the GLSL helpers can read them)."""
    ps = []
    if combine:
        ps.append(E("combine", "Combine", list(combine), list(combine).index(comb_default)))
    ps.append(F("affectAlpha", "Affect Alpha", 1, 0, 4))
    if alpha:
        ps.append(F("fromAlpha", f"{word} From Alpha", 0, 0, 1))
    if under:
        ps.append(F("underSource", f"{word} Under Source", 0, 0, 1))
    if light_bg:
        ps.append(F("lightBg", "Light Background", 0, 0, 1))
    ps += [F("srcOpacity", "Source Opacity", 1, 0, 1), F("bgBright", "Bg Brightness", 1, 0, 4)]
    if matte_type:
        ps.append(E("matteType", "Matte Type", MATTE_TYPE, 0))
    ps.append(B("invertMatte", "Invert Matte", False))
    if expand:
        ps.append(B("expandBorders", "Expand Borders", False))
    ps.append(opacity_param())
    return ps


def out_expr(src, g, combine_opts=("Mult", "Add", "Screen", "Difference", "Overlay"), light_bg=True, under=True):
    """GLSL statements producing `return` of the composite; expects bgLayer, bgLayer_connected in scope."""
    cm = comb_expr(combine_opts) if combine_opts else "1"
    return (f"    vec4 q_bgc = bgLayer_connected ? texture(bgLayer, aurea_layer_uv(uv)) : vec4(0.0);\n"
            f"    vec4 q_bs = sx_base({src}, q_bgc, bgLayer_connected, srcOpacity, bgBright);\n"
            f"    return sx_out({src}, q_bs, {g}, {cm}, {'underSource' if under else '0.0'}, "
            f"{'lightBg' if light_bg else '0.0'}, affectAlpha, opacityMode);\n")


def mask_params(word="Mask", blur_default=0.05):
    return [LI("maskLayer", word), E("maskUse", f"{word} Use", ["Luma", "Alpha"], 0),
            F("maskBlur", f"Blur {word}", blur_default, 0, 2), B("maskInvert", f"Invert {word}", False)]


MASK_FN = r"""
float sx_mask(vec2 uv) {
    if (!maskLayer_connected) return 1.0;
    vec2 q_l = aurea_layer_uv(uv);
    float q_r = maskBlur * 0.1;
    float q_acc = 0.0; float q_ws = 0.0;
    int q_n = q_r > 0.0005 ? 13 : 1;
    for (int q_k = 0; q_k < 13; ++q_k) {
        if (q_k >= q_n) break;
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt(float(q_k) / 13.0);
        vec4 q_m = texture(maskLayer, q_l + vec2(cos(q_a), sin(q_a)) * q_rr * vec2(aurea.layer.y / max(aurea.layer.x, 1.0), 1.0));
        float q_v = int(maskUse + 0.5) == 1 ? q_m.a : sx_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
        float q_w = exp(-2.0 * float(q_k) / 13.0);
        q_acc += q_v * q_w; q_ws += q_w;
    }
    float q_v = clamp(q_acc / q_ws, 0.0, 1.0);
    return maskInvert > 0.5 ? 1.0 - q_v : q_v;
}
"""


def fx(slug, name, orig, cat, desc, params, passes=None, frag=None, **kw):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params)
    if passes is not None:
        d["passes"] = passes
    else:
        d["frag"] = frag
        d["libs"] = list(LIBS)
    d.update(kw)
    return d
