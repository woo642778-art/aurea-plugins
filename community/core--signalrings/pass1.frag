// Signal Rings - ported to AUREA GLSL from SkSL.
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
float rate;
float speed;
float thickness;
float life;
float sides;
float spin;
vec2 center;
vec4 tint;
float opacity;
float solo;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }













vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    vec2 p = coord - size * 0.5 - center;
    float r = length(p);
    float n = floor(sides + 0.5);
    if (n >= 3.0) {
        float part = 6.2831853 / n;
        float turn = atan(p.y, p.x) + radians(spin) + 1.5707963;
        r *= cos(mod(turn, part) - part * 0.5) / cos(part * 0.5);
    }
    float every = 1.0 / max(rate, 0.001);
    float v = max(speed, 1.0);
    float half_ = max(thickness, 0.5) * 0.5;
    float born = floor((time - r / v) / every + 0.5) * every;
    float age = time - born;
    float ring = 1.0 - sk_smoothstep(half_ - 0.75, half_ + 0.75, abs(age * v - r));
    float fade = 1.0 - clamp(age / max(life, 0.1), 0.0, 1.0);
    float k = born >= 0.0 && age >= 0.0 && rate > 0.0 ? ring * fade * opacity * float(tint.a) : 0.0;
    vec4 under = solo > 0.5 ? vec4(0.0) : c;
    return vec4(tint.rgb * float(k), float(k)) + under * float(1.0 - k);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    rate = p_rate;
    speed = p_speed;
    thickness = p_thickness;
    life = p_life;
    sides = p_sides;
    spin = degrees(p_spin);
    center = vec2(p_centerX, p_centerY);
    tint = p_tint;
    opacity = p_opacity;
    solo = p_solo;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
