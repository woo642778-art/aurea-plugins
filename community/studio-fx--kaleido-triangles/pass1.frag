// Triangle Kaleidoscope - ported to AUREA GLSL from SkSL.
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
float tileSize;
float rotation;
float zoom;
float offsetX;
float offsetY;
float innerRotate;
float mixAmount;
float pxu() { return max(min(screen.z, screen.w), 1.0) / 1080.0; }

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

    vec2 center = size * 0.5;
    float ang = radians(rotation);
    float cs = cos(ang);
    float sn = sin(ang);
    vec2 rel = coord - center;
    vec2 p = vec2(rel.x * cs + rel.y * sn, -rel.x * sn + rel.y * cs);

    float tilePx = max(tileSize * max(pxu(), 0.25), 12.0);
    float a = p.y / (tilePx * 0.86602540);
    float b = (p.x - p.y * 0.57735027) / tilePx;

    float i = floor(a);
    float j = floor(b);
    float fa = a - i;
    float fb = b - j;

    float wA = 0.0;
    float wB = 0.0;
    float wC = 0.0;
    if (fa + fb <= 1.0) {
        wA = 1.0 - fa - fb;
        wB = fa;
        wC = fb;
    } else {
        wA = fa + fb - 1.0;
        wB = 1.0 - fb;
        wC = 1.0 - fa;
    }

    float ij = floor(i - j + 0.5);
    float cA = ij - 3.0 * floor((ij + 0.5) / 3.0);
    float B0 = 0.0;
    float B1 = 0.0;
    float B2 = 0.0;
    if (cA < 0.5) {
        B0 = wA;
        B1 = wB;
        B2 = wC;
    } else if (cA < 1.5) {
        B1 = wA;
        B2 = wB;
        B0 = wC;
    } else {
        B2 = wA;
        B0 = wB;
        B1 = wC;
    }

    vec2 triP = B0 * vec2(0.0, 0.57735027) + B1 * vec2(-0.5, -0.28867513) + B2 * vec2(0.5, -0.28867513);

    float iAng = radians(innerRotate);
    float ics = cos(iAng);
    float isn = sin(iAng);
    vec2 rotLocal = vec2(triP.x * ics - triP.y * isn, triP.x * isn + triP.y * ics);

    float span = min(size.x, size.y) * 0.85 / max(zoom, 0.05);
    vec2 srcP = center + rotLocal * span + vec2(offsetX, offsetY) * size;
    vec4 samp = sk_image(wrapReflect(srcP, size));
    float sampA = float(samp.a);
    vec3 sampRgb = toRgb(samp);

    float outA = mix(origA, sampA, mixAmount);
    vec3 outPremul = mix(origRgb * origA, sampRgb * sampA, mixAmount);
    vec3 resRgb = outA > 1e-5 ? clamp(outPremul / outA, 0.0, 1.0) : vec3(0.0);
    return vec4(vec3(resRgb * clamp(outA, 0.0, 1.0)), float(clamp(outA, 0.0, 1.0)));
}

vec4 aurea_main(vec2 uv) {
    screen = vec4(-aurea.region.xy, aurea.layer.xy);
    size = aurea.region.zw;
    tileSize = p_tileSize;
    rotation = degrees(p_rotation);
    zoom = p_zoom;
    offsetX = p_offsetX;
    offsetY = p_offsetY;
    innerRotate = degrees(p_innerRotate);
    mixAmount = p_mixAmount;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
