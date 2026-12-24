// BPM Pulse - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float bpm;
float firstBeat;
float every;
float fade;
float zoom;
float shake;
float turn;
float split;
float hash(float n) { return fract(sin(n * 127.1 + 11.7) * 43758.5453); }
float gap() { float n = every < 0.5 ? 0.5 : (every < 1.5 ? 1.0 : (every < 2.5 ? 2.0 : 4.0)); return n * 60.0 / clamp(bpm, 20.0, 400.0); }
float hit() { return floor((time - firstBeat) / gap() + 0.0005); }
float since() { return max(time - firstBeat - hit() * gap(), 0.0); }
float power() { return hit() < 0.0 ? 0.0 : exp(-since() * 4.0 / max(fade, 0.02)); }




vec4 sk_main(vec2 coord) {
    float k = power();
    if (k < 0.002) return sk_image(coord);
    vec2 mid = size * 0.5;
    float way = hash(hit()) * 6.28318;
    float swing = cos(since() * 55.0);
    vec2 move = vec2(cos(way), sin(way)) * shake * min(size.x, size.y) * k * swing;
    float a = -radians(turn) * k * (hash(hit() + 3.0) < 0.5 ? -1.0 : 1.0);
    vec2 d = coord - mid - move;
    d = vec2(cos(a) * d.x - sin(a) * d.y, sin(a) * d.x + cos(a) * d.y) / max(1.0 + zoom * k, 0.05);
    vec2 q = mid + d;
    vec2 off = d * split * k * 4.0;
    vec4 c = sk_image(q);
    vec4 r = sk_image(q - off);
    vec4 b = sk_image(q + off);
    return vec4(r.r, c.g, b.b, max(c.a, max(r.a, b.a)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    bpm = p_bpm;
    firstBeat = p_firstBeat;
    every = p_every;
    fade = p_fade;
    zoom = p_zoom;
    shake = p_shake;
    turn = p_turn;
    split = p_split;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
