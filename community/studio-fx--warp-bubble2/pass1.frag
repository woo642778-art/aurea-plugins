// Dual Bubble Warp - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Studio FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float amplitude1;
float frequency1;
float speed1;
float amplitude2;
float frequency2;
float speed2;
float wrap;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec2 hash32(vec3 p) {
    p = fract(p * vec3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.xx + p.yz) * p.zy);
}

vec2 vnoise32(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    vec2 a = hash32(i + vec3(0.0, 0.0, 0.0));
    vec2 b = hash32(i + vec3(1.0, 0.0, 0.0));
    vec2 c = hash32(i + vec3(0.0, 1.0, 0.0));
    vec2 d = hash32(i + vec3(1.0, 1.0, 0.0));
    vec2 e = hash32(i + vec3(0.0, 0.0, 1.0));
    vec2 g = hash32(i + vec3(1.0, 0.0, 1.0));
    vec2 h = hash32(i + vec3(0.0, 1.0, 1.0));
    vec2 k = hash32(i + vec3(1.0, 1.0, 1.0));
    vec2 x0 = mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
    vec2 x1 = mix(mix(e, g, u.x), mix(h, k, u.x), u.y);
    return mix(x0, x1, u.z) * 2.0 - 1.0;
}

vec2 fbmLayer(vec3 p, float persistence) {
    vec2 sum = vec2(0.0);
    float amp = 0.5;
    float norm = 0.0;
    mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 3; i++) {
        sum += vnoise32(p) * amp;
        norm += amp;
        p.xy = rot * (p.xy * 2.07) + vec2(11.3, 5.7);
        p.z = p.z * 1.5 + 2.9;
        amp *= persistence;
    }
    return sum / max(norm, 1e-4);
}

vec4 sampleWrapped(vec2 p) {
    vec2 s = max(size, vec2(1.0));
    if (wrap < 0.5) {
        if (p.x < -0.5 || p.x > s.x + 0.5 || p.y < -0.5 || p.y > s.y + 0.5) {
            return vec4(0.0);
        }
        vec2 mask = sk_smoothstep(-0.5, 0.5, p) * sk_smoothstep(-0.5, 0.5, s - p);
        return sk_image(clamp(p, vec2(0.5), s - 0.5)) * float(mask.x * mask.y);
    } else if (wrap < 1.5) {
        return sk_image(clamp(p, vec2(0.5), s - 0.5));
    } else if (wrap < 2.5) {
        vec2 q = fract(p / s) * s;
        return sk_image(clamp(q, vec2(0.5), s - 0.5));
    } else {
        vec2 m = mod(p / s, 2.0);
        vec2 r = 1.0 - abs(m - 1.0);
        return sk_image(clamp(r * s, vec2(0.5), s - 0.5));
    }
}

vec4 wholePicture(vec2 coord) {
    float small = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - size * 0.5) / small;
    vec3 p1 = vec3(uv * frequency1 + vec2(4.2, 8.7), time * speed1 + 1.5);
    vec2 disp1 = fbmLayer(p1, 0.45);
    vec3 p2 = vec3(uv * frequency2 + disp1 * 0.55 + vec2(23.1, 17.4), time * speed2 + 9.3);
    vec2 disp2 = fbmLayer(p2, 0.6);
    vec2 offset = (disp1 * amplitude1 + disp2 * amplitude2) * pxu();
    return sampleWrapped(coord + offset);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    amplitude1 = p_amplitude1;
    frequency1 = p_frequency1;
    speed1 = p_speed1;
    amplitude2 = p_amplitude2;
    frequency2 = p_frequency2;
    speed2 = p_speed2;
    wrap = p_wrap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
