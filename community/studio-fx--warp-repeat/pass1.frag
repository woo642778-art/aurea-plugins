// Echo Warp - ported to AUREA GLSL from SkSL.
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
float steps;
float zoomStep;
float angleStep;
float shiftX;
float shiftY;
float decay;
float hueShift;
vec2 center;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











vec3 rotateHue(vec3 col, float deg) {
    float a = radians(deg);
    float c = cos(a);
    float sn = sin(a);
    vec3 k = vec3(0.57735027);
    return col * c + cross(k, col) * sn + k * dot(k, col) * (1.0 - c);
}

vec4 sk_main(vec2 coord) {
    vec2 s = max(size, vec2(1.0));
    vec2 c = center * s;
    vec2 shiftPx = vec2(shiftX, shiftY) * s;
    vec4 acc = vec4(0.0);
    float curScale = 1.0;
    float curWeight = 1.0;
    float zStep = max(zoomStep, 0.1);
    float dec = clamp(decay, 0.05, 1.0);
    for (int i = 0; i < 16; i++) {
        float fi = float(i);
        if (fi >= steps) break;
        float a = radians(angleStep * fi);
        float cs = cos(a);
        float sn = sin(a);
        vec2 d = coord - c - shiftPx * fi;
        vec2 u = vec2(cs * d.x + sn * d.y, -sn * d.x + cs * d.y);
        float invScale = 1.0 / max(curScale, 1e-4);
        vec2 p = c + u * invScale;
        float aa = max(invScale, 1.0);
        vec2 mask = sk_smoothstep(-aa * 0.5, aa * 0.5, p) * sk_smoothstep(-aa * 0.5, aa * 0.5, s - p);
        float m = mask.x * mask.y;
        if (m > 0.0) {
            vec4 src = sk_image(clamp(p, vec2(0.5), s - 0.5)) * float(m);
            if (i > 0 && abs(hueShift) > 0.01 && src.a > float(1e-4)) {
                vec3 rgb = vec3(src.rgb) / max(float(src.a), 1e-4);
                rgb = clamp(rotateHue(rgb, hueShift * fi), 0.0, 1.0);
                src.rgb = vec3(rgb) * src.a;
            }
            vec4 layer = src * float(curWeight);
            acc = layer + acc * (float(1.0) - layer.a);
        }
        curScale *= zStep;
        curWeight *= dec;
    }
    return acc;
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    steps = p_steps;
    zoomStep = p_zoomStep;
    angleStep = degrees(p_angleStep);
    shiftX = p_shiftX;
    shiftY = p_shiftY;
    decay = p_decay;
    hueShift = degrees(p_hueShift);
    center = p_center;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
