// Chromatic Warp - ported to AUREA GLSL from SkSL.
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
float amount;
float twist;
float falloff;
vec2 center;
float wrap;
float mixAmount;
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









vec2 wrapCoord(vec2 q, vec2 sz) {
    vec2 safeSz = max(sz, vec2(1.0));
    if (wrap < 0.5) {
        return clamp(q, vec2(0.5), safeSz - 0.5);
    }
    vec2 uv = q / safeSz;
    if (wrap < 1.5) {
        uv = 1.0 - abs(1.0 - mod(uv, 2.0));
    } else {
        uv = fract(uv);
    }
    return clamp(uv * safeSz, vec2(0.5), safeSz - 0.5);
}

vec3 spectralWeight(float u) {
    float rb = cos(clamp((u - 0.08) * 2.7, -1.5707963, 1.5707963));
    float gb = cos(clamp((u - 0.50) * 3.14159265, -1.5707963, 1.5707963));
    float bb = cos(clamp((u - 0.92) * 2.7, -1.5707963, 1.5707963));
    float vt = max(0.0, (u - 0.82) * 5.5555556);
    return vec3(rb * rb + 0.14 * vt * vt, gb * gb, bb * bb);
}

vec4 wholePicture(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 c = center * size;
    vec2 v = coord - c;
    float dist = length(v);
    float refLen = max(length(size) * 0.5, 1.0);
    float rn = dist / refLen;
    float radialCurve = falloff < 0.001 ? sk_smoothstep(0.0, 2.0, dist) : sk_pow(max(rn, 1e-5), falloff);
    float twistCurve = falloff < 0.001 ? 1.0 : sk_pow(max(rn, 1e-5), falloff * 0.5);
    float dispMag = amount * refLen * radialCurve;
    float twistRad = radians(twist) * twistCurve;
    vec3 accRgb = vec3(0.0);
    vec3 sumW = vec3(0.0);
    float accA = 0.0;
    float sumWA = 0.0;
    for (int i = 0; i < 11; i++) {
        float u = float(i) * 0.1;
        float t = u * 2.0 - 1.0;
        float ang = twistRad * t;
        float cs = cos(ang);
        float sn = sin(ang);
        vec2 rv = vec2(cs * v.x - sn * v.y, sn * v.x + cs * v.y);
        vec2 dir = rv / max(dist, 1e-4);
        vec2 q = wrapCoord(c + rv + dir * (t * dispMag), size);
        vec4 s = sk_image(q);
        vec3 w = spectralWeight(u);
        float ws = w.r + w.g + w.b;
        accRgb += vec3(s.rgb) * w;
        sumW += w;
        accA += float(s.a) * ws;
        sumWA += ws;
    }
    vec3 outRgb = accRgb / max(sumW, vec3(1e-4));
    float outA = accA / max(sumWA, 1e-4);
    outA = clamp(max(outA, max(outRgb.r, max(outRgb.g, outRgb.b))), 0.0, 1.0);
    vec4 warped = vec4(vec3(clamp(outRgb, 0.0, 1.0)), float(outA));
    return mix(src, warped, float(clamp(mixAmount, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    amount = p_amount;
    twist = degrees(p_twist);
    falloff = p_falloff;
    center = p_center;
    wrap = p_wrap;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
