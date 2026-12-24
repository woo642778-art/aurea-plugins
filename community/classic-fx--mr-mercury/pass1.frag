// Liquid Mercury - ported to AUREA GLSL from SkSL.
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
float radiusX;
float radiusY;
vec2 producer;
float direction;
float velocity;
float birthRate;
float longevity;
float gravity;
float resistance;
float birthSize;
float deathSize;
float lightDir;
float metal;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }

















float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

vec4 sk_main(vec2 coord) {
    float life = max(longevity, 0.05);
    float cnt = birthRate * 16.0;
    float v0 = velocity * 300.0 * pxu();
    float g = gravity * 600.0 * pxu();
    vec2 p0 = producer * size;
    float f = 0.0;
    vec2 gr = vec2(0.0);
    float rmax = 1.0;
    for (int i = 0; i < 32; i++) {
        float fi = float(i);
        if (fi >= cnt) break;
        float cyc = time / life + hash(vec2(fi, 0.5));
        float k = floor(cyc);
        float age = fract(cyc) * life;
        vec2 sd = vec2(fi, k);
        vec2 start = p0 + (vec2(hash(sd + 1.1), hash(sd + 2.2)) - 0.5) * 2.0 * vec2(radiusX * size.x, radiusY * size.y);
        float ang = radians(direction) + (hash(sd + 3.3) - 0.5) * 1.4;
        vec2 v = vec2(sin(ang), -cos(ang)) * v0 * (0.5 + 0.5 * hash(sd + 4.4));
        float tau = resistance > 0.001 ? (1.0 - exp(-resistance * age)) / resistance : age;
        vec2 pos = start + v * tau + vec2(0.0, 0.5 * g * age * age);
        float r = mix(birthSize, birthSize * deathSize, age / life) * pxu() * (0.7 + 0.6 * hash(sd + 5.5));
        rmax = max(rmax, r);
        vec2 d = coord - pos;
        float d2 = dot(d, d) + 1.0;
        f += r * r / d2;
        gr += -2.0 * r * r * d / (d2 * d2);
    }
    float cov = sk_smoothstep(0.85, 1.15, f);
    if (cov <= 0.0) return vec4(0.0);
    vec3 n = normalize(vec3(-gr * rmax * 0.5, 1.0));
    vec4 s = sk_image(clamp(coord + n.xy * rmax * 1.5, vec2(0.5), size - 0.5));
    vec3 base = s.a > 0.0 ? vec3(s.rgb) / float(s.a) : vec3(0.5);
    float la = radians(lightDir);
    vec3 L = normalize(vec3(cos(la), sin(la), 1.0));
    float dif = max(dot(n, L), 0.0);
    float sp = sk_pow(max(dot(n, normalize(L + vec3(0.0, 0.0, 1.0))), 1e-5), 50.0);
    vec3 metalCol = mix(vec3(0.75), base, 0.5) * (0.25 + 0.9 * dif) * (0.6 + 0.4 * n.z);
    vec3 col = mix(base * (0.5 + 0.6 * dif), metalCol, metal) + sp * mix(0.6, 1.0, metal);
    return vec4(vec3(clamp(col, 0.0, 1.0) * cov), float(cov));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    radiusX = p_radiusX;
    radiusY = p_radiusY;
    producer = p_producer;
    direction = degrees(p_direction);
    velocity = p_velocity;
    birthRate = p_birthRate;
    longevity = p_longevity;
    gravity = p_gravity;
    resistance = p_resistance;
    birthSize = p_birthSize;
    deathSize = p_deathSize;
    lightDir = degrees(p_lightDir);
    metal = p_metal;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
