// Plugin Duotone of the True Motion demo bundle (MIT, True Motion contributors), for AUREA.
vec4 aurea_main(vec2 uv) {
    vec4 c = texture(aurea_source, uv);
    float l = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
    return vec4(mix(c.rgb, mix(vec3(0.04, 0.10, 0.28), vec3(0.20, 1.0, 0.72), l), p_amount), c.a);
}
