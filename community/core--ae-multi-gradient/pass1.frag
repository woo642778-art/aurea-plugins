// Six-point Gradient - ported to AUREA GLSL from SkSL.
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
float softness;
float mixAmt;
vec2 point1;
vec4 color1;
float enable1;
float radius1;
vec2 point2;
vec4 color2;
float enable2;
float radius2;
vec2 point3;
vec4 color3;
float enable3;
float radius3;
vec2 point4;
vec4 color4;
float enable4;
float radius4;
vec2 point5;
vec4 color5;
float enable5;
float radius5;
vec2 point6;
vec4 color6;
float enable6;
float radius6;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





















float falloff(vec2 uv, vec2 p, float r) {
    vec2 d = (uv - p) * size / max(size.x, size.y) / max(.01, r);
    return sk_pow(max(0.002, 0.005 + dot(d,d)), -2.0 / (1.0 + softness));
}
vec4 sk_main(vec2 p) {
    vec4 src = sk_image(p);
    vec2 uv = p / size;
    float w1 = enable1 * falloff(uv, point1, radius1);
    float w2 = enable2 * falloff(uv, point2, radius2);
    float w3 = enable3 * falloff(uv, point3, radius3);
    float w4 = enable4 * falloff(uv, point4, radius4);
    float w5 = enable5 * falloff(uv, point5, radius5);
    float w6 = enable6 * falloff(uv, point6, radius6);
    float total = w1 + w2 + w3 + w4 + w5 + w6;
    if (total <= .0001) return src;
    vec4 c = (vec4(color1)*w1 + vec4(color2)*w2 + vec4(color3)*w3 + vec4(color4)*w4 + vec4(color5)*w5 + vec4(color6)*w6) / total;
    return mix(src, vec4(c) * src.a, mixAmt);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    softness = p_softness;
    mixAmt = p_mixAmt;
    point1 = vec2(p_point1X, p_point1Y);
    color1 = p_color1;
    enable1 = p_enable1;
    radius1 = p_radius1;
    point2 = vec2(p_point2X, p_point2Y);
    color2 = p_color2;
    enable2 = p_enable2;
    radius2 = p_radius2;
    point3 = vec2(p_point3X, p_point3Y);
    color3 = p_color3;
    enable3 = p_enable3;
    radius3 = p_radius3;
    point4 = vec2(p_point4X, p_point4Y);
    color4 = p_color4;
    enable4 = p_enable4;
    radius4 = p_radius4;
    point5 = vec2(p_point5X, p_point5Y);
    color5 = p_color5;
    enable5 = p_enable5;
    radius5 = p_radius5;
    point6 = vec2(p_point6X, p_point6Y);
    color6 = p_color6;
    enable6 = p_enable6;
    radius6 = p_radius6;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
