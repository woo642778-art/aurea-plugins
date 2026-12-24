// Cells Wipe - ported to AUREA GLSL from SkSL.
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
vec2 size;
float completion;
float cellSize;
float jitter;
float feather;
float dirBias;
float angle;
float borderWidth;
vec4 borderColor;
float seed;
float sk_smoothstep(float a, float b, float x) { float d = b - a; float t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(float a, float b, vec2 x) { float d = b - a; vec2 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec2 sk_smoothstep(vec2 a, vec2 b, vec2 x) { vec2 d = b - a; vec2 t = clamp((x - a) / (d + vec2(equal(vec2(d), vec2(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(float a, float b, vec3 x) { float d = b - a; vec3 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec3 sk_smoothstep(vec3 a, vec3 b, vec3 x) { vec3 d = b - a; vec3 t = clamp((x - a) / (d + vec3(equal(vec3(d), vec3(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(float a, float b, vec4 x) { float d = b - a; vec4 t = clamp((x - a) / (d + float(equal(vec2(d), vec2(0.0)).x) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
vec4 sk_smoothstep(vec4 a, vec4 b, vec4 x) { vec4 d = b - a; vec4 t = clamp((x - a) / (d + vec4(equal(vec4(d), vec4(0.0))) * 1e-7), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }












vec3 hash32(vec2 p, float s) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973) + s * 0.1517);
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
    float minDim = max(min(size.x, size.y), 1.0);
    float freq = mix(18.0, 3.2, clamp(cellSize, 0.0, 1.0));
    vec2 seedOff = vec2(seed * 1.91, seed * 1.13);
    vec2 p = (coord - size * 0.5) / minDim * freq + seedOff;
    vec2 ip = floor(p);
    float jit = clamp(jitter, 0.0, 1.0) * 0.88;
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
    vec2 cellPx = (bestSite - seedOff) / freq * minDim + size * 0.5;
    vec2 cellUV = cellPx / max(size, vec2(1.0)) - 0.5;
    float a = radians(angle);
    vec2 dir = vec2(cos(a), sin(a));
    float grad = clamp(dot(cellUV, dir) * 0.85 + 0.5, 0.0, 1.0);
    float cellRand = hash32(bestCell, seed + 13.7).z;
    float cellVal = mix(cellRand, grad, clamp(dirBias, 0.0, 1.0) * 0.82);
    float fw = mix(0.015, 0.24, clamp(feather, 0.0, 1.0));
    float margin = max(fw, 0.12) + 0.01;
    float thresh = mix(-margin, 1.0 + margin, t);
    float facetVal = clamp(cellVal + min(edgeDist, 0.5) * 0.06, 0.0, 1.0);
    float mask = sk_smoothstep(thresh - fw, thresh + fw, facetVal);
    float env = sk_smoothstep(0.0, 0.05, t) * sk_smoothstep(1.0, 0.95, t);
    float bw = clamp(borderWidth, 0.0, 1.0);
    float wallW = mix(0.012, 0.14, bw);
    float wallLine = bw > 0.001 ? (1.0 - sk_smoothstep(wallW * 0.25, wallW, edgeDist)) : 0.0;
    float fd = (cellVal - thresh) / max(fw * 1.4 + 0.16, 0.05);
    float frontier = exp(-fd * fd);
    float rim = wallLine * (frontier * 0.95 + mask * 0.22) * env;
    vec4 src = sk_image(coord);
    float srcA = float(src.a);
    float layerA = srcA * mask;
    float glowA = clamp(rim, 0.0, 1.0) * srcA;
    float outA = clamp(layerA + glowA * (1.0 - layerA), 0.0, 1.0);
    vec3 glowCol = (vec3(borderColor.rgb) + vec3(0.3) * wallLine * frontier) * glowA;
    vec3 outRgb = min(vec3(src.rgb) * mask + glowCol, vec3(outA));
    return vec4(vec3(outRgb), float(outA));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    completion = p_completion;
    cellSize = p_cellSize;
    jitter = p_jitter;
    feather = p_feather;
    dirBias = p_dirBias;
    angle = degrees(p_angle);
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    seed = p_seed;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
