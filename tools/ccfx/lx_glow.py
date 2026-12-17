"""LX light tools (independent counterparts of ProductionCrate LaForge glow and light plugins).

Easy Glow / Glow   inverse-square glow: a weighted sum of gaussian octaves (sigma 2 .. 1024 layer px). With octave
                   weights proportional to sigma^(2 - 2p) the sum approximates a 1 / r^(2p) kernel, so p = 1 is the
                   inverse-square falloff of light scattered in a lens: an intense core and a skirt that reaches
                   across the whole frame. Glow adds per-channel reach, a colour ramp by distance, a glow source
                   layer, a mask layer, lens dirt, a second haze stage and a filmic shoulder.
Lightray           volumetric god rays: a thresholded source with angular streak noise is smeared towards a centre
                   in three log-radial passes (16 taps each, 4096 effective taps) with exponential decay, then a small
                   bloom of the rays is added.
Light Wrap         background light bleeding over foreground edges: background * (1 - alpha) and (1 - alpha) are
                   blurred together, so the wrap colour is a normalised average of the background only.
Star Flare         Kawase style streaks: three passes per axis with taps spaced 1, 4, 16 times further apart, up to
                   six axes, optional spectral colour along the streak, plus a core glow.
Ring Bokeh         gather lens blur whose kernel is a ring (mirror lens doughnut) or a polygon, with highlight
                   boost, per-channel kernel scale (fringing) and a depth layer for focus.
Height Relight     height from luma or a depth layer, multi-scale normals, three lights with screen space
                   heightfield shadows, Blinn specular and ambient.
Unmult             black to alpha with black / white points, alpha curve and colour restore.

All maths, defaults and presets are written independently.
"""
from lib import F, A, PT, C, B, E, I, LI, vis, visall
from px_common import G, PX, fx, dir_gauss

# --------------------------------------------------------------------------- glow engine
GL_LEVELS = 10
GL_SCALES = [0.5, 0.5, 0.25, 0.25, 0.125, 0.125, 0.125, 0.125, 0.125, 0.125]

GL_COMMON = r"""
// soft threshold knee: quadratic in [t - s, t + s], linear above, returns the weight for the colour
float lx_knee(float q_y, float q_t, float q_soft) {
    if (q_t <= 0.0) return 1.0;
    float q_s = max(q_soft * max(q_t, 0.05), 1e-4);
    float q_k = clamp(q_y - q_t + q_s, 0.0, 2.0 * q_s);
    q_k = q_k * q_k / (4.0 * q_s);
    return max(q_k, q_y - q_t) / max(q_y, 1e-5);
}
// smooth random flicker in [1 - amt, 1 + amt] at q_hz changes per second
float lx_flicker(float q_amt, float q_hz, float q_seed) {
    if (q_amt <= 0.0) return 1.0;
    float q_t = aurea.time.x * max(q_hz, 0.0);
    float q_i = floor(q_t), q_f = q_t - q_i;
    float q_a = q_hash1(vec3(q_i, q_seed, 3.1)), q_b = q_hash1(vec3(q_i + 1.0, q_seed, 3.1));
    float q_n = mix(q_a, q_b, q_f * q_f * (3.0 - 2.0 * q_f)) * 2.0 - 1.0;
    return max(1.0 + q_n * q_amt * 0.01, 0.0);
}
"""


def _gl_extract(pro):
    src = "q_downk(aurea_source, uv)"
    if pro:
        src = ("(glowLayer_connected ? mix(q_downk(aurea_source, uv), texture(glowLayer, aurea_layer_uv(uv)),"
               " glowLayerMix * 0.01) : q_downk(aurea_source, uv))")
    mask = ""
    if pro:
        mask = """
    if (maskLayer_connected) {
        vec4 q_m = texture(maskLayer, aurea_layer_uv(uv));
        float q_v = maskMode < 0.5 ? q_m.a : px_l(aurea_unpremultiply(q_m).rgb) * q_m.a;
        if (maskInvert > 0.5) q_v = 1.0 - q_v;
        q_g *= q_v;
    }"""
    return PX + GL_COMMON + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_c = {src};
    float q_y = px_l(q_c.rgb);
    int q_sm = int(glowSource + 0.5);
    float q_key = q_sm == 2 ? q_c.a : q_y;
    vec3 q_g = q_sm == 0 ? q_c.rgb : (q_sm == 1 ? vec3(q_y) : vec3(q_c.a));
    q_g *= lx_knee(q_key, threshold, softness);
    float q_gl = px_l(q_g);
    q_g = max(mix(vec3(q_gl), q_g, glowSat * 0.01), 0.0);{mask}
    return vec4(q_g, 1.0);
}}"""


def _gl_build(g, pro):
    g.add(_gl_extract(pro), "gle", 0.5)
    prev, prev_s = "gle", 0.0
    outs = []
    d1 = "px_rot(vec2(1.0, 0.0) * mix(1.0, 2.5, stretch * 0.01), stretchAngle)"
    d2 = "px_rot(vec2(0.0, 1.0) * mix(1.0, 0.04, stretch * 0.01), stretchAngle)"
    for k in range(1, GL_LEVELS + 1):
        sig = 2.0 ** k
        add = (sig * sig - prev_s * prev_s) ** 0.5
        t = dir_gauss(g, f"gl{k}", prev, f"{add:.4f}", d1, d2, GL_SCALES[k - 1], prelude=PX)
        outs.append(t)
        prev, prev_s = t, sig
    return outs


GL_DIRT = r"""
float lx_dirt(vec2 q_p) {
    if (dirtLayer_connected) {
        vec4 q_d = texture(dirtLayer, aurea_layer_uv(px_uv(q_p)));
        return px_l(aurea_unpremultiply(q_d).rgb) * q_d.a;
    }
    float q_sc = dirtScale * px_k();
    vec3 q_q = vec3(q_p / (q_sc * 2.4), dirtSeed * 1.3);
    float q_sm = smoothstep(0.48, 0.86, q_fbm(q_q, 5, 0.55, 2.03) * 0.5 + 0.5);
    float q_sp = 0.0;            // round specks of dust (two cell layers)
    for (int q_o = 0; q_o < 2; ++q_o) {
        float q_cs = q_sc * (q_o == 0 ? 0.6 : 0.27);
        vec2 q_g = q_p / q_cs, q_i = floor(q_g);
        for (int q_j = -1; q_j <= 1; ++q_j) for (int q_k = -1; q_k <= 1; ++q_k) {
            vec2 q_c = q_i + vec2(float(q_k), float(q_j));
            vec3 q_h = q_hash3(vec3(q_c, dirtSeed + float(q_o) * 17.0));
            if (q_h.z > 0.5) continue;
            float q_d = length(q_g - q_c - q_h.xy) / (0.1 + 0.28 * fract(q_h.z * 9.1));
            q_sp += smoothstep(1.0, 0.8, q_d) * (0.5 + 0.5 * smoothstep(0.5, 0.95, q_d)) * (0.4 + 0.6 * fract(q_h.x * 7.7));
        }
    }
    return q_sm * 0.8 + q_sp * 0.7;
}
vec3 lx_film(vec3 q_c, float q_roll) {     // hue preserving filmic shoulder
    float q_y = max(max(q_c.r, q_c.g), q_c.b);
    float q_x = q_y * (1.0 + q_roll);
    float q_t = (q_x * (2.51 * q_x + 0.03)) / (q_x * (2.43 * q_x + 0.59) + 0.14);
    return q_c * (min(q_t, 1.0) / max(q_y, 1e-5));
}
"""


def _gl_weight(pro):
    """GLSL: per level weight (radius window, falloff, reach, ramp) and the chromatic sampling helper."""
    r3 = "max(radius, 1e-3) * vec3(reachR, reachG, reachB) * 0.01" if pro else "vec3(max(radius, 1e-3))"
    ramp = """
    if (rampOn > 0.5) {
        float q_tt = pow(clamp(float(q_k) / 9.0, 0.0, 1.0), exp2(-rampBias * 0.02));
        vec3 q_tc = q_tt < 0.5 ? mix(rampInner.rgb, rampMid.rgb, q_tt * 2.0) : mix(rampMid.rgb, rampOuter.rgb, q_tt * 2.0 - 1.0);
        q_wk *= q_tc / max(px_l(q_tc), 0.05) * 0.85 + 0.15;
    }""" if pro else ""
    return f"""
vec3 lx_R3() {{ return {r3}; }}
vec3 lx_w(int q_k) {{          // sigma_k = 2^(k+1) px, w ~ sigma^(2 - 2p), soft window at the radius
    float q_sig = exp2(float(q_k + 1));
    vec3 q_win = clamp(log2(lx_R3() / (1.5 * q_sig)) * 0.8 + 0.6, 0.0, 1.0);
    q_win = q_win * q_win * (3.0 - 2.0 * q_win);
    vec3 q_wk = q_win * pow(q_sig * 0.5, 2.0 - 2.0 * falloff);{ramp}
    return q_wk;
}}
vec2 lx_cau(vec2 uv, float q_sgn) {{
    if (chroma <= 0.0) return uv;
    vec2 q_p = px_px(uv);
    return px_uv(q_p + q_sgn * (q_p - px_pt(chromaCenter)) * chroma * 0.0005);
}}
vec3 lx_rd(sampler2D q_t, vec2 uv) {{
    vec3 q_c = q_up(q_t, uv).rgb;
    if (chroma > 0.0) {{ q_c.r = q_up(q_t, lx_cau(uv, -1.0)).r; q_c.b = q_up(q_t, lx_cau(uv, 1.0)).b; }}
    return q_c;
}}
"""


SPLIT = 5     # levels >= SPLIT are pre-summed at 1/8 resolution (keeps the final pass under the input limit)


def _gl_tail(g, pro, outs):
    wide = outs[SPLIT:]
    sums = " + ".join(f"lx_rd({t}, uv) * lx_w({SPLIT + i})" for i, t in enumerate(wide))
    g.add(PX + _gl_weight(pro) + f"""
vec4 aurea_main(vec2 uv) {{ return vec4({sums}, 1.0); }}""", "glw", 0.125, wide)
    ins = outs[:SPLIT] + ["glw"]
    if pro:
        raw = " + ".join(f"q_up({t}, uv).rgb" for t in outs[6:])
        g.add(PX + f"""
vec4 aurea_main(vec2 uv) {{ return vec4({raw}, 1.0); }}""", "glr", 0.125, outs[6:])
        ins.append("glr")
    near = "\n".join(f"    q_glow += lx_rd({t}, uv) * lx_w({k});" for k, t in enumerate(outs[:SPLIT]))
    haze = """
    vec3 q_wr = q_up(glr, uv).rgb;
    if (hazeAmount > 0.0) q_glow += q_wr * 0.25 * hazeColor.rgb * hazeAmount * 0.01 * 6.0;
    if (dirtOn > 0.5) q_glow += q_wr * 0.6 * lx_dirt(q_p) * dirtAmount * 0.01;""" if pro else ""
    tm = "\n    if (filmic > 0.5) q_glow = lx_film(q_glow, filmRoll * 0.01);" if pro else ""
    g.final(PX + GL_COMMON + (GL_DIRT if pro else "") + _gl_weight(pro) + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec3 q_glow = q_up(glw, uv).rgb;
{near}
    {{  // crisp core from the full resolution source
        vec3 q_c = q_src.rgb; float q_y = px_l(q_c);
        int q_sm = int(glowSource + 0.5);
        vec3 q_g = q_sm == 0 ? q_c : vec3(q_sm == 1 ? q_y : q_src.a);
        q_g *= lx_knee(q_sm == 2 ? q_src.a : q_y, threshold, softness);
        q_g = max(mix(vec3(px_l(q_g)), q_g, glowSat * 0.01), 0.0);
        q_glow += q_g * clamp(log2(lx_R3() / 1.5) * 0.8 + 0.6, 0.0, 1.0) * pow(0.5, 2.0 - 2.0 * falloff) * coreAmount * 0.01;
    }}
    q_glow *= 0.2 * intensity * lx_flicker(flicker, flickerSpeed, float(seed));
    q_glow = mix(q_glow, px_l(q_glow) * tintColor.rgb / max(px_l(tintColor.rgb), 0.05), tintAmount * 0.01);{haze}{tm}
    vec3 q_s3 = q_src.rgb * srcOpacity * 0.01; float q_sa = q_src.a * srcOpacity * 0.01;
    int q_b = int(composite + 0.5);
    vec3 q_rgb;
    if (q_b == 0) q_rgb = q_s3 + q_glow;
    else if (q_b == 1) q_rgb = q_s3 + q_glow - q_s3 * clamp(q_glow, 0.0, 1.0);
    else if (q_b == 2) q_rgb = q_glow;
    else q_rgb = q_s3 + q_glow * (1.0 - q_sa);
    float q_ga = clamp(max(max(q_glow.r, q_glow.g), q_glow.b), 0.0, 1.0);
    float q_a = q_b == 2 ? q_ga : max(q_sa, q_ga);
    q_rgb = px_dither(q_rgb, gl_FragCoord.xy, 1.0);
    return vec4(max(q_rgb, 0.0), q_a);
}}""", ins)


def _gl_params(pro):
    p = [
        F("intensity", "Intensity", 1.0, 0, 50),
        F("radius", "Radius (px)", 600, 1, 4000),
        F("threshold", "Threshold", 0.35, 0, 4),
        F("softness", "Threshold Softness", 0.4, 0, 1),
        F("falloff", "Falloff (1 = inverse square)", 1.0, 0.4, 2.5),
        E("glowSource", "Glow Source", ["Colour", "Luminance", "Alpha"], 0),
        F("glowSat", "Saturation (%)", 100, 0, 400),
        C("tintColor", "Tint Colour", "#FFFFFF"), F("tintAmount", "Tint Amount (%)", 0, 0, 100),
        F("stretch", "Stretch (%)", 0, 0, 100), A("stretchAngle", "Stretch Angle", 0),
        F("chroma", "Chromatic Spread", 0, 0, 100), PT("chromaCenter", "Chromatic Centre", (0.5, 0.5)),
        F("coreAmount", "Core (%)", 100, 0, 400),
        F("flicker", "Flicker (%)", 0, 0, 100), F("flickerSpeed", "Flicker Speed (per s)", 12, 0, 60),
        I("seed", "Random Seed", 0, 0, 10000),
    ]
    if pro:
        p += [
            F("reachR", "Red Reach (%)", 100, 20, 400), F("reachG", "Green Reach (%)", 100, 20, 400),
            F("reachB", "Blue Reach (%)", 100, 20, 400),
            B("rampOn", "Colour Ramp By Distance", False),
            *visall([C("rampInner", "Inner Colour", "#FFFFFF"), C("rampMid", "Middle Colour", "#FF9A47"),
                     C("rampOuter", "Outer Colour", "#5B3BFF"), F("rampBias", "Ramp Bias", 0, -100, 100)], "rampOn", True),
            F("hazeAmount", "Atmosphere Haze (%)", 0, 0, 400), C("hazeColor", "Haze Colour", "#FFFFFF"),
            LI("glowLayer", "Glow Source Layer"), F("glowLayerMix", "Source Layer Mix (%)", 100, 0, 100),
            LI("maskLayer", "Glow Mask Layer"), E("maskMode", "Mask Channel", ["Alpha", "Luminance"], 0),
            B("maskInvert", "Invert Mask", False),
            B("dirtOn", "Lens Dirt", False),
            *visall([F("dirtAmount", "Dirt Amount (%)", 80, 0, 500), F("dirtScale", "Dirt Scale (px)", 90, 5, 1000),
                     I("dirtSeed", "Dirt Seed", 1, 0, 10000), LI("dirtLayer", "Dirt Layer")], "dirtOn", True),
            B("filmic", "Filmic Highlights", False), vis(F("filmRoll", "Highlight Roll-Off (%)", 40, 0, 300), "filmic", True),
        ]
    p += [F("srcOpacity", "Source Opacity (%)", 100, 0, 100),
          E("composite", "Composite", ["Add", "Screen", "Glow Only", "Behind"], 0)]
    return p


def easy_glow():
    g = G()
    outs = _gl_build(g, False)
    _gl_tail(g, False, outs)
    pr = [
        {"name": "Default Glow", "set": {}},
        {"name": "Orange Tint", "set": {"tintColor": "#FF8A2B", "tintAmount": 70, "intensity": 1.3}},
        {"name": "Stretched Glow", "set": {"stretch": 85, "intensity": 1.4, "threshold": 0.6}},
        {"name": "Vertical Stretch", "set": {"stretch": 80, "stretchAngle": 90, "intensity": 1.2, "threshold": 0.6}},
        {"name": "Soft Bloom", "set": {"intensity": 0.6, "threshold": 0.55, "softness": 0.9, "radius": 900}},
        {"name": "Neon Pop", "set": {"intensity": 2.2, "threshold": 0.15, "glowSat": 180, "radius": 300}},
        {"name": "Tight Hot Core", "set": {"intensity": 2.5, "falloff": 1.5, "radius": 120, "threshold": 0.7}},
        {"name": "Whole Frame Haze", "set": {"intensity": 0.9, "falloff": 0.75, "radius": 4000, "threshold": 0.45}},
        {"name": "Flickering Light", "set": {"intensity": 1.4, "flicker": 45, "flickerSpeed": 14}},
        {"name": "Chromatic Glow", "set": {"intensity": 1.3, "chroma": 60}},
        {"name": "Cold Blue", "set": {"tintColor": "#57A8FF", "tintAmount": 75, "intensity": 1.4}},
        {"name": "Glow Only", "set": {"composite": 2, "intensity": 1.2}},
    ]
    return fx("crates-easy-glow", "LX Crates Easy Glow", "Crates Easy Glow", "Light",
              "One step physically based glow that reaches across the whole frame with inverse-square falloff: ten"
              " gaussian octaves summed with falloff weights, soft threshold, colour / luminance / alpha source,"
              " saturation, tint, stretch at any angle, chromatic spread, core amount, flicker and four composites.",
              _gl_params(False), g.passes, presets=pr, margin=400)


def glow_pro():
    g = G()
    outs = _gl_build(g, True)
    _gl_tail(g, True, outs)
    pr = [
        {"name": "Realistic Light", "set": {}},
        {"name": "Spectral Reach", "set": {"reachR": 170, "reachG": 100, "reachB": 65, "intensity": 1.3}},
        {"name": "Sunset Ramp", "set": {"rampOn": True, "intensity": 1.5, "threshold": 0.45}},
        {"name": "Foggy Night", "set": {"hazeAmount": 120, "hazeColor": "#9FB8FF", "intensity": 1.1}},
        {"name": "Dirty Lens", "set": {"dirtOn": True, "dirtAmount": 140, "intensity": 1.2, "threshold": 0.6}},
        {"name": "Filmic HDR", "set": {"filmic": True, "filmRoll": 60, "intensity": 1.8}},
        {"name": "Anamorphic Blue", "set": {"stretch": 92, "tintColor": "#4FA3FF", "tintAmount": 80,
                                            "intensity": 1.6, "threshold": 0.7}},
        {"name": "Neon Tubes", "set": {"threshold": 0.1, "glowSat": 200, "radius": 350, "intensity": 2.0,
                                       "falloff": 1.2}},
        {"name": "Warm Bloom", "set": {"tintColor": "#FFB067", "tintAmount": 55, "softness": 0.9, "threshold": 0.5,
                                       "radius": 1200, "intensity": 0.8}},
        {"name": "Candle Flicker", "set": {"flicker": 35, "flickerSpeed": 9, "tintColor": "#FF9C3A",
                                           "tintAmount": 60, "intensity": 1.5}},
        {"name": "Glow Only", "set": {"composite": 2}},
    ]
    return fx("crates-glow", "LX Crates Glow", "Crates Glow", "Light",
              "Full glow: the inverse-square octave engine with per-channel reach (spectral spread), a colour ramp by"
              " distance, an atmosphere haze stage, a glow source layer and a mask layer, lens dirt lit by the wide"
              " glow (procedural or a layer), filmic highlight shoulder, stretch, chromatic spread and flicker.",
              _gl_params(True), g.passes, presets=pr, margin=400)


# --------------------------------------------------------------------------- Lightray
LR_PASS = PX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_c = px_pt(center);
    vec2 q_p = px_px(uv);
    // log-radial box blur towards the centre: tap i sits at c + (p - c) * exp(-s * i)
    float q_len = clamp(rayLength * 0.01, 0.0, 0.995);
    float q_tot = -log(1.0 - q_len);
    float q_s = q_tot * STEPF / 16.0;
    vec4 q_acc = vec4(0.0); float q_w = 0.0;
    float q_dec = decay * 0.01;
    float q_j = q_ign(gl_FragCoord.xy + PASSK * 7.0) - 0.5;
    for (int q_i = 0; q_i < 16; ++q_i) {
        float q_t = (float(q_i) + 0.5 + q_j * 0.9) * q_s;
        vec2 q_q = q_c + (q_p - q_c) * exp(-q_t);
        float q_wi = exp(-q_t / max(q_tot, 1e-4) * q_dec * 3.0 * STEPF);
        q_acc += texture(SRC, px_uv(q_q)) * q_wi; q_w += q_wi;
    }
    return q_acc / max(q_w, 1e-5);
}"""


def lightray():
    g = G()
    g.add(PX + GL_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    vec2 q_p = px_px(uv);
    int q_sm = int(raySource + 0.5);
    float q_y = px_l(q_c.rgb);
    vec3 q_g;
    if (q_sm == 0) q_g = q_c.rgb * lx_knee(q_y, threshold, 0.5);
    else if (q_sm == 1) q_g = vec3(q_y * lx_knee(q_y, threshold, 0.5));
    else if (q_sm == 2) q_g = vec3(q_c.a);
    else q_g = vec3(1.0 - q_c.a);                          // light from behind an object
    if (occLayer_connected) {
        vec4 q_o = texture(occLayer, aurea_layer_uv(uv));
        q_g *= 1.0 - q_o.a * occStrength * 0.01;
    }
    vec2 q_c0 = px_pt(center);
    vec2 q_d = q_p - q_c0;
    float q_r = length(q_d) / (aurea.layer.x * 0.5);
    q_g *= exp(-q_r * q_r * centerFalloff * 0.02);
    // angular streak noise: bright and dark rays
    if (rayNoise > 0.0) {
        float q_an = atan(q_d.y, q_d.x) / 6.2831853;
        float q_ev = evolution / 6.2831853 + aurea.time.x * noiseSpeed * 0.01;
        float q_n = q_fbm(vec3(q_an * noiseDetail, q_ev, seed * 1.7), 4, 0.55, 2.0) * 0.5 + 0.5;
        float q_n2 = q_noise01(vec3(q_an * noiseDetail * 4.0, q_ev * 2.0, seed + 5.0));
        q_g *= mix(1.0, pow(clamp(q_n * 0.8 + q_n2 * 0.4, 0.0, 1.5), 2.0) * 1.6, rayNoise * 0.01);
    }
    q_g = max(mix(vec3(px_l(q_g)), q_g, raySat * 0.01), 0.0);
    return vec4(q_g, 1.0);
}""", "lre", 0.5)
    prev = "lre"
    for k, st in enumerate([1.0 / 256.0, 1.0 / 16.0, 1.0]):
        body = LR_PASS.replace("STEPF", f"{st:.7f}").replace("PASSK", f"{k}.0").replace("SRC", prev)
        prev = g.add(body, f"lr{k + 1}", 0.5, [prev])
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw * 3.0;
    vec4 q_a = texture(lr3, uv);
    for (int q_i = 0; q_i < 8; ++q_i) { float q_an = float(q_i) * 0.785398; q_a += texture(lr3, uv + vec2(cos(q_an), sin(q_an)) * q_t * (1.0 + float(q_i & 1))); }
    return q_a / 9.0;
}""", "lrb", 0.25, ["lr3"])
    g.final(PX + GL_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_r = q_up(lr3, uv).rgb;
    vec3 q_bl = q_up(lrb, uv).rgb;
    // the passes average along the ray; scattering integrates, so scale by the path length (in 100 px units)
    float q_path = length(px_px(uv) - px_pt(center)) * clamp(rayLength * 0.01, 0.0, 0.995) / (100.0 * px_k());
    vec3 q_rays = (q_r + q_bl * rayGlow * 0.01) * q_path * intensity * 0.15 * lx_flicker(flicker, flickerSpeed, seed);
    q_rays = mix(q_rays, px_l(q_rays) * rayColor.rgb / max(px_l(rayColor.rgb), 0.05), colorize * 0.01);
    int q_b = int(composite + 0.5);
    vec3 q_rgb; float q_a;
    float q_ga = clamp(max(max(q_rays.r, q_rays.g), q_rays.b), 0.0, 1.0);
    if (q_b == 0) { q_rgb = q_src.rgb + q_rays; q_a = max(q_src.a, q_ga); }
    else if (q_b == 1) { q_rgb = q_src.rgb + q_rays - q_src.rgb * clamp(q_rays, 0.0, 1.0); q_a = max(q_src.a, q_ga); }
    else if (q_b == 2) { q_rgb = q_rays; q_a = q_ga; }
    else { q_rgb = q_src.rgb + q_rays * (1.0 - q_src.a); q_a = max(q_src.a, q_ga); }
    return vec4(px_dither(max(q_rgb, 0.0), gl_FragCoord.xy, 1.0), q_a);
}""", ["lr3", "lrb"])
    p = [PT("center", "Light Centre", (0.7, 0.35)),
         F("intensity", "Intensity", 1.0, 0, 50), F("rayLength", "Ray Length (%)", 70, 0, 99),
         F("decay", "Decay (%)", 40, 0, 300),
         E("raySource", "Ray Source", ["Colour Highlights", "Luminance", "Alpha", "Behind Alpha (inverse)"], 0),
         F("threshold", "Threshold", 0.45, 0, 4),
         F("centerFalloff", "Source Falloff From Centre", 0, 0, 500),
         F("rayNoise", "Ray Breakup (%)", 45, 0, 100), F("noiseDetail", "Ray Count", 24, 1, 200),
         A("evolution", "Evolution", 0, -36000, 36000), F("noiseSpeed", "Evolution Speed", 10, -500, 500),
         C("rayColor", "Ray Colour", "#FFE6C2"), F("colorize", "Colourise (%)", 35, 0, 100),
         F("raySat", "Source Saturation (%)", 100, 0, 300),
         F("rayGlow", "Ray Glow (%)", 60, 0, 400),
         LI("occLayer", "Occluder Layer (blocks rays)"), F("occStrength", "Occluder Strength (%)", 100, 0, 100),
         F("flicker", "Flicker (%)", 0, 0, 100), F("flickerSpeed", "Flicker Speed (per s)", 10, 0, 60),
         I("seed", "Random Seed", 0, 0, 10000),
         E("composite", "Composite", ["Add", "Screen", "Rays Only", "Behind"], 0)]
    pr = [{"name": "Sun Through Clouds", "set": {}},
          {"name": "Long Cathedral Beams", "set": {"rayLength": 92, "decay": 20, "intensity": 0.5, "rayNoise": 70, "noiseDetail": 40}},
          {"name": "Short Burst", "set": {"rayLength": 40, "decay": 80, "intensity": 1.8}},
          {"name": "Smooth Rays", "set": {"rayNoise": 0, "rayLength": 80}},
          {"name": "Rays From Behind Logo", "set": {"raySource": 3, "center": [0.5, 0.5], "intensity": 0.6,
                                                     "rayLength": 85, "rayColor": "#BFD8FF", "colorize": 80}},
          {"name": "Text Light Burst", "set": {"raySource": 2, "center": [0.3, 0.2], "intensity": 0.7,
                                               "rayLength": 75}},
          {"name": "Warm Sunset", "set": {"rayColor": "#FF9A4D", "colorize": 70, "intensity": 1.4}},
          {"name": "Moonlight", "set": {"rayColor": "#8FB3FF", "colorize": 85, "intensity": 0.9, "rayNoise": 60}},
          {"name": "Disco Spin", "set": {"noiseSpeed": 120, "rayNoise": 90, "noiseDetail": 16, "intensity": 1.5}},
          {"name": "Rays Only", "set": {"composite": 2}}]
    return fx("crates-lightray", "LX Crates Lightray", "Crates Lightray", "Light",
              "Volumetric god rays from any point: highlight, luminance, alpha or inverse alpha source, three log-radial"
              " smear passes (4096 effective taps) with exponential decay, angular ray breakup noise with evolution,"
              " source falloff, occluder layer, colour, ray glow, flicker and four composites.",
              p, g.passes, presets=pr, margin=200)


# --------------------------------------------------------------------------- Light Wrap
def light_wrap():
    g = G()
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = q_downk(aurea_source, uv);
    float q_a = q_s.a;
    vec3 q_bg;
    if (bgLayer_connected) { vec4 q_b = texture(bgLayer, aurea_layer_uv(uv)); q_bg = q_b.rgb; }
    else q_bg = wrapColor.rgb;
    float q_y = px_l(q_bg);
    float q_k = smoothstep(bgThreshold - 0.15, bgThreshold + 0.15, q_y);
    if (bgThreshold <= 0.0) q_k = 1.0;
    q_bg *= q_k;
    q_bg = max(mix(vec3(q_y * q_k), q_bg, wrapSat * 0.01), 0.0);
    return vec4(q_bg * (1.0 - q_a), 1.0 - q_a);       // background only, and its coverage
}""", "lwc", 0.5)
    t = dir_gauss(g, "lwg", "lwc", "wrapWidth * 0.5", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_b = q_up(lwgb, uv);
    vec3 q_col = q_b.rgb / max(q_b.a, 1e-3);
    float q_m = clamp(q_b.a, 0.0, 1.0);
    q_m = pow(q_m, max(edgeFalloff * 0.01, 0.05));
    float q_mask = q_s.a * q_m;
    vec3 q_w = q_col * q_mask * intensity * 0.01;
    int q_bm = int(blendMode + 0.5);
    vec3 q_rgb;
    if (q_bm == 0) q_rgb = q_s.rgb + q_w;
    else if (q_bm == 1) q_rgb = q_s.rgb + q_w - q_s.rgb * clamp(q_w, 0.0, 1.0);
    else if (q_bm == 2) q_rgb = mix(q_s.rgb, q_col * q_s.a, clamp(q_mask * intensity * 0.01, 0.0, 1.0));
    else q_rgb = mix(q_s.rgb, px_overlay(q_s.rgb, q_col * q_s.a), clamp(q_mask * intensity * 0.01, 0.0, 1.0));
    if (wrapOnly > 0.5) return vec4(q_w, clamp(px_l(q_w), 0.0, 1.0) * q_s.a);
    return vec4(max(q_rgb, 0.0), q_s.a);
}""", [t])
    p = [LI("bgLayer", "Background Layer"), C("wrapColor", "Colour (no layer)", "#FFE2B5"),
         F("wrapWidth", "Wrap Width (px)", 40, 0, 1000), F("intensity", "Intensity (%)", 100, 0, 1000),
         F("edgeFalloff", "Edge Falloff (%)", 100, 5, 500), F("bgThreshold", "Background Threshold", 0, 0, 2),
         F("wrapSat", "Saturation (%)", 100, 0, 300),
         E("blendMode", "Blend Mode", ["Add", "Screen", "Normal", "Overlay"], 1), B("wrapOnly", "Wrap Only", False)]
    pr = [{"name": "Subtle Wrap", "set": {}},
          {"name": "Strong Backlight", "set": {"wrapWidth": 90, "intensity": 220, "blendMode": 0}},
          {"name": "Highlights Only", "set": {"bgThreshold": 0.6, "intensity": 300, "blendMode": 0}},
          {"name": "Tight Edge", "set": {"wrapWidth": 12, "intensity": 160, "edgeFalloff": 250}},
          {"name": "Soft Normal Blend", "set": {"blendMode": 2, "wrapWidth": 60, "intensity": 70}},
          {"name": "Warm Rim (colour)", "set": {"wrapColor": "#FFB070", "intensity": 140}},
          {"name": "Wrap Only", "set": {"wrapOnly": True, "intensity": 150}}]
    return fx("crates-light-wrap", "LX Crates Light Wrap", "Crates Light Wrap", "Light",
              "Light wrap for keyed or cut-out foregrounds: the background (a layer or a colour) is blurred under the"
              " foreground's inverse alpha and normalised, so only background light spills over the edges; width,"
              " intensity, edge falloff, background threshold, saturation, four blend modes and wrap only output.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Star Flare
SF_AXES = 6


def star_flare():
    g = G()
    g.add(PX + GL_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    float q_y = max(max(q_c.r, q_c.g), q_c.b);
    vec3 q_g = q_c.rgb * lx_knee(q_y, threshold, softness);
    q_g = max(mix(vec3(px_l(q_g)), q_g, flareSat * 0.01), 0.0);
    return vec4(q_g, 1.0);
}""", "sfe", 0.5)
    outs = []
    for a in range(SF_AXES):
        prev = "sfe"
        for k in range(3):
            body = PX + f"""
vec4 aurea_main(vec2 uv) {{
    int q_n = int(points + 0.5) / 2;
    if ({a} >= q_n) return vec4(0.0);
    float q_th = rotation + 3.14159265 * float({a}) / float(q_n) + aurea.time.x * spin;
    vec2 q_dir = vec2(cos(q_th), sin(q_th));
    if ({a} % 2 == 1) q_dir *= mix(1.0, 0.55, unevenness * 0.01);
    float q_b = 4.0;
    float q_step = pow(q_b, float({k})) * max(streakLength, 1.0) / 85.0 * aurea.layer.z;   // texels
    float q_att = pow(clamp(streakFalloff * 0.01, 0.5, 0.999), q_step);
    vec2 q_d = q_dir * q_step * aurea.resolution.zw;
    vec4 q_acc = vec4(0.0); float q_w = 0.0;
    for (int q_i = -3; q_i <= 3; ++q_i) {{
        float q_wi = pow(q_att, abs(float(q_i)));
        vec4 q_s = texture({prev}, uv + q_d * float(q_i));
        if ({k} == 2 && spectral > 0.0) q_s.rgb *= mix(vec3(1.0), q_spectrum(0.15 + 0.7 * abs(float(q_i)) / 3.0) * 1.6, spectral * 0.01);
        q_acc += q_s * q_wi; q_w += q_wi;
    }}
    return q_acc / q_w;
}}"""
            prev = g.add(body, f"sf{a}{k}", 0.5, [prev])
        outs.append(prev)
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_a = vec4(0.0);
    vec2 q_t = aurea.resolution.zw;
    for (int q_i = -4; q_i <= 4; ++q_i) for (int q_j = -4; q_j <= 4; ++q_j) {
        float q_w = exp(-float(q_i * q_i + q_j * q_j) / 8.0);
        q_a += texture(sfe, uv + vec2(float(q_i), float(q_j)) * q_t * 2.0) * q_w;
    }
    return q_a / 25.1;
}""", "sfg", 0.25, ["sfe"])
    reads = " + ".join(f"q_up({o}, uv).rgb" for o in outs)
    g.final(PX + f"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_src = texture(aurea_source, uv);
    vec3 q_st = ({reads}) * intensity * 3.0;
    vec3 q_gl = q_up(sfg, uv).rgb * glowAmount * 0.01 * intensity * 2.0;
    vec3 q_f = (q_st + q_gl);
    q_f = mix(q_f, px_l(q_f) * flareColor.rgb / max(px_l(flareColor.rgb), 0.05), colorize * 0.01);
    int q_b = int(composite + 0.5);
    float q_ga = clamp(max(max(q_f.r, q_f.g), q_f.b), 0.0, 1.0);
    if (q_b == 2) return vec4(q_f, q_ga);
    vec3 q_rgb = q_b == 0 ? q_src.rgb + q_f : q_src.rgb + q_f - q_src.rgb * clamp(q_f, 0.0, 1.0);
    return vec4(px_dither(max(q_rgb, 0.0), gl_FragCoord.xy, 1.0), max(q_src.a, q_ga));
}}""", outs + ["sfg"])
    p = [F("intensity", "Intensity", 1.0, 0, 50), I("points", "Points", 4, 2, 12),
         F("streakLength", "Streak Length (px)", 300, 1, 3000), F("streakFalloff", "Streak Smoothness (%)", 95, 50, 99.9),
         A("rotation", "Rotation", 45), F("spin", "Spin (rad/s)", 0, -20, 20),
         F("unevenness", "Alternate Arm Length (%)", 0, 0, 100),
         F("threshold", "Threshold", 0.8, 0, 8), F("softness", "Threshold Softness", 0.3, 0, 1),
         F("flareSat", "Saturation (%)", 100, 0, 300), F("spectral", "Spectral Colour (%)", 0, 0, 100),
         C("flareColor", "Colour", "#FFFFFF"), F("colorize", "Colourise (%)", 0, 0, 100),
         F("glowAmount", "Core Glow (%)", 60, 0, 500), E("composite", "Composite", ["Add", "Screen", "Flare Only"], 0)]
    pr = [{"name": "Classic Four Point", "set": {}},
          {"name": "Six Point Star", "set": {"points": 6, "rotation": 90}},
          {"name": "Eight Point Sparkle", "set": {"points": 8, "unevenness": 50, "streakLength": 220}},
          {"name": "Rainbow Cross", "set": {"spectral": 80, "streakLength": 420}},
          {"name": "Long Horizontal", "set": {"points": 2, "rotation": 0, "streakLength": 1400,
                                              "flareColor": "#6FB7FF", "colorize": 70}},
          {"name": "Diamond Glint", "set": {"points": 4, "rotation": 0, "streakLength": 160, "intensity": 2.0,
                                            "threshold": 1.2}},
          {"name": "Spinning Twinkle", "set": {"spin": 0.8, "points": 6, "streakLength": 260}},
          {"name": "Warm Street Lights", "set": {"flareColor": "#FFB46A", "colorize": 60, "threshold": 0.6,
                                                 "points": 6}},
          {"name": "Flare Only", "set": {"composite": 2}}]
    return fx("crates-star-flare", "LX Crates Star Flare", "Crates Star Flare", "Light",
              "Star shaped flares on highlights: 2 to 12 points as up to six axes, each three streak passes with taps"
              " 1, 4 and 16 times apart (long smooth arms at low cost), arm length, smoothness, rotation, spin,"
              " alternate arm length, spectral colour along the arms, core glow, colourise and composites.",
              p, g.passes, presets=pr, margin=300)


# --------------------------------------------------------------------------- Ring Bokeh
RB_COMMON = r"""
float rb_coc(vec2 uv) {
    if (!depthLayer_connected) return blurRadius;
    vec4 q_d = texture(depthLayer, aurea_layer_uv(uv));
    float q_z = px_l(aurea_unpremultiply(q_d).rgb);
    if (depthInvert > 0.5) q_z = 1.0 - q_z;
    float q_f = abs(q_z - focusDepth * 0.01) - focusRange * 0.01;
    return blurRadius * clamp(q_f / 0.5, 0.0, 1.0);
}
// highlight boost: above the threshold, luminance is expanded (hue preserved), so bright spots form bokeh shapes
vec3 rb_boost(vec3 q_c) {
    float q_m = max(max(q_c.r, q_c.g), q_c.b);
    float q_e = q_m > hiThreshold ? q_m + (q_m - hiThreshold) * hiBoost * 0.01 * 4.0 : q_m;
    return q_c * (q_e / max(q_m, 1e-5));
}
vec3 rb_unboost(vec3 q_c) {
    float q_m = max(max(q_c.r, q_c.g), q_c.b);
    float q_k = 1.0 + hiBoost * 0.01 * 4.0;
    float q_e = q_m > hiThreshold ? hiThreshold + (q_m - hiThreshold) / q_k : q_m;
    return q_c * (q_e / max(q_m, 1e-5));
}
// kernel profile at normalised radius q_r (0 centre, 1 rim) and angle q_a
float rb_shape(float q_a) {
    int q_n = int(blades + 0.5);
    if (q_n < 3) return 1.0;
    float q_seg = 6.2831853 / float(q_n);
    float q_x = mod(q_a - shapeRot, q_seg) - q_seg * 0.5;
    float q_poly = cos(q_seg * 0.5) / cos(q_x);
    return mix(q_poly, 1.0, roundness * 0.01);
}
float rb_kernel(float q_r) {
    float q_in = innerRadius * 0.01;
    float q_aa = 0.08;
    float q_outer = 1.0 - smoothstep(1.0 - q_aa, 1.0, q_r);
    float q_inner = ringMode > 0.5 ? smoothstep(q_in - q_aa, q_in + q_aa * 0.5, q_r) : 1.0;
    float q_rim = 1.0 + rimBright * 0.01 * smoothstep(0.55, 1.0, q_r);
    return q_outer * q_inner * q_rim;
}
"""


def ring_bokeh():
    g = G()
    g.add(PX + RB_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_c = q_downk(aurea_source, uv);
    return vec4(rb_boost(q_c.rgb), q_c.a);
}""", "rbp", 0.5)
    g.add(PX + RB_COMMON + r"""
vec4 aurea_main(vec2 uv) { return vec4(rb_coc(uv), 0.0, 0.0, 1.0); }""", "rbc", 0.5)
    g.add(PX + RB_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    float q_rmax = blurRadius * aurea.layer.z * 0.5;            // texels at half res
    float q_c0 = texture(rbc, uv).r * aurea.layer.z * 0.5;
    if (q_rmax < 0.6) return texture(rbp, uv);
    int q_n = int(clamp(quality, 32.0, 256.0));
    vec3 q_acc = vec3(0.0); vec3 q_w = vec3(0.0); float q_aacc = 0.0, q_aw = 0.0;
    float q_rot = q_ign(gl_FragCoord.xy) * 6.2831853;
    float q_asp = exp(aspect * 0.01 * 1.2);
    vec3 q_cs = vec3(1.0 + fringe * 0.002, 1.0, 1.0 - fringe * 0.002);
    for (int q_i = 0; q_i < 256; ++q_i) {
        if (q_i >= q_n) break;
        float q_t = (float(q_i) + 0.5) / float(q_n);
        float q_r = sqrt(q_t) * q_rmax * 1.08;
        float q_a = float(q_i) * 2.39996323 + q_rot;
        vec2 q_o = vec2(cos(q_a) * q_asp, sin(q_a) / q_asp) * q_r;
        vec2 q_u = uv + q_o * aurea.resolution.zw;
        vec4 q_s = texture(rbp, q_u);
        float q_cs0 = texture(rbc, q_u).r * aurea.layer.z * 0.5;
        float q_cc = max(min(q_cs0, q_c0 + 2.0), 0.5);       // scatter as gather; limit background bleed
        float q_lim = q_cc * rb_shape(q_a);
        vec3 q_k = vec3(rb_kernel(q_r / (q_lim * q_cs.r)), rb_kernel(q_r / (q_lim * q_cs.g)), rb_kernel(q_r / (q_lim * q_cs.b)));
        q_k /= max(q_cc * q_cc, 0.25);
        q_acc += q_s.rgb * q_k; q_w += q_k;
        q_aacc += q_s.a * q_k.g; q_aw += q_k.g;
    }
    vec4 q_self = texture(rbp, uv);
    float q_ws = 1.0 / max(q_c0 * q_c0, 0.25) * 0.02;
    return vec4((q_acc + q_self.rgb * q_ws) / (q_w + q_ws), (q_aacc + q_self.a * q_ws) / (q_aw + q_ws));
}""", "rbg", 0.5, ["rbp", "rbc"])
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {      // small tent fill to remove sampling noise
    vec2 q_t = aurea.resolution.zw;
    vec4 q_a = texture(rbg, uv) * 4.0;
    q_a += (texture(rbg, uv + vec2(q_t.x, 0.0)) + texture(rbg, uv - vec2(q_t.x, 0.0)) + texture(rbg, uv + vec2(0.0, q_t.y)) + texture(rbg, uv - vec2(0.0, q_t.y))) * 2.0;
    q_a += texture(rbg, uv + q_t) + texture(rbg, uv - q_t) + texture(rbg, uv + vec2(q_t.x, -q_t.y)) + texture(rbg, uv + vec2(-q_t.x, q_t.y));
    return q_a / 16.0;
}""", "rbf", 0.5, ["rbg"])
    g.final(PX + RB_COMMON + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_b = q_up(rbf, uv);
    q_b.rgb = rb_unboost(q_b.rgb) * exposureGain;
    float q_c = rb_coc(uv) * aurea.layer.z;
    float q_k = smoothstep(0.5, 2.5, q_c);                      // in focus areas keep full resolution
    if (showFocus > 0.5) return vec4(mix(vec3(0.0, 0.6, 0.2), vec3(0.9, 0.1, 0.1), clamp(q_c / max(blurRadius, 1.0), 0.0, 1.0)), 1.0);
    vec4 q_o = mix(q_src, q_b, q_k);
    return mix(q_src, q_o, mixAmount * 0.01);
}""", ["rbf"])
    p = [F("blurRadius", "Blur Radius (px)", 40, 0, 400),
         B("ringMode", "Ring (mirror lens)", True), F("innerRadius", "Ring Inner Radius (%)", 55, 0, 95),
         F("rimBright", "Rim Brightness (%)", 60, 0, 400),
         I("blades", "Aperture Blades (0 = round)", 0, 0, 12), F("roundness", "Blade Roundness (%)", 0, 0, 100),
         A("shapeRot", "Shape Rotation", 0), F("aspect", "Anamorphic Squeeze", 0, -100, 100),
         F("fringe", "Colour Fringing", 15, 0, 100),
         F("hiThreshold", "Highlight Threshold", 0.75, 0, 4), F("hiBoost", "Highlight Boost (%)", 120, 0, 1000),
         F("exposureGain", "Gain", 1.0, 0, 4),
         LI("depthLayer", "Depth Layer"), F("focusDepth", "Focus Depth (%)", 0, 0, 100),
         F("focusRange", "Focus Range (%)", 5, 0, 100), B("depthInvert", "Invert Depth", False),
         F("quality", "Samples", 128, 32, 256), B("showFocus", "Show Focus Map", False),
         F("mixAmount", "Mix With Original (%)", 100, 0, 100)]
    pr = [{"name": "Mirror Lens Rings", "set": {}},
          {"name": "Thin Donuts", "set": {"innerRadius": 78, "rimBright": 120, "blurRadius": 55}},
          {"name": "Fat Rings", "set": {"innerRadius": 30, "blurRadius": 35}},
          {"name": "Round Disc Bokeh", "set": {"ringMode": False, "rimBright": 20}},
          {"name": "Hexagon Aperture", "set": {"ringMode": False, "blades": 6, "rimBright": 30}},
          {"name": "Octagon Rings", "set": {"blades": 8, "roundness": 30}},
          {"name": "Anamorphic Ovals", "set": {"aspect": -60, "ringMode": False, "fringe": 30}},
          {"name": "Soap Bubbles", "set": {"rimBright": 300, "innerRadius": 70, "fringe": 50}},
          {"name": "Huge Night Bokeh", "set": {"blurRadius": 120, "hiBoost": 300, "hiThreshold": 0.6}},
          {"name": "Subtle Background Blur", "set": {"blurRadius": 15, "hiBoost": 60}}]
    return fx("crates-ring-bokeh", "LX Crates Ring Bokeh", "Crates Ring Bokeh", "Blur & Sharpen",
              "Lens blur with ring shaped (mirror lens) or polygonal bokeh: highlight boost and restore, up to 256"
              " golden-angle gather samples with scatter-as-gather weighting, ring inner radius, rim brightness,"
              " blades and roundness, anamorphic squeeze, colour fringing, depth layer focus and a focus map view.",
              p, g.passes, presets=pr, margin=200)


# --------------------------------------------------------------------------- Height Relight
def height_relight():
    g = G()
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_h;
    if (heightLayer_connected) { vec4 q_d = texture(heightLayer, aurea_layer_uv(uv)); q_h = px_l(px_tosrgb(aurea_unpremultiply(q_d).rgb)); }
    else q_h = px_l(px_tosrgb(aurea_unpremultiply(q_s).rgb));
    if (invertHeight > 0.5) q_h = 1.0 - q_h;
    q_h = clamp((q_h - 0.5) * heightContrast * 0.01 + 0.5, 0.0, 1.0);
    return vec4(q_h, q_h, q_h, 1.0);
}""", "hrh", 1.0)
    t = dir_gauss(g, "hrs", "hrh", "heightBlur", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 1.0, prelude=PX)
    g.add(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw;
    float q_dep = depthAmount * px_k();             // height in px of white
    // two scale normals: smooth (blurred height) plus fine detail
    float q_l = texture(hrsb, uv - vec2(q_t.x, 0.0)).r, q_r = texture(hrsb, uv + vec2(q_t.x, 0.0)).r;
    float q_d = texture(hrsb, uv - vec2(0.0, q_t.y)).r, q_u = texture(hrsb, uv + vec2(0.0, q_t.y)).r;
    vec2 q_gs = vec2(q_r - q_l, q_u - q_d) * 0.5 / aurea.layer.z;
    float q_l2 = texture(hrh, uv - vec2(q_t.x, 0.0)).r, q_r2 = texture(hrh, uv + vec2(q_t.x, 0.0)).r;
    float q_d2 = texture(hrh, uv - vec2(0.0, q_t.y)).r, q_u2 = texture(hrh, uv + vec2(0.0, q_t.y)).r;
    vec2 q_gf = vec2(q_r2 - q_l2, q_u2 - q_d2) * 0.5 / aurea.layer.z;
    vec2 q_g = (q_gs + q_gf * detail * 0.01) * q_dep;
    vec3 q_n = normalize(vec3(-q_g, 1.0));
    return vec4(q_n * 0.5 + 0.5, texture(hrsb, uv).r);
}""", "hrn", 1.0, ["hrsb", "hrh"])
    lights = []
    for i in (1, 2, 3):
        lights += [B(f"l{i}On", f"Light {i}", i == 1),
                   *visall([PT(f"l{i}Pos", f"Light {i} Position", [(0.25, 0.25), (0.8, 0.3), (0.5, 0.9)][i - 1]),
                            F(f"l{i}Height", f"Light {i} Height (px)", 300, 1, 20000),
                            C(f"l{i}Color", f"Light {i} Colour", ["#FFF1DC", "#5FA8FF", "#FF5FA0"][i - 1]),
                            F(f"l{i}Int", f"Light {i} Intensity (%)", [140, 60, 50][i - 1], 0, 2000),
                            F(f"l{i}Radius", f"Light {i} Falloff Radius (px, 0 = none)", 0, 0, 20000),
                            B(f"l{i}Dir", f"Light {i} Directional", False),
                            B(f"l{i}Shadow", f"Light {i} Shadows", True)], f"l{i}On", True)]
    light_code = "\n".join(f"""
    if (l{i}On > 0.5) {{
        vec3 q_lp = vec3(px_pt(l{i}Pos), l{i}Height * px_k());
        vec3 q_lv = l{i}Dir > 0.5 ? normalize(vec3(q_lp.xy - px_pt(vec2(0.5)), q_lp.z)) : q_lp - q_P;
        float q_dist = length(q_lv); vec3 q_L = normalize(q_lv);
        float q_att = (l{i}Radius > 0.0 && l{i}Dir < 0.5) ? 1.0 / (1.0 + pow(q_dist / (l{i}Radius * px_k()), 2.0)) : 1.0;
        float q_nl = max(dot(q_N, q_L), 0.0);
        float q_sh = l{i}Shadow > 0.5 ? hr_shadow(q_P, q_L, l{i}Dir > 0.5 ? 1e6 : q_dist) : 1.0;
        vec3 q_H = normalize(q_L + vec3(0.0, 0.0, 1.0));
        float q_sp = pow(max(dot(q_N, q_H), 0.0), mix(4.0, 256.0, gloss * 0.01)) * specular * 0.01;
        vec3 q_lc = l{i}Color.rgb * l{i}Int * 0.01 * q_att * q_sh;
        q_diff += q_lc * q_nl; q_spec += q_lc * q_sp * q_nl;
    }}""" for i in (1, 2, 3))
    g.final(PX + r"""
float hr_h(vec2 q_p) { return texture(hrn, px_uv(q_p)).a * depthAmount * px_k(); }
float hr_shadow(vec3 q_P, vec3 q_L, float q_max) {
    if (shadowSteps < 1.0) return 1.0;
    int q_n = int(shadowSteps + 0.5);
    float q_len = min(q_max, shadowLength * px_k());
    float q_sh = 1.0;
    float q_j = q_ign(gl_FragCoord.xy);
    for (int q_i = 1; q_i <= 64; ++q_i) {
        if (q_i > q_n) break;
        float q_t = (float(q_i) - q_j) / float(q_n);
        q_t = q_t * q_t * q_len;
        vec3 q_q = q_P + q_L * q_t;
        float q_d = hr_h(q_q.xy) - q_q.z;
        if (q_d > 0.0) q_sh = min(q_sh, 1.0 - clamp(q_d / max(shadowSoft * px_k() * (0.2 + q_t * 0.01), 0.5), 0.0, 1.0));
    }
    return mix(1.0, q_sh, shadowDensity * 0.01);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec4 q_nt = texture(hrn, uv);
    vec3 q_N = normalize(q_nt.rgb * 2.0 - 1.0);
    vec2 q_p = px_px(uv);
    vec3 q_P = vec3(q_p, q_nt.a * depthAmount * px_k() + 0.5);
    vec3 q_diff = ambColor.rgb * ambient * 0.01, q_spec = vec3(0.0);""" + light_code + r"""
    int q_o = int(outMode + 0.5);
    if (q_o == 1) return vec4(q_diff + q_spec, 1.0) * q_src.a;
    if (q_o == 2) return vec4(q_nt.rgb, 1.0) * q_src.a;
    if (q_o == 3) return vec4(vec3(q_nt.a), 1.0) * q_src.a;
    vec3 q_lit;
    if (q_o == 4) q_lit = q_src.rgb + (q_diff - ambColor.rgb * ambient * 0.01 + q_spec) * q_src.a * 0.5;
    else q_lit = q_src.rgb * q_diff + q_spec * q_src.a;
    return vec4(mix(q_src.rgb, max(q_lit, 0.0), mixAmount * 0.01), q_src.a);
}""", ["hrn"])
    p = [LI("heightLayer", "Height / Depth Layer (luma used)"), B("invertHeight", "Invert Height", False),
         F("heightContrast", "Height Contrast (%)", 100, 0, 1000), F("heightBlur", "Height Smoothing (px)", 3, 0, 200),
         F("depthAmount", "Depth (px)", 40, 0, 2000), F("detail", "Fine Detail (%)", 50, 0, 400),
         C("ambColor", "Ambient Colour", "#FFFFFF"), F("ambient", "Ambient (%)", 25, 0, 400),
         F("specular", "Specular (%)", 35, 0, 1000), F("gloss", "Glossiness (%)", 45, 0, 100)] + lights + [
         I("shadowSteps", "Shadow Samples", 24, 0, 64), F("shadowLength", "Shadow Length (px)", 600, 1, 20000),
         F("shadowSoft", "Shadow Softness", 6, 0.1, 200), F("shadowDensity", "Shadow Density (%)", 85, 0, 100),
         E("outMode", "Output", ["Relit", "Lighting Only", "Normal Map", "Height Map", "Add Light"], 0),
         F("mixAmount", "Mix (%)", 100, 0, 100)]
    pr = [{"name": "Single Key Light", "set": {}},
          {"name": "Three Light Rig", "set": {"l2On": True, "l3On": True}},
          {"name": "Raking Side Light", "set": {"l1Pos": [0.0, 0.5], "l1Height": 60, "l1Int": 220, "ambient": 12}},
          {"name": "Embossed Relief", "set": {"depthAmount": 120, "heightBlur": 1, "detail": 150, "ambient": 45}},
          {"name": "Neon Club", "set": {"l1On": False, "l2On": True, "l3On": True, "l2Int": 200, "l3Int": 200,
                                        "ambient": 6}},
          {"name": "Sunset Directional", "set": {"l1Dir": True, "l1Pos": [0.95, 0.15], "l1Height": 250,
                                                 "l1Color": "#FFA45C", "l1Int": 180}},
          {"name": "Glossy Plastic", "set": {"specular": 180, "gloss": 85, "depthAmount": 60}},
          {"name": "Lighting Only", "set": {"outMode": 1}},
          {"name": "Normal Map", "set": {"outMode": 2}}]
    return fx("crates-height-relight", "LX Crates Height Relight", "Crates Height Relight", "Light",
              "Relights a 2D layer as a height field built from its luma or from a depth / Z layer: smoothing, contrast,"
              " two scale normals, up to three point or directional lights with colour, intensity, falloff, height"
              " field ray-marched soft shadows and Blinn specular, ambient, and relit / lighting / normal / height"
              " / add light outputs.",
              p, g.passes, presets=pr)


# --------------------------------------------------------------------------- Unmult
def unmult():
    g = G()
    g.final(PX + r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec3 q_c = aurea_unpremultiply(q_s).rgb;
    vec3 q_d = px_tosrgb(q_c);
    int q_m = int(mode + 0.5);
    float q_k = q_m == 0 ? max(max(q_d.r, q_d.g), q_d.b) : (q_m == 1 ? px_l(q_d) : dot(q_d, vec3(1.0 / 3.0)));
    float q_a = clamp((q_k - blackPoint) / max(whitePoint - blackPoint, 1e-4), 0.0, 1.0);
    q_a = pow(q_a, exp2(-alphaGamma * 0.02));
    // colour: divide the black out, then restore saturation lost near black
    vec3 q_o = q_d / max(q_k, 1e-4);
    q_o = mix(q_d, min(q_o, vec3(1.0)) * min(q_k / max(whitePoint, 1e-4), 1.0), 1.0);
    vec3 q_lin = px_tolin(q_o);
    float q_y = px_l(q_lin);
    q_lin = max(mix(vec3(q_y), q_lin, restoreSat * 0.01), 0.0);
    q_lin *= brightness * 0.01;
    float q_af = q_a * (keepAlpha > 0.5 ? q_s.a : 1.0);
    if (showAlpha > 0.5) return vec4(vec3(q_af), 1.0);
    if (q_k >= whitePoint) q_lin = px_tolin(q_d) * brightness * 0.01;     // HDR above white stays intact
    return vec4(q_lin * q_af, q_af);
}""")
    p = [E("mode", "Key From", ["Brightest Channel", "Luminance", "Average"], 0),
         F("blackPoint", "Black Point", 0.0, 0, 1), F("whitePoint", "White Point", 1.0, 0.01, 1),
         F("alphaGamma", "Alpha Curve", 0, -100, 100), F("restoreSat", "Colour Saturation (%)", 100, 0, 300),
         F("brightness", "Brightness (%)", 100, 0, 400), B("keepAlpha", "Keep Source Alpha", True),
         B("showAlpha", "Show Alpha", False)]
    pr = [{"name": "Unmult", "set": {}},
          {"name": "Clean Fire / Smoke", "set": {"blackPoint": 0.06, "alphaGamma": 15}},
          {"name": "Dense Smoke", "set": {"mode": 1, "alphaGamma": 40, "whitePoint": 0.7}},
          {"name": "Thin Sparks", "set": {"blackPoint": 0.12, "alphaGamma": -30, "brightness": 130}},
          {"name": "Muted Colour", "set": {"restoreSat": 60}},
          {"name": "Alpha Preview", "set": {"showAlpha": True}}]
    return fx("crates-unmult", "LX Crates Unmult", "Crates Unmult", "Keying",
              "Removes black backgrounds from stock fire, smoke, sparks and glows: alpha from the brightest channel,"
              " luminance or average, black and white points, alpha curve, colour restored by dividing the black out,"
              " saturation, brightness, HDR above white kept, and an alpha view.",
              p, g.passes, presets=pr)


EFFECTS = [easy_glow(), glow_pro(), lightray(), light_wrap(), star_flare(), ring_bokeh(), height_relight(), unmult()]
