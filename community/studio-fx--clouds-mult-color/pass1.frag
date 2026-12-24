// Multiply Color Clouds - ported to AUREA GLSL from SkSL.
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
float contrast;
float brightness;
float speed;
vec4 tintA;
vec4 tintB;
float seed;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }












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
    for (int i = 0; i < 5; i++) {
        v += a * vnoise(p);
        p = vec2(p.x * 1.68 - p.y * 1.12, p.x * 1.12 + p.y * 1.68) + vec2(11.3, 5.7);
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
    float t = time * speed;
    vec2 p = uv * scale + vec2(seed * 4.31, seed * 2.17);

    float nBase = fbm(p + vec2(t * 0.32, t * 0.19));
    float nHue = fbm(p * 0.82 + vec2(-t * 0.24, t * 0.28) + vec2(19.4, 8.2));
    float nCh = fbm(p * 1.25 + vec2(t * 0.21, -t * 0.31) + vec2(-7.6, 14.9));

    float density = clamp((nBase - 0.5) * contrast * 1.7 + 0.52, 0.0, 1.5);
    float blendH = clamp((nHue - 0.5) * 1.6 + 0.5, 0.0, 1.0);
    vec3 cA = vec3(tintA.rgb);
    vec3 cB = vec3(tintB.rgb);
    vec3 midTone = mix(cA, cB, blendH);
    vec3 chromaVar = vec3(nBase, nHue, nCh);
    vec3 cloudTint = mix(midTone, chromaVar, 0.28);
    vec3 highlight = mix(cloudTint, vec3(1.0), sk_smoothstep(0.62, 1.15, density) * 0.65);
    vec3 cloudMul = clamp(highlight * (0.28 + 0.95 * density) * brightness, 0.0, 2.2);

    vec3 multiplied = clamp(srcRgb * cloudMul, 0.0, 1.0);
    float m = clamp(mixAmount, 0.0, 1.0);
    vec3 outRgb = mix(srcRgb, multiplied, m);
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * srcA), float(srcA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    contrast = p_contrast;
    brightness = p_brightness;
    speed = p_speed;
    tintA = p_tintA;
    tintB = p_tintB;
    seed = p_seed;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
