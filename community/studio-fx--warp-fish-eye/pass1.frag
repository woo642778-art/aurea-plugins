// Fisheye Warp - ported to AUREA GLSL from SkSL.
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
float amount;
float zoom;
vec2 center;
float vignette;
float wrap;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }








vec4 sampleWrapped(vec2 p) {
    vec2 s = max(size, vec2(1.0));
    if (wrap < 0.5) {
        if (p.x < -0.5 || p.x > s.x + 0.5 || p.y < -0.5 || p.y > s.y + 0.5) {
            return vec4(0.0);
        }
        vec2 mask = sk_smoothstep(-0.5, 0.5, p) * sk_smoothstep(-0.5, 0.5, s - p);
        return sk_image(clamp(p, vec2(0.5), s - 0.5)) * float(mask.x * mask.y);
    } else if (wrap < 1.5) {
        return sk_image(clamp(p, vec2(0.5), s - 0.5));
    } else if (wrap < 2.5) {
        vec2 q = fract(p / s) * s;
        return sk_image(clamp(q, vec2(0.5), s - 0.5));
    } else {
        vec2 m = mod(p / s, 2.0);
        vec2 r = 1.0 - abs(m - 1.0);
        return sk_image(clamp(r * s, vec2(0.5), s - 0.5));
    }
}

vec4 sk_main(vec2 coord) {
    vec2 c = center * size;
    float ref = max(0.5 * min(size.x, size.y), 1.0);
    vec2 rawD = (coord - c) / ref;
    vec2 d = rawD / max(zoom, 0.05);
    float r = length(d);
    float k = abs(amount) * 2.1;
    float rIn = r;
    if (k > 1e-4) {
        if (amount > 0.0) {
            float kr = min(k * r, 12.0);
            float sinhKR = 0.5 * (exp(kr) - exp(-kr));
            float sinhK = 0.5 * (exp(k) - exp(-k));
            rIn = sinhKR / max(sinhK, 1e-5);
        } else {
            float kr = k * r;
            float asinhKR = log(kr + sqrt(kr * kr + 1.0));
            float asinhK = log(k + sqrt(k * k + 1.0));
            rIn = asinhKR / max(asinhK, 1e-5);
        }
    }
    vec2 mapped = r > 1e-5 ? d * (rIn / r) : vec2(0.0);
    vec2 p = c + mapped * ref;
    vec4 col = sampleWrapped(p);
    float vig = 1.0 - clamp(vignette, 0.0, 1.0) * sk_smoothstep(0.35, 1.45, length(rawD)) * 0.85;
    col.rgb *= float(vig);
    return col;
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    amount = p_amount;
    zoom = p_zoom;
    center = p_center;
    vignette = p_vignette;
    wrap = p_wrap;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
