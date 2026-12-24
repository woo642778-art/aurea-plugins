// Electric Zap Dissolve - ported to AUREA GLSL from SkSL.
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
float boltCount;
float jaggedness;
float boltWidth;
float coreBrightness;
vec4 boltColor;
float seed;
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











float hash11(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}

float noise1(float x) {
    float i = floor(x);
    float f = fract(x);
    float u = f * f * (3.0 - 2.0 * f);
    return mix(hash11(i), hash11(i + 1.0), u);
}

float jaggedPath(float x, float ph) {
    float val = 0.0;
    float amp = 0.5;
    float freq = 3.2;
    for (int i = 0; i < 5; i++) {
        float n = noise1(x * freq + ph + float(i) * 19.3) * 2.0 - 1.0;
        float kink = sign(n) * sk_pow(max(abs(n), 1e-5), 0.72);
        val += kink * amp;
        freq *= 2.15;
        amp *= 0.52;
    }
    return val;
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
    vec4 src = sk_image(coord);
    vec2 uv = coord / max(size, vec2(1.0));
    float aspect = size.x / max(size.y, 1.0);
    float snapT = floor(time * 22.0) * 1.37;
    float seamWarp = jaggedPath(uv.y * 1.4, seed * 7.3 + snapT * 0.35 + t * 2.0) * 0.19 * jaggedness;
    float sweep = uv.x * 0.88 + uv.y * 0.12;
    float maxWarp = 0.22 * jaggedness;
    float front = mix(-maxWarp - 0.06, 1.0 + maxWarp + 0.06, t);
    float seamDist = sweep + seamWarp - front;
    float mask = sk_smoothstep(-0.025, 0.025, seamDist);
    float coreW = max(0.004 + boltWidth * 0.012, 0.003);
    float auraW = max(0.022 + boltWidth * 0.065, 0.015);
    float dSeam = abs(seamDist) * aspect;
    float coreE = exp(-dSeam / coreW) * 1.35;
    float auraE = exp(-dSeam / auraW) * 0.85;
    float count = clamp(boltCount, 1.0, 7.0);
    for (int b = 0; b < 7; b++) {
        float fb = float(b);
        if (fb >= count) {
            break;
        }
        float k = fb * 11.7 + seed * 5.3 + snapT;
        float isVert = mod(fb, 2.0) < 0.5 ? 1.0 : 0.0;
        float uAlong = isVert > 0.5 ? uv.y : uv.x;
        float uCross = isVert > 0.5 ? uv.x : uv.y;
        float basePos = isVert > 0.5 ? clamp(front + (hash11(k * 1.3) - 0.5) * 0.42, 0.05, 0.95) : (0.14 + 0.72 * hash11(k * 2.1));
        float tilt = (hash11(k * 3.7) - 0.5) * 0.35;
        float path = jaggedPath(uAlong * (1.5 + 0.35 * fb), k * 4.9) * (0.12 + 0.07 * hash11(k * 5.1)) * jaggedness;
        float spine = basePos + (uAlong - 0.5) * tilt + path;
        float dist = abs(uCross - spine) * (isVert > 0.5 ? aspect : 1.0);
        float localAmp = 0.65 + 0.35 * hash11(k * 6.7);
        float taper = sk_smoothstep(0.0, 0.08, uAlong) * sk_smoothstep(1.0, 0.92, uAlong);
        float endFade = mix(1.0, taper, 0.35);
        coreE += exp(-dist / (coreW * 0.85)) * localAmp * endFade;
        auraE += exp(-dist / (auraW * 0.95)) * localAmp * 0.65 * endFade;
    }
    vec3 tint = vec3(boltColor.rgb);
    vec3 zapRaw = (tint * auraE + mix(tint, vec3(1.0), 0.78) * coreE) * (coreBrightness * 0.95 * peak);
    vec3 zapRgb = vec3(1.0) - exp(-zapRaw);
    float baseA = float(src.a) * mask;
    vec3 basePremul = vec3(src.rgb) * mask;
    vec3 combined = clamp(basePremul + zapRgb * (1.0 - basePremul * 0.25), 0.0, 1.0);
    float zapA = max(zapRgb.r, max(zapRgb.g, zapRgb.b));
    float outA = clamp(max(baseA + zapA * (1.0 - baseA), max(combined.r, max(combined.g, combined.b))), 0.0, 1.0);
    vec3 outPremul = min(combined, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    boltCount = p_boltCount;
    jaggedness = p_jaggedness;
    boltWidth = p_boltWidth;
    coreBrightness = p_coreBrightness;
    boltColor = p_boltColor;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
