// Targeting Lightning - ported to AUREA GLSL from SkSL.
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
vec4 sk_targets(vec2 p) { return textureLod(t0_targets, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
vec2 origin;
float boltCount;
float jaggedness;
float width;
float brightness;
float speed;
float seed;
vec4 color;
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
float hash1(float n) {
    return fract(sin(n * 127.1 + 311.7) * 43758.5453123);
}
float sharpNoise(float x) {
    float i = floor(x);
    float f = fract(x);
    return mix(hash1(i), hash1(i + 1.0), f) * 2.0 - 1.0;
}
float boltFbm(float t, float sOff, float crawl) {
    float v = 0.0;
    v += sharpNoise(t * 3.8 + sOff + crawl) * 0.54;
    v += sharpNoise(t * 9.0 + sOff * 1.7 + crawl * 1.5) * 0.28;
    v += sharpNoise(t * 19.0 + sOff * 2.3 + crawl * 2.2) * 0.18;
    return v * sin(t * 3.14159265);
}
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float denom = max(dot(ab, ab), 1e-4);
    float t = clamp(dot(p - a, ab) / denom, 0.0, 1.0);
    return length(p - (a + ab * t));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (brightness < 0.001) {
        return src;
    }
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - vec2(0.5), vec2(0.5));
    vec2 orig = origin * size;
    float minDim = max(min(size.x, size.y), 1.0);
    float nBolts = clamp(floor(boltCount + 0.5), 1.0, 6.0);
    float wPx = max(width * pxu(), 0.5);
    float tSpeed = time * speed;
    float snap = floor(tSpeed * 4.5) * 1.91;
    float targetTick = floor(tSpeed * 0.85) * 2.37;
    float crawl = tSpeed * 1.4;
    float coreEnergy = 0.0;
    float glowEnergy = 0.0;
    for (int bi = 0; bi < 6; bi++) {
        float fbi = float(bi);
        if (fbi >= nBolts) break;
        float xLo = 0.08 + (fbi / nBolts) * 0.84;
        float xHi = 0.08 + ((fbi + 1.0) / nBolts) * 0.84;
        vec2 bestPos = vec2(0.5 * (xLo + xHi), 0.6) * size;
        float bestScore = -1.0;
        for (int ci = 0; ci < 6; ci++) {
            float fci = float(ci);
            float rx = hash1(seed * 13.7 + fbi * 31.3 + fci * 17.9 + targetTick);
            float ry = hash1(seed * 23.1 + fbi * 19.7 + fci * 41.3 + targetTick * 1.3);
            float u = mix(xLo, xHi, 0.1 + 0.8 * rx);
            float v = 0.16 + ((fci + 0.15 + 0.7 * ry) / 6.0) * 0.72;
            vec2 cand = clamp(vec2(u, v) * size, lo, hi);
            float distOrig = length(cand - orig);
            float distPen = sk_smoothstep(0.05 * minDim, 0.18 * minDim, distOrig);
            vec4 ts = sk_targets(cand);
            float sc = (float(ts.r) + 0.05 * rx) * distPen;
            if (sc > bestScore) {
                bestScore = sc;
                bestPos = cand;
            }
        }
        vec2 ab = bestPos - orig;
        float span = max(length(ab), 1.0);
        vec2 dir = ab / span;
        vec2 nrm = vec2(-dir.y, dir.x);
        float bOff = seed * 19.1 + fbi * 53.7 + snap * 0.7;
        float amp = jaggedness * span * 0.34;
        vec2 prev = orig;
        float d = 1.0e6;
        for (int s = 1; s <= 12; s++) {
            float t = float(s) / 12.0;
            float off = boltFbm(t, bOff, crawl + fbi * 0.7) * amp;
            vec2 pt = mix(orig, bestPos, t) + nrm * off;
            d = min(d, segDist(coord, prev, pt));
            prev = pt;
        }
        float rFork = hash1(seed * 7.7 + fbi * 29.1 + snap * 0.5);
        float tFork = 0.38 + 0.32 * rFork;
        vec2 fRoot = mix(orig, bestPos, tFork) + nrm * (boltFbm(tFork, bOff, crawl + fbi * 0.7) * amp);
        float fSide = mod(fbi, 2.0) < 0.5 ? 1.0 : -1.0;
        float fAng = (0.36 + 0.45 * rFork) * fSide;
        float ca = cos(fAng);
        float sa = sin(fAng);
        vec2 fDir = vec2(dir.x * ca - dir.y * sa, dir.x * sa + dir.y * ca);
        vec2 fNrm = vec2(-fDir.y, fDir.x);
        float fLen = span * (0.18 + 0.14 * rFork);
        vec2 fEnd = fRoot + fDir * fLen;
        vec2 fPrev = fRoot;
        float fd = 1.0e6;
        float fTaper = 1.0;
        for (int j = 1; j <= 5; j++) {
            float ft = float(j) / 5.0;
            float fOff = sharpNoise(ft * 6.0 + bOff + 91.3 + crawl * 1.6) * 0.65 + sharpNoise(ft * 14.0 + bOff * 1.5 + crawl * 2.2) * 0.35;
            vec2 fPt = mix(fRoot, fEnd, ft) + fNrm * (fOff * jaggedness * fLen * 0.55 * sqrt(ft));
            float sd = segDist(coord, fPrev, fPt);
            if (sd < fd) {
                fd = sd;
                fTaper = 1.0 - 0.72 * ft;
            }
            fPrev = fPt;
        }
        float bPulse = 0.68 + 0.32 * sharpNoise(tSpeed * (8.0 + fbi * 1.7) + seed * 4.3 + fbi * 11.0);
        float targetBoost = 0.75 + 0.45 * clamp(bestScore, 0.0, 1.0);
        float cw = max(wPx, 0.5);
        float gw = max(wPx * 7.5, 2.0);
        coreEnergy += exp(-sk_pow(max(d / cw, 1e-5), 1.65)) * 1.25 * bPulse * targetBoost;
        glowEnergy += (exp(-d / max(gw * 0.3, 0.8)) * 0.8 + exp(-d / gw) * 0.45) * bPulse * targetBoost;
        float fcw = max(wPx * 0.55 * fTaper, 0.35);
        float fgw = max(wPx * 4.2, 1.5);
        coreEnergy += exp(-sk_pow(max(fd / fcw, 1e-5), 1.6)) * 0.75 * fTaper * bPulse;
        glowEnergy += (exp(-fd / max(fgw * 0.35, 0.8)) * 0.5 + exp(-fd / fgw) * 0.28) * fTaper * bPulse;
        vec2 dp = coord - bestPos;
        float impD = length(dp);
        float impCore = exp(-impD / max(wPx * 2.2, 1.5)) * 1.35;
        float impHalo = exp(-impD / max(wPx * 9.0, 4.0)) * 0.95;
        float starX = exp(-abs(dp.y) / max(wPx * 0.9, 0.8)) * exp(-abs(dp.x) / max(wPx * 10.0, 4.0));
        float starY = exp(-abs(dp.x) / max(wPx * 0.9, 0.8)) * exp(-abs(dp.y) / max(wPx * 10.0, 4.0));
        float flare = (starX + starY) * 0.75;
        coreEnergy += (impCore + flare * 0.8) * bPulse * targetBoost;
        glowEnergy += (impHalo + flare) * bPulse * targetBoost;
    }
    float origD = length(coord - orig);
    float origCore = exp(-origD / max(wPx * 3.0, 2.0)) * 1.5;
    float origHalo = exp(-origD / max(wPx * 12.0, 5.0)) * 1.15;
    coreEnergy += origCore;
    glowEnergy += origHalo;
    vec3 tint = vec3(color.rgb);
    vec3 boltRgb = (vec3(1.0) * coreEnergy * 1.35 + mix(tint, vec3(1.0), 0.32) * glowEnergy * 0.85 + tint * glowEnergy * 0.95) * brightness;
    vec3 lit = 1.0 - exp(-max(boltRgb, vec3(0.0)) * 1.15);
    float peak = max(lit.r, max(lit.g, lit.b));
    float outA = clamp(float(src.a) + peak * (1.0 - float(src.a)), 0.0, 1.0);
    vec3 outRgb = vec3(src.rgb) + lit * (1.0 - vec3(src.rgb));
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    origin = p_origin;
    boltCount = p_boltCount;
    jaggedness = p_jaggedness;
    width = p_width;
    brightness = p_brightness;
    speed = p_speed;
    seed = p_seed;
    color = p_color;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
