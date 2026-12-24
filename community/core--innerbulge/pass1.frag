// Inner Pinch/Bulge - ported to AUREA GLSL from SkSL.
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
vec2 center;
float strength;
float radius;
float feather;
float gaussian;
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









float edge(float x) {
    return feather > 0.0 ? sk_smoothstep(0.0, feather, x) : 1.0;
}
vec4 sk_main(vec2 coord) {
    vec2 h = size * 0.5;
    if (style < 0.5) {
        vec2 p = (coord - h) / h;
        if (abs(p.x) >= 1.0 || abs(p.y) >= 1.0) return sk_image(coord);
        vec2 e = 1.0 - p * p;
        float w = e.x * e.y;
        return sk_image(h + p * (1.0 - strength * 0.6 * w) * h);
    }
    vec2 c = center * size;
    vec2 d = coord - c;
    float len = length(d);
    float r = max(radius * min(size.x, size.y), 0.0001);
    float u = len / r;
    if (u >= 1.0) return sk_image(coord);
    float a = clamp(strength, -1.0, 1.0);
    vec2 to = vec2(0);
    if (a < 0.0) {
        to = c + d / max(len, 0.0001) * (r * (u * u + (1.0 - u) * sk_pow(max(u, 0.0001), 1.0 + 0.75 * a)));
    } else {
        float q = min(gaussian > 0.5 ? sk_pow(u, 4.4) / 0.93 : u * u, 1.0);
        to = c + d * (1.0 - 0.75 * a * (1.0 - q * q * (3.0 - 2.0 * q)));
    }
    vec2 p = coord / size;
    return sk_image(coord + (to - coord) * edge(p.x) * edge(1.0 - p.x) * edge(p.y) * edge(1.0 - p.y));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    center = p_center;
    strength = p_strength;
    radius = p_radius;
    feather = p_feather;
    gaussian = p_gaussian;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
