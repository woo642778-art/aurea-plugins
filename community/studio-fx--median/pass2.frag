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
vec4 sk_med1(vec2 p) { return textureLod(t0_med1, p / aurea.region.zw, 0.0); }
vec2 size;
float radius;
float iterations;
float preserveEdges;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }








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

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    vec3 m1 = toRgb(sk_med1(clamp(coord, vec2(0.5), maxP)));
    vec3 filtered = m1;

    if (iterations > 0.5) {
        float sc = max(pxu(), 1e-4);
        float d = max(radius * sc * 0.92, 0.9);
        vec2 ux = vec2(0.894427, 0.447214) * d;
        vec2 uy = vec2(-0.447214, 0.894427) * d;

        vec3 v0 = toRgb(sk_med1(clamp(coord - ux - uy, vec2(0.5), maxP)));
        vec3 v1 = toRgb(sk_med1(clamp(coord - uy, vec2(0.5), maxP)));
        vec3 v2 = toRgb(sk_med1(clamp(coord + ux - uy, vec2(0.5), maxP)));
        vec3 v3 = toRgb(sk_med1(clamp(coord - ux, vec2(0.5), maxP)));
        vec3 v4 = m1;
        vec3 v5 = toRgb(sk_med1(clamp(coord + ux, vec2(0.5), maxP)));
        vec3 v6 = toRgb(sk_med1(clamp(coord - ux + uy, vec2(0.5), maxP)));
        vec3 v7 = toRgb(sk_med1(clamp(coord + uy, vec2(0.5), maxP)));
        vec3 v8 = toRgb(sk_med1(clamp(coord + ux + uy, vec2(0.5), maxP)));
        filtered = median9(v0, v1, v2, v3, v4, v5, v6, v7, v8);
    }

    float edgeDiff = length(filtered - origRgb);
    float edgeRestore = sk_smoothstep(0.08, 0.34, edgeDiff) * preserveEdges;
    vec3 outRgb = mix(filtered, origRgb, edgeRestore);
    vec3 res = mix(origRgb, outRgb, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * origA), float(clamp(origA, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    radius = p_radius;
    iterations = p_iterations;
    preserveEdges = p_preserveEdges;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
