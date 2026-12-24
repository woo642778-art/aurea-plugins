// Vortex Clouds - ported to AUREA GLSL from SkSL.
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
vec2 center;
float swirlAmount;
float arms;
float scale;
float speed;
float brightness;
vec4 innerColor;
vec4 outerColor;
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
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.5);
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

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 5; i++) {
        v += a * vnoise(p);
        p = vec2(p.x * 1.64 - p.y * 1.16, p.x * 1.16 + p.y * 1.64) + vec2(6.7, 11.9);
        a *= 0.5;
    }
    return v;
}

vec2 rot2(vec2 v, float a) {
    float c = cos(a);
    float s = sin(a);
    return vec2(v.x * c - v.y * s, v.x * s + v.y * c);
}

vec4 firstPicture(vec2 coord) {
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    vec3 srcRgb = srcA > 1e-5 ? vec3(src.rgb) / srcA : vec3(0.0);

    float minDim = max(min(size.x, size.y), 1.0);
    vec2 rel = (coord - center * size) / minDim;
    float r = length(rel);
    float theta = r > 1e-5 ? atan(rel.y, rel.x) : 0.0;
    float t = time * speed;

    float twist = swirlAmount * 2.6 / (r + 0.22) - t * 1.1;
    vec2 sp1 = rot2(rel, twist) * scale;
    vec2 sp2 = rot2(rel, twist * 1.35 - t * 0.4) * (scale * 1.65) + vec2(9.2, -5.4);

    float n1 = fbm(sp1 + vec2(t * 0.15, -t * 0.12));
    float n2 = fbm(sp2 + vec2(n1 * 1.2, -n1 * 0.9));

    float armCount = max(floor(arms + 0.5), 1.0);
    float logR = log(r + 0.08);
    float armWave = 0.5 + 0.5 * sin(theta * armCount + swirlAmount * 3.8 * logR - t * 1.8 + n1 * 2.6);
    float armShape = sk_pow(max(armWave, 1e-5), 1.35);

    float radialEnv = exp(-r * 1.15);
    float coreGlow = exp(-r * r / 0.025) * 0.72;
    float cloudField = clamp((n1 * 0.52 + n2 * 0.48) * (0.45 + 0.85 * armShape) + coreGlow * 0.65, 0.0, 1.4);

    vec3 cIn = vec3(innerColor.rgb);
    vec3 cOut = vec3(outerColor.rgb);
    vec3 deepBg = cOut * 0.16;
    float colorMix = clamp(radialEnv * 0.7 + cloudField * 0.48 - 0.12, 0.0, 1.0);
    vec3 vortexCol = mix(deepBg, cOut, sk_smoothstep(0.08, 0.55, cloudField));
    vortexCol = mix(vortexCol, cIn, sk_pow(max(colorMix, 1e-5), 1.35));
    vortexCol += cIn * coreGlow * 0.45;
    vortexCol = clamp(vortexCol * brightness, 0.0, 1.0);

    float op = clamp(opacity, 0.0, 1.0);
    vec3 outPremul = vec3(0);
    float outA = 0.0;

    if (blendMode < 0.5) {
        outA = clamp(op + srcA * (1.0 - op), 0.0, 1.0);
        vec3 outRgb = outA > 1e-5 ? (vortexCol * op + srcRgb * srcA * (1.0 - op)) / outA : vec3(0.0);
        outPremul = clamp(outRgb, 0.0, 1.0) * outA;
    } else if (blendMode < 1.5) {
        vec3 fx = vortexCol * op;
        float fxA = clamp(max(fx.r, max(fx.g, fx.b)), 0.0, 1.0);
        vec3 srcPremul = vec3(src.rgb);
        outA = clamp(srcA + fxA - srcA * fxA, 0.0, 1.0);
        outPremul = clamp(srcPremul + fx - srcPremul * fx, 0.0, 1.0);
        outPremul = min(outPremul, vec3(outA));
    } else {
        vec3 fx = vortexCol * op;
        vec3 srcPremul = vec3(src.rgb);
        outPremul = clamp(srcPremul + fx, 0.0, 1.0);
        outA = clamp(max(srcA, max(outPremul.r, max(outPremul.g, outPremul.b))), 0.0, 1.0);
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
    center = p_center;
    swirlAmount = p_swirlAmount;
    arms = p_arms;
    scale = p_scale;
    speed = p_speed;
    brightness = p_brightness;
    innerColor = p_innerColor;
    outerColor = p_outerColor;
    blendMode = p_blendMode;
    opacity = p_opacity;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
