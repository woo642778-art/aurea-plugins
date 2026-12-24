// Crosshatch Sketch - ported to AUREA GLSL from SkSL.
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
float lineSpacing;
float lineWidth;
float angle;
float handWobble;
float contourStrength;
vec4 inkColor;
vec4 paperColor;
float mixAmount;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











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
    p += dot(p, p + 43.17);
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

float hatchLayer(vec2 coord, float angRad, float spacingPx, float widthFrac, float lum, float thresh, float wobble, float seed) {
    float c = cos(angRad);
    float s = sin(angRad);
    float along = coord.x * c + coord.y * s;
    float across = -coord.x * s + coord.y * c;

    float cellY = across / max(spacingPx, 1.0);
    float wob = (vnoise(vec2(along / max(spacingPx * 5.0, 2.0), cellY * 0.55 + seed)) - 0.5) * 0.45 * wobble;
    float phase = fract(cellY + wob) - 0.5;
    float dist = abs(phase);

    float pressure = 0.78 + 0.35 * vnoise(vec2(along / max(spacingPx * 3.2, 1.5) + seed * 3.1, cellY * 0.75 + seed));
    float toneMask = sk_smoothstep(thresh + 0.07, thresh - 0.14, lum + (pressure - 0.95) * 0.12);
    float halfW = widthFrac * 0.5 * mix(0.65, 1.25, toneMask);
    float aa = max(0.75 / max(spacingPx, 1.0), 0.035);
    float stroke = 1.0 - sk_smoothstep(halfW - aa, halfW + aa, dist);
    return stroke * toneMask;
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float sc = max(pxu(), 1e-4);
    float d = max(1.35 * sc, 0.75);
    float lTL = luma(toRgb(sk_image(clamp(coord + vec2(-d, -d), vec2(0.5), maxP))));
    float lTC = luma(toRgb(sk_image(clamp(coord + vec2(0.0, -d), vec2(0.5), maxP))));
    float lTR = luma(toRgb(sk_image(clamp(coord + vec2(d, -d), vec2(0.5), maxP))));
    float lML = luma(toRgb(sk_image(clamp(coord + vec2(-d, 0.0), vec2(0.5), maxP))));
    float lMC = luma(origRgb);
    float lMR = luma(toRgb(sk_image(clamp(coord + vec2(d, 0.0), vec2(0.5), maxP))));
    float lBL = luma(toRgb(sk_image(clamp(coord + vec2(-d, d), vec2(0.5), maxP))));
    float lBC = luma(toRgb(sk_image(clamp(coord + vec2(0.0, d), vec2(0.5), maxP))));
    float lBR = luma(toRgb(sk_image(clamp(coord + vec2(d, d), vec2(0.5), maxP))));

    float smoothLum = (lTL + lTR + lBL + lBR + 2.0 * (lTC + lML + lMR + lBC) + 4.0 * lMC) / 16.0;
    float gx = -lTL - 2.0 * lML - lBL + lTR + 2.0 * lMR + lBR;
    float gy = -lTL - 2.0 * lTC - lTR + lBL + 2.0 * lBC + lBR;
    float edge = length(vec2(gx, gy)) * 0.28;
    float contour = sk_smoothstep(0.11, 0.32, edge) * contourStrength;

    float sp = max(lineSpacing * sc, 2.0);
    float baseRad = radians(angle);
    float h1 = hatchLayer(coord, baseRad, sp, lineWidth, smoothLum, 0.78, handWobble, 1.3);
    float h2 = hatchLayer(coord, baseRad + 1.5707963, sp, lineWidth, smoothLum, 0.56, handWobble, 5.7);
    float h3 = hatchLayer(coord, baseRad + 0.7853982, sp * 0.92, lineWidth * 0.95, smoothLum, 0.36, handWobble, 11.1);
    float h4 = hatchLayer(coord, baseRad - 0.7853982, sp * 0.88, lineWidth * 0.95, smoothLum, 0.18, handWobble, 19.4);

    float ink = clamp(max(max(h1, h2), max(h3, h4)) + contour * 0.85, 0.0, 1.0);
    float deepBlack = sk_smoothstep(0.08, 0.02, smoothLum) * 0.45;
    ink = clamp(max(ink, deepBlack), 0.0, 1.0);

    float paperGrain = vnoise(coord / max(sc * 2.4, 0.5));
    vec3 paper = clamp(vec3(paperColor.rgb) * (0.96 + 0.07 * paperGrain), 0.0, 1.0);
    vec3 sketch = mix(paper, vec3(inkColor.rgb), ink);

    vec3 res = mix(origRgb, sketch, mixAmount);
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
    lineSpacing = p_lineSpacing;
    lineWidth = p_lineWidth;
    angle = degrees(p_angle);
    handWobble = p_handWobble;
    contourStrength = p_contourStrength;
    inkColor = p_inkColor;
    paperColor = p_paperColor;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
