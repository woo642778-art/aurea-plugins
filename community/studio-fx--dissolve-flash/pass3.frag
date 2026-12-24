// Flash Dissolve - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec2 size;
vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 sk_bloom(vec2 p) { return textureLod(t0_bloom, p / aurea.region.zw, 0.0); }
float completion;
float brightness;
vec4 flashColor;
float sharpness;
float exposure;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









vec4 wholePicture(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    float d = (t - 0.5) / max(sharpness, 0.06);
    float bell = exp(-d * d) * sk_smoothstep(0.0, 0.08, t) * sk_smoothstep(1.0, 0.92, t);
    vec4 src = sk_image(coord);
    vec4 blm = sk_bloom(coord);
    float srcA = float(src.a);
    vec3 rgb = srcA > 1e-4 ? vec3(src.rgb) / srcA : vec3(0.0);
    vec3 fc = vec3(flashColor.rgb);
    float br = max(brightness, 0.0);
    float expGain = 1.0 + max(exposure, 0.0) * bell * 1.45;
    vec3 overExp = rgb * expGain;
    vec3 blmRgb = vec3(blm.rgb) * fc * (br * 1.25);
    vec3 veil = fc * (br * bell * 0.36);
    vec3 lit = overExp + blmRgb + veil;
    vec3 toned = vec3(1.0) - exp(-lit * 1.08);
    vec3 finalRgb = mix(rgb, toned, clamp(bell * 1.2, 0.0, 1.0));
    float baseFade = 1.0 - sk_smoothstep(0.28, 0.96, t);
    float bloomA = clamp(float(blm.a) * br * 0.55 + srcA * bell * 0.42, 0.0, 1.0) * (1.0 - sk_smoothstep(0.68, 0.99, t));
    float outA = clamp(max(srcA * baseFade, bloomA), 0.0, 1.0);
    return vec4(vec3(clamp(finalRgb, 0.0, 1.0) * outA), float(outA));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    brightness = p_brightness;
    flashColor = p_flashColor;
    sharpness = p_sharpness;
    exposure = p_exposure;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
