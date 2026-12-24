// Color Tint - ported to AUREA GLSL from SkSL.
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
vec4 darkColor;
vec4 lightColor;
float midpoint;
float contrast;
float amount;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }






vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    float a = float(src.a);
    vec3 c = clamp(vec3(src.rgb) / max(a, 1e-5), 0.0, 1.0);
    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float mid = clamp(midpoint, 0.05, 0.95);
    float shaped = sk_pow(max(l, 1e-5), log(0.5) / log(mid));
    shaped = clamp((shaped - 0.5) * contrast + 0.5, 0.0, 1.0);
    vec3 tinted = mix(vec3(darkColor.rgb), vec3(lightColor.rgb), shaped);
    vec3 rgb = mix(c, clamp(tinted, 0.0, 1.0), clamp(amount, 0.0, 1.0));
    return vec4(vec3(rgb * a), src.a);
}

vec4 aurea_main(vec2 uv) {
    darkColor = p_darkColor;
    lightColor = p_lightColor;
    midpoint = p_midpoint;
    contrast = p_contrast;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
