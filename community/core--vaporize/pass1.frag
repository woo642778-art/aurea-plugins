// Vaporize - ported to AUREA GLSL from SkSL.
// Source: AbsentMotion contributors. Licence: Apache-2.0. Changes: automatic SkSL to GLSL port, AUREA inputs.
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
float time;
float style;
float progress;
float pixelSize;
float speckSize;
float linesPerStep;
float driftAngle;
float driftDistance;
float speckLife;
float density;
float colorMode;
vec4 dustColor;
float edgeSoftness;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }

















float hash12(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float colRag(float xPx, float px) {
    float col = floor(xPx / px);
    return (hash12(vec2(col * 1.73 + 3.0, seed * 3.7 + 11.1)) - 0.5) * edgeSoftness * 20.0 * px;
}

vec4 sk_main(vec2 coord) {
    if (progress <= 0.0005) return sk_image(coord);
    vec2 sz = max(size, vec2(1.0));
    float px = max(pixelSize, 1.0);
    float sp = clamp(speckSize, 1.0, 4.0) * px;
    float life = clamp(speckLife, 0.1, 1.0);
    float hLife = max(sz.y * life, px * 4.0);
    float stepPx = max(floor(linesPerStep + 0.5), 1.0) * px;
    float frontNorm = progress * (1.0 + life);
    float eraseY = progress >= 0.999 ? (sz.y + hLife + stepPx * 3.0) : floor((frontNorm * sz.y) / stepPx) * stepPx;
    float localEraseY = eraseY + colRag(coord.x, px);
    vec4 baseCol = vec4(0.0);
    if (coord.x >= 0.0 && coord.x <= sz.x && coord.y >= 0.0 && coord.y <= sz.y && coord.y >= localEraseY) {
        baseCol = sk_image(coord);
    }
    if (progress >= 0.999 || density <= 0.001) return baseCol;
    float maxDisp = driftDistance * 2.05 + sp + px * 2.0;
    float ragMax = edgeSoftness * 12.0 * px + sp;
    float activeMinY = max(0.0, eraseY - hLife - ragMax) - maxDisp;
    float activeMaxY = min(sz.y, eraseY + ragMax) + maxDisp;
    if (coord.x < -maxDisp || coord.x > sz.x + maxDisp || coord.y < activeMinY || coord.y > activeMaxY) return baseCol;
    float ang = radians(driftAngle);
    vec2 dir = vec2(cos(ang), sin(ang));
    vec2 perp = vec2(-dir.y, dir.x);
    if (dir.y < -0.25 && coord.y > localEraseY + driftDistance * 0.35 + sp) return baseCol;
    float bestAlpha = 0.0;
    vec3 bestRgb = vec3(dustColor.rgb);
    float pitch = max(sp, px * 2.0);
    if (style < 0.5) {
        for (int m = 0; m < 3; m++) {
            float mf = float(m);
            float spd = m == 0 ? 0.52 : (m == 1 ? 0.92 : 1.38);
            vec2 vel = dir * (driftDistance * spd);
            float k = vel.y / hLife;
            float sy = abs(1.0 - k) > 0.15 ? (coord.y - k * eraseY) / (1.0 - k) : (coord.y - vel.y * 0.35);
            float estAge = clamp((eraseY - sy) / hLife, 0.0, 1.0);
            vec2 srcEst = coord - vel * estAge;
            vec2 baseCell = floor(srcEst / pitch);
            for (int dy = -1; dy <= 1; dy++) {
                for (int dx = -1; dx <= 1; dx++) {
                    vec2 c = baseCell + vec2(float(dx), float(dy));
                    vec2 srcPt = (c + 0.5) * pitch;
                    if (srcPt.x < 0.0 || srcPt.x > sz.x || srcPt.y < 0.0 || srcPt.y > sz.y) continue;
                    float cErase = eraseY + colRag(srcPt.x, px);
                    float age = (cErase - srcPt.y) / hLife;
                    if (age <= 0.0 || age >= 1.0) continue;
                    float h1 = hash12(c + vec2(mf * 23.1 + 5.0, seed * 2.3 + 7.0));
                    float aliveProb = density * (1.0 - age * 0.56) * (m == 0 ? 0.88 : (m == 1 ? 0.74 : 0.60));
                    if (h1 > aliveProb) continue;
                    float h2 = hash12(c * 1.9 + vec2(mf * 41.7 + 13.0, seed + 31.0));
                    float h3 = hash12(c * 2.7 + vec2(mf * 67.3 + 29.0, seed + 59.0));
                    float jit = pitch * 0.6;
                    float sway = clamp((h2 - 0.5) * 0.52 * driftDistance * age, -jit, jit);
                    float along = driftDistance * spd * age + clamp(driftDistance * spd * age * 0.36 * (h3 - 0.5), -jit, jit);
                    vec2 landed = floor((srcPt + dir * along + perp * sway) / px + 0.5) * px;
                    vec2 d = abs(coord - landed);
                    if (d.x > sp * 0.5 || d.y > sp * 0.5) continue;
                    vec4 sc = sk_image(srcPt);
                    if (sc.a <= 0.1) continue;
                    vec3 srgb = vec3(sc.rgb) / max(float(sc.a), 0.001);
                    if (max(max(srgb.r, srgb.g), srgb.b) <= 0.04) continue;
                    float fade = (1.0 - sk_smoothstep(0.48, 1.0, age)) * (0.68 + 0.32 * h3) * float(sc.a);
                    float aOut = fade * (colorMode > 0.5 ? 1.0 : float(dustColor.a));
                    if (aOut > bestAlpha) {
                        bestAlpha = aOut;
                        bestRgb = colorMode > 0.5 ? srgb : vec3(dustColor.rgb);
                    }
                }
            }
        }
    } else {
        for (int m = 0; m < 3; m++) {
            float mf = float(m);
            float spd = m == 0 ? 0.45 : (m == 1 ? 0.90 : 1.35);
            float vy = dir.y * driftDistance * 0.25 * spd;
            float k = vy / hLife;
            float sy = abs(1.0 - k) > 0.15 ? (coord.y - k * eraseY) / (1.0 - k) : (coord.y - vy * 0.35);
            float rowY = (floor(sy / px) + 0.5) * px;
            if (rowY < 0.0 || rowY > sz.y) continue;
            float rowIdx = floor(rowY / px);
            float rowRag = (hash12(vec2(rowIdx * 2.1 + mf * 9.0, seed + 17.0)) - 0.5) * edgeSoftness * 14.0 * px;
            float age = (eraseY + rowRag - rowY) / hLife;
            if (age <= 0.0 || age >= 1.0) continue;
            float sideSign = mod(rowIdx + mf, 2.0) < 0.5 ? -1.0 : 1.0;
            float hRow = hash12(vec2(rowIdx * 3.7 + 1.0, mf * 19.7 + seed));
            float slideX = sideSign * driftDistance * (0.35 + 1.15 * hRow) * age + dir.x * driftDistance * 0.5 * age;
            float srcX = coord.x - floor(slideX / px + 0.5) * px;
            if (srcX < 0.0 || srcX > sz.x) continue;
            float segLen = (4.0 + 12.0 * hash12(vec2(rowIdx * 5.1 + 2.0, mf * 7.3 + seed))) * px;
            float segId = floor(srcX / segLen);
            float segU = fract(srcX / segLen);
            float hSeg = hash12(vec2(segId * 5.3 + mf * 17.1, rowIdx + seed * 3.1));
            float margin = age * 0.38;
            if (hSeg < density * (1.0 - age * 0.52) && segU >= margin && segU <= 1.0 - margin) {
                vec4 sc = sk_image(vec2(srcX, rowY));
                if (sc.a > 0.1) {
                    vec3 srgb = vec3(sc.rgb) / max(float(sc.a), 0.001);
                    if (max(max(srgb.r, srgb.g), srgb.b) > 0.04) {
                        float fade = (1.0 - sk_smoothstep(0.45, 1.0, age)) * float(sc.a);
                        float aOut = fade * (colorMode > 0.5 ? 1.0 : float(dustColor.a));
                        if (aOut > bestAlpha) {
                            bestAlpha = aOut;
                            bestRgb = colorMode > 0.5 ? srgb : vec3(dustColor.rgb);
                        }
                    }
                }
            }
        }
        vec2 vel = dir * (driftDistance * 0.85);
        float k = vel.y / hLife;
        float sy = abs(1.0 - k) > 0.15 ? (coord.y - k * eraseY) / (1.0 - k) : (coord.y - vel.y * 0.35);
        float estAge = clamp((eraseY - sy) / hLife, 0.0, 1.0);
        vec2 baseCell = floor((coord - vel * estAge) / pitch);
        for (int dy = -1; dy <= 1; dy++) {
            for (int dx = -1; dx <= 1; dx++) {
                vec2 c = baseCell + vec2(float(dx), float(dy));
                vec2 srcPt = (c + 0.5) * pitch;
                if (srcPt.x < 0.0 || srcPt.x > sz.x || srcPt.y < 0.0 || srcPt.y > sz.y) continue;
                float age = (eraseY + colRag(srcPt.x, px) - srcPt.y) / hLife;
                if (age <= 0.0 || age >= 1.0) continue;
                float h1 = hash12(c + vec2(77.3, seed * 2.9 + 19.0));
                if (h1 > density * 0.45 * (1.0 - age * 0.5)) continue;
                float h2 = hash12(c * 2.1 + vec2(33.7, seed + 47.0));
                vec2 landed = floor((srcPt + dir * (driftDistance * 0.85 * age) + perp * clamp((h2 - 0.5) * 0.65 * driftDistance * age, -pitch * 0.6, pitch * 0.6)) / px + 0.5) * px;
                vec2 d = abs(coord - landed);
                if (d.x > sp * 0.5 || d.y > sp * 0.5) continue;
                vec4 sc = sk_image(srcPt);
                if (sc.a <= 0.1) continue;
                vec3 srgb = vec3(sc.rgb) / max(float(sc.a), 0.001);
                if (max(max(srgb.r, srgb.g), srgb.b) <= 0.04) continue;
                float aOut = (1.0 - sk_smoothstep(0.4, 1.0, age)) * float(sc.a) * (colorMode > 0.5 ? 1.0 : float(dustColor.a));
                if (aOut > bestAlpha) {
                    bestAlpha = aOut;
                    bestRgb = colorMode > 0.5 ? srgb : vec3(dustColor.rgb);
                }
            }
        }
    }
    if (bestAlpha <= 0.002) return baseCol;
    vec4 dust = vec4(vec3(clamp(bestRgb, 0.0, 1.0) * bestAlpha), float(bestAlpha));
    return dust + baseCol * (1.0 - dust.a);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    style = p_style;
    progress = p_progress;
    pixelSize = p_pixelSize;
    speckSize = p_speckSize;
    linesPerStep = p_linesPerStep;
    driftAngle = degrees(p_driftAngle);
    driftDistance = p_driftDistance;
    speckLife = p_speckLife;
    density = p_density;
    colorMode = p_colorMode;
    dustColor = p_dustColor;
    edgeSoftness = p_edgeSoftness;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
