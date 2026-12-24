// Four Point Gradient - ported to AUREA GLSL from SkSL.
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
vec2 point1;
vec4 color1;
vec2 point2;
vec4 color2;
vec2 point3;
vec4 color3;
vec2 point4;
vec4 color4;
float falloff;
float blendMode;
float opacity;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }














float ditherNoise(vec2 p) {
    float n = fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
    return (n - 0.5) / 255.0;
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
    float d1 = length((coord - point1 * size) / minDim);
    float d2 = length((coord - point2 * size) / minDim);
    float d3 = length((coord - point3 * size) / minDim);
    float d4 = length((coord - point4 * size) / minDim);

    float expP = max(falloff, 0.25);
    float eps = 0.008;
    float w1 = 1.0 / sk_pow(max(d1 + eps, 1e-5), expP);
    float w2 = 1.0 / sk_pow(max(d2 + eps, 1e-5), expP);
    float w3 = 1.0 / sk_pow(max(d3 + eps, 1e-5), expP);
    float w4 = 1.0 / sk_pow(max(d4 + eps, 1e-5), expP);
    float wSum = max(w1 + w2 + w3 + w4, 1e-5);

    vec3 grad = (vec3(color1.rgb) * w1
                 + vec3(color2.rgb) * w2
                 + vec3(color3.rgb) * w3
                 + vec3(color4.rgb) * w4) / wSum;
    grad = clamp(grad + ditherNoise(coord), 0.0, 1.0);

    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (grad * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else if (blendMode < 1.5) {
        vec3 outRgb = mix(srcRgb, overlayBlend(srcRgb, grad), op);
        outA = srcA;
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else if (blendMode < 2.5) {
        vec3 fx = grad * op;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else {
        vec3 outRgb = mix(srcRgb, srcRgb * grad, op);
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
    point1 = p_point1;
    color1 = p_color1;
    point2 = p_point2;
    color2 = p_color2;
    point3 = p_point3;
    color3 = p_color3;
    point4 = p_point4;
    color4 = p_color4;
    falloff = p_falloff;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
