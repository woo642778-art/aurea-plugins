// Exposure Zebra - ported to AUREA GLSL from SkSL.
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
float time;
float threshold;
float upperLimit;
float stripeWidth;
float angle;
float speed;
vec4 stripeColor;
float opacity;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = clamp(float(src.a), 0.0, 1.0);
    if (a <= 1e-4) return vec4(0.0);
    vec3 rgb = clamp(vec3(src.rgb) / a, 0.0, 1.0);
    float luma = dot(rgb, vec3(0.2126, 0.7152, 0.0722));

    float lo = min(threshold, upperLimit);
    float hi = max(threshold, upperLimit);
    float inLo = sk_smoothstep(lo - 0.01, lo + 0.01, luma);
    float inHi = hi >= 0.999 ? 1.0 : (1.0 - sk_smoothstep(hi - 0.01, hi + 0.01, luma));
    float zone = inLo * inHi;
    if (zone <= 0.001) return src;

    float rad = radians(angle);
    vec2 perp = vec2(cos(rad), sin(rad));
    float period = max(stripeWidth * pxu() * 2.0, 3.0);
    float phase = fract(dot(coord, perp) / period - time * speed);
    float aa = min(1.5 / period, 0.2);
    float stripe = sk_smoothstep(0.5 - aa, 0.5 + aa, abs(phase - 0.5) * 2.0);

    float sa = max(float(stripeColor.a), 1e-4);
    vec3 sRgb = clamp(vec3(stripeColor.rgb) / sa, 0.0, 1.0);
    float mixAmt = zone * stripe * clamp(opacity, 0.0, 1.0);
    vec3 outRgb = mix(rgb, sRgb, mixAmt);
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    threshold = p_threshold;
    upperLimit = p_upperLimit;
    stripeWidth = p_stripeWidth;
    angle = degrees(p_angle);
    speed = p_speed;
    stripeColor = p_stripeColor;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
