// RGB Noise - ported to AUREA GLSL from SkSL.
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
float amount;
float grainSize;
float colorfulness;
float speed;
float seed;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec3 hash33(vec3 p3) {
    p3 = fract(p3 * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yxz + 33.33);
    return fract((p3.xxy + p3.yxx) * p3.zyx);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    vec3 rgb = vec3(src.rgb) / a;
    float stepPx = max(grainSize, 0.5) * max(pxu(), 0.001);
    vec2 cell = floor(coord / stepPx);
    float frame = speed > 0.01 ? floor(time * speed) : 0.0;
    float tVal = frame * 0.713 + seed * 17.3;
    vec3 nRgb = hash33(vec3(cell, tVal)) - 0.5;
    float nMono = dot(nRgb, vec3(0.3333, 0.3333, 0.3334));
    vec3 noise = mix(vec3(nMono), nRgb, clamp(colorfulness, 0.0, 1.0));
    vec3 outRgb = clamp(rgb + noise * clamp(amount, 0.0, 1.0) * 1.15, 0.0, 1.0);
    return vec4(vec3(outRgb * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    amount = p_amount;
    grainSize = p_grainSize;
    colorfulness = p_colorfulness;
    speed = p_speed;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
