// Channel Remap (HSV) - ported to AUREA GLSL from SkSL.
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
float h;
float s;
float v;
float a;
vec3 toHsv(vec3 c) {
    float hi = max(c.r, max(c.g, c.b));
    float lo = min(c.r, min(c.g, c.b));
    float d = hi - lo;
    float hue = 0.0;
    if (d > 0.00001) {
        if (hi == c.r) hue = mod((c.g - c.b) / d, 6.0);
        else if (hi == c.g) hue = (c.b - c.r) / d + 2.0;
        else hue = (c.r - c.g) / d + 4.0;
    }
    return vec3(hue / 6.0, hi > 0.0 ? d / hi : 0.0, hi);
}
vec3 toRgb(vec3 c) {
    vec3 k = clamp(abs(mod(c.x * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0);
    return c.z * mix(vec3(1.0), k, c.y);
}
float pick(float k, vec4 hsva, float luma) {
    if (k < 0.5) return hsva.x;
    if (k < 1.5) return hsva.y;
    if (k < 2.5) return hsva.z;
    if (k < 3.5) return hsva.w;
    if (k < 4.5) return luma;
    if (k < 5.5) return 0.0;
    return 1.0;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    vec4 c = vec4(src);
    if (c.a > 0.0) c.rgb /= c.a;
    vec4 hsva = vec4(toHsv(c.rgb), c.a);
    float luma = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
    vec4 o = clamp(vec4(pick(h, hsva, luma), pick(s, hsva, luma), pick(v, hsva, luma), pick(a, hsva, luma)), 0.0, 1.0);
    return vec4(vec3(toRgb(o.xyz)) * float(o.w), float(o.w));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    h = p_h;
    s = p_s;
    v = p_v;
    a = p_a;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
