// Flashbulb Dissolve - ported to AUREA GLSL from SkSL.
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
vec2 size;
float time;
float completion;
float flashCount;
float flashSize;
float brightness;
vec4 flashColor;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float hash11(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}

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
    vec2 uv = coord / max(size, vec2(1.0));
    float aspect = size.x / max(size.y, 1.0);
    vec2 asp = vec2(aspect, 1.0);
    float coreTotal = 0.0;
    float haloTotal = 0.0;
    float washTotal = 0.0;
    float count = clamp(flashCount, 1.0, 18.0);
    for (int i = 0; i < 18; i++) {
        float fi = float(i);
        if (fi >= count) {
            break;
        }
        float k = fi + seed * 13.7 + 1.0;
        float px = 0.12 + 0.76 * fract(hash11(k * 1.37) + fi * 0.61803399);
        float py = 0.14 + 0.72 * fract(hash11(k * 2.91) + fi * 0.38196601);
        float tCenter = 0.18 + 0.64 * hash11(k * 4.13);
        if (i < 3) {
            tCenter = 0.45 + 0.10 * hash11(k * 5.71);
        }
        float pulseW = 0.11 + 0.10 * hash11(k * 6.31);
        float dt = (t - tCenter) / max(pulseW, 0.05);
        float env = dt >= 0.0 ? exp(-dt * 1.7) : exp(-dt * dt * 4.5);
        float flicker = 0.88 + 0.12 * sin(time * 24.0 + fi * 5.13);
        float strength = env * peak * flicker * (0.65 + 0.55 * hash11(k * 7.89));
        washTotal += strength * 0.03;
        vec2 d = (uv - vec2(px, py)) * asp;
        float r = length(d);
        float sz = max(flashSize, 0.03) * (0.55 + 0.75 * hash11(k * 9.47));
        float ang = hash11(k * 11.23) * 1.5707963;
        float ca = cos(ang);
        float sa = sin(ang);
        vec2 dr = vec2(d.x * ca - d.y * sa, d.x * sa + d.y * ca);
        float core = exp(-(r * r) / max(sz * sz * 0.022, 1e-5));
        float halo = 1.0 / (1.0 + (r * r) / max(sz * sz * 0.11, 1e-5));
        halo *= sk_smoothstep(sz * 1.4, 0.0, r);
        float spikeH = exp(-abs(dr.y) / max(sz * 0.020, 1e-4)) * exp(-abs(dr.x) / max(sz * 0.82, 1e-4));
        float spikeV = exp(-abs(dr.x) / max(sz * 0.020, 1e-4)) * exp(-abs(dr.y) / max(sz * 0.82, 1e-4));
        float diagA = (dr.x + dr.y) * 0.70710678;
        float diagB = (dr.x - dr.y) * 0.70710678;
        float spikeD1 = exp(-abs(diagA) / max(sz * 0.026, 1e-4)) * exp(-abs(diagB) / max(sz * 0.45, 1e-4));
        float spikeD2 = exp(-abs(diagB) / max(sz * 0.026, 1e-4)) * exp(-abs(diagA) / max(sz * 0.45, 1e-4));
        float spikes = (spikeH + spikeV + 0.55 * (spikeD1 + spikeD2));
        coreTotal += strength * (core * 1.65 + spikes * 0.80);
        haloTotal += strength * halo * 0.50;
    }
    vec3 tint = vec3(flashColor.rgb);
    vec3 flashRaw = (tint * (haloTotal + washTotal) + mix(tint, vec3(1.0), 0.72) * coreTotal) * brightness;
    vec3 flashRgb = vec3(1.0) - exp(-flashRaw);
    vec3 basePremul = vec3(src.rgb) * fade;
    float baseA = float(src.a) * fade;
    vec3 washedBase = mix(basePremul, vec3(baseA), clamp(washTotal * brightness * 0.22, 0.0, 0.25));
    vec3 combined = clamp(washedBase + flashRgb * (1.0 - washedBase * 0.45), 0.0, 1.0);
    float flashA = max(flashRgb.r, max(flashRgb.g, flashRgb.b));
    float outA = clamp(max(baseA + flashA * (1.0 - baseA), max(combined.r, max(combined.g, combined.b))), 0.0, 1.0);
    vec3 outPremul = min(combined, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    flashCount = p_flashCount;
    flashSize = p_flashSize;
    brightness = p_brightness;
    flashColor = p_flashColor;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
