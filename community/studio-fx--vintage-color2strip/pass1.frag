// Two-Strip Vintage - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
float amount;
float balance;
float saturation;
float contrast;
float warmth;
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    float a = float(src.a);
    vec3 c = clamp(vec3(src.rgb) / max(a, 1e-5), 0.0, 1.0);
    float redRec = clamp(c.r * 0.88 + c.g * 0.12 + balance * 0.25, 0.0, 1.0);
    float cyanRec = clamp(c.g * 0.62 + c.b * 0.38 - balance * 0.25, 0.0, 1.0);
    float r = clamp(redRec * 1.04 - cyanRec * 0.06 + warmth * 0.18, 0.0, 1.0);
    float g = clamp(cyanRec * 0.86 + redRec * 0.14 + warmth * 0.06, 0.0, 1.0);
    float b = clamp(cyanRec * 0.84 - warmth * 0.14, 0.0, 1.0);
    vec3 film = vec3(r, g, b);
    film = clamp((film - 0.5) * contrast + 0.5, 0.0, 1.0);
    vec3 curve = film * film * (3.0 - 2.0 * film);
    film = mix(film, curve, 0.22);
    float l = dot(film, vec3(0.2126, 0.7152, 0.0722));
    film = clamp(mix(vec3(l), film, max(saturation, 0.0)), 0.0, 1.0);
    vec3 rgb = mix(c, film, clamp(amount, 0.0, 1.0));
    return vec4(vec3(rgb * a), src.a);
}

vec4 aurea_main(vec2 uv) {
    amount = p_amount;
    balance = p_balance;
    saturation = p_saturation;
    contrast = p_contrast;
    warmth = p_warmth;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
