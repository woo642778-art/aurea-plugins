// Weave Wipe - ported to AUREA GLSL from SkSL.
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
float scale;
float angle;
float bandWidth;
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
    float cell = max(min(size.x, size.y) / max(scale, 1.0), 6.0);
    vec2 g = rp / cell;
    vec2 cid = floor(g);
    vec2 f = fract(g);
    float px = step(0.5, fract(cid.x * 0.5 + 0.25));
    float py = step(0.5, fract(cid.y * 0.5 + 0.25));
    float overH = abs(px - py);
    float hw = mix(0.12, 0.48, clamp(bandWidth, 0.0, 1.0));
    float dH = abs(f.y - 0.5) / hw;
    float dV = abs(f.x - 0.5) / hw;
    float edgeSoft = max(0.1, 1.5 / (cell * hw));
    float profH = sk_smoothstep(1.0 + edgeSoft, 1.0 - edgeSoft, dH);
    float profV = sk_smoothstep(1.0 + edgeSoft, 1.0 - edgeSoft, dV);
    float sH = 0.46 * sin(f.x * 3.14159265);
    float sV = 0.46 * sin(f.y * 3.14159265);
    float archH = overH > 0.5 ? (0.5 + sH) : (0.5 - sH);
    float archV = overH < 0.5 ? (0.5 + sV) : (0.5 - sV);
    float ribH = profH * (0.18 + 0.82 * archH);
    float ribV = profV * (0.18 + 0.82 * archV);
    float v = clamp(max(ribH, ribV), 0.0, 1.0);
    if (invert > 0.5) v = 1.0 - v;
    float fVal = max(feather * 0.28, 1.2 / cell);
    float edge = mix(-fVal, 1.0 + fVal, t);
    float mask = sk_smoothstep(-fVal, fVal, v - edge);
    return src * float(mask);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    scale = p_scale;
    angle = degrees(p_angle);
    bandWidth = p_bandWidth;
    feather = p_feather;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
