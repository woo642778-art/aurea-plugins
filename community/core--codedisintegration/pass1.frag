// Code Disintegration - ported to AUREA GLSL from SkSL.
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
float progress;
float direction;
float bandWidth;
float cellSize;
float fallSpeed;
float trailLength;
float changeRate;
vec4 codeColor;
float keepColor;
float headGlow;
float background;
float seed;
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
















float hash12(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), u.x), mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), u.x), u.y);
}

vec2 glyphBits(float id) {
    if (id < 12.0) {
        if (id < 6.0) {
            if (id < 3.0) {
                return id < 1.0 ? vec2(12831.0, 68.0) : (id < 2.0 ? vec2(10632.0, 264.0) : vec2(18404.0, 136.0));
            }
            return id < 4.0 ? vec2(4255.0, 996.0) : (id < 5.0 ? vec2(21476.0, 306.0) : vec2(4580.0, 159.0));
        }
        if (id < 9.0) {
            return id < 7.0 ? vec2(8674.0, 68.0) : (id < 8.0 ? vec2(16927.0, 1008.0) : vec2(11242.0, 138.0));
        }
        return id < 10.0 ? vec2(8785.0, 100.0) : (id < 11.0 ? vec2(4367.0, 554.0) : vec2(14638.0, 68.0));
    }
    if (id < 18.0) {
        if (id < 15.0) {
            return id < 13.0 ? vec2(5092.0, 68.0) : (id < 14.0 ? vec2(480.0, 31.0) : vec2(10570.0, 562.0));
        }
        return id < 16.0 ? vec2(8735.0, 68.0) : (id < 17.0 ? vec2(22318.0, 467.0) : vec2(4292.0, 452.0));
    }
    if (id < 21.0) {
        return id < 19.0 ? vec2(14863.0, 993.0) : (id < 20.0 ? vec2(15423.0, 496.0) : vec2(8735.0, 132.0));
    }
    return id < 22.0 ? vec2(14894.0, 465.0) : (id < 23.0 ? vec2(31278.0, 464.0) : vec2(31893.0, 676.0));
}

float sampleGlyph(float id, vec2 uv) {
    vec2 g = (uv - vec2(0.14, 0.12)) / vec2(0.72, 0.76);
    if (g.x < 0.0 || g.x >= 1.0 || g.y < 0.0 || g.y >= 1.0) return 0.0;
    vec2 px = floor(g * 5.0);
    vec2 frac = fract(g * 5.0);
    vec2 bits = glyphBits(id);
    float val = px.y < 3.0 ? bits.x : bits.y;
    float idx = px.y < 3.0 ? (px.y * 5.0 + px.x) : ((px.y - 3.0) * 5.0 + px.x);
    float on = floor(mod(floor(val / exp2(idx) + 0.0005), 2.0));
    float bevel = sk_smoothstep(0.0, 0.18, frac.x) * sk_smoothstep(1.0, 0.82, frac.x) * sk_smoothstep(0.0, 0.18, frac.y) * sk_smoothstep(1.0, 0.82, frac.y);
    return on * (0.72 + 0.28 * bevel);
}

vec4 sk_main(vec2 coord) {
    vec4 orig = sk_image(coord);
    if (progress <= 0.0005) return orig;
    vec2 sz = max(size, vec2(1.0));
    if (coord.x < 0.0 || coord.y < 0.0 || coord.x >= sz.x || coord.y >= sz.y) return orig;
    float cW = clamp(floor(cellSize + 0.5), 8.0, 40.0);
    float cH = floor(cW * 1.2 + 0.5);
    vec2 cell = floor(coord / vec2(cW, cH));
    vec2 localUv = fract(coord / vec2(cW, cH));
    vec2 cellCenter = clamp((cell + 0.5) * vec2(cW, cH), vec2(0.5), max(sz - 0.5, vec2(0.5)));
    vec4 cSrc = sk_image(cellCenter);
    float layerAlpha = float(max(orig.a, cSrc.a));
    if (layerAlpha < 0.002) return vec4(0.0);
    vec3 cellRgb = cSrc.a > 0.001 ? vec3(cSrc.rgb / cSrc.a) : vec3(0.0);
    vec2 cellNorm = clamp(cellCenter / sz, vec2(0.0), vec2(1.0));
    float colRand = hash12(vec2(cell.x * 1.37 + 3.0, seed * 7.13 + 5.0));
    float frontCoord = 0.0;
    if (direction < 0.5) {
        frontCoord = cellNorm.y + (colRand - 0.5) * 0.16;
    } else if (direction < 1.5) {
        frontCoord = (1.0 - cellNorm.y) + (colRand - 0.5) * 0.16;
    } else if (direction < 2.5) {
        float rowRand = hash12(vec2(cell.y * 1.91 + 7.0, seed * 5.31 + 9.0));
        frontCoord = cellNorm.x + (rowRand - 0.5) * 0.16;
    } else if (direction < 3.5) {
        frontCoord = vnoise(cell * 0.22 + vec2(seed * 3.7, seed * 1.9)) * 0.72 + hash12(cell + vec2(seed, 11.3)) * 0.28;
    } else {
        float lum = dot(cellRgb, vec3(0.2126, 0.7152, 0.0722));
        frontCoord = 1.0 - lum + (colRand - 0.5) * 0.10;
    }
    float bw = max(bandWidth, 0.05);
    float edge = progress * (1.18 + bw * 2.2) - bw * 0.2 - 0.09;
    float dist = edge - frontCoord;
    if (dist <= 0.0) return orig;
    float bandT = clamp(dist / bw, 0.0, 1.0);
    float postT = clamp((dist - bw) / max(bw * 1.2, 0.25), 0.0, 1.0);
    float fadeOut = 1.0 - sk_smoothstep(0.35, 1.0, postT);
    if (progress >= 0.999) fadeOut = 0.0;
    float colSpeed = (0.55 + 0.95 * hash12(vec2(cell.x * 3.17 + 1.0, seed + 19.7))) * max(fallSpeed, 0.0);
    float colPhase = hash12(vec2(cell.x * 5.71 + 9.0, seed + 41.3));
    float tr = max(trailLength, 3.0);
    float cycle = tr * 1.65 + 4.0;
    float headY = time * colSpeed * 5.5 + colPhase * cycle;
    float behind1 = mod(headY - cell.y, cycle);
    float head1 = clamp(1.0 - behind1, 0.0, 1.0);
    float tail1 = behind1 < tr ? sk_pow(clamp(1.0 - behind1 / tr, 0.0, 1.0), 1.5) : 0.0;
    float behind2 = mod(headY * 0.73 + cycle * 0.48 - cell.y, cycle);
    float head2 = clamp(1.0 - behind2, 0.0, 1.0) * 0.55;
    float tail2 = behind2 < tr * 0.7 ? sk_pow(clamp(1.0 - behind2 / (tr * 0.7), 0.0, 1.0), 1.5) * 0.45 : 0.0;
    float rainBright = max(tail1, tail2);
    float isHead = max(head1, head2);
    float tickRate = max(changeRate, 0.0) * (1.0 + isHead * 1.5);
    float gTick = tickRate > 0.01 ? floor(time * tickRate + hash12(cell + vec2(seed, 13.7)) * 11.0) : 0.0;
    float glyphId = floor(hash12(cell + vec2(gTick * 7.31, seed * 2.17 + 3.0)) * 24.0);
    float gMask = sampleGlyph(glyphId, localUv);
    float halo = exp(-dot(localUv - 0.5, localUv - 0.5) * 6.5) * isHead * headGlow * 0.65;
    float activeRain = mix(max(rainBright, 0.35), rainBright, bandT);
    vec3 baseCode = vec3(codeColor.rgb);
    float keepAmt = clamp(keepColor, 0.0, 1.0) * (1.0 - bandT * 0.85);
    vec3 glyphRgb = mix(baseCode, max(cellRgb, baseCode * 0.25), keepAmt);
    vec3 headRgb = mix(glyphRgb, vec3(0.92, 1.0, 0.95), isHead * (0.45 + 0.50 * headGlow));
    vec3 litGlyph = headRgb * (0.35 + 1.15 * activeRain) * gMask + mix(baseCode, vec3(1.0), 0.55) * halo;
    float glyphAlpha = clamp((gMask * (0.28 + 0.72 * activeRain) + halo * 0.7) * fadeOut, 0.0, 1.0);
    vec3 darkBg = baseCode * 0.045;
    float imgKeep = (1.0 - sk_smoothstep(0.0, 0.55, bandT)) * float(orig.a);
    vec3 imgRgb = orig.a > 0.001 ? vec3(orig.rgb / orig.a) : vec3(0.0);
    float bgA = background > 0.5 ? layerAlpha * (1.0 - imgKeep) : 0.0;
    vec3 underRgb = imgRgb * imgKeep + darkBg * bgA;
    float underA = clamp(imgKeep + bgA, 0.0, 1.0);
    float gA = glyphAlpha * layerAlpha;
    vec3 outRgb = clamp(litGlyph * gA + underRgb * (1.0 - gA * 0.85), 0.0, 1.0);
    float outA = clamp(gA + underA * (1.0 - gA), 0.0, 1.0);
    if (outA < 0.002) return vec4(0.0);
    return vec4(vec3(min(outRgb, vec3(outA))), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    time = aurea.time.x;
    progress = p_progress;
    direction = p_direction;
    bandWidth = p_bandWidth;
    cellSize = p_cellSize;
    fallSpeed = p_fallSpeed;
    trailLength = p_trailLength;
    changeRate = p_changeRate;
    codeColor = p_codeColor;
    keepColor = p_keepColor;
    headGlow = p_headGlow;
    background = p_background;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
