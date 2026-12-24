// Particle Burst Lite - ported to AUREA GLSL from SkSL.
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
float velocity;
float gravity;
float particleType;
float particleSize;
vec4 birthColor;
vec4 deathColor;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }















float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float h1(float n) { return fract(sin(n * 78.233 + 1.31) * 43758.5453); }
vec4 sk_main(vec2 coord) {
    float U = size.y * 0.5;
    float life = max(longevity, 0.05);
    float n = clamp(birthRate * 24.0, 1.0, 96.0);
    float g = gravity * U;
    vec3 glow = vec3(0.0);
    for (int i = 0; i < 96; i++) {
        float fi = float(i);
        if (fi >= n) break;
        float u = time / life + h1(fi * 3.7);
        float cyc = floor(u);
        float t01 = u - cyc;
        float a = t01 * life;
        float sd = fi * 11.17 + cyc * 57.3;
        float th = h1(sd) * 6.2831853;
        float sp = velocity * U * (0.4 + 0.6 * h1(sd + 0.5));
        vec2 v0 = vec2(cos(th), sin(th)) * sp;
        vec2 p0 = producer * size + (vec2(h1(sd + 0.9), h1(sd + 1.3)) * 2.0 - 1.0) * vec2(radiusX, radiusY) * pxu();
        vec2 pos = p0 + v0 * a + vec2(0.0, 0.5 * g * a * a);
        vec2 vel = v0 + vec2(0.0, g * a);
        float r = particleSize * pxu() * 0.5 * (1.0 - 0.6 * t01);
        vec2 dv = coord - pos;
        if (abs(dv.x) > r * 2.5 + 2.0 || abs(dv.y) > r * 2.5 + 2.0) continue;
        float k = 0.0;
        if (particleType > 1.5) {
            float d = length(dv);
            k = exp(-d * d / (r * r * 0.06)) + 0.5 * max(0.0, 1.0 - abs(dv.x) / (r * 2.2)) * exp(-dv.y * dv.y / (pxu() * pxu() + 0.5)) + 0.5 * max(0.0, 1.0 - abs(dv.y) / (r * 2.2)) * exp(-dv.x * dv.x / (pxu() * pxu() + 0.5));
        } else if (particleType > 0.5) {
            float d = length(dv) / max(r, 0.5);
            k = exp(-d * d * 2.5);
        } else {
            float vl = max(length(vel), 1e-3);
            vec2 dn = vel / vl;
            float along = clamp(dot(dv, -dn), 0.0, r * 2.0);
            float across = length(dv + dn * along);
            k = exp(-across * across / (pxu() * pxu() * 0.8 + 0.3)) * (1.0 - along / (r * 2.0 + 1e-3));
        }
        float fade = 1.0 - sk_smoothstep(0.7, 1.0, t01);
        glow += mix(birthColor.rgb, deathColor.rgb, t01) * k * fade;
    }
    vec4 s = sk_image(coord);
    vec3 add = glow / (1.0 + 0.5 * glow) * 1.6;
    float oa = max(s.a, clamp(max(max(add.r, add.g), add.b), 0.0, 1.0));
    vec3 rgb = s.rgb + add * (1.0 - s.rgb);
    return vec4(min(rgb, vec3(oa)), oa);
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
    velocity = p_velocity;
    gravity = p_gravity;
    particleType = p_particleType;
    particleSize = p_particleSize;
    birthColor = p_birthColor;
    deathColor = p_deathColor;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
