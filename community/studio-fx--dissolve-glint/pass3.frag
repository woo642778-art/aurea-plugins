// Glint Dissolve - ported to AUREA GLSL from SkSL.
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
vec4 sk_glintMap(vec2 p) { return textureLod(t0_glintMap, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float brightness;
vec4 glintColor;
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
    vec3 gTex = vec3(sk_glintMap(clamp(coord, vec2(0.5), size - 0.5)).rgb);
    float gLum = dot(gTex, vec3(0.333, 0.334, 0.333));
    vec3 tinted = mix(gTex, vec3(gLum), 0.55) * vec3(glintColor.rgb);
    vec3 glintRaw = tinted * (brightness * 2.4 * peak);
    vec3 glintRgb = vec3(1.0) - exp(-glintRaw);
    vec3 basePremul = vec3(src.rgb) * fade;
    float baseA = float(src.a) * fade;
    vec3 combined = clamp(basePremul + glintRgb * (1.0 - basePremul * 0.25), 0.0, 1.0);
    float glintA = max(glintRgb.r, max(glintRgb.g, glintRgb.b));
    float outA = clamp(max(baseA + glintA * (1.0 - baseA), max(combined.r, max(combined.g, combined.b))), 0.0, 1.0);
    vec3 outPremul = min(combined, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    brightness = p_brightness;
    glintColor = p_glintColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
