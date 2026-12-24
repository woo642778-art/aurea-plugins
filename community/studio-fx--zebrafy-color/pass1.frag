// Chroma Zebra Contours - ported to AUREA GLSL from SkSL.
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
float smoothness;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float lumAt(vec2 p, vec2 lo, vec2 hi) {
    vec4 c = sk_image(clamp(p, lo, hi));
    float a = float(c.a);
    vec3 rgb = a > 1e-4 ? clamp(vec3(c.rgb) / a, 0.0, 1.0) : vec3(0.0);
    return dot(rgb, vec3(0.2126, 0.7152, 0.0722));
}
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float sig = max(smoothness * pxu(), 0.5);
    float stepPx = sig * 0.45;
    float sum = 0.0;
    float wSum = 0.0;
    for (int i = -6; i <= 6; i++) {
        float fi = float(i);
        float u = fi * 0.45;
        float w = exp(-0.5 * u * u);
        sum += lumAt(coord + vec2(fi * stepPx, 0.0), lo, hi) * w;
        wSum += w;
    }
    float v = sum / max(wSum, 1e-4);
    return vec4(float(v), float(v), float(v), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    smoothness = p_smoothness;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
