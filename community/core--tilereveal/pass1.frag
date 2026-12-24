// Tile Reveal - ported to AUREA GLSL from SkSL.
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
float tile;
float angle;
float spread;
float scatter;
float turn;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec4 sk_main(vec2 coord) {
    float side = max(tile, 4.0);
    vec2 cell = floor(coord / side);
    vec2 mid = (cell + 0.5) * side;
    float a = radians(angle);
    vec2 dir = vec2(cos(a), sin(a));
    float span = max(abs(size.x * dir.x) + abs(size.y * dir.y), 1.0);
    float order = clamp(dot(mid - size * 0.5, dir) / span + 0.5, 0.0, 1.0);
    order = mix(order, hash1(cell + 3.0), scatter);
    float lead = clamp(spread, 0.0, 0.95);
    float k = clamp((progress - order * lead) / (1.0 - lead), 0.0, 1.0);
    k = k * k * (3.0 - 2.0 * k);
    if (k >= 0.999) return vec4(0.0);
    float scale = 1.0 - k;
    float t = radians(turn) * k;
    vec2 p = coord - mid;
    p = vec2(cos(t) * p.x + sin(t) * p.y, -sin(t) * p.x + cos(t) * p.y) / scale;
    vec2 d = abs(p) - side * 0.5;
    float inside = k <= 0.0 ? 1.0 : 1.0 - sk_smoothstep(-0.75, 0.75, max(d.x, d.y) * scale);
    return sk_image(mid + p) * float(inside);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    progress = p_progress;
    tile = p_tile;
    angle = degrees(p_angle);
    spread = p_spread;
    scatter = p_scatter;
    turn = p_turn;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
