// Static Grain - ported to AUREA GLSL from SkSL.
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
float amplitude;
float grainSize;
float colorVariation;
float softness;
float shadowLift;
float seed;
float mixAmount;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash11(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}

float hash21(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float snoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float stippleOctave(vec2 p, float soft) {
    float crisp = hash21(floor(p));
    float smoothN = snoise(p);
    return mix(crisp, smoothN, soft) - 0.5;
}

float staticTexture(vec2 p, float k, float soft) {
    vec2 o1 = vec2(hash11(k), hash11(k + 13.7)) * 311.0;
    vec2 o2 = vec2(hash11(k + 29.3), hash11(k + 53.1)) * 311.0;
    vec2 o3 = vec2(hash11(k + 79.9), hash11(k + 97.4)) * 311.0;
    vec2 rotP = vec2(p.x * 0.7986 - p.y * 0.6018, p.x * 0.6018 + p.y * 0.7986);
    float n1 = stippleOctave(p + o1, soft);
    float n2 = stippleOctave(rotP * 2.13 + o2, soft * 0.85);
    float n3 = snoise(p * 0.47 + o3) - 0.5;
    return n1 * 0.78 + n2 * 0.42 + n3 * (0.22 + 0.35 * soft);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = clamp(float(src.a), 0.0, 1.0);
    if (a <= 1e-5) {
        return vec4(0.0);
    }
    vec3 rgb = vec3(src.rgb) / a;

    float gScale = max(grainSize * max(pxu(), 1e-4), 0.5);
    vec2 gp = coord / gScale;
    float sKey = seed * 19.73 + 3.1;

    float mono = staticTexture(gp, sKey, softness);
    float gR = staticTexture(gp, sKey + 101.0, softness);
    float gG = staticTexture(gp, sKey + 203.0, softness);
    float gB = staticTexture(gp, sKey + 307.0, softness);
    vec3 chromaRaw = vec3(gR, gG, gB);
    vec3 chroma = chromaRaw - vec3(dot(chromaRaw, vec3(0.2126, 0.7152, 0.0722)));
    vec3 tex = vec3(mono) + chroma * (colorVariation * 1.3);

    float lum = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    float lift = shadowLift * (1.0 - lum) * (1.0 - lum);
    float env = mix(0.65, 1.15, 1.0 - abs(lum * 2.0 - 1.0) * 0.55);
    vec3 outRgb = clamp(rgb + vec3(lift) + tex * (amplitude * 1.15 * env), 0.0, 1.0);

    vec3 res = mix(rgb, outRgb, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    amplitude = p_amplitude;
    grainSize = p_grainSize;
    colorVariation = p_colorVariation;
    softness = p_softness;
    shadowLift = p_shadowLift;
    seed = p_seed;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
