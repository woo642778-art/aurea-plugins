// Film Scratches - ported to AUREA GLSL from SkSL.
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
float density;
float width;
float opacity;
float angle;
float jitter;
float speed;
vec4 color;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash11(float p) {
    p = fract(p * 0.1031);
    p *= p + 33.33;
    p *= p + p;
    return fract(p);
}
vec3 hash31(float p) {
    vec3 p3 = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xxy + p3.yzz) * p3.zyx);
}
float noise1(float x) {
    float i = floor(x);
    float f = fract(x);
    float u = f * f * (3.0 - 2.0 * f);
    return mix(hash11(i), hash11(i + 1.0), u);
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    vec3 rgb = vec3(src.rgb) / a;
    vec2 safeSize = max(size, vec2(1.0));
    vec2 c = coord - 0.5 * safeSize;
    float rad = radians(angle);
    float ca = cos(rad);
    float sa = sin(rad);
    vec2 rot = vec2(ca * c.x + sa * c.y, -sa * c.x + ca * c.y);
    float rx = rot.x + 0.5 * safeSize.x;
    float ryNorm = rot.y / safeSize.y + 0.5;
    float px = max(pxu(), 0.001);
    float baseW = max(width, 0.4) * px;
    float dens = clamp(density, 0.0, 1.0);
    float jit = clamp(jitter, 0.0, 1.0);
    float spd = max(speed, 0.0);
    float frame = spd > 0.001 ? floor(time * 24.0 * spd) : 0.0;
    float brightMask = 0.0;
    float darkMask = 0.0;
    for (int i = 0; i < 22; i++) {
        float fi = float(i);
        if (fi / 22.0 >= dens) break;
        vec3 hStatic = hash31(fi * 17.31 + 3.7);
        float life = mix(0.35, 1.65, hStatic.x);
        float tTrack = time * spd + hStatic.y * 12.0;
        float epoch = floor(tTrack / life);
        float age = fract(tTrack / life);
        float env = sk_smoothstep(0.0, 0.07, age) * (1.0 - sk_smoothstep(0.8, 0.94, age));
        if (env <= 0.001) continue;
        float seedId = fi * 53.17 + epoch * 19.73 + 1.9;
        vec3 h1 = hash31(seedId);
        vec3 h2 = hash31(seedId + 41.3);
        float fJit = (hash11(frame * 1.37 + fi * 11.7) - 0.5) * 2.0;
        float fFlick = mix(0.7, 1.0, hash11(frame * 2.13 + fi * 7.3));
        float weave = (sin(ryNorm * mix(4.0, 11.0, h1.y) + h2.x * 6.283) * 0.0075 + sin(ryNorm * 23.0 + h2.y * 6.283) * 0.0022) * jit;
        float xNorm = mix(0.04, 0.96, h1.x) + weave + fJit * 0.008 * jit;
        float xPx = xNorm * safeSize.x;
        float dx = abs(rx - xPx);
        float wPx = max(baseW * mix(0.5, 1.75, h1.z), 1.15 * px);
        float aa = max(0.85 * px, wPx * 0.45);
        float coreLine = 1.0 - sk_smoothstep(max(wPx * 0.35, 0.0), wPx + aa, dx);
        float haloLine = (1.0 - sk_smoothstep(wPx * 0.5, wPx * 2.6 + aa, dx)) * 0.28;
        float line = max(coreLine, haloLine);
        if (line <= 0.001) continue;
        float isFull = step(0.4, h2.z);
        float y0 = isFull > 0.5 ? -0.1 : mix(-0.05, 0.5, h2.x);
        float yLen = isFull > 0.5 ? 1.2 : mix(0.28, 0.8, h2.y);
        float y1 = y0 + yLen;
        float yFade = sk_smoothstep(y0, y0 + 0.08, ryNorm) * (1.0 - sk_smoothstep(y1 - 0.08, y1, ryNorm));
        float scrape = mix(0.62, 1.0, noise1(ryNorm * 18.0 + seedId * 3.1));
        float strength = line * yFade * env * fFlick * scrape * mix(0.62, 1.0, hStatic.z);
        if (hash11(seedId + 97.3) < 0.38) {
            darkMask = max(darkMask, strength);
        } else {
            brightMask = max(brightMask, strength);
        }
    }
    float op = clamp(opacity, 0.0, 1.0);
    vec3 brightCol = vec3(color.rgb);
    vec3 darkCol = brightCol * 0.08;
    vec3 outRgb = mix(rgb, darkCol, darkMask * op * 0.92);
    outRgb = mix(outRgb, brightCol, brightMask * op);
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    density = p_density;
    width = p_width;
    opacity = p_opacity;
    angle = degrees(p_angle);
    jitter = p_jitter;
    speed = p_speed;
    color = p_color;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
