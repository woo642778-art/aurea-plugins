// Plasma Wipe - ported to AUREA GLSL from SkSL.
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
float complexity;
float glowWidth;
vec4 glowColor;
float glowIntensity;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











vec2 grad2(vec2 p, float s) {
    float h = fract(sin(dot(p, vec2(127.1, 311.7)) + s * 19.19) * 43758.5453);
    float a = h * 6.2831853;
    return vec2(cos(a), sin(a));
}

float gnoise(vec2 p, float s) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = dot(grad2(i, s), f);
    float b = dot(grad2(i + vec2(1.0, 0.0), s), f - vec2(1.0, 0.0));
    float c = dot(grad2(i + vec2(0.0, 1.0), s), f - vec2(0.0, 1.0));
    float d = dot(grad2(i + vec2(1.0, 1.0), s), f - vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float ridgedPlasma(vec2 p, float comp, float s) {
    float sum = 0.0;
    float amp = 0.55;
    float ampSum = 0.0;
    float weight = 1.0;
    float pers = mix(0.35, 0.62, comp);
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 6; i++) {
        float n = gnoise(p, s + float(i) * 4.31);
        float r = 1.0 - abs(n * 1.45);
        r = clamp(r, 0.0, 1.0);
        r = r * r;
        float contrib = r * weight;
        sum += contrib * amp;
        ampSum += amp;
        weight = clamp(r * 1.65, 0.25, 1.0);
        p = rot * p * 2.08 + vec2(5.7, -8.3);
        amp *= pers;
    }
    return sum / max(ampSum, 1e-4);
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    float minDim = max(min(size.x, size.y), 1.0);
    float freq = mix(8.5, 1.9, clamp(scale, 0.0, 1.0));
    vec2 p = (coord - size * 0.5) / minDim * freq + vec2(seed * 1.61, -seed * 1.07);
    float comp = clamp(complexity, 0.0, 1.0);
    vec2 warp = vec2(gnoise(p * 1.3 + vec2(2.4, -1.9), seed + 1.3), gnoise(p * 1.3 + vec2(-3.1, 4.2), seed + 2.7));
    float rp = ridgedPlasma(p + warp * (0.28 + 0.35 * comp), comp, seed);
    float macro = gnoise(p * 0.55 + vec2(9.1, 3.7), seed + 31.1) * 0.22;
    float plasmaVal = sk_smoothstep(0.18, 0.78, rp + macro);
    float crackle = 1.0 - abs(gnoise(p * 4.5 + vec2(time * 2.4, -time * 1.7), seed + 47.3) * 1.5);
    crackle = clamp(crackle, 0.0, 1.0);
    crackle = crackle * crackle;
    float fw = 0.025;
    float gw = clamp(glowWidth, 0.0, 1.0) * 0.2;
    float margin = max(fw, gw * 1.4) + 0.01;
    float thresh = mix(-margin, 1.0 + margin, t);
    float mask = sk_smoothstep(thresh - fw, thresh + fw, plasmaVal);
    float env = sk_smoothstep(0.0, 0.05, t) * sk_smoothstep(1.0, 0.95, t);
    float edgeDist = abs(plasmaVal - thresh);
    float coreW = max(gw * 0.22, 0.008);
    float haloW = max(gw * 0.85, 0.015);
    float core = gw > 0.001 ? exp(-(edgeDist * edgeDist) / (coreW * coreW)) * (0.8 + 0.4 * crackle) * env : 0.0;
    float halo = gw > 0.001 ? exp(-edgeDist / haloW) * (0.65 + 0.55 * crackle) * env : 0.0;
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    float layerA = srcA * mask;
    float gi = max(glowIntensity, 0.0);
    float glowA = clamp((halo * 0.72 + core * 0.98) * min(gi, 1.6), 0.0, 1.0) * srcA;
    float outA = clamp(layerA + glowA * (1.0 - layerA), 0.0, 1.0);
    vec3 gc = vec3(glowColor.rgb);
    vec3 rimRgb = (gc * halo * 1.15 + mix(gc, vec3(1.0), 0.82) * core * 1.4) * gi * 0.78 * srcA;
    vec3 outRgb = min(vec3(src.rgb) * mask + rimRgb, vec3(outA));
    return vec4(vec3(outRgb), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    completion = p_completion;
    scale = p_scale;
    complexity = p_complexity;
    glowWidth = p_glowWidth;
    glowColor = p_glowColor;
    glowIntensity = p_glowIntensity;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
