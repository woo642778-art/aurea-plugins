// Edge Lightning - ported to AUREA GLSL from SkSL.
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
vec4 sk_edgeField(vec2 p) { return textureLod(t0_edgeField, p / aurea.region.zw, 0.0); }
vec4 sk_edgePeak(vec2 p) { return textureLod(t0_edgePeak, p / aurea.region.zw, 0.0); }
vec2 size;
float time;
float arcLength;
float density;
float jaggedness;
float width;
float brightness;
float speed;
float seed;
vec4 color;
float sk_pow(float x, float y) { return x <= 0.0 ? 0.0 : x == 1.0 ? 1.0 : min(pow(x, y), 1e18); }
vec2 sk_pow(vec2 x, vec2 y) { return vec2(sk_pow(x.x, y.x), sk_pow(x.y, y.y)); }
vec3 sk_pow(vec3 x, vec3 y) { return vec3(sk_pow(x.xy, y.xy), sk_pow(x.z, y.z)); }
vec4 sk_pow(vec4 x, vec4 y) { return vec4(sk_pow(x.xy, y.xy), sk_pow(x.zw, y.zw)); }














float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }
float hash1(float n) {
    return fract(sin(n * 127.1 + 311.7) * 43758.5453123);
}
float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.53);
    return fract(p.x * p.y);
}
float sharpNoise(float x) {
    float i = floor(x);
    float f = fract(x);
    return mix(hash1(i), hash1(i + 1.0), f) * 2.0 - 1.0;
}
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 ab = b - a;
    float denom = max(dot(ab, ab), 1e-4);
    float t = clamp(dot(p - a, ab) / denom, 0.0, 1.0);
    return length(p - (a + ab * t));
}
vec4 sk_main(vec2 coord) {
    vec4 src = sk_image(coord);
    float dens = clamp(density, 0.0, 1.0);
    if (dens < 0.001 || brightness < 0.001) {
        return src;
    }
    float len = max(arcLength * pxu(), 6.0);
    float baseCell = mix(86.0, 26.0, dens) * max(pxu(), 0.25);
    float cellSize = max(baseCell, len * 0.85);
    vec2 baseId = floor(coord / max(cellSize, 1.0));
    float wPx = max(width * pxu(), 0.5);
    float tSpeed = time * speed;
    float coreEnergy = 0.0;
    float glowEnergy = 0.0;
    for (int gy = -1; gy <= 1; gy++) {
        for (int gx = -1; gx <= 1; gx++) {
            vec2 id = baseId + vec2(float(gx), float(gy));
            float r1 = hash21(id + vec2(seed * 13.7, 5.3));
            float r2 = hash21(id + vec2(31.1, seed * 8.3));
            float r3 = hash21(id + vec2(seed * 4.9 + 19.7, 43.2));
            vec2 p0 = (id + vec2(0.2 + 0.6 * r1, 0.2 + 0.6 * r2)) * cellSize;
            if (p0.x >= 0.5 && p0.y >= 0.5 && p0.x <= size.x - 0.5 && p0.y <= size.y - 0.5) {
                vec4 ep = sk_edgePeak(p0);
                float eStr = float(ep.r);
                if (eStr > 0.08 && r3 <= 0.15 + 0.85 * dens) {
                    float tick = floor(tSpeed * 4.2 + r1 * 11.0);
                    float rTick1 = hash21(id + vec2(tick * 3.7, seed * 2.1));
                    float rTick2 = hash21(id + vec2(seed * 6.3, tick * 5.9 + 17.0));
                    vec2 rawNrm = vec2(float(ep.g), float(ep.b)) * 2.0 - 1.0;
                    float nLen = length(rawNrm);
                    vec2 nrm = nLen > 1e-4 ? rawNrm / nLen : vec2(cos(rTick1 * 6.2831853), sin(rTick1 * 6.2831853));
                    float spread = (rTick1 - 0.5) * 1.2;
                    float cs = cos(spread);
                    float sn = sin(spread);
                    vec2 dir = vec2(nrm.x * cs - nrm.y * sn, nrm.x * sn + nrm.y * cs);
                    vec2 perp = vec2(-dir.y, dir.x);
                    float boltLen = min(len * (0.45 + 0.65 * rTick2) * (0.65 + 0.35 * eStr), 1.12 * cellSize);
                    vec2 pEnd = p0 + dir * boltLen;
                    vec2 prev = p0;
                    float d = 1.0e6;
                    float taper = 1.0;
                    float bSeed = seed * 17.3 + r1 * 97.1 + tick * 13.7;
                    float crawl = tSpeed * 1.6 + r2 * 9.0;
                    for (int s = 1; s <= 8; s++) {
                        float t = float(s) / 8.0;
                        float zig = sharpNoise(t * 5.5 + bSeed + crawl) * 0.65 + sharpNoise(t * 13.0 + bSeed * 1.7 + crawl * 1.8) * 0.35;
                        vec2 pt = mix(p0, pEnd, t) + perp * (zig * jaggedness * boltLen * 0.6 * sqrt(t));
                        float sd = segDist(coord, prev, pt);
                        if (sd < d) {
                            d = sd;
                            taper = 1.0 - 0.72 * t;
                        }
                        prev = pt;
                    }
                    float pulse = 0.55 + 0.45 * sin(tSpeed * (6.0 + 5.0 * r2) + r1 * 19.0);
                    float wTap = max(wPx * taper, 0.4);
                    float gTap = max(wPx * 5.5, 1.5);
                    float rootSpark = exp(-length(coord - p0) / max(wPx * 4.5, 2.0)) * 0.55;
                    coreEnergy += (exp(-sk_pow(max(d / wTap, 1e-5), 1.65)) * taper + rootSpark * 0.5) * eStr * pulse;
                    glowEnergy += (exp(-d / max(gTap * 0.35, 0.8)) * 0.75 * taper + exp(-d / gTap) * 0.45 * taper + rootSpark) * eStr * pulse;
                }
            }
        }
    }
    vec2 clampedC = clamp(coord, vec2(0.5), max(size - vec2(0.5), vec2(0.5)));
    float localE = float(sk_edgeField(clampedC).r);
    float edgeHum = localE * (0.45 + 0.55 * sharpNoise(coord.x / max(18.0 * pxu(), 1.0) + coord.y / max(18.0 * pxu(), 1.0) + tSpeed * 5.5 + seed * 3.1));
    coreEnergy += edgeHum * 0.35;
    glowEnergy += edgeHum * 0.65;
    vec3 tint = vec3(color.rgb);
    vec3 boltRgb = (vec3(1.0) * coreEnergy * 1.45 + mix(tint, vec3(1.0), 0.3) * glowEnergy * 0.9 + tint * glowEnergy * 0.85) * brightness;
    vec3 lit = 1.0 - exp(-max(boltRgb, vec3(0.0)) * 1.15);
    float peak = max(lit.r, max(lit.g, lit.b));
    float outA = clamp(float(src.a) + peak * (1.0 - float(src.a)), 0.0, 1.0);
    vec3 outRgb = vec3(src.rgb) + lit * (1.0 - vec3(src.rgb));
    return vec4(vec3(clamp(outRgb, 0.0, outA)), float(outA));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    time = aurea.time.x;
    arcLength = p_arcLength;
    density = p_density;
    jaggedness = p_jaggedness;
    width = p_width;
    brightness = p_brightness;
    speed = p_speed;
    seed = p_seed;
    color = p_color;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
