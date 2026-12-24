// Micro Texture - ported to AUREA GLSL from SkSL.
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
float filamentDensity;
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










float hash21(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(13.7, 53.3, 13.7)) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec2 hash22(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(17.31, 41.17, 17.31)) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec2 grad2(vec2 i) {
    float a = hash21(i) * 6.2831853;
    return vec2(cos(a), sin(a));
}

float gnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n00 = dot(grad2(i), f);
    float n10 = dot(grad2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
    float n01 = dot(grad2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
    float n11 = dot(grad2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));
    return mix(mix(n00, n10, u.x), mix(n01, n11, u.x), u.y);
}

float filamentLayer(vec2 p, float t, float seed) {
    vec2 w = vec2(
        gnoise(p * 1.15 + vec2(seed, t * 0.28)),
        gnoise(p * 1.15 + vec2(seed + 7.4, -t * 0.24))
    );
    vec2 q = p + w * 0.85;
    float ridge = abs(gnoise(q * 2.1 + vec2(t * 0.15, -t * 0.12)));
    float core = 1.0 - sk_smoothstep(0.012, 0.068, ridge);
    float halo = exp(-ridge * 16.0) * 0.48;
    float cluster = sk_smoothstep(-0.22, 0.28, gnoise(p * 0.85 + vec2(seed + 3.1, 1.7)));
    return (core * 0.85 + halo) * cluster;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    vec2 p = uv * max(scale, 0.5);
    float t = time * speed;

    float bgMist = 0.5 + 0.5 * gnoise(p * 0.65 + vec2(t * 0.06, -t * 0.05));

    mat2 rot1 = mat2(0.866, -0.5, 0.5, 0.866);
    float fil1 = filamentLayer(p * 1.1, t, 1.2);
    float fil2 = filamentLayer(rot1 * p * 1.65 + vec2(4.7, 2.1), t * 1.25, 9.8);
    float filaments = clamp((fil1 + fil2 * 0.68) * filamentDensity * 1.25, 0.0, 1.4);

    vec2 cp = p * 0.92;
    vec2 cn = floor(cp);
    vec2 cf = fract(cp);
    float cellLum = 0.0;
    float cellCore = 0.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = vec2(float(x), float(y));
            vec2 id = cn + g;
            vec2 h = hash22(id);
            if (h.x > 0.62) continue;
            vec2 drift = 0.5 + 0.34 * sin(t * 0.85 + 6.2831853 * h + vec2(0.0, 1.9));
            vec2 diff = g + drift - cf;
            float d = length(diff);
            float rad = 0.14 + 0.18 * h.y;
            float ring = exp(-abs(d - rad) * 30.0) * 0.9;
            float body = (1.0 - sk_smoothstep(rad * 0.7, rad * 1.06, d)) * 0.24;
            vec2 nucOff = (h - 0.5) * rad * 0.55;
            float nuc = exp(-length(diff - nucOff) * 22.0) * 0.55;
            cellLum += ring + body;
            cellCore += nuc;
        }
    }

    vec2 sp = p * 3.2;
    vec2 sn = floor(sp);
    vec2 sf = fract(sp);
    float spores = 0.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = vec2(float(x), float(y));
            vec2 id = sn + g;
            vec2 h = hash22(id + vec2(37.2, 19.5));
            if (h.x > 0.48) continue;
            vec2 pos = 0.5 + 0.38 * sin(t * 1.1 + 6.2831853 * h + vec2(0.4, 2.3));
            float d = length(g + pos - sf);
            float rad = 0.045 + 0.06 * h.y;
            float dotVal = (1.0 - sk_smoothstep(rad * 0.4, rad * 1.4, d)) * (0.45 + 0.55 * h.y);
            spores += dotVal;
        }
    }

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 cHi = min(c1 * 1.3 + vec3(0.22), vec3(1.0));
    vec3 base = mix(c2 * 0.72, mix(c2 * 1.45, c1, 0.12), bgMist);
    float intensity = clamp(filaments * 0.78 + cellLum * 0.72 + spores * 0.65, 0.0, 1.0);
    float hot = clamp(filaments * 0.42 + cellCore * 0.75 + spores * 0.38, 0.0, 1.0);
    vec3 texCol = mix(base, c1, intensity);
    texCol = mix(texCol, cHi, sk_smoothstep(0.35, 0.95, hot) * 0.7);
    texCol = clamp(texCol, 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    filamentDensity = p_filamentDensity;
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
