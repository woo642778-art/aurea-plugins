"""CC Stylize (v3: AE parameter parity).

Every control of the CycoreFX originals is present with its name, order and type. Block Load refines exact
block averages (box pyramid down to 256 px blocks) over the set number of Scans, each scan sweeping down the
layer. Glass and Plastic read the Effect Light or a linked AE light (Using), Plastic adds the Ambient Light
Color and Dust terms and its Cut Min / Cut Max range (Min above Max inverts the relief). HexTile renders Tile,
Fold Aligned (three mirrors through the edge normals) or Fold Seamlessly (six mirrors, p6m) with Lock Center
Tile and Smearing that offsets every hexagon's source window. Kaleida offers all nine mirrorings as exact
symmetry groups (closed form, no iteration limits). Mr. Smoothie maps the softened flow property onto the
colour line between Sample A and Sample B with the AB / BA / ABA / BAB loops. RepeTile has all sixteen tiling
modes with the seam blend. Threshold edges are anti-aliased from the screen derivative of the thresholded value;
Vignette follows the cos^4 law of the chosen angle of view.
"""
from lib import F, I, A, PT, C, B, E, LI, PROPERTY_OPTIONS
from cc_common import G, fx, light_params, light_eval, bump_graph, BUMP_READ


# ---------------------------------------------------------------- Block Load
def block_load():
    g = G()
    g.add("vec4 aurea_main(vec2 uv) { return texture(aurea_source, uv); }", "bk1", 0.5, None)
    g.add("vec4 aurea_main(vec2 uv) { return texture(bk1, uv); }", "bk2", 0.25, ["bk1"])
    g.add("vec4 aurea_main(vec2 uv) { return texture(bk2, uv); }", "bk3", 0.125, ["bk2"])
    # past 1/8 scale (the manifest minimum) the pyramid continues at 1/8: texel i of bkK averages the 2^K px block
    # starting at 8 i px, as the 2x2 mean of bk(K-1) at offsets of 2^(K-4) texels (exact, 4 fetches a pass)
    for k in range(4, 9):
        st = 1 << (k - 4)
        g.add(f"""
vec4 aurea_main(vec2 uv) {{
    vec2 q_t = q_texel(bk{k-1}) * {st}.0;
    return 0.25 * (texture(bk{k-1}, uv) + texture(bk{k-1}, uv + vec2(q_t.x, 0.0))
                 + texture(bk{k-1}, uv + vec2(0.0, q_t.y)) + texture(bk{k-1}, uv + q_t));
}}""", f"bk{k}", 0.125, [f"bk{k-1}"])
    body = r"""
vec4 bk_lev(int q_m, vec2 q_luv) {
    vec2 q_u = aurea_uv_from_layer(q_luv);
    if (q_m == 0) return texture(aurea_source, q_u);
    if (q_m == 1) return texture(bk1, q_u);
    if (q_m == 2) return texture(bk2, q_u);
    if (q_m == 3) return texture(bk3, q_u);
    if (q_m == 4) return texture(bk4, q_u);
    if (q_m == 5) return texture(bk5, q_u);
    if (q_m == 6) return texture(bk6, q_u);
    if (q_m == 7) return texture(bk7, q_u);
    return texture(bk8, q_u);
}
// exact average of the 2^m block with index q_b (m = 0..8)
vec4 bk_block(int q_m, vec2 q_b) {
    float q_s = exp2(float(q_m));
    if (q_m <= 3) return bk_lev(q_m, (q_b + 0.5) * q_s / aurea.layer.xy);
    return bk_lev(q_m, (q_b * q_s + 4.0) / aurea.layer.xy);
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
    int q_N = clamp(cc_i(scans), 1, 8);
    bool q_clr = startCleared > 0.5;
    // Scans levels from 2^N px blocks down to single pixels; a cleared start adds the first scan over nothing
    float q_st = q_c * float(q_clr ? q_N + 1 : q_N);
    int q_i = int(floor(q_st)); float q_f = q_st - float(q_i);
    int q_cur = q_clr ? q_N + 1 - q_i : q_N - q_i;
    int q_nxt = q_cur - 1;
    // the next level sweeps down the layer in rows of its own block height
    float q_bs = exp2(float(max(q_nxt, 0)));
    float q_row = floor(q_p.y / q_bs) * q_bs;
    int q_m = q_row < q_f * aurea.layer.y ? q_nxt : q_cur;
    if (q_m > q_N) return vec4(0.0);
    return bk_render(clamp(q_m, 0, 8), q_p);
}
"""
    return fx("block-load", "CC Block Load", "Stylize",
              "Loads the image progressively like an interlaced download: Scans sets how many refinements run from "
              "2^Scans px blocks down to single pixels (exact box averages, no resampling blur), each scan sweeping "
              "down the layer. Start Cleared begins from nothing (one extra scan); Bilinear smooths the blocks.",
              [F("completion", "Completion", 50, 0, 100), I("scans", "Scans", 5, 1, 8),
               B("startCleared", "Start Cleared", True), B("bilinear", "Bilinear", False)],
              g.final(body, ["bk%d" % k for k in range(1, 9)]),
              presets=[{"id": "dialup", "name": "Dial-up Load", "set": {"completion": 50, "scans": 6}},
                       {"id": "soft-load", "name": "Soft Load", "set": {"completion": 50, "scans": 5, "bilinear": True}},
                       {"id": "quick", "name": "Quick Refine", "set": {"completion": 50, "scans": 3, "startCleared": False}}])


# ---------------------------------------------------------------- Burn Film
BURN = r"""
// v4: an organic burn front from domain-warped simplex noise with a ragged fibre edge; a blackbody ember line that
// flickers, heat glow spilling into the burnt hole, a sooty char band with scattered sparks and heat browning
// ahead of it. All widths are fractions of the layer's short side, so the look holds at any resolution.
float bf_sz() { return min(aurea.layer.x, aurea.layer.y); }
float bf_field(vec2 q_p) {
    vec2 q_d = (q_p - cc_lp(center)) / bf_sz();
    float q_sd = randomSeed * 7.31;
    float q_n = pr_dwarp(vec3(q_p / bf_sz() * 1.8, q_sd), 0.12, 5);
    float q_n2 = pr_sfbm(vec3(q_p / bf_sz() * 20.0, q_sd + 5.0), 3);
    return length(q_d) * 1.05 + q_n * 0.26 + q_n2 * 0.018;
}
vec4 aurea_main(vec2 uv) {
    vec4 q_s = texture(aurea_source, uv);
    vec2 q_p = cc_lp(uv);
    float q_b = clamp(burn * 0.01, 0.0, 1.0);
    float q_T = mix(-0.25, 1.3, q_b);
    float q_v = bf_field(q_p) - q_T;
    float q_fw = max(fwidth(q_v), 1e-5);
    float q_cov = clamp(q_v / q_fw + 0.5, 0.0, 1.0);
    float q_t = aurea.time.x;
    vec2 q_u = q_p / bf_sz();
    float q_fl = clamp(0.62 + 0.38 * pr_snoise(vec3(q_u * 9.0, q_t * 2.2 + randomSeed)), 0.0, 1.0);
    // ember line (both sides of the front) and the glow it throws into the hole
    float q_e = exp(-abs(q_v) / 0.0032);
    float q_g = q_v < 0.0 ? exp(q_v / 0.009) : 0.0;
    vec3 q_emit = pr_bb(mix(1300.0, 3300.0, q_e * q_fl)) * (q_e * 4.5 * q_fl);
    vec3 q_spill = pr_bb(1600.0) * q_g * 1.1 * (0.5 + 0.5 * q_fl);
    // film: heat browning ahead of the front, sooty char band, sparks in the char
    float q_soot = pr_sfbm(vec3(q_u * 45.0, randomSeed), 2) * 0.5 + 0.5;
    float q_wob = pr_sfbm(vec3(q_u * 6.0, randomSeed + 3.0), 3);
    float q_char = 1.0 - smoothstep(0.004, 0.03 + 0.02 * q_soot, q_v);
    float q_heat = 1.0 - smoothstep(0.0, 0.13 + 0.05 * q_wob, q_v);
    vec4 q_st = aurea_unpremultiply(q_s);
    vec3 q_c = q_st.rgb;
    q_c = mix(q_c, q_c * vec3(0.82, 0.57, 0.33), q_heat * q_heat * 0.85);
    q_c = mix(q_c, mix(vec3(0.06, 0.035, 0.02), vec3(0.012, 0.01, 0.009), q_soot), q_char * 0.96);
    float q_cs = max(9.0 / aurea.layer.z, 6.0);
    vec2 q_gc = floor(q_p / q_cs);
    vec3 q_hs = q_hash3(vec3(q_gc, 13.0 + floor(q_t * 10.0)));
    float q_sr = q_cs * (0.12 + 0.2 * q_hs.z);
    float q_sd2 = length(q_p - (q_gc + 0.25 + 0.5 * q_hs.yz) * q_cs);
    float q_spark = step(0.965, q_hs.x) * q_char * smoothstep(0.0, 0.008, q_v) * clamp((q_sr - q_sd2) * aurea.layer.z + 0.5, 0.0, 1.0);
    q_c += pr_bb(2200.0) * q_spark * 3.0 * q_hs.y;
    q_c += q_emit;
    float q_a = q_st.a * q_cov;
    vec3 q_rgb = q_c * q_a + q_spill * q_st.a * (1.0 - q_cov);
    float q_ga = clamp(dot(q_spill, vec3(0.3, 0.5, 0.2)), 0.0, 1.0) * q_st.a * (1.0 - q_cov);
    return vec4(q_rgb, max(q_a, q_ga));
}
"""


# ---------------------------------------------------------------- Glass / Plastic
GLASS = BUMP_READ + light_eval() + r"""
vec4 aurea_main(vec2 uv) {
    vec3 q_b = cc_bump(bbv, uv);
    float q_k = height * 0.12 * (softness * 0.6 + 0.7);
    vec3 q_n = normalize(vec3(-q_b.yz * q_k, 1.0));
    // displacement is relative to the bump height (the surface slope refracts the layer)
    vec2 q_off = -q_n.xy * displacement * 0.035 * (softness * 0.6 + 0.7);
    vec4 q_c = q_warp(aurea_source, uv + aurea_px_to_uv(q_off));
    vec4 q_s = aurea_unpremultiply(q_c);
    vec3 q_lit = cc_light(q_s.rgb, q_n, cc_lp(uv));
    return vec4(max(q_lit, 0.0) * q_s.a, q_s.a);
}
"""

PLASTIC = BUMP_READ + light_eval(ambient_color=True, dust=True) + r"""
vec4 aurea_main(vec2 uv) {
    vec2 q_t = q_texel(bbv);
    // Cut Min / Cut Max compress the bump range with smooth shoulders; Min above Max inverts the relief
    float q_lo = cutMin * 0.01; float q_d = cutMax * 0.01 - q_lo;
    if (abs(q_d) < 1e-3) q_d = q_d < 0.0 ? -1e-3 : 1e-3;
    float q_hx1 = texture(bbv, uv + vec2(q_t.x, 0.0)).r; float q_hx0 = texture(bbv, uv - vec2(q_t.x, 0.0)).r;
    float q_hy1 = texture(bbv, uv + vec2(0.0, q_t.y)).r; float q_hy0 = texture(bbv, uv - vec2(0.0, q_t.y)).r;
    #define PL_C(x) (smoothstep(0.0, 1.0, ((x) - q_lo) / q_d))
    vec2 q_g = vec2(PL_C(q_hx1) - PL_C(q_hx0), PL_C(q_hy1) - PL_C(q_hy0)) * 0.5 * aurea.layer.z;
    float q_k = height * 0.12 * (softness * 0.6 + 0.7);
    vec3 q_n = normalize(vec3(-q_g * q_k, 1.0));
    vec4 q_s = aurea_unpremultiply(texture(aurea_source, uv));
    vec3 q_lit = cc_light(q_s.rgb, q_n, cc_lp(uv));
    return vec4(max(q_lit, 0.0) * q_s.a, q_s.a);
}
"""


def lit(slug, name, desc, map_id, map_label, props, extra, body, light, presets, prop_default=4):
    g, h = bump_graph(map_id)
    params = [LI(map_id, map_label), E("property", "Property", props, prop_default),
              F("softness", "Softness", 10, 0, 100), F("height", "Height", 25, -100, 100)] + extra
    return fx(slug, name, "Stylize", desc, params + light, g.final(body, [h]), margin=40, kind="shader3d",
              presets=presets,
              notes="Using AE Lights reads the linked light layer as a white point light at full intensity.")


# ---------------------------------------------------------------- HexTile
HEX = r"""
// nearest hex centre (pointy-top, circumradius R) in axial coordinates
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
    // signed distance from the hex edge (negative inside), pointy-top hexagon
    vec2 q_a = abs(q_l);
    return max(q_a.x, dot(q_a, vec2(0.5, sqrt(3.0) * 0.5))) - q_R * sqrt(3.0) * 0.5;
}
vec2 hx_fold(vec2 q_l, int q_m) {
    if (q_m == 0) return q_l;
    // Fold Aligned: mirrors along the three edge normals (D3, seams between hexagons);
    // Fold Seamlessly: six mirrors (D6), every shared edge matches its neighbour (p6m)
    float q_w = q_m == 1 ? 3.14159265 / 3.0 : 3.14159265 / 6.0;
    float q_r = length(q_l); float q_an = atan(q_l.y, q_l.x);
    q_an = mod(q_an, 2.0 * q_w); if (q_an > q_w) q_an = 2.0 * q_w - q_an;
    return q_r * vec2(cos(q_an), sin(q_an));
}
vec4 hx_sample(vec2 q_q, vec2 q_h, float q_R, vec2 q_c, mat2 q_Rf, int q_m) {
    vec2 q_P = hx_pos(q_h, q_R);
    // Smearing moves each hexagon's source window towards its own position, pulling the image to the centre
    vec2 q_s = hx_fold(q_q - q_P, q_m) + q_P * clamp(smearing * 0.01, 0.0, 1.0);
    vec2 q_luv = (q_c + q_Rf * q_s) / aurea.layer.xy;
    return q_bicubic(aurea_source, aurea_uv_from_layer(q_luv)) * cc_coverj(q_luv, vec2(1.0 / aurea.layer.z));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    vec2 q_o = lockCenterTile > 0.5 ? aurea.layer.xy * 0.5 : q_c;
    float q_cs = cos(rotate); float q_sn = sin(rotate);
    mat2 q_Rf = mat2(q_cs, q_sn, -q_sn, q_cs); mat2 q_Ri = mat2(q_cs, -q_sn, q_sn, q_cs);
    vec2 q_q = q_Ri * (q_p - q_o);
    float q_R = max(radius * 0.005 * min(aurea.layer.x, aurea.layer.y), 2.0);
    int q_m = cc_i(renderMode);
    vec2 q_h = hx_center(q_q, q_R);
    vec2 q_l = q_q - hx_pos(q_h, q_R);
    vec4 q_a = hx_sample(q_q, q_h, q_R, q_c, q_Rf, q_m);
    // anti-alias the seam with the hexagon across the nearest edge (exact neighbour by the edge normal)
    float q_e = hx_edge(q_l, q_R);
    float q_w = clamp(0.5 + q_e * aurea.layer.z, 0.0, 0.5);
    if (q_w > 0.0 && (q_m != 2 || smearing > 0.0)) {
        float q_k = floor(atan(q_l.y, q_l.x) / (3.14159265 / 3.0) + 0.5) * (3.14159265 / 3.0);
        vec2 q_h2 = hx_center(hx_pos(q_h, q_R) + sqrt(3.0) * q_R * vec2(cos(q_k), sin(q_k)), q_R);
        q_a = mix(q_a, hx_sample(q_q, q_h2, q_R, q_c, q_Rf, q_m), q_w);
    }
    return q_a;
}
"""

# ---------------------------------------------------------------- Kaleida
KAL_MODES = ["Unfold", "Wheel", "Fish Head", "Can Meas", "Flip Flop", "Flower", "Dia Cross", "Flipper", "Starlish"]
KAL = r"""
const float KL_PI = 3.14159265;
vec2 kl_tri(vec2 q_x, float q_s) { vec2 q_t = mod(q_x, 2.0 * q_s); return q_s - abs(q_t - q_s); }   // into [0, s]
vec2 kl_rot(vec2 q_v, float q_a) { float q_c = cos(q_a); float q_s = sin(q_a); return vec2(q_c * q_v.x - q_s * q_v.y, q_s * q_v.x + q_c * q_v.y); }
vec2 kl_cell(vec2 q_l, float q_S, out vec2 q_id) { q_id = floor(q_l / q_S); return q_l - (q_id + 0.5) * q_S; }
vec2 kl_q90(vec2 q_v, int q_k) {
    if (q_k == 1) return vec2(-q_v.y, q_v.x);
    if (q_k == 2) return -q_v;
    if (q_k == 3) return vec2(q_v.y, -q_v.x);
    return q_v;
}
vec2 kl_wedge(vec2 q_l, float q_w, float q_off) {
    // mirror fold into the wedge [q_off, q_off + q_w]
    float q_r = length(q_l); float q_an = atan(q_l.y, q_l.x) - q_off;
    q_an = mod(q_an, 2.0 * q_w); if (q_an > q_w) q_an = 2.0 * q_w - q_an;
    return q_r * vec2(cos(q_an + q_off), sin(q_an + q_off));
}
vec2 kl_hexc(vec2 q_q, float q_R) {
    vec2 q_ax = vec2((sqrt(3.0) / 3.0 * q_q.x - q_q.y / 3.0) / q_R, (2.0 / 3.0 * q_q.y) / q_R);
    vec3 q_c = vec3(q_ax.x, -q_ax.x - q_ax.y, q_ax.y);
    vec3 q_r = floor(q_c + 0.5);
    vec3 q_d = abs(q_r - q_c);
    if (q_d.x > q_d.y && q_d.x > q_d.z) q_r.x = -q_r.y - q_r.z;
    else if (q_d.y > q_d.z) q_r.y = -q_r.x - q_r.z;
    else q_r.z = -q_r.x - q_r.y;
    return q_R * vec2(sqrt(3.0) * (q_r.x + q_r.z * 0.5), 1.5 * q_r.z);
}
vec2 kl_fold(vec2 q_l, float q_S, int q_m) {
    vec2 q_id;
    if (q_m == 0) return kl_tri(q_l + q_S * 0.5, q_S) - q_S * 0.5;                    // Unfold: mirrored cells (pmm)
    if (q_m == 1) {                                                                  // Wheel: 8 turned sectors, rings
        float q_r = kl_tri(vec2(length(q_l)), q_S * 2.0).x;
        float q_w = KL_PI / 4.0;
        float q_an = mod(atan(q_l.y, q_l.x), q_w) - q_w * 0.5;
        return q_r * vec2(cos(q_an), sin(q_an));
    }
    if (q_m == 2) {                                                                  // Fish Head: three-mirror triangles (p3m1)
        vec2 q_x = q_l - kl_hexc(q_l, q_S);
        vec2 q_f = kl_wedge(q_x, KL_PI / 3.0, KL_PI / 6.0);
        return q_f - q_S / sqrt(3.0) * vec2(0.5, sqrt(3.0) * 0.5);
    }
    if (q_m == 3) {                                                                  // Can Meas: pinwheel quarter turns (p4)
        vec2 q_f = kl_cell(q_l, q_S, q_id); vec2 q_o = mod(q_id, 2.0);
        int q_k = q_o.x < 0.5 ? (q_o.y < 0.5 ? 0 : 3) : (q_o.y < 0.5 ? 1 : 2);
        return kl_q90(q_f, q_k);
    }
    if (q_m == 4) {                                                                  // Flip Flop: mirrored columns, turned rows (pmg)
        vec2 q_f = kl_cell(q_l, q_S, q_id);
        if (mod(q_id.x, 2.0) > 0.5) q_f.x = -q_f.x;
        if (mod(q_id.y, 2.0) > 0.5) q_f = -q_f;
        return q_f;
    }
    if (q_m == 5) {                                                                  // Flower: 12 mirrored petals, rings
        float q_r = kl_tri(vec2(length(q_l)), q_S * 2.0).x;
        return kl_wedge(normalize(q_l + vec2(1e-6)) * q_r, KL_PI / 6.0, 0.0);
    }
    if (q_m == 6) {                                                                  // Dia Cross: mirrored diamonds (cmm)
        vec2 q_d = kl_rot(q_l, KL_PI / 4.0);
        return kl_rot(kl_tri(q_d + q_S * 0.5, q_S) - q_S * 0.5, -KL_PI / 4.0);
    }
    if (q_m == 7) {                                                                  // Flipper: checker mirrored cells (cm)
        vec2 q_f = kl_cell(q_l, q_S, q_id);
        if (mod(q_id.x + q_id.y, 2.0) > 0.5) q_f.x = -q_f.x;
        return q_f;
    }
    vec2 q_t = kl_tri(q_l, q_S);                                                     // Starlish: diagonal mirrors (p4m)
    if (q_t.y > q_t.x) q_t = q_t.yx;
    return q_t;
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv); vec2 q_c = cc_lp(center);
    // Floating Center moves the pattern to Center; otherwise it stays centred on the layer and Center picks the tile
    vec2 q_o = floatingCenter > 0.5 ? q_c : aurea.layer.xy * 0.5;
    float q_S = max(size * 0.005 * min(aurea.layer.x, aurea.layer.y), 2.0);
    vec2 q_l = kl_fold(q_p - q_o, q_S, cc_i(mirroring));
    vec2 q_luv = (q_c + kl_rot(q_l, rotation)) / aurea.layer.xy;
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
    float q_t = fract(q_v + phase / 6.2831853);
    int q_lp = cc_i(colorLoop);
    float q_g = q_lp == 0 ? q_t : (q_lp == 1 ? 1.0 - q_t : (q_lp == 2 ? 1.0 - abs(1.0 - 2.0 * q_t) : abs(1.0 - 2.0 * q_t)));
    vec2 q_sp = mix(cc_lp(sampleA), cc_lp(sampleB), q_g);
    vec4 q_c = aurea_unpremultiply(q_bicubic(aurea_source, aurea_uv_from_layer(q_sp / aurea.layer.xy)));
    return vec4(q_c.rgb * q_s.a, q_s.a);
}}"""
    return fx("mr-smoothie", "CC Mr. Smoothie", "Stylize",
              "Repaints the layer with flowing colour: the softened property of the Flow Layer (exact gaussian of the "
              "Smoothness) indexes the colour line sampled between Sample A and Sample B. Color Loop runs it AB, BA "
              "or ping-pong ABA / BAB (seamless); Phase rotates the gradient.",
              [LI("flowLayer", "Flow Layer"), E("property", "Property", PROPERTY_OPTIONS, 4),
               F("softness", "Smoothness", 12, 0, 100), PT("sampleA", "Sample A", (0.3, 0.3)),
               PT("sampleB", "Sample B", (0.7, 0.7)), A("phase", "Phase", 0),
               E("colorLoop", "Color Loop", ["AB", "BA", "ABA", "BAB"], 2)],
              g.final(body, [h]), margin=40,
              presets=[{"id": "liquid", "name": "Liquid Flow", "set": {"softness": 30, "colorLoop": 2}},
                       {"id": "psyche", "name": "Psychedelic Bands", "set": {"softness": 6, "colorLoop": 3, "phase": 90}},
                       {"id": "hue-flow", "name": "Hue Flow", "set": {"property": 6, "softness": 20}}])


# ---------------------------------------------------------------- RepeTile
REPE_MODES = ["Repeat", "Checker Flip H", "Checker Flip V", "Unfold", "Checker 180º", "Checker Flip 45º",
              "Checker 90º CW", "Checker 90º CCW", "Rosette", "Random", "None", "Turn CW", "Turn CCW",
              "Twist", "Slide", "Brick"]
REPE = r"""
// source position (normalised tile coords) for a tile shown mirrored (q_fx, q_fy), transposed and turned q_k
// quarter turns clockwise on screen
vec2 rp_orient(vec2 q_n, bool q_fx, bool q_fy, bool q_tr, int q_k) {
    vec2 q_v = q_n - 0.5;
    if (q_k == 1) q_v = vec2(q_v.y, -q_v.x);
    else if (q_k == 2) q_v = -q_v;
    else if (q_k == 3) q_v = vec2(-q_v.y, q_v.x);
    if (q_tr) q_v = q_v.yx;
    if (q_fx) q_v.x = -q_v.x;
    if (q_fy) q_v.y = -q_v.y;
    return q_v + 0.5;
}
vec2 rp_map(vec2 q_p, out vec2 q_tile, out vec2 q_g) {
    vec2 q_L = aurea.layer.xy;
    int q_m = cc_i(tiling);
    vec2 q_q = q_p;
    if (q_m == 15) q_q.x += mod(floor(q_q.y / q_L.y), 2.0) * q_L.x * 0.5;          // Brick: odd rows half a tile over
    if (q_m == 14) q_q.y += floor(q_q.x / q_L.x) * q_L.y * 0.5;                     // Slide: each column half a tile lower
    q_tile = floor(q_q / q_L);
    q_g = q_q - q_tile * q_L;
    vec2 q_o2 = mod(q_tile, 2.0);
    bool q_odd = mod(q_tile.x + q_tile.y, 2.0) > 0.5;
    int q_s4 = int(mod(q_tile.x + q_tile.y, 4.0));
    bool q_fx = false; bool q_fy = false; bool q_tr = false; int q_k = 0;
    if (q_m == 1) q_fx = q_odd;
    else if (q_m == 2) q_fy = q_odd;
    else if (q_m == 3) { q_fx = q_o2.x > 0.5; q_fy = q_o2.y > 0.5; }
    else if (q_m == 4) q_k = q_odd ? 2 : 0;
    else if (q_m == 5) q_tr = q_odd;
    else if (q_m == 6) q_k = q_odd ? 1 : 0;
    else if (q_m == 7) q_k = q_odd ? 3 : 0;
    else if (q_m == 8) q_k = q_o2.x < 0.5 ? (q_o2.y < 0.5 ? 0 : 3) : (q_o2.y < 0.5 ? 1 : 2);
    else if (q_m == 9) { vec3 q_r = q_hash3(vec3(q_tile, 911.0)); q_k = int(q_r.x * 4.0) & 3; q_fx = q_r.y > 0.5; }
    else if (q_m == 11) q_k = q_s4;
    else if (q_m == 12) q_k = (4 - q_s4) & 3;
    else if (q_m == 13) { q_k = int(mod(q_tile.x, 4.0)); q_fy = q_o2.y > 0.5; }
    return rp_orient(q_g / q_L, q_fx, q_fy, q_tr, q_k) * q_L;
}
vec4 rp_tex(vec2 q_l) {
    vec2 q_c = clamp(q_l, vec2(0.5), aurea.layer.xy - 0.5);
    return q_bicubic(aurea_source, aurea_uv_from_layer(q_c / aurea.layer.xy));
}
vec4 aurea_main(vec2 uv) {
    vec2 q_p = cc_lp(uv);
    vec2 q_L = aurea.layer.xy;
    int q_m = cc_i(tiling);
    vec2 q_lo = -vec2(expandLeft, expandUp); vec2 q_hi = q_L + vec2(expandRight, expandDown);
    if (q_m == 10) { q_lo = vec2(0.0); q_hi = q_L; }                                 // None: the tile alone
    float q_z = aurea.layer.z;
    float q_cov = cc_aa((q_lo.x - q_p.x) * q_z) * cc_aa((q_p.x - q_hi.x) * q_z)
                * cc_aa((q_lo.y - q_p.y) * q_z) * cc_aa((q_p.y - q_hi.y) * q_z);
    if (q_cov <= 0.0) return vec4(0.0);
    vec2 q_t, q_g, q_t2, q_g2;
    vec4 q_c = rp_tex(rp_map(q_p, q_t, q_g));
    // Blend Borders: near a seam, cross-fade with the neighbouring tile at the mirrored distance (both sides meet
    // at the same 50 / 50 mix on the seam). Unfold, None and Slide do not blend.
    float q_bw = (q_m == 3 || q_m == 10 || q_m == 14) ? 0.0 : blendBorders * 0.005 * min(q_L.x, q_L.y);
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
       G().final(BURN),
       presets=[{"id": "stuck-frame", "name": "Stuck Frame", "set": {"burn": 45, "randomSeed": 12}},
                {"id": "corner-burn", "name": "Corner Burn", "set": {"burn": 35, "center": [0.1, 0.1]}}]),
    lit("glass", "CC Glass",
        "Glass surface from a bump map: the softened property (exact gaussian) is a height field whose continuous "
        "gradient refracts the layer (Displacement, relative to Height) and is lit by the Effect Light or a linked "
        "AE light with the energy-normalised GGX model (Ambient, Diffuse, Specular, Roughness, Metal).",
        "bumpMap", "Bump Map", PROPERTY_OPTIONS,
        [F("displacement", "Displacement", 100, -500, 500)], GLASS,
        light_params(height=35, rough=8, metal=100),
        [{"id": "thick-glass", "name": "Thick Glass", "set": {"softness": 25, "height": 60, "displacement": 200}},
         {"id": "frosted", "name": "Frosted Relief", "set": {"softness": 4, "height": 15, "displacement": 40, "roughness": 40}},
         {"id": "point-lit", "name": "Point Lit", "set": {"lightType": 1, "lightHeight": 30, "specular": 90}}]),
    lit("plastic", "CC Plastic",
        "Plastic relief from a bump layer: the softened property is compressed between Cut Min and Cut Max with "
        "smooth shoulders (Min above Max inverts it) and lit by the Effect Light or a linked AE light: GGX "
        "highlights, the Ambient Light Color and a Dust term that scatters light at grazing angles.",
        "bumpLayer", "Bump layer", PROPERTY_OPTIONS[:6],
        [F("cutMin", "Cut Min", 0, 0, 100), F("cutMax", "Cut Max", 100, 0, 100)], PLASTIC,
        light_params(height=35, rough=18, metal=0, ambient_color=True, dust=0),
        [{"id": "shrink-wrap", "name": "Shrink Wrap", "set": {"softness": 6, "height": 40, "specular": 120, "roughness": 8}},
         {"id": "button", "name": "UI Button", "set": {"softness": 20, "cutMin": 40, "cutMax": 60, "height": 60}},
         {"id": "dusty", "name": "Dusty Matte", "set": {"dust": 60, "specular": 10, "roughness": 60}}]),
    fx("hextile", "CC HexTile", "Stylize",
       "Honeycomb tiling around Center: Tile repeats one hexagon, Fold Aligned mirrors each hexagon along its three "
       "edge normals and Fold Seamlessly folds it into twelve mirrored wedges so every shared edge matches. Lock "
       "Center Tile keeps the pattern on the layer centre; Smearing shifts every hexagon's source window towards "
       "its own position (the image pulled to the centre). Seams are anti-aliased against the exact neighbour.",
       [E("renderMode", "Render", ["Tile", "Fold Aligned", "Fold Seamlessly"]), F("radius", "Radius", 40, 1, 400),
        PT("center", "Center"), B("lockCenterTile", "Lock Center Tile", False), A("rotate", "Rotate", 0),
        F("smearing", "Smearing", 0, 0, 100)],
       G().final(HEX),
       presets=[{"id": "honeycomb", "name": "Honeycomb Kaleido", "set": {"renderMode": 2, "radius": 20}},
                {"id": "smeared", "name": "Smeared Tiles", "set": {"renderMode": 0, "radius": 15, "smearing": 70}},
                {"id": "facets", "name": "Facets", "set": {"renderMode": 1, "radius": 30, "rotate": 15}}]),
    fx("kaleida", "CC Kaleida", "Stylize",
       "Kaleidoscope with exact mirror symmetry groups for all nine mirrorings: Unfold, Wheel, Fish Head (three "
       "mirror triangles), Can Meas (pinwheel), Flip Flop, Flower, Dia Cross, Flipper and Starlish, closed form "
       "and seamless where the group is. Center picks the source tile, Rotation turns it, Floating Center moves "
       "the pattern to Center (otherwise centred on the layer).",
       [PT("center", "Center"), F("size", "Size", 40, 1, 400),
        E("mirroring", "Mirroring", KAL_MODES, 5), A("rotation", "Rotation", 0),
        B("floatingCenter", "Floating Center", False)],
       G().final(KAL),
       presets=[{"id": "triangles", "name": "Triangle Scope", "set": {"mirroring": 2, "size": 25}},
                {"id": "star", "name": "Star", "set": {"mirroring": 8, "size": 30}},
                {"id": "pinwheel", "name": "Pinwheel", "set": {"mirroring": 3, "size": 20}}]),
    mr_smoothie(),
    fx("repetile", "CC RepeTile", "Stylize",
       "Extends the layer beyond its bounds with tiles in all sixteen patterns (Repeat, checker flips and turns, "
       "Unfold, Rosette, Random, None, Turn CW / CCW, Twist, Slide, Brick). Blend Borders cross-fades each seam "
       "with the neighbouring tile's continuation (not used by Unfold, None and Slide); the outer edge is "
       "anti-aliased.",
       [F("expandRight", "Expand Right", 200, 0, 2000), F("expandLeft", "Expand Left", 200, 0, 2000),
        F("expandDown", "Expand Down", 200, 0, 2000), F("expandUp", "Expand Up", 200, 0, 2000),
        E("tiling", "Tiling", REPE_MODES, 3), F("blendBorders", "Blend Borders", 0, 0, 100)],
       G().final(REPE), margin=2048,
       presets=[{"id": "seamless-bg", "name": "Seamless Background", "set": {"tiling": 0, "blendBorders": 20}},
                {"id": "rosette", "name": "Rosette", "set": {"tiling": 8}},
                {"id": "brick", "name": "Brick Wall", "set": {"tiling": 15, "blendBorders": 10}}]),
    fx("threshold", "CC Threshold", "Stylize",
       "Two-level threshold on the luminance, each RGB channel, the saturation or the alpha (0..255 on display "
       "values). The step is anti-aliased from the screen derivative of the value, so edges stay smooth.",
       [F("threshold", "Threshold", 127, 0, 255), E("channel", "Channel", ["Luminance", "RGB", "Saturation", "Alpha"]),
        B("invert", "Invert", False), F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       G().final(THRESH),
       presets=[{"id": "posterize-rgb", "name": "RGB Poster", "set": {"channel": 1}},
                {"id": "alpha-cut", "name": "Alpha Cutout", "set": {"channel": 3, "threshold": 128}}]),
    fx("threshold-rgb", "CC Threshold RGB", "Stylize",
       "Separate anti-aliased thresholds (0..255 on display values) for red, green and blue, each invertible.",
       [F("redThreshold", "Red Threshold", 127, 0, 255), F("greenThreshold", "Green Threshold", 127, 0, 255),
        F("blueThreshold", "Blue Threshold", 127, 0, 255), B("invertRed", "Invert Red Channel", False),
        B("invertGreen", "Invert Green Channel", False), B("invertBlue", "Invert Blue Channel", False),
        F("blendWithOriginal", "Blend w. Original", 0, 0, 100)],
       G().final(THRESH_RGB),
       presets=[{"id": "pop", "name": "Pop Art", "set": {"redThreshold": 110, "greenThreshold": 140, "blueThreshold": 90}}]),
    fx("vignette", "CC Vignette", "Stylize",
       "Natural lens vignetting by the cos^4 law of the chosen angle of view (negative amounts brighten the "
       "edges instead), applied in linear light; Pin Highlights keeps bright areas from darkening.",
       [F("amount", "Amount", 50, -100, 100), A("angleOfView", "Angle of View", 90), PT("center", "Center"),
        F("pinHighlights", "Pin Highlights", 0, 0, 100)],
       G().final(VIGN),
       presets=[{"id": "wide", "name": "Wide Lens", "set": {"amount": 70, "angleOfView": 120}},
                {"id": "remove", "name": "Remove Vignetting", "set": {"amount": -40}}]),
]
