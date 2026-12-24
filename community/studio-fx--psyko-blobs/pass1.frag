// Psychedelic Blobs - ported to AUREA GLSL from SkSL.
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
float distortion;
float hueShift;
float speed;
float saturation;
float amount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), u.x), mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 3; i++) {
        v += a * vnoise(p);
        p = vec2(p.x * 1.62 - p.y * 1.18, p.x * 1.18 + p.y * 1.62) + vec2(7.3, 13.1);
        a *= 0.5;
    }
    return v;
}
vec3 spectrum(float t, float sat) {
    vec3 c = 0.5 + 0.5 * cos(6.2831853 * (t + vec3(0.0, 0.3333, 0.6667)));
    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    return mix(vec3(l), c, clamp(sat, 0.0, 1.0));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    vec3 rgb = clamp(vec3(src.rgb) / a, 0.0, 1.0);
    float lum = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    float span = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / span;
    float t = time * max(speed, 0.0);
    float sc = max(scale, 0.3);
    float dist = max(distortion, 0.0);
    vec2 p = uv * sc;
    vec2 w1 = vec2(fbm(p + vec2(t * 0.27, -t * 0.19) + vec2(1.7, 9.2)), fbm(p + vec2(-t * 0.21, t * 0.25) + vec2(8.3, 2.8))) - 0.5;
    vec2 pw = p + w1 * dist * 1.45;
    float meta = 0.0;
    for (int i = 0; i < 7; i++) {
        float fi = float(i);
        vec2 cPos = vec2(sin(t * (0.45 + fi * 0.11) + fi * 2.13) * 0.52, cos(t * (0.38 + fi * 0.09) + fi * 1.67) * 0.52) * sc;
        vec2 d = pw - cPos;
        float r2 = dot(d, d) + 0.18;
        meta += 0.36 / r2;
    }
    float oil = fbm(pw * 0.85 + vec2(meta * 0.35, -t * 0.15));
    float blobField = meta * 0.55 + oil * 1.35 + lum * 1.15;
    float blobBody = sk_smoothstep(0.65, 2.2, meta + oil * 0.65);
    float contour = 0.5 + 0.5 * sin(blobField * 6.2831853);
    float hueBase = blobField * 0.58 + t * 0.14 + hueShift / 360.0 + (rgb.r - rgb.b) * 0.18;
    vec3 irid = spectrum(hueBase, saturation);
    vec3 gloss = irid * (0.42 + 0.72 * lum) * (0.68 + 0.32 * contour) + irid * blobBody * 0.22;
    vec3 psyRgb = clamp(gloss, 0.0, 1.0);
    vec3 outRgb = mix(rgb, psyRgb, clamp(amount, 0.0, 1.0));
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    distortion = p_distortion;
    hueShift = degrees(p_hueShift);
    speed = p_speed;
    saturation = p_saturation;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
