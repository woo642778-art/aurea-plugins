// Chalk Pastel - ported to AUREA GLSL from SkSL.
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
float strokeLength;
float strokeAngle;
float paperGrain;
float edgeChalk;
float pastelSoftness;
vec4 paperColor;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

float luma(vec3 c) {
    return dot(c, vec3(0.299, 0.587, 0.114));
}

float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.53);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float rad = radians(strokeAngle);
    vec2 dir = vec2(cos(rad), sin(rad));
    vec2 perp = vec2(-dir.y, dir.x);
    float sc = max(pxu(), 1e-4);

    vec2 rotCoord = vec2(dot(coord, dir), dot(coord, perp)) / sc;
    float strokeBand = floor(rotCoord.y / 3.2);
    float bandJitter = (hash21(vec2(strokeBand, 13.7)) - 0.5) * 2.2 * sc;
    float alongShift = (vnoise(vec2(rotCoord.x * 0.08, strokeBand * 0.7)) - 0.5) * 0.35;

    float lenPx = strokeLength * sc;
    vec3 smear = vec3(0.0);
    float wSum = 0.0;
    for (int i = -5; i <= 5; i++) {
        float t = float(i) / 5.0;
        float w = exp(-1.8 * t * t);
        vec2 offset = dir * ((t + alongShift) * 0.5 * lenPx) + perp * bandJitter;
        vec2 p = clamp(coord + offset, vec2(0.5), maxP);
        smear += toRgb(sk_image(p)) * w;
        wSum += w;
    }
    vec3 pigment = smear / max(wSum, 1e-5);

    float eStep = max(1.6 * sc, 0.75);
    float lL = luma(toRgb(sk_image(clamp(coord - vec2(eStep, 0.0), vec2(0.5), maxP))));
    float lR = luma(toRgb(sk_image(clamp(coord + vec2(eStep, 0.0), vec2(0.5), maxP))));
    float lU = luma(toRgb(sk_image(clamp(coord - vec2(0.0, eStep), vec2(0.5), maxP))));
    float lD = luma(toRgb(sk_image(clamp(coord + vec2(0.0, eStep), vec2(0.5), maxP))));
    float edgeMag = length(vec2(lR - lL, lD - lU));
    float edgeMask = sk_smoothstep(0.08, 0.42, edgeMag);

    float toothFine = vnoise(coord / (sc * 1.35));
    float toothMed = vnoise(coord / (sc * 3.4) + vec2(19.3, 7.1));
    float laidLines = 0.5 + 0.5 * sin(coord.y / max(sc * 1.1, 0.2) * 3.14159 + toothMed * 1.5);
    float drySkip = vnoise(vec2(rotCoord.x * 0.14, rotCoord.y * 1.15));
    float paperTooth = toothFine * 0.55 + toothMed * 0.30 + laidLines * 0.15;
    float chalkTexture = mix(paperTooth, drySkip, 0.42);

    vec3 paper = vec3(paperColor.rgb);
    float paperShade = 0.90 + 0.20 * paperTooth;
    vec3 texturedPaper = clamp(paper * paperShade, 0.0, 1.0);

    float pigLum = luma(pigment);
    float papLum = luma(paper);
    float contrastToPaper = clamp(abs(pigLum - papLum) * 1.35 + length(pigment - paper) * 0.45, 0.0, 1.0);

    vec3 chalkColor = mix(pigment, clamp(pigment * 0.88 + vec3(0.18), 0.0, 1.0), pastelSoftness * 0.75);
    float cLum = luma(chalkColor);
    chalkColor = mix(vec3(cLum), chalkColor, 1.08 - pastelSoftness * 0.22);

    float depositBase = clamp(0.28 + 0.72 * contrastToPaper, 0.0, 1.0);
    float grainCutoff = mix(0.0, 0.78 * (1.0 - depositBase * 0.65), paperGrain);
    float toothMask = sk_smoothstep(grainCutoff - 0.16, grainCutoff + 0.24, chalkTexture);
    float coverage = mix(1.0, clamp(depositBase * (0.35 + 0.85 * toothMask), 0.0, 1.0), paperGrain);

    vec3 drawn = mix(texturedPaper, chalkColor, coverage);

    vec3 edgeHighlight = clamp(chalkColor * 0.75 + vec3(0.42), 0.0, 1.0);
    float edgeCatch = edgeMask * edgeChalk * (0.45 + 0.55 * toothFine);
    drawn = mix(drawn, edgeHighlight, clamp(edgeCatch, 0.0, 0.9));

    float dust = (toothFine - 0.5) * 0.10 * paperGrain * (0.4 + 0.6 * coverage);
    drawn = clamp(drawn + vec3(dust), 0.0, 1.0);

    vec3 res = mix(origRgb, drawn, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * origA), float(clamp(origA, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    strokeLength = p_strokeLength;
    strokeAngle = degrees(p_strokeAngle);
    paperGrain = p_paperGrain;
    edgeChalk = p_edgeChalk;
    pastelSoftness = p_pastelSoftness;
    paperColor = p_paperColor;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
