// Transform Warp - ported to AUREA GLSL from SkSL.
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
float scaleX;
float scaleY;
float rotation;
float shearX;
vec2 pivot;
float wrap;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











vec4 sk_main(vec2 coord) {
    vec2 s = max(size, vec2(1.0));
    vec2 c = pivot * s;
    vec2 d = coord - c - vec2(shiftX, shiftY) * s;
    float a = radians(rotation);
    float cs = cos(a);
    float sn = sin(a);
    vec2 u = vec2(cs * d.x + sn * d.y, -sn * d.x + cs * d.y);
    vec2 v = vec2(u.x - shearX * u.y, u.y);
    float sx = max(scaleX, 0.001);
    float sy = max(scaleY, 0.001);
    vec2 p = c + vec2(v.x / sx, v.y / sy);
    if (wrap < 0.5) {
        float aaX = max(length(vec2(cs + shearX * sn, sn - shearX * cs)) / sx, 1.0);
        float aaY = max(1.0 / sy, 1.0);
        vec2 aa = vec2(aaX, aaY);
        vec2 mask = sk_smoothstep(-aa * 0.5, aa * 0.5, p) * sk_smoothstep(-aa * 0.5, aa * 0.5, s - p);
        float m = mask.x * mask.y;
        if (m <= 0.0) {
            return vec4(0.0);
        }
        return sk_image(clamp(p, vec2(0.5), s - 0.5)) * float(m);
    } else if (wrap < 1.5) {
        return sk_image(clamp(p, vec2(0.5), s - 0.5));
    } else if (wrap < 2.5) {
        return sk_image(clamp(fract(p / s) * s, vec2(0.5), s - 0.5));
    } else {
        vec2 mp = mod(p / s, 2.0);
        vec2 rp = 1.0 - abs(mp - 1.0);
        return sk_image(clamp(rp * s, vec2(0.5), s - 0.5));
    }
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    shiftX = p_shiftX;
    shiftY = p_shiftY;
    scaleX = p_scaleX;
    scaleY = p_scaleY;
    rotation = degrees(p_rotation);
    shearX = p_shearX;
    pivot = p_pivot;
    wrap = p_wrap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
