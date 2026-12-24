// Parallax Strips Wipe - ported to AUREA GLSL from SkSL.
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
float strips;
float angle;
float parallax;
float shadow;
float alternate;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float hash11(float p, float s) {
    float x = fract(p * 0.1031 + s * 0.1731);
    x *= x + 33.33;
    x *= x + x;
    return fract(x);
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    vec2 c = size * 0.5;
    float a = radians(angle);
    vec2 along = vec2(cos(a), sin(a));
    vec2 across = vec2(-sin(a), cos(a));
    float halfAlong = max(0.5 * (abs(along.x) * size.x + abs(along.y) * size.y), 1.0);
    float halfAcross = max(0.5 * (abs(across.x) * size.x + abs(across.y) * size.y), 1.0);
    vec2 rel = coord - c;
    float uAlong = dot(rel, along);
    float uAcross = dot(rel, across);
    float nStrips = clamp(floor(strips + 0.5), 2.0, 30.0);
    float sw = (2.0 * halfAcross) / nStrips;
    float baseIdx = floor((uAcross + halfAcross) / max(sw, 1e-4));
    float pAmt = clamp(parallax, 0.0, 1.0);
    float depthEnv = sk_smoothstep(0.0, 0.14, t);
    float shAmt = clamp(shadow, 0.0, 1.0) * depthEnv;
    float shWidth = max(14.0 * pxu(), sw * 0.18);
    vec4 accum = vec4(0.0);
    for (int layer = 0; layer < 3; layer++) {
        float targetTier = float(layer) * 0.5;
        for (int di = -1; di <= 1; di++) {
            float idx = baseIdx + float(di);
            if (idx < 0.0 || idx >= nStrips) {
                continue;
            }
            float hTier = hash11(idx + 3.1, seed);
            float stripTier = floor(min(hTier * 3.0, 2.99)) * 0.5;
            if (abs(stripTier - targetTier) > 0.1) {
                continue;
            }
            float stagger = hash11(idx + 41.7, seed);
            float depthOffset = (stripTier - 0.5) * 2.0;
            float pScale = 1.0 + depthOffset * 0.14 * pAmt * depthEnv;
            float dirSign = (alternate > 0.5 && mod(idx, 2.0) >= 0.5) ? -1.0 : 1.0;
            float startT = (1.0 - stripTier) * 0.16 * pAmt + stagger * 0.07;
            float endT = mix(0.98, 0.66 + stagger * 0.08, stripTier * pAmt);
            float st = clamp((t - startT) / max(endT - startT, 0.15), 0.0, 1.0);
            float ease = st * st * (3.0 - 2.0 * st);
            float maxSlide = 2.0 * halfAlong * max(pScale, 1.0) + 6.0;
            float slide = dirSign * ease * maxSlide;
            float stripC = -halfAcross + (idx + 0.5) * sw;
            float localAcross = (uAcross - stripC) / max(pScale, 0.2);
            float localAlong = (uAlong - slide) / max(pScale, 0.2);
            vec2 srcPos = c + along * localAlong + across * (stripC + localAcross);
            float inAlong = sk_smoothstep(0.0, 1.5, srcPos.x) * sk_smoothstep(0.0, 1.5, size.x - srcPos.x) * sk_smoothstep(0.0, 1.5, srcPos.y) * sk_smoothstep(0.0, 1.5, size.y - srcPos.y);
            float edgeGap = abs(localAcross) - 0.5 * sw;
            if (layer > 0 && shAmt > 0.001 && accum.a > 0.001) {
                float shBand = (1.0 - sk_smoothstep(-1.0, shWidth, edgeGap)) * sk_smoothstep(-2.0, 0.5, edgeGap);
                vec2 clampAlongPos = c + along * localAlong + across * clamp(stripC + localAcross, -halfAcross, halfAcross);
                float shIn = sk_smoothstep(-shWidth, 1.0, clampAlongPos.x) * sk_smoothstep(-shWidth, 1.0, size.x - clampAlongPos.x) * sk_smoothstep(-shWidth, 1.0, clampAlongPos.y) * sk_smoothstep(-shWidth, 1.0, size.y - clampAlongPos.y);
                float darken = shBand * shIn * shAmt * (0.45 + 0.25 * stripTier);
                accum.rgb *= (1.0 - clamp(darken, 0.0, 0.78));
            }
            float stripMask = 1.0 - sk_smoothstep(0.5 * sw - 0.75, 0.5 * sw + 0.75, abs(localAcross));
            float cov = stripMask * inAlong;
            if (cov > 0.001) {
                vec4 sCol = sk_image(clamp(srcPos, vec2(0.5), size - 0.5));
                float depthShade = 1.0 + depthOffset * 0.09 * pAmt * depthEnv;
                float sa = float(sCol.a);
                vec3 sr = clamp(vec3(sCol.rgb) * depthShade, vec3(0.0), vec3(sa));
                vec4 stripPx = vec4(sr, sa) * cov;
                accum = stripPx + accum * (1.0 - stripPx.a);
            }
        }
    }
    return vec4(accum);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    strips = p_strips;
    angle = degrees(p_angle);
    parallax = p_parallax;
    shadow = p_shadow;
    alternate = p_alternate;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
