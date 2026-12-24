// Color Halftone - ported to AUREA GLSL from SkSL.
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
float dotSize;
float angle;
float softness;
float inkStrength;
float blackLevel;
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

vec4 rgbToCmyk(vec3 rgb, float kFactor) {
    float kRaw = 1.0 - max(max(rgb.r, rgb.g), rgb.b);
    float k = clamp(kRaw * kFactor, 0.0, 0.98);
    float inv = 1.0 / max(1.0 - k, 1e-4);
    float c = clamp((1.0 - rgb.r - k) * inv, 0.0, 1.0);
    float m = clamp((1.0 - rgb.g - k) * inv, 0.0, 1.0);
    float y = clamp((1.0 - rgb.b - k) * inv, 0.0, 1.0);
    return vec4(c, m, y, k);
}

vec3 sampleCell(vec2 center, float cellPx, vec2 maxP) {
    float q = cellPx * 0.24;
    vec3 s0 = toRgb(sk_image(clamp(center + vec2(q, q), vec2(0.5), maxP)));
    vec3 s1 = toRgb(sk_image(clamp(center + vec2(-q, q), vec2(0.5), maxP)));
    vec3 s2 = toRgb(sk_image(clamp(center + vec2(q, -q), vec2(0.5), maxP)));
    vec3 s3 = toRgb(sk_image(clamp(center + vec2(-q, -q), vec2(0.5), maxP)));
    return 0.25 * (s0 + s1 + s2 + s3);
}

float plateDot(vec2 coord, vec2 mid, float cellPx, float deg, int chan, float kFactor, float aa, vec2 maxP) {
    float rad = radians(deg);
    float cs = cos(rad);
    float sn = sin(rad);
    vec2 rel = coord - mid;
    vec2 rot = vec2(rel.x * cs + rel.y * sn, -rel.x * sn + rel.y * cs);
    vec2 cellIdx = floor(rot / cellPx);
    vec2 local = (rot / cellPx) - (cellIdx + 0.5);
    float dist = length(local);

    vec2 ccRot = (cellIdx + 0.5) * cellPx;
    vec2 cc = mid + vec2(ccRot.x * cs - ccRot.y * sn, ccRot.x * sn + ccRot.y * cs);
    vec4 cmyk = rgbToCmyk(sampleCell(cc, cellPx, maxP), kFactor);
    float v = chan == 0 ? cmyk.x : (chan == 1 ? cmyk.y : (chan == 2 ? cmyk.z : cmyk.w));
    float r = sqrt(max(v, 0.0)) * 0.72;
    float m = 1.0 - sk_smoothstep(r - aa, r + aa, dist);
    return m * sk_smoothstep(0.005, 0.03, v);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float sc = max(pxu(), 1e-4);
    float cellPx = max(dotSize * sc, 2.0);
    float aa = max(1.1 / cellPx, 0.025) + softness * 0.28;
    vec2 mid = size * 0.5;

    float cDot = plateDot(coord, mid, cellPx, angle + 15.0, 0, blackLevel, aa, maxP);
    float mDot = plateDot(coord, mid, cellPx, angle + 75.0, 1, blackLevel, aa, maxP);
    float yDot = plateDot(coord, mid, cellPx, angle, 2, blackLevel, aa, maxP);
    float kDot = plateDot(coord, mid, cellPx, angle + 45.0, 3, blackLevel, aa, maxP);

    float s = clamp(inkStrength, 0.0, 1.4);
    vec3 inkC = mix(vec3(1.0), vec3(0.04, 0.91, 0.98), clamp(cDot * s, 0.0, 1.0));
    vec3 inkM = mix(vec3(1.0), vec3(0.96, 0.05, 0.82), clamp(mDot * s, 0.0, 1.0));
    vec3 inkY = mix(vec3(1.0), vec3(0.99, 0.96, 0.05), clamp(yDot * s, 0.0, 1.0));
    vec3 inkK = mix(vec3(1.0), vec3(0.05, 0.05, 0.06), clamp(kDot * s, 0.0, 1.0));

    vec3 printed = clamp(vec3(paperColor.rgb) * inkC * inkM * inkY * inkK, 0.0, 1.0);
    vec3 res = mix(origRgb, printed, mixAmount);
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
    dotSize = p_dotSize;
    angle = degrees(p_angle);
    softness = p_softness;
    inkStrength = p_inkStrength;
    blackLevel = p_blackLevel;
    paperColor = p_paperColor;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
