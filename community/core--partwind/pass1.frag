// Part Wind - ported to AUREA GLSL from SkSL.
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
vec2 layer;
mat3 toLayer;
mat3 fromLayer;
vec2 root;
vec2 tip;
float direction;
float strength;
float speed;
float waves;
float push;
float gusts;
vec2 swing(vec2 p) {
    vec2 a = root * layer;
    vec2 d = tip * layer - a;
    float len = max(length(d), 1.0);
    float s = clamp(dot(p - a, d) / (len * len), 0.0, 1.25);
    float hold = s * s * (3.0 - min(s, 1.0) * 2.0);
    float turn = 6.28318531;
    float phase = turn * (time * speed - waves * s);
    float flow = sin(phase) + 0.35 * sin(phase * 1.7 + 1.3);
    float gust = 1.0 + gusts * (0.6 * sin(turn * time * speed * 0.23 + 0.7) + 0.4 * sin(turn * time * speed * 0.41 + 2.1));
    float r = radians(direction);
    return vec2(cos(r), sin(r)) * len * strength * hold * gust * (push + (1.0 - 0.5 * push) * 0.74 * flow);
}
vec4 sk_main(vec2 coord) {
    vec3 h = toLayer * vec3(coord, 1.0);
    vec2 p = h.xy / h.z;
    vec2 q = p;
    for (int i = 0; i < 5; i++) q = p - swing(q);
    vec3 g = fromLayer * vec3(q, 1.0);
    return sk_image(g.xy / g.z);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    root = p_root;
    tip = p_tip;
    direction = degrees(p_direction);
    strength = p_strength;
    speed = p_speed;
    waves = p_waves;
    push = p_push;
    gusts = p_gusts;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
