// Transform Motion Curves - ported to AUREA GLSL from SkSL.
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
vec2 shift;
vec2 blurShift;
float zoom;
float turn;
float blurZoom;
float blurTurn;
float wrapX;
float wrapY;
float brightness;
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

vec4 sampleAt(vec2 uv, float t) {
    vec2 p = (uv - center - shift - blurShift * t) * size;
    return readSource(center + rotateAt(p, turn + blurTurn * t) / size * max(.01, zoom + blurZoom * t));
}
vec4 sk_main(vec2 coord) {
    vec2 uv = coord / size;
    vec4 moved = vec4(sampleAt(uv, 0.0));
    if (abs(blurZoom) + abs(blurTurn) + length(blurShift) > .0001) {
        moved = vec4(0.0);
        for (int i = 0; i < 9; ++i) { moved += vec4(sampleAt(uv, float(i) / 8.0 - 0.5)) / 9.0; }
    }
    return mix(sk_image(coord), vec4(clamp(moved.rgb * brightness, 0.0, moved.a), moved.a), mixAmt);
}

vec4 aurea_main(vec2 uv) {
    size = aurea.region.zw;
    center = vec2(p_centerX, p_centerY);
    shift = vec2(p_shiftX, p_shiftY);
    blurShift = vec2(p_blurShiftX, p_blurShiftY);
    zoom = p_zoom;
    turn = degrees(p_turn);
    blurZoom = p_blurZoom;
    blurTurn = degrees(p_blurTurn);
    wrapX = p_wrapX;
    wrapY = p_wrapY;
    brightness = p_brightness;
    mixAmt = p_mixAmt;
    vec2 sk_coord = uv * aurea.region.zw;
    vec4 r = sk_main(sk_coord);
    r.a = clamp(r.a, 0.0, 1.0);
    return vec4(r.a > 0.0001 ? clamp(r.rgb / r.a, 0.0, 1.0) : vec3(0.0), r.a);
}
