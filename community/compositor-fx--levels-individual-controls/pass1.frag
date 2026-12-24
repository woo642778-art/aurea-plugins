// Levels Per Channel - ported to AUREA GLSL from SkSL.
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
float rgbInBlack;
float rgbInWhite;
float rgbGamma;
float rgbOutBlack;
float rgbOutWhite;
float redInBlack;
float redInWhite;
float redGamma;
float redOutBlack;
float redOutWhite;
float greenInBlack;
float greenInWhite;
float greenGamma;
float greenOutBlack;
float greenOutWhite;
float blueInBlack;
float blueInWhite;
float blueGamma;
float blueOutBlack;
float blueOutWhite;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





















vec3 unp(vec4 c) { return vec3(c.rgb) / max(float(c.a), 0.0001); }

vec3 lv(vec3 x, float ib, float iw, float g, float ob, float ow) {
    vec3 t = clamp((x - ib) / max(iw - ib, 1e-4), 0.0, 1.0);
    return ob + (ow - ob) * sk_pow(max(t, 1e-5), vec3(1.0 / max(g, 0.01)));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    vec3 c = unp(src);
    c.r = lv(c.rrr, redInBlack, redInWhite, redGamma, redOutBlack, redOutWhite).r;
    c.g = lv(c.ggg, greenInBlack, greenInWhite, greenGamma, greenOutBlack, greenOutWhite).r;
    c.b = lv(c.bbb, blueInBlack, blueInWhite, blueGamma, blueOutBlack, blueOutWhite).r;
    c = lv(c, rgbInBlack, rgbInWhite, rgbGamma, rgbOutBlack, rgbOutWhite);
    return vec4(vec3(c * float(src.a)), src.a);
}

vec4 aurea_main(vec2 uv) {
    rgbInBlack = p_rgbInBlack;
    rgbInWhite = p_rgbInWhite;
    rgbGamma = p_rgbGamma;
    rgbOutBlack = p_rgbOutBlack;
    rgbOutWhite = p_rgbOutWhite;
    redInBlack = p_redInBlack;
    redInWhite = p_redInWhite;
    redGamma = p_redGamma;
    redOutBlack = p_redOutBlack;
    redOutWhite = p_redOutWhite;
    greenInBlack = p_greenInBlack;
    greenInWhite = p_greenInWhite;
    greenGamma = p_greenGamma;
    greenOutBlack = p_greenOutBlack;
    greenOutWhite = p_greenOutWhite;
    blueInBlack = p_blueInBlack;
    blueInWhite = p_blueInWhite;
    blueGamma = p_blueGamma;
    blueOutBlack = p_blueOutBlack;
    blueOutWhite = p_blueOutWhite;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
