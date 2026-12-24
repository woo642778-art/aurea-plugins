// RGB Distort - ported to AUREA GLSL from SkSL.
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
float redAmount;
float greenAmount;
float blueAmount;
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
    vec2 g = vec2(gx * cs - gy * sn, gx * sn + gy * cs) * pxu() * 3.6;

    vec4 sR = sk_image(wrapCoord(coord + g * redAmount, size, wrapMode));
    vec4 sG = sk_image(wrapCoord(coord + g * greenAmount, size, wrapMode));
    vec4 sB = sk_image(wrapCoord(coord + g * blueAmount, size, wrapMode));

    float rgbA = clamp(max(float(sR.a), max(float(sG.a), float(sB.a))), 0.0, 1.0);
    vec3 rgbPremul = clamp(vec3(float(sR.r), float(sG.g), float(sB.b)), vec3(0.0), vec3(rgbA));

    float outA = mix(origA, rgbA, mixAmount);
    vec3 outPremul = mix(origRgb * origA, rgbPremul, mixAmount);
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
    redAmount = p_redAmount;
    greenAmount = p_greenAmount;
    blueAmount = p_blueAmount;
    smoothLens = p_smoothLens;
    rotateWarp = degrees(p_rotateWarp);
    wrapMode = p_wrapMode;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
