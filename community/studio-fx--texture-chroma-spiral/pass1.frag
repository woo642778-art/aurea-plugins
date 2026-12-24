// Chroma Spiral - ported to AUREA GLSL from SkSL.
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
float arms;
float twist;
float scale;
float ripple;
float hueShift;
float speed;
vec2 center;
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
    vec3 p3 = fract((vec3(p.xyx) + vec3(19.19, 47.73, 19.19)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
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
    float amp = 0.5;
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 4; i++) {
        v += amp * (vnoise(p) * 2.0 - 1.0);
        p = rot * p * 2.03 + vec2(3.7, 1.9);
        amp *= 0.5;
    }
    return v;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 d = (coord - center * size) / m;
    float t = time * speed;

    vec2 np = d * max(scale, 0.25) * 1.8;
    float n1 = fbm(np + vec2(t * 0.25, -t * 0.18));
    float n2 = fbm(np + vec2(n1 * 1.4, -n1 * 1.1) + vec2(5.2, 2.8));
    vec2 wd = d + vec2(n1, n2) * ripple * 0.085;

    float r = length(wd);
    float ang = (dot(wd, wd) > 1e-10) ? atan(wd.y, wd.x) : 0.0;
    float armCount = max(floor(arms + 0.5), 1.0);
    float radTerm = sk_pow(max(r * max(scale, 0.2), 1e-5), 0.72);
    float phase = (ang / 6.2831853) * armCount + radTerm * twist * 0.38 - t * 0.45 + n2 * ripple * 0.65;
    float hue = hueShift / 360.0;

    vec3 spectral = 0.52 + 0.48 * cos(6.2831853 * (phase + hue + vec3(0.0, 0.3333, 0.6667)));
    float ribbon = 0.5 + 0.5 * sin(6.2831853 * (phase * 2.0 + n1 * ripple * 0.6));
    float shade = 0.62 + 0.46 * sk_smoothstep(0.1, 0.92, ribbon);
    vec3 spiralCol = spectral * shade;

    vec3 centerCol = 0.55 + 0.45 * cos(6.2831853 * (hue - t * 0.45 + vec3(0.0, 0.3333, 0.6667)));
    float centerAA = sk_smoothstep(0.0, 3.0 / m, r);
    vec3 texCol = mix(centerCol, spiralCol, centerAA);
    texCol += vec3(0.18) * exp(-r * 7.5);
    texCol = clamp(texCol, 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    arms = p_arms;
    twist = p_twist;
    scale = p_scale;
    ripple = p_ripple;
    hueShift = degrees(p_hueShift);
    speed = p_speed;
    center = p_center;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
