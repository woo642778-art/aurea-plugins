"""Satori Curve Tracer counterpart: pencil sketch from Canny edges turned into smooth curves.

Pipeline (10 passes):
  1-2  gaussian pre-smoothing (Edge Smoothing)
  3    Sobel gradient: magnitude, direction and luminance
  4    Canny non-maximum suppression along the quantised gradient direction and double threshold
       (strong = 1, weak = 0.5), with the edge tangent stored
  5-6  hysteresis: weak edges connected to a strong edge within two pixels become strong (twice, so chains grow)
  7    curve smoothing: a line integral along the local tangent (both ways, following the tangent as it turns)
       averages each edge chain into a continuous, smooth curve and bridges small gaps, which gives the
       vector-like look; the curve tangent is kept
  8    final: the curves are drawn as pencil strokes. Several sketch strokes per curve are offset along the normal
       and slightly rotated, pressure varies along the curve, line width comes from a soft distance to the curve,
       graphite grain follows the stroke direction and paper texture shows through; optional tonal hatching shades
       dark areas. Strokes can be graphite, coloured from the image or a custom ink, over paper, the image or
       transparency.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

GRAD = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw;
    float q_l[9];
    for (int q_k = 0; q_k < 9; ++q_k) {
        vec4 q_c = texture(ctsb, uv + vec2(float(q_k % 3) - 1.0, float(q_k / 3) - 1.0) * q_t);
        q_l[q_k] = dot(px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0)), vec3(0.2126, 0.7152, 0.0722)) * q_c.a
                 + (1.0 - q_c.a) * alphaEdges;
    }
    float q_gx = (q_l[2] + 2.0 * q_l[5] + q_l[8]) - (q_l[0] + 2.0 * q_l[3] + q_l[6]);
    float q_gy = (q_l[6] + 2.0 * q_l[7] + q_l[8]) - (q_l[0] + 2.0 * q_l[1] + q_l[2]);
    return vec4(q_gx, q_gy, length(vec2(q_gx, q_gy)), q_l[4]);
}
"""
NMS = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw;
    vec4 q_g = texture(ctg, uv);
    float q_m = q_g.z;
    if (q_m < 1e-4) return vec4(0.0);
    vec2 q_d = q_g.xy / q_m;
    // quantise to 8 directions as in Canny, compare with both neighbours along the gradient
    float q_a = atan(q_d.y, q_d.x);
    float q_qa = floor(q_a / 0.78539816 + 0.5) * 0.78539816;
    vec2 q_o = vec2(cos(q_qa), sin(q_qa));
    q_o = vec2(abs(q_o.x) > 0.38 ? sign(q_o.x) : 0.0, abs(q_o.y) > 0.38 ? sign(q_o.y) : 0.0);
    float q_m1 = texture(ctg, uv + q_o * q_t).z, q_m2 = texture(ctg, uv - q_o * q_t).z;
    if (q_m < q_m1 || q_m < q_m2) return vec4(0.0);
    float q_hi = highThreshold * 0.01 * 4.0, q_lo = lowThreshold * 0.01 * 4.0;
    float q_e = q_m >= q_hi ? 1.0 : (q_m >= q_lo ? 0.5 : 0.0);
    return vec4(q_e, -q_d.y, q_d.x, q_m);            // edge class, tangent (perpendicular to gradient), magnitude
}
"""


def hyst(src):
    return PX + f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = aurea.resolution.zw;
    vec4 q_c = texture({src}, uv);
    if (q_c.x < 0.25 || q_c.x > 0.75) return q_c;
    for (int q_k = 0; q_k < 25; ++q_k) {{
        vec2 q_o = vec2(float(q_k % 5) - 2.0, float(q_k / 5) - 2.0);
        if (texture({src}, uv + q_o * q_t).x > 0.75) return vec4(1.0, q_c.yzw);
    }}
    return q_c;
}}"""


LIC = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw;
    vec4 q_c = texture(cth2, uv);
    // local tangent: from the nearest edge pixel in a 5x5 window (strong edges only)
    vec2 q_tan = vec2(0.0); float q_wsum = 0.0; float q_near = 0.0;
    for (int q_k = 0; q_k < 25; ++q_k) {
        vec2 q_o = vec2(float(q_k % 5) - 2.0, float(q_k / 5) - 2.0);
        vec4 q_n = texture(cth2, uv + q_o * q_t);
        if (q_n.x < 0.75) continue;
        float q_w = exp(-dot(q_o, q_o) * 0.35);
        vec2 q_tn = q_n.yz;
        if (dot(q_tn, q_tan) < 0.0) q_tn = -q_tn;
        q_tan += q_tn * q_w; q_wsum += q_w; q_near = max(q_near, q_w);
    }
    if (q_wsum <= 0.0) return vec4(0.0);
    q_tan = normalize(q_tan);
    float q_L = max(curveSmoothing, 0.0);
    int q_n = int(clamp(q_L, 1.0, 24.0));
    float q_acc = q_near, q_cnt = 1.0;
    for (int q_s = -1; q_s <= 1; q_s += 2) {
        vec2 q_pp = uv; vec2 q_d = q_tan * float(q_s);
        for (int q_i = 0; q_i < 24; ++q_i) {
            if (q_i >= q_n) break;
            q_pp += q_d * q_t * aurea.layer.z * max(px_k(), 0.5);
            vec4 q_e = texture(cth2, q_pp);
            float q_on = q_e.x > 0.75 ? 1.0 : 0.0;
            // look one pixel to either side so the integral follows the chain
            vec2 q_nm = vec2(-q_d.y, q_d.x) * q_t;
            q_on = max(q_on, max(texture(cth2, q_pp + q_nm).x > 0.75 ? 0.8 : 0.0, texture(cth2, q_pp - q_nm).x > 0.75 ? 0.8 : 0.0));
            if (q_e.x > 0.75) { vec2 q_nt = q_e.yz; if (dot(q_nt, q_d) < 0.0) q_nt = -q_nt; q_d = normalize(mix(q_d, q_nt, 0.5)); }
            float q_w = 1.0 - float(q_i) / float(q_n + 1);
            q_acc += q_on * q_w; q_cnt += q_w;
        }
    }
    float q_v = q_acc / q_cnt;
    return vec4(q_v, q_tan, q_c.w);
}
"""
FINAL = PX + r"""
float ct_line(vec2 q_q) {        // soft curve coverage around layer point q_q
    float q_w = max(lineWidth * px_k() * 0.5, 0.35);
    float q_best = 0.0;
    for (int q_k = 0; q_k < 9; ++q_k) {
        vec2 q_o = q_k == 0 ? vec2(0.0) : vec2(cos(float(q_k) * 0.785398), sin(float(q_k) * 0.785398)) * q_w;
        vec4 q_e = texture(ctl, px_uv(q_q + q_o));
        float q_v = smoothstep(curveThreshold * 0.01, curveThreshold * 0.01 + 0.25, q_e.x);
        q_best = max(q_best, q_v * (q_k == 0 ? 1.0 : 0.85));
    }
    return q_best;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec4 q_c0 = texture(ctl, uv);
    vec2 q_tan = length(q_c0.yz) > 0.1 ? normalize(q_c0.yz) : vec2(1.0, 0.0);
    float q_ink = 0.0;
    int q_ns = int(clamp(sketchStrokes, 1.0, 4.0) + 0.5);
    float q_ep = boilRate > 0.0 ? floor(aurea.time.x * boilRate) : 0.0;
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (q_k >= q_ns) break;
        vec3 q_h = q_hash3(vec3(float(q_k) * 13.0, randomSeed, q_ep));
        // each sketch stroke: offset along the normal and a small rotation about a wandering centre
        float q_off = (q_h.x - 0.5) * 2.0 * sketchOffset * px_k() * (q_k == 0 ? 0.3 : 1.0);
        float q_rot = (q_h.y - 0.5) * sketchRotation * 0.0174533;
        vec2 q_n = vec2(-q_tan.y, q_tan.x);
        vec2 q_wob = vec2(q_noise(vec3(q_p * 0.004 / max(px_k(), 0.1), float(q_k) * 7.0 + q_ep)),
                          q_noise(vec3(q_p * 0.004 / max(px_k(), 0.1) + 9.0, float(q_k) * 7.0 + q_ep))) * wobble * px_k();
        vec2 q_c = aurea.layer.xy * 0.5;
        vec2 q_q = q_c + px_rot(q_p - q_c, q_rot) + q_n * q_off + q_wob;
        float q_l = ct_line(q_q);
        // pressure along the curve
        float q_pr = 1.0 - pressureVariation * 0.01 * (0.5 + 0.5 * q_noise(vec3(dot(q_p, q_tan) * 0.02 / max(px_k(), 0.1), dot(q_p, q_n) * 0.004, float(q_k) + q_ep)));
        q_ink = 1.0 - (1.0 - q_ink) * (1.0 - q_l * q_pr * (q_k == 0 ? 1.0 : 0.7));
    }
    // tonal hatching of dark areas
    if (hatching > 0.0) {
        float q_lum = texture(ctg, uv).w;
        float q_dk = clamp((hatchStart * 0.01 - q_lum) / max(hatchStart * 0.01, 0.01), 0.0, 1.0);
        float q_sp = max(hatchSpacing * px_k(), 1.5);
        vec2 q_r1 = px_rot(q_p, hatchAngle);
        float q_j = q_noise(vec3(q_r1.y / q_sp * 0.7, randomSeed, 1.0)) * 0.3;
        float q_h1 = abs(fract(q_r1.x / q_sp + q_j) - 0.5) * q_sp;
        float q_line = 1.0 - smoothstep(0.3, 0.9 + 0.3 * px_k(), q_h1);
        float q_h = q_line * smoothstep(0.05, 0.4, q_dk);
        if (q_dk > 0.55) {
            vec2 q_r2 = px_rot(q_p, hatchAngle + 1.5707963);
            float q_h2 = abs(fract(q_r2.x / q_sp + 0.37) - 0.5) * q_sp;
            q_h = max(q_h, (1.0 - smoothstep(0.3, 0.9 + 0.3 * px_k(), q_h2)) * smoothstep(0.55, 0.8, q_dk));
        }
        q_ink = 1.0 - (1.0 - q_ink) * (1.0 - q_h * hatching * 0.01);
    }
    // graphite grain along the stroke and paper tooth
    float q_gr = q_noise(vec3(px_rot(q_p, -atan(q_tan.y, q_tan.x)) * vec2(0.08, 0.6) / max(px_k(), 0.1), 3.0));
    float q_tooth = q_noise(vec3(q_p * 0.35 / max(px_k(), 0.1), 11.0)) * 0.5 + q_noise(vec3(q_p * 0.09 / max(px_k(), 0.1), 13.0)) * 0.5;
    q_ink *= clamp(1.0 - grain * 0.01 * (0.5 + 0.5 * q_gr) * 0.8 - paperTexture * 0.01 * max(q_tooth, 0.0) * 0.6, 0.0, 1.0);
    q_ink = clamp(q_ink * strokeOpacity * 0.01, 0.0, 1.0);
    // colours
    int q_cm = int(strokeColorMode + 0.5);
    vec3 q_inkc = q_cm == 0 ? px_tolin(graphite.rgb) : (q_cm == 1 ? (q_src.a > 0.0 ? q_src.rgb / q_src.a : vec3(0.0)) * 0.6 : px_tolin(inkColor.rgb));
    int q_bg = int(background + 0.5);
    vec3 q_paper = px_tolin(paperColor.rgb) * (1.0 - paperTexture * 0.01 * 0.08 * (0.5 - 0.5 * q_tooth));
    vec4 q_out;
    if (q_bg == 0) q_out = vec4(mix(q_paper, q_inkc, q_ink), 1.0);
    else if (q_bg == 1) q_out = vec4(mix(q_src.rgb, q_inkc * q_src.a, q_ink), q_src.a);
    else if (q_bg == 2) {
        vec3 q_tint = mix(q_paper, q_src.a > 0.0 ? q_src.rgb / q_src.a : q_paper, colorWash * 0.01);
        q_out = vec4(mix(q_tint, q_inkc, q_ink), 1.0);
    } else q_out = vec4(q_inkc * q_ink, q_ink);
    if (keepAlpha > 0.5) q_out *= q_src.a;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def curve_tracer():
    g = G()
    dir_gauss(g, "cts", "aurea_source", "edgeSmoothing * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 1.0, prelude=PX)
    g.add(GRAD, "ctg", 1.0, ["ctsb"])
    g.add(NMS, "ctn", 1.0, ["ctg"])
    g.add(hyst("ctn"), "cth1", 1.0, ["ctn"])
    g.add(hyst("cth1"), "cth2", 1.0, ["cth1"])
    g.add(LIC, "ctl", 1.0, ["cth2"])
    g.final(FINAL, ["ctl", "ctg"])
    params = [
        F("edgeSmoothing", "Edge Smoothing (px)", 2, 0, 40),
        F("lowThreshold", "Low Threshold (%)", 6, 0, 100),
        F("highThreshold", "High Threshold (%)", 14, 0, 100),
        F("alphaEdges", "Trace Alpha Edges", 1, 0, 1),
        F("curveSmoothing", "Curve Smoothing (px)", 10, 1, 24),
        F("curveThreshold", "Curve Threshold (%)", 22, 0, 100),
        F("lineWidth", "Line Width (px)", 1.6, 0.3, 20),
        I("sketchStrokes", "Sketch Strokes", 3, 1, 4),
        F("sketchOffset", "Stroke Offset (px)", 1.6, 0, 30),
        F("sketchRotation", "Stroke Rotation (deg)", 0.6, 0, 10),
        F("wobble", "Wobble (px)", 1.5, 0, 30),
        F("pressureVariation", "Pressure Variation (%)", 45, 0, 100),
        F("hatching", "Tonal Hatching (%)", 0, 0, 100),
        F("hatchStart", "Hatch Below Brightness (%)", 45, 0, 100),
        F("hatchSpacing", "Hatch Spacing (px)", 6, 2, 60),
        A("hatchAngle", "Hatch Angle", 45),
        F("grain", "Graphite Grain (%)", 45, 0, 100),
        F("paperTexture", "Paper Texture (%)", 40, 0, 100),
        F("strokeOpacity", "Stroke Opacity (%)", 100, 0, 200),
        E("strokeColorMode", "Stroke Colour", ["Graphite", "From Image", "Custom Ink"], 0),
        C("graphite", "Graphite Colour", "#2B2B30"), C("inkColor", "Custom Ink", "#1B3A8C"),
        E("background", "Background", ["Paper", "Over Image", "Paper With Colour Wash", "Transparent"], 0),
        C("paperColor", "Paper Colour", "#F4F1EA"),
        F("colorWash", "Colour Wash (%)", 35, 0, 100),
        F("boilRate", "Boil (redraws per second)", 0, 0, 30),
        B("keepAlpha", "Keep Layer Alpha"),
        F("randomSeed", "Random Seed", 1, 0, 10000),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Pencil Sketch", "set": {}},
        {"name": "Clean Line Art", "set": {"sketchStrokes": 1, "wobble": 0, "pressureVariation": 0, "grain": 0, "paperTexture": 0, "lineWidth": 1.4}},
        {"name": "Loose Sketch", "set": {"sketchStrokes": 4, "sketchOffset": 3.5, "sketchRotation": 1.5, "wobble": 4}},
        {"name": "Shaded Drawing", "set": {"hatching": 70, "hatchStart": 55}},
        {"name": "Ink Pen", "set": {"strokeColorMode": 2, "sketchStrokes": 1, "grain": 5, "lineWidth": 2.2, "pressureVariation": 25}},
        {"name": "Coloured Pencil", "set": {"strokeColorMode": 1, "background": 2, "colorWash": 30, "hatching": 40}},
        {"name": "Lines Over Footage", "set": {"background": 1, "strokeColorMode": 0, "sketchStrokes": 2, "grain": 20, "lineWidth": 2.2, "strokeOpacity": 150}},
        {"name": "White Chalk", "set": {"background": 0, "paperColor": "#1C2321", "graphite": "#EDEDE6", "grain": 70, "paperTexture": 70}},
        {"name": "Fine Detail", "set": {"edgeSmoothing": 0.8, "lowThreshold": 4, "highThreshold": 9, "lineWidth": 1.0}},
        {"name": "Bold Outlines", "set": {"edgeSmoothing": 3, "lowThreshold": 4, "highThreshold": 10, "lineWidth": 3.5, "sketchStrokes": 2}},
        {"name": "Boiling Animation", "set": {"boilRate": 8, "sketchStrokes": 3, "wobble": 3}},
        {"name": "Transparent Strokes", "set": {"background": 3}},
    ]
    return fx("curve-tracer", "Curve Tracer", "Curve Tracer", "Stylize",
              "Pencil sketch from Canny edges: smoothing, Sobel gradient, non-maximum suppression, double threshold"
              " and hysteresis, then a line integral along the edge tangent turns edge chains into smooth curves"
              " drawn as pencil strokes with several sketch strokes, wobble, pressure, graphite grain, paper texture,"
              " optional tonal hatching and graphite, image or custom ink colour over paper, the image or transparency.",
              params, g.passes, presets=presets)


EFFECTS = [curve_tracer()]
