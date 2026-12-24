// Tone Curves - ported to AUREA GLSL from SkSL.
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
float shadows;
float midtones;
float highlights;
float red;
float green;
float blue;
vec3 bump(vec3 v, float at) { vec3 d = clamp(1.0 - abs(v - at) * 2.6, 0.0, 1.0); return d * d * (3.0 - 2.0 * d); }
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    if (c.a <= 0.0) return c;
    vec3 v = vec3(c.rgb / c.a);
    vec3 mids = bump(v, 0.5);
    v += 0.25 * (shadows * bump(v, 0.22) + midtones * mids + highlights * bump(v, 0.78) + vec3(red, green, blue) * mids);
    return vec4(vec3(clamp(v, 0.0, 1.0)) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    shadows = p_shadows;
    midtones = p_midtones;
    highlights = p_highlights;
    red = p_red;
    green = p_green;
    blue = p_blue;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
