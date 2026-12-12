"""SX Stylize / Adjust: counterparts of Sapphire stylize and adjust effects."""
from lib import F, I, A, PT, C, B, E, LI
from cx_film import (FILM_DAMAGE, FILM_GRAIN, HALFTONE, PENCIL, VIGNETTE, BLEACH, BILATERAL,
                     CARTOON_FINAL, two_pass)

DIGITAL_DAMAGE = r"""
vec4 aurea_main(vec2 uv) {
    vec2 lp = aurea_layer_uv(uv);
    float fr = floor(aurea.time.x * max(rate, 0.1)) + randomSeed * 13.0;
    float bs = max(blockSize, 2.0);
    vec2 cell = floor(lp * aurea.layer.xy / bs);
    vec2 bigCell = floor(lp * aurea.layer.xy / (bs * 4.0));
    vec3 h = cc_h32(cell + fr * 1.31);
    vec3 hb = cc_h32(bigCell * 1.7 + fr * 0.77);
    float hit = step(1.0 - amount * 0.5, hb.x) * step(0.3, h.x);
    vec2 shift = vec2((hb.y - 0.5) * displace, (h.z - 0.5) * displace * 0.15) * hit;
    vec2 q = uv + cc_uv(shift);
    float rowRep = step(1.0 - lineRepeat * 0.2, cc_h11(floor(lp.y * aurea.layer.y / bs) + fr * 3.3));
    if (rowRep > 0.5) q.y = aurea_uv_from_layer(vec2(0.0, (floor(lp.y * aurea.layer.y / bs) * bs) / aurea.layer.y)).y;
    vec2 ca = cc_uv(vec2(channelShift * (0.3 + hit), 0.0));
    vec4 g = cc_tex(q);
    vec4 r = cc_tex(q + ca);
    vec4 b = cc_tex(q - ca);
    vec4 c = vec4(r.r, g.g, b.b, max(g.a, max(r.a, b.a)));
    vec4 s = aurea_unpremultiply(c);
    vec3 srgb = cc_to_srgb(s.rgb);
    if (hit > 0.5) {
        float lv = mix(32.0, 3.0, quantize);
        srgb = floor(srgb * lv + 0.5) / lv;
        if (h.y > 0.85) srgb = srgb.gbr;
        if (h.y < 0.06) srgb = vec3(1.0) - srgb;
    }
    vec2 blk = floor(cc_px(q) / bs) * bs;
    if (hit > 0.5 && h.z > 0.7) {
        vec4 bc = aurea_unpremultiply(cc_tex(cc_uv(blk + bs * 0.5)));
        srgb = mix(srgb, cc_to_srgb(bc.rgb), blockFill);
    }
    return vec4(cc_to_lin(clamp(srgb, 0.0, 1.0)) * s.a, s.a);
}
"""

KALEIDO = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(center);
    vec2 d = cc_rot(P - Cc, -rotate);
    float n = max(floor(segments + 0.5), 1.0);
    float seg = AUREA_PI / n;
    float a = atan(d.y, d.x);
    float r = length(d);
    a = mod(a, 2.0 * seg);
    if (a > seg) a = 2.0 * seg - a;
    vec2 m = Cc + cc_rot(vec2(cos(a + segRotate), sin(a + segRotate)) * r / max(zoom, 0.01), rotate);
    vec2 lq = aurea_layer_uv(cc_uv(m)) + (aurea_layer_uv(offset) - 0.5);
    if (cc_i(edgeMode) == 1) lq = abs(mod(lq + 1.0, 2.0) - 1.0);
    else if (cc_i(edgeMode) == 2) lq = fract(lq);
    return cc_tex(aurea_uv_from_layer(lq));
}
"""

MOSAIC = r"""
vec2 mz_cell(vec2 q_p, int q_shape, out float q_edge) {
    float s = max(tileSize, 2.0);
    if (q_shape == 1) {
        vec2 r = vec2(1.0, 1.7320508) * s;
        vec2 h = r * 0.5;
        vec2 a = mod(q_p, r) - h;
        vec2 b = mod(q_p - h, r) - h;
        vec2 gv = dot(a, a) < dot(b, b) ? a : b;
        vec2 cen = q_p - gv;
        vec2 ab = abs(gv) / s;
        float hx = max(dot(ab, normalize(vec2(1.0, 1.7320508))), ab.x);
        q_edge = hx * 2.0;
        return cen;
    }
    if (q_shape == 2) {
        vec2 g = q_p / s;
        g.x -= g.y * 0.57735;
        vec2 f = fract(g);
        vec2 id = floor(g);
        float up = step(f.x + f.y, 1.0);
        vec2 cl = id + (up > 0.5 ? vec2(0.3333) : vec2(0.6667));
        vec3 bc = up > 0.5 ? vec3(f.x, f.y, 1.0 - f.x - f.y) : vec3(1.0 - f.x, 1.0 - f.y, f.x + f.y - 1.0);
        q_edge = clamp(1.0 - min(bc.x, min(bc.y, bc.z)) * 3.0, 0.0, 1.0);
        cl.x += cl.y * 0.57735;
        return cl * s;
    }
    vec2 id = floor(q_p / s);
    vec2 f = fract(q_p / s) - 0.5;
    q_edge = max(abs(f.x), abs(f.y)) * 2.0;
    return (id + 0.5) * s;
}
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_rot(cc_px(uv) - cc_px(center), -rotate);
    float edge;
    vec2 cen = mz_cell(P, cc_i(tileShape), edge);
    vec2 sp = cc_rot(cen, rotate) + cc_px(center);
    vec4 c = cc_tex(cc_uv(sp));
    if (cc_i(tileShape) == 0) c = 0.25 * (cc_tex(cc_uv(sp + vec2(-0.25, -0.25) * tileSize)) + cc_tex(cc_uv(sp + vec2(0.25, -0.25) * tileSize))
                      + cc_tex(cc_uv(sp + vec2(-0.25, 0.25) * tileSize)) + cc_tex(cc_uv(sp + vec2(0.25, 0.25) * tileSize)));
    float g = smoothstep(1.0 - gap * 2.0 - 0.06, 1.0 - gap * 2.0, edge);
    vec4 s = aurea_unpremultiply(c);
    s.rgb *= 1.0 - edgeShade * smoothstep(0.6, 1.0, edge);
    vec4 tile = vec4(s.rgb * s.a, s.a);
    vec4 gc = vec4(gapColor.rgb, 1.0) * gapColor.a * cc_tex(uv).a;
    return mix(tile, gc, g * step(0.001, gap));
}
"""

EMBOSS = r"""
float em_h(vec2 q_uv) {
    vec4 c = cc_tex(q_uv);
    return mix(aurea_luma(aurea_unpremultiply(c).rgb), c.a, alphaWeight);
}
vec4 aurea_main(vec2 uv) {
    vec2 o = cc_uv(vec2(max(width, 0.5)));
    float hx = em_h(uv + vec2(o.x, 0.0)) - em_h(uv - vec2(o.x, 0.0));
    float hy = em_h(uv + vec2(0.0, o.y)) - em_h(uv - vec2(0.0, o.y));
    vec3 N = normalize(vec3(-hx * height, -hy * height, 1.0));
    vec3 L = normalize(vec3(sin(lightAngle), -cos(lightAngle), lightElevation));
    float sh = dot(N, L) - L.z;
    vec4 c = cc_tex(uv);
    vec4 s = aurea_unpremultiply(c);
    vec3 rel = vec3(0.5 + sh * 0.5 * contrast);
    vec3 srgb = cc_to_srgb(s.rgb);
    vec3 o2 = mix(rel, clamp(srgb + vec3(sh * contrast * 0.5), 0.0, 1.0), colorMix);
    return vec4(cc_to_lin(clamp(o2, 0.0, 1.0)) * s.a, s.a);
}
"""

TINT = r"""
vec4 aurea_main(vec2 uv) {
    vec4 c = aurea_unpremultiply(cc_tex(uv));
    vec3 s = cc_to_srgb(c.rgb);
    float l = dot(s, vec3(0.2126, 0.7152, 0.0722));
    vec3 lo = cc_to_srgb(tintShadows.rgb), mi = cc_to_srgb(tintMidtones.rgb), hi = cc_to_srgb(tintHighlights.rgb);
    vec3 t = l < 0.5 ? mix(lo, mi, l * 2.0) : mix(mi, hi, l * 2.0 - 1.0);
    vec3 tinted = t * mix(1.0, l / max(dot(t, vec3(0.2126, 0.7152, 0.0722)), 0.02), preserveLuma);
    vec3 o = mix(s, tinted, amount);
    return vec4(cc_to_lin(clamp(o, 0.0, 1.0)) * c.a, c.a);
}
"""

CHROMA = r"""
vec4 aurea_main(vec2 uv) {
    vec2 P = cc_px(uv);
    vec2 Cc = cc_px(center);
    vec2 d = P - Cc;
    float diag = max(length(aurea.layer.xy) * 0.5, 1.0);
    float r = length(d) / diag;
    float k = amount * pow(r, max(falloff, 0.1));
    vec2 lat = cc_dir(lateralAngle) * lateral;
    vec3 acc = vec3(0.0); vec3 ws = vec3(0.0); float aa = 0.0;
    int n = cc_i(quality) == 0 ? 3 : 12;
    for (int i = 0; i < 12; ++i) {
        if (i >= n) break;
        float t = n == 3 ? float(i) / 2.0 : (float(i) + 0.5) / 12.0;
        vec3 w = n == 3 ? vec3(i == 0 ? 1.0 : 0.0, i == 1 ? 1.0 : 0.0, i == 2 ? 1.0 : 0.0)
                        : clamp(vec3(1.5 - abs(4.0 * (1.0 - t) - 3.0), 1.5 - abs(4.0 * (1.0 - t) - 2.0), 1.5 - abs(4.0 * (1.0 - t) - 1.0)), 0.0, 1.0);
        float sc = 1.0 + (t - 0.5) * 2.0 * k * 0.02;
        vec2 q = Cc + d / sc + lat * (t - 0.5) * 2.0;
        vec4 s = cc_tex(cc_uv(q));
        acc += s.rgb * w; ws += w; aa += s.a;
    }
    vec3 rgb = acc / max(ws, vec3(1e-4));
    float a = aa / float(n);
    return vec4(rgb, clamp(max(a, max(rgb.r, max(rgb.g, rgb.b))), 0.0, 1.0));
}
"""

EFFECTS = [
    dict(slug="film-effect", name="SX Film Effect", orig="S_FilmEffect", cat="Stylize",
         desc="Old film in one effect: scratches, dust, hairs, flicker, gate weave, sepia, grain and vignette.",
         params=[F("scratches", "Scratches", 50, 0, 100), F("dirt", "Dust", 50, 0, 100),
                 F("hairs", "Hairs", 30, 0, 100), F("flicker", "Flicker", 40, 0, 100),
                 F("jitter", "Gate Weave (px)", 1.5, 0, 20), F("sepia", "Color Fade", 50, 0, 100),
                 F("grain", "Grain", 40, 0, 100), F("vignette", "Vignette", 40, 0, 100),
                 F("speed", "Speed", 1, 0, 4), F("randomSeed", "Seed", 0, 0, 1000)],
         frag=FILM_DAMAGE, libs=["cx"]),
    dict(slug="grain", name="SX Grain", orig="S_Grain", cat="Stylize",
         desc="Film grain with size, per-channel strength, colour grain and midtone response.",
         params=[F("grainAmount", "Grain Amount", 40, 0, 200), F("grainSize", "Grain Size", 1.2, 0.2, 10),
                 F("colorGrain", "Color Grain", 40, 0, 100), F("redAmount", "Red Strength", 100, 0, 200),
                 F("greenAmount", "Green Strength", 100, 0, 200), F("blueAmount", "Blue Strength", 120, 0, 200),
                 F("midtoneBias", "Midtone Response", 60, 0, 100), F("animationSpeed", "Speed", 1, 0, 4),
                 F("randomSeed", "Seed", 0, 0, 1000)],
         frag=FILM_GRAIN, libs=["cx"]),
    dict(slug="digital-damage", name="SX Digital Damage", orig="S_DigitalDamage", cat="Stylize", margin=60,
         desc="Compression damage: displaced macroblocks, quantised and channel-swapped blocks, repeated lines, RGB shift.",
         params=[F("amount", "Amount", 0.5, 0, 1), F("blockSize", "Block Size (px)", 16, 2, 200),
                 F("displace", "Displace (px)", 40, 0, 1000), F("quantize", "Quantize", 0.6, 0, 1),
                 F("blockFill", "Block Fill", 0.7, 0, 1), F("lineRepeat", "Line Repeat", 0.3, 0, 1),
                 F("channelShift", "Channel Shift (px)", 4, 0, 100), F("rate", "Rate", 8, 0.1, 60),
                 F("randomSeed", "Seed", 0, 0, 1000)],
         frag=DIGITAL_DAMAGE, libs=["cx"]),
    dict(slug="halftone", name="SX Halftone", orig="S_Halftone", cat="Stylize",
         desc="One-ink halftone screen with dot size, angle and shape.",
         params=[F("dotSize", "Dot Size (px)", 8, 2, 100), A("screenAngle", "Angle", 45),
                 E("dotShape", "Dot Shape", ["Round", "Square", "Line", "Diamond"]),
                 E("colorMode", "Mode", ["Mono", "CMYK"]), C("inkColor", "Ink Color", "#111111"),
                 C("paperColor", "Paper Color", "#F4F0E6"), F("mixAmount", "Mix With Source", 100, 0, 100)],
         frag=HALFTONE, libs=["cx"]),
    dict(slug="halftone-color", name="SX Halftone Color", orig="S_HalftoneColor", cat="Stylize",
         desc="Four-ink CMYK halftone with per-ink screen angles.",
         params=[F("dotSize", "Dot Size (px)", 7, 2, 100), A("screenAngle", "Angle", 15),
                 E("dotShape", "Dot Shape", ["Round", "Square", "Line", "Diamond"]),
                 E("colorMode", "Mode", ["Mono", "CMYK"], 1), C("inkColor", "Ink Color (Mono)", "#111111"),
                 C("paperColor", "Paper Color", "#FFFFFF"), F("mixAmount", "Mix With Source", 100, 0, 100)],
         frag=HALFTONE, libs=["cx"]),
    dict(slug="kaleido", name="SX Kaleido", orig="S_Kaleido", cat="Stylize",
         desc="Kaleidoscope: mirrored wedge segments around a center with rotation, zoom, offset and edge mode.",
         params=[PT("center", "Center", (0.5, 0.5)), F("segments", "Segments", 6, 1, 32), A("rotate", "Rotate", 0),
                 A("segRotate", "Segment Rotate", 0), F("zoom", "Zoom", 1, 0.05, 20), PT("offset", "Source Offset", (0.5, 0.5)),
                 E("edgeMode", "Edges", ["Transparent", "Reflect", "Wrap"], 1)],
         frag=KALEIDO, libs=["cx"]),
    dict(slug="mosaic", name="SX Mosaic", orig="S_Mosaic", cat="Stylize",
         desc="Square, hexagon or triangle tiles with gaps, gap colour and edge shading.",
         params=[F("tileSize", "Tile Size (px)", 20, 2, 500), E("tileShape", "Shape", ["Square", "Hexagon", "Triangle"]),
                 PT("center", "Center", (0.5, 0.5)), A("rotate", "Rotate", 0), F("gap", "Gap", 0.06, 0, 0.5),
                 C("gapColor", "Gap Color", "#000000"), F("edgeShade", "Edge Shade", 0.2, 0, 1)],
         frag=MOSAIC, libs=["cx"]),
    dict(slug="emboss", name="SX Emboss", orig="S_Emboss", cat="Stylize", margin=8,
         desc="Relief from luminance and alpha with light angle, elevation, height and colour mix.",
         params=[F("height", "Height", 6, 0, 50), F("width", "Width", 1.5, 0.5, 20), A("lightAngle", "Light Angle", -45),
                 F("lightElevation", "Light Elevation", 0.8, 0.05, 4), F("contrast", "Contrast", 1, 0, 4),
                 F("colorMix", "Color Mix", 0.3, 0, 1), F("alphaWeight", "Alpha Weight", 0.3, 0, 1)],
         frag=EMBOSS, libs=["cx"]),
    dict(slug="sketch", name="SX Sketch", orig="S_Sketch", cat="Stylize",
         desc="Pencil sketch: edge lines and cross-hatching on paper, optional colourise.",
         params=[F("lineWidth", "Line Width", 1.2, 0.5, 8), F("edgeStrength", "Edge Strength", 100, 0, 400),
                 F("shading", "Shading", 70, 0, 100), A("strokeAngle", "Stroke Angle", 35),
                 F("strokeLength", "Stroke Length", 20, 1, 100), C("pencilColor", "Line Color", "#2A2A2E"),
                 C("paperColor", "Paper Color", "#F6F3EC"), F("paperTexture", "Paper Texture", 50, 0, 100),
                 F("colorize", "Colorize", 0, 0, 100), F("mixAmount", "Mix With Source", 100, 0, 100)],
         frag=PENCIL, libs=["cx"]),
    dict(slug="vignette", name="SX Vignette", orig="S_Vignette", cat="Adjust",
         desc="Elliptical vignette: tint, solid colour or desaturate, with size, softness and rotation.",
         params=[PT("center", "Center", (0.5, 0.5)), F("size", "Size", 85, 1, 300), F("softness", "Softness", 60, 0, 100),
                 F("amount", "Amount", 70, 0, 100), F("roundness", "Roundness", 0, 0, 100),
                 F("aspectRatio", "Aspect", 1, 0.1, 5), A("rotation", "Rotate", 0),
                 E("vignetteMode", "Mode", ["Darken (Tint)", "Solid Color", "Desaturate"]),
                 C("vignetteColor", "Color", "#000000")],
         frag=VIGNETTE, libs=["cx"]),
    dict(slug="tint", name="SX Tint", orig="S_Tint", cat="Adjust",
         desc="Three-way tint mapping shadows, midtones and highlights to colours, optionally preserving luma.",
         params=[F("amount", "Amount", 1, 0, 1), C("tintShadows", "Shadows Color", "#1B2440"),
                 C("tintMidtones", "Midtones Color", "#8A7A6A"), C("tintHighlights", "Highlights Color", "#FFF1D6"),
                 F("preserveLuma", "Preserve Luma", 1, 0, 1)],
         frag=TINT, libs=["cx"]),
    dict(slug="cartoon", name="SX Cartoon", orig="S_Cartoon", cat="Stylize", margin=8,
         desc="Cartoon: edge-preserving smoothing (two bilateral passes), posterised shading and ink lines.",
         params=[F("smoothRadius", "Smoothing", 4, 0.5, 20), F("colorTolerance", "Color Tolerance", 30, 1, 100),
                 F("levels", "Levels", 5, 2, 16), F("saturationBoost", "Saturation", 20, -100, 200),
                 F("edgeWidth", "Line Width", 1.2, 0.5, 8), F("edgeThreshold", "Line Threshold", 25, 0, 100),
                 F("edgeStrength", "Line Strength", 100, 0, 100), C("edgeColor", "Line Color", "#101010")],
         passes=two_pass(BILATERAL, "sm1", "sm2", CARTOON_FINAL, scale=1.0)),
    dict(slug="bleach-bypass", name="SX Bleach Bypass", orig="S_BleachBypass", cat="Adjust",
         desc="Skip-bleach: luminance overlay, desaturation and contrast.",
         params=[F("amount", "Amount", 80, 0, 100), F("desaturate", "Desaturate", 40, 0, 100),
                 F("contrast", "Contrast", 15, -100, 100), F("brightness", "Brightness", 0, -100, 100)],
         frag=BLEACH, libs=["cx"]),
    dict(slug="chromatic-aberration", name="SX Chromatic Aberration", orig="S_ChromaticAberration", cat="Stylize", margin=40,
         desc="Lens colour fringing: radial channel scaling (3-channel or 12-sample spectral) plus lateral shift.",
         params=[PT("center", "Center", (0.5, 0.5)), F("amount", "Amount", 1, -20, 20), F("falloff", "Falloff", 1.5, 0.1, 6),
                 F("lateral", "Lateral Shift (px)", 0, 0, 100), A("lateralAngle", "Lateral Angle", 90),
                 E("quality", "Quality", ["RGB", "Spectral"], 1)],
         frag=CHROMA, libs=["cx"]),
]
