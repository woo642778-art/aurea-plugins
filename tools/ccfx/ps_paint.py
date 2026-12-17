"""Pixel Sorter Studio painting tools: MAD PAINTER and Ballpoint counterparts.

MAD PAINTER: layered painterly rendering in the manner of Hertzmann (1998). A smoothed structure tensor gives the
stroke direction (along edges, or a fixed angle). Up to three stroke layers are painted coarse to fine, each in its
own pass: stroke centres sit on a jittered grid, every pixel looks at the strokes of the surrounding cells and keeps
the one on top. Strokes are bent capsules that follow the field, taper, carry bristle streaks and dry-brush gaps,
blend two colours along their length and pile paint at their end. Finer layers only place strokes where the layer
below still differs from the footage (or where detail is high). Each layer writes colour and paint height; the
final pass lights the height (impasto) and lays everything on a woven canvas. Strokes can re-roll at a stroke frame
rate for a hand-painted boil.

Ballpoint: pen drawing on paper. Tone from a smoothed copy of the footage drives up to four hatch layers whose lines
follow the image contours (orientation from the structure tensor, quantised into direction bins and blended, so the
lines stay coherent) or a fixed angle; lines wobble, thicken with pressure, skip on paper grain and gap at random.
Scribble loops (isolines of a noise field), sketchy double outlines from a difference of gaussians, ink blobs, ink
build-up, a colour wash, aged paper with fibres, stains, ruled or grid lines, and a boil frame rate complete it.
"""
from lib import F, I, A, PT, C, B, E, LI, vis
from px_common import G, PX, fx, dir_gauss

TENSOR = PX + r"""
float pt_l(vec2 q_u) { vec4 q_c = texture(aurea_source, q_u); return px_l(px_tosrgb(aurea_unpremultiply(q_c).rgb)) * q_c.a; }
vec4 aurea_main(vec2 uv) {
    vec2 q_t = aurea.resolution.zw * 2.0;
    float q_a = pt_l(uv + vec2(-q_t.x, -q_t.y)), q_b = pt_l(uv + vec2(0.0, -q_t.y)), q_c = pt_l(uv + vec2(q_t.x, -q_t.y));
    float q_d = pt_l(uv + vec2(-q_t.x, 0.0)), q_f = pt_l(uv + vec2(q_t.x, 0.0));
    float q_g = pt_l(uv + vec2(-q_t.x, q_t.y)), q_h = pt_l(uv + vec2(0.0, q_t.y)), q_i = pt_l(uv + vec2(q_t.x, q_t.y));
    float q_gx = (q_c + 2.0 * q_f + q_i) - (q_a + 2.0 * q_d + q_g);
    float q_gy = (q_g + 2.0 * q_h + q_i) - (q_a + 2.0 * q_b + q_c);
    // render-space y may be flipped against layer px; the tensor is invariant to the sign of the gradient
    return vec4(q_gx * q_gx, q_gx * q_gy, q_gy * q_gy, sqrt(q_gx * q_gx + q_gy * q_gy));
}
"""

ORIENT = r"""
// direction ALONG the edges (minor eigenvector of the structure tensor), in layer px
vec2 pt_dir(vec4 q_j) {
    float q_a = q_j.x, q_b = q_j.y, q_c = q_j.z;
    float q_l2 = 0.5 * (q_a + q_c - sqrt((q_a - q_c) * (q_a - q_c) + 4.0 * q_b * q_b));
    vec2 q_v = vec2(q_l2 - q_c, q_b);
    if (dot(q_v, q_v) < 1e-12) q_v = vec2(q_b, q_l2 - q_a);
    if (dot(q_v, q_v) < 1e-12) return vec2(0.0);
    q_v = normalize(q_v);
    q_v.y *= (aurea_layer_uv(vec2(0.0, 1.0)).y - aurea_layer_uv(vec2(0.0)).y) < 0.0 ? -1.0 : 1.0;
    return q_v;
}
float pt_coh(vec4 q_j) {       // coherence 0..1: how clearly oriented the neighbourhood is
    float q_d = sqrt((q_j.x - q_j.z) * (q_j.x - q_j.z) + 4.0 * q_j.y * q_j.y);
    return q_d / max(q_j.x + q_j.z, 1e-6);
}
"""

# ======================================================================== MAD PAINTER
MP_LAYER = PX + ORIENT + r"""
vec2 mp_angle(vec2 q_c, float q_jit) {
    vec4 q_j = texture(mtsb, px_uv(q_c));
    vec2 q_d = pt_dir(q_j);
    float q_fixed = strokeAngle;
    vec2 q_fd = px_rot(vec2(1.0, 0.0), q_fixed);
    float q_f = followEdges * 0.01 * clamp(pt_coh(q_j) * 1.5, 0.0, 1.0) * step(1e-4, dot(q_d, q_d));
    if (dot(q_d, q_fd) < 0.0) q_d = -q_d;
    vec2 q_v = normalize(mix(q_fd, q_d, q_f) + vec2(1e-5, 0.0));
    return px_rot(q_v, q_jit);
}
vec3 mp_col(vec2 q_c, float q_r) {        // footage colour around a point (display space, straight)
    vec4 q_s;
    if (LAYERK == 0) q_s = texture(mcbb, px_uv(q_c));
    else {
        q_s = texture(aurea_source, px_uv(q_c)) * 0.4;
        q_s += texture(aurea_source, px_uv(q_c + vec2(q_r, 0.0))) * 0.15;
        q_s += texture(aurea_source, px_uv(q_c - vec2(q_r, 0.0))) * 0.15;
        q_s += texture(aurea_source, px_uv(q_c + vec2(0.0, q_r))) * 0.15;
        q_s += texture(aurea_source, px_uv(q_c - vec2(0.0, q_r))) * 0.15;
    }
    return px_tosrgb(aurea_unpremultiply(q_s).rgb);
}
vec3 mp_hsvjit(vec3 q_c, vec3 q_h) {
    float q_l = px_l(q_c);
    q_c = mix(vec3(q_l), q_c, 1.0 + (q_h.y - 0.5) * 2.0 * satJitter * 0.01);
    q_c *= 1.0 + (q_h.z - 0.5) * 2.0 * valueJitter * 0.01;
    float q_a = (q_h.x - 0.5) * 2.0 * hueJitter * 0.01745329;
    vec3 q_k = vec3(0.57735);
    q_c = q_c * cos(q_a) + cross(q_k, q_c) * sin(q_a) + q_k * dot(q_k, q_c) * (1.0 - cos(q_a));
    return clamp(q_c, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_prev = PREVREAD;
    if (LAYERK > 0 && float(LAYERK) >= layers) return q_prev;
    vec2 q_p = px_px(uv);
    float q_w = max(brushSize * px_k() * LAYERMUL, 1.5);
    float q_L = max(q_w * strokeLength, q_w);
    float q_sp = max(q_w * spacing * 0.01, 1.0);
    vec2 q_cell = floor(q_p / q_sp);
    int q_R = int(min(ceil(q_L * 0.5 / q_sp + 0.75), 3.0));
    float q_fs = strokeFps > 0.0 ? floor(aurea.time.x * strokeFps + 1e-3) : 0.0;
    float q_bz = -1.0;
    vec2 q_bc = vec2(0.0), q_bd = vec2(1.0, 0.0);
    float q_bu = 0.0, q_bv = 0.0, q_bcov = 0.0, q_bhw = 1.0, q_bb = 0.0;
    vec3 q_bh = vec3(0.0);
    for (int q_j = -3; q_j <= 3; ++q_j) for (int q_i = -3; q_i <= 3; ++q_i) {
        if (abs(q_i) > q_R || abs(q_j) > q_R) continue;
        vec2 q_c = q_cell + vec2(float(q_i), float(q_j));
        vec3 q_h = q_hash3(vec3(q_c, float(LAYERK) * 17.0 + seed + q_fs * 3.1));
        vec3 q_h2 = q_hash3(vec3(q_c.yx + 7.7, float(LAYERK) * 5.0 + seed * 1.3 + q_fs));
        if (q_h2.z > coverage * 0.01) continue;
        vec2 q_ctr = (q_c + 0.5 + (q_h.xy - 0.5) * jitter * 0.01) * q_sp;
        if (LAYERK > 0) {          // refine only where the layer below is still wrong or detail is high
            vec3 q_have = texture(PREVTEX, px_uv(q_ctr)).rgb;
            vec3 q_want = mp_col(q_ctr, q_w * 0.25);
            float q_err = length(px_tosrgb(q_have) - q_want);
            float q_det = texture(mtsb, px_uv(q_ctr)).a;
            if (q_err < refineThreshold * 0.01 && q_det < detailThreshold * 0.01) continue;
        }
        vec2 q_dir = mp_angle(q_ctr, (q_h.z - 0.5) * angleJitter * 0.01745329);
        vec2 q_d = q_p - q_ctr;
        float q_u = dot(q_d, q_dir);
        float q_v = dot(q_d, vec2(-q_dir.y, q_dir.x));
        if (abs(q_u) > q_L * 0.5 + q_w) continue;
        // bend: follow the field towards the stroke ends
        vec2 q_dir2 = mp_angle(q_ctr + q_dir * q_L * 0.5, 0.0);
        if (dot(q_dir2, q_dir) < 0.0) q_dir2 = -q_dir2;
        float q_bend = (q_dir.x * q_dir2.y - q_dir.y * q_dir2.x) * curvature * 0.01;
        q_v -= q_bend * q_u * q_u / max(q_L * 0.5, 1.0);
        float q_un = clamp(q_u / (q_L * 0.5), -1.0, 1.0);
        float q_hw = q_w * 0.5 * (1.0 - taper * 0.01 * q_un * q_un * 0.8) * (0.8 + 0.4 * q_h2.x);
        float q_ext = max(q_L * 0.5 - q_hw, 0.0);
        float q_dd = length(vec2(max(abs(q_u) - q_ext, 0.0), q_v));
        float q_aa = 0.75 + edgeSoftness * 0.01 * q_hw;
        float q_cov = 1.0 - smoothstep(q_hw - q_aa, q_hw, q_dd);
        if (q_cov <= 0.0) continue;
        // bristles: streaks along the stroke, dry brush towards the tail
        float q_br = q_noise(vec3(q_v / q_w * bristleDensity, q_u / q_L * 0.7, q_h.z * 61.0)) * 0.5 + 0.5;
        float q_tail = clamp(q_un * 0.5 + 0.5, 0.0, 1.0);
        float q_dry = dryBrush * 0.01 * q_tail * q_tail;
        q_cov *= smoothstep(q_dry - 0.08, q_dry + 0.08, q_br * (bristles * 0.01) + (1.0 - bristles * 0.01) * 0.9);
        float q_z = q_h2.y + q_cov * 0.001;
        if (q_cov > 0.35 && q_z > q_bz) {
            q_bz = q_z; q_bc = q_ctr; q_bd = q_dir; q_bu = q_un; q_bv = q_v; q_bcov = q_cov; q_bhw = q_hw; q_bb = q_br;
            q_bh = q_h;
        }
    }
    if (q_bz < 0.0) {
        if (LAYERK == 0) return vec4(px_tolin(canvasColor.rgb), 0.0);
        return q_prev;
    }
    // stroke colour: two samples along the stroke, blended along its length, then jittered
    vec3 q_c0 = mp_col(q_bc - q_bd * q_L * 0.3, q_w * 0.25), q_c1 = mp_col(q_bc + q_bd * q_L * 0.3, q_w * 0.25);
    vec3 q_cm = mp_col(q_bc, q_w * 0.25);
    vec3 q_col = mix(q_cm, mix(q_c0, q_c1, q_bu * 0.5 + 0.5), colourBlend * 0.01);
    q_col = mp_hsvjit(q_col, q_bh);
    q_col = mix(q_col, q_col * (0.85 + 0.3 * q_bb), bristleShade * 0.01);   // bristle shading in the colour
    // paint height: rounded across, bristle ridges, a pile at the end of the stroke
    float q_vn = clamp(q_bv / max(q_bhw, 1e-3), -1.0, 1.0);
    float q_ht = sqrt(max(1.0 - q_vn * q_vn, 0.0)) * (0.55 + 0.45 * q_bb) + 0.35 * smoothstep(0.55, 1.0, q_bu);
    q_ht *= LAYERH;
    float q_op = strokeOpacity * 0.01 * q_bcov;
    vec3 q_lin = px_tolin(q_col);
    return vec4(mix(q_prev.rgb, q_lin, q_op), mix(q_prev.a, q_ht, q_op));
}
"""

MP_FINAL = PX + r"""
float mp_h(vec2 q_p) {
    float q_h = texture(TOP, px_uv(q_p)).a * impasto;
    // woven canvas: shows through where the paint is thin
    vec2 q_c = q_p / max(canvasScale * px_k(), 0.5);
    float q_wv = sin(q_c.x * 3.14159) * sin(q_c.y * 3.14159);
    float q_wf = (step(0.0, sin(q_c.x * 1.5708 + 0.3)) * 2.0 - 1.0) * (step(0.0, sin(q_c.y * 1.5708)) * 2.0 - 1.0);
    float q_cv = (0.5 + 0.5 * q_wv * q_wf) * canvasTexture * 0.01;
    return q_h + q_cv * (1.0 - clamp(q_h * 0.6, 0.0, 1.0)) * 2.0;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    vec4 q_t = texture(TOP, uv);
    vec3 q_c = q_t.rgb;
    float q_e = max(px_k(), 0.5);
    float q_hx = mp_h(q_p + vec2(q_e, 0.0)) - mp_h(q_p - vec2(q_e, 0.0));
    float q_hy = mp_h(q_p + vec2(0.0, q_e)) - mp_h(q_p - vec2(0.0, q_e));
    vec3 q_n = normalize(vec3(-q_hx, -q_hy, 2.0 / max(px_k(), 0.25)));
    vec3 q_l = normalize(vec3(px_rot(vec2(1.0, 0.0), lightAngle), lightHeight));
    float q_dif = mix(1.0, max(dot(q_n, q_l), 0.0) / max(q_l.z, 0.05), shading * 0.01);
    float q_sp = pow(max(reflect(-q_l, q_n).z, 0.0), max(gloss, 1.0)) * specular * 0.01;
    q_c = q_c * q_dif + vec3(q_sp);
    // grading in display space
    vec3 q_s = px_tosrgb(max(q_c, 0.0));
    q_s = mix(vec3(px_l(q_s)), q_s, saturation * 0.01);
    q_s = (q_s - 0.5) * contrast * 0.01 + 0.5;
    q_c = px_tolin(clamp(q_s, 0.0, 1.0));
    float q_a = paintOutside > 0.5 ? 1.0 : q_src.a;
    vec4 q_out = vec4(q_c * q_a, q_a);
    if (viewMode > 0.5) q_out = vec4(vec3(mp_h(q_p) * 0.4), 1.0);
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def mad_painter():
    g = G()
    g.add(TENSOR, "mt", 0.5)
    dir_gauss(g, "mts", "mt", "max(brushSize * 0.35, 2.0) * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    dir_gauss(g, "mcb", "aurea_source", "brushSize * simplify * 0.01 * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)",
              0.5, prelude=PX)
    layers = [(0, 1.0, 1.0, 0.5), (1, 0.55, 0.8, 0.75), (2, 0.3, 0.6, 1.0)]
    prev = None
    for k, mul, hmul, sc in layers:
        body = MP_LAYER.replace("LAYERK", str(k)).replace("LAYERMUL", f"{mul:.3f}").replace("LAYERH", f"{hmul:.3f}")
        if prev is None:
            body = body.replace("PREVREAD", "vec4(0.0)").replace("PREVTEX", "mcbb")
            ins = ["mtsb", "mcbb"]
        else:
            body = body.replace("PREVREAD", f"texture({prev}, uv)").replace("PREVTEX", prev)
            ins = ["mtsb", "mcbb", prev]
        g.add(body, f"ml{k}", sc, ins)
        prev = f"ml{k}"
    g.final(MP_FINAL.replace("TOP", prev), [prev])
    params = [
        F("brushSize", "Brush Size (px)", 28, 2, 400),
        F("strokeLength", "Stroke Length (x size)", 3, 1, 12),
        F("spacing", "Stroke Spacing (%)", 55, 15, 200),
        F("coverage", "Coverage (%)", 100, 0, 100),
        F("jitter", "Position Jitter (%)", 90, 0, 100),
        I("layers", "Detail Layers", 3, 1, 3),
        F("refineThreshold", "Refine Threshold (%)", 6, 0, 100),
        F("detailThreshold", "Detail Threshold (%)", 25, 0, 400),
        F("followEdges", "Follow Edges (%)", 85, 0, 100),
        A("strokeAngle", "Stroke Angle", 35),
        F("angleJitter", "Angle Jitter (deg)", 12, 0, 180),
        F("curvature", "Stroke Curvature (%)", 120, 0, 400),
        F("taper", "Taper (%)", 45, 0, 100),
        F("edgeSoftness", "Edge Softness (%)", 8, 0, 100),
        F("strokeOpacity", "Paint Opacity (%)", 100, 0, 100),
        F("bristles", "Bristles (%)", 70, 0, 100),
        F("bristleDensity", "Bristle Density", 6, 0.5, 40),
        F("bristleShade", "Bristle Shading (%)", 40, 0, 100),
        F("dryBrush", "Dry Brush (%)", 35, 0, 100),
        F("simplify", "Colour Simplification (%)", 30, 0, 200),
        F("colourBlend", "Colour Blend Along Stroke (%)", 50, 0, 100),
        F("hueJitter", "Hue Jitter (deg)", 4, 0, 180),
        F("satJitter", "Saturation Jitter (%)", 8, 0, 100),
        F("valueJitter", "Value Jitter (%)", 6, 0, 100),
        F("impasto", "Impasto Depth", 3, 0, 30),
        A("lightAngle", "Light Direction", -135), F("lightHeight", "Light Height", 1.2, 0.05, 5),
        F("shading", "Shading (%)", 60, 0, 200),
        F("specular", "Specular (%)", 12, 0, 200), F("gloss", "Gloss", 30, 1, 300),
        C("canvasColor", "Canvas Colour", "#E9E1CF"),
        F("canvasTexture", "Canvas Texture (%)", 30, 0, 200),
        F("canvasScale", "Canvas Weave (px)", 2.5, 0.5, 30),
        F("saturation", "Saturation (%)", 110, 0, 300),
        F("contrast", "Contrast (%)", 105, 0, 300),
        F("strokeFps", "Stroke Frame Rate (0 = still)", 0, 0, 60),
        I("seed", "Random Seed", 1, 0, 9999),
        B("paintOutside", "Paint Outside Layer Alpha", False),
        E("viewMode", "View", ["Result", "Paint Height"], 0),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Oil Painting", "set": {}},
        {"name": "Impressionist Dabs", "set": {"brushSize": 16, "strokeLength": 1.6, "followEdges": 40,
                                                 "angleJitter": 30, "hueJitter": 10, "satJitter": 20,
                                                 "saturation": 125, "impasto": 2.5}},
        {"name": "Expressionist Swirls", "set": {"brushSize": 34, "strokeLength": 6, "curvature": 300,
                                                   "hueJitter": 18, "satJitter": 25, "saturation": 140,
                                                   "followEdges": 100}},
        {"name": "Thick Impasto", "set": {"impasto": 9, "specular": 40, "shading": 90, "bristles": 90}},
        {"name": "Palette Knife", "set": {"brushSize": 46, "strokeLength": 2.2, "bristles": 10, "taper": 0,
                                            "impasto": 6, "specular": 60, "gloss": 80, "dryBrush": 10}},
        {"name": "Pointillism", "set": {"brushSize": 9, "strokeLength": 1, "spacing": 70, "taper": 0, "bristles": 0,
                                          "layers": 2, "hueJitter": 25, "satJitter": 30, "saturation": 150,
                                          "impasto": 1.5, "canvasTexture": 10}},
        {"name": "Watercolour", "set": {"impasto": 0.3, "strokeOpacity": 55, "edgeSoftness": 70, "bristles": 30,
                                          "specular": 0, "shading": 10, "canvasTexture": 60, "canvasScale": 4,
                                          "simplify": 60, "saturation": 95}},
        {"name": "Sketchy Underpainting", "set": {"coverage": 70, "layers": 1, "brushSize": 22, "dryBrush": 60,
                                                    "canvasTexture": 50}},
        {"name": "Fine Detail Portrait", "set": {"brushSize": 18, "refineThreshold": 3, "detailThreshold": 10}},
        {"name": "Boiling Paint (12 fps)", "set": {"strokeFps": 12}},
        {"name": "Diagonal Strokes", "set": {"followEdges": 0, "strokeAngle": 45, "angleJitter": 8}},
        {"name": "Pastel", "set": {"bristles": 95, "bristleDensity": 14, "dryBrush": 70, "impasto": 0.8,
                                     "specular": 0, "canvasTexture": 90, "saturation": 85, "contrast": 90}},
    ]
    return fx("mad-painter", "MAD PAINTER", "MAD PAINTER", "Stylize",
              "Painterly rendering: up to three coarse-to-fine stroke layers (each refines only where the layer below"
              " still differs from the footage), strokes that follow a smoothed structure-tensor field or a fixed"
              " angle, bend, taper, carry bristles and dry brush, blend two colours along their length and pile paint"
              " at their end; colour simplification and HSV jitter; impasto lighting with specular, woven canvas, a"
              " stroke frame rate for boiling animation, and a paint-height view.",
              params, g.passes, presets=presets)


# ======================================================================== Ballpoint
BP_FINAL = PX + ORIENT + r"""
float bp_tone(vec2 q_u) {
    vec4 q_c = texture(bt1b, q_u);
    float q_l = px_l(px_tosrgb(aurea_unpremultiply(q_c).rgb));
    q_l = mix(1.0, q_l, q_c.a);                                       // transparent areas read as blank paper
    q_l = pow(clamp(q_l, 0.0, 1.0), max(gamma, 0.05));
    return clamp((q_l - 0.5) * contrast * 0.01 + 0.5 + brightness * 0.01, 0.0, 1.0);
}
float bp_seed() { return seed + (boilFps > 0.0 ? floor(aurea.time.x * boilFps + 1e-3) * 13.7 : 0.0); }
vec2 bp_wob(vec2 q_p, float q_k) {                                    // hand wobble of the pen
    vec2 q_s = q_p / max(wobbleScale * px_k(), 1.0);
    float q_sd = bp_seed() + q_k * 3.3;
    return vec2(q_noise(vec3(q_s, q_sd)), q_noise(vec3(q_s + 9.1, q_sd + 2.0))) * wobble * px_k();
}
// one set of parallel lines at angle q_a, present where darkness > q_thr
float bp_hatch(vec2 q_p, float q_a, float q_d, float q_thr, float q_k) {
    if (q_d <= q_thr) return 0.0;
    vec2 q_n = vec2(-sin(q_a), cos(q_a)), q_t = vec2(cos(q_a), sin(q_a));
    vec2 q_q = q_p + bp_wob(q_p, q_k);
    float q_s = max(lineSpacing * px_k(), 1.0);
    float q_c = dot(q_q, q_n) / q_s + q_k * 0.37;
    float q_id = floor(q_c);
    // every line is drawn by hand: its own offset, weight and ink load
    vec3 q_lh = q_hash3(vec3(q_id, q_k * 7.1 + 3.0, bp_seed()));
    float q_f = abs(fract(q_c) - 0.5 - (q_lh.x - 0.5) * lineJitter * 0.006) * q_s;
    float q_pr = smoothstep(q_thr, q_thr + 0.35, q_d);                 // pressure grows with darkness
    float q_w = lineWidth * px_k() * (0.55 + 0.9 * q_pr * pressure * 0.01 + (1.0 - pressure * 0.01) * 0.45);
    float q_along = dot(q_q, q_t);
    float q_gap = q_noise(vec3(q_along / max(gapLength * px_k(), 1.0), q_id * 1.73, bp_seed() + q_k));
    float q_g = smoothstep(gaps * 0.02 - 1.0, gaps * 0.02 - 0.85, q_gap);
    float q_line = 1.0 - smoothstep(q_w * 0.5 - 0.6, q_w * 0.5 + 0.6, q_f);
    // strokes start and stop: lines fade in at the layer threshold
    return q_line * q_g * mix(1.0, q_pr, 0.6) * (1.0 - lineVariation * 0.01 * q_lh.y * 0.6);
}
float bp_hatchset(vec2 q_p, float q_base, float q_d) {
    float q_ink = 0.0;
    int q_n = int(hatchLayers + 0.5);
    for (int q_k = 0; q_k < 4; ++q_k) {
        if (q_k >= q_n) break;
        float q_thr = (float(q_k) + 0.4) / (float(q_n) + 0.4) * density;
        q_thr = clamp(1.0 - q_thr, 0.0, 1.0);
        q_thr = mix(q_thr, q_thr * q_thr, 0.3);
        float q_a = q_base + float(q_k) * crossAngle * 0.01745329;
        float q_h = bp_hatch(q_p, q_a, q_d, q_thr * 0.95, float(q_k));
        q_ink = 1.0 - (1.0 - q_ink) * (1.0 - q_h * inkOpacity * 0.01);
    }
    return q_ink;
}
float bp_dog(vec2 q_u) {
    vec4 q_a = texture(bt1b, q_u), q_b = texture(bt2b, q_u);
    float q_la = mix(1.0, px_l(px_tosrgb(aurea_unpremultiply(q_a).rgb)), q_a.a);
    float q_lb = mix(1.0, px_l(px_tosrgb(aurea_unpremultiply(q_b).rgb)), q_b.a);
    return q_la - q_lb;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_src = texture(aurea_source, uv);
    vec2 q_p = px_px(uv);
    float q_t = bp_tone(uv);
    float q_d = 1.0 - q_t;
    float q_ink = 0.0;
    // hatching that follows the contours: blend two of eight direction bins
    if (hatchLayers > 0.5) {
        float q_fixed = hatchAngle * 1.0;
        float q_base = q_fixed;
        float q_w = 0.0;
        vec4 q_j = texture(btsb, uv);
        vec2 q_dir = pt_dir(q_j);
        float q_fol = followContours * 0.01 * clamp(pt_coh(q_j) * 2.0, 0.0, 1.0) * step(1e-4, dot(q_dir, q_dir));
        if (q_fol > 0.001) {
            float q_th = atan(q_dir.y, q_dir.x);
            q_th = mod(q_th, 3.14159265);
            float q_bin = 3.14159265 / 8.0;
            float q_b0 = floor(q_th / q_bin);
            float q_fr = smoothstep(0.4, 0.6, fract(q_th / q_bin));
            float q_i0 = bp_hatchset(q_p, q_b0 * q_bin, q_d);
            float q_i1 = bp_hatchset(q_p, (q_b0 + 1.0) * q_bin, q_d);
            float q_flow = mix(q_i0, q_i1, q_fr);
            float q_fix = bp_hatchset(q_p, q_fixed, q_d);
            q_ink = mix(q_fix, q_flow, q_fol);
        } else {
            q_ink = bp_hatchset(q_p, q_fixed, q_d);
        }
    }
    // scribble loops: isolines of a noise field where it is dark
    if (scribble > 0.0) {
        vec2 q_s = (q_p + bp_wob(q_p, 7.0)) / max(scribbleScale * px_k(), 1.0);
        float q_v = q_fbm(vec3(q_s, bp_seed() * 0.31), 3, 0.5, 2.0) * scribbleDensity * (0.4 + 1.2 * q_d);
        float q_gv = length(vec2(dFdx(q_v), dFdy(q_v))) + 1e-5;        // isoline spacing per pixel
        float q_dpx = abs(fract(q_v + 0.5) - 0.5) / q_gv;               // distance to the nearest loop in px
        float q_lw = lineWidth * px_k() * 0.5;
        float q_li = 1.0 - smoothstep(q_lw - 0.6, q_lw + 0.6, q_dpx);
        q_li *= step(q_gv, 0.5);                                         // drop loops crowded below 2 px
        float q_m = smoothstep(1.0 - scribble * 0.01, 1.0 - scribble * 0.01 + 0.3, q_d);
        q_ink = 1.0 - (1.0 - q_ink) * (1.0 - q_li * q_m * inkOpacity * 0.01);
    }
    // sketchy outlines: dark side of a difference of gaussians, drawn twice with different wobble
    if (outline > 0.0) {
        float q_ol = 0.0;
        for (int q_r = 0; q_r < 2; ++q_r) {
            if (q_r >= int(outlinePasses + 0.5)) break;
            vec2 q_o = bp_wob(q_p, 20.0 + float(q_r) * 5.0) * (1.0 + float(q_r) * 0.8);
            float q_e = bp_dog(px_uv(q_p + q_o)) * outline * 0.1;
            float q_l = smoothstep(outlineThreshold * 0.01, outlineThreshold * 0.01 + 0.15, -q_e);
            q_ol = max(q_ol, q_l * (q_r == 0 ? 1.0 : 0.7));
        }
        q_ink = 1.0 - (1.0 - q_ink) * (1.0 - q_ol * inkOpacity * 0.01);
    }
    // ink blobs where the pen rested
    if (blobs > 0.0) {
        float q_bs = max(lineSpacing * 3.0 * px_k(), 2.0);
        vec2 q_c = floor(q_p / q_bs);
        vec3 q_h = q_hash3(vec3(q_c, bp_seed() + 5.0));
        vec2 q_bp = (q_c + q_h.xy) * q_bs;
        float q_r = lineWidth * px_k() * (1.0 + 1.5 * q_h.z);
        float q_bl = (1.0 - smoothstep(q_r - 0.7, q_r + 0.7, length(q_p - q_bp)))
                   * step(q_h.z, blobs * 0.01) * smoothstep(0.35, 0.8, 1.0 - bp_tone(px_uv(q_bp)));
        q_ink = max(q_ink, q_bl);
    }
    // paper grain: ink skips on the raised fibres
    vec2 q_pg = q_p / max(paperGrainScale * px_k(), 0.3);
    float q_fib = q_fbm(vec3(q_pg * vec2(1.0, 0.25), 3.0), 3, 0.5, 2.0) * 0.5 + 0.5;
    float q_grain = q_noise(vec3(q_pg * 2.3, 9.0)) * 0.5 + 0.5;
    q_ink *= 1.0 - paperGrain * 0.01 * smoothstep(0.55, 0.9, q_grain) * 0.7;
    q_ink = clamp(q_ink, 0.0, 1.0);
    // paper
    vec3 q_pap = paperColor.rgb;
    q_pap *= 1.0 - (q_fib - 0.5) * 0.06 * paperGrain * 0.01;
    float q_st = q_fbm(vec3(q_p / max(400.0 * px_k(), 1.0), 4.2), 4, 0.55, 2.0);
    q_pap *= 1.0 - smoothstep(0.1, 0.7, q_st) * 0.18 * paperAge * 0.01;
    q_pap = mix(q_pap, q_pap * vec3(1.0, 0.93, 0.78), paperAge * 0.004);
    vec2 q_vu = px_px(uv) / aurea.layer.xy - 0.5;
    q_pap *= 1.0 - dot(q_vu, q_vu) * vignette * 0.012;
    int q_rl = int(ruling + 0.5);
    if (q_rl > 0) {
        float q_rs = max(ruleSpacing * px_k(), 4.0);
        float q_ly = abs(fract(q_p.y / q_rs) - 0.5) * q_rs;
        float q_lx = abs(fract(q_p.x / q_rs) - 0.5) * q_rs;
        float q_lw = 0.6 * px_k() + 0.4;
        float q_rln = 1.0 - smoothstep(q_lw, q_lw + 0.8, q_ly);
        if (q_rl == 2) q_rln = max(q_rln, 1.0 - smoothstep(q_lw, q_lw + 0.8, q_lx));
        if (q_rl == 3) q_rln = (1.0 - smoothstep(q_lw * 1.6, q_lw * 1.6 + 0.8, length(vec2(q_lx, q_ly))));
        q_pap = mix(q_pap, q_pap * ruleColor.rgb, q_rln * 0.55);
        if (q_rl == 1) {
            float q_mx = abs(q_p.x - 0.12 * aurea.layer.x);
            q_pap = mix(q_pap, q_pap * vec3(1.0, 0.55, 0.55), (1.0 - smoothstep(q_lw, q_lw + 0.8, q_mx)) * 0.6);
        }
    }
    // colour wash from the footage
    vec3 q_fc = px_tosrgb(aurea_unpremultiply(texture(bt2b, uv)).rgb);
    vec3 q_wash = mix(vec3(1.0), mix(vec3(px_l(q_fc)), q_fc, 1.4), wash * 0.01 * smoothstep(0.0, 0.6, q_d + 0.2));
    // ink colour: ballpoint ink darkens where lines cross (multiply), with a slightly lighter body
    vec3 q_inkc = inkColor.rgb;
    vec3 q_paper = px_tosrgb(q_pap) * clamp(q_wash, 0.0, 1.5);
    vec3 q_res = q_paper * mix(vec3(1.0), q_inkc, q_ink);
    vec3 q_lin = px_tolin(clamp(q_res, 0.0, 1.0));
    vec4 q_out;
    if (paperMode > 0.5) {                                             // ink only, on transparency
        q_out = vec4(px_tolin(q_inkc) * q_ink, q_ink);
    } else {
        q_out = vec4(q_lin, 1.0);
    }
    if (keepAlpha > 0.5) q_out *= q_src.a;
    return mix(q_src, q_out, mixAmount * 0.01);
}
"""


def ballpoint():
    g = G()
    g.add(TENSOR, "bt", 0.5)
    dir_gauss(g, "bts", "bt", "max(flowSmooth, 0.5) * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    dir_gauss(g, "bt1", "aurea_source", "toneSmooth * px_k()", "vec2(1.0, 0.0)", "vec2(0.0, 1.0)", 0.5, prelude=PX)
    dir_gauss(g, "bt2", "aurea_source", "toneSmooth * 1.6 * px_k() + outlineWidth * px_k()", "vec2(1.0, 0.0)",
              "vec2(0.0, 1.0)", 0.5, prelude=PX)
    g.final(BP_FINAL, ["btsb", "bt1b", "bt2b"])
    params = [
        F("brightness", "Brightness (%)", 0, -100, 100),
        F("contrast", "Contrast (%)", 115, 0, 400),
        F("gamma", "Gamma", 1, 0.2, 4),
        F("toneSmooth", "Tone Smoothing (px)", 2, 0, 50),
        I("hatchLayers", "Hatch Layers", 3, 0, 4),
        F("density", "Density", 1, 0.1, 2),
        F("lineSpacing", "Line Spacing (px)", 7, 1, 80),
        F("lineWidth", "Line Width (px)", 1.1, 0.3, 20),
        F("lineJitter", "Line Spacing Jitter (%)", 45, 0, 100),
        F("lineVariation", "Line Weight Variation (%)", 50, 0, 100),
        F("pressure", "Pen Pressure (%)", 60, 0, 100),
        F("followContours", "Follow Contours (%)", 75, 0, 100),
        F("flowSmooth", "Contour Smoothing (px)", 10, 0, 200),
        A("hatchAngle", "Hatch Angle", 45),
        F("crossAngle", "Cross Angle (deg)", 70, 0, 180),
        F("wobble", "Hand Wobble (px)", 1.5, 0, 40),
        F("wobbleScale", "Wobble Scale (px)", 60, 2, 2000),
        F("gaps", "Pen Skips (%)", 30, 0, 100),
        F("gapLength", "Skip Length (px)", 70, 2, 1000),
        F("scribble", "Scribble (%)", 0, 0, 100),
        F("scribbleScale", "Scribble Scale (px)", 60, 4, 2000),
        F("scribbleDensity", "Scribble Density", 6, 1, 40),
        F("outline", "Outline Strength", 6, 0, 40),
        F("outlineThreshold", "Outline Threshold (%)", 2, 0, 50),
        F("outlineWidth", "Outline Width (px)", 1.5, 0, 30),
        I("outlinePasses", "Sketch Passes", 2, 1, 2),
        F("blobs", "Ink Blobs (%)", 3, 0, 100),
        C("inkColor", "Ink Colour", "#1D2A80"),
        F("inkOpacity", "Ink Opacity (%)", 85, 0, 100),
        F("wash", "Colour Wash (%)", 0, 0, 100),
        C("paperColor", "Paper Colour", "#F3EBD8"),
        F("paperGrain", "Paper Grain (%)", 50, 0, 200),
        F("paperGrainScale", "Grain Scale (px)", 3, 0.3, 30),
        F("paperAge", "Paper Age (%)", 35, 0, 200),
        F("vignette", "Vignette (%)", 30, 0, 200),
        E("ruling", "Paper Ruling", ["Plain", "Lined", "Grid", "Dot Grid"], 0),
        F("ruleSpacing", "Ruling Spacing (px)", 48, 4, 400),
        C("ruleColor", "Ruling Colour", "#7FA6D9"),
        E("paperMode", "Output", ["Ink On Paper", "Ink Only (transparent)"], 0),
        F("boilFps", "Boil Frame Rate (0 = still)", 0, 0, 30),
        I("seed", "Random Seed", 1, 0, 9999),
        B("keepAlpha", "Keep Layer Alpha", False),
        F("mixAmount", "Mix (%)", 100, 0, 100),
    ]
    presets = [
        {"name": "Blue Ballpoint", "set": {}},
        {"name": "Black Fineliner", "set": {"inkColor": "#141414", "lineWidth": 1, "wobble": 0.6, "gaps": 5,
                                              "paperColor": "#F7F6F2", "paperAge": 0}},
        {"name": "Dense Crosshatch", "set": {"hatchLayers": 4, "lineSpacing": 3.5, "density": 1.3}},
        {"name": "Contour Lines", "set": {"followContours": 100, "hatchLayers": 2, "crossAngle": 0,
                                            "flowSmooth": 20}},
        {"name": "Scribble Shading", "set": {"hatchLayers": 0, "scribble": 80, "scribbleScale": 40,
                                               "scribbleDensity": 8}},
        {"name": "Notebook Doodle", "set": {"ruling": 1, "paperColor": "#FBFBF6", "paperAge": 10,
                                              "scribble": 35, "wobble": 2.5}},
        {"name": "Graph Paper Study", "set": {"ruling": 2, "ruleSpacing": 30, "paperColor": "#F6F8F4",
                                                "inkColor": "#2A2A2A", "paperAge": 0}},
        {"name": "Red Pen", "set": {"inkColor": "#B21E24", "hatchLayers": 2}},
        {"name": "Coloured Wash", "set": {"wash": 70, "inkColor": "#2A2A44"}},
        {"name": "Loose Sketch", "set": {"outline": 12, "outlinePasses": 2, "hatchLayers": 1, "wobble": 4,
                                           "gaps": 40, "lineSpacing": 8}},
        {"name": "Old Letter", "set": {"paperAge": 150, "inkColor": "#3B2A1A", "vignette": 90, "paperGrain": 120}},
        {"name": "Boiling Animation", "set": {"boilFps": 8, "wobble": 2.5}},
        {"name": "Ink Only", "set": {"paperMode": 1}},
    ]
    return fx("ballpoint", "Ballpoint", "Ballpoint", "Stylize",
              "Ballpoint pen drawing: up to four hatch layers driven by tone that follow the image contours"
              " (structure-tensor orientation in blended direction bins) or a fixed angle, with pressure, hand wobble,"
              " pen skips, scribble loops, sketchy double outlines from a difference of gaussians, ink blobs and ink"
              " build-up; aged paper with grain, stains, vignette and plain / lined / grid / dot-grid ruling, a colour"
              " wash, ink-only output and a boil frame rate.",
              params, g.passes, presets=presets)


EFFECTS = [mad_painter(), ballpoint()]
