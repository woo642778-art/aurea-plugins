// Color Grade Panel - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion team (Compositor FX). Licence: CC BY 4.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float temperature;
float tint;
float exposure;
float contrast;
float highlights;
float shadows;
float whites;
float blacks;
float saturation;
float vibrance;
float fadedFilm;
vec4 shadowTint;
vec4 highlightTint;
float tintBalance;
float tintStrength;
float vignette;
float vignetteMidpoint;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }



















vec3 unp(vec4 c) { return vec3(c.rgb) / max(float(c.a), 0.0001); }

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    if (src.a <= 0.0) return vec4(0.0);
    vec3 c = unp(src);
    vec3 W = vec3(0.2126, 0.7152, 0.0722);
    c *= exp2(exposure);
    c *= vec3(1.0 + temperature * 0.002, 1.0, 1.0 - temperature * 0.002) * vec3(1.0 + tint * 0.001, 1.0 - tint * 0.002, 1.0 + tint * 0.001) * 1.0;
    c = (c - 0.45) * (1.0 + contrast / 100.0) + 0.45;
    float l = clamp(dot(c, W), 0.0, 1.0);
    c += highlights / 100.0 * 0.25 * sk_smoothstep(0.45, 1.0, l);
    c += shadows / 100.0 * 0.25 * (1.0 - sk_smoothstep(0.0, 0.55, l));
    c += whites / 100.0 * 0.2 * sk_smoothstep(0.7, 1.0, l);
    c += blacks / 100.0 * 0.2 * (1.0 - sk_smoothstep(0.0, 0.3, l));
    c = c * (1.0 - fadedFilm * 0.0025) + fadedFilm * 0.0012;
    l = dot(c, W);
    c = l + (c - l) * saturation / 100.0;
    float sat = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    c = l + (c - l) * (1.0 + vibrance / 100.0 * (1.0 - clamp(sat, 0.0, 1.0)));
    l = clamp(dot(c, W), 0.0, 1.0);
    float bal = tintBalance / 200.0;
    float ws = 1.0 - sk_smoothstep(0.0, 0.5 + bal, l);
    float wh = sk_smoothstep(0.5 + bal, 1.0, l);
    c += (vec3(shadowTint.rgb) - 0.5) * ws * tintStrength + (vec3(highlightTint.rgb) - 0.5) * wh * tintStrength;
    vec2 q = (coord / size - 0.5) * 2.0;
    float vd = length(q) / 1.4142;
    c *= 1.0 + vignette / 100.0 * sk_smoothstep(vignetteMidpoint * 0.8, vignetteMidpoint * 0.8 + 0.6, vd);
    return vec4(vec3(clamp(c, 0.0, 1.0) * float(src.a)), src.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    temperature = p_temperature;
    tint = p_tint;
    exposure = p_exposure;
    contrast = p_contrast;
    highlights = p_highlights;
    shadows = p_shadows;
    whites = p_whites;
    blacks = p_blacks;
    saturation = p_saturation;
    vibrance = p_vibrance;
    fadedFilm = p_fadedFilm;
    shadowTint = p_shadowTint;
    highlightTint = p_highlightTint;
    tintBalance = p_tintBalance;
    tintStrength = p_tintStrength;
    vignette = p_vignette;
    vignetteMidpoint = p_vignetteMidpoint;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
