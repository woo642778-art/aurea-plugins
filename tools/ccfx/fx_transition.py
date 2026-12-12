from lib import F, I, A, PT, C, B, E, LI, PROPERTY_OPTIONS

GLASS_WIPE = r"""
float gw_g(vec2 q_uv) {
    vec4 c = gradientLayer_connected ? texture(gradientLayer, q_uv) : cc_tex(q_uv);
    return cc_prop(aurea_unpremultiply(c), 5.0);
}
vec4 aurea_main(vec2 uv) {
    float c = clamp(completion / 100.0, 0.0, 1.0);
    float w = softness / 100.0 * 0.3 + 0.005;
    float t = c * (1.0 + 2.0 * w) - w;
    float g = gw_g(uv);
    float keep = smoothstep(t - w, t + w, g);
    vec2 o = cc_uv(vec2(2.0));
    vec2 grad = vec2(gw_g(uv + vec2(o.x, 0.0)) - gw_g(uv - vec2(o.x, 0.0)), gw_g(uv + vec2(0.0, o.y)) - gw_g(uv - vec2(0.0, o.y)));
    float edge = 4.0 * keep * (1.0 - keep);
    vec2 disp = cc_uv(grad * displacementAmount * 10.0 * edge);
    vec4 src = cc_tex(uv + disp);
    vec4 rev = layerToReveal_connected ? texture(layerToReveal, uv - disp) : vec4(0.0);
    return mix(rev, src, keep);
}
"""

GRID_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    float ts = max(aurea.layer.x / max(tiles, 1.0), 2.0);
    vec2 q = cc_rot(P - Cp, -rotation);
    vec2 cell = floor(q / ts + 0.5);
    vec2 f = q / ts - cell;
    float maxd = length(aurea.layer.xy) / ts * 0.5;
    float dn = clamp(length(cell) / max(maxd, 1.0), 0.0, 1.0);
    if (reverseTransition > 0.5) dn = 1.0 - dn;
    float c = clamp(completion / 100.0, 0.0, 1.0);
    float p = clamp(c * 2.0 - dn, 0.0, 1.0);
    int sh = cc_i(shape);
    float m;
    float soft = max(border, 0.5) / ts;
    if (sh == 0) m = smoothstep(p * 0.5 - soft, p * 0.5 + soft, abs(f.x));
    else if (sh == 1) m = smoothstep(p * 0.7072 - soft, p * 0.7072 + soft, length(f));
    else m = smoothstep(p * 0.5 - soft, p * 0.5 + soft, max(abs(f.x), abs(f.y)));
    if (p <= 0.0) m = 1.0;
    if (p >= 1.0) m = 0.0;
    return cc_tex(uv) * m;
}
"""

IMAGE_WIPE = r"""
float iw_g(vec2 q_uv) {
    vec4 c = gradientLayer_connected ? texture(gradientLayer, q_uv) : cc_tex(q_uv);
    return cc_prop(aurea_unpremultiply(c), property);
}
vec4 aurea_main(vec2 uv) {
    vec2 o = cc_uv(vec2(max(blur, 0.0) * 0.5));
    float g = 0.0;
    for (int j = -1; j <= 1; ++j)
        for (int i = -1; i <= 1; ++i)
            g += iw_g(uv + vec2(float(i), float(j)) * o);
    g /= 9.0;
    if (inverseGradient > 0.5) g = 1.0 - g;
    float c = clamp(completion / 100.0, 0.0, 1.0);
    float w = autoSoftness > 0.5 ? 0.05 + 0.15 * sin(c * AUREA_PI) : borderSoftness / 100.0 * 0.5 + 0.001;
    float t = c * (1.0 + 2.0 * w) - w;
    return cc_tex(uv) * smoothstep(t - w, t + w, g);
}
"""

JAWS = r"""
float jw_edge(float q_u, float q_w, float q_h, int q_shape) {
    float x = fract(q_u / q_w);
    if (q_shape == 0) return (abs(x - 0.5) * 4.0 - 1.0) * q_h;
    if (q_shape == 1) return clamp((abs(x - 0.5) * 4.0 - 1.0) * 2.0, -1.0, 1.0) * q_h;
    if (q_shape == 2) return (x < 0.5 ? 1.0 : -1.0) * q_h;
    return sin(x * 2.0 * AUREA_PI) * q_h;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 n = cc_dir(direction);
    vec2 a = vec2(-n.y, n.x);
    float wpx = max(width / 100.0 * aurea.layer.x * 0.25, 2.0);
    float hpx = height / 100.0 * aurea.layer.y * 0.25;
    int sh = cc_i(shape);
    float c = clamp(completion / 100.0, 0.0, 1.0);
    float dm = c * (length(aurea.layer.xy) * 0.6 + hpx);
    float u = dot(P - Cp, a);
    float e = jw_edge(u, wpx, hpx, sh);
    vec2 sA = P - n * dm;
    if (dot(sA - Cp, n) > e) { vec2 q = cc_uv(sA); return cc_tex(q) * cc_inlayer(q); }
    vec2 sB = P + n * dm;
    if (dot(sB - Cp, n) <= e) { vec2 q = cc_uv(sB); return cc_tex(q) * cc_inlayer(q); }
    return vec4(0.0);
}
"""

LIGHT_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = P - Cp;
    float hd = 0.5 * length(aurea.layer.xy);
    int sh = cc_i(shape);
    float dist;
    if (sh == 0) dist = abs(dot(d, cc_dir(direction + 1.5707963)));
    else if (sh == 1) dist = length(d);
    else { vec2 r = cc_rot(d, -direction); dist = max(abs(r.x), abs(r.y)) * 1.2; }
    float dn = dist / hd;
    if (reverseTransition > 0.5) dn = 1.0 - dn;
    float c = clamp(completion / 100.0, 0.0, 1.0);
    float w = 0.08;
    float front = c * (1.0 + 2.0 * w) - w;
    float keep = smoothstep(front - w * 0.3, front + w * 0.3, dn);
    vec4 base = cc_tex(uv);
    vec4 s = aurea_unpremultiply(base);
    float glow = exp(-pow((dn - front) / w, 2.0)) * intensity / 100.0 * step(0.001, c) * step(c, 0.999);
    vec3 lc = colorFromSource > 0.5 ? s.rgb * 2.0 : color.rgb;
    vec3 rgb = base.rgb * keep + lc * glow * max(base.a, 0.0);
    return vec4(rgb, base.a * max(keep, min(glow, 1.0)));
}
"""

LINE_SWEEP = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Lc = cc_px(aurea_uv_from_layer(vec2(0.5)));
    vec2 d = cc_dir(direction);
    vec2 pp = vec2(-d.y, d.x);
    float ext = 0.5 * (abs(d.x) * aurea.layer.x + abs(d.y) * aurea.layer.y) + 1.0;
    float u = dot(P - Lc, d) / ext * 0.5 + 0.5;
    if (flipDirection > 0.5) u = 1.0 - u;
    float th = max(thickness, 1.0);
    float v = dot(P - Lc, pp) / th;
    float fv = fract(v);
    float sl = slant / 100.0 * 0.3;
    float e = u + sl * fv;
    float c = clamp(completion / 100.0, 0.0, 1.0) * (1.0 + sl + 0.01);
    float keep = step(c, e);
    return cc_tex(uv) * keep;
}
"""

RADIAL_SCALEWIPE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = P - Cp;
    float r = length(d);
    vec2 corners = max(abs(cc_px(aurea_uv_from_layer(vec2(0.0))) - Cp), abs(cc_px(aurea_uv_from_layer(vec2(1.0))) - Cp));
    float maxD = length(corners) + 1.0;
    float c = clamp(completion / 100.0, 0.0, 1.0);
    vec2 dir = r > 1e-4 ? d / r : vec2(0.0);
    float rs;
    if (reverseTransition < 0.5) {
        float R = c * maxD;
        if (r < R) return vec4(0.0);
        rs = maxD * (r - R) / max(maxD - R, 1e-3);
    } else {
        float R = (1.0 - c) * maxD;
        if (r > R) return vec4(0.0);
        rs = r * maxD / max(R, 1e-3);
    }
    vec2 q = cc_uv(Cp + dir * rs);
    return cc_tex(q) * cc_inlayer(q);
}
"""

SCALE_WIPE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 d = cc_dir(direction);
    float s = dot(P - Cp, d);
    if (s <= 0.0) return cc_tex(uv);
    float k = 1.0 + max(stretch, 0.0) / 10.0;
    vec2 src = P - d * s * (1.0 - 1.0 / k);
    return cc_tex(cc_uv(src));
}
"""

TWISTER = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 a = cc_dir(axis);
    vec2 n = vec2(-a.y, a.x);
    float t = dot(P - Cp, a);
    float s = dot(P - Cp, n);
    float ext = 0.5 * (abs(a.x) * aurea.layer.x + abs(a.y) * aurea.layer.y) + 1.0;
    float tn = clamp(t / ext * 0.5 + 0.5, 0.0, 1.0);
    float c = clamp(completion / 100.0, 0.0, 1.0);
    float k = clamp(c * 2.0 - (1.0 - tn), 0.0, 1.0);
    float phi = AUREA_PI * k * k * (3.0 - 2.0 * k);
    float cp = cos(phi);
    if (abs(cp) < 1e-3) return vec4(0.0);
    float s0 = s / cp;
    vec2 src = Cp + a * t + n * s0;
    vec2 q = cc_uv(src);
    float inside = cc_inlayer(q);
    float shade = shading > 0.5 ? (0.35 + 0.65 * abs(cp)) : 1.0;
    if (cp > 0.0) { vec4 f = cc_tex(q) * inside; return vec4(f.rgb * shade, f.a); }
    vec2 qm = cc_uv(Cp + a * t - n * s0);
    vec4 b = backside_connected ? texture(backside, qm) * cc_inlayer(qm) : cc_tex(q) * inside;
    return vec4(b.rgb * shade, b.a);
}
"""

WARPOMATIC = r"""
float wm_v(vec2 q_uv) {
    vec4 a = aurea_unpremultiply(cc_tex(q_uv));
    vec4 b = layerToReveal_connected ? aurea_unpremultiply(texture(layerToReveal, q_uv)) : vec4(0.0);
    int r = cc_i(reactor);
    float la = cc_prop(a, 4.0);
    float lb = cc_prop(b, 4.0);
    if (r == 1) return clamp(abs(la - 0.5) * 2.0, 0.0, 1.0);
    if (r == 2) return clamp(abs(la - lb) * 2.0, 0.0, 1.0);
    return la;
}
vec4 aurea_main(vec2 uv) {
    float c = clamp(completion / 100.0, 0.0, 1.0);
    vec2 o = cc_uv(vec2(max(smoothness, 1.0)));
    float v = wm_v(uv);
    vec2 g = vec2(wm_v(uv + vec2(o.x, 0.0)) - wm_v(uv - vec2(o.x, 0.0)), wm_v(uv + vec2(0.0, o.y)) - wm_v(uv - vec2(0.0, o.y)));
    int wd = cc_i(warpDirection);
    if (wd == 2) g = vec2(-g.y, g.x);
    float amt = warpAmount * sin(c * AUREA_PI);
    vec2 dA = cc_uv(g * amt * c);
    vec2 dB = cc_uv(g * amt * (1.0 - c)) * (wd == 1 ? -1.0 : 1.0);
    vec4 A0 = cc_tex(uv - dA);
    vec4 B0 = layerToReveal_connected ? texture(layerToReveal, uv + dB) : vec4(0.0);
    float span = max(blendSpan / 100.0, 0.01);
    float t = c * (1.0 + 2.0 * span) - span;
    float w = smoothstep(t - span, t + span, v);
    return mix(B0, A0, w);
}
"""

EFFECTS = [
    dict(slug="glass-wipe", name="CC Glass Wipe", cat="Transition", desc="Wipe driven by a gradient layer with a glassy, refracting edge.",
         params=[F("completion", "Completion", 50, 0, 100), LI("layerToReveal", "Layer to Reveal"),
                 LI("gradientLayer", "Gradient Layer"), F("softness", "Softness", 20, 0, 100),
                 F("displacementAmount", "Displacement Amount", 10, 0, 100)],
         frag=GLASS_WIPE),
    dict(slug="grid-wipe", name="CC Grid Wipe", cat="Transition", desc="Wipes the layer away as a grid of shrinking tiles.",
         params=[F("completion", "Completion", 50, 0, 100), PT("center", "Center"), A("rotation", "Rotation", 0),
                 F("border", "Border", 1, 0, 100), F("tiles", "Tiles", 10, 1, 100),
                 E("shape", "Shape", ["Doors", "Radial", "Rectangular"], 1),
                 B("reverseTransition", "Reverse Transition", False)],
         frag=GRID_WIPE),
    dict(slug="image-wipe", name="CC Image Wipe", cat="Transition", desc="Luminance (gradient) wipe using a property of a layer.",
         params=[F("completion", "Completion", 50, 0, 100), F("borderSoftness", "Border Softness", 20, 0, 100),
                 B("autoSoftness", "Auto Softness", False), LI("gradientLayer", "Gradient Layer"),
                 E("property", "Property", PROPERTY_OPTIONS, 4), F("blur", "Blur", 0, 0, 100),
                 B("inverseGradient", "Inverse Gradient", False)],
         frag=IMAGE_WIPE),
    dict(slug="jaws", name="CC Jaws", cat="Transition", margin=0,
         desc="Splits the layer along a jagged edge (spikes, robo jaw, blocks, waves) that opens apart.",
         params=[F("completion", "Completion", 30, 0, 100), PT("center", "Center"), A("direction", "Direction", 0),
                 F("height", "Height", 40, 0, 100), F("width", "Width", 20, 1, 100),
                 E("shape", "Shape", ["Spikes", "RoboJaw", "Block", "Waves"])],
         frag=JAWS),
    dict(slug="light-wipe", name="CC Light Wipe", cat="Transition", desc="Wipe with a glowing light front (doors, round or square).",
         params=[F("completion", "Completion", 50, 0, 100), PT("center", "Center"), F("intensity", "Intensity", 100, 0, 400),
                 E("shape", "Shape", ["Doors", "Round", "Square"], 1), A("direction", "Direction", 0),
                 B("colorFromSource", "Color from Source", False), C("color", "Color", "#FFFFFF"),
                 B("reverseTransition", "Reverse Transition", False)],
         frag=LIGHT_WIPE),
    dict(slug="line-sweep", name="CC Line Sweep", cat="Transition", desc="Wipes the layer with slanted, stepped lines.",
         params=[F("completion", "Completion", 50, 0, 100), A("direction", "Direction", 90),
                 F("thickness", "Thickness", 20, 1, 500), F("slant", "Slant", 50, 0, 100),
                 B("flipDirection", "Flip Direction", False)],
         frag=LINE_SWEEP),
    dict(slug="radial-scalewipe", name="CC Radial ScaleWipe", cat="Transition", desc="A hole opens from the center and pushes the image outward.",
         params=[F("completion", "Completion", 40, 0, 100), PT("center", "Center"),
                 B("reverseTransition", "Reverse Transition", False)],
         frag=RADIAL_SCALEWIPE),
    dict(slug="scale-wipe", name="CC Scale Wipe", cat="Transition", desc="Stretches the pixels beyond a center line in a direction.",
         params=[F("stretch", "Stretch", 30, 0, 1000), PT("center", "Center"), A("direction", "Direction", 90)],
         frag=SCALE_WIPE),
    dict(slug="twister", name="CC Twister", cat="Transition", margin=0,
         desc="Twists the layer around an axis like a ribbon, revealing its back side.",
         params=[F("completion", "Completion", 50, 0, 100), LI("backside", "Backside"), B("shading", "Shading", True),
                 PT("center", "Center"), A("axis", "Axis", 0)],
         frag=TWISTER),
    dict(slug="warpomatic", name="CC WarpoMatic", cat="Transition",
         desc="Warping transition to another layer driven by brightness, contrast or difference.",
         params=[F("completion", "Completion", 50, 0, 100), LI("layerToReveal", "Layer to Reveal"),
                 E("reactor", "Reactor", ["Brightness", "Contrast", "Difference"]), F("smoothness", "Smoothness", 6, 0, 100),
                 F("warpAmount", "Warp Amount", 40, 0, 400),
                 E("warpDirection", "Warp Direction", ["Joint", "Opposing", "Twisting"]),
                 F("blendSpan", "Blend Span", 20, 0, 100)],
         frag=WARPOMATIC),
]
