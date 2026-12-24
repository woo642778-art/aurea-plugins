// Smooth Dissolve - ported to AUREA GLSL from SkSL.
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
float completion;
float curve;
float gamma;
float flashPeak;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }






vec4 sk_main(vec2 coord) {
    if (completion <= 0.001) {
        return sk_image(coord);
    }
    if (completion >= 0.999) {
        return vec4(0.0);
    }
    float t = clamp(completion, 0.0, 1.0);
    float peak = sin(t * 3.14159265);
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) {
        return vec4(0.0);
    }
    vec3 rgb = clamp(vec3(src.rgb) / a, 0.0, 1.0);
    float s = t * t * (3.0 - 2.0 * t);
    float g = max(gamma, 0.1);
    float invG = 1.0 / g;
    float vis = 1.0 - s;
    vec3 col = rgb;
    if (curve < 0.5) {
        vis = sk_pow(max(1.0 - s, 1e-5), invG);
        col = sk_pow(max(rgb, vec3(1e-5)), vec3(mix(1.0, g, peak * 0.25)));
    } else if (curve < 1.5) {
        vis = sk_pow(max(1.0 - t, 1e-5), invG);
    } else if (curve < 2.5) {
        vec3 lin = sk_pow(max(rgb, vec3(1e-5)), vec3(g));
        vec3 faded = lin * (1.0 - s);
        col = sk_pow(max(faded, vec3(1e-5)), vec3(invG));
        float lum = dot(rgb, vec3(0.299, 0.587, 0.114));
        vis = sk_pow(max(1.0 - s, 1e-5), mix(1.0 + 0.35 * g, max(0.45, 1.0 - 0.25 * g), lum));
    } else {
        vis = sk_pow(max(1.0 - s, 1e-5), invG);
        float boost = peak * (0.75 + flashPeak * 1.4);
        col = rgb * (1.0 + boost) + vec3(peak * (0.28 + flashPeak * 0.45));
    }
    float lumC = dot(col, vec3(0.299, 0.587, 0.114));
    float lift = flashPeak * peak;
    col = col * (1.0 + lift * 0.85) + vec3(lift * 0.22 * (0.4 + 0.6 * lumC));
    col = clamp(col, 0.0, 1.0);
    float outA = clamp(a * vis, 0.0, 1.0);
    vec3 outPremul = min(col * outA, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    completion = p_completion;
    curve = p_curve;
    gamma = p_gamma;
    flashPeak = p_flashPeak;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
