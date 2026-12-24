// Particle System - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Classic FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float birthRate;
float longevity;
vec2 producer;
float radiusX;
float radiusY;
float animation;
float velocity;
float gravity;
float direction;
float particleType;
float birthSize;
float deathSize;
float maxOpacity;
vec4 birthColor;
vec4 deathColor;
float composite;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }




















float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float life = max(longevity, 0.05);
    float cnt = birthRate * 32.0;
    float v0 = velocity * 400.0 * pxu();
    float g = gravity * 700.0 * pxu();
    vec2 p0 = producer * size;
    float da = radians(direction);
    vec3 acc = vec3(0.0);
    float aacc = 0.0;
    for (int i = 0; i < 64; i++) {
        float fi = float(i);
        if (fi >= cnt) break;
        float cyc = time / life + hash(vec2(fi, 0.7));
        float k = floor(cyc);
        float u = fract(cyc);
        float age = u * life;
        vec2 sd = vec2(fi, k);
        vec2 start = p0 + (vec2(hash(sd + 1.3), hash(sd + 2.9)) - 0.5) * 2.0 * vec2(radiusX * size.x, radiusY * size.y);
        float ang = hash(sd + 3.7) * 6.2831853;
        if (animation > 0.5 && animation < 1.5) ang = da + (hash(sd + 3.7) - 0.5) * 0.25;
        if (animation > 1.5) ang = da + (hash(sd + 3.7) - 0.5) * 1.2;
        vec2 v = vec2(sin(ang), -cos(ang)) * v0 * (0.4 + 0.6 * hash(sd + 4.1));
        vec2 pos = start + v * age + vec2(0.0, 0.5 * g * age * age);
        vec2 vel = v + vec2(0.0, g * age);
        float s = max(mix(birthSize, deathSize, u) * pxu() * 0.5, 0.3);
        vec2 d = coord - pos;
        float cov = 0.0;
        if (particleType < 0.5) {
            float vl = max(length(vel), 0.001);
            vec2 dir = vel / vl;
            float tl = clamp(dot(d, -dir), 0.0, s * 6.0);
            float dd = length(d + dir * tl);
            cov = (1.0 - sk_smoothstep(0.3 * s, 0.6 * s, dd)) * (1.0 - tl / (s * 6.0) * 0.7);
        } else if (particleType < 1.5) {
            cov = exp(-dot(d, d) / (s * s) * 2.0);
        } else if (particleType < 2.5) {
            vec2 ad = abs(d);
            float ray = max(exp(-ad.x / (s * 0.12)) , exp(-ad.y / (s * 0.12))) * max(1.0 - length(d) / (s * 2.5), 0.0);
            cov = max(ray, exp(-dot(d, d) / (s * s) * 6.0));
        } else {
            float dl = length(d) / s;
            cov = clamp((1.0 - dl) * s, 0.0, 1.0) * (0.35 + 0.65 * sqrt(max(1.0 - dl * dl, 0.0)));
        }
        float op = maxOpacity * (1.0 - u * u) * cov;
        acc += mix(vec3(birthColor.rgb), vec3(deathColor.rgb), u) * op;
        aacc = max(aacc, op);
    }
    if (composite < 0.5) {
        float a = clamp(max(aacc, max(acc.r, max(acc.g, acc.b))), 0.0, 1.0);
        return vec4(vec3(min(acc, vec3(a))), float(a));
    }
    float a = max(float(src.a), clamp(aacc, 0.0, 1.0));
    vec3 rgb = vec3(src.rgb) + acc * (1.0 - vec3(src.rgb) * 0.5);
    return vec4(vec3(clamp(rgb, vec3(0.0), vec3(a))), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    birthRate = p_birthRate;
    longevity = p_longevity;
    producer = p_producer;
    radiusX = p_radiusX;
    radiusY = p_radiusY;
    animation = p_animation;
    velocity = p_velocity;
    gravity = p_gravity;
    direction = degrees(p_direction);
    particleType = p_particleType;
    birthSize = p_birthSize;
    deathSize = p_deathSize;
    maxOpacity = p_maxOpacity;
    birthColor = p_birthColor;
    deathColor = p_deathColor;
    composite = p_composite;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
