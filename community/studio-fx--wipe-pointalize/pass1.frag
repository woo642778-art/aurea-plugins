// Pointalize Wipe - ported to AUREA GLSL from SkSL.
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
float completion;
float dabSize;
float jitter;
float dabZone;
float sweep;
float angle;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }










float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

vec3 hash32(vec2 p, float s) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973) + s * 0.1637);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xxy + p3.yzz) * p3.zyx);
}

vec4 sk_main(vec2 coord) {
    float t = clamp(completion, 0.0, 1.0);
    if (t <= 0.0001) {
        return sk_image(coord);
    }
    if (t >= 0.9999) {
        return vec4(0.0);
    }
    float cellPx = max(dabSize * pxu(), 2.0);
    vec2 seedOff = vec2(seed * 2.17, -seed * 1.31);
    vec2 p = (coord - size * 0.5) / cellPx + seedOff;
    vec2 ip = floor(p);
    float jit = clamp(jitter, 0.0, 1.0) * 0.86;
    float bestDist2 = 1e6;
    vec2 bestDiff = vec2(0.0);
    vec2 bestCell = ip;
    vec2 bestSite = ip + 0.5;
    for (int iy = -1; iy <= 1; iy++) {
        for (int ix = -1; ix <= 1; ix++) {
            vec2 cell = ip + vec2(float(ix), float(iy));
            vec3 h = hash32(cell, seed);
            vec2 site = cell + 0.5 + (h.xy - 0.5) * jit;
            vec2 diff = site - p;
            float d2 = dot(diff, diff);
            if (d2 < bestDist2) {
                bestDist2 = d2;
                bestDiff = diff;
                bestCell = cell;
                bestSite = site;
            }
        }
    }
    float edgeDist = 10.0;
    for (int iy = -1; iy <= 1; iy++) {
        for (int ix = -1; ix <= 1; ix++) {
            vec2 cell = ip + vec2(float(ix), float(iy));
            if (abs(cell.x - bestCell.x) > 0.5 || abs(cell.y - bestCell.y) > 0.5) {
                vec3 h = hash32(cell, seed);
                vec2 site = cell + 0.5 + (h.xy - 0.5) * jit;
                vec2 diff = site - p;
                vec2 sep = diff - bestDiff;
                float sepLen = length(sep);
                if (sepLen > 1e-4) {
                    float d = dot(0.5 * (bestDiff + diff), sep / sepLen);
                    edgeDist = min(edgeDist, d);
                }
            }
        }
    }
    float bestDist = sqrt(max(bestDist2, 0.0));
    vec2 centerPx = (bestSite - seedOff) * cellPx + size * 0.5;
    vec2 cellUV = centerPx / max(size, vec2(1.0)) - 0.5;
    float a = radians(angle);
    vec2 dir = vec2(cos(a), sin(a));
    float halfSpan = max(0.5 * (abs(dir.x) + abs(dir.y)), 1e-4);
    float proj = clamp(dot(cellUV, dir) / halfSpan * 0.5 + 0.5, 0.0, 1.0);
    float cellRand = hash32(bestCell, seed + 23.9).z;
    float cellVal = mix(cellRand, proj, clamp(sweep, 0.0, 1.0) * 0.82);
    float zw = mix(0.12, 0.68, clamp(dabZone, 0.0, 1.0));
    float margin = zw * 0.55 + 0.04;
    float thresh = mix(-margin, 1.0 + margin, t);
    float rel = cellVal - thresh;
    float u = clamp((rel + zw * 0.45) / max(zw, 0.04), 0.0, 1.0);
    if (u <= 0.0005) {
        return vec4(0.0);
    }
    float env = sk_smoothstep(0.0, 0.05, t) * sk_smoothstep(1.0, 0.95, t);
    float dabMix = sk_smoothstep(1.0, 0.62, u) * env;
    float dabShape = min(edgeDist * 1.15, max(0.0, 0.66 - bestDist));
    float shrink = mix(0.36, 0.01, sk_smoothstep(0.0, 0.58, u));
    float dabCut = sk_smoothstep(shrink - 0.045, shrink + 0.045, dabShape);
    float alphaMask = mix(1.0, dabCut * sk_smoothstep(0.0, 0.14, u), dabMix);
    if (alphaMask <= 0.0005) {
        return vec4(0.0);
    }
    vec4 origCol = sk_image(coord);
    vec4 dabCol = sk_image(clamp(centerPx, vec2(0.5), size - 0.5));
    float edgeShade = mix(1.0, 0.92 + 0.08 * sk_smoothstep(0.0, 0.18, edgeDist), dabMix);
    vec4 blended = mix(vec4(origCol), vec4(dabCol.rgb * float(edgeShade), dabCol.a), dabMix);
    return vec4(blended * alphaMask);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    completion = p_completion;
    dabSize = p_dabSize;
    jitter = p_jitter;
    dabZone = p_dabZone;
    sweep = p_sweep;
    angle = degrees(p_angle);
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
