// Luma Stamper - ported to AUREA GLSL from SkSL.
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
vec4 color;
float low;
float high;
float gamma;
float invert;
float compositing;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }









vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    if (c.a <= 0.0) return c;
    float luma = dot(vec3(aurea_unpremultiply(c).rgb), vec3(0.2126, 0.7152, 0.0722));
    float g = clamp((sk_pow(luma, 1.0 / max(gamma, 0.01)) - low) / max(high - low, 0.001), 0.0, 1.0);
    float k = (invert > 0.5 ? 1.0 - g : g) * float(color.a) * float(c.a);
    if (compositing > 0.5) return vec4(mix(c.rgb, color.rgb * c.a, float(k / max(float(c.a), 0.001))), c.a);
    return vec4(color.rgb * float(k), float(k));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    color = p_color;
    low = p_low;
    high = p_high;
    gamma = p_gamma;
    invert = p_invert;
    compositing = p_compositing;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
