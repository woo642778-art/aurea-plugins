// Organic Grain - ported to AUREA GLSL from SkSL.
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
float time;
float intensity;
float grainSize;
float colorGrain;
float softness;
float shadowBoost;
float speed;
float seed;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash12(i);
    float b = hash12(i + vec2(1.0, 0.0));
    float c = hash12(i + vec2(0.0, 1.0));
    float d = hash12(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}
float halide(vec2 p, float soft, vec2 off) {
    vec2 p1 = p * 0.55 + off;
    vec2 p2 = vec2(p.x * 0.8 - p.y * 0.6, p.x * 0.6 + p.y * 0.8) * 1.15 + off * 1.37 + vec2(19.3, 47.1);
    vec2 p3 = vec2(p.x * 0.87 + p.y * 0.49, -p.x * 0.49 + p.y * 0.87) * 2.25 + off * 0.73 + vec2(83.7, 11.9);
    float o1 = vnoise(p1) - 0.5;
    float o2 = vnoise(p2) - 0.5;
    float o3 = vnoise(p3) - 0.5;
    float wCoarse = mix(0.28, 0.62, soft);
    float wFine = mix(0.36, 0.08, soft);
    float wMed = 1.0 - wCoarse - wFine;
    float g = o1 * wCoarse + o2 * wMed + o3 * wFine;
    return g * 1.95;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    vec3 rgb = vec3(src.rgb) / a;
    float lum = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    float frame = speed > 0.01 ? floor(time * speed) : 0.0;
    float fSeed = frame + seed * 13.7;
    vec2 off = vec2(fract(fSeed * 0.381966) * 313.0, fract(fSeed * 0.618034) * 277.0);
    float gPx = max(grainSize, 0.4) * max(pxu(), 0.001);
    vec2 p = coord / gPx;
    float soft = clamp(softness, 0.0, 1.0);
    float gMono = halide(p, soft, off);
    float gR = halide(p * 1.03 + vec2(7.1, 3.3), soft, off + vec2(41.0, 19.0));
    float gG = halide(p * 0.98 + vec2(13.7, 9.2), soft, off + vec2(89.0, 53.0));
    float gB = halide(p * 0.86 + vec2(21.4, 5.8), soft, off + vec2(131.0, 97.0));
    vec3 gVec = mix(vec3(gMono), vec3(gR, gG, gB), clamp(colorGrain, 0.0, 1.0));
    float shadowPow = mix(0.85, 0.38, clamp(shadowBoost, 0.0, 1.0));
    float response = sk_pow(max(lum, 1e-5), shadowPow) * sk_pow(max(1.0 - lum, 1e-5), 1.1) * 2.4;
    float lumMask = clamp(0.28 + response * 0.92, 0.25, 1.25);
    vec3 outRgb = clamp(rgb + gVec * max(intensity, 0.0) * 0.88 * lumMask, 0.0, 1.0);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    intensity = p_intensity;
    grainSize = p_grainSize;
    colorGrain = p_colorGrain;
    softness = p_softness;
    shadowBoost = p_shadowBoost;
    speed = p_speed;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
