// Targeting Lightning - ported to AUREA GLSL from SkSL.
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
float pxu() { return max(min(screen.z, screen.w), 1.0) * 8.0 / 1080.0; }
vec2 lumAlpha(vec2 p, vec2 lo, vec2 hi) {
    vec4 s = sk_image(clamp(p, lo, hi));
    float a = float(s.a);
    vec3 col = a > 1e-4 ? vec3(s.rgb) / a : vec3(0.0);
    float l = dot(col, vec3(0.2126, 0.7152, 0.0722));
    return vec2(l, a);
}
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float d = max(1.5, 6.0 * pxu() / 8.0);
    vec2 c0 = lumAlpha(coord, lo, hi);
    vec2 c1 = lumAlpha(coord + vec2(d, 0.0), lo, hi);
    vec2 c2 = lumAlpha(coord - vec2(d, 0.0), lo, hi);
    vec2 c3 = lumAlpha(coord + vec2(0.0, d), lo, hi);
    vec2 c4 = lumAlpha(coord - vec2(0.0, d), lo, hi);
    float avgL = 0.25 * (c1.x + c2.x + c3.x + c4.x);
    float contrast = abs(c0.x - avgL);
    float score = clamp((c0.x * 0.72 + contrast * 1.6) * c0.y, 0.0, 2.0);
    return vec4(float(score), float(c0.x * c0.y), float(c0.y), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
