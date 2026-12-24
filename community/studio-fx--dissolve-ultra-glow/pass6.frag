// Ultra Glow Dissolve - ported to AUREA GLSL from SkSL.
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
vec4 sk_coreV(vec2 p) { return textureLod(t0_coreV, p / aurea.region.zw, 0.0); }
vec4 sk_atmoV(vec2 p) { return textureLod(t0_atmoV, p / aurea.region.zw, 0.0); }
vec2 size;
float completion;
float brightness;
vec4 coreColor;
vec4 atmosphereColor;
float fringe;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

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
    vec3 coreTex = vec3(sk_coreV(clamp(coord, vec2(0.5), size - 0.5)).rgb);
    vec2 radial = (coord - size * 0.5) / max(length(size * 0.5), 1.0);
    vec2 shift = radial * (fringe * 16.0 * pxu() * peak);
    vec3 atmoR = vec3(sk_atmoV(clamp(coord + shift, vec2(0.5), size - 0.5)).rgb);
    vec3 atmoG = vec3(sk_atmoV(clamp(coord, vec2(0.5), size - 0.5)).rgb);
    vec3 atmoB = vec3(sk_atmoV(clamp(coord - shift, vec2(0.5), size - 0.5)).rgb);
    vec3 atmoTex = vec3(atmoR.r, atmoG.g, atmoB.b);
    float coreLum = dot(coreTex, vec3(0.3, 0.59, 0.11));
    vec3 coreGlow = mix(coreTex, vec3(coreLum), 0.4) * vec3(coreColor.rgb) * 1.45;
    vec3 atmoGlow = atmoTex * vec3(atmosphereColor.rgb) * 1.35;
    vec3 totalRaw = (coreGlow + atmoGlow) * (brightness * 1.35 * peak);
    vec3 ultraRgb = vec3(1.0) - exp(-totalRaw * 1.15);
    vec3 basePremul = vec3(src.rgb) * fade;
    float baseA = float(src.a) * fade;
    vec3 compressedBase = basePremul / (vec3(1.0) + ultraRgb * 0.35);
    vec3 combined = clamp(compressedBase + ultraRgb, 0.0, 1.0);
    float glowA = max(ultraRgb.r, max(ultraRgb.g, ultraRgb.b));
    float outA = clamp(max(baseA + glowA * (1.0 - baseA), max(combined.r, max(combined.g, combined.b))), 0.0, 1.0);
    vec3 outPremul = min(combined, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    brightness = p_brightness;
    coreColor = p_coreColor;
    atmosphereColor = p_atmosphereColor;
    fringe = p_fringe;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
