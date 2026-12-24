// Mask Blur - ported to AUREA GLSL from SkSL.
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
vec4 sk_backdrop(vec2 p) { if (!p_backdrop_connected) return vec4(0.0); vec4 c = textureLod(p_backdrop, p / aurea.region.zw, 0.0); return vec4(c.rgb * c.a, c.a); }
float strength;
float invert;
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    float lum = dot(vec3(src.rgb) / float(src.a), vec3(0.2126, 0.7152, 0.0722));
    if (invert > 0.5) lum = 1.0 - lum;
    float r = max(strength, 0.0) * clamp(lum, 0.0, 1.0);
    if (r < 0.5) return sk_backdrop(coord) * src.a;
    float spin = fract(sin(dot(floor(coord), vec2(12.9898, 78.233))) * 43758.5453) * 6.2831853;
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 64; i++) {
        float k = (float(i) + 0.5) / 64.0;
        float a = float(i) * 2.3999632 + spin;
        sum += sk_backdrop(coord + sqrt(k) * r * vec2(cos(a), sin(a)));
    }
    return sum * (src.a / 64.0);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    strength = p_strength;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
