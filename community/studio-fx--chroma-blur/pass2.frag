// Chroma Blur - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 screen;
vec4 sk_blurH(vec2 p) { return textureLod(t0_blurH, p / aurea.region.zw, 0.0); }
vec2 size;
float radius;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float r = max(radius, 0.0) * pxu();
    if (r < 0.15) return sk_blurH(clamp(coord, lo, hi));
    float stepPx = max(r * 0.36, 0.5);
    vec4 sum = vec4(0.0);
    float wSum = 0.0;
    for (int i = -7; i <= 7; i++) {
        float fi = float(i);
        float u = fi * 0.36;
        float w = exp(-0.5 * u * u);
        vec2 p = clamp(coord + vec2(0.0, fi * stepPx), lo, hi);
        sum += vec4(sk_blurH(p)) * w;
        wSum += w;
    }
    return vec4(sum / max(wSum, 1e-4));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    radius = p_radius;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
