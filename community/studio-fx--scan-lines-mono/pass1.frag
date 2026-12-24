// Mono Scan Lines - ported to AUREA GLSL from SkSL.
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
float time;
float lineSpacing;
float sharpness;
float scanDepth;
vec4 phosphorColor;
float phosphorBloom;
float contrast;
float angle;
float scrollSpeed;
float blend;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }













float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

float lumaOf(vec4 c) {
    float a = max(float(c.a), 1e-4);
    vec3 rgb = clamp(vec3(c.rgb) / a, 0.0, 1.0);
    return dot(rgb, vec3(0.2126, 0.7152, 0.0722));
}

vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = clamp(float(src.a), 0.0, 1.0);
    if (a <= 1e-4) return vec4(0.0);

    vec2 safeSz = max(size, vec2(1.0));
    float rad = radians(angle);
    vec2 dir = vec2(cos(rad), sin(rad));
    vec2 perp = vec2(-dir.y, dir.x);
    float period = max(lineSpacing * pxu(), 2.0);
    float p = dot(coord, perp) / period + time * scrollSpeed;
    float d = abs(fract(p) - 0.5) * 2.0;

    float lCenter = lumaOf(src);
    float bloom = clamp(phosphorBloom, 0.0, 1.0);
    float lBloom = lCenter;
    if (bloom > 0.005) {
        float tapOff = period * 0.65;
        float lPrev = lumaOf(sk_image(clamp(coord - dir * tapOff, vec2(0.5), safeSz - 0.5)));
        float lNext = lumaOf(sk_image(clamp(coord + dir * tapOff, vec2(0.5), safeSz - 0.5)));
        lBloom = lCenter * 0.5 + (lPrev + lNext) * 0.25;
    }

    float lC = clamp((lCenter - 0.5) * contrast + 0.5, 0.0, 1.0);
    float lBC = clamp((lBloom - 0.5) * contrast + 0.5, 0.0, 1.0);
    float sharp = clamp(sharpness, 0.0, 1.0);
    float beamW = mix(0.28, 0.92, lC) * mix(1.05, 0.68, sharp);
    float edgeSoft = max(0.06, (1.0 - sharp) * 0.45);
    float lineMask = 1.0 - sk_smoothstep(beamW - edgeSoft, beamW + edgeSoft, d);
    float modVal = mix(1.0, lineMask, clamp(scanDepth, 0.0, 1.0));

    float intensity = lC * (0.25 + 0.95 * modVal) + lBC * lBC * bloom * (0.24 + 0.42 * modVal);
    float pa = max(float(phosphorColor.a), 1e-4);
    vec3 pRgb = clamp(vec3(phosphorColor.rgb) / pa, 0.0, 1.0);
    float hotCore = sk_smoothstep(0.68, 1.25, intensity) * (0.25 + 0.45 * bloom);
    vec3 monoRgb = clamp(mix(pRgb * intensity, vec3(1.0), hotCore), 0.0, 1.0);
    vec4 mono = vec4(vec3(monoRgb * a), float(a));
    return mix(src, mono, float(clamp(blend, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    lineSpacing = p_lineSpacing;
    sharpness = p_sharpness;
    scanDepth = p_scanDepth;
    phosphorColor = p_phosphorColor;
    phosphorBloom = p_phosphorBloom;
    contrast = p_contrast;
    angle = degrees(p_angle);
    scrollSpeed = p_scrollSpeed;
    blend = p_blend;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
