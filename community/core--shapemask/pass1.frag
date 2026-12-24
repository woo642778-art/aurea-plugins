// Shape Mask - ported to AUREA GLSL from SkSL.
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
float shape;
vec2 position;
float width;
float height;
float rotation;
float corners;
float feather;
float invert;
vec2 fold(vec2 p, vec2 n) { return p - 2.0 * max(dot(p, n), 0.0) * n; }
float heart(vec2 p) {
    p.x = abs(p.x);
    if (p.x + p.y > 1.0) return length(p - vec2(0.25, 0.75)) - 0.35355339;
    vec2 a = p - vec2(0.0, 1.0);
    vec2 b = p - 0.5 * max(p.x + p.y, 0.0);
    return sqrt(min(dot(a, a), dot(b, b))) * sign(p.x - p.y);
}
float star(vec2 p) {
    vec2 k1 = vec2(0.809016994, -0.587785252);
    vec2 k2 = vec2(-k1.x, k1.y);
    p.x = abs(p.x);
    p = fold(p, k1);
    p = fold(p, k2);
    p.x = abs(p.x);
    p.y -= 1.0;
    vec2 ba = 0.45 * vec2(-k1.y, k1.x) - vec2(0.0, 1.0);
    float h = clamp(dot(p, ba) / dot(ba, ba), 0.0, 1.0);
    return length(p - ba * h) * sign(p.y * ba.x - p.x * ba.y);
}
vec4 sk_main(vec2 coord) {
    vec3 h = toLayer * vec3(coord, 1.0);
    if (abs(h.z) < 1e-6) return vec4(0.0);
    vec2 p = h.xy / h.z - layer * (0.5 + position);
    float t = radians(-rotation);
    p = vec2(p.x * cos(t) - p.y * sin(t), p.x * sin(t) + p.y * cos(t));
    float unit = min(layer.x, layer.y);
    vec2 e = max(vec2(width, height) * unit * 0.5, vec2(0.5));
    float small = min(e.x, e.y);
    float d = 0.0;
    if (shape < 0.5) d = p.y;
    else if (shape < 1.5) d = abs(p.y) - e.y;
    else if (shape < 2.5) {
        vec2 q = p / e;
        float g = length(q / e);
        float r = length(q);
        d = g < 1e-6 ? -small : r * (r - 1.0) / g;
    } else if (shape < 3.5) {
        float r = clamp(corners, 0.0, 1.0) * small;
        vec2 q = abs(p) - e + r;
        d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
    } else if (shape < 4.5) d = heart(vec2(p.x / e.x * 0.6035534, 0.5517767 - p.y / e.y * 0.5517767)) * small * 1.7;
    else d = star(vec2(p.x / e.x * 0.9510565, 0.0954915 - p.y / e.y * 0.9045085)) * small;
    float soft = max(feather, 0.0) * unit * 0.5;
    float m = clamp(0.5 - d / max(soft, 1.0), 0.0, 1.0);
    if (soft > 1.0) m = m * m * (3.0 - 2.0 * m);
    if (invert > 0.5) m = 1.0 - m;
    return sk_image(coord) * float(m);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    layer = aurea.layer.xy;
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    shape = p_shape;
    position = vec2(p_positionX, p_positionY);
    width = p_width;
    height = p_height;
    rotation = degrees(p_rotation);
    corners = p_corners;
    feather = p_feather;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
