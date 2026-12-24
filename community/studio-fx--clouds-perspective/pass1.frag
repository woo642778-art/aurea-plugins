// Perspective Clouds - ported to AUREA GLSL from SkSL.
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
float horizon;
float altitude;
float scale;
float coverage;
float horizonFog;
float speed;
vec4 cloudColor;
vec4 skyColor;
float blendMode;
float opacity;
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














float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float cloudFbm(vec2 p, float distFade) {
    float v = 0.0;
    float a = 0.5;
    float norm = 0.0;
    for (int i = 0; i < 5; i++) {
        float fi = float(i);
        float atten = clamp(1.0 - fi * distFade * 0.22, 0.12, 1.0);
        float w = a * atten;
        v += w * vnoise(p);
        norm += w;
        p = vec2(p.x * 1.72 - p.y * 1.08, p.x * 1.08 + p.y * 1.72) + vec2(7.3, 13.1);
        a *= 0.5;
    }
    return v / max(norm, 1e-5);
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

    vec2 safeSize = max(size, vec2(1.0));
    float minDim = max(min(safeSize.x, safeSize.y), 1.0);
    float normY = coord.y / safeSize.y;
    float xCentered = (coord.x - 0.5 * safeSize.x) / minDim;

    vec3 skyBase = vec3(skyColor.rgb);
    vec3 cldBase = vec3(cloudColor.rgb);
    vec3 horizonTint = mix(skyBase, cldBase, 0.62) + vec3(0.06, 0.05, 0.03);
    horizonTint = clamp(horizonTint, 0.0, 1.0);

    float dy = horizon - normY;
    float skyGrad = clamp(dy / max(horizon, 0.05), 0.0, 1.0);
    vec3 col = mix(horizonTint, skyBase * 0.85, sk_pow(max(skyGrad, 1e-5), 0.72));
    float skyMask = 1.0;

    if (dy > 0.002) {
        float z = altitude / max(dy, 0.012);
        float distNorm = clamp(z / (altitude * 16.0), 0.0, 1.0);
        float t = time * speed;
        vec2 worldXZ = vec2(xCentered * z * 1.45, z) * scale + vec2(t * 0.25, -t * 1.45);

        float n1 = cloudFbm(worldXZ, distNorm);
        float nSun = cloudFbm(worldXZ + vec2(0.18, -0.24) * scale, distNorm);

        float thresh = 1.0 - clamp(coverage, 0.08, 0.92);
        float dens = sk_smoothstep(thresh - 0.16, thresh + 0.24, n1);
        float shadow = clamp((n1 - nSun) * 2.2 + 0.55, 0.2, 1.0);

        vec3 cloudUnder = mix(skyBase * 0.55, cldBase * 0.72, 0.55);
        vec3 litCloud = mix(cloudUnder, cldBase, shadow);
        vec3 skyWithClouds = mix(col, litCloud, dens * 0.94);

        float fog = exp(-dy / max(0.05 + horizonFog * 0.24, 0.02));
        col = mix(skyWithClouds, horizonTint, clamp(fog, 0.0, 1.0));
    } else {
        float below = clamp(-dy / max(1.0 - horizon, 0.05), 0.0, 1.0);
        vec3 groundHaze = mix(horizonTint, skyBase * 0.42 + vec3(0.05, 0.06, 0.08), sk_pow(max(below, 1e-5), 0.65));
        col = groundHaze;
        skyMask = 1.0 - sk_smoothstep(0.0, 0.22, below) * 0.85;
    }

    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (col * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else if (blendMode < 1.5) {
        vec3 fx = col * (op * skyMask);
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else {
        vec3 ov = overlayBlend(srcRgb, col);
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
    horizon = p_horizon;
    altitude = p_altitude;
    scale = p_scale;
    coverage = p_coverage;
    horizonFog = p_horizonFog;
    speed = p_speed;
    cloudColor = p_cloudColor;
    skyColor = p_skyColor;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
