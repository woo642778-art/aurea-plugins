// Strip Slide Wipe - ported to AUREA GLSL from SkSL.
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
float randomness;
float alternate;
float motionBlur;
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
    float x = fract(p * 0.1031 + s * 0.1937);
    x *= x + 33.33;
    x *= x + x;
    return fract(x);
}

float ign(vec2 p) {
    return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

vec4 sampleBounded(vec2 p) {
    float inX = sk_smoothstep(0.0, 1.0, p.x) * sk_smoothstep(0.0, 1.0, size.x - p.x);
    float inY = sk_smoothstep(0.0, 1.0, p.y) * sk_smoothstep(0.0, 1.0, size.y - p.y);
    float cov = inX * inY;
    if (cov <= 0.0005) {
        return vec4(0.0);
    }
    return sk_image(clamp(p, vec2(0.5), size - 0.5)) * float(cov);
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
    float nStrips = clamp(floor(strips + 0.5), 2.0, 60.0);
    float sw = (2.0 * halfAcross) / nStrips;
    float idx = clamp(floor((uAcross + halfAcross) / max(sw, 1e-4)), 0.0, nStrips - 1.0);
    float rAmt = clamp(randomness, 0.0, 1.0);
    float hStart = hash11(idx + 5.3, seed);
    float hSpeed = hash11(idx + 27.9, seed);
    float orderFrac = idx / max(nStrips - 1.0, 1.0);
    float stagger = mix(orderFrac * 0.35, hStart * 0.42, rAmt);
    float speedDur = mix(0.58, mix(0.68, 0.42, hSpeed), rAmt);
    float startT = stagger * 0.92;
    float endT = min(0.99, startT + speedDur);
    float st = clamp((t - startT) / max(endT - startT, 0.12), 0.0, 1.0);
    float ease = st * st * (3.0 - 2.0 * st);
    float vel = 6.0 * st * (1.0 - st);
    float dirSign = (alternate > 0.5 && mod(idx, 2.0) >= 0.5) ? -1.0 : 1.0;
    float maxSlide = 2.0 * halfAlong + 6.0;
    float slide = dirSign * ease * maxSlide;
    vec2 basePos = c + along * (uAlong - slide) + across * uAcross;
    float blurSpan = clamp(motionBlur, 0.0, 1.0) * vel * 38.0 * pxu();
    if (blurSpan < 0.75) {
        return sampleBounded(basePos);
    }
    float jitter = ign(coord) - 0.5;
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 7; i++) {
        float k = ((float(i) + 0.5 + jitter) / 7.0 - 0.5) * 2.0;
        acc += vec4(sampleBounded(basePos - along * (dirSign * k * blurSpan)));
    }
    return vec4(acc / 7.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    strips = p_strips;
    angle = degrees(p_angle);
    randomness = p_randomness;
    alternate = p_alternate;
    motionBlur = p_motionBlur;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
