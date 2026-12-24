// Light Leak Dissolve - ported to AUREA GLSL from SkSL.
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
float scale;
float speed;
float brightness;
vec4 colorA;
vec4 colorB;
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











float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.345);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
    float val = 0.0;
    float amp = 0.5;
    for (int i = 0; i < 4; i++) {
        val += amp * vnoise(p);
        p = vec2(p.x * 1.65 - p.y * 0.95, p.x * 0.95 + p.y * 1.65) + vec2(4.7, 2.3);
        amp *= 0.5;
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
    float s = t * t * (3.0 - 2.0 * t);
    float fade = 1.0 - s;
    vec4 src = sk_image(coord);
    vec2 uv = coord / max(size, vec2(1.0));
    float drift = time * speed * 0.35 + t * 0.85;
    float sc = max(scale, 0.2);
    vec2 seedOff = vec2(seed * 3.17, seed * 1.91);
    vec2 p1 = vec2(uv.x * 2.4, uv.y * 1.15) * sc + vec2(drift * 0.9, -drift * 0.35) + seedOff;
    float w1 = fbm(p1);
    vec2 p2 = vec2(uv.x * 1.7 + w1 * 0.95, uv.y * 2.2 - w1 * 0.65) * sc + vec2(-drift * 0.6, drift * 0.5) + seedOff * 1.7;
    float w2 = fbm(p2);
    float dCL = (uv.x - (0.10 + 0.08 * sin(drift * 1.7 + seed))) / 0.22;
    float dCR = (uv.x - (0.90 - 0.08 * cos(drift * 1.3 + seed))) / 0.22;
    float dDiag = (uv.x * 0.72 + uv.y * 0.42 - (0.58 + 0.22 * (w1 - 0.5))) / 0.18;
    float curtainL = exp(-dCL * dCL);
    float curtainR = exp(-dCR * dCR);
    float diagBand = exp(-dDiag * dDiag);
    float bandA = sk_smoothstep(0.40, 0.92, w1 * 0.65 + (curtainL + curtainR) * 0.64);
    float bandB = sk_smoothstep(0.44, 0.94, w2 * 0.68 + diagBand * 0.70);
    float hotPocket = sk_pow(max(bandA * bandB, 1e-5), 2.0);
    vec3 leakRaw = vec3(colorA.rgb) * (bandA * 0.85) + vec3(colorB.rgb) * (bandB * 0.80) + vec3(1.0, 0.88, 0.62) * (hotPocket * 0.85);
    leakRaw *= (brightness * peak * 0.78);
    vec3 leakRgb = vec3(1.0) - exp(-leakRaw);
    vec3 basePremul = vec3(src.rgb) * fade;
    float baseA = float(src.a) * fade;
    vec3 liftedBase = mix(basePremul, clamp(basePremul + vec3(0.09, 0.04, 0.01) * baseA, 0.0, 1.0), clamp(peak * 0.4, 0.0, 1.0));
    vec3 combined = clamp(liftedBase + leakRgb * (1.0 - liftedBase * 0.48), 0.0, 1.0);
    float leakA = max(leakRgb.r, max(leakRgb.g, leakRgb.b));
    float outA = clamp(max(baseA + leakA * (1.0 - baseA), max(combined.r, max(combined.g, combined.b))), 0.0, 1.0);
    vec3 outPremul = min(combined, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    scale = p_scale;
    speed = p_speed;
    brightness = p_brightness;
    colorA = p_colorA;
    colorB = p_colorB;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
