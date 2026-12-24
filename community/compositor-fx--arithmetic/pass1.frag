// Channel Arithmetic - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
float op;
float red;
float green;
float blue;
float clipResult;
float bitop(float a, float b, float op) {
    float r = 0.0;
    float p = 1.0;
    for (int i = 0; i < 8; i++) {
        float x = mod(floor(a / p), 2.0);
        float y = mod(floor(b / p), 2.0);
        float bit = op < 0.5 ? x * y : (op < 1.5 ? max(x, y) : abs(x - y));
        r += bit * p;
        p *= 2.0;
    }
    return r;
}
float arith(float v, float kv) {
    float k = kv / 255.0;
    if (op < 2.5) return bitop(floor(v * 255.0 + 0.5), floor(kv + 0.5), op) / 255.0;
    if (op < 3.5) return v + k;
    if (op < 4.5) return v - k;
    if (op < 5.5) return abs(v - k);
    if (op < 6.5) return min(v, k);
    if (op < 7.5) return max(v, k);
    if (op < 8.5) return v > k ? 0.0 : v;
    if (op < 9.5) return v < k ? 0.0 : v;
    if (op < 10.5) return v >= k ? 1.0 : 0.0;
    if (op < 11.5) return v * k;
    return 1.0 - (1.0 - v) * (1.0 - k);
}
float fin(float v) { return clipResult > 0.5 ? clamp(v, 0.0, 1.0) : fract(v + 2.0) ; }
vec4 sk_main(vec2 coord) {
    vec4 s = sk_image(coord);
    if (s.a <= 0.0) return vec4(0.0);
    vec3 c = s.rgb / s.a;
    vec3 r = vec3(fin(arith(c.r, red)), fin(arith(c.g, green)), fin(arith(c.b, blue)));
    return vec4(r * s.a, s.a);
}

vec4 aurea_main(vec2 uv) {
    op = p_op;
    red = p_red;
    green = p_green;
    blue = p_blue;
    clipResult = p_clipResult;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
