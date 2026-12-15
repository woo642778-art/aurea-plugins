"""SX Blur+Sharpen / Distort (v3): counterparts of the Sapphire blur, sharpen and warp effects.

Control names, defaults, ranges and menus follow the public Sapphire AE documentation (interface facts only);
the maths is written independently. Units (assumption, see README): widths, lengths and amplitudes are in units
of 0.1 x layer width; positions use the Sapphire centred frame (sp()); frequencies count cycles across the layer
width. Every warp resamples with q_warp (sharp bicubic where the warp magnifies, anisotropic taps where it
minifies), honours Wrap X / Wrap Y and Filter, and blends through the Matte input (Blur Matte, Invert, Use).
"""
from lib import F, A, PT, C, B, E, LI
from qlib import Graph, gauss_stack, gauss_hv
from sx_common import LIBS, sp, rgb, mask_params, MASK_FN, opacity_param, fx as sx_fx


def G():
    return Graph(libs=LIBS)


def fx(slug, name, orig, cat, desc, params, passes, margin=0, presets=None):
    kw = {}
    if margin:
        kw["margin"] = margin
    if presets:
        kw["presets"] = presets
    return sx_fx(slug, name, orig, cat, desc, params, passes=passes, **kw)


def XY(pid, label, default):
    """Raw XY pair (not a position): offsets, scales, shifts."""
    return {"id": pid, "type": "point", "label": label, "default": list(default)}


WRAP = ["No", "Tile", "Reflect"]
EDGE = ["Transparent", "Repeat", "Reflect"]
FILTERS = ["Box", "Triangle", "Gauss"]


def matte_params(blur=True):
    ps = [LI("matteLayer", "Matte")]
    if blur:
        ps.append(F("blurMatte", "Blur Matte", 0, 0, 2))
    return ps + [B("invertMatte", "Invert Matte", False), E("matteUse", "Matte Use", ["Luma", "Alpha"], 0)]


def warp_tail(wx=2, wy=2):
    return [E("wrapX", "Wrap X", WRAP, wx), E("wrapY", "Wrap Y", WRAP, wy), B("filterOn", "Filter", True)] + \
        matte_params() + [opacity_param()]


DXP = r"""
vec2 dx_px(vec2 q_uv) { return aurea_layer_uv(q_uv) * aurea.layer.xy; }
vec2 dx_uv(vec2 q_p) { return aurea_uv_from_layer(q_p / aurea.layer.xy); }
vec2 dx_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
float dx_W() { return aurea.layer.x; }
// Sapphire unit: 0.1 x layer width, in layer px.
float dx_u(float q_v) { return q_v * 0.1 * aurea.layer.x; }
// Centred frame position (px, +Y up) of a layer px position, and back.
vec2 dx_cf(vec2 q_p) { return vec2(q_p.x - 0.5 * aurea.layer.x, 0.5 * aurea.layer.y - q_p.y); }
vec2 dx_fp(vec2 q_c) { return vec2(q_c.x + 0.5 * aurea.layer.x, 0.5 * aurea.layer.y - q_c.y); }
"""

MATTE = r"""
float dx_matte(vec2 uv) {
    if (!matteLayer_connected) return 1.0;
    vec2 q_l = aurea_layer_uv(uv);
    float q_r = blurMatte * 0.1;
    int q_n = q_r > 0.0005 ? 13 : 1;
    float q_acc = 0.0; float q_ws = 0.0;
    for (int q_k = 0; q_k < 13; ++q_k) {
        if (q_k >= q_n) break;
        float q_a = float(q_k) * 2.39996; float q_rr = q_r * sqrt(float(q_k) / 13.0);
        vec4 q_m = texture(matteLayer, q_l + vec2(cos(q_a), sin(q_a)) * q_rr * vec2(aurea.layer.y / max(aurea.layer.x, 1.0), 1.0));
        float q_v = int(matteUse + 0.5) == 1 ? q_m.a : sx_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
        float q_w = exp(-2.0 * float(q_k) / 13.0);
        q_acc += q_v * q_w; q_ws += q_w;
    }
    float q_v = clamp(q_acc / q_ws, 0.0, 1.0);
    return invertMatte > 0.5 ? 1.0 - q_v : q_v;
}
"""
MATTE_NB = MATTE.replace("float q_r = blurMatte * 0.1;", "float q_r = 0.0;")

FIN = r"""
// Blend the effect over the source by k and apply the Opacity menu (0 All Opaque, 1 Normal, 2 As Premult).
vec4 dx_fin(vec4 q_src, vec4 q_fx, float q_k) {
    vec4 q_r = mix(q_src, q_fx, clamp(q_k, 0.0, 1.0));
    int q_o = int(opacityMode + 0.5);
    if (q_o == 0) q_r.a = 1.0;
    else if (q_o == 2) q_r.a = max(q_r.a, clamp(sx_mx(q_r.rgb), 0.0, 1.0));
    return q_r;
}
"""

# Warp read in layer coordinates with per-axis wrap and the Filter switch (keep calls in uniform control flow).
WARP = r"""
vec4 dx_samp(vec2 q_l) {
    int q_wx = int(wrapX + 0.5); int q_wy = int(wrapY + 0.5);
    vec2 q_w = q_l;
    if (q_wx == 1) q_w.x = fract(q_w.x); else if (q_wx == 2) q_w.x = 1.0 - abs(1.0 - mod(q_w.x, 2.0));
    if (q_wy == 1) q_w.y = fract(q_w.y); else if (q_wy == 2) q_w.y = 1.0 - abs(1.0 - mod(q_w.y, 2.0));
    vec2 q_su = aurea_uv_from_layer(q_w);
    vec4 q_a = q_warp(aurea_source, q_su);
    vec2 q_ts = vec2(textureSize(aurea_source, 0));
    vec4 q_n = texture(aurea_source, (floor(q_su * q_ts) + 0.5) / q_ts);
    vec4 q_c = filterOn > 0.5 ? q_a : q_n;
    vec2 q_e = 0.5 / max(aurea.layer.xy, vec2(1.0));
    float q_in = 1.0;
    if (q_wx == 0) q_in *= smoothstep(-q_e.x, q_e.x, q_l.x) * smoothstep(-q_e.x, q_e.x, 1.0 - q_l.x);
    if (q_wy == 0) q_in *= smoothstep(-q_e.y, q_e.y, q_l.y) * smoothstep(-q_e.y, q_e.y, 1.0 - q_l.y);
    return q_c * q_in;
}
vec4 dx_sampp(vec2 q_p) { return dx_samp(q_p / aurea.layer.xy); }
"""

WARP_HEAD = DXP + MATTE + FIN + WARP

# Common colour finishing of the blur family: Brightness, Offset Darks, Mix With Source.
TONE = r"""
vec4 dx_tone(vec4 q_b, vec4 q_src, bool q_mono) {
    if (q_mono) q_b.rgb = vec3(sx_l(q_b.rgb));
    q_b.rgb = q_b.rgb * brightness + offsetDarks * 0.1 * q_b.a;
    q_b.rgb = max(q_b.rgb, 0.0);
    return mix(q_b, q_src, clamp(mixSrc, 0.0, 1.0));
}
"""


# ================================================================ Blur
def blur():
    g = G()
    # nominal radius R = Blur Amount units; equal-variance sigma for each filter shape
    rad = "(subpixel > 0.5 ? dx_u(blurAmt) : floor(dx_u(blurAmt) + 0.5))"
    fk = "int[3](0, 1, 2)[clamp(int(filterType + 0.5), 0, 2)]"
    sig = f"({rad} * ({fk} == 0 ? 0.5774 : ({fk} == 1 ? 0.4082 : 0.4)) * sqrt(max(blurRel.x, 0.0) * max(blurRel.y, 0.0)))"
    cons, ins = gauss_stack(g, "gs", sig, clamp_expr="softBorders < 0.5",
                            aspect="0.5 * log(max(blurRel.x, 0.01) / max(blurRel.y, 0.01))", prelude=DXP)
    final = cons + MATTE_NB + FIN + TONE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_b = gs_blur(uv);
    // Scale Opacity scales coverage; colour stays premultiplied with it
    float q_so = max(scaleOpacity, 0.0);
    float q_na = clamp(q_b.a * q_so, 0.0, 1.0);
    q_b = vec4(q_b.rgb * q_na / max(q_b.a, 1e-5), q_na);
    q_b = dx_tone(q_b, q_src, int(mode + 0.5) == 1);
    return dx_fin(q_src, q_b, dx_matte(uv));
}
"""
    params = [LI("matteLayer", "Matte"), E("mode", "Mode", ["Blur Color", "Blur Mono"], 0),
              F("blurAmt", "Blur Amount", 0.4, 0, 10), XY("blurRel", "Blur Rel", (1, 1)),
              F("brightness", "Brightness", 1, 0, 10), F("scaleOpacity", "Scale Opacity", 1, 0, 4),
              F("offsetDarks", "Offset Darks", 0, -4, 4), F("mixSrc", "Mix With Source", 0, 0, 1),
              E("filterType", "Filter", FILTERS, 2), B("subpixel", "Subpixel", True),
              B("invertMatte", "Invert Matte", False), E("matteUse", "Matte Use", ["Luma", "Alpha"], 0),
              B("softBorders", "Soft Borders", False), opacity_param()]
    presets = [{"id": "soft", "name": "Soft Focus", "set": {"blurAmt": 0.15, "mixSrc": 0.4, "brightness": 1.05}},
               {"id": "frost", "name": "Frosted Glass", "set": {"blurAmt": 0.8, "brightness": 1.1, "offsetDarks": 0.3}},
               {"id": "streak-h", "name": "Horizontal Smear", "set": {"blurAmt": 0.6, "blurRel": [2.5, 0.1]}},
               {"id": "mono", "name": "Mono Haze", "set": {"mode": 1, "blurAmt": 0.3}}]
    return fx("blur", "SX Blur", "S_Blur", "Blur+Sharpen",
              "Exact gaussian-family blur of any size: a 4-level resolution stack with the accumulated variance "
              "subtracted (no steps or ringing), independent X / Y extent (Blur Rel), Box / Triangle / Gauss "
              "filter by equal variance, colour or mono, brightness, opacity scale, offset darks, mix with source, "
              "soft (transparent) or clamped borders and a Matte input that limits where the blur shows.",
              params, g.final(final, ins), margin=600, presets=presets)


# ================================================================ Blur Directional (per-channel line kernels)
def blur_directional():
    g = G()
    head = DXP + r"""
vec2 bd_dir() { return vec2(cos(angle), -sin(angle)); }
vec3 bd_len() { return max(vec3(blurRed, blurGreen, blurBlue), 0.0) * dx_u(blurAmt); }
vec3 bd_sh() { return (vec3(shiftRed, shiftGreen, shiftBlue) + shift) * dx_u(1.0) * 0.5; }
float bd_off() { return clamp(bias, 0.0, 1.0) - 0.5; }
"""
    g.add(head + r"""
vec4 aurea_main(vec2 uv) {
    vec3 q_L = bd_len(); vec3 q_S = bd_sh();
    vec2 q_d = bd_dir();
    int q_em = int[3](0, 2, 1)[clamp(int(edgeMode + 0.5), 0, 2)];
    int q_f = clamp(int(filterType + 0.5), 0, 2);
    float q_j = q_jit0();
    vec4 q_acc = vec4(0.0); vec3 q_ws = vec3(0.0); float q_wa = 0.0;
    for (int q_i = 0; q_i < 32; ++q_i) {
        float q_t = (float(q_i) + q_j) / 32.0 - 0.5;
        float q_w = q_f == 0 ? 1.0 : (q_f == 1 ? 1.0 - 2.0 * abs(q_t) : exp(-18.0 * q_t * q_t));
        float q_tt = q_t + bd_off();
        vec4 q_r = sx_read(aurea_source, uv - aurea_px_to_uv(q_d * (q_tt * q_L.r + q_S.r)), q_em);
        vec4 q_g = sx_read(aurea_source, uv - aurea_px_to_uv(q_d * (q_tt * q_L.g + q_S.g)), q_em);
        vec4 q_b = sx_read(aurea_source, uv - aurea_px_to_uv(q_d * (q_tt * q_L.b + q_S.b)), q_em);
        q_acc += vec4(q_r.r, q_g.g, q_b.b, (q_r.a + q_g.a + q_b.a) / 3.0) * q_w; q_wa += q_w;
    }
    return q_acc / max(q_wa, 1e-6);
}""", "bd0", 1.0)
    for n, frac in ((1, 1.0 / 32.0), (2, 1.0 / 256.0)):
        inp = f"bd{n - 1}"
        jit = "q_jit0()" if n == 1 else "0.5"
        g.add(head + f"""
vec4 aurea_main(vec2 uv) {{
    vec3 q_L = bd_len() * {frac:.8f};
    vec2 q_d = bd_dir();
    float q_j = {jit};
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 8; ++q_i) {{
        float q_t = (float(q_i) + q_j) / 8.0 - 0.5;
        vec4 q_r = texture({inp}, uv - aurea_px_to_uv(q_d * q_t * q_L.r));
        vec4 q_g = texture({inp}, uv - aurea_px_to_uv(q_d * q_t * q_L.g));
        vec4 q_b = texture({inp}, uv - aurea_px_to_uv(q_d * q_t * q_L.b));
        q_acc += vec4(q_r.r, q_g.g, q_b.b, (q_r.a + q_g.a + q_b.a) / 3.0);
    }}
    return q_acc * 0.125;
}}""", f"bd{n}", 1.0, [inp])
    final = DXP + MATTE_NB + FIN + TONE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_b = dx_tone(texture(bd2, uv), q_src, false);
    return dx_fin(q_src, q_b, dx_matte(uv));
}
"""
    params = [LI("matteLayer", "Matte"), F("blurAmt", "Blur Amount", 0.4, 0, 10), A("angle", "Angle", 45, -3600, 3600),
              F("shift", "Shift", 0, -4, 4), F("bias", "Bias", 0.5, 0, 1),
              F("blurRed", "Blur Red", 1, 0, 4), F("blurGreen", "Blur Green", 1, 0, 4), F("blurBlue", "Blur Blue", 1, 0, 4),
              F("shiftRed", "Shift Red", 0, -4, 4), F("shiftGreen", "Shift Green", 0, -4, 4), F("shiftBlue", "Shift Blue", 0, -4, 4),
              F("brightness", "Brightness", 1, 0, 10), F("offsetDarks", "Offset Darks", 0, -8, 2),
              F("mixSrc", "Mix With Source", 0, 0, 1), E("edgeMode", "Edge Mode", EDGE, 2),
              E("filterType", "Filter", FILTERS, 0), B("invertMatte", "Invert Matte", False),
              E("matteUse", "Matte Use", ["Luma", "Alpha"], 0), B("softBorders", "Soft Borders", False), opacity_param()]
    presets = [{"id": "speed", "name": "Speed Streak", "set": {"blurAmt": 1.2, "angle": 0, "bias": 0.15, "filterType": 1}},
               {"id": "prism", "name": "Prism Smear", "set": {"blurRed": 1.4, "blurBlue": 0.6, "shiftRed": 0.15, "shiftBlue": -0.15}},
               {"id": "rain", "name": "Rain Streaks", "set": {"angle": -75, "blurAmt": 0.5, "filterType": 2}}]
    return fx("blur-directional", "SX Blur Directional", "S_BlurDirectional", "Blur+Sharpen",
              "Directional blur with independent length and shift per colour channel: 32 weighted taps (box, "
              "triangle or gauss) smeared by two jittered passes (2048 positions per channel), bias toward the "
              "leading or trailing side, global shift, edge mode, brightness, offset darks, mix and Matte input.",
              params, g.final(final, ["bd2"]), margin=600, presets=presets)


# ================================================================ Rack Defocus (polygon bokeh gather)
RD_PREP = DXP + r"""
vec4 aurea_main(vec2 uv) {
    int q_em = int[3](0, 2, 1)[clamp(int(edgeMode + 0.5), 0, 2)];
    vec4 q_c = sx_read(aurea_source, uv, q_em);
    vec4 q_s = aurea_unpremultiply(q_c);
    float q_g = max(useGamma, 0.1);
    vec3 q_v = pow(max(q_s.rgb, 0.0), vec3(1.0 / q_g));
    // highlights above the threshold are boosted before the blur so they open into bright discs
    vec3 q_h = max(q_v - hiThr, 0.0);
    q_v += q_h * boostHi * 4.0;
    if (int(mode + 0.5) == 1) q_v = vec3(sx_l(q_v));
    return vec4(q_v * q_c.a, q_c.a);
}
"""
RD_GATHER = DXP + r"""
float rd_rad() { return dx_u(defocusWidth); }
// polygon radius at angle q_th for a unit circumradius (n sides, Roundness 1 = circle)
float rd_poly(float q_th) {
    int q_s = clamp(int(shape + 0.5), 0, 5);
    if (q_s == 0) return 1.0;
    float q_n = float(q_s + 2);
    float q_seg = 6.2831853 / q_n;
    float q_x = mod(q_th - rotate + 1.5707963, q_seg) - 0.5 * q_seg;
    return mix(cos(0.5 * q_seg) / cos(q_x), 1.0, clamp(roundness, 0.0, 1.0));
}
float rd_noise(vec2 q_o) {
    if (lensNoise <= 0.0) return 1.0;
    vec2 q_p = q_o * vec2(noiseRelX, 1.0) * noiseFreq * 0.1;
    float q_n = q_noise(vec3(q_p, noiseSeed * 17.0)) * 0.6 + q_noise(vec3(q_p * 2.3, noiseSeed * 17.0 + 5.0)) * 0.4;
    return max(1.0 + lensNoise * q_n * 1.5, 0.0);
}
vec4 aurea_main(vec2 uv) {
    float q_R = rd_rad();
    if (q_R * aurea.layer.z < 0.6) return texture(rdb, uv);
    float q_j = q_jit0(); float q_ja = q_ign(gl_FragCoord.xy + vec2(17.0, 31.0)) * 6.2831853;
    vec2 q_an = vec2(1.0, max(relHeight, 0.01));
    vec3 q_ch = 1.0 + vec3(0.12, 0.0, -0.12) * chromaDist;
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_aa = 0.0; float q_wa = 0.0;
    for (int q_i = 0; q_i < 160; ++q_i) {
        float q_r = sqrt((float(q_i) + q_j) / 160.0);
        float q_th = float(q_i) * 2.3999632 + q_ja;
        float q_b = rd_poly(q_th);
        vec2 q_o = vec2(cos(q_th), sin(q_th)) * q_r * q_b;
        // Bokeh > 0 brightens the rim, < 0 the centre; Color Fringing tints rim red / centre blue
        float q_w = q_b * q_b * max(1.0 + bokeh * (q_r * q_r * 2.0 - 1.0), 0.0) * rd_noise(q_o);
        vec3 q_wc = q_w * max(vec3(1.0 + colorFringe * (q_r - 0.5), 1.0, 1.0 - colorFringe * (q_r - 0.5)), 0.0);
        vec2 q_px = q_o * q_R * q_an;
        float q_cr = texture(rdb, uv + aurea_px_to_uv(q_px * q_ch.r)).r;
        vec4 q_cg = texture(rdb, uv + aurea_px_to_uv(q_px));
        float q_cb = texture(rdb, uv + aurea_px_to_uv(q_px * q_ch.b)).b;
        q_acc += vec3(q_cr, q_cg.g, q_cb) * q_wc; q_ws += q_wc;
        q_aa += q_cg.a * q_w; q_wa += q_w;
    }
    return vec4(q_acc / max(q_ws, vec3(1e-6)), q_aa / max(q_wa, 1e-6));
}
"""
RD_FINAL = DXP + MASK_FN + FIN + TONE + r"""
float rd_poly2(float q_th) {
    int q_s = clamp(int(shape + 0.5), 0, 5);
    if (q_s == 0) return 1.0;
    float q_n = float(q_s + 2); float q_seg = 6.2831853 / q_n;
    float q_x = mod(q_th - rotate + 1.5707963, q_seg) - 0.5 * q_seg;
    return mix(cos(0.5 * q_seg) / cos(q_x), 1.0, clamp(roundness, 0.0, 1.0));
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    if (showShape > 0.5) {
        vec2 q_v = (dx_px(uv) - 0.5 * aurea.layer.xy) / vec2(1.0, max(relHeight, 0.01));
        float q_R = max(dx_u(defocusWidth), 1.0) * 4.0;
        float q_th = atan(q_v.y, q_v.x);
        float q_d = length(q_v) - q_R * rd_poly2(q_th);
        float q_in = 1.0 - smoothstep(-1.0, 1.0, q_d);
        float q_rr = clamp(length(q_v) / (q_R * rd_poly2(q_th)), 0.0, 1.0);
        return vec4(vec3(q_in * max(1.0 + bokeh * (q_rr * q_rr * 2.0 - 1.0), 0.0)), 1.0);
    }
    vec4 q_b = q_up(rdg, uv);
    if (gaussBlur > 0.0) q_b = q_up(rgv, uv);
    vec4 q_s = aurea_unpremultiply(q_b);
    float q_g = max(useGamma, 0.1);
    vec3 q_v = max(q_s.rgb, 0.0);
    // undo the highlight boost (soft compression above the threshold) and the gamma
    vec3 q_h = max(q_v - hiThr, 0.0);
    q_v -= q_h * (1.0 - 1.0 / (1.0 + boostHi * 4.0));
    q_v = pow(q_v, vec3(q_g));
    q_b = vec4(q_v * q_b.a, q_b.a);
    if (softBorders > 0.5) {
        vec2 q_l = aurea_layer_uv(uv); float q_e = max(dx_u(defocusWidth), 1.0) / aurea.layer.x;
        vec2 q_m = smoothstep(vec2(0.0), vec2(q_e, q_e * aurea.layer.x / aurea.layer.y), min(q_l, 1.0 - q_l));
        q_b *= q_m.x * q_m.y;
    }
    q_b = dx_tone(q_b, q_src, int(mode + 0.5) == 1);
    float q_t = clamp((dx_u(defocusWidth) * aurea.layer.z - 0.4) / 1.5, 0.0, 1.0);
    return dx_fin(q_src, mix(q_src, q_b, q_t), sx_mask(uv));
}
"""


def rack_defocus():
    g = G()
    g.add(RD_PREP, "rdp", 0.5)
    pre = gauss_hv(g, "rdb", "rdp", "defocusWidth * 0.1 * aurea.layer.x * 0.045 + 0.5", 0.5)
    g.add(RD_GATHER.replace("rdb", pre), "rdg", 0.5, [pre])
    gb = gauss_hv(g, "rg", "rdg", "gaussBlur * 0.1 * aurea.layer.x * 0.3", 0.5, active="gaussBlur > 0.0")
    final = RD_FINAL.replace("rgv", gb)
    params = ([E("mode", "Mode", ["Defocus Color", "Defocus Mono"], 0), F("defocusWidth", "Defocus Width", 0.088, 0, 2),
               F("relHeight", "Rel Height", 1, 0.01, 4),
               E("shape", "Shape", ["Circle", "3 sides", "4 sides", "5 sides", "6 sides", "7 sides"], 0),
               B("showShape", "Show Shape", False), F("roundness", "Roundness", 0, -1, 1), A("rotate", "Rotate", 0, -3600, 3600),
               F("bokeh", "Bokeh", 0, -1, 4), F("lensNoise", "Lens Noise", 0, 0, 2), F("noiseFreq", "Noise Freq", 40, 0.01, 400),
               F("noiseRelX", "Noise Freq Rel X", 1, 0.01, 10), F("noiseSeed", "Noise Seed", 0.123, 0, 100),
               F("gaussBlur", "Gauss Blur", 0, 0, 2), F("useGamma", "Use Gamma", 1, 0.1, 4),
               F("boostHi", "Boost Highlights", 0, 0, 10), F("hiThr", "Hilight Threshold", 0.9, 0, 2),
               F("chromaDist", "Chroma Distort", 0, -4, 4), F("colorFringe", "Color Fringing", 0, -4, 4),
               F("brightness", "Brightness", 1, 0, 10), F("offsetDarks", "Offset Darks", 0, -4, 4),
               F("mixSrc", "Mix With Source", 0, 0, 1), E("edgeMode", "Edge Mode", EDGE, 2),
               B("softBorders", "Soft Borders", False), opacity_param()] + mask_params("Mask"))
    presets = [{"id": "hex", "name": "Hex Iris", "set": {"shape": 4, "bokeh": 0.6, "boostHi": 2}},
               {"id": "cat-eye", "name": "Anamorphic Oval", "set": {"relHeight": 1.8, "bokeh": 0.8, "boostHi": 3}},
               {"id": "vintage", "name": "Vintage Lens", "set": {"lensNoise": 0.4, "colorFringe": 1.2, "chromaDist": 0.5, "bokeh": 1.2}},
               {"id": "creamy", "name": "Creamy Background", "set": {"defocusWidth": 0.2, "useGamma": 2.2, "bokeh": -0.3}}]
    return fx("rack-defocus", "SX Rack Defocus", "S_RackDefocus", "Blur+Sharpen",
              "Lens defocus gathered with 160 area-weighted samples per pixel over a circle or 3 to 7 sided iris "
              "with roundness and rotation, rim / centre weighting (Bokeh), textured lens noise, per-channel "
              "kernel size (Chroma Distort) and rim tint (Color Fringing), gamma-space blur, highlight boost with "
              "threshold, extra gaussian, aspect (Rel Height), shape preview, edge modes and Mask input.",
              params, g.final(final, ["rdg", gb]), margin=300, presets=presets)


# ================================================================ Z Blur (depth of field)
ZB = DXP + r"""
float zb_z(vec2 uv) {
    float q_d;
    if (zLayer_connected) {
        vec4 q_s = texture(zLayer, aurea_layer_uv(uv));
        q_d = int(zUse + 0.5) == 1 ? q_s.a : sx_l(q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0))) * q_s.a;
    } else q_d = 1.0 - aurea_layer_uv(uv).y;           // no Z buffer: bottom of frame is near
    // 0 = nearest, 1 = farthest
    return int(zType + 0.5) == 1 ? 1.0 - q_d : q_d;
}
// Circle of confusion radius (layer px) and sign (negative = in front of the focal plane).
float zb_coc(float q_z) {
    float q_x = q_z - focalDepth;
    float q_h = clamp(dof, 0.0, 1.0) * 0.5;
    float q_a = max(abs(q_x) - q_h, 0.0) / max(1.0 - q_h, 0.05);
    float q_rel = q_x < 0.0 ? widthNear : widthFar;
    return dx_u(blurWidth) * clamp(q_a, 0.0, 1.0) * max(q_rel, 0.0) * sign(q_x);
}
"""
ZB_COL = DXP + r"""
vec4 aurea_main(vec2 uv) { return q_down(aurea_source, uv); }
"""
ZB_COC = ZB + r"""
vec4 aurea_main(vec2 uv) { float q_z = zb_z(uv); float q_c = zb_coc(q_z); return vec4(abs(q_c), q_z, q_c < 0.0 ? 1.0 : 0.0, 1.0); }
"""
ZB_TILE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(zc);
    float q_m = 0.0;
    for (int q_y = 0; q_y < 4; ++q_y) for (int q_x = 0; q_x < 4; ++q_x)
        q_m = max(q_m, texture(zc, uv + (vec2(float(q_x), float(q_y)) - 1.5) * q_t).r);
    return vec4(q_m, 0.0, 0.0, 1.0);
}
"""


def _zb_dilate(src, axis):
    return DXP + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = q_texel({src}) * {axis};
    float q_mx = dx_u(blurWidth) * max(max(widthNear, widthFar), 0.0) * max(max(blurRel.x, blurRel.y), 0.0);
    int q_n = int(min(ceil(q_mx * aurea.layer.z * 0.125) + 1.0, 48.0));
    float q_m = texture({src}, uv).r;
    for (int q_i = 1; q_i <= 48; ++q_i) {{
        if (q_i > q_n) break;
        q_m = max(q_m, max(texture({src}, uv + q_t * float(q_i)).r, texture({src}, uv - q_t * float(q_i)).r));
    }}
    return vec4(q_m, 0.0, 0.0, 1.0);
}}"""


ZB_GATHER = DXP + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_rel = max(blurRel, vec2(0.0));
    float q_R = texture(zdv, uv).r * max(q_rel.x, q_rel.y);
    vec4 q_cc = texture(zc, uv); float q_c0 = q_cc.r; float q_d0 = q_cc.g;
    vec4 q_col = texture(zs, uv);
    float q_tp = 2.0 / max(aurea.layer.z, 1e-3);
    if (q_R < q_tp * 0.5) return q_col;
    bool q_interp = int(layerMode + 0.5) == 1;
    float q_sa = 3.14159265 * q_R * q_R / 128.0;
    float q_wb = q_tp * q_tp / (3.14159265 * max(q_c0 * q_c0, q_tp * q_tp));
    vec4 q_bg = q_col * q_wb;
    vec4 q_fg = vec4(0.0); float q_wf = 0.0;
    float q_j = q_jit0(); float q_ja = q_ign(gl_FragCoord.xy + vec2(19.0, 7.0)) * 6.2831853;
    vec2 q_sc2 = q_rel / max(max(q_rel.x, q_rel.y), 1e-4);
    for (int q_i = 0; q_i < 128; ++q_i) {
        float q_r = sqrt((float(q_i) + q_j) / 128.0) * q_R;
        float q_th = float(q_i) * 2.3999632 + q_ja;
        vec2 q_su = uv + aurea_px_to_uv(vec2(cos(q_th), sin(q_th)) * q_r * q_sc2);
        vec4 q_sc = texture(zc, q_su);
        // near samples (smaller z) with a larger CoC spill over the pixel; Interp softens the layer split
        float q_nd = q_interp ? smoothstep(0.0, 0.04, q_d0 - q_sc.g) : step(0.002, q_d0 - q_sc.g);
        bool q_near = q_nd > 0.5 && q_sc.r > q_c0;
        float q_ce = q_near ? q_sc.r : min(q_sc.r, q_c0);
        float q_cov = clamp((q_ce - q_r) / q_tp + 0.5, 0.0, 1.0);
        float q_w = q_cov * q_sa / (3.14159265 * max(q_ce * q_ce, q_tp * q_tp));
        vec4 q_s = texture(zs, q_su);
        if (q_near) { q_fg += q_s * q_w; q_wf += q_w; } else { q_bg += q_s * q_w; q_wb += q_w; }
    }
    vec4 q_b = q_bg / max(q_wb, 1e-6);
    if (q_wf > 1e-5) q_b = mix(q_b, q_fg / q_wf, clamp(q_wf, 0.0, 1.0));
    return q_b;
}
"""
ZB_FG = DXP + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_rel = max(blurRel, vec2(0.0));
    float q_R = texture(zdv, uv).r * max(q_rel.x, q_rel.y);
    vec4 q_cc = texture(zc, uv);
    float q_tp = 2.0 / max(aurea.layer.z, 1e-3);
    if (q_R < q_tp * 0.5) return vec4(0.0, 0.0, 0.0, 1.0);
    float q_sa = 3.14159265 * q_R * q_R / 48.0;
    float q_wf = 0.0;
    vec2 q_sc2 = q_rel / max(max(q_rel.x, q_rel.y), 1e-4);
    float q_j = q_jit0(); float q_ja = q_ign(gl_FragCoord.xy + vec2(3.0, 41.0)) * 6.2831853;
    for (int q_i = 0; q_i < 48; ++q_i) {
        float q_r = sqrt((float(q_i) + q_j) / 48.0) * q_R;
        float q_th = float(q_i) * 2.3999632 + q_ja;
        vec4 q_sc = texture(zc, uv + aurea_px_to_uv(vec2(cos(q_th), sin(q_th)) * q_r * q_sc2));
        if (q_sc.g < q_cc.g - 0.002 && q_sc.r > q_cc.r) {
            float q_cov = clamp((q_sc.r - q_r) / q_tp + 0.5, 0.0, 1.0);
            q_wf += q_cov * q_sa / (3.14159265 * max(q_sc.r * q_sc.r, q_tp * q_tp));
        }
    }
    return vec4(clamp(q_wf, 0.0, 1.0), 0.0, 0.0, 1.0);
}
"""
ZB_FINAL = ZB + FIN + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    float q_z = zb_z(uv);
    float q_coc = zb_coc(q_z);
    int q_show = int(show + 0.5);
    vec4 q_b = q_up(zg, uv);
    float q_t = max(smoothstep(0.6, 2.2, abs(q_coc) * aurea.layer.z), q_up(zf, uv).r);
    vec4 q_r = mix(q_o, max(q_b, vec4(0.0)), q_t);
    // fog by depth
    float q_fog = clamp(mix(fogNear, fogFar, q_z), 0.0, 1.0);
    q_r.rgb = mix(q_r.rgb, fogColor.rgb * q_r.a, q_fog);
    if (q_show == 1) {
        float q_in = 1.0 - smoothstep(0.0, 1.5, abs(q_coc) * aurea.layer.z);
        q_r.rgb = mix(q_r.rgb * 0.35, q_r.rgb * 0.6 + vec3(0.0, 0.55, 0.2) * q_r.a, q_in);
    } else if (q_show == 2) {
        float q_v = clamp(abs(q_coc) / max(dx_u(blurWidth), 1e-3), 0.0, 1.0);
        q_r = vec4(q_coc < 0.0 ? vec3(q_v, q_v * 0.4, 0.0) : vec3(0.0, q_v * 0.4, q_v), 1.0) + vec4(vec3(q_z * 0.15), 0.0);
    }
    if (softBorders > 0.5) {
        vec2 q_l = aurea_layer_uv(uv); float q_e = max(dx_u(blurWidth), 1.0) / aurea.layer.x;
        vec2 q_m = smoothstep(vec2(0.0), vec2(q_e, q_e * aurea.layer.x / aurea.layer.y), min(q_l, 1.0 - q_l));
        q_r *= q_m.x * q_m.y;
    }
    return dx_fin(q_o, q_r, 1.0);
}
"""


def z_blur():
    g = G()
    g.add(ZB_COL, "zs", 0.5)
    g.add(ZB_COC, "zc", 0.5)
    g.add(ZB_TILE, "zt", 0.125, ["zc"])
    g.add(_zb_dilate("zt", "vec2(1.0, 0.0)"), "zdh", 0.125, ["zt"])
    g.add(_zb_dilate("zdh", "vec2(0.0, 1.0)"), "zdv", 0.125, ["zdh"])
    g.add(ZB_GATHER, "zg", 0.5, ["zdv", "zc", "zs"])
    g.add(ZB_FG, "zf", 0.5, ["zdv", "zc"])
    params = [LI("zLayer", "Z Buffer"), F("focalDepth", "Focal Depth", 0, -1, 2), F("dof", "Depth Of Field", 0.1, 0, 1),
              F("blurWidth", "Blur Width", 0.168, 0, 2), XY("blurRel", "Blur Rel", (1, 1)),
              E("zType", "Z Buffer Type", ["Black is Near", "White is Near"], 1),
              E("show", "Show", ["Result", "In Focus Zone", "Layers"], 0), E("layerMode", "Layer Mode", ["Comp", "Interp"], 1),
              F("widthNear", "Width Rel Near", 1, 0, 4), F("widthFar", "Width Rel Far", 1, 0, 4),
              F("fogNear", "Fog Near", 0, 0, 1), F("fogFar", "Fog Far", 0, 0, 1), C("fogColor", "Fog Color", rgb(0.5, 0.5, 0.5)),
              E("zUse", "Zbuffer Use", ["Luma", "Alpha"], 0), B("softBorders", "Soft Borders", False), opacity_param()]
    presets = [{"id": "macro", "name": "Macro Shallow", "set": {"dof": 0.03, "blurWidth": 0.3}},
               {"id": "far-fog", "name": "Far Fog", "set": {"fogFar": 0.5, "fogColor": "#B8C4D0", "focalDepth": 0.1}},
               {"id": "bg-only", "name": "Background Only", "set": {"widthNear": 0, "focalDepth": 0.0, "dof": 0.2}}]
    return fx("z-blur", "SX Z Blur", "S_ZBlur", "Blur+Sharpen",
              "Depth of field from a Z Buffer input (black or white near, luma or alpha; a vertical ramp when "
              "absent): per-pixel circle of confusion from focal depth and depth of field, separate near / far "
              "widths, tile-max dilation and a 128-sample scatter-as-gather lens blur with separate foreground "
              "and background layers (Comp / Interp split), anisotropic Blur Rel, depth fog and focus-zone and "
              "layer views.",
              params, g.final(ZB_FINAL, ["zg", "zf"]), margin=300, presets=presets)


# ================================================================ Sharpen (multi-band)
def sharpen():
    g = G()
    sm = "smallSize * 0.1 * aurea.layer.x"
    wd = "sharpWidth * 0.1 * aurea.layer.x"
    b1 = gauss_hv(g, "s1", "aurea_source", f"max({sm} * 0.4, 0.4)", 1.0)
    b2 = gauss_hv(g, "s2", b1, f"sqrt(max(pow(max({sm}, 0.8), 2.0) - pow(max({sm} * 0.4, 0.4), 2.0), 0.0))", 1.0)
    b3 = gauss_hv(g, "s3", b2, f"sqrt(max(pow(max({wd} * 0.35, 1.6), 2.0) - pow(max({sm}, 0.8), 2.0), 0.0))", 0.5, src_scale=1.0)
    b4 = gauss_hv(g, "s4", b3, f"sqrt(max(pow(max({wd}, 3.2), 2.0) - pow(max({wd} * 0.35, 1.6), 2.0), 0.0))", 0.5, src_scale=0.5)
    final = DXP + MASK_FN + FIN + f"""
vec3 sh_e(vec4 q_c) {{ return q_tosrgb(clamp(aurea_unpremultiply(q_c).rgb, 0.0, 1.0)); }}
// soft coring: small differences (noise) are left alone, edges pass
vec3 sh_core(vec3 q_d, float q_k) {{ vec3 q_a = q_d * q_d; return q_d * q_a / (q_a + q_k * q_k + 1e-9); }}
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_e0 = sh_e(q_src);
    vec3 q_e1 = sh_e(texture({b1}, uv)); vec3 q_e2 = sh_e(texture({b2}, uv));
    vec3 q_e3 = sh_e(q_up({b3}, uv)); vec3 q_e4 = sh_e(q_up({b4}, uv));
    bool q_fast = int(quality + 0.5) == 1;
    float q_k = edgeThr * 0.12;
    vec3 q_d = (q_e0 - q_e1) * scaleTiny + (q_e1 - q_e2) * scaleSmall + (q_e2 - q_e3) * scaleMedium
             + (q_fast ? vec3(0.0) : (q_e3 - q_e4) * scaleLarge);
    // edge gate from the large-scale contrast: detail is sharpened where structure exists
    float q_edge = length(q_e2 - q_e4);
    float q_g = q_fast ? 1.0 : smoothstep(q_k * 0.15, q_k * 0.6 + 1e-4, q_edge);
    q_d = sh_core(q_d, q_k * 0.15) * mix(1.0, q_g, clamp(edgeThr * 3.0, 0.0, 1.0));
    float q_dl = sx_l(q_d);
    q_d = vec3(q_dl) * sharpLuma + (q_d - vec3(q_dl)) * sharpChroma;
    q_d *= vec3(sharpRed, sharpGreen, sharpBlue) * sharpAmp * 0.4;
    // soft overshoot limit: large boosts saturate instead of ringing into dark or bright halos
    q_d = q_d / (1.0 + abs(q_d) * 3.0);
    vec3 q_r = q_e0 + q_d;
    vec3 q_lin = aurea_unpremultiply(q_src).rgb;
    vec4 q_o = vec4((q_tolin(clamp(q_r, 0.0, 1.0)) + max(q_lin - 1.0, 0.0)) * q_src.a, q_src.a);
    return dx_fin(q_src, q_o, sx_mask(uv));
}}
"""
    params = ([E("quality", "Quality", ["Best", "Fast"], 0), F("sharpAmp", "Sharpen Amp", 1, -4, 20),
               F("edgeThr", "Edge Threshold", 0.15, 0, 2), F("smallSize", "Small Detail Size", 0.01, 0, 0.2),
               F("scaleTiny", "Scale Tiny Details", 3, 0, 10), F("scaleSmall", "Scale Small Details", 1.5, 0, 10),
               F("scaleMedium", "Scale Medium Details", 1, 0, 10), F("scaleLarge", "Scale Large Details", 2, 0, 10),
               F("sharpWidth", "Sharpen Width", 0.112, 0, 1), F("sharpLuma", "Sharpen Luma", 1, 0, 4),
               F("sharpChroma", "Sharpen Chroma", 1, 0, 4), F("sharpRed", "Sharpen Red", 1, -4, 4),
               F("sharpGreen", "Sharpen Green", 1, -4, 4), F("sharpBlue", "Sharpen Blue", 1, -4, 4), opacity_param()]
              + mask_params("Mask"))
    presets = [{"id": "crisp", "name": "Crisp Detail", "set": {"sharpAmp": 1.6, "scaleLarge": 0.5}},
               {"id": "clarity", "name": "Clarity", "set": {"scaleTiny": 0.5, "scaleSmall": 0.8, "scaleLarge": 4}},
               {"id": "luma", "name": "Luma Only", "set": {"sharpChroma": 0}}]
    return fx("sharpen", "SX Sharpen", "S_Sharpen", "Blur+Sharpen",
              "Multi-band sharpening: the image is split into tiny, small, medium and large detail bands by a "
              "chain of exact gaussians (Small Detail Size and Sharpen Width set the band edges), each band "
              "scaled separately, soft coring and an edge gate (Edge Threshold) keep noise and flat areas clean, "
              "luma / chroma and per-channel amounts, Best or Fast quality and Mask input.",
              params, g.final(final, [b1, b2, b3, b4]), margin=64, presets=presets)


# ================================================================ Shake
SHAKE = DXP + MASK_FN + FIN + WARP + r"""
float sk_h(float q_x, float q_k) { return q_hash3(vec3(q_x, q_k * 7.31, seed * 13.7 + 0.5)).x * 2.0 - 1.0; }
float sk_n(float q_t, float q_k) {
    return q_noise(vec3(q_t, q_k * 7.31, seed * 1.37 + 0.5)) * 0.75 + q_noise(vec3(q_t * 2.07, q_k * 7.31 + 3.7, seed * 1.37)) * 0.25;
}
// One random channel: Normal = smooth noise, Twitchy = rare bursts between still spells, Jumpy = held random jumps.
float sk_rand(float q_t, float q_k) {
    int q_s = int(style + 0.5);
    float q_d = sk_n(q_t * 0.12, q_k + 40.0) * drift * 1.5;
    if (q_s == 0) return mix(sk_n(q_t, q_k), q_d, drift * 0.5);
    float q_tf = q_t / max(frequency, 1e-3) * max(twitchFreq, 1e-3);
    float q_seg = floor(q_tf); float q_f = q_tf - q_seg;
    float q_on = step(clamp(stillness, 0.0, 1.0), sk_h(q_seg, q_k + 90.0) * 0.5 + 0.5);
    if (q_s == 1) return sk_n(q_t * 2.0, q_k) * q_on * sin(3.14159265 * q_f) * 1.6 + q_d;
    float q_j = floor(q_t);
    float q_v = sk_h(q_j, q_k) * step(clamp(stillness, 0.0, 1.0) * 0.7, sk_h(q_j, q_k + 50.0) * 0.5 + 0.5);
    return q_v + q_d;
}
float sk_ch(float q_t, float q_ra, float q_rf, float q_wa, float q_wf, float q_ph, float q_k) {
    float q_tt = q_t * max(frequency, 0.0);
    return q_ra * sk_rand(q_tt * q_rf, q_k) + q_wa * sin(6.2831853 * (q_t * q_wf + q_ph / 360.0));
}
// Sample of the shaken image for time q_t, channel time offset q_po and amplitude q_am (in layer px space).
vec4 sk_frame(vec2 q_p, float q_t, float q_am, float q_ci) {
    float q_x = sk_ch(q_t, xRandAmp, xRandFreq, xWaveAmp, xWaveFreq, xPhase + phase, 1.0);
    float q_y = sk_ch(q_t, yRandAmp, yRandFreq, yWaveAmp, yWaveFreq, yPhase + phase, 2.0);
    float q_z = sk_ch(q_t, zRandAmp, zRandFreq, zWaveAmp, zWaveFreq, zPhase + phase, 3.0);
    float q_r = sk_ch(q_t, tiltRandAmp, tiltRandFreq, tiltWaveAmp, tiltWaveFreq, tiltPhase + phase, 4.0);
    float q_bias = 1.0 / (1.0 + max(centerBias, 0.0));
    float q_zd = max(zDist, 0.001);
    vec2 q_off = vec2(q_x, q_y) * amplitude * q_am * dx_u(1.0) * q_bias / q_zd;
    if (rgbRand > 0.0 && q_ci >= 0.0)
        q_off += vec2(sk_n(q_t * rgbFreq, 20.0 + q_ci), sk_n(q_t * rgbFreq, 30.0 + q_ci)) * rgbRand * dx_u(0.1);
    if (flipV > 0.5) q_off.y = -q_off.y;
    float q_zoom = exp(q_z * amplitude * q_am * 0.25 / q_zd);
    float q_rot = radians(q_r * amplitude * q_am * 10.0 * q_bias);
    vec2 q_c = 0.5 * aurea.layer.xy;
    vec2 q_v = dx_rot(q_p - q_c - vec2(q_off.x, -q_off.y), -q_rot) / q_zoom;
    return dx_sampp(q_c + q_v);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    float q_fps = aurea.time.x > 0.05 ? clamp(aurea.time.y / aurea.time.x, 12.0, 120.0) : 30.0;
    int q_n = moBlur > 0.5 && moBlurLen > 0.0 ? 10 : 1;
    float q_j = q_jit0();
    vec3 q_am = vec3(redAmp, greenAmp, blueAmp);
    vec3 q_ph = vec3(redPhase, greenPhase, bluePhase) / 360.0;
    bool q_split = abs(q_am.r - q_am.g) + abs(q_am.b - q_am.g) + abs(q_ph.r - q_ph.g) + abs(q_ph.b - q_ph.g) + rgbRand > 1e-4;
    vec4 q_acc = vec4(0.0);
    for (int q_i = 0; q_i < 10; ++q_i) {
        if (q_i >= q_n) break;
        float q_dt = q_n > 1 ? ((float(q_i) + q_j) / float(q_n) - 0.5) * moBlurLen / q_fps : 0.0;
        float q_t = aurea.time.x + q_dt;
        if (q_split) {
            vec4 q_r = sk_frame(q_p, q_t + q_ph.r / max(frequency, 0.05), q_am.r, 0.0);
            vec4 q_g = sk_frame(q_p, q_t + q_ph.g / max(frequency, 0.05), q_am.g, 1.0);
            vec4 q_b = sk_frame(q_p, q_t + q_ph.b / max(frequency, 0.05), q_am.b, 2.0);
            q_acc += vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a)));
        } else q_acc += sk_frame(q_p, q_t, q_am.g, -1.0);
    }
    vec4 q_r = q_acc / float(q_n);
    float q_m = sx_mask(uv);
    if (int(applyMask + 0.5) == 1) {
        // Pre-effect: only the masked part of the image is shaken, the rest stays in place
        return dx_fin(q_src, q_r * q_m + q_src * (1.0 - q_m) * (1.0 - q_r.a * q_m), 1.0);
    }
    return dx_fin(q_src, q_r, q_m);
}
"""


def shake():
    def ch(p, word, ra, rf=1.0):
        return [F(p + "RandAmp", f"{word} Rand Amp", ra, 0, 10), F(p + "RandFreq", f"{word} Rand Freq", rf, 0, 20),
                F(p + "WaveAmp", f"{word} Wave Amp", 0, 0, 10), F(p + "WaveFreq", f"{word} Wave Freq", 0.5, 0, 20),
                F(p + "Phase", f"{word} Phase", 0, -3600, 3600)]
    params = ([E("style", "Style", ["Normal", "Twitchy", "Jumpy"], 0),
               E("applyMask", "Apply Mask", ["Post-effect", "Pre-effect"], 0),
               F("amplitude", "Amplitude", 1, 0, 20), F("frequency", "Frequency", 8, 0, 60), F("phase", "Phase", 0, -3600, 3600),
               F("stillness", "Stillness", 0.7, 0, 1), F("twitchFreq", "Twitch Frequency", 2, 0, 30),
               F("drift", "Drift", 0.3, 0, 1), F("centerBias", "Center Bias", 0, 0, 10), F("zDist", "Z Dist", 1, 0.001, 10),
               B("moBlur", "Motion Blur", False), F("moBlurLen", "Mo Blur Length", 1, 0, 4), F("seed", "Seed", 0, 0, 1000),
               E("wrapX", "Wrap X", WRAP, 2), E("wrapY", "Wrap Y", WRAP, 2), B("filterOn", "Filter", True)]
              + ch("x", "X", 0.2) + ch("y", "Y", 0.1) + ch("z", "Z", 0) + ch("tilt", "Tilt", 0)
              + [F("redAmp", "Red Amplitude", 1, 0, 4), F("greenAmp", "Green Amplitude", 1, 0, 4),
                 F("blueAmp", "Blue Amplitude", 1, 0, 4), F("redPhase", "Red Phase", 0, -3600, 3600),
                 F("greenPhase", "Green Phase", 0, -3600, 3600), F("bluePhase", "Blue Phase", 0, -3600, 3600),
                 F("rgbRand", "RGB Randomness", 0, 0, 10), F("rgbFreq", "RGB Frequency", 2, 0, 30), opacity_param()]
              + mask_params("Mask") + [B("flipV", "Flip Shake Vertically", False)])
    presets = [{"id": "handheld", "name": "Handheld", "set": {"frequency": 2, "amplitude": 0.6, "tiltRandAmp": 0.1, "zRandAmp": 0.05}},
               {"id": "impact", "name": "Impact Hit", "set": {"style": 2, "frequency": 18, "amplitude": 1.6, "moBlur": True}},
               {"id": "nervous", "name": "Nervous Twitch", "set": {"style": 1, "twitchFreq": 4, "stillness": 0.5}},
               {"id": "rgb-split", "name": "RGB Split Shake", "set": {"redAmp": 1.4, "blueAmp": 0.6, "rgbRand": 1}}]
    return fx("shake", "SX Shake", "S_Shake", "Distort",
              "Camera shake with Normal (smooth noise), Twitchy (bursts between still spells) and Jumpy (held "
              "random jumps) styles; random and wave components for X, Y, Z (zoom) and Tilt with their own "
              "frequencies and phases, drift, centre bias, Z distance, per-channel amplitude, phase and "
              "randomness for colour separation, sub-frame motion blur, wrap modes and pre- or post-effect Mask.",
              params, G().final(SHAKE), margin=100, presets=presets)


# ================================================================ Distort / Distort RGB
DIST_PREP = DXP + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_l = clamp(aurea_layer_uv(uv), vec2(0.0), vec2(1.0));
    vec4 q_s = lensLayer_connected ? texture(lensLayer, q_l) : q_down(aurea_source, aurea_uv_from_layer(q_l));
    float q_h = sx_l(q_tosrgb(clamp(aurea_unpremultiply(q_s).rgb, 0.0, 1.0))) * q_s.a;
    return vec4(vec3(q_h), 1.0);
}
"""


def _dist_final(rgb_mode, db, dfn):
    disp = r"""
vec2 ds_disp(vec2 uv) {
    float q_s = max(blurLens * 0.1 * aurea.layer.x * 0.25 + 0.5, 1.0);
    vec2 q_ex = aurea_px_to_uv(vec2(q_s * 0.5, 0.0)); vec2 q_ey = aurea_px_to_uv(vec2(0.0, q_s * 0.5));
    vec2 q_g = vec2(texture(DB, uv + q_ex).r - texture(DB, uv - q_ex).r, texture(DB, uv + q_ey).r - texture(DB, uv - q_ey).r) / q_s;
    if (fine > 0.5) {
        float q_f = max(q_s * 0.25, 1.0);
        vec2 q_fx = aurea_px_to_uv(vec2(q_f * 0.5, 0.0)); vec2 q_fy = aurea_px_to_uv(vec2(0.0, q_f * 0.5));
        q_g += vec2(texture(DF, uv + q_fx).r - texture(DF, uv - q_fx).r, texture(DF, uv + q_fy).r - texture(DF, uv - q_fy).r) / q_f * 0.5;
    }
    // slope x sigma is ~scale-free; Amount 1 moves a hard edge by about 0.06 of the layer width
    vec2 q_d = dx_rot(q_g * q_s, rotWarp) * amount * aurea.layer.x * 0.09 * max(amountRel, vec2(0.0));
    if (maskLens > 0.5 || int(applyMask + 0.5) == 1) q_d *= dx_matte(uv);
    return q_d;
}
""".replace("DB", db).replace("DF", dfn)
    if rgb_mode:
        body = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_d = ds_disp(uv);
    vec2 q_p = dx_px(uv);
    vec4 q_r = dx_sampp(q_p - q_d * warpRed);
    vec4 q_g = dx_sampp(q_p - q_d * warpGreen);
    vec4 q_b = dx_sampp(q_p - q_d * warpBlue);
    vec4 q_c = vec4(q_r.r, q_g.g, q_b.b, max(q_g.a, max(q_r.a, q_b.a)));
    return dx_fin(q_src, q_c, maskLens > 0.5 ? 1.0 : dx_matte(uv));
}
"""
    else:
        body = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_d = ds_disp(uv);
    vec4 q_c = dx_sampp(dx_px(uv) - q_d);
    bool q_pre = int(applyMask + 0.5) == 1 || maskLens > 0.5;
    return dx_fin(q_src, q_c, q_pre ? 1.0 : dx_matte(uv));
}
"""
    return WARP_HEAD + disp + body


def _distort(rgb_mode):
    g = G()
    g.add(DIST_PREP, "dp", 0.5)
    db = gauss_hv(g, "db", "dp", "blurLens * 0.1 * aurea.layer.x * 0.25 + 0.5", 0.5)
    dfn = gauss_hv(g, "df", "dp", "max(blurLens * 0.1 * aurea.layer.x * 0.0625, 0.5)", 0.5, active="fine > 0.5")
    head = [LI("lensLayer", "Lens")]
    tail = [F("blurLens", "Blur Lens", 0.4, 0, 4), A("rotWarp", "Rotate Warp Dir", 0, -3600, 3600)]
    tail2 = [XY("amountRel", "Amount Rel", (1, 1))] + warp_tail()
    if rgb_mode:
        params = (head + [F("amount", "Amount", 1, -10, 10)] + tail
                  + [F("warpRed", "Warp Red", 0.5, -4, 4), F("warpGreen", "Warp Green", 0.75, -4, 4),
                     F("warpBlue", "Warp Blue", 1, -4, 4)] + tail2
                  + [B("fine", "Fine", False), B("maskLens", "Mask Lens", False),
                     E("applyMask", "Apply Mask", ["Post-effect", "Pre-effect"], 0)])
        presets = [{"id": "prism", "name": "Prism Glass", "set": {"amount": 1.6, "warpRed": 0.2, "warpBlue": 1.4}},
                   {"id": "oil", "name": "Oily Film", "set": {"blurLens": 0.15, "fine": True}}]
        return fx("distort-rgb", "SX Distort RGB", "S_DistortRGB", "Distort",
                  "Refraction through the luminance of a Lens input (the source itself when none is connected): "
                  "the lens is smoothed by an exact gaussian (Blur Lens, optional Fine detail), its gradient "
                  "displaces red, green and blue by their own amounts for colour separation, with warp direction "
                  "rotation, X / Y amount, wrap modes, filter and Matte input.",
                  params, g.final(_dist_final(True, db, dfn), [db, dfn]), margin=200, presets=presets)
    params = (head + [E("applyMask", "Apply Mask", ["Post-effect", "Pre-effect"], 0), B("maskLens", "Mask Lens", False),
                      F("amount", "Amount", 1, -10, 10), B("fine", "Fine", False)] + tail + tail2)
    presets = [{"id": "glass", "name": "Bumpy Glass", "set": {"blurLens": 0.15, "amount": 1.5}},
               {"id": "heat", "name": "Heat Shimmer", "set": {"blurLens": 0.05, "amount": 0.4, "amountRel": [0.3, 1]}},
               {"id": "emboss-warp", "name": "Deep Refraction", "set": {"amount": 3, "blurLens": 0.8}}]
    return fx("distort", "SX Distort", "S_Distort", "Distort",
              "Refraction through the luminance of a Lens input (the source itself when none is connected): the "
              "lens is smoothed by an exact gaussian (Blur Lens, optional Fine detail band), its gradient "
              "displaces the image, rotated by Rotate Warp Dir and scaled per axis; wrap modes, filter switch, "
              "Matte input applied before (lens) or after the warp.",
              params, g.final(_dist_final(False, db, dfn), [db, dfn]), margin=200, presets=presets)


# ================================================================ Warp Bubble
BUBBLE = WARP_HEAD + r"""
// Height (z) and slope (xy, per cell) of compact (1 - d^2/r^2)^3 domes, one or two per cell; domes add up.
vec3 wb_field(vec2 q_q) {
    vec2 q_i = floor(q_q); vec2 q_f = q_q - q_i;
    float q_sd = seed * 97.13;
    vec2 q_sl = vec2(0.0); float q_h = 0.0;
    for (int q_y = -1; q_y <= 1; ++q_y) for (int q_x = -1; q_x <= 1; ++q_x) {
        vec2 q_g = vec2(float(q_x), float(q_y));
        for (int q_k = 0; q_k < 2; ++q_k) {
            vec3 q_a = q_hash3(vec3(q_i + q_g, q_sd + float(q_k) * 31.0));
            vec2 q_c = q_g + 0.15 + 0.7 * q_a.xy;
            float q_r = 0.45 + 0.55 * q_a.z;
            vec2 q_d = q_f - q_c;
            float q_dd = dot(q_d, q_d) / (q_r * q_r);
            if (q_dd < 1.0) {
                float q_u = 1.0 - q_dd;
                q_h += q_r * q_u * q_u * q_u;
                q_sl += -6.0 * q_d / q_r * q_u * q_u;
            }
        }
    }
    return vec3(q_sl, q_h);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    float q_cell = aurea.layer.x / max(frequency, 0.01) / max(zDist, 0.001);
    vec2 q_sh = (shiftStart + shiftSpeed * aurea.time.x) * aurea.layer.x;
    vec2 q_q = (dx_cf(q_p) - q_sh) / q_cell * vec2(max(freqRelX, 0.01), 1.0);
    vec3 q_fd = wb_field(q_q);
    vec2 q_d = dx_rot(vec2(q_fd.x, -q_fd.y), rotWarp) * amplitude * q_cell * 0.25;
    vec4 q_c = dx_sampp(q_p - q_d);
    return dx_fin(q_src, q_c, dx_matte(uv));
}
"""


def warp_bubble():
    params = ([F("amplitude", "Amplitude", 0.25, -4, 4), F("frequency", "Frequency", 16, 0.01, 200),
               F("freqRelX", "Frequency Rel X", 1, 0.01, 10), F("seed", "Seed", 0.23, 0, 100),
               A("rotWarp", "Rotate Warp Dir", 0, -3600, 3600), XY("shiftStart", "Shift Start", (0, 0)),
               XY("shiftSpeed", "Shift Speed", (0.1, 0)), F("zDist", "Z Dist", 1, 0.001, 10)] + warp_tail())
    presets = [{"id": "boil", "name": "Boiling", "set": {"frequency": 30, "amplitude": 0.4, "shiftSpeed": [0, 0.3]}},
               {"id": "lens-array", "name": "Lens Array", "set": {"frequency": 8, "amplitude": 0.6, "shiftSpeed": [0, 0]}},
               {"id": "swirl", "name": "Swirling Bubbles", "set": {"rotWarp": 90}}]
    return fx("warp-bubble", "SX Warp Bubble", "S_WarpBubble", "Distort",
              "Bubbly refraction: two smooth compact domes per cell (random size and position) add into a height "
              "field whose exact analytic slope displaces the image; frequency and X ratio, seed, warp direction "
              "rotation, start offset and drift speed, Z distance, wrap modes, filter and Matte input.",
              params, G().final(BUBBLE), margin=120, presets=presets)


# ================================================================ Warp Fish Eye
FISHEYE = WARP_HEAD + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_R = 0.5 * length(aurea.layer.xy) * max(zDist, 0.001);
    vec2 q_q = dx_rot(q_p - q_c, -rotate) / q_R;
    float q_r = length(q_q);
    float q_k = amount;
    float q_rs = q_r; float q_ok = 1.0;
    if (q_k > 0.0) {
        // equidistant fisheye: the outer ring of the frame sees up to ~90 degrees off axis
        float q_tm = 1.5 * (1.0 - exp(-q_k * 1.2));
        float q_th = q_r * q_tm;
        q_ok = 1.0 - smoothstep(1.53, 1.5607, q_th);
        q_rs = tan(min(q_th, 1.5607)) / tan(q_tm);
    } else if (q_k < 0.0) {
        float q_ph = min(-q_k, 1.0) * 1.45;
        q_rs = atan(q_r * tan(q_ph)) / q_ph;
    }
    vec2 q_s = q_c + q_q * (q_rs / max(q_r, 1e-6)) * q_R - vec2(shiftOrig.x, -shiftOrig.y) * aurea.layer.x;
    vec4 q_col = dx_sampp(q_s) * q_ok;
    return dx_fin(q_src, q_col, dx_matte(uv));
}
"""


def warp_fish_eye():
    params = ([F("amount", "Amount", 1, -1, 10), PT("center", "Center", sp(0, 0)), F("zDist", "Z Dist", 1, 0.001, 10),
               A("rotate", "Rotate", 0, -3600, 3600), XY("shiftOrig", "Shift Orig", (0, 0))] + warp_tail())
    presets = [{"id": "peephole", "name": "Peephole", "set": {"amount": 3, "zDist": 0.7}},
               {"id": "pincushion", "name": "Pincushion", "set": {"amount": -0.6}},
               {"id": "subtle", "name": "Subtle Barrel", "set": {"amount": 0.3}}]
    return fx("warp-fish-eye", "SX Warp Fish Eye", "S_WarpFishEye", "Distort",
              "Lens projection warp: positive amounts map the image through an equidistant fisheye (centre "
              "magnified, edges compressed, true field-of-view limit), negative amounts through the inverse "
              "pincushion; centre, Z distance (lens radius), rotation, source shift, wrap modes, filter and Matte.",
              params, G().final(FISHEYE), presets=presets)


# ================================================================ Warp Polar (rect to polar with soft edges and seam)
POLAR = WARP_HEAD + r"""
// Source layer coordinate for output px q_p: angle -> x (with repeats), radius between inner and outer -> y.
vec2 wp_src(vec2 q_p, out float q_t) {
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = (q_p - q_c) / (aurea.layer.x * max(stretch, vec2(0.01)));
    q_v.y = -q_v.y;
    float q_a = atan(q_v.x, q_v.y) - angle;
    float q_r = length(q_v);
    q_t = (q_r - innerR) / (outerR - innerR + 1e-6);
    return vec2(q_a / 6.2831853 * max(angleRep, 0.01), 1.0 - q_t);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    float q_t;
    vec2 q_l = wp_src(q_p, q_t);
    vec4 q_c = dx_samp(q_l);
    bool q_blur = int(softMode + 0.5) == 1;
    float q_so = max(softOuter, 0.0); float q_si = max(softInner, 0.0);
    float q_ss = max(softSeam, 0.0);
    // soften seam: angular smear that fades in toward x = 0 (mod 1) of the source
    float q_sx = fract(q_l.x);
    float q_sd = min(q_sx, 1.0 - q_sx);
    float q_kseam = q_ss > 0.0 ? 1.0 - smoothstep(0.0, q_ss * 0.25 + 1e-4, q_sd) : 0.0;
    // soften inner/outer edges: blur mode smears radially, feather mode fades alpha
    float q_ko = q_so > 0.0 ? smoothstep(1.0 - q_so * 0.5, 1.0, q_t) : 0.0;
    float q_ki = q_si > 0.0 ? 1.0 - smoothstep(0.0, q_si * 0.5, q_t) : 0.0;
    float q_kb = max(q_kseam, q_blur ? max(q_ko, q_ki) : 0.0);
    if (q_kb > 0.001) {
        vec4 q_acc = vec4(0.0);
        for (int q_i = 0; q_i < 12; ++q_i) {
            float q_s = (float(q_i) + 0.5) / 12.0 - 0.5;
            vec2 q_o = vec2(q_kseam * q_ss * 0.3 * q_s, (q_blur ? max(q_ko * q_so, q_ki * q_si) : 0.0) * 0.4 * q_s);
            q_acc += texture(aurea_source, aurea_uv_from_layer(vec2(fract(q_l.x + q_o.x), clamp(q_l.y + q_o.y, 0.0, 1.0))));
        }
        q_c = mix(q_c, q_acc / 12.0 * step(0.0, 1.0 - abs(q_l.y - 0.5) * 2.0 + 1e-3), q_kb);
    }
    if (!q_blur) q_c *= (1.0 - q_ko) * (1.0 - q_ki);
    return dx_fin(q_src, q_c, dx_matte(uv));
}
"""


def warp_polar():
    params = ([E("applyMask", "Apply Mask", ["Post-effect", "Pre-effect"], 0), A("angle", "Angle", 0, -3600, 3600),
               F("angleRep", "Angle Repeats", 1, 0.01, 40), PT("center", "Center", sp(0, 0)),
               XY("stretch", "Stretch", (1, 1)), F("innerR", "Inner Radius", 0.028, -2, 2), F("outerR", "Outer Radius", 0.84, -2, 4)]
              + warp_tail(1, 0)
              + [F("softOuter", "Soften Outer Edge", 0, 0, 2), F("softInner", "Soften Inner Edge", 0, 0, 2),
                 E("softMode", "Soften Edge Mode", ["feather", "blur"], 1), F("softSeam", "Soften Seam", 0, 0, 2)])
    presets = [{"id": "planet", "name": "Little Planet", "set": {"innerR": 0.0, "outerR": 0.55, "softSeam": 0.3}},
               {"id": "tunnel", "name": "Tunnel", "set": {"innerR": 0.55, "outerR": 0.0}},
               {"id": "mandala", "name": "Mandala", "set": {"angleRep": 4, "wrapY": 2}},
               {"id": "ring", "name": "Soft Ring", "set": {"innerR": 0.2, "outerR": 0.45, "softOuter": 0.3, "softInner": 0.3}}]
    return fx("warp-polar", "SX Warp Polar", "S_WarpPolar", "Distort",
              "Rectangular-to-polar warp: the source is wrapped around a centre between an inner and an outer "
              "radius (swap them to turn it inside out), with angle offset and repeats, elliptical stretch, "
              "soft inner / outer edges by feather or blur, a softened angular seam, wrap modes, filter and Matte.",
              params, G().final(POLAR), presets=presets)


# ================================================================ Warp Puddle
PUDDLE = WARP_HEAD + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_W = aurea.layer.x * max(zDist, 0.001);
    vec2 q_v = dx_rot(q_p - q_c, -rotPuddle) / q_W;
    q_v.y /= max(relHeight, 0.01);
    float q_r = length(q_v);
    vec2 q_dir = q_r > 1e-6 ? q_v / q_r : vec2(0.0);
    float q_ph = phaseStart / 360.0 + phaseSpeed * aurea.time.x;
    // ring wave with inner and outer soft limits; displacement is radial, slope-shaped (cos) like a lens ring
    float q_env = smoothstep(innerR, innerR + max(innerSoft, 0.0056), q_r)
                * (1.0 - smoothstep(max(outerR - max(outerSoft, 0.0056), 0.0), outerR, q_r));
    float q_w = cos(6.2831853 * (q_r * frequency - q_ph));
    vec2 q_d = q_dir * q_w * q_env * amplitude * 0.1;
    q_d.y *= max(relHeight, 0.01);
    q_d = dx_rot(q_d, rotPuddle) * q_W;
    vec4 q_col = dx_sampp(q_p - q_d);
    return dx_fin(q_src, q_col, dx_matte(uv));
}
"""


def warp_puddle():
    params = ([F("amplitude", "Amplitude", 0.1, -4, 4), F("frequency", "Frequency", 8, 0.01, 200),
               F("relHeight", "Rel Height", 0.75, 0.01, 10), A("rotPuddle", "Rotate Puddle", 0, -3600, 3600),
               PT("center", "Center", sp(0, 0)), F("phaseStart", "Phase Start", 0, -3600, 3600),
               F("phaseSpeed", "Phase Speed", 1, -20, 20), F("innerR", "Inner Radius", 0, -1, 4),
               F("innerSoft", "Inner Softness", 0.1, 0.0056, 4), F("outerR", "Outer Radius", 1.4, 0, 4),
               F("outerSoft", "Outer Softness", 0.42, 0.0056, 4), F("zDist", "Z Dist", 1, 0.001, 10)] + warp_tail())
    presets = [{"id": "drop", "name": "Single Drop", "set": {"outerR": 0.35, "outerSoft": 0.3, "frequency": 14}},
               {"id": "shock", "name": "Shock Ring", "set": {"innerR": 0.2, "innerSoft": 0.05, "outerR": 0.3, "outerSoft": 0.05, "amplitude": 0.3}},
               {"id": "calm", "name": "Calm Water", "set": {"amplitude": 0.04, "frequency": 4, "phaseSpeed": 0.3}}]
    return fx("warp-puddle", "SX Warp Puddle", "S_WarpPuddle", "Distort",
              "Concentric ripple warp: radial waves of set frequency and amplitude travel out from a centre "
              "(phase start and speed), shaped by soft inner and outer radii, squashed by Rel Height into a "
              "perspective ellipse and rotated; Z distance, wrap modes, filter and Matte input.",
              params, G().final(PUDDLE), margin=100, presets=presets)


# ================================================================ Warp Vortex (slug warp-twist)
VORTEX = WARP_HEAD + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = q_p - q_c;
    float q_r = length(q_v) / (aurea.layer.x * max(zDist, 0.001));
    float q_ri = max(innerRadius, 1e-4);
    // irrotational vortex: twist falls off as 1/r outside the inner radius (solid rotation inside it)
    float q_tw = radians(vortexStart + vortexSpeed * aurea.time.x) * 0.1 / max(q_r, q_ri);
    float q_a = q_tw + angleOffset;
    vec2 q_s = q_c + dx_rot(q_v, -q_a);
    vec4 q_col = dx_sampp(q_s);
    return dx_fin(q_src, q_col, dx_matte(uv));
}
"""


def warp_twist():
    params = ([F("vortexStart", "Vortex Start", 36, -36000, 36000), F("vortexSpeed", "Vortex Speed", 0, -36000, 36000),
               A("angleOffset", "Angle Offset", 0, -3600, 3600), PT("center", "Center", sp(0, 0)),
               F("zDist", "Z Dist", 1, 0.001, 10), F("innerRadius", "Inner Radius", 0.042, 0, 2)] + warp_tail())
    presets = [{"id": "drain", "name": "Drain", "set": {"vortexStart": 90, "innerRadius": 0.02}},
               {"id": "spin-up", "name": "Spin Up", "set": {"vortexStart": 0, "vortexSpeed": 60}},
               {"id": "gentle", "name": "Gentle Swirl", "set": {"vortexStart": 15, "innerRadius": 0.15}}]
    return fx("warp-twist", "SX Warp Vortex", "S_WarpVortex", "Distort",
              "Vortex warp: rotation that falls off as 1/r from the centre like a real fluid vortex, solid "
              "rotation inside the inner radius, twist that can grow over time (start and speed), constant "
              "angle offset, Z distance, wrap modes, filter and Matte input.",
              params, G().final(VORTEX), presets=presets)


# ================================================================ Warp Waves
WAVES = WARP_HEAD + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = dx_px(uv);
    vec2 q_f = dx_cf(q_p) / (aurea.layer.x * max(zDist, 0.001));
    vec2 q_k = vec2(cos(angle), sin(angle));
    float q_x = dot(q_f, q_k) * frequency - phaseStart / 360.0 - phaseSpeed * aurea.time.x;
    vec2 q_dd = dx_rot(q_k, dispAngle);
    vec2 q_d = q_dd * sin(6.2831853 * q_x) * amplitude * 0.1 * aurea.layer.x;
    vec4 q_col = dx_sampp(q_p - vec2(q_d.x, -q_d.y));
    return dx_fin(q_src, q_col, dx_matte(uv));
}
"""


def warp_waves():
    params = ([F("amplitude", "Amplitude", 0.1, -4, 4), F("frequency", "Frequency", 8, 0.1, 200),
               A("angle", "Angle", 45, -3600, 3600), A("dispAngle", "Displace Angle", 90, -3600, 3600),
               F("phaseStart", "Phase Start", 0, -3600, 3600), F("phaseSpeed", "Phase Speed", 0, -20, 20),
               F("zDist", "Z Dist", 1, 0.001, 10)] + warp_tail())
    presets = [{"id": "flag", "name": "Flag", "set": {"angle": 0, "dispAngle": 90, "frequency": 3, "phaseSpeed": 0.8}},
               {"id": "compress", "name": "Compression Waves", "set": {"dispAngle": 0, "frequency": 12, "amplitude": 0.05}},
               {"id": "ripple", "name": "Fine Ripple", "set": {"frequency": 30, "amplitude": 0.02, "phaseSpeed": 2}}]
    return fx("warp-waves", "SX Warp Waves", "S_WarpWaves", "Distort",
              "Sine wave warp: waves at any angle and frequency displace the image in a separate direction "
              "(Displace Angle 90 = transverse, 0 = compression), phase start and speed for travelling waves, "
              "Z distance, wrap modes, filter and Matte input.",
              params, G().final(WAVES), margin=100, presets=presets)


EFFECTS = [blur(), blur_directional(), rack_defocus(), z_blur(), sharpen(), shake(), _distort(False), _distort(True),
           warp_bubble(), warp_fish_eye(), warp_polar(), warp_puddle(), warp_twist(), warp_waves()]
