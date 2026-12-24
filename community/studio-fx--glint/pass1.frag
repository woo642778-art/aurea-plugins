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
vec2 size;
float threshold;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec3 hiAt(vec2 p, vec2 lo, vec2 hi, float thresh) {
    vec4 s = sk_image(clamp(p, lo, hi));
    float a = float(s.a);
    vec3 col = a > 1e-4 ? vec3(s.rgb) / a : vec3(0.0);
    float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
    float knee = 0.2;
    float soft = clamp(luma - thresh + knee, 0.0, 2.0 * knee);
    soft = (soft * soft) / max(4.0 * knee, 1e-4);
    float excess = max(luma - thresh, soft) / max(1.0 - thresh, 0.15);
    return col * clamp(excess, 0.0, 2.5) * a;
}
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float d = max(1.0, 1.5 * pxu() / 4.0);
    vec3 c0 = hiAt(coord, lo, hi, threshold);
    vec3 c1 = hiAt(coord + vec2(d, 0.0), lo, hi, threshold);
    vec3 c2 = hiAt(coord - vec2(d, 0.0), lo, hi, threshold);
    vec3 c3 = hiAt(coord + vec2(0.0, d), lo, hi, threshold);
    vec3 c4 = hiAt(coord - vec2(0.0, d), lo, hi, threshold);
    vec3 outC = c0 * 0.4 + (c1 + c2 + c3 + c4) * 0.15;
    return vec4(vec3(outC), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    threshold = p_threshold;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
