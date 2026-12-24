// Color Ramp - ported to AUREA GLSL from SkSL.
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
vec2 start;
vec2 finish;
vec4 startColor;
vec4 endColor;
float radial;
float mixAmt;
vec4 sk_main(vec2 p) {
    vec4 src = sk_image(p);
    vec2 d = (finish - start) * size, q = p - start * size;
    float t = radial > .5 ? length(q) / max(.001,length(d)) : dot(q,d) / max(.001,dot(d,d));
    vec4 color = mix(startColor, endColor, clamp(t,0.0,1.0));
    return mix(src, color * src.a, mixAmt);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    start = vec2(p_startX, p_startY);
    finish = vec2(p_finishX, p_finishY);
    startColor = p_startColor;
    endColor = p_endColor;
    radial = p_radial;
    mixAmt = p_mixAmt;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
