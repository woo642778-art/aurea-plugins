// Speed Lines - ported to AUREA GLSL from SkSL.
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
float count;
float density;
float gap;
float uneven;
float rate;
vec2 center;
vec4 tint;
float opacity;
float inside;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }













float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }

vec4 lay(vec4 c, vec3 rgb, float a) { a = clamp(a, 0.0, 1.0); return vec4(vec3(clamp(rgb, 0.0, 1.0) * a), float(a)) + c * float(1.0 - a); }
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    vec2 p = (coord - size * 0.5 - center) / max(size * 0.5, vec2(1.0));
    float r = length(p);
    float n = max(floor(count), 4.0);
    float at = (atan(p.y, p.x) / 6.2831853 + 0.5) * n;
    float id = floor(at);
    float shot = floor(time * rate) * 7.0 + seed * 3.0;
    float on = step(1.0 - density, hash1(vec2(id, shot)));
    float tip = gap + uneven * 0.6 * hash1(vec2(id, shot + 3.0));
    float wide = clamp((r - tip) / max(1.5 - tip, 0.1), 0.0, 1.0) * (0.35 + 0.65 * hash1(vec2(id, shot + 5.0)));
    float off = abs(fract(at) - 0.5) * 2.0;
    float blur = n / max(6.2831853 * length(coord - size * 0.5 - center), 1.0) * 1.6;
    float k = on * step(tip, r) * (1.0 - sk_smoothstep(wide - blur, wide + blur, off)) * sk_smoothstep(0.0, 0.06, wide);
    return lay(c, vec3(tint.rgb), k * opacity * float(tint.a) * (inside > 0.5 ? float(c.a) : 1.0));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    count = p_count;
    density = p_density;
    gap = p_gap;
    uneven = p_uneven;
    rate = p_rate;
    center = vec2(p_centerX, p_centerY);
    tint = p_tint;
    opacity = p_opacity;
    inside = p_inside;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
