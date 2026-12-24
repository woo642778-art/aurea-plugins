// Glowing Edges - ported to AUREA GLSL from SkSL.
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
vec4 sk_edges(vec2 p) { return textureLod(t0_edges, p / aurea.region.zw, 0.0); }
vec4 sk_halo(vec2 p) { return textureLod(t0_halo, p / aurea.region.zw, 0.0); }
vec2 size;
float brightness;
float bgBrightness;
vec4 color;
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 p = clamp(coord, vec2(0.5), max(size - vec2(0.5), vec2(0.5)));
    vec3 crisp = vec3(sk_edges(p).rgb);
    vec3 wide = vec3(sk_halo(p).rgb);
    vec3 tint = vec3(color.rgb);
    vec3 coreCol = mix(tint, vec3(1.0), 0.42);
    vec3 neon = (coreCol * crisp * 1.15 + tint * wide * 1.65) * brightness;
    vec3 lit = 1.0 - exp(-max(neon, vec3(0.0)) * 1.15);
    float bg = clamp(bgBrightness, 0.0, 1.0);
    vec3 bgPremul = vec3(src.rgb) * bg;
    float peak = max(lit.r, max(lit.g, lit.b));
    float outA = clamp(float(src.a) + peak * (1.0 - float(src.a)), 0.0, 1.0);
    vec3 outRgb = bgPremul + lit * (1.0 - bgPremul);
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    brightness = p_brightness;
    bgBrightness = p_bgBrightness;
    color = p_color;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
