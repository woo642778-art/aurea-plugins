// Northern Aurora - ported to AUREA GLSL from SkSL.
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
float curtainHeight;
vec4 colorLow;
vec4 colorHigh;
float blendMode;
float opacity;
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












float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        v += a * vnoise(p);
        p = vec2(p.x * 1.92 - p.y * 0.58, p.x * 0.58 + p.y * 1.92) + vec2(13.7, 7.1);
        a *= 0.5;
    }
    return v;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    float minDim = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / minDim;
    float t = time * speed;

    vec3 cLow = vec3(colorLow.rgb);
    vec3 cHigh = vec3(colorHigh.rgb);
    vec3 cMid = mix(cLow, cHigh, 0.42) + vec3(0.0, 0.14, 0.18);
    vec3 accum = vec3(0.0);

    for (int i = 0; i < 4; i++) {
        float fi = float(i);
        float x = uv.x * scale * (1.05 + fi * 0.28) + fi * 1.9;
        float drift = t * (0.28 + fi * 0.09) * (i == 1 || i == 3 ? -1.0 : 1.0);

        float wave = 0.11 * sin(x * 2.1 + drift + fi * 1.4)
                   + 0.06 * sin(x * 4.3 - drift * 1.3 + fi * 2.7)
                   + 0.09 * (fbm(vec2(x * 0.9 + drift * 0.35, fi * 3.1 + 0.5)) - 0.5);
        float baseY = -0.02 + (fi - 1.5) * 0.12 + wave;

        float up = baseY - uv.y;
        float h = max(curtainHeight * (0.72 + 0.16 * fi), 0.08);
        float edge = sk_smoothstep(-0.045, 0.018, up);
        float falloff = exp(-max(up, 0.0) / max(h * 0.48, 0.05));
        float lc = (up - 0.015) / 0.042;
        float lowerCore = exp(-(lc * lc)) * 0.55;

        float foldShift = fbm(vec2(x * 1.6 - drift * 0.5, fi * 4.7)) * 1.8;
        float rays1 = vnoise(vec2(x * 9.5 + foldShift, up * 1.4 - t * 0.45 + fi * 5.2));
        float rays2 = vnoise(vec2(x * 21.0 - foldShift * 0.7, up * 2.2 - t * 0.7 + fi * 2.3));
        float striation = 0.35 + 0.65 * sk_pow(max(rays1 * 0.68 + rays2 * 0.32, 1e-5), 1.5);

        float bandMod = sk_smoothstep(0.15, 0.85, fbm(vec2(x * 0.75 + drift * 0.25, fi * 2.9 + t * 0.08)));
        float intensity = edge * (falloff + lowerCore) * striation * (0.45 + 0.85 * bandMod);

        float heightFrac = clamp(up / max(h * 0.85, 0.05), 0.0, 1.0);
        vec3 col = heightFrac < 0.45
            ? mix(cLow, cMid, heightFrac / 0.45)
            : mix(cMid, cHigh, (heightFrac - 0.45) / 0.55);
        col = mix(col, col * 1.25 + vec3(0.08), lowerCore * 0.6);

        float weight = 0.68 - fi * 0.08;
        accum += col * intensity * weight;
    }

    vec3 auroraRgb = clamp(accum * brightness, 0.0, 1.0);
    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        vec3 fx = auroraRgb * op;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else if (blendMode < 1.5) {
        vec3 fx = auroraRgb * op;
        vec3 srcPremul = vec3(src.rgb);
        outPremul = clamp(srcPremul + fx, 0.0, 1.0);
        outA = clamp(max(srcA, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
    } else {
        vec3 skyBg = vec3(0.02, 0.04, 0.09) * (1.0 - sk_smoothstep(-0.5, 0.5, uv.y) * 0.5);
        vec3 genRgb = clamp(skyBg + auroraRgb, 0.0, 1.0);
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (genRgb * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    }

    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    speed = p_speed;
    brightness = p_brightness;
    curtainHeight = p_curtainHeight;
    colorLow = p_colorLow;
    colorHigh = p_colorHigh;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
