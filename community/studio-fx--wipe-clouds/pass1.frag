// Clouds Wipe - ported to AUREA GLSL from SkSL.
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
float detail;
float feather;
float sweep;
float angle;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










vec2 grad2(vec2 p, float s) {
    float h = fract(sin(dot(p, vec2(127.1, 311.7)) + s * 17.31) * 43758.5453);
    float a = h * 6.2831853;
    return vec2(cos(a), sin(a));
}

float gnoise(vec2 p, float s) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = dot(grad2(i, s), f);
    float b = dot(grad2(i + vec2(1.0, 0.0), s), f - vec2(1.0, 0.0));
    float c = dot(grad2(i + vec2(0.0, 1.0), s), f - vec2(0.0, 1.0));
    float d = dot(grad2(i + vec2(1.0, 1.0), s), f - vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float cloudFbm(vec2 p, float pers, float s) {
    float sum = 0.0;
    float amp = 0.5;
    float ampSum = 0.0;
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 6; i++) {
        sum += amp * gnoise(p, s + float(i) * 3.17);
        ampSum += amp;
        p = rot * p * 2.03 + vec2(13.7, -9.2);
        amp *= pers;
    }
    return sum / max(ampSum, 1e-4);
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
    float freq = mix(9.0, 1.8, clamp(scale, 0.0, 1.0));
    vec2 p = (coord - size * 0.5) / minDim * freq + vec2(seed * 1.43, -seed * 0.89);
    float pers = mix(0.32, 0.64, clamp(detail, 0.0, 1.0));
    float n = cloudFbm(p, pers, seed);
    float cloudVal = sk_smoothstep(0.14, 0.86, n * 0.68 + 0.5);
    float a = radians(angle);
    vec2 dir = vec2(cos(a), sin(a));
    vec2 uvC = coord / max(size, vec2(1.0)) - 0.5;
    float grad = clamp(dot(uvC, dir) * 0.85 + 0.5, 0.0, 1.0);
    float val = mix(cloudVal, grad, clamp(sweep, 0.0, 1.0) * 0.72);
    float fw = mix(0.015, 0.36, clamp(feather, 0.0, 1.0));
    float thresh = mix(-fw, 1.0 + fw, t);
    float mask = sk_smoothstep(thresh - fw, thresh + fw, val);
    vec4 src = sk_image(coord);
    return src * float(mask);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    scale = p_scale;
    detail = p_detail;
    feather = p_feather;
    sweep = p_sweep;
    angle = degrees(p_angle);
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
