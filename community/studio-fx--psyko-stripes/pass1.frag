// Psychedelic Stripes - ported to AUREA GLSL from SkSL.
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
float frequency;
float angle;
float warpAmount;
float hueShift;
float speed;
float saturation;
float amount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec3 hsv2rgb(float h, float s, float v) {
    vec3 p = abs(fract(h + vec3(0.0, 0.6666667, 0.3333333)) * 6.0 - 3.0);
    return v * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), s);
}
float evalLuma(vec2 q, vec2 lo, vec2 hi) {
    vec4 s = sk_image(clamp(q, lo, hi));
    float a = float(s.a);
    if (a <= 1e-5) return 0.0;
    vec3 c = clamp(vec3(s.rgb) / a, 0.0, 1.0);
    return dot(c, vec3(0.2126, 0.7152, 0.0722));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    vec3 rgb = clamp(vec3(src.rgb) / a, 0.0, 1.0);
    float lumC = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    vec2 lo = vec2(0.5);
    vec2 hi = max(size - 0.5, lo);
    float stepPx = max(3.0 * max(pxu(), 0.001), 1.0);
    float lumL = evalLuma(coord + vec2(-stepPx, 0.0), lo, hi);
    float lumR = evalLuma(coord + vec2(stepPx, 0.0), lo, hi);
    float lumT = evalLuma(coord + vec2(0.0, -stepPx), lo, hi);
    float lumB = evalLuma(coord + vec2(0.0, stepPx), lo, hi);
    float lumSmooth = (lumC * 2.0 + lumL + lumR + lumT + lumB) / 6.0;
    float span = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / span;
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    float axis = uv.x * ca + uv.y * sa;
    float along = -uv.x * sa + uv.y * ca;
    float detail = (lumR - lumL) * ca + (lumB - lumT) * sa;
    float t = time * max(speed, 0.0);
    float warp = max(warpAmount, 0.0);
    float wave = 0.16 * sin(along * 5.0 - t * 1.4) * min(warp, 1.8);
    float phase = axis * max(frequency, 0.5) + (lumSmooth * 2.5 + detail * 1.8) * warp + wave - t * 0.75;
    float ribbon = sk_smoothstep(0.1, 0.9, 0.5 + 0.5 * cos(phase * 6.2831853));
    float hueVal = phase * 0.32 + hueShift / 360.0 + t * 0.12;
    vec3 col = hsv2rgb(hueVal, clamp(saturation, 0.0, 1.0), 1.0);
    vec3 stripeRgb = col * mix(0.26, 1.0, ribbon) * (0.48 + 0.62 * lumC);
    vec3 outRgb = mix(rgb, clamp(stripeRgb, 0.0, 1.0), clamp(amount, 0.0, 1.0));
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    frequency = p_frequency;
    angle = degrees(p_angle);
    warpAmount = p_warpAmount;
    hueShift = degrees(p_hueShift);
    speed = p_speed;
    saturation = p_saturation;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
