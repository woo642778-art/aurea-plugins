// Smooth Color Clouds - ported to AUREA GLSL from SkSL.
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
float time;
float scale;
float octaves;
float colorSpread;
float brightness;
float contrast;
float speed;
float seed;
float blendMode;
float opacity;
vec2 gradHash(vec2 p) {
    float h = fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
    float a = h * 6.2831853;
    return vec2(cos(a), sin(a));
}

float gnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n00 = dot(gradHash(i), f);
    float n10 = dot(gradHash(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0));
    float n01 = dot(gradHash(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0));
    float n11 = dot(gradHash(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0));
    return 0.5 + 0.5 * mix(mix(n00, n10, u.x), mix(n01, n11, u.x), u.y);
}

float smoothFbm(vec2 p, float oct) {
    float sum = 0.0;
    float amp = 0.5;
    float norm = 0.0;
    for (int i = 0; i < 6; i++) {
        float fi = float(i);
        float w = clamp(oct - fi, 0.0, 1.0);
        if (w > 0.0) {
            sum += amp * w * gnoise(p);
            norm += amp * w;
        }
        p = vec2(p.x * 1.62 - p.y * 1.18, p.x * 1.18 + p.y * 1.62) + vec2(9.3, 4.7);
        amp *= 0.5;
    }
    return sum / max(norm, 1e-5);
}

vec3 overlayBlend(vec3 base, vec3 top) {
    vec3 lo = 2.0 * base * top;
    vec3 hi = 1.0 - 2.0 * (1.0 - base) * (1.0 - top);
    return vec3(
        base.r < 0.5 ? lo.r : hi.r,
        base.g < 0.5 ? lo.g : hi.g,
        base.b < 0.5 ? lo.b : hi.b
    );
}

vec4 firstPicture(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    float minDim = max(min(size.x, size.y), 1.0);
    vec2 uv = (coord - 0.5 * size) / minDim;
    float t = time * speed;
    vec2 drift = vec2(t * 0.35, t * 0.22);
    vec2 baseP = uv * scale + drift + vec2(seed * 3.17, seed * 1.91);

    float r = smoothFbm(baseP + vec2(1.35, -0.75) * colorSpread, octaves);
    float g = smoothFbm(baseP + vec2(-0.95, 1.25) * colorSpread, octaves);
    float b = smoothFbm(baseP + vec2(0.55, 1.65) * colorSpread, octaves);

    vec3 cloud = (vec3(r, g, b) - 0.5) * contrast * 1.85 + 0.5;
    cloud = clamp(cloud * brightness, 0.0, 1.0);

    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (cloud * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else if (blendMode < 1.5) {
        vec3 fx = cloud * op;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else {
        vec3 ov = overlayBlend(srcRgb, cloud);
        vec3 outRgb = mix(srcRgb, ov, op);
        outA = srcA;
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    }

    return vec4(vec3(outPremul), float(outA));
}
vec4 wholePicture(vec2 coord) {
    vec4 c = vec4(firstPicture(coord));
    c *= sk_image(coord).a;
    return vec4(clamp(c.rgb, vec3(0.0), vec3(c.a)), c.a);
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    scale = p_scale;
    octaves = p_octaves;
    colorSpread = p_colorSpread;
    brightness = p_brightness;
    contrast = p_contrast;
    speed = p_speed;
    seed = p_seed;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
