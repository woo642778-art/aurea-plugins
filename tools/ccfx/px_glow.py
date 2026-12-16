"""PX glow tools (independent counterparts of Plugin Everything Deep Glow 1 and Deep Glow 2).

The glow kernel is built as a weighted sum of ten gaussian octaves (sigma 1 .. 512 layer px). For a weight per octave
proportional to sigma^(2 - 2p) the sum approximates a 1 / r^(2p) kernel, so p = 1 ("Falloff 1") is the physically based
inverse-square falloff of light scattered in a lens or atmosphere: an intense core and a long, slowly fading skirt
that no single gaussian gives. Radius sets a soft window over the octaves, so the skirt ends smoothly at the radius.

Passes: one extraction pass at half resolution (soft threshold knee, exposure, source mode, saturation, Karis average
against fireflies), nine octaves built incrementally (each a separable gaussian along two rotated axes, so the glow can
be anisotropic at any angle) at 1/2 .. 1/8 resolution, and one composite at full resolution that weights the octaves
per channel, adds chromatic aberration, tint, lens dirt and tone mapping.

Deep Glow 2 counterpart adds: per-channel radius multipliers (a spectral spread where red reaches further than blue,
like real lens scatter), multicolour tint by distance from the source, an image based glow source (another layer),
lens dirt lit by the wide part of the glow (procedural smudges, bokeh specks and fibres, or a dirt layer), and a
cinematic tone mapper (hue-preserving filmic shoulder) for HDR highlights.

All maths, defaults and presets are written independently.
"""
from lib import F, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

LEVELS = 9
SCALES = [0.5, 0.5, 0.25, 0.25, 0.125, 0.125, 0.125, 0.125, 0.125]


def _params(v2):
    p = [
        F("radius", "Radius", 120, 0, 1000),
        F("exposure", "Exposure", 1.0, 0, 20),
        F("threshold", "Threshold", 0.3, 0, 1),
        F("thresholdSmooth", "Threshold Smooth", 0.25, 0, 1),
        F("falloff", "Falloff (1 = inverse square)", 1.0, 0.5, 2.5),
        F("aspect", "Aspect Ratio (1 both, 2 horizontal, 0 vertical)", 1.0, 0, 2),
        A("angle", "Aspect Angle", 0),
        E("srcMode", "Glow Source", ["Color", "Luminance (White)", "Alpha"], 0),
        F("glowSat", "Glow Saturation", 100, 0, 300),
        F("caAmount", "Chromatic Aberration", 0, 0, 100),
        E("caMode", "Aberration Mode", ["Radial", "Linear"], 0),
        A("caAngle", "Aberration Angle", 0),
        PT("caCenter", "Aberration Center", (0.5, 0.5)),
        B("tintOn", "Tint", False),
        E("tintMode", "Tint Mode", ["Standard", "Overlay", "Colorize"], 0),
        C("tintColor", "Tint Color", "#FF9A3C"),
        F("tintAmount", "Tint Amount", 100, 0, 100),
    ]
    if v2:
        p += [
            F("multR", "Red Radius Multiplier", 1.0, 0.25, 4),
            F("multG", "Green Radius Multiplier", 1.0, 0.25, 4),
            F("multB", "Blue Radius Multiplier", 1.0, 0.25, 4),
            B("mcOn", "Multicolor Tint", False),
            C("mcInner", "Inner Color", "#FFFFFF"),
            C("mcMid", "Middle Color", "#FF8A3D"),
            C("mcOuter", "Outer Color", "#6A3DFF"),
            F("mcBias", "Color Spread Bias", 0, -100, 100),
            LI("glowLayer", "Image Based Glow Source"),
            F("glowLayerMix", "Source Layer Mix", 100, 0, 100),
            B("dirtOn", "Lens Dirt", False),
            F("dirtAmount", "Dirt Amount", 60, 0, 400),
            F("dirtScale", "Dirt Scale", 100, 20, 400),
            F("dirtSeed", "Dirt Seed", 3, 0, 1000),
            F("dirtSpecks", "Dirt Specks", 60, 0, 100),
            F("dirtSmudge", "Dirt Smudges", 50, 0, 100),
            LI("dirtLayer", "Dirt Layer"),
            E("tonemap", "Tonemapping", ["Off", "Cinematic", "Soft Shoulder", "Reinhard"], 0),
            F("tmExposure", "Tonemap Exposure", 0, -4, 4),
            F("tmRolloff", "Highlight Rolloff", 50, 0, 100),
            F("tmSat", "Highlight Saturation", 60, 0, 100),
            E("tmTarget", "Tonemap Applies To", ["Whole Result", "Glow Only"], 0),
        ]
    else:
        p += [LI("maskLayer", "Glow Mask Layer"),
              E("maskChannel", "Mask Channel", ["Alpha", "Luminance", "Inverted Alpha", "Inverted Luminance"], 0)]
    p += [
        E("blend", "Composite", ["Add", "Screen", "Lighten", "Glow Only", "Under"], 0),
        F("srcOpacity", "Source Opacity", 100, 0, 100),
        F("glowOpacity", "Glow Opacity", 100, 0, 400),
        E("glowAlpha", "Glow Alpha", ["Extend Alpha", "Light Only (keep alpha)"], 0),
        F("dither", "Dithering", 1.0, 0, 4),
    ]
    gates = {"tintMode": ("tintOn", True), "tintColor": ("tintOn", True), "tintAmount": ("tintOn", True),
             "mcInner": ("mcOn", True), "mcMid": ("mcOn", True), "mcOuter": ("mcOn", True), "mcBias": ("mcOn", True),
             "dirtAmount": ("dirtOn", True), "dirtScale": ("dirtOn", True), "dirtSeed": ("dirtOn", True),
             "dirtSpecks": ("dirtOn", True), "dirtSmudge": ("dirtOn", True), "dirtLayer": ("dirtOn", True),
             "caAngle": ("caMode", 1), "caCenter": ("caMode", 0)}
    p = [vis(q, *gates[q["id"]]) if q["id"] in gates else q for q in p]
    return p


def _extract(v2):
    src_read = "q_downk(aurea_source, uv)"
    if v2:
        src_read = ("(glowLayer_connected ? mix(q_downk(aurea_source, uv), texture(glowLayer, aurea_layer_uv(uv)), "
                    "glowLayerMix * 0.01) : q_downk(aurea_source, uv))")
    mask = ""
    if not v2:
        mask = """
    if (maskLayer_connected) {
        vec4 q_m = texture(maskLayer, aurea_layer_uv(uv));
        int q_mc = int(maskChannel + 0.5);
        float q_v = (q_mc == 0 || q_mc == 2) ? q_m.a : px_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
        if (q_mc >= 2) q_v = 1.0 - q_v;
        q_g *= q_v;
    }"""
    return PX + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = {src_read};
    float q_y = px_l(q_c.rgb);
    int q_sm = int(srcMode + 0.5);
    float q_key = q_sm == 2 ? q_c.a : q_y;
    float q_t = threshold;
    float q_s = max(thresholdSmooth * max(q_t, 0.05), 1e-4);
    // soft knee: quadratic between t - s and t + s, linear above (energy above the threshold is kept)
    float q_k = clamp(q_key - q_t + q_s, 0.0, 2.0 * q_s);
    q_k = q_k * q_k / (4.0 * q_s);
    float q_w = max(q_k, q_key - q_t) / max(q_key, 1e-5);
    if (q_t <= 0.0) q_w = 1.0;
    vec3 q_g = q_sm == 0 ? q_c.rgb : (q_sm == 1 ? vec3(q_y) : vec3(q_c.a));
    q_g *= q_w;
    float q_gl = px_l(q_g);
    q_g = max(mix(vec3(q_gl), q_g, glowSat * 0.01), 0.0);
    q_g *= exposure;{mask}
    return vec4(q_g, q_gl * exposure);
}}"""


def _final(v2, levels):
    reads = "\n".join(
        f"    q_L[{k}] = q_up({t}, q_u0); if (q_ca) {{ q_L[{k}].r = texture({t}, q_ur).r; q_L[{k}].b = texture({t}, q_ub).b; }}"
        for k, t in enumerate(levels))
    chan_w = ("vec3 q_R3 = max(radius, 1e-3) * vec3(multR, multG, multB);" if v2 else "vec3 q_R3 = vec3(max(radius, 1e-3));")
    tint_level = """
        if (mcOn > 0.5) {
            float q_tt = clamp(float(q_k) / 9.0, 0.0, 1.0);
            q_tt = pow(q_tt, exp2(-mcBias * 0.02));
            vec3 q_tc = q_tt < 0.5 ? mix(mcInner.rgb, mcMid.rgb, q_tt * 2.0) : mix(mcMid.rgb, mcOuter.rgb, q_tt * 2.0 - 1.0);
            q_wk *= q_tc / max(px_l(q_tc), 0.05) * 0.85 + 0.15;
        }""" if v2 else ""
    dirt = """
float dg_disc(vec2 q_p, float q_sc, float q_seed) {   // scattered soft bokeh specks (two cell layers)
    float q_acc = 0.0;
    for (int q_o = 0; q_o < 2; ++q_o) {
        float q_cs = q_sc * (q_o == 0 ? 1.0 : 0.45);
        vec2 q_g = q_p / q_cs; vec2 q_i = floor(q_g);
        for (int q_j = -1; q_j <= 1; ++q_j) for (int q_k = -1; q_k <= 1; ++q_k) {
            vec2 q_c = q_i + vec2(float(q_k), float(q_j));
            vec3 q_h = q_hash3(vec3(q_c, q_seed + float(q_o) * 31.0));
            if (q_h.z > 0.55) continue;
            vec2 q_ctr = q_c + q_h.xy;
            float q_r = (0.12 + 0.3 * fract(q_h.z * 7.3)) ;
            float q_d = length(q_g - q_ctr) / q_r;
            float q_ring = smoothstep(1.0, 0.85, q_d) * (0.55 + 0.45 * smoothstep(0.55, 0.95, q_d));
            q_acc += q_ring * (0.35 + 0.65 * fract(q_h.x * 13.1)) * (q_o == 0 ? 1.0 : 0.6);
        }
    }
    return q_acc;
}
float dg_dirt(vec2 q_p) {
    if (dirtLayer_connected) {
        vec4 q_d = texture(dirtLayer, aurea_layer_uv(px_uv(q_p)));
        return px_l(aurea_unpremultiply(q_d).rgb) * q_d.a;
    }
    float q_sc = dirtScale * px_k();
    vec3 q_q = vec3(q_p / (q_sc * 2.6), dirtSeed * 1.7);
    float q_sm = q_fbm(q_q, 5, 0.55, 2.03) * 0.5 + 0.5;
    q_sm = smoothstep(0.45, 0.85, q_sm) * (0.6 + 0.4 * q_noise01(q_q * 6.0));
    // fibres: thin bright ridges of a warped noise
    float q_f = abs(q_noise(vec3(q_p / (q_sc * 1.3), dirtSeed + 9.0) + 0.6 * q_noise(vec3(q_p / (q_sc * 4.0), dirtSeed))));
    q_f = smoothstep(0.035, 0.0, q_f) * 0.6;
    float q_sp = dg_disc(q_p, q_sc * 0.55, dirtSeed);
    return q_sm * dirtSmudge * 0.01 + q_sp * dirtSpecks * 0.01 + q_f * dirtSmudge * 0.01;
}
vec3 dg_tm(vec3 q_c) {
    int q_m = int(tonemap + 0.5);
    if (q_m == 0) return q_c;
    q_c *= exp2(tmExposure);
    float q_y = px_l(q_c);
    float q_W = mix(16.0, 1.6, tmRolloff * 0.01);
    float q_ty;
    if (q_m == 1) {        // filmic: toe + ACES-like shoulder scaled to the white point
        float q_x = q_y * (1.0 + 0.6 * tmRolloff * 0.01);
        q_ty = (q_x * (2.51 * q_x + 0.03)) / (q_x * (2.43 * q_x + 0.59) + 0.14);
        q_ty = min(q_ty, 1.0) * mix(1.0, 1.08, tmRolloff * 0.01);
    } else if (q_m == 2) { // soft shoulder: linear to a knee, exponential approach to 1 above it
        float q_kn = mix(0.9, 0.45, tmRolloff * 0.01);
        q_ty = q_y < q_kn ? q_y : q_kn + (1.0 - q_kn) * (1.0 - exp(-(q_y - q_kn) / (1.0 - q_kn)));
    } else {               // extended Reinhard with white point
        q_ty = q_y * (1.0 + q_y / (q_W * q_W)) / (1.0 + q_y);
    }
    vec3 q_hue = q_c * (q_ty / max(q_y, 1e-5));           // hue preserving
    vec3 q_per = q_c / (1.0 + q_c);                        // per channel (desaturates hot highlights)
    if (q_m == 1) q_per = (q_c * (2.51 * q_c + 0.03)) / (q_c * (2.43 * q_c + 0.59) + 0.14);
    vec3 q_o = mix(q_per, q_hue, tmSat * 0.01);
    // highlights above white roll to white (natural film burn)
    float q_burn = smoothstep(0.85, 1.4, max(max(q_hue.r, q_hue.g), q_hue.b));
    return mix(q_o, vec3(max(px_l(q_o), q_ty)), q_burn * (1.0 - tmSat * 0.01) * 0.7);
}
""" if v2 else ""
    dirt_apply = """
    if (dirtOn > 0.5) {
        vec3 q_wide = vec3(0.0);
        for (int q_k = 5; q_k < 9; ++q_k) q_wide += q_L[q_k].rgb;
        q_glow += q_wide * 0.25 * dg_dirt(q_p) * dirtAmount * 0.01;
    }""" if v2 else ""
    tm_glow = "\n    if (tmTarget > 0.5) q_glow = dg_tm(q_glow);" if v2 else ""
    tm_all = "\n    if (tmTarget < 0.5) q_rgb = dg_tm(q_rgb);" if v2 else ""
    return PX + dirt + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    // chromatic aberration: R and B octaves are read at radially (or linearly) shifted positions
    bool q_ca = caAmount > 0.0;
    vec2 q_u0 = uv, q_ur = uv, q_ub = uv;
    if (q_ca) {{
        vec2 q_off;
        if (caMode < 0.5) {{
            vec2 q_c = px_pt(caCenter);
            q_off = (q_p - q_c) * caAmount * 0.0006;
        }} else {{
            q_off = vec2(cos(caAngle), sin(caAngle)) * caAmount * 0.6 * px_k();
        }}
        q_ur = px_uv(q_p - q_off); q_ub = px_uv(q_p + q_off);
    }}
    vec4 q_L[9];
{reads}
    // octave weights: sigma_k = 2^(k+1) px; w ~ sigma^(2 - 2p) gives a 1/r^(2p) kernel; soft window at the radius
    {chan_w}
    vec3 q_glow = vec3(0.0);
    float q_fexp = 2.0 - 2.0 * falloff;
    for (int q_k = 0; q_k < 9; ++q_k) {{
        float q_sig = exp2(float(q_k + 1));
        vec3 q_win = clamp(log2(q_R3 / (1.6 * q_sig)) * 0.8 + 0.6, 0.0, 1.0);
        q_win = q_win * q_win * (3.0 - 2.0 * q_win);
        vec3 q_wk = q_win * pow(q_sig * 0.5, q_fexp);{tint_level}
        q_glow += q_L[q_k].rgb * q_wk;
    }}
    // the core (sigma ~0): the extracted source itself at full resolution, so the brightest pixels stay crisp
    {{
        vec4 q_c = q_src;
        float q_y = srcMode > 1.5 ? q_c.a : px_l(q_c.rgb);
        float q_s = max(thresholdSmooth * max(threshold, 0.05), 1e-4);
        float q_k = clamp(q_y - threshold + q_s, 0.0, 2.0 * q_s); q_k = q_k * q_k / (4.0 * q_s);
        float q_w = threshold <= 0.0 ? 1.0 : max(q_k, q_y - threshold) / max(q_y, 1e-5);
        vec3 q_g = srcMode < 0.5 ? q_c.rgb : vec3(srcMode < 1.5 ? q_y : q_c.a);
        q_g *= q_w; float q_gl = px_l(q_g); q_g = max(mix(vec3(q_gl), q_g, glowSat * 0.01), 0.0) * exposure;
        vec3 q_win = clamp(log2(q_R3 / 1.6) * 0.8 + 0.6, 0.0, 1.0);
        q_glow += q_g * q_win * pow(0.5, q_fexp) * 0.5;
    }}
    q_glow *= 0.22;{dirt_apply}
    if (tintOn > 0.5) {{
        vec3 q_tc = tintColor.rgb;
        vec3 q_t;
        int q_tm = int(tintMode + 0.5);
        if (q_tm == 0) q_t = q_glow * q_tc;                                   // multiply
        else if (q_tm == 1) q_t = px_overlay(q_glow, q_tc) * max(1.0, px_l(q_glow));   // AE overlay, HDR kept
        else q_t = px_l(q_glow) * q_tc / max(px_l(q_tc), 0.05);              // colorize, luminance kept
        q_glow = mix(q_glow, q_t, tintAmount * 0.01);
    }}
    q_glow *= glowOpacity * 0.01;{tm_glow}
    vec3 q_s3 = q_src.rgb * srcOpacity * 0.01; float q_sa = q_src.a * srcOpacity * 0.01;
    int q_b = int(blend + 0.5);
    vec3 q_rgb;
    if (q_b == 0) q_rgb = q_s3 + q_glow;
    else if (q_b == 1) q_rgb = q_s3 + q_glow - q_s3 * clamp(q_glow, 0.0, 1.0);
    else if (q_b == 2) q_rgb = max(q_s3, q_glow);
    else if (q_b == 3) q_rgb = q_glow;
    else q_rgb = q_s3 + q_glow * (1.0 - q_sa);{tm_all}
    float q_ga = clamp(px_l(q_glow), 0.0, 1.0);
    float q_a = glowAlpha < 0.5 ? (q_b == 3 ? q_ga : max(q_sa, q_ga)) : (q_b == 3 ? 0.0 : q_sa);
    q_rgb = px_dither(q_rgb, gl_FragCoord.xy, dither);
    return vec4(max(q_rgb, 0.0), q_a);
}}"""


def _build(v2):
    g = G()
    g.add(_extract(v2), "dge", 0.5)
    prev, prev_s = "dge", 0.0
    outs = []
    d1 = "px_rot(vec2(min(aspect, 1.0), 0.0), angle)"
    d2 = "px_rot(vec2(0.0, min(2.0 - aspect, 1.0)), angle)"
    for k in range(1, LEVELS + 1):
        sig = 2.0 ** k
        add = (sig * sig - prev_s * prev_s) ** 0.5
        t = dir_gauss(g, f"dg{k}", prev, f"{add:.4f}", d1, d2, SCALES[k - 1], prelude=PX)
        outs.append(t)
        prev, prev_s = t, sig
    g.final(_final(v2, outs), outs)
    return g.passes


P1 = [
    {"name": "Neon Sign", "set": {"radius": 160, "exposure": 1.6, "threshold": 0.2, "glowSat": 140}},
    {"name": "Soft Bloom", "set": {"radius": 300, "exposure": 0.6, "threshold": 0.55, "thresholdSmooth": 0.6}},
    {"name": "Hot Core", "set": {"radius": 60, "exposure": 2.5, "falloff": 1.4, "threshold": 0.7}},
    {"name": "Wide Haze", "set": {"radius": 900, "exposure": 0.8, "falloff": 0.8, "threshold": 0.4}},
    {"name": "Anamorphic Streak", "set": {"radius": 700, "exposure": 1.2, "aspect": 1.94, "threshold": 0.8,
                                          "tintOn": True, "tintColor": "#5FB6FF"}},
    {"name": "Warm Film Glow", "set": {"radius": 220, "exposure": 0.9, "threshold": 0.45, "tintOn": True,
                                       "tintMode": 1, "tintColor": "#FFB36B"}},
    {"name": "Chromatic Halo", "set": {"radius": 260, "exposure": 1.2, "threshold": 0.5, "caAmount": 60}},
    {"name": "Glow Only", "set": {"radius": 200, "exposure": 1.2, "blend": 3}},
]
P2 = P1[:4] + [
    {"name": "Spectral Spread", "set": {"radius": 280, "exposure": 1.2, "threshold": 0.45,
                                        "multR": 1.8, "multG": 1.0, "multB": 0.6}},
    {"name": "Sunset Multicolor", "set": {"radius": 420, "exposure": 1.4, "threshold": 0.5, "mcOn": True,
                                          "mcInner": "#FFF3D6", "mcMid": "#FF7A2F", "mcOuter": "#7A2FFF"}},
    {"name": "Dirty Lens", "set": {"radius": 700, "exposure": 1.0, "threshold": 0.6, "dirtOn": True, "dirtAmount": 120}},
    {"name": "Cinematic HDR", "set": {"radius": 350, "exposure": 1.5, "threshold": 0.5, "tonemap": 1,
                                      "tmRolloff": 60, "tmSat": 55}},
    {"name": "Cool Neon", "set": {"radius": 180, "exposure": 1.8, "threshold": 0.25, "glowSat": 160, "tintOn": True,
                                  "tintMode": 2, "tintColor": "#3DE0FF"}},
]


def deep_glow():
    return fx("deep-glow", "PX Deep Glow", "Deep Glow", "Light",
              "Physically based glow: a sum of ten gaussian octaves approximating an inverse-square kernel (intense core,"
              " long smooth skirt), soft threshold knee, exposure, anisotropic aspect at any angle, chromatic aberration,"
              " three tint modes, glow mask, five composite modes, alpha handling and dithering.",
              _params(False), _build(False), presets=P1, margin=400)


def deep_glow2():
    return fx("deep-glow-2", "PX Deep Glow 2", "Deep Glow 2", "Light",
              "Second generation physically based glow: everything in PX Deep Glow plus per-channel radius multipliers"
              " (spectral spread), multicolour tint by distance, image based glow from another layer, lens dirt lit by"
              " the wide glow (procedural or a dirt layer) and a hue-preserving cinematic tone mapper.",
              _params(True), _build(True), presets=P2, margin=400)


EFFECTS = [deep_glow(), deep_glow2()]
