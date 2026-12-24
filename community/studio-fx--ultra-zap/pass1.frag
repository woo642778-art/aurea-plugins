// Forked Lightning - ported to AUREA GLSL from SkSL.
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
float time;
vec2 start;
vec2 end;
float bolts;
float forks;
float jaggedness;
float width;
float speed;
float seed;
vec4 innerColor;
vec4 outerColor;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }














float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash1(float n) {
    return fract(sin(n * 127.1 + 311.7) * 43758.5453123);
}
float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vnoise2(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float sharpNoise(float x) {
    float i = floor(x);
    float f = fract(x);
    return mix(hash1(i), hash1(i + 1.0), f) * 2.0 - 1.0;
}
float boltFbm(float t, float sOff, float crawl) {
    float v = 0.0;
    v += sharpNoise(t * 3.5 + sOff + crawl) * 0.52;
    v += sharpNoise(t * 8.2 + sOff * 1.7 + crawl * 1.4) * 0.27;
    v += sharpNoise(t * 17.5 + sOff * 2.3 + crawl * 2.1) * 0.14;
    v += sharpNoise(t * 35.0 + sOff * 3.1 + crawl * 2.8) * 0.07;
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
    vec2 a = start * size;
    vec2 b = end * size;
    vec2 ab = b - a;
    float span = max(length(ab), 1.0);
    vec2 dir = ab / span;
    vec2 nrm = vec2(-dir.y, dir.x);
    float tSpeed = time * speed;
    float snap = floor(tSpeed * 4.5) * 1.93;
    float crawl = tSpeed * 1.4;
    float mainOff = seed * 17.31 + snap * 0.65;
    float amp = jaggedness * span * 0.38;
    float wPx = max(width * pxu(), 0.5);
    float nBolts = clamp(floor(bolts + 0.5), 1.0, 3.0);
    float nForks = clamp(floor(forks + 0.5), 0.0, 4.0);
    float coreEnergy = 0.0;
    float glowEnergy = 0.0;
    float minTrunkD = 1.0e6;
    for (int bi = 0; bi < 3; bi++) {
        float fbi = float(bi);
        if (fbi >= nBolts) break;
        float bOff = mainOff + fbi * 41.73;
        float bAmp = amp * (bi == 0 ? 1.0 : (1.15 + 0.25 * fbi));
        float bScale = bi == 0 ? 1.0 : 0.65;
        vec2 prev = a;
        float d = 1.0e6;
        for (int i = 1; i <= 18; i++) {
            float t = float(i) / 18.0;
            float off = boltFbm(t, bOff, crawl + fbi * 0.8) * bAmp;
            vec2 pt = mix(a, b, t) + nrm * off;
            d = min(d, segDist(coord, prev, pt));
            prev = pt;
        }
        minTrunkD = min(minTrunkD, d);
        float cw = max(wPx * bScale, 0.45);
        float gw = max(wPx * 8.0 * bScale, 2.0);
        coreEnergy += exp(-sk_pow(max(d / cw, 1e-5), 1.65)) * (bi == 0 ? 1.35 : 0.85);
        glowEnergy += (exp(-d / max(gw * 0.3, 0.8)) * 0.85 + exp(-d / gw) * 0.55) * bScale;
    }
    for (int fi = 0; fi < 4; fi++) {
        float ffi = float(fi);
        if (ffi >= nForks) break;
        float r0 = hash1(seed * 9.7 + ffi * 23.1 + snap * 0.45);
        float r1 = hash1(seed * 15.3 + ffi * 37.9 + snap * 0.71);
        float t0 = clamp(0.16 + ffi * 0.2 + (r0 - 0.5) * 0.08, 0.1, 0.88);
        vec2 root = mix(a, b, t0) + nrm * (boltFbm(t0, mainOff, crawl) * amp);
        float side = mod(ffi, 2.0) < 0.5 ? 1.0 : -1.0;
        float fAng = (0.38 + 0.55 * r1) * side;
        float ca = cos(fAng);
        float sa = sin(fAng);
        vec2 fDir = vec2(dir.x * ca - dir.y * sa, dir.x * sa + dir.y * ca);
        vec2 fNrm = vec2(-fDir.y, fDir.x);
        float fLen = span * (0.2 + 0.18 * r0);
        vec2 fEnd = root + fDir * fLen;
        vec2 fPrev = root;
        float fd = 1.0e6;
        float fTaper = 1.0;
        float fSeed = mainOff + 113.7 + ffi * 29.3;
        for (int j = 1; j <= 7; j++) {
            float ft = float(j) / 7.0;
            float fOff = sharpNoise(ft * 6.5 + fSeed + crawl * 1.5) * 0.65 + sharpNoise(ft * 15.0 + fSeed * 1.9 + crawl * 2.2) * 0.35;
            vec2 fPt = mix(root, fEnd, ft) + fNrm * (fOff * jaggedness * fLen * 0.55 * sqrt(ft));
            float sd = segDist(coord, fPrev, fPt);
            if (sd < fd) {
                fd = sd;
                fTaper = 1.0 - 0.75 * ft;
            }
            fPrev = fPt;
        }
        float fcw = max(wPx * 0.55 * fTaper, 0.35);
        float fgw = max(wPx * 4.5, 1.5);
        coreEnergy += exp(-sk_pow(max(fd / fcw, 1e-5), 1.6)) * 0.85 * fTaper;
        glowEnergy += (exp(-fd / max(fgw * 0.35, 0.8)) * 0.6 + exp(-fd / fgw) * 0.35) * fTaper;
    }
    vec2 pCoord = vec2(dot(coord - a, dir), dot(coord - a, nrm)) / max(wPx * 10.0, 4.0);
    float p1 = vnoise2(pCoord + vec2(-crawl * 0.7, seed * 2.3));
    float p2 = vnoise2(pCoord * 2.1 + vec2(-crawl * 1.3 + p1 * 1.8, seed * 4.7));
    float plasma = exp(-minTrunkD / max(wPx * 15.0, 6.0)) * (0.35 + 0.85 * p2) * 0.75;
    float endGlow = (exp(-length(coord - a) / max(wPx * 7.5, 3.0)) + exp(-length(coord - b) / max(wPx * 7.5, 3.0))) * 0.7;
    float flick = 0.86 + 0.24 * sharpNoise(tSpeed * 10.5 + seed * 5.7);
    vec3 inCol = vec3(innerColor.rgb);
    vec3 outCol = vec3(outerColor.rgb);
    vec3 boltRgb = (inCol * (coreEnergy * 1.35 + endGlow * 0.55) + outCol * (glowEnergy * 1.1 + plasma + endGlow * 0.9)) * 1.45 * flick;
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
    start = p_start;
    end = p_end;
    bolts = p_bolts;
    forks = p_forks;
    jaggedness = p_jaggedness;
    width = p_width;
    speed = p_speed;
    seed = p_seed;
    innerColor = p_innerColor;
    outerColor = p_outerColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
