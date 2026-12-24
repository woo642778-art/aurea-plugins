// Simple Blur - ported to AUREA GLSL from SkSL.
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
vec4 screen;
vec2 size;
float blurriness;
float dimensions;
float repeatEdges;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 tap(vec2 p) {
    if (repeatEdges > 0.5) return sk_image(clamp(p, vec2(0.5), size - 0.5));
    if (p.x < 0.0 || p.x > size.x) return vec4(0.0);
    return sk_image(p);
}
vec4 sk_main(vec2 coord) {
    float r = blurriness * pxu();
    if (dimensions > 1.5 || r < 0.5) return tap(coord);
    vec4 sum = vec4(0.0);
    float tw = 0.0;
    for (int i = 0; i < 32; i++) {
        float x = (float(i) + 0.5) / 16.0 - 1.0;
        float w = exp(-4.5 * x * x);
        sum += vec4(tap(coord + vec2(x * r, 0.0))) * w;
        tw += w;
    }
    return vec4(sum / tw);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    blurriness = p_blurriness;
    dimensions = p_dimensions;
    repeatEdges = p_repeatEdges;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
