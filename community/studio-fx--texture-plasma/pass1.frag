// Plasma Texture - ported to AUREA GLSL from SkSL.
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
float complexity;
float colorCycle;
float speed;
vec4 color1;
vec4 color2;
float blend;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }











float hash21(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(41.2, 83.7, 41.2)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec2 grad2(vec2 i) {
    float a = hash21(i) * 6.2831853;
    return vec2(cos(a), sin(a));
}

float gnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n00 = dot(grad2(i), f);
    float n10 = dot(grad2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
    float n01 = dot(grad2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
    float n11 = dot(grad2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));
    return mix(mix(n00, n10, u.x), mix(n01, n11, u.x), u.y);
}

float turb(vec2 p, float t) {
    float v = 0.0;
    float amp = 0.55;
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 3; i++) {
        v += amp * gnoise(p + vec2(t * 0.22, -t * 0.18));
        p = rot * p * 2.05 + vec2(3.4, 1.8);
        amp *= 0.52;
    }
    return v;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.25) * 2.2;
    float t = time * speed;

    float w1 = sin(p.x * 1.15 + t * 1.15);
    float w2 = sin(p.y * 1.1 - t * 0.92 + sin(p.x * 0.72 + t * 0.55));
    float w3 = sin((p.x * 0.78 + p.y * 0.86) * 1.18 + t * 0.78);
    vec2 cA = vec2(sin(t * 0.47) * 1.1, cos(t * 0.39) * 1.0);
    vec2 cB = vec2(cos(t * 0.53) * 1.2, sin(t * 0.43) * 0.9);
    float w4 = sin(length(p - cA) * 1.65 - t * 1.35);
    float w5 = sin(length(p - cB) * 1.45 + t * 1.05);
    float baseWave = (w1 + w2 + w3 + w4 + w5) * 0.2;

    float n = turb(p * 0.72 + vec2(baseWave * 0.8, -baseWave * 0.6), t);
    float val = baseWave + n * complexity * 1.85;
    float waveA = 0.5 + 0.5 * sin(val * 3.1415926 + t * 0.4);
    float waveB = 0.5 + 0.5 * cos(val * 4.7123889 - t * 0.35 + n * 1.4);
    float filament = sk_pow(max(1.0 - abs(sin(val * 3.1415926)), 1e-5), 4.0);

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 deep = mix(c1, c2, 0.5) * 0.14;
    vec3 dualCol = mix(deep, c2, sk_smoothstep(0.05, 0.92, waveB));
    dualCol = mix(dualCol, c1, sk_smoothstep(0.18, 0.88, waveA));
    dualCol += mix(c1, c2, waveB) * filament * 0.55;

    vec3 spec = 0.5 + 0.5 * cos(6.2831853 * (val * 0.58 + t * 0.16 + vec3(0.0, 0.3333, 0.6667)));
    spec = vec3(sk_pow(max(spec.r, 1e-5), 1.25), sk_pow(max(spec.g, 1e-5), 1.25), sk_pow(max(spec.b, 1e-5), 1.25));
    vec3 iridCol = spec * (0.55 + 0.65 * waveB) + mix(c1, c2, waveA) * 0.24 + vec3(0.95, 0.88, 1.0) * filament * 0.42;

    vec3 texCol = clamp(mix(dualCol, iridCol, colorCycle), 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    complexity = p_complexity;
    colorCycle = p_colorCycle;
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
