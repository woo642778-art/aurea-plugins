// Multi Tone Grade - ported to AUREA GLSL from SkSL.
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
vec4 shadowColor;
vec4 midtoneColor;
vec4 highlightColor;
float midPosition;
float contrast;
float preserveLuma;
float mixAmount;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }









float luma(vec3 c) {
    return dot(c, vec3(0.2126, 0.7152, 0.0722));
}

vec3 hermiteSeg(vec3 p0, vec3 p1, vec3 m0, vec3 m1, float s) {
    float s2 = s * s;
    float s3 = s2 * s;
    float h00 = 2.0 * s3 - 3.0 * s2 + 1.0;
    float h10 = s3 - 2.0 * s2 + s;
    float h01 = -2.0 * s3 + 3.0 * s2;
    float h11 = s3 - s2;
    return h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1;
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = clamp(float(src.a), 0.0, 1.0);
    if (a <= 1e-5) {
        return vec4(0.0);
    }
    vec3 rgb = vec3(src.rgb) / a;

    float lum = clamp(luma(rgb), 0.0, 1.0);
    float t = clamp((lum - 0.5) * contrast + 0.5, 0.0, 1.0);
    float midPos = clamp(midPosition, 0.05, 0.95);
    float warpPow = log(0.5) / min(log(midPos), -1e-4);
    float u = t <= 1e-5 ? 0.0 : sk_pow(max(t, 1e-5), warpPow);

    vec3 sh = clamp(vec3(shadowColor.rgb), 0.0, 1.0);
    vec3 md = clamp(vec3(midtoneColor.rgb), 0.0, 1.0);
    vec3 hi = clamp(vec3(highlightColor.rgb), 0.0, 1.0);
    vec3 mMid = 0.5 * (hi - sh);

    vec3 toned = vec3(0);
    if (u <= 0.5) {
        toned = hermiteSeg(sh, md, md - sh, mMid, u * 2.0);
    } else {
        toned = hermiteSeg(md, hi, mMid, hi - md, (u - 0.5) * 2.0);
    }
    toned = clamp(toned, 0.0, 1.0);

    if (preserveLuma > 0.5) {
        float yT = luma(toned);
        float cb = (toned.b - yT) / 1.8556;
        float cr = (toned.r - yT) / 1.5748;
        float env = clamp(min(t / 0.12, (1.0 - t) / 0.12), 0.0, 1.0);
        cb *= env;
        cr *= env;
        toned = clamp(vec3(
            t + 1.5748 * cr,
            t - 0.468124 * cr - 0.187324 * cb,
            t + 1.8556 * cb
        ), 0.0, 1.0);
    }

    vec3 res = mix(rgb, toned, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    shadowColor = p_shadowColor;
    midtoneColor = p_midtoneColor;
    highlightColor = p_highlightColor;
    midPosition = p_midPosition;
    contrast = p_contrast;
    preserveLuma = p_preserveLuma;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
