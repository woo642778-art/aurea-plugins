"""CX Film Style / Art Looks: counterparts of Continuum film and art filters."""
from lib import F, I, A, PT, C, B, E, LI

FILM_DAMAGE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    float fr = floor(aurea.time.x * 24.0 * max(speed, 0.0)) + randomSeed * 17.0;
    vec2 j = (cc_h22(vec2(fr, 3.7)) - 0.5) * cc_uv(vec2(jitter));
    vec4 c = aurea_unpremultiply(cc_tex(uv + j));
    vec3 s = cc_to_srgb(c.rgb);
    float flick = 1.0 + (cc_h11(fr * 1.37) - 0.5) * flicker / 100.0 * 0.6;
    s *= flick;
    float l = dot(s, vec3(0.299, 0.587, 0.114));
    s = mix(s, vec3(l) * vec3(1.07, 0.98, 0.82), sepia / 100.0);
    float sc = 0.0;
    for (int k = 0; k < 6; ++k) {
        float fk = float(k);
        if (fk >= scratches / 100.0 * 6.0) break;
        float life = floor(fr / (4.0 + fk * 3.0));
        vec3 h = cc_h31(life * 13.1 + fk * 7.3);
        float x = h.x + (cc_noise(vec2(lp.y * 3.0, life + fk)) - 0.5) * 0.02;
        float w = cc_uv(vec2(0.6 + h.y * 1.5)).x;
        float line = smoothstep(w, 0.0, abs(lp.x - x)) * (0.4 + 0.6 * cc_noise(vec2(lp.y * 40.0, fk + life)));
        sc = max(sc, line * step(0.35, h.z));
    }
    float dust = 0.0;
    for (int k = 0; k < 10; ++k) {
        float fk = float(k);
        if (fk >= dirt / 100.0 * 10.0) break;
        vec3 h = cc_h31(fr * 3.17 + fk * 11.9);
        vec2 d = (lp - h.xy) * aurea.layer.xy;
        float r = 1.5 + h.z * 6.0;
        float blob = cc_noise(lp * aurea.layer.xy * 0.15 + fk * 9.0);
        dust = max(dust, smoothstep(r, r * 0.4, length(d) * (0.7 + 0.6 * blob)));
    }
    float hair = 0.0;
    if (cc_h11(floor(fr / 6.0) * 5.3) < hairs / 100.0) {
        vec3 h = cc_h31(floor(fr / 6.0) * 2.9);
        vec2 p = (lp - h.xy) * aurea.layer.xy / aurea.layer.y;
        float curve = p.y - 0.25 * sin(p.x * 9.0 + h.z * 6.0) * smoothstep(0.25, 0.0, abs(p.x));
        hair = smoothstep(0.003, 0.0, abs(curve)) * step(abs(p.x), 0.12);
    }
    s = mix(s, vec3(1.0), sc * 0.8);
    s = mix(s, vec3(0.05), max(dust, hair));
    vec2 vq = lp - 0.5;
    s *= mix(1.0, smoothstep(0.85, 0.2, length(vq * vec2(1.0, 0.8))), vignette / 100.0);
    float g = (cc_h12(lp * aurea.layer.xy + fr * 1.7) - 0.5) * grain / 100.0 * 0.25;
    s += g;
    return vec4(cc_to_lin(s) * c.a, c.a);
}
"""

FILM_GLOW_EXTRACT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(1.5))));
    float m = cx_bright(c, threshold / 100.0, 0.5);
    return vec4(c.rgb * m, m);
}
"""
FILM_GLOW_COMBINE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 base = aurea_unpremultiply(cc_tex(uv));
    vec3 g = mix(texture(bv, uv).rgb, texture(wv, uv).rgb, 0.5) * glowAmount / 100.0 * 1.6;
    g *= mix(vec3(1.0), glowTint.rgb * 1.4, 0.6);
    vec3 s = cc_to_srgb(base.rgb);
    vec3 gs = cc_to_srgb(g);
    vec3 o = 1.0 - (1.0 - s) * (1.0 - clamp(gs, 0.0, 1.0));
    float l = dot(o, vec3(0.299, 0.587, 0.114));
    o = mix(vec3(l), o, saturation / 100.0);
    o = (o - 0.5) * (1.0 + contrast / 100.0) + 0.5;
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * base.a, base.a);
}
"""

FILM_GRAIN = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 s = cc_to_srgb(c.rgb);
    float fr = floor(aurea.time.x * 24.0 * max(animationSpeed, 0.0));
    vec2 p = cc_px(uv) / max(grainSize, 0.2);
    vec3 n;
    for (int k = 0; k < 3; ++k) {
        float o = float(k) * 31.7 + fr * 7.13 + randomSeed;
        float a = cc_noise(p + o) + cc_noise(p * 2.03 - o) * 0.5 + cc_h12(floor(p) + o) * 0.5;
        n[k] = a / 2.0 - 0.5;
    }
    n = mix(vec3(n.g), n, colorGrain / 100.0);
    float l = dot(s, vec3(0.299, 0.587, 0.114));
    float resp = mix(1.0, 4.0 * l * (1.0 - l) + 0.15, midtoneBias / 100.0);
    vec3 amt = vec3(redAmount, greenAmount, blueAmount) / 100.0;
    s += n * amt * grainAmount / 100.0 * 0.5 * resp;
    return vec4(cc_to_lin(clamp(s, 0.0, 1.0)) * c.a, c.a);
}
"""

FILM_PROCESS = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 s = cc_to_srgb(c.rgb);
    s = s * exposure_mul();
    vec3 toe = vec3(toeLift / 100.0 * 0.15);
    vec3 x = clamp(s, 0.0, 4.0);
    vec3 sh = x * x * (3.0 - 2.0 * clamp(x, 0.0, 1.0));
    vec3 curve = mix(x, sh, filmContrast / 100.0);
    curve = toe + (1.0 - toe) * curve;
    curve = mix(curve, (1.0 - exp(-curve * 3.0)) / (1.0 - exp(-3.0)), shoulder / 100.0);
    float l = dot(curve, vec3(0.299, 0.587, 0.114));
    vec3 shadowTint = mix(vec3(1.0), shadowColor.rgb * 2.0, (1.0 - l) * tintAmount / 100.0);
    vec3 highTint = mix(vec3(1.0), highlightColor.rgb * 2.0, l * tintAmount / 100.0);
    curve *= shadowTint * highTint;
    l = dot(curve, vec3(0.299, 0.587, 0.114));
    curve = mix(vec3(l), curve, saturation / 100.0);
    return vec4(cc_to_lin(clamp(curve, 0.0, 1.0)) * c.a, c.a);
}
"""
FILM_PROCESS_PRE = "float exposure_mul() { return exp2(exposure); }\n"

BLEACH = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 s = cc_to_srgb(c.rgb);
    float l = dot(s, vec3(0.2126, 0.7152, 0.0722));
    vec3 lum = vec3(l);
    vec3 m = clamp(10.0 * (l - 0.45), 0.0, 1.0) * vec3(1.0);
    vec3 b1 = 2.0 * s * lum;
    vec3 b2 = 1.0 - 2.0 * (1.0 - s) * (1.0 - lum);
    vec3 o = mix(b1, b2, m);
    o = mix(s, o, amount / 100.0);
    o = mix(vec3(dot(o, vec3(0.2126, 0.7152, 0.0722))), o, 1.0 - desaturate / 100.0);
    o = (o - 0.5) * (1.0 + contrast / 100.0) + 0.5 + brightness / 200.0;
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * c.a, c.a);
}
"""

TWO_STRIP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 s = cc_to_srgb(c.rgb);
    float redRec = s.r;
    float cyanRec = (s.g + s.b) * 0.5;
    vec3 o = vec3(redRec, cyanRec, cyanRec);
    o = mix(o, vec3(redRec, cyanRec * 0.95 + redRec * 0.05, cyanRec * 0.8 + 0.06), warmth / 100.0);
    o = mix(s, o, amount / 100.0);
    o = (o - 0.5) * (1.0 + contrast / 100.0) + 0.5;
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * c.a, c.a);
}
"""

THREE_STRIP = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 s = cc_to_srgb(c.rgb);
    float r = s.r - (s.g + s.b) * 0.5;
    float g = s.g - (s.r + s.b) * 0.5;
    float b = s.b - (s.r + s.g) * 0.5;
    vec3 sep = s + vec3(r, g, b) * vec3(redBoost, greenBoost, blueBoost) / 100.0;
    float l = dot(s, vec3(0.299, 0.587, 0.114));
    sep = mix(vec3(l), sep, 1.0 + saturation / 100.0);
    vec3 o = mix(s, sep, amount / 100.0);
    o = (o - 0.5) * (1.0 + contrast / 100.0) + 0.5;
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * c.a, c.a);
}
"""

DAMAGED_TV = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    float t = aurea.time.x * max(speed, 0.0);
    float fr = floor(t * 30.0) + randomSeed;
    float roll = fract(t * rollSpeed / 10.0);
    float band = smoothstep(0.06, 0.0, abs(fract(lp.y - roll) - 0.5) - 0.44);
    float wob = (cc_noise(vec2(lp.y * 20.0, t * 4.0)) - 0.5) * 2.0 * wobble / 100.0 * 0.01;
    float tear = step(0.92, cc_h11(floor(lp.y * 40.0) + fr)) * (cc_h11(fr * 1.3) - 0.5) * tearing / 100.0 * 0.08;
    vec2 q = vec2(lp.x + wob + tear + band * 0.01, lp.y);
    vec2 ca = vec2(cc_uv(vec2(colorShift)).x, 0.0);
    float r = aurea_unpremultiply(cc_tex(aurea_uv_from_layer(q + ca))).r;
    vec4 cg = aurea_unpremultiply(cc_tex(aurea_uv_from_layer(q)));
    float b = aurea_unpremultiply(cc_tex(aurea_uv_from_layer(q - ca))).b;
    vec3 s = cc_to_srgb(vec3(r, cg.g, b));
    float lines = 0.5 + 0.5 * cos(lp.y * aurea.layer.y * AUREA_PI / max(lineSpacing, 1.0));
    s *= mix(1.0, lines, scanlines / 100.0);
    float sn = cc_h12(floor(lp * aurea.layer.xy / 1.5) + fr * 3.1);
    s = mix(s, vec3(sn), snow / 100.0 * 0.5);
    s += band * 0.08 * rollBrightness / 100.0;
    float l = dot(s, vec3(0.299, 0.587, 0.114));
    s = mix(vec3(l), s, saturation / 100.0);
    vec2 vq = lp - 0.5;
    s *= mix(1.0, 1.0 - dot(vq, vq) * 1.6, vignette / 100.0);
    float a = max(cg.a, 0.0);
    return vec4(cc_to_lin(clamp(s, 0.0, 1.0)) * a, a);
}
"""

VIGNETTE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec2 lp = aurea_layer_uv(uv);
    vec2 cen = aurea_layer_uv(center);
    float asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    vec2 d = cc_rot((lp - cen) * vec2(asp, 1.0), -rotation);
    d.x /= mix(asp, 1.0, clamp(roundness / 100.0, 0.0, 1.0));
    d /= vec2(max(aspectRatio, 0.05), 1.0);
    float r = length(d) / max(size / 100.0 * 0.75, 0.01);
    float m = smoothstep(1.0 - softness / 100.0, 1.0 + softness / 100.0 * 0.5, r);
    vec3 s = cc_to_srgb(c.rgb);
    int mode = cc_i(vignetteMode);
    vec3 tint = cc_to_srgb(vignetteColor.rgb);
    vec3 o;
    if (mode == 0) o = mix(s, s * tint, m * amount / 100.0);
    else if (mode == 1) o = mix(s, tint, m * amount / 100.0);
    else {
        float l = dot(s, vec3(0.299, 0.587, 0.114));
        o = mix(s, mix(vec3(l), s, 1.0 - amount / 100.0) * (1.0 - m * amount / 200.0), m);
    }
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * c.a, c.a);
}
"""

GRUNGE = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec2 lp = aurea_layer_uv(uv);
    vec2 p = lp * aurea.layer.xy / max(scale, 1.0) + randomSeed * 13.0 + floor(aurea.time.x * evolveSpeed) * 7.0;
    float stain = cc_fbm(p * 0.6);
    float spots = smoothstep(0.62, 0.8, cc_fbm(p * 1.7 + 4.0));
    float scr = smoothstep(0.97, 1.0, cc_noise(vec2(p.x * 0.4, p.y * 12.0)));
    float speck = step(1.0 - speckles / 100.0 * 0.04, cc_h12(floor(lp * aurea.layer.xy)));
    vec3 s = cc_to_srgb(c.rgb);
    vec3 dirt = cc_to_srgb(grungeColor.rgb);
    float m = clamp((stain - 0.35) * 1.6, 0.0, 1.0) * stains / 100.0 + spots * 0.6 * stains / 100.0;
    s = mix(s, s * dirt, clamp(m, 0.0, 1.0));
    s = mix(s, dirt * 0.4, scr * scratches / 100.0);
    s = mix(s, dirt * 0.3, speck);
    float edge = 1.0;
    if (edgeWear > 0.0) {
        vec2 e = min(lp, 1.0 - lp) * aurea.layer.xy;
        float ed = min(e.x, e.y) / max(aurea.layer.y * 0.08, 1.0);
        edge = smoothstep(0.0, 1.0, ed + (cc_fbm(p * 2.0) - 0.5) * 1.5 * edgeWear / 100.0);
        edge = mix(1.0, edge, edgeWear / 100.0);
    }
    float a = c.a * edge;
    return vec4(cc_to_lin(clamp(s, 0.0, 1.0)) * a, a);
}
"""

BILATERAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c0 = aurea_unpremultiply(texture(SRC, uv));
    vec3 s0 = cc_to_srgb(c0.rgb);
    vec3 acc = vec3(0.0);
    float aa = 0.0;
    float ws = 0.0;
    float r = max(smoothRadius, 0.5);
    for (int y = -3; y <= 3; ++y) for (int x = -3; x <= 3; ++x) {
        vec2 o = vec2(float(x), float(y)) / 3.0 * r;
        vec4 c = aurea_unpremultiply(texture(SRC, uv + cc_uv(o)));
        vec3 s = cc_to_srgb(c.rgb);
        vec3 d = s - s0;
        float w = exp(-dot(o, o) / (r * r)) * exp(-dot(d, d) * 40.0 / max(colorTolerance / 100.0, 0.01));
        acc += s * w * c.a; aa += c.a * w; ws += w;
    }
    vec3 s = acc / max(aa, 1e-4);
    float a = aa / max(ws, 1e-4);
    return vec4(cc_to_lin(s) * a, a);
}
"""
CARTOON_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(texture(sm2, uv));
    vec3 s = cc_to_srgb(c.rgb);
    vec3 hsv = cc_rgb2hsv(clamp(s, 0.0, 1.0));
    float lv = max(levels, 2.0);
    hsv.z = floor(hsv.z * lv + 0.5) / lv;
    hsv.y = clamp(hsv.y * (1.0 + saturationBoost / 100.0), 0.0, 1.0);
    vec3 q = cc_hsv2rgb(hsv);
    vec2 o = cc_uv(vec2(max(edgeWidth, 0.5)));
    float tl = aurea_luma(cc_tex(uv + vec2(-o.x, -o.y)).rgb), tc = aurea_luma(cc_tex(uv + vec2(0.0, -o.y)).rgb), tr = aurea_luma(cc_tex(uv + vec2(o.x, -o.y)).rgb);
    float ml = aurea_luma(cc_tex(uv + vec2(-o.x, 0.0)).rgb), mr = aurea_luma(cc_tex(uv + vec2(o.x, 0.0)).rgb);
    float bl = aurea_luma(cc_tex(uv + vec2(-o.x, o.y)).rgb), bc = aurea_luma(cc_tex(uv + vec2(0.0, o.y)).rgb), br = aurea_luma(cc_tex(uv + vec2(o.x, o.y)).rgb);
    float gx = tr + 2.0 * mr + br - tl - 2.0 * ml - bl;
    float gy = bl + 2.0 * bc + br - tl - 2.0 * tc - tr;
    float ax = cc_tex(uv + vec2(o.x, 0.0)).a - cc_tex(uv - vec2(o.x, 0.0)).a;
    float ay = cc_tex(uv + vec2(0.0, o.y)).a - cc_tex(uv - vec2(0.0, o.y)).a;
    float e = sqrt(gx * gx + gy * gy) + length(vec2(ax, ay)) * 2.0;
    float edge = smoothstep(edgeThreshold / 100.0, edgeThreshold / 100.0 + 0.15, e) * edgeStrength / 100.0;
    q = mix(q, cc_to_srgb(edgeColor.rgb), clamp(edge, 0.0, 1.0));
    float a = max(c.a, clamp(edge, 0.0, 1.0) * cc_tex(uv).a);
    return vec4(cc_to_lin(q) * a, a);
}
"""

HALFTONE = r"""
float ht_dot(vec2 q_p, float q_ang, float q_cell, float q_v, int q_shape) {
    vec2 r = cc_rot(q_p, q_ang) / q_cell;
    vec2 f = fract(r) - 0.5;
    float d;
    if (q_shape == 0) d = length(f) * 1.4142;
    else if (q_shape == 1) d = max(abs(f.x), abs(f.y)) * 2.0;
    else if (q_shape == 2) d = abs(f.y) * 2.0;
    else d = (abs(f.x) + abs(f.y));
    float aa = 1.5 / q_cell;
    return smoothstep(sqrt(q_v) + aa, sqrt(q_v) - aa, d);
}
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cx_box(aurea_source, uv, cc_uv(vec2(dotSize * 0.25))));
    vec3 s = clamp(cc_to_srgb(c.rgb), 0.0, 1.0);
    vec2 p = cc_px(uv);
    int shape = cc_i(dotShape);
    vec3 o;
    if (cc_i(colorMode) == 0) {
        float l = dot(s, vec3(0.299, 0.587, 0.114));
        float ink = ht_dot(p, screenAngle, dotSize, 1.0 - l, shape);
        o = mix(cc_to_srgb(paperColor.rgb), cc_to_srgb(inkColor.rgb), ink);
    } else {
        vec3 cmy = 1.0 - s;
        float k = min(cmy.r, min(cmy.g, cmy.b));
        cmy = (cmy - k) / max(1.0 - k, 1e-3);
        float ci = ht_dot(p, screenAngle + 0.2618, dotSize, cmy.r, shape);
        float mi = ht_dot(p, screenAngle + 1.3090, dotSize, cmy.g, shape);
        float yi = ht_dot(p, screenAngle, dotSize, cmy.b, shape);
        float ki = ht_dot(p, screenAngle + 0.7854, dotSize, k, shape);
        o = cc_to_srgb(paperColor.rgb) * (1.0 - vec3(ci, 0.0, 0.0)) * (1.0 - vec3(0.0, mi, 0.0)) * (1.0 - vec3(0.0, 0.0, yi)) * (1.0 - ki);
    }
    o = mix(s, o, mixAmount / 100.0);
    return vec4(cc_to_lin(o) * c.a, c.a);
}
"""

PENCIL = r"""
float ps_l(vec2 q_uv) { return dot(cc_to_srgb(aurea_unpremultiply(cx_box(aurea_source, q_uv, cc_uv(vec2(0.75)))).rgb), vec3(0.299, 0.587, 0.114)); }
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec2 o = cc_uv(vec2(max(lineWidth, 0.5)));
    float gx = ps_l(uv + vec2(o.x, 0.0)) - ps_l(uv - vec2(o.x, 0.0));
    float gy = ps_l(uv + vec2(0.0, o.y)) - ps_l(uv - vec2(0.0, o.y));
    float ax = cc_tex(uv + vec2(o.x, 0.0)).a - cc_tex(uv - vec2(o.x, 0.0)).a;
    float ay = cc_tex(uv + vec2(0.0, o.y)).a - cc_tex(uv - vec2(0.0, o.y)).a;
    float e = clamp((length(vec2(gx, gy)) + length(vec2(ax, ay)) * 0.5) * edgeStrength / 25.0, 0.0, 1.0);
    float l = ps_l(uv);
    vec2 p = cc_px(uv);
    float h1 = cc_noise(cc_rot(p, strokeAngle) * vec2(0.08, 1.2) / max(strokeLength / 20.0, 0.1));
    float h2 = cc_noise(cc_rot(p, strokeAngle + 1.5708) * vec2(0.08, 1.2) / max(strokeLength / 20.0, 0.1) + 9.0);
    float dark = 1.0 - l;
    float hatch = smoothstep(0.55, 0.85, h1) * smoothstep(0.15, 0.5, dark) + smoothstep(0.55, 0.85, h2) * smoothstep(0.5, 0.85, dark);
    float graphite = clamp(e + hatch * shading / 100.0 * 0.6, 0.0, 1.0);
    float paper = 0.96 + (cc_noise(p * 0.7) - 0.5) * 0.06 * paperTexture / 100.0;
    vec3 pc = cc_to_srgb(paperColor.rgb) * paper;
    vec3 sketch = mix(pc, cc_to_srgb(pencilColor.rgb), graphite);
    vec3 orig = cc_to_srgb(c.rgb);
    sketch = mix(sketch, sketch * mix(vec3(1.0), orig / max(dot(orig, vec3(0.333)), 0.05), 0.6), colorize / 100.0);
    vec3 outc = mix(orig, sketch, mixAmount / 100.0);
    return vec4(cc_to_lin(clamp(outc, 0.0, 1.0)) * c.a, c.a);
}
"""

CHARCOAL = r"""
float ch_l(vec2 q_uv) { return dot(cc_to_srgb(aurea_unpremultiply(cx_box(aurea_source, q_uv, cc_uv(vec2(2.0)))).rgb), vec3(0.299, 0.587, 0.114)); }
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec2 p = cc_px(uv);
    vec2 sm = cc_rot(p, strokeAngle);
    float smudge = cc_noise(sm * vec2(0.03, 0.4) / max(strokeLength / 30.0, 0.1));
    vec2 o = cc_uv(vec2(max(strokeWidth, 0.5)));
    vec2 jitter = cc_uv(vec2(smudge - 0.5) * strokeWidth * 2.0);
    float l = ch_l(uv + jitter);
    float gx = ch_l(uv + vec2(o.x, 0.0)) - ch_l(uv - vec2(o.x, 0.0));
    float gy = ch_l(uv + vec2(0.0, o.y)) - ch_l(uv - vec2(0.0, o.y));
    float e = clamp(length(vec2(gx, gy)) * edgeStrength / 20.0, 0.0, 1.0);
    float dark = smoothstep(lightBalance / 100.0 + 0.2, lightBalance / 100.0 - 0.3, l);
    float grainN = cc_h12(floor(p / 1.5));
    float tooth = smoothstep(0.25, 0.75, cc_noise(p * 0.5) * 0.6 + grainN * 0.4);
    float coal = clamp(max(e, dark * (0.6 + 0.4 * smudge)) * mix(1.0, tooth, paperTexture / 100.0), 0.0, 1.0);
    vec3 sketch = mix(cc_to_srgb(paperColor.rgb), cc_to_srgb(charcoalColor.rgb), coal);
    vec3 outc = mix(cc_to_srgb(c.rgb), sketch, mixAmount / 100.0);
    return vec4(cc_to_lin(clamp(outc, 0.0, 1.0)) * c.a, c.a);
}
"""

KUWAHARA = r"""
vec4 aurea_main(vec2 uv) {
    vec2 t = cc_uv(vec2(max(brushSize, 1.0) / 3.0));
    vec3 m[4]; vec3 v[4]; float al[4];
    for (int k = 0; k < 4; ++k) { m[k] = vec3(0.0); v[k] = vec3(0.0); al[k] = 0.0; }
    for (int y = 0; y <= 3; ++y) for (int x = 0; x <= 3; ++x) {
        vec2 o = vec2(float(x), float(y));
        vec4 c0 = texture(SRC, uv + vec2(-o.x, -o.y) * t);
        vec4 c1 = texture(SRC, uv + vec2(o.x, -o.y) * t);
        vec4 c2 = texture(SRC, uv + vec2(-o.x, o.y) * t);
        vec4 c3 = texture(SRC, uv + vec2(o.x, o.y) * t);
        vec3 s0 = cc_to_srgb(aurea_unpremultiply(c0).rgb), s1 = cc_to_srgb(aurea_unpremultiply(c1).rgb);
        vec3 s2 = cc_to_srgb(aurea_unpremultiply(c2).rgb), s3 = cc_to_srgb(aurea_unpremultiply(c3).rgb);
        m[0] += s0; v[0] += s0 * s0; al[0] += c0.a;
        m[1] += s1; v[1] += s1 * s1; al[1] += c1.a;
        m[2] += s2; v[2] += s2 * s2; al[2] += c2.a;
        m[3] += s3; v[3] += s3 * s3; al[3] += c3.a;
    }
    float best = 1e9; vec3 col = vec3(0.0); float a = 0.0;
    for (int k = 0; k < 4; ++k) {
        vec3 mu = m[k] / 16.0;
        vec3 var = abs(v[k] / 16.0 - mu * mu);
        float s = var.r + var.g + var.b;
        if (s < best) { best = s; col = mu; a = al[k] / 16.0; }
    }
    return vec4(cc_to_lin(col) * a, a);
}
"""
WATERCOLOR_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(texture(kw2, uv));
    vec3 s = cc_to_srgb(c.rgb);
    vec2 p = cc_px(uv);
    float paper = cc_fbm(p * 0.05) * 0.6 + cc_noise(p * 0.4) * 0.4;
    vec2 o = cc_uv(vec2(2.0));
    float lx = aurea_luma(texture(kw2, uv + vec2(o.x, 0.0)).rgb) - aurea_luma(texture(kw2, uv - vec2(o.x, 0.0)).rgb);
    float ly = aurea_luma(texture(kw2, uv + vec2(0.0, o.y)).rgb) - aurea_luma(texture(kw2, uv - vec2(0.0, o.y)).rgb);
    float edge = clamp(length(vec2(lx, ly)) * 6.0, 0.0, 1.0);
    vec3 pig = s * (1.0 - edge * edgeDarkening / 100.0 * 0.5);
    pig *= 1.0 - (paper - 0.5) * paperTexture / 100.0 * 0.35;
    float l = dot(pig, vec3(0.299, 0.587, 0.114));
    pig = mix(vec3(l), pig, 1.0 + saturationBoost / 100.0);
    vec3 wash = mix(vec3(1.0), pig, clamp(0.55 + density / 100.0 * 0.45, 0.0, 1.0));
    vec3 outc = mix(cc_to_srgb(aurea_unpremultiply(cc_tex(uv)).rgb), wash, mixAmount / 100.0);
    float a = c.a;
    return vec4(cc_to_lin(clamp(outc, 0.0, 1.0)) * a, a);
}
"""


def two_pass(body, a, b, final, first_in="aurea_source", scale=0.5):
    p1 = body.replace("SRC", first_in)
    p2 = body.replace("SRC", a)
    passes = [{"body": p1, "target": a, "scale": scale, "libs": ["cx"]},
              {"body": p2, "target": b, "scale": scale, "inputs": {a: a}, "libs": ["cx"]},
              {"body": final, "inputs": {b: b}, "libs": ["cx"]}]
    return passes


FG_BLUR = [
    {"body": "vec4 aurea_main(vec2 uv) { return cx_gauss(br, uv, cc_uv(vec2(max(glowRadius, 0.5) * 0.5, 0.0))); }",
     "target": "bh", "scale": 0.25, "inputs": {"br": "br"}, "libs": ["cx"]},
    {"body": "vec4 aurea_main(vec2 uv) { return cx_gauss(bh, uv, cc_uv(vec2(0.0, max(glowRadius, 0.5) * 0.5))); }",
     "target": "bv", "scale": 0.25, "inputs": {"bh": "bh"}, "libs": ["cx"]},
    {"body": "vec4 aurea_main(vec2 uv) { return cx_gauss(bv, uv, cc_uv(vec2(max(glowRadius, 0.5) * 1.5, 0.0))); }",
     "target": "wh", "scale": 0.125, "inputs": {"bv": "bv"}, "libs": ["cx"]},
    {"body": "vec4 aurea_main(vec2 uv) { return cx_gauss(wh, uv, cc_uv(vec2(0.0, max(glowRadius, 0.5) * 1.5))); }",
     "target": "wv", "scale": 0.125, "inputs": {"wh": "wh"}, "libs": ["cx"]},
]

EFFECTS = [
    dict(slug="film-damage", name="CX Film Damage", orig="BCC Film Damage", cat="Film Style",
         desc="Aged film: scratches, dust, hair, flicker, gate jitter, sepia, grain and vignette.",
         params=[F("scratches", "Scratches", 50, 0, 100), F("dirt", "Dust and Dirt", 50, 0, 100),
                 F("hairs", "Hairs", 30, 0, 100), F("flicker", "Flicker", 40, 0, 100),
                 F("jitter", "Gate Jitter (px)", 1.5, 0, 20), F("sepia", "Sepia", 50, 0, 100),
                 F("grain", "Grain", 40, 0, 100), F("vignette", "Vignette", 40, 0, 100),
                 F("speed", "Speed", 1, 0, 4), F("randomSeed", "Random Seed", 0, 0, 1000)],
         frag=FILM_DAMAGE, libs=["cx"]),
    dict(slug="film-glow", name="CX Film Glow", orig="BCC Film Glow", cat="Film Style", margin=200,
         desc="Soft film halation: screen-blended diffusion of the highlights with tint, contrast and saturation.",
         params=[F("threshold", "Threshold", 62, 0, 100), F("glowRadius", "Glow Radius", 20, 0, 300),
                 F("glowAmount", "Glow Amount", 40, 0, 400), C("glowTint", "Glow Tint", "#FFE2C2"),
                 F("contrast", "Contrast", 0, -100, 100), F("saturation", "Saturation", 100, 0, 200)],
         passes=[{"body": FILM_GLOW_EXTRACT, "target": "br", "scale": 0.25, "libs": ["cx"]}] + FG_BLUR
                + [{"body": FILM_GLOW_COMBINE, "inputs": {"bv": "bv", "wv": "wv"}, "libs": ["cx"]}]),
    dict(slug="film-grain", name="CX Film Grain", orig="BCC Film Grain", cat="Film Style",
         desc="Organic animated film grain with size, per-channel amount, colour grain and midtone response.",
         params=[F("grainAmount", "Grain Amount", 40, 0, 200), F("grainSize", "Grain Size", 1.2, 0.2, 10),
                 F("colorGrain", "Color Grain", 40, 0, 100), F("redAmount", "Red Amount", 100, 0, 200),
                 F("greenAmount", "Green Amount", 100, 0, 200), F("blueAmount", "Blue Amount", 120, 0, 200),
                 F("midtoneBias", "Midtone Response", 60, 0, 100), F("animationSpeed", "Animation Speed", 1, 0, 4),
                 F("randomSeed", "Random Seed", 0, 0, 1000)],
         frag=FILM_GRAIN, libs=["cx"]),
    dict(slug="film-process", name="CX Film Process", orig="BCC Film Process", cat="Film Style",
         desc="Film stock emulation: exposure, S-curve contrast, toe and shoulder, split tint and saturation.",
         params=[F("exposure", "Exposure (stops)", 0, -4, 4), F("filmContrast", "Film Contrast", 60, 0, 100),
                 F("toeLift", "Toe Lift", 20, 0, 100), F("shoulder", "Shoulder", 40, 0, 100),
                 C("shadowColor", "Shadow Tint", "#4F6E80"), C("highlightColor", "Highlight Tint", "#8A7556"),
                 F("tintAmount", "Tint Amount", 40, 0, 100), F("saturation", "Saturation", 90, 0, 200)],
         frag=FILM_PROCESS_PRE + FILM_PROCESS, libs=["cx"]),
    dict(slug="bleach-bypass", name="CX Bleach Bypass", orig="BCC Bleach Bypass", cat="Film Style",
         desc="Skip-bleach look: luminance overlaid on the colour, desaturated and high in contrast.",
         params=[F("amount", "Amount", 80, 0, 100), F("desaturate", "Desaturate", 40, 0, 100),
                 F("contrast", "Contrast", 15, -100, 100), F("brightness", "Brightness", 0, -100, 100)],
         frag=BLEACH, libs=["cx"]),
    dict(slug="two-strip-color", name="CX Two Strip Color", orig="BCC Two Strip", cat="Film Style",
         desc="Early two-strip colour process: red and cyan records only.",
         params=[F("amount", "Amount", 100, 0, 100), F("warmth", "Warmth", 30, 0, 100),
                 F("contrast", "Contrast", 10, -100, 100)],
         frag=TWO_STRIP, libs=["cx"]),
    dict(slug="three-strip-color", name="CX Three Strip Color", orig="BCC Three Strip", cat="Film Style",
         desc="Three-strip dye-transfer look: separated, saturated red, green and blue records.",
         params=[F("amount", "Amount", 100, 0, 100), F("redBoost", "Red Separation", 60, 0, 200),
                 F("greenBoost", "Green Separation", 40, 0, 200), F("blueBoost", "Blue Separation", 50, 0, 200),
                 F("saturation", "Saturation", 20, -100, 100), F("contrast", "Contrast", 10, -100, 100)],
         frag=THREE_STRIP, libs=["cx"]),
    dict(slug="damaged-tv", name="CX Damaged TV", orig="BCC Damaged TV", cat="Film Style",
         desc="Broken analogue TV: rolling bar, line tearing, wobble, colour shift, scanlines and snow.",
         params=[F("rollSpeed", "Roll Speed", 3, 0, 50), F("rollBrightness", "Roll Brightness", 60, 0, 200),
                 F("tearing", "Tearing", 40, 0, 100), F("wobble", "Wobble", 30, 0, 100),
                 F("colorShift", "Color Shift (px)", 3, 0, 40), F("scanlines", "Scanlines", 50, 0, 100),
                 F("lineSpacing", "Line Spacing (px)", 2, 1, 20), F("snow", "Snow", 20, 0, 100),
                 F("saturation", "Saturation", 80, 0, 200), F("vignette", "Vignette", 40, 0, 100),
                 F("speed", "Speed", 1, 0, 4), F("randomSeed", "Random Seed", 0, 0, 1000)],
         frag=DAMAGED_TV, libs=["cx"]),
    dict(slug="vignette", name="CX Vignette", orig="BCC Vignette", cat="Film Style",
         desc="Elliptical vignette: darken/tint, solid colour or desaturate, with size, softness and rotation.",
         params=[PT("center", "Center", (0.5, 0.5)), F("size", "Size", 85, 1, 300), F("softness", "Softness", 60, 0, 100),
                 F("amount", "Amount", 70, 0, 100), F("roundness", "Roundness", 0, 0, 100),
                 F("aspectRatio", "Aspect Ratio", 1, 0.1, 5), A("rotation", "Rotation", 0),
                 E("vignetteMode", "Mode", ["Darken (Tint)", "Solid Color", "Desaturate"]),
                 C("vignetteColor", "Color", "#000000")],
         frag=VIGNETTE, libs=["cx"]),
    dict(slug="grunge", name="CX Grunge", orig="BCC Grunge", cat="Film Style",
         desc="Procedural grime: stains, spots, scratches, specks and worn edges.",
         params=[F("stains", "Stains", 60, 0, 100), F("scratches", "Scratches", 40, 0, 100),
                 F("speckles", "Speckles", 40, 0, 100), F("edgeWear", "Edge Wear", 30, 0, 100),
                 F("scale", "Scale", 60, 1, 500), C("grungeColor", "Grunge Color", "#5A4632"),
                 F("evolveSpeed", "Evolve Speed", 0, 0, 30), F("randomSeed", "Random Seed", 0, 0, 1000)],
         frag=GRUNGE, libs=["cx"]),
    dict(slug="cartoon-look", name="CX Cartoon Look", orig="BCC Cartoon Look", cat="Art Looks", margin=8,
         desc="Cel shading: edge-preserving smoothing (two bilateral passes), posterised value and ink outlines.",
         params=[F("smoothRadius", "Smoothing Radius", 4, 0.5, 20), F("colorTolerance", "Color Tolerance", 30, 1, 100),
                 F("levels", "Shading Levels", 5, 2, 16), F("saturationBoost", "Saturation Boost", 20, -100, 200),
                 F("edgeWidth", "Edge Width", 1.2, 0.5, 8), F("edgeThreshold", "Edge Threshold", 25, 0, 100),
                 F("edgeStrength", "Edge Strength", 100, 0, 100), C("edgeColor", "Edge Color", "#101010")],
         passes=two_pass(BILATERAL, "sm1", "sm2", CARTOON_FINAL, scale=1.0)),
    dict(slug="halftone", name="CX Halftone", orig="BCC Halftone", cat="Art Looks",
         desc="Print halftone screen, mono or CMYK with per-ink angles; round, square, line or diamond dots.",
         params=[F("dotSize", "Dot Size (px)", 8, 2, 100), A("screenAngle", "Screen Angle", 45),
                 E("dotShape", "Dot Shape", ["Round", "Square", "Line", "Diamond"]),
                 E("colorMode", "Color Mode", ["Mono", "CMYK"]), C("inkColor", "Ink Color", "#111111"),
                 C("paperColor", "Paper Color", "#F4F0E6"), F("mixAmount", "Mix With Original", 100, 0, 100)],
         frag=HALFTONE, libs=["cx"]),
    dict(slug="pencil-sketch", name="CX Pencil Sketch", orig="BCC Pencil Sketch", cat="Art Looks",
         desc="Graphite sketch: edge lines plus cross-hatching by darkness on textured paper.",
         params=[F("lineWidth", "Line Width", 1.2, 0.5, 8), F("edgeStrength", "Edge Strength", 100, 0, 400),
                 F("shading", "Hatch Shading", 70, 0, 100), A("strokeAngle", "Stroke Angle", 35),
                 F("strokeLength", "Stroke Length", 20, 1, 100), C("pencilColor", "Pencil Color", "#2A2A2E"),
                 C("paperColor", "Paper Color", "#F6F3EC"), F("paperTexture", "Paper Texture", 50, 0, 100),
                 F("colorize", "Colorize", 0, 0, 100), F("mixAmount", "Mix With Original", 100, 0, 100)],
         frag=PENCIL, libs=["cx"]),
    dict(slug="charcoal-sketch", name="CX Charcoal Sketch", orig="BCC Charcoal Sketch", cat="Art Looks",
         desc="Charcoal drawing: smudged directional strokes, dark fills and paper tooth.",
         params=[F("strokeWidth", "Stroke Width", 2.5, 0.5, 20), F("strokeLength", "Stroke Length", 30, 1, 200),
                 A("strokeAngle", "Stroke Angle", 45), F("edgeStrength", "Edge Strength", 100, 0, 400),
                 F("lightBalance", "Light Balance", 50, 0, 100), F("paperTexture", "Paper Texture", 60, 0, 100),
                 C("charcoalColor", "Charcoal Color", "#1A1A1A"), C("paperColor", "Paper Color", "#EFEBE2"),
                 F("mixAmount", "Mix With Original", 100, 0, 100)],
         frag=CHARCOAL, libs=["cx"]),
    dict(slug="watercolor", name="CX Watercolor", orig="BCC Watercolor", cat="Art Looks", margin=30,
         desc="Watercolour: two Kuwahara passes for flat pigment areas, darkened wet edges and paper texture.",
         params=[F("brushSize", "Brush Size", 4, 1, 30), F("edgeDarkening", "Edge Darkening", 60, 0, 100),
                 F("paperTexture", "Paper Texture", 60, 0, 100), F("density", "Pigment Density", 60, 0, 100),
                 F("saturationBoost", "Saturation Boost", 10, -100, 100), F("mixAmount", "Mix With Original", 100, 0, 100)],
         passes=two_pass(KUWAHARA, "kw1", "kw2", WATERCOLOR_FINAL, scale=1.0)),
]
