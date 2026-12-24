// Skin Beauty Smooth - ported to AUREA GLSL from SkSL.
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
float smoothRadius;
float edgeThreshold;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    vec4 c = vec4(sk_image(coord));
    float ca = clamp(c.a, 0.0, 1.0);
    if (ca < 1e-5) {
        return vec4(0.0);
    }
    vec3 cRgb = clamp(c.rgb / ca, 0.0, 1.0);
    float rPx = smoothRadius * pxu();
    if (rPx < 0.05) {
        return vec4(cRgb * ca, ca);
    }
    float stepX = rPx / 6.0;
    float invTwoRSq = 1.0 / max(2.0 * edgeThreshold * edgeThreshold, 1e-4);
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    vec3 sum = vec3(0.0);
    float wSum = 0.0;
    for (int i = -7; i <= 7; i++) {
        float fi = float(i);
        vec2 p = clamp(coord + vec2(fi * stepX, 0.0), vec2(0.5), maxC);
        vec4 s = vec4(sk_image(p));
        float sa = clamp(s.a, 0.0, 1.0);
        vec3 sRgb = sa > 1e-5 ? clamp(s.rgb / sa, 0.0, 1.0) : cRgb;
        vec3 d = sRgb - cRgb;
        float wSpat = exp(-0.085 * fi * fi);
        float wRange = exp(-dot(d, d) * invTwoRSq);
        float w = wSpat * wRange * sa;
        sum += sRgb * w;
        wSum += w;
    }
    vec3 outRgb = wSum > 1e-5 ? clamp(sum / wSum, 0.0, 1.0) : cRgb;
    return vec4(outRgb * ca, ca);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    smoothRadius = p_smoothRadius;
    edgeThreshold = p_edgeThreshold;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
