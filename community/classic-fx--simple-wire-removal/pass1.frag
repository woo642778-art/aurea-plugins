// Wire Removal - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Classic FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
vec2 pointA;
vec2 pointB;
float removalStyle;
float thickness;
float slope;
float mirrorBlend;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }









float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec4 ev(vec2 p) { return sk_image(clamp(p, vec2(0.5), size - 0.5)); }
vec4 sk_main(vec2 coord) {
    vec2 a = pointA * size;
    vec2 v = pointB * size - a;
    float L = max(length(v), 1.0);
    vec2 u = v / L;
    vec2 n = vec2(-u.y, u.x);
    float t = dot(coord - a, u);
    float d = dot(coord - a, n);
    float hw = max(thickness * pxu() * 0.5, 0.5);
    float soft = hw * slope * 2.0 + 1.0;
    float w = 1.0 - sk_smoothstep(hw, hw + soft, abs(d));
    w *= sk_smoothstep(-soft, 0.0, t) * sk_smoothstep(L + soft, L, t);
    vec4 src = sk_image(coord);
    if (w <= 0.0) return src;
    vec4 fix = vec4(0);
    float e = hw + soft;
    if (removalStyle > 1.5) {
        float sx = abs(n.x) > 0.15 ? 2.0 * e / abs(n.x) : 2.0 * e / 0.15;
        fix = ev(coord + vec2(sign(n.x + 1e-4) * (d >= 0.0 ? 1.0 : -1.0) * sx, 0.0));
    } else if (removalStyle > 0.5) {
        fix = ev(coord + n * (d >= 0.0 ? 1.0 : -1.0) * 2.0 * e);
    } else {
        vec4 up = ev(coord + n * (e - d));
        vec4 dn = ev(coord - n * (e + d));
        fix = mix(dn, up, clamp((d + e) / (2.0 * e), 0.0, 1.0));
    }
    vec4 mir = ev(coord - n * 2.0 * d);
    fix = mix(fix, mix(fix, mir, 0.5), mirrorBlend);
    return mix(src, fix, w);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    pointA = p_pointA;
    pointB = p_pointB;
    removalStyle = p_removalStyle;
    thickness = p_thickness;
    slope = p_slope;
    mirrorBlend = p_mirrorBlend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
