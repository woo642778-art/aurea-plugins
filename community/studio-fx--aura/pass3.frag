// Energy Aura - ported to AUREA GLSL from SkSL.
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
vec4 sk_auraField(vec2 p) { return textureLod(t0_auraField, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
float brightness;
float turbulence;
float speed;
float flicker;
float seed;
vec4 innerColor;
vec4 outerColor;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }












float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float fbm(vec2 p) {
    float v = 0.0;
    float amp = 0.55;
    for (int i = 0; i < 3; i++) {
        v += amp * vnoise(p);
        p = p * 2.07 + vec2(11.3, 27.9);
        amp *= 0.5;
    }
    return v;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    vec4 af = sk_auraField(clamp(coord, lo, hi));
    float srcA = float(src.a);
    float srcLum = srcA > 1e-4 ? dot(vec3(src.rgb) / srcA, vec3(0.2126, 0.7152, 0.0722)) : 0.0;
    vec2 fCoord = coord / max(20.0 * pxu(), 1.0) + vec2(seed * 3.1, time * speed * 1.45 + seed * 1.7);
    float n1 = fbm(fCoord);
    float n2 = fbm(fCoord * 1.9 + vec2(n1 * 2.2, time * speed * 0.9));
    float flameMod = mix(1.0, 0.3 + 1.3 * n2, turbulence * 0.9);
    float tight = float(af.r);
    float wide = sk_pow(max(float(af.g), 1e-5), 1.15) * step(1e-4, float(af.g)) * flameMod;
    float coreEdge = float(af.b);
    float interiorKeep = mix(1.0, 0.28, sk_smoothstep(0.32, 0.87, srcLum) * (1.0 - coreEdge * 0.5));
    float flick = 1.0 + flicker * 0.35 * (sin(time * (10.5 + speed * 3.2) + seed * 4.3) * 0.6 + sin(time * 24.3 + seed * 11.7) * 0.4);
    float outerAmt = wide * 1.15 * interiorKeep;
    float innerAmt = (tight * 0.45 + coreEdge * 0.32) * mix(1.0, 0.72 + 0.56 * n1, turbulence * 0.6) * (0.45 + 0.55 * interiorKeep);
    vec3 auraCol = (vec3(outerColor.rgb) * outerAmt + vec3(innerColor.rgb) * innerAmt) * brightness * flick;
    vec3 glow = 1.0 - exp(-max(auraCol, vec3(0.0)) * 0.95);
    float peak = max(glow.r, max(glow.g, glow.b));
    float outA = clamp(srcA + peak * (1.0 - srcA), 0.0, 1.0);
    vec3 outRgb = vec3(src.rgb) + glow * (1.0 - vec3(src.rgb));
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    brightness = p_brightness;
    turbulence = p_turbulence;
    speed = p_speed;
    flicker = p_flicker;
    seed = p_seed;
    innerColor = p_innerColor;
    outerColor = p_outerColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
