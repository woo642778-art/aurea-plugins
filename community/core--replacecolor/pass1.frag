// Replace Color - ported to AUREA GLSL from SkSL.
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
vec4 source;
vec4 target;
float tolerance;
float softness;
float choke;
float alpha;
float lockLuminance;
float match;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec2 chroma(vec3 c) { return vec2(dot(c, vec3(0.596, -0.274, -0.322)), dot(c, vec3(0.211, -0.523, 0.312))); }
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return src;
    vec3 rgb = vec3(src.rgb) / float(src.a);
    float d = (match > 0.5 ? distance(chroma(rgb), chroma(vec3(source.rgb))) : distance(rgb, vec3(source.rgb))) * choke;
    float keep = 1.0 - sk_smoothstep(tolerance * 0.4, tolerance * 0.4 + softness * 0.5 + 0.0001, d);
    float light = lockLuminance > 0.5 ? luma(rgb) - luma(vec3(source.rgb)) : 0.0;
    vec3 swapped = clamp(vec3(target.rgb) + light, 0.0, 1.0);
    if (match > 0.5 && lockLuminance > 0.5) {
        swapped = clamp(mix(rgb, vec3(target.rgb) + dot(rgb - vec3(source.rgb), vec3(0.299, 0.587, 0.114)), keep), 0.0, 1.0);
        keep = 1.0;
    }
    return vec4(vec3(mix(rgb, swapped, keep * float(target.a) * clamp(alpha, 0.0, 1.0))) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    source = p_source;
    target = p_target;
    tolerance = p_tolerance;
    softness = p_softness;
    choke = p_choke;
    alpha = p_alpha;
    lockLuminance = p_lockLuminance;
    match = p_match;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
