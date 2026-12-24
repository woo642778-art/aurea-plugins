// Bubble Wipe - ported to AUREA GLSL from SkSL.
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
float completion;
float scale;
float warp;
float softness;
float rimLight;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 hash42(vec2 p, float s) {
    vec4 p4 = fract(vec4(p.xyxy) * vec4(0.1031, 0.1030, 0.0973, 0.1099) + s * 0.1731);
    p4 += dot(p4, p4.wzxy + 33.33);
    return fract((p4.xxyz + p4.yzzw) * p4.zywx);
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
    float freq = mix(9.5, 2.2, clamp(scale, 0.0, 1.0));
    vec2 p = (coord - size * 0.5) / minDim * freq + vec2(seed * 1.37, seed * 0.83);
    vec2 ip = floor(p);
    float minSD = 10.0;
    vec2 bestDir = vec2(0.0, -1.0);
    vec2 warpSum = vec2(0.0);
    for (int iy = -1; iy <= 1; iy++) {
        for (int ix = -1; ix <= 1; ix++) {
            vec2 cell = ip + vec2(float(ix), float(iy));
            vec4 h = hash42(cell, seed);
            vec2 center = cell + 0.5 + (h.xy - 0.5) * 0.68;
            float birth = h.z * 0.52;
            float prog = clamp((t - birth) / max(1.0 - birth, 0.15), 0.0, 1.0);
            float r = prog * 1.56 * mix(0.95, 1.22, h.w);
            vec2 diff = p - center;
            float d = length(diff);
            float sd = d - r;
            vec2 dir = diff / max(d, 1e-4);
            if (sd < minSD) {
                minSD = sd;
                bestDir = dir;
            }
            if (r > 0.02) {
                float u = max(sd, 0.0) / 0.28;
                float innerFall = sk_smoothstep(-0.14, 0.01, sd);
                float bulge = exp(-u * u * 2.4) * innerFall * sk_smoothstep(0.02, 0.25, r);
                warpSum += dir * bulge;
            }
        }
    }
    vec2 p2 = p * 1.65 + vec2(11.7, -8.3);
    vec2 ip2 = floor(p2);
    for (int iy = -1; iy <= 1; iy++) {
        for (int ix = -1; ix <= 1; ix++) {
            vec2 cell = ip2 + vec2(float(ix), float(iy));
            vec4 h = hash42(cell, seed + 29.3);
            vec2 center = cell + 0.5 + (h.xy - 0.5) * 0.68;
            float birth = 0.12 + h.z * 0.58;
            float prog = clamp((t - birth) / max(1.0 - birth, 0.15), 0.0, 1.0);
            float r = prog * 1.15 * mix(0.75, 1.1, h.w);
            vec2 diff = p2 - center;
            float d = length(diff);
            float sd = (d - r) / 1.65;
            vec2 dir = diff / max(d, 1e-4);
            if (sd < minSD) {
                minSD = sd;
                bestDir = dir;
            }
            if (r > 0.02) {
                float u = max(sd, 0.0) / 0.22;
                float innerFall = sk_smoothstep(-0.1, 0.01, sd);
                float bulge = exp(-u * u * 2.6) * innerFall * sk_smoothstep(0.02, 0.22, r) * 0.65;
                warpSum += dir * bulge;
            }
        }
    }
    float env = sk_smoothstep(0.0, 0.05, t) * sk_smoothstep(1.0, 0.95, t);
    vec2 warpOffset = warpSum * clamp(warp, 0.0, 1.0) * 52.0 * pxu() * env;
    vec2 sampleCoord = clamp(coord - warpOffset, vec2(0.5), size - 0.5);
    vec4 src = sk_image(sampleCoord);
    float fw = mix(0.012, 0.22, clamp(softness, 0.0, 1.0));
    float mask = sk_smoothstep(-fw, fw, minSD);
    float rDenom = max(fw * 1.2 + 0.045, 0.02);
    float rDist = abs(minSD) / rDenom;
    float rimBand = exp(-rDist * rDist) * env;
    float sDot = max(dot(bestDir, vec2(-0.7071, -0.7071)), 0.0);
    float spec = sDot * sDot * sDot;
    float iridPhase = dot(bestDir, vec2(0.65, 0.76)) * 2.2 + minSD * 5.0;
    vec3 soapCol = vec3(0.78, 0.90, 1.0) + 0.22 * cos(iridPhase + vec3(0.0, 2.094, 4.188));
    vec3 sheenCol = mix(soapCol, vec3(1.0), spec * 0.75);
    float srcA = float(src.a);
    float layerA = srcA * mask;
    float rimStrength = clamp(rimLight, 0.0, 1.0) * rimBand * (0.45 + 0.85 * spec);
    float glowA = clamp(rimStrength * 0.85, 0.0, 1.0) * srcA;
    float outA = clamp(layerA + glowA * (1.0 - layerA), 0.0, 1.0);
    vec3 outRgb = min(vec3(src.rgb) * mask + sheenCol * glowA, vec3(outA));
    return vec4(vec3(outRgb), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    scale = p_scale;
    warp = p_warp;
    softness = p_softness;
    rimLight = p_rimLight;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
