// Median Filter - ported to AUREA GLSL from SkSL.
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
vec4 screen;
vec2 size;
float radius;
float iterations;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

vec3 med3(vec3 a, vec3 b, vec3 c) {
    return max(min(a, b), min(max(a, b), c));
}

vec3 median9(vec3 v0, vec3 v1, vec3 v2, vec3 v3, vec3 v4, vec3 v5, vec3 v6, vec3 v7, vec3 v8) {
    vec3 a0 = min(min(v0, v1), v2);
    vec3 a1 = med3(v0, v1, v2);
    vec3 a2 = max(max(v0, v1), v2);

    vec3 b0 = min(min(v3, v4), v5);
    vec3 b1 = med3(v3, v4, v5);
    vec3 b2 = max(max(v3, v4), v5);

    vec3 c0 = min(min(v6, v7), v8);
    vec3 c1 = med3(v6, v7, v8);
    vec3 c2 = max(max(v6, v7), v8);

    vec3 mLo = max(max(a0, b0), c0);
    vec3 mMid = med3(a1, b1, c1);
    vec3 mHi = min(min(a2, b2), c2);
    return med3(mLo, mMid, mHi);
}

vec4 sk_main(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 c4 = sk_image(clamp(coord, vec2(0.5), maxP));
    float a0 = float(c4.a);
    float sc = max(pxu(), 1e-4);
    float d = max(radius * sc * (iterations > 0.5 ? 0.58 : 1.0), 0.75);

    vec3 v0 = toRgb(sk_image(clamp(coord + vec2(-d, -d), vec2(0.5), maxP)));
    vec3 v1 = toRgb(sk_image(clamp(coord + vec2(0.0, -d), vec2(0.5), maxP)));
    vec3 v2 = toRgb(sk_image(clamp(coord + vec2(d, -d), vec2(0.5), maxP)));
    vec3 v3 = toRgb(sk_image(clamp(coord + vec2(-d, 0.0), vec2(0.5), maxP)));
    vec3 v4 = toRgb(c4);
    vec3 v5 = toRgb(sk_image(clamp(coord + vec2(d, 0.0), vec2(0.5), maxP)));
    vec3 v6 = toRgb(sk_image(clamp(coord + vec2(-d, d), vec2(0.5), maxP)));
    vec3 v7 = toRgb(sk_image(clamp(coord + vec2(0.0, d), vec2(0.5), maxP)));
    vec3 v8 = toRgb(sk_image(clamp(coord + vec2(d, d), vec2(0.5), maxP)));

    vec3 m = median9(v0, v1, v2, v3, v4, v5, v6, v7, v8);
    return vec4(vec3(clamp(m, 0.0, 1.0) * a0), float(clamp(a0, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    radius = p_radius;
    iterations = p_iterations;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
