// Whip Pan - ported to AUREA GLSL from SkSL.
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
float angle;
float turns;
float blur;
float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 fold(vec2 p) { vec2 m = mod(p, size * 2.0); return clamp(size - abs(m - size), vec2(0.5), max(size - 0.5, vec2(0.5))); }
vec4 sk_main(vec2 coord) {
    float t = clamp(progress, 0.0, 1.0);
    if (t <= 0.0 || t >= 1.0) return sk_image(coord);
    if (coord.x < 0.0 || coord.y < 0.0 || coord.x > size.x || coord.y > size.y) return vec4(0.0);
    float a = radians(angle);
    vec2 dir = vec2(cos(a), sin(a));
    vec2 snap = abs(dir.x) >= abs(dir.y) ? vec2(sign(dir.x) * 2.0 * size.x * turns, dir.y * size.y * 0.35 * sin(t * 3.14159265)) : vec2(dir.x * size.x * 0.35 * sin(t * 3.14159265), sign(dir.y) * 2.0 * size.y * turns);
    float eased = t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
    float pace = 30.0 * t * t * (1.0 - t) * (1.0 - t) / 1.875;
    vec2 at = abs(dir.x) >= abs(dir.y) ? vec2(snap.x * eased, snap.y) : vec2(snap.x, snap.y * eased);
    vec2 smear = dir * max(size.x, size.y) * 0.22 * pace * blur;
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 24; i++) sum += sk_image(fold(coord - at + smear * ((float(i) + hash1(coord)) / 24.0 - 0.5)));
    return sum / 24.0;
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    progress = p_progress;
    angle = degrees(p_angle);
    turns = p_turns;
    blur = p_blur;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
