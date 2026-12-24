// Copper Etching - ported to AUREA GLSL from SkSL.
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
float lineFrequency;
float angle;
float waveAmount;
float waveScale;
float contrast;
vec4 inkColor;
vec4 paperColor;
float colorTint;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }












float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

float luma(vec3 c) {
    return dot(c, vec3(0.299, 0.587, 0.114));
}

float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 39.21);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float sc = max(pxu(), 1e-4);
    float sp = max(sc / max(lineFrequency, 0.01), 1.6);
    float sStep = max(sp * 0.35, 0.75);

    vec3 c0 = origRgb;
    vec3 cL = toRgb(sk_image(clamp(coord - vec2(sStep, 0.0), vec2(0.5), maxP)));
    vec3 cR = toRgb(sk_image(clamp(coord + vec2(sStep, 0.0), vec2(0.5), maxP)));
    vec3 cU = toRgb(sk_image(clamp(coord - vec2(0.0, sStep), vec2(0.5), maxP)));
    vec3 cD = toRgb(sk_image(clamp(coord + vec2(0.0, sStep), vec2(0.5), maxP)));
    vec3 smoothRgb = (c0 * 2.0 + cL + cR + cU + cD) / 6.0;

    float lum = clamp((luma(smoothRgb) - 0.5) * contrast + 0.5, 0.0, 1.0);
    float darkness = clamp(1.0 - lum, 0.0, 1.0);

    float rad = radians(angle);
    float cs = cos(rad);
    float sn = sin(rad);
    vec2 centered = coord - size * 0.5;
    float u = centered.x * cs + centered.y * sn;
    float v = -centered.x * sn + centered.y * cs;

    float wl = max(waveScale * sc, 4.0);
    float wPhase = (u / wl) * 6.2831853;
    float vDrift = (v / (wl * 2.4)) * 6.2831853;
    float wave = sin(wPhase + 0.45 * sin(vDrift)) * 0.72 + sin(wPhase * 0.43 - vDrift * 0.65) * 0.28;
    float lumBend = (lum - 0.5) * 0.38 * sp;
    float vMod = v + wave * waveAmount * sp + lumBend;

    float grooveCoord = vMod / sp;
    float dist = abs(fract(grooveCoord) - 0.5) * 2.0;

    float burinJitter = (vnoise(vec2(u / max(sp * 4.5, 2.0), grooveCoord * 0.85)) - 0.5) * 0.07;
    float width = clamp(sk_pow(max(darkness, 1e-5), 0.90) * 1.06 + burinJitter, 0.0, 1.05);
    float aa = clamp(1.5 / sp, 0.04, 0.38);
    float ink = 1.0 - sk_smoothstep(width - aa, width + aa, dist);
    ink = max(ink, sk_smoothstep(0.92, 0.99, darkness));
    ink *= sk_smoothstep(0.02, 0.09, darkness);

    float paperTex = vnoise(coord / max(sc * 2.8, 0.5));
    vec3 paper = clamp(vec3(paperColor.rgb) * (0.96 + 0.07 * paperTex), 0.0, 1.0);
    vec3 inkCol = mix(vec3(inkColor.rgb), clamp(smoothRgb * 0.55, 0.0, 1.0), colorTint * 0.75);
    vec3 paperTinted = mix(paper, clamp(paper * mix(vec3(1.0), smoothRgb * 1.15, 0.55), 0.0, 1.0), colorTint * 0.45);
    vec3 etched = mix(paperTinted, inkCol, clamp(ink, 0.0, 1.0));

    vec3 res = mix(origRgb, etched, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * origA), float(clamp(origA, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    lineFrequency = p_lineFrequency;
    angle = degrees(p_angle);
    waveAmount = p_waveAmount;
    waveScale = p_waveScale;
    contrast = p_contrast;
    inkColor = p_inkColor;
    paperColor = p_paperColor;
    colorTint = p_colorTint;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
