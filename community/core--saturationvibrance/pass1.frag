// Saturation / Vibrance - ported to AUREA GLSL from SkSL.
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
float saturation;
float vibrance;
vec4 sk_main(vec2 coord) {
    vec4 c = aurea_unpremultiply(sk_image(coord));
    vec3 f = vec3(c.rgb);
    float y = dot(f, vec3(0.299, 0.587, 0.114));
    vec2 uv = vec2(dot(f, vec3(-0.14713, -0.28886, 0.436)), dot(f, vec3(0.615, -0.51499, -0.10001)));
    float vibGain = 1.0 + clamp(vibrance - 1.0, -1.0, 1.0) * max(1.0 - 2.52 * length(uv), 0.0);
    f = vec3(y) + (f - vec3(y)) * max(saturation + 1.0, 0.0) * vibGain;
    return vec4(vec3(sk_saturate(f)) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    saturation = p_saturation;
    vibrance = p_vibrance;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
