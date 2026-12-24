// Radial Kaleidoscope - ported to AUREA GLSL from SkSL.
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
vec2 center;
float slices;
float rotation;
float innerSpin;
float zoom;
vec2 sourceOffset;
float mixAmount;
vec3 toRgb(vec4 c) {
    float a = float(c.a);
    return a > 1e-5 ? vec3(c.rgb) / a : vec3(0.0);
}

vec2 wrapReflect(vec2 p, vec2 s) {
    vec2 safeS = max(s, vec2(1.0));
    vec2 maxP = max(safeS - 0.5, vec2(0.5));
    vec2 u = p / safeS;
    vec2 m = 1.0 - abs(mod(u, 2.0) - 1.0);
    return clamp(m * safeS, vec2(0.5), maxP);
}

vec4 sk_main(vec2 coord) {
    vec2 maxP = max(size - 0.5, vec2(0.5));
    vec4 orig = sk_image(clamp(coord, vec2(0.5), maxP));
    float origA = float(orig.a);
    vec3 origRgb = toRgb(orig);

    vec2 cPx = center * size;
    vec2 d = coord - cPx;
    float r = length(d);
    float theta = (r > 1e-4 ? atan(d.y, d.x) : 0.0) - radians(rotation);

    float n = max(floor(slices + 0.5), 2.0);
    float sector = 6.2831853 / n;
    float a = mod(theta, sector);
    if (a > sector * 0.5) {
        a = sector - a;
    }

    float finalAng = a + radians(innerSpin);
    float rad = r / max(zoom, 0.05);
    vec2 srcP = sourceOffset * size + vec2(cos(finalAng), sin(finalAng)) * rad;
    vec4 samp = sk_image(wrapReflect(srcP, size));
    float sampA = float(samp.a);
    vec3 sampRgb = toRgb(samp);

    float outA = mix(origA, sampA, mixAmount);
    vec3 outPremul = mix(origRgb * origA, sampRgb * sampA, mixAmount);
    vec3 resRgb = outA > 1e-5 ? clamp(outPremul / outA, 0.0, 1.0) : vec3(0.0);
    return vec4(vec3(resRgb * clamp(outA, 0.0, 1.0)), float(clamp(outA, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = p_center;
    slices = p_slices;
    rotation = degrees(p_rotation);
    innerSpin = degrees(p_innerSpin);
    zoom = p_zoom;
    sourceOffset = p_sourceOffset;
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
