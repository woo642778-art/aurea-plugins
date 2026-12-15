"""CC Transition (v3: AE parameter parity).

Every transition edge is a signed distance (or a value with its screen derivative) turned into exact coverage,
so wipes are anti-aliased at any angle and speed. Gradient-driven wipes (Glass Wipe, Image Wipe, Warpomatic)
read their maps through an exact gaussian, and their refractive warps follow the continuous gradient of that
map. Twister is a closed-form ribbon: each slice across the axis turns by its own angle, seen in perspective,
with the back side, shading and anti-aliased ribbon edges.
"""
from lib import F, A, PT, C, B, E, LI, PROPERTY_OPTIONS, vis, static
from qlib import gauss_hv
from cc_common import G, fx, bump_graph, BUMP_READ


def _cv():
    return "clamp(completion * 0.01, 0.0, 1.0)"


# ---------------------------------------------------------------- Glass Wipe
def glass_wipe():
    g, h = bump_graph("gradientLayer", prop_id="4.0", soft_expr="softness * 0.5 + 0.8")
    body = BUMP_READ + rf"""
vec4 aurea_main(vec2 uv) {{
    float q_c = {_cv()};
    vec3 q_b = cc_bump({h}, uv);
    float q_w = 0.12;
    float q_t = q_c * (1.0 + 2.0 * q_w) - q_w;
    float q_m = smoothstep(q_t - q_w, q_t + q_w, q_b.x);
    float q_band = 1.0 - abs(2.0 * q_m - 1.0);
    vec2 q_n = q_b.yz / max(length(q_b.yz), 1e-4) * min(length(q_b.yz) * 40.0, 1.0);
    vec2 q_d = q_n * displacementAmount * 2.0 * q_band;
    vec4 q_src = q_warp(aurea_source, uv + aurea_px_to_uv(q_d));
    vec4 q_rev = layerToReveal_connected ? texture(layerToReveal, uv - aurea_px_to_uv(q_d)) : vec4(0.0);
    return mix(q_rev, q_src, q_m);
}}"""
    return fx("glass-wipe", "CC Glass Wipe", "Transition",
              "Wipes to the reveal layer in the order of a gradient layer's luminance (the layer itself when none), "
              "melting through glass: along the moving edge both images are refracted by the continuous gradient "
              "of the softened map (exact gaussian of the Softness).",
              [F("completion", "Completion", 50, 0, 100), LI("layerToReveal", "Layer to Reveal"),
               LI("gradientLayer", "Gradient Layer"), F("softness", "Softness", 20, 0, 100),
               F("displacementAmount", "Displacement Amount", 10, 0, 100)],
              g.final(body, [h]), margin=40,
              presets=[{"id": "melt", "name": "Glass Melt", "set": {"softness": 40, "displacementAmount": 30}},
                       {"id": "crisp", "name": "Crisp Glass", "set": {"softness": 8, "displacementAmount": 15}}])


# ---------------------------------------------------------------- Grid Wipe
GRID = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    float q_c = clamp(completion * 0.01, 0.0, 1.0);
    if (q_c <= 0.0) return q_s;
    vec2 q_p = cc_lp(uv); vec2 q_ctr = cc_lp(center);
    float q_cs = cos(rotation); float q_sn = sin(rotation);
    vec2 q_q = mat2(q_cs, -q_sn, q_sn, q_cs) * (q_p - q_ctr);
    float q_ts = max(aurea.layer.x / max(tiles, 1.0), 2.0);
    vec2 q_cell = floor(q_q / q_ts + 0.5);
    vec2 q_l = q_q - q_cell * q_ts;
    // delay by the tile's distance from the centre (normalised to the farthest corner)
    float q_md = length(aurea.layer.xy) * 0.5;
    float q_dn = clamp(length(q_cell * q_ts) / q_md, 0.0, 1.0);
    if (reverseTransition > 0.5) q_dn = 1.0 - q_dn;
    const float q_sp = 0.6;
    float q_lp = clamp((q_c * (1.0 + q_sp) - q_dn * q_sp), 0.0, 1.0);
    float q_h = q_ts * 0.5;
    int q_sh = cc_i(shape);
    float q_d;
    if (q_sh == 0) q_d = abs(q_l.x) - q_h * q_lp * 1.0001;
    else if (q_sh == 1) q_d = length(q_l) - q_h * 1.4143 * q_lp;
    else q_d = max(abs(q_l.x), abs(q_l.y)) - q_h * q_lp * 1.0001;
    float q_feather = max(border, 0.0) + 1.0 / aurea.layer.z;
    float q_keep = clamp(0.5 + q_d / q_feather, 0.0, 1.0);
    if (q_lp >= 1.0) q_keep = 0.0;
    return q_s * q_keep;
}
"""


# ---------------------------------------------------------------- Image Wipe
def image_wipe():
    g, h = bump_graph("gradientLayer", soft_expr="blur * 0.5 + 0.35")
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_s = texture(aurea_source, uv);
    float q_c = clamp(completion * 0.01, 0.0, 1.0);
    float q_v = texture({h}, uv).r;
    if (inverseGradient > 0.5) q_v = 1.0 - q_v;
    float q_sf = borderSoftness * 0.01;
    if (autoSoftness > 0.5) q_sf *= 4.0 * q_c * (1.0 - q_c) + 0.05;
    float q_t = q_c * (1.0 + q_sf);
    float q_aa = fwidth(q_v);
    float q_keep = smoothstep(q_t - q_sf - q_aa, q_t + q_aa, q_v);
    return q_s * q_keep;
}}"""
    return fx("image-wipe", "CC Image Wipe", "Transition",
              "Wipes the layer away in the order of a gradient layer's property (the layer itself when none). The "
              "map is softened by an exact gaussian (Blur); the edge has the Border Softness (scaled over the "
              "transition with Auto Softness) and is anti-aliased from the map's screen derivative.",
              [F("completion", "Completion", 50, 0, 100), F("borderSoftness", "Border Softness", 20, 0, 100),
               B("autoSoftness", "Auto Softness", False), LI("gradientLayer", "Gradient Layer"),
               E("property", "Property", PROPERTY_OPTIONS, 4), F("blur", "Blur", 0, 0, 100),
               B("inverseGradient", "Inverse Gradient", False)],
              g.final(body, [h]), margin=40,
              presets=[{"id": "soft-dissolve", "name": "Soft Luma Dissolve", "set": {"borderSoftness": 60, "blur": 10}},
                       {"id": "hard-edge", "name": "Hard Edge", "set": {"borderSoftness": 2}},
                       {"id": "hue-wipe", "name": "Hue Wipe", "set": {"property": 6, "borderSoftness": 25}}])


# ---------------------------------------------------------------- Jaws
JAWS = r"""
float jw_prof(float q_s, float q_W, float q_H, int q_sh) {
    float q_x = q_s / max(q_W, 1.0);
    float q_f = fract(q_x);
    if (q_sh == 0) return q_H * (abs(q_f - 0.5) * 2.0 - 0.5);                              // spikes
    if (q_sh == 1) return q_H * (clamp((abs(q_f - 0.5) * 2.0 - 0.5) * 3.0, -0.5, 0.5));    // robo jaw (bevelled)
    if (q_sh == 2) return q_H * (q_f < 0.5 ? -0.5 : 0.5);                                  // block
    return q_H * 0.5 * cos(6.2831853 * q_x);                                              // waves
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_t = vec2(cos(direction), sin(direction)); vec2 q_n = vec2(-q_t.y, q_t.x);
    float q_s = dot(q_p - q_c, q_t); float q_d = dot(q_p - q_c, q_n);
    float q_H = height * 0.01 * min(aurea.layer.x, aurea.layer.y) * 0.25;
    float q_W = width * 0.01 * aurea.layer.x * 0.25;
    int q_sh = cc_i(shape);
    vec2 q_hl = aurea.layer.xy * 0.5;
    float q_en = abs(q_n.x) * q_hl.x + abs(q_n.y) * q_hl.y + abs(dot(q_c - q_hl, q_n));
    float q_O = clamp(completion * 0.01, 0.0, 1.0) * (q_en + q_H);
    float q_f = jw_prof(q_s, q_W, q_H, q_sh);
    float q_z = aurea.layer.z;
    // upper jaw moved by -O, lower jaw by +O; coverage from the profile distance in output pixels
    float q_du = (q_d + q_O) - q_f; float q_dl = (q_d - q_O) - q_f;
    float q_gu = max(fwidth(q_du), 1.0 / q_z); float q_gl = max(fwidth(q_dl), 1.0 / q_z);
    float q_cu = clamp(0.5 - q_du / q_gu, 0.0, 1.0);
    float q_cl = clamp(0.5 + q_dl / q_gl, 0.0, 1.0);
    vec4 q_U = q_warp(aurea_source, uv + aurea_px_to_uv(q_n * q_O));
    vec4 q_L = q_warp(aurea_source, uv - aurea_px_to_uv(q_n * q_O));
    vec2 q_lu = (q_p + q_n * q_O) / aurea.layer.xy; vec2 q_ll = (q_p - q_n * q_O) / aurea.layer.xy;
    return q_U * q_cu * cc_cover(q_lu) + q_L * q_cl * cc_cover(q_ll) * (1.0 - q_cu);
}
"""

# ---------------------------------------------------------------- Light Wipe
LIGHTW = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    float q_cs = cos(direction); float q_sn = sin(direction);
    vec2 q_q = mat2(q_cs, -q_sn, q_sn, q_cs) * (q_p - q_c);
    int q_sh = cc_i(shape);
    float q_d = q_sh == 0 ? abs(q_q.x) : (q_sh == 1 ? length(q_q) : max(abs(q_q.x), abs(q_q.y)));
    vec2 q_hl = aurea.layer.xy * 0.5;
    float q_md = q_sh == 0 ? length(q_hl) : (q_sh == 1 ? length(q_hl) + length(q_c - q_hl) : max(q_hl.x, q_hl.y) * 1.5 + length(q_c - q_hl));
    float q_c0 = clamp(completion * 0.01, 0.0, 1.0);
    bool q_rev = reverseTransition > 0.5;
    float q_R = (q_rev ? 1.0 - q_c0 : q_c0) * (q_md + 40.0);
    float q_e = q_d - q_R;
    float q_keep = clamp(0.5 + (q_rev ? -q_e : q_e) * aurea.layer.z, 0.0, 1.0);
    // light along the edge: a sharp core with a wide glow, fading in and out with the transition
    float q_w = 6.0 + 40.0 * intensity * 0.01;
    float q_ae = abs(q_e);
    float q_gl = (exp(-q_ae / (q_w * 0.15)) * 1.6 + exp(-q_ae / q_w) * 0.6) * intensity * 0.01;
    q_gl *= smoothstep(0.0, 0.05, q_c0) * smoothstep(1.0, 0.92, q_c0);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_lc = colorFromSource > 0.5 ? q_u.rgb * 1.5 : color.rgb;
    float q_ga = clamp(q_gl, 0.0, 1.0) * max(q_s.a, 0.0);
    vec4 q_o = q_s * q_keep;
    q_o.rgb += q_lc * q_gl * q_s.a;
    q_o.a = max(q_o.a, q_ga * 0.85);
    return q_o;
}
"""

# ---------------------------------------------------------------- Line Sweep
LINES = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv) - aurea.layer.xy * 0.5;
    vec2 q_t = vec2(sin(direction), -cos(direction)); vec2 q_n = vec2(-q_t.y, q_t.x);
    float q_u = dot(q_p, q_t); float q_v = dot(q_p, q_n);
    if (flipDirection > 0.5) q_u = -q_u;
    float q_T = max(thickness, 1.0);
    float q_k = floor(q_v / q_T);
    float q_fv = q_v - q_k * q_T;
    float q_sl = slant * 0.01;
    float q_ext = dot(aurea.layer.xy * 0.5, abs(q_t));
    float q_span = 2.0 * q_ext + q_T * q_sl * 2.0;
    float q_E = -q_ext - q_T * q_sl + clamp(completion * 0.01, 0.0, 1.0) * (q_span + 2.0);
    // the cut in each line is slanted across its thickness (sawtooth edge)
    float q_e = q_u - (q_E - (q_fv - q_T * 0.5) * q_sl * 2.0);
    float q_g = max(fwidth(q_e), 1e-4);
    return q_s * clamp(0.5 + q_e / q_g, 0.0, 1.0);
}
"""

# ---------------------------------------------------------------- Radial ScaleWipe
RSW = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_d = q_p - q_c; float q_r = length(q_d);
    vec2 q_hl = aurea.layer.xy * 0.5;
    float q_md = length(q_hl) + length(q_c - q_hl);
    float q_cc = clamp(completion * 0.01, 0.0, 1.0);
    vec2 q_dir = q_r > 1e-4 ? q_d / q_r : vec2(0.0);
    float q_W = 0.25 * q_md;
    if (reverseTransition < 0.5) {
        // a hole opens at the centre and pushes the image outwards (monotone, never folds)
        float q_R0 = q_cc * q_md * 1.05;
        float q_x = q_r - q_R0;
        float q_rs = q_x > 0.0 ? q_r - q_R0 * exp(-q_x / q_W) : 0.0;
        vec2 q_luv = (q_c + q_dir * q_rs) / aurea.layer.xy;
        float q_cov = clamp(0.5 + q_x * aurea.layer.z, 0.0, 1.0);
        return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv) * q_cov;
    }
    // reverse: the image shrinks into the centre and vanishes there
    float q_R1 = (1.0 - q_cc) * q_md * 1.05;
    float q_x = q_R1 - q_r;
    float q_k = q_R1 > 1e-3 ? q_md / q_R1 : 1e6;
    vec2 q_luv = (q_c + q_d * q_k) / aurea.layer.xy;
    float q_cov = clamp(0.5 + q_x * aurea.layer.z, 0.0, 1.0);
    return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv) * q_cov;
}
"""

# ---------------------------------------------------------------- Scale Wipe
SCALEW = r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_n = vec2(sin(direction), -cos(direction));
    float q_d = dot(q_p - q_c, q_n);
    float q_k = 1.0 + max(scale, 0.0) * 0.1;
    vec2 q_src = q_d > 0.0 ? q_p - q_n * (q_d - q_d / q_k) : q_p;
    vec2 q_luv = q_src / aurea.layer.xy;
    return q_warp(aurea_source, aurea_uv_from_layer(q_luv)) * cc_cover(q_luv);
}
"""

# ---------------------------------------------------------------- Twister
TWIST = r"""
vec4 tw_tex(sampler2D q_t, vec2 q_l) { return q_bicubic(q_t, aurea_uv_from_layer(q_l / aurea.layer.xy)); }
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_a = vec2(cos(axis), sin(axis)); vec2 q_n = vec2(-q_a.y, q_a.x);
    float q_s = dot(q_p - q_c, q_a); float q_y = dot(q_p - q_c, q_n);
    // extent of the layer along and across the axis
    vec2 q_hl = aurea.layer.xy * 0.5;
    float q_ea = abs(q_a.x) * q_hl.x + abs(q_a.y) * q_hl.y;
    float q_en = abs(q_n.x) * q_hl.x + abs(q_n.y) * q_hl.y;
    float q_ca = dot(q_hl - q_c, q_a);
    float q_u = clamp((q_s - (q_ca - q_ea)) / (2.0 * q_ea), 0.0, 1.0);
    const float q_SP = 0.8;
    float q_cc = clamp(completion * 0.01, 0.0, 1.0);
    float q_th = 3.14159265 * smoothstep(0.0, 1.0, q_cc * (1.0 + q_SP) - q_u * q_SP);
    // each slice across the axis turns by th; perspective from a camera 3 extents away
    float q_P = 3.0 * max(q_en, q_ea);
    float q_ct = cos(q_th); float q_st = sin(q_th);
    float q_den = q_P * q_ct + q_y * q_st;
    float q_d = abs(q_den) > 1e-4 ? q_y * q_P / q_den : 1e9;
    float q_z = q_d * q_st;
    float q_sc = q_P / max(q_P - q_z, 1e-3);
    vec2 q_src = q_c + q_a * q_s + q_n * q_d;
    vec2 q_luv = q_src / aurea.layer.xy;
    bool q_front = q_ct >= 0.0;
    vec4 q_col;
    if (q_front) q_col = tw_tex(aurea_source, q_src);
    else {
        // the back side shows the backside layer (or the layer itself) as seen from behind
        vec2 q_bs = q_c + q_a * q_s - q_n * q_d;
        q_col = backside_connected ? tw_tex(backside, q_bs) : tw_tex(aurea_source, q_src);
    }
    float q_cov = cc_coverj(q_luv, vec2(1.0 / aurea.layer.z) * vec2(1.0, 1.0 / max(abs(q_ct), 0.05)));
    if (q_sc <= 0.0 || abs(q_d) > 4.0 * q_en + 4.0 * q_ea) q_cov = 0.0;
    if (shading > 0.5) {
        float q_lam = 0.35 + 0.65 * abs(q_ct);
        float q_sp = pow(abs(q_ct), 40.0) * 0.25;
        q_col.rgb = q_col.rgb * q_lam + q_sp * q_col.a;
    }
    return q_col * q_cov;
}
"""


# ---------------------------------------------------------------- Warpomatic
def warpomatic():
    g = G()
    g.add(r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_a = aurea_unpremultiply(texture(aurea_source, uv));
    vec4 q_b = layerToReveal_connected ? aurea_unpremultiply(texture(layerToReveal, uv)) : vec4(0.0);
    float q_la = cc_lum(cc_enc(q_a.rgb)); float q_lb = cc_lum(cc_enc(q_b.rgb));
    int q_r = cc_i(reactor);
    if (q_r == 0) return vec4(clamp(q_la, 0.0, 1.0), 0.0, 0.0, 1.0);
    if (q_r == 2) return vec4(clamp(abs(q_la - q_lb), 0.0, 1.0), 0.0, 0.0, 1.0);
    // local statistics on a 5x5 grid (radius 6 output px): contrast = deviation from the local mean,
    // local structure = luminance gradient
    vec2 q_px = aurea_px_to_uv(vec2(3.0));
    float q_ma = 0.0; float q_mb = 0.0; float q_va = 0.0; float q_vb = 0.0;
    for (int q_j = -2; q_j <= 2; ++q_j) for (int q_i = -2; q_i <= 2; ++q_i) {
        vec2 q_o = vec2(q_i, q_j) * q_px;
        float q_sa = cc_lum(cc_enc(aurea_unpremultiply(texture(aurea_source, uv + q_o)).rgb));
        float q_sb = layerToReveal_connected ? cc_lum(cc_enc(aurea_unpremultiply(texture(layerToReveal, uv + q_o)).rgb)) : 0.0;
        q_ma += q_sa; q_mb += q_sb; q_va += q_sa * q_sa; q_vb += q_sb * q_sb;
    }
    q_ma /= 25.0; q_mb /= 25.0;
    float q_ca = sqrt(max(q_va / 25.0 - q_ma * q_ma, 0.0)); float q_cb = sqrt(max(q_vb / 25.0 - q_mb * q_mb, 0.0));
    if (q_r == 1) return vec4(clamp(abs(q_ca - q_cb) * 3.0, 0.0, 1.0), 0.0, 0.0, 1.0);
    // Local Differences: each layer's deviation from its own neighbourhood, compared
    float q_v = abs((q_la - q_ma) - (q_lb - q_mb)) * 2.0 + abs(q_ca - q_cb);
    return vec4(clamp(q_v, 0.0, 1.0), 0.0, 0.0, 1.0);
}""", "wr", 0.5, None)
    sm = gauss_hv(g, "ws", "wr", "smoothness * 2.0 + 0.8", 0.5)
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    float q_c = clamp(completion * 0.01, 0.0, 1.0);
    vec2 q_t = q_texel({sm});
    float q_v = q_up({sm}, uv).r;
    vec2 q_g = vec2(texture({sm}, uv + vec2(q_t.x, 0.0)).r - texture({sm}, uv - vec2(q_t.x, 0.0)).r,
                    texture({sm}, uv + vec2(0.0, q_t.y)).r - texture({sm}, uv - vec2(0.0, q_t.y)).r);
    vec2 q_n = q_g / max(length(q_g), 1e-4) * min(length(q_g) * 25.0, 1.0);
    int q_wd = cc_i(warpDirection);
    if (q_wd == 2) q_n = vec2(-q_n.y, q_n.x);
    float q_bs = max(blendSpan * 0.01, 0.01);
    // each pixel crosses over during its own Blend Span window, in the order of the reactor value
    float q_m = smoothstep(0.0, 1.0, (q_c * (1.0 + q_bs) - q_v) / q_bs);
    float q_amt = warpAmount * 1.5 * 4.0 * q_m * (1.0 - q_m);
    vec2 q_d1 = q_n * q_amt;
    vec2 q_d2 = q_wd == 1 ? -q_d1 : q_d1;
    vec4 q_a = q_warp(aurea_source, uv + aurea_px_to_uv(q_d1 * (1.0 - q_m)));
    vec4 q_b = layerToReveal_connected ? texture(layerToReveal, uv - aurea_px_to_uv(q_d2 * q_m)) : vec4(0.0);
    return mix(q_a, q_b, q_m);
}}"""
    return fx("warpomatic", "CC WarpoMatic", "Transition",
              "Transitions to the reveal layer in the order of a reactor map (brightness, contrast differences, "
              "brightness differences or local differences of the two layers, softened by an exact gaussian of the Smoothness), warping both images along the "
              "map's continuous gradient while they cross (Joint, Opposing or Twisting).",
              [F("completion", "Completion", 50, 0, 100), LI("layerToReveal", "Layer to Reveal"),
               E("reactor", "Reactor", ["Brightness", "Contrast Differences", "Brightness Differences",
                                        "Local Differences"]), F("smoothness", "Smoothness", 6, 0, 100),
               F("warpAmount", "Warp Amount", 40, -400, 400),
               E("warpDirection", "Warp Direction", ["Joint", "Opposing", "Twisting"]),
               F("blendSpan", "Blend Span", 20, 1, 100)],
              g.final(body, [sm]),
              presets=[{"id": "liquid", "name": "Liquid Morph", "set": {"reactor": 2, "warpAmount": 80, "smoothness": 20}},
                       {"id": "twist", "name": "Twisting Warp", "set": {"warpDirection": 2, "warpAmount": 60}},
                       {"id": "self-warp", "name": "Self Warp", "set": {"reactor": 0, "warpAmount": -50, "blendSpan": 60}}])


EFFECTS = [
    glass_wipe(),
    fx("grid-wipe", "CC Grid Wipe", "Transition",
       "Wipes the layer away through a rotatable grid of tiles, each opening as Doors, a Radial hole or a Rectangle, "
       "staggered by the tile's distance from the centre (outside first with Reverse). Exact signed distances with "
       "a Border feather; anti-aliased at any size.",
       [F("completion", "Completion", 50, 0, 100), PT("center", "Center"), A("rotation", "Rotation", 0),
        F("border", "Border", 1, 0, 100), F("tiles", "Tiles", 10, 1, 100),
        E("shape", "Shape", ["Doors", "Radial", "Rectangle"], 1), B("reverseTransition", "Reverse Transition", False)],
       G().final(GRID),
       presets=[{"id": "doors", "name": "Grid Doors", "set": {"shape": 0, "tiles": 8}},
                {"id": "pixels", "name": "Fine Squares", "set": {"shape": 2, "tiles": 40, "rotation": 45}}]),
    image_wipe(),
    fx("jaws", "CC Jaws", "Transition",
       "Splits the layer into two jaws along a line through the centre that open apart: Spikes, Robo Jaw, Block or "
       "Waves teeth (Height, Width). The tooth profile is anti-aliased from its exact distance.",
       [F("completion", "Completion", 30, 0, 100), PT("center", "Center"), A("direction", "Direction", 0),
        F("height", "Height", 40, 0, 100), F("width", "Width", 20, 0.5, 100),
        E("shape", "Shape", ["Spikes", "Robo Jaw", "Block", "Waves"])],
       G().final(JAWS), margin=200,
       presets=[{"id": "shark", "name": "Shark Bite", "set": {"shape": 0, "height": 60, "width": 12}},
                {"id": "blast-door", "name": "Blast Door", "set": {"shape": 1, "height": 30, "width": 30}}]),
    fx("light-wipe", "CC Light Wipe", "Transition",
       "Wipes the layer away from the centre (Doors, Round or Square) behind a burning edge of light: a sharp core "
       "and a wide glow in the set colour or the layer's own colour. Exact, anti-aliased edge.",
       [F("completion", "Completion", 50, 0, 100), PT("center", "Center"), F("intensity", "Intensity", 100, 0, 400),
        E("shape", "Shape", ["Doors", "Round", "Square"], 1), A("direction", "Direction", 0),
        B("colorFromSource", "Color from Source", False), vis(C("color", "Color", "#FFFFFF"), "colorFromSource", False),
        B("reverseTransition", "Reverse Transition", False)],
       G().final(LIGHTW),
       presets=[{"id": "flash-doors", "name": "Flash Doors", "set": {"shape": 0, "intensity": 200}},
                {"id": "source-glow", "name": "Source Glow", "set": {"shape": 1, "colorFromSource": True, "intensity": 150}}],
       notes="Direction is not used by the Round shape."),
    fx("line-sweep", "CC Line Sweep", "Transition",
       "Sweeps the layer away in lines of the given Thickness, each cut with a slanted (sawtooth) edge, in any "
       "direction. Anti-aliased edges.",
       [F("completion", "Completion", 50, 0, 100), static(A("direction", "Direction", 90)),
        static(F("thickness", "Thickness", 20, 1, 400)), F("slant", "Slant", 50, 0, 400),
        B("flipDirection", "Flip Direction", False)],
       G().final(LINES),
       presets=[{"id": "venetian", "name": "Venetian", "set": {"direction": 0, "thickness": 40, "slant": 0}},
                {"id": "rain-lines", "name": "Rain Lines", "set": {"direction": 180, "thickness": 6, "slant": 90}}]),
    fx("radial-scalewipe", "CC Radial ScaleWipe", "Transition",
       "A hole opens at the centre and pushes the image outwards with a smooth, never-folding falloff (Reverse: "
       "the image shrinks into the centre). Anti-aliased edge, anisotropic resampling.",
       [F("completion", "Completion", 40, 0, 100), PT("center", "Center"),
        B("reverseTransition", "Reverse Transition", False)],
       G().final(RSW),
       presets=[{"id": "implode", "name": "Implode", "set": {"reverseTransition": True}}]),
    fx("scale-wipe", "CC Scale Wipe", "Transition",
       "Stretches the image beyond a line through the centre in the given direction (the scale centre moves the "
       "layer off or onto the screen); a high Scale smears the line's pixels across the rest of the layer.",
       [F("scale", "Scale", 30, 0, 1000), PT("center", "Center"), A("direction", "Direction", 90)],
       G().final(SCALEW),
       presets=[{"id": "smear-off", "name": "Smear Off", "set": {"scale": 400, "direction": 90}},
                {"id": "drip", "name": "Drip Down", "set": {"scale": 120, "direction": 180, "center": [0.5, 0.6]}}]),
    fx("twister", "CC Twister", "Transition",
       "Twists the layer like a ribbon around an axis: each slice across the axis turns half a turn in sequence, "
       "seen in perspective, showing the backside layer (or the layer itself) behind, with shading and "
       "anti-aliased ribbon edges. Closed form, no stepping.",
       [F("completion", "Completion", 50, 0, 100), LI("backside", "Backside"), B("shading", "Shading", True),
        PT("center", "Center"), A("axis", "Axis", 0)],
       G().final(TWIST), margin=200,
       presets=[{"id": "diagonal", "name": "Diagonal Twist", "set": {"axis": 45}},
                {"id": "flat", "name": "Flat Twist", "set": {"shading": False}}]),
    warpomatic(),
]
