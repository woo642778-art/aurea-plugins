// Grid Fly Eye - ported to AUREA GLSL from SkSL.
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
float cellSize;
float aspect;
float lensZoom;
float curvature;
float rotation;
float borderWidth;
vec4 borderColor;
float wrapMode;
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

vec2 wrapCoord(vec2 p, vec2 s, float mode) {
    vec2 safeS = max(s, vec2(1.0));
    vec2 maxP = max(safeS - 0.5, vec2(0.5));
    if (mode < 0.5) {
        vec2 u = p / safeS;
        vec2 m = 1.0 - abs(mod(u, 2.0) - 1.0);
        return clamp(m * safeS, vec2(0.5), maxP);
    }
    if (mode < 1.5) {
        return clamp(p, vec2(0.5), maxP);
    }
    vec2 t = fract(p / safeS);
    return clamp(t * safeS, vec2(0.5), maxP);
}

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    vec2 center = size * 0.5;
    float px = max(pxu(), 0.25);
    vec2 cellDims = max(vec2(cellSize * max(aspect, 0.2), cellSize) * px, vec2(4.0));
    float ang = radians(rotation);
    float cs = cos(ang);
    float sn = sin(ang);

    vec2 rel = coord - center;
    vec2 rotP = vec2(rel.x * cs + rel.y * sn, -rel.x * sn + rel.y * cs);

    vec2 cellIdx = floor(rotP / cellDims);
    vec2 cellCenterRot = (cellIdx + 0.5) * cellDims;
    vec2 localRot = rotP - cellCenterRot;
    vec2 d = localRot / max(cellDims * 0.5, vec2(1.0));

    float rectDist = max(abs(d.x), abs(d.y));
    float r2 = min(dot(d, d) * 0.5, 0.98);
    float dome = 1.0 / sqrt(max(1.0 - r2 * 0.68, 0.08));
    float cur = clamp(curvature, 0.0, 2.0);
    float pillow = 1.0 + 0.22 * cur * d.x * d.x * d.y * d.y;
    float refractScale = lensZoom * mix(1.0, dome, cur * 0.58) * pillow;

    vec2 sampleRot = cellCenterRot + localRot * refractScale;
    vec2 sampleRel = vec2(sampleRot.x * cs - sampleRot.y * sn, sampleRot.x * sn + sampleRot.y * cs);
    vec2 sp = wrapCoord(center + sampleRel, size, wrapMode);
    vec4 samp = sk_image(sp);
    float sampA = float(samp.a);
    vec3 lensRgb = toRgb(samp);

    float rimShade = 1.0 - 0.22 * clamp(curvature, 0.0, 1.5) * sk_smoothstep(0.62, 1.0, rectDist);
    vec2 hlD = d + vec2(0.32, 0.34);
    float spec = 0.11 * clamp(curvature, 0.0, 1.5) * exp(-dot(hlD, hlD) * 6.5);
    lensRgb = clamp(lensRgb * rimShade + vec3(spec), 0.0, 1.0);

    float minSide = min(cellDims.x, cellDims.y);
    float aa = max(1.8 / minSide, 0.01);
    float innerEdge = max(1.0 - borderWidth * 2.0, 0.0);
    float cellMask = borderWidth > 1e-4 ? 1.0 - sk_smoothstep(innerEdge - aa, innerEdge + aa, rectDist) : 1.0;

    vec3 bRgb = toRgb(borderColor);
    vec3 effRgb = mix(bRgb, lensRgb, cellMask);
    float effA = mix(origA, sampA, cellMask);

    float outA = mix(origA, effA, mixAmount);
    vec3 outPremul = mix(origRgb * origA, effRgb * effA, mixAmount);
    vec3 resRgb = outA > 1e-5 ? clamp(outPremul / outA, 0.0, 1.0) : vec3(0.0);
    return vec4(vec3(resRgb * clamp(outA, 0.0, 1.0)), float(clamp(outA, 0.0, 1.0)));
}
vec4 sk_main(vec2 coord) {
    vec2 edge = clamp(min(coord, size - coord) + 0.5, 0.0, 1.0);
    if (edge.x * edge.y <= 0.0) return vec4(0.0);
    return vec4(wholePicture(coord)) * float(edge.x * edge.y);
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    cellSize = p_cellSize;
    aspect = p_aspect;
    lensZoom = p_lensZoom;
    curvature = p_curvature;
    rotation = degrees(p_rotation);
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    wrapMode = p_wrapMode;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
