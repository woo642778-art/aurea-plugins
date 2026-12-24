// Diamond Kaleidoscope - ported to AUREA GLSL from SkSL.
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
float aspect;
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

    float tilePx = max(tileSize * max(pxu(), 0.25), 8.0);
    float a = max(aspect, 0.2);
    float u = (p.x / a + p.y) / tilePx;
    float v = (p.x / a - p.y) / tilePx;

    float fu = 1.0 - abs(mod(u, 2.0) - 1.0);
    float fv = 1.0 - abs(mod(v, 2.0) - 1.0);

    vec2 diamondLocal = vec2(0.5 * (fu + fv - 1.0) * a, 0.5 * (fu - fv));

    float iAng = radians(innerRotate);
    float ics = cos(iAng);
    float isn = sin(iAng);
    vec2 rotLocal = vec2(diamondLocal.x * ics - diamondLocal.y * isn, diamondLocal.x * isn + diamondLocal.y * ics);

    float span = min(size.x, size.y) * 0.78 / max(zoom, 0.05);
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
    aspect = p_aspect;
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
