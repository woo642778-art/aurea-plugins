// Three-Strip Vintage - ported to AUREA GLSL from SkSL.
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
float amount;
float dyeStrength;
float saturation;
float contrast;
float warmth;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }






vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    float a = float(src.a);
    vec3 c = clamp(vec3(src.rgb) / max(a, 1e-5), 0.0, 1.0);
    float rMat = clamp(c.r - 0.5 * (c.g + c.b), 0.0, 1.0);
    float gMat = clamp(c.g - 0.5 * (c.r + c.b), 0.0, 1.0);
    float bMat = clamp(c.b - 0.5 * (c.r + c.g), 0.0, 1.0);
    vec3 cyanDye = vec3(1.0 - rMat * 0.35, 1.0, 1.0);
    vec3 magDye = vec3(1.0, 1.0 - gMat * 0.25, 1.0 - gMat * 0.12);
    vec3 yelDye = vec3(1.0, 1.0 - bMat * 0.08, 1.0 - bMat * 0.30);
    vec3 dye = vec3(
        c.r * 1.12 - c.g * 0.06 - c.b * 0.06,
        c.g * 1.08 - c.r * 0.08 + c.b * 0.02,
        c.b * 1.05 - c.r * 0.10 + c.g * 0.04
    );
    dye = clamp(dye * cyanDye * magDye * yelDye, 0.0, 1.0);
    vec3 film = mix(c, dye, clamp(dyeStrength, 0.0, 1.5));
    float l = dot(film, vec3(0.2126, 0.7152, 0.0722));
    film = clamp(mix(vec3(l), film, max(saturation, 0.0)), 0.0, 1.0);
    film = clamp((film - 0.5) * contrast + 0.5, 0.0, 1.0);
    vec3 scurve = film * film * (3.0 - 2.0 * film);
    film = mix(film, scurve, 0.2);
    float hi = sk_smoothstep(0.45, 1.0, l);
    film = clamp(film + vec3(warmth * 0.18, warmth * 0.08, -warmth * 0.14) * hi, 0.0, 1.0);
    vec3 rgb = mix(c, film, clamp(amount, 0.0, 1.0));
    return vec4(vec3(rgb * a), src.a);
}

vec4 aurea_main(vec2 uv) {
    amount = p_amount;
    dyeStrength = p_dyeStrength;
    saturation = p_saturation;
    contrast = p_contrast;
    warmth = p_warmth;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
