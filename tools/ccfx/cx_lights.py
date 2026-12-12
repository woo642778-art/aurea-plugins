"""CX Lights: counterparts of Continuum Lights filters."""
from lib import F, I, A, PT, C, B, E, LI

BLEND4 = ["Add", "Screen", "Lighten", "Normal"]


def blur_hv(src, sig_x, sig_y, scale, tgt_h, tgt_v):
    """Two separable gaussian passes (H then V) reading `src`."""
    h = {"body": f"vec4 aurea_main(vec2 uv) {{ return cx_gauss({src}, uv, cc_uv(vec2({sig_x}, 0.0))); }}",
         "target": tgt_h, "scale": scale, "inputs": {src: src} if src != "aurea_source" else {}, "libs": ["cx"]}
    v = {"body": f"vec4 aurea_main(vec2 uv) {{ return cx_gauss({tgt_h}, uv, cc_uv(vec2(0.0, {sig_y}))); }}",
         "target": tgt_v, "scale": scale, "inputs": {tgt_h: tgt_h}, "libs": ["cx"]}
    return [h, v]


def glow_chain(extract_body, combine_body, sig="SIGX", sigy="SIGY", wide=True, combine_inputs=None):
    passes = [{"body": extract_body, "target": "br", "scale": 0.25, "libs": ["cx"]}]
    passes += blur_hv("br", sig, sigy, 0.25, "bh", "bv")
    inputs = {"bv": "bv"}
    if wide:
        passes += blur_hv("bv", f"({sig}) * 3.0", f"({sigy}) * 3.0", 0.125, "wh", "wv")
        inputs["wv"] = "wv"
    if combine_inputs:
        inputs.update(combine_inputs)
    passes.append({"body": combine_body, "inputs": inputs, "libs": ["cx"]})
    return passes


GLOW_SIG = "max(glowRadius, 0.5) * 0.5 * exp(aspect / 100.0)"
GLOW_SIGY = "max(glowRadius, 0.5) * 0.5 / exp(aspect / 100.0)"

GLOW_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(1.5))));
    int src = cc_i(glowSource);
    float m;
    if (src == 0) m = cx_bright(c, threshold / 100.0, softness / 100.0);
    else {
        float pm = src == 4 ? 3.0 : float(src - 1);
        m = smoothstep(threshold / 100.0 - softness / 200.0, threshold / 100.0 + softness / 200.0 + 1e-4, cc_prop(c, pm));
        if (src != 4) m *= c.a;
    }
    return vec4(c.rgb * m, m);
}
"""

GLOW_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 g = mix(texture(bv, uv), texture(wv, uv), falloff / 100.0) * (glowIntensity / 100.0) * 1.6;
    float l = aurea_luma(g.rgb);
    g.rgb = mix(vec3(l), g.rgb, saturation / 100.0);
    g.rgb = mix(g.rgb, glowColor.rgb * l * 1.5, colorize / 100.0);
    g.a = clamp(max(g.a, l), 0.0, 1.0);
    return cx_apply(base, g, blendMode, glowOnly > 0.5);
}
"""

GAE_AH = r"""vec4 aurea_main(vec2 uv) { return cx_gauss(aurea_source, uv, cc_uv(vec2(max(edgeWidth, 0.5) * 0.5, 0.0))).aaaa; }"""
GAE_AV = r"""vec4 aurea_main(vec2 uv) { return cx_gauss(ah, uv, cc_uv(vec2(0.0, max(edgeWidth, 0.5) * 0.5))); }"""
GAE_EDGE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = cx_box(aurea_source, uv, cc_uv(vec2(1.5)));
    float a = c.a;
    float b = texture(av, uv).a;
    int side = cc_i(edgeSide);
    float outside = clamp(b * (1.0 - a) * 2.0, 0.0, 1.0);
    float inside = clamp(a * (1.0 - b) * 2.0, 0.0, 1.0);
    float e = side == 0 ? outside : (side == 1 ? inside : max(outside, inside));
    vec3 col = colorFromSource > 0.5 ? aurea_unpremultiply(c).rgb : glowColor.rgb;
    if (colorFromSource > 0.5 && side == 0) col = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(4.0)))).rgb;
    return vec4(col * e, e);
}
"""
GAE_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 g = texture(bv, uv) * (glowIntensity / 100.0) * 2.0;
    g.a = clamp(g.a, 0.0, 1.0);
    return cx_apply(base, g, blendMode, glowOnly > 0.5);
}
"""

GLINT_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(0.75))));
    float m = cx_bright(c, threshold / 100.0, softness / 100.0);
    return vec4(c.rgb * m, m);
}
"""
GLINT_STAR = r"""
vec4 aurea_main(vec2 uv) {
    int nr = cc_i(numberOfRays);
    float axes = nr == 0 ? 2.0 : (nr == 1 ? 3.0 : 4.0);
    vec4 acc = vec4(0.0);
    for (int k = 0; k < 4; ++k) {
        if (float(k) >= axes) break;
        float ang = rotation + float(k) * AUREA_PI / axes;
        vec2 dir = cc_uv(vec2(cos(ang), sin(ang)) * rayLength);
        for (int i = 1; i <= 24; ++i) {
            float t = float(i) / 24.0;
            float w = exp(-4.0 * t) * (1.0 - t);
            vec3 hue = cc_hsv2rgb(vec3(fract(t * 0.9), 0.75, 1.0)) * 1.6;
            vec3 tint = mix(vec3(1.0), hue, rainbow / 100.0);
            vec4 s1 = texture(br, uv + dir * t);
            vec4 s2 = texture(br, uv - dir * t);
            acc += vec4((s1.rgb + s2.rgb) * tint, s1.a + s2.a) * w;
        }
    }
    return acc / (axes * 3.0);
}
"""
GLINT_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 g = texture(st, uv) * (glintIntensity / 100.0) * 3.0;
    g.rgb *= glintColor.rgb;
    g.a = clamp(max(g.a, aurea_luma(g.rgb)), 0.0, 1.0);
    return cx_apply(base, g, blendMode, glintOnly > 0.5);
}
"""

GLARE_EXTRACT = GLOW_EXTRACT.replace("int src = cc_i(glowSource);", "int src = 0;")
GLARE_STREAK1 = r"""
vec4 aurea_main(vec2 uv) {
    vec2 dir = cc_uv(vec2(cos(streakAngle), sin(streakAngle)) * streakLength);
    vec4 acc = vec4(0.0);
    float wsum = 0.0;
    for (int i = -16; i <= 16; ++i) {
        float t = float(i) / 16.0;
        float w = exp(-3.0 * abs(t));
        acc += texture(br, uv + dir * t) * w;
        wsum += w;
    }
    return acc / wsum;
}
"""
GLARE_STREAK2 = r"""
vec4 aurea_main(vec2 uv) {
    vec2 dir = cc_uv(vec2(cos(streakAngle), sin(streakAngle)) * streakLength / 16.0);
    vec4 acc = vec4(0.0);
    for (int i = -8; i <= 8; ++i) acc += texture(st1, uv + dir * float(i) / 8.0);
    return acc / 17.0;
}
"""
GLARE_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 s = texture(st2, uv) * (streakIntensity / 100.0) * 4.0;
    vec4 h = texture(bv, uv) * (haloIntensity / 100.0) * 1.5;
    vec4 g = vec4(s.rgb * glareColor.rgb + h.rgb * mix(vec3(1.0), glareColor.rgb, 0.5), 0.0);
    g.a = clamp(aurea_luma(g.rgb), 0.0, 1.0);
    return cx_apply(base, g, blendMode, glareOnly > 0.5);
}
"""

LIGHT_LEAKS = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    float asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    float t = aurea.time.x * speed * 0.25 + randomSeed * 7.31;
    vec2 p = cc_rot((lp - 0.5) * vec2(asp, 1.0), -leakAngle) / max(leakScale / 100.0, 0.05);
    float f1 = cc_fbm(p * 1.3 + vec2(t * 0.7, t * 0.2));
    float f2 = cc_fbm(p * 2.1 - vec2(t * 0.4, -t * 0.3) + 5.2);
    float f3 = cc_fbm(p * 0.8 + vec2(-t * 0.25, t * 0.5) + 11.7);
    vec2 bias = (lp - aurea_layer_uv(leakPosition)) * vec2(asp, 1.0);
    float place = exp(-dot(bias, bias) * 2.5 / max(leakSpread / 100.0, 0.05));
    float l1 = smoothstep(0.42, 0.85, f1) * place;
    float l2 = smoothstep(0.48, 0.9, f2) * place;
    float l3 = smoothstep(0.5, 0.95, f3) * place;
    vec3 leak = (color1.rgb * l1 + color2.rgb * l2 * 0.8 + color3.rgb * l3 * 0.7) * (leakIntensity / 100.0) * 1.8;
    vec4 base = cc_tex(uv);
    int m = cc_i(blendMode);
    float la = clamp(aurea_luma(leak), 0.0, 1.0);
    if (m == 3) return vec4(leak * base.a, la * base.a);
    if (m == 2) {
        vec4 s = aurea_unpremultiply(base);
        vec3 o = cc_blend(s.rgb, clamp(s.rgb + leak, 0.0, 1.0), 4.0);
        return vec4(mix(s.rgb, o, clamp(la * 2.0, 0.0, 1.0)) * s.a, s.a);
    }
    vec4 g = vec4(leak * base.a, la * base.a);
    return cx_apply(base, g, float(m), false);
}
"""

LW_PACK = r"""
vec4 aurea_main(vec2 uv) {
    vec4 bg = background_connected ? texture(background, uv) : vec4(wrapColor.rgb, 1.0);
    return vec4(bg.rgb, cc_tex(uv).a);
}
"""
LW_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 b = texture(bv, uv);
    float wrap = clamp(base.a * (1.0 - b.a) * 2.0, 0.0, 1.0) * (wrapIntensity / 100.0);
    vec3 light = b.rgb;
    vec4 s = aurea_unpremultiply(base);
    int m = cc_i(blendMode);
    vec3 mixed;
    if (m == 1) mixed = s.rgb + light - s.rgb * clamp(light, 0.0, 1.0);
    else if (m == 2) mixed = s.rgb + light;
    else if (m == 3) mixed = max(s.rgb, light);
    else mixed = light;
    vec3 rgb = mix(s.rgb, mixed, clamp(wrap, 0.0, 1.0));
    if (wrapOnly > 0.5) return vec4(light * wrap * s.a, wrap * s.a);
    return vec4(rgb * s.a, s.a);
}
"""

LENS_FLARE = r"""
float lf_shape(vec2 q_d, float q_r, bool q_hex) {
    if (!q_hex) return length(q_d) / q_r;
    vec2 a = abs(q_d);
    return max(a.x * 0.8660254 + a.y * 0.5, a.y) / q_r;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 L = cc_px(lightPosition);
    vec2 Cc = cc_px(aurea_uv_from_layer(vec2(0.5)));
    float s = max(flareScale / 100.0, 0.05) * length(aurea.layer.xy) * 0.05;
    int type = cc_i(flareType);
    vec2 d = P - L;
    float dl = length(d);
    vec3 col = vec3(0.0);
    vec3 warm = vec3(1.0, 0.85, 0.65);
    col += warm * (exp(-dl * dl / (s * s * 0.35)) * 2.0 + 0.35 / (1.0 + pow(dl / (s * 0.6), 2.0)));
    float halo = exp(-pow((dl - s * 4.0) / (s * 0.35), 2.0));
    col += vec3(0.9, 0.95, 1.0) * halo * 0.25 * (haloIntensity / 100.0);
    vec2 dr = cc_rot(d, -rotation);
    if (type == 1) {
        float st = exp(-abs(dr.y) / (s * 0.06)) * exp(-abs(dr.x) / (s * 25.0));
        col += vec3(0.45, 0.65, 1.0) * st * 1.6 * (streakIntensity / 100.0);
    } else if (type == 2) {
        float a = atan(dr.y, dr.x);
        float rays = pow(abs(cos(a * 3.0)), 60.0) + 0.6 * pow(abs(cos(a * 3.0 + 0.5236)), 120.0);
        col += warm * rays * exp(-dl / (s * 6.0)) * 1.4 * (streakIntensity / 100.0);
    } else {
        float st = exp(-abs(dr.y) / (s * 0.08)) * exp(-abs(dr.x) / (s * 8.0));
        col += warm * st * 0.6 * (streakIntensity / 100.0);
    }
    vec2 axis = Cc - L;
    bool hex = type == 3;
    for (int k = 0; k < 7; ++k) {
        float fk = float(k);
        float tk = 0.25 + fk * 0.27 + 0.08 * cc_h11(fk * 3.1);
        float rk = s * (0.4 + 1.6 * cc_h11(fk * 7.7));
        vec2 gp = L + axis * tk * 2.0;
        float q = lf_shape(P - gp, rk, hex);
        float disc = smoothstep(1.0, 0.9, q) * (0.25 + 0.75 * q * q);
        vec3 gc = cc_hsv2rgb(vec3(fract(0.08 + fk * 0.13), 0.55, 1.0));
        col += gc * disc * 0.12 * (ghostIntensity / 100.0);
    }
    vec2 rp = Cc + axis * -0.6;
    float rr = length(P - rp) / (s * 7.0);
    float ring = exp(-pow((rr - 1.0) / 0.05, 2.0));
    col += cc_hsv2rgb(vec3(fract(rr * 2.0), 0.8, 1.0)) * ring * 0.06 * (ghostIntensity / 100.0);
    col *= tint.rgb * (brightness / 100.0);
    vec4 g = vec4(col, clamp(aurea_luma(col), 0.0, 1.0));
    vec4 base = cc_tex(uv);
    int m = cc_i(blendMode);
    if (m == 2) return g;
    return cx_apply(base, g, float(m), false);
}
"""

LIGHTNING = r"""
float lt_seg(vec2 q_p, vec2 q_a, vec2 q_b) {
    vec2 pa = q_p - q_a; vec2 ba = q_b - q_a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
    return length(pa - ba * h);
}
vec2 lt_point(vec2 q_s, vec2 q_e, float q_t, float q_seed, float q_amp) {
    vec2 ax = q_e - q_s;
    vec2 n = normalize(vec2(-ax.y, ax.x) + 1e-6);
    float tm = floor(aurea.time.x * max(speed, 0.0) * 8.0) * 0.37 + q_seed;
    float off = (cc_noise(vec2(q_t * 6.0, tm)) - 0.5) + 0.5 * (cc_noise(vec2(q_t * 17.0, tm + 3.1)) - 0.5)
              + 0.25 * (cc_noise(vec2(q_t * 41.0, tm + 7.7)) - 0.5);
    return mix(q_s, q_e, q_t) + n * off * q_amp * sqrt(sin(AUREA_PI * clamp(q_t, 0.0, 1.0)) + 0.02);
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 S = cc_px(startPoint);
    vec2 Ep = cc_px(endPoint);
    float L = length(Ep - S);
    float amp = wiggle / 100.0 * L * 0.35;
    float d = 1e9;
    vec2 prev = S;
    for (int i = 1; i <= 32; ++i) {
        vec2 q = lt_point(S, Ep, float(i) / 32.0, randomSeed, amp);
        d = min(d, lt_seg(P, prev, q));
        prev = q;
    }
    for (int b = 0; b < 3; ++b) {
        if (float(b) >= branching / 33.4) break;
        float tb = 0.2 + 0.6 * cc_h11(float(b) * 5.3 + randomSeed);
        vec2 bs = lt_point(S, Ep, tb, randomSeed, amp);
        vec2 ax = Ep - S;
        float ang = (cc_h11(float(b) * 9.1 + randomSeed) - 0.5) * 1.6;
        vec2 be = bs + cc_rot(ax, ang) * (0.25 + 0.2 * cc_h11(float(b) * 2.2));
        vec2 bp = bs;
        for (int i = 1; i <= 12; ++i) {
            vec2 q = lt_point(bs, be, float(i) / 12.0, randomSeed + float(b) * 13.0, amp * 0.5);
            d = min(d, lt_seg(P, bp, q) * 1.6);
            bp = q;
        }
    }
    float flick = 0.75 + 0.25 * cc_noise(vec2(aurea.time.x * 30.0, randomSeed));
    float core = smoothstep(coreWidth + 0.75, coreWidth * 0.25, d);
    float glow = exp(-d / max(glowWidth, 0.5));
    vec3 col = (coreColor.rgb * core * 1.5 + glowColor.rgb * glow) * (intensity / 100.0) * flick;
    vec4 g = vec4(col, clamp(max(core, glow * 0.8) * flick, 0.0, 1.0));
    vec4 base = cc_tex(uv);
    return cx_apply(base, g, 0.0, lightningOnly > 0.5);
}
"""

LASER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 S = cc_px(startPoint);
    vec2 Ep = cc_px(endPoint);
    float t0 = clamp(beamPosition / 100.0, 0.0, 1.0);
    float t1 = clamp(t0 + beamLength / 100.0, 0.0, 1.0);
    vec2 a = mix(S, Ep, t0);
    vec2 b = mix(S, Ep, t1);
    vec2 pa = P - a; vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
    float d = length(pa - ba * h);
    float flick = 1.0 - flicker / 100.0 * 0.5 * cc_noise(vec2(aurea.time.x * 40.0, 1.3));
    float core = smoothstep(coreWidth + 0.75, coreWidth * 0.3, d);
    float glow = exp(-pow(d / max(glowWidth, 0.5), 1.4));
    vec3 col = (coreColor.rgb * core * 1.3 + glowColor.rgb * glow) * (intensity / 100.0) * flick;
    vec4 g = vec4(col, clamp(max(core, glow), 0.0, 1.0) * flick);
    return cx_apply(cc_tex(uv), g, 0.0, beamOnly > 0.5);
}
"""

RAYS_ACCUM = r"""
vec4 aurea_main(vec2 uv) {
    vec2 Cp = cc_px(center);
    vec2 P = cc_px(uv);
    vec2 d = P - Cp;
    float len = clamp(rayLength / 100.0, 0.0, 1.0);
    vec4 acc = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 48; ++i) {
        float t = float(i) / 47.0;
        float w = exp(-2.5 * t);
        acc += texture(rs, cc_uv(Cp + d * (1.0 - len * t))) * w;
        wsum += w;
    }
    return acc / wsum;
}
"""
RAYS_SMOOTH = r"""
vec4 aurea_main(vec2 uv) {
    vec2 Cp = cc_px(center);
    vec2 d = cc_px(uv) - Cp;
    float len = clamp(rayLength / 100.0, 0.0, 1.0) / 47.0;
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 8; ++i) acc += texture(rr, cc_uv(Cp + d * (1.0 - len * float(i) / 8.0)));
    return acc / 8.0;
}
"""
RAYS_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec4 r = texture(rr2, uv) * (rayIntensity / 100.0) * 3.0;
    if (colorFromSource < 0.5) r.rgb = rayColor.rgb * aurea_luma(r.rgb) * 1.5;
    r.a = clamp(max(r.a * 0.5, aurea_luma(r.rgb)), 0.0, 1.0);
    return cx_apply(base, r, blendMode, raysOnly > 0.5);
}
"""

RAYS_SOURCES = {
    "streaky": r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(0.75))));
    float m = cx_bright(c, threshold / 100.0, 0.2);
    vec2 d = cc_px(uv) - cc_px(center);
    float ang = atan(d.y, d.x) / (2.0 * AUREA_PI);
    float n = cc_noise(vec2(ang * streakFrequency * 4.0, aurea.time.x * 0.2));
    n = mix(1.0, smoothstep(0.3, 0.8, n), streakContrast / 100.0);
    return vec4(c.rgb * m * n, m * n);
}
""",
    "puffy": r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(0.75))));
    float m = cx_bright(c, threshold / 100.0, 0.3);
    vec2 d = cc_px(uv) - cc_px(center);
    float ang = atan(d.y, d.x) / (2.0 * AUREA_PI);
    float n = cc_fbm(vec2(ang * 6.0 * puffiness / 50.0, length(d) / (aurea.layer.y * 0.25) - aurea.time.x * 0.15));
    n = 0.35 + 0.65 * smoothstep(0.25, 0.75, n);
    return vec4(c.rgb * m * n, m * n);
}
""",
    "ring": r"""
vec4 aurea_main(vec2 uv) {
    vec2 d = cc_px(uv) - cc_px(center);
    float r = length(d);
    float m = exp(-pow((r - ringRadius) / max(ringWidth, 0.5), 2.0));
    float ang = atan(d.y, d.x);
    m *= 0.6 + 0.4 * cc_noise(vec2(ang * 8.0, aurea.time.x * 0.3));
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 col = colorFromSource > 0.5 && c.a > 0.01 ? c.rgb : vec3(1.0);
    return vec4(col * m, m);
}
""",
    "corona": r"""
vec4 aurea_main(vec2 uv) {
    vec2 o = cc_uv(vec2(max(edgeWidth, 0.5)));
    float ax = cc_tex(uv + vec2(o.x, 0.0)).a - cc_tex(uv - vec2(o.x, 0.0)).a;
    float ay = cc_tex(uv + vec2(0.0, o.y)).a - cc_tex(uv - vec2(0.0, o.y)).a;
    float e = clamp(length(vec2(ax, ay)) * 1.5, 0.0, 1.0);
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, o));
    vec3 col = c.a > 0.01 ? c.rgb : vec3(1.0);
    return vec4(col * e, e);
}
""",
}


def rays_effect(kind, orig, name, desc, extra):
    params = [PT("center", "Center", (0.5, 0.4)), F("rayLength", "Ray Length", 50, 0, 100),
              F("rayIntensity", "Ray Intensity", 80, 0, 600), F("threshold", "Threshold", 68, 0, 100),
              C("rayColor", "Ray Color", "#FFE6B8"), B("colorFromSource", "Color From Source", True),
              E("blendMode", "Blend Mode", BLEND4), B("raysOnly", "Rays Only", False)] + extra
    passes = [{"body": RAYS_SOURCES[kind], "target": "rs", "scale": 0.5, "libs": ["cx"]},
              {"body": RAYS_ACCUM, "target": "rr", "scale": 0.5, "inputs": {"rs": "rs"}, "libs": ["cx"]},
              {"body": RAYS_SMOOTH, "target": "rr2", "scale": 0.5, "inputs": {"rr": "rr"}, "libs": ["cx"]},
              {"body": RAYS_COMBINE, "inputs": {"rr2": "rr2"}, "libs": ["cx"]}]
    return dict(slug="rays-" + kind, name=name, orig=orig, cat="Lights", margin=200, desc=desc,
                params=params, passes=passes)


EFFECTS = [
    dict(slug="glow", name="CX Glow", orig="BCC Glow", cat="Lights", margin=300,
         desc="Two-scale gaussian glow from luminance or a channel, with threshold, aspect, colourise and blend modes.",
         params=[E("glowSource", "Glow Source", ["Luminance", "Red", "Green", "Blue", "Alpha"]),
                 F("threshold", "Threshold", 65, 0, 100), F("softness", "Threshold Softness", 25, 0, 100),
                 F("glowRadius", "Glow Radius", 30, 0, 500), F("glowIntensity", "Glow Intensity", 80, 0, 1000),
                 F("falloff", "Wide Falloff", 40, 0, 100), F("aspect", "Aspect", 0, -100, 100),
                 F("saturation", "Glow Saturation", 100, 0, 200), C("glowColor", "Glow Color", "#FFD9A0"),
                 F("colorize", "Colorize", 0, 0, 100), E("blendMode", "Blend Mode", BLEND4),
                 B("glowOnly", "Glow Only", False)],
         passes=glow_chain(GLOW_EXTRACT, GLOW_COMBINE, GLOW_SIG, GLOW_SIGY)),
    dict(slug="glow-alpha-edge", name="CX Glow Alpha Edge", orig="BCC Glow Alpha Edge", cat="Lights", margin=200,
         desc="Glows along the alpha edge of the layer, outside, inside or both.",
         params=[F("edgeWidth", "Edge Width", 8, 0, 200), E("edgeSide", "Edge", ["Outside", "Inside", "Both"]),
                 F("glowRadius", "Glow Radius", 20, 0, 300), F("glowIntensity", "Glow Intensity", 100, 0, 1000),
                 C("glowColor", "Glow Color", "#7FD4FF"), B("colorFromSource", "Color From Source", False),
                 E("blendMode", "Blend Mode", BLEND4), B("glowOnly", "Glow Only", False)],
         passes=[{"body": GAE_AH, "target": "ah", "scale": 0.5, "libs": ["cx"]},
                 {"body": GAE_AV, "target": "av", "scale": 0.5, "inputs": {"ah": "ah"}, "libs": ["cx"]},
                 {"body": GAE_EDGE, "target": "br", "scale": 0.25, "inputs": {"av": "av"}, "libs": ["cx"]}]
                + blur_hv("br", "max(glowRadius, 0.5) * 0.5", "max(glowRadius, 0.5) * 0.5", 0.25, "bh", "bv")
                + [{"body": GAE_COMBINE, "inputs": {"bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="glint", name="CX Glint", orig="BCC Glint", cat="Lights", margin=300,
         desc="Star-shaped glints on bright points with 4, 6 or 8 rays and optional rainbow dispersion.",
         params=[F("threshold", "Threshold", 75, 0, 100), F("softness", "Threshold Softness", 15, 0, 100),
                 F("rayLength", "Ray Length", 60, 1, 600), E("numberOfRays", "Number of Rays", ["4", "6", "8"]),
                 A("rotation", "Rotation", 45), F("glintIntensity", "Glint Intensity", 100, 0, 1000),
                 C("glintColor", "Glint Color", "#FFFFFF"), F("rainbow", "Rainbow", 30, 0, 100),
                 E("blendMode", "Blend Mode", BLEND4), B("glintOnly", "Glint Only", False)],
         passes=[{"body": GLINT_EXTRACT, "target": "br", "scale": 0.5, "libs": ["cx"]},
                 {"body": GLINT_STAR, "target": "st", "scale": 0.5, "inputs": {"br": "br"}, "libs": ["cx"]},
                 {"body": GLINT_COMBINE, "inputs": {"st": "st"}, "libs": ["cx"]}]),
    dict(slug="glare", name="CX Glare", orig="BCC Glare", cat="Lights", margin=400,
         desc="Lens glare: long anamorphic streaks plus a soft halo from the bright areas.",
         params=[F("threshold", "Threshold", 65, 0, 100), F("softness", "Threshold Softness", 25, 0, 100),
                 F("streakLength", "Streak Length", 250, 1, 2000), A("streakAngle", "Streak Angle", 0),
                 F("streakIntensity", "Streak Intensity", 60, 0, 1000), F("glowRadius", "Halo Radius", 40, 0, 500),
                 F("haloIntensity", "Halo Intensity", 60, 0, 1000), C("glareColor", "Glare Color", "#9CC8FF"),
                 E("blendMode", "Blend Mode", BLEND4), B("glareOnly", "Glare Only", False),
                 F("aspect", "Halo Aspect", 0, -100, 100)],
         passes=[{"body": GLARE_EXTRACT.replace("glowSource", "threshold"), "target": "br", "scale": 0.25, "libs": ["cx"]},
                 {"body": GLARE_STREAK1, "target": "st1", "scale": 0.25, "inputs": {"br": "br"}, "libs": ["cx"]},
                 {"body": GLARE_STREAK2, "target": "st2", "scale": 0.25, "inputs": {"st1": "st1"}, "libs": ["cx"]}]
                + blur_hv("br", GLOW_SIG, GLOW_SIGY, 0.125, "bh", "bv")
                + [{"body": GLARE_COMBINE, "inputs": {"st2": "st2", "bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="light-leaks", name="CX Light Leaks", orig="BCC Light Leaks", cat="Lights",
         desc="Animated organic film light leaks in three colours, placed toward a position.",
         params=[PT("leakPosition", "Leak Position", (0.15, 0.3)), F("leakSpread", "Spread", 60, 1, 400),
                 F("leakScale", "Scale", 100, 5, 500), A("leakAngle", "Angle", 20), F("speed", "Speed", 1, 0, 20),
                 F("leakIntensity", "Intensity", 100, 0, 400), C("color1", "Color 1", "#FF6A00"),
                 C("color2", "Color 2", "#FFC24A"), C("color3", "Color 3", "#FF2D6F"),
                 F("randomSeed", "Random Seed", 0, 0, 1000), E("blendMode", "Blend Mode", ["Add", "Screen", "Overlay", "Leaks Only"], 1)],
         frag=LIGHT_LEAKS, libs=["cx"]),
    dict(slug="light-wrap", name="CX Light Wrap", orig="BCC Light Wrap", cat="Lights",
         desc="Wraps light from a background layer around the edges of the foreground.",
         params=[LI("background", "Background Layer"), F("wrapWidth", "Wrap Width", 20, 0, 300),
                 F("wrapIntensity", "Wrap Intensity", 100, 0, 300), C("wrapColor", "Wrap Color (no background)", "#FFF2D9"),
                 E("blendMode", "Blend Mode", ["Normal", "Screen", "Add", "Lighten"], 1), B("wrapOnly", "Wrap Only", False)],
         passes=[{"body": LW_PACK, "target": "pk", "scale": 0.5, "libs": ["cx"]}]
                + blur_hv("pk", "max(wrapWidth, 0.5) * 0.5", "max(wrapWidth, 0.5) * 0.5", 0.5, "bh", "bv")
                + [{"body": LW_COMBINE, "inputs": {"bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="lens-flare", name="CX Lens Flare", orig="BCC Lens Flare", cat="Lights",
         desc="Procedural lens flare with core, halo, streaks, ghosts and rainbow ring (classic, anamorphic, star, hex).",
         notes="Procedural elements only; Continuum's photographic flare library is not reproduced.",
         params=[PT("lightPosition", "Light Position", (0.25, 0.25)), F("brightness", "Brightness", 100, 0, 400),
                 F("flareScale", "Scale", 100, 10, 500),
                 E("flareType", "Flare Type", ["Classic", "Anamorphic", "Star", "Hex Ghosts"]),
                 C("tint", "Tint", "#FFFFFF"), F("ghostIntensity", "Ghost Intensity", 100, 0, 400),
                 F("streakIntensity", "Streak Intensity", 100, 0, 400), F("haloIntensity", "Halo Intensity", 100, 0, 400),
                 A("rotation", "Rotation", 0), E("blendMode", "Blend Mode", ["Add", "Screen", "Flare Only"])],
         frag=LENS_FLARE, libs=["cx"]),
    dict(slug="lightning", name="CX Lightning", orig="BCC Lightning", cat="Lights",
         desc="Animated branching lightning bolt between two points with core and glow.",
         params=[PT("startPoint", "Start Point", (0.2, 0.1)), PT("endPoint", "End Point", (0.75, 0.9)),
                 F("wiggle", "Wiggle", 40, 0, 100), F("branching", "Branching", 66, 0, 100),
                 F("coreWidth", "Core Width", 1.5, 0, 20), F("glowWidth", "Glow Width", 8, 0.5, 100),
                 C("coreColor", "Core Color", "#FFFFFF"), C("glowColor", "Glow Color", "#6FA8FF"),
                 F("intensity", "Intensity", 100, 0, 400), F("speed", "Speed", 1, 0, 10),
                 F("randomSeed", "Random Seed", 0, 0, 1000), B("lightningOnly", "Lightning Only", False)],
         frag=LIGHTNING, libs=["cx"]),
    dict(slug="laser-beam", name="CX Laser Beam", orig="BCC Laser Beam", cat="Lights",
         desc="Glowing laser beam along a path; animate Position and Length to fire it.",
         params=[PT("startPoint", "Start Point", (0.1, 0.5)), PT("endPoint", "End Point", (0.9, 0.5)),
                 F("beamPosition", "Position (%)", 10, 0, 100), F("beamLength", "Length (%)", 60, 0, 100),
                 F("coreWidth", "Core Width", 2, 0, 50), F("glowWidth", "Glow Width", 12, 0.5, 200),
                 C("coreColor", "Core Color", "#FFFFFF"), C("glowColor", "Glow Color", "#FF2A2A"),
                 F("intensity", "Intensity", 100, 0, 400), F("flicker", "Flicker", 20, 0, 100),
                 B("beamOnly", "Beam Only", False)],
         frag=LASER, libs=["cx"]),
    rays_effect("streaky", "BCC Rays Streaky", "CX Rays Streaky",
                "Volumetric rays from the bright areas, broken into sharp streaks.",
                [F("streakFrequency", "Streak Frequency", 30, 1, 100), F("streakContrast", "Streak Contrast", 70, 0, 100)]),
    rays_effect("puffy", "BCC Rays Puffy", "CX Rays Puffy",
                "Soft, billowing volumetric rays from the bright areas.",
                [F("puffiness", "Puffiness", 50, 1, 200)]),
    rays_effect("ring", "BCC Rays Ring", "CX Rays Ring",
                "Rays cast outward from a glowing ring around the center.",
                [F("ringRadius", "Ring Radius", 60, 0, 2000), F("ringWidth", "Ring Width", 6, 0.5, 200)]),
    rays_effect("corona", "BCC Rays Corona", "CX Rays Corona",
                "Rays streaming out from the alpha edge of the layer, like a solar corona.",
                [F("edgeWidth", "Edge Width", 3, 0.5, 50)]),
]
