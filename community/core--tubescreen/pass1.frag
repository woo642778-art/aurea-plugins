// Tube Screen - ported to AUREA GLSL from SkSL.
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
float curve;
float dots;
float mask;
float lines;
float roll;
float corner;
float gain;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










vec4 sk_main(vec2 coord) {
    vec2 uv = coord / max(size, vec2(1.0)) * 2.0 - 1.0;
    vec2 bent = uv * (1.0 + curve * 0.35 * uv.yx * uv.yx);
    vec2 away = abs(bent);
    vec2 rim = 1.0 - sk_smoothstep(vec2(0.985), vec2(1.0), away);
    float inside = curve <= 0.0 ? 1.0 : rim.x * rim.y;
    if (inside <= 0.0) return vec4(0.0);
    vec2 p = (bent * 0.5 + 0.5) * size;
    vec4 c = sk_image(p);
    float pitch = max(dots, 2.0);
    float third = fract(p.x / pitch) * 3.0;
    vec3 phosphor = vec3(third < 1.0 ? 1.0 : 0.0, third >= 1.0 && third < 2.0 ? 1.0 : 0.0, third >= 2.0 ? 1.0 : 0.0);
    vec3 v = vec3(c.rgb) * mix(vec3(1.0), phosphor * 1.6 + 0.2, mask);
    v *= 1.0 - lines * (0.5 - 0.5 * cos(p.y / pitch * 6.2831853));
    v *= 1.0 + roll * sin(p.y / max(size.y, 1.0) * 6.2831853 - time * 2.4);
    v *= gain * (1.0 - corner * sk_smoothstep(0.5, 1.9, dot(bent, bent)));
    return vec4(vec3(clamp(v, 0.0, float(c.a))), c.a) * float(inside);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    curve = p_curve;
    dots = p_dots;
    mask = p_mask;
    lines = p_lines;
    roll = p_roll;
    corner = p_corner;
    gain = p_gain;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
