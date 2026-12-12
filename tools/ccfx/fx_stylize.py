from lib import F, I, A, PT, C, B, E, LI, PROPERTY_OPTIONS
import bump

BLOCK_LOAD = r"""
vec4 bl_sample(vec2 q_lp, float q_bs, bool q_bil) {
    vec2 Lsz = aurea.layer.xy;
    vec2 cell = floor(q_lp / q_bs);
    vec2 c = (cell + 0.5) * q_bs;
    if (q_bil) {
        vec2 f = q_lp / q_bs - 0.5;
        vec2 i0 = floor(f);
        vec2 w = fract(f);
        vec4 a = cc_tex(aurea_uv_from_layer(((i0 + vec2(0.5, 0.5)) * q_bs) / Lsz));
        vec4 b = cc_tex(aurea_uv_from_layer(((i0 + vec2(1.5, 0.5)) * q_bs) / Lsz));
        vec4 cc = cc_tex(aurea_uv_from_layer(((i0 + vec2(0.5, 1.5)) * q_bs) / Lsz));
        vec4 d = cc_tex(aurea_uv_from_layer(((i0 + vec2(1.5, 1.5)) * q_bs) / Lsz));
        return mix(mix(a, b, w.x), mix(cc, d, w.x), w.y);
    }
    return cc_tex(aurea_uv_from_layer(c / Lsz));
}
vec4 aurea_main(vec2 uv) {
    if (cc_inlayer(uv) < 0.5) return vec4(0.0);
    vec2 lp = aurea_layer_uv(uv) * aurea.layer.xy;
    float c = clamp(completion / 100.0, 0.0, 1.0);
    if (c >= 1.0) return cc_tex(uv);
    float x = c * 6.0;
    float lev = floor(x);
    float fr = fract(x);
    float bs = 32.0 / exp2(lev);
    float rows = ceil(aurea.layer.y / bs);
    float row = floor(lp.y / bs);
    float order = row / max(rows, 1.0);
    if (scanlines > 0.5) order = (mod(row, 2.0) < 1.0 ? 0.0 : 0.5) + 0.5 * row / max(rows, 1.0);
    bool done = order < fr;
    bool bil = bilinear > 0.5;
    if (done) return bl_sample(lp, bs, bil);
    if (lev < 0.5) return startCleared > 0.5 ? vec4(0.0) : bl_sample(lp, 64.0, bil);
    return bl_sample(lp, bs * 2.0, bil);
}
"""

BURN_FILM = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    float diag = length(aurea.layer.xy);
    float seed = randomSeed * 13.37;
    float f = length(P - Cp) / diag * 1.6 + (cc_fbm(P / (diag * 0.06) + seed) - 0.5) * 0.7;
    float thr = burn / 100.0 * 2.0 - 0.15;
    float e = f - thr;
    vec4 base = cc_tex(uv);
    if (e < 0.0) return vec4(0.0);
    vec4 s = aurea_unpremultiply(base);
    vec3 rgb = s.rgb;
    rgb = mix(rgb, rgb * vec3(0.55, 0.38, 0.22), smoothstep(0.18, 0.03, e) * step(0.0, burn - 0.01));
    rgb = mix(rgb, vec3(0.02, 0.012, 0.008), smoothstep(0.05, 0.012, e) * step(0.0, burn - 0.01));
    vec3 ember = vec3(4.0, 1.4, 0.25);
    rgb += ember * smoothstep(0.012, 0.0, e) * step(0.0, burn - 0.01);
    float a = s.a * smoothstep(0.0, 0.004, e);
    return vec4(rgb * a, a);
}
"""

HEXTILE = r"""
vec4 hx_cell(vec2 q_p) {
    vec2 s = vec2(1.0, 1.7320508);
    vec4 hC = floor(vec4(q_p, q_p - vec2(0.5, 1.0)) / s.xyxy) + 0.5;
    vec4 h = vec4(q_p - hC.xy * s, q_p - (hC.zw + 0.5) * s);
    return dot(h.xy, h.xy) < dot(h.zw, h.zw) ? vec4(h.xy, hC.xy) : vec4(h.zw, hC.zw + 0.5);
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    float R = max(radius, 2.0);
    vec2 q = cc_rot(P - Cp, -rotate) / (R * 1.7320508);
    vec4 hc = hx_cell(q);
    vec2 local = hc.xy;
    int m = cc_i(renderMode);
    if (m == 0) {
        if (mod(floor(hc.z * 2.0 + 0.5), 2.0) > 0.5) local.x = -local.x;
        if (mod(floor(hc.w + 0.5), 2.0) > 0.5) local.y = -local.y;
    } else if (m == 2) {
        float a = atan(local.y, local.x);
        float seg = AUREA_PI / 3.0;
        a = abs(mod(a, seg) - seg * 0.5);
        local = vec2(cos(a), sin(a)) * length(local);
    }
    vec2 src = Cp + cc_rot(local * R * 1.7320508, rotate);
    src = mix(src, P, smearing / 100.0);
    return cc_tex(cc_uv(src));
}
"""

KALEIDA = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    vec2 Lc = cc_px(aurea_uv_from_layer(vec2(0.5)));
    vec2 org = floatingCenter > 0.5 ? Lc : Cp;
    float sz = max(size / 100.0 * 0.5 * min(aurea.layer.x, aurea.layer.y), 2.0);
    vec2 d = P - Cp;
    int m = cc_i(mirroring);
    vec2 src;
    if (m == 2) {
        vec2 q = cc_rot(d, -rotation) / sz;
        vec2 f = abs(mod(q + 1.0, 2.0) - 1.0);
        src = org + cc_rot(f * sz - sz * 0.5, rotation);
    } else {
        float n = m == 0 ? 6.0 : (m == 1 ? 8.0 : (m == 3 ? 12.0 : 4.0));
        float a = atan(d.y, d.x) - rotation;
        float seg = 2.0 * AUREA_PI / n;
        a = abs(mod(a, seg) - seg * 0.5);
        float r = length(d) / sz;
        r = abs(mod(r + 1.0, 2.0) - 1.0);
        if (m == 4) r = abs(mod(length(d) * cos(a) / sz + 1.0, 2.0) - 1.0);
        src = org + cc_rot(vec2(cos(a), sin(a)) * r * sz, rotation);
    }
    return cc_tex(cc_uv(src));
}
"""

SMOOTHIE_PASS2 = r"""
vec4 aurea_main(vec2 uv) {
    float v = texture(hmap, uv).r;
    float loops = max(floor(colorLoop + 0.5), 1.0);
    float tt = fract(v * loops + phase / (2.0 * AUREA_PI));
    float p = 1.0 - abs(2.0 * tt - 1.0);
    vec4 c = aurea_unpremultiply(cc_tex(mix(sampleA, sampleB, p)));
    vec4 base = cc_tex(uv);
    return vec4(c.rgb * base.a, base.a);
}
"""

REPETILE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 Lsz = aurea.layer.xy;
    vec2 lp = aurea_layer_uv(uv) * Lsz;
    if (lp.x < -expandLeft || lp.x > Lsz.x + expandRight || lp.y < -expandUp || lp.y > Lsz.y + expandDown)
        return vec4(0.0);
    vec2 ti = floor(lp / Lsz);
    vec2 f = lp - ti * Lsz;
    int m = cc_i(tiling);
    if (m == 4 && mod(ti.y, 2.0) > 0.5) { f.x = mod(lp.x + Lsz.x * 0.5, Lsz.x); }
    if (m == 1) {
        if (mod(ti.x, 2.0) > 0.5) f.x = Lsz.x - f.x;
        if (mod(ti.y, 2.0) > 0.5) f.y = Lsz.y - f.y;
    } else if (m == 2 && mod(ti.x + ti.y, 2.0) > 0.5) f.x = Lsz.x - f.x;
    else if (m == 3 && mod(ti.x + ti.y, 2.0) > 0.5) f.y = Lsz.y - f.y;
    vec2 fl = clamp(f / Lsz, vec2(0.5) / Lsz, vec2(1.0) - vec2(0.5) / Lsz);
    vec4 c = cc_tex(aurea_uv_from_layer(fl));
    float bw = blendBorders / 100.0 * 0.25 * min(Lsz.x, Lsz.y);
    if (bw > 0.5) {
        vec2 edge = min(f, Lsz - f);
        float w = 1.0 - smoothstep(0.0, bw, min(edge.x, edge.y));
        vec4 mirrorC = cc_tex(aurea_uv_from_layer(vec2(1.0) - fl));
        c = mix(c, 0.5 * (c + mirrorC), w * 0.5);
    }
    return c;
}
"""

THRESHOLD = r"""
vec4 aurea_main(vec2 uv) {
    vec4 s = aurea_unpremultiply(cc_tex(uv));
    vec3 c = clamp(cc_to_srgb(s.rgb), 0.0, 1.0);
    float t = threshold / 255.0;
    int ch = cc_i(channel);
    vec3 r;
    float a = s.a;
    if (ch == 0) r = vec3(step(t, dot(c, vec3(0.2126, 0.7152, 0.0722))));
    else if (ch == 1) r = step(vec3(t), c);
    else if (ch == 2) r = vec3(step(t, cc_rgb2hsv(c).y));
    else { r = c; a = step(t, s.a); }
    if (invert > 0.5) { if (ch == 3) a = 1.0 - a; else r = 1.0 - r; }
    r = mix(r, c, blendWithOriginal / 100.0);
    a = mix(a, s.a, blendWithOriginal / 100.0);
    if (ch == 3) a *= s.a > 0.0 ? 1.0 : 0.0;
    return vec4(cc_to_lin(r) * a, a);
}
"""

THRESHOLD_RGB = r"""
vec4 aurea_main(vec2 uv) {
    vec4 s = aurea_unpremultiply(cc_tex(uv));
    vec3 c = clamp(cc_to_srgb(s.rgb), 0.0, 1.0);
    vec3 r = step(vec3(redThreshold, greenThreshold, blueThreshold) / 255.0, c);
    if (invertRed > 0.5) r.r = 1.0 - r.r;
    if (invertGreen > 0.5) r.g = 1.0 - r.g;
    if (invertBlue > 0.5) r.b = 1.0 - r.b;
    r = mix(r, c, blendWithOriginal / 100.0);
    return vec4(cc_to_lin(r) * s.a, s.a);
}
"""

VIGNETTE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cp = cc_px(center);
    float hd = 0.5 * length(aurea.layer.xy);
    float r = length(P - Cp) / max(hd, 1.0);
    float th = clamp(r * angleOfView * 0.5, 0.0, 1.5707);
    float c4 = pow(cos(th), 4.0);
    float amt = amount / 100.0;
    float k = amt >= 0.0 ? mix(1.0, c4, amt) : 1.0 + (1.0 - c4) * (-amt);
    vec4 base = cc_tex(uv);
    vec4 s = aurea_unpremultiply(base);
    float l = aurea_luma(s.rgb);
    k = mix(k, 1.0, pinHighlights / 100.0 * smoothstep(0.5, 1.0, l));
    return vec4(base.rgb * k, base.a);
}
"""

glass_params, glass_passes = bump.make("glass")
plastic_params, plastic_passes = bump.make("plastic")
smoothie_pass1 = bump.HEIGHT_PASS.replace("MAPNAME", "flowLayer")

EFFECTS = [
    dict(slug="block-load", name="CC Block Load", cat="Stylize",
         desc="Progressive block-by-block image loading, like an interlaced download.",
         params=[F("completion", "Completion", 50, 0, 100), B("scanlines", "Scanlines", True),
                 B("startCleared", "Start Cleared", True), B("bilinear", "Bilinear", False)],
         frag=BLOCK_LOAD),
    dict(slug="burn-film", name="CC Burn Film", cat="Stylize",
         desc="Burns holes into the layer from a center, with charred edges and glowing embers.",
         params=[F("burn", "Burn", 30, 0, 100), PT("center", "Center"), F("randomSeed", "Random Seed", 0, 0, 1000)],
         frag=BURN_FILM),
    dict(slug="glass", name="CC Glass", cat="Stylize", margin=40,
         desc="Bump-mapped glass: refracts and lights the layer using a property of a bump map.",
         params=glass_params, passes=glass_passes),
    dict(slug="hextile", name="CC HexTile", cat="Stylize",
         desc="Tiles the image into hexagons (mirrored, repeated or kaleido) around a center.",
         params=[E("renderMode", "Render", ["Mirrored", "Repeated", "Kaleido"]), F("radius", "Radius", 40, 2, 1000),
                 PT("center", "Center"), A("rotate", "Rotate", 0), F("smearing", "Smearing", 0, 0, 100)],
         frag=HEXTILE),
    dict(slug="kaleida", name="CC Kaleida", cat="Stylize",
         desc="Kaleidoscope with flower, star, unfold, wheel and diamond mirroring.",
         params=[PT("center", "Center"), F("size", "Size", 40, 1, 400),
                 E("mirroring", "Mirroring", ["Flower", "Starlish", "Unfold", "Wheel", "Diamond"]),
                 A("rotation", "Rotation", 0), B("floatingCenter", "Floating Center", False)],
         frag=KALEIDA),
    dict(slug="mr-smoothie", name="CC Mr. Smoothie", cat="Stylize",
         desc="Paints smooth colour loops: colours sampled between two points mapped onto a flow layer's property.",
         params=[LI("flowLayer", "Flow Layer"), E("property", "Property", PROPERTY_OPTIONS, 5),
                 F("softness", "Smoothness", 12, 0, 100), PT("sampleA", "Sample A", (0.2, 0.5)),
                 PT("sampleB", "Sample B", (0.8, 0.5)), A("phase", "Phase", 0), I("colorLoop", "Color Loop", 3, 1, 16)],
         passes=[{"body": smoothie_pass1, "target": "hmap", "scale": 0.5},
                 {"body": SMOOTHIE_PASS2, "inputs": {"hmap": "hmap"}}]),
    dict(slug="plastic", name="CC Plastic", cat="Stylize", margin=40,
         desc="Embossed plastic look: lights the layer with a bump map, with a height cut range.",
         params=plastic_params, passes=plastic_passes),
    dict(slug="repetile", name="CC RepeTile", cat="Stylize", margin=1024,
         desc="Extends the layer beyond its edges with repeated, unfolded, flipped or brick tiles.",
         params=[F("expandRight", "Expand Right", 200, 0, 1024), F("expandLeft", "Expand Left", 200, 0, 1024),
                 F("expandDown", "Expand Down", 200, 0, 1024), F("expandUp", "Expand Up", 200, 0, 1024),
                 E("tiling", "Tiling", ["Repeat", "Unfold", "Checker Flip H", "Checker Flip V", "Brick Stack"], 1),
                 F("blendBorders", "Blend Borders", 0, 0, 100)],
         frag=REPETILE),
    dict(slug="threshold", name="CC Threshold", cat="Stylize",
         desc="Two-level threshold on luminance, RGB, saturation or alpha.",
         params=[F("threshold", "Threshold", 127, 0, 255),
                 E("channel", "Channel", ["Luminance", "RGB", "Saturation", "Alpha"]),
                 B("invert", "Invert", False), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=THRESHOLD),
    dict(slug="threshold-rgb", name="CC Threshold RGB", cat="Stylize",
         desc="Separate thresholds and inversion for the red, green and blue channels.",
         params=[F("redThreshold", "Red Threshold", 127, 0, 255), F("greenThreshold", "Green Threshold", 127, 0, 255),
                 F("blueThreshold", "Blue Threshold", 127, 0, 255), B("invertRed", "Invert Red Channel", False),
                 B("invertGreen", "Invert Green Channel", False), B("invertBlue", "Invert Blue Channel", False),
                 F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
         frag=THRESHOLD_RGB),
    dict(slug="vignette", name="CC Vignette", cat="Stylize",
         desc="Natural lens vignette (cos^4 falloff) with angle of view and highlight pinning.",
         params=[F("amount", "Amount", 50, -100, 100), A("angleOfView", "Angle of View", 90, 0, 180),
                 PT("center", "Center"), F("pinHighlights", "Pin Highlights", 0, 0, 100)],
         frag=VIGNETTE),
]
