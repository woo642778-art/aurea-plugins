// Prismatic Sparkles - ported to AUREA GLSL from SkSL.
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
vec4 sk_bright(vec2 p) { return textureLod(t0_bright, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
float density;
float rayLength;
float rayCount;
float dispersion;
float twinkleSpeed;
float brightness;
float coreGlint;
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













float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.53);
    return fract(p.x * p.y);
}
vec3 spectrum(float h) {
    vec3 c = 0.5 + 0.5 * cos(6.2831853 * (h + vec3(0.0, 0.3333, 0.6667)));
    return mix(vec3(dot(c, vec3(0.3333))), c, 1.35);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float dens = clamp(density, 0.0, 1.0);
    if (dens < 0.001 || brightness < 0.001) {
        return src;
    }
    float u = pxu();
    float len = max(rayLength * u, 4.0 * u);
    float baseCell = mix(200.0, 80.0, dens) * u;
    float cellSize = max(baseCell, len * 0.88);
    vec2 baseId = floor(coord / max(cellSize, 1.0));
    int axes = rayCount < 0.5 ? 2 : (rayCount < 1.5 ? 3 : 4);
    float dispAmt = clamp(dispersion, 0.0, 2.0);
    vec3 sparkSum = vec3(0.0);
    for (int gy = -1; gy <= 1; gy++) {
        for (int gx = -1; gx <= 1; gx++) {
            vec2 id = baseId + vec2(float(gx), float(gy));
            float r3 = hash21(id + vec2(seed * 5.3 + 41.2, 19.7));
            if (r3 > mix(0.24, 1.0, dens)) continue;
            float r1 = hash21(id + vec2(seed * 13.7, 4.1));
            float r2 = hash21(id + vec2(29.3, seed * 7.9));
            float r4 = hash21(id + vec2(11.9, seed * 19.1 + 53.4));
            vec2 bestPos = vec2(0.0);
            float bestHi = 0.0;
            float bestScore = -1.0;
            for (int q = 0; q < 4; q++) {
                vec2 subOff = q == 0 ? vec2(0.22 + 0.24 * r1, 0.22 + 0.24 * r2)
                              : (q == 1 ? vec2(0.54 + 0.24 * r2, 0.22 + 0.24 * r4)
                              : (q == 2 ? vec2(0.22 + 0.24 * r4, 0.54 + 0.24 * r1)
                              : vec2(0.54 + 0.24 * r1, 0.54 + 0.24 * r2)));
                vec2 cp = (id + subOff) * cellSize;
                if (cp.x >= 0.5 && cp.y >= 0.5 && cp.x <= size.x - 0.5 && cp.y <= size.y - 0.5) {
                    vec4 bh = sk_bright(cp);
                    float hi = max(float(bh.r), max(float(bh.g), float(bh.b)));
                    float tie = q == 0 ? r1 : (q == 1 ? r2 : (q == 2 ? r3 : r4));
                    float sc = hi + 0.04 * tie;
                    if (hi > 0.12 && sc > bestScore) {
                        bestScore = sc;
                        bestHi = hi;
                        bestPos = cp;
                    }
                }
            }
            if (bestHi > 0.12) {
                float phase = time * twinkleSpeed * (1.25 + 1.35 * r4) + r1 * 6.2831853;
                float wave = 0.5 + 0.5 * sin(phase);
                float tw = 0.55 + 0.45 * wave * wave;
                float sLen = min(len * (0.68 + 0.55 * r4) * (0.68 + 0.32 * bestHi) * (0.82 + 0.18 * tw), 1.12 * cellSize);
                vec2 d = coord - bestPos;
                float dist = length(d);
                if (dist < sLen) {
                    float starAng = r4 * 3.14159265 + time * twinkleSpeed * 0.1 * (r2 - 0.5);
                    float baseHue = fract(r1 * 1.73 + r4 * 0.89 + time * twinkleSpeed * 0.15 + seed * 0.11);
                    float w = max(2.0 * u, 0.028 * sLen);
                    vec3 rayRgb = vec3(0.0);
                    for (int k = 0; k < 4; k++) {
                        if (k >= axes) break;
                        float ang = starAng + float(k) * 3.14159265 / float(axes);
                        vec2 dirU = vec2(cos(ang), sin(ang));
                        vec2 dirV = vec2(-dirU.y, dirU.x);
                        float along = abs(dot(d, dirU));
                        float perp = abs(dot(d, dirV));
                        float frac = clamp(along / max(sLen, 1e-4), 0.0, 1.0);
                        float env = max(1.0 - frac, 0.0);
                        float wTaper = max(w * (1.0 - 0.52 * frac), 0.72 * u);
                        float sharpRay = exp(-perp / wTaper) * sk_pow(max(env, 1e-5), 1.32) / (1.0 + 2.0 * frac);
                        float softRay = exp(-perp / (w * 2.8)) * env * env * 0.34;
                        vec3 prism = clamp(spectrum(baseHue + frac * dispAmt * 1.65 + float(k) * 0.18), 0.0, 1.6);
                        vec3 rayCol = mix(vec3(1.0), prism, clamp(dispAmt * 0.9, 0.0, 1.0) * sk_smoothstep(0.01, 0.16, frac));
                        rayRgb += rayCol * (sharpRay + softRay);
                    }
                    vec3 irid = clamp(spectrum(baseHue + 0.3 * (dist / max(sLen, 1e-4))), 0.0, 1.5);
                    float halo = exp(-dist / max(0.21 * sLen, 5.5 * u)) * 0.5;
                    float hotCore = exp(-dist / max(0.072 * sLen, 2.5 * u)) * 2.05 * clamp(coreGlint, 0.0, 1.0);
                    vec3 starRgb = rayRgb * 1.2 + mix(vec3(1.0), irid, clamp(dispAmt * 0.78, 0.0, 1.0)) * halo + vec3(1.0) * hotCore;
                    sparkSum += starRgb * bestHi * tw;
                }
            }
        }
    }
    vec3 lit = 1.0 - exp(-max(sparkSum * brightness, vec3(0.0)) * 1.22);
    float peak = max(lit.r, max(lit.g, lit.b));
    float outA = clamp(float(src.a) + peak * (1.0 - float(src.a)), 0.0, 1.0);
    vec3 addBlend = vec3(src.rgb) + lit * (1.0 - 0.45 * vec3(src.rgb));
    vec3 outRgb = mix(addBlend, lit, clamp(peak * 0.42 * clamp(dispAmt, 0.0, 1.0), 0.0, 0.52));
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    density = p_density;
    rayLength = p_rayLength;
    rayCount = p_rayCount;
    dispersion = p_dispersion;
    twinkleSpeed = p_twinkleSpeed;
    brightness = p_brightness;
    coreGlint = p_coreGlint;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
