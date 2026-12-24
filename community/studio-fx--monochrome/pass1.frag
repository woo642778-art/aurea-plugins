// Monochrome Mixer - ported to AUREA GLSL from SkSL.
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
float redWeight;
float greenWeight;
float blueWeight;
float contrast;
float brightness;
vec4 tintColor;
float tintAmount;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = clamp(float(src.a), 0.0, 1.0);
    if (a <= 1e-5) {
        return vec4(0.0);
    }
    vec3 rgb = vec3(src.rgb) / a;

    float mono = rgb.r * redWeight + rgb.g * greenWeight + rgb.b * blueWeight;
    float tone = clamp((mono - 0.5) * contrast + 0.5 + brightness, 0.0, 1.0);
    vec3 bw = vec3(tone);

    vec3 tCol = clamp(vec3(tintColor.rgb), 0.0, 1.0);
    float tLum = max(dot(tCol, vec3(0.2126, 0.7152, 0.0722)), 1e-4);
    float tMax = max(max(tCol.r, tCol.g), max(tCol.b, 1e-4));
    vec3 midToned = clamp(bw * (tCol / tLum), 0.0, 1.0);
    vec3 hiToned = mix(bw, bw * (tCol / tMax), 0.55);
    vec3 toned = mix(midToned, hiToned, sk_smoothstep(0.45, 1.0, tone));

    vec3 outRgb = mix(bw, toned, tintAmount);
    vec3 res = mix(rgb, outRgb, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    redWeight = p_redWeight;
    greenWeight = p_greenWeight;
    blueWeight = p_blueWeight;
    contrast = p_contrast;
    brightness = p_brightness;
    tintColor = p_tintColor;
    tintAmount = p_tintAmount;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
