// Edge Lightning - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 screen;
vec4 sk_edgeField(vec2 p) { return textureLod(t0_edgeField, p / aurea.region.zw, 0.0); }
vec2 size;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float d = max(1.5, 4.5 * pxu() / 4.0);
    vec4 best = sk_edgeField(clamp(coord, lo, hi));
    for (int gy = -1; gy <= 1; gy++) {
        for (int gx = -1; gx <= 1; gx++) {
            if (gx == 0 && gy == 0) continue;
            vec2 sp = clamp(coord + vec2(float(gx), float(gy)) * d, lo, hi);
            vec4 c = sk_edgeField(sp);
            if (c.r > best.r) {
                best = c;
            }
        }
    }
    return vec4(best.r, best.g, best.b, float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
