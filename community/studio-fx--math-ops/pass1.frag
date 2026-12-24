// Color Math Ops - ported to AUREA GLSL from SkSL.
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
float operation;
vec4 mathColor;
float scale;
float offset;
float channelMask;
float mixAmount;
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








float luma(vec3 c) {
    return dot(c, vec3(0.2126, 0.7152, 0.0722));
}

float solarizeChan(float v, float piv) {
    float p = clamp(piv, 0.15, 0.85);
    return v <= p ? v / max(p, 1e-4) : (1.0 - v) / max(1.0 - p, 1e-4);
}

vec3 applyOp(vec3 c, vec3 m) {
    if (operation < 0.5) {
        return c * (m * scale) + vec3(offset);
    }
    if (operation < 1.5) {
        vec3 sm = clamp(m * scale, 0.0, 1.0);
        return (vec3(1.0) - (vec3(1.0) - c) * (vec3(1.0) - sm)) + vec3(offset);
    }
    if (operation < 2.5) {
        return c + m * scale + vec3(offset);
    }
    if (operation < 3.5) {
        return c - m * scale + vec3(offset);
    }
    if (operation < 4.5) {
        return abs(c - m * scale) + vec3(offset);
    }
    if (operation < 5.5) {
        vec3 ex = max(m * max(scale, 0.05) * 2.0, vec3(0.05));
        return sk_pow(max(c, vec3(1e-5)), ex) + vec3(offset);
    }
    if (operation < 6.5) {
        vec3 v = clamp(c * scale + vec3(offset), 0.0, 1.0);
        vec3 piv = mix(vec3(0.28), vec3(0.82), m);
        return vec3(
            solarizeChan(v.r, piv.r),
            solarizeChan(v.g, piv.g),
            solarizeChan(v.b, piv.b)
        );
    }
    if (operation < 7.5) {
        vec3 inv = vec3(1.0) - clamp(c * scale + vec3(offset), 0.0, 1.0);
        return inv * mix(vec3(1.0), m * 1.15, 0.35);
    }
    float levels = max(floor(2.0 + abs(scale) * 4.0), 2.0);
    vec3 biased = clamp(c * mix(vec3(1.0), m + vec3(0.5), 0.25) + vec3(offset), 0.0, 1.0);
    return floor(biased * levels) / max(levels - 1.0, 1.0);
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = clamp(float(src.a), 0.0, 1.0);
    if (a <= 1e-5) {
        return vec4(0.0);
    }
    vec3 rgb = vec3(src.rgb) / a;
    vec3 m = clamp(vec3(mathColor.rgb), 0.0, 1.0);
    vec3 opRgb = clamp(applyOp(rgb, m), 0.0, 1.0);

    vec3 outRgb = opRgb;
    if (channelMask > 0.5 && channelMask < 1.5) {
        outRgb = vec3(opRgb.r, rgb.g, rgb.b);
    } else if (channelMask >= 1.5 && channelMask < 2.5) {
        outRgb = vec3(rgb.r, opRgb.g, rgb.b);
    } else if (channelMask >= 2.5 && channelMask < 3.5) {
        outRgb = vec3(rgb.r, rgb.g, opRgb.b);
    } else if (channelMask >= 3.5) {
        float curL = luma(rgb);
        float newL = luma(opRgb);
        vec3 scaled = rgb * (newL / max(curL, 1e-4));
        outRgb = clamp(mix(vec3(newL), scaled, sk_smoothstep(0.0, 0.04, curL)), 0.0, 1.0);
    }

    vec3 res = mix(rgb, outRgb, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    operation = p_operation;
    mathColor = p_mathColor;
    scale = p_scale;
    offset = p_offset;
    channelMask = p_channelMask;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
