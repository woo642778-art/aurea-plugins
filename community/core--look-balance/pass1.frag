// Look Color Balance - ported to AUREA GLSL from SkSL.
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
float temperature;
float tint;
float contrast;
float mixAmt;
vec4 sk_main(vec2 p) {
    vec4 pixel = sk_image(p);
    if (pixel.a <= .00001) return pixel;
    vec3 src = pixel.rgb/pixel.a;
    vec3 rgb = (src-.5)*(1.0+contrast)+.5;
    rgb *= vec3(1.0+.3*temperature, 1.0-.3*tint, 1.0-.3*temperature);
    return vec4(clamp(mix(src,rgb,mixAmt),0.0,1.0)*pixel.a,pixel.a);
}

vec4 aurea_main(vec2 uv) {
    temperature = p_temperature;
    tint = p_tint;
    contrast = p_contrast;
    mixAmt = p_mixAmt;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
