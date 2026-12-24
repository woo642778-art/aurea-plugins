// Roman Mosaic - ported to AUREA GLSL from SkSL.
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
float tileSize;
float groutWidth;
vec4 groutColor;
float bevel;
float irregularity;
float colorVariation;
float edgeFlow;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
vec3 hash32(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yxz + 33.33);
    return fract((p3.xxy + p3.yzz) * p3.zyx);
}
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), u.x), mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), u.x), u.y);
}
float sdRoundBox(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + vec2(r);
    return length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - r;
}
vec3 evalStraight(vec2 q, vec2 lo, vec2 hi, vec3 fallback) {
    vec4 s = sk_image(clamp(q, lo, hi));
    float a = float(s.a);
    return a > 1e-5 ? clamp(vec3(s.rgb) / a, 0.0, 1.0) : fallback;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    if (srcA <= 1e-5) return vec4(0.0);
    vec3 srcRgb = clamp(vec3(src.rgb) / srcA, 0.0, 1.0);
    float px = max(pxu(), 0.001);
    float tPx = max(tileSize, 5.0) * px;
    float tileW = tPx * 1.18;
    float tileH = tPx * 0.86;
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - 0.5, lo);
    float irreg = clamp(irregularity, 0.0, 1.0);
    float flow = clamp(edgeFlow, 0.0, 1.0);
    float baseRow = floor(coord.y / tileH);
    float stepGrad = max(tPx * 0.65, 1.0);
    float minDist = 1e6;
    float secondDist = 1e6;
    vec3 bestCol = srcRgb;
    vec3 bestHash = vec3(0.5);
    vec2 bestLocal = vec2(0.0);
    vec2 bestHalf = vec2(tileW * 0.5, tileH * 0.5);
    for (int gy = -1; gy <= 1; gy++) {
        float cy = baseRow + float(gy);
        float rShift = mod(abs(cy), 2.0) > 0.5 ? 0.5 : 0.0;
        float baseCol = floor(coord.x / tileW - rShift);
        for (int gx = -1; gx <= 1; gx++) {
            float cx = baseCol + float(gx);
            vec2 cid = vec2(cx, cy);
            vec3 h1 = hash32(cid);
            vec3 h2 = hash32(cid + vec2(37.1, 91.7));
            vec2 jitter = (h1.xy - 0.5) * vec2(tileW, tileH) * 0.34 * irreg;
            vec2 centerPx = vec2((cx + rShift + 0.5) * tileW, (cy + 0.5) * tileH) + jitter;
            vec3 c0 = evalStraight(centerPx, lo, hi, srcRgb);
            vec3 cR = evalStraight(centerPx + vec2(stepGrad, 0.0), lo, hi, c0);
            vec3 cB = evalStraight(centerPx + vec2(0.0, stepGrad), lo, hi, c0);
            vec2 g = vec2(luma(cR) - luma(c0), luma(cB) - luma(c0));
            float gLen = length(g);
            float jitterAng = (h1.z - 0.5) * 0.32 * irreg;
            float ang = jitterAng;
            if (gLen > 1e-4 && flow > 0.001) {
                float tang = mod(atan(g.y, g.x) + 3.14159265, 3.14159265) - 1.5707963;
                float alignW = sk_smoothstep(0.025, 0.16, gLen) * flow;
                ang = jitterAng + tang * alignW;
            }
            float ca = cos(ang);
            float sa = sin(ang);
            vec2 rel = coord - centerPx;
            vec2 lp = vec2(ca * rel.x + sa * rel.y, -sa * rel.x + ca * rel.y);
            vec2 halfExt = vec2(tileW * (0.49 + (h2.x - 0.5) * 0.1 * irreg), tileH * (0.49 + (h2.y - 0.5) * 0.1 * irreg));
            float cornerR = min(halfExt.x, halfExt.y) * (0.14 + 0.1 * irreg);
            float d = sdRoundBox(lp, halfExt, cornerR);
            if (d < minDist) {
                secondDist = minDist;
                minDist = d;
                bestCol = c0;
                bestHash = h2;
                bestLocal = lp;
                bestHalf = halfExt;
            } else if (d < secondDist) {
                secondDist = d;
            }
        }
    }
    float edgeDist = min(-minDist, 0.5 * (secondDist - minDist));
    float groutPx = clamp(groutWidth, 0.0, 0.45) * tPx * 0.5;
    float aa = max(0.85, 0.75 * px);
    float stoneMask = sk_smoothstep(groutPx - aa, groutPx + aa, edgeDist);
    float stoneGrain = vnoise(coord / max(2.8 * px, 0.75));
    float cVar = clamp(colorVariation, 0.0, 1.0);
    float valShift = (bestHash.z - 0.5) * 0.24 * cVar + (stoneGrain - 0.5) * 0.08;
    vec3 hueShift = vec3(bestHash.x - 0.5, bestHash.y - 0.5, 0.5 - bestHash.x) * 0.1 * cVar;
    vec3 stoneRgb = clamp(bestCol * (1.0 + valShift) + hueShift, 0.0, 1.0);
    float bevelW = max(tPx * 0.24, 1.5);
    float rim = 1.0 - sk_smoothstep(groutPx, groutPx + bevelW, edgeDist);
    vec2 normPos = clamp(bestLocal / max(bestHalf, vec2(1.0)), vec2(-1.0), vec2(1.0));
    float lightDir = dot(normPos, vec2(-0.707, -0.707));
    float bevShade = (lightDir * 0.28 - 0.06) * rim * clamp(bevel, 0.0, 1.0);
    float domeShade = (0.5 - 0.5 * dot(normPos, normPos)) * 0.08 * clamp(bevel, 0.0, 1.0);
    stoneRgb = clamp(stoneRgb + bevShade + domeShade, 0.0, 1.0);
    float mortarGrain = vnoise(coord / max(1.8 * px, 0.5) + vec2(19.3, 41.7));
    vec3 groutRgb = vec3(groutColor.rgb) * (0.82 + 0.24 * mortarGrain);
    vec3 outRgb = mix(groutRgb, stoneRgb, stoneMask);
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * srcA), float(srcA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    tileSize = p_tileSize;
    groutWidth = p_groutWidth;
    groutColor = p_groutColor;
    bevel = p_bevel;
    irregularity = p_irregularity;
    colorVariation = p_colorVariation;
    edgeFlow = p_edgeFlow;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
