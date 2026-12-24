// Matte Fringe - ported to AUREA GLSL from SkSL.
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
vec4 sk_blurred(vec2 p) { return textureLod(blurredv, p / aurea.region.zw, 0.0); }
float blur;
float feather;
vec4 color1;
float threshold1;
vec4 color2;
float threshold2;
vec4 color3;
float threshold3;
float style;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }













float edgeDistance(vec2 coord) {
    float b = clamp(float(sk_blurred(coord).a), 0.0005, 0.9995);
    return blur / 3.0 * log(b / (1.0 - b)) / 1.702;
}
float keep(vec3 rgb, vec4 k, float range) {
    if (range <= 0.0) return 0.0;
    return 1.0 - sk_smoothstep(range * (1.0 - feather), range + 0.0001, distance(rgb, vec3(k.rgb)));
}
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    if (c.a <= 0.0 || blur <= 0.0) return c;
    float w = 1.0 - sk_smoothstep(blur * (1.0 - feather), blur + 0.0001, edgeDistance(coord));
    vec3 rgb = vec3(aurea_unpremultiply(c).rgb);
    w *= 1.0 - max(keep(rgb, color1, threshold1), max(keep(rgb, color2, threshold2), keep(rgb, color3, threshold3)));
    vec3 grey = vec3(dot(rgb, vec3(0.299, 0.587, 0.114))) + vec3(-0.027, 0.004, 0.035);
    return vec4(vec3(clamp(mix(rgb, grey, w), 0.0, 1.0)) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    blur = p_blur;
    feather = p_feather;
    color1 = p_color1;
    threshold1 = p_threshold1;
    color2 = p_color2;
    threshold2 = p_threshold2;
    color3 = p_color3;
    threshold3 = p_threshold3;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
