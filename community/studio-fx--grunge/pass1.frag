// Distressed Grunge - ported to AUREA GLSL from SkSL.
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
float stainAmount;
float scratches;
float splatters;
float vignette;
float scale;
vec4 grungeColor;
float seed;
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











float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.5);
    return fract(p.x * p.y);
}

vec2 hash22(vec2 p) {
    float n = hash21(p);
    return vec2(n, hash21(p + n + 19.37));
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
    for (int i = 0; i < 5; i++) {
        v += a * vnoise(p);
        p = vec2(p.x * 1.74 - p.y * 1.04, p.x * 1.04 + p.y * 1.74) + vec2(11.7, 5.3);
        a *= 0.5;
    }
    return v;
}

float splatterLayer(vec2 p, float freq, float sOff, float warpVal) {
    vec2 gp = p * freq + vec2(warpVal * 0.35, -warpVal * 0.28);
    vec2 gv = floor(gp);
    vec2 fv = fract(gp);
    float hit = 0.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 offs = vec2(float(i), float(j));
            vec2 cell = gv + offs;
            vec2 h = hash22(cell + vec2(sOff, sOff * 1.73));
            float pick = hash21(cell + vec2(sOff * 2.1, 31.7));
            if (pick > 0.72) {
                vec2 center = offs + 0.15 + 0.7 * h;
                float rad = (0.04 + 0.17 * sk_pow(max((pick - 0.72) / 0.28, 1e-5), 2.0));
                float d = length(fv - center) + (warpVal - 0.5) * 0.08;
                float spot = 1.0 - sk_smoothstep(rad * 0.55, rad, d);
                hit = max(hit, spot);
            }
        }
    }
    return hit;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    vec2 safeSize = max(size, vec2(1.0));
    float minDim = max(min(safeSize.x, safeSize.y), 1.0);
    vec2 uv = (coord - 0.5 * safeSize) / minDim;
    vec2 seedOff = vec2(seed * 3.17, seed * 5.41);
    vec2 p = uv * scale + seedOff;

    float nLow = fbm(p * 0.9);
    float nMid = fbm(p * 2.4 + vec2(13.2, -7.8));
    float nFine = vnoise(p * 18.0 + vec2(-4.1, 9.6));
    float stainPatch = sk_smoothstep(0.32, 0.76, nLow * 0.62 + nMid * 0.38);
    float stainMask = clamp((stainPatch * 0.8 + nFine * 0.25 - 0.15) * stainAmount, 0.0, 1.0);

    float scBase = vnoise(vec2(p.x * 36.0 + nLow * 0.8, p.y * 1.15 + seed * 1.3));
    float scBreak = sk_smoothstep(0.32, 0.74, vnoise(vec2(p.x * 5.5, p.y * 2.8 + 7.1)));
    float scratchDark = sk_smoothstep(0.76, 0.91, scBase) * scBreak;

    float scFine = vnoise(vec2(p.x * 68.0 + p.y * 2.5, p.y * 1.6 + 19.4));
    float scBreak2 = sk_smoothstep(0.45, 0.82, vnoise(vec2(p.x * 7.2 + 3.4, p.y * 3.5)));
    float scratchLight = sk_smoothstep(0.84, 0.95, scFine) * scBreak2;

    float splatLarge = splatterLayer(p, 2.2, seed * 1.9 + 5.0, nMid);
    float splatFine = splatterLayer(p, 6.5, seed * 2.7 + 23.0, nFine);
    float splatMask = clamp((splatLarge * 0.88 + splatFine * 0.65) * splatters, 0.0, 1.0);

    vec2 edgeUv = coord / safeSize - 0.5;
    float edgeDist = length(edgeUv * vec2(1.85, 1.85)) + (nLow - 0.5) * 0.28;
    float vigMask = sk_smoothstep(0.48, 1.08, edgeDist) * vignette;

    vec3 gCol = vec3(grungeColor.rgb);
    vec3 stained = mix(srcRgb, srcRgb * mix(vec3(1.0), gCol * 1.45, 0.78) + gCol * 0.08, stainMask * 0.82);
    stained = mix(stained, gCol * 0.65, splatMask * 0.78);
    stained = mix(stained, gCol * 0.5, scratchDark * scratches * 0.65);
    stained = mix(stained, clamp(stained + vec3(0.42, 0.39, 0.34), 0.0, 1.0), scratchLight * scratches * 0.52);
    stained = mix(stained, gCol * 0.35, vigMask * 0.85);

    float grain = (nFine - 0.5) * 0.08 * (0.4 + 0.6 * stainAmount);
    stained = clamp(stained + grain, 0.0, 1.0);

    float m = clamp(mixAmount, 0.0, 1.0);
    vec3 outRgb = mix(srcRgb, stained, m);
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * srcA), float(srcA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    stainAmount = p_stainAmount;
    scratches = p_scratches;
    splatters = p_splatters;
    vignette = p_vignette;
    scale = p_scale;
    grungeColor = p_grungeColor;
    seed = p_seed;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
