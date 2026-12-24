// Vintage Light Leak - ported to AUREA GLSL from SkSL.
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
float angle;
float speed;
float brightness;
vec4 colorA;
vec4 colorB;
vec4 colorC;
float seed;
float blendMode;
float opacity;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }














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
        p = vec2(p.x * 1.62 - p.y * 1.18, p.x * 1.18 + p.y * 1.62) + vec2(7.3, 12.1);
        a *= 0.5;
    }
    return v;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    float minDim = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / minDim;
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    vec2 ruv = vec2(uv.x * ca - uv.y * sa, uv.x * sa + uv.y * ca);

    float t = time * speed;
    vec2 sOff = vec2(seed * 2.31, seed * 4.17);
    float sc = max(scale, 0.2);

    vec2 warp = vec2(
        fbm(ruv * 1.45 * sc + vec2(t * 0.24, -t * 0.16) + sOff),
        fbm(ruv * 1.45 * sc + vec2(-t * 0.19, t * 0.22) + sOff + vec2(8.4, 3.7))
    ) - 0.5;
    vec2 wp = ruv + warp * 0.38;

    float breathe1 = 0.86 + 0.14 * sin(t * 0.95 + 0.4);
    float breathe2 = 0.84 + 0.16 * cos(t * 0.78 + 1.9);
    float breathe3 = 0.85 + 0.15 * sin(t * 1.12 + 3.1);

    float d1 = length((wp - vec2(-0.46 + 0.10 * sin(t * 0.55), -0.18 + 0.08 * cos(t * 0.42))) * vec2(1.15, 0.62));
    float streak1 = 0.72 + 0.28 * vnoise(vec2(wp.x * 7.5 * sc + t * 0.2, wp.y * 1.2 + seed));
    float leak1 = exp(-d1 * d1 / max(0.24 / sc, 0.04)) * streak1 * breathe1;

    float d2 = length((wp - vec2(0.42 + 0.11 * cos(t * 0.48), -0.05 + 0.12 * sin(t * 0.37))) * vec2(0.95, 0.55));
    float streak2 = 0.7 + 0.3 * vnoise(vec2(wp.x * 5.2 * sc - t * 0.25, wp.y * 1.5 + seed + 11.3));
    float leak2 = exp(-d2 * d2 / max(0.28 / sc, 0.04)) * streak2 * breathe2;

    float d3 = length((wp - vec2(-0.22 + 0.14 * sin(t * 0.62 + 1.2), 0.44 + 0.08 * cos(t * 0.5))) * vec2(0.75, 1.05));
    float leak3 = exp(-d3 * d3 / max(0.22 / sc, 0.04)) * breathe3;

    float es = (wp.x + 0.38 - 0.08 * sin(t * 0.6)) / max(0.085 / sc, 0.015);
    float edgeStreak = exp(-(es * es))
                     * (0.55 + 0.45 * vnoise(vec2(wp.y * 2.5 + t * 0.3, seed * 1.7)));

    vec3 cA = vec3(colorA.rgb);
    vec3 cB = vec3(colorB.rgb);
    vec3 cC = vec3(colorC.rgb);

    vec3 lightCol = cA * (leak1 * 1.05 + edgeStreak * 0.45)
                    + cB * (leak2 * 0.95 + leak1 * leak2 * 0.65)
                    + cC * (leak3 * 0.88);
    float hotOverlap = clamp(leak1 * leak2 + leak1 * leak3 + edgeStreak * leak1, 0.0, 1.0);
    lightCol += vec3(1.0, 0.92, 0.72) * sk_pow(max(hotOverlap, 1e-5), 1.4) * 0.42;
    lightCol = clamp(lightCol * brightness, 0.0, 1.0);

    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        vec3 fx = lightCol * op;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else if (blendMode < 1.5) {
        vec3 fx = lightCol * op;
        vec3 srcPremul = vec3(src.rgb);
        outPremul = clamp(srcPremul + fx, 0.0, 1.0);
        outA = clamp(max(srcA, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
    } else {
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (lightCol * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    }

    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    angle = degrees(p_angle);
    speed = p_speed;
    brightness = p_brightness;
    colorA = p_colorA;
    colorB = p_colorB;
    colorC = p_colorC;
    seed = p_seed;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
