// Ribbon - ported to AUREA GLSL from SkSL.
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
float amplitude;
float waves;
float width;
float phase;
float shift;
vec4 color;
float punch;
float soften;
vec4 tint;
float tintAmount;
float tilt;
float legacy;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }















float hash(float x) { return fract(sin(x * 127.1 + 311.7) * 43758.5453) * 2.0 - 1.0; }
float wobble(float x) {
    float i = floor(x);
    float t = x - i;
    float a = hash(i) * t;
    float b = hash(i + 1.0) * (t - 1.0);
    return mix(a, b, t * t * (3.0 - 2.0 * t)) * 2.2;
}
float ribWave(float z, float ph) {
    return 0.03000 * sin(1.00000 * z) + 0.12000 * sin(1.72000 * z - 1.4577 * ph) + 0.13500 * sin(2.10000 * z - 1.3000 * ph) + 0.15000 * sin(2.22100 * z - 0.5683 * ph) + 0.07500 * sin(3.11216 * z - 5.5496 * ph);
}
vec4 legacyRibbon(vec2 coord, vec4 src) {
    float ra = radians(tilt);
    vec2 ax = vec2(cos(ra), sin(ra));
    vec2 ay = vec2(-ax.y, ax.x);
    vec2 p = coord / size - 0.5;
    vec2 r = vec2(dot(p, ax), dot(p, ay));
    float z = (r.x + 0.5) * waves;
    vec2 gx = ax / size;
    vec2 gy = ay / size;
    float c0 = -shift;
    float ph2 = phase + -0.76914 * width;
    float e1 = c0 - amplitude * ribWave(z, phase);
    float e2 = c0 - amplitude * ribWave(z, ph2);
    float s1 = -amplitude * waves * (ribWave(z + 0.001, phase) - ribWave(z - 0.001, phase)) / 0.002;
    float s2 = -amplitude * waves * (ribWave(z + 0.001, ph2) - ribWave(z - 0.001, ph2)) / 0.002;
    float n1 = length(gy - s1 * gx);
    float n2 = length(gy - s2 * gx);
    float lo = min(e1, e2);
    float hi = max(e1, e2);
    float nlo = e1 < e2 ? n1 : n2;
    float nhi = e1 < e2 ? n2 : n1;
    float h = max(soften * size.y * 0.01750, 0.0001);
    float a1 = clamp((r.y - lo) / nlo / (2.0 * h) + 0.5, 0.0, 1.0);
    float a2 = clamp((hi - r.y) / nhi / (2.0 * h) + 0.5, 0.0, 1.0);
    float cover = clamp(a1 + a2 - 1.0, 0.0, 1.0) * float(src.a);
    if (punch > 0.5) return src * float(1.0 - cover);
    vec3 rgb = e2 < e1 ? vec3(mix(vec3(color.rgb), vec3(tint.rgb), clamp(tintAmount, 0.0, 1.0))) : color.rgb;
    float a = cover * float(color.a);
    return vec4(rgb * float(a), float(a)) + src * float(1.0 - a);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    if (legacy > 0.5) return legacyRibbon(coord, src);
    float magnitude = amplitude * 0.5;
    float offset = shift * -2.0;
    float smoothing = soften * 0.1;
    float ra = radians(-tilt);
    vec2 ax = vec2(cos(ra), sin(ra));
    vec2 ay = vec2(-ax.y, ax.x);
    float span = max(abs(dot(size, abs(ax))), 1.0);
    float tall = max(abs(dot(size, abs(ay))), 1.0);
    vec2 r = vec2(dot(coord - size * 0.5, ax), dot(coord - size * 0.5, ay));
    float x = r.x / span + 0.5;
    float f = max(waves * 0.55, 0.1);
    float centre = (clamp(wobble(x * f + phase), -1.0, 1.0) * magnitude + offset) * tall * 0.5;
    float d = 0.5 / span;
    float slope = (wobble((x + d) * f + phase) - wobble((x - d) * f + phase)) / (2.0 * d) * magnitude * tall * 0.5 / span;
    float turn = wobble(x * f * 0.5 + phase * 0.7 + 17.3);
    float halfWidth = max(width, 0.0) * tall * 0.06 * abs(turn) + 0.25;
    float off = abs(r.y - centre) / sqrt(1.0 + slope * slope);
    float soft = 0.75 + max(smoothing, 0.0) * tall * 0.1;
    float cover = (1.0 - sk_smoothstep(halfWidth - soft, halfWidth + soft, off)) * float(src.a);
    if (punch > 0.5) return src * float(1.0 - cover);
    vec3 rgb = turn < 0.0 ? vec3(mix(vec3(color.rgb), vec3(tint.rgb), clamp(tintAmount, 0.0, 1.0))) : color.rgb;
    float a = cover * float(color.a);
    return vec4(rgb * float(a), float(a)) + src * float(1.0 - a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    amplitude = p_amplitude;
    waves = p_waves;
    width = p_width;
    phase = p_phase;
    shift = p_shift;
    color = p_color;
    punch = p_punch;
    soften = p_soften;
    tint = p_tint;
    tintAmount = p_tintAmount;
    tilt = degrees(p_tilt);
    legacy = 0.0;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
