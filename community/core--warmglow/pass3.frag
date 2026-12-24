// Warm Glow - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
vec4 sk_blurred(vec2 p) { return textureLod(blurredv, p / aurea.region.zw, 0.0); }
float blur;
float mask;
vec2 maskCenter;
float maskWidth;
float maskHeight;
float sides;
float feather;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float inside(vec2 coord) {
    if (mask < 0.5) return 1.0;
    vec2 reach = max(vec2(maskWidth, maskHeight) * size * 0.5, vec2(0.5));
    vec2 p = coord - maskCenter * size;
    float unit = min(reach.x, reach.y);
    float d = 0.0;
    if (mask < 1.5) {
        vec2 q = abs(p) - reach;
        d = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0);
    } else if (mask < 2.5) {
        d = (length(p / reach) - 1.0) * unit;
    } else {
        float n = clamp(floor(sides + 0.5), 3.0, 12.0);
        vec2 u = p / reach;
        float seg = 6.2831853 / n;
        float a = atan(u.x, -u.y);
        float k = (floor(a / seg) + 0.5) * seg;
        d = (length(u) * cos(a - k) - cos(seg * 0.5)) * unit;
    }
    float soft = max(clamp(feather, 0.0, 1.0) * unit, 0.75);
    return 1.0 - sk_smoothstep(-soft, soft, d);
}
vec4 sk_main(vec2 coord) {
    vec4 o = vec4(sk_image(coord));
    float m = inside(coord);
    if (m <= 0.0) return vec4(o);
    vec4 b = vec4(sk_blurred(coord));
    vec4 r = vec4(b.rgb + o.rgb - max(b.rgb * o.a, o.rgb * b.a), b.a + o.a - b.a * o.a);
    return vec4(mix(o, r, m));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    blur = p_blur;
    mask = p_mask;
    maskCenter = p_maskCenter;
    maskWidth = p_maskWidth;
    maskHeight = p_maskHeight;
    sides = p_sides;
    feather = p_feather;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
