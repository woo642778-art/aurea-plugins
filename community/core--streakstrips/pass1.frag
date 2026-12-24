// Streak Strips - ported to AUREA GLSL from SkSL.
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
vec4 screen;
float time;
float count;
float angle;
float phase;
float maskToLayer;
float alpha;
vec4 sk_main(vec2 coord) {
    vec4 own = sk_image(coord);
    if (count <= 0.0) return vec4(0.0);
    float a = radians(angle);
    vec2 along = vec2(cos(a), sin(a));
    vec2 across = vec2(-sin(a), cos(a));
    vec2 d = coord / size - 0.5;
    float h = 1.0 / count;
    float shift = phase * 0.1 * h;
    float v = dot(d, across) + 0.5 - shift;
    float edge = (floor(v / h) + 1.0) * h - 0.5 + shift;
    vec2 p = (0.5 + along * dot(d, along) + across * edge) * size;
    vec4 strip = sk_image(clamp(p, screen.xy + 0.5, screen.xy + screen.zw - 0.5));
    vec4 r = maskToLayer > 0.5 ? (strip + own * (1.0 - strip.a)) * own.a : strip;
    return mix(own, r, float(clamp(alpha, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    count = p_count;
    angle = degrees(p_angle);
    phase = p_phase;
    maskToLayer = p_maskToLayer;
    alpha = p_alpha;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
