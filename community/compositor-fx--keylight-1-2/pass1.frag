// Screen Key - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
float view;
vec4 screenColor;
float screenGain;
float screenBalance;
float clipBlack;
float clipWhite;
float despill;
vec4 replaceColor;
float replaceAmount;
vec3 unp(vec4 c) { return vec3(c.rgb) / max(float(c.a), 0.0001); }

float diffOf(vec3 v, vec3 m) {
    vec3 o = v * (1.0 - m);
    float hi = max(o.r, max(o.g, o.b));
    float lo = o.r + o.g + o.b - hi;
    return dot(v, m) - mix(lo, hi, screenBalance);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    vec3 c = unp(src);
    vec3 s = vec3(screenColor.rgb);
    vec3 m = (s.r >= s.g && s.r >= s.b) ? vec3(1.0, 0.0, 0.0) : (s.g >= s.b ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
    float sd = max(diffOf(s, m), 0.02);
    float matte = 1.0 - clamp(diffOf(c, m) / sd * screenGain / 100.0, 0.0, 1.0);
    matte = clamp((matte - clipBlack) / max(clipWhite - clipBlack, 1e-3), 0.0, 1.0);
    vec3 o = c * (1.0 - m);
    float hi = max(o.r, max(o.g, o.b));
    float lo = o.r + o.g + o.b - hi;
    float p = dot(c, m);
    float lim = hi;
    float spill = max(p - lim, 0.0) * despill;
    c -= m * spill;
    c = mix(c, vec3(replaceColor.rgb), replaceAmount * clamp(spill * 4.0, 0.0, 1.0) * (1.0 - matte));
    float a = matte * float(src.a);
    if (view > 1.5) {
        float g = matte >= 0.999 ? 1.0 : (matte <= 0.001 ? 0.0 : 0.5);
        return vec4(vec3(g), 1.0);
    }
    if (view > 0.5) return vec4(vec3(a), 1.0);
    return vec4(vec3(clamp(c, 0.0, 1.0) * a), a);
}

vec4 aurea_main(vec2 uv) {
    view = p_view;
    screenColor = p_screenColor;
    screenGain = p_screenGain;
    screenBalance = p_screenBalance;
    clipBlack = p_clipBlack;
    clipWhite = p_clipWhite;
    despill = p_despill;
    replaceColor = p_replaceColor;
    replaceAmount = p_replaceAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
