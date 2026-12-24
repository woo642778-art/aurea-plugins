// Slice Rush - ported to AUREA GLSL from SkSL.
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
float count;
float angle;
float stagger;
float split;
float oneway;
float seed;
float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec4 sk_main(vec2 coord) {
    if (progress <= 0.0) return sk_image(coord);
    if (progress >= 1.0) return vec4(0.0);
    float a = radians(angle);
    vec2 along = vec2(cos(a), sin(a));
    vec2 across = vec2(-along.y, along.x);
    float tall = max(abs(size.x * across.x) + abs(size.y * across.y), 1.0);
    float wide = abs(size.x * along.x) + abs(size.y * along.y);
    float id = floor((dot(coord - size * 0.5, across) / tall + 0.5) * max(count, 1.0));
    float own = clamp(progress * (1.0 + stagger) - hash1(vec2(id, seed)) * stagger, 0.0, 1.0);
    float way = oneway > 0.5 || mod(id, 2.0) < 0.5 ? 1.0 : -1.0;
    vec2 gap = along * split * sin(own * 3.14159265);
    vec2 p = coord - along * way * own * own * own * (wide + split * 2.0);
    vec4 r = sk_image(p + gap);
    vec4 g = sk_image(p);
    vec4 b = sk_image(p - gap);
    return vec4(r.r, g.g, b.b, max(g.a, max(r.a, b.a)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    progress = p_progress;
    count = p_count;
    angle = degrees(p_angle);
    stagger = p_stagger;
    split = p_split;
    oneway = p_oneway;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
