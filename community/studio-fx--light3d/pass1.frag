// 3D Surface Light - ported to AUREA GLSL from SkSL.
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
float bumpSmooth;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float imgLuma(vec2 p, vec2 maxC) {
    vec4 c = vec4(sk_image(clamp(p, vec2(0.5), maxC)));
    float a = clamp(c.a, 0.0, 1.0);
    vec3 rgb = a > 1e-5 ? clamp(c.rgb / a, 0.0, 1.0) : vec3(0.0);
    return dot(rgb, vec3(0.2126, 0.7152, 0.0722)) * a;
}

vec4 sk_main(vec2 coord) {
    vec2 maxC = max(size - vec2(0.5), vec2(0.5));
    float rPx = bumpSmooth * pxu();
    if (rPx < 0.05) {
        float l = imgLuma(coord, maxC);
        return vec4(l, l, l, 1.0);
    }
    float st = rPx / 4.0;
    float acc = 0.0;
    float wSum = 0.0;
    for (int i = -6; i <= 6; i++) {
        float fi = float(i);
        float w = exp(-0.11 * fi * fi);
        acc += imgLuma(coord + vec2(fi * st, 0.0), maxC) * w;
        wSum += w;
    }
    float l = clamp(acc / max(wSum, 1e-5), 0.0, 1.0);
    return vec4(l, l, l, 1.0);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    bumpSmooth = p_bumpSmooth;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    return clamp(r, 0.0, 1.0);
}
