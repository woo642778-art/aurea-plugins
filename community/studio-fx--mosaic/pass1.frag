// Pixel Mosaic - ported to AUREA GLSL from SkSL.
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
float borderWidth;
vec4 borderColor;
float bevel;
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

vec4 wholePicture(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    float sc = max(pxu(), 1e-4);
    float asp = max(aspect, 0.2);
    vec2 cellPx = max(vec2(cellSize * sc * asp, cellSize * sc), vec2(1.5));

    vec2 mid = size * 0.5;
    vec2 rel = coord - mid;
    vec2 cellIdx = floor(rel / cellPx);
    vec2 local = fract(rel / cellPx);
    vec2 cellCenter = mid + (cellIdx + 0.5) * cellPx;

    vec2 q = cellPx * 0.25;
    vec4 s0 = sk_image(clamp(cellCenter + vec2(-q.x, -q.y), vec2(0.5), maxP));
    vec4 s1 = sk_image(clamp(cellCenter + vec2(q.x, -q.y), vec2(0.5), maxP));
    vec4 s2 = sk_image(clamp(cellCenter + vec2(-q.x, q.y), vec2(0.5), maxP));
    vec4 s3 = sk_image(clamp(cellCenter + vec2(q.x, q.y), vec2(0.5), maxP));
    vec4 avg = 0.25 * (vec4(s0) + vec4(s1) + vec4(s2) + vec4(s3));
    float tileA = clamp(avg.a, 0.0, 1.0);
    vec3 tileRgb = tileA > 1e-5 ? clamp(avg.rgb / tileA, 0.0, 1.0) : vec3(0.0);

    float minSide = min(cellPx.x, cellPx.y);
    vec2 edgeDistPx = min(local, 1.0 - local) * cellPx;
    float dEdgePx = min(edgeDistPx.x, edgeDistPx.y);
    float borderPx = borderWidth * 0.5 * minSide;
    float aaPx = max(0.75, 0.04 * minSide);
    float borderMask = borderWidth > 1e-4 ? (1.0 - sk_smoothstep(borderPx - aaPx, borderPx + aaPx, dEdgePx)) : 0.0;

    float bevW = max(0.14 * minSide, 1.0);
    float topRim = 1.0 - sk_smoothstep(borderPx, borderPx + bevW, local.y * cellPx.y);
    float leftRim = 1.0 - sk_smoothstep(borderPx, borderPx + bevW, local.x * cellPx.x);
    float botRim = 1.0 - sk_smoothstep(borderPx, borderPx + bevW, (1.0 - local.y) * cellPx.y);
    float rightRim = 1.0 - sk_smoothstep(borderPx, borderPx + bevW, (1.0 - local.x) * cellPx.x);
    float hi = max(topRim, leftRim) * 0.26 * bevel;
    float lo = max(botRim, rightRim) * 0.28 * bevel;
    vec3 shadedTile = clamp(tileRgb * (1.0 - lo) + vec3(hi), 0.0, 1.0);

    vec3 mosaicRgb = mix(shadedTile, vec3(borderColor.rgb), clamp(borderMask, 0.0, 1.0));
    float outA = mix(origA, tileA, mixAmount);
    vec3 res = mix(origRgb, mosaicRgb, mixAmount);
    return vec4(vec3(clamp(res, 0.0, 1.0) * outA), float(clamp(outA, 0.0, 1.0)));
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
    borderWidth = p_borderWidth;
    borderColor = p_borderColor;
    bevel = p_bevel;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
