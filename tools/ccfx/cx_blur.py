"""CX Blurs and Distortion (v2), rebuilt on the qlib engine.

Blurs use exact-sigma multi-level gaussians, log-step directional/radial chains and a true uniform-hexagon
bokeh, so any radius is smooth. Distortions resample with q_warp (sharp Catmull-Rom where the warp magnifies,
anisotropic multi-tap where it minifies) and use gradient noise, so edges stay crisp and nothing shimmers.
"""
from lib import F, I, A, PT, C, B, E, LI
from qlib import Graph, gauss_stack, dir_chain, radial_chain, hex_bokeh, blur_pyramid

# ---------------------------------------------------------------- Gaussian Blur
def gaussian_blur():
    g = Graph()
    cons, ins = gauss_stack(g, "gs", "blurAmount * 0.5", clamp_expr="repeatEdges > 0.5", aspect="aspect * 1.5")
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_b = gs_blur(uv);
    if (repeatEdges > 0.5) q_b *= q_inl(uv);
    if (blurAlpha < 0.5) { vec4 q_o = texture(aurea_source, uv); q_b = q_o.a > 0.0 ? vec4(q_b.rgb / max(q_b.a, 1e-4) * q_o.a, q_o.a) : vec4(0.0); }
    return q_b;
}
"""
    return dict(
        slug="gaussian-blur", name="CX Gaussian Blur", orig="BCC Gaussian Blur", cat="Blurs", margin=256,
        desc="Exact gaussian blur at any radius: separable kernels on a 4-level resolution stack with the "
             "accumulated variance subtracted, so the result matches a true gaussian of the requested size without "
             "steps. Aspect, repeat edges and blur-alpha option.",
        params=[F("blurAmount", "Blur Amount", 20, 0, 2000), F("aspect", "Aspect", 0.0, -1, 1),
                B("repeatEdges", "Repeat Edges", False), B("blurAlpha", "Blur Alpha", True)],
        passes=g.final(final, ins))


# ---------------------------------------------------------------- Directional Blur
def directional_blur():
    g = Graph()
    out = dir_chain(g, "dc", "aurea_source", "vec2(sin(direction), -cos(direction))", "blurLength",
                    gauss_expr="weighting > 0.5", scale=1.0, centered=True)
    passes = g.passes
    passes[-1].pop("target", None)
    return dict(
        slug="directional-blur", name="CX Directional Blur", orig="BCC Directional Blur", cat="Blurs", margin=256,
        desc="Motion-style blur along an angle: 4 log-step passes of 8 jittered taps (4096 effective samples), so "
             "long blurs are continuous streaks instead of repeated copies. Box or gaussian weighting.",
        params=[A("direction", "Direction", 90), F("blurLength", "Blur Length", 60, 0, 3000),
                E("weighting", "Weighting", ["Box", "Gaussian"], 1)],
        passes=passes)


# ---------------------------------------------------------------- Lens Blur (uniform hexagon / round bokeh)
LB_PREP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_down(aurea_source, uv);
    float q_t = aurea_srgb_to_linear(highlightThreshold) * max(q_c.a, 1e-4);
    float q_k = highlightGain * 4.0;
    return vec4(q_c.rgb + q_k * max(q_c.rgb - q_t, 0.0), q_c.a);
}
"""


def lens_blur():
    g = Graph()
    g.add(LB_PREP, "lbp", 0.5)
    rad = "blurRadius"
    cons, ins = hex_bokeh(g, "hb", "lbp", rad, "irisRotation", active_b="irisShape > 0.5",
                          aniso="exp(anamorphic)", scale=0.5)
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_b = hb_hex(uv, irisShape > 0.5);
    float q_th = aurea_srgb_to_linear(highlightThreshold) * max(q_b.a, 1e-4);
    float q_k = highlightGain * 4.0;
    q_b.rgb = mix(q_b.rgb, q_th + (q_b.rgb - q_th) / (1.0 + q_k), step(q_th, q_b.rgb));
    float q_t = clamp((blurRadius - 0.75) / 3.0, 0.0, 1.0);
    return mix(q_o, q_b, q_t);
}
"""
    return dict(
        slug="lens-blur", name="CX Lens Blur", orig="BCC Lens Blur", cat="Blurs", margin=128,
        desc="Defocus with a true uniform bokeh kernel: a hexagon built from three skewed one-sided box "
             "convolutions (or a near-round 12-sided iris from two hexagons), with highlight boost so bright "
             "points open into crisp bokeh shapes, iris rotation and anamorphic squeeze. Cost does not grow with radius.",
        params=[F("blurRadius", "Blur Radius", 18, 0, 400), E("irisShape", "Iris Shape", ["Hexagon", "Round (12-sided)"], 1),
                A("irisRotation", "Iris Rotation", 0), F("highlightThreshold", "Highlight Threshold", 0.75, 0, 1.5),
                F("highlightGain", "Highlight Gain", 1.0, 0, 10), F("anamorphic", "Anamorphic", 0.0, -1, 1)],
        passes=g.final(final, ins))


# ---------------------------------------------------------------- Radial Blur
def radial_blur():
    g = Graph()
    z = radial_chain(g, "rz", "aurea_source", "center", "blurType < 0.5 ? blurAmount : 0.0", "zoom", 1.0,
                     active="blurType < 0.5", centered=True)
    s = radial_chain(g, "rs", z, "center", "blurAmount * 3.14159265", "spin", 1.0, active="blurType > 0.5")
    g.passes[-1].pop("target", None)
    return dict(
        slug="radial-blur", name="CX Radial Blur", orig="BCC Radial Blur", cat="Blurs", margin=64,
        desc="Zoom (geometric steps, exact coverage) or spin blur around a centre, 3 passes x 16 jittered taps "
             "(4096 effective samples) at full resolution: smooth even at large amounts.",
        params=[PT("center", "Center", (0.5, 0.5)), E("blurType", "Type", ["Zoom", "Spin"]),
                F("blurAmount", "Amount", 0.12, 0, 0.95)],
        passes=g.passes)


# ---------------------------------------------------------------- Tilt-Shift (variable blur)
def tilt_shift():
    g = Graph()
    cons, ins = blur_pyramid(g, "tp", "aurea_source", levels=7)
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(focusCenter) * aurea.layer.xy;
    vec2 q_n = vec2(sin(focusAngle), -cos(focusAngle));
    float q_d = focusShape < 0.5 ? abs(dot(q_p - q_c, q_n)) : length(q_p - q_c);
    float q_t = clamp((q_d - focusWidth * 0.5) / max(falloff, 1.0), 0.0, 1.0);
    q_t = q_t * q_t * (3.0 - 2.0 * q_t);
    vec4 q_b = tp_var(uv, maxBlur * 0.5 * q_t);
    vec4 q_s = aurea_unpremultiply(q_b);
    float q_l = aurea_luma(q_s.rgb);
    q_s.rgb = max(mix(vec3(q_l), q_s.rgb, 1.0 + saturation), 0.0);
    q_s.rgb = max((q_s.rgb - 0.18) * (1.0 + contrast) + 0.18, 0.0);
    vec4 q_o = aurea_premultiply(q_s);
    if (showFocus > 0.5) q_o.rgb = mix(q_o.rgb, vec3(1.0, 0.2, 0.2) * q_o.a, 0.35 * (1.0 - q_t));
    return q_o;
}
"""
    return dict(
        slug="tilt-shift", name="CX Tilt-Shift", orig="BCC Tilt-Shift", cat="Blurs", margin=128,
        desc="Miniature look with a continuously varying blur: 7 exact gaussian levels (2 to 128 px) blended per "
             "pixel by distance from a focus band or circle, plus saturation and contrast.",
        params=[PT("focusCenter", "Focus Center", (0.5, 0.6)), A("focusAngle", "Focus Angle", 0),
                E("focusShape", "Focus Shape", ["Band", "Circle"]), F("focusWidth", "Focus Width", 160, 0, 4000),
                F("falloff", "Falloff", 320, 1, 4000), F("maxBlur", "Max Blur", 40, 0, 256),
                F("saturation", "Saturation", 0.25, -1, 2), F("contrast", "Contrast", 0.1, -1, 1),
                B("showFocus", "Show Focus Area", False)],
        passes=g.final(final, ins))


# ---------------------------------------------------------------- Unsharp Mask
def unsharp_mask():
    g = Graph()
    cons, ins = gauss_stack(g, "us", "radius", clamp_expr="true")
    final = cons + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_b = us_blur(uv);
    vec4 q_so = aurea_unpremultiply(q_o); vec4 q_sb = aurea_unpremultiply(q_b);
    vec3 q_lin = q_so.rgb;
    q_so.rgb = q_tosrgb(min(q_so.rgb, vec3(1.0))); q_sb.rgb = q_tosrgb(min(q_sb.rgb, vec3(1.0)));
    vec3 q_d;
    if (sharpenChannel < 0.5) { float q_dl = aurea_luma(q_so.rgb) - aurea_luma(q_sb.rgb); q_d = vec3(q_dl); }
    else q_d = q_so.rgb - q_sb.rgb;
    float q_m = max(abs(q_d.r), max(abs(q_d.g), abs(q_d.b)));
    float q_k = smoothstep(threshold, threshold * 1.5 + 1e-4, q_m);
    vec3 q_r = q_tolin(clamp(q_so.rgb + q_d * amount * q_k, 0.0, 1.0)) + max(q_lin - 1.0, 0.0);
    return vec4(q_r * q_o.a, q_o.a);
}
"""
    return dict(
        slug="unsharp-mask", name="CX Unsharp Mask", orig="BCC Unsharp Mask", cat="Blurs",
        desc="Unsharp mask with an exact gaussian of any radius, amount, threshold (no halo on flat areas) and "
             "luminance-only or RGB sharpening, computed on straight colour.",
        params=[F("amount", "Amount", 0.6, 0, 10), F("radius", "Radius", 1.5, 0.1, 200), F("threshold", "Threshold", 0.0, 0, 0.5),
                E("sharpenChannel", "Channel", ["Luminance", "RGB"])],
        passes=g.final(final, ins))


# ---------------------------------------------------------------- Distortions (single pass, q_warp resampling)
WARP_FINAL = r"""
    vec4 q_wc = q_warp(aurea_source, q_suv);
    return q_wc * q_keep;
"""

TURBULENCE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    float q_t = evolution + aurea.time.x * evolveSpeed * 0.25;
    vec2 q_q = (q_p - offsetTurbulence * aurea.layer.xy) / max(turbSize, 1.0);
    int q_oct = int(clamp(complexity, 1.0, 8.0));
    vec2 q_d;
    if (turbulenceType < 0.5) q_d = vec2(q_noise(vec3(q_q, q_t)), q_noise(vec3(q_q + 31.7, q_t)));
    else if (turbulenceType < 1.5) q_d = vec2(q_fbm(vec3(q_q, q_t), q_oct, 0.5, 2.0), q_fbm(vec3(q_q + 31.7, q_t), q_oct, 0.5, 2.0)) * 1.4;
    else {
        vec2 q_w = vec2(q_fbm(vec3(q_q, q_t), q_oct, 0.5, 2.0), q_fbm(vec3(q_q + 5.2, q_t), q_oct, 0.5, 2.0));
        q_d = vec2(q_fbm(vec3(q_q + 2.0 * q_w, q_t), q_oct, 0.5, 2.0), q_fbm(vec3(q_q + 2.0 * q_w + 31.7, q_t), q_oct, 0.5, 2.0)) * 1.4;
    }
    if (displaceDirection > 0.5 && displaceDirection < 1.5) q_d.y = 0.0;
    if (displaceDirection > 1.5) q_d.x = 0.0;
    float q_pin = 1.0;
    if (pinEdges > 0.5) { vec2 q_l = aurea_layer_uv(uv); vec2 q_e = min(q_l, 1.0 - q_l) * aurea.layer.xy; q_pin = smoothstep(0.0, max(amount, 1.0) * 2.0, min(q_e.x, q_e.y)); }
    vec2 q_suv = uv - aurea_px_to_uv(q_d * amount * q_pin);
    float q_keep = 1.0;
""" + WARP_FINAL + "}\n"

RIPPLE = r"""
float rp_h(float q_r, float q_t) {
    float q_k = 6.2831853 / max(wavelength, 1.0);
    float q_ph = q_r * q_k - q_t;
    float q_env = exp(-q_r / max(decay, 1.0));
    if (rippleMode > 0.5) { float q_x = (q_r - ringRadius) / max(wavelength * ringWidth, 1.0); q_env = exp(-q_x * q_x); }
    return sin(q_ph) * q_env;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = q_p - q_c; float q_r = length(q_v); vec2 q_n = q_v / max(q_r, 1e-3);
    float q_t = aurea.time.x * speed * 6.2831853 + phase;
    float q_e = 0.5;
    float q_g = (rp_h(q_r + q_e, q_t) - rp_h(max(q_r - q_e, 0.0), q_t)) / (2.0 * q_e);
    float q_h = rp_h(q_r, q_t);
    vec2 q_suv = uv - aurea_px_to_uv(q_n * q_h * amplitude);
    vec4 q_c4 = q_warp(aurea_source, q_suv);
    float q_spec = clamp(q_g * amplitude, -1.0, 1.0);
    float q_hl = pow(max(q_spec, 0.0), 3.0) * highlights * 1.2 - pow(max(-q_spec, 0.0), 2.0) * highlights * 0.35;
    q_c4.rgb = max(q_c4.rgb * (1.0 + min(q_hl, 0.0)) + vec3(max(q_hl, 0.0)) * q_c4.a, 0.0);
    return max(q_c4, vec4(0.0));
}
"""

WAVE = r"""
float wv_f(float q_x, int q_ty) {
    float q_f = fract(q_x / 6.2831853);
    if (q_ty == 1) return 1.0 - 4.0 * abs(q_f - 0.5);
    if (q_ty == 2) return clamp(sin(q_x) * 6.0, -1.0, 1.0);
    if (q_ty == 3) return 2.0 * smoothstep(0.0, 0.92, q_f) - 1.0 - 2.0 * smoothstep(0.92, 1.0, q_f) + 0.0;
    return sin(q_x);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy - aurea_layer_uv(pinCenter) * aurea.layer.xy;
    vec2 q_dir = vec2(sin(waveDirection), -cos(waveDirection));
    vec2 q_perp = vec2(-q_dir.y, q_dir.x);
    float q_x = dot(q_p, q_perp) / max(wavelength, 1.0) * 6.2831853 - aurea.time.x * speed * 6.2831853 + phase;
    float q_d = wv_f(q_x, int(waveType + 0.5)) * amplitude;
    vec2 q_suv = uv - aurea_px_to_uv(q_dir * q_d);
    float q_keep = 1.0;
""" + WARP_FINAL + "}\n"

BULGE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_r = vec2(max(radiusX, 1.0), max(radiusY, 1.0));
    vec2 q_q = (q_p - q_c) / q_r;
    float q_d = length(q_q);
    vec2 q_s = q_q;
    if (q_d < 1.0) {
        float q_f = 1.0 - q_d * q_d; q_f = q_f * q_f;
        float q_k = amount >= 0.0 ? 1.0 / (1.0 + amount * q_f) : 1.0 - amount * q_f * 0.9;
        q_s = q_q * q_k;
    }
    vec2 q_suv = aurea_uv_from_layer((q_c + q_s * q_r) / aurea.layer.xy);
    float q_keep = 1.0;
""" + WARP_FINAL + "}\n"

FISH_EYE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    float q_R = length(aurea.layer.xy) * 0.5;
    vec2 q_q = (q_p - q_c) / q_R / max(zoom, 0.05);
    float q_r2 = dot(q_q, q_q);
    vec3 q_k = vec3(1.0 - chroma * 0.02, 1.0, 1.0 + chroma * 0.02);
    vec4 q_out = vec4(0.0);
    for (int q_i = 0; q_i < 3; ++q_i) {
        float q_f = 1.0 + amount * q_k[q_i] * q_r2 + amount * amount * 0.25 * q_r2 * q_r2;
        vec2 q_suv = aurea_uv_from_layer((q_c + q_q * q_f * q_R) / aurea.layer.xy);
        vec4 q_s = q_warp(aurea_source, q_suv);
        if (q_i == 0) q_out.r = q_s.r; else if (q_i == 1) { q_out.g = q_s.g; q_out.a = q_s.a; } else q_out.b = q_s.b;
    }
    if (edgeMode > 0.5) q_out = q_out + vec4(fillColor.rgb, 1.0) * (1.0 - q_out.a);
    return q_out;
}
"""

PRISM = r"""
vec3 pr_w(float q_t) {
    vec3 q_c = clamp(vec3(1.5 - abs(4.0 * q_t - 1.0), 1.5 - abs(4.0 * q_t - 2.0), 1.5 - abs(4.0 * q_t - 3.0)), 0.0, 1.0);
    return q_c * q_c * (3.0 - 2.0 * q_c);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_dir = prismMode < 0.5 ? vec2(sin(prismAngle), -cos(prismAngle)) : (q_p - q_c) / max(length(aurea.layer.xy) * 0.5, 1.0);
    vec3 q_acc = vec3(0.0); vec3 q_ws = vec3(0.0); float q_a = 0.0;
    float q_j = q_jit0();
    for (int q_i = 0; q_i < 24; ++q_i) {
        float q_t = (float(q_i) + q_j) / 24.0;
        vec3 q_w = pr_w(q_t);
        vec2 q_off = q_dir * (q_t - 0.5) * spread;
        vec4 q_s = texture(aurea_source, uv - aurea_px_to_uv(q_off));
        q_acc += q_s.rgb * q_w; q_ws += q_w; q_a += q_s.a;
    }
    vec3 q_rgb = q_acc / q_ws;
    vec4 q_o = texture(aurea_source, uv);
    vec4 q_r = vec4(q_rgb, max(q_a / 24.0, max(q_rgb.r, max(q_rgb.g, q_rgb.b)) * 0.0 + q_a / 24.0));
    q_r.a = clamp(max(q_r.a, max(q_r.r, max(q_r.g, q_r.b))), 0.0, 1.0);
    return mix(q_o, q_r, mixAmount);
}
"""

POLAR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = aurea_layer_uv(uv) * aurea.layer.xy;
    vec2 q_c = aurea_layer_uv(center) * aurea.layer.xy;
    vec2 q_v = q_p - q_c; float q_r = length(q_v); float q_a = atan(q_v.y, q_v.x);
    float q_m;
    if (mapSource < 0.5) q_m = aurea_luma(aurea_unpremultiply(texture(aurea_source, uv)).rgb) * 2.0 - 1.0;
    else q_m = q_fbm(vec3(q_p / max(noiseSize, 1.0), aurea.time.x * 0.3), 5, 0.5, 2.0) * 1.4;
    q_r = max(q_r + q_m * radialAmount, 0.0);
    q_a += q_m * angularAmount * 0.01745329;
    vec2 q_s = q_c + vec2(cos(q_a), sin(q_a)) * q_r;
    vec2 q_suv = aurea_uv_from_layer(q_s / aurea.layer.xy);
    float q_keep = 1.0;
""" + WARP_FINAL + "}\n"

DISPMAP = r"""
float dm_ch(vec4 q_s, float q_c) {
    int q_i = int(q_c + 0.5);
    vec4 q_u = aurea_unpremultiply(q_s);
    if (q_i == 0) return q_u.r; if (q_i == 1) return q_u.g; if (q_i == 2) return q_u.b;
    if (q_i == 3) return q_s.a; if (q_i == 4) return aurea_luma(q_u.rgb);
    return 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_lu = aurea_layer_uv(uv);
    vec2 q_mu = q_lu;
    if (mapBehavior > 0.5) q_mu = fract(q_lu * max(mapTile, 1.0));
    vec4 q_m = mapLayer_connected ? texture(mapLayer, q_mu) : texture(aurea_source, aurea_uv_from_layer(q_mu));
    if (mapBlurSmooth > 0.5) {
        vec2 q_t = aurea_px_to_uv(vec2(2.0));
        vec4 q_a = mapLayer_connected ? texture(mapLayer, q_mu + vec2(q_t.x, 0.0)) : texture(aurea_source, aurea_uv_from_layer(q_mu) + vec2(q_t.x, 0.0));
        vec4 q_b = mapLayer_connected ? texture(mapLayer, q_mu - vec2(q_t.x, 0.0)) : texture(aurea_source, aurea_uv_from_layer(q_mu) - vec2(q_t.x, 0.0));
        vec4 q_cc = mapLayer_connected ? texture(mapLayer, q_mu + vec2(0.0, q_t.y)) : texture(aurea_source, aurea_uv_from_layer(q_mu) + vec2(0.0, q_t.y));
        vec4 q_d = mapLayer_connected ? texture(mapLayer, q_mu - vec2(0.0, q_t.y)) : texture(aurea_source, aurea_uv_from_layer(q_mu) - vec2(0.0, q_t.y));
        q_m = (q_m * 2.0 + q_a + q_b + q_cc + q_d) / 6.0;
    }
    float q_dx = (dm_ch(q_m, horizontalChannel) - 0.5) * 2.0 * maxHorizontal;
    float q_dy = (dm_ch(q_m, verticalChannel) - 0.5) * 2.0 * maxVertical;
    vec2 q_suv = uv - aurea_px_to_uv(vec2(q_dx, q_dy));
    if (wrapPixels > 0.5) q_suv = aurea_uv_from_layer(fract(aurea_layer_uv(q_suv)));
    float q_keep = 1.0;
""" + WARP_FINAL + "}\n"

CHANNELS = ["Red", "Green", "Blue", "Alpha", "Luminance", "Off"]


def distortions():
    return [
        dict(slug="turbulence", name="CX Turbulence", orig="BCC Turbulence", cat="Distortion", margin=100,
             desc="Animated noise displacement with gradient noise (smooth, fractal with rotated octaves, or "
                  "domain-warped), edge pinning and high-quality resampling.",
             params=[F("amount", "Amount (px)", 20, 0, 1000), F("turbSize", "Size (px)", 120, 2, 4000),
                     E("turbulenceType", "Type", ["Smooth", "Fractal", "Warped"], 1), F("complexity", "Complexity", 5, 1, 8),
                     E("displaceDirection", "Direction", ["Both", "Horizontal", "Vertical"]),
                     PT("offsetTurbulence", "Offset", (0.0, 0.0)), F("evolution", "Evolution", 0, -1000, 1000),
                     F("evolveSpeed", "Evolve Speed", 1, 0, 20), B("pinEdges", "Pin Edges", False)],
             frag=TURBULENCE, libs=["q"]),
        dict(slug="ripple", name="CX Ripple", orig="BCC Ripple", cat="Distortion", margin=60,
             desc="Concentric water ripples with decay or a single travelling ring, refraction-style displacement, "
                  "slope-based highlights and sharp resampling.",
             params=[PT("center", "Center", (0.5, 0.5)), F("amplitude", "Amplitude (px)", 8, 0, 300),
                     F("wavelength", "Wavelength (px)", 40, 2, 2000), F("speed", "Speed", 1, -10, 10),
                     A("phase", "Phase", 0), F("decay", "Decay (px)", 500, 1, 10000),
                     E("rippleMode", "Mode", ["Continuous", "Single Ring"]), F("ringRadius", "Ring Radius", 200, 0, 5000),
                     F("ringWidth", "Ring Width (wavelengths)", 1.5, 0.2, 20), F("highlights", "Highlights", 0.25, 0, 3)],
             frag=RIPPLE, libs=["q"]),
        dict(slug="wave", name="CX Wave", orig="BCC Wave", cat="Distortion", margin=60,
             desc="Travelling wave warp with sine, triangle, square or sawtooth profile in any direction.",
             params=[E("waveType", "Wave Type", ["Sine", "Triangle", "Square", "Sawtooth"]),
                     F("amplitude", "Amplitude (px)", 12, 0, 1000), F("wavelength", "Wavelength (px)", 120, 2, 8000),
                     A("waveDirection", "Direction", 90), F("speed", "Speed", 0.5, -10, 10), A("phase", "Phase", 0),
                     PT("pinCenter", "Origin", (0.5, 0.5))],
             frag=WAVE, libs=["q"]),
        dict(slug="bulge", name="CX Bulge", orig="BCC Bulge", cat="Distortion",
             desc="Elliptical bulge (positive) or pinch (negative) with a smooth C1 falloff and sharp bicubic "
                  "resampling inside the magnified area.",
             params=[PT("center", "Center", (0.5, 0.5)), F("radiusX", "Radius X", 260, 1, 8000),
                     F("radiusY", "Radius Y", 260, 1, 8000), F("amount", "Amount", 0.8, -1, 4)],
             frag=BULGE, libs=["q"]),
        dict(slug="fish-eye", name="CX Fish Eye", orig="BCC Fish Eye", cat="Distortion",
             desc="Barrel (positive) or pincushion (negative) lens distortion with a 4th-order term, zoom "
                  "compensation and optional lateral chromatic aberration.",
             params=[PT("center", "Center", (0.5, 0.5)), F("amount", "Amount", 0.35, -0.9, 3),
                     F("zoom", "Zoom", 1.0, 0.1, 4), F("chroma", "Chromatic Aberration", 0.0, 0, 5),
                     E("edgeMode", "Outside", ["Transparent", "Fill Color"]), C("fillColor", "Fill Color", "#000000")],
             frag=FISH_EYE, libs=["q"]),
        dict(slug="prism", name="CX Prism", orig="BCC Prism", cat="Distortion", margin=60,
             desc="Spectral dispersion: 24 jittered spectral samples spread linearly or radially and weighted by a "
                  "smooth spectrum, so edges split into continuous rainbows rather than three ghost copies.",
             params=[E("prismMode", "Mode", ["Linear", "Radial"]), F("spread", "Spread (px)", 24, 0, 500),
                     A("prismAngle", "Angle", 90), PT("center", "Center", (0.5, 0.5)), F("mixAmount", "Mix", 1.0, 0, 1)],
             frag=PRISM, libs=["q"]),
        dict(slug="polar-displacement", name="CX Polar Displacement", orig="BCC Polar Displacement", cat="Distortion",
             desc="Displaces pixels in polar coordinates around a centre (radially and angularly), driven by the "
                  "layer's luminance or by animated fractal noise.",
             params=[PT("center", "Center", (0.5, 0.5)), E("mapSource", "Map", ["Layer Luminance", "Fractal Noise"], 1),
                     F("radialAmount", "Radial Amount (px)", 30, -1000, 1000),
                     F("angularAmount", "Angular Amount (deg)", 6, -180, 180), F("noiseSize", "Noise Size", 200, 2, 4000)],
             frag=POLAR, libs=["q"]),
        dict(slug="displacement-map", name="CX Displacement Map", orig="BCC Displacement Map", cat="Distortion",
             desc="Displacement driven by a map layer (or the layer itself): any channel per axis, maximum shift, "
                  "optional smoothing, tile or stretch the map and wrap pixels around.",
             params=[LI("mapLayer", "Map Layer"), E("horizontalChannel", "Horizontal From", CHANNELS, 4),
                     F("maxHorizontal", "Max Horizontal (px)", 12, -2000, 2000),
                     E("verticalChannel", "Vertical From", CHANNELS, 4), F("maxVertical", "Max Vertical (px)", 12, -2000, 2000),
                     E("mapBehavior", "Map Behavior", ["Stretch", "Tile"]), F("mapTile", "Tiles", 2, 1, 50),
                     B("mapBlurSmooth", "Smooth Map", True), B("wrapPixels", "Wrap Pixels Around", False)],
             frag=DISPMAP, libs=["q"]),
    ]


EFFECTS = [gaussian_blur(), directional_blur(), lens_blur(), radial_blur(), tilt_shift(), unsharp_mask()] + distortions()
