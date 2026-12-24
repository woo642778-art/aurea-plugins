// Water Caustics - ported to AUREA GLSL from SkSL.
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
float scale;
float speed;
float brightness;
float dispersion;
float refractAmount;
vec4 tintColor;
float blendMode;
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












vec2 hash22(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec2 waveWarp(vec2 p, float t) {
    vec2 w = vec2(
        sin(p.y * 1.45 + t * 1.1) + 0.55 * cos(p.x * 1.15 - p.y * 0.9 - t * 0.8),
        cos(p.x * 1.35 - t * 0.95) + 0.55 * sin(p.y * 1.2 + p.x * 0.85 + t * 0.75)
    );
    return p + w * 0.24;
}

float voronoiRidge(vec2 p, float t) {
    vec2 wp = waveWarp(p, t);
    vec2 n = floor(wp);
    vec2 f = fract(wp);
    float md1 = 8.0;
    float md2 = 8.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 g = vec2(float(i), float(j));
            vec2 o = hash22(n + g);
            o = 0.5 + 0.42 * sin(t * 0.85 + 6.2831853 * o);
            vec2 r = g + o - f;
            float d = length(r);
            if (d < md1) {
                md2 = md1;
                md1 = d;
            } else if (d < md2) {
                md2 = d;
            }
        }
    }
    float edge = md2 - md1;
    float web = 1.0 - sk_smoothstep(0.0, 0.42, edge);
    float sharp = sk_pow(max(web, 1e-5), 2.4);
    float glow = sk_pow(max(1.0 - sk_smoothstep(0.0, 0.75, edge), 1e-5), 2.0) * 0.28;
    return sharp + glow;
}

vec4 firstPicture(vec2 coord) {
    float minDim = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / minDim;
    float t = time * speed;
    vec2 baseP = uv * scale;

    vec2 refractVec = vec2(
        sin(baseP.y * 1.9 + t * 1.3) + cos(baseP.x * 1.4 - t * 0.9),
        cos(baseP.x * 1.8 - t * 1.1) + sin(baseP.y * 1.5 + t * 0.85)
    ) * (refractAmount * 0.012 * minDim);
    vec2 sampleCoord = clamp(coord + refractVec, vec2(0.5), max(size - 0.5, vec2(0.5)));
    vec4 src = sk_image(sampleCoord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    float disp = dispersion * 0.14;
    vec2 shiftR = vec2(disp, disp * 0.55);
    vec2 shiftB = vec2(-disp, -disp * 0.55);

    float cR = voronoiRidge(baseP + shiftR, t + 0.06 * dispersion);
    float cG = voronoiRidge(baseP, t);
    float cB = voronoiRidge(baseP + shiftB, t - 0.06 * dispersion);

    vec2 p2 = vec2(baseP.x * 0.8 - baseP.y * 0.6, baseP.x * 0.6 + baseP.y * 0.8) * 1.45 + vec2(7.3, -4.1);
    float cSub = voronoiRidge(p2, -t * 0.78 + 2.4);

    vec3 caust = vec3(cR, cG, cB) * 0.72 + vec3(cSub) * 0.36 + vec3(cR, cG, cB) * cSub * 0.55;
    vec3 tint = vec3(tintColor.rgb);
    vec3 caustCol = caust * mix(tint, vec3(1.0), 0.32) * brightness;
    caustCol = clamp(caustCol, 0.0, 1.0);

    float m = clamp(mixAmount, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        vec3 fx = caustCol * m;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else if (blendMode < 1.5) {
        vec3 fx = caustCol * m;
        vec3 srcPremul = vec3(src.rgb);
        outPremul = clamp(srcPremul + fx, 0.0, 1.0);
        outA = clamp(max(srcA, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
    } else {
        vec3 waterBg = tint * vec3(0.08, 0.22, 0.34);
        vec3 genRgb = clamp(waterBg + caustCol, 0.0, 1.0);
        outA = clamp(m + srcA * (1.0 - m), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (genRgb * m + srcRgb * srcA * (1.0 - m)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    }

    return vec4(vec3(outPremul), float(outA));
}
vec4 wholePicture(vec2 coord) {
    vec4 c = vec4(firstPicture(coord));
    c *= sk_image(coord).a;
    return vec4(clamp(c.rgb, vec3(0.0), vec3(c.a)), c.a);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    speed = p_speed;
    brightness = p_brightness;
    dispersion = p_dispersion;
    refractAmount = p_refractAmount;
    tintColor = p_tintColor;
    blendMode = p_blendMode;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
