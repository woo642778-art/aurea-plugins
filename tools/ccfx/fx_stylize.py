"""CC Stylize (v2).

Block Load averages exact pixel blocks (a 2x2 box pyramid, exact at every block size) and refines them level
by level with scanlines. Burn Film grows an fbm-perturbed burn front with charred, browned and glowing HDR
edges. Glass and Plastic light the shared gaussian height field (Glass refracts, Plastic plateaus between Cut
Min and Cut Max). HexTile and Kaleida fold the plane with exact symmetry groups and resample with isometric
bicubic filtering; tile seams are anti-aliased by blending the neighbouring tile across the edge. Threshold
edges are anti-aliased from the screen derivative of the thresholded value. Vignette follows the cos^4 law of
the chosen angle of view.
"""
from lib import F, A, PT, C, B, E, LI, PROPERTY_OPTIONS
from cc_common import G, fx, light_params, LIGHT_EVAL, bump_graph, BUMP_READ


# ---------------------------------------------------------------- Block Load
def block_load():
    g = G()
    g.add("vec4 aurea_main(vec2 uv) { return texture(aurea_source, uv); }", "bk1", 0.5, None)
    g.add("vec4 aurea_main(vec2 uv) { return texture(bk1, uv); }", "bk2", 0.25, ["bk1"])
    g.add("vec4 aurea_main(vec2 uv) { return texture(bk2, uv); }", "bk3", 0.125, ["bk2"])
    body = r"""
vec4 bk_lev(int q_m, vec2 q_luv) {
    vec2 q_u = aurea_uv_from_layer(q_luv);
    if (q_m == 0) return texture(aurea_source, q_u);
    if (q_m == 1) return texture(bk1, q_u);
    if (q_m == 2) return texture(bk2, q_u);
    return texture(bk3, q_u);
}
// exact average of the 2^m block with index q_b (m = 0..6)
vec4 bk_block(int q_m, vec2 q_b) {
    float q_s = exp2(float(q_m));
    if (q_m <= 3) return bk_lev(q_m, (q_b + 0.5) * q_s / aurea.layer.xy);
    int q_n = 1 << (q_m - 3);
    vec4 q_acc = vec4(0.0);
    for (int q_j = 0; q_j < 8; ++q_j) {
        if (q_j >= q_n) break;
        for (int q_i = 0; q_i < 8; ++q_i) {
            if (q_i >= q_n) break;
            q_acc += bk_lev(3, (q_b * q_s + (vec2(q_i, q_j) + 0.5) * 8.0) / aurea.layer.xy);
        }
    }
    return q_acc / float(q_n * q_n);
}
vec4 bk_render(int q_m, vec2 q_p) {
    float q_s = exp2(float(q_m));
    if (bilinear < 0.5 || q_m == 0) return bk_block(q_m, floor(q_p / q_s));
    if (q_m <= 3) return bk_lev(q_m, q_p / aurea.layer.xy);
    vec2 q_g = q_p / q_s - 0.5; vec2 q_b = floor(q_g); vec2 q_f = q_g - q_b;
    return mix(mix(bk_block(q_m, q_b), bk_block(q_m, q_b + vec2(1.0, 0.0)), q_f.x),
               mix(bk_block(q_m, q_b + vec2(0.0, 1.0)), bk_block(q_m, q_b + vec2(1.0)), q_f.x), q_f.y);
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    float q_c = clamp(completion * 0.01, 0.0, 1.0);
    if (q_c >= 1.0) return texture(aurea_source, uv);
    bool q_clr = startCleared > 0.5;
    float q_st = q_c * (q_clr ? 8.0 : 7.0);
    int q_i = int(floor(q_st)); float q_f = q_st - float(q_i);
    // stage i shows level (6 - i) (or nothing before the first level when cleared)
    int q_cur = q_clr ? 7 - q_i : 6 - q_i;
    int q_nxt = q_cur - 1;
    int q_m = q_cur;
    if (scanlines > 0.5) {
        float q_bs = exp2(float(max(q_nxt, 0)));
        float q_row = floor(q_p.y / q_bs) * q_bs;
        if (q_row < q_f * aurea.layer.y) q_m = q_nxt;
    }
    if (q_m >= 7) return vec4(0.0);
    return bk_render(clamp(q_m, 0, 6), q_p);
}
"""
    return fx("block-load", "CC Block Load", "Stylize",
              "Loads the image progressively like an interlaced download: exact block averages from 64 px down to "
              "single pixels (2x2 box pyramid, no resampling blur), each level sweeping in by scanlines. Bilinear "
              "smooths the blocks; Start Cleared begins from nothing.",
              [F("completion", "Completion", 50, 0, 100), B("scanlines", "Scanlines", True),
               B("startCleared", "Start Cleared", True), B("bilinear", "Bilinear", False)],
              g.final(body, ["bk1", "bk2", "bk3"]))


# ---------------------------------------------------------------- Burn Film
BURN = r"""
float bf_field(vec2 q_p) {
    float q_sz = min(aurea.layer.x, aurea.layer.y);
    vec2 q_d = (q_p - cc_lp(center)) / q_sz;
    float q_sd = randomSeed * 7.31;
    float q_n = q_fbm(vec3(q_p / q_sz * 3.2, q_sd), 6, 0.55, 2.03);
    float q_n2 = q_fbm(vec3(q_p / q_sz * 11.0, q_sd + 5.0), 3, 0.5, 2.0);
    return length(q_d) * 1.15 + q_n * 0.42 + q_n2 * 0.05;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_b = clamp(burn * 0.01, 0.0, 1.0);
    float q_T = mix(-0.35, 1.35, q_b);
    float q_v = bf_field(q_p) - q_T;
    float q_fw = max(fwidth(q_v), 1e-5);
    float q_cov = clamp(q_v / q_fw + 0.5, 0.0, 1.0);
    if (q_cov <= 0.0) return vec4(0.0);
    // char band, heat browning ahead of it, glowing embers on the very edge
    float q_char = 1.0 - smoothstep(0.0, 0.028, q_v);
    float q_heat = 1.0 - smoothstep(0.0, 0.16, q_v);
    float q_flick = 0.75 + 0.25 * q_noise01(vec3(q_p * 0.05, aurea.time.x * 6.0));
    float q_ember = exp(-q_v / 0.006) * q_flick;
    vec4 q_st = aurea_unpremultiply(q_s);
    vec3 q_c = q_st.rgb;
    q_c = mix(q_c, q_c * vec3(0.78, 0.55, 0.32), q_heat * 0.75);
    q_c = mix(q_c, vec3(0.035, 0.022, 0.012), q_char * 0.92);
    q_c += vec3(4.0, 1.25, 0.25) * q_ember;
    float q_a = q_st.a * q_cov;
    return vec4(q_c * q_a, q_a);
}
"""


# ---------------------------------------------------------------- Glass / Plastic
GLASS = BUMP_READ + LIGHT_EVAL + r"""
vec4 aurea_main(vec2 uv) {
    vec3 q_b = cc_bump(bbv, uv);
    float q_k = height * 0.12 * (softness * 0.6 + 0.7);
    vec3 q_n = normalize(vec3(-q_b.yz * q_k, 1.0));
    vec2 q_off = -q_n.xy * displacement * 0.035 * (softness * 0.6 + 0.7);
    vec4 q_c = q_warp(aurea_source, uv + aurea_px_to_uv(q_off));
    vec4 q_s = aurea_unpremultiply(q_c);
    vec3 q_lit = cc_light(q_s.rgb, q_n, cc_lp(uv));
    return vec4(max(q_lit, 0.0) * q_s.a, q_s.a);
}
"""

PLASTIC = BUMP_READ + LIGHT_EVAL + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(bbv);
    float q_lo = cutMin * 0.01; float q_hi = max(cutMax * 0.01, q_lo + 1e-3);
    float q_h0 = texture(bbv, uv).r;
    float q_hx1 = texture(bbv, uv + vec2(q_t.x, 0.0)).r; float q_hx0 = texture(bbv, uv - vec2(q_t.x, 0.0)).r;
    float q_hy1 = texture(bbv, uv + vec2(0.0, q_t.y)).r; float q_hy0 = texture(bbv, uv - vec2(0.0, q_t.y)).r;
    // plateau between Cut Min and Cut Max with smooth shoulders (no gradient spikes)
    #define PL_C(x) (smoothstep(q_lo, q_hi, x))
    vec2 q_g = vec2(PL_C(q_hx1) - PL_C(q_hx0), PL_C(q_hy1) - PL_C(q_hy0)) * 0.5 * aurea.layer.z;
    float q_k = height * 0.12 * (softness * 0.6 + 0.7);
    vec3 q_n = normalize(vec3(-q_g * q_k, 1.0));
    vec4 q_s = aurea_unpremultiply(texture(aurea_source, uv));
    vec3 q_lit = cc_light(q_s.rgb, q_n, cc_lp(uv));
    return vec4(max(q_lit, 0.0) * q_s.a, q_s.a);
}
"""


def lit(slug, name, desc, map_id, map_label, extra, body, prop_default=4, rough=8, metal=100):
    g, h = bump_graph(map_id)
    params = [LI(map_id, map_label), E("property", "Property", PROPERTY_OPTIONS, prop_default),
              F("softness", "Softness", 10, 0, 100), F("height", "Height", 25, -100, 100)] + extra
    return fx(slug, name, "Stylize", desc, params + light_params(rough=rough, metal=metal), g.final(body, [h]), margin=40)


# ---------------------------------------------------------------- HexTile
HEX = r"""
// nearest hex centre (pointy-top, circumradius R) and the second nearest across the closest edge
vec2 hx_center(vec2 q_q, float q_R) {
    vec2 q_ax = vec2((sqrt(3.0) / 3.0 * q_q.x - q_q.y / 3.0) / q_R, (2.0 / 3.0 * q_q.y) / q_R);
    vec3 q_c = vec3(q_ax.x, -q_ax.x - q_ax.y, q_ax.y);
    vec3 q_r = floor(q_c + 0.5);
    vec3 q_d = abs(q_r - q_c);
    if (q_d.x > q_d.y && q_d.x > q_d.z) q_r.x = -q_r.y - q_r.z;
    else if (q_d.y > q_d.z) q_r.y = -q_r.x - q_r.z;
    else q_r.z = -q_r.x - q_r.y;
    return vec2(q_r.x, q_r.z);
}
vec2 hx_pos(vec2 q_h, float q_R) { return q_R * vec2(sqrt(3.0) * (q_h.x + q_h.y * 0.5), 1.5 * q_h.y); }
float hx_edge(vec2 q_l, float q_R) {
    // distance from the hex edge (negative inside), pointy-top hexagon
    vec2 q_a = abs(q_l);
    return max(q_a.x, dot(q_a, vec2(0.5, sqrt(3.0) * 0.5))) - q_R * sqrt(3.0) * 0.5;
}
vec2 hx_local(vec2 q_l, vec2 q_h, int q_m) {
    if (q_m == 1) return q_l;
    if (q_m == 0) {
        float q_fx = mod(q_h.x, 2.0); float q_fy = mod(q_h.y, 2.0);
        return vec2(q_fx > 0.5 ? -q_l.x : q_l.x, q_fy > 0.5 ? -q_l.y : q_l.y);
    }
    // kaleido: fold into a 30 degree wedge (p6m)
    float q_r = length(q_l); float q_an = atan(q_l.y, q_l.x);
    float q_w = 3.14159265 / 6.0;
    q_an = mod(q_an, 2.0 * q_w); if (q_an > q_w) q_an = 2.0 * q_w - q_an;
    return q_r * vec2(cos(q_an), sin(q_an));
}
vec4 hx_sample(vec2 q_l, vec2 q_h, vec2 q_c, mat2 q_R, int q_m) {
    vec2 q_s = hx_local(q_l, q_h, q_m) * (1.0 - clamp(smearing * 0.01, 0.0, 0.98));
    vec2 q_src = q_c + q_R * q_s;
    vec2 q_luv = q_src / aurea.layer.xy;
    return q_bicubic(aurea_source, aurea_uv_from_layer(q_luv)) * cc_coverj(q_luv, vec2(1.0 / aurea.layer.z));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    float q_cs = cos(rotate); float q_sn = sin(rotate);
    mat2 q_Rf = mat2(q_cs, q_sn, -q_sn, q_cs); mat2 q_Ri = mat2(q_cs, -q_sn, q_sn, q_cs);
    vec2 q_q = q_Ri * (q_p - q_c);
    float q_R = max(radius * 0.005 * min(aurea.layer.x, aurea.layer.y), 2.0);
    int q_m = cc_i(renderMode);
    vec2 q_h = hx_center(q_q, q_R);
    vec2 q_l = q_q - hx_pos(q_h, q_R);
    vec4 q_a = hx_sample(q_l, q_h, q_c, q_Rf, q_m);
    // anti-alias the seam with the neighbour across the nearest edge
    float q_e = hx_edge(q_l, q_R);
    float q_w = clamp(0.5 + q_e * aurea.layer.z, 0.0, 0.5);
    if (q_w > 0.0 && q_m != 2) {
        vec2 q_dir = normalize(q_l);
        vec2 q_h2 = hx_center(q_q + q_dir * (q_R * 0.25), q_R);
        if (q_h2 == q_h) q_h2 = hx_center(q_q + q_dir * q_R * 0.6, q_R);
        vec2 q_l2 = q_q - hx_pos(q_h2, q_R);
        q_a = mix(q_a, hx_sample(q_l2, q_h2, q_c, q_Rf, q_m), q_w);
    }
    return q_a;
}
"""

# ---------------------------------------------------------------- Kaleida
KAL = r"""
vec2 kl_mirror(vec2 q_x, float q_s) { vec2 q_t = mod(q_x, 2.0 * q_s); return q_s - abs(q_t - q_s); }
vec2 kl_fold(vec2 q_l, float q_S, int q_m) {
    const float q_PI = 3.14159265;
    if (q_m == 0) {
        // Flower: radial p6m-like petals (12 mirrored sectors)
        float q_r = length(q_l); float q_an = atan(q_l.y, q_l.x); float q_w = q_PI / 6.0;
        q_an = mod(q_an, 2.0 * q_w); if (q_an > q_w) q_an = 2.0 * q_w - q_an;
        float q_rr = kl_mirror(vec2(q_r), q_S * 2.0).x;
        return q_rr * vec2(cos(q_an), sin(q_an));
    }
    if (q_m == 1) {
        // Starlish: square mirror cells with their diagonals (p4m)
        vec2 q_t = kl_mirror(q_l, q_S);
        if (q_t.y > q_t.x) q_t = q_t.yx;
        return q_t;
    }
    if (q_m == 2) {
        // Unfold: the image unfolded in mirrored rectangles (pmm)
        return kl_mirror(q_l + q_S * 0.5, q_S) - q_S * 0.5;
    }
    if (q_m == 3) {
        // Wheel: 8 rotated (not mirrored) sectors
        float q_r = length(q_l); float q_an = atan(q_l.y, q_l.x); float q_w = q_PI / 4.0;
        q_an = mod(q_an, q_w) - q_w * 0.5;
        return q_r * vec2(cos(q_an), sin(q_an));
    }
    // Diamond: the classic three-mirror kaleidoscope (p3m1), equilateral triangles of side S
    vec2 q_b1 = vec2(1.0, 0.0); vec2 q_b2 = vec2(0.5, sqrt(3.0) * 0.5);
    vec2 q_x = q_l / q_S;
    for (int q_i = 0; q_i < 24; ++q_i) {
        bool q_ch = false;
        if (q_x.y < 0.0) { q_x.y = -q_x.y; q_ch = true; }
        vec2 q_n1 = vec2(-sqrt(3.0) * 0.5, 0.5);
        float q_d1 = dot(q_x, q_n1); if (q_d1 > 0.0) { q_x -= 2.0 * q_d1 * q_n1; q_ch = true; }
        vec2 q_n2 = vec2(sqrt(3.0) * 0.5, 0.5);
        float q_d2 = dot(q_x - q_b1, q_n2); if (q_d2 > 0.0) { q_x -= 2.0 * q_d2 * q_n2; q_ch = true; }
        if (!q_ch) break;
    }
    return (q_x - vec2(0.5, sqrt(3.0) / 6.0)) * q_S;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    float q_cs = cos(rotation); float q_sn = sin(rotation);
    mat2 q_Ri = mat2(q_cs, -q_sn, q_sn, q_cs); mat2 q_Rf = mat2(q_cs, q_sn, -q_sn, q_cs);
    float q_S = max(size * 0.005 * min(aurea.layer.x, aurea.layer.y), 2.0);
    vec2 q_l = kl_fold(q_Ri * (q_p - q_c), q_S, cc_i(mirroring));
    vec2 q_org = floatingCenter > 0.5 ? q_c : aurea.layer.xy * 0.5;
    vec2 q_src = q_org + q_Rf * q_l;
    vec2 q_luv = q_src / aurea.layer.xy;
    return q_bicubic(aurea_source, aurea_uv_from_layer(q_luv)) * cc_coverj(q_luv, vec2(1.0 / aurea.layer.z));
}
"""


# ---------------------------------------------------------------- Mr. Smoothie
def mr_smoothie():
    g, h = bump_graph("flowLayer", soft_expr="softness * 0.8 + 0.7")
    body = rf"""
vec4 aurea_main(vec2 uv) {{
    vec4 q_s = texture(aurea_source, uv);
    float q_v = texture({h}, uv).r;
    float q_t = q_v * max(colorLoop, 1.0) + phase / 6.2831853;
    float q_tri = 1.0 - abs(1.0 - 2.0 * fract(q_t));
    vec2 q_a = cc_lp(sampleA); vec2 q_b = cc_lp(sampleB);
    vec2 q_sp = mix(q_a, q_b, q_tri);
    vec4 q_c = aurea_unpremultiply(q_bicubic(aurea_source, aurea_uv_from_layer(q_sp / aurea.layer.xy)));
    return vec4(q_c.rgb * q_s.a, q_s.a);
}}"""
    return fx("mr-smoothie", "CC Mr. Smoothie", "Stylize",
              "Repaints the layer with a smooth colour loop: a softened property of the flow layer (exact gaussian of "
              "the Softness) picks colours from the line between Sample A and Sample B, looped Color Loop times "
              "(ping-pong, so there are no seams) and shifted by Phase.",
              [LI("flowLayer", "Flow Layer"), E("property", "Property", PROPERTY_OPTIONS, 5),
               F("softness", "Smoothness", 12, 0, 100), PT("sampleA", "Sample A", (0.2, 0.5)),
               PT("sampleB", "Sample B", (0.8, 0.5)), A("phase", "Phase", 0), F("colorLoop", "Color Loop", 3, 1, 20)],
              g.final(body, [h]), margin=40)


# ---------------------------------------------------------------- RepeTile
REPE = r"""
vec2 rp_map(vec2 q_p, out vec2 q_tile, out vec2 q_g) {
    vec2 q_L = aurea.layer.xy;
    int q_m = cc_i(tiling);
    vec2 q_q = q_p;
    if (q_m == 4) { float q_row = floor(q_q.y / q_L.y); q_q.x += mod(q_row, 2.0) * q_L.x * 0.5; }
    q_tile = floor(q_q / q_L);
    q_g = q_q - q_tile * q_L;
    vec2 q_l = q_g;
    vec2 q_odd = mod(q_tile, 2.0);
    if (q_m == 1) { if (q_odd.x > 0.5) q_l.x = q_L.x - q_l.x; if (q_odd.y > 0.5) q_l.y = q_L.y - q_l.y; }
    if (q_m == 2 && mod(q_tile.x + q_tile.y, 2.0) > 0.5) q_l.x = q_L.x - q_l.x;
    if (q_m == 3 && mod(q_tile.x + q_tile.y, 2.0) > 0.5) q_l.y = q_L.y - q_l.y;
    return q_l;
}
vec4 rp_tex(vec2 q_l) {
    vec2 q_c = clamp(q_l, vec2(0.5), aurea.layer.xy - 0.5);
    return q_bicubic(aurea_source, aurea_uv_from_layer(q_c / aurea.layer.xy));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    vec2 q_L = aurea.layer.xy;
    vec2 q_lo = -vec2(expandLeft, expandUp); vec2 q_hi = q_L + vec2(expandRight, expandDown);
    float q_z = aurea.layer.z;
    float q_cov = cc_aa((q_lo.x - q_p.x) * q_z) * cc_aa((q_p.x - q_hi.x) * q_z)
                * cc_aa((q_lo.y - q_p.y) * q_z) * cc_aa((q_p.y - q_hi.y) * q_z);
    if (q_cov <= 0.0) return vec4(0.0);
    vec2 q_t, q_g, q_t2, q_g2;
    vec4 q_c = rp_tex(rp_map(q_p, q_t, q_g));
    // blend the borders: near a seam, cross-fade with the neighbouring tile at the mirrored distance
    // (both sides meet at the same 50 / 50 mix on the seam, so the result is continuous)
    float q_bw = blendBorders * 0.005 * min(q_L.x, q_L.y);
    if (q_bw > 0.5) {
        vec2 q_dd = min(q_g, q_L - q_g);
        vec2 q_sg = vec2(q_g.x < q_L.x * 0.5 ? -1.0 : 1.0, q_g.y < q_L.y * 0.5 ? -1.0 : 1.0);
        float q_wx = 0.5 * clamp(1.0 - q_dd.x / q_bw, 0.0, 1.0);
        float q_wy = 0.5 * clamp(1.0 - q_dd.y / q_bw, 0.0, 1.0);
        vec4 q_nx = rp_tex(rp_map(q_p + vec2(q_sg.x * 2.0 * q_dd.x, 0.0), q_t2, q_g2));
        vec4 q_ny = rp_tex(rp_map(q_p + vec2(0.0, q_sg.y * 2.0 * q_dd.y), q_t2, q_g2));
        q_c = mix(q_c, q_nx, q_wx);
        q_c = mix(q_c, q_ny, q_wy);
    }
    return q_c * q_cov;
}
"""

# ---------------------------------------------------------------- Threshold
THRESH = r"""
float th_aa(float q_v, float q_t) {
    float q_d = q_v - q_t;
    return clamp(q_d / max(fwidth(q_v), 1e-5) + 0.5, 0.0, 1.0);
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_e = cc_enc(q_u.rgb);
    float q_t = threshold / 255.0;
    int q_ch = cc_i(channel);
    vec3 q_o; float q_a = q_u.a;
    if (q_ch == 0) q_o = vec3(th_aa(cc_lum(q_e), q_t));
    else if (q_ch == 1) q_o = vec3(th_aa(q_e.r, q_t), th_aa(q_e.g, q_t), th_aa(q_e.b, q_t));
    else if (q_ch == 2) { vec3 q_h = cc_rgb2hsv(clamp(q_e, 0.0, 1.0)); q_o = vec3(th_aa(q_h.y, q_t)); }
    else { q_o = q_e; q_a = th_aa(q_u.a, q_t); }
    if (invert > 0.5) { if (q_ch == 3) q_a = 1.0 - q_a; else q_o = 1.0 - q_o; }
    vec3 q_lin = q_ch == 3 ? q_u.rgb : q_o;
    vec4 q_r = vec4(q_lin * q_a, q_a);
    return mix(q_r, q_s, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""

THRESH_RGB = r"""
float th_aa(float q_v, float q_t) { return clamp((q_v - q_t) / max(fwidth(q_v), 1e-5) + 0.5, 0.0, 1.0); }
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec4 q_u = aurea_unpremultiply(q_s);
    vec3 q_e = cc_enc(q_u.rgb);
    vec3 q_o = vec3(th_aa(q_e.r, redThreshold / 255.0), th_aa(q_e.g, greenThreshold / 255.0), th_aa(q_e.b, blueThreshold / 255.0));
    if (invertRed > 0.5) q_o.r = 1.0 - q_o.r;
    if (invertGreen > 0.5) q_o.g = 1.0 - q_o.g;
    if (invertBlue > 0.5) q_o.b = 1.0 - q_o.b;
    return mix(vec4(q_o * q_u.a, q_u.a), q_s, clamp(blendWithOriginal * 0.01, 0.0, 1.0));
}
"""

# ---------------------------------------------------------------- Vignette
VIGN = r"""
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    float q_hd = 0.5 * length(aurea.layer.xy);
    float q_aov = clamp(angleOfView, 0.05, 3.1);
    float q_f = q_hd / tan(q_aov * 0.5);
    float q_r = length(q_p - q_c);
    float q_c2 = q_f * q_f / (q_f * q_f + q_r * q_r);
    float q_cos4 = q_c2 * q_c2;
    float q_am = clamp(amount * 0.01, -1.0, 1.0);
    float q_k = q_am >= 0.0 ? mix(1.0, q_cos4, q_am) : 1.0 / mix(1.0, q_cos4, -q_am);
    vec4 q_u = aurea_unpremultiply(q_s);
    float q_l = cc_lum(q_u.rgb);
    float q_pin = clamp(pinHighlights * 0.01, 0.0, 1.0) * smoothstep(0.6, 1.0, q_l);
    q_k = mix(q_k, max(q_k, 1.0), q_pin);
    return vec4(q_s.rgb * q_k, q_s.a);
}
"""


EFFECTS = [
    block_load(),
    fx("burn-film", "CC Burn Film", "Stylize",
       "Burns the film away from a centre: an fbm-perturbed front (6 + 3 octaves) eats through the layer with an "
       "anti-aliased edge, browned by heat ahead of it, a charred band behind it and flickering HDR embers on the "
       "very edge. Random Seed changes the burn pattern.",
       [F("burn", "Burn", 30, 0, 100), PT("center", "Center"), F("randomSeed", "Random Seed", 0, 0, 1000)],
       G().final(BURN)),
    lit("glass", "CC Glass",
        "Glass surface from a bump map: the softened property (exact gaussian) is a height field whose continuous "
        "gradient refracts the layer (Displacement) and lights it with the energy-normalised GGX model.",
        "bumpMap", "Bump Map", [F("displacement", "Displacement", 100, -500, 500)], GLASS),
    lit("plastic", "CC Plastic",
        "Plastic relief from a bump layer: the softened property is clipped between Cut Min and Cut Max with "
        "smooth shoulders and lit with the GGX model (plastic defaults: low metal).",
        "bumpLayer", "Bump Layer", [F("cutMin", "Cut Min", 0, 0, 100), F("cutMax", "Cut Max", 100, 0, 100)], PLASTIC,
        rough=18, metal=0),
    fx("hextile", "CC HexTile", "Stylize",
       "Tiles the image in hexagons around a centre: Mirrored (flipped neighbours), Repeated or Kaleido (each "
       "hexagon folded into twelve mirrored wedges). Seams are anti-aliased by blending the neighbouring hexagon "
       "across the edge; Smearing zooms each hexagon into its centre.",
       [E("renderMode", "Render", ["Mirrored", "Repeated", "Kaleido"]), F("radius", "Radius", 40, 1, 400),
        PT("center", "Center"), A("rotate", "Rotate", 0), F("smearing", "Smearing", 0, 0, 100)],
       G().final(HEX)),
    fx("kaleida", "CC Kaleida", "Stylize",
       "Kaleidoscope with exact mirror symmetry groups: Flower (twelve mirrored petals, rings of Size), Starlish "
       "(square cells mirrored on their diagonals), Unfold (mirrored rectangles), Wheel (eight rotated sectors) and "
       "Diamond (the three-mirror equilateral kaleidoscope). Isometric bicubic resampling, seamless by construction.",
       [PT("center", "Center"), F("size", "Size", 40, 1, 400),
        E("mirroring", "Mirroring", ["Flower", "Starlish", "Unfold", "Wheel", "Diamond"]), A("rotation", "Rotation", 0),
        B("floatingCenter", "Floating Center", False)],
       G().final(KAL)),
    mr_smoothie(),
    fx("repetile", "CC RepeTile", "Stylize",
       "Extends the layer beyond its bounds with tiles: Repeat, Unfold (mirrored), Checker Flip H / V or Brick "
       "Stack. Blend Borders cross-fades each seam with the neighbouring tile's continuation; the outer edge of "
       "the expanded area is anti-aliased.",
       [F("expandRight", "Expand Right", 200, 0, 2000), F("expandLeft", "Expand Left", 200, 0, 2000),
        F("expandDown", "Expand Down", 200, 0, 2000), F("expandUp", "Expand Up", 200, 0, 2000),
        E("tiling", "Tiling", ["Repeat", "Unfold", "Checker Flip H", "Checker Flip V", "Brick Stack"], 1),
        F("blendBorders", "Blend Borders", 0, 0, 100)],
       G().final(REPE), margin=2048),
    fx("threshold", "CC Threshold", "Stylize",
       "Two-level threshold on the luminance, each RGB channel, the saturation or the alpha (0..255 on display "
       "values). The step is anti-aliased from the screen derivative of the value, so edges stay smooth.",
       [F("threshold", "Threshold", 127, 0, 255), E("channel", "Channel", ["Luminance", "RGB", "Saturation", "Alpha"]),
        B("invert", "Invert", False), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       G().final(THRESH)),
    fx("threshold-rgb", "CC Threshold RGB", "Stylize",
       "Separate anti-aliased thresholds (0..255 on display values) for red, green and blue, each invertible.",
       [F("redThreshold", "Red Threshold", 127, 0, 255), F("greenThreshold", "Green Threshold", 127, 0, 255),
        F("blueThreshold", "Blue Threshold", 127, 0, 255), B("invertRed", "Invert Red Channel", False),
        B("invertGreen", "Invert Green Channel", False), B("invertBlue", "Invert Blue Channel", False),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       G().final(THRESH_RGB)),
    fx("vignette", "CC Vignette", "Stylize",
       "Natural lens vignetting by the cos^4 law of the chosen angle of view (negative amounts brighten the "
       "edges instead), applied in linear light; Pin Highlights keeps bright areas from darkening.",
       [F("amount", "Amount", 50, -100, 100), A("angleOfView", "Angle of View", 90), PT("center", "Center"),
        F("pinHighlights", "Pin Highlights", 0, 0, 100)],
       G().final(VIGN)),
]
