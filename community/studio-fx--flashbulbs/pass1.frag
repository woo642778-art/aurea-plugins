// Camera Flashbulbs - ported to AUREA GLSL from SkSL.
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
float flashSize;
float brightness;
float frequency;
float spikeLength;
vec4 flashColor;
float seed;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float hash21(vec2 p) {
    p = fract(p * vec2(234.34, 435.345));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

vec2 hash22(vec2 p) {
    float n = hash21(p);
    return vec2(n, hash21(p + n + 17.31));
}

float slotPhase(int idx) {
    if (idx == 0) return 0.045;
    if (idx == 1) return 0.085;
    if (idx == 2) return 0.135;
    if (idx == 3) return 0.27;
    if (idx == 4) return 0.46;
    if (idx == 5) return 0.62;
    if (idx == 6) return 0.77;
    return 0.91;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcPremul = vec3(src.rgb);

    vec2 safeSize = max(size, vec2(1.0));
    float minDim = max(min(safeSize.x, safeSize.y), 1.0);
    vec2 pNorm = coord / minDim;
    vec2 frameSpan = safeSize / minDim;

    vec3 tint = vec3(flashColor.rgb);
    vec3 flashSum = vec3(0.0);
    float ambientBounce = 0.0;

    for (int i = 0; i < 8; i++) {
        float fi = float(i);
        float rateJitter = 0.78 + 0.44 * hash21(vec2(fi * 7.13 + seed, 19.7));
        float cycle = time * frequency * rateJitter + slotPhase(i);
        float epoch = floor(cycle);
        float localT = fract(cycle);

        float env = sk_smoothstep(0.0, 0.032, localT) * exp(-localT * 5.6);
        if (env > 0.005) {
            vec2 h = hash22(vec2(epoch * 13.7 + fi * 5.1, seed * 3.17 + fi * 11.3));
            float gx = mod(fi * 3.0 + epoch, 4.0);
            float gy = mod(fi + epoch, 2.0);
            vec2 uvPos = vec2(
                0.12 + 0.76 * ((gx + 0.18 + 0.64 * h.x) / 4.0),
                0.14 + 0.72 * ((gy + 0.18 + 0.64 * h.y) / 2.0)
            );
            vec2 bulbPos = uvPos * frameSpan;
            vec2 rel = pNorm - bulbPos;
            float d = length(rel);

            float sz = max(flashSize * (0.68 + 0.56 * h.x) * (0.65 + 0.45 * env), 0.02);
            float core = exp(-d * d / max(sz * sz * 0.032, 1e-6));
            float halo = exp(-d / max(sz * 0.34, 1e-4)) * 0.68;
            float wideGlow = exp(-d / max(sz * 0.95, 1e-4)) * 0.18;

            float baseRot = h.y * 1.0471975;
            float spikes = 0.0;
            for (int k = 0; k < 3; k++) {
                float ang = baseRot + float(k) * 1.0471975;
                float ca = cos(ang);
                float sa = sin(ang);
                float along = rel.x * ca + rel.y * sa;
                float perp = -rel.x * sa + rel.y * ca;
                float sp = exp(-abs(perp) / max(sz * 0.018, 1e-4))
                         * exp(-abs(along) / max(sz * (0.25 + 0.75 * spikeLength), 1e-4));
                spikes += sp;
            }
            spikes *= step(0.01, spikeLength) * 0.72;

            vec3 bulbCol = vec3(1.0) * core * 1.45
                           + mix(tint, vec3(1.0), 0.35) * (halo + spikes)
                           + tint * wideGlow;
            flashSum += bulbCol * env;
            ambientBounce += env * 0.032;
        }
    }

    float m = clamp(mixAmount, 0.0, 1.0);
    vec3 totalLight = (flashSum + tint * ambientBounce) * brightness * m;
    vec3 softLight = totalLight / (1.0 + totalLight * 0.35);
    vec3 fx = clamp(softLight, 0.0, 1.0);

    float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
    float outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
    vec3 outPremul = clamp(srcPremul + fx * (1.0 - srcPremul * 0.35), 0.0, 1.0);
    outPremul = min(outPremul, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    flashSize = p_flashSize;
    brightness = p_brightness;
    frequency = p_frequency;
    spikeLength = p_spikeLength;
    flashColor = p_flashColor;
    seed = p_seed;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
