// Iris Defocus - ported to AUREA GLSL from SkSL.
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
float radius;
float blades;
float roundness;
float rotation;
float highlightBoost;
float ringEdge;
float aspect;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











vec2 hold(vec2 p) {
    bool fills = screen.x > -1.5 && screen.y > -1.5 && screen.x + screen.z < size.x + 1.5 && screen.y + screen.w < size.y + 1.5;
    return fills ? clamp(p, vec2(0.5), size - 0.5) : p;
}
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float rPx = radius * pxu();
    if (rPx < 0.05 || mixAmount < 0.001) {
        return vec4(orig);
    }
    float nBlades = max(floor(blades + 0.5), 3.0);
    float halfSec = 3.14159265 / nBlades;
    float sec = 2.0 * halfSec;
    float cosHalf = cos(halfSec);
    float rotRad = radians(rotation);
    float rd = clamp(roundness, 0.0, 1.0);
    float hbAmt = clamp(highlightBoost, 0.0, 1.0) * 5.2;
    float rimAmt = clamp(ringEdge, 0.0, 1.0);
    float asp = max(aspect, 0.2);
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    vec3 colSum = vec3(0.0);
    float colW = 0.0;
    float aSum = 0.0;
    float aW = 0.0;
    for (int i = 0; i < 49; i++) {
        float fi = float(i);
        float rUnit = sqrt((fi + 0.5) / 49.0);
        float theta = fi * 2.39996323;
        float localA = mod(theta + halfSec, sec) - halfSec;
        float polyR = cosHalf / max(cos(localA), 1e-4);
        float shapeR = mix(polyR, 1.0, rd);
        float rMap = rUnit * shapeR;
        float ang = theta + rotRad;
        vec2 off = vec2(cos(ang) * asp, sin(ang)) * (rMap * rPx);
        vec2 p = hold(coord + off);
        vec4 s = vec4(sk_image(p));
        float sa = clamp(s.a, 0.0, 1.0);
        vec3 sc = sa > 1e-5 ? clamp(s.rgb / sa, 0.0, 1.0) : vec3(0.0);
        float lum = dot(sc, vec3(0.2126, 0.7152, 0.0722));
        float rimW = mix(1.0, 0.35 + 1.65 * sk_smoothstep(0.55, 1.0, rUnit), rimAmt);
        float kw = shapeR * shapeR * rimW;
        float hb = exp(hbAmt * lum);
        float wc = kw * sa * hb;
        colSum += sc * wc;
        colW += wc;
        aSum += kw * sa;
        aW += kw;
    }
    float outA = aW > 1e-5 ? clamp(aSum / aW, 0.0, 1.0) : 0.0;
    vec3 outRgb = colW > 1e-5 ? clamp(colSum / colW, 0.0, 1.0) : vec3(0.0);
    vec4 res = vec4(outRgb * outA, outA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    radius = p_radius;
    blades = p_blades;
    roundness = p_roundness;
    rotation = degrees(p_rotation);
    highlightBoost = p_highlightBoost;
    ringEdge = p_ringEdge;
    aspect = p_aspect;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
