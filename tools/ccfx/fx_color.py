"""CC Channel / Color Correction (v3: full CycoreFX HD control set).

Every effect works on straight colour encoded in sRGB (how the AE originals measure and blend values) and writes
linear premultiplied colour back, with a triangular sub-LSB dither where a smooth gradient could band.
Color Neutralizer builds one monotone cubic curve per channel through the three unbalanced -> balanced pairs
(Fritsch-Carlson slopes, so no overshoot); Color Offset filters the wrap discontinuity over the pixel footprint;
Toner interpolates its tones in OKLab so ramps stay even and saturated.
"""
from lib import F, A, B, C, E, LI, vis
from cc_common import G, fx, AE_MODES, mode_table

COMP_OPTIONS = ["In Front", "Behind", "Copy"] + [m for m in AE_MODES if m != "Normal"]
COMPOSITE = mode_table("cm_code", COMP_OPTIONS) + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = texture(aurea_source, uv);
    vec4 q_org = originalLayer_connected ? texture(originalLayer, uv) : q_cur;
    float q_op = clamp(opacity * 0.01, 0.0, 1.0);
    int q_sel = cc_i(compositeOriginal);
    vec4 q_top = q_org * q_op;
    vec4 q_r;
    if (q_sel == 0) q_r = q_top + q_cur * (1.0 - q_top.a);
    else if (q_sel == 1) q_r = q_cur + q_top * (1.0 - q_cur.a);
    else if (q_sel == 2) q_r = mix(q_cur, q_org, q_op);
    else q_r = cc_aecomp(q_top, q_cur, cm_code(compositeOriginal));
    int q_code = cm_code(compositeOriginal);
    bool q_alphaMode = q_code >= 30;
    if (rgbOnly > 0.5 && !q_alphaMode) q_r = vec4(aurea_unpremultiply(q_r).rgb * q_cur.a, q_cur.a);
    return q_r;
}
"""

NEUTRAL = r"""
// Monotone cubic through (0,0) (x1,y1) (x2,y2) (x3,y3) (1,1); pinning blends the end segments back to identity.
float cn_curve(float q_x, vec3 q_xs, vec3 q_ys, float q_pin) {
    float q_X[5] = float[5](0.0, q_xs.x, q_xs.y, q_xs.z, 1.0);
    float q_Y[5] = float[5](0.0, q_ys.x, q_ys.y, q_ys.z, 1.0);
    for (int q_i = 1; q_i < 5; ++q_i) q_X[q_i] = max(q_X[q_i], q_X[q_i - 1] + 1e-3);
    q_Y[0] = mix(q_Y[1] - q_X[1], 0.0, q_pin); q_Y[4] = mix(q_Y[3] + (1.0 - q_X[3]), 1.0, q_pin);
    float q_d[4]; float q_m[5];
    for (int q_i = 0; q_i < 4; ++q_i) q_d[q_i] = (q_Y[q_i + 1] - q_Y[q_i]) / (q_X[q_i + 1] - q_X[q_i]);
    q_m[0] = q_d[0]; q_m[4] = q_d[3];
    for (int q_i = 1; q_i < 4; ++q_i) q_m[q_i] = (q_d[q_i - 1] * q_d[q_i] <= 0.0) ? 0.0 : 0.5 * (q_d[q_i - 1] + q_d[q_i]);
    for (int q_i = 0; q_i < 4; ++q_i) {
        if (abs(q_d[q_i]) < 1e-6) { q_m[q_i] = 0.0; q_m[q_i + 1] = 0.0; continue; }
        float q_a = q_m[q_i] / q_d[q_i]; float q_b = q_m[q_i + 1] / q_d[q_i]; float q_s = q_a * q_a + q_b * q_b;
        if (q_s > 9.0) { float q_t = 3.0 / sqrt(q_s); q_m[q_i] = q_t * q_a * q_d[q_i]; q_m[q_i + 1] = q_t * q_b * q_d[q_i]; }
    }
    if (q_x <= 0.0) return q_Y[0] + q_m[0] * q_x;
    if (q_x >= 1.0) return q_Y[4] + q_m[4] * (q_x - 1.0);
    int q_k = 0;
    for (int q_i = 0; q_i < 4; ++q_i) if (q_x >= q_X[q_i]) q_k = q_i;
    float q_h = q_X[q_k + 1] - q_X[q_k]; float q_t = (q_x - q_X[q_k]) / q_h;
    float q_t2 = q_t * q_t; float q_t3 = q_t2 * q_t;
    return (2.0 * q_t3 - 3.0 * q_t2 + 1.0) * q_Y[q_k] + (q_t3 - 2.0 * q_t2 + q_t) * q_h * q_m[q_k]
         + (-2.0 * q_t3 + 3.0 * q_t2) * q_Y[q_k + 1] + (q_t3 - q_t2) * q_h * q_m[q_k + 1];
}
// Control points per channel: the unbalanced colour's value -> its neutral (BT.601 lightness) plus the slider
// offsets (+-100 = +-0.5 in sRGB), placed inside the black..white point range.
vec3 cn_apply(vec3 q_e) {
    float q_bp = blackPoint * 0.01; float q_wp = max(whitePoint * 0.01, q_bp + 0.01);
    vec3 q_su = cc_enc(shadowsUnbalance.rgb); vec3 q_mu = cc_enc(midtonesUnbalance.rgb); vec3 q_hu = cc_enc(highlightsUnbalance.rgb);
    vec3 q_sb = vec3(cc_l601(q_su)) + vec3(shadowsRed, shadowsGreen, shadowsBlue) * 0.005;
    vec3 q_mb = vec3(cc_l601(q_mu)) + vec3(midtonesRed, midtonesGreen, midtonesBlue) * 0.005;
    vec3 q_hb = vec3(cc_l601(q_hu)) + vec3(highlightsRed, highlightsGreen, highlightsBlue) * 0.005;
    vec3 q_x = (q_e - q_bp) / (q_wp - q_bp);
    vec3 q_xs = (q_su - q_bp) / (q_wp - q_bp); vec3 q_xm = (q_mu - q_bp) / (q_wp - q_bp); vec3 q_xh = (q_hu - q_bp) / (q_wp - q_bp);
    vec3 q_ys = (q_sb - q_bp) / (q_wp - q_bp); vec3 q_ym = (q_mb - q_bp) / (q_wp - q_bp); vec3 q_yh = (q_hb - q_bp) / (q_wp - q_bp);
    float q_pin = clamp(pinning * 0.01, 0.0, 1.0);
    vec3 q_o;
    q_o.r = cn_curve(q_x.r, vec3(q_xs.r, q_xm.r, q_xh.r), vec3(q_ys.r, q_ym.r, q_yh.r), q_pin);
    q_o.g = cn_curve(q_x.g, vec3(q_xs.g, q_xm.g, q_xh.g), vec3(q_ys.g, q_ym.g, q_yh.g), q_pin);
    q_o.b = cn_curve(q_x.b, vec3(q_xs.b, q_xm.b, q_xh.b), vec3(q_ys.b, q_ym.b, q_yh.b), q_pin);
    q_o = q_bp + q_o * (q_wp - q_bp);
    return mix(q_o, q_e, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
// View Correction: top reference ramp, corrected ramp, corrected grey strip; lower half = RGB curves
// (B to W: shift around a centre line, Stair: output against input).
vec4 cn_view(vec2 uv, int q_v) {
    vec2 q_l = aurea_layer_uv(uv);
    float q_x = clamp(q_l.x, 0.0, 1.0);
    vec3 q_c;
    if (q_l.y < 0.08) q_c = vec3(q_x);
    else if (q_l.y < 0.24) q_c = cn_apply(vec3(q_x));
    else if (q_l.y < 0.40) q_c = cn_apply(vec3(0.5));
    else if (q_l.y < 0.44) q_c = vec3(0.12);
    else {
        float q_gy = (q_l.y - 0.44) / 0.56;
        vec3 q_f = cn_apply(vec3(q_x));
        vec3 q_val = q_v == 1 ? 0.5 + (q_f - q_x) : q_f;
        vec3 q_lev = vec3(1.0 - q_gy);
        float q_px = 1.0 / (0.56 * aurea.layer.y);
        vec3 q_d = abs(q_lev - clamp(q_val, 0.0, 1.0)) / max(fwidth(q_val - q_lev), vec3(q_px));
        q_c = vec3(0.1) + vec3(1.0, 0.25, 0.25) * cc_aa(q_d.r - 1.0) + vec3(0.25, 1.0, 0.25) * cc_aa(q_d.g - 1.0)
            + vec3(0.3, 0.45, 1.0) * cc_aa(q_d.b - 1.0);
        float q_ref = q_v == 1 ? 0.5 : q_x;
        q_c += vec3(0.25) * cc_aa(abs(q_lev.x - q_ref) / max(fwidth(q_lev.x), q_px) - 0.5);
        vec3 q_clip = step(1.0, q_val) + step(q_val, vec3(0.0));
        q_c = mix(q_c, vec3(1.0, 0.0, 1.0), 0.35 * max(max(q_clip.r, q_clip.g), q_clip.b) * step(q_gy, 0.04));
    }
    return vec4(cc_dec(clamp(q_c, 0.0, 1.0)), 1.0);
}
vec4 aurea_main(vec2 uv) {
    int q_v = cc_i(view);
    if (q_v > 0) return cn_view(uv, q_v);
    vec4 q_p = texture(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_p);
    if (q_s.a <= 0.0) return q_p;
    vec3 q_o = cn_apply(cc_enc(q_s.rgb));
    return cc_dith(vec4(cc_dec(q_o) * q_s.a, q_s.a));
}
"""

OFFSET = r"""
// Box-filtered sawtooth / triangle over the pixel footprint (no aliasing at the wrap).
float co_saw(float q_x, float q_w) {
    q_w = max(q_w, 1e-4);
    float q_a = q_x - 0.5 * q_w; float q_b = q_x + 0.5 * q_w;
    float q_fa = floor(q_a) * 0.5 + 0.5 * fract(q_a) * fract(q_a);
    float q_fb = floor(q_b) * 0.5 + 0.5 * fract(q_b) * fract(q_b);
    return (q_fb - q_fa) / q_w;
}
float co_tri(float q_x, float q_w) {
    q_w = max(q_w, 1e-4);
    float q_a = q_x - 0.5 * q_w; float q_b = q_x + 0.5 * q_w;
    // integral of 1 - |1 - mod(x, 2)| over [a, b]
    float q_ia = floor(q_a * 0.5) * 1.0 + (fract(q_a * 0.5) < 0.5 ? 2.0 * fract(q_a * 0.5) * fract(q_a * 0.5) : 1.0 - 2.0 * (1.0 - fract(q_a * 0.5)) * (1.0 - fract(q_a * 0.5)));
    float q_ib = floor(q_b * 0.5) * 1.0 + (fract(q_b * 0.5) < 0.5 ? 2.0 * fract(q_b * 0.5) * fract(q_b * 0.5) : 1.0 - 2.0 * (1.0 - fract(q_b * 0.5)) * (1.0 - fract(q_b * 0.5)));
    return (q_ib - q_ia) / q_w;
}
float co_map(float q_v, float q_ph, int q_m) {
    float q_x = q_v + q_ph / 6.2831853;
    float q_w = fwidth(q_x);
    // 8-bit style wrap: period 256/255 with the seam centred in the gap between 1.0 and 0.0, so black and white
    // stay put at zero phase and only values pushed past white wrap around
    if (q_m == 0) {
        const float q_P = 256.0 / 255.0; const float q_g = 0.5 / 255.0;
        return clamp(q_P * co_saw((q_x + q_g) / q_P, q_w / q_P) - q_g, 0.0, 1.0);
    }
    if (q_m == 1) return co_tri(q_x, q_w);
    return 0.5 - 0.5 * cos(6.2831853 * q_x * 0.5);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_p = texture(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_p);
    vec3 q_e = clamp(cc_enc(q_s.rgb), 0.0, 1.0);
    int q_m = cc_i(overflow);
    vec3 q_o = vec3(co_map(q_e.r, redPhase, q_m), co_map(q_e.g, greenPhase, q_m), co_map(q_e.b, bluePhase, q_m));
    return q_s.a > 0.0 ? cc_dith(vec4(cc_dec(q_o) * q_s.a, q_s.a)) : q_p;
}
"""

KERNEL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea_px_to_uv(vec2(1.0));
    float q_k[9] = float[9](l1p1, l1p2, l1p3, l2p1, l2p2, l2p3, l3p1, l3p2, l3p3);
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 3; ++q_j) for (int q_i = 0; q_i < 3; ++q_i) {
        vec4 q_c = aurea_unpremultiply(texture(aurea_source, uv + q_t * vec2(float(q_i - 1), float(q_j - 1))));
        q_acc += vec4(cc_enc(q_c.rgb), q_c.a) * q_k[q_j * 3 + q_i];
    }
    float q_dv = abs(divider) < 1e-4 ? 1.0 : divider;
    vec3 q_rgb = q_acc.rgb / q_dv;
    if (absoluteValues > 0.5) q_rgb = abs(q_rgb);
    q_rgb = clamp(q_rgb, 0.0, 1.0);
    vec4 q_o = aurea_unpremultiply(texture(aurea_source, uv));
    vec3 q_out = mix(q_rgb, cc_enc(q_o.rgb), clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return vec4(cc_dec(q_out) * q_o.a, q_o.a);
}
"""

TONER = r"""
vec3 tn_ramp(float q_l) {
    int q_t = cc_i(tones);
    vec3 q_c[5];
    int q_n;
    if (q_t == 0) { q_c[0] = shadows.rgb; q_c[1] = highlights.rgb; q_n = 2; }
    else if (q_t == 1) { q_c[0] = shadows.rgb; q_c[1] = midtones.rgb; q_c[2] = highlights.rgb; q_n = 3; }
    else { q_c[0] = shadows.rgb; q_c[1] = darktones.rgb; q_c[2] = midtones.rgb; q_c[3] = brights.rgb; q_c[4] = highlights.rgb; q_n = 5; }
    float q_x = clamp(q_l, 0.0, 1.0) * float(q_n - 1);
    int q_k = min(int(floor(q_x)), q_n - 2);
    float q_f = q_x - float(q_k);
    vec3 q_a = q_c[0]; vec3 q_b = q_c[1];
    for (int q_i = 0; q_i < 4; ++q_i) if (q_i == q_k) { q_a = q_c[q_i]; q_b = q_c[q_i + 1]; }
    return cc_okmix(q_a, q_b, q_f);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_p = texture(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_p);
    if (q_s.a <= 0.0) return q_p;
    float q_l = dot(clamp(cc_enc(q_s.rgb), 0.0, 1.0), vec3(0.2126, 0.7152, 0.0722));
    vec3 q_t = tn_ramp(q_l);
    vec3 q_o = cc_okmix(q_t, q_s.rgb, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return cc_dith(vec4(q_o * q_s.a, q_s.a));
}
"""


def single(body):
    g = G()
    return g.final(body)


EFFECTS = [
    fx("composite", "CC Composite", "Channel",
       "Composites the original layer with the result of the effects before it: In Front, Behind, Copy and every AE "
       "transfer mode except Dissolve (separable and non-separable modes on sRGB values, Stencil, Silhouette, Alpha "
       "Add, Luminescent Premul). Opacity sets the original's transparency; RGB Only keeps the current alpha. AUREA "
       "effects cannot read the layer before earlier effects, so pick the untouched copy in Original Layer (without "
       "it the input itself is used).",
       [F("opacity", "Opacity", 100, 0, 100),
        E("compositeOriginal", "Composite Original", COMP_OPTIONS, 0),
        B("rgbOnly", "RGB Only", True), LI("originalLayer", "Original Layer")],
       single(COMPOSITE)),
    fx("color-neutralizer", "CC Color Neutralizer", "Color Correction",
       "Colour balance at three lightness references. Each Unbalance colour is mapped to its neutral grey of equal "
       "lightness and the Shadows / Midtones / Highlights RGB sliders add colour on top; every channel follows a "
       "monotone cubic curve through the three references inside the Black and White Point range (no overshoot). "
       "Pinning holds black and white. View shows the correction as ramps and RGB curves (B to W or Stair).",
       [C("shadowsUnbalance", "Shadows Unbalance", "#000000"),
        C("midtonesUnbalance", "Midtones Unbalance", "#808080"),
        C("highlightsUnbalance", "Highlights Unbalance", "#FFFFFF"),
        F("shadowsRed", "Shadows Red", 0, -100, 100), F("shadowsGreen", "Shadows Green", 0, -100, 100),
        F("shadowsBlue", "Shadows Blue", 0, -100, 100),
        F("midtonesRed", "Midtones Red", 0, -100, 100), F("midtonesGreen", "Midtones Green", 0, -100, 100),
        F("midtonesBlue", "Midtones Blue", 0, -100, 100),
        F("highlightsRed", "Highlights Red", 0, -100, 100), F("highlightsGreen", "Highlights Green", 0, -100, 100),
        F("highlightsBlue", "Highlights Blue", 0, -100, 100),
        F("pinning", "Pinning", 0, 0, 100), F("blendWithOriginal", "Blend w. Original", 0, 0, 100),
        E("view", "View", ["Final Result", "View Correction B to W", "View Correction Stair"]),
        F("blackPoint", "Black Point", 0, 0, 100), F("whitePoint", "White Point", 100, 0, 100)],
       single(NEUTRAL),
       presets=[{"id": "warm-cast-removal", "name": "Remove Warm Cast",
                 "set": {"midtonesUnbalance": "#9A8066", "highlightsUnbalance": "#FFF0D8"}},
                {"id": "cool-cast-removal", "name": "Remove Cool Cast",
                 "set": {"midtonesUnbalance": "#6E8296", "highlightsUnbalance": "#E2F0FF"}},
                {"id": "view-curves", "name": "View Correction Stair", "set": {"view": 2}}]),
    fx("color-offset", "CC Color Offset", "Color Correction",
       "Rotates the red, green and blue values by a phase (two revolutions return the original). Wrap and Solarize "
       "overflow are box-filtered over each pixel's footprint, so the wrap seam is anti-aliased; Polarize uses a "
       "smooth cosine.",
       [A("redPhase", "Red Phase", 0), A("greenPhase", "Green Phase", 0), A("bluePhase", "Blue Phase", 0),
        E("overflow", "Overflow", ["Wrap", "Solarize", "Polarize"])],
       single(OFFSET),
       presets=[{"id": "psychedelic", "name": "Psychedelic", "set": {"redPhase": 120, "greenPhase": 240,
                                                                    "bluePhase": 360, "overflow": 2}}]),
    fx("kernel", "CC Kernel", "Color Correction",
       "3x3 convolution matrix (Line 1 to 3, the processed pixel at 2 - L2) on sRGB values at exact pixel spacing, "
       "with Divider, Absolute Values and Blend w. Original. Presets give blur, sharpen, emboss and edge kernels.",
       [F(f"l{r}p{c}", f"{c} - L{r}", 1 if (r, c) == (2, 2) else 0, -100, 100) for r in (1, 2, 3) for c in (1, 2, 3)]
       + [F("divider", "Divider", 1, -100, 100), B("absoluteValues", "Absolute Values", False),
          F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       single(KERNEL),
       presets=[
           {"id": "blur", "name": "Blur", "set": {"l1p1": 1, "l1p2": 2, "l1p3": 1, "l2p1": 2, "l2p2": 4, "l2p3": 2,
                                                  "l3p1": 1, "l3p2": 2, "l3p3": 1, "divider": 16}},
           {"id": "sharpen", "name": "Sharpen", "set": {"l1p1": 0, "l1p2": -1, "l1p3": 0, "l2p1": -1, "l2p2": 5,
                                                        "l2p3": -1, "l3p1": 0, "l3p2": -1, "l3p3": 0, "divider": 1}},
           {"id": "emboss", "name": "Emboss", "set": {"l1p1": -2, "l1p2": -1, "l1p3": 0, "l2p1": -1, "l2p2": 1,
                                                      "l2p3": 1, "l3p1": 0, "l3p2": 1, "l3p3": 2, "divider": 1}},
           {"id": "find-edges", "name": "Find Edges", "set": {"l1p1": -1, "l1p2": -1, "l1p3": -1, "l2p1": -1,
                                                              "l2p2": 8, "l2p3": -1, "l3p1": -1, "l3p2": -1,
                                                              "l3p3": -1, "divider": 1, "absoluteValues": True}}]),
    fx("toner", "CC Toner", "Color Correction",
       "Maps luminance to two (Duotone), three (Tritone) or five (Pentone) colours, interpolated in OKLab so ramps "
       "stay even and saturated, then dithered. Brights and Darktones are only used by Pentone.",
       [E("tones", "Tones", ["Duotone", "Tritone", "Pentone"], 1),
        C("highlights", "Highlights", "#FFFFFF"), vis(C("brights", "Brights", "#E6CFA8"), "tones", 2),
        C("midtones", "Midtones", "#9C7A4C"), vis(C("darktones", "Darktones", "#4A3420"), "tones", 2),
        C("shadows", "Shadows", "#000000"), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       single(TONER),
       presets=[{"id": "sepia", "name": "Sepia", "set": {"tones": 1, "highlights": "#FFF6E6", "midtones": "#A0784B",
                                                         "shadows": "#1E1208"}},
                {"id": "cyanotype", "name": "Cyanotype", "set": {"tones": 1, "highlights": "#E8F4FF",
                                                                 "midtones": "#3C6E9E", "shadows": "#081428"}}]),
]
