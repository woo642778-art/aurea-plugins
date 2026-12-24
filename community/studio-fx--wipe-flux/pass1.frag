// Flux Wipe - ported to AUREA GLSL from SkSL.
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
float completion;
float scale;
float swirl;
float feather;
float borderWidth;
vec4 borderColor;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float hash21(vec2 p, float s) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031 + s * 0.1173);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p, float s) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i, s);
    float b = hash21(i + vec2(1.0, 0.0), s);
    float c = hash21(i + vec2(0.0, 1.0), s);
    float d = hash21(i + vec2(1.0, 1.0), s);
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y) * 2.0 - 1.0;
}

float fbm4(vec2 p, float s) {
    float sum = 0.0;
    float amp = 0.5;
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 4; i++) {
        sum += amp * vnoise(p, s + float(i) * 2.13);
        p = rot * p * 2.02 + vec2(7.1, -5.4);
        amp *= 0.52;
    }
    return sum;
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    float minDim = max(min(size.x, size.y), 1.0);
    float freq = mix(7.5, 1.6, clamp(scale, 0.0, 1.0));
    vec2 p = (coord - size * 0.5) / minDim * freq + vec2(seed * 1.29, -seed * 0.77);
    float sw = mix(0.2, 2.2, clamp(swirl, 0.0, 1.0));
    vec2 q = vec2(fbm4(p, seed), fbm4(p + vec2(5.2, 1.3), seed + 4.1));
    float theta = (q.x - q.y) * sw * 1.4;
    float cs = cos(theta);
    float sn = sin(theta);
    vec2 qRot = vec2(q.x * cs - q.y * sn, q.x * sn + q.y * cs);
    vec2 p1 = p + sw * 1.15 * qRot;
    vec2 r = vec2(fbm4(p1 + vec2(1.7, 9.2), seed + 8.3), fbm4(p1 + vec2(8.3, 2.8), seed + 12.7));
    float f = fbm4(p + sw * 1.35 * r, seed + 17.9);
    float fluxVal = sk_smoothstep(0.12, 0.88, f * 0.58 + 0.5 + (r.x - r.y) * 0.08);
    float fw = mix(0.008, 0.24, clamp(feather, 0.0, 1.0));
    float bw = clamp(borderWidth, 0.0, 1.0);
    float gw = bw * 0.14;
    float margin = max(fw, gw) + 0.006;
    float thresh = mix(-margin, 1.0 + margin, t);
    float mask = sk_smoothstep(thresh - fw, thresh + fw, fluxVal);
    float env = sk_smoothstep(0.0, 0.05, t) * sk_smoothstep(1.0, 0.95, t);
    float edgeDist = abs(fluxVal - thresh);
    float shear = clamp(length(r - q) * 0.85, 0.0, 1.0);
    float rim = bw > 0.001 ? exp(-(edgeDist * edgeDist) / max(gw * gw * 0.28, 1e-5)) * (0.7 + 0.5 * shear) * env : 0.0;
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    float layerA = srcA * mask;
    float glowA = clamp(rim * 0.9, 0.0, 1.0) * srcA;
    float outA = clamp(layerA + glowA * (1.0 - layerA), 0.0, 1.0);
    vec3 flowTint = mix(vec3(borderColor.rgb), vec3(1.0), clamp(rim * 0.35, 0.0, 0.5));
    vec3 outRgb = min(vec3(src.rgb) * mask + flowTint * glowA, vec3(outA));
    return vec4(vec3(outRgb), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    scale = p_scale;
    swirl = p_swirl;
    feather = p_feather;
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
