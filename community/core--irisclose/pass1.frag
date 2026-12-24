// Iris Close - ported to AUREA GLSL from SkSL.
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
float progress;
float sides;
float star;
float spin;
vec2 center;
float feather;
float outward;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    if (progress <= 0.0) return c;
    if (progress >= 1.0) return vec4(0.0);
    vec2 p = coord - size * 0.5 - center;
    float r = length(p);
    float n = floor(sides + 0.5);
    if (n >= 3.0) {
        float part = 6.2831853 / n;
        float turn = mod(atan(p.y, p.x) + radians(spin) + 1.5707963, part) - part * 0.5;
        float flat_ = cos(turn) / cos(part * 0.5);
        float point_ = 1.0 + star * 1.6 * (1.0 - abs(turn) / (part * 0.5));
        r *= mix(flat_, point_, clamp(star, 0.0, 1.0));
    }
    float soft = max(feather, 0.5);
    float far = (length(size) * 0.5 + length(center)) * (n >= 3.0 ? 1.0 / cos(3.14159265 / n) + star * 1.6 : 1.0) + soft;
    float at = (outward > 0.5 ? progress : 1.0 - progress) * (far + soft) - soft;
    float inside = 1.0 - sk_smoothstep(at - soft, at + soft, r);
    return c * float(outward > 0.5 ? 1.0 - inside : inside);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    progress = p_progress;
    sides = p_sides;
    star = p_star;
    spin = degrees(p_spin);
    center = vec2(p_centerX, p_centerY);
    feather = p_feather;
    outward = p_outward;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
