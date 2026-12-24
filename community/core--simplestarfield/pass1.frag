// Simple Starfield - ported to AUREA GLSL from SkSL.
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
vec2 position;
float depth;
float scale;
float starSize;
float feather;
vec4 color;
float alpha;
float amount;
float brightness;
float blend;
float style;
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














float hash12(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float blockyField(vec2 coord, float zoom) {
    if (amount <= 0.0 || starSize <= 0.0 || brightness <= 0.0) return 0.0;
    vec2 view = (coord - size * 0.5) / zoom;
    float camera = depth / 525.0;
    float first = floor((camera - 0.12) * 2.0) + 1.0;
    float far = 0.06 + clamp(amount, 0.0, 100.0) * 0.082;
    float radius = 1.38 * sqrt(starSize);
    float sum = 0.0;
    for (int i = 0; i < 17; i++) {
        float plane = first + float(i);
        float distance = plane * 0.5 + 0.12 - camera;
        if (distance >= far + 0.13) break;
        float nearFade = sk_smoothstep(0.06, 0.12, distance);
        float farFade = 1.0 - sk_smoothstep(far - 0.38, far + 0.13, distance);
        vec2 p = view * distance - position / zoom;
        vec2 grid = (p - vec2(8.88, 1.08)) / 30.0 + 0.5;
        vec2 cell = floor(grid);
        vec2 seed = cell + plane * vec2(17.73, 31.47);
        bool foreground = plane == 0.0 && cell == vec2(0.0);
        if (!foreground && hash12(seed + 19.37) >= 0.36) continue;
        vec2 star = foreground ? vec2(0.5) : 0.3 + 0.4 * vec2(hash12(seed + 1.3), hash12(seed + 5.9));
        vec2 local = (grid - cell - star) * 30.0;
        float variation = foreground ? 1.0 : mix(0.66, 1.3, hash12(seed + 16.1));
        float texel = 1.1;
        float block = sk_smoothstep(1.25, 3.5, texel * zoom / distance);
        vec2 offset = foreground ? vec2(0.5, 0.0) : vec2(0.0);
        vec2 samplePos = (floor(local / texel + 0.5 - offset) + offset) * texel;
        vec2 delta = abs(mix(local, samplePos, block));
        float edge = mix(length(delta), max(delta.x, delta.y), 0.45);
        float core = radius * variation;
        float aa = min(0.35 * distance / zoom, 0.5 * core);
        float blur = feather * mix(0.09, 0.47, min(core * core, 1.0));
        float softness = min(aa + blur, (foreground ? 14.3 : 8.4) - core);
        float coverage = 1.0 - sk_smoothstep(max(0.0, core - softness), core + softness, edge);
        float shade = hash12(seed + 26.7);
        float peak = foreground ? 7.0 : (0.006 + 0.94 * sk_pow(shade, 2.7)) * clamp(0.35 + 0.65 / distance, 0.68, 4.0);
        sum += nearFade * farFade * coverage * clamp(peak * brightness, 0.0, 1.0);
    }
    return clamp(sum, 0.0, 1.0);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return src;
    float zoom = max(scale, 0.01);
    float intensity = 0.0;
    if (style >= 0.5) {
        intensity = blockyField(coord, zoom);
    } else {
        float cell = 16.0 * zoom;
        float density = clamp(amount / 100.0 * 0.7, 0.0, 1.0);
        float glow = 0.0;
        for (int k = 0; k < 6; k++) {
            float layer = mod(float(k) - depth * 0.01, 6.0);
            float d = 0.4 + layer * 0.6;
            float fade = sk_smoothstep(0.0, 0.6, layer) * sk_smoothstep(6.0, 5.0, layer);
            float id = floor(float(k) - depth * 0.01 - layer + 0.5) + float(k) * 13.0;
            vec2 p = (coord - size * 0.5 - position / d) * d / cell + id * 7.13;
            vec2 n = floor(p);
            if (hash12(n + id * 3.7) > density) continue;
            vec2 at = vec2(hash12(n + 1.3 + id), hash12(n + 5.9 - id)) * 0.8 + 0.1;
            float r = starSize * 0.5 * zoom / d;
            float amp = min(r * r * 4.0, 1.0);
            float re = max(r, 0.5);
            float soft = 0.5 + feather * 0.15 * zoom / d;
            float dist = length((p - n - at) * cell / d);
            glow += fade * amp * (1.0 - sk_smoothstep(max(re - soft, 0.0), re + soft, dist));
        }
        intensity = clamp(glow * brightness, 0.0, 1.0);
    }
    float s = intensity * clamp(alpha, 0.0, 1.0) * float(color.a);
    vec3 base = vec3(src.rgb) / float(src.a);
    vec3 c = vec3(color.rgb);
    vec3 rgb = blend < 0.5 ? mix(base, c, s) : blend < 1.5 ? base + c * s : blend < 2.5 ? 1.0 - (1.0 - base) * (1.0 - c * s) : mix(base, base * c, s);
    return vec4(vec3(clamp(rgb, 0.0, 1.0)) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    position = vec2(p_positionX, p_positionY);
    depth = p_depth;
    scale = p_scale;
    starSize = p_starSize;
    feather = p_feather;
    color = p_color;
    alpha = p_alpha;
    amount = p_amount;
    brightness = p_brightness;
    blend = p_blend;
    style = p_style;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
