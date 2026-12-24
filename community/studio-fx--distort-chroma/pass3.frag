// Chromatic Distort - ported to AUREA GLSL from SkSL.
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
vec4 sk_lens(vec2 p) { return textureLod(t0_lens, p / aurea.region.zw, 0.0); }
vec2 size;
float amount;
float chromaSpread;
float smoothLens;
float rotateWarp;
float wrapMode;
float mixAmount;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

float lensLuma(vec2 p, vec2 maxP) {
    return float(sk_lens(clamp(p, vec2(0.5), maxP)).r);
}

vec2 wrapCoord(vec2 p, vec2 s, float mode) {
    vec2 safeS = max(s, vec2(1.0));
    vec2 maxP = max(safeS - 0.5, vec2(0.5));
    if (mode < 0.5) {
        vec2 u = p / safeS;
        vec2 m = 1.0 - abs(mod(u, 2.0) - 1.0);
        return clamp(m * safeS, vec2(0.5), maxP);
    }
    if (mode < 1.5) {
        return clamp(p, vec2(0.5), maxP);
    }
    vec2 t = fract(p / safeS);
    return clamp(t * safeS, vec2(0.5), maxP);
}

vec3 spectrumWeight(float u) {
    float dr1 = (u - 0.12) / 0.24;
    float dr2 = (u - 0.96) / 0.15;
    float dg = (u - 0.48) / 0.24;
    float db = (u - 0.83) / 0.22;
    float r = exp(-dr1 * dr1) + 0.34 * exp(-dr2 * dr2);
    float g = exp(-dg * dg);
    float b = exp(-db * db);
    return vec3(r, g, b);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float stepPx = max((1.5 + smoothLens * 0.45) * pxu(), 1.0);
    float lTL = lensLuma(coord + vec2(-stepPx, -stepPx), maxP);
    float lTC = lensLuma(coord + vec2(0.0, -stepPx), maxP);
    float lTR = lensLuma(coord + vec2(stepPx, -stepPx), maxP);
    float lML = lensLuma(coord + vec2(-stepPx, 0.0), maxP);
    float lMR = lensLuma(coord + vec2(stepPx, 0.0), maxP);
    float lBL = lensLuma(coord + vec2(-stepPx, stepPx), maxP);
    float lBC = lensLuma(coord + vec2(0.0, stepPx), maxP);
    float lBR = lensLuma(coord + vec2(stepPx, stepPx), maxP);

    float gx = (lTR + 2.0 * lMR + lBR - lTL - 2.0 * lML - lBL) * 0.25;
    float gy = (lBL + 2.0 * lBC + lBR - lTL - 2.0 * lTC - lTR) * 0.25;

    float ang = radians(rotateWarp);
    float cs = cos(ang);
    float sn = sin(ang);
    vec2 g = vec2(gx * cs - gy * sn, gx * sn + gy * cs);

    vec3 colAcc = vec3(0.0);
    vec3 alphaAcc = vec3(0.0);
    vec3 wAcc = vec3(0.0);
    float scalePx = amount * pxu() * 3.4;

    for (int i = 0; i < 7; i++) {
        float u = float(i) / 6.0;
        vec3 sw = spectrumWeight(u);
        float shift = scalePx * (0.65 + (u - 0.5) * 2.6 * chromaSpread);
        vec2 sp = wrapCoord(coord + g * shift, size, wrapMode);
        vec4 samp = sk_image(sp);
        colAcc += vec3(samp.rgb) * sw;
        alphaAcc += vec3(float(samp.a)) * sw;
        wAcc += sw;
    }

    vec3 safeW = max(wAcc, vec3(1e-5));
    vec3 prismPremul = colAcc / safeW;
    vec3 chanA = alphaAcc / safeW;
    float prismA = clamp(max(chanA.r, max(chanA.g, chanA.b)), 0.0, 1.0);
    prismPremul = clamp(prismPremul, vec3(0.0), vec3(prismA));

    float outA = mix(origA, prismA, mixAmount);
    vec3 outPremul = mix(origRgb * origA, prismPremul, mixAmount);
    vec3 resRgb = outA > 1e-5 ? clamp(outPremul / outA, 0.0, 1.0) : vec3(0.0);
    return vec4(vec3(resRgb * clamp(outA, 0.0, 1.0)), float(clamp(outA, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    amount = p_amount;
    chromaSpread = p_chromaSpread;
    smoothLens = p_smoothLens;
    rotateWarp = degrees(p_rotateWarp);
    wrapMode = p_wrapMode;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
