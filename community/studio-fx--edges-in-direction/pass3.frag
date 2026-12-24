// Directional Edges - ported to AUREA GLSL from SkSL.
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
vec4 sk_preSmooth(vec2 p) { return textureLod(t0_preSmooth, p / aurea.region.zw, 0.0); }
vec2 size;
float angle;
float sharpness;
float smoothRadius;
float brightness;
float threshold;
float signedMode;
vec4 edgeColor;
float mixAmount;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }












float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 fetchSmooth(vec2 p, vec2 maxC) {
    vec4 s = vec4(sk_preSmooth(clamp(p, vec2(0.5), maxC)));
    float a = clamp(s.a, 0.0, 1.0);
    return a > 1e-5 ? clamp(s.rgb / a, 0.0, 1.0) : vec3(0.0);
}

float dirChannel(float gx, float gy, vec2 dir, float expPow) {
    vec2 g = vec2(gx, gy) * 0.25;
    float m = length(g);
    float a = abs(dot(g, dir)) / max(m, 1e-5);
    float sel = a > 1e-4 ? sk_pow(max(a, 1e-5), expPow) : 0.0;
    return m * sel;
}

vec4 sk_main(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float origA = clamp(orig.a, 0.0, 1.0);
    if (origA < 1e-5) {
        return vec4(0.0);
    }
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    float dp = max((1.0 + smoothRadius * 0.35) * pxu(), 1.0);
    vec3 tl = fetchSmooth(coord + vec2(-dp, -dp), maxC);
    vec3 tc = fetchSmooth(coord + vec2(0.0, -dp), maxC);
    vec3 tr = fetchSmooth(coord + vec2(dp, -dp), maxC);
    vec3 ml = fetchSmooth(coord + vec2(-dp, 0.0), maxC);
    vec3 mr = fetchSmooth(coord + vec2(dp, 0.0), maxC);
    vec3 bl = fetchSmooth(coord + vec2(-dp, dp), maxC);
    vec3 bc = fetchSmooth(coord + vec2(0.0, dp), maxC);
    vec3 br = fetchSmooth(coord + vec2(dp, dp), maxC);
    vec3 gx3 = -tl - 2.0 * ml - bl + tr + 2.0 * mr + br;
    vec3 gy3 = -tl - 2.0 * tc - tr + bl + 2.0 * bc + br;
    float rad = radians(angle);
    vec2 dir = vec2(cos(rad), sin(rad));
    float expPow = max(sharpness, 1.0);
    float dirMag = 0.0;
    if (signedMode > 0.5) {
        vec3 lumaW = vec3(0.299, 0.587, 0.114);
        vec2 gyVec = vec2(dot(gx3, lumaW), dot(gy3, lumaW)) * 0.25;
        float m = length(gyVec);
        float a = max(dot(gyVec, dir) / max(m, 1e-5), 0.0);
        float sel = a > 1e-4 ? sk_pow(max(a, 1e-5), expPow) : 0.0;
        dirMag = m * sel * 1.45;
    } else {
        float dR = dirChannel(gx3.r, gy3.r, dir, expPow);
        float dG = dirChannel(gx3.g, gy3.g, dir, expPow);
        float dB = dirChannel(gx3.b, gy3.b, dir, expPow);
        dirMag = sqrt(dR * dR + dG * dG + dB * dB) * 0.85;
    }
    float e = clamp(max(dirMag - threshold, 0.0) * brightness, 0.0, 1.0);
    vec3 outRgb = clamp(vec3(edgeColor.rgb) * e, 0.0, 1.0);
    vec4 res = vec4(outRgb * origA, origA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    angle = degrees(p_angle);
    sharpness = p_sharpness;
    smoothRadius = p_smoothRadius;
    brightness = p_brightness;
    threshold = p_threshold;
    signedMode = p_signedMode;
    edgeColor = p_edgeColor;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
