// Moire Texture - ported to AUREA GLSL from SkSL.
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
vec2 size;
float time;
float style;
float frequency;
float offset;
float angle;
float speed;
vec4 color1;
vec4 color2;
float blend;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }












vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float m = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / m;
    float freq = max(frequency, 1.0);
    float t = time * speed;
    float a = radians(angle);
    float tau = 6.2831853;

    float p1 = 0.0;
    float p2 = 0.0;
    if (style < 0.5) {
        vec2 axis = vec2(cos(a), sin(a));
        vec2 perp = vec2(-axis.y, axis.x);
        vec2 drift = axis * (0.04 * sin(t * 0.9)) + perp * (0.06 * sin(t * 0.65));
        vec2 cA = -axis * (offset * 0.5);
        vec2 cB = axis * (offset * 0.5) + drift;
        p1 = length(uv - cA) * freq * tau - t * 1.4;
        p2 = length(uv - cB) * freq * tau + t * 0.9;
    } else if (style < 1.5) {
        float spread = a * 0.5 + 0.14 * sin(t * 0.55);
        vec2 d1 = vec2(cos(-spread), sin(-spread));
        vec2 d2 = vec2(cos(spread), sin(spread));
        p1 = dot(uv, d1) * freq * tau - t * 1.5;
        p2 = dot(uv, d2) * freq * (1.0 + offset * 0.28) * tau + t * 1.1;
    } else {
        vec2 cA = vec2(cos(a), sin(a)) * (offset * 0.45) + vec2(0.0, 0.05 * sin(t * 0.7));
        vec2 d2 = vec2(cos(a + 0.2 * sin(t * 0.5)), sin(a + 0.2 * sin(t * 0.5)));
        p1 = length(uv - cA) * freq * tau - t * 1.3;
        p2 = dot(uv, d2) * freq * tau + t * 1.0;
    }

    float nyq = clamp(1.0 - (freq / m) * 2.4, 0.2, 1.0);
    float beat = cos(p1 - p2);
    float carrier = cos(p1 + p2) * nyq;
    float prod = 0.5 * (beat + carrier);
    float sumW = 0.5 * (cos(p1) + cos(p2)) * (0.45 + 0.55 * nyq);
    float interference = 0.5 + 0.5 * clamp(prod * 0.85 + sumW * 0.35, -1.0, 1.0);
    float v = sk_smoothstep(0.08, 0.92, interference);

    vec3 c1 = vec3(color1.rgb);
    vec3 c2 = vec3(color2.rgb);
    vec3 texCol = clamp(mix(c2, c1, v), 0.0, 1.0);

    float aSrc = float(src.a);
    vec3 srcRgb = aSrc > 1e-5 ? vec3(src.rgb) / aSrc : vec3(0.0);
    vec3 outRgb = mix(srcRgb, texCol, blend);
    return vec4(vec3(outRgb * aSrc), float(aSrc));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    style = p_style;
    frequency = p_frequency;
    offset = p_offset;
    angle = degrees(p_angle);
    speed = p_speed;
    color1 = p_color1;
    color2 = p_color2;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
