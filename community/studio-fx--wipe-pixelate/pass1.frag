// Pixelate Wipe - ported to AUREA GLSL from SkSL.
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
float completion;
float blockSize;
float angle;
float spread;
float randomness;
float feather;
float invert;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash21(vec2 p) {
    vec3 p3 = fract(vec3(p.x, p.y, p.x) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0) return sk_image(coord);
    if (t >= 1.0) return vec4(0.0);
    float rad = radians(angle);
    vec2 dir = vec2(cos(rad), sin(rad));
    if (invert > 0.5) dir = -dir;
    float halfSpan = max(0.5 * (abs(dir.x) * size.x + abs(dir.y) * size.y), 1.0);
    float bPx = max(blockSize * max(pxu(), 0.001), 2.0);
    vec2 cid = floor(coord / bPx);
    vec2 blockCenter = clamp((cid + 0.5) * bPx, vec2(0.5), size - 0.5);
    float uBlk = clamp(dot(blockCenter - size * 0.5, dir) / (2.0 * halfSpan) + 0.5, 0.0, 1.0);
    float zone = mix(0.05, 0.95, clamp(spread, 0.0, 1.0));
    float scatter = clamp(randomness, 0.0, 1.0) * zone * 0.85;
    float rnd = hash21(cid + vec2(17.0, 31.0));
    float blockOrder = uBlk + (rnd - 0.5) * scatter;
    float pixBand = zone * 0.85;
    float f = max(feather * 0.25, 0.01);
    float edgeMin = -0.5 * scatter - f - pixBand;
    float edgeMax = 1.0 + 0.5 * scatter + f;
    float edge = mix(edgeMin, edgeMax, t);
    float mask = sk_smoothstep(-f, f, blockOrder - edge);
    if (mask <= 0.0001) return vec4(0.0);
    float pixAmt = 1.0 - sk_smoothstep(0.0, max(pixBand, 0.01), uBlk - edge);
    if (pixAmt <= 0.001) return sk_image(coord) * float(mask);
    if (pixAmt >= 0.999) return sk_image(blockCenter) * float(mask);
    float bMid = max(bPx * 0.5, 2.0);
    vec2 midCenter = clamp((floor(coord / bMid) + 0.5) * bMid, vec2(0.5), size - 0.5);
    vec4 cSharp = sk_image(coord);
    vec4 cMid = sk_image(midCenter);
    vec4 cCoarse = sk_image(blockCenter);
    vec4 mosaic = pixAmt < 0.5 ? mix(cSharp, cMid, float(pixAmt * 2.0)) : mix(cMid, cCoarse, float((pixAmt - 0.5) * 2.0));
    return mosaic * float(mask);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    blockSize = p_blockSize;
    angle = degrees(p_angle);
    spread = p_spread;
    randomness = p_randomness;
    feather = p_feather;
    invert = p_invert;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
