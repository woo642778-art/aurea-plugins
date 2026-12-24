// Film Stock - ported to AUREA GLSL from SkSL.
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
vec4 sk_soft(vec2 p) { return textureLod(t0_soft, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
float exposure;
float contrast;
float halation;
float warmth;
float grain;
float vignette;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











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
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    float gain = exp2(exposure);
    vec3 c = vec3(src.rgb) / a * gain;
    c = c / (1.0 + max(c - 0.8, 0.0) * 0.65);
    c = clamp(c, 0.0, 1.0);
    vec4 s = sk_soft(coord);
    float sa = float(s.a);
    vec3 softRgb = sa > 1e-5 ? (vec3(s.rgb) / sa * gain) : vec3(0.0);
    float softLum = dot(softRgb, vec3(0.2126, 0.7152, 0.0722));
    float curLum = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float haloAmt = sk_smoothstep(0.52, 1.15, softLum) * max(halation, 0.0);
    float fringe = sk_smoothstep(0.45, 1.1, max(softLum - curLum * 0.55, 0.0)) * max(halation, 0.0);
    vec3 haloCol = vec3(1.0, 0.26, 0.04) * (haloAmt * 0.42 + fringe * 0.55);
    c = 1.0 - (1.0 - c) * (1.0 - clamp(haloCol, 0.0, 0.92));
    vec3 sCurve = c * c * (3.0 - 2.0 * c);
    float kCon = clamp(contrast, 0.0, 1.0);
    c = mix(c, sCurve, kCon * 0.65);
    c = mix(vec3(0.018, 0.02, 0.025), c, 1.0 - 0.04 * kCon);
    float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
    vec3 shTint = vec3(0.95 - warmth * 0.08, 0.99, 1.05 - warmth * 0.08);
    vec3 hiTint = vec3(1.03 + warmth * 0.12, 1.01 + warmth * 0.03, 0.95 - warmth * 0.12);
    c *= mix(shTint, hiTint, sk_smoothstep(0.15, 0.85, lum));
    float frame = floor(time * 24.0);
    vec2 gp = coord / max(pxu(), 0.001);
    vec2 off = vec2(fract(frame * 0.371) * 197.0, fract(frame * 0.619) * 241.0);
    float gFine = hash12(floor(gp * 0.85) + off) - 0.5;
    float gMed = vnoise(gp * 0.35 + off) - 0.5;
    float gChrom = hash12(floor(gp * 0.6) + off + vec2(71.0, 13.0)) - 0.5;
    float gMask = 0.25 + 0.75 * clamp(4.0 * lum * (1.0 - lum), 0.0, 1.0);
    vec3 gVec = vec3(gFine * 0.65 + gMed * 0.55) + vec3(gChrom, -gChrom * 0.5, -gChrom * 0.5) * 0.25;
    c += gVec * max(grain, 0.0) * gMask;
    vec2 uv = coord / max(size, vec2(1.0)) - 0.5;
    float vig = 1.0 - sk_smoothstep(0.16, 0.78, length(uv)) * clamp(vignette, 0.0, 1.0) * 0.88;
    c *= vig;
    c = clamp(c, 0.0, 1.0);
    return vec4(vec3(c * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    exposure = p_exposure;
    contrast = p_contrast;
    halation = p_halation;
    warmth = p_warmth;
    grain = p_grain;
    vignette = p_vignette;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
