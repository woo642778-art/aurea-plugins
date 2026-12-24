// Hyperspace 3D - ported to AUREA GLSL from SkSL.
// Source: Toji Motion and Tanryu, collected by anxyis. Licence: GPL-3.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec2 size;
vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
float time;
vec2 layer;
mat3 fromLayer;
mat3 toLayer;
vec4 color;
float speed;
float amount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }











const float PI = 3.14159265;
vec2 toL(vec2 c) { vec3 p = toLayer * vec3(c, 1.0); return p.xy / p.z; }
vec2 frL(vec2 c) { vec3 p = fromLayer * vec3(c, 1.0); return p.xy / p.z; }
float unit() { return 0.5 * (length(fromLayer[0].xy) + length(fromLayer[1].xy)); }
vec2 mid() { return frL(layer * 0.5); }
vec3 plain(vec4 c) { return c.a > 0.0 ? clamp(c.rgb / c.a, 0.0, 1.0) : vec3(0.0); }
vec4 pack(vec3 rgb, float a) { a = clamp(a, 0.0, 1.0); return vec4(vec3(clamp(rgb, 0.0, 1.0) * a), float(a)); }
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec3 lin(vec3 c) { return sk_pow(max(c, 0.0), vec3(2.2)); }
vec3 gam(vec3 c) { return sk_pow(max(c, 0.0), vec3(0.4545454)); }
float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float n1(float x) { float i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f); return mix(h11(i), h11(i + 1.0), f) * 2.0 - 1.0; }
float n2(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y) * 2.0 - 1.0;
}
vec2 turn(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(c * v.x - s * v.y, s * v.x + c * v.y); }
vec4 moved(vec2 c, vec2 off, float a, float s) { vec2 m = mid(); return sk_image(m + turn(c - m - off, -a) / max(s, 0.001)); }
float tri(float x) { return 1.0 - 4.0 * abs(fract(x + 0.25) - 0.5); }
float wav(int kind, float x) { return kind == 0 ? sin(2.0 * PI * x) : tri(x - 0.0); }

vec2 frame(vec2 coord) { return (coord - screen.xy) / max(screen.w, 1.0); }
vec2 back(vec2 p) { return clamp(screen.xy + p * screen.w, screen.xy + 0.5, screen.xy + screen.zw - 0.5); }

float glint(vec2 f, float r) {
    f = abs(f) / max(r, 0.001);
    float d = length(f);
    if (d >= 1.0) return 0.0;
    float rays = (1.0 - d) * (1.0 - d) * 0.035 / (min(f.x, f.y) + 0.035);
    return clamp(exp(-d * d * 26.0) * 1.4 + rays, 0.0, 1.0);
}
vec4 lit(vec4 s, vec3 color, float k) {
    k = clamp(k, 0.0, 1.0);
    vec3 c = vec3(s.rgb);
    return vec4(vec3(clamp(c + color * float(s.a) * k * (1.0 - 0.35 * c), 0.0, float(s.a))), s.a);
}
vec4 covered(vec4 s, vec3 color, float k) { return vec4(mix(s.rgb, vec3(color) * s.a, float(clamp(k, 0.0, 1.0))), s.a); }

vec4 firstPicture(vec2 coord) {
    vec4 s = sk_image(coord);
    vec2 p = (coord - screen.xy - 0.5 * screen.zw) / max(screen.w, 1.0);
    float r = length(p), turnAt = atan(p.y, p.x) / (2.0 * PI) + 0.5, k = 0.0;
    for (int i = 0; i < 3; i++) {
        float n = 34.0 + 27.0 * float(i), x = turnAt * n, id = floor(x), a = h21(vec2(id, float(i) * 13.0 + 1.0)), b = h21(vec2(id, float(i) * 13.0 + 5.0));
        float t = fract(a * 7.0 + time * speed * (0.4 + 0.5 * b)), head = 0.04 + 0.95 * t * t, tail = head * mix(0.75, 0.35, t);
        float along = clamp((r - tail) / (head - tail), 0.0, 1.0) * sk_smoothstep(head * 1.02 + 0.004, head, r);
        float off = abs(fract(x) - 0.5 - (b - 0.5) * 0.5) / n * 2.0 * PI * r, w = 0.0008 + 0.0058 * r;
        k += along * sk_smoothstep(w, w * 0.15, off) * sk_smoothstep(0.0, 0.15, t);
    }
    vec4 dark = vec4(s.rgb * float(mix(1.0, 0.72, sk_smoothstep(0.1, 0.8, r))), s.a);
    return mix(s, lit(dark, vec3(color.rgb), k * float(color.a) * 1.4 + exp(-r * 16.0) * 0.5), float(amount));
}
vec4 wholePicture(vec2 coord) {
    vec4 c = vec4(firstPicture(coord));
    c *= sk_image(coord).a;
    return vec4(clamp(c.rgb, vec3(0.0), vec3(c.a)), c.a);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    layer = aurea.layer.xy;
    fromLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, -aurea.region.xy, 1.0);
    toLayer = mat3(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, aurea.region.xy, 1.0);
    color = p_color;
    speed = p_speed;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
