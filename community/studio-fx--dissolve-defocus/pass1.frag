// Defocus Dissolve - ported to AUREA GLSL from SkSL.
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
float maxRadius;
float irisShape;
float highlightBoost;
float highlightThreshold;
float rotation;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float irisScale(float ang, float sides) {
    float sector = 6.2831853 / sides;
    float halfSec = 3.14159265 / sides;
    float localA = mod(ang, sector) - halfSec;
    return cos(halfSec) / max(cos(localA), 0.2);
}

vec4 sk_main(vec2 coord) {
    if (completion <= 0.001) {
        return sk_image(coord);
    }
    if (completion >= 0.999) {
        return vec4(0.0);
    }
    float t = clamp(completion, 0.0, 1.0);
    float peak = sin(t * 3.14159265);
    float rad = maxRadius * peak * pxu();
    float rotRad = radians(rotation);
    float sides = irisShape < 0.5 ? 0.0 : (irisShape < 1.5 ? 6.0 : 8.0);
    vec3 accRgb = vec3(0.0);
    float accA = 0.0;
    float accW = 0.0;
    float hiEdge = min(highlightThreshold + 0.35, 1.0);
    for (int i = 0; i < 32; i++) {
        float fi = float(i);
        float theta = fi * 2.39996323;
        float rf = sqrt((fi + 0.5) / 32.0);
        float poly = sides > 1.0 ? irisScale(theta, sides) : 1.0;
        float aRot = theta + rotRad;
        vec2 offset = vec2(cos(aRot), sin(aRot)) * (rf * poly * rad);
        vec2 p = clamp(coord + offset, vec2(0.5), size - 0.5);
        vec4 s = sk_image(p);
        float sa = float(s.a);
        vec3 sc = sa > 1e-4 ? vec3(s.rgb) / sa : vec3(0.0);
        float lum = dot(sc, vec3(0.299, 0.587, 0.114));
        float hi = sk_smoothstep(highlightThreshold, max(hiEdge, highlightThreshold + 0.02), lum);
        float w = 1.0 + highlightBoost * 5.5 * hi * hi * peak;
        accRgb += vec3(s.rgb) * w;
        accA += sa * w;
        accW += w;
    }
    float invW = 1.0 / max(accW, 1e-5);
    vec3 blurPremul = accRgb * invW;
    float blurA = clamp(accA * invW, 0.0, 1.0);
    float sCurve = t * t * (3.0 - 2.0 * t);
    float fade = 1.0 - sCurve;
    float outA = clamp(blurA * fade, 0.0, 1.0);
    vec3 straight = blurA > 1e-4 ? clamp(blurPremul / blurA, 0.0, 1.0) : vec3(0.0);
    float hiGlow = sk_smoothstep(highlightThreshold, 1.0, dot(straight, vec3(0.299, 0.587, 0.114)));
    straight = clamp(straight * (1.0 + 0.35 * highlightBoost * hiGlow * peak), 0.0, 1.0);
    vec3 outPremul = min(straight * outA, vec3(outA));
    return vec4(vec3(outPremul), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    maxRadius = p_maxRadius;
    irisShape = p_irisShape;
    highlightBoost = p_highlightBoost;
    highlightThreshold = p_highlightThreshold;
    rotation = degrees(p_rotation);
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
