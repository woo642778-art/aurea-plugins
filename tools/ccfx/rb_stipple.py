"""Rowbyte Stipple and Fast Bokeh counterparts.

Stipple: temporally coherent stippling. Dots are anchored to a fine lattice and switched on by an ordered (8x8 Bayer
rank plus hash) threshold against the local darkness, which spreads them evenly (close to blue noise) with a
density proportional to tone. Each dot is then relaxed towards darker areas by a few gradient-descent steps on the
smoothed tone, the way a physics relaxation clusters dots in dark regions, and drifts with slow noise, so the
pattern moves continuously with the footage instead of flickering. Dots can grow with darkness, be circles, squares
or streaks along the image contours, take ink, footage or gradient colour, and sit on paper or transparency.

Fast Bokeh: depth-map lens blur built on the KX Bokeh engine of this repository (gather with a real iris, highlights,
anamorphic aspect, custom shape layer, focus point and zones), presented with the Fast Bokeh controls and presets.
"""
from lib import F, I, A, PT, C, B, E, LI, GR, vis
from px_common import G, PX, fx, dir_gauss
import kx_bokeh

ST = PX + r"""
float st_tone(vec2 q_p) {               // darkness 0..1 from the smoothed footage
    vec4 q_c = texture(stbb, px_uv(clamp(q_p, vec2(0.5), aurea.layer.xy - 0.5)));
    float q_l = px_l(px_tosrgb(aurea_unpremultiply(q_c).rgb));
    q_l = mix(1.0, q_l, q_c.a);
    q_l = clamp((q_l - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01, 0.0, 1.0);
    float q_d = invertTone > 0.5 ? q_l : 1.0 - q_l;
    return pow(q_d, max(gamma, 0.05));
}
float st_bayer(vec2 q_c) {              // 8x8 ordered (Bayer) rank 0..1: M2 = [[0,2],[3,1]] nested
    vec2 q_m = mod(q_c, 8.0);
    float q_r = 0.0, q_w = 16.0;
    for (int q_i = 0; q_i < 3; ++q_i) {
        vec2 q_b = mod(floor(q_m / exp2(float(q_i))), 2.0);
        float q_x = abs(q_b.x - q_b.y);                 // xor of the two bits
        q_r += (2.0 * q_x + q_b.y) * q_w;               // the lowest bit level is the most significant
        q_w *= 0.25;
    }
    return q_r / 64.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_s = max(spacing * px_k(), 1.5);
    vec2 q_cell = floor(q_p / q_s);
    float q_t = aurea.time.x * driftSpeed;
    float q_bf = boilFps > 0.0 ? floor(aurea.time.x * boilFps + 1e-3) : 0.0;
    float q_ink = 0.0;
    vec3 q_col = vec3(0.0);
    float q_best = 1e9;
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {
        vec2 q_c = q_cell + vec2(float(q_i), float(q_j));
        vec3 q_h = q_hash3(vec3(q_c, seed + q_bf * 7.0));
        vec2 q_a = (q_c + 0.5 + (q_h.xy - 0.5) * jitter * 0.01) * q_s;
        q_a += vec2(q_noise(vec3(q_c * 0.21, q_t)), q_noise(vec3(q_c * 0.21 + 7.0, q_t))) * drift * px_k();
        float q_d0 = st_tone(q_a);
        // existence: ordered threshold against darkness (density proportional to tone)
        float q_rank = fract(st_bayer(q_c) + q_h.z * randomness * 0.01);
        if (q_rank >= q_d0 * density * 0.01) continue;
        // relaxation: walk towards darker tone along the gradient
        vec2 q_pt = q_a;
        float q_e = q_s * 0.75;
        for (int q_k = 0; q_k < 3; ++q_k) {
            if (relax <= 0.0) break;
            vec2 q_g = vec2(st_tone(q_pt + vec2(q_e, 0.0)) - st_tone(q_pt - vec2(q_e, 0.0)),
                            st_tone(q_pt + vec2(0.0, q_e)) - st_tone(q_pt - vec2(0.0, q_e)));
            q_pt += q_g * relax * 0.01 * q_s * 1.5;
        }
        float q_dk = st_tone(q_pt);
        float q_r = q_s * 0.5 * dotSize * 0.01 * mix(1.0, 0.35 + 0.9 * q_dk, sizeByTone * 0.01) * (1.0 + (q_h.x - 0.5) * sizeRandom * 0.01);
        vec2 q_v = q_p - q_pt;
        float q_dd;
        int q_sh = int(dotShape + 0.5);
        if (q_sh == 0) q_dd = length(q_v);
        else if (q_sh == 1) q_dd = max(abs(q_v.x), abs(q_v.y));
        else {
            // streak along the contour (perpendicular to the tone gradient)
            vec2 q_g = vec2(st_tone(q_pt + vec2(q_s, 0.0)) - st_tone(q_pt - vec2(q_s, 0.0)),
                            st_tone(q_pt + vec2(0.0, q_s)) - st_tone(q_pt - vec2(0.0, q_s)));
            vec2 q_tn = length(q_g) > 1e-4 ? normalize(vec2(-q_g.y, q_g.x)) : px_rot(vec2(1.0, 0.0), streakAngle);
            float q_L = streakLength * 0.01 * q_s;
            float q_u = clamp(dot(q_v, q_tn), -q_L, q_L);
            q_dd = length(q_v - q_tn * q_u);
        }
        float q_cv = 1.0 - smoothstep(q_r - 0.6 - softness * 0.01 * q_r, q_r + 0.5, q_dd);
        if (q_cv > 0.0) {
            vec3 q_dc;
            int q_cm = int(colorMode + 0.5);
            if (q_cm == 0) q_dc = px_tolin(inkColor.rgb);
            else if (q_cm == 1) q_dc = aurea_unpremultiply(texture(aurea_source, px_uv(clamp(q_pt, vec2(0.5), aurea.layer.xy - 0.5)))).rgb;
            else q_dc = px_tolin(stippleGradient(clamp(q_dk, 0.0, 1.0)).rgb);
            if (q_dd < q_best || q_cv > q_ink) { q_best = q_dd; q_col = q_dc; }
            q_ink = max(q_ink, q_cv);
        }
    }
    q_ink *= dotOpacity * 0.01;
    vec4 q_out;
    if (int(background + 0.5) == 0) q_out = vec4(mix(px_tolin(paperColor.rgb), q_col, q_ink), 1.0);
    else if (int(background + 0.5) == 1) q_out = vec4(q_col * q_ink, q_ink);
    else q_out = vec4(mix(q_src.rgb, q_col * q_src.a, q_ink), q_src.a);
    if (keepAlpha > 0.5) q_out *= q_src.a;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def stipple():
    g = G()
    dir_gauss(g, "stb", "aurea_source", "spacing * smoothing * 0.01 * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)",
              0.5, prelude=PX)
    g.final(ST, ["stbb"])
    params = [
        F("spacing", "Dot Spacing (px)", 6, 1.5, 100),
        F("density", "Density (%)", 100, 0, 200),
        F("dotSize", "Dot Size (%)", 70, 5, 300),
        F("sizeByTone", "Size From Darkness (%)", 40, 0, 100),
        F("sizeRandom", "Size Randomness (%)", 20, 0, 100),
        E("dotShape", "Dot Shape", ["Circle", "Square", "Streak"], 0),
        F("streakLength", "Streak Length (%)", 120, 0, 1000),
        A("streakAngle", "Streak Angle (flat areas)", 0),
        F("softness", "Softness (%)", 10, 0, 100),
        F("relax", "Relaxation (%)", 50, 0, 100),
        F("jitter", "Jitter (%)", 70, 0, 100),
        F("randomness", "Order Randomness (%)", 35, 0, 100),
        F("smoothing", "Tone Smoothing (%)", 60, 0, 400),
        F("contrast", "Contrast (%)", 110, 0, 400), F("brightness", "Brightness (%)", 0, -100, 100),
        F("gamma", "Gamma", 1, 0.2, 4),
        B("invertTone", "Dots In Bright Areas", False),
        F("drift", "Drift (px)", 0, 0, 100), F("driftSpeed", "Drift Speed", 0.5, 0, 10),
        F("boilFps", "Re-roll Rate (0 = coherent)", 0, 0, 30),
        E("colorMode", "Dot Colour", ["Ink", "From Layer", "Gradient By Tone"], 0),
        C("inkColor", "Ink Colour", "#151515"),
        GR("stippleGradient", "Gradient"),
        F("dotOpacity", "Dot Opacity (%)", 100, 0, 100),
        E("background", "Background", ["Paper", "Transparent", "Over Layer"], 0),
        C("paperColor", "Paper Colour", "#F4F0E6"),
        I("seed", "Random Seed", 1, 0, 9999),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Ink Stipple", "set": {}},
        {"name": "Fine Pointillism", "set": {"spacing": 3.5, "dotSize": 80, "sizeByTone": 20}},
        {"name": "Coarse Dots", "set": {"spacing": 14, "dotSize": 90, "sizeByTone": 70}},
        {"name": "Colour Stipple", "set": {"colorMode": 1, "spacing": 5, "background": 0, "paperColor": "#FFFFFF"}},
        {"name": "White On Black", "set": {"invertTone": True, "inkColor": "#F2F2F2", "paperColor": "#060606"}},
        {"name": "Contour Streaks", "set": {"dotShape": 2, "streakLength": 200, "spacing": 8, "dotSize": 45}},
        {"name": "Drifting Dots", "set": {"drift": 6, "driftSpeed": 1}},
        {"name": "Neon Gradient", "set": {"colorMode": 2, "background": 1, "invertTone": True, "spacing": 5}},
        {"name": "Square Grid Dots", "set": {"dotShape": 1, "jitter": 0, "relax": 0, "randomness": 0, "spacing": 8}},
        {"name": "Boiling Sketch", "set": {"boilFps": 8, "spacing": 5}},
        {"name": "Strong Clustering", "set": {"relax": 100, "density": 140, "spacing": 4}},
    ]
    return fx("stipple", "Stipple", "Stipple", "Stylize",
              "Temporally coherent stippling: lattice-anchored dots switched on by an ordered threshold against tone"
              " (even, blue-noise-like spacing, density proportional to darkness), relaxed towards darker areas by"
              " gradient descent, with drift, size from darkness, circle / square / contour-streak dots, ink, footage"
              " or gradient colour, paper, transparent or over-layer output.",
              params, g.passes, presets=presets)


def fast_bokeh():
    e = kx_bokeh.bokeh()
    e = dict(e)
    e.update(slug="fast-bokeh", name="Fast Bokeh", orig="Fast Bokeh", cat="Blur & Sharpen")
    e["desc"] = ("Depth-of-field lens blur from a depth map layer: blur radius, polygonal or spherical iris with"
                 " rotation, roundness and anamorphic aspect, custom image bokeh shapes, highlights, chromatic"
                 " aberration, cat's eye, focus distance or focus point, near / far zone control and quality levels"
                 " (KX Bokeh engine of this repository).")
    ids = {p["id"] for p in e["params"]}
    presets = []
    for pr in e.get("presets", []):
        if all(k in ids for k in pr["set"]):
            presets.append(pr)
    e["presets"] = presets
    return e


EFFECTS = [stipple(), fast_bokeh()]
