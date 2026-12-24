// Zebra Contours - ported to AUREA GLSL from SkSL.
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
vec4 sk_lumaSmooth(vec2 p) { return textureLod(t0_lumaSmooth, p / aurea.region.zw, 0.0); }
vec2 size;
float frequency;
float smoothness;
float phase;
float sharpness;
float spatialWave;
float angle;
vec4 color1;
vec4 color2;
float amount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }













float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    float a = float(src.a);
    vec3 c = clamp(vec3(src.rgb) / max(a, 1e-5), 0.0, 1.0);
    float lRaw = dot(c, vec3(0.2126, 0.7152, 0.0722));
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float dp = max(pxu(), 0.5);
    float lSm = float(sk_lumaSmooth(clamp(coord, lo, hi)).r);
    float lSmX = float(sk_lumaSmooth(clamp(coord + vec2(dp, 0.0), lo, hi)).r);
    float lSmY = float(sk_lumaSmooth(clamp(coord + vec2(0.0, dp), lo, hi)).r);
    float smMix = sk_smoothstep(0.0, 2.0, max(smoothness, 0.0));
    float l = mix(lRaw, lSm, smMix);
    float rad = radians(angle);
    float minDim = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - size * 0.5) / minDim;
    vec2 waveDir = vec2(cos(rad), sin(rad));
    float proj = dot(uv, waveDir);
    float arg = (l * frequency + proj * spatialWave + phase) * 6.2831853;
    float wave = 0.5 + 0.5 * sin(arg);
    vec2 gradL = vec2(lSmX - lSm, lSmY - lSm) / dp;
    vec2 gradArg = (gradL * frequency + (waveDir / minDim) * spatialWave) * 6.2831853;
    float aa = clamp(length(gradArg) * dp * 0.55, 0.0, 0.45);
    float edge = max(mix(0.48, 0.02, clamp(sharpness, 0.0, 1.0)), aa);
    float band = sk_smoothstep(0.5 - edge, 0.5 + edge, wave);
    vec3 zebra = mix(vec3(color1.rgb), vec3(color2.rgb), band);
    vec3 rgb = mix(c, zebra, clamp(amount, 0.0, 1.0));
    return vec4(vec3(clamp(rgb, 0.0, 1.0) * a), src.a);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    frequency = p_frequency;
    smoothness = p_smoothness;
    phase = p_phase;
    sharpness = p_sharpness;
    spatialWave = p_spatialWave;
    angle = degrees(p_angle);
    color1 = p_color1;
    color2 = p_color2;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
