"""Shared controls and GLSL for the GX suite (independent counterparts of the Red Giant tools), v1.

Control names, menus and ranges follow the publicly known interfaces of the original tools (interface facts only,
written from general knowledge of the products; vendor documentation could not be consulted). Every description,
preset and all maths are written independently.

Colour pipeline (gx_*):
  working space   scene-linear Rec.709, premultiplied in/out; grading in a log space with the ACEScct curve
                  (pivot 0.18 -> 0.4135), so exposure is a pure offset and contrast never clips HDR.
  white balance   von Kries scaling in CAT02 LMS, temperature along the blackbody locus, tint on green-magenta.
  wheels          lift / gamma / gain (display-referred), offset / power / slope (ASC CDL), log shadows /
                  midtones / highlights with smooth zone weights; a wheel is a Color (hue + saturation as the
                  ball position) with a Strength and a master Level.
  tone            highlights / shadows / whites / blacks zone recovery, filmic shoulder.
  secondaries     8-vector hue/saturation/lightness, HSL qualifier with soft ranges, power window.
"""
import lib
import prolib  # noqa: F401  (registers "pro")
import cc_common  # noqa: F401  (registers "ccq")
from lib import F, I, A, PT, C, B, E, LI, CV, vis, visall
from qlib import Graph

GLSL_GX = r"""
// ---- GX shared colour science ----
const vec3 GX_Y = vec3(0.2126, 0.7152, 0.0722);
float gx_l(vec3 q_c) { return dot(q_c, GX_Y); }
float gx_mx(vec3 q_c) { return max(q_c.r, max(q_c.g, q_c.b)); }
vec2 gx_px(vec2 uv) { return aurea_layer_uv(uv) * aurea.layer.xy; }
float gx_fp() { return 1.0 / max(aurea.layer.z, 1e-4); }
// Centred frame coordinates: x in [-0.5, 0.5], y down scaled by aspect.
vec2 gx_cf(vec2 uv) { vec2 q_l = aurea_layer_uv(uv); return vec2(q_l.x - 0.5, (q_l.y - 0.5) * aurea.layer.y / max(aurea.layer.x, 1.0)); }
vec2 gx_pcf(vec2 q_pt) { return vec2(q_pt.x - 0.5, (q_pt.y - 0.5) * aurea.layer.y / max(aurea.layer.x, 1.0)); }
// ACEScct log curve
float gx_log1(float q_x) { return q_x <= 0.0078125 ? 10.5402377 * q_x + 0.0729055 : (log2(q_x) + 9.72) / 17.52; }
float gx_lin1(float q_y) { return q_y <= 0.155251141 ? (q_y - 0.0729055) / 10.5402377 : exp2(q_y * 17.52 - 9.72); }
vec3 gx_log(vec3 q_c) { return vec3(gx_log1(q_c.r), gx_log1(q_c.g), gx_log1(q_c.b)); }
vec3 gx_lin(vec3 q_c) { return vec3(gx_lin1(q_c.r), gx_lin1(q_c.g), gx_lin1(q_c.b)); }
const float GX_PIV = 0.4135884;
// Display encode with an HDR tail (values over 1 keep detail as a log extension).
vec3 gx_enc(vec3 q_e) { return q_tosrgb(clamp(q_e, 0.0, 1.0)) + log2(max(q_e, vec3(1.0))) * 0.25; }
vec3 gx_dec(vec3 q_v) { vec3 q_lo = q_tolin(clamp(q_v, 0.0, 1.0)); return mix(q_lo, exp2(max(q_v - 1.0, 0.0) * 4.0), step(vec3(1.0), q_v)); }
// Chroma direction of a colour control: zero-luminance unit vector times saturation (white -> 0).
vec3 gx_chroma(vec4 q_col) {
    vec3 q_h = cc_rgb2hsv(q_tosrgb(clamp(q_col.rgb, 0.0, 1.0)));
    vec3 q_p = cc_hsv2rgb(vec3(q_h.x, 1.0, 1.0)); vec3 q_d = q_p - dot(q_p, GX_Y);
    return q_d / max(length(q_d), 1e-4) * q_h.y;
}
// White balance: temperature -1..1 (warm +), tint -1..1 (magenta +), in CAT02 LMS.
vec3 gx_wb(vec3 q_c, float q_t, float q_ti) {
    if (abs(q_t) < 1e-4 && abs(q_ti) < 1e-4) return q_c;
    const mat3 q_f = mat3(0.390405, 0.070842, 0.023108, 0.549941, 0.963172, 0.128021, 0.008926, 0.001358, 0.936245);
    const mat3 q_fi = mat3(2.858468, -0.210182, -0.041812, -1.628788, 1.158201, -0.118169, -0.024891, 0.000324, 1.068666);
    vec3 q_l = q_f * q_c;
    // gains approximating a +-3000 K swing around 6500 K and a +-0.03 duv tint
    vec3 q_g = vec3(1.0 + 0.22 * q_t, 1.0 + 0.02 * q_t, 1.0 - 0.42 * q_t);
    q_g *= vec3(1.0 + 0.10 * q_ti, 1.0 - 0.13 * q_ti, 1.0 + 0.10 * q_ti);
    q_g = max(q_g, vec3(0.05));
    vec3 q_r = q_fi * (q_l * q_g);
    vec3 q_n = q_fi * (q_f * vec3(1.0) * q_g);
    return q_r / max(gx_l(q_n), 1e-3);
}
vec3 gx_sat(vec3 q_c, float q_s) { float q_y = gx_l(q_c); return q_y + (q_c - q_y) * q_s; }
// Vibrance: saturation that acts more on muted colours and protects skin-ish hues.
vec3 gx_vib(vec3 q_c, float q_v) {
    float q_y = gx_l(q_c); float q_mx = gx_mx(q_c); float q_mn = min(q_c.r, min(q_c.g, q_c.b));
    float q_s = (q_mx - q_mn) / max(q_mx, 1e-4);
    float q_skin = smoothstep(0.25, 0.0, abs(cc_rgb2hsv(clamp(q_c, 0.0, 1.0)).x - 0.07)) * 0.5;
    float q_k = 1.0 + q_v * (1.0 - q_s) * (1.0 - q_skin * step(0.0, q_v));
    return q_y + (q_c - q_y) * max(q_k, 0.0);
}
// Contrast in log space around pivot (pivot given in linear reflectance).
vec3 gx_con(vec3 q_lg, float q_k, float q_piv) { float q_p = gx_log1(max(q_piv, 1e-4)); return (q_lg - q_p) * q_k + q_p; }
// Soft zone weights on log value: shadows, midtones, highlights (sum 1).
vec3 gx_zones(float q_v) {
    float q_s = 1.0 - smoothstep(0.18, 0.46, q_v);
    float q_h = smoothstep(0.38, 0.66, q_v);
    return vec3(q_s, max(1.0 - q_s - q_h, 0.0), q_h);
}
// Tone recovery: highlights / shadows / whites / blacks, each -1..1, on log values.
vec3 gx_tone(vec3 q_lg, float q_hi, float q_sh, float q_wh, float q_bl) {
    float q_v = dot(q_lg, GX_Y);
    float q_wS = 1.0 - smoothstep(0.12, 0.42, q_v); float q_wH = smoothstep(0.42, 0.7, q_v);
    float q_wB = 1.0 - smoothstep(0.0, 0.22, q_v); float q_wW = smoothstep(0.55, 0.85, q_v);
    float q_d = 0.12 * (q_sh * q_wS + q_hi * q_wH) + 0.1 * (q_bl * q_wB + q_wh * q_wW);
    return q_lg + q_d;
}
// Lift / gamma / gain on display values (each a chroma vector plus master).
vec3 gx_lgg(vec3 q_v, vec3 q_lift, vec3 q_gam, vec3 q_gain) {
    vec3 q_x = q_gain * (q_v + q_lift * (1.0 - clamp(q_v, 0.0, 1.0)));
    return sign(q_x) * pow(abs(q_x), 1.0 / max(q_gam, vec3(0.05)));
}
// ASC CDL on log values.
vec3 gx_cdl(vec3 q_v, vec3 q_slope, vec3 q_off, vec3 q_pow) {
    vec3 q_x = q_v * q_slope + q_off;
    return sign(q_x) * pow(abs(q_x), q_pow);
}
// Log wheels: per-zone RGB offsets added in log space.
vec3 gx_logwheel(vec3 q_lg, vec3 q_s, vec3 q_m, vec3 q_h, float q_lo, float q_hi) {
    float q_v = dot(q_lg, GX_Y);
    float q_ws = 1.0 - smoothstep(q_lo - 0.1, q_lo + 0.1, q_v);
    float q_wh = smoothstep(q_hi - 0.1, q_hi + 0.1, q_v);
    float q_wm = max(1.0 - q_ws - q_wh, 0.0);
    return q_lg + q_s * q_ws + q_m * q_wm + q_h * q_wh;
}
// Filmic shoulder: compress linear values above the knee toward q_max (hue-preserving).
vec3 gx_shoulder(vec3 q_c, float q_k, float q_max) {
    float q_m = gx_mx(q_c);
    if (q_m <= q_k) return q_c;
    float q_t = q_k + (q_max - q_k) * (1.0 - exp(-(q_m - q_k) / max(q_max - q_k, 1e-3)));
    return q_c * (q_t / q_m);
}
// Hue of a straight colour, 0..1.
float gx_hue(vec3 q_c) { return cc_rgb2hsv(max(q_c, 0.0) / max(gx_mx(q_c), 1e-5)).x; }
float gx_hdist(float q_a, float q_b) { float q_d = abs(q_a - q_b); return min(q_d, 1.0 - q_d); }
// Rotate hue (cycles) around the grey axis, preserving luminance roughly.
vec3 gx_hrot(vec3 q_c, float q_cyc) {
    float q_a = q_cyc * 6.2831853; vec3 q_k = vec3(0.57735); float q_co = cos(q_a); float q_si = sin(q_a);
    return q_c * q_co + cross(q_k, q_c) * q_si + q_k * dot(q_k, q_c) * (1.0 - q_co);
}
// 8-vector secondaries. Centres: red, orange, yellow, green, aqua, blue, purple, magenta.
const float GX_HC[8] = float[8](0.0, 0.0833, 0.1667, 0.3333, 0.5, 0.6667, 0.75, 0.8611);
vec3 gx_vectors(vec3 q_c, float q_hh[8], float q_ss[8], float q_ll[8]) {
    float q_y = gx_l(q_c); float q_h = gx_hue(q_c);
    float q_mx = gx_mx(q_c); float q_mn = min(q_c.r, min(q_c.g, q_c.b));
    float q_chr = clamp((q_mx - q_mn) / max(q_mx, 1e-4), 0.0, 1.0);
    float q_dh = 0.0; float q_ds = 0.0; float q_dl = 0.0; float q_wsum = 0.0;
    for (int q_i = 0; q_i < 8; ++q_i) {
        float q_w = max(1.0 - gx_hdist(q_h, GX_HC[q_i]) / 0.11, 0.0);
        q_w = q_w * q_w * (3.0 - 2.0 * q_w);
        q_dh += q_hh[q_i] * q_w; q_ds += q_ss[q_i] * q_w; q_dl += q_ll[q_i] * q_w; q_wsum += q_w;
    }
    float q_g = smoothstep(0.02, 0.25, q_chr);
    vec3 q_r = gx_hrot(q_c, q_dh * q_g / 360.0);
    q_r = gx_sat(q_r, max(1.0 + q_ds * q_g, 0.0));
    q_r *= exp2(q_dl * q_g * 1.5);
    return q_r;
}
// HSL qualifier: centre colour, ranges (0..1 widths) and softness.
float gx_qual(vec3 q_c, vec3 q_key, vec3 q_rng, vec3 q_soft, bvec3 q_on) {
    vec3 q_s = clamp(q_c, 0.0, 1.0); vec3 q_k = clamp(q_key, 0.0, 1.0);
    vec3 q_hs = cc_rgb2hsv(q_tosrgb(q_s)); vec3 q_hk = cc_rgb2hsv(q_tosrgb(q_k));
    float q_m = 1.0;
    if (q_on.x) { float q_d = gx_hdist(q_hs.x, q_hk.x); q_m *= 1.0 - smoothstep(q_rng.x * 0.5, q_rng.x * 0.5 + q_soft.x * 0.5 + 1e-4, q_d);
                  q_m *= smoothstep(0.02, 0.08, q_hs.y); }
    if (q_on.y) { float q_d = abs(q_hs.y - q_hk.y); q_m *= 1.0 - smoothstep(q_rng.y * 0.5, q_rng.y * 0.5 + q_soft.y * 0.5 + 1e-4, q_d); }
    if (q_on.z) { float q_v = dot(q_tosrgb(q_s), GX_Y); float q_kv = dot(q_tosrgb(q_k), GX_Y);
                  float q_d = abs(q_v - q_kv); q_m *= 1.0 - smoothstep(q_rng.z * 0.5, q_rng.z * 0.5 + q_soft.z * 0.5 + 1e-4, q_d); }
    return q_m;
}
// Power window: ellipse / rectangle in centred frame coordinates.
float gx_window(vec2 uv, int q_shape, vec2 q_c, vec2 q_sz, float q_rot, float q_feather, float q_round) {
    vec2 q_p = gx_cf(uv) - gx_pcf(q_c);
    q_p = cc_rot(q_p, -q_rot);
    vec2 q_s = max(q_sz * 0.5, vec2(1e-4));
    float q_d;
    if (q_shape == 0) q_d = (length(q_p / q_s) - 1.0) * min(q_s.x, q_s.y);
    else { vec2 q_r = vec2(min(q_s.x, q_s.y) * clamp(q_round, 0.0, 1.0)); vec2 q_q = abs(q_p) - q_s + q_r;
           q_d = length(max(q_q, 0.0)) + min(max(q_q.x, q_q.y), 0.0) - q_r.x; }
    float q_f = max(q_feather, 1e-4) * 0.5;
    return 1.0 - smoothstep(-q_f, q_f, q_d);
}
// Vignette: q_amt -1..1 (dark +), size, roundness (0 frame shaped .. 1 circle), feather, centre.
float gx_vign(vec2 uv, vec2 q_c, float q_size, float q_round, float q_feather) {
    vec2 q_l = aurea_layer_uv(uv) - q_c;
    float q_as = aurea.layer.x / max(aurea.layer.y, 1.0);
    vec2 q_p = q_l * mix(vec2(1.0), vec2(q_as, 1.0), clamp(q_round, 0.0, 1.0)) * 2.0;
    float q_e = mix(8.0, 2.0, clamp(q_round, 0.0, 1.0));
    float q_d = pow(pow(abs(q_p.x), q_e) + pow(abs(q_p.y), q_e), 1.0 / q_e);
    float q_r0 = max(q_size, 0.01);
    return smoothstep(q_r0, q_r0 + max(q_feather, 0.01) * 1.2, q_d);
}
// Mix of a graded straight colour into the source with Strength and an optional mask layer.
vec4 gx_finish(vec4 q_src, vec3 q_rgb, float q_strength, float q_m) {
    vec4 q_u = aurea_unpremultiply(q_src);
    vec3 q_o = mix(q_u.rgb, q_rgb, clamp(q_strength, 0.0, 1.0) * clamp(q_m, 0.0, 1.0));
    return vec4(q_o * q_src.a, q_src.a);
}
"""
lib.LIBS["gxq"] = GLSL_GX
LIBS = ("q", "ccq", "pro", "gxq")

VEC8 = ["Red", "Orange", "Yellow", "Green", "Aqua", "Blue", "Purple", "Magenta"]
VEC8_ID = ["red", "ora", "yel", "grn", "aqu", "blu", "pur", "mag"]


def G():
    return Graph(libs=LIBS)


def fx(slug, name, orig, cat, desc, params, passes, **kw):
    d = dict(slug=slug, name=name, orig=orig, cat=cat, desc=desc, params=params, passes=passes)
    d.update({k: v for k, v in kw.items() if v})
    return d


def tex(asset, filt="linear", wrap="repeat"):
    return {"asset": asset, "colorSpace": "data", "filter": filt, "wrap": wrap}


T_BN = {"bnTex": tex("bluenoise_128.png", "nearest")}
T_GRAIN = {"grainTex": tex("grain_1024.png")}


def mask_params(prefix="", label="Mask Layer"):
    return [LI(prefix + "maskLayer", label),
            E(prefix + "maskChannel", "Mask Channel", ["Alpha", "Luma", "Inverted Alpha", "Inverted Luma"], 0)]


def mask_glsl(prefix=""):
    return f"""
float gx_{prefix}mask(vec2 uv) {{
    if (!{prefix}maskLayer_connected) return 1.0;
    vec4 q_m = texture({prefix}maskLayer, aurea_layer_uv(uv));
    int q_c = int({prefix}maskChannel + 0.5);
    float q_v = (q_c == 0 || q_c == 2) ? q_m.a : gx_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
    return q_c >= 2 ? 1.0 - q_v : q_v;
}}
"""


def wheel_params(key, label, master_label="Level", master=(0.0, -1.0, 1.0), gate=None):
    ps = [C(key + "Col", f"{label} Color", "#FFFFFF"), F(key + "Str", f"{label} Strength", 0, 0, 1),
          F(key + "Lvl", f"{label} {master_label}", *master)]
    if gate:
        ps = [vis(p, *gate) for p in ps]
    return ps


def vectors_params(prefix="v", gate=None):
    ps = []
    for n, i in zip(VEC8, VEC8_ID):
        ps += [F(f"{prefix}{i}H", f"{n} Hue", 0, -60, 60), F(f"{prefix}{i}S", f"{n} Saturation", 0, -1, 1),
               F(f"{prefix}{i}L", f"{n} Lightness", 0, -1, 1)]
    if gate:
        ps = [vis(p, *gate) for p in ps]
    return ps


def vectors_call(col, prefix="v"):
    hh = ", ".join(f"{prefix}{i}H" for i in VEC8_ID)
    ss = ", ".join(f"{prefix}{i}S" for i in VEC8_ID)
    ll = ", ".join(f"{prefix}{i}L" for i in VEC8_ID)
    return f"gx_vectors({col}, float[8]({hh}), float[8]({ss}), float[8]({ll}))"


# ------------------------------------------------------------------ light palettes and transfer modes
# Colourise palettes: 5 colours from highlights to shadows (colours chosen independently for this suite).
PALETTES = [
    ("Fire", ["#FFF6D0", "#FFD24A", "#FF7A12", "#C22A04", "#3A0600"]),
    ("Mars", ["#FFE7C4", "#F2A066", "#C2532A", "#6E1F10", "#220600"]),
    ("Chemistry", ["#F4FFE0", "#B8FF5A", "#3FD94A", "#127A3A", "#03200F"]),
    ("Deepsea", ["#E6FFFF", "#7AE6FF", "#1E9AD9", "#0B3F86", "#020A26"]),
    ("Electric", ["#FFFFFF", "#B8E4FF", "#4A9CFF", "#3A2AD9", "#0A0430"]),
    ("Spirit", ["#FFFFFF", "#E4D2FF", "#A17AF2", "#5A2EA8", "#16062E"]),
    ("Aura", ["#FFFDE8", "#FFE08A", "#7AF2C8", "#2A8AC2", "#081E3A"]),
    ("Heaven", ["#FFFFFF", "#FFF6DA", "#FFE0A8", "#D9B27A", "#5A4228"]),
    ("Romance", ["#FFF2F6", "#FFB8CE", "#F2668E", "#A81E4A", "#300614"]),
    ("Magic", ["#FFFFFF", "#FFA8F2", "#C24AF2", "#4A1EC2", "#0A0440"]),
    ("Stars And Stripes", ["#FFFFFF", "#F2F2F2", "#E63A3A", "#2A4AC2", "#0A1240"]),
    ("Tricolor", ["#FFF27A", "#FFD21E", "#4AC24A", "#E6301E", "#200A04"]),
    ("Enlightenment", ["#FFFFFF", "#FFF8E0", "#FFE7A0", "#F2B25A", "#7A4A1E"]),
    ("Radioactive", ["#F8FFD0", "#DAFF3A", "#7AE61E", "#2A7A0A", "#081E02"]),
    ("IR Vision", ["#FFFFFF", "#FFE84A", "#FF4A1E", "#A8128E", "#12043A"]),
    ("Lysergic", ["#FFF27A", "#3AFFB8", "#3A8AFF", "#E63AF2", "#3A0A2A"]),
    ("Rainbow", ["#FF3A3A", "#FFD23A", "#3AE65A", "#3A8AFF", "#A83AF2"]),
    ("RGB", ["#FFFFFF", "#FF2A2A", "#2AFF2A", "#2A4AFF", "#000000"]),
    ("Technicolor", ["#FFF2DA", "#FFB23A", "#E63A2A", "#1E8A9A", "#06222A"]),
    ("Chess", ["#FFFFFF", "#000000", "#FFFFFF", "#000000", "#FFFFFF"]),
    ("Pastel", ["#FFFFFF", "#FFE0EC", "#D2E8FF", "#D8F7DA", "#B8A8D2"]),
    ("Desert", ["#FFF6E0", "#F2D29A", "#D99A5A", "#8A5A2E", "#2E1A0A"]),
]
PAL_MENU = ["None", "One Color", "3-Color Gradient", "5-Color Gradient"] + [n for n, _ in PALETTES]


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


PAL_GLSL = "const vec3 GX_PAL[%d] = vec3[%d](%s);\n" % (
    len(PALETTES) * 5, len(PALETTES) * 5,
    ", ".join("vec3(%.4f, %.4f, %.4f)" % tuple(_lin(c) for c in _hex(h)) for _, cols in PALETTES for h in cols))

GLSL_GXL = PAL_GLSL + r"""
// Colourise value q_t (0 shadows .. 1 highlights) with menu index q_m (see PAL_MENU); q_c5 = custom colours
// highlights .. shadows (linear).
vec3 gx_pal(float q_t, int q_m, vec3 q_c0, vec3 q_c1, vec3 q_c2, vec3 q_c3, vec3 q_c4) {
    q_t = clamp(q_t, 0.0, 1.0);
    vec3 q_k[5];
    if (q_m == 1) return q_c0;
    if (q_m == 2) { q_k[0] = q_c0; q_k[1] = mix(q_c0, q_c2, 0.5); q_k[2] = q_c2; q_k[3] = mix(q_c2, q_c4, 0.5); q_k[4] = q_c4; }
    else if (q_m == 3) { q_k[0] = q_c0; q_k[1] = q_c1; q_k[2] = q_c2; q_k[3] = q_c3; q_k[4] = q_c4; }
    else { int q_b = clamp(q_m - 4, 0, %d) * 5; for (int q_i = 0; q_i < 5; ++q_i) q_k[q_i] = GX_PAL[q_b + q_i]; }
    float q_x = (1.0 - q_t) * 4.0; int q_i0 = int(floor(q_x)); float q_f = q_x - float(q_i0);
    if (q_i0 >= 4) return q_k[4];
    return mix(q_k[q_i0], q_k[q_i0 + 1], q_f);
}
// Transfer modes: 0 None (effect only) 1 Normal 2 Add 3 Multiply 4 Screen 5 Overlay 6 Soft Light 7 Hard Light
// 8 Color Dodge 9 Color Burn 10 Darken 11 Lighten 12 Difference 13 Exclusion 14 Hue 15 Saturation 16 Color
// 17 Luminosity. Base and effect are premultiplied linear; the effect is light (its alpha is its coverage).
float gx_lum3(vec3 q_c) { return dot(q_c, vec3(0.3, 0.59, 0.11)); }
vec3 gx_clipc(vec3 q_c) { float q_l = gx_lum3(q_c); float q_n = min(q_c.r, min(q_c.g, q_c.b)); float q_x = max(q_c.r, max(q_c.g, q_c.b));
    if (q_n < 0.0) q_c = q_l + (q_c - q_l) * q_l / max(q_l - q_n, 1e-5);
    if (q_x > 1.0) q_c = q_l + (q_c - q_l) * (1.0 - q_l) / max(q_x - q_l, 1e-5); return q_c; }
vec3 gx_setlum(vec3 q_c, float q_l) { return gx_clipc(q_c + (q_l - gx_lum3(q_c))); }
float gx_satv(vec3 q_c) { return max(q_c.r, max(q_c.g, q_c.b)) - min(q_c.r, min(q_c.g, q_c.b)); }
vec3 gx_setsat(vec3 q_c, float q_s) { float q_mn = min(q_c.r, min(q_c.g, q_c.b)); float q_d = gx_satv(q_c);
    return q_d > 1e-5 ? (q_c - q_mn) * q_s / q_d : vec3(0.0); }
vec3 gx_blend(vec3 q_b, vec3 q_s, int q_m) {
    if (q_m == 3) return q_b * q_s;
    if (q_m == 4) return q_b + q_s - q_b * q_s;
    if (q_m == 5) return mix(2.0 * q_b * q_s, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s), step(0.5, q_b));
    if (q_m == 6) { vec3 q_d = mix(((16.0 * q_b - 12.0) * q_b + 4.0) * q_b, sqrt(max(q_b, 0.0)), step(0.25, q_b));
        return mix(q_b - (1.0 - 2.0 * q_s) * q_b * (1.0 - q_b), q_b + (2.0 * q_s - 1.0) * (q_d - q_b), step(0.5, q_s)); }
    if (q_m == 7) return mix(2.0 * q_b * q_s, 1.0 - 2.0 * (1.0 - q_b) * (1.0 - q_s), step(0.5, q_s));
    if (q_m == 8) return min(q_b / max(1.0 - q_s, 1e-3), vec3(1.0));
    if (q_m == 9) return 1.0 - min((1.0 - q_b) / max(q_s, 1e-3), vec3(1.0));
    if (q_m == 10) return min(q_b, q_s);
    if (q_m == 11) return max(q_b, q_s);
    if (q_m == 12) return abs(q_b - q_s);
    if (q_m == 13) return q_b + q_s - 2.0 * q_b * q_s;
    if (q_m == 14) return gx_setlum(gx_setsat(q_s, gx_satv(q_b)), gx_lum3(q_b));
    if (q_m == 15) return gx_setlum(gx_setsat(q_b, gx_satv(q_s)), gx_lum3(q_b));
    if (q_m == 16) return gx_setlum(q_s, gx_lum3(q_b));
    if (q_m == 17) return gx_setlum(q_b, gx_lum3(q_s));
    return q_s;
}
vec4 gx_xfer(vec4 q_base, vec4 q_fx, int q_m) {
    if (q_m == 0) return q_fx;
    if (q_m == 2) return vec4(q_base.rgb + q_fx.rgb, clamp(q_base.a + q_fx.a * (1.0 - q_base.a), 0.0, 1.0));
    if (q_m == 1) return q_fx + q_base * (1.0 - clamp(q_fx.a, 0.0, 1.0));
    vec4 q_b = aurea_unpremultiply(q_base); vec4 q_s = aurea_unpremultiply(vec4(q_fx.rgb, max(q_fx.a, 1e-5)));
    float q_fa = clamp(q_fx.a, 0.0, 1.0);
    vec3 q_be = q_tosrgb(clamp(q_b.rgb, 0.0, 1.0)); vec3 q_se = q_tosrgb(clamp(q_s.rgb, 0.0, 1.0));
    vec3 q_r = q_tolin(clamp(gx_blend(q_be, q_se, q_m), 0.0, 1.0)) + max(q_b.rgb - 1.0, 0.0);
    vec3 q_mx = mix(q_s.rgb, q_r, q_b.a);
    return vec4(q_mx * q_fa + q_base.rgb * (1.0 - q_fa), q_fa + q_base.a * (1.0 - q_fa));
}
""".replace("%d", str(len(PALETTES) - 1))
lib.LIBS["gxl"] = GLSL_GXL
LIBS_L = LIBS + ("gxl",)
XFER = ["None", "Normal", "Add", "Multiply", "Screen", "Overlay", "Soft Light", "Hard Light", "Color Dodge",
        "Color Burn", "Darken", "Lighten", "Difference", "Exclusion", "Hue", "Saturation", "Color", "Luminosity"]


def GL():
    return Graph(libs=LIBS_L)


def pal_params(prefix="", label_pre="", default=0, gate=None, five=True):
    labels = ["Highlights", "Mid High", "Midtones", "Mid Low", "Shadows"]
    defs = ["#FFFFFF", "#FFE8A8", "#FFB04A", "#C2501E", "#3A0A00"]
    ps = [E(prefix + "colorize", label_pre + "Colorize", PAL_MENU, default)]
    for i, (lb, d) in enumerate(zip(labels, defs)):
        if not five and i in (1, 3):
            continue
        ps.append(C(f"{prefix}pc{i}", label_pre + lb, d))
    if gate:
        ps = [vis(p, *gate) for p in ps]
    return ps


def pal_call(t, prefix="", five=True):
    c = [f"{prefix}pc{i}.rgb" for i in range(5)]
    if not five:
        c[1] = f"mix({prefix}pc0.rgb, {prefix}pc2.rgb, 0.5)"
        c[3] = f"mix({prefix}pc2.rgb, {prefix}pc4.rgb, 0.5)"
    return f"gx_pal({t}, int({prefix}colorize + 0.5), {', '.join(c)})"
