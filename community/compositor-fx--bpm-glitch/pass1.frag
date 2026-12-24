// BPM Glitch - ported to AUREA GLSL from SkSL.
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
float strength;
float slices;
float split;
float hash(float n) { return fract(sin(n * 127.1 + 11.7) * 43758.5453); }
float gap() { float n = every < 0.5 ? 0.5 : (every < 1.5 ? 1.0 : (every < 2.5 ? 2.0 : 4.0)); return n * 60.0 / clamp(bpm, 20.0, 400.0); }
float hit() { return floor((time - firstBeat) / gap() + 0.0005); }
float since() { return max(time - firstBeat - hit() * gap(), 0.0); }
float power() { return hit() < 0.0 ? 0.0 : exp(-since() * 4.0 / max(fade, 0.02)); }



vec4 wholePicture(vec2 coord) {
    float k = power();
    if (k < 0.01) return sk_image(coord);
    float row = floor(coord.y / max(size.y, 1.0) * slices + hash(hit() + 5.0));
    float seed = row * 1.37 + hit() * 17.0 + floor(since() * 24.0) * 3.1;
    float on = step(0.45, hash(seed));
    vec2 q = coord;
    q.x -= (hash(seed + 9.0) - 0.5) * 2.0 * strength * size.x * k * on;
    q.x = clamp(q.x, 0.5, size.x - 0.5);
    vec2 off = vec2(split * size.x * k, 0.0);
    vec4 c = sk_image(q);
    vec4 r = sk_image(clamp(q - off, vec2(0.5), size - 0.5));
    vec4 b = sk_image(clamp(q + off, vec2(0.5), size - 0.5));
    return vec4(r.r, c.g, b.b, max(c.a, max(r.a, b.a)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    bpm = p_bpm;
    firstBeat = p_firstBeat;
    every = p_every;
    fade = p_fade;
    strength = p_strength;
    slices = p_slices;
    split = p_split;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
