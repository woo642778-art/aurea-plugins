// Channel Warp - ported to AUREA GLSL from SkSL.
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
vec2 center;
vec2 fromShift;
vec2 toShift;
float fromZoom;
float toZoom;
float fromTurn;
float toTurn;
float wrapX;
float wrapY;
float strength;
float exposure;
float mixAmt;
float foldAxis(float p, float mode) {
    if (mode < 0.5) return p;
    if (mode < 1.5) return fract(p);
    return 1.0 - abs(2.0 * fract(p * 0.5) - 1.0);
}
vec4 readSource(vec2 p) {
    vec2 q = vec2(foldAxis(p.x, wrapX), foldAxis(p.y, wrapY));
    if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return vec4(0.0);
    return sk_image(q * size);
}
vec2 rotateAt(vec2 p, float degrees) {
    float a = radians(degrees), c = cos(a), s = sin(a);
    return vec2(c * p.x + s * p.y, -s * p.x + c * p.y);
}

vec4 channel(vec2 uv, float t) {
    vec2 shift = mix(fromShift, toShift, t) * strength;
    float zoom = max(0.01, 1.0 + (mix(fromZoom, toZoom, t) - 1.0) * strength);
    vec2 p = (uv - center - shift) * size;
    return readSource(center + rotateAt(p, mix(fromTurn, toTurn, t) * strength) / size * zoom);
}
vec4 sk_main(vec2 coord) {
    vec2 uv = coord / size;
    vec4 red = channel(uv, 0.0), green = channel(uv, 0.5), blue = channel(uv, 1.0);
    float alpha = max(red.a, max(green.a, blue.a));
    return mix(sk_image(coord), vec4(clamp(vec3(red.r, green.g, blue.b) * exposure, 0.0, alpha), alpha), mixAmt);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = vec2(p_centerX, p_centerY);
    fromShift = vec2(p_fromShiftX, p_fromShiftY);
    toShift = vec2(p_toShiftX, p_toShiftY);
    fromZoom = p_fromZoom;
    toZoom = p_toZoom;
    fromTurn = degrees(p_fromTurn);
    toTurn = degrees(p_toTurn);
    wrapX = p_wrapX;
    wrapY = p_wrapY;
    strength = p_strength;
    exposure = p_exposure;
    mixAmt = p_mixAmt;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
