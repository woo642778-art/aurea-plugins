// Optical Lens Flare - ported to AUREA GLSL from SkSL.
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
vec2 flareCenter;
float scale;
float brightness;
float rayCount;
float rayLength;
float anamorphic;
float ghostBrightness;
vec4 flareColor;
float mixAmount;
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












float hexDist(vec2 p) {
    vec2 q = abs(p);
    return max(q.x * 0.8660254 + q.y * 0.5, q.y);
}

float hexDisc(vec2 p, float rad, float soft) {
    float d = hexDist(p);
    return 1.0 - sk_smoothstep(rad * (1.0 - soft), rad * (1.0 + soft), d);
}

float hexRing(vec2 p, float rad, float thick) {
    float d = hexDist(p);
    float rd = (d - rad) / max(thick, 1e-4);
    float ring = exp(-(rd * rd));
    float fill = (1.0 - sk_smoothstep(rad * 0.7, rad * 1.05, d)) * 0.22;
    return ring * 0.85 + fill;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcPremul = vec3(src.rgb);

    float minDim = max(min(size.x, size.y), 1.0);
    vec2 p = coord / minDim;
    vec2 lightPos = flareCenter * size / minDim;
    vec2 centerPos = 0.5 * size / minDim;
    vec2 d = p - lightPos;
    float r = length(d);
    float ang = r > 1e-5 ? atan(d.y, d.x) : 0.0;
    float s = max(scale, 0.15);

    vec3 fCol = vec3(flareColor.rgb);
    vec3 lightSum = vec3(0.0);

    float core = exp(-(r * r) / max(0.0012 * s * s, 1e-6));
    float corona = exp(-r / max(0.095 * s, 1e-4)) * 0.72 + exp(-r / max(0.28 * s, 1e-4)) * 0.26;
    lightSum += vec3(1.0, 0.99, 0.96) * core * 1.6 + fCol * corona;

    float nRays = max(floor(rayCount + 0.5), 2.0);
    float rLen = max(rayLength, 0.0);
    if (rLen > 0.01) {
        float primaryWave = 0.5 + 0.5 * cos(ang * nRays + 0.35);
        float fineWave = 0.5 + 0.5 * cos(ang * nRays * 2.0 - 0.18);
        float spikes = sk_pow(max(primaryWave, 1e-5), 14.0) * exp(-r / max(0.27 * s * rLen, 1e-4))
                     + sk_pow(max(fineWave, 1e-5), 22.0) * exp(-r / max(0.18 * s * rLen, 1e-4)) * 0.45;
        lightSum += mix(fCol, vec3(1.0), 0.45) * spikes * 0.92;
    }

    if (anamorphic > 0.01) {
        float wideStreak = exp(-abs(d.y) / max(0.012 * s, 1e-4)) * exp(-abs(d.x) / max(0.68 * s, 1e-4));
        float sharpStreak = exp(-abs(d.y) / max(0.0032 * s, 1e-4)) * exp(-abs(d.x) / max(0.36 * s, 1e-4));
        vec3 anamCol = mix(vec3(0.35, 0.68, 1.0), fCol, 0.35);
        lightSum += (anamCol * wideStreak * 0.72 + mix(anamCol, vec3(1.0), 0.65) * sharpStreak * 0.95) * anamorphic;
    }

    float haloW = max(0.022 * s, 0.004);
    float drR = (r - 0.245 * s) / haloW;
    float drG = (r - 0.228 * s) / haloW;
    float drB = (r - 0.211 * s) / haloW;
    float hR = exp(-(drR * drR));
    float hG = exp(-(drG * drG));
    float hB = exp(-(drB * drB));
    float haloArc = 0.65 + 0.35 * sin(ang * 2.0 + 0.8);
    lightSum += vec3(hR, hG, hB) * 0.24 * haloArc * (0.45 + 0.55 * ghostBrightness);

    vec2 axis = centerPos - lightPos;
    vec3 ghosts = vec3(0.0);

    vec2 g0 = p - (lightPos - axis * 0.42);
    ghosts += vec3(0.42, 0.55, 1.0) * hexRing(g0, 0.055 * s, 0.012 * s) * 0.28;

    vec2 g1 = p - (lightPos + axis * 0.58);
    ghosts += vec3(1.0, 0.68, 0.32) * hexDisc(g1, 0.045 * s, 0.28) * 0.34;

    vec2 g2 = p - (lightPos + axis * 1.08);
    float g2d = length(g2);
    float g2w = max(0.014 * s, 1e-4);
    float g2r = (g2d - 0.118 * s) / g2w;
    float g2g = (g2d - 0.110 * s) / g2w;
    float g2b = (g2d - 0.102 * s) / g2w;
    vec3 g2Ring = vec3(exp(-(g2r * g2r)), exp(-(g2g * g2g)), exp(-(g2b * g2b)));
    ghosts += g2Ring * vec3(0.45, 0.95, 1.0) * 0.36 + vec3(0.28, 0.85, 0.82) * hexRing(g2, 0.095 * s, 0.014 * s) * 0.22;

    vec2 g3 = p - (lightPos + axis * 1.48);
    ghosts += vec3(0.32, 0.95, 0.62) * hexDisc(g3, 0.032 * s, 0.18) * 0.42;

    vec2 g4 = p - (lightPos + axis * 1.88);
    float g4r = hexRing(g4, 0.072 * s, 0.016 * s);
    ghosts += vec3(0.88, 0.38, 0.95) * g4r * 0.34;

    vec2 g5 = p - (lightPos + axis * 2.28);
    ghosts += vec3(1.0, 0.58, 0.22) * (hexDisc(g5, 0.052 * s, 0.22) * 0.36 + hexRing(g5, 0.056 * s, 0.010 * s) * 0.32);

    lightSum += ghosts * ghostBrightness * mix(vec3(1.0), fCol, 0.32);

    float m = clamp(mixAmount, 0.0, 1.0);
    vec3 hdr = lightSum * brightness * m;
    vec3 mapped = hdr / (1.0 + hdr * 0.42);
    vec3 fx = clamp(mapped, 0.0, 1.0);

    float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
    float outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
    vec3 outPremul = clamp(srcPremul + fx * (1.0 - srcPremul * 0.35), 0.0, 1.0);
    outPremul = min(outPremul, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    flareCenter = p_flareCenter;
    scale = p_scale;
    brightness = p_brightness;
    rayCount = p_rayCount;
    rayLength = p_rayLength;
    anamorphic = p_anamorphic;
    ghostBrightness = p_ghostBrightness;
    flareColor = p_flareColor;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
