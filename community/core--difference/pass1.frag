// Difference - ported to AUREA GLSL from SkSL.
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
float amount;
vec4 sk_main(vec2 coord) {
    vec4 s = sk_image(coord);
    if (s.a <= 0.0) return s;
    vec4 b = sk_backdrop(coord);
    vec3 under = b.a > 0.0 ? vec3(b.rgb) / float(b.a) : vec3(0.0);
    vec3 own = vec3(s.rgb) / float(s.a);
    vec3 rgb = mix(own, abs(own - under), clamp(amount, 0.0, 1.0));
    return vec4(vec3(rgb) * s.a, s.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
