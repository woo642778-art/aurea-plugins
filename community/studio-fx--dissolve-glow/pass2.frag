// Glow Dissolve - ported to AUREA GLSL from SkSL.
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
vec4 sk_brights(vec2 p) { return textureLod(t0_brights, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float glowWidth;
float pxu() { return max(min(screen.z, screen.w), 1.0) * 4.0 / 1080.0; }

vec4 sk_main(vec2 coord) {
    if (completion <= 0.001 || completion >= 0.999) {
        return vec4(0.0, 0.0, 0.0, 1.0);
    }
    float t = clamp(completion, 0.0, 1.0);
    float peak = sin(t * 3.14159265);
    float stepPx = glowWidth * peak * pxu() * 0.25 / 6.0;
    vec3 sum = vec3(0.0);
    float wSum = 0.0;
    for (int i = -6; i <= 6; i++) {
        float fi = float(i);
        float w = exp(-0.125 * fi * fi);
        vec2 p = clamp(coord + vec2(fi * stepPx, 0.0), vec2(0.5), size - 0.5);
        sum += vec3(sk_brights(p).rgb) * w;
        wSum += w;
    }
    return vec4(vec3(clamp(sum / max(wSum, 1e-5), 0.0, 1.0)), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    glowWidth = p_glowWidth;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
