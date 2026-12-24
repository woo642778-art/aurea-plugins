// Smooth Bevel - ported to AUREA GLSL from SkSL.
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
vec4 screen;
vec4 sk_blurred(vec2 p) { return textureLod(blurredv, p / aurea.region.zw, 0.0); }
float blur;
float angle;
float depth;
float intensity;
vec4 highlight;
vec4 shadow;
float angle_d;
float angle_s;
vec4 color_d;
vec4 color_s;
float intensity_d;
float intensity_s;
float elevation_d;
float elevation_s;
float spec;
float style;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }





















vec4 classic(vec2 coord, vec4 src) {
    float s = max(blur * 0.2, 1.0);
    float dx = float(sk_blurred(coord + vec2(s, 0.0)).a - sk_blurred(coord - vec2(s, 0.0)).a);
    float dy = float(sk_blurred(coord + vec2(0.0, s)).a - sk_blurred(coord - vec2(0.0, s)).a);
    vec3 n = normalize(vec3(-dx * depth * 4.0, -dy * depth * 4.0, 1.0));
    float a = radians(angle);
    vec3 l = normalize(vec3(cos(a), -sin(a), 0.8));
    float lit = dot(n, l) - l.z;
    vec3 base = vec3(src.rgb) / float(src.a);
    float k = clamp(intensity, 0.0, 1.0);
    vec3 rgb = lit > 0.0 ? mix(base, vec3(highlight.rgb), clamp(lit * 2.0, 0.0, 1.0) * k * float(highlight.a))
                           : mix(base, vec3(shadow.rgb), clamp(-lit * 2.0, 0.0, 1.0) * k * float(shadow.a));
    return vec4(vec3(rgb) * src.a, src.a);
}
vec4 standard(vec2 coord, vec4 src) {
    vec2 hi = max(size - 0.5, vec2(0.5));
    vec2 at = clamp(coord, vec2(0.5), hi);
    vec2 lo = screen.xy;
    vec2 up = screen.xy + screen.zw;
    vec4 solid = vec4(step(-1.5, lo.x) * step(0.5, sk_image(vec2(clamp(lo.x, 0.5, hi.x), at.y)).a),
                          step(up.x, size.x + 1.5) * step(0.5, sk_image(vec2(clamp(up.x, 0.5, hi.x), at.y)).a),
                          step(-1.5, lo.y) * step(0.5, sk_image(vec2(at.x, clamp(lo.y, 0.5, hi.y))).a),
                          step(up.y, size.y + 1.5) * step(0.5, sk_image(vec2(at.x, clamp(up.y, 0.5, hi.y))).a));
    vec2 m = vec2(min(blur, 0.5 * min(size.x, size.y)));
    vec2 cmin = mix(vec2(-1e4), m, solid.xz);
    vec2 cmax = mix(vec2(1e4), size - m, solid.yw);
    float k = max(floor(blur * 0.1), 1.0);
    float dx = float(sk_blurred(clamp(coord + vec2(k, 0.0), cmin, cmax)).a - sk_blurred(clamp(coord - vec2(k, 0.0), cmin, cmax)).a) / k;
    float dy = float(sk_blurred(clamp(coord + vec2(0.0, k), cmin, cmax)).a - sk_blurred(clamp(coord - vec2(0.0, k), cmin, cmax)).a) / k;
    float slope = 0.418 * blur;
    vec3 n = normalize(vec3(-dx * slope, -dy * slope, 1.0));
    vec3 ld = normalize(vec3(cos(radians(angle_d)), -sin(radians(angle_d)), elevation_d));
    vec3 ls = normalize(vec3(cos(radians(angle_s)), -sin(radians(angle_s)), elevation_s));
    float dotS = dot(n, ls);
    if (dotS < -0.004) return vec4(0.0, 0.0, 0.0, src.a);
    vec3 base = vec3(src.rgb) / float(src.a);
    float d = clamp(intensity_d, 0.0, 1.0) * dot(n, ld);
    vec3 rgb = clamp(base + (vec3(color_d.rgb) - base) * d * float(color_d.a), 0.0, 1.0);
    float sp = clamp(intensity_s, 0.0, 1.0) * (dotS > 0.0001 ? sk_pow(dotS, max(spec, 0.001)) : 0.0);
    rgb = mix(rgb, vec3(color_s.rgb), clamp(sp, 0.0, 1.0) * float(color_s.a));
    return vec4(vec3(rgb) * src.a, src.a);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0 || blur <= 0.0) return src;
    return style < 0.5 ? classic(coord, src) : standard(coord, src);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    blur = p_blur;
    angle = degrees(p_angle);
    depth = p_depth;
    intensity = p_intensity;
    highlight = p_highlight;
    shadow = p_shadow;
    angle_d = degrees(p_angle_d);
    angle_s = degrees(p_angle_s);
    color_d = p_color_d;
    color_s = p_color_s;
    intensity_d = p_intensity_d;
    intensity_s = p_intensity_s;
    elevation_d = p_elevation_d;
    elevation_s = p_elevation_s;
    spec = p_spec;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
