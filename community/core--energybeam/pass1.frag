// Energy Beam - ported to AUREA GLSL from SkSL.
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
vec2 from;
vec2 to;
vec4 color;
vec4 haloColor;
float width;
float glow;
float halo;
float haloWidth;
float progress;
float span;
float wiggle;
float frequency;
float evolution;
float opacity;
float dim;
float blend;
float style;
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
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return src;
    vec2 a = 0.5 * size + from;
    vec2 ab = to - from;
    float len = max(length(ab), 1.0);
    vec2 dir = ab / len;
    vec2 q = coord - a;
    float t = dot(q, dir) / len;
    float s = dot(q, vec2(-dir.y, dir.x));
    float w = vnoise(vec2(t * frequency + evolution, 3.7)) + 0.5 * vnoise(vec2(t * frequency * 2.7 + evolution * 1.7, 11.3)) - 0.75;
    s -= w * wiggle * len * 0.2 * sin(3.1415927 * clamp(t, 0.0, 1.0));
    float head = style > 0.5 ? progress * (1.0 + span) : progress;
    float t1 = clamp(head, 0.0, 1.0);
    float t0 = clamp(head - span, 0.0, 1.0);
    if (t1 <= t0 && style < 0.5) return src;
    float tc = clamp(t, t0, t1);
    float d = length(vec2((t - tc) * len, s));
    float body = style > 0.5 ? 1.0 : mix(0.3, 1.0, (tc - t0) / (t1 - t0));
    float u = max(width, 0.5);
    float core = (1.0 - sk_smoothstep(u * 0.15, u * 0.45, d)) * body;
    float near = exp(-d / (u * 1.2)) * glow * body * float(color.a);
    float far = exp(-d / max(haloWidth, 0.5)) * halo * body * float(haloColor.a);
    if (style > 0.5) {
        core = 1.0 - clamp(d / (u * 0.328), 0.0, 1.0);
        near = 0.706 * glow * exp(-sk_pow(d / (u * 0.651), 0.662)) * float(color.a);
        far = 1.66 * halo * exp(-d / max(haloWidth * 2.27, 0.5)) * float(haloColor.a);
    }
    vec3 light = (vec3(color.rgb) * near + vec3(haloColor.rgb) * far + vec3(core)) * opacity;
    vec3 base = vec3(src.rgb) / float(src.a) * (1.0 - dim);
    vec3 rgb = vec3(0);
    if (blend < 0.5) rgb = base + light;
    else if (blend < 1.5) rgb = 1.0 - (1.0 - base) * (1.0 - clamp(light, 0.0, 1.0));
    else rgb = mix(base, vec3(color.rgb), clamp(max(max(light.r, light.g), light.b), 0.0, 1.0));
    return vec4(vec3(clamp(rgb, 0.0, 1.0)) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    from = vec2(p_fromX, p_fromY);
    to = vec2(p_toX, p_toY);
    color = p_color;
    haloColor = p_haloColor;
    width = p_width;
    glow = p_glow;
    halo = p_halo;
    haloWidth = p_haloWidth;
    progress = p_progress;
    span = p_span;
    wiggle = p_wiggle;
    frequency = p_frequency;
    evolution = p_evolution;
    opacity = p_opacity;
    dim = p_dim;
    blend = p_blend;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
