// Aurora Veil - ported to AUREA GLSL from SkSL.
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
float amount;
float position;
float height;
float speed;
vec4 low;
vec4 high;
float inside;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash1(i), hash1(i + vec2(1.0, 0.0)), f.x), mix(hash1(i + vec2(0.0, 1.0)), hash1(i + vec2(1.0, 1.0)), f.x), f.y);
}
float fbm(vec2 p) {
    float sum = 0.0;
    float amp = 0.5;
    for (int i = 0; i < 4; i++) {
        sum += vnoise(p) * amp;
        p = p * 2.03 + 17.1;
        amp *= 0.5;
    }
    return sum / 0.9375;
}
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    vec2 uv = coord / max(size, vec2(1.0));
    float ratio = size.x / max(size.y, 1.0);
    float t = time * speed;
    vec3 glow = vec3(0.0);
    for (int i = 0; i < 3; i++) {
        float k = float(i) * 5.3 + seed * 2.7;
        float x = uv.x * ratio;
        float foot = position + 0.1 * float(i) - 0.08 + (vnoise(vec2(x * 1.6 + t * 0.35 + k, t * 0.2 + k)) - 0.5) * 0.42;
        float rise = (foot - uv.y) / max(height, 0.02);
        float veil = rise < 0.0 ? exp(rise * 26.0) : exp(-rise * 3.2);
        float rays = 0.45 + 0.55 * vnoise(vec2(x * 22.0 + t * 1.3 + k * 7.0, rise * 0.6 + t * 0.4));
        float drift = sk_smoothstep(0.15, 0.75, vnoise(vec2(x * 1.1 - t * 0.25 + k * 3.0, k)));
        glow += mix(vec3(low.rgb), vec3(high.rgb), clamp(rise * 1.25, 0.0, 1.0)) * veil * rays * drift * (0.8 - 0.18 * float(i));
    }
    glow = clamp(glow * amount, 0.0, 1.0);
    float hold = inside > 0.5 ? float(c.a) : 1.0;
    float lit = max(glow.r, max(glow.g, glow.b)) * hold;
    float alpha = float(c.a) + lit * (1.0 - float(c.a));
    return vec4(vec3(clamp(1.0 - (1.0 - vec3(c.rgb)) * (1.0 - glow * hold), 0.0, alpha)), float(alpha));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    amount = p_amount;
    position = p_position;
    height = p_height;
    speed = p_speed;
    low = p_low;
    high = p_high;
    inside = p_inside;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
