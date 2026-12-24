// Advanced Chroma Key - ported to AUREA GLSL from SkSL.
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
float c1active;
float c1mode;
vec4 c1color;
float c1threshold;
float c1feather;
float c1luma;
float c2active;
float c2mode;
vec4 c2color;
float c2threshold;
float c2feather;
float c2luma;
float c3active;
float c3mode;
vec4 c3color;
float c3threshold;
float c3feather;
float c3luma;
float c4active;
float c4mode;
vec4 c4color;
float c4threshold;
float c4feather;
float c4luma;
float showMask;
vec3 yuv(vec3 c) {
    float y = dot(c, vec3(0.299, 0.587, 0.114));
    return vec3(y, 0.492 * (c.b - y), 0.877 * (c.r - y));
}
float keep(vec3 p, vec4 key, float threshold, float feather, float luma) {
    if (key.a <= 0.0) return 1.0;
    vec3 e = yuv(p) - yuv(vec3(key.rgb));
    float d = length(vec3(mix(1.0, luma, clamp(length(yuv(vec3(key.rgb)).yz) / 0.05, 0.0, 1.0)) * e.x, e.yz));
    float soft = max(feather, 0.0001);
    return clamp((d - threshold + soft) / soft, 0.0, 1.0);
}
void slot(vec3 p, float active_k, float mode, vec4 key, float threshold, float feather, float luma, inout float cut, inout float hold) {
    if (active_k < 0.5) return;
    float k = keep(p, key, threshold, feather, luma);
    if (mode > 0.5) hold = max(hold, 1.0 - k); else cut = min(cut, k);
}
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    vec3 p = vec3(aurea_unpremultiply(c).rgb);
    float cut = 1.0, hold = 0.0;
    slot(p, c1active, c1mode, c1color, c1threshold, c1feather, c1luma, cut, hold);
    slot(p, c2active, c2mode, c2color, c2threshold, c2feather, c2luma, cut, hold);
    slot(p, c3active, c3mode, c3color, c3threshold, c3feather, c3luma, cut, hold);
    slot(p, c4active, c4mode, c4color, c4threshold, c4feather, c4luma, cut, hold);
    float a = max(cut, hold);
    if (showMask > 0.5) return vec4(float(a * c.a), 0.0, 0.0, 1.0);
    return c * float(a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    c1active = p_c1active;
    c1mode = p_c1mode;
    c1color = p_c1color;
    c1threshold = p_c1threshold;
    c1feather = p_c1feather;
    c1luma = p_c1luma;
    c2active = p_c2active;
    c2mode = p_c2mode;
    c2color = p_c2color;
    c2threshold = p_c2threshold;
    c2feather = p_c2feather;
    c2luma = p_c2luma;
    c3active = p_c3active;
    c3mode = p_c3mode;
    c3color = p_c3color;
    c3threshold = p_c3threshold;
    c3feather = p_c3feather;
    c3luma = p_c3luma;
    c4active = p_c4active;
    c4mode = p_c4mode;
    c4color = p_c4color;
    c4threshold = p_c4threshold;
    c4feather = p_c4feather;
    c4luma = p_c4luma;
    showMask = p_showMask;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
