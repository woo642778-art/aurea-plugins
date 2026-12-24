// Spots Texture - ported to AUREA GLSL from SkSL.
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
float spotSize;
float softness;
float jitter;
float aspect;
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













vec2 hash22(vec2 p) {
    vec3 p3 = fract((vec3(p.xyx) + vec3(17.31, 41.17, 17.31)) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    float sc = max(scale, 0.5);
    float asp = max(aspect, 0.2);
    vec2 p = vec2(uv.x / asp, uv.y) * sc;
    vec2 n = floor(p);
    vec2 f = fract(p);
    float t = time * speed;
    float pxP = sc / (m * min(asp, 1.0));

    float spotMask = 0.0;
    float spotTone = 1.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 g = vec2(float(x), float(y));
            vec2 id = n + g;
            vec2 h = hash22(id);
            vec2 h2 = hash22(id + vec2(19.4, 33.7));
            vec2 anim = 0.5 + 0.34 * sin(t * 1.15 + 6.2831853 * h + vec2(0.0, 1.85));
            vec2 pos = mix(vec2(0.5), anim, jitter);
            vec2 diff = g + pos - f;
            float ang = (dot(diff, diff) > 1e-10) ? atan(diff.y, diff.x) : 0.0;
            float wobble = 1.0 + jitter * (0.12 * sin(ang * 2.0 + h.x * 6.2831853) + 0.07 * sin(ang * 3.0 + h.y * 6.2831853));
            float d = length(diff) / max(wobble, 0.5);
            float radVar = mix(1.0, 0.62 + 0.62 * h2.x, jitter);
            float rad = clamp(spotSize * 0.48 * radVar, 0.02, 0.68);
            float edgeW = max(pxP * 1.5, softness * rad * 1.15);
            float s = 1.0 - sk_smoothstep(max(rad - edgeW, 0.0), rad + edgeW, d);
            if (s > spotMask) {
                spotMask = s;
                float shade = 0.9 + 0.14 * (1.0 - clamp(d / max(rad, 0.01), 0.0, 1.0));
                spotTone = shade * mix(1.0, 0.86 + 0.24 * h2.y, jitter);
            }
        }
    }

    vec3 c1 = vec3(color1.rgb) * spotTone;
    vec3 c2 = vec3(color2.rgb);
    vec3 texCol = clamp(mix(c2, c1, spotMask), 0.0, 1.0);

    float a = float(src.a);
    vec3 srcRgb = a > 1e-5 ? vec3(src.rgb) / a : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    spotSize = p_spotSize;
    softness = p_softness;
    jitter = p_jitter;
    aspect = p_aspect;
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
