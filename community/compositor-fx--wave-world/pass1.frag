// Water Waves - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float view;
float producerType;
vec2 producer;
float lineAngle;
float amplitude;
float wavelength;
float frequency;
float damping;
float preRoll;
float contrast;
float brightness;
float refraction;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
















float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float height(vec2 p, float tt) {
    vec2 d = p - producer * size;
    float r = length(d);
    if (producerType > 0.5) {
        float a = radians(lineAngle);
        r = abs(dot(d, vec2(cos(a), sin(a))));
    }
    float lam = max(wavelength * pxu(), 2.0);
    float front = tt * max(frequency, 0.0) * lam;
    float env = exp(-damping * 3.0 * r / (lam * 4.0)) * sk_smoothstep(front, front - lam * 1.5, r);
    if (producerType < 0.5) env /= sqrt(1.0 + r / lam);
    return amplitude * sin(6.2831853 * (r / lam - frequency * tt)) * env;
}
vec4 firstPicture(vec2 coord) {
    float tt = max(time + preRoll, 0.0);
    float h = height(coord, tt);
    if (view < 0.5) {
        float v = clamp(0.5 + h * 0.5 * contrast + brightness, 0.0, 1.0);
        return vec4(vec3(v), 1.0);
    }
    float e = max(pxu(), 1.0) * 1.5;
    vec2 grad = vec2(height(coord + vec2(e, 0.0), tt) - h, height(coord + vec2(0.0, e), tt) - h) / e;
    vec2 q = clamp(coord + grad * refraction * pxu() * 8.0, vec2(0.5), size - 0.5);
    vec4 s = sk_image(q);
    float lit = clamp(1.0 + (h * 0.25 + dot(grad, vec2(-0.7, -0.7)) * 4.0) * contrast + brightness, 0.0, 2.0);
    return vec4(vec3(clamp(vec3(s.rgb) * lit, 0.0, float(s.a))), s.a);
}
vec4 wholePicture(vec2 coord) {
    vec4 c = vec4(firstPicture(coord));
    c *= sk_image(coord).a;
    return vec4(clamp(c.rgb, vec3(0.0), vec3(c.a)), c.a);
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
    view = p_view;
    producerType = p_producerType;
    producer = p_producer;
    lineAngle = degrees(p_lineAngle);
    amplitude = p_amplitude;
    wavelength = p_wavelength;
    frequency = p_frequency;
    damping = p_damping;
    preRoll = p_preRoll;
    contrast = p_contrast;
    brightness = p_brightness;
    refraction = p_refraction;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
