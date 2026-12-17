"""Satori Recursive Mosaic and Geometric Filter counterparts.

Recursive Mosaic: a quadtree mosaic. Starting from the largest block (smallest block x 2^iterations) each block is
measured with 5x5 taps (mean colour, luminance contrast or standard deviation) and split in four while its detail is
above the threshold, down to the maximum iteration. Detail can also come from luminance or an intensity layer (the
depth of the split follows the intensity). Blocks are filled with the mean colour, the centre sample, a bilinear
gradient through the four quadrant means, or a JPEG-like reconstruction: a 4x4 DCT of the block keeps only its low
frequencies (quantised by Quality), so ringing and block edges appear as in a heavily compressed frame. Borders and
per-block jitter complete it.

Geometric Filter: the image rebuilt from many geometric shapes. Up to six layers of shapes go from large to small
(size falloff per layer). Every cell of a layer holds one shape with jittered centre, random or edge-aligned
rotation, random size, the colour of the image at its centre (from a blur that matches its size) and its own opacity;
the first layer always covers the frame and finer layers are only drawn where local detail asks for them, so small
shapes gather on edges. Shapes: triangles, squares, circles, hexagons, diamonds, strokes along edges, or a mix, with
a hand-drawn wobble, outlines, softness and a boil rate.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

# ======================================================================== Recursive Mosaic
RM = PX + r"""
vec4 rm_tap(vec2 q_q) { return texture(rmsb, px_uv(clamp(q_q, vec2(0.5), aurea.layer.xy - 0.5))); }
float rm_lum(vec4 q_c) { vec3 q_s = px_tosrgb(q_c.a > 1e-5 ? q_c.rgb / q_c.a : vec3(0.0)); return dot(q_s, vec3(0.2126, 0.7152, 0.0722)); }
float rm_int(vec2 q_q) {
    vec2 q_u = px_uv(clamp(q_q, vec2(0.5), aurea.layer.xy - 0.5));
    float q_v = intensityLayer_connected ? rm_lum(texture(intensityLayer, aurea_layer_uv(q_u))) : rm_lum(texture(rmsb, q_u));
    return invertIntensity > 0.5 ? 1.0 - q_v : q_v;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    int q_it = int(clamp(maxIterations, 0.0, 9.0) + 0.5);
    float q_s = max(minBlock * px_k(), 1.0) * exp2(float(q_it));
    int q_dm = int(detailFrom + 0.5);
    vec2 q_org = vec2(0.0);
    vec4 q_mean = vec4(0.0);
    int q_lvl = 0;
    for (int q_i = 0; q_i <= 9; ++q_i) {
        q_org = floor(q_p / q_s) * q_s;
        // 5x5 stats
        vec4 q_m = vec4(0.0); float q_l1 = 0.0, q_l2 = 0.0, q_lo = 1e9, q_hi = -1e9;
        for (int q_k = 0; q_k < 25; ++q_k) {
            vec2 q_o = (vec2(float(q_k % 5), float(q_k / 5)) + 0.5) / 5.0 * q_s;
            vec4 q_c = rm_tap(q_org + q_o);
            float q_l = rm_lum(q_c);
            q_m += q_c; q_l1 += q_l; q_l2 += q_l * q_l; q_lo = min(q_lo, q_l); q_hi = max(q_hi, q_l);
        }
        q_m /= 25.0; q_mean = q_m; q_lvl = q_i;
        float q_mu = q_l1 / 25.0;
        float q_det = q_dm == 0 ? (q_hi - q_lo) : sqrt(max(q_l2 / 25.0 - q_mu * q_mu, 0.0)) * 2.5;
        bool q_split;
        if (q_dm <= 1) q_split = q_det > threshold * 0.01;
        else {
            float q_v = rm_int(q_org + q_s * 0.5);
            q_split = float(q_i) < q_v * float(q_it) + 0.5 - threshold * 0.01 * float(q_it);
        }
        if (!q_split || q_i >= q_it) break;
        q_s *= 0.5;
    }
    vec2 q_loc = q_p - q_org;
    int q_f = int(fillMode + 0.5);
    vec4 q_c;
    if (q_f == 0) q_c = q_mean;
    else if (q_f == 1) q_c = rm_tap(q_org + q_s * 0.5);
    else if (q_f == 2) {                      // bilinear through the quadrant means
        vec4 q_a = rm_tap(q_org + q_s * vec2(0.25, 0.25)), q_b = rm_tap(q_org + q_s * vec2(0.75, 0.25));
        vec4 q_c2 = rm_tap(q_org + q_s * vec2(0.25, 0.75)), q_d = rm_tap(q_org + q_s * vec2(0.75, 0.75));
        vec2 q_t = clamp((q_loc / q_s - 0.25) * 2.0, 0.0, 1.0);
        q_c = mix(mix(q_a, q_b, q_t.x), mix(q_c2, q_d, q_t.x), q_t.y);
    } else {                                  // JPEG-like: low frequencies of a 4x4 DCT
        vec4 q_sm[16];
        for (int q_k = 0; q_k < 16; ++q_k) q_sm[q_k] = rm_tap(q_org + (vec2(float(q_k % 4), float(q_k / 4)) + 0.5) / 4.0 * q_s);
        vec2 q_x = q_loc / q_s * 4.0 - 0.5;   // sample-space coordinate 0..3
        float q_keep = mix(0.0, 6.0, quality * 0.01);
        vec4 q_r = vec4(0.0);
        for (int q_u = 0; q_u < 4; ++q_u) for (int q_v = 0; q_v < 4; ++q_v) {
            if (float(q_u + q_v) > q_keep) continue;
            vec4 q_cf = vec4(0.0);
            for (int q_k = 0; q_k < 16; ++q_k) {
                float q_bx = cos(3.14159265 * (2.0 * float(q_k % 4) + 1.0) * float(q_u) / 8.0);
                float q_by = cos(3.14159265 * (2.0 * float(q_k / 4) + 1.0) * float(q_v) / 8.0);
                q_cf += q_sm[q_k] * q_bx * q_by;
            }
            float q_au = q_u == 0 ? 0.5 : 0.70710678, q_av = q_v == 0 ? 0.5 : 0.70710678;
            q_cf *= q_au * q_av;
            float q_qs = (1.0 + float(q_u + q_v) * (1.0 - quality * 0.01) * 4.0) * 0.02;
            q_cf = floor(q_cf / q_qs + 0.5) * q_qs;
            q_r += q_cf * q_au * q_av * cos(3.14159265 * (2.0 * q_x.x + 1.0) * float(q_u) / 8.0)
                                      * cos(3.14159265 * (2.0 * q_x.y + 1.0) * float(q_v) / 8.0);
        }
        q_c = max(q_r, 0.0);
    }
    // per-block jitter
    if (colorJitter > 0.0) {
        vec3 q_h = q_hash3(vec3(q_org, float(q_lvl) + randomSeed));
        q_c.rgb *= 1.0 + (q_h - 0.5) * colorJitter * 0.02;
    }
    if (borderWidth > 0.0) {
        vec2 q_e = min(q_loc, q_s - q_loc);
        float q_bw = borderWidth * px_k();
        float q_m = 1.0 - smoothstep(q_bw - 0.5, q_bw + 0.5, min(q_e.x, q_e.y));
        q_c = mix(q_c, vec4(px_tolin(borderColor.rgb), 1.0) * max(q_c.a, q_src.a), q_m * borderOpacity * 0.01);
    }
    if (showLevels > 0.5) q_c = vec4(px_hue(float(q_lvl) / 10.0) * 0.8, 1.0);
    if (keepAlpha > 0.5) q_c *= q_src.a;
    return mix(q_src, q_c, mixAmount * 0.01);
}
"""


def recursive_mosaic():
    g = G()
    dir_gauss(g, "rms", "aurea_source", "statSmoothing * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 1.0, prelude=PX)
    g.final(RM, ["rmsb"])
    params = [
        F("minBlock", "Smallest Block (px)", 6, 1, 500),
        I("maxIterations", "Maximum Iterations", 6, 0, 9),
        E("detailFrom", "Split By", ["Contrast", "Standard Deviation", "Intensity (luminance or layer)"], 0),
        F("threshold", "Detail Threshold (%)", 12, 0, 100),
        LI("intensityLayer", "Intensity Layer"),
        B("invertIntensity", "Invert Intensity"),
        F("statSmoothing", "Pre-Smoothing (px)", 1, 0, 50),
        E("fillMode", "Block Fill", ["Mean Colour", "Centre Sample", "Gradient", "JPEG Compression"], 0),
        F("quality", "JPEG Quality (%)", 40, 0, 100),
        F("colorJitter", "Colour Jitter (%)", 0, 0, 100),
        F("borderWidth", "Border Width (px)", 0, 0, 20), C("borderColor", "Border Colour", "#101010"),
        F("borderOpacity", "Border Opacity (%)", 100, 0, 100),
        B("showLevels", "Show Levels"),
        B("keepAlpha", "Keep Layer Alpha", True),
        F("randomSeed", "Random Seed", 1, 0, 10000),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Detail Mosaic", "set": {}},
        {"name": "Coarse Quadtree", "set": {"minBlock": 16, "threshold": 25}},
        {"name": "Fine Detail Kept", "set": {"minBlock": 2, "maxIterations": 8, "threshold": 30}},
        {"name": "Smooth Gradient Blocks", "set": {"fillMode": 2, "minBlock": 14, "maxIterations": 5, "threshold": 30}},
        {"name": "JPEG Artifacts", "set": {"fillMode": 3, "minBlock": 8, "maxIterations": 0, "quality": 15}},
        {"name": "Heavy JPEG", "set": {"fillMode": 3, "minBlock": 16, "maxIterations": 1, "threshold": 20, "quality": 5}},
        {"name": "Outlined Tree", "set": {"borderWidth": 1, "threshold": 10, "minBlock": 8}},
        {"name": "Luminance Driven", "set": {"detailFrom": 2, "threshold": 0, "minBlock": 4}},
        {"name": "Dark Detail", "set": {"detailFrom": 2, "invertIntensity": True, "threshold": 0, "minBlock": 4}},
        {"name": "Pop Tiles", "set": {"colorJitter": 40, "borderWidth": 2, "borderColor": "#FFFFFF", "minBlock": 10}},
        {"name": "Level View", "set": {"showLevels": True}},
    ]
    return fx("recursive-mosaic", "Recursive Mosaic", "Recursive Mosaic", "Stylize",
              "Quadtree mosaic: blocks split in four while their contrast or deviation (or an intensity from luminance"
              " or another layer) is above the threshold, up to the maximum iteration; filled with mean colour, centre"
              " sample, a gradient or a JPEG-like low-frequency DCT reconstruction, with jitter and borders.",
              params, g.passes, presets=presets)


# ======================================================================== Geometric Filter
GF = PX + r"""
float gf_sd(vec2 q_q, float q_r, int q_sh) {        // q_q in shape space, q_r radius
    if (q_sh == 0) {                                  // triangle
        const float q_k = 1.7320508;
        q_q.x = abs(q_q.x) - q_r; q_q.y = q_q.y + q_r / q_k;
        if (q_q.x + q_k * q_q.y > 0.0) q_q = vec2(q_q.x - q_k * q_q.y, -q_k * q_q.x - q_q.y) / 2.0;
        q_q.x -= clamp(q_q.x, -2.0 * q_r, 0.0);
        return -length(q_q) * sign(q_q.y);
    }
    if (q_sh == 1) { vec2 q_d = abs(q_q) - vec2(q_r * 0.8); return length(max(q_d, 0.0)) + min(max(q_d.x, q_d.y), 0.0); }
    if (q_sh == 2) return length(q_q) - q_r * 0.85;
    if (q_sh == 3) {                                  // hexagon
        const vec3 q_k = vec3(-0.866025404, 0.5, 0.577350269);
        q_q = abs(q_q); q_q -= 2.0 * min(dot(q_k.xy, q_q), 0.0) * q_k.xy;
        q_q -= vec2(clamp(q_q.x, -q_k.z * q_r * 0.85, q_k.z * q_r * 0.85), q_r * 0.85);
        return length(q_q) * sign(q_q.y);
    }
    if (q_sh == 4) { q_q = abs(q_q); return (q_q.x + q_q.y - q_r) * 0.70710678; }
    // stroke: capsule along x
    vec2 q_a = vec2(clamp(q_q.x, -q_r, q_r), 0.0);
    return length(q_q - q_a) - q_r * strokeThickness * 0.01;
}
vec4 gf_col(vec2 q_c, int q_l) {
    vec2 q_u = px_uv(clamp(q_c, vec2(0.5), aurea.layer.xy - 0.5));
    return q_l == 0 ? texture(gfcb, q_u) : (q_l < 3 ? texture(gfmb, q_u) : texture(gffb, q_u));
}
float gf_lum(vec4 q_c) { return dot(q_c.rgb, vec3(0.2126, 0.7152, 0.0722)); }
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_ep = boilRate > 0.0 ? floor(aurea.time.x * boilRate) : 0.0;
    int q_bg = int(background + 0.5);
    vec4 q_acc = q_bg == 0 ? texture(gfcb, uv) : (q_bg == 1 ? vec4(px_tolin(paperColor.rgb), 1.0) : vec4(0.0));
    int q_nl = int(clamp(layers, 1.0, 6.0) + 0.5);
    float q_s0 = max(shapeSize * px_k(), 3.0);
    for (int q_l = 0; q_l < 6; ++q_l) {
        if (q_l >= q_nl) break;
        float q_cs = q_s0 * pow(clamp(sizeFalloff * 0.01, 0.1, 0.95), float(q_l));
        vec2 q_cell = floor(q_p / q_cs);
        for (int q_k = 0; q_k < 9; ++q_k) {
            vec2 q_cc = q_cell + vec2(float(q_k % 3) - 1.0, float(q_k / 3) - 1.0);
            vec4 q_h = vec4(q_hash3(vec3(q_cc, float(q_l) * 17.0 + randomSeed + q_ep * 3.1)), 0.0);
            q_h.w = q_hash1(vec3(q_cc.yx, float(q_l) * 29.0 + randomSeed + q_ep * 5.3));
            vec2 q_ctr = (q_cc + 0.5 + (q_h.xy - 0.5) * jitter * 0.01) * q_cs;
            vec4 q_col = gf_col(q_ctr, q_l);
            if (q_col.a < 0.01) continue;
            // detail gate for finer layers: local contrast between the fine and coarse blur
            if (q_l > 0) {
                vec2 q_u = px_uv(clamp(q_ctr, vec2(0.5), aurea.layer.xy - 0.5));
                float q_det = abs(gf_lum(texture(gffb, q_u)) - gf_lum(texture(gfcb, q_u))) * 4.0
                            + length(vec2(gf_lum(gf_col(q_ctr + vec2(q_cs, 0.0), 3)) - gf_lum(gf_col(q_ctr - vec2(q_cs, 0.0), 3)),
                                          gf_lum(gf_col(q_ctr + vec2(0.0, q_cs), 3)) - gf_lum(gf_col(q_ctr - vec2(0.0, q_cs), 3))));
                if (q_det < detailThreshold * 0.01 * float(q_l)) continue;
            }
            if (q_h.z > density * 0.01) continue;
            // orientation: random or along the local edge
            float q_ang = (q_h.w - 0.5) * 6.2831853 * rotationRandom * 0.01 + rotation;
            if (alignToEdges > 0.5) {
                float q_gx = gf_lum(gf_col(q_ctr + vec2(q_cs * 0.5, 0.0), q_l)) - gf_lum(gf_col(q_ctr - vec2(q_cs * 0.5, 0.0), q_l));
                float q_gy = gf_lum(gf_col(q_ctr + vec2(0.0, q_cs * 0.5), q_l)) - gf_lum(gf_col(q_ctr - vec2(0.0, q_cs * 0.5), q_l));
                q_ang += atan(q_gy, q_gx) + 1.5707963;
            }
            vec2 q_d = px_rot(q_p - q_ctr, -q_ang);
            float q_r = q_cs * 0.5 * sizeScale * 0.01 * (1.0 + (q_h.x - 0.5) * sizeRandom * 0.01);
            int q_sh = int(shape + 0.5);
            if (q_sh == 6) q_sh = int(floor(q_h.y * 5.0));
            // hand-drawn wobble
            float q_wob = wobble * 0.01 * q_r * 0.15 * q_noise(vec3(q_d / max(q_r, 1.0) * 2.5, q_h.z * 40.0 + float(q_l)));
            float q_sd = gf_sd(q_d, q_r, q_sh) + q_wob;
            float q_aa = max(softness * px_k(), 0.6);
            float q_in = 1.0 - smoothstep(-q_aa, q_aa, q_sd);
            if (q_in <= 0.0) continue;
            vec3 q_rgb = q_col.a > 0.0 ? q_col.rgb / q_col.a : vec3(0.0);
            q_rgb *= 1.0 + (q_h.y - 0.5) * colorJitter * 0.02;
            if (outlineWidth > 0.0) {
                float q_ow = outlineWidth * px_k();
                float q_o = 1.0 - smoothstep(q_ow - q_aa, q_ow + q_aa, abs(q_sd + q_ow * 0.5));
                vec3 q_oc = outlineMode > 0.5 ? px_tolin(outlineColor.rgb) : q_rgb * 0.45;
                q_rgb = mix(q_rgb, q_oc, q_o * outlineOpacity * 0.01);
            }
            float q_a = q_in * shapeOpacity * 0.01 * q_col.a;
            q_acc = vec4(q_rgb * q_a, q_a) + q_acc * (1.0 - q_a);
        }
    }
    if (keepAlpha > 0.5) q_acc *= q_src.a;
    return mix(q_src, q_acc, mixAmount * 0.01);
}
"""


def geometric_filter():
    g = G()
    dir_gauss(g, "gfc", "aurea_source", "shapeSize * px_k() * 0.35", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.25, prelude=PX)
    dir_gauss(g, "gfm", "aurea_source", "shapeSize * px_k() * 0.35 * pow(sizeFalloff * 0.01, 1.5)", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    dir_gauss(g, "gff", "aurea_source", "shapeSize * px_k() * 0.35 * pow(sizeFalloff * 0.01, 3.5)", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 1.0, prelude=PX)
    g.final(GF, ["gfcb", "gfmb", "gffb"])
    params = [
        E("shape", "Shape", ["Triangles", "Squares", "Circles", "Hexagons", "Diamonds", "Strokes", "Mixed"], 0),
        F("shapeSize", "Largest Shape (px)", 90, 4, 1000),
        I("layers", "Shape Layers", 4, 1, 6),
        F("sizeFalloff", "Size Per Layer (%)", 55, 10, 95),
        F("detailThreshold", "Detail Threshold (%)", 6, 0, 100),
        F("density", "Density (%)", 100, 0, 100),
        F("sizeScale", "Shape Scale (%)", 130, 20, 400),
        F("sizeRandom", "Size Randomness (%)", 40, 0, 100),
        F("jitter", "Position Jitter (%)", 80, 0, 200),
        A("rotation", "Rotation", 0), F("rotationRandom", "Rotation Randomness (%)", 100, 0, 100),
        B("alignToEdges", "Align To Edges"),
        F("strokeThickness", "Stroke Thickness (%)", 22, 2, 100),
        F("wobble", "Hand-Drawn Wobble (%)", 30, 0, 200),
        F("softness", "Edge Softness (px)", 0.8, 0, 40),
        F("shapeOpacity", "Shape Opacity (%)", 90, 0, 100),
        F("colorJitter", "Colour Jitter (%)", 6, 0, 100),
        F("outlineWidth", "Outline Width (px)", 0, 0, 20),
        E("outlineMode", "Outline Colour", ["Darker Shape Colour", "Custom"], 0),
        C("outlineColor", "Custom Outline Colour", "#1A1A1A"), F("outlineOpacity", "Outline Opacity (%)", 80, 0, 100),
        E("background", "Background", ["Blurred Image", "Paper Colour", "Transparent"], 0),
        C("paperColor", "Paper Colour", "#F2EDE3"),
        F("boilRate", "Boil (redraws per second)", 0, 0, 30),
        B("keepAlpha", "Keep Layer Alpha", True),
        F("randomSeed", "Random Seed", 1, 0, 10000),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Low Poly Triangles", "set": {}},
        {"name": "Circle Pointillism", "set": {"shape": 2, "shapeSize": 60, "layers": 5, "wobble": 10}},
        {"name": "Square Tiles", "set": {"shape": 1, "rotationRandom": 15, "wobble": 0, "softness": 0.5}},
        {"name": "Hex Cells", "set": {"shape": 3, "rotationRandom": 0, "jitter": 20, "sizeScale": 120}},
        {"name": "Brush Strokes", "set": {"shape": 5, "alignToEdges": True, "rotationRandom": 15, "sizeScale": 180, "layers": 5}},
        {"name": "Mixed Shapes", "set": {"shape": 6, "outlineWidth": 1}},
        {"name": "Paper Cutouts", "set": {"shape": 0, "background": 1, "outlineWidth": 1.5, "wobble": 60, "shapeOpacity": 100}},
        {"name": "Glass Diamonds", "set": {"shape": 4, "shapeOpacity": 60, "outlineWidth": 1, "outlineMode": 1, "outlineColor": "#FFFFFF"}},
        {"name": "Fine Detail", "set": {"shapeSize": 110, "layers": 6, "sizeFalloff": 65, "detailThreshold": 5}},
        {"name": "Big Abstract", "set": {"shapeSize": 220, "layers": 3, "sizeFalloff": 45, "detailThreshold": 12}},
        {"name": "Boiling Sketch", "set": {"shape": 5, "alignToEdges": True, "background": 1, "boilRate": 8, "wobble": 80, "outlineWidth": 1}},
    ]
    return fx("geometric-filter", "Geometric Filter", "Geometric Filter", "Stylize",
              "Rebuilds the image from many geometric shapes: up to six layers from large to small, detail-gated so"
              " small shapes gather on edges, colour from a blur matching each shape, triangles, squares, circles,"
              " hexagons, diamonds, edge-aligned strokes or a mix, with jitter, rotation, wobble, outlines, opacity,"
              " background choice and a boil rate.",
              params, g.passes, presets=presets)


EFFECTS = [recursive_mosaic(), geometric_filter()]
