// Channel Remap (RGB) - ported to AUREA GLSL from SkSL.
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
float r;
float g;
float b;
float a;
float pick(float k, vec4 c) {
    if (k < 0.5) return c.r;
    if (k < 1.5) return c.g;
    if (k < 2.5) return c.b;
    if (k < 3.5) return c.a;
    if (k < 4.5) return dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
    if (k < 5.5) return 0.0;
    return 1.0;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec4 c = vec4(src);
    if (c.a > 0.0) c.rgb /= c.a;
    vec4 o = clamp(vec4(pick(r, c), pick(g, c), pick(b, c), pick(a, c)), 0.0, 1.0);
    return vec4(vec3(o.rgb) * float(o.a), float(o.a));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    r = p_r;
    g = p_g;
    b = p_b;
    a = p_a;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
