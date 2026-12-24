// 360º Reorient Sphere - ported to AUREA GLSL from SkSL.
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
float yaw;
float pitch;
float roll;
float style;
vec3 turn(vec3 d) {
    float y = radians(yaw);
    float p = radians(pitch);
    float r = radians(roll);
    d = vec3(cos(r) * d.x - sin(r) * d.y, sin(r) * d.x + cos(r) * d.y, d.z);
    d = vec3(d.x, cos(p) * d.y - sin(p) * d.z, sin(p) * d.y + cos(p) * d.z);
    return vec3(cos(y) * d.x + sin(y) * d.z, d.y, -sin(y) * d.x + cos(y) * d.z);
}
vec4 panorama(vec3 d) {
    float lon = atan(d.x, d.z);
    float lat = asin(clamp(d.y, -1.0, 1.0));
    vec2 uv = vec2(lon / 6.2831853 + 0.5, style > 0.5 ? 0.5 - 0.5 * d.y : 0.5 - lat / 3.1415927);
    vec2 at = vec2(mod(uv.x * size.x, size.x), clamp(uv.y * size.y, 0.5, size.y - 0.5));
    return sk_image(style > 0.5 ? vec2(clamp(at.x, 0.5, size.x - 0.5), uv.y * size.y) : clamp(at, vec2(0.5), size - 0.5));
}
vec4 sk_main(vec2 coord) {
    vec2 uv = coord / size;
    float lon = (uv.x - 0.5) * 6.2831853;
    float lat = style > 0.5 ? asin(clamp(1.0 - 2.0 * uv.y, -1.0, 1.0)) : (0.5 - uv.y) * 3.1415927;
    vec3 d = vec3(cos(lat) * sin(lon), sin(lat), cos(lat) * cos(lon));
    if (coord.x < 0.0 || coord.y < 0.0 || coord.x > size.x || coord.y > size.y) return vec4(0.0);
    return panorama(turn(d));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    yaw = degrees(p_yaw);
    pitch = degrees(p_pitch);
    roll = degrees(p_roll);
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
