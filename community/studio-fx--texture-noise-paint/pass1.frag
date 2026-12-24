// Painted Noise - ported to AUREA GLSL from SkSL.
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
float strokeStretch;
float angle;
float speed;
vec4 color1;
vec4 color2;
vec4 color3;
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
    vec3 p3 = fract((vec3(p.xyx) + vec3(37.1, 71.9, 37.1)) * 0.1031);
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

vec2 rot2(vec2 p, float a) {
    float c = cos(a);
    float s = sin(a);
    return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}

vec2 paintStroke(vec2 p, float ang, float stretch, float t, float seed) {
    float flow = gnoise(p * 0.42 + vec2(seed, t * 0.12)) * 0.55;
    vec2 rp = rot2(p, ang + flow);
    float bend = gnoise(vec2(rp.x * 0.35 + seed, rp.y * 0.65 - t * 0.09)) * 0.5;
    vec2 sp = vec2(rp.x / max(stretch, 1.0), (rp.y + bend) * 1.45);
    float body = gnoise(sp + vec2(seed * 3.1 + t * 0.08, seed * 1.7));
    float detail = gnoise(sp * 2.1 + vec2(4.2, 8.9)) * 0.45;
    float mask = sk_smoothstep(-0.18, 0.32, body + detail * 0.55);
    float bristles = gnoise(vec2(sp.x * 1.5 + seed, sp.y * 6.8 + body * 2.2));
    float ridge = mask * (0.65 + 0.35 * bristles) + sk_smoothstep(0.05, 0.35, mask) * (1.0 - sk_smoothstep(0.35, 0.85, mask)) * 0.25;
    return vec2(mask, ridge);
}

vec4 evalPaint(vec2 p, float baseAng, float stretch, float t) {
    vec2 s0 = paintStroke(p * 0.95 + vec2(1.3, 2.7), baseAng, stretch * 0.9, t, 1.1);
    vec2 s1 = paintStroke(p * 1.12 + vec2(5.4, 3.2), baseAng - 0.36, stretch, t, 4.7);
    vec2 s2 = paintStroke(p * 1.28 + vec2(9.1, 6.8), baseAng + 0.32, stretch * 1.05, t, 8.3);
    float height = s0.y * 0.45 + s1.y * 0.72 + s2.y * 0.85;
    return vec4(s0.x, s1.x, s2.x, height);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.5);
    float t = time * speed;
    float baseAng = radians(angle);
    float stretch = max(strokeStretch, 1.0);

    vec4 cur = evalPaint(p, baseAng, stretch, t);
    float eps = 0.015;
    float h1 = evalPaint(p + vec2(eps, eps * 0.85), baseAng, stretch, t).w;
    float h2 = evalPaint(p - vec2(eps, eps * 0.85), baseAng, stretch, t).w;
    float slope = clamp((h1 - h2) / (2.0 * eps), -2.5, 2.5);

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 c3 = vec3(color3.rgb);

    vec3 baseCol = mix(c3 * 0.75, c3 * 1.15, cur.x);
    vec3 col = mix(baseCol, c1, sk_smoothstep(0.12, 0.85, cur.y));
    col = mix(col, c2, sk_smoothstep(0.18, 0.88, cur.z));
    float mixAccent = sk_smoothstep(0.45, 0.9, cur.y * cur.z);
    col = mix(col, mix(c1, c2, 0.55) * 1.12, mixAccent * 0.45);

    float light = 1.0 + slope * 0.24;
    float spec = sk_pow(max(slope * 0.42, 1e-5), 3.0) * 0.38;
    float canvas = 0.96 + 0.04 * sin(uv.x * 180.0) * sin(uv.y * 180.0);
    vec3 texCol = clamp(col * light * canvas + vec3(spec), 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    strokeStretch = p_strokeStretch;
    angle = degrees(p_angle);
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
