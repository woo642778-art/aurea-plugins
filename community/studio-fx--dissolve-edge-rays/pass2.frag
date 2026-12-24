// Edge Rays Dissolve - ported to AUREA GLSL from SkSL.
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
vec2 size;
float completion;
vec2 center;
float rayLength;
float brightness;
vec4 rayColor;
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
    float s = t * t * (3.0 - 2.0 * t);
    float fade = 1.0 - s;
    vec4 src = sk_image(coord);
    vec2 centerPx = center * size;
    vec2 toOuter = coord - centerPx;
    float span = rayLength * 0.72 * peak;
    vec3 accum = vec3(0.0);
    float wSum = 0.0;
    for (int i = 0; i < 24; i++) {
        float frac = float(i) / 23.0;
        vec2 sp = coord - toOuter * (frac * span);
        vec2 spClamped = clamp(sp, vec2(0.5), size - 0.5);
        float w = sk_pow(max(1.0 - frac * 0.92, 1e-5), 1.5);
        accum += vec3(sk_edges(spClamped).rgb) * w;
        wSum += w;
    }
    accum /= max(wSum, 1e-5);
    vec3 rayRgb = accum * vec3(rayColor.rgb) * (brightness * 2.2 * peak);
    vec3 softRay = vec3(1.0) - exp(-rayRgb);
    vec3 basePremul = vec3(src.rgb) * fade;
    float baseA = float(src.a) * fade;
    vec3 combined = clamp(basePremul + softRay * (1.0 - basePremul * 0.35), 0.0, 1.0);
    float rayMax = max(softRay.r, max(softRay.g, softRay.b));
    float neededA = max(combined.r, max(combined.g, combined.b));
    float outA = clamp(max(baseA + rayMax * (1.0 - baseA), neededA), 0.0, 1.0);
    vec3 outPremul = min(combined, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    center = p_center;
    rayLength = p_rayLength;
    brightness = p_brightness;
    rayColor = p_rayColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
