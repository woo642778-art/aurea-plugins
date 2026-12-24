// Curved Motion Blur - ported to AUREA GLSL from SkSL.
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
float shiftX;
float shiftY;
float zoom;
float rotate;
float curveBend;
vec2 center;
float wrapMode;
float mixAmount;
vec4 sampleWrapped(vec2 p, vec2 sz, vec2 maxC, float mode) {
    if (mode > 2.5) {
        if (p.x < 0.0 || p.x > sz.x || p.y < 0.0 || p.y > sz.y) {
            return vec4(0.0);
        }
        return vec4(sk_image(clamp(p, vec2(0.5), maxC)));
    }
    if (mode > 1.5) {
        return vec4(sk_image(clamp(p, vec2(0.5), maxC)));
    }
    vec2 uv = p / max(sz, vec2(1.0));
    if (mode > 0.5) {
        vec2 tuv = fract(uv);
        return vec4(sk_image(clamp(tuv * sz, vec2(0.5), maxC)));
    }
    vec2 m = mod(uv, 2.0);
    vec2 ruv = vec2(m.x > 1.0 ? 2.0 - m.x : m.x, m.y > 1.0 ? 2.0 - m.y : m.y);
    return vec4(sk_image(clamp(ruv * sz, vec2(0.5), maxC)));
}

vec4 wholePicture(vec2 coord) {
    vec4 orig = vec4(sk_image(coord));
    if (mixAmount < 0.001) {
        return vec4(orig);
    }
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    vec2 cPx = center * size;
    vec2 rel = coord - cPx;
    vec2 shiftVec = vec2(shiftX * size.x, shiftY * size.y);
    float shiftLen = length(shiftVec);
    float minSide = max(min(size.x, size.y), 1.0);
    vec2 perp = shiftLen > 1e-3 ? vec2(-shiftVec.y, shiftVec.x) / shiftLen : vec2(0.0, 1.0);
    float bendScale = max(shiftLen, 0.25 * minSide);
    float rotRad = radians(rotate);
    vec4 acc = vec4(0.0);
    float wSum = 0.0;
    for (int i = 0; i < 25; i++) {
        float t = float(i) / 24.0 - 0.5;
        float ang = rotRad * t;
        float sc = exp(-zoom * t);
        float ca = cos(ang);
        float sa = sin(ang);
        vec2 rotRel = vec2(rel.x * ca - rel.y * sa, rel.x * sa + rel.y * ca) * sc;
        vec2 arc = perp * (curveBend * bendScale * (4.0 * t * t - 0.333333));
        vec2 p = cPx + rotRel + shiftVec * t + arc;
        float w = 1.0 - 0.22 * (2.0 * t) * (2.0 * t);
        acc += sampleWrapped(p, size, maxC, wrapMode) * w;
        wSum += w;
    }
    vec4 avg = acc / max(wSum, 1e-5);
    float outA = clamp(avg.a, 0.0, 1.0);
    vec3 outRgb = clamp(avg.rgb, vec3(0.0), vec3(outA));
    vec4 res = vec4(outRgb, outA);
    return vec4(mix(orig, res, clamp(mixAmount, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    shiftX = p_shiftX;
    shiftY = p_shiftY;
    zoom = p_zoom;
    rotate = degrees(p_rotate);
    curveBend = p_curveBend;
    center = p_center;
    wrapMode = p_wrapMode;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
