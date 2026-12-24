// Rectangle Wipe - ported to AUREA GLSL from SkSL.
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
float completion;
vec2 center;
float aspect;
float roundness;
float angle;
float feather;
float borderWidth;
vec4 borderColor;
float invert;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }












float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float cornerScale(vec2 k, float ca, float sa, vec2 ratio) {
    vec2 rk = vec2(k.x * ca + k.y * sa, -k.x * sa + k.y * ca);
    return max(abs(rk.x) / max(ratio.x, 0.05), abs(rk.y) / max(ratio.y, 0.05));
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    vec4 src = sk_image(coord);
    if (t <= 0.0) return src;
    if (t >= 1.0) return vec4(0.0);
    vec2 c = center * size;
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    vec2 rel = coord - c;
    vec2 p = vec2(rel.x * ca + rel.y * sa, -rel.x * sa + rel.y * ca);
    float sq = sqrt(max(aspect, 0.05));
    vec2 ratio = vec2(sq, 1.0 / sq);
    float minRatio = min(ratio.x, ratio.y);
    float s0 = cornerScale(vec2(0.0, 0.0) - c, ca, sa, ratio);
    float s1 = cornerScale(vec2(size.x, 0.0) - c, ca, sa, ratio);
    float s2 = cornerScale(vec2(0.0, size.y) - c, ca, sa, ratio);
    float s3 = cornerScale(size - c, ca, sa, ratio);
    float rnd = clamp(roundness, 0.0, 1.0);
    float sMax = max(max(max(s0, s1), max(s2, s3)), 1.0) * (1.0 + 0.42 * rnd);
    float fPx = max(feather * 0.5 * min(size.x, size.y), 1.0);
    float bw = max(borderWidth, 0.0) * max(pxu(), 0.001);
    float margin = fPx + bw * 2.2;
    float pad = margin / max(minRatio, 0.05);
    float s = invert > 0.5 ? mix(-pad, sMax + pad, t) : mix(sMax + pad, -pad, t);
    float sdf = 0.0;
    if (s > 0.0) {
        vec2 halfSize = s * ratio;
        float r = min(halfSize.x, halfSize.y) * rnd;
        vec2 q = abs(p) - halfSize + vec2(r);
        sdf = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - r;
    } else {
        sdf = length(p) - s * minRatio;
    }
    float dPx = invert > 0.5 ? sdf : -sdf;
    float mask = sk_smoothstep(-fPx, fPx, dPx);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-4 ? vec3(src.rgb) / srcA : vec3(0.0);
    float outA = srcA * mask;
    float bA = 0.0;
    float bCore = 0.0;
    if (bw > 0.01) {
        float env = sk_smoothstep(0.0, 0.06, t) * sk_smoothstep(1.0, 0.94, t) * sk_smoothstep(0.0, 0.5, bw);
        float u1 = abs(dPx) / max(bw * 0.45, 0.5);
        float u2 = abs(dPx) / max(bw * 1.15, 1.0);
        bCore = exp(-u1 * u1) * env;
        float bGlow = exp(-u2 * u2) * 0.45 * env;
        bA = clamp((bCore * 0.9 + bGlow * 0.5) * srcA, 0.0, 1.0);
    }
    vec3 bCol = mix(vec3(borderColor.rgb), vec3(1.0), bCore * 0.35);
    float compA = bA + outA * (1.0 - bA);
    vec3 compRgb = bCol * bA + srcRgb * outA * (1.0 - bA) + bCol * (bCore * 0.3 * srcA);
    return vec4(vec3(clamp(compRgb, 0.0, compA)), float(clamp(compA, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    center = p_center;
    aspect = p_aspect;
    roundness = p_roundness;
    angle = degrees(p_angle);
    feather = p_feather;
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
