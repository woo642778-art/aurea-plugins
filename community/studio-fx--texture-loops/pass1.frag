// Loops Texture - ported to AUREA GLSL from SkSL.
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
float ringDensity;
float sharpness;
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











float hash21(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(31.7, 73.1, 31.7)) * 0.1031);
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

float loopField(vec2 p, float t) {
    vec2 w = vec2(
        gnoise(p * 0.72 + vec2(t * 0.14, -t * 0.11)),
        gnoise(p * 0.72 + vec2(5.4, 2.9) + vec2(-t * 0.12, t * 0.15))
    );
    vec2 q = p + w * 0.85;
    float h = 0.62 * gnoise(q + vec2(0.0, t * 0.08));
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    q = rot * q * 1.95 + vec2(3.1, 7.3);
    h += 0.28 * gnoise(q - vec2(t * 0.09, -t * 0.06));
    q = rot * q * 1.92 + vec2(8.7, 1.4);
    h += 0.12 * gnoise(q + vec2(t * 0.07, t * 0.05));
    return h;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    float sc = max(scale, 0.25);
    vec2 p = uv * sc;
    float t = time * speed;

    float eps = 0.015;
    float h = loopField(p, t);
    float hx = (loopField(p + vec2(eps, 0.0), t) - loopField(p - vec2(eps, 0.0), t)) / (2.0 * eps);
    float hy = (loopField(p + vec2(0.0, eps), t) - loopField(p - vec2(0.0, eps), t)) / (2.0 * eps);
    float gradLen = max(length(vec2(hx, hy)), 0.15);

    float v = h * ringDensity + t * 0.35;
    float dField = abs(fract(v + 0.5) - 0.5);
    float pxP = sc / m;
    float aa = max(pxP * gradLen * ringDensity * 1.5, 0.018);
    float halfW = mix(0.42, 0.075, sharpness);
    float soft = mix(0.22, 0.0, sharpness);
    float line = 1.0 - sk_smoothstep(max(halfW - aa - soft, 0.0), halfW + aa + soft, dField);

    float dMajor = abs(fract(v * 0.25 + 0.5) - 0.5) * 4.0;
    float major = 1.0 - sk_smoothstep(max(halfW * 1.35 - aa, 0.0), halfW * 1.35 + aa, dMajor);

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    float elev = clamp(h * 0.65 + 0.5, 0.0, 1.0);
    vec3 bg = mix(c2 * 0.62, mix(c2 * 1.35, c1, 0.14), elev);
    vec3 hi = min(c1 * 1.2 + vec3(0.1), vec3(1.0));
    vec3 lineCol = mix(c1, hi, major * 0.55);
    vec3 texCol = clamp(mix(bg, lineCol, clamp(line + major * 0.25, 0.0, 1.0)), 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    ringDensity = p_ringDensity;
    sharpness = p_sharpness;
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
