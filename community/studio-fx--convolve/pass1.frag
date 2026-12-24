// Optical Convolve - ported to AUREA GLSL from SkSL.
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
float kernelShape;
float kernelSize;
float rotation;
float highlightBoost;
float gain;
float mixAmount;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec4 wholePicture(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    float kPx = kernelSize * pxu();
    if (kPx < 0.05 || mixAmount < 0.001) {
        return vec4(orig);
    }
    float rotRad = radians(rotation);
    float cr = cos(rotRad);
    float sr = sin(rotRad);
    float hbAmt = clamp(highlightBoost, 0.0, 1.0) * 5.2;
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    vec3 colSum = vec3(0.0);
    float colW = 0.0;
    float aSum = 0.0;
    float aW = 0.0;
    for (int i = 0; i < 48; i++) {
        float fi = float(i);
        vec2 off = vec2(0.0);
        float kw = 1.0;
        if (kernelShape < 0.5) {
            float ang = fi * 0.13089969;
            float rr = mix(0.84, 0.98, mod(fi, 2.0));
            off = vec2(cos(ang), sin(ang)) * rr;
            kw = 1.0;
        } else if (kernelShape < 1.5) {
            int ray = i / 8;
            int st = i - ray * 8;
            float ang = float(ray) * 1.04719755;
            float rr = (float(st) + 0.25) / 7.25;
            off = vec2(cos(ang), sin(ang)) * rr;
            kw = exp(-1.5 * rr);
        } else if (kernelShape < 2.5) {
            float u = (fi / 47.0) * 2.0 - 1.0;
            float yj = (mod(fi, 2.0) - 0.5) * 0.05;
            off = vec2(u, yj);
            kw = exp(-2.2 * u * u);
        } else if (kernelShape < 3.5) {
            float rU = sqrt((fi + 0.5) / 48.0);
            float th = fi * 2.39996323;
            float la = mod(th + 0.78539816, 1.57079633) - 0.78539816;
            float pr = 0.70710678 / max(cos(la), 1e-4);
            off = vec2(cos(th), sin(th)) * (rU * pr);
            kw = pr * pr;
        } else if (kernelShape < 4.5) {
            float rU = sqrt((fi + 0.5) / 48.0);
            float th = fi * 2.39996323;
            float la = mod(th + 0.52359878, 1.04719755) - 0.52359878;
            float pr = 0.86602540 / max(cos(la), 1e-4);
            off = vec2(cos(th), sin(th)) * (rU * pr);
            kw = pr * pr;
        } else {
            float rU = sqrt((fi + 0.5) / 48.0);
            float th = fi * 2.39996323;
            off = vec2(cos(th), sin(th)) * rU;
            kw = exp(-2.4 * rU * rU);
        }
        vec2 rotOff = vec2(off.x * cr - off.y * sr, off.x * sr + off.y * cr) * kPx;
        vec2 p = clamp(coord + rotOff, vec2(0.5), maxC);
        vec4 s = vec4(sk_image(p));
        float sa = clamp(s.a, 0.0, 1.0);
        vec3 sc = sa > 1e-5 ? clamp(s.rgb / sa, 0.0, 1.0) : vec3(0.0);
        float lum = dot(sc, vec3(0.2126, 0.7152, 0.0722));
        float hb = exp(hbAmt * lum);
        float wc = kw * sa * hb;
        colSum += sc * wc;
        colW += wc;
        aSum += kw * sa;
        aW += kw;
    }
    float outA = aW > 1e-5 ? clamp(aSum / aW, 0.0, 1.0) : 0.0;
    vec3 outRgb = colW > 1e-5 ? clamp((colSum / colW) * gain, 0.0, 1.0) : vec3(0.0);
    vec4 res = vec4(outRgb * outA, outA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    kernelShape = p_kernelShape;
    kernelSize = p_kernelSize;
    rotation = degrees(p_rotation);
    highlightBoost = p_highlightBoost;
    gain = p_gain;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
