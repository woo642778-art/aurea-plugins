// Broadcast Safe Colors - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
float locale;
float how;
float maxIre;
vec4 sk_main(vec2 coord) {
    vec4 s = sk_image(coord);
    if (s.a <= 0.0) return vec4(0.0);
    vec3 c = s.rgb / s.a;
    float Y = dot(c, vec3(0.299, 0.587, 0.114));
    float C = 0.0;
    float setup = 0.0;
    if (locale < 0.5) {
        float I = dot(c, vec3(0.596, -0.274, -0.322));
        float Q = dot(c, vec3(0.211, -0.523, 0.312));
        C = sqrt(I * I + Q * Q);
        setup = 7.5;
    } else {
        float U = 0.492 * (c.b - Y);
        float V = 0.877 * (c.r - Y);
        C = sqrt(U * U + V * V);
        setup = 0.0;
    }
    float scale = 100.0 - setup;
    float peak = setup + scale * (Y + C);
    bool unsafe = peak > maxIre;
    if (how > 2.5) return unsafe ? vec4(s) : vec4(0.0);
    if (how > 1.5) return unsafe ? vec4(0.0) : vec4(s);
    if (!unsafe) return vec4(s);
    float lim = (maxIre - setup) / scale;
    if (how < 0.5) c *= lim / max(Y + C, 1e-4);
    else c = Y + (c - Y) * clamp((lim - Y) / max(C, 1e-4), 0.0, 1.0);
    return vec4(clamp(c, 0.0, 1.0) * s.a, s.a);
}

vec4 aurea_main(vec2 uv) {
    locale = p_locale;
    how = p_how;
    maxIre = p_maxIre;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
