// Weave Texture - ported to AUREA GLSL from SkSL.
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
float threadWidth;
float angle;
float speed;
vec4 warpColor;
vec4 weftColor;
vec4 bgColor;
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
    vec3 p3 = fract((vec3(p.xyx) + vec3(21.7, 57.3, 21.7)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec2 rot2(vec2 p, float a) {
    float c = cos(a);
    float s = sin(a);
    return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    float sc = max(scale, 1.0);
    float t = time * speed;
    vec2 p = rot2(uv, radians(angle)) * sc + vec2(t * 0.28, -t * 0.14);

    vec2 cell = floor(p);
    vec2 f = fract(p) - 0.5;
    float parity = mod(cell.x + cell.y, 2.0);
    float hw = clamp(threadWidth, 0.25, 0.95) * 0.5;
    float aa = max(sc / m * 1.4, 0.004);
    float shadowEnd = max(hw + 0.005, min(hw + 0.15, 0.5));

    float wy = abs(f.y) / max(hw, 0.05);
    float warpMask = 1.0 - sk_smoothstep(max(hw - aa, 0.0), hw + aa, abs(f.y));
    float warpProf = sqrt(max(1.0 - clamp(wy * wy, 0.0, 1.0), 0.0));
    float warpZ = (parity < 0.5 ? 1.0 : -1.0) * cos(f.x * 3.1415926);
    float warpAO = 0.26 + 0.74 * sk_smoothstep(-0.9, 0.55, warpZ);
    float warpUnder = (parity >= 0.5) ? (0.45 + 0.55 * sk_smoothstep(hw, shadowEnd, abs(f.x))) : 1.0;
    float warpYarn = 0.88 + 0.12 * sin(f.y * 26.0 + p.x * 5.0);
    float warpVar = 0.91 + 0.18 * hash21(vec2(cell.y, 3.7));
    float warpSpec = sk_pow(max(warpProf * (0.5 + 0.5 * warpZ), 1e-5), 6.0) * 0.22;
    vec3 warpCol = vec3(warpColor.rgb) * warpVar * warpYarn * (0.34 + 0.78 * warpProf) * warpAO * warpUnder + vec3(warpSpec);

    float wx = abs(f.x) / max(hw, 0.05);
    float weftMask = 1.0 - sk_smoothstep(max(hw - aa, 0.0), hw + aa, abs(f.x));
    float weftProf = sqrt(max(1.0 - clamp(wx * wx, 0.0, 1.0), 0.0));
    float weftZ = (parity < 0.5 ? -1.0 : 1.0) * cos(f.y * 3.1415926);
    float weftAO = 0.26 + 0.74 * sk_smoothstep(-0.9, 0.55, weftZ);
    float weftUnder = (parity < 0.5) ? (0.45 + 0.55 * sk_smoothstep(hw, shadowEnd, abs(f.y))) : 1.0;
    float weftYarn = 0.88 + 0.12 * sin(f.x * 26.0 + p.y * 5.0);
    float weftVar = 0.91 + 0.18 * hash21(vec2(cell.x, 9.1));
    float weftSpec = sk_pow(max(weftProf * (0.5 + 0.5 * weftZ), 1e-5), 6.0) * 0.22;
    vec3 weftCol = vec3(weftColor.rgb) * weftVar * weftYarn * (0.34 + 0.78 * weftProf) * weftAO * weftUnder + vec3(weftSpec);

    vec3 col = vec3(bgColor.rgb);
    if (parity < 0.5) {
        col = mix(col, weftCol, weftMask);
        col = mix(col, warpCol, warpMask);
    } else {
        col = mix(col, warpCol, warpMask);
        col = mix(col, weftCol, weftMask);
    }
    vec3 texCol = clamp(col, 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    threadWidth = p_threadWidth;
    angle = degrees(p_angle);
    speed = p_speed;
    warpColor = p_warpColor;
    weftColor = p_weftColor;
    bgColor = p_bgColor;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
