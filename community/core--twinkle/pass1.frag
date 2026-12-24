// Twinkle - ported to AUREA GLSL from SkSL.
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
float threshold;
float scale;
float reach;
float speed;
vec4 tint;
float intensity;
float seed;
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










float hash1(vec2 p) { vec3 q = fract(vec3(p.x, p.y, p.x) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec4 sk_main(vec2 coord) {
    vec4 c = sk_image(coord);
    float s = max(scale, 8.0);
    vec2 g = coord / s;
    vec2 base = floor(g);
    float sum = 0.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec2 id = base + vec2(float(x), float(y));
            float beat = time * speed * (0.5 + 0.7 * hash1(id + seed)) + hash1(id + seed + 4.0);
            float turn = floor(beat);
            vec2 at = id + 0.15 + 0.7 * vec2(hash1(id + turn * 3.0 + seed + 8.0), hash1(id + turn * 5.0 + seed + 12.0));
            vec4 spot = sk_image(at * s);
            float l = dot(vec3(spot.rgb), vec3(0.2126, 0.7152, 0.0722));
            float power = sk_smoothstep(threshold - 0.08, threshold + 0.2, l) * sk_pow(max(sin(fract(beat) * 3.14159265), 0.0), 2.0);
            vec2 d = abs(g - at) / max(reach * (0.5 + 0.5 * hash1(id + turn + 16.0)), 0.01);
            float arms = max(1.0 - d.x, 0.0) * exp(-d.y * 22.0) + max(1.0 - d.y, 0.0) * exp(-d.x * 22.0);
            sum += power * (arms * arms * 0.8 + exp(-dot(d, d) * 90.0));
        }
    }
    vec3 glow = clamp(vec3(tint.rgb) * sum * intensity * float(tint.a), 0.0, 1.0);
    float lit = max(glow.r, max(glow.g, glow.b));
    float alpha = float(c.a) + lit * (1.0 - float(c.a));
    return vec4(vec3(clamp(1.0 - (1.0 - vec3(c.rgb)) * (1.0 - glow), 0.0, alpha)), float(alpha));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    threshold = p_threshold;
    scale = p_scale;
    reach = p_reach;
    speed = p_speed;
    tint = p_tint;
    intensity = p_intensity;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
