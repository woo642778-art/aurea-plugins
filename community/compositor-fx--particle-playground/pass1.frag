// Particle Cannon - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
float sk_saturate(float x) { return clamp(x, 0.0, 1.0); }
vec2 sk_saturate(vec2 x) { return clamp(x, 0.0, 1.0); }
vec3 sk_saturate(vec3 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_saturate(vec4 x) { return clamp(x, 0.0, 1.0); }
vec4 sk_layer(vec2 p) {
    vec4 c = textureLod(aurea_source, p / aurea.region.zw, 0.0);
    return vec4(c.rgb * c.a, c.a);
}

vec4 sk_image(vec2 p) { return sk_layer(p); }
vec4 screen;
vec2 size;
float time;
vec2 position;
float barrelRadius;
float rate;
float direction;
float spread;
float velocity;
float velocitySpread;
float gravity;
float lifespan;
vec4 color;
float randomColor;
float particleRadius;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }

















float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
vec2 h22(vec2 p) { float n = h21(p); return vec2(n, h21(p + n + 17.17)); }
float h31(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float px = max(pxu(), 1e-3);
    vec2 o = position * size;
    float period = 96.0 / max(rate, 0.01);
    float pr = particleRadius * px;
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 96; i++) {
        float fi = float(i);
        float tt = time + fi / max(rate, 0.01) + period * 8.0;
        float gen = floor(tt / period);
        float age = tt - gen * period;
        if (age > lifespan) continue;
        vec2 r = h22(vec2(fi + seed * 3.1, gen));
        float a = radians(direction + (r.x - 0.5) * 2.0 * spread);
        float v = velocity * (1.0 + (r.y - 0.5) * 2.0 * velocitySpread);
        vec2 start = o + (h22(vec2(gen, fi + seed)) - 0.5) * 2.0 * barrelRadius * px;
        vec2 p = start + (vec2(sin(a), -cos(a)) * v * age + vec2(0.0, 0.5 * gravity * age * age)) * px;
        float d = length(coord - p);
        if (d > pr + 1.0) continue;
        float cov = 1.0 - sk_smoothstep(pr - 1.0, pr + 1.0, d);
        vec3 shade = vec3(1.0 - 0.35 * d / max(pr, 1e-3));
        float hv = h21(vec2(fi, gen + seed)) - 0.5;
        vec3 col = clamp(vec3(color.rgb) + vec3(hv, -hv * 0.5, hv * 0.8) * randomColor * 2.0, 0.0, 1.0);
        float fade = 1.0 - sk_smoothstep(lifespan * 0.8, lifespan, age);
        cov *= fade;
        acc = vec4(col * shade * cov, cov) + acc * (1.0 - cov);
    }
    return vec4(acc + vec4(src) * (1.0 - acc.a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    position = p_position;
    barrelRadius = p_barrelRadius;
    rate = p_rate;
    direction = degrees(p_direction);
    spread = degrees(p_spread);
    velocity = p_velocity;
    velocitySpread = p_velocitySpread;
    gravity = p_gravity;
    lifespan = p_lifespan;
    color = p_color;
    randomColor = p_randomColor;
    particleRadius = p_particleRadius;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
