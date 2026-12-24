// Luma Chroma Blur - ported to AUREA GLSL from SkSL.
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
vec4 sk_hYcc(vec2 p) { return textureLod(t0_hYcc, p / aurea.region.zw, 0.0); }
vec2 size;
float lumaRadius;
float chromaRadius;
float chromaBoost;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }








float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float origA = clamp(orig.a, 0.0, 1.0);
    if (origA < 1e-5) {
        return vec4(0.0);
    }
    vec3 origRgb = clamp(orig.rgb / origA, 0.0, 1.0);
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    float stepL = lumaRadius * pxu() / 8.0;
    float stepC = chromaRadius * pxu() / 8.0;
    float ySum = 0.0;
    float cbSum = 0.0;
    float crSum = 0.0;
    float wSum = 0.0;
    for (int i = -10; i <= 10; i++) {
        float fi = float(i);
        float w = exp(-0.045 * fi * fi);
        vec2 pL = clamp(coord + vec2(0.0, fi * stepL), vec2(0.5), maxC);
        vec2 pC = clamp(coord + vec2(0.0, fi * stepC), vec2(0.5), maxC);
        ySum += float(sk_hYcc(pL).r) * w;
        vec4 sc = vec4(sk_hYcc(pC));
        cbSum += (sc.g - 0.5) * w;
        crSum += (sc.b - 0.5) * w;
        wSum += w;
    }
    float invW = 1.0 / max(wSum, 1e-5);
    float origY = 0.299 * origRgb.r + 0.587 * origRgb.g + 0.114 * origRgb.b;
    float yBlur = ySum * invW;
    float yFinal = mix(origY, yBlur, sk_smoothstep(0.0, 0.2, lumaRadius));
    float cb = (cbSum * invW) * chromaBoost;
    float cr = (crSum * invW) * chromaBoost;
    vec3 outRgb = vec3(yFinal + 1.402 * cr, yFinal - 0.344136 * cb - 0.714136 * cr, yFinal + 1.772 * cb);
    outRgb = clamp(outRgb, 0.0, 1.0);
    vec4 res = vec4(outRgb * origA, origA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    lumaRadius = p_lumaRadius;
    chromaRadius = p_chromaRadius;
    chromaBoost = p_chromaBoost;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
