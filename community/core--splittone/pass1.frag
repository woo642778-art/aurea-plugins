// Hot Color - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec2 size;
float time;
float shadowHue;
float shadowAmount;
float highlightHue;
float highlightAmount;
float shadowLevel;
float highlightLevel;
float style;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec3 chroma(float hue) {
    vec3 k = clamp(abs(fract(hue / 360.0 + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
    return k - luma(k);
}
vec3 chroma6(float hue) {
    vec3 k = clamp(abs(fract(hue / 360.0 + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
    return k - dot(k, vec3(0.299, 0.587, 0.114));
}
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    if (c.a <= 0.0) return c;
    vec3 base = vec3(c.rgb) / float(c.a);
    if (style > 0.5) {
        float g = clamp(dot(base, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
        g = sk_pow(g, 1.0 / max(1.0 + shadowLevel, 0.05));
        float from = 0.5 + 0.5 * highlightLevel;
        float w = clamp((g - from) / max(1.0 - from, 0.001), 0.0, 1.0);
        vec3 tone = (1.0 - w) * shadowAmount * chroma6(shadowHue) + w * highlightAmount * chroma6(highlightHue);
        vec3 mapped = g + mix(g, min(g, 8.0 * (1.0 - g)), clamp(shadowAmount, 0.0, 1.0)) * tone;
        return vec4(vec3(clamp(mapped, 0.0, 1.0)) * c.a, c.a);
    }
    float l = luma(base);
    float reach = 2.0 * min(l, 1.0 - l);
    vec3 dark = clamp(l + chroma(shadowHue) * reach, 0.0, 1.0);
    vec3 light = clamp(l + chroma(highlightHue) * reach, 0.0, 1.0);
    vec3 rgb = mix(base, dark, clamp(shadowAmount, 0.0, 1.0) * (1.0 - l));
    rgb = mix(rgb, light, clamp(highlightAmount, 0.0, 1.0) * l);
    return vec4(vec3(clamp(rgb, 0.0, 1.0)) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    shadowHue = degrees(p_shadowHue);
    shadowAmount = p_shadowAmount;
    highlightHue = degrees(p_highlightHue);
    highlightAmount = p_highlightAmount;
    shadowLevel = p_shadowLevel;
    highlightLevel = p_highlightLevel;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
