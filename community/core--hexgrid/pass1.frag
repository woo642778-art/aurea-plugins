// Hexagon Array - ported to AUREA GLSL from SkSL.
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
vec4 screen;
float time;
vec2 offset;
float cell;
float stretch;
float angle;
float colors;
vec4 color1;
vec4 color2;
vec4 color3;
float opacity;
float blend;
float gap;
float feather;
float alight;
float pixel;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }


















float hash11(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}
float hash21(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash21(i), hash21(i + vec2(1, 0)), f.x), mix(hash21(i + vec2(0, 1)), hash21(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
    float s = 0.0;
    float a = 0.5;
    for (int i = 0; i < 5; i++) {
        s += a * vnoise(p);
        p = p * 2.03 + vec2(17.1, 9.7);
        a *= 0.5;
    }
    return s / 0.96875;
}
vec3 blendWith(float m, vec3 b, vec3 s) {
    if (m < 0.5) return s;
    if (m < 1.5) return b * s;
    if (m < 2.5) return b + s - b * s;
    if (m < 3.5) return mix(2.0 * b * s, 1.0 - 2.0 * (1.0 - b) * (1.0 - s), step(0.5, b));
    if (m < 4.5) {
        vec3 d = mix(sqrt(b), ((16.0 * b - 12.0) * b + 4.0) * b, step(b, vec3(0.25)));
        return mix(b - (1.0 - 2.0 * s) * b * (1.0 - b), b + (2.0 * s - 1.0) * (d - b), step(0.5, s));
    }
    if (m < 5.5) return mix(2.0 * b * s, 1.0 - 2.0 * (1.0 - b) * (1.0 - s), step(0.5, s));
    if (m < 6.5) return min(b + s, 1.0);
    if (m < 7.5) return min(b, s);
    if (m < 8.5) return max(b, s);
    if (m < 9.5) return abs(b - s);
    if (m < 10.5) return min(b / max(1.0 - s, 0.0001), 1.0);
    return 1.0 - min((1.0 - b) / max(s, 0.0001), 1.0);
}
vec4 sk_main(vec2 coord) {
    bool imported = alight > 0.5;
    float k = imported ? pixel : 1.0;
    vec4 c = sk_image(coord);
    if (c.a <= 0.0 || (imported && cell <= 0.0)) return c;
    float r = radians(angle);
    vec2 p = coord / k - 0.5 * size / k - offset;
    p = vec2(cos(r) * p.x + sin(r) * p.y, -sin(r) * p.x + cos(r) * p.y);
    float aspect = max(stretch, 0.05) * (imported ? 0.99885 : 1.0);
    float spacing = max(cell, imported ? 0.0001 : 2.0);
    p = vec2(p.x, p.y / aspect) / spacing;
    vec2 rr = vec2(1.0, 1.7320508);
    vec2 a = mod(p, rr) - 0.5 * rr;
    vec2 b = mod(p - 0.5 * rr, rr) - 0.5 * rr;
    vec2 gv = dot(a, a) < dot(b, b) ? a : b;
    vec2 id = p - gv;
    vec2 q = abs(gv);
    float dist = max(dot(q, vec2(0.5, imported ? 0.8647264 : 0.8660254)), q.x);
    float inner = 0.5 - 0.5 * gap;
    float cover = 1.0 - sk_smoothstep(inner - 0.5 * feather - 0.0001, inner, dist);
    if (imported) {
        float mid = 0.5 + 0.01 * min(feather * 20.0, 1.0) - 0.5 * gap;
        float hw = mix(0.25, 0.2, clamp(20.0 * feather - 1.0, 0.0, 1.0)) * feather;
        cover = 1.0 - sk_smoothstep(mid - hw - 0.0001, mid + hw, dist);
    }
    float pick = floor(hash21(vec2(floor(id.x * 2.0 + 0.5), floor(id.y / 0.8660254 + 0.5))) * (colors + 1.0));
    float row = floor(id.y / 0.8660254 + 0.5);
    float odd = mod(row, 2.0);
    if (imported) pick = colors < 0.5 ? 0.0 : colors < 1.5 ? odd : mod(mod(floor(id.x - 0.5 * odd + 0.5) - odd, 3.0) + 1.0, 3.0);
    vec4 s = pick < 0.5 ? color1 : (pick < 1.5 ? color2 : color3);
    if (alight > 1.5) {
        vec2 m = id * spacing;
        m = vec2(m.x, m.y * aspect);
        vec2 at = (0.5 * size / k + offset + vec2(cos(r) * m.x - sin(r) * m.y, sin(r) * m.x + cos(r) * m.y) + 0.5) * k;
        vec2 lo = screen.xy + 0.5;
        vec2 hi = screen.xy + screen.zw * k - 0.5;
        at = clamp(at, lo, hi);
        s = (sk_image(clamp(at + k * vec2(-0.75, -0.75), lo, hi)) +
             sk_image(clamp(at + k * vec2(0.75, -0.75), lo, hi)) +
             sk_image(clamp(at + k * vec2(-0.75, 0.75), lo, hi)) +
             sk_image(clamp(at + k * vec2(0.75, 0.75), lo, hi))) * 0.25;
        s = vec4(aurea_unpremultiply(s).rgb, s.a);
    }
    vec3 base = vec3(aurea_unpremultiply(c).rgb);
    vec3 rgb = mix(base, clamp(blendWith(blend, base, vec3(s.rgb)), 0.0, 1.0), clamp(opacity, 0.0, 1.0) * cover * float(s.a));
    return vec4(vec3(rgb) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    offset = vec2(p_offsetX, p_offsetY);
    cell = p_cell;
    stretch = p_stretch;
    angle = degrees(p_angle);
    colors = p_colors;
    color1 = p_color1;
    color2 = p_color2;
    color3 = p_color3;
    opacity = p_opacity;
    blend = p_blend;
    gap = p_gap;
    feather = p_feather;
    alight = p_alight;
    pixel = 1.0;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
