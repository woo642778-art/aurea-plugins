from lib import F, I, A, PT, C, B, E, LI, PROPERTY_OPTIONS

CROSS_BLUR = r"""
vec2 cb_clamp(vec2 q_uv) {
    vec2 lo = aurea_uv_from_layer(vec2(0.0)) + 0.5 * aurea.resolution.zw;
    vec2 hi = aurea_uv_from_layer(vec2(1.0)) - 0.5 * aurea.resolution.zw;
    return clamp(q_uv, lo, hi);
}
vec4 aurea_main(vec2 uv) {
    vec4 base = cc_tex(uv);
    vec2 rx = cc_uv(vec2(radiusX, 0.0));
    vec2 ry = cc_uv(vec2(0.0, radiusY));
    bool rep = repeatEdgePixels > 0.5;
    vec4 sx = vec4(0.0);
    vec4 sy = vec4(0.0);
    for (int i = -16; i <= 16; ++i) {
        float t = float(i) / 16.0;
        vec2 a = uv + rx * t;
        vec2 b = uv + ry * t;
        if (rep) { a = cb_clamp(a); b = cb_clamp(b); }
        sx += cc_tex(a);
        sy += cc_tex(b);
    }
    sx /= 33.0;
    sy /= 33.0;
    vec4 blur = 0.5 * (sx + sy);
    int m = cc_i(transferMode);
    if (m == 1) return base + blur;
    if (m == 2) return base + blur - base * blur;
    if (m == 3) return max(base, blur);
    if (m == 4) return min(base, blur);
    return blur;
}
"""

RADIAL_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = P - Cp;
    int type = cc_i(blurType);
    float amt = amount / 100.0;
    int n = int(clamp(quality * 0.64, 8.0, 64.0));
    float ang0 = atan(d.y, d.x);
    float scratchK = cc_noise(vec2(ang0 * 40.0, 3.7));
    scratchK = scratchK * scratchK;
    vec4 sum = vec4(0.0);
    float wsum = 0.0;
    for (int i = 0; i < 64; ++i) {
        if (i >= n) break;
        float t = float(i) / float(n - 1);
        vec2 q = d;
        float w = 1.0;
        if (type == 0) { q = d * (1.0 - 0.5 * amt * t); }
        else if (type == 1) { q = d * (1.0 - 0.5 * amt * t); w = 1.0 - t; }
        else if (type == 2) { q = d * (1.0 + 0.25 * amt * (2.0 * t - 1.0)); }
        else if (type == 3) { q = cc_rot(d, 0.6 * amt * (2.0 * t - 1.0)); }
        else if (type == 4) { q = d * (1.0 - 0.9 * amt * t * scratchK); }
        else { q = cc_rot(d, -0.6 * amt * t); w = 1.0 - t; }
        w += 0.02;
        sum += cc_tex(cc_uv(Cp + q)) * w;
        wsum += w;
    }
    return sum / wsum;
}
"""

RADIAL_FAST_BLUR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = P - Cp;
    int z = cc_i(zoom);
    float amt = amount / 100.0;
    vec4 sum = vec4(0.0);
    vec4 best = cc_tex(uv);
    float bestL = aurea_luma(best.rgb);
    for (int i = 0; i < 40; ++i) {
        float t = float(i) / 39.0;
        vec4 c = cc_tex(cc_uv(Cp + d * (1.0 - 0.6 * amt * t)));
        sum += c;
        float l = aurea_luma(c.rgb);
        if (z == 1 && l > bestL) { best = c; bestL = l; }
        if (z == 2 && l < bestL) { best = c; bestL = l; }
    }
    if (z == 0) return sum / 40.0;
    return mix(sum / 40.0, best, 0.75);
}
"""

VECTOR_BLUR = r"""
float vb_field(vec2 q_uv) {
    vec4 c = vectorMap_connected ? texture(vectorMap, q_uv) : cc_tex(q_uv);
    return cc_prop(aurea_unpremultiply(c), property);
}
vec4 aurea_main(vec2 uv) {
    vec2 h = cc_uv(vec2(max(mapSoftness, 1.0)));
    float gx = vb_field(uv + vec2(h.x, 0.0)) - vb_field(uv - vec2(h.x, 0.0));
    float gy = vb_field(uv + vec2(0.0, h.y)) - vb_field(uv - vec2(0.0, h.y));
    vec2 g = vec2(gx, gy);
    float gl = length(g);
    float v = vb_field(uv);
    int type = cc_i(blurType);
    vec2 dir;
    float len = amount;
    float ridge = ridgeSmoothness / 100.0;
    float strength = gl / (gl + 0.02 + ridge * 0.5);
    if (type == 0) { dir = vec2(-g.y, g.x) / max(gl, 1e-5); len *= strength; }
    else if (type == 1) { dir = vec2(-g.y, g.x) / max(gl, 1e-5); }
    else if (type == 2) { dir = g / max(gl, 1e-5); len *= strength; }
    else { dir = vec2(cos(v * 2.0 * AUREA_PI), sin(v * 2.0 * AUREA_PI)); }
    dir = cc_rot(dir, angleOffset);
    vec2 stepUv = cc_uv(dir * len);
    vec4 sum = vec4(0.0);
    float wsum = 0.0;
    for (int i = -12; i <= 12; ++i) {
        float t = float(i) / 12.0;
        float w = (type == 4) ? (1.0 - abs(t)) : 1.0;
        w += 0.05;
        sum += cc_tex(uv + stepUv * t) * w;
        wsum += w;
    }
    return sum / wsum;
}
"""

EFFECTS = [
    dict(slug="cross-blur", name="CC Cross Blur", cat="Blur & Sharpen", margin=200,
         desc="Blurs horizontally and vertically with independent radii (cross-shaped kernel).",
         params=[F("radiusX", "Radius X", 10, 0, 200), F("radiusY", "Radius Y", 10, 0, 200),
                 E("transferMode", "Transfer Mode", ["Blend", "Add", "Screen", "Lighten", "Darken"]),
                 B("repeatEdgePixels", "Repeat Edge Pixels", True)],
         frag=CROSS_BLUR),
    dict(slug="radial-blur", name="CC Radial Blur", cat="Blur & Sharpen", margin=100,
         desc="Zoom, centered, rotate and scratch radial blurs around a center point.",
         params=[E("blurType", "Type", ["Straight Zoom", "Fading Zoom", "Centered", "Rotate", "Scratch",
                                         "Rotate Fading"], 1),
                 F("amount", "Amount", 30, 0, 100), F("quality", "Quality", 50, 1, 100),
                 PT("center", "Center")],
         frag=RADIAL_BLUR),
    dict(slug="radial-fast-blur", name="CC Radial Fast Blur", cat="Blur & Sharpen", margin=100,
         desc="Fast zoom blur from a center with Standard, Brightest or Darkest accumulation.",
         params=[PT("center", "Center"), F("amount", "Amount", 50, 0, 100),
                 E("zoom", "Zoom", ["Standard", "Brightest", "Darkest"])],
         frag=RADIAL_FAST_BLUR),
    dict(slug="vector-blur", name="CC Vector Blur", cat="Blur & Sharpen", margin=60,
         desc="Blurs along the contours or gradient of a property map (the layer itself or another layer).",
         params=[E("blurType", "Type", ["Natural", "Constant Length", "Perpendicular", "Direction Center",
                                         "Direction Fading"]),
                 F("amount", "Amount", 10, 0, 200), A("angleOffset", "Angle Offset", 0),
                 F("ridgeSmoothness", "Ridge Smoothness", 10, 0, 100),
                 LI("vectorMap", "Vector Map"),
                 E("property", "Property", PROPERTY_OPTIONS, 4),
                 F("mapSoftness", "Map Softness", 4, 0, 100)],
         frag=VECTOR_BLUR),
]
