// Chroma Blur - ported to AUREA GLSL from SkSL.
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
vec4 sk_soft(vec2 p) { return textureLod(t0_soft, p / aurea.region.zw, 0.0); }
float radius;
float saturation;
float amount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }





vec3 rgb2ycbcr(vec3 c) {
    float y = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float cb = (c.b - y) / 1.8556;
    float cr = (c.r - y) / 1.5748;
    return vec3(y, cb, cr);
}
vec3 ycbcr2rgb(vec3 ycc) {
    float r = ycc.x + 1.5748 * ycc.z;
    float g = ycc.x - 0.187324 * ycc.y - 0.468124 * ycc.z;
    float b = ycc.x + 1.8556 * ycc.y;
    return clamp(vec3(r, g, b), 0.0, 1.0);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float sa = float(src.a);
    if (sa <= 1e-4) {
        return vec4(0.0);
    }
    vec4 bl = sk_soft(coord);
    float ba = float(bl.a);
    vec3 sharpRgb = vec3(src.rgb) / sa;
    vec3 softRaw = ba > 1e-4 ? vec3(bl.rgb) / ba : sharpRgb;
    float rMix = sk_smoothstep(0.0, 1.5, max(radius, 0.0));
    vec3 softRgb = mix(sharpRgb, softRaw, rMix);
    vec3 yccSharp = rgb2ycbcr(sharpRgb);
    vec3 yccSoft = rgb2ycbcr(softRgb);
    vec3 merged = vec3(yccSharp.x, yccSoft.y * saturation, yccSoft.z * saturation);
    vec3 chromaRgb = ycbcr2rgb(merged);
    vec3 finalRgb = mix(sharpRgb, chromaRgb, clamp(amount, 0.0, 1.0));
    return vec4(vec3(clamp(finalRgb, 0.0, 1.0) * sa), src.a);
}

vec4 aurea_main(vec2 uv) {
    radius = p_radius;
    saturation = p_saturation;
    amount = p_amount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
