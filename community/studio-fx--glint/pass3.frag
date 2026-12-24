// Star Glint - ported to AUREA GLSL from SkSL.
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
vec4 sk_glintMap(vec2 p) { return textureLod(t0_glintMap, p / aurea.region.zw, 0.0); }
vec2 size;
float brightness;
vec4 color;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float d = max(1.2 * pxu(), 0.5);
    vec3 g0 = vec3(sk_glintMap(clamp(coord, lo, hi)).rgb);
    vec3 g1 = vec3(sk_glintMap(clamp(coord + vec2(d, 0.0), lo, hi)).rgb);
    vec3 g2 = vec3(sk_glintMap(clamp(coord - vec2(d, 0.0), lo, hi)).rgb);
    vec3 g3 = vec3(sk_glintMap(clamp(coord + vec2(0.0, d), lo, hi)).rgb);
    vec3 g4 = vec3(sk_glintMap(clamp(coord - vec2(0.0, d), lo, hi)).rgb);
    vec3 glint = (g0 * 0.4 + (g1 + g2 + g3 + g4) * 0.15) * vec3(color.rgb) * brightness;
    vec3 lit = 1.0 - exp(-max(glint, vec3(0.0)) * 1.15);
    float peak = max(lit.r, max(lit.g, lit.b));
    float outA = clamp(float(src.a) + peak * (1.0 - float(src.a)), 0.0, 1.0);
    vec3 outRgb = vec3(src.rgb) + lit * (1.0 - vec3(src.rgb));
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    brightness = p_brightness;
    color = p_color;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
