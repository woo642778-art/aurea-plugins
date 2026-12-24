// Skin Beauty Smooth - ported to AUREA GLSL from SkSL.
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
vec4 sk_hSmooth(vec2 p) { return textureLod(t0_hSmooth, p / aurea.region.zw, 0.0); }
vec2 size;
float smoothRadius;
float edgeThreshold;
vec4 skinColor;
float skinRange;
float detailRestore;
float warmth;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 toYCbCr(vec3 c) {
    float y = 0.299 * c.r + 0.587 * c.g + 0.114 * c.b;
    float cb = -0.168736 * c.r - 0.331264 * c.g + 0.5 * c.b;
    float cr = 0.5 * c.r - 0.418688 * c.g - 0.081312 * c.b;
    return vec3(y, cb, cr);
}

vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float origA = clamp(orig.a, 0.0, 1.0);
    if (origA < 1e-5) {
        return vec4(0.0);
    }
    vec3 origRgb = clamp(orig.rgb / origA, 0.0, 1.0);
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    vec4 hc = vec4(sk_hSmooth(coord));
    float hca = clamp(hc.a, 0.0, 1.0);
    vec3 hcRgb = hca > 1e-5 ? clamp(hc.rgb / hca, 0.0, 1.0) : origRgb;
    float rPx = smoothRadius * pxu();
    vec3 smoothRgb = hcRgb;
    if (rPx >= 0.05) {
        float stepY = rPx / 6.0;
        float invTwoRSq = 1.0 / max(2.0 * edgeThreshold * edgeThreshold, 1e-4);
        vec3 sum = vec3(0.0);
        float wSum = 0.0;
        for (int i = -7; i <= 7; i++) {
            float fi = float(i);
            vec2 p = clamp(coord + vec2(0.0, fi * stepY), vec2(0.5), maxC);
            vec4 s = vec4(sk_hSmooth(p));
            float sa = clamp(s.a, 0.0, 1.0);
            vec3 sRgb = sa > 1e-5 ? clamp(s.rgb / sa, 0.0, 1.0) : hcRgb;
            vec3 d = sRgb - hcRgb;
            float wSpat = exp(-0.085 * fi * fi);
            float wRange = exp(-dot(d, d) * invTwoRSq);
            float w = wSpat * wRange * sa;
            sum += sRgb * w;
            wSum += w;
        }
        smoothRgb = wSum > 1e-5 ? clamp(sum / wSum, 0.0, 1.0) : hcRgb;
    }
    float dp = max(1.25 * pxu(), 1.0);
    vec4 sL = vec4(sk_image(clamp(coord + vec2(-dp, 0.0), vec2(0.5), maxC)));
    vec4 sR = vec4(sk_image(clamp(coord + vec2(dp, 0.0), vec2(0.5), maxC)));
    vec4 sU = vec4(sk_image(clamp(coord + vec2(0.0, -dp), vec2(0.5), maxC)));
    vec4 sD = vec4(sk_image(clamp(coord + vec2(0.0, dp), vec2(0.5), maxC)));
    vec3 nL = sL.a > 1e-5 ? clamp(sL.rgb / sL.a, 0.0, 1.0) : origRgb;
    vec3 nR = sR.a > 1e-5 ? clamp(sR.rgb / sR.a, 0.0, 1.0) : origRgb;
    vec3 nU = sU.a > 1e-5 ? clamp(sU.rgb / sU.a, 0.0, 1.0) : origRgb;
    vec3 nD = sD.a > 1e-5 ? clamp(sD.rgb / sD.a, 0.0, 1.0) : origRgb;
    vec3 microBlur = (origRgb * 2.0 + nL + nR + nU + nD) / 6.0;
    vec3 fineDetail = origRgb - microBlur;
    vec3 beautyRgb = smoothRgb + fineDetail * (detailRestore * 0.85);
    vec3 ycc = toYCbCr(origRgb);
    vec3 targetYcc = toYCbCr(vec3(skinColor.rgb));
    float cDist = length(ycc.yz - targetYcc.yz);
    float yDist = abs(ycc.x - targetYcc.x) * 0.22;
    float dist = sqrt(cDist * cDist + yDist * yDist);
    float sr = clamp(skinRange, 0.01, 1.0);
    float tol = 0.03 + sr * 0.34 + max(sr - 0.78, 0.0) * 2.6;
    float skinMask = 1.0 - sk_smoothstep(tol * 0.38, tol, dist);
    float lum = ycc.x;
    float mid = clamp(4.0 * lum * (1.0 - lum), 0.0, 1.0);
    beautyRgb += vec3(warmth * 0.085, warmth * 0.025, -warmth * 0.055) * mid;
    beautyRgb += vec3(max(warmth, 0.0) * 0.035) * sk_smoothstep(0.15, 0.85, lum);
    beautyRgb = clamp(beautyRgb, 0.0, 1.0);
    float blend = clamp(skinMask * clamp(mixAmount, 0.0, 1.0), 0.0, 1.0);
    vec3 finalRgb = mix(origRgb, beautyRgb, blend);
    return vec4(finalRgb * origA, origA);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    smoothRadius = p_smoothRadius;
    edgeThreshold = p_edgeThreshold;
    skinColor = p_skinColor;
    skinRange = p_skinRange;
    detailRestore = p_detailRestore;
    warmth = p_warmth;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
