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

vec4 screen;
vec4 sk_edges(vec2 p) { return textureLod(t0_edges, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
float auraWidth;
float turbulence;
float speed;
float seed;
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
        p = p * 2.03 + vec2(17.1, 31.7);
        amp *= 0.5;
    }
    return v;
}
vec4 sk_main(vec2 coord) {
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    float w = max(auraWidth * pxu(), 1.0);
    float centerE = float(sk_edges(clamp(coord, lo, hi)).r);
    vec2 nCoord = coord / max(w * 0.75, 2.0) + vec2(seed * 1.37, time * speed * 0.85 + seed * 2.91);
    float nx = fbm(nCoord) * 2.0 - 1.0;
    float ny = fbm(nCoord + vec2(9.4, 5.2)) * 2.0 - 1.0;
    vec2 warp = vec2(nx, ny) * turbulence * w * 0.55;
    float tightSum = centerE * 1.5;
    float tightW = 1.5;
    float wideSum = 0.0;
    float wideW = 0.0;
    for (int i = 0; i < 20; i++) {
        float fi = float(i);
        float t = (fi + 0.5) / 20.0;
        float ang = fi * 2.3999632 + nx * turbulence * 1.5;
        float rad = sqrt(t) * w;
        vec2 dir = vec2(cos(ang), sin(ang));
        vec2 wave = warp * (0.2 + 0.85 * t) + vec2(0.0, 0.25 * w * t * (0.4 + 0.6 * turbulence));
        vec2 sp = clamp(coord + dir * rad + wave, lo, hi);
        float e = float(sk_edges(sp).r);
        float wtTight = exp(-t * 7.0);
        float wtWide = exp(-t * 2.4) * (0.65 + 0.35 * (1.0 - t));
        tightSum += e * wtTight;
        tightW += wtTight;
        wideSum += e * wtWide;
        wideW += wtWide;
    }
    float tightVal = tightSum / max(tightW, 1e-4);
    float wideVal = wideSum / max(wideW, 1e-4);
    return vec4(float(tightVal), float(wideVal), float(centerE), float(1.0));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    auraWidth = p_auraWidth;
    turbulence = p_turbulence;
    speed = p_speed;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
