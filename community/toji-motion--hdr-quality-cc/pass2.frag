// HDR Quality CC - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_fetch(vec2 p) { return textureLod(t0_b0h, p / aurea.region.zw, 0.0); }
vec4 aurea_main(vec2 uv) {
    vec2 c = uv * aurea.region.zw;
    float sigma = max(p_strength, 0.0) * min(aurea.layer.x, aurea.layer.y) * 0.05;
    if (sigma < 0.3) return sk_fetch(c);
    vec4 sum = vec4(0.0);
    float weight = 0.0;
    for (int i = -16; i <= 16; i++) {
        float t = float(i) / 16.0 * 2.6;
        float w = exp(-0.5 * t * t);
        vec2 p = c + vec2(0.0, 1.0) * t * sigma;
        sum += sk_fetch(clamp(p, vec2(0.5), aurea.region.zw - 0.5)) * w;
        weight += w;
    }
    return sum / weight;
}
