from lib import F, I, A, PT, C, B, E, LI

COMPOSITE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 cur = cc_tex(uv);
    vec4 org = originalLayer_connected ? texture(originalLayer, uv) : cur;
    org *= clamp(opacity / 100.0, 0.0, 1.0);
    int m = cc_i(compositeOriginal);
    vec4 res;
    if (m == 0) res = cc_over(org, cur);
    else if (m == 1) res = cc_over(cur, org);
    else res = cc_composite(org, cur, float(m - 1));
    if (rgbOnly > 0.5) {
        vec4 s = aurea_unpremultiply(res);
        res = vec4(s.rgb * cur.a, cur.a);
    }
    return res;
}
"""

NEUTRALIZER = r"""
vec4 aurea_main(vec2 uv) {
    vec4 s = aurea_unpremultiply(cc_tex(uv));
    vec3 c = cc_to_srgb(s.rgb);
    float l = clamp(dot(c, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
    float ws = (1.0 - l) * (1.0 - l);
    float wh = l * l;
    float wm = 1.0 - ws - wh;
    vec3 off = ws * (cc_to_srgb(shadowsBalance.rgb) - cc_to_srgb(shadowsUnbalance.rgb))
             + wm * (cc_to_srgb(midtonesBalance.rgb) - cc_to_srgb(midtonesUnbalance.rgb))
             + wh * (cc_to_srgb(highlightsBalance.rgb) - cc_to_srgb(highlightsUnbalance.rgb));
    float pin = mix(1.0, clamp(4.0 * l * (1.0 - l), 0.0, 1.0), pinning / 100.0);
    vec3 r = c + off * pin;
    r = mix(r, c, blendWithOriginal / 100.0);
    return vec4(cc_to_lin(r) * s.a, s.a);
}
"""

COLOR_OFFSET = r"""
float co_apply(float q_v, float q_phase, int q_mode) {
    float x = q_v + q_phase / (2.0 * AUREA_PI);
    if (q_mode == 1) return 1.0 - abs(mod(x, 2.0) - 1.0);
    if (q_mode == 2) return 0.5 - 0.5 * cos(AUREA_PI * x);
    return fract(x);
}
vec4 aurea_main(vec2 uv) {
    vec4 s = aurea_unpremultiply(cc_tex(uv));
    vec3 c = clamp(cc_to_srgb(s.rgb), 0.0, 0.9999);
    int m = cc_i(overflow);
    vec3 r = vec3(co_apply(c.r, redPhase, m), co_apply(c.g, greenPhase, m), co_apply(c.b, bluePhase, m));
    return vec4(cc_to_lin(r) * s.a, s.a);
}
"""

KERNEL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 o = cc_uv(vec2(1.0));
    vec4 c0 = cc_tex(uv);
    vec3 acc = vec3(0.0);
    float accA = 0.0;
    float k[9] = float[9](k1, k2, k3, k4, k5, k6, k7, k8, k9);
    for (int j = 0; j < 3; ++j) {
        for (int i = 0; i < 3; ++i) {
            vec4 s = aurea_unpremultiply(cc_tex(uv + vec2(float(i - 1), float(j - 1)) * o));
            float w = k[j * 3 + i];
            acc += cc_to_srgb(s.rgb) * w;
            accA += s.a * w;
        }
    }
    float div = abs(divider) < 1e-4 ? 1.0 : divider;
    acc = acc / div + offset / 255.0;
    if (absoluteValue > 0.5) acc = abs(acc);
    vec4 s0 = aurea_unpremultiply(c0);
    vec3 r = mix(acc, cc_to_srgb(s0.rgb), blendWithOriginal / 100.0);
    return vec4(cc_to_lin(clamp(r, 0.0, 1.0)) * s0.a, s0.a);
}
"""

TONER = r"""
vec4 aurea_main(vec2 uv) {
    vec4 s = aurea_unpremultiply(cc_tex(uv));
    vec3 c = cc_to_srgb(s.rgb);
    float l = clamp(dot(c, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
    vec3 sh = cc_to_srgb(shadows.rgb);
    vec3 dk = cc_to_srgb(darktones.rgb);
    vec3 md = cc_to_srgb(midtones.rgb);
    vec3 br = cc_to_srgb(brights.rgb);
    vec3 hi = cc_to_srgb(highlights.rgb);
    int t = cc_i(tones);
    vec3 r;
    if (t == 0) r = mix(sh, hi, l);
    else if (t == 1) r = l < 0.5 ? mix(sh, md, l * 2.0) : mix(md, hi, l * 2.0 - 1.0);
    else if (t == 2) {
        float x = l * 4.0;
        if (x < 1.0) r = mix(sh, dk, x);
        else if (x < 2.0) r = mix(dk, md, x - 1.0);
        else if (x < 3.0) r = mix(md, br, x - 2.0);
        else r = mix(br, hi, x - 3.0);
    } else r = md;
    r = mix(r, c, blendWithOriginal / 100.0);
    return vec4(cc_to_lin(r) * s.a, s.a);
}
"""

EFFECTS = [
    dict(slug="composite", name="CC Composite", cat="Channel",
         desc="Composites the original (or a chosen layer) back over the effect result with a blend mode.",
         notes="AUREA does not expose the pre-effect image: pick the same layer in Original Layer, or leave it empty to composite the current result onto itself.",
         params=[F("opacity", "Opacity", 100, 0, 100),
                 E("compositeOriginal", "Composite Original",
                   ["In Front", "Behind", "Add", "Multiply", "Screen", "Overlay", "Soft Light", "Hard Light",
                    "Darken", "Lighten", "Difference", "Exclusion"]),
                 B("rgbOnly", "RGB Only", False), LI("originalLayer", "Original Layer")],
         frag=COMPOSITE),
    dict(slug="color-neutralizer", name="CC Color Neutralizer", cat="Color Correction",
         desc="Removes colour casts per tonal range by mapping an unbalanced colour to a balanced one.",
         params=[C("shadowsUnbalance", "Shadows Unbalance", "#000000"),
                 C("shadowsBalance", "Shadows Balance", "#000000"),
                 C("midtonesUnbalance", "Midtones Unbalance", "#808080"),
                 C("midtonesBalance", "Midtones Balance", "#808080"),
                 C("highlightsUnbalance", "Highlights Unbalance", "#FFFFFF"),
                 C("highlightsBalance", "Highlights Balance", "#FFFFFF"),
                 F("pinning", "Pinning", 0, 0, 100), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=NEUTRALIZER),
    dict(slug="color-offset", name="CC Color Offset", cat="Color Correction",
         desc="Rotates the red, green and blue channel values by a phase, with wrap, solarize or polarize overflow.",
         params=[A("redPhase", "Red Phase", 0), A("greenPhase", "Green Phase", 0), A("bluePhase", "Blue Phase", 0),
                 E("overflow", "Overflow", ["Wrap", "Solarize", "Polarize"])],
         frag=COLOR_OFFSET),
    dict(slug="kernel", name="CC Kernel", cat="Color Correction",
         desc="3x3 convolution kernel (sharpen, emboss, edge detect) with divider and offset.",
         params=[F("k1", "Kernel 1 (top left)", 0, -100, 100), F("k2", "Kernel 2 (top)", 0, -100, 100),
                 F("k3", "Kernel 3 (top right)", 0, -100, 100), F("k4", "Kernel 4 (left)", 0, -100, 100),
                 F("k5", "Kernel 5 (center)", 1, -100, 100), F("k6", "Kernel 6 (right)", 0, -100, 100),
                 F("k7", "Kernel 7 (bottom left)", 0, -100, 100), F("k8", "Kernel 8 (bottom)", 0, -100, 100),
                 F("k9", "Kernel 9 (bottom right)", 0, -100, 100), F("divider", "Divider", 1, -100, 100),
                 F("offset", "Offset", 0, -255, 255), B("absoluteValue", "Absolute Value", False),
                 F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=KERNEL),
    dict(slug="toner", name="CC Toner", cat="Color Correction",
         desc="Maps luminance to a duotone, tritone, pentone or solid colour ramp.",
         params=[E("tones", "Tones", ["Duotone", "Tritone", "Pentone", "Solid"], 1),
                 C("highlights", "Highlights", "#FFFFFF"), C("brights", "Brights", "#E6CFA8"),
                 C("midtones", "Midtones", "#9C7A4C"), C("darktones", "Darktones", "#4A3420"),
                 C("shadows", "Shadows", "#000000"), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=TONER),
]
