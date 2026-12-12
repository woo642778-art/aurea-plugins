"""CC Channel / Color Correction (v2).

Every effect works on straight colour encoded in sRGB (how the AE originals measure and blend values) and writes
linear premultiplied colour back, with a triangular sub-LSB dither where a smooth gradient could band.
Color Neutralizer builds one monotone cubic curve per channel through the three unbalanced -> balanced pairs
(Fritsch-Carlson slopes, so no overshoot); Color Offset filters the wrap discontinuity over the pixel footprint;
Toner interpolates its tones in OKLab so ramps stay even and saturated.
"""
from lib import F, A, B, C, E, LI
from cc_common import G, fx

COMPOSITE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_cur = texture(aurea_source, uv);
    vec4 q_org = originalLayer_connected ? texture(originalLayer, uv) : q_cur;
    int q_m = cc_i(compositeOriginal);
    vec4 q_r;
    if (q_m == 0) q_r = q_org + q_cur * (1.0 - q_org.a);
    else if (q_m == 1) q_r = q_cur + q_org * (1.0 - q_cur.a);
    else {
        int q_bm = q_m == 2 ? 1 : (q_m == 3 ? 2 : (q_m == 4 ? 3 : (q_m == 5 ? 4 : (q_m == 6 ? 5 : (q_m == 7 ? 6 :
                  (q_m == 8 ? 7 : (q_m == 9 ? 8 : (q_m == 10 ? 9 : 10))))))));
        q_r = cc_compS(q_org, q_cur, q_bm);
    }
    q_r = mix(q_cur, q_r, clamp(opacity * 0.01, 0.0, 1.0));
    if (rgbOnly > 0.5) q_r = vec4(aurea_unpremultiply(q_r).rgb * q_cur.a, q_cur.a);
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
vec4 aurea_main(vec2 uv) {
    vec4 q_p = texture(aurea_source, uv);
    vec4 q_s = aurea_unpremultiply(q_p);
    if (q_s.a <= 0.0) return q_p;
    vec3 q_e = cc_enc(q_s.rgb);
    vec3 q_su = cc_enc(shadowsUnbalance.rgb); vec3 q_sb = cc_enc(shadowsBalance.rgb);
    vec3 q_mu = cc_enc(midtonesUnbalance.rgb); vec3 q_mb = cc_enc(midtonesBalance.rgb);
    vec3 q_hu = cc_enc(highlightsUnbalance.rgb); vec3 q_hb = cc_enc(highlightsBalance.rgb);
    float q_pin = clamp(pinning * 0.01, 0.0, 1.0);
    vec3 q_o;
    q_o.r = cn_curve(q_e.r, vec3(q_su.r, q_mu.r, q_hu.r), vec3(q_sb.r, q_mb.r, q_hb.r), q_pin);
    q_o.g = cn_curve(q_e.g, vec3(q_su.g, q_mu.g, q_hu.g), vec3(q_sb.g, q_mb.g, q_hb.g), q_pin);
    q_o.b = cn_curve(q_e.b, vec3(q_su.b, q_mu.b, q_hu.b), vec3(q_sb.b, q_mb.b, q_hb.b), q_pin);
    q_o = mix(q_o, q_e, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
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
    if (q_m == 0) return co_saw(q_x, q_w);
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
    float q_k[9] = float[9](k1, k2, k3, k4, k5, k6, k7, k8, k9);
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 3; ++q_j) for (int q_i = 0; q_i < 3; ++q_i) {
        vec4 q_c = aurea_unpremultiply(texture(aurea_source, uv + q_t * vec2(float(q_i - 1), float(q_j - 1))));
        q_acc += vec4(cc_enc(q_c.rgb), q_c.a) * q_k[q_j * 3 + q_i];
    }
    float q_dv = abs(divider) < 1e-4 ? 1.0 : divider;
    vec3 q_rgb = q_acc.rgb / q_dv + offset / 255.0;
    if (absoluteValue > 0.5) q_rgb = abs(q_rgb);
    q_rgb = clamp(q_rgb, 0.0, 1.0);
    vec4 q_o = aurea_unpremultiply(texture(aurea_source, uv));
    vec3 q_out = mix(q_rgb, cc_enc(q_o.rgb), clamp(blendWithOriginal * 0.01, 0.0, 1.0));
    return vec4(cc_dec(q_out) * q_o.a, q_o.a);
}
"""

TONER = r"""
vec3 tn_ramp(float q_l) {
    int q_t = cc_i(tones);
    if (q_t == 3) return midtones.rgb;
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
       "Composites the original (a chosen layer, or the layer itself) with the effect result using W3C compositing "
       "and AE blend modes evaluated on sRGB values. RGB Only keeps the current alpha.",
       [F("opacity", "Opacity", 100, 0, 100),
        E("compositeOriginal", "Composite Original", ["In Front", "Behind", "Add", "Multiply", "Screen", "Overlay",
                                                      "Soft Light", "Hard Light", "Darken", "Lighten", "Difference",
                                                      "Exclusion"]),
        B("rgbOnly", "RGB Only", False), LI("originalLayer", "Original Layer")],
       single(COMPOSITE)),
    fx("color-neutralizer", "CC Color Neutralizer", "Color Correction",
       "Removes colour casts per tonal range: each channel follows a monotone cubic curve through the shadow, "
       "midtone and highlight unbalanced -> balanced pairs (no overshoot, no clipping kinks). Pinning holds black "
       "and white in place.",
       [C("shadowsUnbalance", "Shadows Unbalance", "#000000"), C("shadowsBalance", "Shadows Balance", "#000000"),
        C("midtonesUnbalance", "Midtones Unbalance", "#808080"), C("midtonesBalance", "Midtones Balance", "#808080"),
        C("highlightsUnbalance", "Highlights Unbalance", "#FFFFFF"),
        C("highlightsBalance", "Highlights Balance", "#FFFFFF"),
        F("pinning", "Pinning", 0, 0, 100), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       single(NEUTRAL)),
    fx("color-offset", "CC Color Offset", "Color Correction",
       "Rotates the red, green and blue values by a phase. Wrap and Solarize overflow are box-filtered over each "
       "pixel's footprint, so the wrap seam is anti-aliased instead of a jagged contour; Polarize uses a smooth "
       "cosine.",
       [A("redPhase", "Red Phase", 0), A("greenPhase", "Green Phase", 0), A("bluePhase", "Blue Phase", 0),
        E("overflow", "Overflow", ["Wrap", "Solarize", "Polarize"])],
       single(OFFSET)),
    fx("kernel", "CC Kernel", "Color Correction",
       "3x3 convolution kernel on sRGB values with divider, offset (in 8-bit levels) and absolute value, exactly at "
       "pixel spacing.",
       [F(f"k{i}", f"K{i}", 1 if i == 5 else 0, -100, 100) for i in range(1, 10)]
       + [F("divider", "Divider", 1, -100, 100), F("offset", "Offset", 0, -255, 255),
          B("absoluteValue", "Absolute Value", False), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       single(KERNEL)),
    fx("toner", "CC Toner", "Color Correction",
       "Maps luminance to a duotone, tritone, pentone or solid colour. Tones are interpolated in OKLab (even, "
       "saturated ramps) and dithered.",
       [E("tones", "Tones", ["Duotone", "Tritone", "Pentone", "Solid"], 1),
        C("highlights", "Highlights", "#FFFFFF"), C("brights", "Brights", "#E6CFA8"),
        C("midtones", "Midtones", "#9C7A4C"), C("darktones", "Darktones", "#4A3420"),
        C("shadows", "Shadows", "#000000"), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       single(TONER)),
]
