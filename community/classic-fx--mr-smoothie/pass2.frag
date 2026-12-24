// Smoothie - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Classic FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 sk_soft(vec2 p) { return textureLod(t0_soft, p / aurea.region.zw, 0.0); }
vec2 size;
float smoothness;
float property;
vec2 sampleA;
vec2 sampleB;
float phase;
float loops;
float blend;
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    vec4 b = sk_soft(coord);
    vec3 c = b.a > 0.0 ? vec3(b.rgb) / float(b.a) : vec3(0.0);
    float v = dot(c, vec3(0.299, 0.587, 0.114));
    if (property > 0.5 && property < 1.5) v = c.r;
    if (property > 1.5 && property < 2.5) v = c.g;
    if (property > 2.5 && property < 3.5) v = c.b;
    if (property > 3.5) v = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    float x = v * loops + phase / 360.0;
    float t = 1.0 - abs(fract(x * 0.5) * 2.0 - 1.0);
    vec4 m = sk_image(clamp(mix(sampleA, sampleB, t) * size, vec2(0.5), size - 0.5));
    vec3 mc = m.a > 0.0 ? vec3(m.rgb) / float(m.a) : vec3(0.0);
    vec3 o = mix(mc, vec3(src.rgb) / float(src.a), blend);
    return vec4(vec3(o * float(src.a)), src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    smoothness = p_smoothness;
    property = p_property;
    sampleA = p_sampleA;
    sampleB = p_sampleB;
    phase = degrees(p_phase);
    loops = p_loops;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
