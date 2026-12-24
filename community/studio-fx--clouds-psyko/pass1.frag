// Psychedelic Clouds - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
float time;
float scale;
float warp;
float colorFreq;
float colorPhase;
float saturation;
float speed;
float seed;
float blendMode;
float opacity;
float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.5);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        v += a * vnoise(p);
        p = vec2(p.x * 1.65 - p.y * 1.15, p.x * 1.15 + p.y * 1.65) + vec2(8.3, 4.9);
        a *= 0.5;
    }
    return v;
}

vec3 overlayBlend(vec3 base, vec3 top) {
    vec3 lo = 2.0 * base * top;
    vec3 hi = 1.0 - 2.0 * (1.0 - base) * (1.0 - top);
    return vec3(
        base.r < 0.5 ? lo.r : hi.r,
        base.g < 0.5 ? lo.g : hi.g,
        base.b < 0.5 ? lo.b : hi.b
    );
}

vec4 firstPicture(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    float minDim = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / minDim;
    float t = time * speed;
    vec2 p = uv * scale + vec2(seed * 2.71, seed * 3.89);

    vec2 q = vec2(
        fbm(p + vec2(0.0, 0.0) + vec2(t * 0.25, -t * 0.18)),
        fbm(p + vec2(5.2, 1.3) + vec2(-t * 0.2, t * 0.26))
    );
    vec2 r = vec2(
        fbm(p + warp * q + vec2(1.7, 9.2) + vec2(t * 0.3, t * 0.14)),
        fbm(p + warp * q + vec2(8.3, 2.8) + vec2(-t * 0.22, -t * 0.24))
    );
    float h = fbm(p + warp * r);

    float phase = (h * colorFreq + colorPhase + t * 0.22) * 6.2831853;
    vec3 rainbow = 0.5 + 0.5 * cos(phase + vec3(0.0, 2.094395, 4.18879));
    float contour = 0.8 + 0.2 * cos(phase * 2.0 + r.x * 3.14159);
    rainbow *= contour;

    float luma = dot(rainbow, vec3(0.299, 0.587, 0.114));
    vec3 psyko = clamp(mix(vec3(luma), rainbow, saturation), 0.0, 1.0);

    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (psyko * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else if (blendMode < 1.5) {
        vec3 ov = overlayBlend(srcRgb, psyko);
        vec3 outRgb = mix(srcRgb, ov, op);
        outA = srcA;
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else {
        vec3 fx = psyko * op;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    }

    return vec4(vec3(outPremul), float(outA));
}
vec4 wholePicture(vec2 coord) {
    vec4 c = vec4(firstPicture(coord));
    c *= sk_image(coord).a;
    return vec4(clamp(c.rgb, vec3(0.0), vec3(c.a)), c.a);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    warp = p_warp;
    colorFreq = p_colorFreq;
    colorPhase = p_colorPhase;
    saturation = p_saturation;
    speed = p_speed;
    seed = p_seed;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
