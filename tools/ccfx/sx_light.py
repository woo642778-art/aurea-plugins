"""SX Lighting: counterparts of Sapphire lighting effects."""
from lib import F, I, A, PT, C, B, E, LI
from cx_lights import blur_hv, LENS_FLARE, LIGHTNING, LIGHT_LEAKS, RAYS_ACCUM, RAYS_SMOOTH

COMBINE4 = ["Add", "Screen", "Lighten", "Glow Only"]

EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(1.5))));
    float m = cx_bright(c, threshold, 0.25);
    vec3 col = mix(vec3(aurea_luma(c.rgb)), c.rgb, srcColor);
    return vec4(col * m, m);
}
"""


def glow_passes(extract, combine, narrow, wide, inputs_extra=None, scale=0.25):
    ps = [{"body": extract, "target": "br", "scale": scale, "libs": ["cx"]}]
    ps += blur_hv("br", narrow + " * exp(widthX)", narrow + " * exp(-widthX)", scale, "bh", "bv")
    ps += blur_hv("bv", wide + " * exp(widthX)", wide + " * exp(-widthX)", 0.125, "wh", "wv")
    inp = {"bv": "bv", "wv": "wv"}
    if inputs_extra:
        inp.update(inputs_extra)
    ps.append({"body": combine, "inputs": inp, "libs": ["cx"]})
    return ps


def apply_mode(var="g"):
    return f"""
    int mode = cc_i(combine);
    vec4 base = cc_tex(uv);
    if (mode == 3) return {var};
    return cx_apply(base, {var}, float(mode), false);
"""


GLOW_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 n = texture(bv, uv), w = texture(wv, uv);
    vec3 k = clamp(vec3(widthRed, widthGreen, widthBlue) * 0.5, 0.0, 1.0);
    vec3 rgb = mix(n.rgb, w.rgb, k) * glowColor.rgb * brightness * 2.0;
    float a = clamp(max(mix(n.a, w.a, 0.5) * brightness, aurea_luma(rgb)), 0.0, 1.0);
    vec4 g = vec4(rgb, a);
""" + apply_mode() + "}\n"

AURA_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(1.5))));
    float m = c.a * mix(1.0, smoothstep(threshold - 0.1, threshold + 0.1, aurea_luma(c.rgb)), lumaWeight);
    return vec4(c.rgb * m, m);
}
"""
AURA_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / max(noiseScale, 1.0);
    float t = aurea.time.x * noiseSpeed;
    vec2 warp = (vec2(cc_fbm(lp + vec2(t, 0.0)), cc_fbm(lp + vec2(5.2, -t))) - 0.5) * cc_uv(vec2(wisps));
    vec4 n = texture(bv, uv + warp), w = texture(wv, uv + warp * 2.0);
    vec4 src = cc_tex(uv);
    float outside = 1.0 - src.a * insideAmount;
    float flick = mix(1.0, cc_fbm(lp * 2.0 + t * 1.7) * 1.6, noiseAmount);
    vec3 rgb = mix(n.rgb, w.rgb, 0.6) * glowColor.rgb * brightness * 2.5 * flick * outside;
    vec4 g = vec4(rgb, clamp(aurea_luma(rgb), 0.0, 1.0));
""" + apply_mode() + "}\n"

DARKS_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(1.5))));
    float l = dot(cc_to_srgb(c.rgb), vec3(0.2126, 0.7152, 0.0722));
    float m = smoothstep(threshold + 0.15, threshold - 0.15, l) * c.a;
    return vec4(vec3(m), m);
}
"""
DARKS_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    float d = (texture(bv, uv).r * 2.0 + texture(wv, uv).r * 1.5) * darkness;
    vec4 base = cc_tex(uv);
    vec4 s = aurea_unpremultiply(base);
    vec3 rgb = mix(s.rgb, s.rgb * glowColor.rgb, clamp(d, 0.0, 1.0));
    rgb *= 1.0 - clamp(d, 0.0, 1.0) * 0.85;
    return vec4(rgb * s.a, s.a);
}
"""

RINGS_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 w = texture(wv, uv);
    vec4 n = texture(bv, uv);
    float b = clamp(w.a * 1.5, 0.0, 1.0);
    float ph = b * ringFreq * 6.2831853 - aurea.time.x * ringSpeed * 6.2831853 + ringPhase;
    float ring = pow(0.5 + 0.5 * cos(ph), max(ringSharpness, 0.1)) * smoothstep(0.0, 0.08, b);
    vec3 hue = mix(glowColor.rgb, cc_hsv2rgb(vec3(fract(b * ringFreq * 0.25 + aurea.time.x * ringSpeed * 0.1), 0.7, 1.0)), rainbow);
    vec3 rgb = (hue * ring * w.a * 3.0 + n.rgb * coreGlow) * brightness;
    vec4 g = vec4(rgb, clamp(aurea_luma(rgb), 0.0, 1.0));
""" + apply_mode() + "}\n"

NOISE_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / max(noiseScale, 1.0);
    float t = aurea.time.x * noiseSpeed;
    float nz = cc_fbm(lp + vec2(t * 0.7, t * 0.3));
    nz = mix(1.0, smoothstep(0.2, 0.8, nz) * 2.0, noiseAmount);
    vec4 n = texture(bv, uv), w = texture(wv, uv);
    vec3 rgb = mix(n.rgb, w.rgb, 0.5) * glowColor.rgb * brightness * 2.0 * nz;
    vec4 g = vec4(rgb, clamp(aurea_luma(rgb), 0.0, 1.0));
""" + apply_mode() + "}\n"

GLINT_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(0.75))));
    float m = cx_bright(c, threshold, 0.12);
    return vec4(c.rgb * m, m);
}
"""
GLINT_STAR = r"""
vec4 aurea_main(vec2 uv) {
    int nr = clamp(cc_i(numRays), 2, 16);
    vec4 acc = vec4(0.0);
    for (int k = 0; k < 16; ++k) {
        if (k >= nr) break;
        float ang = raysRotate + float(k) * 2.0 * AUREA_PI / float(nr);
        float lenK = rayLength * (1.0 + (cc_h11(float(k) * 3.7) - 0.5) * 2.0 * randomLength);
        vec2 dir = cc_uv(vec2(sin(ang), -cos(ang)) * lenK);
        for (int i = 1; i <= 20; ++i) {
            float t = float(i) / 20.0;
            float w = pow(1.0 - t, max(rayFalloff, 0.1));
            vec4 s = texture(br, uv - dir * t);
            vec3 tint = RAINBOW;
            acc += vec4(s.rgb * tint, s.a) * w;
        }
    }
    return acc / (float(nr) * 2.5);
}
"""
GLINT_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 sr = texture(st, uv);
    vec3 rgb = sr.rgb * rayColor.rgb * brightness * 3.0;
    rgb += texture(br, uv).rgb * centerGlow;
    vec4 g = vec4(rgb, clamp(max(sr.a, aurea_luma(rgb)), 0.0, 1.0));
""" + apply_mode() + "}\n"

RAYS_SRC = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(0.75))));
    float m = cx_bright(c, threshold, 0.25);
    vec2 d = cc_px(uv) - cc_px(center);
    float ang = atan(d.y, d.x) / (2.0 * AUREA_PI);
    float sh = mix(1.0, 0.4 + 1.2 * cc_noise(vec2(ang * 60.0, aurea.time.x * shimmerSpeed)), shimmer);
    vec3 col = mix(vec3(aurea_luma(c.rgb)), c.rgb, srcColor) * rayColor.rgb;
    return vec4(col * m * sh, m * sh);
}
"""
EDGE_SRC = r"""
vec4 aurea_main(vec2 uv) {
    vec2 o = cc_uv(vec2(max(edgeWidth, 0.5)));
    float lx = aurea_luma(cc_tex(uv + vec2(o.x, 0.0)).rgb) - aurea_luma(cc_tex(uv - vec2(o.x, 0.0)).rgb);
    float ly = aurea_luma(cc_tex(uv + vec2(0.0, o.y)).rgb) - aurea_luma(cc_tex(uv - vec2(0.0, o.y)).rgb);
    float ax = cc_tex(uv + vec2(o.x, 0.0)).a - cc_tex(uv - vec2(o.x, 0.0)).a;
    float ay = cc_tex(uv + vec2(0.0, o.y)).a - cc_tex(uv - vec2(0.0, o.y)).a;
    float e = clamp(length(vec2(lx, ly)) * lumaEdges * 2.0 + length(vec2(ax, ay)) * alphaEdges, 0.0, 1.0);
    e = smoothstep(threshold, threshold + 0.2, e);
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, o));
    vec3 col = mix(vec3(1.0), c.a > 0.01 ? c.rgb : vec3(1.0), srcColor) * rayColor.rgb;
    return vec4(col * e, e);
}
"""
RAYS_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 r = texture(rr2, uv) * brightness * 3.0;
    r.a = clamp(max(r.a * 0.5, aurea_luma(r.rgb)), 0.0, 1.0);
""" + apply_mode("r") + "}\n"

AURORA = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    float asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    float t = aurea.time.x * speed;
    vec3 acc = vec3(0.0);
    for (int k = 0; k < 3; ++k) {
        float fk = float(k);
        float x = lp.x * asp / max(scale, 0.05) + fk * 1.7 + randomSeed;
        float curve = height + (cc_fbm(vec2(x * 0.8 + t * 0.15, fk * 3.0)) - 0.5) * waviness;
        float dy = lp.y - curve - fk * 0.04;
        float curtain = exp(-max(dy, 0.0) / max(curtainLength, 0.01)) * smoothstep(-0.02, 0.01, dy);
        float streak = 0.35 + 0.65 * cc_noise(vec2(x * streakFreq + t * 0.6, fk * 7.0));
        streak *= 0.6 + 0.4 * cc_noise(vec2(x * streakFreq * 3.1 - t, fk));
        float g = curtain * streak;
        vec3 col = mix(colorBottom.rgb, colorTop.rgb, clamp(max(dy, 0.0) / max(curtainLength, 0.01) * 0.8, 0.0, 1.0));
        acc += col * g * (1.0 - fk * 0.25);
    }
    acc *= brightness;
    vec4 g = vec4(acc, clamp(aurea_luma(acc), 0.0, 1.0));
    vec4 base = cc_tex(uv);
    int mode = cc_i(combine);
    if (mode == 3) return g;
    return cx_apply(base, g, float(mode), false);
}
"""

SPOTLIGHT = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(center);
    vec2 d = cc_rot(P - Cc, -spotRotate);
    float r = length(d / vec2(max(spotWidth, 1.0), max(spotWidth * spotAspect, 1.0)));
    float m = 1.0 - smoothstep(1.0 - edgeSoftness, 1.0 + edgeSoftness * 0.5, r);
    float hot = exp(-r * r * 2.0) * hotspot;
    vec4 base = cc_tex(uv);
    vec4 s = aurea_unpremultiply(base);
    vec3 lit = s.rgb * (ambient + (1.0 - ambient) * m) * mix(vec3(1.0), lightColor.rgb, m);
    lit *= 1.0 + (brightness - 1.0) * m;
    lit += lightColor.rgb * hot * m * s.a;
    vec3 beam = lightColor.rgb * m * beamGlow * 0.25;
    float a = clamp(max(s.a, aurea_luma(beam)), 0.0, 1.0);
    return vec4(lit * s.a + beam * (1.0 - s.a), a);
}
"""


def glow_params(extra=(), threshold=0.6, width=30, color="#FFFFFF"):
    return [F("brightness", "Brightness", 1.0, 0, 10), F("width", "Width", width, 0, 1000),
            F("widthX", "Width X/Y Bias", 0, -2, 2), F("threshold", "Threshold", threshold, 0, 1),
            C("glowColor", "Color", color)] + list(extra) + [E("combine", "Combine", COMBINE4)]


def rays_passes(src):
    return [{"body": src, "target": "rs", "scale": 0.5, "libs": ["cx"]},
            {"body": RAYS_ACCUM, "target": "rr", "scale": 0.5, "inputs": {"rs": "rs"}, "libs": ["cx"]},
            {"body": RAYS_SMOOTH, "target": "rr2", "scale": 0.5, "inputs": {"rr": "rr"}, "libs": ["cx"]},
            {"body": RAYS_COMBINE, "inputs": {"rr2": "rr2"}, "libs": ["cx"]}]


NARROW = "max(width, 0.5) * 0.4"
WIDE = "max(width, 0.5) * 1.6"

GLINT_PARAMS = [F("threshold", "Threshold", 0.8, 0, 1), F("rayLength", "Ray Length", 60, 1, 1000),
                I("numRays", "Num Rays", 6, 2, 16), A("raysRotate", "Rays Rotate", 0),
                F("rayFalloff", "Ray Falloff", 1.5, 0.1, 8), F("randomLength", "Random Length", 0, 0, 1),
                F("brightness", "Brightness", 1, 0, 10), C("rayColor", "Ray Color", "#FFFFFF"),
                F("centerGlow", "Center Glow", 0.5, 0, 4)]


def glint(rainbow):
    tint = ("mix(vec3(1.0), cc_hsv2rgb(vec3(fract(t * rainbowFreq + rainbowShift), 0.85, 1.0)) * 1.4, rainbowAmount)"
            if rainbow else "vec3(1.0)")
    params = list(GLINT_PARAMS)
    if rainbow:
        params += [F("rainbowAmount", "Rainbow Amount", 1, 0, 1), F("rainbowFreq", "Rainbow Frequency", 1, 0.1, 10),
                   F("rainbowShift", "Rainbow Shift", 0, 0, 1)]
    params.append(E("combine", "Combine", COMBINE4))
    return params, [{"body": GLINT_EXTRACT, "target": "br", "scale": 0.5, "libs": ["cx"]},
                    {"body": GLINT_STAR.replace("RAINBOW", tint), "target": "st", "scale": 0.5,
                     "inputs": {"br": "br"}, "libs": ["cx"]},
                    {"body": GLINT_COMBINE, "inputs": {"st": "st", "br": "br"}, "libs": ["cx"]}]


GP, GPASS = glint(False)
GRP, GRPASS = glint(True)

EFFECTS = [
    dict(slug="glow", name="SX Glow", orig="S_Glow", cat="Lighting", margin=400,
         desc="Two-scale glow with per-channel width (red, green, blue), X/Y bias, threshold and colour.",
         params=glow_params([F("widthRed", "Width Red", 1, 0, 2), F("widthGreen", "Width Green", 1, 0, 2),
                             F("widthBlue", "Width Blue", 1, 0, 2), F("srcColor", "Source Color", 1, 0, 1)]),
         passes=glow_passes(EXTRACT, GLOW_COMBINE, NARROW, WIDE)),
    dict(slug="glow-aura", name="SX Glow Aura", orig="S_GlowAura", cat="Lighting", margin=400,
         desc="Wispy animated aura glowing outward from the layer, warped by fractal noise.",
         params=glow_params([F("lumaWeight", "Luma Weight", 0.3, 0, 1), F("wisps", "Wisps (px)", 25, 0, 300),
                             F("noiseScale", "Noise Scale", 60, 1, 1000), F("noiseSpeed", "Noise Speed", 0.6, 0, 10),
                             F("noiseAmount", "Noise Amount", 0.6, 0, 1), F("insideAmount", "Hide Inside", 0.7, 0, 1)],
                            threshold=0.3, width=25, color="#8FD0FF"),
         passes=glow_passes(AURA_EXTRACT, AURA_COMBINE, NARROW, WIDE)),
    dict(slug="glow-darks", name="SX Glow Darks", orig="S_GlowDarks", cat="Lighting", margin=300,
         desc="Inverse glow: dark areas bleed and spread into the image like a dark bloom.",
         params=[F("darkness", "Darkness", 1.5, 0, 5), F("width", "Width", 20, 0, 1000),
                 F("widthX", "Width X/Y Bias", 0, -2, 2), F("threshold", "Threshold", 0.3, 0, 1),
                 C("glowColor", "Tint", "#202040")],
         passes=glow_passes(DARKS_EXTRACT, DARKS_COMBINE, NARROW, WIDE)),
    dict(slug="glow-rings", name="SX Glow Rings", orig="S_GlowRings", cat="Lighting", margin=400,
         desc="Glow broken into animated concentric contour rings around the bright areas.",
         params=glow_params([F("ringFreq", "Ring Frequency", 6, 0.5, 40), F("ringSpeed", "Ring Speed", 0.3, -10, 10),
                             A("ringPhase", "Ring Phase", 0), F("ringSharpness", "Ring Sharpness", 3, 0.1, 30),
                             F("rainbow", "Rainbow", 0.5, 0, 1), F("coreGlow", "Core Glow", 0.5, 0, 4)],
                            threshold=0.65, width=40, color="#FFC070"),
         passes=glow_passes(EXTRACT.replace("srcColor", "1.0"), RINGS_COMBINE, NARROW, WIDE)),
    dict(slug="glow-noise", name="SX Glow Noise", orig="S_GlowNoise", cat="Lighting", margin=400,
         desc="Glow modulated by drifting fractal noise for a smoky, flickering bloom.",
         params=glow_params([F("noiseScale", "Noise Scale", 50, 1, 1000), F("noiseSpeed", "Noise Speed", 0.5, 0, 10),
                             F("noiseAmount", "Noise Amount", 0.8, 0, 1), F("srcColor", "Source Color", 1, 0, 1)]),
         passes=glow_passes(EXTRACT, NOISE_COMBINE, NARROW, WIDE)),
    dict(slug="glint", name="SX Glint", orig="S_Glint", cat="Lighting", margin=400,
         desc="Star glints on highlights with 2 to 16 rays, falloff, random length and center glow.",
         params=GP, passes=GPASS),
    dict(slug="glint-rainbow", name="SX Glint Rainbow", orig="S_GlintRainbow", cat="Lighting", margin=400,
         desc="Star glints whose rays run through the spectrum.",
         params=GRP, passes=GRPASS),
    dict(slug="rays", name="SX Rays", orig="S_Rays", cat="Lighting", margin=300,
         desc="Volumetric rays cast from the bright parts of the image away from a center, with shimmer.",
         params=[PT("center", "Center", (0.5, 0.35)), F("rayLength", "Ray Length (%)", 45, 0, 100),
                 F("brightness", "Brightness", 0.8, 0, 10), F("threshold", "Threshold", 0.65, 0, 1),
                 C("rayColor", "Color", "#FFFFFF"), F("srcColor", "Source Color", 1, 0, 1),
                 F("shimmer", "Shimmer", 0.4, 0, 1), F("shimmerSpeed", "Shimmer Speed", 0.5, 0, 10),
                 E("combine", "Combine", COMBINE4)],
         passes=rays_passes(RAYS_SRC)),
    dict(slug="edge-rays", name="SX Edge Rays", orig="S_EdgeRays", cat="Lighting", margin=300,
         desc="Rays streaming from the luma and alpha edges of the image away from a center.",
         params=[PT("center", "Center", (0.5, 0.5)), F("rayLength", "Ray Length (%)", 40, 0, 100),
                 F("brightness", "Brightness", 1, 0, 10), F("threshold", "Edge Threshold", 0.1, 0, 1),
                 F("edgeWidth", "Edge Width", 1.5, 0.5, 20), F("lumaEdges", "Luma Edges", 1, 0, 4),
                 F("alphaEdges", "Alpha Edges", 1, 0, 4), C("rayColor", "Color", "#FFE8C0"),
                 F("srcColor", "Source Color", 0.7, 0, 1), E("combine", "Combine", COMBINE4)],
         passes=rays_passes(EDGE_SRC)),
    dict(slug="lens-flare", name="SX Lens Flare", orig="S_LensFlare", cat="Lighting",
         desc="Procedural lens flare: core, halo, streaks, ghost chain and rainbow ring.",
         notes="Sapphire's flare designer and preset library are not reproduced; procedural elements only.",
         params=[PT("lightPosition", "Position", (0.25, 0.25)), F("brightness", "Brightness", 100, 0, 400),
                 F("flareScale", "Scale", 100, 10, 500),
                 E("flareType", "Flare Type", ["Classic", "Anamorphic", "Star", "Hex Ghosts"]),
                 C("tint", "Color", "#FFFFFF"), F("ghostIntensity", "Ghosts", 100, 0, 400),
                 F("streakIntensity", "Streaks", 100, 0, 400), F("haloIntensity", "Halo", 100, 0, 400),
                 A("rotation", "Rotate", 0), E("blendMode", "Combine", ["Add", "Screen", "Flare Only"])],
         frag=LENS_FLARE, libs=["cx"]),
    dict(slug="zap", name="SX Zap", orig="S_Zap", cat="Lighting",
         desc="Animated electric bolt between two points with branches, core and glow.",
         params=[PT("startPoint", "Start", (0.15, 0.2)), PT("endPoint", "End", (0.85, 0.8)),
                 F("wiggle", "Wiggle", 45, 0, 100), F("branching", "Branches", 66, 0, 100),
                 F("coreWidth", "Core Width", 1.5, 0, 20), F("glowWidth", "Glow Width", 10, 0.5, 100),
                 C("coreColor", "Core Color", "#FFFFFF"), C("glowColor", "Glow Color", "#B070FF"),
                 F("intensity", "Brightness", 100, 0, 400), F("speed", "Speed", 1, 0, 10),
                 F("randomSeed", "Seed", 0, 0, 1000), B("lightningOnly", "Zap Only", False)],
         frag=LIGHTNING, libs=["cx"]),
    dict(slug="aurora", name="SX Aurora", orig="S_Aurora", cat="Lighting",
         desc="Rendered aurora curtains: layered, wavy, streaked bands with a two-colour gradient.",
         params=[F("brightness", "Brightness", 1.2, 0, 10), F("height", "Height", 0.3, -0.5, 1.5),
                 F("curtainLength", "Curtain Length", 0.25, 0.01, 2), F("waviness", "Waviness", 0.4, 0, 2),
                 F("streakFreq", "Streak Frequency", 8, 0.5, 60), F("scale", "Scale", 1, 0.05, 10),
                 F("speed", "Speed", 1, 0, 10), C("colorBottom", "Bottom Color", "#30FF90"),
                 C("colorTop", "Top Color", "#9040FF"), F("randomSeed", "Seed", 0, 0, 1000),
                 E("combine", "Combine", ["Add", "Screen", "Lighten", "Aurora Only"], 1)],
         frag=AURORA, libs=["cx"]),
    dict(slug="light-leak", name="SX Light Leak", orig="S_LightLeak", cat="Lighting",
         desc="Animated organic light leaks in three colours.",
         params=[PT("leakPosition", "Position", (0.15, 0.3)), F("leakSpread", "Spread", 60, 1, 400),
                 F("leakScale", "Scale", 100, 5, 500), A("leakAngle", "Angle", 20), F("speed", "Speed", 1, 0, 20),
                 F("leakIntensity", "Brightness", 100, 0, 400), C("color1", "Color 1", "#FF6A00"),
                 C("color2", "Color 2", "#FFC24A"), C("color3", "Color 3", "#FF2D6F"),
                 F("randomSeed", "Seed", 0, 0, 1000), E("blendMode", "Combine", ["Add", "Screen", "Overlay", "Leaks Only"], 1)],
         frag=LIGHT_LEAKS, libs=["cx"]),
    dict(slug="spotlight", name="SX Spotlight", orig="S_Spotlight", cat="Lighting",
         desc="Elliptical spotlight: lights a region, dims the rest, with hotspot, colour and beam glow.",
         params=[PT("center", "Center", (0.5, 0.5)), F("spotWidth", "Width", 150, 1, 4000),
                 F("spotAspect", "Aspect", 0.75, 0.05, 10), A("spotRotate", "Rotate", 0),
                 F("edgeSoftness", "Edge Softness", 0.4, 0.01, 1), F("ambient", "Ambient", 0.25, 0, 1),
                 F("brightness", "Brightness", 1.3, 0, 5), F("hotspot", "Hotspot", 0.3, 0, 3),
                 C("lightColor", "Color", "#FFF2D8"), F("beamGlow", "Beam Glow", 0.2, 0, 4)],
         frag=SPOTLIGHT, libs=["cx"]),
]
