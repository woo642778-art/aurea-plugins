// Halftone Lines - ported to AUREA GLSL from SkSL.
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
float strength;
float angle;
float phase;
vec4 color1;
vec4 color2;
float style;
float edgeStyle;
vec4 screen;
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












float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec4 lines(vec2 coord, vec4 src) {
    float period = size.x / max(amount, 0.5);
    float a = radians(angle);
    vec2 n = vec2(-sin(a), cos(a));
    float u = dot(coord - size * 0.5, n) / period + phase + 0.5;
    float d = fract(u) - 0.5;
    vec4 c = sk_image(clamp(coord - d * period * n, screen.xy + 0.5, screen.xy + screen.zw - 0.5));
    float dark = clamp(float(c.a) - luma(vec3(c.rgb)), 0.0, 1.0);
    float w = max(2.0 * (dark - strength), 0.0) * period * 0.5;
    float e = abs(d) * period;
    float soft = 0.111 * period;
    float line = sk_smoothstep(-soft, soft, w - e) - sk_smoothstep(-soft, soft, -w - e);
    vec3 rgb = mix(vec3(color2.rgb), vec3(color1.rgb), line);
    return vec4(vec3(rgb) * src.a, src.a);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return src;
    if (edgeStyle > 0.5) return lines(coord, src);
    float period = size.x / max(amount, 0.5);
    float a = radians(angle);
    float u = dot(coord - size * 0.5, vec2(-sin(a), cos(a))) / period + phase + (style > 0.5 ? 0.5 : 0.0);
    float s = clamp(strength, 0.001, 0.999);
    float dark = clamp(1.0 - luma(vec3(src.rgb) / float(src.a)), 0.0, 1.0);
    float ink = style > 0.5 ? clamp(1.815 * dark - 1.757 * strength + 0.022, 0.0, 1.0) : sk_pow(dark, (1.0 - s) / s);
    float e = abs(fract(u) - 0.5) * period;
    float line = clamp(ink * period * 0.5 - e + 0.5, 0.0, 1.0);
    vec3 rgb = mix(vec3(color2.rgb), vec3(color1.rgb), line);
    return vec4(vec3(rgb) * src.a, src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    amount = p_amount;
    strength = p_strength;
    angle = degrees(p_angle);
    phase = p_phase;
    color1 = p_color1;
    color2 = p_color2;
    style = p_style;
    edgeStyle = p_edgeStyle;
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
