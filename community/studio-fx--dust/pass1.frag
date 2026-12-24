// Film Dust - ported to AUREA GLSL from SkSL.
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
float time;
float density;
float dustSize;
float hairAmount;
float opacity;
vec4 color;
float darkDust;
float speed;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }











float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
vec3 hash32(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yxz + 33.33);
    return fract((p3.xxy + p3.yzz) * p3.zyx);
}
vec2 speckLayer(vec2 coord, float cellPx, float prob, float minR, float maxR, float px, float tOff) {
    vec2 cid = floor(coord / cellPx);
    vec2 hKey = cid + vec2(tOff * 19.7, tOff * 43.3);
    vec3 h1 = hash32(hKey);
    if (h1.x > prob) return vec2(0.0);
    vec3 h2 = hash32(hKey + vec2(71.3, 29.1));
    vec2 center = (cid + 0.18 + 0.64 * h1.yz) * cellPx;
    vec2 d = coord - center;
    float ang = h2.x * 6.2831853;
    float ca = cos(ang);
    float sa = sin(ang);
    vec2 ld = vec2(ca * d.x + sa * d.y, -sa * d.x + ca * d.y);
    float stretch = mix(0.55, 1.55, h2.y);
    ld.x *= stretch;
    float dist = length(ld);
    float theta = (abs(ld.x) + abs(ld.y)) > 1e-5 ? atan(ld.y, ld.x) : 0.0;
    float wobble = 1.0 + 0.28 * cos(2.0 * theta + h2.z * 6.283) + 0.18 * cos(3.0 * theta + h1.y * 9.42) + 0.12 * cos(5.0 * theta + h1.z * 6.283);
    float rad = mix(minR, maxR, h2.z) * max(wobble, 0.38);
    float aa = max(0.8 * px, rad * 0.22);
    float mask = (1.0 - sk_smoothstep(max(rad - aa, 0.0), rad + aa, dist)) * mix(0.65, 1.0, h2.y);
    float isDark = darkDust >= 0.5 ? 1.0 : step(0.7, h2.x);
    return vec2(mask * (1.0 - isDark), mask * isDark);
}
vec2 hairLayer(vec2 coord, float cellPx, float prob, float thickPx, float px, float tOff) {
    vec2 base = floor(coord / cellPx);
    vec2 best = vec2(0.0);
    for (int gy = -1; gy <= 1; gy++) {
        for (int gx = -1; gx <= 1; gx++) {
            vec2 cid = base + vec2(float(gx), float(gy));
            vec2 hKey = cid + vec2(tOff * 31.1, tOff * 67.7);
            vec3 h1 = hash32(hKey);
            if (h1.x > prob) continue;
            vec3 h2 = hash32(hKey + vec2(53.7, 17.9));
            vec2 center = (cid + 0.15 + 0.7 * h1.yz) * cellPx;
            float ang = h2.x * 6.2831853;
            float ca = cos(ang);
            float sa = sin(ang);
            vec2 rel = coord - center;
            float u = ca * rel.x + sa * rel.y;
            float v = -sa * rel.x + ca * rel.y;
            float halfL = cellPx * mix(0.24, 0.56, h2.y);
            float curv = (h2.z - 0.5) * 2.6 / max(cellPx, 1.0);
            float wiggle = (h1.y - 0.5) * cellPx * 0.06;
            float vOff = curv * u * u + wiggle * sin(u * 5.0 / max(halfL, 1.0));
            float du = max(abs(u) - halfL, 0.0);
            float dist = length(vec2(du, v - vOff));
            float tip = 1.0 - 0.5 * sk_smoothstep(halfL * 0.45, halfL, abs(u));
            float w = max(thickPx * tip, 1.0 * px);
            float aa = max(0.8 * px, w * 0.4);
            float m = (1.0 - sk_smoothstep(max(w - aa, 0.0), w + aa, dist)) * mix(0.68, 1.0, h1.z);
            float isDark = darkDust >= 0.5 ? 1.0 : step(0.65, h1.z);
            best = max(best, vec2(m * (1.0 - isDark), m * isDark));
        }
    }
    return best;
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float a = float(src.a);
    if (a <= 1e-5) return vec4(0.0);
    vec3 rgb = vec3(src.rgb) / a;
    float px = max(pxu(), 0.001);
    float ds = clamp(dustSize, 0.3, 4.0);
    float sPx = px * ds;
    float dens = clamp(density, 0.0, 1.0);
    float frame = speed > 0.01 ? floor(time * speed) : 0.0;
    float t1 = frame + seed * 11.3;
    float t2 = floor(frame * 0.5) + seed * 17.9;
    float cellFine = max(42.0 * px * sqrt(ds), 8.0 * px);
    float cellMed = max(92.0 * px * sqrt(ds), 18.0 * px);
    float cellHair = max(145.0 * px * sqrt(ds), 28.0 * px);
    vec2 m1 = speckLayer(coord, cellFine, dens * 0.52, 1.6 * sPx, 4.6 * sPx, px, t1);
    vec2 m2 = speckLayer(coord + vec2(cellFine * 0.47, cellFine * 0.61), cellFine * 1.27, dens * 0.4, 2.0 * sPx, 5.8 * sPx, px, t1 + 3.7);
    vec2 m3 = speckLayer(coord + vec2(19.0 * px, 37.0 * px), cellMed, dens * 0.44, 4.2 * sPx, 11.5 * sPx, px, t1 + 9.1);
    vec2 mHair = hairAmount > 0.001 ? hairLayer(coord, cellHair, clamp(hairAmount, 0.0, 1.0) * 0.5, 1.55 * sPx, px, t2) : vec2(0.0);
    vec2 mask = clamp(max(max(m1, m2), max(m3, mHair)), 0.0, 1.0);
    float op = clamp(opacity, 0.0, 1.0);
    vec3 lightCol = vec3(color.rgb);
    vec3 darkCol = lightCol * 0.12;
    vec3 outRgb = mix(rgb, darkCol, mask.y * op);
    outRgb = mix(outRgb, lightCol, mask.x * op);
    return vec4(vec3(clamp(outRgb, 0.0, 1.0) * a), float(a));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    time = aurea.time.x;
    density = p_density;
    dustSize = p_dustSize;
    hairAmount = p_hairAmount;
    opacity = p_opacity;
    color = p_color;
    darkDust = p_darkDust;
    speed = p_speed;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
