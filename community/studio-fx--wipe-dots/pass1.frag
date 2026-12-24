// Dots Wipe - ported to AUREA GLSL from SkSL.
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
float completion;
float frequency;
float angle;
float spread;
float feather;
float invert;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    vec4 src = sk_image(coord);
    if (t <= 0.0) return src;
    if (t >= 1.0) return vec4(0.0);
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    vec2 rel = coord - size * 0.5;
    vec2 rp = vec2(rel.x * ca + rel.y * sa, -rel.x * sa + rel.y * ca);
    float cell = max(min(size.x, size.y) / max(frequency, 1.0), 4.0);
    vec2 g = rp / cell;
    vec2 base = floor(g);
    float halfSpan = max(0.5 * (abs(ca) * size.x + abs(sa) * size.y), 1.0);
    float aa = max(1.0 / cell, 0.002);
    float fw = max(feather * 0.25, aa);
    float s = clamp(spread, 0.0, 1.0) * 0.85;
    float dur = max(1.0 - s * 0.6, 0.3);
    float totalSpan = dur + s;
    float minD = 1e6;
    for (int oy = -1; oy <= 1; oy++) {
        for (int ox = -1; ox <= 1; ox++) {
            vec2 cid = base + vec2(float(ox), float(oy));
            vec2 dc = cid + vec2(0.5, 0.5);
            float uDot = clamp((dc.x * cell) / (2.0 * halfSpan) + 0.5, 0.0, 1.0);
            if (invert > 0.5) uDot = 1.0 - uDot;
            float localP = clamp((t * totalSpan - uDot * s) / dur, 0.0, 1.0);
            float dotFrac = invert > 0.5 ? (1.0 - localP) : localP;
            float R = mix(-fw, 0.72 + fw, dotFrac);
            float d = length(g - dc) - R;
            minD = min(minD, d);
        }
    }
    float mask = invert > 0.5 ? sk_smoothstep(fw, -fw, minD) : sk_smoothstep(-fw, fw, minD);
    return src * float(mask);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    frequency = p_frequency;
    angle = degrees(p_angle);
    spread = p_spread;
    feather = p_feather;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
