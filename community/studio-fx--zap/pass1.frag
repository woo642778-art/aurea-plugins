// Lightning Bolt - ported to AUREA GLSL from SkSL.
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
vec2 size;
float time;
vec2 start;
vec2 end;
float jaggedness;
float coreWidth;
float glowWidth;
float brightness;
float speed;
float flicker;
float seed;
vec4 color;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }














float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash1(float n) {
    return fract(sin(n * 127.1 + 311.7) * 43758.5453123);
}
float sharpNoise(float x) {
    float i = floor(x);
    float f = fract(x);
    return mix(hash1(i), hash1(i + 1.0), f) * 2.0 - 1.0;
}
float boltFbm(float t, float sOff, float crawl) {
    float v = 0.0;
    v += sharpNoise(t * 3.5 + sOff + crawl) * 0.52;
    v += sharpNoise(t * 8.0 + sOff * 1.7 + crawl * 1.4) * 0.26;
    v += sharpNoise(t * 17.5 + sOff * 2.3 + crawl * 2.1) * 0.14;
    v += sharpNoise(t * 36.0 + sOff * 3.1 + crawl * 2.8) * 0.08;
    return v * sin(t * 3.14159265);
}
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float denom = max(dot(ab, ab), 1e-4);
    float t = clamp(dot(p - a, ab) / denom, 0.0, 1.0);
    return length(p - (a + ab * t));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec2 a = start * size;
    vec2 b = end * size;
    vec2 ab = b - a;
    float span = max(length(ab), 1.0);
    vec2 dir = ab / span;
    vec2 nrm = vec2(-dir.y, dir.x);
    float tSpeed = time * speed;
    float snap = floor(tSpeed * 4.5) * 1.73;
    float crawl = tSpeed * 1.35;
    float sOff = seed * 19.37 + snap * 0.65;
    float amp = jaggedness * span * 0.38;
    vec2 prev = a;
    float d = 1.0e6;
    for (int i = 1; i <= 28; i++) {
        float t = float(i) / 28.0;
        float off = boltFbm(t, sOff, crawl) * amp;
        vec2 pt = mix(a, b, t) + nrm * off;
        d = min(d, segDist(coord, prev, pt));
        prev = pt;
    }
    float cw = max(coreWidth * pxu(), 0.5);
    float gw = max(glowWidth * pxu(), 1.5);
    float flWave = 0.5 + 0.5 * sharpNoise(tSpeed * 9.0 + seed * 7.1);
    float flick = 1.0 - clamp(flicker, 0.0, 1.0) * 0.55 * (1.0 - flWave);
    float core = exp(-sk_pow(max(d / cw, 1e-5), 1.7));
    float innerG = exp(-d / max(gw * 0.28, 0.5)) * 0.9;
    float outerG = exp(-d / gw) * 0.58;
    float endSpark = (exp(-length(coord - a) / max(gw * 0.45, 1.0)) + exp(-length(coord - b) / max(gw * 0.45, 1.0))) * 0.45;
    vec3 tint = vec3(color.rgb);
    vec3 boltRgb = (vec3(1.0) * (core * 1.6 + endSpark * 0.5) + mix(tint, vec3(1.0), 0.35) * innerG + tint * (outerG + endSpark)) * brightness * flick;
    vec3 lit = 1.0 - exp(-max(boltRgb, vec3(0.0)) * 1.15);
    float peak = max(lit.r, max(lit.g, lit.b));
    float outA = clamp(float(src.a) + peak * (1.0 - float(src.a)), 0.0, 1.0);
    vec3 outRgb = vec3(src.rgb) + lit * (1.0 - vec3(src.rgb));
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    start = p_start;
    end = p_end;
    jaggedness = p_jaggedness;
    coreWidth = p_coreWidth;
    glowWidth = p_glowWidth;
    brightness = p_brightness;
    speed = p_speed;
    flicker = p_flicker;
    seed = p_seed;
    color = p_color;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
