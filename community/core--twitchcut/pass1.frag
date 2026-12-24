// Twitch Cut - ported to AUREA GLSL from SkSL.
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
float rate;
float hold;
float move;
float tilt;
float zoom;
float split;
float flash;
float seed;
float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec4 sk_main(vec2 coord) {
    float beat = time * rate;
    float id = floor(beat) + seed * 41.0;
    float f = fract(beat) / max(hold, 0.01);
    if (f >= 1.0) return sk_image(coord);
    float power = (1.0 - f) * (1.0 - f);
    float step_ = floor(f * 4.0);
    vec2 rnd = vec2(hash1(vec2(id, step_ + 1.0)), hash1(vec2(id, step_ + 11.0))) * 2.0 - 1.0;
    float turn = radians(tilt) * (hash1(vec2(id, step_ + 21.0)) * 2.0 - 1.0) * power;
    vec2 p = coord - size * 0.5 - rnd * move * power;
    p = vec2(cos(turn) * p.x + sin(turn) * p.y, -sin(turn) * p.x + cos(turn) * p.y) / (1.0 + zoom * power);
    p += size * 0.5;
    vec2 gap = vec2(split * power, 0.0);
    vec4 l = sk_image(p - gap);
    vec4 m = sk_image(p);
    vec4 r = sk_image(p + gap);
    float alpha = max(m.a, max(l.a, r.a));
    vec3 rgb = vec3(l.r, m.g, r.b);
    rgb = mix(rgb, vec3(alpha), float(clamp(flash * power, 0.0, 1.0)));
    return vec4(rgb, alpha);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    rate = p_rate;
    hold = p_hold;
    move = p_move;
    tilt = p_tilt;
    zoom = p_zoom;
    split = p_split;
    flash = p_flash;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
