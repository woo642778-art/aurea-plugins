"""CX Blurs / Distortion: counterparts of Continuum blur and warp filters."""
from lib import F, I, A, PT, C, B, E, LI

EDGE_HELPER = r"""
vec4 bx_tex(sampler2D q_s, vec2 q_uv) {
    if (repeatEdges > 0.5) q_uv = aurea_uv_from_layer(clamp(aurea_layer_uv(q_uv), vec2(0.0005), vec2(0.9995)));
    return texture(q_s, q_uv);
}
vec4 bx_g1(sampler2D q_s, vec2 q_uv, vec2 q_sig) {
    vec4 acc = vec4(0.0);
    float ws = 0.0;
    for (int i = -16; i <= 16; ++i) {
        float t = float(i) / 16.0 * 3.0;
        float w = exp(-0.5 * t * t);
        acc += bx_tex(q_s, q_uv + q_sig * t) * w;
        ws += w;
    }
    return acc / ws;
}
"""


def gauss_passes(sig_expr, prefix, scale, src="aurea_source", dims=True):
    hx = f"(cc_i(dimensions) == 2 ? 0.0 : {sig_expr})" if dims else sig_expr
    vy = f"(cc_i(dimensions) == 1 ? 0.0 : {sig_expr})" if dims else sig_expr
    h = {"body": EDGE_HELPER + f"vec4 aurea_main(vec2 uv) {{ return bx_g1({src}, uv, cc_uv(vec2({hx}, 0.0))); }}",
         "target": prefix + "h", "scale": scale, "libs": ["cx"]}
    if src != "aurea_source":
        h["inputs"] = {src: src}
    v = {"body": EDGE_HELPER + f"vec4 aurea_main(vec2 uv) {{ return bx_g1({prefix}h, uv, cc_uv(vec2(0.0, {vy}))); }}",
         "target": prefix + "v", "scale": scale, "inputs": {prefix + "h": prefix + "h"}, "libs": ["cx"]}
    return [h, v]


GAUSS_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    float sig = blurriness * 0.5;
    vec4 fine = texture(fv, uv);
    vec4 coarse = texture(cv, uv);
    vec4 b = mix(fine, coarse, smoothstep(10.0, 24.0, sig));
    vec4 src = cc_tex(uv);
    if (blurAlpha < 0.5) { vec4 s = aurea_unpremultiply(b); b = vec4(s.rgb * src.a, src.a); }
    return b;
}
"""

DIR_P1 = r"""
vec4 aurea_main(vec2 uv) {
    vec2 d = cc_uv(cc_dir(direction) * blurLength * 0.5);
    vec4 acc = vec4(0.0); float ws = 0.0;
    bool gauss = cc_i(weighting) == 1;
    for (int i = -24; i <= 24; ++i) {
        float t = float(i) / 24.0;
        float w = gauss ? exp(-4.5 * t * t) : 1.0;
        acc += texture(aurea_source, uv + d * t) * w; ws += w;
    }
    return acc / ws;
}
"""
DIR_P2 = r"""
vec4 aurea_main(vec2 uv) {
    vec2 d = cc_uv(cc_dir(direction) * blurLength * 0.5 / 24.0);
    vec4 acc = vec4(0.0);
    for (int i = -4; i <= 4; ++i) acc += texture(d1, uv + d * float(i) / 4.0);
    return acc / 9.0;
}
"""

LENS_BLUR = r"""
float lb_poly(float q_a, float q_n, float q_rot) {
    if (q_n < 3.0) return 1.0;
    float seg = 2.0 * AUREA_PI / q_n;
    float a = mod(q_a - q_rot, seg) - seg * 0.5;
    return cos(seg * 0.5) / cos(a);
}
vec4 aurea_main(vec2 uv) {
    float radius = blurRadius;
    if (depthMap_connected) {
        float dep = aurea_luma(texture(depthMap, uv).rgb);
        if (invertDepth > 0.5) dep = 1.0 - dep;
        radius *= clamp(abs(dep - focusDistance / 100.0) * 2.0 / max(focusRange / 100.0, 0.01), 0.0, 1.0);
    }
    if (radius < 0.3) return cc_tex(uv);
    int sh = cc_i(irisShape);
    float n = sh == 0 ? 0.0 : (sh == 1 ? 5.0 : (sh == 2 ? 6.0 : 8.0));
    vec4 acc = vec4(0.0); float ws = 0.0;
    float ga = 2.39996323;
    for (int i = 0; i < 128; ++i) {
        float fi = float(i) + 0.5;
        float r = sqrt(fi / 128.0);
        float a = fi * ga;
        float pr = r * lb_poly(a, n, irisRotation);
        vec2 o = vec2(cos(a), sin(a)) * pr * radius;
        o.x *= mix(1.0, 0.5, max(anamorphic, 0.0) / 100.0);
        o.y *= mix(1.0, 0.5, max(-anamorphic, 0.0) / 100.0);
        vec4 s = texture(aurea_source, uv + cc_uv(o));
        float l = aurea_luma(aurea_unpremultiply(s).rgb);
        float boost = 1.0 + smoothstep(highlightThreshold / 100.0, highlightThreshold / 100.0 + 0.2, l) * highlightGain / 10.0;
        float ring = mix(1.0, 0.6 + 0.8 * r * r, ringEmphasis / 100.0);
        float w = boost * ring;
        acc += s * w; ws += w;
    }
    vec4 b = acc / ws;
    return b;
}
"""

RADIAL_P1 = r"""
vec4 rb_s(sampler2D q_s, vec2 q_uv, float q_t, float q_amt) {
    vec2 C0 = cc_px(center);
    vec2 d = cc_px(q_uv) - C0;
    if (cc_i(blurType) == 0) {
        return texture(q_s, cc_uv(C0 + d * (1.0 - q_amt * q_t)));
    }
    return texture(q_s, cc_uv(C0 + cc_rot(d, q_amt * q_t)));
}
vec4 aurea_main(vec2 uv) {
    float amt = cc_i(blurType) == 0 ? blurAmount / 100.0 * 0.5 : radians(blurAmount * 0.5);
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 40; ++i) {
        float t = float(i) / 39.0 - (cc_i(blurType) == 0 ? 0.0 : 0.5);
        acc += rb_s(aurea_source, uv, t, amt);
    }
    return acc / 40.0;
}
"""
RADIAL_P2 = RADIAL_P1.replace("aurea_source, uv, t, amt", "r1, uv, t, amt / 39.0").replace("i < 40", "i < 8").replace(
    "float(i) / 39.0", "float(i) / 7.0").replace("acc / 40.0", "acc / 8.0")

TILT_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(focusCenter);
    vec2 n = vec2(-sin(focusAngle), cos(focusAngle));
    float dist = abs(dot(P - Cc, n));
    if (cc_i(focusShape) == 1) dist = length(P - Cc);
    float hw = focusWidth * 0.5;
    float m = clamp((dist - hw) / max(falloff, 1.0), 0.0, 1.0);
    m = m * m * (3.0 - 2.0 * m);
    vec4 src = cc_tex(uv);
    vec4 b1 = texture(av, uv);
    vec4 b2 = texture(bv, uv);
    vec4 o = m < 0.5 ? mix(src, b1, m * 2.0) : mix(b1, b2, m * 2.0 - 1.0);
    vec4 s = aurea_unpremultiply(o);
    vec3 c = cc_to_srgb(s.rgb);
    float l = dot(c, vec3(0.299, 0.587, 0.114));
    c = mix(vec3(l), c, 1.0 + saturation / 100.0);
    c = (c - 0.5) * (1.0 + contrast / 100.0) + 0.5;
    if (showFocus > 0.5) c = mix(c, vec3(1.0, 0.2, 0.2), (1.0 - m) * 0.35);
    return vec4(cc_to_lin(clamp(c, 0.0, 1.0)) * s.a, s.a);
}
"""

SHARP_FINAL = r"""
vec4 aurea_main(vec2 uv) {
    vec4 src = aurea_unpremultiply(cc_tex(uv));
    vec4 bl = aurea_unpremultiply(texture(sv, uv));
    vec3 s = cc_to_srgb(src.rgb);
    vec3 b = cc_to_srgb(bl.rgb);
    vec3 d = s - b;
    float mag = cc_i(sharpenChannel) == 0 ? abs(dot(d, vec3(0.299, 0.587, 0.114))) : max(abs(d.r), max(abs(d.g), abs(d.b)));
    float gate = smoothstep(threshold / 255.0, threshold / 255.0 + 0.02, mag);
    vec3 o;
    if (cc_i(sharpenChannel) == 0) {
        float dl = dot(d, vec3(0.299, 0.587, 0.114));
        o = s + vec3(dl) * amount / 100.0 * gate;
    } else o = s + d * amount / 100.0 * gate;
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * src.a, src.a);
}
"""

TURBULENCE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    float t = aurea.time.x * evolveSpeed * 0.3 + evolution / 360.0;
    vec2 p = lp * aurea.layer.xy / max(size, 1.0) + offsetTurbulence * aurea.layer.xy / max(size, 1.0);
    vec2 w = vec2(0.0);
    if (cc_i(turbulenceType) == 1) w = vec2(cc_fbm(p + vec2(t, 1.7)), cc_fbm(p + vec2(5.2, t))) - 0.5;
    else if (cc_i(turbulenceType) == 2) {
        vec2 q = vec2(cc_fbm(p + t), cc_fbm(p + 5.2 - t));
        w = vec2(cc_fbm(p + 4.0 * q + 1.7), cc_fbm(p + 4.0 * q + 9.2)) - 0.5;
    } else w = vec2(cc_noise(p + vec2(t, 0.0)), cc_noise(p + vec2(3.1, t))) - 0.5;
    w = cc_rot(w, 0.0) * 2.0 * amount;
    if (cc_i(displaceDirection) == 1) w.y = 0.0;
    if (cc_i(displaceDirection) == 2) w.x = 0.0;
    return cc_tex(uv + cc_uv(w));
}
"""

RIPPLE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(center);
    vec2 d = P - Cc;
    float r = length(d);
    float k = 2.0 * AUREA_PI / max(wavelength, 1.0);
    float ph = r * k - aurea.time.x * speed * 6.2831853 - phase;
    float env = exp(-r / max(decay, 1.0));
    if (cc_i(rippleMode) == 1) env *= smoothstep(radius + wavelength, radius, r) * smoothstep(radius - wavelength * 3.0, radius - wavelength * 2.0, r);
    float h = sin(ph) * env;
    vec2 dir = r > 0.001 ? d / r : vec2(0.0);
    vec2 off = dir * h * amplitude;
    vec4 c = cc_tex(cc_uv(P - off));
    float sl = cos(ph) * env;
    float spec = clamp(sl * highlights / 100.0, -1.0, 1.0);
    vec4 s = aurea_unpremultiply(c);
    s.rgb = max(s.rgb + vec3(spec * 0.35), 0.0);
    return vec4(s.rgb * s.a, s.a);
}
"""

WAVE = r"""
float wv_f(float q_x, int q_t) {
    if (q_t == 1) return 2.0 * abs(2.0 * fract(q_x / 6.2831853 + 0.25) - 1.0) - 1.0;
    if (q_t == 2) return sign(sin(q_x));
    if (q_t == 3) return 2.0 * fract(q_x / 6.2831853) - 1.0;
    return sin(q_x);
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 dir = cc_dir(waveDirection);
    vec2 perp = vec2(-dir.y, dir.x);
    float along = dot(P - cc_px(pinCenter), perp);
    float ph = along * 2.0 * AUREA_PI / max(wavelength, 1.0) - aurea.time.x * speed * 6.2831853 + phase;
    float a = wv_f(ph, cc_i(waveType)) * amplitude;
    return cc_tex(cc_uv(P - dir * a));
}
"""

BULGE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(center);
    vec2 d = (P - Cc) / vec2(max(radiusX, 1.0), max(radiusY, 1.0));
    float r = length(d);
    if (r >= 1.0) return cc_tex(uv);
    float k = amount / 100.0;
    float sf = 1.0 - r * r;
    sf *= sf;
    float f = k >= 0.0 ? 1.0 / (1.0 + k * sf) : 1.0 + (-k) * sf;
    vec2 q = Cc + (P - Cc) * f;
    return cc_tex(cc_uv(q));
}
"""

FISHEYE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    vec2 cen = aurea_layer_uv(center);
    float asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    vec2 d = (lp - cen) * vec2(asp, 1.0);
    float diag = length(vec2(asp, 1.0)) * 0.5;
    float r = length(d) / diag;
    float k = amount / 100.0;
    float rr;
    if (k >= 0.0) rr = r * (1.0 + k * r * r) / (1.0 + k);
    else rr = r / (1.0 - k * r * r) * (1.0 - k);
    rr /= max(zoom / 100.0, 0.05);
    vec2 q = r > 1e-5 ? d / r * rr * diag : d;
    q = q / vec2(asp, 1.0) + cen;
    vec4 c = cc_tex(aurea_uv_from_layer(q));
    if (cc_i(edgeMode) == 1 && (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0)) c = vec4(fillColor.rgb, 1.0) * fillColor.a;
    return c;
}
"""

PRISM = r"""
vec3 pr_spec(float q_t) {
    vec3 c = clamp(vec3(1.5 - abs(4.0 * q_t - 3.0), 1.5 - abs(4.0 * q_t - 2.0), 1.5 - abs(4.0 * q_t - 1.0)), 0.0, 1.0);
    return c;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 axis;
    if (cc_i(dispersionMode) == 0) {
        vec2 d = P - cc_px(center);
        axis = d / max(length(aurea.layer.xy) * 0.5, 1.0);
    } else axis = cc_dir(direction);
    vec3 acc = vec3(0.0); vec3 ws = vec3(0.0); float aa = 0.0;
    for (int i = 0; i < 16; ++i) {
        float t = (float(i) + 0.5) / 16.0;
        vec3 w = pr_spec(t);
        vec2 off = axis * (t - 0.5) * spread;
        vec4 s = texture(aurea_source, cc_uv(P - off));
        acc += s.rgb * w; ws += w; aa += s.a;
    }
    vec3 rgb = acc / ws;
    float a = aa / 16.0;
    vec4 o = vec4(rgb, max(a, max(rgb.r, max(rgb.g, rgb.b))));
    o.a = clamp(o.a, 0.0, 1.0);
    vec4 src = cc_tex(uv);
    return mix(src, o, mixAmount / 100.0);
}
"""

POLAR = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    vec2 cen = aurea_layer_uv(center);
    float asp = aurea.layer.x / max(aurea.layer.y, 1.0);
    vec2 q;
    if (cc_i(conversion) == 0) {
        vec2 d = (lp - cen) * vec2(asp, 1.0);
        float ang = atan(d.x, -d.y) - rotation;
        float r = length(d) / (0.5 * max(radius / 100.0, 0.01));
        q = vec2(fract(ang / (2.0 * AUREA_PI) + 0.5), r);
    } else {
        float ang = (lp.x - 0.5) * 2.0 * AUREA_PI + rotation;
        float r = lp.y * 0.5 * max(radius / 100.0, 0.01);
        q = cen + vec2(sin(ang), -cos(ang)) * r / vec2(asp, 1.0);
    }
    vec2 fin = mix(lp, q, interpolation / 100.0);
    return cc_tex(aurea_uv_from_layer(fin));
}
"""

DISPLACE = r"""
float dm_get(vec4 q_c, int q_m) {
    vec4 s = aurea_unpremultiply(q_c);
    vec3 g = cc_to_srgb(s.rgb);
    if (q_m == 0) return dot(g, vec3(0.299, 0.587, 0.114));
    if (q_m == 1) return g.r;
    if (q_m == 2) return g.g;
    if (q_m == 3) return g.b;
    if (q_m == 4) return q_c.a;
    return 0.5;
}
vec4 aurea_main(vec2 uv) {
    vec4 m;
    if (displacementMap_connected) {
        vec2 mu = uv;
        if (cc_i(mapPlacement) == 1) mu = fract(aurea_layer_uv(uv) * mapTile);
        m = texture(displacementMap, mu);
    } else {
        vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy / 80.0;
        float n = cc_fbm(lp + aurea.time.x * 0.2);
        m = vec4(vec3(cc_to_lin(vec3(n))), 1.0);
    }
    float hx = dm_get(m, cc_i(horizontalSource)) - 0.5;
    float vy = dm_get(m, cc_i(verticalSource)) - 0.5;
    vec2 off = vec2(hx * horizontalAmount, vy * verticalAmount) * 2.0;
    vec2 q = uv + cc_uv(off);
    if (wrapEdges > 0.5) q = aurea_uv_from_layer(fract(aurea_layer_uv(q)));
    return cc_tex(q);
}
"""

GAUSS_PARAMS = [F("blurriness", "Blurriness", 20, 0, 1000), E("dimensions", "Blur Dimensions", ["Both", "Horizontal", "Vertical"]),
                B("repeatEdges", "Repeat Edge Pixels", False), B("blurAlpha", "Blur Alpha", True)]

EFFECTS = [
    dict(slug="gaussian-blur", name="CX Gaussian Blur", orig="BCC Gaussian Blur", cat="Blurs", margin=600,
         desc="True separable gaussian blur, two resolution levels blended by radius, with edge repeat and alpha option.",
         params=GAUSS_PARAMS,
         passes=gauss_passes("max(blurriness * 0.5, 0.01)", "f", 1.0)
                + gauss_passes("max(blurriness * 0.5, 0.01)", "c", 0.25)
                + [{"body": GAUSS_FINAL, "inputs": {"fv": "fv", "cv": "cv"}, "libs": ["cx"]}]),
    dict(slug="directional-blur", name="CX Directional Blur", orig="BCC Directional Blur", cat="Blurs", margin=500,
         desc="Smooth motion-style blur along an angle in two passes (49 x 9 taps), box or gaussian weighting.",
         params=[A("direction", "Direction", 90), F("blurLength", "Blur Length", 40, 0, 2000),
                 E("weighting", "Weighting", ["Box", "Gaussian"], 1)],
         passes=[{"body": DIR_P1, "target": "d1", "scale": 1.0, "libs": ["cx"]},
                 {"body": DIR_P2, "inputs": {"d1": "d1"}, "libs": ["cx"]}]),
    dict(slug="lens-blur", name="CX Lens Blur", orig="BCC Lens Blur", cat="Blurs", margin=200,
         desc="Bokeh defocus with disc or polygonal iris, highlight bloom, ring emphasis, anamorphic squeeze and optional depth map.",
         params=[F("blurRadius", "Blur Radius", 12, 0, 150),
                 E("irisShape", "Iris Shape", ["Disc", "Pentagon", "Hexagon", "Octagon"], 2),
                 A("irisRotation", "Iris Rotation", 0), F("highlightThreshold", "Highlight Threshold", 75, 0, 100),
                 F("highlightGain", "Highlight Gain", 40, 0, 200), F("ringEmphasis", "Ring Emphasis", 30, 0, 100),
                 F("anamorphic", "Anamorphic", 0, -100, 100), LI("depthMap", "Depth Map"),
                 F("focusDistance", "Focus Distance", 50, 0, 100), F("focusRange", "Focus Range", 20, 1, 100),
                 B("invertDepth", "Invert Depth", False)],
         frag=LENS_BLUR, libs=["cx"]),
    dict(slug="radial-blur", name="CX Radial Blur", orig="BCC Radial Blur", cat="Blurs", margin=200,
         desc="Zoom or spin blur around a center, two passes (40 x 8 taps) for a smooth result.",
         params=[PT("center", "Center", (0.5, 0.5)), E("blurType", "Type", ["Zoom", "Spin"]),
                 F("blurAmount", "Amount", 20, 0, 100)],
         passes=[{"body": RADIAL_P1, "target": "r1", "scale": 1.0, "libs": ["cx"]},
                 {"body": RADIAL_P2, "inputs": {"r1": "r1"}, "libs": ["cx"]}]),
    dict(slug="tilt-shift", name="CX Tilt-Shift", orig="BCC Tilt-Shift", cat="Blurs", margin=300,
         desc="Miniature look: sharp focus band (or circle) with graded two-level blur, saturation and contrast.",
         params=[PT("focusCenter", "Focus Center", (0.5, 0.55)), A("focusAngle", "Focus Angle", 0),
                 E("focusShape", "Focus Shape", ["Band", "Circle"]), F("focusWidth", "Focus Width", 60, 0, 4000),
                 F("falloff", "Falloff", 120, 1, 4000), F("maxBlur", "Max Blur", 24, 0, 300),
                 F("saturation", "Saturation", 25, -100, 200), F("contrast", "Contrast", 10, -100, 100),
                 B("showFocus", "Show Focus Area", False)],
         passes=[dict(p, body=p["body"].replace("repeatEdges > 0.5", "false")) for p in
                 gauss_passes("max(maxBlur * 0.17, 0.01)", "a", 0.5, dims=False)
                 + gauss_passes("max(maxBlur * 0.5, 0.01)", "b", 0.25, dims=False)]
                + [{"body": TILT_FINAL, "inputs": {"av": "av", "bv": "bv"}, "libs": ["cx"]}]),
    dict(slug="unsharp-mask", name="CX Unsharp Mask", orig="BCC Unsharp Mask", cat="Blurs", margin=20,
         desc="Gaussian unsharp mask with radius, amount and threshold, on luminance or RGB.",
         params=[F("amount", "Amount", 80, 0, 500), F("radius", "Radius", 2, 0.1, 50), F("threshold", "Threshold", 0, 0, 255),
                 E("sharpenChannel", "Channel", ["Luminance", "RGB"])],
         passes=[dict(p, body=p["body"].replace("repeatEdges > 0.5", "true")) for p in
                 gauss_passes("max(radius, 0.01)", "s", 1.0, dims=False)]
                + [{"body": SHARP_FINAL, "inputs": {"sv": "sv"}, "libs": ["cx"]}]),
    dict(slug="turbulence", name="CX Turbulence", orig="BCC Turbulence", cat="Distortion", margin=100,
         desc="Animated noise displacement: smooth, fractal or warped turbulence.",
         params=[F("amount", "Amount (px)", 20, 0, 500), F("size", "Size", 100, 2, 2000),
                 E("turbulenceType", "Type", ["Smooth", "Fractal", "Warped"], 1),
                 E("displaceDirection", "Direction", ["Both", "Horizontal", "Vertical"]),
                 PT("offsetTurbulence", "Offset", (0.0, 0.0)), A("evolution", "Evolution", 0, -3600, 3600),
                 F("evolveSpeed", "Evolve Speed", 1, 0, 20)],
         frag=TURBULENCE, libs=["cx"]),
    dict(slug="ripple", name="CX Ripple", orig="BCC Ripple", cat="Distortion", margin=60,
         desc="Concentric water ripples with decay, travelling animation, single-ring mode and specular shading.",
         params=[PT("center", "Center", (0.5, 0.5)), F("amplitude", "Amplitude (px)", 8, 0, 200),
                 F("wavelength", "Wavelength (px)", 30, 2, 1000), F("speed", "Speed", 1, -10, 10),
                 A("phase", "Phase", 0), F("decay", "Decay (px)", 300, 1, 5000),
                 E("rippleMode", "Mode", ["Continuous", "Single Ring"]), F("radius", "Ring Radius", 100, 0, 5000),
                 F("highlights", "Highlights", 25, 0, 200)],
         frag=RIPPLE, libs=["cx"]),
    dict(slug="wave", name="CX Wave", orig="BCC Wave", cat="Distortion", margin=60,
         desc="Travelling wave warp with sine, triangle, square or sawtooth profile in any direction.",
         params=[E("waveType", "Wave Type", ["Sine", "Triangle", "Square", "Sawtooth"]),
                 F("amplitude", "Amplitude (px)", 10, 0, 500), F("wavelength", "Wavelength (px)", 80, 2, 4000),
                 A("waveDirection", "Direction", 90), F("speed", "Speed", 1, -10, 10), A("phase", "Phase", 0),
                 PT("pinCenter", "Origin", (0.5, 0.5))],
         frag=WAVE, libs=["cx"]),
    dict(slug="bulge", name="CX Bulge", orig="BCC Bulge", cat="Distortion",
         desc="Elliptical bulge (positive) or pinch (negative) with smooth falloff.",
         params=[PT("center", "Center", (0.5, 0.5)), F("radiusX", "Radius X", 120, 1, 4000),
                 F("radiusY", "Radius Y", 120, 1, 4000), F("amount", "Amount", 60, -99, 400)],
         frag=BULGE, libs=["cx"]),
    dict(slug="fish-eye", name="CX Fish Eye", orig="BCC Fish Eye", cat="Distortion",
         desc="Barrel (positive) or pincushion (negative) lens distortion with zoom compensation.",
         params=[PT("center", "Center", (0.5, 0.5)), F("amount", "Amount", 50, -90, 300),
                 F("zoom", "Zoom", 100, 10, 400), E("edgeMode", "Outside", ["Transparent", "Fill Color"]),
                 C("fillColor", "Fill Color", "#000000")],
         frag=FISHEYE, libs=["cx"]),
    dict(slug="prism", name="CX Prism", orig="BCC Prism", cat="Distortion", margin=60,
         desc="Spectral dispersion: 16 wavelength samples spread radially or along a direction.",
         params=[E("dispersionMode", "Mode", ["Radial", "Directional"]), PT("center", "Center", (0.5, 0.5)),
                 A("direction", "Direction", 90), F("spread", "Spread (px)", 20, 0, 400),
                 F("mixAmount", "Mix", 100, 0, 100)],
         frag=PRISM, libs=["cx"]),
    dict(slug="polar-displacement", name="CX Polar Displacement", orig="BCC Polar Displacement", cat="Distortion",
         desc="Rectangular to polar and back, with interpolation, radius and rotation.",
         params=[E("conversion", "Conversion", ["Rect to Polar", "Polar to Rect"]),
                 F("interpolation", "Interpolation", 100, 0, 100), PT("center", "Center", (0.5, 0.5)),
                 F("radius", "Radius", 100, 1, 400), A("rotation", "Rotation", 0)],
         frag=POLAR, libs=["cx"]),
    dict(slug="displacement-map", name="CX Displacement Map", orig="BCC Displacement Map", cat="Distortion", margin=100,
         desc="Displace by a map layer's channels (built-in noise map when none is connected), stretch or tile, wrap.",
         params=[LI("displacementMap", "Map Layer"),
                 E("horizontalSource", "Horizontal From", ["Luminance", "Red", "Green", "Blue", "Alpha", "Off"], 1),
                 F("horizontalAmount", "Horizontal Amount (px)", 20, -1000, 1000),
                 E("verticalSource", "Vertical From", ["Luminance", "Red", "Green", "Blue", "Alpha", "Off"], 2),
                 F("verticalAmount", "Vertical Amount (px)", 20, -1000, 1000),
                 E("mapPlacement", "Map Placement", ["Stretch", "Tile"]), F("mapTile", "Tiles", 1, 0.1, 20),
                 B("wrapEdges", "Wrap Edges", False)],
         frag=DISPLACE, libs=["cx"]),
]
