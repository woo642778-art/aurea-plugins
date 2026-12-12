"""SX Render / Transitions: counterparts of Sapphire render generators and transitions."""
from lib import F, I, A, PT, C, B, E, LI
from cx_trans import PRE, BORDER, BD_AH, BD_AV, BD_BH, BD_BV, BD_FINAL

RCOMB = r"""
vec4 rx_comb(vec4 q_gen, vec2 q_uv) {
    vec4 base = cc_tex(q_uv);
    int m = cc_i(combine);
    vec4 g = q_gen * mixAmount;
    if (m == 0) return mix(base, q_gen, mixAmount);
    if (m == 1) return cc_over(g, base);
    if (m == 2) return vec4(base.rgb + g.rgb * base.a, base.a);
    if (m == 3) return vec4(base.rgb + g.rgb * base.a - base.rgb * clamp(g.rgb, 0.0, 1.0), base.a);
    vec4 s = aurea_unpremultiply(base);
    return vec4(mix(s.rgb, s.rgb * q_gen.rgb, mixAmount) * s.a, s.a);
}
"""
COMB_PARAMS = [E("combine", "Combine", ["Replace", "Over", "Add", "Screen", "Multiply"]), F("mixAmount", "Mix", 1, 0, 1)]

CLOUDS = RCOMB + r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / max(frequency, 1.0);
    vec2 drift = vec2(cos(driftAngle), sin(driftAngle)) * aurea.time.x * driftSpeed;
    vec2 p = lp + drift + randomSeed * 7.0;
    float v = 0.0, amp = 0.5, tot = 0.0;
    for (int o = 0; o < 8; ++o) {
        if (float(o) >= octaves) break;
        v += amp * cc_noise(p + float(o) * 13.7 + aurea.time.x * evolve * float(o + 1) * 0.1);
        tot += amp; p *= 2.03; amp *= roughness;
    }
    v /= max(tot, 1e-4);
    v = clamp((v - 0.5) * contrast + 0.5 + brightness, 0.0, 1.0);
    vec3 col = mix(color0.rgb, color1.rgb, v);
    return rx_comb(vec4(col, 1.0), uv);
}
"""

GRADIENT = RCOMB + r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv), S = cc_px(startPoint), Ep = cc_px(endPoint);
    float t;
    int sh = cc_i(shape);
    if (sh == 0) { vec2 d = Ep - S; t = dot(P - S, d) / max(dot(d, d), 1e-4); }
    else if (sh == 1) t = length(P - S) / max(length(Ep - S), 1e-4);
    else if (sh == 2) { vec2 d = P - S; vec2 r = Ep - S; t = fract((atan(d.y, d.x) - atan(r.y, r.x)) / (2.0 * AUREA_PI)); }
    else { vec2 d = abs(P - S); vec2 r = abs(Ep - S); t = max(d.x / max(r.x, 1.0), d.y / max(r.y, 1.0)); }
    if (cc_i(repeatMode) == 1) t = fract(t * repeats);
    else if (cc_i(repeatMode) == 2) t = 1.0 - abs(2.0 * fract(t * repeats * 0.5) - 1.0);
    t = clamp(t, 0.0, 1.0);
    t = pow(t, exp(-bias));
    vec3 col = t < midPoint ? mix(color0.rgb, colorMid.rgb, t / max(midPoint, 1e-4))
                            : mix(colorMid.rgb, color1.rgb, (t - midPoint) / max(1.0 - midPoint, 1e-4));
    float dither = (cc_h12(P) - 0.5) / 255.0;
    return rx_comb(vec4(col + dither, 1.0), uv);
}
"""

GRID = RCOMB + r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_rot(cc_px(uv) - cc_px(center), -rotate);
    vec2 cell = vec2(max(cellWidth, 2.0), max(cellWidth * cellAspect, 2.0));
    vec2 f = abs(fract(P / cell + 0.5) - 0.5) * cell;
    float lw = lineWidth * 0.5;
    float lx = 1.0 - smoothstep(lw - 0.5, lw + 0.5 + lineSoft, f.x);
    float ly = 1.0 - smoothstep(lw - 0.5, lw + 0.5 + lineSoft, f.y);
    float l = max(lx * showVertical, ly * showHorizontal);
    float glow = max(exp(-f.x / max(glowWidth, 0.5)) * showVertical, exp(-f.y / max(glowWidth, 0.5)) * showHorizontal) * glowAmount;
    vec3 col = lineColor.rgb * (l + glow);
    vec4 g = vec4(col, clamp(max(l, glow), 0.0, 1.0));
    if (cc_i(combine) == 0) g = vec4(mix(bgColor.rgb, lineColor.rgb, clamp(l + glow, 0.0, 1.0)), 1.0);
    return rx_comb(g, uv);
}
"""

CAUSTICS = RCOMB + r"""
float ca_layer(vec2 q_p, float q_t) {
    vec2 cell = floor(q_p); vec2 f = fract(q_p);
    float d1 = 9.0, d2 = 9.0;
    for (int y = -1; y <= 1; ++y) for (int x = -1; x <= 1; ++x) {
        vec2 g = vec2(float(x), float(y));
        vec2 h = cc_h22(cell + g);
        vec2 pt = g + 0.5 + 0.45 * sin(q_t + 6.2831853 * h);
        float d = length(pt - f);
        if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d;
    }
    float e = d2 - d1;
    return pow(1.0 - smoothstep(0.0, 0.35 / (1.0 + sharpness), e), 2.0 + sharpness * 2.0);
}
vec4 aurea_main(vec2 uv) {
    vec2 p = aurea_layer_uv(uv) * aurea.layer.xy / max(scale, 1.0) + randomSeed;
    float t = aurea.time.x * speed;
    vec2 w = (vec2(cc_fbm(p * 0.7 + t * 0.2), cc_fbm(p * 0.7 + 4.3 - t * 0.2)) - 0.5) * 0.9;
    float v = ca_layer(p + w, t * 1.3) * 0.65 + ca_layer(p * 1.9 - w * 1.4 + 7.1, -t * 1.7) * 0.45;
    v *= brightness;
    vec3 col = mix(waterColor.rgb, lightColor.rgb, clamp(v, 0.0, 1.0)) + lightColor.rgb * max(v - 1.0, 0.0);
    return rx_comb(vec4(col, 1.0), uv);
}
"""

PLASMA = RCOMB + r"""
vec4 aurea_main(vec2 uv) {
    vec2 p = (aurea_layer_uv(uv) - 0.5) * aurea.layer.xy / max(scale, 1.0);
    float t = aurea.time.x * speed + randomSeed;
    float v = sin(p.x + t) + sin(p.y * 0.8 + t * 1.3) + sin((p.x + p.y) * 0.6 + t * 0.7)
            + sin(length(p + vec2(sin(t * 0.3), cos(t * 0.4)) * 3.0) * 1.2 - t);
    v = v * 0.25 * complexity;
    vec3 col = 0.5 + 0.5 * cos(6.2831853 * (v + colorShift + vec3(0.0, 0.33, 0.67)));
    col = mix(vec3(dot(col, vec3(0.333))), col, saturation);
    return rx_comb(vec4(cc_to_lin(col), 1.0), uv);
}
"""

SPOTS = RCOMB + r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / max(spotSpacing, 2.0);
    float t = aurea.time.x * speed;
    vec2 cell = floor(lp); vec2 f = fract(lp);
    float best = 1e9; vec3 bh = vec3(0.0);
    for (int y = -1; y <= 1; ++y) for (int x = -1; x <= 1; ++x) {
        vec2 g = vec2(float(x), float(y));
        vec3 h = cc_h32(cell + g + randomSeed);
        vec2 p = g + 0.5 + (h.xy - 0.5) * randomness + 0.15 * sin(6.2831853 * h.yx + t);
        float r = length(p - f) / (spotSize * (1.0 - sizeVariance * h.z));
        if (r < best) { best = r; bh = h; }
    }
    float m = 1.0 - smoothstep(1.0 - edgeSoft, 1.0, best);
    vec3 col = mix(spotColor.rgb, cc_hsv2rgb(vec3(bh.z, 0.6, 1.0)), randomColor);
    vec4 g = vec4(col * m, m);
    if (cc_i(combine) == 0) g = vec4(mix(bgColor.rgb, col, m), 1.0);
    return rx_comb(g, uv);
}
"""

# ---------------- transitions ----------------
DG_MIX = PRE + r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = mix(tr_a(uv), tr_b(uv), cx_ease(tr_p()));
    vec4 s = aurea_unpremultiply(c);
    float m = cx_bright(s, threshold, 0.3);
    return vec4(s.rgb * m, m);
}
"""
DG_H = PRE + "vec4 aurea_main(vec2 uv) { return cx_gauss(gm, uv, cc_uv(vec2(max(glowWidth, 0.5) * 0.5, 0.0))); }"
DG_V = PRE + "vec4 aurea_main(vec2 uv) { return cx_gauss(gh, uv, cc_uv(vec2(0.0, max(glowWidth, 0.5) * 0.5))); }"
DG_FINAL = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec4 c = mix(tr_a(uv), tr_b(uv), cx_ease(p));
    float peak = pow(sin(p * AUREA_PI), 1.5);
    vec3 g = texture(gv, uv).rgb * glowColor.rgb * glowBrightness * 3.0 * peak;
    return vec4(c.rgb + g, clamp(max(c.a, aurea_luma(g)), 0.0, 1.0));
}
"""

DDIST = PRE + r"""
float dd_h(vec2 q_uv) {
    vec2 lp = aurea_layer_uv(q_uv) * aurea.layer.xy / max(noiseScale, 1.0);
    return cc_fbm(lp + randomSeed);
}
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 o = cc_uv(vec2(2.0));
    vec2 g = vec2(dd_h(uv + vec2(o.x, 0.0)) - dd_h(uv - vec2(o.x, 0.0)), dd_h(uv + vec2(0.0, o.y)) - dd_h(uv - vec2(0.0, o.y)));
    float k = sin(p * AUREA_PI) * amount * 20.0;
    vec4 a = tr_a(uv + cc_uv(g * k));
    vec4 b = tr_b(uv - cc_uv(g * k));
    float local = clamp((p - dd_h(uv) * spread) / max(1.0 - spread, 0.001), 0.0, 1.0);
    return mix(a, b, cx_ease(mix(p, local, spread > 0.0 ? 1.0 : 0.0)));
}
"""

SPECKLE = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy;
    float n = cc_noise(lp / max(speckleSize, 0.5) + randomSeed) * 0.65 + cc_h12(floor(lp / max(speckleSize * 0.5, 0.5)) + randomSeed) * 0.35;
    float thr = p * (1.0 + edgeWidth) - edgeWidth * 0.5;
    float m = smoothstep(n - 0.02, n + 0.02, thr);
    float edge = smoothstep(n - edgeWidth, n, thr) * (1.0 - m);
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    vec3 ec = edgeColor.rgb * edge * edgeBrightness;
    return vec4(c.rgb + ec, clamp(max(c.a, edge * edgeBrightness), 0.0, 1.0));
}
"""

BLOBS = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / max(blobSize, 1.0);
    float t = aurea.time.x * speed;
    float n = cc_fbm(lp + randomSeed + vec2(t * 0.3, -t * 0.2)) * 0.8 + cc_noise(lp * 3.0 + t) * 0.2;
    float thr = mix(-0.05, 1.05, p);
    float sw = softness * 0.5 + 0.002;
    float m = smoothstep(n - sw, n + sw, thr);
    float rim = (1.0 - smoothstep(0.0, edgeWidth + 0.001, abs(thr - n))) * step(0.001, p) * step(p, 0.999);
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    vec3 ec = edgeColor.rgb * rim * edgeBrightness;
    return vec4(c.rgb + ec, clamp(max(c.a, rim * edgeBrightness * 0.8), 0.0, 1.0));
}
"""

BANDS = PRE + BORDER + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv);
    vec2 P = (lp - 0.5) * aurea.layer.xy;
    vec2 d = cc_dir(wipeAngle);
    vec2 n = vec2(-d.y, d.x);
    float across = dot(P, n);
    float along = dot(P, d);
    float ext = 0.5 * (abs(d.x) * aurea.layer.x + abs(d.y) * aurea.layer.y);
    float bw = max(bandWidth, 2.0);
    float id = floor(across / bw);
    float delay = cc_i(order) == 0 ? fract(id * 0.618) : (cc_i(order) == 1 ? fract(id / 12.0) : mod(id, 2.0) * 0.5);
    delay *= stagger;
    float lp2 = clamp((p - delay) / max(1.0 - stagger, 0.05), 0.0, 1.0);
    float dir = (cc_i(order) == 2 && mod(id, 2.0) > 0.5) ? -1.0 : 1.0;
    float pos = mix(-ext - feather, ext + feather, lp2);
    float s = along * dir;
    float m = 1.0 - smoothstep(pos - feather * 0.5 - 0.5, pos + feather * 0.5 + 0.5, s);
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    float edge = borderWidth > 0.0 ? 1.0 - smoothstep(borderWidth * 0.5, borderWidth * 0.5 + 1.0, abs(s - pos)) : 0.0;
    return tr_border(c, edge * step(0.001, lp2) * step(lp2, 0.999));
}
"""

CHECKER = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 lp = aurea_layer_uv(uv);
    vec2 P = lp * aurea.layer.xy;
    vec2 cs = vec2(max(cellSize, 2.0));
    vec2 id = floor(P / cs);
    vec2 f = fract(P / cs);
    float parity = mod(id.x + id.y, 2.0);
    float delay;
    int ord = cc_i(order);
    if (ord == 0) delay = parity * 0.5;
    else if (ord == 1) delay = cc_h12(id + randomSeed);
    else delay = clamp(length(id * cs + cs * 0.5 - aurea.layer.xy * 0.5) / (length(aurea.layer.xy) * 0.5), 0.0, 1.0);
    delay *= stagger;
    float lpc = clamp((p - delay) / max(1.0 - stagger, 0.05), 0.0, 1.0);
    float m;
    if (cc_i(cellStyle) == 0) m = step(f.x, lpc);
    else if (cc_i(cellStyle) == 1) m = step(max(abs(f.x - 0.5), abs(f.y - 0.5)) * 2.0, lpc);
    else m = smoothstep(0.0, 1.0, lpc);
    return mix(tr_a(uv), tr_b(uv), m);
}
"""

PIXELATE = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    float k = sin(p * AUREA_PI);
    float bs = max(1.0, maxBlock * pow(k, curve));
    vec2 P = cc_px(uv);
    vec2 q = (floor(P / bs) + 0.5) * bs;
    vec2 qu = bs > 1.5 ? cc_uv(q) : uv;
    float m = smoothstep(0.5 - mixWidth * 0.5, 0.5 + mixWidth * 0.5 + 1e-4, p);
    return mix(tr_a(qu), tr_b(qu), m);
}
"""

STRIPES = PRE + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 P = cc_rot(cc_px(uv) - cc_px(aurea_uv_from_layer(vec2(0.5))), -stripeAngle);
    float sw = max(stripeWidth, 2.0);
    float f = fract(P.x / sw);
    float id = floor(P.x / sw);
    float delay = cc_h11(id * 1.37 + randomSeed) * randomDelay;
    float lp2 = clamp((p - delay) / max(1.0 - randomDelay, 0.05), 0.0, 1.0);
    float half_ = lp2 * 0.5;
    float d = abs(f - 0.5);
    float soft = softness / sw + 1e-4;
    float m = cc_i(stripeMode) == 0 ? 1.0 - smoothstep(half_ - soft, half_ + soft, d)
                                    : 1.0 - smoothstep(lp2 - soft, lp2 + soft, f);
    if (lp2 >= 0.999) m = 1.0;
    return mix(tr_a(uv), tr_b(uv), m);
}
"""

CIRCLE = PRE + BORDER + r"""
vec4 aurea_main(vec2 uv) {
    float p = tr_p();
    vec2 P = cc_px(uv) - cc_px(center);
    P.x /= max(aspect, 0.05);
    vec2 L0 = cc_px(aurea_uv_from_layer(vec2(0.0))) - cc_px(center);
    vec2 L1 = cc_px(aurea_uv_from_layer(vec2(1.0))) - cc_px(center);
    float far = 0.0;
    far = max(far, length(vec2(L0.x / max(aspect, 0.05), L0.y)));
    far = max(far, length(vec2(L1.x / max(aspect, 0.05), L0.y)));
    far = max(far, length(vec2(L0.x / max(aspect, 0.05), L1.y)));
    far = max(far, length(vec2(L1.x / max(aspect, 0.05), L1.y)));
    float r = cx_ease(p) * (far + feather + borderWidth);
    if (invertWipe > 0.5) r = (1.0 - cx_ease(p)) * (far + feather + borderWidth);
    float d = length(P) - r;
    float inside = 1.0 - smoothstep(-feather * 0.5 - 0.5, feather * 0.5 + 0.5, d);
    float m = invertWipe > 0.5 ? 1.0 - inside : inside;
    vec4 c = mix(tr_a(uv), tr_b(uv), m);
    float edge = borderWidth > 0.0 ? 1.0 - smoothstep(borderWidth * 0.5, borderWidth * 0.5 + 1.0, abs(d)) : 0.0;
    return tr_border(c, edge * step(0.001, p) * step(p, 0.999));
}
"""


def tparams(extra, border=False):
    p = [F("completion", "Transition Percent", 0, 0, 100), LI("destination", "Destination Layer")] + extra
    if border:
        p += [F("borderWidth", "Border Width (px)", 0, 0, 200), C("borderColor", "Border Color", "#FFFFFF")]
    return p


EFFECTS = [
    dict(slug="clouds", name="SX Clouds", orig="S_Clouds", cat="Render",
         desc="Fractal cloud generator with octaves, roughness, drift, evolution and two-colour mapping.",
         params=[F("frequency", "Frequency (px)", 200, 4, 4000), F("octaves", "Octaves", 6, 1, 8),
                 F("roughness", "Roughness", 0.5, 0.1, 0.9), F("contrast", "Contrast", 1.3, 0, 10),
                 F("brightness", "Brightness", 0, -1, 1), C("color0", "Color 1", "#1A2A4A"), C("color1", "Color 2", "#F2F6FF"),
                 A("driftAngle", "Drift Angle", 0), F("driftSpeed", "Drift Speed", 0.2, 0, 20),
                 F("evolve", "Evolve", 0.5, 0, 10), F("randomSeed", "Seed", 0, 0, 1000)] + COMB_PARAMS,
         frag=CLOUDS, libs=["cx"]),
    dict(slug="gradient", name="SX Gradient", orig="S_Gradient", cat="Render",
         desc="Linear, radial, angular or box gradient with three colours, midpoint, bias, repeat/mirror and dithering.",
         params=[E("shape", "Shape", ["Linear", "Radial", "Angular", "Box"]), PT("startPoint", "Start", (0.2, 0.5)),
                 PT("endPoint", "End", (0.8, 0.5)), C("color0", "Color 1", "#10203A"), C("colorMid", "Color Mid", "#C04870"),
                 C("color1", "Color 2", "#FFD58A"), F("midPoint", "Mid Point", 0.5, 0.01, 0.99), F("bias", "Bias", 0, -3, 3),
                 E("repeatMode", "Repeat", ["None", "Repeat", "Mirror"]), F("repeats", "Repeats", 2, 1, 50)] + COMB_PARAMS,
         frag=GRADIENT, libs=["cx"]),
    dict(slug="grid", name="SX Grid", orig="S_Grid", cat="Render",
         desc="Anti-aliased line grid with cell size, aspect, rotation, line width, softness and glow.",
         params=[F("cellWidth", "Cell Width (px)", 60, 2, 2000), F("cellAspect", "Cell Aspect", 1, 0.05, 20),
                 PT("center", "Center", (0.5, 0.5)), A("rotate", "Rotate", 0), F("lineWidth", "Line Width", 2, 0, 100),
                 F("lineSoft", "Line Softness", 0.5, 0, 50), F("glowWidth", "Glow Width", 6, 0.5, 200),
                 F("glowAmount", "Glow", 0.3, 0, 4), C("lineColor", "Line Color", "#7FE0FF"), C("bgColor", "Background", "#05080F"),
                 F("showVertical", "Vertical Lines", 1, 0, 1), F("showHorizontal", "Horizontal Lines", 1, 0, 1)]
                + [E("combine", "Combine", ["Replace", "Over", "Add", "Screen", "Multiply"], 2), F("mixAmount", "Mix", 1, 0, 1)],
         frag=GRID, libs=["cx"]),
    dict(slug="caustics", name="SX Caustics", orig="S_Caustics", cat="Render",
         desc="Animated underwater caustic light network with scale, sharpness and water/light colours.",
         params=[F("scale", "Scale (px)", 120, 4, 4000), F("speed", "Speed", 0.5, 0, 10), F("sharpness", "Sharpness", 1, 0, 4),
                 F("brightness", "Brightness", 1, 0, 10), C("waterColor", "Water Color", "#06365A"),
                 C("lightColor", "Light Color", "#BFF6FF"), F("randomSeed", "Seed", 0, 0, 1000)]
                + [E("combine", "Combine", ["Replace", "Over", "Add", "Screen", "Multiply"], 0), F("mixAmount", "Mix", 1, 0, 1)],
         frag=CAUSTICS, libs=["cx"]),
    dict(slug="texture-plasma", name="SX Texture Plasma", orig="S_TexturePlasma", cat="Render",
         desc="Animated colour plasma from interfering sine fields, with complexity, hue shift and saturation.",
         params=[F("scale", "Scale (px)", 60, 2, 2000), F("speed", "Speed", 1, 0, 20), F("complexity", "Complexity", 1, 0.1, 6),
                 F("colorShift", "Color Shift", 0, 0, 1), F("saturation", "Saturation", 1, 0, 2),
                 F("randomSeed", "Seed", 0, 0, 1000)] + COMB_PARAMS,
         frag=PLASMA, libs=["cx"]),
    dict(slug="texture-spots", name="SX Texture Spots", orig="S_TextureSpots", cat="Render",
         desc="Field of soft random spots: spacing, size, variance, randomness, colour and drift.",
         params=[F("spotSpacing", "Spacing (px)", 40, 2, 1000), F("spotSize", "Spot Size", 0.35, 0.02, 1),
                 F("sizeVariance", "Size Variance", 0.5, 0, 1), F("randomness", "Randomness", 0.8, 0, 1),
                 F("edgeSoft", "Edge Softness", 0.3, 0.01, 1), C("spotColor", "Spot Color", "#FFFFFF"),
                 F("randomColor", "Random Color", 0.6, 0, 1), C("bgColor", "Background", "#101018"),
                 F("speed", "Drift Speed", 0.5, 0, 10), F("randomSeed", "Seed", 0, 0, 1000)] + COMB_PARAMS,
         frag=SPOTS, libs=["cx"]),
    dict(slug="dissolve-glow", name="SX Dissolve Glow", orig="S_DissolveGlow", cat="Transitions", margin=200,
         desc="Crossfade with a bloom of the highlights that peaks mid-transition.",
         params=tparams([F("threshold", "Glow Threshold", 0.5, 0, 1), F("glowWidth", "Glow Width", 40, 0, 500),
                         F("glowBrightness", "Glow Brightness", 1.2, 0, 10), C("glowColor", "Glow Color", "#FFF0D8")]),
         passes=[{"body": DG_MIX, "target": "gm", "scale": 0.25, "libs": ["cx"]},
                 {"body": DG_H, "target": "gh", "scale": 0.25, "inputs": {"gm": "gm"}, "libs": ["cx"]},
                 {"body": DG_V, "target": "gv", "scale": 0.25, "inputs": {"gh": "gh"}, "libs": ["cx"]},
                 {"body": DG_FINAL, "inputs": {"gv": "gv"}, "libs": ["cx"]}]),
    dict(slug="dissolve-blur", name="SX Dissolve Blur", orig="S_DissolveBlur", cat="Transitions", margin=200,
         desc="A blurs out while B sharpens in, crossfaded mid-way.",
         params=tparams([F("maxBlur", "Max Blur", 40, 0, 400), F("dissolveWidth", "Dissolve Width", 60, 0, 100)]),
         passes=[{"body": BD_AH, "target": "ah", "scale": 0.5, "libs": ["cx"]},
                 {"body": BD_AV, "target": "av", "scale": 0.5, "inputs": {"ah": "ah"}, "libs": ["cx"]},
                 {"body": BD_BH, "target": "bh", "scale": 0.5, "libs": ["cx"]},
                 {"body": BD_BV, "target": "bv", "scale": 0.5, "inputs": {"bh": "bh"}, "libs": ["cx"]},
                 {"body": BD_FINAL, "inputs": {"av": "av", "bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="dissolve-distort", name="SX Dissolve Distort", orig="S_DissolveDistort", cat="Transitions", margin=80,
         desc="Both clips refract through fractal noise that peaks mid-way, with an optional noise-driven spread.",
         params=tparams([F("amount", "Distort Amount", 4, 0, 50), F("noiseScale", "Noise Scale (px)", 80, 2, 2000),
                         F("spread", "Spread", 0.4, 0, 0.95), F("randomSeed", "Seed", 0, 0, 1000)]),
         frag=DDIST, libs=["cx"]),
    dict(slug="dissolve-speckle", name="SX Dissolve Speckle", orig="S_DissolveSpeckle", cat="Transitions",
         desc="Speckled noise dissolve with a glowing coloured edge.",
         params=tparams([F("speckleSize", "Speckle Size (px)", 6, 0.5, 200), F("edgeWidth", "Edge Width", 0.08, 0, 0.5),
                         C("edgeColor", "Edge Color", "#FFB040"), F("edgeBrightness", "Edge Brightness", 1.5, 0, 10),
                         F("randomSeed", "Seed", 0, 0, 1000)]),
         frag=SPECKLE, libs=["cx"]),
    dict(slug="wipe-blobs", name="SX Wipe Blobs", orig="S_WipeBlobs", cat="Transitions",
         desc="Organic animated blobs grow to reveal B, with soft rim and glowing edge.",
         params=tparams([F("blobSize", "Blob Size (px)", 140, 4, 4000), F("softness", "Softness", 0.04, 0, 1),
                         F("edgeWidth", "Edge Width", 0.03, 0, 0.5), C("edgeColor", "Edge Color", "#80D0FF"),
                         F("edgeBrightness", "Edge Brightness", 1, 0, 10), F("speed", "Speed", 0.5, 0, 10),
                         F("randomSeed", "Seed", 0, 0, 1000)]),
         frag=BLOBS, libs=["cx"]),
    dict(slug="wipe-bands", name="SX Wipe Bands", orig="S_WipeBands", cat="Transitions",
         desc="Parallel bands wipe across in staggered, sequential or alternating order, with feather and border.",
         params=tparams([A("wipeAngle", "Angle", 90), F("bandWidth", "Band Width (px)", 40, 2, 2000),
                         E("order", "Order", ["Random", "Sequential", "Alternating"]), F("stagger", "Stagger", 0.5, 0, 0.95),
                         F("feather", "Feather (px)", 10, 0, 1000)], border=True),
         frag=BANDS, libs=["cx"]),
    dict(slug="wipe-checker", name="SX Wipe Checker", orig="S_WipeChecker", cat="Transitions",
         desc="Checkerboard cells flip to B in checker, random or radial order, with slide, grow or fade cells.",
         params=tparams([F("cellSize", "Cell Size (px)", 60, 2, 2000), E("order", "Order", ["Checker", "Random", "Radial"]),
                         E("cellStyle", "Cell Style", ["Slide", "Grow", "Fade"], 1), F("stagger", "Stagger", 0.5, 0, 0.95),
                         F("randomSeed", "Seed", 0, 0, 1000)]),
         frag=CHECKER, libs=["cx"]),
    dict(slug="wipe-pixelate", name="SX Wipe Pixelate", orig="S_WipePixelate", cat="Transitions",
         desc="Pixelates A up to large blocks, switches to B and resolves back to full detail.",
         params=tparams([F("maxBlock", "Max Block (px)", 48, 2, 1000), F("curve", "Curve", 1, 0.2, 5),
                         F("mixWidth", "Mix Width", 0.2, 0, 1)]),
         frag=PIXELATE, libs=["cx"]),
    dict(slug="wipe-stripes", name="SX Wipe Stripes", orig="S_WipeStripes", cat="Transitions",
         desc="Stripes at any angle open from their centers or sweep across, with random per-stripe delay.",
         params=tparams([A("stripeAngle", "Angle", 0), F("stripeWidth", "Stripe Width (px)", 40, 2, 2000),
                         E("stripeMode", "Mode", ["Open From Center", "Sweep"]), F("randomDelay", "Random Delay", 0.3, 0, 0.95),
                         F("softness", "Softness (px)", 1, 0, 200), F("randomSeed", "Seed", 0, 0, 1000)]),
         frag=STRIPES, libs=["cx"]),
    dict(slug="wipe-circle", name="SX Wipe Circle", orig="S_WipeCircle", cat="Transitions",
         desc="Circular iris wipe from a center with aspect, feather, border and invert.",
         params=tparams([PT("center", "Center", (0.5, 0.5)), F("aspect", "Aspect", 1, 0.05, 20),
                         F("feather", "Feather (px)", 10, 0, 1000), B("invertWipe", "Invert (close in)", False)], border=True),
         frag=CIRCLE, libs=["cx"]),
]
