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
vec4 screen;
vec2 size;
float smoothness;
vec4 sk_main(vec2 coord) {
    float r = smoothness * max(min(screen.z, screen.w), 1.0) / 1080.0;
    if (r < 0.5) return sk_image(coord);
    vec4 sum = vec4(0.0);
    float tw = 0.0;
    for (int i = 0; i < 25; i++) {
        float k = sqrt((float(i) + 0.5) / 25.0);
        float a = float(i) * 2.3999632;
        float w = exp(-2.5 * k * k);
        sum += sk_image(clamp(coord + vec2(cos(a), sin(a)) * k * r, vec2(0.5), size - 0.5)) * float(w);
        tw += w;
    }
    return sum / float(tw);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    smoothness = p_smoothness;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
