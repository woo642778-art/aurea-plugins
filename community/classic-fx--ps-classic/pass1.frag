// Particle Fountain - ported to AUREA GLSL from SkSL.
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
float resistance;
float direction;
float extra;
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
float h1(float n) { return fract(sin(n * 12.9898 + 4.1414) * 43758.5453); }
vec2 ppos(float age, vec2 p0, float r1, float r3, float r4, float U) {
    float spd = velocity * U * (1.0 - extra * 0.8 * r3);
    float k = resistance * 4.0;
    float g = gravity * U;
    float f = k > 1e-3 ? (1.0 - exp(-k * age)) / k : age;
    vec2 fall = vec2(0.0, 0.5 * g * age * age);
    float dir = radians(direction);
    if (animation > 3.5) {
        vec2 v = vec2((r4 - 0.5) * 0.4, -0.7) * spd;
        vec2 w = vec2(sin(age * 9.0 + r1 * 6.2831853), 0.0) * U * 0.03 * (1.0 + extra * 2.0);
        return p0 + v * f - fall * 0.3 + w * age;
    }
    if (animation > 0.5 && animation < 1.5) {
        float th = r4 * 6.2831853 + age * 4.0 * (0.5 + r3);
        return p0 + vec2(cos(th), sin(th)) * age * spd * 0.6 + fall;
    }
    float a = 0.0;
    if (animation > 2.5) a = dir + (r4 - 0.5) * (0.8 + extra * 1.5);
    else if (animation > 1.5) a = dir + (r4 - 0.5) * extra * 0.6;
    else return p0 + vec2(cos(r4 * 6.2831853), sin(r4 * 6.2831853)) * spd * f + fall;
    return p0 + vec2(sin(a), -cos(a)) * spd * f + fall;
}
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-4), 0.0, 1.0);
    return length(p - a - ab * t);
}
vec4 sk_main(vec2 coord) {
    float U = size.y * 0.5;
    float life = max(longevity, 0.05);
    float n = clamp(birthRate * 24.0, 1.0, 96.0);
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 96; i++) {
        float fi = float(i);
        if (fi >= n) break;
        float u = time / life + fi / n;
        float cyc = floor(u);
        float age01 = u - cyc;
        float age = age01 * life;
        float sd = fi * 7.13 + cyc * 131.7;
        float r1 = h1(sd);
        float r2 = h1(sd + 1.7);
        float r3 = h1(sd + 2.9);
        float r4 = h1(sd + 4.3);
        vec2 p0 = producer * size + (vec2(r1, r2) * 2.0 - 1.0) * vec2(radiusX, radiusY) * pxu();
        vec2 pos = ppos(age, p0, r1, r3, r4, U);
        vec2 prev = ppos(max(age - 0.05, 0.0), p0, r1, r3, r4, U);
        float rad = max(mix(birthSize, deathSize, age01) * pxu() * 0.5, 0.5);
        vec2 dv = coord - pos;
        float d = length(dv);
        float reach = rad * 3.0 + length(pos - prev) + 2.0 * pxu();
        if (d > reach) continue;
        vec3 col = mix(birthColor.rgb, deathColor.rgb, age01);
        float al = 0.0;
        float lw = max(pxu(), 0.75);
        if (particleType > 4.5) {
            al = 1.0 - sk_smoothstep(rad * 0.3, rad * 0.3 + lw, segDist(coord, prev, pos));
        } else if (particleType > 3.5) {
            float ring = sk_smoothstep(rad * 0.7, rad * 0.92, d) * (1.0 - sk_smoothstep(rad * 0.92, rad, d));
            float spec = 1.0 - sk_smoothstep(0.0, rad * 0.22, length(dv + vec2(rad * 0.4, rad * 0.4)));
            al = max(ring * 0.8 + 0.12 * step(d, rad), spec);
        } else if (particleType > 2.5) {
            float core = exp(-d * d / (rad * rad * 0.08));
            float sx = max(0.0, 1.0 - abs(dv.x) / (rad * 2.0)) * max(0.0, 1.0 - abs(dv.y) / (rad * 0.12));
            float sy = max(0.0, 1.0 - abs(dv.y) / (rad * 2.0)) * max(0.0, 1.0 - abs(dv.x) / (rad * 0.12));
            al = clamp(core + sx + sy, 0.0, 1.0);
        } else if (particleType > 1.5) {
            if (d < rad) {
                vec3 nn = vec3(dv / rad, sqrt(max(1.0 - d * d / (rad * rad), 0.0)));
                col *= 0.3 + 0.7 * max(dot(nn, normalize(vec3(-0.5, -0.6, 0.6))), 0.0);
                al = clamp(rad - d, 0.0, 1.0);
            }
        } else if (particleType > 0.5) {
            float t = max(1.0 - d / rad, 0.0);
            al = t;
        } else {
            vec2 mv = pos - prev;
            float ml = length(mv);
            vec2 dn = ml > 1e-4 ? mv / ml : vec2(0.0, -1.0);
            al = 1.0 - sk_smoothstep(lw * 0.5, lw * 1.5, segDist(coord, pos, pos - dn * rad * 2.0));
        }
        al *= maxOpacity * (1.0 - sk_smoothstep(0.85, 1.0, age01));
        acc += vec4(col * al, al) * (1.0 - acc.a);
    }
    if (composite > 0.5) return vec4(acc + vec4(sk_image(coord)) * (1.0 - acc.a));
    return vec4(acc);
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
    resistance = p_resistance;
    direction = degrees(p_direction);
    extra = p_extra;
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
