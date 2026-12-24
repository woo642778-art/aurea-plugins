// Old Film - ported to AUREA GLSL from SkSL.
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
float tone;
float grain;
float dust;
float scratches;
float flicker;
float weave;
float corner;
float fps;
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
    float frame = floor(time * max(fps, 1.0)) + seed * 13.0;
    vec2 sway = vec2(hash1(vec2(frame, 3.0)), hash1(vec2(frame, 7.0))) - 0.5;
    vec4 c = sk_image(coord + sway * weave);
    if (c.a <= 0.0) return c;
    float unit = max(min(size.x, size.y), 1.0) / 540.0;
    vec2 uv = coord / max(size, vec2(1.0));
    vec3 v = vec3(c.rgb / c.a);
    float l = dot(v, vec3(0.299, 0.587, 0.114));
    vec3 old = mix(vec3(0.11, 0.07, 0.04), vec3(1.0, 0.93, 0.76), sk_smoothstep(-0.05, 1.0, l));
    v = mix(v, old, tone);
    v += (hash1(floor(coord / unit) + frame * 17.0) - 0.5) * grain * 0.6;
    vec2 grid = coord / (46.0 * unit);
    vec2 cell = floor(grid);
    float pick = hash1(cell + frame * 5.3);
    vec2 at = fract(grid) - 0.3 - 0.4 * vec2(hash1(cell + frame + 2.0), hash1(cell + frame + 9.0));
    float speck = (1.0 - sk_smoothstep(0.03, 0.06 + 0.06 * hash1(cell + 4.0), length(at * vec2(1.0, 0.6 + pick)))) * step(1.0 - dust * 0.06, pick);
    v = mix(v, vec3(step(0.5, hash1(cell + frame + 21.0))), speck * 0.85);
    for (int i = 0; i < 3; i++) {
        float k = float(i) * 11.0;
        float slow = floor(frame / 5.0);
        float on = step(1.0 - scratches * 0.7, hash1(vec2(slow, 31.0 + k)));
        float x = hash1(vec2(slow, 41.0 + k)) * size.x + (hash1(vec2(frame, 51.0 + k)) - 0.5) * 3.0 * unit;
        float line = 1.0 - sk_smoothstep(0.5 * unit, 1.3 * unit, abs(coord.x - x));
        v += line * on * 0.35 * step(0.25, vnoise(vec2(coord.y / (60.0 * unit), frame + k)));
    }
    v *= 1.0 + (hash1(vec2(frame, 61.0)) - 0.5) * flicker * 0.6;
    vec2 d = uv - 0.5;
    v *= 1.0 - corner * sk_smoothstep(0.16, 0.6, dot(d, d) * 1.4);
    return vec4(vec3(clamp(v, 0.0, 1.0)) * c.a, c.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    tone = p_tone;
    grain = p_grain;
    dust = p_dust;
    scratches = p_scratches;
    flicker = p_flicker;
    weave = p_weave;
    corner = p_corner;
    fps = p_fps;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
