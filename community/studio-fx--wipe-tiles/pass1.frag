// Tiles Wipe - ported to AUREA GLSL from SkSL.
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
float columns;
float rows;
float brickShift;
float angle;
float randomness;
float feather;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float hash21(vec2 p, float s) {
    vec3 p3 = fract(vec3(p.x, p.y, p.x) * vec3(0.1031, 0.1030, 0.0973) + s * 0.1379);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    vec4 src = sk_image(coord);
    if (t <= 0.0) return src;
    if (t >= 1.0) return vec4(0.0);
    vec2 uv = coord / max(size, vec2(1.0));
    float cols = max(floor(columns + 0.5), 1.0);
    float rws = max(floor(rows + 0.5), 1.0);
    float row = floor(uv.y * rws);
    float isOdd = step(0.5, fract(row * 0.5 + 0.25));
    float col = floor(uv.x * cols + isOdd * brickShift);
    vec2 tileCenter = clamp(vec2((col + 0.5 - isOdd * brickShift) / cols, (row + 0.5) / rws), vec2(0.0), vec2(1.0));
    float rad = radians(angle);
    vec2 dir = vec2(cos(rad), sin(rad));
    float halfSpan = max(0.5 * (abs(dir.x) + abs(dir.y)), 0.001);
    float dirOrder = clamp(dot(tileCenter - vec2(0.5), dir) / (2.0 * halfSpan) + 0.5, 0.0, 1.0);
    float rnd = hash21(vec2(col + 17.0, row + 31.0), seed);
    float order = mix(dirOrder, rnd, clamp(randomness, 0.0, 1.0));
    float f = max(feather * 0.35, 0.015);
    float edge = mix(-f, 1.0 + f, t);
    float mask = sk_smoothstep(-f, f, order - edge);
    return src * float(mask);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    columns = p_columns;
    rows = p_rows;
    brickShift = p_brickShift;
    angle = degrees(p_angle);
    randomness = p_randomness;
    feather = p_feather;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
