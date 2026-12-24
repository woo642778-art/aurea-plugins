// Key Spill Cleaner - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_fetch(vec2 p) { return textureLod(blurredh, p / aurea.region.zw, 0.0); }
vec4 aurea_main(vec2 uv) {
    vec2 c = uv * aurea.region.zw;
    float sigma = max(p_blur, 0.0) / 3.0;
    if (sigma < 0.05) return sk_fetch(c);
    int n = int(clamp(ceil(sigma * 3.0), 1.0, 40.0));
    float spacing = max(sigma * 3.0 / float(n), 1.0);
    vec4 sum = vec4(0.0);
    float weight = 0.0;
    for (int i = -n; i <= n; i++) {
        float o = float(i) * spacing;
        float w = exp(-0.5 * o * o / (sigma * sigma));
        sum += sk_fetch(c + vec2(0.0, 1.0) * o) * w;
        weight += w;
    }
    return sum / weight;
}
