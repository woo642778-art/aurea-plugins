// Cellular Texture - ported to AUREA GLSL from SkSL.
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
float style;
float scale;
float jitter;
float contrast;
float speed;
vec4 color1;
vec4 color2;
float blend;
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
    vec3 p3 = fract((vec3(p.xyx) + vec3(17.31, 41.17, 17.31)) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec2 cellPoint(vec2 cell, float t, float jit) {
    vec2 h = hash22(cell);
    vec2 anim = 0.5 + 0.42 * sin(t * 1.4 + 6.2831853 * h + vec2(0.0, 1.5707963));
    return mix(vec2(0.5), anim, jit);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.5);
    vec2 n = floor(p);
    vec2 f = fract(p);
    float t = time * speed;

    float md = 8.0;
    vec2 mr = vec2(0.0);
    vec2 mg = vec2(0.0);
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = vec2(float(x), float(y));
            vec2 o = cellPoint(n + g, t, jitter);
            vec2 r = g + o - f;
            float d = dot(r, r);
            if (d < md) {
                md = d;
                mr = r;
                mg = g;
            }
        }
    }

    float dEdge = 8.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = mg + vec2(float(x), float(y));
            vec2 o = cellPoint(n + g, t, jitter);
            vec2 r = g + o - f;
            vec2 diff = r - mr;
            float dl = dot(diff, diff);
            if (dl > 1e-5) {
                float ed = dot(0.5 * (mr + r), diff / sqrt(dl));
                dEdge = min(dEdge, ed);
            }
        }
    }

    float d1 = sqrt(max(md, 0.0));
    vec2 cid = n + mg;
    vec2 ch = hash22(cid + vec2(5.2, 9.7));
    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 texCol = c2;

    if (style < 0.5) {
        float edge = sk_smoothstep(0.015, 0.14, dEdge);
        float dome = clamp(1.0 - d1 * 0.9, 0.0, 1.0);
        float v = edge * (0.42 + 0.5 * dome + 0.22 * (ch.x - 0.5));
        v = clamp((v - 0.5) * contrast + 0.5, 0.0, 1.0);
        texCol = mix(c2, c1, v);
        texCol = mix(c2 * 0.45, texCol, sk_smoothstep(0.0, 0.045, dEdge));
    } else if (style < 1.5) {
        float w = 0.018 + 0.14 / max(contrast, 0.25);
        float crack = 1.0 - sk_smoothstep(0.008, w, dEdge);
        float halo = exp(-dEdge * (3.5 + contrast * 2.2)) * 0.42;
        float plate = 0.1 * ch.x * (1.0 - crack);
        float v = clamp(crack + halo + plate, 0.0, 1.0);
        texCol = mix(c2, c1, v);
    } else {
        float rad = 0.36 + 0.14 * ch.y;
        float foam = sk_smoothstep(0.0, 0.045, dEdge);
        float mask = (1.0 - sk_smoothstep(rad - 0.04, rad + 0.02, d1)) * foam;
        vec2 bn = -mr / max(rad, 1e-4);
        float r2 = clamp(dot(bn, bn), 0.0, 1.0);
        float bz = sqrt(max(1.0 - r2, 0.0));
        vec3 N = normalize(vec3(bn.x, bn.y, max(bz, 1e-4)));
        vec3 L = normalize(vec3(-0.45, -0.55, 0.7));
        vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
        float rim = sk_pow(max(1.0 - bz, 1e-5), 2.0);
        float diff = max(dot(N, L), 0.0);
        float spec = sk_pow(max(dot(N, H), 1e-5), 26.0);
        float v = clamp((0.25 + 0.55 * rim + 0.3 * diff) * mask, 0.0, 1.0);
        v = clamp((v - 0.5) * contrast + 0.5, 0.0, 1.0) * mask;
        texCol = mix(c2, c1, v) + vec3(1.0) * spec * mask * 0.85;
    }

    texCol = clamp(texCol, 0.0, 1.0);
    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    style = p_style;
    scale = p_scale;
    jitter = p_jitter;
    contrast = p_contrast;
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
